"""Run python3 loop_transformer/engine/check_engine.py [--sanitize]. Offline, one BLAS thread."""
import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'
import argparse,json
import shutil
import tempfile
from contextlib import contextmanager
from concurrent.futures import ProcessPoolExecutor
import math
import multiprocessing
from pathlib import Path
import re
import subprocess
import sys
import time

if __package__:
    from . import World, STATE, SPEC, JOINTS, CACHE, HERE, PHYSICS, air_areas, car_measure, pack, unpack, bolt_clamp, bolt_torque, bolt_loosen
    from .reference import reference
else:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from engine import World, STATE, SPEC, JOINTS, CACHE, HERE, PHYSICS, air_areas, car_measure, pack, unpack, bolt_clamp, bolt_torque, bolt_loosen
    from engine.reference import reference
import numpy as np


def _circle(n=256):
    angle=np.arange(n)*2*np.pi/n
    r=n*4/(2*np.pi)
    return np.column_stack([r*np.cos(angle),r*np.sin(angle),np.zeros(n),np.full(n,1/r),np.zeros(n)])


def _start(speed=0,setup=None):
    w=World()
    i=w.car_add(reference() if setup is None else setup,speed=speed)
    assert i==0
    return w


def _native_run(exe,sources,args,sanitize):
    from engine.check_build import native_binary
    binary=native_binary(exe,sources,sanitize,HERE)
    from engine import SKINS
    env=dict(os.environ,SKINS=SKINS,ASAN_OPTIONS='detect_leaks=0',UBSAN_OPTIONS='halt_on_error=1')
    subprocess.run([str(binary),*map(str,args)],env=env,check=True)


def test_laws(sanitize=False):
    src=[p for p in PHYSICS.glob('*.cpp') if not p.name.startswith('test_')]
    for name in ('test_laws','test_matter','test_holding'):
        exe=CACHE/(name+('-sanitized' if sanitize else ''))
        _native_run(exe,[PHYSICS/(name+'.cpp'),*src],[PHYSICS],sanitize)




def native(sanitize=False, extra=()):
    sources=[p for folder in (HERE,PHYSICS) for p in folder.glob('*.cpp') if not p.name.startswith('test_')]
    with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
        fixture=Path(tmp)/'reference.bin'
        pack(reference()).tofile(fixture)
        standard=Path(tmp)/'standard.bin'
        game=_game();assembly=game.Assembly()
        joints=np.full((max(v.stop for v in JOINTS.values()),6),-1.)
        for name,values in assembly.installed_joints().items():joints[game.spot(name),:len(values)]=values
        with standard.open('wb') as out:
            pack(assembly.spec()).tofile(out)
            joints.tofile(out)
        _native_run(CACHE/('native-sanitized' if sanitize else 'native'),sources,[fixture,standard,*extra],sanitize)


def test_review():
    native()


def test_fit():
    s=reference();s['link_len'][2]+=.011;s['link_len'][3]+=.009
    w=_start(setup=s)
    for i in (2,3):w.car_joint(0,('link_in',i),[1,0,124000,124000])
    w.world_step(.0005);assert max(w.car_joints(0)[[2,3],0])<124000
    base=reference();w.car_respec(0,base);w.car_respec(0,s);w.world_step(.001)
    assert w.car_state(0)['separated']==0
    s['rack_per_rad']=-.1185;w.car_respec(0,s);w.car_input(0,[.16,0,0]);w.world_step(.5)
    assert abs(w.car_state(0)['steering']-.16)<1e-6
    s['link_len'][0]=9
    with np.testing.assert_raises_regex(ValueError,'incompatible link lengths'):_start(setup=s)


def test_mount_setup():
    a=_game().Assembly()
    a.act(dict(op='service',scope=[],variants={'engine_mount.2':'solid'}))
    spec=a.spec()
    assert spec['mount_rate']==[6e6,40e6,6e6,6e6]
    np.testing.assert_allclose(spec['mount_pos'],[.30,.27,-.62,-.30,.27,-.62,.28,.27,-1.24,-.28,.27,-1.24])
    old=dict(spec,mount_rate=6e6);old.pop('mount_pos')
    packed=pack(old);rate,pos=SPEC['mount_rate'],SPEC['mount_pos']
    legacy=np.r_[packed[:rate.start+1],packed[pos.stop:]]
    np.testing.assert_array_equal(packed,pack(legacy))
    assert unpack(legacy,SPEC)['mount_rate']==[6e6]*4


def test_static():
    s=reference()
    assert unpack(pack(s),SPEC)==s
    m=car_measure(s)
    masses=[s['mass'],s['driver_mass'],s['fuel']]
    points=[s['com'],s['driver_pos'],s['tank_pos']]
    for key,coord in [('upright_mass','upright_com'),('wheel_mass','wheel_pos'),
                      ('link_mass','link_in'),('link_mass','link_out')]:
        masses.extend(np.array(s[key])*(.5 if key=='link_mass' else 1))
        points.extend(np.reshape(s[coord],(-1,3)))
    mass=sum(masses)
    cg=np.average(points,axis=0,weights=masses)
    wb=2.79
    front=mass*9.81*(.5+cg[2]/wb)
    expected=np.repeat([front/2,(mass*9.81-front)/2],2)
    np.testing.assert_allclose(m['load'],expected,atol=5,rtol=0)
    np.testing.assert_allclose(m['com'],cg,atol=.001)
    assert mass==m['mass']==1540
    # The fixture's design radii include static deflection at the cold fill.
    # With parallel elastic and pneumatic support, the hot height rise lies
    # between zero and the reduction in sag for purely pneumatic stiffness.
    cold=car_measure(dict(s,tyre_temp=[20.]*4))
    np.testing.assert_allclose(cold['ride_height'],s['hull'][1],atol=.003)
    gauge=np.array(s['tyre_pressure'])[::2]
    hot=(101325.+gauge)*(np.array(s['tyre_temp'])[::2]+273.15)/293.15-101325.
    rise=np.subtract(m['ride_height'],cold['ride_height'])
    sag=expected[::2]/np.array(s['tyre_carcass_rate'])[::2]
    assert np.all(rise>0) and np.all(rise<sag*(1-gauge/hot)+.0003)
    # Common spring-seat translation with constant weight preserves compression.
    s['spring_seat']=(np.array(s['spring_seat'])+.006).tolist()
    raised=car_measure(s)
    np.testing.assert_allclose(np.subtract(raised['ride_height'],m['ride_height']),
                               .006/np.array(m['motion_ratio'])[::2],atol=.0007)
    modes=[]
    for i in (0,2):
        mu=s['wheel_mass'][i]+s['upright_mass'][i]+.5*sum(s['link_mass'][5*i:5*i+5])
        ms=m['load'][i]/9.81-mu
        k=m['wheel_rate'][i]
        matrix=[[k/ms,-k/ms],[-k/mu,(s['tyre_carcass_rate'][i]+k)/mu]]
        hz=np.sqrt(np.sort(np.linalg.eigvals(matrix)))/(2*np.pi)
        assert 2.35<hz[0]<2.65 and 10<hz[1]<14
        modes.append(hz.round(3).tolist())
    print('floor m',m['ride_height'],'quarter-system modes Hz',modes,flush=True)


