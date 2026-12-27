"""Driving measurements against the public engine API. Run directly; --game selects the assembly checkout.

Typical response limits depend on the vehicle, control system, tyres and surface. Where no
matched measurement exists, report a value. Pass/fail rows check the validity of the manoeuvre.
"""
import argparse
import importlib.util
import math
from pathlib import Path
import sys
import tempfile
import time
import traceback

if __package__:
    from . import test_engine as test
else:
    import test_engine as test
# The shared runner sets a single BLAS thread before importing numpy.
import numpy as np

G=test.G
DT=.005
context='no matched published interval'


def measure(name,value):
    return test.observation(name,value,context)


def vehicle(build,speed,track=None,station=0.,offset=0.):
    spec,joints=build
    w=test.api.World(track)
    w.car_add(spec,s=station,y=offset,speed=speed)
    for joint,setting in joints.items():
        name,i=joint.rsplit('.',1)
        w.car_joint(0,(name,int(i)),setting)
    return w


def az(a):
    return -a['angular_velocity'][1]  # right-positive yaw rate in body axes


def throttle(speed,target):
    return float(np.clip(.15+.23*(target-speed),0.,1.))


def trace(w,seconds,controls,dt=DT):
    states=[w.car_state(0)]
    for k in range(round(seconds/dt)):
        u=controls(states[-1],k*dt) if callable(controls) else controls
        w.car_input(0,u)
        w.world_step(dt)
        states.append(w.car_state(0))
    return states


def time_to(y,level,dt):
    """First upward threshold crossing with linear interpolation."""
    for i,(a,b) in enumerate(zip(y,y[1:])):
        if a<=level<=b and b>a:
            return (i+(level-a)/(b-a))*dt
    return math.nan


def steering(build):
    s=build[0]
    wb=s['wheel_pos'][2]-s['wheel_pos'][8]
    for kmh in (80,130):
        v=kmh/3.6
        w=vehicle(build,v)
        trace(w,.6,lambda a,t:[0,throttle(a['velocity'][2],v),0,3])
        steer=wb*.30*G/v**2  # nominal 0.3 g with neutral kinematic steering
        rows=trace(w,2.0,lambda a,t:[steer,throttle(a['velocity'][2],v),0,3])
        r=np.array([az(a) for a in rows])
        response=r-r[0]
        end=np.mean(response[-60:])
        t10=time_to(response,.1*end,DT)
        t90=time_to(response,.9*end,DT)
        spread=np.ptp(response[-60:])/max(abs(end),1e-12)
        yield test.result(f'{kmh} km/h step response resolved',end>0 and np.isfinite(t10+t90) and spread<.1,
                          f'steady yaw={math.degrees(end):.2f}°/s, final 300 ms spread={spread:.1%}',
                          'right yaw response with 10% and 90% crossings and a settled plateau (spread <10%)')
        yield measure(f'{kmh} km/h step steer',f'input {math.degrees(steer):.3f}°, t10={1000*t10:.1f} ms, '
                      f't10–90={1000*(t90-t10):.1f} ms, overshoot={100*(max(response)/end-1):.1f}%')
    # SAE J266 steady-state definition: delta minus geometric steer versus lateral g.
    # Independent runs avoid carrying a thermal or lateral transient between points.
    ay=[]; excess=[]
    v=24.
    for g in (.12,.24,.36,.48):
        w=vehicle(build,v)
        steer=wb*g*G/v**2
        rows=trace(w,3.,lambda a,t:[steer,throttle(a['velocity'][2],v),0,3],.02)[-25:]
        lateral=np.mean([-a['acceleration'][0]/G for a in rows])
        curvature=np.mean([az(a)/np.linalg.norm(np.array(a['velocity'])[[0,2]]) for a in rows])
        ay.append(lateral)
        excess.append(math.degrees(np.mean([a['steering'] for a in rows])-math.atan(wb*curvature)))
    if np.ptp(ay)<.03: raise ValueError('insufficient achieved lateral-g range for a gradient')
    gradient,intercept=np.polyfit(ay,excess,1)
    yield measure('understeer gradient',f'{gradient:+.3f} road-wheel deg/g over {min(ay):.3f}–{max(ay):.3f} g, '
                  f'fit intercept {intercept:+.3f}°')


