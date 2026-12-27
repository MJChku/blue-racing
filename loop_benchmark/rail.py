"""Car runs free into a rail at an exact angle: a straight road that bends away at once."""
import sys,math;from pathlib import Path;sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
from multiprocessing import Pool
import numpy as np
from arena import pack,spot
from assembly import Assembly
from engine import World
def run(a):
    kmh,deg=a;car=Assembly();spec=pack(car.spec());r=np.zeros((1000,5));th=math.radians(deg)
    for i in range(1000):
        d=i*4.;b=max(0.,d-400);r[i,0]=min(d,400)+b*math.cos(th);r[i,1]=b*math.sin(th)
    w=World(r);c=w.car_add(spec,330.,0.,kmh/3.6)
    for k,v in car.installed_joints().items():w.car_joint(c,spot(k),v)
    kinds=set();hit=None;log=[];lost=set();trace=[];J=0;pk={}
    for n in range(1600):
        w.car_input(c,(0.,0.,0.,0,0,0,0,0));w.world_step(.005);s=w.car_state(c);v=math.hypot(*(s['velocity'][k] for k in(0,2)))*3.6
        ev=w.world_events();kinds|={e[1] for e in ev}
        if hit is None and any(e[1]==-1 for e in ev):hit=n*.005;v0=v
        J+=sum(e[3] for e in ev if e[1]==-1)
        for j,row in enumerate(w.car_joints(c)):
            if row[2]>.5:lost.add(j)
        if hit is not None and round((n*.005-hit)*200)%60==0:trace.append((round(n*.005-hit,1),round(v),round(math.degrees(s["yaw"])),round(s["y"],1)))
        if hit is not None and n*.005>hit+2.5:break
    inv={}
    for k in car.installed_joints():inv[spot(k)]=k
    return f"{kmh} km/h {deg} deg: events {kinds}, impulse {J:.0f} N s, crush {max(s['residual_vehicle_crush_m']) if hasattr(s['residual_vehicle_crush_m'],'__len__') else s['residual_vehicle_crush_m']:.3f} m, damage {[round(x,2) for x in s['damage']]}, lost {[inv[j] for j in sorted(lost)]}\n   t,v,yaw {trace}"
if __name__=='__main__':
    with Pool(9) as p:
        for x in p.imap(run,[(k,d) for k in (60,100,180) for d in (5,10,25)]):print(x,flush=True)