def _rotation(a):
    theta=np.linalg.norm(a)
    K=np.array([[0,-a[2],a[1]],[a[2],0,-a[0]],[-a[1],a[0],0]])
    if theta<1e-12:return np.eye(3)+K
    return np.eye(3)+math.sin(theta)/theta*K+(1-math.cos(theta))/theta**2*(K@K)


def test_geometry():
    s=reference()
    for seat,steer in [(-.012,0),(.012,0),(0,.16)]:
        changed=dict(s,spring_seat=(np.array(s['spring_seat'])+seat).tolist())
        w=_start(setup=changed)
        w.car_input(0,[steer,0,0]);w.world_step(1)
        st=w.car_state(0)
        for i in range(4):
            hub=np.array(s['wheel_pos'][3*i:3*i+3])
            outer=np.reshape(s['link_out'],(4,5,3))[i]-hub
            inner=np.reshape(s['link_in'],(4,5,3))[i].copy()
            if i<2:inner[4,0]+=st['steering']*s['rack_per_rad']
            lengths=np.reshape(s['link_len'],(4,5))[i]
            target=st['wheel_position'][3*i+1]
            def residual(x):
                pts=hub+x[:3]+outer@_rotation(x[3:]).T
                return np.r_[np.linalg.norm(pts-inner,axis=1)-lengths,hub[1]+x[1]-target]
            x=np.zeros(6)
            for _ in range(7):
                y=residual(x)
                J=np.stack([(residual(x+dx)-y)/1e-6 for dx in np.eye(6)*1e-6],axis=1)
                x-=np.linalg.solve(J,y)
            assert np.linalg.norm(residual(x))<1e-10
            axis=_rotation(x[3:])[:,0]
            side=1 if i%2==0 else -1
            angles=np.rad2deg([-side*np.arcsin(axis[1]),side*np.arctan2(axis[2],axis[0])])
            # Loaded aluminium links extend elastically by tens of micrometres.
            np.testing.assert_allclose([st['camber_deg'][i],st['toe_deg'][i]],angles,atol=.07)


def test_acceleration():
    s=reference();w=_start(setup=s);w.car_input(0,[0,1,0])
    power=max(t*r*2*math.pi/60 for t,r in zip(s['torque_nm'],s['torque_rpm']))
    assert abs(power-390000)<1500
    elapsed=0.;times=[]
    for target in (100/3.6,200/3.6):
        previous=w.car_state(0)['velocity'][2]
        while previous<target:
            w.world_step(.04);elapsed+=.04
            v=w.car_state(0)['velocity'][2]
            assert elapsed<14
            if v>=target:times.append(elapsed-.04+.04*(target-previous)/(v-previous))
            previous=v
    print('standing start s',times,flush=True)
    assert 3.5<=times[0]<=4.3 and 9.5<=times[1]<=12


def test_braking():
    w=_start(100/3.6);w.car_input(0,[0,0,1])
    start=w.car_state(0)
    for _ in range(500):
        w.world_step(.01);d=w.car_state(0)
        if d['velocity'][2]<.03:break
    assert d['velocity'][2]<.03 and min(d['disc_temp'])>min(start['disc_temp'])
    distance=d['s']-start['s']
    print('stop m',distance,flush=True)
    assert 33<=distance<=37


def test_top():
    s=reference();w=_start(86);w.car_input(0,[0,1,0]);w.world_step(75)
    a=w.car_state(0);w.world_step(5);b=w.car_state(0)
    v=b['velocity'][2];assert abs(v-a['velocity'][2])<.10
    power=np.interp(b['rpm'],s['torque_rpm'],s['torque_nm'])*b['rpm']*(2*math.pi/60)*s['drive_efficiency']
    resistance=.6*air_areas(s)['drag']*v*v+.0038/.36*sum(b['load'])
    # Gross power also supplies longitudinal slip work at the driven contacts.
    delivered=power/(1+np.mean(b['slip_ratio'][2:]))
    assert abs(delivered-resistance*v)<.035*power
    print('maximum km/h',v*3.6,'power residual kW',(delivered-resistance*v)/1000,flush=True)
    assert 310<=v*3.6<=335 and b['engine_health']>.999


def test_skidpad():
    w=_start(100/3.6);points=[];integral=0
    for steering in (.015,.020,.025,.030,.035,.040,.045,.050,.055,.060,.065,.070,.080,.090,.11,.14):
        speed_trace=[];heading=[];normal_acc=[]
        for j in range(120):
            a=w.car_state(0)
            qw,qx,qy,qz=a['quaternion']
            rotation=_rotation(np.array([qx,qy,qz])*2*math.acos(min(1,abs(qw)))*np.sign(qw)/max(1e-12,np.linalg.norm([qx,qy,qz])))
            velocity=(rotation@a['velocity'])[[0,2]]
            speed=np.linalg.norm(velocity)
            err=100/3.6-speed;integral=np.clip(integral+.05*err,-2.,2.)
            w.car_input(0,[steering,np.clip(.16+.8*err+.8*integral,0,1),np.clip(-.5*err,0,1)]);w.world_step(.05)
            if j>=99:
                speed_trace.append(speed);heading.append(math.atan2(*velocity))
                inertial=(rotation@a['acceleration'])[[0,2]]
                normal_acc.append(abs(inertial@np.array([velocity[1],-velocity[0]]))/speed)
        # Only a constant-speed steady lap measures this operating point.
        if max(abs(np.array(speed_trace)-100/3.6))>.3:break
        course=np.unwrap(heading)
        centripetal=abs(course[-1]-course[0])*np.mean(speed_trace)/9.81
        assert abs(centripetal-np.mean(normal_acc)/9.81)<.022
        points.append(centripetal)
    assert len(points)>=3
    peak=max(points);print('skid pad g',peak,flush=True)
    assert 1.05<=peak<=1.2


def test_faults():
    w=_start(27);loose=w.world_copy();gone=w.world_copy()
    for world in (w,loose,gone):world.car_input(0,[.055,.25,0])
    loose.car_joint(0,('link_in',4),[.002,.010,15000,20000])
    gone.car_joint(0,('wheel',2),[0,0,0,0])
    for world in (w,loose,gone):world.world_step(.8)
    normal=w.car_state(0);fault=loose.car_state(0);missing=gone.car_state(0)
    assert abs(normal['toe_deg'][0]-fault['toe_deg'][0])>1
    assert missing['load'][2]==0 and missing['separated']>=1
    assert any(e[1]==-2 for e in gone.world_events())
    with np.testing.assert_raises_regex(ValueError,'cannot stand'):
        car_measure(reference(),{('wheel',2):[0,0,0,0]})
    w=_start(75);wing=w.world_copy();wing.car_joint(0,('aero',2),[0,0,0,0])
    for world in (w,wing):world.world_step(4.)
    # Rear aerodynamic load reduction at the axle, from q ClA and the lever ratio.
    v=wing.car_state(0)['velocity'][2]
    drop=sum(w.car_state(0)['load'][2:])-sum(wing.car_state(0)['load'][2:])
    expected=.6*v*v*air_areas(reference())['panels'][2,1]*(1.395+1.61)/2.79
    assert .85*expected<drop<1.25*expected