def tracking(build):
    for kmh in (100,250):
        v=kmh/3.6
        w=vehicle(build,v)
        controls=lambda a,t:[0,throttle(a['velocity'][2],v),0]
        if kmh==100: trace(w,.5,controls,.01)
        start=w.car_state(0)
        if kmh==250:
            pos=trace(w,.12,lambda a,t:[math.radians(.3),throttle(a['velocity'][2],v),0])
            end=trace(w,2.,controls)
            peak=max(abs(math.degrees(az(a))) for a in pos+end)
            yield measure('250 km/h on-centre release',f'actual entry {start["velocity"][2]*3.6:.1f} km/h, '
                          f'0.3° input for 120 ms, peak yaw {peak:.3f}°/s, residual after 2 s '
                          f'{math.degrees(az(end[-1])):+.3f}°/s, sideslip {math.degrees(test.beta(end[-1])):+.3f}°')
        else:
            end=trace(w,8.,controls,.02)
            R=test.vector(start['quaternion'])
            displacement=R.T@(np.array(end[-1]['position'])-start['position'])
            heading=test.vector(end[-1]['quaternion'])[:,2]
            heading=R.T@heading
            yield measure('hands-off straight tracking',f'8 s, {displacement[2]:.1f} m forward, '
                          f'{displacement[0]:+.3f} m left, heading drift {math.degrees(math.atan2(heading[0],heading[2])):+.3f}°')


def rotation(build):
    v=22.; steer=.055
    w=vehicle(build,v)
    trace(w,2.,lambda a,t:[steer,throttle(a['velocity'][2],v),0,2])
    # Invert the pedal map so the comparison maintains the actual pre-lift
    # throttle even on builds with a nonlinear pedal map.
    initial=w.car_state(0)
    gas=float(np.interp(initial['throttle'],build[0]['throttle_map'],[0,.25,.5,.75,1.]))
    def summarize(states):
        return np.mean([[math.degrees(az(a)),math.degrees(test.beta(a)),
                         np.mean(a['slip_ratio'][2:]),a['velocity'][2]] for a in states],axis=0)
    baseline=summarize(trace(w.world_copy(),.8,[steer,gas,0,2])[-60:])
    for name,pedal in [('lift-off',0.),('power',1.)]:
        branch=trace(w.world_copy(),.8,[steer,pedal,0,2])
        delta=summarize(branch[-60:])-baseline
        yield measure(name+' oversteer response',f'vs maintenance pedal {gas:.2f}, Δyaw={delta[0]:+.2f}°/s, '
                      f'Δsideslip={delta[1]:+.2f}°, Δrear slip={delta[2]:+.3f}, Δspeed={delta[3]:+.2f} m/s')
    approach=vehicle(build,27.)
    trace(approach,.45,[0,0,.3,3])
    samples=[]
    for trail in (False,True):
        rows=trace(approach.world_copy(),1.,lambda a,t:[.055*min(1,t/.20),0,
                   .30*max(0,1-t/.8) if trail else 0,3])
        samples.append([sum(az(a) for a in rows[1:])*DT,rows[-1]['velocity'][2],
                        np.mean([sum(a['load'][:2])/max(1,sum(a['load'])) for a in rows[:80]])])
    a,b=np.array(samples)
    yield measure('trail braking rotation',f'1 s yaw angle release/trail {math.degrees(a[0]):.2f}/{math.degrees(b[0]):.2f}°, '
                  f'exit speed {a[1]:.2f}/{b[1]:.2f} m/s, early front load share {a[2]:.3f}/{b[2]:.3f}')


