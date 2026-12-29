"""Offline room acceptance. Run with nice -n 15 python3 test_rooms.py [--endurance].

Only ordinary player traffic is timed. All requests use locally issued sessions.
The source copy, simulated garages, learned drivers and databases are disposable.
"""
import argparse
import concurrent.futures as futures
import contextlib
import io
import json
import math
import multiprocessing
import os
from pathlib import Path
import random
import shutil
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import types
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[key] = '1'
if hasattr(os, 'nice'):
    current = os.nice(0)
    if current < 15:
        os.nice(15 - current)

failures = []


def check(name, ok, detail):
    print(f'{"PASS" if ok else "FAIL"} {name} | {detail}', flush=True)
    if not ok:
        failures.append(name)


def snapshot(root):
    root.mkdir()
    shutil.copy2(HERE/'requirements.txt',root/'requirements.txt')
    for path in HERE.glob('*.py'):
        shutil.copy2(path, root / path.name)
    for name in ('engine', 'physics', 'parts', 'race'):
        shutil.copytree(HERE / name, root / name,
                        ignore=shutil.ignore_patterns('.cache', '__pycache__'))
    # The binding fingerprints the compiler and copied sources again at import.
    # Retain only shared libraries. Driver measurements deliberately start cold.
    for binary in (HERE/'engine/.cache/engine').glob('engine-*'):
        if binary.suffix in ('.so','.dylib') and binary.is_file():
            dest=root/'engine/.cache/engine'/binary.name
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(binary,dest)



def api_at(root):
    sys.path.insert(0, str(root))
    import arena
    return arena


def app_at(root, api):
    return api.Arena(api.Journal(root / 'journal.sqlite'), api.Garage(root / 'garages'))


def entrant(app, title, code=None, owner=None):
    return app.request(dict(op='join' if code else 'host', name=title, code=code,
                            owner=owner, external=True))


def enter_grid(app, count):
    host = entrant(app, 'Team 0')
    players = [host] + [entrant(app, f'Team {i}', host['room']) for i in range(1, count)]
    room = app.rooms[host['room']]
    # Exactly count entrants. Production start adds another five computer opponents.
    for i, car in enumerate(room.cars):
        car.study()
        car.driver.seed = float(i)
    room.run = 'racing'
    room.last = time.monotonic()
    return room, players


def db_size(app):
    with contextlib.closing(sqlite3.connect(app.journal.path)) as db:
        rows = db.execute('select count(*) from journal').fetchone()[0]
    return rows, app.journal.path.stat().st_size


def process_memory():
    """Resident KiB on Linux, otherwise peak resident KiB where available."""
    status = Path('/proc/self/status')
    if status.is_file():
        for line in status.read_text().splitlines():
            if line.startswith('VmRSS:'):
                return 'resident KiB', int(line.split()[1])
    try:
        import resource
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return 'peak KiB', int(peak / 1024 if sys.platform == 'darwin' else peak)
    except ImportError:
        return 'unavailable', None


# Straight on where the road bends away: metre 8160, over the edge and into the rail after 87 m, about 33 degrees to it, front left corner first.
CRASH=(8160.,60.)           # station m, speed m/s
def loosen(api,car,share):
    """The nuts of the front left wheel at this share of their torque, by hand in the garage."""
    from parts.tables import SCREWS
    from workshop import wrench
    for nut in api.PARTS['rim.fl']['fasteners']:
        screw = SCREWS[nut]
        if screw['joint'] != 'wheel.0': continue
        car.assembly.act(dict(op='turn', id=nut, tool=wrench(screw), turns=-30))
        car.assembly.act(dict(op='torque', id=nut, tool=wrench(screw), target=share*screw['torque']))
    car.joints[api.spot('wheel.0')] = car.assembly.installed_joint('wheel.0')


def place(api,room,car,station,offset,speed):
    room.world.car_remove(car.car)
    car.car = room.world.car_add(car.spec, station, offset, speed)
    for joint, state in car.joints.items():
        room.world.car_joint(car.car, joint, state)
    car.assembly.board(room.world, car.car)
    car.refresh(room.world)
    car.swing = car.y-api.LINE[api.index(station)]


def one_wheel(root,api,dice,torque,speed=None,seconds=65.):
    """One car with the nuts of its front left wheel at a share of their torque. With a speed it rolls into the rail of CRASH, without one its driver drives.
    The dice are the room's own, and place, speed and steering differ a little with them. Returns what became of the wheels."""
    from slack import SPOTS
    api=sys.modules[api] if isinstance(api,str) else api;random.seed(dice);r=random.Random(dice);app=app_at(root/f'{dice} {torque} {speed}',api);room,players=enter_grid(app,1);car=room.cars[0];loosen(api,car,torque)
    holds={j:car.assembly.installed_joint(j)[3] for j in ('wheel.0','hub.0')};steer=r.uniform(-.02,.02)
    place(api,room,car,CRASH[0] if speed else 3200.,r.uniform(-.3,.3),(speed or 24.)*r.uniform(.97,1.03))
    clock=types.SimpleNamespace(monotonic=lambda b=room.last:b+room.t);free=0;gone=blow=None;from_=car.s;most={};read=room.world.car_joint_feedback
    def seen(i):
        a=read(i)
        for j in holds:most[j]=max(most.get(j,0.),a[SPOTS[j],0])
        return a
    room.world.car_joint_feedback=seen
    with mock.patch.object(api,'time',clock):
        for tick in range(round(seconds/api.TICK)):
            room.last=room.wall=clock.monotonic()
            if tick%40==0:app.request(dict(op='action',key=players[0]['agent'],**(dict(controls=dict(steer=steer,throttle=0.,brake=0.)) if speed else dict(mode='Push',pace=.95))))
            room.step()
            if car.gone:break                    # towed away
            off=bool(room.world.car_uprights(car.car)[:,7].any());free+=off
            if off and gone is None:gone=(car.s-from_)/1000;blow=car.impact
    took={j:most[j]/holds[j] for j in holds};lost=[next(n for n,k in SPOTS.items() if k==j) for j in car.lost]
    return dict(free=free,wrecked=car.wrecked,lost=lost,studs=took['wheel.0'],hub=took['hub.0'],impact=car.impact,km=(car.s-from_)/1000,gone=gone,blow=blow)


