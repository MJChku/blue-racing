"""Puts every screw on metal. The drawn shapes are simpler than real castings, so a part gets a boss, with a web to its nearest metal,
wherever one of its screws would otherwise pass it by. Each head then sits on the surface it clamps.

tools/places.py keeps the places of the heads in places.json, which the engine and the page read. The bosses are drawings only.
"""
import numpy as np
from .solids import Solid
REACH=.17                 # longest web, m
def turned_from_side(id):
    """Lock nuts and rings run on a rod that sticks out in front of them: an open spanner reaches them from the side."""
    return id.rsplit('.',1)[-1] in ('lock','lock1','lock2','ring')
def hidden(id):
    """Hub nuts run inside a bearing whose drawing has no room for the thread."""
    return id.startswith('hub.') and id.endswith('.nut')
# The throws of the crank are not drawn. The others sit in the open inside of a case that is drawn solid, and go in before its cover closes it.
HOUSED=dict(crankshaft=('rod_cap','con_rod'),gear_case=('input_shaft','output_shaft','gear','shift_forks','diff','crown_wheel','diff_plates'),block=('crankshaft','main_cap','main_shell','rod_shell','thrust_washer','oil_jet','crank_seal','con_rod','piston','rod_cap','wrist_pin','pin_clip','ring_top','ring_second','ring_oil'))
def housed(part,case):return part.split('.')[0] in HOUSED.get(case,())
def contact(s):
    """How far from the screw's centre line metal still counts as touched: the thread, or the face of a nut."""
    return max(s['diameter']/2000+.001,s['size']*.00055 if s['head']=='nut' else 0)
def depths(s,share):return np.linspace(0,s['length']/1000*share,15)[:,None] if share<1 else np.linspace(.2,1,15)[:,None]*s['length']/1000
def misses(s,part,onto):
    """Gaps from the shank to the part under the head, and to the part it goes into, m. None where all is well or nothing is drawn."""
    p,a=np.array(s['pos']),np.array(s['axis']);out=[]
    for solid,share in ((part,.7),(onto,1)):
        gap=solid.distance(p-a*depths(s,share)).min() if solid.known else 0.
        out.append(gap if gap>contact(s) else None)
    if hidden(s['id']):out[1]=None
    return out
def nearest(solid,p):
    for _ in range(12):
        d=solid.distance(p)[0]
        if d<.0005:break
        e=np.eye(3)*1e-4;g=(solid.distance(p+e)-solid.distance(p-e))/2e-4;p=p-g/max(np.linalg.norm(g),.3)*d
    return p
def boss(book,solids,id,s,near,far):
    """Metal round the screw between two depths, joined to the rest of the part."""
    part,solid=book.parts[id],solids[id];p,a=np.array(s['pos']),np.array(s['axis']);r=max(.0009*s['diameter'],s['diameter']/2000+.003)
    m=(p-a*(near+far)/2);q=nearest(solid,m);d=np.linalg.norm(q-m)
    if d>REACH:raise ValueError(f"{s['id']} is {d*1000:.0f} mm from {id}")
    into=lambda x:[round(float(v),5) for v in (x-solid.at)@solid.turn]
    finish=(part['mesh'].get('parts') or [part['mesh']])[0].get('finish','steel');rod=lambda x,y,r:dict(shape='rod',**{'from':into(x),'to':into(y)},radius=round(r,5),finish=finish)
    new=[rod(p-a*near,p-a*far,r)]
    if d>r*.8:new.append(rod(m,q+(q-m)/d*.004,min(r*.75,(far-near)*.5)))
    return new
def seat(s,solids,last=True):
    """Slides the head along its axis to the outside of the metal it clamps."""
    p,a=np.array(s['pos']),np.array(s['axis']);t=np.arange(-.012,.0401,.0005);d=np.min([x.distance(p+a*t[:,None]) for x in solids if x.known] or [np.full(len(t),9.)],0)
    inside=d<-1e-4;k=24                                   # t[24] is the present place
    if inside[k:k+3].any():
        while k<len(t) and inside[k:k+3].any():k+=1
        if k>=len(t):
            if last:raise ValueError(s['id']+' has its head deep inside the metal')
            return
    elif inside[:k].any():k=int(np.nonzero(inside[:k])[0][-1])+1
    else:return
    s['pos']=[round(float(x),5) for x in p+a*t[k]]
def backwards(book):
    """Screws that point the wrong way: the metal of the two parts, as drawn before any boss is added, is nearer in front of the head than
    along the shank. A screw with metal equally near on both sides passes either way: of 953 that can be judged, 7 in 10 are caught when reversed.
    """
    solids={i:Solid(p) for i,p in book.parts.items()};out=[];t=np.linspace(0,1,20)[:,None]
    for s in book.screws.values():
        if turned_from_side(s['id']):continue
        p,a=np.array(s['pos']),np.array(s['axis'])*s['length']/1000;q=[solids[i] for i in {s['part'],s['onto']} if solids[i].known and not housed(s['part'],i)]
        behind,ahead=[sum(max(x.distance(p+a*t*e).min(),0) for x in q) for e in (-1,1)]
        if behind>.002 and ahead<.8*behind:out.append((s['id'],behind,ahead))
    return out