def brakes(build):
    w=vehicle(build,100/3.6)
    values=[]
    for pedal in (0,.10,.25,.50,.75,1.):
        rows=trace(w.world_copy(),.55,[0,0,pedal,3])
        values.append((rows[40]['velocity'][2]-rows[-1]['velocity'][2])/(.35*G))
    yield measure('brake pedal progression',f'pedal [0,.10,.25,.50,.75,1], mean decel 0.20–0.55 s '
                  f'{np.round(values,3).tolist()} g')


def bumps(build):
    # A short straight enters a 100 m left bend. The outside pair straddles the
    # 6 m pavement edge at entry. Compare with a duplicate run in the lane centre.
    z=np.arange(-200.,204.,4.)
    phi=np.maximum(z,0)/100.
    bend=np.column_stack([100*(1-np.cos(phi)),np.minimum(z,0)+100*np.sin(phi),z*0,
                          np.where(z>0,.01,0),z*0])
    dt=test.DT
    def vertical_peaks(states):
        raw=max(abs((test.vector(a['quaternion'])@a['acceleration'])[1]) for a in states)/G
        vy=np.array([test.speed_world(a)[1] for a in states])
        n=round(.02/dt)
        sustained=max(abs(vy[n:]-vy[:-n]))/(n*dt*G)
        return raw,sustained

    samples=[]
    for offset in (0,5.65):
        w=vehicle(build,20.,bend,190.,offset)
        rows=trace(w,1.15,lambda a,t:[-.0279 if t>.5 else 0,.18,0],dt)
        strikes=sum(any(x==1 for x in a['surface']) for a in rows)
        samples.append((strikes,*vertical_peaks(rows),max(max(a['load']) for a in rows)))
    yield test.result('kerb fixture',samples[0][0]==0<samples[1][0],f'kerb samples centre/edge {samples[0][0]}/{samples[1][0]}',
                      'only the edge run contacts the kerb')
    yield measure('kerb strike',f'peak sprung vertical acceleration centre/kerb {samples[0][1]:.2f}/{samples[1][1]:.2f} g, '
                  f'20 ms Δv peak {samples[0][2]:.2f}/{samples[1][2]:.2f} g, peak corner load '
                  f'{samples[0][3]/1000:.2f}/{samples[1][3]/1000:.2f} kN')
    h=-2.5*(1-np.cos(np.pi*np.clip(z,0,24)/24))
    track=np.column_stack([z*0,z,h,z*0,z*0])
    w=vehicle(build,28.,track,192.)
    rows=trace(w,2.5,[0,.12,0,3],dt)
    air=0; touch=None
    for i,a in enumerate(rows):
        if max(a['load'])<1: air+=1
        elif air*dt>=.01:
            touch=i; break
        else: air=0
    yield test.result('crest landing observed',touch is not None,f'all corners airborne {air*dt*1000:.1f} ms',
                      'unloaded interval followed by support')
    if touch is not None:
        window=rows[touch:touch+round(.30/dt)]
        raw,avg=vertical_peaks(window)
        hull=any(e[1]==-2 for e in w.world_events())
        yield measure('crest landing',f'vertical approach {test.speed_world(rows[touch-1])[1]:+.2f} m/s, '
                      f'peak |sprung vertical| {raw:.2f} g, 20 ms Δv peak {avg:.2f} g, hull strike={hull}, '
                      f'peak summed support {max(sum(a["load"]) for a in window)/1000:.2f} kN')