def test_copy_and_contacts():
    w=_start();i=w.car_add(reference(),s=-9,speed=24)
    w.world_step(.0103);c=w.world_copy()
    for world in (w,c):world.world_step(.5)
    assert c.car_state(i)==w.car_state(i)
    events=w.world_events();assert events==c.world_events() and any(e[1]>=0 and e[2]>15 for e in events)
    assert sum(w.car_state(i)['damage'])>0
    c.car_remove(i);w.world_assign(c)
    with np.testing.assert_raises(IndexError):w.car_state(i)
    i=w.car_add(reference(),s=150,speed=30);assert i==1
    q=w.world_copy();q.car_input(i,[.08,.5,0]);q.world_step(.5)
    assert q.car_state(i)!=w.car_state(i)
    j=q.car_joints(i);assert np.max(j[:,0])>100 and not np.any(q.car_joints(i)[:,:2])
    # Resolve a finite clearance against the guard beam, then drain the FIFO.
    t=World(_circle());t.car_add(reference(),y=-8.85,speed=32)
    t.car_input(0,[-.16,0,0]);t.world_step(1.3)
    assert any(e[1]==-1 for e in t.world_events())
    assert t.world_events()==[]


def test_stability():
    w=_start();w.world_step(10);d=w.car_state(0)
    assert np.linalg.norm(d['velocity'])<.001
    for k in (1e-10,1e4):
        s=reference();s['upright_mass']=[2.]*4;s['wheel_mass']=[2.]*4
        s['upright_inertia']=[.03]*12;s['wheel_diam_inertia']=[.08]*4;s['wheel_spin_inertia']=[.12]*4
        w=_start(40,s)
        for j in range(20):w.car_joint(0,('link_in',j),[k,0,1e16,1e20]);w.car_joint(0,('link_out',j),[k,0,1e16,1e20])
        w.world_step(1);a=w.car_state(0)
        assert np.isfinite(pack(a,STATE)).all() and np.linalg.norm(a['velocity'])<55
        np.testing.assert_allclose(np.linalg.norm(a['quaternion']),1,atol=1e-12)
    p=[.0015,.009,.12,.007,.15,4e7,3e4,4.5e4]
    f=bolt_clamp(p,.25);assert f==15000
    angle=math.atan(p[0]/(math.pi*p[1]))+math.atan(p[2]/math.cos(math.pi/6))
    assert abs(bolt_torque(p,f)-f*(p[1]/2*math.tan(angle)+p[3]*p[4]))<1e-10
    assert 0<bolt_loosen(p,f,.001,10)<f


@contextmanager
def one_core():
    # Keep an unrelated task on the sibling hardware thread from dominating the speed measurement.
    if not hasattr(os,'sched_getaffinity') or not Path('/proc/stat').is_file():
        yield
        return
    allowed=os.sched_getaffinity(0)
    def activity():
        rows=(line.split() for line in Path('/proc/stat').read_text().splitlines())
        return {int(k[3:]):sum(map(int,t[:3]+t[5:8])) for k,*t in rows
                if k.startswith('cpu') and k[3:].isdigit()}
    before=activity();time.sleep(.3);after=activity()
    def activity_in(i,group):
        path=Path(f'/sys/devices/system/cpu/cpu{i}')/group
        members={i}
        if path.is_file():
            for part in path.read_text().strip().split(','):
                first,*last=map(int,part.split('-'))
                members.update(range(first,(last[0] if last else first)+1))
        return sum(after.get(c,0)-before.get(c,0) for c in members)
    def used(i):
        # The same last-level cache is shared by several physical cores on a chiplet.
        return (activity_in(i,'topology/thread_siblings_list'),
                activity_in(i,'cache/index3/shared_cpu_list'),after[i]-before[i],i)
    chosen=min(allowed,key=used)
    os.sched_setaffinity(0,{chosen})
    try:
        print('single-core benchmark CPU',chosen,flush=True)
        yield
    finally:
        os.sched_setaffinity(0,allowed)


def benchmark():
    track=_circle();w=World(track);s=reference()
    for i in range(6):w.car_add(s,30*i,0,35.)
    start=time.process_time();distance=0
    for _ in range(600):
        for i in range(6):
            a=w.car_state(i)
            steer=2.79*(2*np.pi/(4*len(track)))-.02*a['y']-.70*a['yaw']
            w.car_input(i,[steer,np.clip(.15+.25*(35-a['velocity'][2]),0,1),0])
        w.world_step(.1)
    elapsed=time.process_time()-start
    distance=min(w.car_state(i)['s']-30*i for i in range(6))
    start=time.process_time_ns()
    for _ in range(1000):
        c=w.world_copy();c.world_free()
    copy=(time.process_time_ns()-start)/1e6
    print('six cars, 60 s: CPU s',elapsed,'copy+free us',copy,'shortest distance m',distance,flush=True)
    assert distance>1900 and elapsed<4 and copy<50



def _game():
    # Keep the library under test loaded before importing the read-only game modules.
    game=Path(os.environ['BLUE_RACING_GAME'])/'loop_transformer' if 'BLUE_RACING_GAME' in os.environ else HERE.parent
    if not (game/'assembly.py').exists():
        raise FileNotFoundError('set BLUE_RACING_GAME to the game checkout for the assembly integration checks')
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(game))
    import arena, driver
    driver._KEEP=CACHE/"drivers"
    return arena


def _assembled(w,a,at=0.,speed=0.):
    i=w.car_add(a.spec(),s=at,speed=speed)
    arena=_game()
    for name,joint in a.installed_joints().items():w.car_joint(i,arena.spot(name),joint)
    return i


def test_lifted_launch():
    """Lifting and braking at any moment of a launch must not send the crank's momentum through the shafts."""
    arena=_game();builds={'standard':arena.Assembly()}
    for name in ('track','qualifying'):
        builds[name]=arena.Assembly()
        builds[name].act(dict(op='service',scope=[],**json.loads((HERE/f'{name}_setup.json').read_text(encoding='utf-8'))))
    for name,assembly in builds.items():
        for aid in (1,0):
            spec=assembly.spec();spec['tc_on']=[aid]
            w=World();i=w.car_add(spec,s=0.,speed=0.)
            for joint,setting in assembly.installed_joints().items():w.car_joint(i,arena.spot(joint),setting)
            for _ in range(20):w.car_input(i,[0,0,1]);w.world_step(.025)
            for lift in range(2,70,3):
                trial=w.world_copy()
                for tick in range(lift+24):
                    trial.car_input(i,[-.2,1,0] if tick<lift else [-.2,0,.6]);trial.world_step(.025)
                assert not trial.car_joints(i)[JOINTS['shaft'],2].any(),(name,aid,lift*.025)


def benchmark_game():
    arena=_game();room=arena.Room(True,None);room.log=lambda *_:None
    starts=[]
    for i in range(6):
        assembly=arena.Assembly()
        if i%2:assembly.act(dict(op='build',id='drift'))
        car=arena.Car('track benchmark',i+2,owner='local',assembly=assembly)
        car.study();car.driver.seed=float(i)
        room.cars.append(car);room.place(car);starts.append(car.s)
    step=room.world.world_step
    physics_time=0.
    def timed(dt):
        nonlocal physics_time
        start=time.process_time();step(dt);physics_time+=time.process_time()-start
    room.world.world_step=timed;room.run='racing';start=time.process_time()
    while room.t<60-1e-6:room.step()
    distance=min(c.s-s for c,s in zip(room.cars,starts))
    print('six game builds: physics CPU s, room CPU s, minimum distance m',
          round(physics_time,3),round(time.process_time()-start,3),round(distance),flush=True)
    assert all(c.finish is None for c in room.cars) and distance>1500 and physics_time<4


