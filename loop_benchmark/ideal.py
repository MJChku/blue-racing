"""The fastest lap this car could drive, from its own measured grip, brakes and pull, and where a driver loses time against it.
A point mass drives the line backwards and forwards inside the grip ellipse. The gap is split by exchanging one thing at a time:
the driven path, the driven speed in the bends, the driven throttle, the driven braking. About a minute. Usage: ideal.py [mode ...] [--corners]"""
import random,sys,tempfile
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
import numpy as np
from arena import Room,Journal,secret,LINE,index
from types import SimpleNamespace
from driver import learn,ARC,CREST,SLOPE,G
from circuit import center,section,LENGTH,STEP
N=len(ARC);CREST_,SLOPE_=np.array(CREST),np.array(SLOPE)
def path(y):
    """Curvature (right positive) and length per station of a path y metres right of the centre."""
    c=np.array(center);t=np.roll(c,-1,0)-np.roll(c,1,0);t/=np.hypot(*t.T)[:,None];r=np.stack((t[:,1],-t[:,0]),1)
    best=None
    for q in (r,-r):
        p=c+y[:,None]*q;d=(np.roll(p,-3,0)-np.roll(p,3,0));h=np.unwrap(np.arctan2(d[:,1],d[:,0]));L=np.hypot(*(np.roll(p,-1,0)-p).T)
        k=np.diff(np.r_[h,h[0]+2*np.pi*round((h[-1]-h[0])/(2*np.pi))])/L;k=(np.roll(k,1)+k)/2
        for z in (k,-k):
            fit=np.abs(z-np.array(ARC)).mean()
            if best is None or fit<best[0]:best=fit,z,L
    return best[1],best[2]
class Car:
    def __init__(self,s):
        self.lat=[(v*v,a/.985) for v,a in s.lat];self.stop=[(v,a/.95) for v,a in s.stop];self.go=s.go
    def side(self,v):return np.interp(v*v,*zip(*self.lat))
    def brake(self,v):return np.interp(v,*zip(*self.stop))
    def pull(self,v):
        (a,p),(b,q)=self.go[-3],self.go[-1];return np.interp(v,*zip(*self.go))+min(0,(q-p)/(b-a))*max(0,v-b)       # beyond the trial the drag goes on growing
def bends(car,k):
    v=np.full(N,60.)
    for _ in range(30):v=np.minimum(.5*v+.5*np.sqrt(car.side(v)*np.clip(1+v*v*CREST_/G,.45,1.25)/np.maximum(np.abs(k),1e-4)),110)
    return v
def drive(car,k,L,cap,gas=None,start=None):
    """Speed at every station. `cap` limits it; `gas` and `start` replace the pull up to a braking point by a driven speed."""
    v=cap.copy()
    for i in range(2*N-1,-1,-1):
        i%=N;b=v[(i+1)%N];used=min(1,b*b*abs(k[i])/(car.side(b)*np.clip(1+b*b*CREST_[i]/G,.45,1.25)))
        v[i]=min(v[i],np.sqrt(b*b+2*L[i]*(car.brake(b)*np.sqrt(1-used**2)*np.clip(1+b*b*CREST_[i]/G,.45,1.25)+G*SLOPE_[i])))
    for i in range(2*N):
        i%=N;j=(i+1)%N;b=v[i];used=min(1,b*b*abs(k[i])/car.side(b))
        a=car.pull(b)*np.sqrt(1-used**2)-G*SLOPE_[i];n=np.sqrt(max(9,b*b+2*L[i]*a))
        if gas is not None and not start[i]:n=max(gas[j],0)
        v[j]=min(v[j],n)
    return v
def lap(mode):
    random.seed(5)
    with tempfile.TemporaryDirectory() as tmp:room=Room(True,Journal(Path(tmp)/'r.db'),'Dry');a=room.join('t',secret(),False)
    room.log=lambda *_:None;a.mode=mode;a.study();room.run='racing';skill=learn(a.spec,a.joints);s0=600.;w=room.world
    w.car_remove(a.car);a.car=w.car_add(a.spec,s0,LINE[index(s0)],a.driver.limit(mode)[index(s0)]*.95)
    for j,x in a.joints.items():w.car_joint(a.car,j,x)
    a.refresh(w);room.t=20.;rows=[];off=[]
    while a.s<s0+LENGTH+40 and not a.wrecked:
        room.step();rows.append((a.s,a.y,a.v,a.gas,a.brake));off+=[e for e in a.events if e.startswith(('Off','Hit'))];a.events.clear()
    return mode,SimpleNamespace(lat=skill.lat,stop=skill.stop,go=skill.go),np.array(rows),off,np.array(a.driver.limit(mode))
