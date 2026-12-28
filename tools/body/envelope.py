"""The room that a tyre needs, from the links of the game's own suspension.

python3 tools/body/envelope.py [out.npz]. Car space, left side. Rack and damper travel are swept through the limits of the catalogue.
"""
import sys,math
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'loop_transformer'))
import statics
from assembly import Assembly
from functools import lru_cache
def upright(inner,outer,length,wheel,travel,guess):
    """statics.upright without its limit of 34 degrees of turning."""
    q=np.array(guess,float);arm=outer-wheel
    for _ in range(40):
        R=statics.rotation(q[3:]);turned=arm@R.T;d=wheel+q[:3]+turned-inner;l=np.sqrt((d*d).sum(1));f=np.append(l-length,q[1]-travel)
        if abs(f).max()<1e-10:return q
        u=d/l[:,None];J=np.zeros((6,6));J[:5,:3]=u;J[:5,3:]=np.cross(turned,u);J[5,1]=1;step=np.linalg.solve(J,f);q[:3]-=step[:3]
        S=statics.rotation(-step[3:])@R;t=math.acos(max(-1.,min(1.,(np.trace(S)-1)/2)));w=np.array([S[2,1]-S[1,2],S[0,2]-S[2,0],S[1,0]-S[0,1]]);q[3:]=w/2 if t<1e-6 else w*t/(2*math.sin(t))
    raise ValueError('The links cannot close')
@lru_cache(None)
def _spec():return Assembly().spec()
def poses(k,rack,travels):
    """Wheel centre, rotation and coil length of corner k (0 front left, 2 rear left) for a rack shift in m."""
    s=_spec();g=lambda n,w:np.array(s[n][k*w:k*w+w]);inner=g('link_in',15).reshape(5,3).copy();outer=g('link_out',15).reshape(5,3);length=g('link_len',5)-g('link_set',5);wheel=g('wheel_pos',3)
    start=np.zeros(6)
    if k<2:                                                     # the rack moves in small steps, so that each pose starts near the last
        for r in np.linspace(0,rack,1+int(np.ceil(abs(rack)/.008))):
            at=inner.copy();at[4,0]+=r;start=upright(at,outer,length,wheel,0.,start)
        inner=at
    top=g('coil_top',3);bottom=g('coil_bottom',3);lo=(inner[0]+inner[1])/2;f=s['coil_bottom_link'][k];off=bottom-(lo+((outer[0]+outer[1])/2-lo)*f);full=np.linalg.norm(top-bottom);out=[];q=None
    path=sorted(travels,key=abs);done={}
    for z in path:
        near=min(done,key=lambda x:abs(x-z)) if done else None
        try:done[z]=q=upright(inner,outer,length,wheel,z,done[near] if done else start)
        except ValueError:continue
        R=statics.rotation(q[3:]);p=wheel+q[:3]+(outer-wheel)@R.T;eye=lo+((p[0]+p[1])/2-lo)*f+off;out.append((z,wheel+q[:3],R,full-np.linalg.norm(top-eye)))
    return sorted(out,key=lambda x:x[0]),dict(gap=s['stop_gap'][k],min=full-s['coil_min'][k],max=s['coil_max'][k]-full,rack=s['rack_max'][0],per=s['rack_per_rad'][0])
def tyre(width,n=96,R=.343,rim=.254):
    """Points on a tyre about its centre, axle along x: tread, shoulders and sidewalls, as partmesh.js draws it."""
    h=width/2;ring=[(-h*.93,rim+.008),(-h*1.02,rim+(R-rim)*.45),(-h*.99,R-(R-rim)*.25),(-h*.88,R-.012),(-h*.76,R-.003),(-h*.4,R),(0,R),(h*.4,R),(h*.76,R-.003),(h*.88,R-.012),(h*.99,R-(R-rim)*.25),(h*1.02,rim+(R-rim)*.45),(h*.93,rim+.008)]
    t=np.arange(n)*2*np.pi/n;return np.array([(x,r*math.sin(a),r*math.cos(a)) for x,r in ring for a in t])
def sweep(k,width,lock,up,offset=0.,steps=None):
    """Tyre points for steering up to `lock` degrees either way and damper travel from full droop to `up` m of bump."""
    out=[]
    for turn in np.linspace(-lock,lock,9) if k<2 else (0.,):
        rows,info=poses(k,math.radians(turn)*.1185,np.linspace(-.075,.115,39))
        for z,c,R,bump in rows:
            if -.052-1e-9<=bump<=up:out.append(((tyre(width)+[offset,0,0])@R.T+c))
    return np.concatenate(out)
def ends():
    """Where the left wheels are between the ends of rack and damper, for tools/shop/moving.mjs: [front, rear], each a list of [what, centre, rotation]. The damper goes to
    full droop and 15 mm into its bump stop."""
    out=[]
    for k in (0,2):
        out.append([])
        for turn in ((-36.7,-18,0,18,36.7) if k==0 else (0,)):
            rows,info=poses(k,math.radians(turn)*.1185,np.linspace(-.075,.115,39))
            for want in (-info['max'],-.02,0,.02,info['gap']+.015):r=min(rows,key=lambda r:abs(r[3]-want));out[-1].append([f'steering {turn:.0f} deg, damper {r[3]*1000:.0f} mm',r[1].tolist(),r[2].tolist()])
    return out
if __name__=='__main__' and sys.argv[1:]==['--ends']:
    import json;print(json.dumps(ends()))
elif __name__=='__main__':
    for k,n in ((0,'front'),(2,'rear')):
        for turn in ((0,12,36.7,-12,-36.7) if k==0 else (0,)):
            rows,info=poses(k,math.radians(turn)*.1185,np.linspace(-.075,.115,39))
            if turn==0:print(n,{a:round(b,4) for a,b in info.items()})
            for want in (-.052,0,.03,.045,.062,.078):
                r=min(rows,key=lambda r:abs(r[3]-want));a=r[2]@[1,0,0];print(f'  rack for {turn:6.1f} deg: damper {r[3]*1000:5.0f} mm, wheel {r[0]*1000:5.0f} mm, centre x {r[1][0]:.4f} z {r[1][2]:.4f}, camber {math.degrees(-a[1]):.2f}, turned {math.degrees(math.atan2(-a[2],a[0])):.1f}')