def powertrain(build):
    w=vehicle(build,21.)
    trace(w,1.,[0,.18,0,2])
    pull=trace(w,1.5,[0,1,0,2])
    rpm=np.array([a['rpm'] for a in pull])
    inc=time_to(rpm-rpm[0],500.,DT)
    yield measure('loaded engine rev response',f'second gear, {rpm[0]:.0f} to {rpm[-1]:.0f} rpm in 1.5 s, '
                  + (f'+500 rpm at {inc:.3f} s' if np.isfinite(inc) else '+500 rpm not reached'))
    dt=.002
    shift=trace(w,.8,[0,1,0,3],dt)
    a=np.array([p['acceleration'][2] for p in shift])
    smooth=np.convolve(a,np.ones(10)/10,mode='valid')
    gap=sum(p['clutch']<.05 for p in shift[1:])*dt
    yield test.result('commanded upshift executed',pull[-1]['gear']==2 and shift[-1]['gear']==3,
                      f'gear {pull[-1]["gear"]:.0f} → {shift[-1]["gear"]:.0f}', 'second to third')
    yield measure('shift shock',f'clutch open {gap*1000:.0f} ms, minimum longitudinal {min(smooth)/G:+.3f} g, '
                  f'peak |jerk| {max(abs(np.diff(smooth)))/dt:.1f} m/s³ (20 ms acceleration average), '
                  f'rpm at request/+250 ms {shift[0]["rpm"]:.0f}/{shift[125]["rpm"]:.0f}')


def lap_design():
    """Six rotated 90 s sectors close exactly. Resample the design path at 4 m stations."""
    dt=.1
    t=np.arange(5400)*dt
    phase=t%90
    speed=np.interp(phase,[0,15,23,28,42,49,53,64,71,78,86,90],
                    [24,43,53,23,23,40,21,26,35,19,23,24])
    # Symmetric sectors contain a long straight, two opposing sweeps and a hairpin.
    turn=np.interp(phase,[0,14,24,30,37,41,47,52,57,62,68,72,76,82,87,90],
                   [0,0,0,.030,.050,.020,0,0,-.045,-.045,0,0,.025,.040,0,0])
    yaw_rate=turn*(2*math.pi/(dt*sum(turn)))
    heading=dt*(np.cumsum(yaw_rate)-.5*yaw_rate)
    ds=speed*dt
    pos=np.vstack([np.zeros(2),np.cumsum(np.column_stack([np.sin(heading),np.cos(heading)])*ds[:,None],axis=0)])
    dist=np.r_[0,np.cumsum(ds)]
    n=round(dist[-1]/4)
    grid=np.arange(n)*dist[-1]/n
    bend=np.interp(grid,dist[:-1],yaw_rate/speed)
    circuit=np.column_stack([np.interp(grid,dist,pos[:,0]),np.interp(grid,dist,pos[:,1]),
                             grid*0,bend,grid*0])
    return circuit,dist*n*4/dist[-1],speed,bend