def balanced_endurance():
    game=_game()
    # Extend the chequered flag beyond the test distance. Use the production driver and car.
    duration=1800
    laps=game.LAPS
    try:
        game.LAPS=8
        room=game.Room(True,None);room.log=lambda *_:None
        assembly=game.Assembly();assembly.act(dict(op='adjust',id='fuel',value=50))
        car=game.Car('tyre endurance',2,owner='local',assembly=assembly);car.mode='Balanced'
        car.study();car.driver.seed=1.
        room.cars.append(car);room.place(car);start=car.s;room.run='racing'
        peak=np.full(4,-np.inf);tail=[];speed=0.;t=0
        while room.t<duration-1e-6 and car.finish is None:
            room.step()
            peak=np.maximum(peak,car.raw['carcass_temp']);speed=max(speed,car.speed)
            if room.t>duration-300 and t%40==0:tail.append(car.raw['carcass_temp'])
            t+=1
        print('Balanced seconds, km, peak km/h, peak carcass C, last 5 min mean C, bursts, incidents, health, fuel kg',
              round(room.t,2),round((car.s-start)/1000,2),round(3.6*speed,1),peak.round(1),
              np.mean(tail,axis=0).round(1) if tail else [],car.raw['burst'],car.incidents,
              car.raw['engine_health'],car.raw['fuel'],flush=True)
        assert room.t>=duration-1e-6 and car.s-start>60000 and not any(car.raw['burst'])
        assert np.all(peak<200) and car.raw['engine_health']>.99
    finally:
        game.LAPS=laps


def test_absolute_performance():
    game=_game();assembly=game.Assembly();s=assembly.spec()
    from engine import rated
    # T = 500 - .05*rpm, yielding an interior power maximum at 5000 rpm.
    knots=np.linspace(1000.,8000.,16);zero=[0.]*16
    curve=dict(s,torque_rpm=list(knots),torque_nm=list(500-.05*knots),engine_friction=[0.,0.,0.],fill=zero,fill_low=zero,torque_low=zero,boost_reach=zero,fuel_rate=[0.])
    assert abs(rated(curve)['power']-5000*250*np.pi/30)<1e-6
    curve['limiter']=[4000.]
    assert abs(rated(curve)['power']-4000*300*np.pi/30)<1e-6
    old=pack(s)[:SPEC['link_set'].stop]
    np.testing.assert_array_equal(pack(old)[:len(old)],old)
    assert not np.any(pack(old)[len(old):])
    assembly.set['map_boost']=1.3
    assert assembly.spec()['engine_health']==s['engine_health']==[1.]
    ratios=[]
    for h in (.0005,.00025):
        w=World(step=h);i=w.car_add(s,speed=28.)
        for k,j in assembly.installed_joints().items():w.car_joint(i,game.spot(k),j)
        w.car_input(i,(0,1,0,3));w.world_step(.6);slip=[]
        for _ in range(20):
            w.world_step(.02);a=w.car_state(i)
            assert a['clutch']>.999 and a['engine_torque']>300
            expected=np.mean(a['spin_speed'][2:])*s['ratio'][3]*s['final'][0]*30/np.pi
            slip.append(a['rpm']-expected)
        ratios.append(np.mean(slip))
    # Elastic twist can vary in a pull. Full clamp adds no steady speed offset.
    assert max(abs(np.array(ratios)))<10 and abs(ratios[0]-ratios[1])<2
    w=World();i=w.car_add(s);w.car_input(i,(0,1,1));w.world_step(1.)
    a=w.car_state(i)
    assert abs(a['velocity'][2])<.01 and a['clutch']<.001 and 2500<a['rpm']<s['limiter'][0]
    w.car_input(i,(0,1,0));w.world_step(.6)
    assert w.car_state(i)['velocity'][2]>2.
    # Unstaged with a large turbo: at full pedal the clutch must let the
    # crank clear the boost threshold while both rear tyres carry a load.
    tuned=game.Assembly()
    tuned.act(dict(op='service',scope=[],**json.loads((HERE/'qualifying_setup.json').read_text())))
    # With the boost and the traction control that the turbo is fastest with: a lower launch speed and less slip give it less gas.
    tuned.act(dict(op='service',scope=[],adjusters={'map_boost':1.3,**{f'map_tc_slip.{g}':14 for g in range(1,8)}}))
    w=World();i=_assembled(w,tuned)
    w.car_input(i,(0,1,0));w.world_step(.7)
    a=w.car_state(i)
    assert min(a['load'][2:])>0
    assert a['boost']>.2e5 and a['velocity'][2]>2.


def test_brake_materials():
    game=_game();a=game.Assembly();a.variant['disc.fl']='ceramic'
    s=a.spec()
    assert s['disc_specific_heat'][0]==1100 and s['disc_density'][0]==2350
    from parts.tables import VARIANT
    assert s['disc_mass'][0]==VARIANT['disc.fl','ceramic']['mass']
    # Identical friction work: twice the heat capacity halves the temperature
    # rise; doubling Archard's coefficient doubles the lost lining depth.
    def stop(cp,wear):
        b=reference();b.update(disc_specific_heat=[cp]*4,pad_wear_factor=[wear]*4,pad_mu=[.45]*20)
        w=_start(25,b);start=w.car_state(0);w.car_input(0,[0,0,.6]);w.world_step(.16)
        end=w.car_state(0)
        return end['disc_temp'][0]-start['disc_temp'][0],end['pad_wear'][0]
    t,d=stop(460.,1.);half,_=stop(920.,1.);_,twice=stop(460.,2.)
    assert d>0 and t>1 and abs(half/t-.5)<.01 and abs(twice/d-2)<1e-7


def test_packed_branches():
    current=pack(reference())
    rate=SPEC['mount_rate'];position=SPEC['mount_pos']
    for brackets in (True,False):
        for four in ((True,) if brackets else (True,False)):
            for cooler in (True,False):
                a=current[:SPEC['intercooler_effectiveness'].stop].copy()
                if not cooler:a=a[:-1]
                if not brackets:a=np.r_[a[:position.start],a[position.stop:]]
                if not four:a=np.r_[a[:rate.start+1],a[rate.stop:]]
                expected=current.copy();expected[SPEC['intercooler_effectiveness'].stop:]=0       # an array of that age says nothing of later fields
                if not cooler:expected[SPEC['intercooler_effectiveness']]=current[SPEC['intercooler']][0]
                if not brackets:expected[position]=0
                if not four:expected[rate]=current[rate.start]
                assert np.array_equal(pack(a),expected)
                assert np.array_equal(pack(unpack(a)),expected)


def test_half_step():
    assembly=_game().Assembly()
    ends=[]
    for h in (.0005,.00025):
        w=World(step=h);_assembled(w,assembly,speed=30.)
        w.car_input(0,[.008,0.,.4,3]);w.world_step(1.5)
        ends.append(w.car_state(0))
    a,b=ends
    # One complete coarse frame of travel and braking is the first-order error scale.
    delta=np.linalg.norm(np.subtract(a['position'],b['position']))
    dv=abs(a['velocity'][2]-b['velocity'][2])
    assert delta<30*.0005 and dv<9.81*.0005
    print('0.5/0.25 ms braking distance difference m, forward-speed difference m/s',delta,dv,flush=True)


