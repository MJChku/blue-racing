"""The outer skin of the drawn car as one closed grid of points: python3 tools/measure_skin.py [model.glb]

Every point of the drawn skin is seen from a line inside the car along its middle: square to it between the axles, and from its two ends over a quarter
circle towards nose and tail. In each direction the outermost point counts. The wheels fill their houses, and a flat underside at the height of the
floor closes the shape: how the gap below it widens or leaks is for the engine. Both halves are the same (their mean). Writes
loop_transformer/parts/skin.json; the engine works out the flow and the forces on it (physics/hull.hpp). Run it again after a change of shape.
"""
import json,pathlib,sys
import numpy as np
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
from model import triangles,owners
from parts.geometry import FLOOR
FRONT,REAR,BEND,AXIS=1.45,-1.55,1.0,.36  # m: ends of the line, its height, and the length on the grid that a radian of the quarter circles takes
END=np.pi/2*BEND
SIZE=(90,54)                              # cells along and across the left half (see engine/NOTES.md for finer and coarser ones)
DIFFUSER=(.69,-2.2)                       # m: half its width and its end; the underside goes that far, flat
LEAVES=(-1.8,.15)                         # behind this z the skin ends above the diffuser, at this height; m
EVEN=.06                                  # m: details shorter than about twice this lie in the slow air on the skin; the outer flow goes over them
FINE=.02                                  # m, step of the picture that the grid is read from
# These stand out of the skin, have two free faces or lie under others: they are pieces of their own (parts/air.py) or nothing the stream meets.
UNDER=-3
FREE=('splitter','floor','diffuser','wing','gurney','skirt','endplate','canard_lower','canard_upper','wing_post','fin','exhaust','mirror','wheel_arch','rear_lights','vents','wipers','arch',
      'seats','driver_seat','mats','pedal_box','dashboard','headliner','steering_wheel','steering_column','insulation','firewall','harness','extinguisher','fuel_tank')
HOME={'headlight':'front_clam'};PARTS=('tub','front_clam','rear_clam','door','window','windscreen','roof','rear_window')
def points(path,cell=.006):
    """Points all over the skin and the wheels, m, with the number of their part; -1 for a wheel."""
    own=owners();V=[];K=[]
    for name,t in triangles(path):
        if name.startswith('Wheel'):V.append(t);K+=[-1]*len(t);continue
        base,_,version=name.partition('-')
        if version and version not in('standard','lip','closed','blank'):continue
        part=own.get(name) or own.get(base)
        if part is None or part.split('.')[0] in FREE:continue
        part=part.split('.')[0];V.append(t);K+=[PARTS.index(HOME.get(part,part)) if HOME.get(part,part) in PARTS else -2]*len(t)
    V=np.concatenate(V);K=np.array(K);ok=(K>-2)&(abs(V[:,:,0]).max(1)<1.2);V,K=V[ok],K[ok];area=np.linalg.norm(np.cross(V[:,1]-V[:,0],V[:,2]-V[:,0]),axis=1)/2
    k=np.repeat(np.arange(len(V)),np.maximum(1,np.ceil(area/cell**2)).astype(int));r=np.random.default_rng(1).random((len(k),2));flip=r.sum(1)>1;r[flip]=1-r[flip]
    return V[k,0]+(V[k,1]-V[k,0])*r[:,:1]+(V[k,2]-V[k,0])*r[:,1:],K[k]
def chart(P):
    """Place on the grid and distance from the line: along the car from the tail (m), turn from straight down over the left side (0) to straight up (pi) and on over the right."""
    z=np.clip(P[:,2],REAR,FRONT);d=P[:,2]-z;r=np.hypot(P[:,0],P[:,1]-AXIS);return np.where(d>0,FRONT-REAR,0)+(z-REAR)*(d==0)+np.arctan2(d,r)*BEND,np.arctan2(P[:,0],AXIS-P[:,1])%(2*np.pi),np.hypot(r,d)
def place(s,a,r):
    """The point at that place of the grid."""
    z=np.clip(s+REAR,REAR,FRONT);b=(s+REAR-z)/BEND;return np.stack([r*np.cos(b)*np.sin(a),AXIS-r*np.cos(b)*np.cos(a),z+r*np.sin(b)],-1)
def surface(path):
    P,K=points(path);up=P[:,1]>FLOOR;P,K=P[up],K[up]
    # Outline of all that lies below .16 m: a wall down to the floor, and the floor inside it.
    low=P[P[:,1]<.16];cut=np.round(low[:,2]/.02).astype(int);wall=[]
    for c in np.unique(cut):
        x=np.abs(low[cut==c,0]).max();wall.append((c*.02,x))
    wall=np.array([(DIFFUSER[1],DIFFUSER[0])]+[w for w in wall if w[0]>DIFFUSER[1]+.03]);h=np.linspace(FLOOR,.16,40)
    zs=np.arange(wall[0,0],wall[-1,0],.005);x=np.interp(zs,wall[:,0],wall[:,1]);side=np.stack([np.repeat(x,len(h)),np.tile(h,len(x)),np.repeat(zs,len(h))],1)
    front=[]
    for z,e in (wall[-1],wall[0]):
        w=np.arange(-e,e,.005);front.append(np.stack([np.repeat(w,len(h)),np.tile(h,len(w)),np.full(len(w)*len(h),z)],1))
    extra=np.concatenate([side,side*[-1,1,1],*front]);w=np.arange(-1,1.0001,.004);floor=np.stack([(x[:,None]*w).ravel(),np.full(len(x)*len(w),FLOOR),np.repeat(zs,len(w))],1);P=np.concatenate([P,extra,floor]);K=np.concatenate([K,np.full(len(extra),-1),np.full(len(floor),UNDER)])
    s,a,r=chart(P);most=FRONT-REAR+END;ns,na=int(round((most+END)/FINE)),2*int(round(np.pi/FINE*.5));i=np.clip(((s+END)/(most+END)*ns).astype(int),0,ns-1);j=np.clip((a/(2*np.pi)*na).astype(int),0,na-1)
    code=i*na+j;order=np.lexsort((-r,code));first=order[np.r_[True,np.diff(code[order])!=0]];R=np.full((ns,na),np.nan);R.ravel()[code[first]]=r[first]
    known=order[K[order]!=-1];first=known[np.r_[True,np.diff(code[known])!=0]];W=np.full((ns,na),-1);W.ravel()[code[first]]=K[first];return R,W          # wheels and the wall lie in front of what is behind them