def thermal(build):
    s=build[0]
    circuit,schedule,pace,bend=lap_design()
    w=vehicle(build,pace[0],circuit)
    wheelbase=s['wheel_pos'][2]-s['wheel_pos'][8]
    mass,_=test.inventory(s)
    dt=.1
    logs=[]
    min_v=math.inf; max_v=peak_offset=0.; brake_loss=oil_input=0.
    oil_measured=0.; fuel_integral=0.; throttle_steps=brake_steps=turn_steps=0
    collisions=0
    first_damage=None; stopped=None
    for i in range(len(pace)+1):
        a=w.car_state(0)
        speed=a['velocity'][2]
        temperatures=[a['coolant_temp'],a['oil_temp'],*a['disc_temp'],*a['tread_temp'],*a['carcass_temp']]
        if 'block_temp' in a: temperatures.append(a['block_temp'])
        if not np.all(np.isfinite(temperatures+[speed,a['fuel']])): raise ValueError('non-finite lap state')
        logs.append(temperatures)
        if first_damage is None and a['engine_health']<.999:
            first_damage=(i*dt,a['coolant_temp'],a['oil_temp'])
        if stopped is None and a['engine_health']<.001: stopped=i*dt
        if i:
            rpm=.5*(a['rpm']+previous['rpm'])
            drag=np.polynomial.polynomial.polyval(rpm,s['engine_friction'])
            oil_input+=max(0.,drag*rpm*math.pi/30)*dt
            if 'oil_friction_w' in a:
                oil_measured+=.5*(previous['oil_friction_w']+a['oil_friction_w'])*dt
            fuel_integral+=.5*(a['fuel_burn']+previous['fuel_burn'])*dt
            if u[2]>.02: brake_loss+=max(0.,.5*mass*(previous['velocity'][2]**2-speed**2))
        else: initial=a
        min_v=min(min_v,speed); max_v=max(max_v,speed); peak_offset=max(peak_offset,abs(a['y']))
        if i==len(pace): break
        idx=int((a['s']+5)/4)%len(bend)
        vref=pace[i]+np.clip(.06*(schedule[i]-a['s']),-3.,3.)
        accel_ref=(pace[(i+1)%len(pace)]-pace[i])/dt
        effort=.14+.14*(vref-speed)+.095*accel_ref
        steer=-wheelbase*bend[idx]-.018*a['y']-.65*a['yaw']
        u=[float(np.clip(steer,-.55,.55)),float(np.clip(effort,0,1)),float(np.clip(-effort,0,1))]
        throttle_steps+=u[1]>.2; brake_steps+=u[2]>.05; turn_steps+=abs(az(a))>.018
        previous=a
        w.car_input(0,u); w.world_step(dt)
        collisions+=sum(e[1]==-1 for e in w.world_events())
    coverage=(a['s']-initial['s'])/schedule[-1]
    yield test.result('nine-minute mixed lap',abs(coverage-1)<.03 and collisions==0 and min_v>2
                      and min(throttle_steps,brake_steps,turn_steps)*dt>10,
                      f'{coverage:.4f} laps, {a["s"]/1000:.2f} km in {len(pace)*dt:.0f} s, '
                      f'{min_v:.1f}–{max_v:.1f} m/s, rail hits={collisions}, max offset={peak_offset:.2f} m, '
                      f'power/braking/turning {throttle_steps*dt:.0f}/{brake_steps*dt:.0f}/{turn_steps*dt:.0f} s',
                      'one mixed circuit ±3%, all 540 s moving, no rail impacts')
    temps=np.array(logs)
    fuel=initial['fuel']-a['fuel']
    if first_damage is not None:
        yield measure('thermal loss of engine health',f'first loss at {first_damage[0]:.1f} s, '
                      f'coolant/oil {first_damage[1]:.1f}/{first_damage[2]:.1f} °C, '
                      f'zero health at {stopped} s, remaining fuel {a["fuel"]:.2f} kg')
    yield measure('power-unit heat supply',f'{fuel:.3f} kg fuel ({fuel*43:.1f} MJ at 43 MJ/kg), '
                  f'integrated fuel flow {fuel_integral:.3f} kg, friction work estimate {oil_input/1e6:.2f} MJ, '
                  f'health {initial["engine_health"]:.3f} → {a["engine_health"]:.3f}')
    # The tread reading is the surface skin. Estimate the participating rubber
    # depth from one second of diffusion, sqrt(alpha*t), limited by remaining
    # material. Bulk storage cannot be inferred from a surface temperature.
    disc_c=np.array(s['disc_mass'])*470.
    tread_c=2*math.pi*np.array(s['tyre_radius'])*s['tyre_width']*np.minimum(s['tyre_tread'],math.sqrt(.24/(1100.*1600.)))*1100.*1600.
    capacities=[('coolant',slice(0,1),[s['coolant_mass']*4180.]),
                ('oil',slice(1,2),[s['oil_mass']*2000.]),
                ('brake discs',slice(2,6),disc_c),
                ('tyre surface skins',slice(6,10),tread_c)]
    if 'block_temp' in a:
        # Metal participating over nine minutes: approximate half the installed
        # engine mass at a mixed-metal specific heat of 700 J/(kg K).
        capacities.append(('engine block',slice(14,15),[.5*s['engine_mass']*700.]))
    for name,cols,capacity in capacities:
        T=temps[:,cols]
        E=(T-T[0])@np.asarray(capacity)
        # Positive/negative changes measure net heat flow in each sampled
        # interval. Simultaneous generation and rejection cannot be separated.
        change=np.diff(T,axis=0)*capacity
        warm=np.maximum(change,0.).sum()/1e6
        cool=-np.minimum(change,0.).sum()/1e6
        text=(f'mean start/end {T[0].mean():.1f}/{T[-1].mean():.1f} °C, min/max {T.min():.1f}/{T.max():.1f} °C, '
              f'est. net storage {E[-1]/1e6:+.3f} MJ (+{warm:.3f}/−{cool:.3f} MJ), '
              f'last 90 s ΔT {np.mean(T[-1]-T[-901]):+.2f} K')
        if name=='oil' and 'oil_friction_w' in a:
            text+=f', measured friction into oil {oil_measured/1e6:.2f} MJ, net heat exported {(oil_measured-E[-1])/1e6:.2f} MJ'
        if name=='brake discs': text+=f', braking-phase vehicle kinetic energy decrease {brake_loss/1e6:.1f} MJ'
        yield measure(name+' heat balance',text)
    carcass=temps[:,10:14]
    yield measure('tyre carcass temperatures',f'FL/FR/RL/RR end {np.round(carcass[-1],1).tolist()} °C, '
                  f'overall range {carcass.min():.1f}–{carcass.max():.1f} °C')


