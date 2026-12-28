"""Independent black-box acceptance tests. Run directly, optionally with --source or --only.

--source is the directory containing engine/ and physics/. All builds run on a scratch
copy. Only the public Python API, declarations and reference input fixture are used by
the car tests. --barrier-profile accepts the matched instrumented-test data described
in rail_profile(). Unmatched empirical rail results are measurements.
"""
import argparse
import shutil
import hashlib
import json
import math
import multiprocessing as mp
import os
from pathlib import Path
from collections import deque
import subprocess
import sys
import tempfile
import time
import traceback

for variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'):
    os.environ[variable] = '1'

import numpy as np

G = 9.81
DT = .0005


def load_api(root):
    global api, reference
    sys.path.insert(0, str(root))
    import engine as api
    from engine.reference import reference


def result(name, ok, measured, expected):
    return name, bool(ok), str(measured), str(expected)


def observation(name, measured, context):
    return name, None, str(measured), str(context)


def print_row(row):
    name,ok,measured,expected=row
    status='measured, not compared' if ok is None else ('PASS' if ok else 'FAIL')
    label='reference' if ok is None else 'expected'
    print(f'{status} {name} | measured {" ".join(measured.split())} | {label} {expected}',flush=True)


def band(name, x, lo, hi, unit=''):
    return result(name, lo <= x <= hi, f'{x:.6g} {unit}', f'[{lo:.6g}, {hi:.6g}] {unit}')


def start(s=None, speed=0, track=None, station=0, offset=0):
    w = api.World(track, step=DT)
    w.car_add(reference() if s is None else s, s=station, y=offset, speed=speed)
    return w


def vector(q):
    w, x, y, z = q
    return np.array([[1-2*(y*y+z*z), 2*(x*y-w*z), 2*(x*z+w*y)],
                     [2*(x*y+w*z), 1-2*(x*x+z*z), 2*(y*z-w*x)],
                     [2*(x*z-w*y), 2*(y*z+w*x), 1-2*(x*x+y*y)]])


def speed_world(a):
    return vector(a['quaternion']) @ a['velocity']


def inventory(s):
    m = [s['mass'], s['driver_mass'], s['fuel']]
    points = [s['com'], s['driver_pos'], s['tank_pos']]
    for key, position, scale in [('wheel_mass', 'wheel_pos', 1), ('upright_mass', 'upright_com', 1),
                                 ('link_mass', 'link_in', .5), ('link_mass', 'link_out', .5)]:
        m.extend(np.array(s[key])*scale)
        points.extend(np.reshape(s[position], (-1, 3)))
    return sum(m), np.average(points, axis=0, weights=m)


def rotation(v):
    angle = np.linalg.norm(v)
    if angle < 1e-15:
        return np.eye(3)
    x, y, z = v/angle
    skew = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + math.sin(angle)*skew + (1-math.cos(angle))*(skew@skew)


def linkage(s, corner, height, rack=0):
    """Six unknowns: translation and rotation vector. Five spheres plus hub height."""
    hub = np.reshape(s['wheel_pos'], (4, 3))[corner]
    outer = np.reshape(s['link_out'], (4, 5, 3))[corner]-hub
    inner = np.reshape(s['link_in'], (4, 5, 3))[corner].copy()
    if corner < 2:
        inner[4, 0] += rack
    lengths = np.reshape(s['link_len'], (4, 5))[corner]
    def residual(q):
        arms = outer @ rotation(q[3:]).T
        return np.r_[np.linalg.norm(arms+hub+q[:3]-inner, axis=1)-lengths, hub[1]+q[1]-height]
    q = np.zeros(6)
    for _ in range(15):
        f = residual(q)
        if np.max(abs(f)) < 1e-12:
            break
        jac = np.column_stack([(residual(q+d)-residual(q-d))/2e-6 for d in np.eye(6)*1e-6])
        q -= np.linalg.solve(jac, f)
    if np.max(abs(residual(q))) > 1e-9:
        raise ArithmeticError('independent five-link solve did not close')
    R = rotation(q[3:])
    return hub+q[:3], R, outer@R.T+hub+q[:3]


def coil_length(s, i, height):
    _, _, points = linkage(s, i, height)
    inner = np.reshape(s['link_in'], (4, 5, 3))[i, :2].mean(axis=0)
    bottom = inner + s['coil_bottom_link'][i]*(points[:2].mean(axis=0)-inner)
    top = np.reshape(s['coil_top'], (4, 3))[i]
    return np.linalg.norm(top-bottom)


def static():
    s = reference()
    mass, cg = inventory(s)
    hub = np.reshape(s['wheel_pos'], (4, 3))
    front = mass*G*(cg[2]-hub[2, 2])/(hub[0, 2]-hub[2, 2])
    expected = np.repeat([front/2, (mass*G-front)/2], 2)
    m = api.car_measure(s)
    yield band('corner loads / moment balance', max(abs(expected-m['load'])), 0, .005*max(expected), 'N max error')
    yield band('total mass', m['mass']-mass, -1e-6, 1e-6, 'kg error')
    # Central ballast gives a known change in each axle reaction. Series compliances
    # of vertical spring and contact add. 40 kg keeps the motion ratio locally linear.
    dm = 40.
    loaded = dict(s, driver_mass=s['driver_mass']+dm)
    changed = api.car_measure(loaded)
    share = (s['driver_pos'][2]-hub[2, 2])/(hub[0, 2]-hub[2, 2])
    deflection = []
    for i, fraction in [(0, share), (2, 1-share)]:
        y = hub[i, 1]
        mr = (coil_length(s,i,y-.0001)-coil_length(s,i,y+.0001))/.0002
        deflection.append(dm*G*fraction/2*(1/(s['spring_rate'][i]*mr**2)+1/s['tyre_carcass_rate'][i]))
    delta = np.subtract(m['ride_height'], changed['ride_height'])
    yield result('loaded ride height', max(abs(delta-deflection)) < .0005,
                 f'drop {delta*1000} mm', f'{np.round(np.array(deflection)*1000,3)} mm ±0.5')


def geometry():
    worst = 0.
    span = []
    for seat, steer in [(-.018,0),(-.009,.08),(0,0),(.009,-.08),(.018,0)]:
        s = reference()
        s['spring_seat'] = np.add(s['spring_seat'], seat)
        w = start(s)
        w.car_input(0, [steer,0,0])
        w.world_step(.8)
        a = w.car_state(0)
        positions = np.reshape(a['wheel_position'], (4,3))
        span.append(positions[0,1])
        for i in range(4):
            _, R, _ = linkage(s,i,positions[i,1],steer*s['rack_per_rad'])
            axis = R[:,0]
            side = 1 if i%2 == 0 else -1
            angles = np.degrees([-side*math.asin(axis[1]),side*math.atan2(axis[2],axis[0])])
            worst = max(worst,max(abs(angles-[a['camber_deg'][i],a['toe_deg'][i]])))
    yield band('five-link camber and toe', worst, 0, .10, 'deg max error')
    yield band('geometry sweep travel', np.ptp(span), .02, .10, 'm')


def isolated():
    """All massive bodies have externally observable poses, with each hub at its own COM."""
    s = reference()
    s.update(fuel=0., driver_mass=0., engine_mass=0., crank_inertia=0., gear_inertia=0.,
             torque_nm=[0.]*16, engine_friction=[0.]*3, ratio=[0.]*8, idle=0., clutch_torque=0.,
             shaft_rate=[0.,0.], diff_preload=0., diff_viscous=0., link_mass=[0.]*20,
             aero_n=0,air_n=0, abs_on=0., tc_on=0., esc_gain=0., wheel_offset=[0.]*4,
             upright_com=list(s['wheel_pos']), wheel_toe=[0.]*4, wheel_camber=[0.]*4)
    return s


def driving():
    # Fixed gear rolling pull, in the power-limited range. Include rotational mass
    # reflected to the contact, drag, rolling resistance and torque-curve interpolation.
    s = reference()
    s.update(gears=1., ratio=[0,1.1]+[0.]*6, tc_on=0., boost_time=.01, throttle_time=.01)
    v0 = 45.
    w = start(s,v0)
    w.car_input(0,[0,1,0,1])
    w.world_step(.8)
    a = w.car_state(0)
    w.world_step(.25)
    b = w.car_state(0)
    v = .5*(a['velocity'][2]+b['velocity'][2])
    rpm = (a['rpm']+b['rpm'])/2
    torque = np.interp(rpm,s['torque_rpm'],s['torque_nm'])
    mass,_ = inventory(s)
    r = np.mean(np.reshape(s['wheel_pos'],(4,3))[2:,1])
    gear = s['ratio'][1]*s['final']
    effective = mass+(sum(s['wheel_spin_inertia'])+s['crank_inertia']*gear**2+
                      s['gear_inertia']*s['final']**2)/r**2
    q = .5*1.1989*v*v
    net = torque*gear*s['drive_efficiency']/r-q*api.air_areas(s)['drag']-.012*mass*G
    yield band('rolling acceleration', (b['velocity'][2]-a['velocity'][2])/.25,
               .85*net/effective, 1.15*net/effective, 'm/s²')

    s = reference()
    # Suppress aerodynamic work. Force ample to lock all corners, with ABS active.
    s.update(aero_n=0,air_n=0,tyre_mu=[1.]*4,tyre_load_sens=[0.]*4,tyre_temp=[80.]*4)
    w = start(s,100/3.6)
    initial = w.car_state(0)
    w.car_input(0,[0,0,1])
    for _ in range(600):
        w.world_step(.01)
        b = w.car_state(0)
        if abs(b['velocity'][2]) < .1:
            break
    ideal = (100/3.6)**2/(2*G)
    # At most 1.03 mu*g including rolling. Allow a 15% force deficit and actuator rise.
    yield band('100 km/h braking distance', b['s']-initial['s'], ideal/1.03,
               ideal/.85+(100/3.6)*s['brake_time'], 'm')
    yield band('braking reaches rest', abs(b['velocity'][2]),0,.1,'m/s')


def launch():
    s=reference()
    mass,cg=inventory(s)
    hubs=np.reshape(s['wheel_pos'],(4,3))
    wb=hubs[0,2]-hubs[2,2]
    rear=(hubs[0,2]-cg[2])/wb
    radius=np.mean(hubs[2:,1])
    mu=np.mean(s['tyre_mu'][2:])
    # Integrate dv/a rather than borrowing advertised acceleration figures.
    # Upper tractive force follows rear normal load, including longitudinal
    # load transfer. Gear choice maximizes shaft torque inside the rev limit.
    targets=np.array([100.,200.])/3.6;air=api.air_areas(s)
    predicted=[]
    for target in targets:
        times=[]
        for v in np.linspace(.05,target-.05,300):
            drive=[]
            for ratio in s['ratio'][1:int(s['gears'])+1]:
                gearing=ratio*s['final']
                rpm=max(2500.,v/radius*gearing*30/math.pi)
                if rpm<=s['limiter']:
                    torque=np.interp(rpm,s['torque_rpm'],s['torque_nm'])
                    drive.append(torque*gearing*s['drive_efficiency']/radius)
            q=.6*v*v
            drag=q*air['drag']+.012*mass*G
            down=q*air['down']
            inertia=mass+sum(s['wheel_spin_inertia'])/radius**2
            a_power=(max(drive)-drag)/inertia
            a_grip=(mu*rear*(mass*G+down)-drag)/(inertia-mu*mass*cg[1]/wb)
            times.append(1/min(a_power,a_grip))
        predicted.append(target*np.mean(times))
    w=start(s)
    w.car_input(0,[0,1,0])
    crossing=[]; before=0.
    for i in range(450):
        w.world_step(.04)
        v=w.car_state(0)['velocity'][2]
        if len(crossing)<2 and before<targets[len(crossing)]<=v:
            crossing.append(.04*(i+(targets[len(crossing)]-before)/(v-before)))
        if len(crossing)==2: break
        before=v
    for i,expected in enumerate(predicted):
        # Optimistic instantaneous launches/shifts bracketed by a 20% traction
        # utilization allowance and interruption of drive during gear changes.
        yield band(f'standing 0–{(i+1)*100} km/h',crossing[i] if i<len(crossing) else math.inf,
                   .93*expected,1.20*expected+(i+2)*s['shift_up_time'],'s')