def test_endurance():
    w=World();_assembled(w,_game().Assembly(),speed=38)
    initial=state=w.car_state(0);start_fuel=previous=initial['fuel']
    for k in range(1800):
        pedal=np.clip(.13+.05*(38-state['velocity'][2]),0,.4)
        w.car_input(0,[0.,pedal,0,5]);w.world_step(1)
        state=w.car_state(0)
        if k%30==29:
            assert np.isfinite(pack(state,STATE)).all() and state['separated']==0
            assert 0<=state['fuel']<=previous and state['engine_health']>.99
            assert all(0<=x<=1 for x in state['wear']) and not any(state['burst'])
            assert abs(np.linalg.norm(state['quaternion'])-1)<1e-12
            previous=state['fuel']
    assert abs(state['time']-1800)<1e-6 and state['velocity'][2]>35
    print('30 min cruise: fuel used kg, oil C, speed m/s',start_fuel-previous,state['oil_temp'],state['velocity'][2],flush=True)


def _game_lap(mode):
    arena=_game()
    room=arena.Room(True,None);room.log=lambda *_:None
    a=arena.Car('assembly test',0,owner='local')
    a.study()  # measure the installed car even when the driver cache starts empty
    a.driver.seed=0.  # replay the same driving errors on each thermal lap
    room.cars.append(a);room.place(a);a.mode=mode;room.run='racing'
    peak=0.;hot=[];oil_power=[];thermal=[]
    def measured(read,i):
        nonlocal peak
        rows=read(i)
        if 813<=a.s<=1408:peak=max(peak,max(rows[JOINTS['engine_mount'],0]))
        return rows
    for name in ("car_joint_feedback","car_joints"):
        read=getattr(room.world,name)
        setattr(room.world,name,lambda i,read=read:measured(read,i))
    while a.finish is None and a.s<arena.LENGTH and room.t<700:
        room.step()
        if room.t>200:
            hot.append(a.raw['oil_temp'])
            thermal.append((a.raw['block_temp'],a.raw['rpm'],a.raw['oil_cooler_ua'],a.raw['oil_friction_w'],a.raw['air_temp']))
            if 6900<a.raw['rpm']<7100:oil_power.append(a.raw['oil_friction_w'])
    assert hot and oil_power,(mode,room.t,a.s,a.finish,a.raw['engine_health'])
    print(mode,'lap s, oil range C, oil kW near 7000 rpm, Hatzenbach mount kN, health',
          round(room.t,2),np.round([min(hot),max(hot)],1),round(float(np.mean(oil_power))/1000,2),
          round(peak/1000,2),a.raw['engine_health'],flush=True)
    assert a.s>=arena.LENGTH and max(hot)<135,(mode,a.s,a.finish,a.note,max(hot))
    if mode=='Push':assert 110<=np.mean(hot)<=130
    # Check the oil control-volume balance on both duty cycles. The lower-load
    # driver's equilibrium follows its actual heat input and cooler airflow.
    block,rpm,ua,power,outside=np.array(thermal).T;oil=np.array(hot)
    spec=pack(a.assembly.spec())
    flow=np.minimum(40/60000,8e-6*.8*rpm/60)
    q=power-.55*870*2050*flow*(oil-block)-ua*np.clip((oil-99)/20,.07,1)*(oil-outside)
    change=float(spec[SPEC['oil_mass']][0])*2050*(oil[-1]-oil[0])
    integrated=np.sum((q[1:]+q[:-1])*.5)*arena.TICK
    # One sample interval bounds timing uncertainty of each load change.
    bound=arena.TICK*(sum(abs(np.diff(q)))+abs(q[0])+abs(q[-1]))
    assert abs(change-integrated)<=bound,(mode,change,integrated,bound)
    assert min(oil_power)>10000 and max(oil_power)<35000 and a.raw['engine_health']>.99
    assert 0<peak<a.assembly.joints()['engine_mount.0'][3]
    assert not np.any(read(0)[JOINTS['engine_mount'],2])


def test_local_road():
    from engine.test_road import TESTS
    for test in TESTS:print(test.__name__[5:],test(),flush=True)


def test_game_push():_game_lap('Push')
def test_game_save():_game_lap('Save fuel')


def test_game_rail():
    from engine.test_engine import corner_track
    game=_game();a=game.Assembly()
    for v,angle in [(30,25),(15,15)]:
        w=World(corner_track(angle));_assembled(w,a,152,v)
        first=None;peak=joint=mount=0
        for i in range(10000):
            prev=w.car_state(0);w.world_step(.0005);state=w.car_state(0)
            events=w.world_events();loads=w.car_joints(0)
            if first is None and any(e[1]==-1 for e in events):first=i
            if first is None:continue
            delta=abs(np.linalg.norm(prev['velocity'])-np.linalg.norm(state['velocity']))
            peak=max(peak,delta)
            joint=max(joint,max(loads[:40,0]));mount=max(mount,max(loads[JOINTS['engine_mount'],0]))
            if i==first+12:
                print(v*3.6,'km/h, first 6 ms: max speed step m/s, link/mount kN, lost',
                      round(peak,3),round(joint/1e3,2),round(mount/1e3,2),state['separated'],flush=True)
                assert peak<1 and joint<100000 and state['separated']==0
            if i>first+500:break
        assert first is not None
        if v==15:assert not np.any(loads[JOINTS['engine_mount'],2]) and state['separated']==0
    for angle in (.28,-.30):
        w=World(game.TRACK);_assembled(w,a,9000,66);w.car_input(0,[angle,.4,0])
        first=None
        for i in range(700):
            w.world_step(.01);events=w.world_events();state=w.car_state(0)
            assert np.isfinite(pack(state,STATE)).all() and np.isfinite(w.world_loose()).all()
            if first is None and any(e[1]==-1 for e in events):first=state['time']
        assert first is not None and state['time']-first>2.55
        print('s=9000 rail',angle,'first contact',round(first,2),'finite through',round(state['time'],2),flush=True)


def test_game_wheel_contacts():
    from engine.test_engine import corner_track, vector
    from itertools import product
    game=_game();assembly=game.Assembly()
    for c in game.CORNERS:assembly.set['spacer.'+c]=30          # without spacers the arches cover the tyres
    spec=assembly.spec()
    def spawn(world,at,offset,speed):
        i=world.car_add(spec,s=at,y=offset,speed=speed)
        for name,joint in assembly.installed_joints().items():world.car_joint(i,game.spot(name),joint)
    def first(world,other):
        for _ in range(1800):
            world.world_step(.0005)
            for event in world.world_events():
                if event[1]==other:return event
        raise AssertionError('no exposed wheel contact')
    w=World();spawn(w,10,0,8);spawn(w,4,2.01,20)
    event=first(w,1);states=[w.car_state(i) for i in (0,1)]
    bounds=np.reshape(spec['hull'],(2,3));corners=np.array(list(product(*bounds.T)))
    hulls=[corners@vector(x['quaternion']).T+x['position'] for x in states]
    gap=min(hulls[0][:,0])-max(hulls[1][:,0])
    assert gap>.005 and event[3]>0 and not sum(sum(x['crush_energy_j']) for x in states)
    w=World(corner_track(.6));spawn(w,152,8.80,30)
    event=first(w,-1);x=w.car_state(0);p=vector(x['quaternion']).T@(np.array(event[4:])-x['position'])
    assert abs(p[0])>bounds[1,0]+.001 and event[3]>0 and not sum(x['crush_energy_j'])
    print('first wheel contact, hull clearance mm',round(gap*1000,1),
          'first wheel/beam reaction outside shell mm',round((abs(p[0])-bounds[1,0])*1000,1),flush=True)


