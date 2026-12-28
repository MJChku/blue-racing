#!/usr/bin/env python3
"""How far the air on the car depends on the cells that carry it.

    python3 tools/check_air_grid.py          the skin cut into other grids: forces at 250 km/h, minutes
    python3 tools/check_air_grid.py gap      the gap law without losses against the resolved flow about the raised and pitched body

Results are in loop_transformer/physics/LAWS-panel.md."""
import os,sys,pathlib
from concurrent.futures import ProcessPoolExecutor
GAME=pathlib.Path(__file__).resolve().parents[1]/'loop_transformer';sys.path[:0]=[str(GAME),str(pathlib.Path(__file__).parent)]
import numpy as np
import engine,measure_skin as skin
from assembly import Assembly
from parts import air
from parts.geometry import FLOOR,NOSE,TAIL,ROOF
V=250/3.6;Q=.6*V*V;PICTURE=GAME/'race/assets/car.glb'
def outline(cells,shift=(0.,0.)):P,part,share=skin.grid(skin.smooth(PICTURE),*cells,shift);return P,part,share
def forces(job):
    P,part,share=outline(*job);car=Assembly();s=car.spec();s['air_hull']=[air.outline(dict(corners=P,part=part,share=share,parts=skin.PARTS))];out=[]
    for how in(dict(heights=(FLOOR,FLOOR)),dict(springs=True,joints=car.joints())):r=engine.air_areas(s,V,**how);out+=[Q*r['down']*r['front'],Q*r['down']*(1-r['front']),Q*r['drag']]
    return job,out
STRETCHES=[(1.74,2.05),(1.06,1.70),(0,1.06),(-1.06,0),(-1.6,-1.06),(-2.1,-1.6)]       # m along the car
def gap(heights):
    f,r=heights;P,part,share=outline((74,44));tilt=(r-f)/2.79;P[...,1]+=(f+r)/2-FLOOR-tilt*P[...,2];none=np.zeros(part.shape[:2],int);h=lambda z:(f+r)/2-tilt*z
    i=engine.hull(P,none,none,share.sum(2),1,ROOF,NOSE-TAIL,(f+r)/2,.82);z=np.concatenate([np.linspace(b,a,5)[:-1] for a,b in STRETCHES]+[[STRETCHES[-1][0]]]);x=(np.arange(8)+.5)/8*.82
    u=-np.array([[(engine.stream(i,(a,h(b)/2,b))@[0,0,-1])[2] for a in x] for b in z]).mean(1);true=(1-((u[:-1]+u[1:])/2)**2).reshape(-1,4).mean(1)
    own=engine.under(air.shape());own=engine.under(air.shape(),(h(own[-1,0]),h(own[0,0])));along,aside=(np.interp(z,own[:,0],own[:,k]) for k in(1,2))
    return heights,engine.gap([[h(b),h(a),b-a,1.64,(h(a)+h(b))/2,0,0.,1,0,0,h(b),h(a)] for a,b in STRETCHES],along,aside),true
if __name__=='__main__':
    with ProcessPoolExecutor(min(11,len(os.sched_getaffinity(0)))) as pool:
        if sys.argv[1:]==['gap']:
            length=np.array([b-a for a,b in STRETCHES])
            for h,law,true in pool.map(gap,[(.058,.058),(.03,.03),(.1,.1),(.05,.08),(.04,.08),(.036,.047),(.08,.04)]):print(f'{h[0]*1e3:.0f}/{h[1]*1e3:.0f} mm  law',law.round(2),'resolved',true.round(2),f'sum {law@length/(true@length)-1:+.1%}',flush=True)
        else:
            print('cells on a half, shift | level: front, rear, drag N | on its springs')
            for (n,shift),o in pool.map(forces,[(n,s) for n in((64,38),(90,54),(128,76)) for s in((0,0),(.5,0),(0,.5),(.33,.66))]):print(*n,shift,'|',*(f'{x:.0f}' for x in o[:3]),'|',*(f'{x:.0f}' for x in o[3:]),flush=True)