ROOM=(.002,.006,.010,.014,.018)     # of the tool, along the axis in front of the head, m
def blocked(book,solids):
    """Heads a tool cannot reach: (screw, part in the way, depth of the free room in m).

    What counts is the screw's own part, the part it goes into, and every part that is on the car by then in the fitting order,
    except those that need the screw's part: they come off first.
    """
    at={id:i for i,id in enumerate(book.order)};users={}
    def later(id):
        if id not in users:
            users[id]={id}
            for q,p in book.parts.items():
                if id in p['needs']:users[id]|=later(q)
        return users[id]
    screws=[s for s in book.screws.values() if not turned_from_side(s['id'])];out=[];room=np.array(ROOM)
    points=np.array([np.array(s['pos'])+np.array(s['axis'])*t for s in screws for t in ROOM])
    near={}
    for id,solid in solids.items():
        if not solid.known:continue
        hit=(solid.distance(points)<-.0005).reshape(len(screws),-1)
        for i in np.nonzero(hit.any(1))[0]:
            s=screws[i];p=s['part']
            if housed(p,id) or id not in (p,s['onto']) and (at[id]>at[p] or id in later(p)):continue
            out.append((s['id'],id,float(room[hit[i].argmax()])))
    return out
def panel_seat(s,faces,most):
    """The same against a panel of the car model, which is an open sheet or a closed skin: the head goes where its axis leaves the metal, `most` m away if it is
    buried, 12 mm if it floats. A face that the axis leaves through counts +1, one that it enters by -1. More out than in ahead of the head: it is buried."""
    p,a=np.array(s['pos']),np.array(s['axis']);A,u,v=faces[:,0],faces[:,1]-faces[:,0],faces[:,2]-faces[:,0]
    h=np.cross(a,v);det=(u*h).sum(1);ok=np.abs(det)>1e-13;A,u,v,h,det=A[ok],u[ok],v[ok],h[ok],det[ok]
    w=p-A;x=(w*h).sum(1)/det;k=np.cross(w,u);y=k@a/det;t=(v*k).sum(1)/det;hit=(x>=0)&(x<=1)&(y>=0)&(x+y<=1)&(t>-.03)
    cross=sorted(zip(t[hit].tolist(),np.where(det[hit]<0,1,-1).tolist()));inside=sum(w for t,w in cross if t>1e-4);behind=max((t for t,w in cross if t<=1e-4 and w>0),default=-1.);go=0.
    if inside>0:
        for t,w in cross:
            if t>1e-4:
                inside-=w
                if inside<=0:go=t if t<most else 0.;break
    elif -.012<behind<-.0008:go=behind
    if go:s['pos']=[round(float(x),5) for x in p+a*go]
def settle(book,panels,borne=()):
    """Puts every head on its metal: the one rule behind places.json. `panels`: the triangles of the parts that come from the car model, by part.
    `borne`: screws that hold a hinge leaf, a striker or a strap. They sit on that, and the panel round it only covers them."""
    solids={i:Solid(p) for i,p in book.parts.items()}
    def seats(last):
        for s in book.screws.values():
            if not turned_from_side(s['id']):seat(s,[solids[i] for i in {s['part'],s['onto']} if not housed(s['part'],i)],last)
    seats(False);bosses(book,solids);seats(True)
    for s in book.screws.values():
        if s['id'] in borne:continue
        # Out of its own panel like out of any other part. What stands inside the panel that it is screwed to, as a speaker in a door, stays there.
        if s['part'] in panels:panel_seat(s,panels[s['part']],.04)
        elif s['onto'] in panels:panel_seat(s,panels[s['onto']],.012)
def bosses(book,solids):
    new={}
    for s in book.screws.values():
        part,onto=s['part'],s['onto'];own,other=misses(s,solids[part],solids[onto]);L=s['length']/1000
        if own is not None:new.setdefault(part,[]).extend(boss(book,solids,part,s,0,max(.004,min(.4*L,.012))))
        if other is not None and onto!=part:new.setdefault(onto,[]).extend(boss(book,solids,onto,s,.55*L,L))
    for id,shapes in new.items():
        m=book.parts[id]['mesh'];book.parts[id]['mesh']=dict(shape='group',parts=(m['parts'] if m['shape']=='group' and 'at' not in m else [m])+shapes);solids[id]=Solid(book.parts[id])
def place(book):
    """The metal round every screw, for the page. The heads already stand where places.json has them."""
    solids={i:Solid(p) for i,p in book.parts.items()};bosses(book,solids);return solids