def top_speed():
    s = reference()
    air = api.air_areas(s)
    mass,_ = inventory(s)
    r = np.mean(np.reshape(s['wheel_pos'],(4,3))[2:,1])
    # Solve P_available(rpm(v)) = (drag + rolling resistance)*v in top gear.
    # Allow up to 8% longitudinal slip and Crr=.007..016 on a level hard surface.
    def root(slip, crr):
        def surplus(v):
            rpm = v*(1+slip)/r*s['final']*s['ratio'][int(s['gears'])]*60/(2*math.pi)
            t = np.interp(rpm,s['torque_rpm'],s['torque_nm']) if rpm <= s['limiter'] else 0.
            q = .6*v*v
            return t*rpm*math.pi/30*s['drive_efficiency']/(1+slip) - v*(
                q*air['drag']+crr*(mass*G+q*air['down']))
        lo, hi = 60.,110.
        for _ in range(40):
            mid = (lo+hi)/2
            if surplus(mid)>0: lo=mid
            else: hi=mid
        return (lo+hi)/2
    bounds = sorted([root(0,.007),root(.08,.016)])
    w = start(s,np.mean(bounds))
    w.car_input(0,[0,1,0])
    w.world_step(35)
    a = w.car_state(0)
    w.world_step(3)
    b = w.car_state(0)
    yield band('terminal speed / power balance',b['velocity'][2],bounds[0],bounds[1],'m/s')
    yield band('terminal acceleration',abs(b['velocity'][2]-a['velocity'][2])/3,0,.06,'m/s²')


def circle_track(radius):
    n = round(2*math.pi*radius/4)
    phi = np.arange(n)*2*math.pi/n
    return np.column_stack([radius*(1-np.cos(phi)),radius*np.sin(phi),np.zeros(n),
                            np.full(n,1/radius),np.zeros(n)])


def skidpad():
    s = reference()
    # Rear stiffness of the assembled car. With the softer one of the reference the tail hangs out 12 degrees and nothing is steady.
    s.update(aero_n=0,air_n=0,tyre_load_sens=[0.]*4,tyre_cornering=[19.,19.,23.5,23.5])
    v = 20.
    w = start(s,v)
    mass,_ = inventory(s)
    wheelbase = s['wheel_pos'][2]-s['wheel_pos'][8]
    demand = []
    for factor in (.35,.65,1.,1.35,1.8):
        steering = factor*wheelbase*G*np.mean(s['tyre_mu'])/(v*v)
        tail = []
        for k in range(90):
            a = w.car_state(0)
            speed = np.linalg.norm(np.array(a['velocity'])[[0,2]])
            w.car_input(0,[steering,float(np.clip(.16+.45*(v-speed),0,1)),0])
            w.world_step(.025)
            if k>=65: tail.append([speed,abs(a['angular_velocity'][1]),
                                   abs(a['acceleration'][0]),sum(a['load'])])
        demand.append(np.mean(tail,axis=0))
    best=max(demand,key=lambda x:x[0]*x[1])
    available = np.mean(s['tyre_mu'])*best[3]/mass
    yield band('skid pad saturation',best[0]*best[1],.75*available,1.03*available,'m/s²')
    yield band('skid pad centripetal closure',abs(best[0]*best[1]-best[2]),0,.7,'m/s²')


def straight_track(grade=0., cliff=False):
    z = np.arange(-800.,804.,4.)
    # Convex takeoff with continuous slope. At 28 m/s, its 13 m radius demands
    # greater than g to follow; no initial pose setter or launch impulse is needed.
    advance = np.clip(z,0,60)
    height = -.9*(np.minimum(advance,12)**2/24+np.maximum(advance-12,0)) if cliff else grade*z
    return np.column_stack([z*0,z,height,z*0,z*0])


def slope(angle_deg, mu):
    s = isolated()
    s.update(tyre_mu=[mu]*4, tyre_temp=[80.]*4, tyre_load_sens=[0.]*4,
             brake_time=.001, pedal_force=4000.)
    theta = math.radians(angle_deg)
    w = start(s,track=straight_track(-math.tan(theta)),station=800)
    w.car_input(0,[0,0,1])
    w.world_step(.2)
    a = w.car_state(0)
    w.world_step(1.)
    b = w.car_state(0)
    tangent = np.array([0.,-math.sin(theta),math.cos(theta)])
    acc = np.dot(tangent,speed_world(b)-speed_world(a))
    return np.linalg.norm(np.subtract(b['position'],a['position'])),acc,max(abs(np.array(b['spin_speed'])))


def slopes():
    disp,_,spin = slope(9,.9)
    yield band('locked grade holds for 1 s',disp,0,.015,'m')
    yield band('holding brake lock',spin,0,.1,'rad/s')
    mu=.38
    angle=30
    _,a,spin = slope(angle,mu)
    # A sliding Coulomb contact: gravity along plane minus kinetic friction.
    # The only public coefficient is nominal. Allow 15% kinetic falloff.
    theta=math.radians(angle)
    yield band('supercritical grade acceleration',a,G*(math.sin(theta)-1.02*mu*math.cos(theta))-.1,
               G*(math.sin(theta)-.85*mu*math.cos(theta))+.1,'m/s² downhill')
    yield band('sliding brake remains locked',spin,0,.1,'rad/s')


def body_geometry(s,a):
    R=vector(a['quaternion'])
    p=np.asarray(a['position'])
    positions=np.vstack([p+R@s['com'],p+np.reshape(a['wheel_position'],(4,3))@R.T])
    rotations=[R]+[R@vector(q) for q in np.reshape(a['wheel_quaternion'],(4,4))]
    return positions,np.array(rotations)


def mechanics(s, before, centre, after, dt):
    """Centred differences for the four hub velocities and upright angular velocities.
    isolated() co-locates their mass centres and removes hidden massive components.
    Wheel spin is relative to the upright. Include its angular-momentum cross term.
    """
    def bodies(state):
        positions,rotations=body_geometry(s,state)
        up=state.get('_uprights')
        if up is None: return np.vstack([positions,positions[1:]]),np.concatenate([rotations,rotations[1:]])
        return np.vstack([positions,up[:,:3]]),np.concatenate([rotations,[vector(q) for q in up[:,3:7]]])
    # Body order is shell, four circular assemblies, four uprights. On the
    # isolated rig the hub and upright COM coincide until the attachment opens.
    pos,R=bodies(centre)
    p0,R0=bodies(before)
    p1,R1=bodies(after)
    vel=(p1-p0)/(2*dt)
    skew=((R1-R0)/(2*dt))@R.transpose(0,2,1)
    omega=np.column_stack([skew[:,2,1]-skew[:,1,2],skew[:,0,2]-skew[:,2,0],
                           skew[:,1,0]-skew[:,0,1]])/2
    omega[0]=R[0]@centre['angular_velocity']
    masses=np.r_[s['mass'],s['wheel_mass'],s['upright_mass']]
    com=np.average(pos,axis=0,weights=masses)
    momentum=masses[:,None]*vel
    angular=np.cross(pos-com,momentum).sum(axis=0)
    ke=.5*np.sum(momentum*vel)
    xx,yy,zz,xy,yz,zx=s['inertia']
    tensors=[np.array([[xx,xy,zx],[xy,yy,yz],[zx,yz,zz]])]
    for j in range(4):
        detached='_uprights' in centre and centre['_uprights'][j,7]
        spin=s['wheel_spin_inertia'][j];diam=s['wheel_diam_inertia'][j]
        if detached:  # the observed free quaternion already contains its spin
            spin*=1.015  # remaining axial hub inertia, as in split_hub
        else:
            omega[j+1]+=R[j+1,:,0]*centre['spin_speed'][j]
        tensors.append(np.diag([spin,diam,diam]))
    tensors.extend(np.diag(v) for v in np.reshape(s['upright_inertia'],(4,3)))
    for rot,I,om in zip(R,tensors,omega):
        H=rot@I@rot.T@om
        angular+=H;ke+=.5*om@H
    return momentum.sum(axis=0),angular,ke,G*masses@pos[:,1]


def airborne():
    s=isolated()
    w=start(s,28,straight_track(cliff=True),792)
    w.car_input(0,[.045,0,0])
    air=0
    for _ in range(200):
        w.world_step(.005)
        if max(w.car_state(0)['load'])<1 and w.car_state(0)['position'][2]>9: air+=1
        else: air=0
        if air>=5: break
    yield result('jump is airborne',air>=5,f'{air} consecutive unloaded samples','≥5 at 5 ms')
    if air<5:
        yield result('airborne angular momentum',False,'no free flight','torque-free interval')
        yield result('unfuelled free-flight energy',False,'no free flight','passive mechanical energy')
        return
    w.world_events()  # Exclude takeoff impulses from the torque-free interval.
    # First retain the complete suspension and exercise internal braking impulses.
    for release in (False,True):
        if release:
            for name,count in [('link_in',20),('coil_top',4),('arb_mount',2)]:
                for j in range(count): w.car_joint(0,(name,j),[0,0,0,0])
            w.car_input(0,[0,0,0])
        else:
            w.car_input(0,[0,0,.3])
        dt=DT
        samples=[]
        ground=False
        for k in range(190):
            a=w.car_state(0)
            ground |= max(a['load'])>1
            samples.append(a)
            w.world_step(dt)
        ground |= any(e[1]<0 for e in w.world_events())
        mechanics_trace=[mechanics(s,*samples[i:i+3],dt) for i in range(0,len(samples)-2,3)]
        if not release:
            H=np.array([row[1] for row in mechanics_trace])
            change=max(np.linalg.norm(H-H[0],axis=1))
            tolerance=max(.5,.005*np.linalg.norm(H[0]))
            yield result('whole airborne angular momentum',not ground and change<=tolerance,
                         f'max ΔH={change:.4g} kg m²/s, contact={ground}',f'≤{tolerance:.4g}, no contact')
            if 'elastic_energy_j' in samples[0]:
                energy=np.array([ke+pe+samples[3*i+1]['elastic_energy_j']
                                 for i,(_,_,ke,pe) in enumerate(mechanics_trace)])
                gain=max(energy-np.minimum.accumulate(energy))
                tolerance=max(1.,.00005*abs(energy[0]))
                yield result('unfuelled airborne braking energy',not ground and gain<=tolerance,
                             f'max rise={gain:.3f} J, contact={ground}',
                             f'K + Ug + elastic energy rise ≤{tolerance:.3f} J including differencing error')
        else:
            # With links released there is no hidden suspension potential to trade for K.
            energy=np.array([ke+pe for _,_,ke,pe in mechanics_trace])
            gain=max(energy-np.minimum.accumulate(energy))
            yield result('unfuelled free-flight energy',not ground and gain<1.,
                         f'max rise={gain:.6g} J, contact={ground}','≤1 J finite-difference allowance, no contact')