def load_builds(game):
    builds={'reference':(test.reference(),{})}
    if game is not None:
        sys.path.insert(1,str(game))
    if importlib.util.find_spec('assembly') is None:
        return builds,[test.observation('assembly builds','unavailable','assembly.py was not importable')]
    from assembly import Assembly
    for name in ('standard','drift'):
        car=Assembly()
        if name=='drift': car.act({'op':'build','id':name})
        spec=test.api.unpack(test.api.pack(car.spec()),test.api.SPEC)
        builds[name]=(spec,car.installed_joints())
    return builds,[]


def run_worker(conn,root,builds):
    test.load_api(root)
    while True:
        task=conn.recv()
        if task is None: return
        fn,(name,)=task
        try:
            rows=[(name+' '+label,ok,measured,expected)
                  for label,ok,measured,expected in globals()[fn](builds[name])]
        except Exception as exc:
            location=traceback.extract_tb(exc.__traceback__)[-1]
            rows=[test.result(f'{name} {fn}',False,f'{type(exc).__name__}: {exc} at {location.name}:{location.lineno}',
                              'a completed instrumented scenario')]
        conn.send(rows)


def main():
    sys.dont_write_bytecode=True
    begin=time.monotonic()
    here=Path(__file__).resolve().parent
    default=here.parent if (here/'__init__.py').exists() else here.parents[2]/'repo'/'loop_transformer'
    game=here.parent if (here.parent/'assembly.py').exists() else here.parents[2]/'shared/game/loop_transformer'
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs',type=int,choices=range(1,9),default=5)
    parser.add_argument('--source',type=Path,default=default)
    parser.add_argument('--game',type=Path,default=game)
    routines=('thermal','steering','tracking','rotation','brakes','bumps','powertrain')
    parser.add_argument('--only',nargs='+',choices=routines,default=routines)
    args=parser.parse_args()
    rows=[]
    with tempfile.TemporaryDirectory(prefix='car-feel-') as scratch:
        root=Path(scratch)
        signature=test.snapshot(args.source.resolve(),root)
        print(f'Snapshot {signature} from {args.source.resolve()}',flush=True)
        test.load_api(root)
        builds,notes=load_builds(args.game.resolve())
        for row in notes: test.print_row(row); rows.append(row[1])
        tasks=[(fn,(name,)) for fn in args.only for name in builds]
        for row in test.parallel(root,tasks,builds,begin+59.,run_worker,jobs=args.jobs):
            test.print_row(row); rows.append(row[1])
    runtime=test.band('complete feel suite wall time',time.monotonic()-begin,0,60,'s')
    test.print_row(runtime); rows.append(runtime[1])
    print(f'{rows.count(True)} passed, {rows.count(False)} failed, {rows.count(None)} measured, not compared')
    return int(False in rows)


if __name__=='__main__':
    sys.exit(main())
