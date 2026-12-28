"""Outer surface of every body panel, as flat facets for the air loads: python3 tools/measure_facets.py [model.glb]

Looks at the drawn car from above, from both sides, from ahead and from behind on a grid of 1 cm. What is seen first belongs to the outer
surface, and each point counts for the side it faces most. Points of a panel that face alike become one facet: its centre, the direction
out of it and its area. Writes loop_transformer/parts/facets.json. Run it again after a change of shape; it only needs the names of the parts.
"""
import json,math,pathlib,struct,sys
import numpy as np
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'loop_transformer'))
from parts import BOOK
from parts.geometry import MODEL_OFFSET
KIND={5120:np.int8,5121:np.uint8,5122:np.int16,5123:np.uint16,5125:np.uint32,5126:np.float32};WIDE=dict(SCALAR=1,VEC2=2,VEC3=3,VEC4=4,MAT4=16)
SKIP=('Wheel','Interior','Engine','License','dummy','seats','driver_seat','mats','pedal','dashboard','headliner','column','insulation','firewall','harness','extinguisher','fuel_tank')
OWN=dict(BodyWindshield='windscreen')           # every other node carries the name of its part
def triangles(path):
    """Corners of every triangle in car space with the name of its node."""
    b=pathlib.Path(path).read_bytes();n=struct.unpack('<I',b[12:16])[0];g=json.loads(b[20:20+n]);raw=memoryview(b)[28+n:]
    def read(i):
        a=g['accessors'][i];v=g['bufferViews'][a['bufferView']];k=KIND[a['componentType']];w=WIDE[a['type']];size=np.dtype(k).itemsize*w;step=v.get('byteStride') or size;at=v.get('byteOffset',0)+a.get('byteOffset',0)
        x=np.ndarray((a['count'],w),k,raw,at,(step,np.dtype(k).itemsize)).astype(float)
        return x/np.iinfo(k).max if a.get('normalized') else x
    def turn(q):x,y,z,w=q;return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
    out=[]
    def walk(i,M,t):
        x=g['nodes'][i]
        if 'matrix' in x:m=np.reshape(x['matrix'],(4,4)).T;A,s=m[:3,:3],m[:3,3]
        else:A,s=turn(x.get('rotation',[0,0,0,1]))*np.array(x.get('scale',[1,1,1])),np.array(x.get('translation',[0,0,0]))
        t=M@s+t;M=M@A
        if 'mesh' in x:
            for p in g['meshes'][x['mesh']]['primitives']:
                if x.get('name','').startswith('door') and g['materials'][p['material']]['name'].startswith(('Interior','Paint 3','Hardware','Belt','Button','Grille')):continue      # the card inside the door hangs down behind the skirt
                v=read(p['attributes']['POSITION'])@M.T+t-np.array(MODEL_OFFSET);k=read(p['indices']).astype(int).ravel() if 'indices' in p else np.arange(len(v));out.append((x.get('name',''),v[k].reshape(-1,3,3)))
        for c in x.get('children',()):walk(c,M,t)
    for i in g['scenes'][g.get('scene',0)]['nodes']:walk(i,np.eye(3),np.zeros(3))
    return out
def owners():return {**OWN,**{i.replace('.','_'):i for i in BOOK.parts}}
def facets(path,cell=.01):
    own=owners();named=[];V=[]
    for name,t in triangles(path):
        base=name.split('-')[0]
        if '-' in name and name.split('-')[1] not in('standard','lip','closed','blank'):continue
        part=own.get(name) or own.get(base)
        if name.startswith('Wheel'):V.append(t);named+=[-1]*len(t);continue
        if part is None or name.startswith(SKIP) or PLATES(part):continue
        V.append(t);k=PARTS.index(part) if part in PARTS else PARTS.append(part) or len(PARTS)-1;named+=[k]*len(t)
    V=np.concatenate(V);named=np.array(named);n=np.cross(V[:,1]-V[:,0],V[:,2]-V[:,0]);area=np.linalg.norm(n,axis=1)/2;ok=(area>1e-10) & (abs(V[:,:,0]).max(1)<1.2);V,named,n,area=V[ok],named[ok],n[ok]/(2*area[ok,None]),area[ok]
    count=np.maximum(1,np.ceil(area/(cell*cell)*6)).astype(int);k=np.repeat(np.arange(len(V)),count);r=np.random.default_rng(1).random((len(k),2));flip=r.sum(1)>1;r[flip]=1-r[flip]
    P=V[k,0]+(V[k,1]-V[k,0])*r[:,:1]+(V[k,2]-V[k,0])*r[:,1:];rows=[]
    for axis,sign in ((1,1),(0,1),(0,-1),(2,1),(2,-1)):
        u,v=[a for a in range(3) if a!=axis];grid=np.floor(P[:,[u,v]]/cell).astype(int);code=(grid[:,0]+2000)*4000+grid[:,1]+2000;depth=sign*P[:,axis]
        order=np.lexsort((-depth,code));first=order[np.r_[True,np.diff(code[order])!=0]];m=n[k[first]];m=m*np.sign(m[:,axis]*sign+1e-12)[:,None]            # paint has no thickness: out is the side one looks from
        mine=(np.argmax(abs(m),1)==axis) & (named[k[first]]>=0) & (P[first,1]>.03)
        for i,q in zip(first[mine],m[mine]):rows.append((named[k[i]],*P[i],*q,cell*cell/abs(q[axis]),axis*2+(sign<0)))
    return np.array(rows)