def coast():
    s=isolated()
    w=start(s,35.)
    initial=w.car_state(0)
    E0=.5*inventory(s)[0]*np.dot(initial['velocity'],initial['velocity'])
    w.world_step(.5)
    speeds=[]
    for _ in range(30):
        w.world_step(.1)
        speeds.append(np.linalg.norm(w.car_state(0)['velocity']))
    yield band('fuel-free level coast gains',max(0,max(np.diff(speeds))),0,.01,'m/s per 0.1 s')
    end=w.car_state(0)
    yield band('coast translational energy',.5*inventory(s)[0]*np.dot(end['velocity'],end['velocity'])/E0,0,1.,'fraction of launch')


def drift_setup():
    s=reference()
    s.update(tc_on=0.,esc_gain=0.,abs_on=0.)
    return s


def beta(a):
    return math.atan2(a['velocity'][0],a['velocity'][2])


def drift():
    s=drift_setup()
    radius=32.
    target=17.
    desired_beta=.36
    w=start(s,target)
    # Right-hand circle. Positive body sideslip points left (outside the turn).
    centre=np.array([-radius,4.])  # 4 m straight lead-in to the fixed circle
    dt=.025
    sides=[]; radii=[]; speeds=[]; steer_history=[]; turns=[]; rear_slip=[]; azimuth=[]
    for k in range(360):
        a=w.car_state(0)
        p=np.array(a['position'])[[0,2]]-centre
        rad=np.linalg.norm(p)
        vvec=speed_world(a)[[0,2]]
        v=np.linalg.norm(vvec)
        tangent=np.array([-p[1],p[0]])/max(rad,1e-6)
        err=math.atan2(vvec[0]*tangent[1]-vvec[1]*tangent[0],vvec@tangent)
        b=beta(a)
        rate=-a['angular_velocity'][1]
        # Initiate with a steering pulse, then use course, radius, sideslip and yaw-rate feedback.
        desired_yaw=v/radius+2.2*err+.05*(rad-radius)
        steer=.10-b+3.*(desired_beta-b)+.45*(desired_yaw-rate)
        gas=np.clip(.65+.15*(target-v)+.25*(desired_beta-b),0,1)
        if k<14: steer,gas=.24,1.
        w.car_input(0,[float(np.clip(steer,-.52,.52)),float(gas),0,1])
        if k>=120:
            sides.append(b); radii.append(rad); speeds.append(v)
            azimuth.append(math.atan2(p[1],p[0]))
            steer_history.append(a['steering']); turns.append(rate)
            rear_slip.append(np.mean(a['slip_ratio'][2:]))
        w.world_step(dt)
    angle=np.degrees(sides)
    frac=np.mean((angle>=8)&(angle<=40))
    yield band('six-second steady drift sideslip occupancy',frac,.9,1.,'fraction in 8–40 deg')
    yield band('six-second drift radial RMS',np.sqrt(np.mean(np.square(np.subtract(radii,radius)))),0,3.,'m on 32 m circle')
    swept=np.unwrap(azimuth)
    arc_angle=(sum(speeds)-.5*(speeds[0]+speeds[-1]))*dt/radius
    yield band('six-second drift circle traversal',swept[-1]-swept[0],.85*arc_angle,1.15*arc_angle,'rad')
    yield band('six-second drift powered rear slip',np.mean(np.array(rear_slip)>.08),.85,1.,'fraction')
    yield band('six-second drift speed',np.min(speeds),.75*target,1.3*target,'m/s minimum')
    yield band('six-second drift countersteer occupancy',np.mean((np.array(steer_history)<0)&(np.array(turns)>0)),.7,1.,'fraction')


def recovery():
    w=start(drift_setup(),19.)
    peak=0.
    for _ in range(120):
        w.car_input(0,[.30,1,0,1]); w.world_step(.02)
        a=w.car_state(0)
        peak=max(peak,abs(beta(a)))
        if peak>math.radians(16): break
    yield band('provoked slide',math.degrees(peak),12.,65.,'deg')
    max_beta=peak
    for _ in range(180):
        a=w.car_state(0)
        # Steer into the velocity vector and damp the yaw rate; maintain some forward torque.
        steer=np.clip(-1.05*beta(a)+.28*a['angular_velocity'][1],-.55,.55)
        w.car_input(0,[steer,.15,0,2]); w.world_step(.02)
        max_beta=max(max_beta,abs(beta(w.car_state(0))))
    a=w.car_state(0)
    yield result('slide recovery without spin or stop',
                 peak>math.radians(12) and max_beta<math.pi/2 and abs(beta(a))<math.radians(4)
                 and abs(a['angular_velocity'][1])<.15 and a['velocity'][2]>8,
                 f'final β={math.degrees(beta(a)):.2f}°, peak={math.degrees(max_beta):.1f}°, yaw={a["angular_velocity"][1]:.3f}/s, v={a["velocity"][2]:.2f}',
                 'provoked >12°, final <4°, peak <90°, |yaw rate|<0.15/s, v>8 m/s')


def throttle_slip():
    w=start(drift_setup(),15.)
    w.car_input(0,[.13,.3,0,1]); w.world_step(.5)
    means=[]
    for gas in [.3,.65,1.]:
        trial=w.world_copy()
        slips=[]
        for i in range(35):
            trial.car_input(0,[.13,gas,0,1]); trial.world_step(.02)
            if i>=10: slips.append(np.mean(trial.car_state(0)['slip_ratio'][2:]))
        means.append(float(np.mean(slips)))
    yield result('throttle increases rear slip', min(np.diff(means))>.002,
                 np.round(means,4),'increasing slip at 30%, 65%, 100% throttle (Δ>0.002)')


def grip_peak():
    s=isolated()
    s.update(tyre_mu=[.8]*4, tyre_load_sens=[0.]*4, tyre_temp=[80.]*4)
    w=start(s,45.)
    samples=[]
    for j in range(1000):
        w.car_input(0,[0,0,min(1.,j/700)])
        w.world_step(.002)
        a=w.car_state(0)
        samples.append([-np.mean(a['slip_ratio']),-a['acceleration'][2]/G])
        if samples[-1][0]>.75: break
    samples=np.array(samples)
    # Force versus measured slip on the rising-slip sweep. Bin over small slip changes
    # to suppress suspension vibration while retaining abrupt breaks in traction.
    bins=[]
    for lo in np.arange(.02,.70,.025):
        subset=samples[(samples[:,0]>=lo)&(samples[:,0]<lo+.025)]
        if len(subset): bins.append((lo+.0125,float(np.median(subset[:,1]))))
    if len(bins)<5:
        yield result('progressive post-peak grip',False,f'{len(bins)} slip bins','resolved rising and falling branches')
        return
    slip,force=np.array(bins).T
    peak=np.argmax(force)
    post=np.where((slip>slip[peak]+.05)&(force<.99*force[peak]))[0]
    adjacent=np.diff(slip)<.051
    drop=max([0.,*list(-np.diff(force)[adjacent]/max(force[peak],1e-9))])
    yield result('progressive post-peak grip',peak>0 and len(post)>0 and drop<.15 and slip[-1]>.45,
                 f'peak={force[peak]:.3f}g at slip {slip[peak]:.3f}, last={force[-1]:.3f}g at {slip[-1]:.3f}, largest drop={drop:.3f}',
                 'resolved interior peak and ≥1% decline, final slip >0.45, local loss <15% of peak')



def contact_material():
    def slide(pressure=215000., camber=0., film=0., tread=.005, speed=38., time=.7, foot=.7, **more):
        s=isolated()
        s.update(tyre_pressure=[pressure]*4,tyre_tread=[tread]*4,wheel_camber=[camber]*4,**{k:[x]*4 for k,x in more.items()})
        w=start(s,speed)
        before=w.car_state(0)
        w.car_input(0,[0,0,foot,1]+[film]*4)
        w.world_step(time)
        hot=w.car_tread_bands(0)[0].copy()
        speed=w.car_state(0)['velocity'][2]
        w.car_input(0,[0,0,0,1])
        w.world_step(2.)
        return hot,w.car_tread_bands(0)[0],speed,before

    low,_,_,initial=slide(120000.)
    expected=(120000+101325)*(273.15+initial['gas_temp'][0])/293.15-101325
    yield band('sealed warm starting gauge error',abs(initial['pressure'][0]-expected),0,.05,'Pa')
    high=slide(350000.)[0]
    yield result('inflation moves wear across the tread',
                 min(low[[0,2],1])>low[1,1] and high[1,1]>max(high[[0,2],1]),
                 f'inner/centre/outer wear fractions: low {low[:,1]}, high {high[:,1]}',
                 'both shoulders wear faster at low inflation, centre at high inflation')
    hot,cool,_,before=slide(camber=-.06)
    yield result('inclined sliding surface heats and recovers',
                 hot[0,0]>before['tread_temp'][0]+2 and hot[0,0]>hot[2,0]
                 and hot[0,1]>hot[2,1] and cool[0,0]<hot[0,0],
                 f'after 0.7 s {hot[:,0]} °C, wear {hot[:,1]}, after release {cool[:,0]} °C',
                 'inboard strip hotter and more worn, surface cools on release')
    deep=dict(tread=.008,tyre_rib=.025,tyre_void=.35)
    slick,grooved=slide(film=.001),slide(film=.001,**deep)
    flooded=slide(film=.006)
    yield result('grooves drain a shallow film',grooved[2]<slick[2]-.5,
                 f'slick {slick[2]:.2f}, grooved {grooved[2]:.2f} m/s after braking from 38 m/s',
                 'greater solid support and braking with grooves')
    # Half a second of braking from 14 m/s: grip as the speed lost against the dry road.
    walk=lambda **k:14-slide(speed=14.,time=.5,foot=1.,**k)[2]
    dry,damp,wet=walk(**deep),walk(film=.0002,tyre_seal=.25,**deep),walk(film=.001,tyre_seal=.25,**deep)
    yield band('sealed water takes grip at 50 km/h',1-wet/dry,.17,.33,'of the dry grip')       # Persson 2005: 20 to 30 %, and a little floats
    yield result('a damp road lies between',wet<damp<dry,f'lost {damp:.2f} m/s, dry {dry:.2f}, wet {wet:.2f}','between dry and wet')
    used=walk(tyre_used=.7,**{**deep,'tread':.0024});yield band('a tyre worn by earlier drives grips less',used/dry,.80,.95,'of the new one')
    full,third,seventy=(38-slide(film=.002,tread=.008*(1-x),tyre_rib=.025,tyre_void=.35)[2] for x in (0,.35,.7))
    yield result('drainage goes gradually with the tread',.6*full<third<full and seventy<third,f'lost {full:.2f}, {third:.2f}, {seventy:.2f} m/s new, at 35 % and at 70 % wear in 2 mm','less with every millimetre, no cliff at 35 %')
    yield result('full fluid support interrupts abrasion',max(flooded[0][:,1])==0,
                 f'wear {flooded[0][:,1]} at {flooded[2]:.2f} m/s',
                 'zero sliding wear above the flooded pressure-lift threshold')


