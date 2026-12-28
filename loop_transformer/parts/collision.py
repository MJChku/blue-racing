"""Simple convex pieces for the parts whose metal is a mesh of the car model. Run `python3 -m parts.collision` again after race/assets/car.glb has changed.

The surface of a part is cut at the place where two boxes round the halves hold the least volume, again and again, until more cuts do not help. The
result goes to parts/collision.json. So do the few that the catalogue only knows as a distance to their metal: arch liners, hoses, calipers, shells.
Every other part has its boxes, tubes and discs in the catalogue already (parts/solids.py).
"""
import json,math,struct,sys
from pathlib import Path
import numpy as np
from .geometry import HINGES
HERE=Path(__file__).resolve().parent;OUT=HERE/'collision.json';MODEL=HERE.parent/'race/assets/car.glb'
MOST,MANY,WORTH,THIN=12,32,.97,.008               # boxes a small and a large part, share of the volume that a cut must save, least thickness in m
COLUMN,DEEP=.01,.01                      # m, how finely two meshes are compared, and how far they may stand in each other as drawn
AROUND=.12                               # m round the drawn box of a part: a mesh that several parts share counts only there
KINDS={5120:np.int8,5121:np.uint8,5122:np.int16,5123:np.uint16,5125:np.uint32,5126:np.float32}
def read(path):
    """name -> triangles (n,3,3) in the axes of the car."""
    raw=path.read_bytes();n=struct.unpack('<I',raw[12:16])[0];g=json.loads(raw[20:20+n]);body=raw[28+n:]
    def array(i):
        a=g['accessors'][i];v=g['bufferViews'][a['bufferView']];kind=np.dtype(KINDS[a['componentType']]);wide={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']];step=v.get('byteStride',kind.itemsize*wide);start=v.get('byteOffset',0)+a.get('byteOffset',0)
        x=np.stack([np.ndarray((a['count'],),kind,body,start+k*kind.itemsize,(step,)) for k in range(wide)],1).astype(float)
        return x/np.iinfo(kind).max if a.get('normalized') else x
    def turn(q):
        x,y,z,w=q;return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
    out={}
    def walk(i,M,t):
        n=g['nodes'][i];M,t=M@turn(n.get('rotation',(0,0,0,1)))*np.array(n.get('scale',(1,1,1))),M@np.array(n.get('translation',(0,0,0)),float)+t
        if 'mesh' in n:
            faces=[]
            for p in g['meshes'][n['mesh']]['primitives']:
                v=array(p['attributes']['POSITION'])@M.T+t;k=array(p['indices']).astype(int).ravel() if 'indices' in p else np.arange(len(v));faces.append(v[k].reshape(-1,3,3))
            out[n.get('name') or g['meshes'][n['mesh']].get('name','')]=np.concatenate(faces)
        for c in n.get('children',()):walk(c,M,t)
    for i in g['scenes'][g.get('scene',0)]['nodes']:walk(i,np.eye(3),np.zeros(3))
    return out
def cut(points):
    """Boxes (low, high) round a cloud of points."""
    todo=[points];volume=lambda p:np.prod(np.maximum(np.ptp(p,0),THIN));done=False
    while len(todo)<MOST and not done:
        best=None
        for n,p in enumerate(todo):
            if len(p)<40:continue
            for axis in range(3):
                q=p[np.argsort(p[:,axis])];low=np.maximum(np.maximum.accumulate(q,0)-np.minimum.accumulate(q,0),THIN).prod(1);r=q[::-1];high=np.maximum(np.maximum.accumulate(r,0)-np.minimum.accumulate(r,0),THIN).prod(1)[::-1]
                both=low[9:-11]+high[10:-10];k=int(both.argmin());save=volume(p)-both[k]
                if best is None or save>best[0]:best=(save,n,q[:k+10],q[k+10:])
        total=sum(map(volume,todo));done=best is None or best[0]<(1-WORTH)*total
        if not done:_,n,a,b=best;todo[n:n+1]=[a,b]
    return [(p.min(0),p.max(0)) for p in todo]
def cover(points,cell):
    """Boxes that cover a hollow shell, for which no single cut helps: the largest box of filled cells, then the largest of what is left, and so on."""
    low=points.min(0);k=((points-low)/cell).astype(int);full=np.zeros(k.max(0)+1,bool);full[tuple(k.T)]=True;left=full.copy();out=[]
    while len(out)<MANY and left.sum()>.04*full.sum():
        best=(0,)
        for seed in np.argwhere(left)[::max(1,left.sum()//60)]:
            a,b=seed.copy(),seed+1;grown=True
            while grown:
                grown=False
                for axis in range(3):
                    for way in (0,1):
                        p,q=a.copy(),b.copy()
                        if way:q[axis]+=1
                        else:p[axis]-=1
                        if p[axis]>=0 and q[axis]<=full.shape[axis] and full[tuple(map(slice,p,q))].all():a,b,grown=p,q,True
            n=left[tuple(map(slice,a,b))].sum()
            if n>best[0]:best=(n,a,b)
        _,a,b=best;left[tuple(map(slice,a,b))]=False;inside=points[((k>=a)&(k<b)).all(1)];out.append((inside.min(0),inside.max(0)))
    return out
def pieces(p):return cover(p,.06) if np.ptp(p,0).max()>1 else cut(p)
def spread(faces,step=.03):
    """Points over the triangles, no further apart than `step`."""
    out=[faces.reshape(-1,3)]
    for a,b,c in faces:
        n=int(max(np.linalg.norm(b-a),np.linalg.norm(c-a),np.linalg.norm(c-b))/step)
        if n>1:u,v=np.meshgrid(np.arange(n+1)/n,np.arange(n+1)/n);k=u+v<=1;out.append(a+u[k][:,None]*(b-a)+v[k][:,None]*(c-a))
    return np.concatenate(out)
def ways(cloud,out,off={}):
    """Boxes are coarser than the metal, and two that catch on each other could hold a part that is free to go. Where the meshes of two parts leave each
    other a straight way along an axis, the boxes must leave it too: what two boxes share across that way, and a centimetre more for a way that
    bends, is taken off the one that loses less. `off`: the way (axis, sign) on which the workshop takes a part away, past all that was fitted before
    it. That one is free also where the drawing lets two sheets run through each other, as the inside of a door and the sill."""
    names=list(out);boxes={i:np.array(out[i]) for i in names};low={i:p.min(0) for i,p in cloud.items()};high={i:p.max(0) for i,p in cloud.items()}
    def columns(p,k,up,at,n):                # nearest and farthest point of every column along axis k
        q=np.floor((np.delete(p,k,1)-at)/COLUMN).astype(int);ok=((q>=0)&(q<n)).all(1);q,x=q[ok],p[ok,k]*up;a=np.full(n,np.inf);b=np.full(n,-np.inf);np.minimum.at(a,tuple(q.T),x);np.maximum.at(b,tuple(q.T),x);return a,b
    for m,i in enumerate(names):
        for j in names[m+1:]:
            if (np.maximum(low[i],low[j])-np.minimum(high[i],high[j])>.05).any():continue
            for k in range(3):
                rest=[x for x in range(3) if x!=k];at=np.maximum(low[i],low[j])[rest]-2*COLUMN;n=np.ceil((np.minimum(high[i],high[j])[rest]-at)/COLUMN).astype(int)+2
                if (n<3).any():continue
                for up in (1,-1):            # may part i go that way past part j?
                    first,_=columns(cloud[i],k,up,at,n);_,last=columns(cloud[j],k,up,at,n);shut=last>first+DEEP
                    mine=off.get(j)==(k,-up)
                    if not mine and (shut[1:-1,1:-1]&shut[2:,1:-1]&shut[:-2,1:-1]&shut[1:-1,2:]&shut[1:-1,:-2]).any():continue      # more than an edge stands in the way
                    for a in boxes[i]:
                        for b in boxes[j]:
                            deep=up*b[k]+b[3+k]-up*a[k]+a[3+k];both={x:min(a[x]+a[3+x],b[x]+b[3+x])-max(a[x]-a[3+x],b[x]-b[3+x]) for x in rest}
                            if deep<=0 or min(both.values())<=0:continue
                            both[k]=deep;_,x,q=min((o/(2*c[3+x]),x,q) for x,o in both.items() for q,c in enumerate((a,b)));c,d=(a,b) if q==0 else (b,a);over=min(both[x]+(0 if x==k else DEEP),2*c[3+x]-THIN/2)
                            side=(up if q==0 else -up) if x==k else 1 if c[x]>d[x] else -1
                            if over>0:c[3+x]-=over/2;c[x]+=over/2*side
    return {i:[[round(float(x),4) for x in b] for b in boxes[i]] for i in names}
def bounds(p):
    """Boxes along the axes of the car round every solid of a catalogue part."""
    from .solids import Solid
    s=Solid(p);out=[]
    for f,axis,at in s.all:
        if hasattr(f,'cylinder'):c,d,r,l,_=f.cylinder;y=s.turn@(axis@d);h=abs(y)*l/2+r*np.sqrt(np.maximum(0,1-y*y))
        elif hasattr(f,'box'):h,c,t=f.box;h=abs(s.turn@(axis@t))@h
        else:continue
        out.append((s.turn@(axis@c+at)+np.array(p['pos'],float),h))
    return out
def cleared(out,book):
    """What lies under a cover must not hold it either, so the boxes of a cover leave free what the catalogue has behind it."""
    rests={}
    for j in book.order:rests[j]={j}.union(*(rests[n] for n in book.parts[j]['needs']))      # all that a part sits on
    walls={j:bounds(q) for j,q in book.parts.items() if not q['mesh'].get('glb')}
    for i,p in book.parts.items():
        if not p['mesh'].get('glb') or not any(p['explode']):continue
        k=int(np.abs(p['explode']).argmax());up=1 if p['explode'][k]>0 else -1;rest=[x for x in range(3) if x!=k];boxes=[np.array(b) for b in out[i]];edge=max(up*b[k]+b[3+k] for b in boxes)
        for j,solids in walls.items():
            if i in rests[j]:continue
            for c,h in solids:
                if up*c[k]+h[k]>edge:continue            # it stands out of the cover
                for a in boxes:
                    both={x:min(a[x]+a[3+x],c[x]+h[x])-max(a[x]-a[3+x],c[x]-h[x]) for x in rest};deep=up*c[k]+h[k]-up*a[k]+a[3+k]
                    if deep<=0 or min(both.values())<=0:continue
                    both[k]=deep;x=min(both,key=lambda x:both[x]/a[3+x]);side=up if x==k else 1 if a[x]>c[x] else -1;over=min(both[x]+(0 if x==k else .002),2*a[3+x]-THIN/2);a[3+x]-=over/2;a[x]+=over/2*side
        out[i]=[[round(float(x),4) for x in b] for b in boxes]
    return out
def pin(book,door):
    """Where the hinge pins of a door stand, seen from above."""
    x,_,z=HINGES[door][0];return x,z
def swinging(out,book,most=70):
    """A door has to turn about its pins without its inner edge catching on the pillar: what still catches is taken off the boxes of the door."""
    corners=np.array([[x,y,z] for x in (-1,0,1) for y in (-1,0,1) for z in (-1,0,1)],float)
    rests={}
    for j in book.order:rests[j]={j}.union(*(rests[n] for n in book.parts[j]['needs']))
    for door in [i for i in out if i.startswith('door.')]:
        x,z=pin(book,door);foot=np.array([x,0.,z]);way=-math.copysign(1,x);boxes=[np.array(b) for b in out[door]];size,at=map(np.array,book.box[door])
        walls=[np.array([*c,*h]) for j,p in book.parts.items() if door not in rests[j] for c,h in ([(b[:3],b[3:]) for b in out[j]] if j in out else bounds(p))]
        walls=[w for w in walls if (abs(w[:3]-at)<size/2+w[3:]+.05).all()]
        deep=lambda b,p:(b[3:]-abs(p-b[:3])).min(1)
        for angle in np.radians([.3,1,2,3,4,6,8,11,16,22,30,40,50,60,most]):
            c,s=math.cos(angle*way),math.sin(angle*way);R=np.array([[c,0,s],[0,1,0],[-s,0,c]])
            for a in boxes:
                for w in walls:
                    for _ in range(8):
                        p=a[:3]+corners*a[3:];moved=(p-foot)@R.T+foot;q=w[:3]+corners*w[3:];back=(q-foot)@R+foot
                        one=deep(w,moved);one=one*(one>np.maximum(deep(w,p),0));two=deep(a,back);two=two*(two>np.maximum(deep(a,q),0));worst=max(one.max(),two.max())
                        if worst<=1e-9:break
                        hit=p[one.argmax()] if one.max()>=two.max() else back[two.argmax()];side=np.where(hit>=a[:3],1,-1)
                        k=int(((a[3:]-abs(hit-a[:3])+worst+.004)/a[3:]).argmin());cut=min(a[3+k]-abs(hit[k]-a[k])+worst+.004,2*a[3+k]-THIN/2)
                        if cut<=0:break
                        a[3+k]-=cut/2;a[k]-=cut/2*side[k]
        out[door]=[[round(float(v),4) for v in b] for b in boxes if (b[3:]>=THIN/4-1e-9).all()]
    return out
def filled(part,size,at):
    """Points in the metal of a part that is a distance function: a grid as fine as a fortieth of its length, or a quarter of its least width."""
    size=np.maximum(size,2e-3);step=min(size.max()/40,max(size.min()/4,size.max()/80));axes=[np.arange(a-s/2-step/2,a+s/2+step,step) for a,s in zip(at,size)]
    q=np.stack(np.meshgrid(*axes,indexing='ij'),-1).reshape(-1,3);return q[part.distance(q)<=step/2]
def make(path=MODEL):
    from . import BOOK
    from .solids import Solid
    from .geometry import MODEL_OFFSET
    mesh=read(path);out={};cloud={}
    for i,p in BOOK.parts.items():
        if not p['mesh'].get('glb'):continue
        n='column_mesh' if i=='steering_wheel' else i.replace('.','_');names=[x for x in (n,f"{n}-{p['variants'][0]['id']}") if x in mesh]      # the metal that all variants share, and that of the first
        if not names:raise SystemExit(f'{path.name} has no {n} for {i}')
        near=lambda step:(lambda p:p[(abs(p-at)<=size/2+AROUND).all(1)])(spread(np.concatenate([mesh[n] for n in names]),step)-np.array(MODEL_OFFSET))
        size,at=map(np.array,BOOK.box[i]);p=near(.03);cloud[i]=near(.6*COLUMN)
        out[i]=[[round(float(x),4) for x in (*(a+b)/2,*np.maximum((b-a)/2,THIN/2))] for a,b in pieces(p)]
    off={i:(k:=int(np.abs(BOOK.parts[i]['explode']).argmax()),1 if BOOK.parts[i]['explode'][k]>0 else -1) for i in out}
    names=[i for i in BOOK.order if i in out];out=ways(cloud,{i:out[i] for i in names},off)
    for i,p in BOOK.parts.items():
        s=Solid(p)
        if p['mesh'].get('glb') or any(hasattr(f,'cylinder') or hasattr(f,'box') for f,_,_ in s.all):continue
        q=filled(s,*map(np.array,BOOK.box[i]))
        if len(q):out[i]=[[round(float(x),4) for x in (*(a+b)/2,*np.maximum((b-a)/2,5e-4))] for a,b in cut(q)]
    return swinging(cleared(out,BOOK),BOOK)
if __name__=='__main__':
    out=make();OUT.write_text(json.dumps(out,separators=(',',':')).replace('],"',']\n,"')+'\n',encoding='utf-8');print(', '.join(f'{i} {len(b)}' for i,b in out.items()))