PARTS=[]
PLATES=lambda i:i.split('.')[0] in('splitter','floor','diffuser','wing','gurney','skirt','endplate','canard_lower','canard_upper','wing_post','fin','exhaust','mirror','wheel_arch','rear_lights','vents')      # these have two free faces, or lie under others
HOME={'headlight':'front_clam','arch.f':'front_clam','arch.r':'rear_clam','tub':'tub'}
def home(i):return next((v for k,v in HOME.items() if i.startswith(k)),i)
def ahead(n):
    """The direction in a facet that points most to the nose; up on one that faces ahead."""
    v=np.array([0,0,1.])-n*n[2] if abs(n[2])<.99 else np.array([0,1.,0]);return v/np.linalg.norm(v)
def sides(spread,n,area):
    """Width and length of the rectangle with this area whose points spread like those of the facet."""
    a=ahead(n);b=np.cross(n,a);r=math.sqrt(max(1e-6,b@spread@b)/max(1e-6,a@spread@a));return math.sqrt(area*r),math.sqrt(area/r)
def gather(R,most=19):
    """The left half with what both halves show, joined into `most` facets: first those of one part that face alike and lie close together.
    What faces up, ahead or back is one facet across the car; the rest gets its mirror image."""
    X=[]
    lean=np.round(R[:,4:7]*4);key=np.stack([R[:,0],R[:,8]//2,*lean.T*[[1]],np.floor((R[:,3]+3)/.4),np.sign(R[:,1])],1);_,g=np.unique(key,axis=0,return_inverse=True)
    for i in range(g.max()+1):
        q=R[g==i];w=q[:,7]/2;part=home(PARTS[int(q[0,0])]);s=np.sign(q[0,1]) or 1.;part=part.replace('.r','.l');flip=np.array([s,1,1])
        at=q[:,1:4]*flip;X.append([part,w.sum(),(at*w[:,None]).sum(0)/w.sum(),(q[:,4:7]*w[:,None]).sum(0)*flip,(at*w[:,None]).T@at])
    def cost(a,b):
        if a[0]!=b[0]:return 1e9
        w=a[1]+b[1];return np.linalg.norm(a[3])+np.linalg.norm(b[3])-np.linalg.norm(a[3]+b[3])+.08*a[1]*b[1]/w*((a[2]-b[2])**2).sum()
    C=np.array([[cost(a,b) if i>j else 1e9 for j,b in enumerate(X)] for i,a in enumerate(X)]);live=list(range(len(X)))
    while len(live)>most:
        i,j=np.unravel_index(np.argmin(C),C.shape);a,b=X[i],X[j];w=a[1]+b[1];X[j]=[a[0],w,(a[2]*a[1]+b[2]*b[1])/w,a[3]+b[3],a[4]+b[4]];C[i,:]=C[:,i]=1e9;live.remove(i)
        for k in live:
            if k!=j:C[max(j,k),min(j,k)]=cost(X[j],X[k])
    out=[]
    for k in live:
        p,w,c,v,m=X[k];s=float(np.linalg.norm(v));n=v/s
        if abs(n[0])<.45 and not p.endswith('.l'):v=np.array([0,2*v[1],2*v[2]]);s=float(np.linalg.norm(v));m=2*m;m[0,1:]=m[1:,0]=0;c=np.array([0,c[1],c[2]]);out.append((p,s,c,v/s,*sides(m/(2*w)-np.outer(c,c),v/s,s)))
        else:z=sides(m/w-np.outer(c,c),n,s);out+=[(p,s,c,n,*z),(p.replace('.l','.r'),s,c*[-1,1,1],n*[-1,1,1],*z)]
    return sorted(out,key=lambda x:(x[0],-x[1]))
if __name__=='__main__':
    path=sys.argv[1] if len(sys.argv)>1 else ROOT/'loop_transformer/race/assets/car.glb';R=facets(path);F=gather(R)
    A=np.array([f[1]*f[3] for f in F]);print(len(F),'facets,',round(sum(f[1] for f in F),2),'m2; ahead',round(A[A[:,2]>0,2].sum(),3),'behind',round(-A[A[:,2]<0,2].sum(),3),'above',round(A[A[:,1]>0,1].sum(),3),'one side',round(A[A[:,0]>0,0].sum(),3))
    rows=[dict(part=p,area=round(a,4),span=round(w,3),chord=round(l,3),at=[round(float(x),3)+0. for x in c],out=[round(float(x),3)+0. for x in d]) for p,a,c,d,w,l in F]
    (ROOT/'loop_transformer/parts/facets.json').write_text('[\n'+',\n'.join(json.dumps(r) for r in rows)+']\n')
    for r in rows:print(r)