def boost_response():
    def pull(setting,cooler):
        s=reference()
        s.update(boost_max=setting,intercooler_effectiveness=cooler,tc_on=0.)
        w=start(s,41.)
        w.car_input(0,[0,1,0,4])
        w.world_step(.04)
        initial=w.car_state(0)['boost']
        w.world_step(1.46)
        a=w.car_state(0)
        return initial,a['boost'],a['acceleration'][2]

    standard=pull(85000.,.70)
    fallback=pull(130000.,0.)
    raised=pull(130000.,.70)
    hot=pull(130000.,.02)
    yield result('inertial pickup and wastegate regulation',0<raised[0]<.5*raised[1]
                 and abs(raised[1]-130000)<.02*130000,
                 f'{raised[0]/1000:.2f} to {raised[1]/1000:.2f} kPa','finite spool, approaching the 130 kPa command')
    yield result('above-reference boost and cooler response',
                 raised[2]>standard[2] and raised[2]>hot[2] and fallback==raised,
                 f'85/130 kPa {standard[2]:.3f}/{raised[2]:.3f} m/s², poor cooling {hot[2]:.3f}, zero field {fallback[2]:.3f}',
                 'more force above reference, less with hot charge, zero equals 70%')
    limited=pull(500000.,.70)
    yield result('finite high-speed compressor head',raised[1]<limited[1]<500000.,
                 f'{limited[1]/1000:.1f} kPa at 500 kPa command','shaft speed and through-flow bound the head')


def rev_matching():
    measurements=[]
    for fraction in (0.,.5,1.):
        s=reference()
        s.update(blip=fraction,tc_on=0.)
        w=start(s,36.)
        w.car_input(0,[0,.2,0,5])
        w.world_step(.6)
        w.car_input(0,[0,0,0,3])
        trace=[]
        for _ in range(125):
            w.world_step(.002)
            a=w.car_state(0)
            trace.append((a['rpm'],a['acceleration'][2],np.mean(a['slip_ratio'][2:])))
        data=np.array(trace)
        measurements.append([data[60,0],min(data[75:115,2]),min(np.diff(data[60:115,1]))/.002])
    rpm,slip,jerk=np.array(measurements).T
    yield result('downshift fraction spins the unloaded crank',min(np.diff(rpm))>0,
                 np.round(rpm,1),'increasing rpm for zero, half and full fuel-powered blip')
    yield result('rev matching reduces rear slip and engagement jerk',
                 min(np.diff(slip))>0 and abs(jerk[-1])<abs(jerk[0]),
                 f'rear slip {np.round(slip,3)}, worst jerk {np.round(jerk,1)} m/s³',
                 'less negative slip and a smaller torque transient at matched speed')


def two_lanes(heading_a,heading_b):
    local=np.arange(-160.,164.,4.)
    sections=[]
    for x,z in (heading_a,heading_b):
        sections.append(np.column_stack([x*local,z*local,local*0,local*0,local*0]))
    return np.vstack(sections),160.,len(local)*4+160.


def corner_track(angle):
    z=np.arange(-160.,204.,4.)
    rad=math.radians(angle)
    return np.column_stack([np.maximum(z,0)*math.sin(rad),np.minimum(z,0)+np.maximum(z,0)*math.cos(rad),
                            z*0,z*0,z*0])


def cfc60(data, dt):
    """SAE J211/1 phaseless four-pole CFC 60 digital low-pass (two passes)."""
    w=math.tan(math.pi*60*2.0775*dt)
    den=1+math.sqrt(2)*w+w*w
    b=w*w/den
    a1=2*(w*w-1)/den
    a2=(1-math.sqrt(2)*w+w*w)/den
    def forward(x):
        p=q=u=v=x[0]
        out=[]
        for sample in x:
            y=b*(sample+2*p+q)-a1*u-a2*v
            out.append(y)
            q,p=p,sample
            v,u=u,y
        return np.array(out)
    return forward(forward(data)[::-1])[::-1]


def rail_profile(profile,kmh,angle):
    """Profiles contain source, rail, vehicle_mass_kg, speed_kmh, angle_deg,
    residual_vehicle_crush_m [low,high] and cg_peak_cfc60_g [low,high].
    A range is transferable only to matched vehicle, barrier and impact conditions.
    """
    for row in profile:
        if row['speed_kmh']==kmh and row['angle_deg']==angle and row['source'] and row['rail']:
            return row
    return None


def rail(kmh, angle, profile):
    s=isolated()
    s.update(tyre_mu=[.02]*4)
    v=kmh/3.6
    w=start(s,v,corner_track(angle),152)
    theta=math.radians(angle)
    n=np.array([math.cos(theta),0,-math.sin(theta)])
    dt=DT
    normal_velocity=[]; event=None; point=None; min_dist=math.inf
    history=deque(maxlen=4)
    initial=None; final=None; impulse=change=0.; ground_strike=False
    mass,cg=inventory(s)
    pre_normal=last_hit=0.
    released=False
    contact_steps=0
    pre_angle=pre_speed=peak_speed=0.
    after=0; finite=True; minimum_up=1.
    max_time=(12+14/max(.15,math.sin(theta)))/v+3.
    for _ in range(math.ceil(max_time/dt)):
        a=w.car_state(0)
        a['_uprights']=w.car_uprights(0)
        history.append(a)
        vel=speed_world(a)
        R=vector(a['quaternion'])
        sensor_v=vel+R@np.cross(a['angular_velocity'],cg-s['com'])
        normal_velocity.append(float(sensor_v@n))
        peak_speed=max(peak_speed,np.linalg.norm(vel))
        minimum_up=min(minimum_up,vector(a['quaternion'])[1,1])
        finite &= bool(np.isfinite(api.pack({k:a[k] for k in api.STATE},api.STATE)).all())
        if not finite: break
        w.world_step(dt)
        events=w.world_events()
        contacts=[e for e in events if e[1]==-1]

        if event is None and contacts:
            event=contacts[0]; point=np.array(event[4:7])
            pre_contact=history[1]
            initial=mechanics(s,*list(history)[:3],dt)
            post=w.car_state(0)
            # The positions are continuous through the impulse. Differentiate
            # the entire assembly COM on either side of the reported hit. A
            # one-tick lookahead on a clone preserves the ongoing contact trace.
            probe=w.world_copy()
            probe.world_step(dt)
            future=probe.car_state(0)
            probe.world_free()
            centre_positions=[body_geometry(s,state)[0] for state in (a,post,future)]
            second_difference=(centre_positions[2]-centre_positions[1])-(centre_positions[1]-centre_positions[0])
            masses=np.r_[s['mass'],np.add(s['upright_mass'],s['wheel_mass'])]
            change=masses@second_difference@n/dt
            support=max(mass*G,sum(post['load']),sum(future['load']))
            impulse=sum(e[3] for e in contacts)
            ground_strike=any(e[1]==-2 for e in events)
            pre_normal=-vel@n
            pre_speed=np.linalg.norm(vel[[0,2]])
            pre_angle=math.degrees(math.asin(min(1.,abs(vel@n)/max(pre_speed,1e-6))))
        if event is not None:
            after+=1
            if contacts:
                last_hit=after
                contact_steps+=1
            min_dist=min(min_dist,(np.asarray(a['position'])-point)@n)
            # A yielding beam is still compressing on the first reported impulse.
            # Measure gross rebound only after a quiet interval at separation/rest.
            released=after-last_hit>=.03/dt and vel@n>=-.02*pre_normal
            if (after*dt>=.12 and released) or after*dt>=2.5:
                final=mechanics(s,*list(history)[-3:],dt)
                break
    name=f'rail {kmh:g} km/h {angle:g}°'
    yield result(name+' impact',event is not None and abs(pre_angle-angle)<4 and abs(pre_speed-v)<.08*v,
                 f'v={pre_speed*3.6:.2f} km/h, incidence={pre_angle:.2f}°',
                 f'{kmh:g} km/h ±8%, {angle:g}° ±4°, rail event')
    # A deformable barrier may move outward. A centre crossing alone cannot
    # establish tunnelling. Require resolved momentum transfer before crossing
    # and loss/reversal of the incident normal speed, even at 95 m/s.
    final_normal=float(vel@n)
    resolved=event is not None and impulse>0 and (min_dist>=0 or
             (contact_steps>=2 and final_normal>-.25*pre_normal))
    yield result(name+' resolved contact and finite motion',resolved and finite and peak_speed<1.05*v,
                 f'min centre clearance={min_dist:.3f} m, {contact_steps} impact steps, final vₙ={final_normal:.2f}, vmax={peak_speed:.2f}, finite={finite}',
                 f'resolved rail impulse, no unimpeded crossing, vmax≤{1.05*v:.2f} m/s, finite')
    if event is None: return
    b=history[-2]
    e=final_normal/pre_normal
    yield result(name+' gross restitution',released and -.03<=e<=.45,
                 f'e={e:.3f}, release={released}, duration={after*dt:.3f} s',
                 'end of compression/rebound, normal centre speed ratio in [-0.03,0.45]')
    if final is not None:
        # The public events contain normal impulses; the test road is level.
        # Bound external contact shear plus rolling resistance by 0.045 Mg.
        mass,_=inventory(s)
        tolerance=.045*support*dt+.003*abs(impulse)
        yield result(name+' normal impulse balance',not ground_strike and abs(change-impulse)<=tolerance,
                     f'ΔPₙ={change:.1f}, ΣJₙ={impulse:.1f} N s, hull-ground={ground_strike}',
                     f'|residual|≤{tolerance:.1f} N s on isolated rail contact')
        loss=initial[2]+initial[3]-final[2]-final[3]
        yield band(name+' mechanical loss',loss,0,initial[2],'J')
        channels=('crush_energy_j','contact_heat_j','elastic_energy_j')
        # A rail can store/dissipate energy externally; its share belongs in this balance.
        if all(key in b for key in channels):
            keys=channels+(('rail_work_j',) if 'rail_work_j' in b else ())
            credited=sum(np.sum(b[key])-np.sum(pre_contact[key]) for key in keys)
            # The fixture still rolls on the floor. Bound that external work by
            # Crr <= .025 and Coulomb shear <= .02 over the measured path length.
            external=.045*mass*G*v*(after+4)*dt
            residual=loss-credited
            yield result(name+' energy ledger',-.02*loss <= residual <= .02*loss+external,
                         f'loss={loss:.0f}, credited={credited:.0f}, residual={residual:.0f} J',
                         f'closure [{-.02*loss:.0f},{.02*loss+external:.0f}] J incl. bounded floor work')
        else:
            yield result(name+' energy ledger',False,f'Δ(K+Ug)={loss:.0f} J; no public partition',
                         'crush + heat + rail work + Δelastic, J')
    crush=b.get('residual_vehicle_crush_m')
    damage=np.array(b['damage'])
    # Elastic strikes need not leave a dent. Demand consistency between plastic
    # work, residual crush, and the named damage channel when available.
    plastic=np.sum(b.get('crush_energy_j',damage))
    yield result(name+' damage',np.all((0<=damage)&(damage<=1)) and
                 (plastic==0 or (max(damage)>0 and (crush is None or crush>0))),
                 f'zone maximum={max(damage):.3f}, residual={crush} m',
                 'bounded damage, positive permanent work leaves residual crush')
    peak=max(abs(cfc60(np.diff(normal_velocity)/dt,dt)))/G
    # Keep actual pulse distinct from reference availability and physical crush measurement.
    row=rail_profile(profile,kmh,angle)
    if row:
        if abs(row['vehicle_mass_kg']-inventory(s)[0])/inventory(s)[0]>.10:
            yield result(name+' barrier reference',False,f'mass {inventory(s)[0]} kg',
                         f"matched mass {row['vehicle_mass_kg']} kg ±10%")
            return
        yield band(name+' CFC60 normal peak',peak,*row['cg_peak_cfc60_g'],'g')
        crush=b.get('residual_vehicle_crush_m')
        yield result(name+' residual crush',crush is not None and row['residual_vehicle_crush_m'][0]<=crush<=row['residual_vehicle_crush_m'][1],
                     crush if crush is not None else 'public damage index only',f"{row['residual_vehicle_crush_m']} m, {row['source']}")
    else:
        yield observation(name+' instrumented barrier comparison',
                     f'CFC60 CG normal peak={peak:.2f} g, residual crush={crush} m',
                     'matched published vehicle/rail pulse and crush in metres')