def test_game_bump():
    game=_game();assembly=game.Assembly();spec=assembly.spec()
    track=np.zeros((4000,5));track[:,0]=np.arange(4000)*4.
    for closing in (7.5,10.):
        w=World(track);cars=[_assembled(w,assembly,300,30+closing),_assembled(w,assembly,308,30)]
        for c in cars:assembly.board(w,c);w.car_input(c,[0,.3,0])
        dt=.0005;hits=[];floor=[];pace=[None]*2;peak=np.zeros(2);before=[w.car_held(c)[0] for c in cars]
        for tick in range(3400):
            w.world_step(dt)
            for e in w.world_events():
                if e[1]>=0:hits.append((tick,e))
                if hits and e[1]==-2:floor.append(e[2])
            for k,c in enumerate(cars):
                v=np.array(w.car_state(c)['velocity'])
                if pace[k] is not None and hits:peak[k]=max(peak[k],np.linalg.norm(v-pace[k])/dt)
                pace[k]=v
            if hits and tick>=hits[0][0]+600:break
        assert hits
        force=max(e[3]/dt for _,e in hits)
        duration=(hits[-1][0]-hits[0][0])*dt
        y=hits[0][1][5];ground=max(floor,default=0.)
        print('bump closing m/s, height m, compression ms, peak kN, floor m/s, peak deceleration g',
              closing,round(y,3),round(1000*duration,1),round(force/1000,1),round(ground,2),
              np.round(peak/9.81,1),flush=True)
        # .32 m tall installation with .14 m beam section, plus sprung ride motion.
        assert .20<y<.45 and duration>.020 and ground<1.
        # The shell feels the beams and no kick from its own parts, and every part and screw stays where it is.
        assert (peak<1.5*force/spec['mass'][0]).all()
        for c,old in zip(cars,before):
            screws,parts,_=w.car_held(c);assert (parts[:,0]>.5).all() and (screws[:,1]>.9*old[:,1]).all()


def test_installed_measurements():
    car=_game().Assembly()
    from assembly import joint_array
    fitted=car.installed_joints();spec=car.spec();packed=joint_array(fitted)
    assert packed.shape==(len(fitted),6)
    direct=car_measure(spec,fitted);matrix=car_measure(spec,packed)
    for name in direct:np.testing.assert_array_equal(direct[name],matrix[name])
    invalid=packed.copy();invalid[0,4:]=[-1,50]
    try:car_measure(spec,invalid)
    except ValueError:pass
    else:raise AssertionError('invalid mixed clamp accepted')


def test_game_crush():
    from engine.test_engine import two_lanes
    game=_game();a=game.Assembly();v=56/3.6
    track,sa,sb=two_lanes((0,1),(0,-1));w=World(track)
    _assembled(w,a,sa-4,v);_assembled(w,a,sb-4,v)
    start=stopped=None;rebound=0.;old=w.car_state(0);dt=.0005
    gap=w.car_state(1)['position'][2]-old['position'][2];approach=0.
    for i in range(900):
        w.world_step(dt);now=w.car_state(0);events=w.world_events()
        pair=any(e[1]==1 for e in events)
        new_gap=w.car_state(1)['position'][2]-now['position'][2]
        relative=(new_gap-gap)/dt;gap=new_gap
        if pair and start is None:start=old;approach=-relative
        # The contact log records closing impulses only. Measure peak recoil
        # directly from both body origins before tyre forces arrest the rebound.
        if start:rebound=max(rebound,relative)
        if start and stopped is None and now['velocity'][2]<=0:stopped=now
        old=now
    assert start and stopped
    work=np.array(now['crush_energy_j'])
    left=work[0]+work[4];right=work[1]+work[5]
    print('full-width front lower/upper kJ',np.round(np.array([sum(work[:2]),sum(work[4:6])])/1000,2),flush=True)
    assert min(work[[0,1,4,5]])>0 and abs(left-right)<.05*(left+right)
    distance=stopped['position'][2]-start['position'][2]
    mean_g=start['velocity'][2]**2/(2*9.81*distance);duration=stopped['time']-start['time']
    print('56 km/h per vehicle, permanent crush m, stopping stroke m, duration s, mean g',
          round(now['residual_vehicle_crush_m'],3),round(distance,3),round(duration,4),round(mean_g,2),flush=True)
    assert .35<now['residual_vehicle_crush_m']<.55 and 20<mean_g<34 and .035<duration<.085
    print('peak separation speed / approach speed',rebound/approach,flush=True)
    assert 0<rebound/approach<.4


def test_game_pit():
    from copy import deepcopy
    a=_game().Assembly();a.act(dict(op='build',id='drift'));s=a.spec()
    w=World();_assembled(w,a,speed=37);w.car_input(0,[.14,1,0,1]);w.world_step(.7)
    w.car_input(0,[-.06,0,1,2]);w.world_step(1.1);old=w.car_state(0);bands=w.car_tread_bands(0)
    assert min(old['pad_wear'])>0 and min(old['disc_wear'])>0 and max(old['wear'])>0
    s=deepcopy(s);s['tyre_tread'][0]=.0031;s['tyre_temp'][0]=39;s['disc_mass'][1]*=1.1
    w.car_respec(0,s,tyres=[2],discs=[3],pads=[1]);new=w.car_state(0)
    for i in (0,2):
        assert new['wear'][i]==0 and new['tread_depth'][i]==s['tyre_tread'][i]
        for k in ('gas_temp','carcass_temp','tread_temp'):assert abs(new[k][i]-s['tyre_temp'][i])<1e-10
    after=w.car_tread_bands(0)
    np.testing.assert_array_equal(after[[1,3]],bands[[1,3]])
    for i in (0,2):
        np.testing.assert_allclose(after[i,:,0],s['tyre_temp'][i],atol=1e-10)
        np.testing.assert_array_equal(after[i,:,1],0.)
    for i in range(4):
        expected=(101325+s['tyre_pressure'][i])*(273.15+new['gas_temp'][i])/293.15-101325
        assert abs(expected-new['pressure'][i])<1e-6
    for i in (1,3):
        for k in ('wear','gas_temp','carcass_temp','tread_temp'):assert old[k][i]==new[k][i]
        assert new['disc_wear'][i]==0 and abs(new['disc_temp'][i]-20)<1e-10
    for i in (0,2):
        assert new['disc_temp'][i]==old['disc_temp'][i] and new['disc_wear'][i]==old['disc_wear'][i]
    assert new['pad_wear'][1]==0 and new['pad_wear'][0]==old['pad_wear'][0]
    assert all(old[k]==new[k] for k in ('oil_temp','coolant_temp','block_temp','engine_health'))
    assert np.max(np.abs(np.subtract(old['position'],new['position'])))<1e-9
    assert abs(old['rack_force'])>1 and math.isclose(old['steering_torque'],old['rack_force']*s['rack_per_rad'][0])


