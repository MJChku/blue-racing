"""Workshop-to-track acceptance tests. Run python3 test_tuning.py --help.

Measurements use the owner's garage operations and public native World/car_measure
interfaces. Predictions use SI mechanics and catalogue data. OBS denotes a
conditional prediction whose operating point could not be established.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import cached_property, lru_cache
import hashlib
import json
import math
import multiprocessing
import os
from pathlib import Path
import random
import shutil
import sys
import tempfile
import time
import traceback

for variable in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS',
                 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[variable] = '1'
import numpy as np

HERE = Path(__file__).resolve().parent
CORNERS = ('fl', 'fr', 'rl', 'rr')
LINKS = ('lower_front', 'lower_rear', 'upper_front', 'upper_rear', 'tie')
FAMILIES = dict(wheel='rim.fl.s1', arm='lower_front.fl.inner', damper='damper.fl.upper',
                caliper='caliper.fl.mount1', subframe='subframe_front.s1',
                motor='engine_mount.1.s1', head='head.l.s1', wing='wing.l1', steering='rack.s1')


def snapshot(source, dest):
    names = ['assembly.py', 'paint.py', 'damage.py', 'builds.py', 'workshop.py', 'statics.py', 'internals.py', 'slack.py', 'rig.py', 'race/assets/car.glb']
    def read():
        paths = [Path(x) for x in names]
        for folder in ('parts', 'physics', 'engine'):
            paths += sorted(p.relative_to(source) for p in (source/folder).iterdir()
                            if p.suffix in {'.py', '.def', '.cpp', '.hpp', '.h', '.json'} and
                            not p.name.startswith(('test_', 'check_')))
        return {p: (source/p).read_bytes() for p in paths}
    for _ in range(3):
        files = read()
        if files == read():
            break
    else:
        raise RuntimeError('Sources changed during snapshot')
    digest = hashlib.sha256()
    for p, data in files.items():
        (dest/p).parent.mkdir(exist_ok=True, parents=True)
        (dest/p).write_bytes(data)
        digest.update(str(p).encode()+b'\0'+data)
    # The wrapper validates its cache key against every compiled source and flag.
    cache = source/'engine/.cache/engine'
    for binary in cache.glob('engine-*'):
        if binary.suffix in ('.so','.dylib') and binary.is_file():
            target=dest/'engine/.cache/engine'/binary.name
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(binary,target)
    return digest.hexdigest()[:16]


def initialise(root, native=True):
    global api, garage, Rig, PARTS, SCREWS, ADJUST, VARIANT, TOOLS, STOCK
    sys.path.insert(0, str(root))
    import assembly as garage
    from rig import Rig
    if native:
        import engine as api
    from parts.tables import PARTS, SCREWS, ADJUST, VARIANT, TOOLS
    STOCK = Build()


class Build:
    def __init__(self, settings=None, variants=None, owner=None):
        self.owner = owner or garage.Assembly()
        if settings or variants:
            self.owner.act(dict(op='service', scope=[], variants=variants or {}, adjusters=settings or {}))

    @cached_property
    def spec(self):
        return self.owner.spec()

    @cached_property
    def joints(self):
        return dict(enumerate(self.fitted.values()))

    @cached_property
    def fitted(self):
        return self.owner.installed_joints()

    @cached_property
    def packed(self):
        return api.pack(self.spec)

    @cached_property
    def scale(self):
        return api.car_measure(self.packed, self.joints)

    def world(self, speed=0., track=None, station=0., offset=0.):
        if track is None and station==0 and offset==0:
            # The public spawn settles the bare specification. Copy precisely that
            # initial state, then fit this owner's joints, as at race admission.
            w = spawn_template(self.packed.tobytes(),speed).world_copy()
        else:
            w = api.World(track)
            w.car_add(self.packed, s=station, y=offset, speed=speed)
        for i, row in self.joints.items():
            w.car_joint(0, i, row)
        return w


@lru_cache(maxsize=40)
def spawn_template(spec_bytes,speed):
    w=api.World()
    w.car_add(np.frombuffer(spec_bytes,dtype=np.float64),speed=speed)
    return w


def row(name, status, measured, expected):
    return dict(name=name, status=status, measured=measured, expected=expected)


def check(name, ok, measured, expected):
    return row(name, 'PASS' if ok else 'FAIL', measured, expected)


def delta(name, a, b, sign, unit, tol=1e-8, conditional=False):
    diff = b-a
    status = 'PASS' if sign*diff > tol else 'OBS' if conditional else 'FAIL'
    return row(name, status, f'{a:.7g} -> {b:.7g} ({diff:+.6g} {unit})',
               ('increase' if sign > 0 else 'decrease')+f' > {tol:g} {unit}'+
               (' if activated' if conditional else ''))


def match(name, measured, expected, tol, unit):
    return check(name, abs(measured-expected) <= tol, f'{measured:+.7g} {unit}',
                 f'{expected:+.7g} ± {tol:.3g} {unit}')


def steady(w, t, steer=0., gas=0., brake=0., gear=0):
    w.car_input(0, (steer, gas, brake, gear))
    w.world_step(t)
    return w.car_state(0)


def norm(a):
    return math.sqrt(sum(x*x for x in a))


def speed(s):
    return norm(s['velocity'])


def grouped(prefix, value, corners=CORNERS):
    return {prefix+'.'+c: value for c in corners}


def tilted_axis(k, travel, overrides):
    """Rigid upright, five fixed-length rods, prescribed measured hub height.
    Construct independently from the design hardpoints, shim thicknesses and pitches.
    Solve with small rigid rotations and translations about the hub.
    """
    from parts.geometry import corner
    I, O, hub, *_ = corner(k)
    I, O, hub = map(np.asarray, (I, O, hub))
    side = 1-2*(k%2)
    c = CORNERS[k]
    def setting(key):
        key += '.'+c
        return overrides.get(key, ADJUST[key]['default'])
    length = np.linalg.norm(O-I, axis=1) + .0025*np.array([setting('length_'+j) for j in LINKS])
    I[2:4, 0] += side*.001*(setting('shim_upper_in')-4)
    I[:2, 1] += .001*setting('shim_lower_height')
    for j, key in ((2, 'upper_front'), (3, 'upper_rear'), (4, 'tie')):
        I[j, 1] += .001*setting('shim_'+key+'_height')
    O[4, 1] += .001*setting('spacer_tie_outer')
    R = np.eye(3)
    centre = hub.copy()
    for _ in range(20):
        r = (O-hub) @ R.T
        d = centre+r-I
        lengths = np.linalg.norm(d, axis=1)
        res = np.r_[lengths-length, centre[1]-hub[1]-travel]
        if max(abs(res)) < 1e-11:
            break
        n = d/lengths[:, None]
        J = np.vstack((np.c_[n, np.cross(r, n)], [0, 1, 0, 0, 0, 0]))
        move = np.linalg.solve(J, -res)
        centre += move[:3]
        x, y, z = move[3:]
        S = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
        t = norm(move[3:])
        if t > 1e-14:
            R = (np.eye(3)+math.sin(t)/t*S+(.5*np.sinc(t/(2*math.pi))**2)*(S@S))@R
    else:
        raise ValueError('five-link oracle failed to close')
    return np.degrees([-side*math.asin(R[1, 0]), side*math.atan2(R[2, 0], R[0, 0])])


def brake_work(b, k, pedal=.16, seconds=.30):
    w = b.world(34)
    a = steady(w, seconds, brake=pedal, gear=4)
    return a['disc_temp'][k]


def diff_speed(b, power=True):
    w = b.world(19)
    steady(w, .6, .12, .42, gear=2)
    samples = []
    for _ in range(8):
        a = steady(w, .05, .15, .92 if power else 0, gear=2)
        samples.append(abs(a['spin_speed'][2]-a['spin_speed'][3]))
    return np.mean(samples)


def split_mu(b, power=True):
    # Right wheels on the grass, left wheels on pavement. Track and inputs
    # are identical for every differential, including the open carrier.
    road=[[0.,4.*n,0.,0.,0.] for n in range(90)]
    w=b.world(16.,road,64.,5.65)
    data=[]
    for j in range(12):
        z=steady(w,.05,gas=1 if power or j<5 else 0,gear=2)
        if z['surface'][2]!=z['surface'][3] and j>=5:
            data.append(abs(z['spin_speed'][2]-z['spin_speed'][3]))
    if len(data)<4:raise ValueError('split-friction excitation lost')
    return float(np.mean(data))


def grip(b, kmh, angles=(.035, .075, .14, .22)):
    """Maximum mean lateral acceleration across constant-steer windows near test speed.
    Use normal-to-horizontal-velocity acceleration (body sideslip is significant).
    """
    values = []
    for angle in angles:
        w = b.world(kmh/3.6)
        steady(w, .25, angle, .35)
        sample = []
        for _ in range(5):
            s = steady(w, .055, angle, .35)
            vx, _, vz = s['velocity']
            ax, _, az = s['acceleration']
            if abs(speed(s)*3.6/kmh-1) <= .05:
                sample.append(abs(ax*vz-az*vx)/math.hypot(vx, vz))
        if len(sample) >= 3:
            values.append(float(np.mean(sample)))
    if not values:
        raise ValueError('No lateral acceleration window within 5% of requested speed')
    return max(values)


def bump_trace(b, k, height=.12):
    # Piecewise linear road profile: 4 m rise, plateau and 4 m fall, at 80 km/h.
    track = [[0., 4.*i, height if 10 <= i <= 11 else 0., 0., 0.] for i in range(85)]
    w = b.world(80/3.6, track, 24)
    trace = [steady(w, .02, gear=4)['travel'][k] for _ in range(80)]
    return np.array(trace)


def chamber(b, field, rpm_band='high', pedal=1.):
    w = b.world(42 if rpm_band=='high' else 18)
    return steady(w, .65, gas=pedal, gear=4)[field]


def adjust(i):
    p, _, tail = i.partition('.')
    k = CORNERS.index(tail) if tail in CORNERS else 0
    ax = k//2
    d = ADJUST[i]
    lo, hi = d['min'], d['max']
    if p.startswith(('length_', 'shim_', 'spacer_tie_outer')):
        lo, hi = (d['default']-1., d['default']+1.) if p.startswith('length_') else (lo, hi)
        poses, obs = [], []
        for x in (lo, hi):
            b = Build({i:x})
            state = b.world().car_state(0)
            poses.append(tilted_axis(k, state['travel'][k], {i:b.owner.set[i]}))
            obs.append(np.array([state['camber_deg'][k], state['toe_deg'][k]]))
        expected = poses[1]-poses[0]
        j = np.argmax(abs(expected))
        yield match(i+' '+('camber','toe')[j], (obs[1]-obs[0])[j], expected[j],
                    .012+.04*abs(expected[j]), 'deg')
        return
    configs = {}
    if p == 'map_limiter':
        configs.update({f'map_up.{g}':9300 for g in range(1,7)})
    if p == 'diffuser_angle':
        hi = 10  # attached flow
    if p == 'wing_angle':
        hi = 8   # above about 9 degrees the flow leaves the wing
    if p == 'map_ignition':
        hi = 0  # approach MBT from retarded side
    if p in ('plug_gap','belt_tension'):
        lo = d['default']
    if p == 'fuel':
        hi = 60  # below catalogue tank capacity
    if p == 'map_esc_limit':
        configs['map_esc'] = 100
    if p in ('main_shell','rod_shell') and i.endswith('u'):
        configs[i[:-1]+'l'] = 0  # or the crew makes up for it with the other half
    builds = [Build({**configs, i:x}) for x in (lo, hi)]
    name = i
    def measure(f, sign, unit, tol=1e-8, conditional=False):
        a, b = (f(car) for car in builds)
        return delta(name, a,b, sign, unit,tol,conditional)
    def diff(f, goal, tol, unit):
        a,b = (f(car) for car in builds)
        return match(name,b-a,goal,tol,unit)
    def state(b, v, t, field, control=(0,0,0,0)):
        return steady(b.world(v), t, *control)[field]
    if p in ('fuel','gear_oil','oil_level','coolant','brake_fluid_front','brake_fluid_rear'):
        density = dict(fuel=.745,gear_oil=.88,oil_level=.87,coolant=1.05).get(p,.00105)
        yield diff(lambda b:b.scale['mass'],(hi-lo)*density, .0002,'kg')
        if p.startswith('brake_fluid'):
            yield measure(lambda b:brake_work(b,0 if 'front' in p else 2),1,'deg C')
    elif p in ('seat_slide','battery_place'):
        m = 89.5 if p=='seat_slide' else 17.5
        yield diff(lambda b:b.scale['com'][2], m*(hi-lo)*.001/STOCK.scale['mass'], .0003,'m')
    elif p in ('wing_setback', 'wing_height','wing_angle','diffuser_angle','splitter_reach','skirt_gap') or p.startswith('canard_angle'):
        def aero(b):
            a = state(b,200/3.6,.65,'load')
            return sum(a[:2] if p=='wing_setback' else a[2:] if p=='wing_angle' else a)      # what the wing adds behind it takes off in front
        yield measure(aero,-1 if p=='skirt_gap' else 1,'N',1.)
        if p=='wing_angle':
            yield measure(lambda b:speed(steady(b.world(200/3.6),1.2,gear=6)),-1,'m/s')
            yield measure(lambda b:grip(b,200),1,'m/s²',.01,True)
    elif p=='duct_shutter':
        yield measure(lambda b:brake_work(b,k,0,1.),-1,'deg C')
    elif p in ('perch','damper_gas'):
        yield measure(lambda b:b.scale['ride_height'][ax],1,'m')
    elif p in ('arb_blade','arb_hole'):
        yield measure(lambda b:b.scale['roll_stiffness_share'],1 if ax==0 else -1,'front fraction')
    elif p=='arb_link':
        yield measure(lambda b:b.scale['load'][k],1,'N')
    elif p in ('droop','packer') or p.startswith(('bump_','rebound_')):
        traces=[bump_trace(b,k,.26 if p in ('droop','packer') else .12) for b in builds]
        if p=='droop':
            yield delta(i,*[min(x) for x in traces],1,'m',.0001,True)
        elif p=='packer':
            yield delta(i,*[max(x) for x in traces],-1,'m',.0001,True)
        else:
            f = max if p.startswith('bump') else min
            yield delta(i,*[f(np.diff(x)/.02) for x in traces],-1 if f is max else 1,'m/s',.001,True)
    elif p=='pressure':
        warm_ratio=(273.15+builds[0].spec['tyre_temp'][k])/293.15
        yield diff(lambda b:b.world().car_state(0)['pressure'][k],(hi-lo)*1e5*warm_ratio,50,'Pa')
        # Flat statics: normal load / deflection is the secant vertical stiffness.
        def rate(b):
            a=b.world().car_state(0)
            q=a['quaternion']; x,y,z=np.reshape(a['wheel_position'],(4,3))[k]
            h=a['position'][1]+2*(q[1]*q[2]+q[0]*q[3])*x+(1-2*(q[1]**2+q[3]**2))*y+2*(q[2]*q[3]-q[0]*q[1])*z
            return a['load'][k]/(b.spec['tyre_radius'][k]-h)
        yield measure(rate,1,'N/m')
        yield measure(lambda b:(b.world().car_state(0)['load'][k]/b.world().car_state(0)['pressure'][k]),-1,'m² pneumatic estimate')
        def heating(b):
            w=b.world(28); a=w.car_state(0)
            z=steady(w,1.2,.12,.4,gear=3)
            return z['tread_temp'][k]-a['tread_temp'][k]
        yield measure(heating,-1,'K over 1.2 s',.03,True)
    elif p=='balance':
        lo=40; builds[0]=Build({i:lo})
        def vibration(b):
            w=b.world(47)
            return np.std([steady(w,.005,gear=5)['load'][k] for _ in range(100)])
        yield measure(vibration,1,'N rms')
    elif p=='spacer':
        yield diff(lambda b:b.scale['scrub_radius'][k],(hi-lo)*.001,.002,'m')
    elif p=='blanket':
        yield diff(lambda b:b.world().car_state(0)['tread_temp'][k],hi-lo,1.,'K')
        # pressure in spec.def is cold gauge pressure. No air is bled when
        # only a blanket changes. Allow 15% for carcass volume and settling.
        ideal=(101325+ADJUST['pressure.'+tail]['default']*1e5)*(hi-lo)/293.15
        pressure_delta=builds[1].world().car_state(0)['pressure'][k]-builds[0].world().car_state(0)['pressure'][k]
        yield match(i+' sealed warm pressure',pressure_delta,ideal,.15*ideal,'Pa')
    elif p in ('rack_stop','rack_centre'):
        yield measure(lambda b:state(b,4,1.6,'steering',(.9 if p=='rack_stop' else 0,0,0,1)),-1,'rad')
    elif p in ('pedal_hole','brake_booster','balance_bar'):
        yield measure(lambda b:brake_work(b,0),1,'deg C')
        if p=='balance_bar':
            yield measure(lambda b:brake_work(b,2),-1,'deg C')
    elif p in ('map_boost','wastegate'):
        yield measure(lambda b:chamber(b,'boost'),1,'Pa')
    elif p.startswith('map_pedal'):
        yield diff(lambda b:chamber(b,'throttle',pedal=int(p[-2:])/100),(hi-lo)/100,.001,'pedal fraction')
    elif p in ('map_ignition','plug_gap','belt_tension') or p.startswith('cam_timing'):
        yield measure(lambda b:chamber(b,'velocity')[2],1 if p=='map_ignition' else -1,'m/s')
    elif p in ('fuel_pressure','map_mixture'):
        yield measure(lambda b:chamber(b,'fuel_burn'),1 if p=='fuel_pressure' else -1,'kg/s')
    elif p in ('radiator_tape','oil_thermostat'):
        yield measure(lambda b:state(b,40,4.,'coolant_temp' if p=='radiator_tape' else 'oil_temp',(0,1,0,4)),1 if p=='radiator_tape' else -1,'deg C')
    elif p=='map_idle':
        yield diff(lambda b:b.world().car_state(0)['rpm'],hi-lo,100,'rpm')
    elif p=='map_limiter':
        yield measure(lambda b:state(b,30,2.5,'rpm',(0,1,0,2)),1,'rpm',100)
    elif p=='map_blip':
        def blip(b):
            w=b.world(30)
            steady(w,.45,gas=.12,gear=5)
            return steady(w,.07,gear=3)['rpm']
        yield measure(blip,1,'rpm',10)
    elif p in ('map_up','map_down'):
        g=int(tail); r=VARIANT[f'gear.{g}','standard']['data']['ratio']
        v=(lo+hi)*.5*math.pi/30*.342/(5.14*r)
        def shift(b):
            w=b.world(v)
            steady(w,.48,gas=.35,gear=g)
            return steady(w,.16,gas=.35)['gear']      # the automatic decides, the finger pulls .1 s later, and the gears change
        yield measure(shift,-1,'gear',.1)
    elif p.startswith('map_abs'):
        axle=2 if p.endswith('rear') else 0
        def lock(b):
            w=b.world(29)
            slips=[-np.mean(steady(w,.025,brake=1,gear=3)['slip_ratio'][axle:axle+2]) for _ in range(32)]
            return np.mean(slips[6:])
        yield measure(lock,-1 if p in ('map_abs','map_abs_release') else 1,'braking slip',.0005,True)
    elif p.startswith('map_tc'):
        g=int(tail or 1)
        def slip(b):
            w=b.world(10+2*g)
            s=[max(steady(w,.04,.17,1,gear=g)['slip_ratio'][2:]) for _ in range(35)]
            return np.mean(s[6:])
        yield measure(slip,-1 if p in ('map_tc','map_tc_cut') else 1,'driven slip',.0005,True)
    elif p.startswith('map_esc'):
        def drag(b):
            w=b.world(28); steady(w,.55,.15,.45,gear=3)
            return sum(steady(w,.55,-.26,.45,gear=3)['disc_temp'][:2])
        yield measure(drag,-1 if p=='map_esc_limit' else 1,'sum front disc deg C',.001,True)
    elif p=='diff_preload':
        yield measure(diff_speed,-1,'rad/s',.001,True)
    elif p in ('piston_trim','rod_trim'):
        yield measure(lambda b:b.scale['mass'],-1,'kg')
    elif p in ('ring_top','ring_second'):
        # A wider end gap lets more gas past, most at low revs.
        yield measure(lambda b:b.spec['torque_nm'][0],-1,'N m')
    elif p in ('main_shell','rod_shell'):
        # A thicker shell leaves a thinner film, which drags more.
        yield measure(lambda b:b.spec['engine_friction'][0]+3000*b.spec['engine_friction'][1],1,'N m')
    elif p=='thrust_washer':
        # Without play the crank is clamped between its washers once it is hot.
        yield measure(lambda b:b.spec['engine_friction'][0],1,'N m')
    elif p=='shim':
        # A thicker shim takes the lash away until the valve no longer shuts: compression is lost where the gas has most time to leave.
        yield measure(lambda b:b.spec['torque_nm'][0],-1,'N m')
    else:
        raise AssertionError('Missing adjuster protocol '+i)


def part_cases():
    """Mirror copies share hardware. Keep both axle designs and every gear pair."""
    seen=set()
    for i,p in PARTS.items():
        for v in p['variants']:
            if v['id']==p['default']:
                continue
            kind,_,tail=i.partition('.')
            key=(kind,tail if kind=='gear' else '',p['default'],repr(v),repr(VARIANT[i,p['default']]))
            if key not in seen:
                yield i,v['id']
                seen.add(key)


def rod_lengths(car,k,j):
    # Fit quasi-steady axial displacement against four different corner loads.
    # Wheel orientation is reported relative to the shell, excluding spin.
    from parts.geometry import corner
    inner,outer,hub,*_=corner(k)
    l0=math.dist(inner[j],outer[j])+.0025*ADJUST['length_'+LINKS[j]+'.'+CORNERS[k]]['default']
    w=car.world(23.)
    points=[]
    for steer in (.03,-.03,.045,-.045,.065,-.065):
        a=steady(w,.85,steer,.32,gear=3)
        w.car_joints(0)
        a=steady(w,.0005,steer,.32,gear=3)
        F=w.car_joints(0)[garage.JOINTS.index(f'link_in.{5*k+j}'),0]
        q=np.array(a['wheel_quaternion'][4*k:4*k+4])
        r=np.subtract(outer[j],hub)
        r+=2*np.cross(q[1:],q[0]*r+np.cross(q[1:],r))
        point=np.array(a['wheel_position'][3*k:3*k+3])+r
        fixed=np.array(inner[j])
        if j==4 and k<2:
            fixed[0]+=a['steering']*car.spec['rack_per_rad'][0]
        ext=np.linalg.norm(point-fixed)-l0
        points.append((math.copysign(F,ext),ext))
    forces,lengths=np.array(points).T
    if np.ptp(forces)<200:raise ValueError('rod load span below 200 N')
    return forces,lengths
def rod_slopes(*rods):
    # The reading is the peak of a tick: a pushed and a pulled rod each stand off the line by a fraction of a micrometre. The slope is common, um per kN.
    # Next to no load that peak can have either sign. Where the rods do not agree on it, the sample is left out.
    keep=np.all([np.sign(f)==np.sign(rods[0][0]) for f,_ in rods],0)
    return [np.linalg.lstsq(np.c_[f[keep],np.sign(f[keep]),np.ones(keep.sum())],x[keep],rcond=None)[0][0]*1e9 for f,x in rods]



def garage_float(car,i):
    """Crank speeds up to which the spring holds valve i on its cam."""
    q=i.split('.')[1];return [car.owner.cylinder(int(q[0]))['float_rpm'][garage.VALVES.index(q[1:])]]

def part(i, version):
    p,_,tail=i.partition('.')
    k=CORNERS.index(tail) if tail in CORNERS else 0
    base=VARIANT[i,PARTS[i]['default']]
    other=VARIANT[i,version]
    before, after=base['data'],other['data']
    name=f'{i}/{version}'
    b=Build(variants={i:version})
    dm=other['mass']-base['mass']
    if p=='rim' and 'tyre' in after:      # the tyre that this rim takes is wider, and heavier in proportion
        tyre=VARIANT['tyre.'+tail,PARTS['tyre.'+tail]['default']];dm+=tyre['mass']*(after['tyre']/{'f':.265,'r':.305}[tail[0]]-1)
    if dm:
        yield match(name+' scale change',b.scale['mass']-STOCK.scale['mass'],dm,.0002,'kg')
    def compare(f,sign,unit,conditional=False,tol=1e-8):
        return delta(name,f(STOCK),f(b),sign,unit,tol,conditional)
    if dm and (p.startswith('ballast_') or p in ('battery','seats','block','gear_case','roof',
            'door','driver_seat','window','windscreen','rear_window','front_clam','rear_clam','sump')):
        # Moment balance of added weight about the rear contact line.
        z=garage.BOOK.box[i][1][2]
        added_front=dm*9.81*(z+1.4)/2.8
        observed=sum(b.scale['load'][:2])-sum(STOCK.scale['load'][:2])
        yield match(name+' front axle load',observed,added_front,1.5+.035*abs(dm*9.81),'N')
    if p in LINKS:
        j=LINKS.index(p)
        from parts.geometry import RODS
        r=RODS[j]
        steel,titanium=205e9*math.pi*(r*r-(r-.002)**2),114e9*math.pi*(r*r-(r-.0025)**2)
        # The rod ends give too, and stay the same: a steel rod with its ends is as stiff as 70 GPa over 240 mm2 (engine/car.cpp).
        whole=70e9*.00024;expected=1+whole*(1/titanium-1/steel)
        aa,bb=rod_slopes(rod_lengths(STOCK,k,j),rod_lengths(b,k,j))
        yield match(name+' axial compliance ratio',bb/aa,expected,.02*expected,'Ti/steel')
    if p=='engine_mount':
        def transmitted(car):
            w=car.world(); w.car_joints(0)
            steady(w,.18,gas=1,gear=1)
            return w.car_joints(0)[garage.JOINTS.index('engine_mount.0'),0]
        yield compare(transmitted,np.sign(after['rate']-before['rate']),'N mount peak',True,1.)
    if p in ('gear','crown_wheel'):
        # With the clutch engaged, differential carrier rotates at mean drive-wheel speed.
        g=int(tail) if tail else 4
        v=max(15.,4500*math.pi/30*.342/(VARIANT[f'gear.{g}','standard']['data']['ratio']*5.14))
        def ratio(car):
            s=steady(car.world(v),.65,gas=.2,gear=g)
            return s['rpm']*math.pi/30 / np.mean(s['spin_speed'][2:])
        goal=(after['ratio']-before['ratio'])*(5.14 if tail else 1.29)
        yield match(name+' speed ratio',ratio(b)-ratio(STOCK),goal,max(.009,.045*abs(goal)),'rad/rad')
    elif p=='spring':
        def wheel_rate(d,mr):
            return (79.3e9*d['wire']**4/(8*d['coil']**3*d['active']))*mr**2
        if after['rise']==0:
            expected=wheel_rate(after,b.scale['motion_ratio'][k])-wheel_rate(before,STOCK.scale['motion_ratio'][k])
            yield match(name+' wheel rate',b.scale['wheel_rate'][k]-STOCK.scale['wheel_rate'][k],
                        expected,max(100,abs(expected)*.025),'N/m')
        else:
            yield compare(lambda car:car.scale['wheel_rate'][k],1,'N/m',True)
    elif p in ('arb_rear','arb_front'):
        J=lambda d:d['outer']**4-d['inner']**4
        yield compare(lambda car:car.scale['roll_stiffness_share'],
                      (1 if J(after)>J(before) else -1)*(1 if p=='arb_front' else -1),'front fraction')
    elif p=='rack':
        yield compare(lambda car:abs(steady(car.world(7),.8,.12,gear=1)['toe_deg'][0]),
                      1 if after['travel']>before['travel'] else -1,'deg')
    elif p=='power_steering':
        yield compare(lambda car:steady(car.world(7),.10,.4,gear=1)['steering'],
                      1 if after['rate']>before['rate'] else -1,'rad')
    elif p.startswith('master_') or p in ('caliper','pad_inner','pad_outer','brake_hose','brake_duct'):
        if p.startswith('master'):
            k=2 if p=='master_rear' else 0
            sign=np.sign(before['bore']-after['bore'])
        elif p=='caliper':
            sign=np.sign(sum(x*x for x in after['bores'])-sum(x*x for x in before['bores']))
        elif p.startswith('pad'):
            sign=np.sign(np.interp(80,after['temp'],after['mu'])-np.interp(80,before['temp'],before['mu']))
        elif p=='brake_hose':
            sign=-np.sign(after['swell']-before['swell'])
        else:
            sign=-np.sign(after['flow']-before['flow'])
        yield compare(lambda car:brake_work(car,k,0 if p=='brake_duct' else .12),sign,'deg C')
    elif p in ('wing','splitter','vents','diffuser','gurney','endplate'):
        # The parts carry only shapes, so the wind tunnel says which way the load goes. The driven car has to agree.
        down=[api.air_areas(car.spec,55.56,springs=True)['down'] for car in (STOCK,b)]
        # A small endplate moves both axles by less than a newton in the end, one up and one down: the wing is judged by the axle under it.
        rear=p in ('wing','gurney','endplate');weight=lambda car:sum(car.scale['load'][2:]) if rear else 9.81*car.scale['mass']
        yield compare(lambda car:sum(steady(car.world(55.56),.8,gear=6)['load'][2*rear:])-weight(car),
                      np.sign(down[1]-down[0]),'N dynamic wheel load')
    elif p in ('diff','diff_plates','gear_oil_type'):
        coast=p=='diff' and before['coast']!=after['coast'] and before['power']==after['power']
        key='coast' if coast else 'power' if p=='diff' else 'plates' if p=='diff_plates' else 'viscous'
        yield compare(lambda car:diff_speed(car,not coast),-np.sign(after[key]-before[key]),'rad/s',True,.003)
    elif p=='engine_oil_type':
        # Thicker oil drags more at high revs, where no metal touches.
        yield compare(lambda car:car.spec['engine_friction'][1],np.sign(after['at100']-before['at100']),'N m min')
    elif p in ('cam_intake','cam_exhaust'):
        # A longer cam fills the cylinders better at the top, a shorter one worse.
        yield compare(lambda car:car.spec['torque_nm'][13],np.sign(after['half']-before['half']),'N m',True)
    elif p=='valve_spring':
        # The mean force under the tappet is spring force (inertia cancels over a turn), so a stiffer spring rubs more.
        yield compare(lambda car:car.spec['engine_friction'][1]*1e3,np.sign(after['wire']-before['wire']),'mN m/rpm',True)
    elif p=='valve':
        yield compare(lambda car:min(garage_float(car,i)),np.sign(base['mass']-other['mass']),'rpm',True)
    elif p in ('downpipe','air_filter','plenum','exhaust','header','throttle_body'):
        yield compare(lambda car:chamber(car,'velocity')[2],np.sign(before['pipe'][0]/before['pipe'][1]**4-after['pipe'][0]/after['pipe'][1]**4),'m/s',True)
    elif p in ('radiator','oil_cooler','thermostat'):
        key='opens' if p=='thermostat' else 'area'
        yield compare(lambda car:steady(car.world(40),4,gas=1,gear=4)['oil_temp' if p=='oil_cooler' else 'coolant_temp'],
                      np.sign(after[key]-before[key])*(1 if p=='thermostat' else -1),'deg C')
    elif p=='damper':
        # Low-speed force is proportional to piston speed before shim blow-off.
        yield compare(lambda car:max(np.diff(bump_trace(car,k,.016))/.02),
                      -np.sign(after['bump']-before['bump']),'m/s',True)
    elif p=='plug':
        # Heat range controls tip temperature and knock margin at high boost.
        # Use a hot knock-limited calibration in both runs.
        cfg={'map_ignition':8,'map_boost':1.3}
        ca,cb=Build(cfg),Build(cfg,{i:version})
        yield delta(name+' knock margin',chamber(ca,'engine_health'),chamber(cb,'engine_health'),
                    np.sign(after['heat']-before['heat']),'health',.00001,True)
    elif p=='shifter':
        def delay(car):
            w=car.world(34);steady(w,.5,gas=.4,gear=3)
            released=False
            for n in range(1,101):
                clutch=steady(w,.005,gas=.4,gear=4)['clutch']
                released |= clutch<.05
                if released and clutch>.1:
                    return n*.005
            raise ValueError('clutch never reapplied')
        yield match(name+' torque interruption',delay(b)-delay(STOCK),after['up']-before['up'],.011,'s')
    elif p=='tyre':
        yield compare(lambda car:grip(car,100),np.sign(after['mu']-before['mu']),'m/s²',True,.01)
    elif p=='bearing':
        # Coast at constant initial speed. A change in mass also changes deceleration.
        def loss(car):
            w=car.world(45);a=w.car_state(0);z=steady(w,1,gear=6)
            return .5*car.scale['mass']*(speed(a)**2-speed(z)**2)
        yield compare(loss,np.sign(after['drag']-before['drag']),'J coast loss',True)
    elif p in ('fuel_pump','fuel_filter','injector'):
        # Demand a high charge and limit fuel delivery. Compare mean longitudinal
        # gain with large injectors held constant except for the part under test.
        cfg={'map_boost':1.2,'map_tc':0}
        ca,cb=Build(cfg),Build(cfg,{i:version})
        yield delta(name+' full-load delivery',chamber(ca,'velocity')[2],chamber(cb,'velocity')[2],
                    np.sign(after['flow']-before['flow']),'m/s',.002,True)
    elif p in ('water_pump','oil_filter','intercooler','turbo'):
        if p=='turbo':
            yield compare(lambda car:steady(car.world(18),.3,gas=1,gear=4)['boost'],-np.sign(after['wheel']-before['wheel']),'Pa')
        elif p=='water_pump':
            yield compare(lambda car:steady(car.world(40),4,gas=1,gear=4)['coolant_temp'],
                          -np.sign(after['flow']-before['flow']),'deg C',True)
        elif p=='intercooler':
            yield compare(lambda car:chamber(car,'velocity')[2],np.sign(after['cool']-before['cool']),'m/s',True,.002)
        else:
            yield compare(lambda car:steady(car.world(40),4,gas=1,gear=4)['oil_temp'],
                          -np.sign(after['flow']-before['flow']),'deg C',True)
    elif p in ('piston','head_gasket','alternator'):
        key={'piston':'dome','head_gasket':'thick','alternator':'drag'}[p]
        sign=np.sign(after[key]-before[key])*(1 if p=='piston' else -1)
        yield compare(lambda car:chamber(car,'velocity','low')[2],sign,'m/s',True,.0001)
    elif p in ('crankshaft','flywheel','crank_pulley','clutch'):
        # A stationary car unloaded during the first instants of clutch take-up.
        yield compare(lambda car:steady(car.world(),.07,gas=1,gear=1)['rpm'],
                      -np.sign(after['inertia']-before['inertia']),'rpm',True,.3)
    elif p=='disc':
        # Initial cooling from 80 C into 20 C air; fractional cooling rate
        # proportional to swept faces and convection area / (mass * cp).
        def cooling(v):
            d=v['data'];return (d['radius']**2-.112**2)*d['area']/(v['mass']*d['heat'])
        yield compare(lambda car:brake_work(car,k,0,1),-np.sign(cooling(other)-cooling(base)),'deg C')
    elif p=='fuel_tank':
        a,z=Build({'fuel':90}),Build({'fuel':90},{i:version})
        yield match(name+' usable fuel',z.world().car_state(0)['fuel']-a.world().car_state(0)['fuel'],
                    .745*(after['size']-before['size']),.001,'kg')
    elif p=='bump_stop':
        yield compare(lambda car:max(bump_trace(car,k,.26)),-np.sign(after['rate']-before['rate']),'m',True,.0002)
    elif not dm:
        raise AssertionError(f'No functional measurement for equal-mass variant {name}')


def special():
    # Full-throttle air-charge test. Low-compression pistons and large injectors
    # keep the high-boost test away from knock and fuel-delivery clipping.
    parts={f'piston.{n}':'low' for n in range(1,9)}
    parts.update({f'injector.{n}':'large' for n in range(1,9)})
    tests=[]
    for boost in (.8,1.16):
        b=Build({'map_boost':boost,'map_ignition':-2,'map_tc':0},parts)
        def pull(v):
            w=b.world(v)
            steady(w,1.8,gas=1,gear=4)
            z=steady(w,.12,gas=1,gear=4)
            return z
        low,high=10.,60.
        for _ in range(16):
            v=.5*(low+high);a=pull(v)
            if a['rpm']<7250:low=v
            else:high=v
        tests.append((a['boost'],a['acceleration'][2],a['engine_health'],a['rpm'],a['fuel_burn']))
    matched=all(abs(t[3]-7250)<12 and t[2]>.995 for t in tests)
    yield check('boost above reference at WOT',matched and tests[1][1]>tests[0][1]+.05,
                f'{np.round(tests,4).tolist()} (Pa, m/s², health, rpm, kg/s)',
                'larger air charge raises acceleration at 7250 ± 12 rpm, no knock or fuel starvation')
    # Cone ramps and preload can be below breakaway on a dry symmetric road.
    # An ordinary open bevel differential has no friction plate preload path.
    for carrier in ('d4560','open'):
        a,z=[Build({'diff_preload':x,'map_tc':0},{'diff':carrier}) for x in (0.,1.2)]
        av,zv=split_mu(a),split_mu(z)
        if carrier=='open':
            yield match('open diff reacts to preload shims',zv-av,0.,.01,'rad/s split')
        else:
            yield delta('plate diff / preload on split friction',av,zv,-1,'rad/s split',.01,True)
    for a,z in (('d6060','d3060'),('d4560','d4530')):
        cars=[Build({'map_tc':0,'diff_preload':0},{'diff':c}) for c in (a,z)]
        yield delta('ramp '+a+' to '+z,*[split_mu(c,z!='d4530') for c in cars],-1,'rad/s split',.01,True)
    # The full piston area already includes both opposed banks. Independently
    # integrate wheel speed and pedal pressure to predict disc heating; matched
    # coast removes forced convection/radiation. Low torque keeps ABS inactive.
    for k in (0,2):
        b=STOCK
        c=CORNERS[k]; w=b.world(30); coast=b.world(30)
        m=VARIANT['disc.'+c,'steel']['mass']; d=VARIANT['disc.'+c,'steel']['data']
        pistons=VARIANT['caliper.'+c,PARTS['caliper.'+c]['default']]['data']['bores']
        area=2*sum(math.pi*x*x/4 for x in pistons)
        master='master_'+('front' if k==0 else 'rear')
        bore=VARIANT[master,PARTS[master]['default']]['data']['bore']
        share=.492+.022*ADJUST['balance_bar']['default'];force=800*5.2*(share if k==0 else 1-share)*area/(math.pi*bore*bore/4)
        work=0.
        for _ in range(60):
            a=steady(w,.005,brake=.10,gear=4)
            z=steady(coast,.005,gear=4)
            mu=np.interp(a['disc_temp'][k], [20,200,400,600,800],[.34,.44,.50,.49,.38])
            work+=.005*abs(a['spin_speed'][k])*a['brake']*force*(d['radius']-.028)*mu
        # All brake heat going into this disc is a strict upper bound.
        absorbed=(a['disc_temp'][k]-z['disc_temp'][k])*m*d['heat']
        yield check('brake heat bound '+c, absorbed<=1.09*work,f'{absorbed:.1f} J in disc',
                    f'<= {1.09*work:.1f} J, opposed pistons; 9% quadrature/thermal margin')
    # Correct the change in toe when changing negative camber using the threaded
    # tie rod. Estimate the correction from independent rigid geometry.
    cambers=[]; capacities=[]
    for turns in (1.,-3.,-8.75):
        cfg={}
        for k,c in enumerate(CORNERS[:2]):
            cfg.update({'length_upper_front.'+c:turns,'length_upper_rear.'+c:turns})
            ref=tilted_axis(k,0.,{})[1]
            tie='length_tie.'+c
            for _ in range(4):
                a=tilted_axis(k,0.,cfg)[1]
                at=cfg.get(tie, ADJUST[tie]['default'])
                t=tilted_axis(k,0.,{**cfg,tie:at+.1})[1]
                cfg[tie]=min(6,max(-9,at-.1*(a-ref)/(t-a)))
        car=Build(cfg);cambers.append(car.scale['camber_deg'][0]);capacities.append(grip(car,100))
    yield row('front camber / grip sweep','PASS' if capacities[1]>max(capacities[0],capacities[2])+.01 else 'OBS',
              f'{np.round(cambers,2)} deg -> {np.round(capacities,3)} m/s²',
              'interior optimum if sweep brackets optimum and front is limiting')
    # Same speed and roadwheel command. At a fixed speed a larger curvature
    # means less steering is required for the same lateral acceleration.
    def curve(b):
        a=steady(b.world(28),.72,.065,.28,gear=3)
        return abs(a['angular_velocity'][1])/speed(a)
    yield delta('rear bar / understeer',curve(Build(variants={'arb_rear':'soft'})),
                curve(Build(variants={'arb_rear':'stiff'})),1,'1/m',1e-5,True)


def wrench(f, target, reads=False):
    s=SCREWS[f]
    return next(t['id'] for t in sorted(TOOLS.values(),key=lambda t:t['maxTorque'])
                if (not reads or t['reads']) and s['size'] in t['sizes'] and s['head'] in t['heads']
                and t['maxTorque']>=target)


def tighten(a, f, torque, seat=False):
    s=SCREWS[f]
    fits=[t for t in TOOLS.values() if s['size'] in t['sizes'] and s['head'] in t['heads']]
    a.act(dict(op='turn',id=f,tool=max(fits,key=lambda t:t['maxTorque'])['id'],turns=-100))
    if torque:
        if seat and torque>1:
            a.act(dict(op='torque',id=f,tool=wrench(f,1,True),target=1.))
        a.act(dict(op='torque',id=f,tool=wrench(f,torque,True),target=torque))
    else:
        a.act(dict(op='remove',id=f))


def mating(f):
    s=SCREWS[f]
    return [g for g,t in SCREWS.items() if (t['part'],t['onto'],t['joint'])==(s['part'],s['onto'],s['joint'])]


def family(label):
    f=FAMILIES[label];s=SCREWS[f];group=mating(f);j=s['joint']
    d=s['diameter']*.001;p=s['pitch']*.001
    arm=p/(2*math.pi)+.12*((d-.64952*p)/(2*math.cos(math.pi/6))+.65*d)
    own=garage.spread_of(0)[garage.SPOT[f]];yield_t=s['yield']*arm/own;break_t=arm*s['ultimate']/own      # with the friction of this very screw
    # Also check the public torque operation directly from an unseated thread.
    empty=garage.Assembly()
    target=1.04*break_t
    tighten(empty,f,target)
    q=empty.state()['screws'][f]
    yield check(label+' overtorque from fully backed out',q[3]==0 and q[1]==0,
                f'{q[0]:.3f} turns, {q[1]:.0f} N, condition {q[3]:.3f}',
                'reach seat, yield, fracture before unattainable torque')
    levels=[1.,.3*s['torque'],s['torque'],1.02*yield_t,1.04*break_t]
    samples=[]
    for t in levels:
        owner=garage.Assembly()
        for g in group:
            tighten(owner,g,min(t,1.))
            if t>1:owner.act(dict(op='torque',id=g,tool=wrench(g,t,True),target=t))
        for g in 4*group if s['part'].startswith('head_bolts') and 1<t<=s['torque'] else ():      # rounds: they share a gasket and let each other go
            owner.act(dict(op='torque',id=g,tool=wrench(g,t,True),target=t))
        state=owner.state()['screws'][f]
        joint=owner.installed_joint(j)
        F=owner.friction(j)
        driver=Build(owner=owner)
        # Drive the native bench even with open joints to observe the mechanical
        # response. The separate interlock test exercises race admission.
        w=driver.world(38)
        a=steady(w,.4,.06,.65,gear=4)
        z=steady(w,.5,-.05,.05,.45,4)
        loads=w.car_joints(0)
        idx=garage.JOINTS.index(j)
        samples.append((state,joint,F,a,z,loads[idx]))
    for n,(t,data) in enumerate(zip(levels,samples)):
        ss,joint,F,*_=data
        goal=t/arm
        if n<3:
            yield match(f'{label} {t:.2f} Nm clamp',ss[1],goal,max(.2,.001*goal),'N')
        else:
            yield check(f'{label} {t:.2f} Nm yield',ss[3]<1 if n==3 else ss[1]==0 and ss[3]==0,
                        f'clamp {ss[1]:.0f} N condition {ss[3]:.4f}', 'permanent stretch' if n==3 else 'fracture, zero clamp')
    loose,_,right,_,broken=samples
    if loose[2]>1e20:                    # no joint of the running gear: it hangs on its screws like any other part, see test_careless.py
        return
    yield check(label+' clamp coupling',loose[1][0]<right[1][0] and loose[2]<right[2],
                f'factor {loose[1][0]:.4g}/{right[1][0]:.4g}, slip onset {loose[2]:.0f}/{right[2]:.0f} N',
                'finger tight has lower stiffness and friction threshold; its faces touch, so no clearance')
    # Excite at an identical transverse load between slip onset of the two
    # assemblies. Repeat the actual wear call, rather than injecting a clamp loss.
    after=[]
    peak=(loose[2]+right[2])/2
    for t in (levels[0],levels[2]):
        a=garage.Assembly()
        for g in group:tighten(a,g,t)
        initial=a.state()['screws'][f][0]
        Rig(a).work({j:(peak,.0005*(peak>a.friction(j)),0.,0.,0.,peak)},10.)      # its faces slide where the load beats their friction
        after.append(initial-a.state()['screws'][f][0])
    held=s['lock'] not in ('none','spring')      # nylon ring, adhesive, wire: they hold a screw with little clamp
    yield check(label+' transverse shaking',(after[0]<.02 if held else after[0]>1e-3) and after[1]<1e-4,
                f'{after[0]:.6g}/{after[1]:.6g} turns lost at {peak:.0f} N','a loose one backs off unless it has a lock, nominal holds')
    if label in ('caliper','head','steering','subframe'):
        yield check(label+' working joint reaction',right[5][0]>1,
                    f'{right[5][0]:.4g} N peak at nominal torque during steering, combustion and braking',
                    'nonzero transmitted load (>1 N)')
    # Pure axial separating load below lift-off. No transverse motion and zero
    # supplied slip. With a 0.20 bolt/joint stiffness fraction, the mating faces
    # retain F0 - 0.8 P/n per screw. A static elastic cycle cannot unwind the nut.
    nominal=right[0][1]
    axial=.7*nominal*len(group)
    a=garage.Assembly()
    baseline=a.state()['screws'][f]
    r=Rig(a)
    for _ in range(50):
        r.work({j:(axial,0.,0.,0.,axial,0.)},1.);r.work({},1.)
    final=a.state()['screws'][f]
    yield check(label+' axial cycling without transverse slip',abs(final[0]-baseline[0])<.00011,
                f'{baseline[0]-final[0]:.5f} turns lost, preload {nominal:.0f} N, axial peak/group {axial:.0f} N',
                'zero back-off; faces retain 44% of initial clamp or more')
    # Damage inputs encode peak, slip and separation. Record the permanent
    # condition separately from loss of turns. This exposes the scope of the model.
    a=garage.Assembly()
    r=Rig(a)
    for _ in range(10):
        r.work({j:(.8*right[2],0.,0.,0.,0.,.8*right[2])},1.);r.work({},1.)
    a.damage({})
    yield row(label+' cyclic exposure','OBS',f"10 pulses, no imposed slip, remaining condition {a.state()['screws'][f][3]:.5f}",
              'fatigue life requires alternating bolt stress, cycle count and S-N data')
    # Longitudinal dynamics, steering response, corner load and drag, plus actual
    # local force and movement, for the same driver sequence at three torques.
    def signature(e):
        a,z=e[3:5]
        return [speed(a),speed(z),z['angular_velocity'][1],z['load'][0],z['engine_health'],z['separated']]
    signatures=[np.round(signature(x),5).tolist() for x in (loose,right,broken)]
    yield row(label+' driver response','OBS',f'{signatures} joint peaks N {[(round(x[5][0])) for x in (loose,right,broken)]}',
              'finger/nominal/fractured: pull and brake speeds m/s, yaw rad/s, FL N, health, separated count')


def stop_reasons(owner,**installed):
    ins=owner.inspect(**installed)
    return ins['ready'],[q['text'] for q in ins['problems'] if q['level']=='stop' and q['text'].strip()]


def impossible(case):
    a=garage.Assembly()
    if case=='empty tank':
        a.act(dict(op='service',scope=[],adjusters={'fuel':0}))
    elif case=='no attached powertrain':
        for i in ('engine_mount.1','engine_mount.2','engine_mount.3','engine_mount.4'):
            for f in PARTS[i]['fasteners']:tighten(a,f,0)
    elif case=='four missing tyres':
        for c in CORNERS:
            i='tyre.'+c
            for f in PARTS[i]['fasteners']:tighten(a,f,0)
            a.act(dict(op='remove',id=i))
    else:
        for f in case.split('+'):
            for g in mating(f):tighten(a,g,0)
    ok,reasons=stop_reasons(a)
    yield check('start interlock '+case,not ok and bool(reasons),str(reasons) if reasons else 'ready='+str(ok),
                'refuse impossible race start with a reason')


def energies(s,a):
    """Conservative stock-on-level-ground energy screen from observable stores.
    Shell velocity is public. Other translations are initially the spawn speed.
    Omit hidden/detached final bodies from the lower bound. Use zero potential
    datum below the surface; account for the test car's available drop separately.
    """
    rest=s['mass'][0]+a['fuel']+s['driver_mass'][0]+sum(s['link_mass'])+sum(s['wheel_mass'])+sum(s['upright_mass'])
    shell=s['mass'][0]+a['fuel']+s['driver_mass'][0]-s['engine_mass'][0]+.5*sum(s['link_mass'])
    wheel=.5*np.dot(s['wheel_spin_inertia'],np.square(a['spin_speed']))
    motor=.5*s['crank_inertia'][0]*(a['rpm']*math.pi/30)**2
    stores=wheel+motor+a['elastic_energy_j']
    lower=.5*shell*speed(a)**2+stores+a['contact_heat_j']+sum(a['crush_energy_j'])
    output=.5*max(.05,s['gear_inertia'][0]*s['final'][0]**2)*max(abs(x) for x in a['spin_speed'])**2
    upper=.5*rest*speed(a)**2+stores+output+rest*9.81*.65
    return lower,upper


def coast_energy(s,a):
    # For the straight, intact unpowered segment only: common translational
    # speed, crank and four wheel speeds, body rotation, spring stores and
    # chassis height (the constant datum cancels). The shaft is near synchronous.
    mass=s['mass'][0]+s['driver_mass'][0]+a['fuel']+sum(s['link_mass'])+sum(s['upright_mass'])+sum(s['wheel_mass'])
    omega=np.asarray(a['angular_velocity'])
    xx,yy,zz,xy,yz,zx=s['inertia']
    inertia=[[xx,xy,zx],[xy,yy,yz],[zx,yz,zz]]
    rotor=.5*np.dot(s['wheel_spin_inertia'],np.square(a['spin_speed']))
    output=.5*s['gear_inertia'][0]*(s['final'][0]*np.mean(a['spin_speed'][2:]))**2
    return (.5*mass*speed(a)**2+mass*9.81*a['position'][1]+.5*omega@inertia@omega+
            rotor+output+.5*s['crank_inertia'][0]*(a['rpm']*math.pi/30)**2+a['elastic_energy_j'])


PREPARED={}


def assemble_batch(start,count,seed):
    candidates=[i for i,p in PARTS.items() if len(p['variants'])>1]
    screws=list(SCREWS)
    for ix in range(start,start+count):
        # Four independent screw jobs on each parts/settings selection make
        # torque effects distinguishable from hardware changes. Each sibling
        # has its own screws, missing fastener(s), driver and gate inspection.
        if ix==start or ix%4==0:
            hardware=random.Random((seed+ix//4)*37)
            settings={}
            for i in hardware.sample(list(ADJUST),hardware.randint(4,14)):
                d=ADJUST[i]
                v=d['min']+d['step']*hardware.randint(0,round((d['max']-d['min'])/d['step']))
                settings[i]=min(d['max'],v)
            variants={i:hardware.choice([v['id'] for v in PARTS[i]['variants'] if v['id']!=PARTS[i]['default']])
                      for i in hardware.sample(candidates,hardware.randint(2,7))}
            saved=Build(settings,variants).owner.save()
            initial_speed=hardware.uniform(4,65)
        rng=random.Random(seed+ix)
        b=Build(owner=garage.Assembly(saved))
        # Always change at least one screw, even if all extra targets happen
        # to be the factory torque. All values are reachable by a fitting tool.
        for n,f in enumerate(rng.sample(screws,rng.randint(2,5))):
            s=SCREWS[f];t=s['torque']
            limit=max(tool['maxTorque'] for tool in TOOLS.values() if tool['reads']
                      and s['size'] in tool['sizes'] and s['head'] in tool['heads'])
            t=0 if n==0 and ix%3==0 else rng.choice([.015*t,.35*t,.83*t,min(1.55*t,limit)])
            tighten(b.owner,f,t,seat=True)
        yield ix,b,rng,initial_speed,stop_reasons(b.owner,spec=b.spec,joints=b.fitted)


def preinspect(args):
    # Python-only garage inspections can run while the parent compiles C++.
    return [(i,b.owner.save(),rng.getstate(),v,admission)
            for i,b,rng,v,admission in assemble_batch(*args)]


def candidates_for(start,count,seed):
    if start not in PREPARED:
        yield from assemble_batch(start,count,seed)
        return
    for i,save,state,v,admission in PREPARED[start]:
        rng=random.Random()
        rng.setstate(state)
        yield i,Build(owner=garage.Assembly(save)),rng,v,admission


def fuzz(start,count,seed):
    fleet=0; stopped=0; passive=0; failed=[]; min_margin=math.inf
    unfuelled=0; max_coast_gain=None; refusals={}

    for ix,b,rng,initial_speed,(ready,reasons) in candidates_for(start,count,seed):
        if not ready:
            stopped+=1
            reason=' / '.join(reasons)
            refusals[reason]=1+refusals.get(reason,0)
            if not reasons:failed.append((ix,'refusal without a reason'))
            continue
        # Physical necessities independent of the garage's vital-part list.
        j=b.owner
        disconnected=any(j.joint(g)[3]==0 for g in ('rack.0','column.0','subframe.0','subframe.1'))
        no_motor=all(j.joint('engine_mount.'+str(k))[3]==0 for k in range(4))
        no_heads=all(j.joint('head.'+str(k))[3]==0 for k in range(2))
        if disconnected or no_motor or no_heads or b.spec['fuel'][0]==0:
            failed.append((ix,'race gate admitted unconnected structure, steering, engine or empty fuel tank'))
            continue
        try:
            w=b.world(initial_speed)
        except ValueError as e:
            failed.append((ix,f'garage accepted, spawn rejected: {e}'))
            continue
        fleet+=1
        if ix%16==0:
            # Tow-release bench companion. Drain the tank with the workshop
            # fill adjuster; race admission was tested separately on the owner.
            empty=Build({'fuel':0},owner=garage.Assembly(b.owner.save()))
            tow=empty.world(initial_speed)
            first=tow.car_state(0);last=steady(tow,.5,gear=int(first['gear']))
            if last['fuel']!=0 or last['fuel_burn']!=0:
                failed.append((ix,'empty-tank coast received fuel'))
            if last['separated']==0:
                e0=coast_energy(empty.spec,first)
                gain=coast_energy(empty.spec,last)-e0
                unfuelled+=1
                max_coast_gain=gain if max_coast_gain is None else max(max_coast_gain,gain)
                if gain>500+.005*e0:failed.append((ix,f'empty-tank mechanical increase {gain:.0f} J'))
        b.owner.board(w,0)
        a=w.car_state(0)
        fuel=a['fuel']
        _,budget=energies(b.spec,a)
        coast=ix%5==0
        passive+=coast
        # 5 independent control samples, 2.5 s total. Read all joint loads,
        # propagate actual per-stint wear once, and recheck every exposed scalar.
        prev=a
        for tick in range(5):
            control=(rng.uniform(-.20,.20),0 if coast else rng.random(),rng.random()**3,rng.randrange(8))
            if coast and tick==0:
                # No pedal, shifts or steering work. Locked-speed changes in
                # inaccessible components limit this tighter resolved-energy test.
                control=(0.,0.,0.,int(a['gear']))
            a=steady(w,.5,*control)
            if coast and tick==0 and a['separated']==prev['separated']==0 and abs(a['fuel']-prev['fuel'])<1e-9:
                e0=coast_energy(b.spec,prev)
                gain=coast_energy(b.spec,a)-e0
                unfuelled+=1
                max_coast_gain=gain if max_coast_gain is None else max(max_coast_gain,gain)
                if gain>500+.005*e0:
                    failed.append((ix,f'fuel-free coast resolved mechanical energy gain {gain:.0f} J'))

            loads=w.car_joints(0)
            if not (all(np.isfinite(np.asarray(x)).all() for x in a.values()) and np.isfinite(loads).all()):
                failed.append((ix,'nonfinite state or joint loads'))
                break
            b.owner.take(w,0)      # what the engine has done to the screws, also when a part came off
            lower,_=energies(b.spec,a)
            margin=budget+(fuel-a['fuel'])*44e6-lower
            min_margin=min(min_margin,margin)
            if margin < -50 or a['fuel'] > prev['fuel']+1e-10:
                failed.append((ix,f'energy margin {margin:.1f} J, fuel delta {a["fuel"]-prev["fuel"]:.8f} kg'))
                break
            prev=a
    return dict(start=start,driven=fleet,stopped=stopped,passive=passive,errors=failed,margin=min_margin,
                unfuelled=unfuelled,max_coast_gain=max_coast_gain,refusals=refusals)


def acceleration(b):
    w=b.world()
    v=t=0.; crossing={}
    for _ in range(200):
        z=speed(steady(w,.15,gas=1))
        for target in (100,200):
            if v <target/3.6<=z and target not in crossing:
                crossing[target]=t+.15*(target/3.6-v)/(z-v)
        if 200 in crossing:break
        t+=.15;v=z
    return crossing


def stopping(b):
    w=b.world(200/3.6)
    x=w.car_state(0)['position']
    d=0.
    for _ in range(160):
        a=steady(w,.05,brake=1)
        y=a['position'];d+=math.hypot(y[0]-x[0],y[2]-x[2]);x=y
        if speed(a)<.10:return d
    raise ValueError('did not stop in 8 s from 200 km/h')


def terminal(b):
    w=b.world(82.)
    old=speed(steady(w,15,gas=1,gear=7))
    for _ in range(14):
        a=steady(w,5,gas=1,gear=7)
        v=speed(a);dv=(v-old)/5
        if abs(dv)<.025:return v*3.6,dv
        old=v
    return v*3.6,dv


def consumption(b):
    # Same prescribed distance and speed, alternating left/right roadwheel
    # input. Close the loop with feedback on speed; interpolate final segment.
    w=b.world(30);a=w.car_state(0)
    fuel=a['fuel'];distance=0.;wear=np.mean(a['wear']);v0=speed(a);integral=.32
    for n in range(140):
        e=30-speed(a);integral=np.clip(integral+.06*e,0,1)
        steer=.035*math.sin(n*.21)
        z=steady(w,.20,steer,np.clip(integral+.20*e,0,1),np.clip(-.06*e,0,.4),4)
        ds=.1*(speed(a)+speed(z))
        if distance+ds>=500:
            f=(500-distance)/ds
            burn=fuel-(a['fuel']+f*(z['fuel']-a['fuel']))
            abrasion=np.mean(a['wear'])+f*(np.mean(z['wear'])-np.mean(a['wear']))-wear
            return burn*2000,abrasion*2000,speed(z)-v0
        distance+=ds;a=z
    raise ValueError('did not complete 500 m duty cycle')


# Discrete mechanical choices, same tyre compound at all four corners. Each
# mutation is installed by the workshop. Two generations, with nearest-parent
# controlled mutations and Pareto selection in the second generation.
GENES={'wing_angle':(2,8,16),'map_boost':(.6,.8,1.16),'map_mixture':(.80,.86,.98),
       'diff_preload':(.1,.4,1.),'crown_wheel':('f457','f514','f571'),
       'tyre':('hard','medium','soft'),'battery':('lithium','lead'),
       'seats':('shells','leather'),'arb_rear':('soft','standard','stiff'),
       'gear_case':('magnesium','alloy')}
BASE=(8,.8,.86,.4,'f514','medium','lead','leather','standard','alloy')
METRICS=('0–200 s','200–0 m','grip100 m/s²','grip250 m/s²','top km/h','fuel g/km','wear ppm/km')
# Test resolution, not a claim about human perception. The cycle metrics use
# fractions of total tread volume. 1 ppm/km = 1e-6 of the initial tread per km.
TOL=np.array([.035,.30,.04,.06,1.5,.40,2.])
MINIMISE=np.array([1.,1.,-1.,-1.,-1.,1.,1.])


def objective(genome):
    settings={};parts={}
    for k,v in zip(GENES,genome):
        if k in ADJUST:settings[k]=v
        elif k=='tyre':parts.update(grouped(k,v))
        else:parts[k]=v
    b=Build(settings,parts)
    times=acceleration(b);top,slope=terminal(b);fuel,wear,err=consumption(b)
    # Censored 0-200 and unconverged terminal speed are excluded from dominance.
    values=[times.get(200),stopping(b),grip(b,100),grip(b,250),top if abs(slope)<.025 else None,fuel,wear*1000]
    return dict(genes=genome,values=values,to100=times.get(100),terminal=top,slope=slope,cycle_error=err)


def dominates(a,b):
    if None in a['values'] or None in b['values']:return False
    d=(np.array(b['values'])-a['values'])*MINIMISE
    return bool(np.all(d>=-TOL) and np.any(d>TOL))


def front(pop):
    return [i for i,a in enumerate(pop) if None not in a['values'] and
            not any(dominates(b,a) for b in pop)]


def gen1(rng):
    out=[BASE]
    for j in (0,1,2,4,5,6,7,9):
        x=list(BASE);x[j]=next(g for g in GENES[list(GENES)[j]] if g!=x[j]);out.append(tuple(x))
    out.append(tuple(v if i!=1 else 1.16 for i,v in enumerate(BASE)))
    for _ in range(4):
        out.append(tuple(rng.choice(vals) for vals in GENES.values()))
    return out


def gen2(initial,rng):
    selected=front(initial)
    if not selected: # Censored cars still provide usable 0-100 and grip data.
        selected=sorted(range(len(initial)),key=lambda i:initial[i]['to100'] or 31)[:3]
    seen={tuple(a['genes']) for a in initial}
    result=[]
    while len(result)<8:
        g=list(initial[rng.choice(selected)]['genes'])
        for j in rng.sample(range(len(g)),rng.randint(1,3)):
            g[j]=rng.choice(list(GENES.values())[j])
        if tuple(g) not in seen:seen.add(tuple(g));result.append(tuple(g))
    return result


def run_task(task):
    group,arg=task
    try:
        if group=='fuzz':return group,fuzz(*arg)
        if group=='opt':return group,objective(arg)
        fn=dict(adjust=adjust,part=part,screw=family,interlock=impossible,special=special)[group]
        return 'rows',list(fn(*arg))
    except Exception:
        return 'rows',[row(f'{group} {arg}','ERROR',traceback.format_exc().strip().splitlines()[-1],
                           'protocol completes')]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game',type=Path,default=HERE)
    parser.add_argument('--jobs',type=int,choices=range(1,9),default=8,help='total test processes including caller')
    parser.add_argument('--builds',type=int,default=2112,help='random garage builds to inspect and drive')
    parser.add_argument('--seed',type=int,default=41927)
    parser.add_argument('--section',choices=('hardware','builds'),help='run hardware comparisons or all random builds')
    parser.add_argument('--only',choices=('adjust','part','screw','interlock','special','fuzz','opt'))
    parser.add_argument('--json',type=Path,help='optional detailed results')
    args=parser.parse_args()
    if args.builds<=0:parser.error('positive --builds required')
    started=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='garage-accept-') as scratch:
        root=Path(scratch);src=args.game.resolve()
        if (src/'loop_transformer/assembly.py').exists():src=src/'loop_transformer'
        digest=snapshot(src,root)
        cached=any((root/'engine/.cache/engine').glob('engine-*'))
        if not cached and args.only in (None,'fuzz') and args.jobs>=4:
            initialise(root,native=False)
            with ProcessPoolExecutor(max_workers=min(4,args.jobs-3),mp_context=multiprocessing.get_context('fork')) as mechanics:
                batches=[(i,min(16,args.builds-i),args.seed) for i in range(0,min(1024,args.builds),16)]
                done=[mechanics.submit(preinspect,batch) for batch in batches]
                initialise(root)
                for batch,future in zip(batches,done):PREPARED[batch[0]]=future.result()
        else:
            initialise(root)
        print(f'Snapshot {digest} | {len(ADJUST)} adjusters, {len(list(part_cases()))} distinct variant comparisons | {args.jobs} processes | RNG {args.seed}',flush=True)
        rng=random.Random(args.seed)
        tasks=[('adjust',(i,)) for i in ADJUST]
        choices=list(part_cases())
        tasks.extend(('part',pair) for pair in choices)
        tasks.extend(('screw',(i,)) for i in FAMILIES)
        tasks.extend(('interlock',(i,)) for i in ('empty tank','four missing tyres','rim.fl.s1','rack.s1','damper.fl.upper',
                     'subframe_front.s1','lower_front.fl.inner','head.l.s1+head.r.s1','no attached powertrain'))
        tasks.append(('special',()))
        # Keep completion order deterministic and interleave longer jobs among
        # the short benches. A dead native worker raises BrokenProcessPool.
        tasks.extend(('fuzz',(i,min(16,args.builds-i),args.seed)) for i in range(0,args.builds,16))
        if args.only:tasks=[t for t in tasks if t[0]==args.only]
        rng.shuffle(tasks)
        if args.section:tasks=[t for t in tasks if (t[0]=='fuzz')==(args.section=='builds')]
        first=gen1(rng) if args.only in (None,'opt') and args.section!='builds' else []
        rows=[];pop=[];ext=[]
        def collect(result):
            typ,v=result
            if typ=='fuzz':ext.append(v)
            elif typ=='opt':pop.append(v)
            else:rows.extend(v)
        if args.jobs==1:
            for g in first:collect(run_task(('opt',g)))
            second=gen2(pop,rng) if pop else []
            for task in tasks+[('opt',g) for g in second]:collect(run_task(task))
        else:
            with ProcessPoolExecutor(max_workers=args.jobs-1,mp_context=multiprocessing.get_context('fork')) as pool:
                first_futures=[pool.submit(run_task,('opt',g)) for g in first]
                own=[t for j,t in enumerate(tasks) if j%args.jobs==0]
                rest=[pool.submit(run_task,t) for j,t in enumerate(tasks) if j%args.jobs!=0]
                for task in own:collect(run_task(task))
                for f in first_futures:collect(f.result())
                second=gen2(pop,rng) if pop else []
                more=[pool.submit(run_task,('opt',g)) for g in second[1:]]
                if second:collect(run_task(('opt',second[0])))
                for f in rest+more:collect(f.result())
        if ext:
            n=sum(e['driven'] for e in ext); refused=sum(e['stopped'] for e in ext)
            failures=[x for e in ext for x in e['errors']]
            rows.append(check('random garage builds',not failures and n+refused==args.builds,
                              f'{n} driven × 2.5 s, {refused} refusals, {sum(e["passive"] for e in ext)} closed-pedal, minimum energy margin {min(e["margin"] for e in ext):.1f} J, {len(failures)} errors',
                              'every seed driven or refused with reason, finite states, fuel and mechanical energy bound'))
            num=sum(e['unfuelled'] for e in ext)
            max_gain=max((e['max_coast_gain'] for e in ext if e['max_coast_gain'] is not None),default=None)
            if args.builds>=32:
                rows.append(check('fuel-free coast coverage',num>0,f'{num} zero-burn half-seconds, largest energy delta {max_gain} J',
                                  'at least one closed-power coast, with measured fuel unchanged to 1 microgram'))
            rows.extend(row(f'fuzz seed {args.seed+i}','FAIL',msg,'finite physically admissible run') for i,msg in failures)
        for n,o in enumerate(pop):
            changes={k:v for k,v,v0 in zip(GENES,o['genes'],BASE) if v!=v0}
            rows.append(row(f'P{n:02d}', 'OBS',f'{changes or "standard"} -> '+str([round(float(v),4) if v is not None else None for v in o['values']]),
                            ', '.join(METRICS)+f'; terminal slope {o["slope"]:.4f} m/s²'))
        if pop:
            best=front(pop);dominant=[i for i in range(len(pop)) if all(i==j or dominates(pop[i],b) for j,b in enumerate(pop))]
            for n,o in enumerate(pop[1:],1):
                if sum(x!=y for x,y in zip(o['genes'],BASE))==1 and dominates(o,pop[0]):
                    knob=next(k for k,x,y in zip(GENES,o['genes'],BASE) if x!=y)
                    rows.append(row('single-change gain '+knob,'OBS',f'P{n:02d} dominates P00',
                                    'improves at least one objective with all others within resolution'))
            rows.append(row('Pareto search','OBS',f'front {best}, dominates every other sampled build {dominant}',
                            'compare seven measured objectives within stated resolution'))
            if len(pop)>=5 and tuple(pop[4]['genes'])==tuple(list(BASE[:4])+['f457']+list(BASE[5:])):
                rows.append(delta('shorter final drive / 0–100',pop[4]['to100'],pop[0]['to100'],-1,'s',.035,True))
                rows.append(delta('shorter final drive / top speed',pop[4]['terminal'],pop[0]['terminal'],-1,'km/h',.35,True))
        rows.sort(key=lambda r:r['name'])
        for r in rows:print(f"{r['status']:5} {r['name']} | {r['measured']} | {r['expected']}")
        counts={k:sum(r['status']==k for r in rows) for k in ('PASS','FAIL','OBS','ERROR')}
        elapsed=time.monotonic()-started
        print(f'{counts} in {elapsed:.2f} s')
        if args.json:
            args.json.write_text(json.dumps(dict(snapshot=digest,elapsed=elapsed,seed=args.seed,rows=rows,
                                                objectives=pop,genes=list(GENES),metrics=METRICS,
                                                tolerances=TOL.tolist(),random_batches=sorted(ext,key=lambda batch:batch['start'])),indent=2,allow_nan=False))
        return int(counts['FAIL']+counts['ERROR']>0)


if __name__=='__main__':
    sys.exit(main())