def pair_trace(w, duration=.52):
    """Find force onset/release through the API, including the unloading branch.

    In a one-step clone remove the other car. The change in chassis velocity
    between the two futures isolates the pair's impulse from floor and mount loads.
    Contact events alone may only be emitted during compression.
    """
    samples=[[w.car_state(i) for i in (0,1)]]
    first=None; hit=last=None; floor=[]; pair_work=np.zeros((2,8))
    for k in range(1,round(duration/DT)+1):
        # Each unpaired clone keeps its own floor and rail contacts. Subtract
        # its crush-work increment to attribute damage to this pair alone.
        free_states=[]
        for i in (0,1):
            ghost=w.world_copy()
            ghost.car_remove(1-i)
            ghost.world_step(DT)
            free_states.append(ghost.car_state(i))
            ghost.world_free()
        free=speed_world(free_states[0])
        w.world_step(DT)
        pair=[w.car_state(i) for i in (0,1)]
        samples.append(pair)
        notices=w.world_events()
        floor.extend((k,e[3]) for e in notices if e[1]==-2)
        events=[e for e in notices if e[1]>=0]
        if events and first is None:
            first=events[0]; hit=k
        # A later recontact after a free interval is a second collision.
        if first is not None and (last is None or k-last<=3):
            if events or np.linalg.norm(speed_world(pair[0])-free)>DT*.05:
                last=k
                for i in (0,1):
                    pair_work[i]+=np.subtract(pair[i]['crush_energy_j'],free_states[i]['crush_energy_j'])
    return samples,first,hit,last,floor,pair_work


def crash(kind,mass_factor):
    s=isolated()
    s.update(tyre_mu=[0.]*4)
    other=dict(s,mass=s['mass']*mass_factor,inertia=(np.array(s['inertia'])*mass_factor).tolist())
    second={'head':(0,-1),'rear':(0,1),'side':(1,0)}[kind]
    track,sa,sb=two_lanes((0,1),second)
    w=api.World(track,step=DT)
    speed_a,speed_b={'head':(25,18),'rear':(30,10),'side':(22,9)}[kind]
    delay=.12
    a0={'head':-2.2-speed_a*delay,'rear':-4.35-(speed_a-speed_b)*delay,
        'side':-3.15-speed_a*delay}[kind]
    b0={'head':-2.2-speed_b*delay,'rear':0,'side':-speed_b*delay}[kind]
    w.car_add(s,s=sa+a0,speed=speed_a)
    w.car_add(other,s=sb+b0,speed=speed_b)
    samples,first,hit,release,floor,pair_work=pair_trace(w)
    label=f'{kind} impact M2/Mshell={mass_factor:g}'
    resolved=first is not None and hit>=4 and release+10<len(samples)
    yield result(label+' contact',resolved,
                 f'first/last force step {hit}/{release}', 'approach and release within measurement window')
    if not resolved: return
    hist=[[pair[i] for pair in samples[:release+2]] for i in (0,1)]
    before=[]; after=[]
    for i,spec in enumerate((s,other)):
        before.append(mechanics(spec,*hist[i][hit-4:hit-1],DT))
        after.append(mechanics(spec,*hist[i][-3:],DT))
    # Flat lanes, aero off, zero tangential friction. Permit Crr up to .025 plus
    # FD error over the short observation interval. Gravity has no horizontal impulse.
    dm=sum(inventory(spec)[0] for spec in [s,other])
    residual=sum(row[0] for row in after)-sum(row[0] for row in before)
    tolerance=.025*dm*G*(len(hist[0])-hit+4)*DT + .0005*dm*max(speed_a,speed_b)
    external=[(k,j) for k,j in floor if hit-2<=k<=release]
    if external:
        # The floor supplies a horizontal reaction. Score the isolated part
        # tightly, then bound the whole episode with the measured floor impulse
        # and a conservative unit friction cone for the dry hull contact.
        end=external[0][0]-2
        if end>hit:
            before_floor=sum(mechanics(spec,*hist[i][end-1:end+2],DT)[0]
                             for i,spec in enumerate((s,other)))
            changed=before_floor-sum(row[0] for row in before)
            yield band(label+' momentum before hull hits floor',np.linalg.norm(changed[[0,2]]),0,tolerance,'N s residual')
    cone=sum(j for _,j in external)
    yield band(label+' horizontal momentum',np.linalg.norm(residual[[0,2]]),0,tolerance+cone,
               f'N s residual incl. floor cone {cone:.1f} N s')
    loss=sum(x[2]+x[3] for x in before)-sum(x[2]+x[3] for x in after)
    yield band(label+' mechanical loss',loss,0,sum(x[2] for x in before),'J')
    # Each material point moves with its chassis over the complete force pulse.
    pre=[hist[i][hit-1] for i in (0,1)]
    post=[hist[i][release] for i in (0,1)]
    def point_v(a,local_arm):
        R=vector(a['quaternion'])
        return speed_world(a)+R@np.cross(a['angular_velocity'],local_arm)
    arms=[vector(a['quaternion']).T@(np.array(first[4:])-a['position'])-spec['com']
          for a,spec in zip(pre,(s,other))]
    dv0=point_v(pre[0],arms[0])-point_v(pre[1],arms[1])
    dv1=point_v(post[0],arms[0])-point_v(post[1],arms[1])
    n=np.array([0.,0.,1.])
    e=-(dv1@n)/(dv0@n)
    yield band(label+' restitution',e,-.015,.40,'normal e')
    zones=[]
    for i,spec in enumerate((s,other)):
        a=pre[i]
        local=vector(a['quaternion']).T@(np.array(first[4:])-a['position'])-spec['com']
        changed=np.flatnonzero(pair_work[i]>.01).tolist()
        zones.append(changed)
        # A full-width face impact can crush both sides of an axle.
        side_face=kind=='side' and i==1
        bit=1 if side_face else 2
        coordinate=local[0 if side_face else 2]
        localized=bool(changed) and all(bool(zone&bit)==(coordinate<0) for zone in changed)
        yield result(label+f' body {i} primary impact localization',localized,
                     f'contact xyz={np.round(local,2)}, changed zones={changed}','damage confined to the struck face')
    if kind=='head' or kind=='rear':
        # Same front ends for head-on, opposing front/rear octants for rear-end.
        # Transverse/vertical octant choice is ambiguous on a centre-line strike.
        if kind=='rear':
            yield result(label+' front/rear zones',bool(zones[0] and zones[1]) and not set(zones[0])&set(zones[1]),
                         zones,'disjoint front and rear damage zones')
    # No conversion of a dimensionless damage score to joules. Across impact,
    # account for all dissipative AND reversible stores if exposed by the public API.
    channels=('crush_energy_j','contact_heat_j','elastic_energy_j')
    if all(key in pre[0] for key in channels):
        received=sum(np.sum(np.subtract(hist[i][-2][key],hist[i][hit-3][key]))
                     for i in (0,1) for key in channels)
        yield band(label+' loss ledger',received-loss,-.02*loss,.02*loss,'J closure')
    else:
        yield result(label+' loss ledger',False,f'Δ(K+Ug)={loss:.1f} J, no public energy ledger',
                     'measured crush + heat + Δelastic closes loss within 2%')


def ncap():
    """Full overlap with equal cars at equal and opposite speeds fixes the symmetry plane.

    NHTSA NCAP-KAR-25-004 and NCAP-TRC-25-002, data sheets 12/13, pp. 21–22.
    Tuple fields: test mass kg, impact and delta-v km/h, separation ms, C1..C6 mm.
    """
    reports=[(1926.5,56.34,64.81,77.10,[430,473,469,473,458,395]),
             (2144.,56.66,67.32,189.,[403,431,447,434,420,422])]
    s=reference()
    s['clutch_torque']=0.  # free-rolling towed approach, retain all vehicle mass
    mass=inventory(s)[0]
    v=56/3.6
    tr,sa,sb=two_lanes((0,1),(0,-1))
    w=api.World(tr)
    for station in (sa,sb):
        w.car_add(s,s=station-s['hull'][5]-.7,speed=v)
    samples,first,h,release,_,_=pair_trace(w)
    valid=first is not None and release+6<len(samples) and abs(mass-1540)<.5
    yield result('NHTSA symmetric full-width fixture',valid,
                 f'{mass:.2f} kg per car, first/last force steps {h}/{release}',
                 'two 1540 kg cars, full-overlap contact and release')
    if not valid: return
    # Watch a chassis-mounted rear sensor on the centre line, roughly 2 m
    # behind the front axle, corresponding to the rear crossmember instruments.
    sensor=np.array([0.,.5,s['wheel_pos'][2]-2.])
    vel=np.array([[speed_world(pair[0])[2],-speed_world(pair[1])[2]] for pair in samples])
    # The chassis design origin is public; its sprung centre of mass can shift
    # as parts detach. Differentiate the actual mounted-point trajectory.
    rear_z=np.array([np.mean([(a['position'][2]+(vector(a['quaternion'])@sensor)[2])*sign
                               for a,sign in zip(pair,(1,-1))]) for pair in samples])
    rear=np.gradient(rear_z,DT,edge_order=2)
    vin=np.mean(vel[h-1])
    yield band('NHTSA symmetric approach speed',max(abs(vel[h-1]*3.6-56)),0,.5,'km/h maximum per-car error')
    # Mean crush resistance per unit mass inferred from each published test.
    # The 25% allowance in specific resistance is our structural-transfer assumption.
    specific=[]
    for m,kmh,_,_,zones in reports:
        E=.5*m*(kmh/3.6)**2
        specific.append((E/(max(zones)*.001))/m)
    dlo=.5*vin**2/(1.25*max(specific))
    dhi=.5*vin**2/(.75*min(specific))
    # Static residual after subsequent settling is what a post-test survey measures.
    crush=[a['residual_vehicle_crush_m'] for a in samples[-1]]
    yield result('NHTSA residual frontal crush',all(dlo<=x<=dhi for x in crush),
                 f'{np.round(crush,4)} m',f'[{dlo:.3f}, {dhi:.3f}] m per car from specific crush resistance')
    for i,a in enumerate(samples[-1]):
        work=np.array(a['crush_energy_j'])
        left,right=work[[0,4]].sum(),work[[1,5]].sum()
        share=min(left,right)/max(1.,left+right)
        # The six measured zones are close in depth on both sides. Even a
        # 3:1 work imbalance would still pass this coarse bilateral check.
        yield result(f'NHTSA bilateral frontal crush car {i}',share>=.25 and sum(work[[2,3,6,7]])<.05*sum(work),
                     f'front left/right {left/1000:.1f}/{right/1000:.1f} kJ, weaker-side share {share:.3f}',
                     'each front side ≥25% of front work, rear ≤5% of total')
    # Integrate forward chassis travel from contact to its first zero speed,
    # interpolating within the final fixed step. Pulse and static dent are
    # independent observations; elastic springback can increase dynamic stroke.
    longitudinal=vel.mean(axis=1)
    stop=next((j for j in range(h,len(samples)) if longitudinal[j]<=0),None)
    if stop is None:
        yield result('NHTSA compression stroke',False,'still advancing','first zero forward velocity')
        return
    positive=longitudinal[h-1:stop]
    last=positive[-1]
    dstop=(np.sum((positive[:-1]+positive[1:])*.5)*DT
           +.5*DT*last**2/(last-longitudinal[stop]))
    abar=vin**2/(2*dstop*G)
    yield band('NHTSA distance-mean compression deceleration',abar,vin**2/(2*1.25*dhi*G),
               vin**2/(2*dlo*G),f'g (measured dynamic stopping stroke {dstop:.4f} m)')
    acc=np.diff(rear)/DT
    settled=np.asarray(crush)
    at_release=np.asarray([a['residual_vehicle_crush_m'] for a in samples[release]])
    yield result('permanent frontal crush retained after rebound',np.all(settled+.005>=at_release),
                 f'release {np.round(at_release,3)}, after settling {np.round(settled,3)} m',
                 'permanent crush retained within 5 mm after separation')
    e=-rear[release]/rear[h-1]
    published_e=[dv/kmh-1 for _,kmh,dv,_,_ in reports]
    yield band('NHTSA rebound restitution',e,min(published_e)-.04,max(published_e)+.04,
               f'normal e (outgoing {-rear[release]*3.6:.2f} km/h)')
    mean=(rear[h-1]-rear[release])/((release-h+1)*DT*G)
    published_mean=[dv/3.6/(ms*.001)/G for _,_,dv,ms,_ in reports]
    yield band('NHTSA rear sensor time-mean longitudinal deceleration',mean,.75*min(published_mean),
               1.25*max(published_mean),f'g (pulse {(release-h+1)*DT*1000:.2f} ms)')
    # Filter the full trace for padding, score only the primary impact pulse.
    filtered=cfc60(acc,DT)
    peak=max(-filtered[max(0,h-2):release+2])/G
    yield observation('NHTSA rear sensor longitudinal CFC60 peak',f'{peak:.2f} g',
                      'no numerical vehicle peak in supplied text, sheet 13 gives integrated vehicle Δv')