def smooth(path):
    """The left half of the picture as the mean of both, with its holes filled and single points taken out."""
    R,W=surface(path);na=R.shape[1];L=R[:,:na//2];M=R[:,::-1][:,:na//2];R=np.where(np.isnan(L),M,np.where(np.isnan(M),L,(L+M)/2));P=W[:,:na//2];Q=W[:,::-1][:,:na//2];W=np.where(P==-1,Q,P)
    while np.isnan(R).any():                 # a hole takes the mean of its neighbours
        q=np.pad(R,1,constant_values=np.nan);near=np.stack([q[1+i:q.shape[0]-1+i,1+j:q.shape[1]-1+j] for i in(-1,0,1) for j in(-1,0,1)]);n=(~np.isnan(near)).sum(0);R=np.where(np.isnan(R)&(n>0),np.nansum(near,0)/np.maximum(n,1),R)
    q=np.pad(R,2,mode='edge');near=np.stack([q[2+i:q.shape[0]-2+i,2+j:q.shape[1]-2+j] for i in range(-2,3) for j in range(-2,3)]);R=np.median(near,0)
    # The flow past the car does not go into shut lines, grilles and slots: a mean over EVEN on each side, along and across; the middle plane mirrors.
    k=int(round(3*EVEN/FINE));w=np.exp(-.5*(np.arange(-k,k+1)*FINE/EVEN)**2);w/=w.sum();q=np.pad(np.pad(R,((k,k),(0,0)),mode='edge'),((0,0),(k,k)),mode='symmetric')
    q=np.apply_along_axis(np.convolve,0,q,w,'valid');return np.apply_along_axis(np.convolve,1,q,w,'valid'),W
def grid(picture,along,across,shift=(0.,0.)):
    """Corners of `along` x `across` cells on the left half, up to three parts that each cell shows and the share of it that is skin of each. `shift` in cells."""
    R,W=picture;ns,na=R.shape;whole=FRONT-REAR+2*END
    cut=lambda n,d:np.unique(np.clip((np.arange(n+1+(d>0))-d)/n,0,1));S,A=cut(along,shift[0]),cut(across,shift[1])
    def at(s,a):
        x,y=np.clip(s*ns-.5,0,ns-1.001),np.clip(a*na-.5,0,na-1.001);i,j=x.astype(int),y.astype(int);u,v=x-i,y-j
        p=place(s*whole-END,a*np.pi,(R[i,j]*(1-v)+R[i,j+1]*v)*(1-u)+(R[i+1,j]*(1-v)+R[i+1,j+1]*v)*u);p[...,1]=np.maximum(p[...,1],FLOOR);return p
    s,a=np.meshgrid(S,A,indexing='ij');P=at(s,a);part=np.full((len(S)-1,len(A)-1,3),-1);share=np.zeros(part.shape)
    for i in range(part.shape[0]):
        for j in range(part.shape[1]):
            u,v=np.meshgrid(S[i]+(S[i+1]-S[i])*(np.arange(10)+.5)/10,A[j]+(A[j+1]-A[j])*(np.arange(10)+.5)/10);p=at(u,v)
            seen=W[np.clip((u*ns).astype(int),0,ns-1),np.clip((v*na).astype(int),0,na-1)];skin=(seen!=UNDER)&((p[...,2]>LEAVES[0])|(p[...,1]>LEAVES[1]))
            n=np.bincount(seen[(seen>=0)&skin],minlength=len(PARTS)).astype(float);n[np.argmax(n)]+=((seen<0)&skin).sum()       # wheels and the wall down to the floor lie in front of the tub
            k=np.argsort(-n)[:3];part[i,j]=np.where(n[k]>0,k,-1);share[i,j]=n[k]/seen.size;part[i,j,0]=k[0]
    return P,part,share
if __name__=='__main__':
    P,part,share=grid(smooth(sys.argv[1] if len(sys.argv)>1 else ROOT/'loop_transformer/race/assets/car.glb'),*SIZE)
    F=np.cross(P[1:,1:]-P[:-1,:-1],P[:-1,1:]-P[1:,:-1])/2*share.sum(2)[...,None];n=np.linalg.norm(F,axis=2);print(len(part)*part.shape[1],'cells on one half,',round(2*n.sum(),2),'m2 of skin; ahead',round(2*F[...,2][F[...,2]>0].sum(),3),'back',round(2*F[...,2][F[...,2]<0].sum(),3),'above',round(2*F[...,1].sum(),3))
    number=lambda x:json.dumps(np.round(x,4).tolist()).replace(' ','')
    (ROOT/'loop_transformer/parts/skin.json').write_text('{"about":"Written by tools/measure_skin.py: corners of the cells of the left half, from the tail to the nose and from the middle of the underside to the middle of the top, the parts each shows, three places with -1 for none, and the share of it that is skin of each.",\n"parts":'+json.dumps(PARTS)+',\n"corners":'+number(P)+',\n"part":'+number(part)+',\n"share":'+number(share)+'}\n')