def test_assembly_reactions():
    game=_game()
    from assembly import Assembly, JOINED, SCREWS, clamp_at
    a=Assembly();w=World();_assembled(w,a,speed=38)
    def manoeuvre(trial):
        trial.car_joint_loads(0)
        trial.car_input(0,[.06,.8,0]);trial.world_step(.4)
        trial.car_input(0,[-.08,0,.85]);trial.world_step(.5)
        return trial.car_state(0),trial.car_joint_loads(0)
    nominal,loads=manoeuvre(w.world_copy())
    n=game.spot
    for key in ('rack.0','subframe.0','caliper.0'):              # panels hang on their own screws, see test_careless.py and test_tunnel.py
        assert loads[n(key),2]>100,key
    assert loads[n('head.0'),1]>1e4 and loads[n('head.0'),2]==0
    # Restore each left-bank fastener to the preload produced by a 1 N m wrench.
    group='head.0'
    for ids in JOINED[group].values():
        for i in ids:
            screw=SCREWS[i];v=a.screws[i];a.run(screw,v,a.position(i,clamp_at(screw,1))-v[0])
    w.car_joint(0,n(group),a.installed_joint(group))
    leaking,loads=manoeuvre(w)
    assert leaking['coolant_remaining']<nominal['coolant_remaining']
    assert leaking['velocity'][2]<nominal['velocity'][2] and leaking['gasket_gap'][0]>0
    assert leaking['gasket_gap'][1]==0 and loads[n(group),2]==0
    assert np.all(w.car_joint_loads(0)==0)
    assert w.car_joints(0)[n(group),1]==0


def test_wear_feedback():
    game=_game();a=game.Assembly();w=World();_assembled(w,a,speed=28)
    w.car_input(0,[.07,0,.8,4]);w.world_step(.2)
    w.car_joint(0,('link_in',0),[0,0,0,0]);w.world_step(.05)
    twin=w.world_copy()
    legacy=twin.car_joints(0)
    directional=twin.car_joint_loads(0)
    feedback=w.car_joint_feedback(0)
    assert feedback.shape==(len(a.joints()),6)
    np.testing.assert_array_equal(feedback,np.hstack((legacy,directional)))
    row=game.spot('link_in.0');assert feedback[row,2]==1
    assert feedback[game.spot('caliper.0'),5]>100
    assert a.by_joint(feedback)['link_in.0']==feedback[row].tolist()
    again=w.car_joint_feedback(0)
    assert np.all(again[:,[0,1,3,4,5]]==0) and again[row,2]==1
    assert np.all(w.car_joint_loads(0)==0)
    assert np.all(w.car_joints(0)[:,:2]==0)


def test_damaged_corner():
    game=_game();base=World();_assembled(base,game.Assembly(),speed=28)
    base.car_input(0,[0,0,0,4]);base.world_step(.1)
    results={}
    for mode in ('healthy','burst','missing','broken_link','bent_rim','bent_upright'):
        a=game.Assembly();w=base.world_copy()
        if mode=='missing':w.car_joint(0,('wheel',0),[0,0,0,0])
        elif mode=='broken_link':
            a.mark('lower_front.fl','broken',1.)
            for key in ('link_in.0','link_out.0'):w.car_joint(0,game.spot(key),a.installed_joint(key))
        elif mode=='bent_rim':
            a.mark('rim.fl','bent',.7);w.car_respec(0,a.spec())
        elif mode=='burst':
            a.mark('tyre.fl','burst',1.);w.car_respec(0,a.spec())
        elif mode=='bent_upright':
            a.dent('upright.fl','upright',.6,.6,[1,0,0],[1,0,1])
            spec=a.spec()
            # Keep the native input in SI while testing with either assembly revision.
            for field,name in [('wheel_camber','camber'),('wheel_toe','toe')]:
                if spec[field][0]==a.harm['upright.fl'][name]:
                    spec[field][0]=math.radians(spec[field][0])
            w.car_respec(0,spec)
        history=[];spark=0.
        for _ in range(120):
            w.world_step(.01);s=w.car_state(0)
            history.append([s['acceleration'][1],s['spin_speed'][0],s['toe_deg'][0]])
            for event in w.world_scrapes():
                assert event[5]>=0 and event[6]>0
                spark=max(spark,event[5]*event[6])
        results[mode]=(s,np.asarray(history),spark)
    stock,quiet,clean=results['healthy']
    assert clean==0 and abs(stock['yaw'])<.001
    for mode in ('burst','missing','broken_link'):
        s,h,contact=results[mode]
        assert contact>1000,mode
        if mode!='broken_link':assert abs(s['yaw']-stock['yaw'])>.01,mode
        else:
            # The unsupported upright oscillates. Require .05 s of toe excursion and lasting collapse.
            assert np.count_nonzero(np.abs(h[:,2]-quiet[:,2])>1)>=5,mode
            assert abs(s['camber_deg'][0]-stock['camber_deg'][0])>1 and s['travel'][0]-stock['travel'][0]>.04,mode
        assert s['velocity'][2]<stock['velocity'][2]-.05,mode
    assert results['missing'][0]['load'][0]==0 and results['burst'][0]['pressure'][0]==0
    assert abs(results['bent_upright'][0]['toe_deg'][0]-stock['toe_deg'][0])>1
    assert abs(results['bent_upright'][0]['yaw']-stock['yaw'])>.01
    damaged=results['bent_rim'][1][20:];quiet=quiet[20:];oscillation=np.diff(damaged[:,0])
    assert np.std(oscillation)>5*np.std(np.diff(quiet[:,0]))
    frequencies=np.fft.rfftfreq(len(oscillation),.01)
    peak=frequencies[np.argmax(abs(np.fft.rfft(oscillation)))]
    expected=abs(np.mean(damaged[:,1]))/(2*math.pi)
    assert abs(peak-expected)<2/(len(oscillation)*.01),(peak,expected)


def test_strike_converges():
    """What a wheel bearing bears in a strike at the full, half and quarter step of a contact. The highest single value rings between the wheel and its
    links and depends on where a step falls. The greatest mean over three swings of the wheel on its links, by its mass and the tubes of the car itself, does not."""
    arena=_game()
    sys.path.insert(0,str(Path(arena.__file__).resolve().parents[1]/'loop_benchmark'))
    from wall import road, START
    assembly=arena.Assembly();spec=assembly.spec();swing=[]
    for c in (1,3):
        rate=0.
        for a,b,(r,t,E,_) in zip(*(np.reshape(spec[n],(4,5,-1))[c] for n in ('link_in','link_out','link_tube'))):
            length=np.linalg.norm(b-a);rate+=E*math.pi*(r*r-(r-t)**2)/length*((b-a)[0]/length)**2
        swing.append(2*math.pi*math.sqrt((spec['upright_mass'][c]+spec['wheel_mass'][c])/rate))
    assert all(.002<t<.003 for t in swing),swing
    # One speed is chance, so each angle takes the mean of three. Between 97 and 101 km/h at 25 degrees a link is loaded just to its strength: it holds at one step and
    # gives at the next, which moves the load of the rear bearing by up to a third in dd92b2b and by up to 57 % in 5caded1. That says nothing about the step, so the speeds stay below.
    for speeds,deg in (((172,180,188),5),((85,90,95),25)):
      several=[]
      for kmh in speeds:
        seen=[]
        for h in (.0005,.000125,.0000625,.00003125):          # the step of a car that drives, then the contact step and its half and quarter
            w=World(road(deg),step=h);i=_assembled(w,assembly,START,kmh/3.6)
            for _ in range(2000):
                vx,_,vz=w.car_state(i)['velocity'];w.car_input(i,[0,np.clip(.25+(kmh/3.6-math.hypot(vx,vz))*.5,0,1),0]);w.world_step(.002)
                if any(row[1]==-1 for row in w.world_events()):break
            else:raise AssertionError('no strike')
            w.car_input(i,[0,0,0]);w.car_joint_feedback(i);load=[[0.,0.]]
            for _ in range(round(.2/h)):
                w.world_step(h);r=w.car_joint_feedback(i)[JOINTS['hub']][[1,3]];load.append(np.hypot(.5*(r[:,3]+r[:,4]),r[:,5]))
            total=np.cumsum(load,0);n=[round(3*t/h) for t in swing];seen.append([(total[k:,q]-total[:-k,q]).max()/k for q,k in enumerate(n)])
        several.append(seen)
      seen=np.mean(several,0);off=np.abs(seen/seen[-1]-1);print(f'{speeds} km/h {deg} degrees: front and rear bearing over three swings, kN',(seen/1e3).round(2).tolist())
      assert (off[2]<.015).all() and (off[1]<.025).all() and (off[0]<.10).all(),off      # no contact is worked out in the first of the four: World::step cuts it to `contact_step`