def split(r):
    mode,skill,rows,off,plan=r;car=Car(skill);grid=np.arange(N)*STEP;at=np.where(grid<640,grid+LENGTH,grid)
    y,v,gas,foot=(np.interp(at,rows[:,0],rows[:,i]) for i in range(1,5))
    k0,L0=path(np.array(LINE));soft=lambda x:np.convolve(np.r_[x[-3:],x,x[:3]],np.ones(7)/7,'valid')
    k1,L1=path(soft(y));time=lambda v,L:float(np.sum(L/v))
    t0=time(best:=drive(car,k0,L0,bends(car,k0)),L0);t1=time(own:=drive(car,k1,L1,bends(car,k1)),L1)
    # Slowest points of the driven lap, and the ones of the ideal lap.
    low=lambda v:[i for i in range(N) if v[i]==min(v[(i+d)%N] for d in range(-10,11)) and v[i]<.97*max(v[(i+d)%N] for d in range(-40,41)) and v[i]<72]
    apex=low(v);cap=np.full(N,110.);cap[apex]=v[apex];cap=np.minimum(cap,np.maximum(bends(car,k1),v))
    t2=time(drive(car,k1,L1,cap),L1)
    # From each apex keep the driven speed until the driver braked or lifted for the next bend.
    start=np.zeros(N,bool)
    for i,j in zip(apex,apex[1:]+[apex[0]+N]):
        top=i+int(np.argmax([v[q%N] for q in range(i,j+1)]));start[[q%N for q in range(top,j)]]=True
    t3=time(drive(car,k1,L1,cap,v,start),L1);t=time(v,L1)
    ideal=low(own);ratio=np.array([min(v[(i+d)%N] for d in range(-6,7))/own[i] for i in ideal])
    return dict(mode=mode,ideal=t0,path=t1-t0,corner=t2-t1,throttle=t3-t2,braking=t-t3,driven=t,off=len(off),ratio=ratio,ideals=ideal,own=own,v=v,y=y,plan=plan,
                planned=float(np.sum(L0/plan)),cornerplan=np.array([min(plan[(i+d)%N] for d in range(-6,7))/best[i] for i in ideal]),full=float((gas>.9).mean()),top=(float(best.max()*3.6),float(v.max()*3.6)))
def report(r):
    print(f"{r['mode']:14} ideal {r['ideal']:.1f} s, driven {r['driven']:.1f} s ({100*r['ideal']/r['driven']:.1f} %) | lost: path {r['path']:+.1f}, speed in the bends {r['corner']:+.1f}, throttle {r['throttle']:+.1f}, braking {r['braking']:+.1f} s"
          f" | speed in {len(r['ratio'])} bends, share of ideal: median {np.median(r['ratio']):.3f}, 10-90 % {np.quantile(r['ratio'],.1):.3f}-{np.quantile(r['ratio'],.9):.3f}, planned {np.median(r['cornerplan']):.3f} | full throttle {100*r['full']:.0f} % | top speed ideal {r['top'][0]:.0f}, driven {r['top'][1]:.0f} km/h | off {r['off']}")
if __name__=='__main__':
    args=[a for a in sys.argv[1:] if a!='--corners'] or ['Push','Balanced']
    with Pool(len(args)) as p:rows=p.map(lap,args,chunksize=1)
    for r in map(split,rows):
        report(r)
        if '--corners' in sys.argv:
            for i,q,p in zip(r['ideals'],r['ratio'],r['cornerplan']):print(f"  {i*STEP:6.0f} m {section(i*STEP)[:20]:20} ideal {r['own'][i]*3.6:4.0f} driven {q*r['own'][i]*3.6:4.0f} km/h  {q:.2f}  plan {p:.2f}")