def trip(speed):
    s=isolated()
    s['com']=[0,1.05,-.25]
    attacker=isolated()
    attacker['mass']*=1.6
    track,sa,sb=two_lanes((0,1),(-1,0))
    w=api.World(track)
    # The two lanes cross in plan. Probe the terrain of the target's lane.
    lane=api.World(track[:len(track)//2])
    w.car_add(s,s=sa,y=8.6,speed=0)
    w.car_add(attacker,s=sb+2.,speed=speed)
    rail=roof=False
    min_up=1.
    clearance=math.inf
    height=math.inf
    low,high=np.reshape(s['hull'],(2,3))
    # An inward permanent stroke is bounded by the hull diagonal even for an
    # oblique blow. Fractional damage times that bound encloses the deformed
    # corner without requiring access to the engine's private dent vectors.
    diagonal=np.linalg.norm(high-low)
    corners=np.array([[low[0] if i&1 else high[0],high[1],low[2] if i&2 else high[2]]
                      for i in range(4)])
    for _ in range(round(4/DT)):
        w.world_step(DT)
        a=w.car_state(0)
        events=w.world_events()
        rail |= any(e[0]==0 and e[1]==-1 for e in events)
        R=vector(a['quaternion'])
        min_up=min(min_up,R[1,1])
        if not a['on_roof']: continue
        damage=np.asarray(a['damage'][4:])
        for j,(x,y,z) in enumerate(corners@R.T+a['position']):
            radius=a['residual_vehicle_crush_m']
            if damage[j]<1:
                radius=min(radius,diagonal*damage[j])
            # Level straight lane, ripple below 2 mm on pavement and 6 mm on
            # verge. Allow the full 32 mm height step if the envelope crosses
            # the pavement edge. This bounds horizontal as well as vertical motion.
            margin=.032 if abs(abs(x)-6)<=radius else (.012 if radius else 0.)
            clearance=min(clearance,y-lane.world_ground(x,z)-radius-margin)
        for e in events:
            if e[0]==0 and e[1]==-2:
                local=R.T@(np.array(e[4:])-a['position'])
                j=int(local[0]<0)+2*int(local[2]<0)
                d=np.linalg.norm(local-corners[j])
                if (d<=diagonal*damage[j]+.015 and
                    np.linalg.norm(local-corners[j]) < np.linalg.norm(local-(corners[j]-[0,high[1]-low[1],0]))):
                    roof=True
                    height=min(height,d)
    return rail,min_up,roof,clearance,height


def rollover():
    landings=0
    for speed in (18,24):
        rail,min_up,roof,clearance,height=trip(speed)
        name=f'lateral trip at {speed} m/s'
        yield result(name,rail,f'rail={rail}, min up·vertical={min_up:.3f}','lateral rail strike')
        if min_up>=-.5:
            yield observation(name+' roll excursion',f'{math.degrees(math.acos(np.clip(min_up,-1,1))):.1f}° from upright',
                              'trip need not invert at every incident speed')
        elif roof:
            landings+=1
            yield result(name+' roof',True,f'ground impulse on deformed roof, nominal corner offset {height:.3f} m',
                         'ground impulse localized to a roof corner')
        elif clearance>0:
            yield result(name+' roof clears ground',True,f'deformed roof clearance ≥{clearance:.4f} m',
                         'positive clearance throughout inversion')
        else:
            yield observation(name+' roof',f'no roof impulse, lower clearance bound {clearance:.4f} m',
                              'available geometry cannot resolve contact within this envelope')
    yield band('tripped vehicle lands on roof',landings,1,2,'observed roof landings')


def joints_and_flat():
    s=reference()
    w=start(s,22.)
    tie=w.world_copy()
    tie.car_joint(0,('link_in',4),[.01,.008,2500.,1e6])
    for trial in (w,tie):
        trial.car_input(0,[.16,.2,0]); trial.world_step(.5)
    a=w.car_state(0); b=tie.car_state(0)
    # Play at the steering arm maps to an angular dead band of order play/arm.
    arm=abs(s['link_out'][14]-s['wheel_pos'][2])
    yield band('loose tie rod toe change',abs(a['toe_deg'][0]-b['toe_deg'][0]),
               math.degrees(.008/arm)*.20,30.,'deg')
    w=start(s,16.)
    w.car_joint(0,('wheel',0),[0.,0.,0.,0.])
    w.world_step(.5)
    a=w.car_state(0)
    yield result('missing wheel removes support',a['load'][0]==0 and a['separated']>=1,
                 f"load={a['load'][0]:.3f} N, separated={int(a['separated'])}",'zero N, ≥1 separation')
    try:
        api.car_measure(s,{('wheel',0):[0.,0.,0.,0.]})
        standing=True
    except ValueError as exc:
        standing='cannot stand' not in str(exc)
    yield result('missing wheel inspection',not standing,standing,'cannot stand on four contacts')
    flat=dict(s,tyre_burst=[1.,0.,0.,0.])
    a=start(s).car_state(0); b=start(flat).car_state(0)
    wheel_height=lambda st: body_geometry(s,st)[0][1:,1]
    drop=wheel_height(a)-wheel_height(b)
    yield result('single flat collapses under load',b['burst']==[1,0,0,0] and b['pressure'][0]<1e3
                 and drop[0]>.025 and max(abs(drop[1:]))<drop[0],
                 f"gauge={b['pressure'][0]:.0f} Pa, hub drops={np.round(drop,3)} m",
                 'one vented contact, local drop >25 mm and largest')


def wrong_link():
    s=reference()
    s['link_len'][4]+=.006
    w=start(s)
    a=w.car_state(0)
    pos=np.reshape(a['wheel_position'],(4,3))
    _,R,_=linkage(s,0,pos[0,1])
    toe=math.degrees(math.atan2(R[2,0],R[0,0]))
    yield band('wrong-length link changes spawn toe',a['toe_deg'][0],toe-.10,toe+.10,'deg')
    yield band('link closes after misassembly',np.max(np.abs(a['velocity'])),0,.05,'m/s')


def hydraulics():
    s=isolated()
    decels=[];ways=[]
    for air in [0.,.02,.20]:
        s['brake_air']=[air]*4
        w=start(s,28.)
        w.car_input(0,[0,0,.08])
        v=[]
        for _ in range(170):
            w.world_step(.02)
            v.append(w.car_state(0)['velocity'][2])
        decels.append((v[140]-v[165])/.5);ways.append(w.car_state(0)['pedal_travel'])
    # A bubble of 2 % of an 80 ml line takes .02*80 ml*p/(p0+p) more from the pump, Boyle's law. The pedal goes further for the same pressure.
    pump=s['pedal_ratio'][0] if hasattr(s['pedal_ratio'],'__len__') else s['pedal_ratio'];p=.08*s['pedal_force']*pump*.595/.00031
    yield band('gas makes the pedal longer',(ways[1]-ways[0])*.00031*.028*1e6,2*.02*80*p/(101325+p)-.02,2*.02*80*p/(101325+p)+.02,'ml more from the master cylinder')
    # At fixed force and ample stroke, equilibrium pressure is Fmaster/Amaster.
    yield band('entrained gas steady force',decels[1]/decels[0],.98,1.02,'wet/dry deceleration ratio')
    yield result('the pedal goes to the floor',ways[2]>.999 and decels[2]<.6*decels[0],[ways[2],decels[2]/decels[0]],'no pressure left with 20 % gas')


def coolant():
    s=reference()
    # Disable heat exchangers, same input charge/work history for both heat capacities.
    s.update(cool_area=0.,oil_area=0.)
    measurements=[]
    for mass in (s['coolant_mass'],0.):
        w=start(dict(s,coolant_mass=mass),35.)
        w.car_input(0,[0,1,0])
        a=w.car_state(0); w.world_step(18.)
        b=w.car_state(0)
        measurements.append((b['engine_health'],b['coolant_temp']-a['coolant_temp'],a['fuel']-b['fuel']))
    wet,dry=measurements
    yield result('no coolant under sustained heat input',dry[0]<wet[0] or dry[2]<.2*wet[2],
                 f'wet/dry health={wet[0]:.3f}/{dry[0]:.3f}, ΔT={wet[1]:.1f}/{dry[1]:.1f} K, fuel={wet[2]:.3f}/{dry[2]:.3f} kg',
                 'dry system loses health sooner or shuts down under equal demand')


def antiroll():
    s=reference()
    w=start(s,18.)
    cut=w.world_copy()
    cut.car_joint(0,('arb_link',0),[0,0,0,0])
    fractions=[]
    for trial in (w,cut):
        trial.car_input(0,[.055,.22,0])
        roll=[]
        for k in range(60):
            trial.world_step(.025)
            a=trial.car_state(0)
            if k>=40:
                f,r=np.abs(np.diff(np.reshape(a['load'],(2,2)),axis=1).ravel())
                roll.append(f/(f+r))
        fractions.append(np.mean(roll))
    yield result('cut front anti-roll link',fractions[0]-fractions[1]>.01,np.round(fractions,4),
                 'front share of lateral load transfer decreases by >0.01')


def strength():
    s=reference()
    # Design force from free-stream q and aero coefficients of the rear element.
    i=2; velocity=40.;air=api.air_areas(s)['panels']
    expected=.5*1.1989*velocity**2*np.linalg.norm(air[i])
    w=start(s,velocity)
    joint=('aero',int(s['aero_joint'][i]))
    mass,cg=inventory(s)
    axle_z=np.reshape(s['wheel_pos'],(4,3))[[0,2],2]
    load=mass*G*(cg[2]-axle_z[1])/(axle_z[0]-axle_z[1])/2
    for name,j,loads in [('wing',joint,[(0.,True)]),               # its screws hold it, see test_careless.py; here only what its loss does
                         ('wheel',('wheel',0),[(2*load,False),(.5*load,True)])]:
        for limit,broken in loads:
            trial=w.world_copy()
            trial.car_joints(0)
            trial.car_joint(0,j,[1,0,limit,limit] if name=='wheel' else [0]*4)
            trial.world_step(.04)
            peak,_,flag=trial.car_joints(0)[api.JOINTS[j[0]].start+j[1]]
            ok=bool(flag)==broken and bool(flag)==(peak>limit)
            if name=='wheel':yield result(f'{name} {"above" if broken else "below"} strength',ok,
                         f'peak={peak:.1f} N, limit={limit:.1f} N, separated={int(flag)}',
                         f'separated={int(broken)} iff peak exceeds strength')
            if broken:
                intact=w.world_copy(); intact.world_step(1.5); trial.world_step(1.46)
                a,b=intact.car_state(0),trial.car_state(0)
                if name=='wheel':
                    yield band('broken wheel stops supporting assembly',b['load'][0],0,0,'N')
                else:
                    wb=axle_z[0]-axle_z[1]
                    arm=axle_z[0]-s['aero_pos'][3*i+2]
                    lift=.6*a['velocity'][2]**2*air[i,1]
                    differences=[]
                    for _ in range(30):
                        intact.world_step(.01); trial.world_step(.01)
                        differences.append(sum(intact.car_state(0)['load'][2:])-sum(trial.car_state(0)['load'][2:]))
                    delta=np.mean(differences)
                    yield band('broken wing loses aerodynamic load',delta,.7*lift*arm/wb,1.3*lift*arm/wb,'N rear axle')


def reproducibility():
    def run(dt):
        w=start(reference(),25.)
        snapshots=[]
        # 1.67 s is an integer multiple of 1, 5 and 16.7 ms. Integrate each
        # segment to its exact endpoint, including the shorter last 25 ms call.
        for steer,gas in [(0,.65),(.045,.4),(-.03,.25)]:
            w.car_input(0,[steer,gas,0])
            micros=1_670_000
            n,extra=divmod(micros,round(dt*1e6))
            for _ in range(n): w.world_step(dt)
            if extra: w.world_step(extra/1e6)
            snapshots.append((api.pack(w.car_state(0),api.STATE).tobytes(),w.car_joints(0).tobytes(),w.world_events()))
        return snapshots
    base=run(.001)
    for dt in [.001,.005,.0167,.025]:
        states=run(dt)
        mismatches=sum(a!=b for a,b in zip(base,states))
        yield band(f'{"determinism" if dt==.001 else "dt independence"} {dt*1000:g} ms',mismatches,0,0,'differing checkpoints')
    w=start(speed=23.); w.world_step(.0037)
    q=w.world_copy()
    for trial in [w,q]:
        trial.car_input(0,[.05,.7,0]); trial.world_step(.3)
    same=q.car_state(0)==w.car_state(0)
    before=w.car_state(0)
    q.car_joint(0,('wheel',0),[0,0,0,0]); q.world_step(.2)
    yield result('copy independence and fractional remainder',same and w.car_state(0)==before and q.car_state(0)!=before,
                 f'bit-identical replay={same}, source preserved={w.car_state(0)==before}',
                 'same replay, independently mutable clone')
    w.world_assign(q)
    yield result('world assignment',w.car_state(0)==q.car_state(0),'compared all state fields','bit-identical after assignment')


def ground_clearance():
    """The floor pulls by its distance to the surface below it, on any slope and over crests and dips."""
    from engine.reference import air,blunt,piece,wing
    z=np.arange(600)*4.
    bend=np.where(z<800,0,np.where(z<1100,(z-800)**2/1600,56.25+.375*(z-1100)))
    shapes=dict(level=0*z,climb=.08*z,descent=-.08*z,crest=-bend,dip=bend)
    s=reference();low=s['hull'][1];lift=[0,-math.cos(.12),-math.sin(.12)];ahead=[0,-math.sin(.12),math.cos(.12)]
    floor=[piece(2,0,(0,low,1.55),(0,-1,0),(0,0,1),1.6,.9,share=0),piece(2,0,(0,low,0),(0,-1,0),(0,0,1),1.6,2.2,share=0),piece(2,0,(0,low+.06,-1.6),lift,ahead,1.6,1.,extra=5,share=0)]
    s.update(air([blunt(0,(0,.47,.05),.6),wing(1,(0,.4,1.57),.3),wing(2,(0,.91,-1.61),.3),*floor]))
    share={};total={}
    for name,h in shapes.items():
        surface=lambda x:np.interp(x,z,h)
        w=start(s,60.,np.column_stack([z*0,z,h,z*0,z*0]),660.)
        got=[]
        for n in range(1300):
            a=w.car_state(0)
            w.car_input(0,[0,float(np.clip(.3+.3*(60-a['velocity'][2]),0,1)),0]);w.world_step(.004);a=w.car_state(0)
            if not 870<a['position'][2]<1000: continue
            R=vector(a['quaternion']);p=np.array(a['position']);gap=[]
            for x in (1.395,-1.395):
                under=p+R@np.array([0,low,x]);gap.append((under[1]-surface(under[2]))/math.hypot(1,np.gradient(h,z)[int(under[2]//4)]))
            q=.5*1.1989*a['velocity'][2]**2;got.append((*(np.array(a['axle_downforce'])/q),*gap))
        got=np.mean(got,0);share[name]=got[0]/(got[0]+got[1]);total[name]=got[0]+got[1]
        # On blocks over the belt of the tunnel, at the clearances that the car had there.
        still=api.air_areas(s,60.,heights=got[2:4])
        if name in ('level','climb','descent'):
            yield band(f'{name}: downforce against the tunnel at the same clearance',total[name]/still['down'],.98,1.02)
            yield band(f'{name}: front share against the tunnel',share[name]-still['front'],-.01,.01)
    yield band('front share, climb against level',share['climb']-share['level'],-.01,.01)
    yield band('front share, descent against level',share['descent']-share['level'],-.01,.01)
    for name in ('crest','dip'):yield band(f'front share, {name} against level',share[name]-share['level'],-.02,.02)
    yield result('a crest and a dip move the front share in opposite ways',share['crest']>share['level']>share['dip'],
                 str({k:(round(total[k],3),round(share[k],4)) for k in shapes}),'crest above level above dip')


def six_cars(track,apart,first,speed):
    """Six standard cars of the game, with their whole skin and all their joints, one behind the other."""
    game=str(Path(__file__).resolve().parents[1])
    if game not in sys.path:sys.path.append(game)
    from assembly import Assembly
    car=Assembly();s=car.spec();w=api.World(track)
    for i in range(6):
        k=w.car_add(s,s=first+apart*i,speed=speed)
        for j,x in car.joints().items():w.car_joint(k,j,x)
    return w
def heap():
    """All six drive into the rail and into each other: a pile-up must not stop the race for everybody else."""
    w=six_cars(corner_track(35),7.,90.,42.);worst=total=0.;hit=0
    for n in range(24):
        begin=time.process_time()
        for _ in range(10):
            for i in range(6):w.car_input(i,(0.,0.,.4))
            w.world_step(.05);hit+=sum(e[1]>=-1 for e in w.world_events())
        spent=time.process_time()-begin;total+=spent;worst=max(worst,spent/.5)
    yield result('six cars pile up at the rail',worst<1 and hit>50,f'{total:.2f} CPU s for 12 s, worst half second {worst:.2f} of real time, {hit} contacts','every half second in less than its own time')
def budget():
    radius=155.;w=six_cars(circle_track(radius),25.,0.,33.)
    start_cpu=time.process_time()
    for _ in range(600):
        for i in range(6):
            a=w.car_state(i)
            steer=-2.79/radius-.02*a['y']-.70*a['yaw']
            w.car_input(i,[steer,float(np.clip(.13+.28*(33-a['velocity'][2]),0,1)),0])
        w.world_step(.1)
    elapsed=time.process_time()-start_cpu
    distance=min(w.car_state(i)['s']-25*i for i in range(6))
    yield result('six active cars for 60 s on one core',elapsed<4 and distance>1500,
                 f'{elapsed:.4f} CPU s, shortest run={distance:.1f} m','<4 CPU s and all cars travel >1500 m')
    times=[]
    for _ in range(500):
        begin=time.perf_counter_ns(); clone=w.world_copy(); times.append(time.perf_counter_ns()-begin)
        clone.world_free()
    yield band('six-car copy latency',np.median(times)/1000,0,50,'µs median')


def clamp():
    # Static upright free-body diagram. Five rod forces and coil force close six
    # force/moment equations about the hub. Four clamping screws share a shear joint.
    s=isolated()
    s['tyre_mu']=[0.]*4
    M,cg=inventory(s)
    hub=np.reshape(s['wheel_pos'],(4,3))
    load=M*G*(cg[2]-hub[2,2])/(hub[0,2]-hub[2,2])/2
    inner=np.reshape(s['link_in'],(4,5,3))[0]
    outer=np.reshape(s['link_out'],(4,5,3))[0]
    n=outer-inner
    n/=np.linalg.norm(n,axis=1)[:,None]
    direction=np.reshape(s['coil_bottom'],(4,3))[0]-np.reshape(s['coil_top'],(4,3))[0]
    direction/=np.linalg.norm(direction)
    lines=np.vstack([n,direction])
    arms=np.vstack([outer,outer[0]])-hub[0]
    wrench=np.column_stack([lines,np.cross(arms,lines)]).T
    rhs=np.array([0.,(s['wheel_mass'][0]+s['upright_mass'][0])*G-load,0,0,0,0])
    reactions=np.linalg.solve(wrench,rhs)
    index=int(np.argmax(abs(reactions[:5])))
    required=abs(reactions[index])
    mu=.25
    preload=required/(3.5*mu)
    w=start(s)
    readings=[]
    for count in [4,3]:
        trial=w.world_copy()
        trial.car_joints(0)
        trial.car_joint(0,('link_in',index),[count/4,0.,count*mu*preload,1e9])
        trial.world_step(.1)
        readings.append(trial.car_joints(0)[api.JOINTS['link_in'].start+index])
    full,short=readings
    yield result('one screw lost from four-screw clamp',full[1]<1e-10 and short[1]>1e-6 and short[2]==full[2]==0,
                 f'{index=}, predicted demand={required:.1f} N, slip four/three={full[1]:.5g}/{short[1]:.5g} m',
                 f'4μP={4*mu*preload:.1f} N holds, 3μP={3*mu*preload:.1f} N slips, both intact')


def crash_attachments():
    """Test the same rail strike with finite and effectively rigid retention of a wheel. What it does to the bolts of the wing needs the parts and
    screws of a real car: see Strike in test_careless.py.
    """
    s=reference()
    w=start(s,120/3.6,corner_track(25),152)
    # Sweep 1.5 and 2 times the static corner load plus a rigid control. Check
    # that the mounts survive the approach before checking the shock demand.
    total,cg=inventory(s)
    front_z,rear_z=s['wheel_pos'][2],s['wheel_pos'][8]
    front_load=.5*total*G*(cg[2]-rear_z)/(front_z-rear_z)
    wheel_trials=[]
    for wheel_limit in (1.5*front_load,2*front_load,1e8):
        trial=w.world_copy()
        trial.car_joint(0,('wheel',0),[1.,0.,wheel_limit,wheel_limit])
        trial.car_joints(0)
        observed=0; since_first=0; intact_on_approach=True
        for _ in range(3500):
            trial.world_step(DT)
            if any(e[1]==-1 for e in trial.world_events()):observed+=1
            elif not observed:
                approach=trial.car_joints(0)
                intact_on_approach &= not bool(approach[api.JOINTS['wheel'].start,2])
            if observed: since_first+=1
            if since_first*DT>=.18: break
        joints=trial.car_joints(0)
        wheel=joints[api.JOINTS['wheel'].start]
        wheel_trials.append((wheel_limit,wheel[0],bool(wheel[2])))
        yield result(f'rail wheel retention {wheel_limit:g} N',observed>0 and intact_on_approach
                     and bool(wheel[2])==(wheel[0]>wheel_limit),
                     f'peak={wheel[0]:.0f} N, separated={int(wheel[2])}, intact on approach={intact_on_approach}',
                     f'separation iff peak >{wheel_limit:g} N')
    weak,strong=wheel_trials[0],wheel_trials[-1]
    yield result('rail wheel joint thresholds straddle impact demand',
                 weak[0]<strong[1]<strong[0] and weak[2] and not strong[2],
                 f'intact peak={strong[1]:.0f} N, separation weak/strong={weak[2]}/{strong[2]}',
                 f'impact load between {weak[0]:.0f} and {strong[0]:.0f} N, only weak joint separates')


def damage_location():
    # Symmetry test independent of the ordering of the eight public damage slots.
    # Aim offset head-on strikes to load different sides of the same front face.
    # The same vehicle is then struck on its rear face at the same lateral offsets.
    s=isolated()
    s['tyre_mu']=[0.]*4
    samples=[]
    for kind in ('head','rear'):
        track,sa,sb=two_lanes((0,1),(0,-1) if kind=='head' else (0,1))
        for side in [-1,1]:
            w=api.World(track)
            w.car_add(s,s=sa-5.,speed=22.)
            w.car_add(s,s=sb+(-4 if kind=='head' else 2),y=side*.95,speed=12. if kind=='head' else 4.)
            for _ in range(900):
                prev=w.car_state(1)
                w.world_step(DT)
                hits=[e for e in w.world_events() if e[1]>=0]
                if hits:
                    a=w.car_state(1)
                    local=vector(prev['quaternion']).T@(np.array(hits[0][4:])-prev['position'])
                    ids=np.flatnonzero(np.subtract(a['damage'],prev['damage'])>1e-9)
                    if len(ids):
                        if len(ids)==1: samples.append((float(local[0]),float(local[2]),int(ids[0])))
                        break
    quadrants={(np.sign(x),np.sign(z)) for x,z,_ in samples if abs(x)>.15 and abs(z)>1.}
    distinct={i for _,_,i in samples}
    yield result('damage follows impact location',len(quadrants)==len(distinct)==4,
                 [(round(x,2),round(z,2),i) for x,z,i in samples],
                 'four distinct target quadrants (local x,z), four distinct first-hit damage slots')
    expected=[int(x<0)+2*int(z<0) for x,z,_ in samples]
    actual=[i&3 for _,_,i in samples]
    yield result('damage zone side and end',len(samples)==4 and actual==expected,actual,
                 f'{expected} from the four contact points, right bit 0 and rear bit 1')


def stock_airborne():
    s=reference()
    s.update(fuel=0.,aero_n=0,air_n=0)
    w=start(s,28.,straight_track(cliff=True),792)
    w.car_input(0,[.045,0,0]); flight=[]
    for _ in range(200):
        w.world_step(.005); a=w.car_state(0)
        if max(a['load'])<1 and a['position'][2]>9: flight.append(a)
        elif flight: break
        if len(flight)==20: break
    if len(flight)!=20:
        yield result('stock airborne total H',False,len(flight),'20 consecutive free-flight samples')
        return
    # An aggregate spatial H about the system COM would suffice. The current
    # schema also lacks the separate motor pose/twist and rotating shaft axes,
    # so full H cannot be reconstructed from the published component states.
    if 'angular_momentum_com' in flight[0]:
        H=np.array([a['angular_momentum_com'] for a in flight])
        yield band('stock airborne total H',max(np.linalg.norm(H-H[0],axis=1)),0,.005*np.linalg.norm(H[0]),'kg m²/s')
    else:
        yield result('stock airborne total H',False,f"airborne 95 ms, mounted motor {s['engine_mass']:.0f} kg, motor twist and shaft H unavailable",
                     'Σ(r−COM)×mv + ΣIω constant, including mounted motor and drivetrain')


def law_program(root,name,deadline,cache):
    # Test the captured sources. Only identical source bytes and toolchains
    # qualify for reuse with the other native check harnesses.
    if __package__:from .check_build import native_binary
    else:from check_build import native_binary
    src=root/'physics'
    files=[src/(name+'.cpp'),*[p for p in src.glob('*.cpp') if not p.name.startswith('test_')]]
    exe=native_binary(cache/name,files,False,root/'engine')
    done=subprocess.run([str(exe),str(src)],capture_output=True,text=True,timeout=max(.1,deadline-time.monotonic()))
    return result(name,done.returncode==0,(done.stdout+done.stderr).strip().splitlines()[-1],'exit 0')


def worker(conn,root,profile):
    load_api(root)
    while True:
        task=conn.recv()
        if task is None: return
        name,args=task
        try:
            func=globals()[name]
            rows=list(func(*args,profile)) if name=='rail' else list(func(*args))
            conn.send(rows)
        except Exception as exc:
            trace=traceback.extract_tb(exc.__traceback__)[-1]
            conn.send([result(str(task),False,f'{type(exc).__name__}: {exc} at {trace.name}:{trace.lineno}',
                              'scenario finishes and supplies physical measurements')])


def cases():
    tasks=[(key,()) for key in ('budget','heap','ground_clearance','drift','top_speed','reproducibility','static','geometry','driving','launch',
                                'slopes','airborne','coast','skidpad','recovery','throttle_slip','grip_peak',
                                'joints_and_flat','wrong_link','hydraulics','coolant','antiroll','strength',
                                'clamp','damage_location','crash_attachments','stock_airborne','contact_material','boost_response','rev_matching','ncap','rollover')]
    tasks += [('crash',(kind,factor)) for kind in ('head','rear','side') for factor in (.75,1.7)]
    tasks += [('rail',(v,angle)) for v in (60,120,200) for angle in (15,25,45)]
    return tasks+[('rail',(342,25))]


def parallel(root,tasks,profile,deadline,worker_function=worker,jobs=5):
    from multiprocessing.connection import wait
    ctx=mp.get_context('fork' if 'fork' in mp.get_all_start_methods() else 'spawn')
    active={}
    children=[]
    remaining=list(tasks)
    try:
        for _ in range(min(jobs,len(tasks))):
            parent,child=ctx.Pipe()
            proc=ctx.Process(target=worker_function,args=(child,root,profile))
            proc.start(); child.close()
            children.append((parent,proc))
            task=remaining.pop(0); parent.send(task); active[parent]=task
        while active and time.monotonic()<deadline:
            for conn in wait(list(active),max(0.,deadline-time.monotonic())):
                task=active.pop(conn)
                try:
                    yield from conn.recv()
                except EOFError:
                    yield result(str(task),False,'worker exited','completed scenario')
                    continue
                if remaining:
                    task=remaining.pop(0); conn.send(task); active[conn]=task
                else: conn.send(None)
        for task in list(active.values())+remaining:
            yield result(str(task),False,'60 s suite deadline','completed measurement')
    finally:
        for conn,proc in children:
            if proc.is_alive():
                if conn in active: proc.terminate()
                else: proc.join(.1)
            if proc.is_alive(): proc.terminate()
            proc.join(); conn.close()


def snapshot(src,dest):
    """Retry if a file is added, changed or removed while reading the two trees."""
    suffixes={'.cpp','.hpp','.h','.py','.def','.md'}
    def manifest():
        return sorted(p.relative_to(src) for name in ('engine','physics')
                      for p in (src/name).iterdir()
                      if p.suffix in suffixes and p.name!='test_engine.py')
    for _ in range(4):
        try:
            files=manifest()
            contents={rel:(src/rel).read_bytes() for rel in files}
            if manifest()!=files or any((src/rel).read_bytes()!=contents[rel] for rel in files):
                continue
        except FileNotFoundError:
            continue
        digest=hashlib.sha256()
        for rel,data in contents.items():
            (dest/rel).parent.mkdir(exist_ok=True)
            (dest/rel).write_bytes(data)
            digest.update(rel.as_posix().encode()+b'\0'+data)
        # The binding checks its source, ABI and compiler digest before loading.
        cache=src/'engine/.cache/engine'
        for binary in cache.glob('engine-*'):
            if binary.suffix in ('.so','.dylib') and binary.is_file():
                target=dest/'engine/.cache/engine'/binary.name
                target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(binary,target)
        return digest.hexdigest()[:16]
    raise RuntimeError('engine or physics changed during all four snapshot attempts')


def main():
    begin=time.monotonic()
    here=Path(__file__).resolve().parent
    default=here.parent if (here/'__init__.py').exists() else here.parents[2]/'repo'/'loop_transformer'
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs',type=int,choices=range(1,9),default=5)
    parser.add_argument('--source',type=Path,default=default)
    parser.add_argument('--only',nargs='+',help='scenario names, or laws')
    parser.add_argument('--barrier-profile',type=Path)
    options=parser.parse_args()
    profile=json.loads(options.barrier_profile.read_text()) if options.barrier_profile else []
    tasks=[x for x in cases() if not options.only or x[0] in options.only]
    if options.only and set(options.only)-{'laws',*(x[0] for x in cases())}:
        parser.error('unknown scenario in --only')
    rows=[]
    def emit(row):
        print_row(row)
        rows.append(row[1])
    with tempfile.TemporaryDirectory(prefix='car-acceptance-') as scratch:
        root=Path(scratch)
        identifier=snapshot(options.source.resolve(),root)
        print(f'Snapshot {identifier} from {options.source.resolve()}',flush=True)
        deadline=begin+59.
        if not options.only or 'laws' in options.only:
            for program in ['test_laws','test_matter']:
                emit(law_program(root,program,deadline,options.source.resolve()/'engine/.cache/engine' if os.access(options.source.resolve()/'engine',os.W_OK) else root/'objects'))
        if tasks:
            load_api(root)  # build once before forking workers
            # Time the one-core workload without concurrent test workers competing for cache or bandwidth.
            for group in ([x for x in tasks if x[0] in('budget','heap')],[x for x in tasks if x[0] not in('budget','heap')]):
                if group:
                    for row in parallel(root,group,profile,deadline,jobs=options.jobs): emit(row)
    elapsed=time.monotonic()-begin
    emit(band('complete suite wall time',elapsed,0,60,'s'))
    print(f'{rows.count(True)} passed, {rows.count(False)} failed, {rows.count(None)} measured, not compared',flush=True)
    return int(False in rows)


if __name__=='__main__':
    sys.exit(main())
