"""A car stands nose-in at the rail or across the road. It must wait for traffic, back out and drive on."""
import math,random,sys,tempfile
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
from arena import Room,Journal,secret,LINE,index
from circuit import rail_left,rail_right
def case(c):
    s,side,speed,angle,traffic=c;random.seed(1)
    with tempfile.TemporaryDirectory() as tmp:room=Room(True,Journal(Path(tmp)/'r.db'));a=room.join('A',secret(),False);b=room.join('B',secret(),False)
    room.log=lambda *_:None;a.study();b.study();room.run='racing'
    def put(x,p,v):
        room.world.car_remove(x.car);x.car=room.world.car_add(x.spec,p,LINE[index(p)],v);x.assembly.board(room.world,x.car);x.refresh(room.world)
        for j,y in x.joints.items():room.world.car_joint(x.car,j,y)
    put(a,s,speed);room.world.car_remove(b.car);b.gone=True;room.t=10.
    # Steer into the rail slowly, then hand over to the driver.
    t0=None
    while room.t<35:
        a.direct=(clip_(side*angle-a.yaw)*.6*1.0,.25 if a.speed<speed else 0.,0.);room.step()
        near=(rail_right if side>0 else rail_left)[index(a.s)]-2.4                    # metres from the middle at which the nose meets the rail
        if abs(a.y)>near and a.speed<1.2 or room.t>14 and a.speed<.15:break
        if abs(a.y)>near-.2:a.direct=(side*.3,0.,1.)
    if traffic:b.gone=False;b.car=None;b.car=room.world.car_add(b.spec,a.s-190.,LINE[index(a.s-190.)],40.);[room.world.car_joint(b.car,j,y) for j,y in b.joints.items()];b.assembly.board(room.world,b.car);b.refresh(room.world)
    a.direct=None;start=(a.s,a.y,math.degrees(a.yaw));t0=room.t;a.events.clear();b.events.clear();log=[];gears=set();passed=began=None
    while room.t<t0+45 and a.s<start[0]+250:
        room.step();gears.add(a.gear);passed=passed or (room.t-t0 if traffic and b.s>a.s+8 else None);began=began or (room.t-t0 if a.gear<0 and a.speed>.3 else None);log+=[f'{room.t-t0:.1f} {e}' for x in (a,b) for e in x.events];a.events.clear();b.events.clear()
    ok=a.s>=start[0]+250;return ok and not any('Contact' in x for x in log) and not(began and passed and began<passed),f"at {start[0]:.0f} m, y {start[1]:.1f}, {start[2]:.0f} degrees{', another car coming' if traffic else ''}: {'back at speed' if ok else 'still there'} after {room.t-t0:.1f} s, {a.v*3.6:.0f} km/h, reversing from {began and round(began,1)} s, other car past at {passed and round(passed,1)} s, {log[:5]}"
def clip_(x):return max(-1.,min(1.,x))
if __name__=='__main__':
    with Pool(12) as pool:
        rows=pool.map(case,[(s,d,6.,g,t) for s in (900,3300,9700) for d,g in ((1,.9),(-1,.9),(1,.35),(-1,1.3)) for t in (False,True)],chunksize=1)
    for ok,text in rows:print('OK  ' if ok else 'FAIL',text)
    sys.exit(not all(ok for ok,_ in rows))