def test_struck_side():
    arena=_game()
    sys.path.insert(0,str(Path(arena.__file__).resolve().parents[1]/'loop_benchmark'))
    from wall import road, START
    assembly=arena.Assembly()
    for kmh,deg in ((100,5),(180,5),(100,10),(100,20),(100,25),(195,25)):
        w=World(road(deg))
        i=_assembled(w,assembly,START,kmh/3.6)
        first=None
        for tick in range(1100):
            state=w.car_state(i)
            vx,_,vz=state['velocity']
            gas=np.clip(.25+(kmh/3.6-math.hypot(vx,vz))*.5,0,1)
            w.car_input(i,[0,gas if first is None else 0,0])
            w.world_step(.01)
            if first is None and any(row[1]==-1 for row in w.world_events()):first=tick
            if first is not None and tick==first+15:
                fresh=w.car_state(i)
                assert not np.reshape(fresh['link_shortening'],(4,5))[[0,2]].any()
            if first is not None and tick>=first+200:break
        assert first is not None
        state=w.car_state(i);damage=np.reshape(state['link_shortening'],(4,5))
        rows=w.car_joints(i)
        bearings=rows[JOINTS['hub']]
        lost=np.logical_or(bearings[:,2],rows[JOINTS['wheel'],2])
        if kmh<=100 or deg<=10:
            assert not lost[0] and not lost[2] and not damage[[0,2]].any()
        if deg<=10:
            assert not lost.any() and not np.any(state['link_fractured'])
            assert not np.any(state['burst']) and state['rim_crush_m'][1]>0
            if deg==10:
                assert damage[1,4]>.002  # larger than typical total toe adjustment
                w.car_respec(i,assembly.spec(),links=[9])
                fresh=np.reshape(w.car_state(i)['link_shortening'],(4,5))
                assert fresh[1,4]==0 and np.allclose(fresh[3],damage[3],atol=1e-9)
        elif kmh==100:
            assert (any(state['link_fractured'][5:10]) or
                    (state['burst'][1] and damage[1,4]>.02)) and not lost[3]
        else:
            # Each mounting carries its own instantaneous force. A speed at the
            # front bumper does not prescribe the rear mounting's peak load.
            assert lost[1] and not lost[[0,2]].any()
            for joint in ('wheel','hub'):
                loads=rows[JOINTS[joint]]
                ultimate=np.array([assembly.installed_joint(f'{joint}.{k}')[3] for k in range(4)])
                np.testing.assert_array_equal(loads[:,2].astype(bool),loads[:,0]>ultimate)

def test_fitted_tube():
    spec=reference();raw=pack(spec);fitted=raw.copy()
    fitted[SPEC['link_set'].start+4]=.001
    w=_start(setup=fitted)
    assert abs(w.car_state(0)['link_shortening'][4]-.001)<1e-10
    w.car_respec(0,raw)
    assert w.car_state(0)['link_shortening'][4]==0.
    invalid=raw.copy();invalid[SPEC['link_tube']][:4]=[.01,.02,205e9,700e6]
    try:w.car_respec(0,invalid)
    except ValueError:pass
    else:raise AssertionError('oversize wall accepted')
    assert w.car_state(0)['link_shortening'][4]==0.
    # The eye-to-eye distance of a disconnected rod cannot locate the upright.
    absent=raw.copy();absent[SPEC['link_len'].start+9]=9
    w.car_joint(0,('link_out',9),[0,0,0,0]);w.car_respec(0,absent)
    assert w.car_joints(0)[JOINTS['link_out'].start+9,2]
    end=('link_out',9);installed={end:[1,0,1.6e5,1.8e5]}
    with np.testing.assert_raises(ValueError):w.car_respec(0,absent,links=[9],joints=installed)
    assert w.car_joints(0)[JOINTS['link_out'].start+9,2]
    w.car_respec(0,raw,links=[9],joints=installed);w.world_step(.0005)
    load=w.car_joints(0)[JOINTS['link_out'].start+9]
    assert not load[2] and load[0]<9000  # settled static link, no 53 kN refit jolt


def _run(name):
    globals()[name]()
    return name


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--section',choices=('cpp','python','driving'),help='split the short checks for scheduling')
    parser.add_argument('--sanitize',action='store_true')
    parser.add_argument('--rubbing',action='store_true',help='print the assembled side-contact grid')
    parser.add_argument('--endurance',action='store_true')
    parser.add_argument('--game-budget',action='store_true')
    parser.add_argument('--short',action='store_true',help='exclude the 30-minute endurance case')
    parser.add_argument('--cruise',action='store_true',help='run the 30-minute cruise case')
    parser.add_argument('--jobs',type=int,choices=range(1,9),default=4)
    args=parser.parse_args()
    if args.rubbing:native(extra=('rubbing',))
    elif args.cruise:test_endurance()
    elif args.endurance:balanced_endurance()
    elif args.game_budget:
        with one_core():benchmark_game()
    elif args.sanitize:
        test_laws(True)
        native(True)
    else:
        start=time.monotonic()
        # Cold compilers can start a linker and assembler of their own. Finish
        # the two native builds serially before forking the Python checks.
        for check in ((test_laws,test_review) if args.section in (None,'cpp') else ()):
            check();print(check.__name__,'passed',flush=True)
        cases=[k for k in globals() if k.startswith('test_') and k not in ('test_laws','test_review')
               and not (args.short and k=='test_endurance')]
        if args.section=='cpp':sys.exit(0)
        laps={'test_game_save','test_game_push'}
        if args.section:cases=[name for name in cases if (name in laps)==(args.section=='driving')]
        with ProcessPoolExecutor(args.jobs,mp_context=multiprocessing.get_context('fork' if 'fork' in multiprocessing.get_all_start_methods() else 'spawn')) as pool:
            for name in pool.map(_run,cases):print(name,'passed',flush=True)
        if args.section!='driving':
            with one_core():benchmark()
        print('elapsed s',round(time.monotonic()-start,2))

