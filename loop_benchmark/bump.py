"""Rear-end contact of two standard cars on a flat straight, without any race code: a small reproduction for the engine.
Prints where the hit acts, how fast it makes the cars pitch, and whether a nose then strikes the road."""
import math,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
from arena import pack,spot
from assembly import Assembly
from engine import World
def bump(closing,brake):
    car=Assembly();spec=pack(car.spec());joints={spot(k):v for k,v in car.installed_joints().items()}
    road=np.zeros((4000,5));road[:,0]=np.arange(4000)*4.
    w=World(road);ids=[w.car_add(spec,300.+8*i,0.,30.+closing*(1-i)) for i in (0,1)]
    for c in ids:
        for j,x in joints.items():w.car_joint(c,j,x)
    first=None;pitch=[0,0];ground=[]
    for n in range(400):
        for c,b in zip(ids,(brake,0.)):w.car_input(c,(0.,0. if b else .3,b,0,0,0,0,0))
        w.world_step(.005);t=n*.005
        for e in w.world_events():
            if e[1]>=0 and first is None:first=(t,e[2],e[3],e[5])
            if e[1]==-2 and first and t<first[0]+.3:ground.append((round((t-first[0])*1000),'front' if e[0]==ids[1] else 'rear',round(e[2],1)))
        if first and t<first[0]+.03:pitch=[max(p,math.hypot(*(w.car_state(c)['angular_velocity'][k] for k in (0,2)))) for p,c in zip(pitch,ids)]
        if first and t>first[0]+.3:break
    if not first:return print(f'closing {closing} m/s, brake {brake}: no contact')
    print(f'closing {closing} m/s, brake {brake}: first hit {first[1]:.1f} m/s, {first[2]:.0f} N s at {first[3]:.2f} m above the road; pitch rate rear car {pitch[0]:.1f}, front car {pitch[1]:.1f} rad/s; road contacts (ms after, car, m/s) {ground[:4]}')
if __name__=='__main__':
    for c in (3,5,7,10):
        for b in (0.,.8):bump(c,b)