def wheel_and_blow(root,api,dice=range(1,7),jobs=4):
    """What takes a wheel off in a crash, with six fixed sets of dice, all of which must agree. A blow goes through studs, hub and arms one after the other.
    The hub gives way at 145 kN and the five studs at 389 kN, whatever the torque of their nuts, so the hub is what parts, and slack nuts only add to the blow.
    What slack nuts do lose is the road's own work: at 5 % of their torque they turn off by themselves within a kilometre.
    At 60 m/s that is so every time. At 45 m/s the blow is near what an arm bears as well, and a bolt in shear parts for good after .45 of its diameter (5.4 mm for M12, Crawford and Kulak
    1971): where the bolts of an arm go first, the corner folds and the hub is spared. The hub tore in 21 of 24 such crashes; that at most half of 16 do is then left to chance 3 times in 10,000."""
    tell=lambda l:f'front left studs at most {max(x["studs"] for x in l):.2f} and hub {max(x["hub"] for x in l):.2f} of what they hold, impact {min(x["impact"] for x in l):.0f} to {max(x["impact"] for x in l):.0f} m/s, parted {[" ".join(j for j in x["lost"] if j[:3] in ("hub","whe","lin")) for x in l]}'
    off=lambda x:x['wrecked'] and x['free']>0 and any(j.startswith('hub') for j in x['lost']) and not any(j.startswith('wheel') for j in x['lost']) and x['studs']<.8
    crashes=(('nuts at 12 % and a crash',.12,CRASH[1],dice),('the same crash at three quarters of the speed',.12,.75*CRASH[1],range(1,17)),('the same crash with tight nuts',1.,CRASH[1],dice))
    # Each car in a process of its own, for the dice belong to the whole process.
    with futures.ProcessPoolExecutor(jobs,mp_context=multiprocessing.get_context('fork')) as pool:
        ran=[(name,[pool.submit(one_wheel,root,api.__name__,d,torque,speed,1.5+90/speed) for d in some]) for name,torque,speed,some in crashes]
        calm=[pool.submit(one_wheel,root,api.__name__,d,.12) for d in dice];slack=[pool.submit(one_wheel,root,api.__name__,d,.05,None,45.) for d in dice]
        for name,l in ran:
            l=[x.result() for x in l];slow='quarters' in name;studs=all(x['studs']<.8 and not any(j.startswith('wheel') for j in x['lost']) for x in l)
            check(name+(': most tear a hub, all studs hold' if slow else ': a hub tears, the studs hold'),studs and sum(map(off,l))>(len(l)//2 if slow else len(l)-1),f'{sum(map(off,l))} of {len(l)}; '+tell(l))
        l,s=([x.result() for x in y] for y in (calm,slack))
    check('nuts at 12 % and no crash: the wheel stays on',not any(x['free'] or x['lost'] or x['wrecked'] for x in l) and min(x['km'] for x in l)>1.5,f'{min(x["km"] for x in l):.1f} km or more in 65 s; '+tell(l))
    check('nuts at 5 % and no crash: they turn off and the wheel leaves',all('wheel.0' in x['lost'] and x['gone'] and x['gone']<1. and x['blow']<1. for x in s),
          f'after {[round(x["gone"] or 0.,2) for x in s]} km, hardest blow before that {max(x["blow"] or 0. for x in s):.1f} m/s; '+tell(s))


def endurance(root, api, crash_only=False):
    random.seed(1)
    app = app_at(root, api)
    room, players = enter_grid(app, 5)
    beginning = [a.saved for a in room.cars]
    fuel_setting = [a.assembly.set['fuel'] for a in room.cars]
    rng = random.Random(514)
    # A resumed, staggered field gives two independent line crossings, a pit
    # approach, an incident and a slower entrant with 30 minutes left to drive.
    pitcar = room.cars[0]
    finish = api.LAPS * api.LENGTH
    positions = [(api.pit.BOX-36, api.pit.SIDE, 4.), (.5*api.LENGTH, 0., 12.),
                 (CRASH[0], 0., CRASH[1]), (finish-4000., 0., 26.), (finish-3000., 0., 26.)]
    # Exercise a real detached rotor even if a fully tightened wheel survives the hit.
    # Use the workshop and let the native joint carry the load until it fails.
    loosen(api,room.cars[2],.12)
    for car, position in zip(room.cars, positions):
        place(api,room,car,*position)
    wear_expected = {}
    # Upper bound for a wheel spinning about its axle. Give one rotor all the
    # chemical energy of five 90 L tanks, plus a generous 10 km descent and
    # initial translation for five 2,500 kg cars. The actual drop is far smaller.
    energy_bound=len(players)*(90*.745*44e6 + 2500*9.81*10000 + .5*2500*100**2)
    inertias=[c.spec[api.SPEC['wheel_spin_inertia']] for c in room.cars]
    peak_spin=(0.,0.,0,0.)
    free_samples=0
    free_peak=0.
    original_close = room.close
    def capture(car):
        targets = {}
        for i, corner in enumerate(api.CORNERS):
            part = 'tyre.'+corner
            if car.assembly.on[part]:
                old = car.assembly.worn[part]
                start = car.wear_base.get('wear',(0.,)*4)[i]
                remaining=(1-car.raw['wear'][i])/max(1.e-12,1-start)
                targets[part] = 1-(1-old)*max(0.,min(1.,remaining))
        wear_expected[car.id] = targets
        original_close(car)
    room.close = capture
    last_moving = 0.
    base = room.last
    clock = types.SimpleNamespace(monotonic=lambda: base + room.t)
    max_records = [0]*4
    crossings, checkpoints = {}, []
    files_and_memory = []
    first_stop = None
    any_crash = False
    # Room.serve normally advances to receipt time. Here a virtual clock has
    # already reached each receipt, so the next fixed step happens exactly once.
    with mock.patch.object(api, 'time', clock):
        for tick in range(2600 if crash_only else 72000):
            room.last = room.wall = clock.monotonic()
            if tick % 40 == 0:
                for i, (car, player) in enumerate(zip(room.cars, players)):
                    if car.finish is not None:
                        continue
                    args = dict(mode=('Balanced','Save fuel','Push','Balanced','Balanced')[i],
                                line=rng.uniform(-.15,.15), pace=(.9,.25,.95,.83,.85)[i])
                    if i == 0 and tick == 0:
                        args['pit'] = dict(tyres=True, compound='Soft', fuel=3, repair=True)
                    if i == 2 and room.t <= 4:
                        args['controls'] = dict(steer=0., throttle=0., brake=0.)
                    app.request(dict(op='action',key=player['agent'],**args))
            before = [a.s for a in room.cars]
            room.step()
            if any(not c.gone and c.finish is None and c.speed>1 for c in room.cars):
                last_moving = room.t
            for i, car in enumerate(room.cars):
                if before[i] < api.LAPS*api.LENGTH <= car.s and i not in crossings:
                    crossings[i] = room.t-api.TICK + api.TICK*(api.LAPS*api.LENGTH-before[i])/(car.s-before[i])
                if car is room.cars[2] and room.t<65 and not car.gone:
                    separated=room.world.car_uprights(car.car)[:,7]
                    for wheel,(inertia,speed) in enumerate(zip(inertias[i],car.raw['spin_speed'])):
                        energy=.5*inertia*speed**2
                        if energy>peak_spin[0]:peak_spin=(energy,room.t,wheel,speed)
                        if separated[wheel]:
                            free_samples+=1
                            free_peak=max(free_peak,energy)
                if tick % 40 == 0:
                    # Serialise every public numeric channel with the strict JSON encoder.
                    json.dumps(car.data(), allow_nan=False)
                for j, size in enumerate((len(car.hits),len(car.impacts),len(car.bumps),len(car.events))):
                    max_records[j] = max(max_records[j],size)
                any_crash |= car.impact > 1.2
            if first_stop is None and pitcar.stops:
                first_stop = (round(room.t,2), pitcar.compound())
            app.keep(room)
            if tick % 12000 == 11999:
                learned = Path(api.driving._KEEP)
                files_and_memory.append((round(room.t), len(list(learned.glob('*.json'))),
                                         len(list((root/'garages').glob('*.json'))), process_memory()))
                checkpoints.append((round(room.t), db_size(app), len(room.fresh),len(room.loose),
                                    [len(a.messages)+len(a.events) for a in room.cars]))
    retired=room.cars[2]
    check('detached wheel in crash fixture',retired.wrecked and free_samples>0 and
          any(api.joint_group(j) in ('wheel','hub') for j in retired.lost),
          f'team 2 wrecked {retired.wrecked}, separated joints {retired.lost}, '
          f'{free_samples} free-wheel samples, peak {free_peak:.0f} J')
    energy,when,wheel,omega=peak_spin
    check('rotor energy after the provoked crash',energy<=energy_bound,
          f'corner {wheel} peak {omega:.1f} rad/s at {when:.3f} s, {energy:.5g} J versus entire grid budget {energy_bound:.5g} J')
    if crash_only:return
    check('30 minutes finite', abs(room.t-1800)<1e-5 and room.t-last_moving<=api.TICK,
          f'{room.t:.3f} sim s, last moving {last_moving:.2f} s, 72000 ticks, storage (rows, bytes) and queues {checkpoints}')
    print(f'MEASURE retention at five-minute intervals | (seconds, learned files, garage files, memory) {files_and_memory}')
    check('bounded impact buffers', all(a<=b for a,b in zip(max_records,(24,16,200,128))),
          f'peak hits / impacts / dents / undrained events {max_records}')
    check('pit service and collision', first_stop is not None and first_stop[1]=='Soft' and any_crash,
          f'first service {first_stop}, peak impact {max(a.impact for a in room.cars):.2f} m/s')
    finishers = [room.cars.index(a) for a in room.order() if room.cars.index(a) in crossings]
    check('finish order', len(crossings)>=2 and finishers==sorted(crossings,key=crossings.get),
          f'independent crossing seconds {crossings}, classified {finishers}')
    for i,(a,p) in enumerate(zip(room.cars,players)):
        # Explicitly withdraw remaining entrants at the end of the 30-minute session.
        if a.finish is None:
            room.last=time.monotonic()
            app.request(dict(op='leave',key=p['manager']))
        saved=api.Garage(root/'garages').car(a.owner)
        expected=a.assembly.save()
        expected['adjusters'].pop('fuel',None)
        actual=saved.save()
        actual['adjusters'].pop('fuel',None)
        check(f'stint persistence team {i}', actual==expected and saved.set['fuel']==fuel_setting[i]
              and saved.save()!=beginning[i] and all(abs(saved.worn[k]-v)<1e-6
                  for k,v in wear_expected[a.id].items()),
              f'fuel on track {a.fuel:.2f} L, garage {saved.set["fuel"]:.2f}/{fuel_setting[i]:.2f} L, '
              f'wear {max(saved.worn.values()):.5f}, damaged parts {len(saved.harm)}')
    hurt = max(room.cars,key=lambda c:len(c.assembly.harm))
    if hurt.assembly.harm:
        app.garage.request(dict(owner=hurt.owner,op='service',scope='all'),crew=('adjust','service','measure'))
        repaired=api.Garage(root/'garages').car(hurt.owner)
        check('post-crash garage repair', repaired.inspect()['ready'],
              f'{len(hurt.assembly.harm)} damaged parts before service, ready={repaired.inspect()["ready"]}')
    else:
        check('post-crash garage repair',False,'no damage to repair in this run')


def console_type():
    from race_server import Console
    return Console


def post(app, data, *, path='/arena', length=None):
    # Exercise Console.do_POST and its inherited header, JSON and status writers.
    body=data if isinstance(data,bytes) else json.dumps(data).encode()
    handler=object.__new__(console_type())
    handler.server=types.SimpleNamespace(arena=app,garage=app.garage,server_port=8081)
    handler.path=path;handler.request_version='HTTP/1.1'
    handler.headers={'Host':'127.0.0.1:8081','Content-Length':str(len(body) if length is None else length)}
    handler.rfile=io.BytesIO(body);handler.wfile=io.BytesIO()
    handler.do_POST()
    header,payload=handler.wfile.getvalue().split(b'\r\n\r\n',1)
    return int(header.split()[1]),payload


class TimedLock:
    def __init__(self, lock):
        self.lock=lock;self.local=threading.local();self.wait=[];self.held=[]

    def __enter__(self):
        start=time.perf_counter();self.lock.acquire()
        now=time.perf_counter();self.wait.append(now-start)
        stack=getattr(self.local,'stack',None)
        if stack is None:self.local.stack=stack=[]
        stack.append(now)
        return self

    def __exit__(self,*exc):
        self.held.append(time.perf_counter()-self.local.stack.pop())
        self.lock.release()


def quantiles(values):
    # Nearest-rank empirical quantiles, in milliseconds.
    if not values:return (0.,0.)
    ordered=sorted(values)
    return tuple(round(1000*ordered[math.ceil(p*len(ordered))-1],3) for p in (.50,.99))


def workload(root,api,nrooms,warm=True,seconds=2):
    console_type()  # the live server imports its handler before starting client threads
    app=app_at(root,api)
    grids=[enter_grid(app,8) for _ in range(nrooms)]
    app.garage.parts  # exclude the one-time workshop drawing build from steady racing
    steps=[];native=[];sqlite_reads=[];cpu=[];decisions=[];attrition=[];plans=[]
    native_cpu=[]
    def timer(target,method,values):
        original=getattr(target,method)
        def call(*args,**kwargs):
            begin=time.perf_counter()
            thread_start=time.thread_time() if method=='world_step' else 0.
            try:return original(*args,**kwargs)
            finally:
                values.append(time.perf_counter()-begin)
                if method=='world_step':native_cpu.append(time.thread_time()-thread_start)
        setattr(target,method,call)
    timer(app.journal,'read',sqlite_reads)
    import driver
    original_plan = driver.plan
    timer(driver,'plan',plans)
    for room,players in grids:
        # Steady input at the rolling start, freshly issued by each owner.
        for car in room.cars:
            car.mode='Balanced';car.last=time.monotonic()
            if warm:car.driver.limit(car.mode)
        room.lock=TimedLock(room.lock)
        timer(room,'step',steps);timer(room.world,'world_step',native)
        timer(room,'decide',decisions);timer(room,'attrition',attrition)
    plans.clear()
    barrier=threading.Barrier(8*nrooms+1)
    start=[0.]
    def client(i,player):
        barrier.wait()
        lat=[];late=[];bodies=[];slot=0
        while slot<20*seconds:
            due=start[0]+slot*.05+i*.05/8
            time.sleep(max(0.,due-time.perf_counter()))
            before=time.perf_counter();own_cpu=time.thread_time()
            status,body=post(app,dict(op='observe',key=player['agent']))
            after=time.perf_counter();cpu.append(time.thread_time()-own_cpu)
            assert status==200
            # Network clients decode in their own interpreter. Validate every body
            # after timing so this in-memory transport does not charge their GIL to the host.
            bodies.append(body);lat.append(after-before);late.append(after-due)
            # Drop missed poll slots; a slow client never builds a request backlog.
            slot=max(slot+1, math.ceil((after-start[0]-i*.05/8)/.05))
        return lat,late,bodies
    with futures.ThreadPoolExecutor(max_workers=nrooms*8) as pool:
        jobs=[pool.submit(client,i,p) for _,ps in grids for i,p in enumerate(ps)]
        start[0]=time.perf_counter()+.03
        for room,_ in grids:
            room.last=start[0];room.t=0.;app.run_room(room)
        wall_start=time.perf_counter()
        barrier.wait()
        replies=[j.result() for j in jobs]
    elapsed=time.perf_counter()-wall_start
    clocks=[r.t for r,_ in grids]
    overhead=(sum(r.live.cpu for r,_ in grids)+sum(cpu)-sum(native_cpu))/elapsed/nrooms
    app.shutdown()
    driver.plan = original_plan
    sizes=[]
    for player,(_,_,bodies) in zip((p for _,ps in grids for p in ps),replies):
        for body in bodies:
            assert json.loads(body)['car']['id']==player['car']['id']
            sizes.append(len(body))
    lat=[s for times,_,_ in replies for s in times]
    late=[s for _,times,_ in replies for s in times]
    waits=[x for r,_ in grids for x in r.lock.wait];holds=[x for r,_ in grids for x in r.lock.held]
    check(f'{nrooms} live room clocks', all(abs(t-(wall_start+elapsed-start[0]))<.25 for t in clocks),
          f'virtual {clocks} vs wall {wall_start+elapsed-start[0]:.3f} s')
    if warm:
        check(f'{nrooms} room answer budget',quantiles(lat)[1]<20,f'handler p99 {quantiles(lat)[1]:.3f} ms (target <20 ms)')
        check(f'{nrooms} room CPU budget',overhead<1/3,f'{overhead:.3f} cores/room outside integration (target <1/3)')
    print(f'MEASURE {nrooms} rooms x 8 cars/clients at 20 Hz ({"warm" if warm else "cold mode plans"}) | replies {len(lat)}/{160*nrooms*seconds}, '
          f'mean bytes {sum(sizes)//len(lat)}, clocks {[round(t,3) for t in clocks]}, '
          f'p50/p99 ms: answer {quantiles(lat)}, from due {quantiles(late)}, '
          f'room step {quantiles(steps)}, native {quantiles(native)}, room lock wait {quantiles(waits)}, '
          f'held {quantiles(holds)}, journal read {quantiles(sqlite_reads)}, '
          f'driver decision {quantiles(decisions)}, attrition {quantiles(attrition) if attrition else None}, '
          f'plans during run {len(plans)}, longest {1000*max(plans,default=0):.1f} ms, '
          f'mean handler thread CPU {1000*statistics.mean(cpu):.3f} ms, outside physics {overhead:.3f} cores/room',flush=True)


def live_contracts(root,api):
    import look
    app=app_at(root,api)
    room,players=enter_grid(app,2)
    a,b=room.cars
    for car in room.cars:car.driver.limit(car.mode)
    app.run_room(room)
    live=room.live
    try:
        start=room.t
        time.sleep(.15)
        check('unpolled shared clock',room.t>start,f'{start:.3f} -> {room.t:.3f} s')
        owner=players[0]
        with futures.ThreadPoolExecutor(1) as pool:
            with room.lock:
                read=pool.submit(app.request,dict(op='observe',key=owner['agent']))
                done,_=futures.wait([read],timeout=.15)
            packet=read.result()
        check('reader while world locked',bool(done),f'snapshot clock {packet["clock"]:.3f} s')
        # Force one wall-time debt without blocking the reader. At most four ticks
        # may run, with the remainder accounted as lag for both roles.
        def fall_behind(stamp):
            room.last=stamp-.5
        live.submit(fall_behind)
        time.sleep(.1)
        lag=app.request(dict(op='observe',key=owner['agent']))['lag']
        check('bounded catch-up reports debt',lag>=.39,f'0.5 s debt, reported lag {lag:.3f} s')
        packet['grid'].clear()
        check('snapshot copy isolation',len(app.request(dict(op='observe',key=owner['agent']))['grid'])==2,
              'subsequent reader retained both entries')
        app.request(dict(op='action',key=owner['agent'],seq=4,line=.2))
        try:app.request(dict(op='action',key=owner['agent'],seq=3,line=-.2))
        except ValueError:pass
        check('out-of-order action',a.line==.2 and a.action_seq==4,f'accepted sequence {a.action_seq}, line {a.line}')
        # Drain a full burst at one timestamp without scheduling wall-time sleeps.
        budget=api.LiveRoom(app,room)
        with mock.patch.object(api,'time',types.SimpleNamespace(monotonic=lambda:instant)):
            instant=100.
            budget.register(a);budget.register(b)
            for _ in range(4):budget.admit_action(a)
            rejected=False
            try:budget.admit_action(a)
            except api.ActionRate:rejected=True
            budget.admit_action(b)
            instant+=api.TICK+1.e-9
            budget.admit_action(a)
        check('per-driver action allowance',rejected and budget.budgets[b.id][1]==3,
              'four immediately, fifth refused, another team unaffected, one replenished after 25 ms')
        def expire(stamp):
            live.presence[b.id]=stamp-61
        live.submit(expire)
        limit=time.monotonic()+2
        while players[1]['manager'] in app.access and time.monotonic()<limit:time.sleep(.01)
        check('60 s driver expiry',b.settled and players[1]['agent'] not in app.access,
              f'finish {b.finish}, pending saves {len(room.ended)}')
        def abandon_page(stamp):
            room.solo=True;live.pages[a.id]=stamp-4
        live.submit(abandon_page)
        time.sleep(.12);paused=room.t;time.sleep(.12)
        check('solo page lease',room.t==paused,f'without page {paused:.3f} -> {room.t:.3f}')
        app.request(dict(op='state',key=owner['manager']))
        time.sleep(.16)
        check('solo page resumes clock',room.t>paused,f'resumed at {room.t:.3f}')
        for lost in ('piston.1','block','dashboard'):
            if lost in a.assembly.on:
                car=api.Assembly();car.on[lost]=False
                check('closed appearance '+lost,lost not in look.look(car,public=True)[1].get('off',[]),
                      'internal part hidden on a closed body')
        exposed=api.Assembly();exposed.on['block']=False;exposed.on['rear_clam']=False
        check('open appearance','block' in look.look(exposed,public=True)[1].get('off',[]),
              'rear clamshell removed, engine bay visible')
        def pit_and_expire(stamp):
            a.s=a.box_s;a.y=api.pit.SIDE;a.speed=0
            room.call(a,api.pit.check(dict(tyres=False,repair=False,fuel=2)))
            a.stop['state']='in'
            room.service(a,api.TICK)
            a.stop['left']=3*api.TICK
            live.presence[a.id]=live.pages[a.id]=stamp-61
        live.submit(pit_and_expire)
        live.thread.join(3)
        check('absent last team completes pit work',a.stops==1 and a.settled and not live.thread.is_alive()
              and not app.rooms and not app.access, f'stops {a.stops}, saved {a.settled}, rooms {len(app.rooms)}')
    finally:app.shutdown()
    check('room shutdown',not live.thread.is_alive() and not app.access,'room thread joined, sessions cleared')


def startup(root,game):
    def probe(python,env,code):
        p=subprocess.run([python,'-B','-c',code],cwd=game,env=dict(os.environ,**env),
                         text=True,capture_output=True,timeout=150)
        lines=(p.stderr if p.returncode else p.stdout).strip().splitlines()
        return p.returncode,lines[-1] if lines else ''
    status,detail=probe(sys.executable,{'CXX':'uninstalled-compiler-for-test'},'import engine')
    check('missing compiler diagnosis',status!=0 and 'C++17 compiler' in detail,detail)
    # Move only the scratch copy's cache aside to exercise an actual cold build.
    cached=game/'engine/.cache';cached.rename(root/'built-cache')
    directory=game/'engine';prior=directory.stat().st_mode
    try:
        directory.chmod(0o555)
        if not os.access(directory,os.W_OK):
            status,detail=probe(sys.executable,{'XDG_DATA_HOME':str(root/'personal'),'RACE_DATA_HOME':''},
                                "import race_server,engine; print(engine._lib._name)")
            check('read-only host start',status==0 and str(root/'personal') in detail,detail)
        else:print('SKIP read-only permissions | effective user can write mode 0555')
    finally:
        directory.chmod(prior)
        (root/'built-cache').rename(cached)
    # Seed an old journal and garage before changing the data root, then reopen them.
    legacy="""
from arena import Arena
app=Arena()
owner='a'*40
app.garage.request(dict(op='adjust',owner=owner,id='fuel',value=44),crew=('adjust','service','measure'))
app.journal.add(owner,'old','result','finish','from old location')
"""
    status,detail=probe(sys.executable,{'RACE_DATA_HOME':''},legacy)
    check('legacy profile fixture',status==0,detail or 'existing data saved')
    moved="""
from arena import Arena
from pathlib import Path
import engine, driver, os
app=Arena();owner='a'*40;root=Path(os.environ['RACE_DATA_HOME']).resolve()
assert driver._KEEP.is_relative_to(root) and Path(engine._lib._name).is_relative_to(root)
assert app.journal.read(owner)[0]['text']=='from old location' and app.garage.car(owner).set['fuel']==44
app.garage.request(dict(op='adjust',owner=owner,id='fuel',value=45),crew=('adjust','service','measure'))
app.journal.add(owner,'new','result','finish','new location')
assert app.journal.path.is_relative_to(root) and app.garage.home.is_relative_to(root)
# The concrete lane inside the Karussell is banked at 30 degrees in every install.
from arena import TRACK
import circuit, numpy as np
world=engine.World(TRACK)
i=12148//4
c=circuit.center[i]
d=circuit.center[i+1]-circuit.center[i-1]
n=np.array([-d[1],d[0]])/np.linalg.norm(d)
outer=circuit.half[i]-circuit.LIP-circuit.lane[i];inner=circuit.half[i]-circuit.LIP
rise=world.world_ground(*(c-outer*n))-world.world_ground(*(c-inner*n))
assert abs(rise-circuit.lane[i]*np.tan(np.deg2rad(30)))<.04, rise
"""
    status,detail=probe(sys.executable,{'RACE_DATA_HOME':str(root/'personal/blue-racing')},moved)
    check('host data override',status==0,detail or 'native library, trials, journal and garage use override')
    verify="""
from arena import Arena
a=Arena();owner='a'*40
assert a.garage.car(owner).set['fuel']==44 and a.journal.read(owner)[0]['text']=='from old location'
"""
    status,detail=probe(sys.executable,{'RACE_DATA_HOME':''},verify)
    check('original garage retained',status==0,detail or 'original fuel and history preserved')
    for minor in (10,11,12,13):
        name=f'python3.{minor}'
        py=os.environ.get(f'ROOM_TEST_PYTHON3{minor}') or shutil.which(name)
        if not py:
            managed=Path.home()/'.local/share/uv/python'
            py=next((str(x) for x in managed.glob(f'cpython-3.{minor}*/bin/{name}') if x.is_file()),None)
        if py is None:
            print(f'SKIP Python 3.{minor} | interpreter unavailable')
            continue
        journal_probe=(f"from pathlib import Path; from long_memory import Journal; "
                       f"j=Journal(Path('startup-{minor}.sqlite')); j.add('test','r','note','p','hello'); "
                       "assert j.read('test')[0]['text']=='hello'; print('journal read/write')")
        status,detail=probe(py,{},journal_probe)
        check(f'Python 3.{minor} journal, Unicode path',status==0,detail)
        result,detail=probe(py,{},"import arena, engine; print('room '+arena.Room(False,None).run)")
        if result and "No module named 'numpy'" in detail:
            print(f'SKIP Python 3.{minor} room | {detail}')
        else:
            check(f'Python 3.{minor} core, Unicode path',result==0,detail)
    status,detail=probe(sys.executable,{},'import race_server')
    check('external host imports without inference',status==0,detail or 'room server ready')
    from race_server import Console
    h=object.__new__(Console)
    h.server=types.SimpleNamespace(server_port=8081,model=None,model_lock=threading.Lock())
    h.path='/driver';h.headers={'Host':'127.0.0.1:8081'};h.request_version='HTTP/1.1'
    h.wfile=io.BytesIO();h.log_request=lambda *args:None
    with mock.patch('race_server.ModelHost',side_effect=ImportError('MLX unavailable')):h.do_GET()
    header,body=h.wfile.getvalue().split(b'\r\n\r\n',1)
    message=json.loads(body)['error']['message']
    check('unavailable built-in model',header.split()[1]==b'503' and 'MLX' in message and 'External' in message,message)


def contracts(root,api):
    app=app_at(root,api)
    h=entrant(app,'Blue & Gold');j=entrant(app,'North',h['room'])
    room=app.rooms[h['room']];a,b=room.cars
    def send(p,role,op,**data):
        status,payload=post(app,dict(op=op,key=p[role],**data))
        return status,json.loads(payload)
    text='Box after lap 1 < 2 & hold'
    send(h,'manager','message',message=text)
    _,own=send(h,'agent','observe');_,other=send(j,'agent','observe')
    private={'messages','memory','stop','fuel','manager','agent','key','owner','image','mode','limiter','tread_temp'}
    check('team telemetry and radio partition',
          own['messages'][-1]['text']==text and other['messages']==[] and
          own['car']['limiter']==a.redline and len(own['car']['tread_temp'])==4 and
          text not in str(other) and not any(private.intersection(p) for p in other['grid']),
          f'own/other messages {len(own["messages"])}/{len(other["messages"])}, shared names '
          f'{[p["name"] for p in other["grid"]]}')
    check('team journal partition',app.journal.read(h['owner'])[0]['text']==text and
          app.journal.read(j['owner'])==[], 'each team read its own history')
    status,_=send(j,'manager','start')
    check('waiting guest role',status==400 and room.run=='waiting',f'HTTP {status}, room {room.run}')
    status,_=send(j,'agent','state')
    check('driver role',status==400,f'own manager-only operation returned {status}')
    for raw,declared in [(b'{',1),(b'',500001)]:
        status,body=post(app,raw,length=declared)
        check('HTTP input boundary',400<=status<500,f'{declared} declared bytes, HTTP {status}, {json.loads(body)["error"]["message"]}')
    status,body=send(j,'agent','garage',do=dict(op='order',id='not-a-catalogue-part'))
    check('garage catalogue membership',status==400 and 'part' in body['error']['message'].lower(),
          f'HTTP {status}, {body["error"]["message"]}')
    for field in ('pace','line','steer','throttle','brake'):
        for number in (float('nan'),float('inf'),-float('inf')):
            args=({field:number} if field in ('pace','line') else
                  {'controls':dict({'steer':0,'throttle':0,'brake':0}, **{field:number})})
            status,_=send(h,'agent','action',**args)
            check(f'nonfinite {field}',status==400 and a.direct is None and math.isfinite(a.pace+a.line),
                  f'{number}: HTTP {status}, control state finite')
    batch=dict(ops=[dict(op='adjust',id='fuel',value=46),dict(op='adjust',id='absent-adjuster',value=1)])
    result=app.garage.request(dict(owner=h['owner'],**batch),crew=('adjust','service','measure'))
    reopened=api.Garage(root/'garages')
    check('garage restart after partial work',result['done']==1 and 'error' in result and
          reopened.car(h['owner']).set['fuel']==46 and reopened.car(j['owner']).set['fuel']!=46,
          'one acknowledged operation survived, separate owner held its original fuel')
    with futures.ThreadPoolExecutor(2) as pool:
        jobs=[pool.submit(app.garage.request,dict(owner=h['owner'],op='adjust',id=key,value=value),crew=('adjust',))
              for key,value in [('fuel',43),('pressure.fl',1.54)]]
        for job in jobs:job.result()
    saved=api.Garage(root/'garages').car(h['owner']).set
    check('concurrent garage restart',saved['fuel']==43 and abs(saved['pressure.fl']-1.54)<1e-8,
          f'fuel {saved["fuel"]}, FL pressure {saved["pressure.fl"]}')
    script=("import json,sys; from pathlib import Path; from garage import Garage; "
            "c=Garage(Path(sys.argv[1])).car(sys.argv[2]); print(json.dumps([c.set['fuel'],c.set['pressure.fl']]))")
    disk_read=subprocess.run([sys.executable,'-B','-c',script,str(root/'garages'),h['owner']],
                             cwd=Path(api.__file__).parent,text=True,capture_output=True,timeout=20)
    persisted=json.loads(disk_read.stdout) if disk_read.returncode==0 else None
    check('fresh process after workshop',persisted==[43,1.54],f'reopened fuel and pressure {persisted}')
    with mock.patch('garage.os.replace',side_effect=OSError('test storage offline')):
        write_failed=False
        try:app.garage.request(dict(owner=h['owner'],op='adjust',id='fuel',value=41),crew=('adjust','service','measure'))
        except OSError:write_failed=True
    current=app.garage.car(h['owner']).set['fuel'];disk=api.Garage(root/'garages').car(h['owner']).set['fuel']
    check('failed save is atomic to caller',write_failed and current==disk==43,f'live {current} L, reopened {disk} L')
    # A normal lobby withdrawal and replacement, followed by a second race.
    k=entrant(app,'East',h['room']);send(j,'manager','leave');m=entrant(app,'West',h['room'])
    slots=[c.slot for c in room.cars];check('replacement grid slots',len(set(slots))==len(slots),
          f'slots {slots}, starting stations {[round(c.s,2) for c in room.cars]}')
    for p in (m,k,h):send(p,'manager','leave')
    again=entrant(app,'Blue & Gold',owner=h['owner'])
    check('new session after lobby',again['race']!=h['race'] and
          again['manager']!=h['manager'] and any(r['text']==text for r in app.journal.read(h['owner']))
          and len(app.rooms)==1,f'{len(app.rooms)} room, new keys, same journal')
    # Exact binary multiples avoid deriving the oracle from floating tick counts.
    def run_clock(gaps,reads):
        r=api.Room(False,app.journal)
        r.cars=[types.SimpleNamespace(owner='example',finish=None)]
        r.last=0.;r.run='racing'
        def step():r.t+=api.TICK
        r.step=step  # clock-only fixture; the load and endurance cases run the native world.
        now=0.
        for gap in gaps:
            now+=gap
            for _ in range(reads):r.tick(now)
        return r.t
    regular=run_clock([.125]*16,1);extra=run_clock([.125]*16,5)
    stalled=run_clock([1.,1.],1)
    check('same-time polling',regular==extra and abs(regular-2)<=api.TICK+.000001,
          f'16 vs 80 polls at identical wall instants: {regular:.3f}/{extra:.3f} s')
    print(f'MEASURE embedded request-driven clock | at wall 2 s, regular {regular:.3f} s, two 1 s gaps {stalled:.3f} s; 25 ms tick')
    # Compare the published appearance with the physical assembly after routine wear damage.
    import look
    car=app.rooms[again['room']].cars[0]
    car.appearance();car.assembly.mark('wing','bent',.4);car.clock+=.51
    expected=look.look(car.assembly)[0]
    check('look after in-place damage',car.appearance()[0]==expected,
          f'cached {car.appearance()[0]}, fresh {expected}')
    room=app.rooms[again['room']]
    # A fuel-only stop at the box after a short braking stint.
    room.world.car_input(car.car,(0.,0.,.7));room.world.world_step(.6);car.refresh(room.world)
    before=car.raw['disc_temp'][0];before_oil=car.raw['oil_temp']
    room.call(car,api.pit.check(dict(tyres=False,repair=False,fuel=1)))
    car.stop['state']='in';car.speed=0;car.s=car.box_s;car.y=api.pit.SIDE
    room.service(car,api.TICK)
    assert car.stop['state']=='work'
    car.last=0.  # no frames or commands arrive while the crew works
    prior = car.direct
    status,_ = send(again,'agent','action',controls=dict(steer=.15,throttle=.2,brake=0),pit=True)
    check('refused pit and control update is atomic', status==400 and car.direct==prior,
          f'HTTP {status}, steering and pedals {prior} -> {car.direct}')
    tank,addition=car.fuel,1.
    for _ in range(math.ceil(car.stop['left']/api.TICK)+1):
        if car.stop is None:break
        room.service(car,api.TICK)
    check('fuel dispensed by pit crew',abs(car.fuel-tank-addition)<.001,
          f'tank {tank:.3f} -> {car.fuel:.3f} L, crew dispensed {addition:.3f} L')
    after=car.raw['disc_temp'][0]
    check('fuel-only service retains brake temperature',abs(after-before)<.1,
          f'FL disc {before:.2f} -> {after:.2f} C, oil {before_oil:.2f} -> {car.raw["oil_temp"]:.2f} C')
    # Change only the left front compound. The other three corners are still
    # the same hot, used parts and the native car stays in its original slot.
    raw=car.raw
    slot=car.car
    room.call(car,api.pit.check(dict(tyres=False,repair=False,fuel=0,
                                     work=[dict(op='swap',id='tyre.fl',variant='soft')])))
    car.stop['state']='in';car.speed=0.;car.s=car.box_s;car.y=api.pit.SIDE
    room.service(car,api.TICK)
    with mock.patch.object(room.world,'car_respec',wraps=room.world.car_respec) as refit:
        room.service(car,car.stop['left'])
    masks=refit.call_args.kwargs
    keep=all(raw[k][1:]==car.raw[k][1:] for k in ('wear','tread_temp','carcass_temp','disc_temp','disc_wear','pad_wear'))
    check('single-corner service',masks==dict(tyres=[0],discs=[],pads=[],rims=[],links=[]) and keep and car.car==slot
          and car.raw['fuel']==raw['fuel'],f'renewed {masks}, other temperatures and wear retained {keep}, native slot {slot}')
    used=car.assembly.worn.copy()
    car.settle()
    check('wear settled once',all(used[k]==car.assembly.worn[k] for k in used),'second settlement with zero distance')
    # Four used tyres enter this stint with different amounts of tread. The
    # native counters are cumulative, including the 20% already recorded.
    raw=dict(car.raw,wear=(.2,.4,.6,.8))
    with mock.patch.object(car,'used',[0.,.25,.50,.75]),mock.patch.dict(car.wear_base,wear=(.2,)*4), \
         mock.patch.object(room.world,'car_state',return_value=raw):
        car.refresh(room.world)
        reported=car.data()['tyre_life']
    car.refresh(room.world)
    expected=[100.,56.25,25.,6.25]
    check('tread percentages in corner order', len(reported)==4 and all(abs(a-b)<1.e-8 for a,b in zip(reported,expected)),
          f'FL/FR/RL/RR {reported}, expected {expected}')
    # Safe timeout regression: measure the ordinary disconnected-client policy.
    room.wall=10.
    room.t=100.
    car.last=room.wall-car.command_lease()+.05
    car.coast=math.inf
    car.v=12.
    for _ in range(280):
        room.attend(car,api.TICK)
        room.wall+=api.TICK
    check('expired command lease',car.coast==0.,
          f'from a 12 m/s sensor reading, target after seven seconds without commands {car.coast:.3f} m/s')


def lifecycle(root,api):
    app=app_at(root,api)
    starter=entrant(app,'First');other=entrant(app,'Second',starter['room'])
    r=app.rooms[starter['room']]
    # Capture two ordinary sensor readings bracketing the finish line. A crosses
    # 80% of the way through this step and B just 20% of the way through.
    r.t=12.
    line=api.LAPS*api.LENGTH
    for car,fraction in zip(r.cars,(.8,.2)):
        car.before=line-fraction;car.s=car.before+1.
        r.follow(car,api.TICK)
    check('lap durations at the line',all(len(c.data()['laps_done'])==1 and c.laps_done[0]==c.finish for c in r.cars),
          f'private lap histories {[c.laps_done for c in r.cars]}')
    check('photo finish',r.order()[0] is r.cars[1] and r.cars[1].finish<r.cars[0].finish,
          f'crossing 11.995/11.980 s, recorded {[c.finish for c in r.cars]}, winner {r.order()[0].name}')
    # Release both managers of this fixture and start two ordinary solo races
    # with the same garage. Wait for the actual asynchronous preparation.
    for p in (other,starter):app.request(dict(op='leave',key=p['manager']))
    races=[]
    for _ in range(2):
        p=app.request(dict(op='practice',owner=starter['owner'],external=True,name='First'))
        live=app.rooms[p['room']]
        start=time.monotonic()
        while live.run=='preparing' and time.monotonic()-start<45:
            time.sleep(.05)
            app.request(dict(op='state',key=p['manager']))
        assert live.run=='racing'
        app.request(dict(op='action',key=p['agent'],pace=.8))
        time.sleep(.06)
        state=app.request(dict(op='state',key=p['manager']))
        races.append((state['race'],round(state['clock'],3),len(state['grid'])))
        app.request(dict(op='leave',key=p['manager']))
    history=app.journal.read(starter['owner'])
    check('two starts and withdrawals',races[0][0]!=races[1][0] and all(t>0 and n==6 for _,t,n in races)
          and all(any(x['race']==race and x['kind']=='result' for x in history) for race,_,_ in races)
          and not app.rooms and not app.access, f'actual race clocks and grids {[(t,n) for _,t,n in races]}')
    p=entrant(app,'Preparing');q=entrant(app,'Returning',p['room'])
    r=app.rooms[p['room']];r.run='preparing'
    for car in r.cars:car.ready=False
    app.request(dict(op='leave',key=q['manager']))
    check('withdraw while preparing',len(r.cars)==1,
          f'one manager left, {len(r.cars)} cars remain on grid')
    for ready in r.cars:ready.ready=True
    unpolled = r.run
    app.request(dict(op='state',key=p['manager']))
    print(f'MEASURE unpolled preparation | ready room before and after next request: {unpolled}/{r.run}')
    # Four hours of ordinary team radio, one message per four minutes. A live
    # radio buffer and the durable journal have different retention needs.
    r.run='waiting'
    entries_before,bytes_before=db_size(app)
    start=r.last
    with mock.patch.object(api,'time',types.SimpleNamespace(monotonic=lambda:virtual)):
        for i in range(60):
            virtual=start+i*240
            app.request(dict(op='message',key=p['manager'],message=f'Lap note {i+1}: temperatures stable'))
        own=app.request(dict(op='observe',key=p['agent']))
    live_radio=r.cars[0].messages
    bounded=getattr(live_radio,'maxlen',None) is not None or len(live_radio)<60
    check('radio retention', bounded and len(own['messages'])==30 and own['messages'][-1]['seq']==60,
          f'60 sent, {len(own["messages"])} returned, {len(r.cars[0].messages)} retained in RAM, journal {(entries_before,bytes_before)} -> {db_size(app)}')
    # A genuine expired lease and a stationary, otherwise healthy car.
    r.run='racing';r.wall=100.;r.t=100.;c=r.cars[0];c.last=5.;c.speed=c.v=0.;c.still=90.;c.before=c.s
    r.attend(c,api.TICK);r.follow(c,api.TICK)
    print(f'MEASURE stationary disconnected car | stationary {c.still:.2f} s, finish {c.finish}')
    c.wrecked=True
    r.follow(c,api.TICK);app.keep(r)
    check('crash retirement without client',c.finish is not None and not r.ended,
          f'after crash while stopped, finish {c.finish}, pending garage writes {len(r.ended)}')


def control_clock(root,api):
    # The same driver with different resend frequencies on independent worlds.
    # The receive time and the control law agree at every simulation step.
    app=app_at(root,api)
    with mock.patch.object(api,'day',lambda *_:api.STANDARD):grids=[enter_grid(app,1) for _ in range(2)]       # the same day in both
    for r,_ in grids:r.last=0.
    for tick in range(20):
        instant=1+tick*.125
        with mock.patch.object(api,'time',types.SimpleNamespace(monotonic=lambda:instant)):
            for n,(r,players) in enumerate(grids):
                if tick==0:r.last=instant
                for _ in range(1+3*n):
                    app.request(dict(op='action',key=players[0]['agent'],
                                     controls=dict(steer=.01,throttle=.32,brake=0)))
    data=[(r.t,r.cars[0].s,r.cars[0].v) for r,_ in grids]
    check('retransmitted driving command and path',data[0]==data[1],
          f'20 vs 80 actions, clocks / station / m/s {data}')

    r,p = grids[0]
    # Both actions are ordinary commands for this same entrant. The newer
    # decision reaches the server first, as can happen with concurrent HTTP.
    instant += .01
    with mock.patch.object(api,'time',types.SimpleNamespace(monotonic=lambda:instant)):
        for line in (.25,-.25):
            app.request(dict(op='action',key=p[0]['agent'],line=line))
    print(f'MEASURE reordered delivery | newest authored line +0.25 m, last arriving -0.25 m, '
          f'applied {r.cars[0].line:+.2f} m')



def page_text(game):
    node=shutil.which('node')
    if not node:
        print('SKIP page text | Node is unavailable')
        return
    page=(game/'race/race.js').read_text()
    # Run the real log and standings renderers against a minimal text-only DOM.
    # A markup write fails even for these harmless strings.
    start=page.index('function log(')
    end=page.index('\n}',page.index('function standings(',start))+2
    shell="""
class Node {
  constructor() { this.children=[]; this.style={}; this.dataset={}; }
  set innerHTML(value) { throw Error('unexpected markup write'); }
  append(...values) { this.children.push(...values); }
  replaceChildren(...values) { this.children=values; }
}
const document={createElement:()=>new Node()}, nodes={};
const $=id=>(nodes[id]??=new Node());
const car={id:'home',time:0}, time=()=> '0:00.000', laps=2,length=20832;
"""
    probe="""
const name='Lee < Kai & Co.', message='Gap < 2 s & closing';
log(name,message);
standings({grid:[{id:'home',s:0,v:0,name:name,finish:null,color:'blue'}]});
if ($('grid').children[0].children[2].textContent!==name ||
    $('messages').children[0].children[1].textContent!==message) process.exit(1);
"""
    run=subprocess.run([node,'-'],input=shell+page[start:end]+probe,text=True,
                       capture_output=True,timeout=5)
    check('names and radio as DOM text',run.returncode==0,
          run.stderr.strip() or 'actual renderers preserved literal punctuation')


def quick(root,game,api,section=None):
    started=time.monotonic()
    for name,fn in [('contracts',lambda:contracts(root/'functional',api)),
                    ('page text',lambda:page_text(game)),
                    ('lifecycle',lambda:lifecycle(root/'lifecycle',api)),
                    ('hosted lifecycle',lambda:live_contracts(root/'hosted',api)),
                    ('control clock',lambda:control_clock(root/'rates',api)),
                    ('startup',lambda:startup(root,game)),
                    ('one-room load',lambda:workload(root/'load1',api,1)),
                    ('three-room load',lambda:workload(root/'load3',api,3))]:
        if section and (section=='load')!=name.endswith('load'):continue
        if section=='startup' and name!='startup' or section=='lifecycle' and name=='startup':continue
        try:fn()
        except Exception:
            import traceback
            traceback.print_exc();check(name,False,'fixture raised an exception')
    print(f'SUMMARY {len(failures)} failed: {failures}; fixtures {time.monotonic()-started:.2f} s')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--endurance',action='store_true',help='run the separate 30-minute race')
    parser.add_argument('--cold-load',action='store_true',help='also available separately: three first-use rooms')
    parser.add_argument('--retired-contact',action='store_true',help='what a crash does to a wheel, and the first 65 seconds of the endurance crash')
    parser.add_argument('--section',choices=('functional','lifecycle','startup','load'),help='split the ordinary suite for scheduling')
    args=parser.parse_args()
    if sum((args.endurance,args.cold_load,args.retired_contact))>1:parser.error('choose one workload')
    with tempfile.TemporaryDirectory(prefix='race rooms été ') as tmp:
        base=Path(tmp)
        game=base/'game';snapshot(game)
        api=api_at(game)
        if args.endurance or args.retired_contact:
            if args.retired_contact:wheel_and_blow(base/'wheels',api)
            endurance(base,api,crash_only=args.retired_contact)
        elif args.cold_load:workload(base/'cold',api,3,warm=False)
        else:quick(base,game,api,args.section)
    return int(bool(failures))


if __name__=='__main__':
    sys.exit(main())
