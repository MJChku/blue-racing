"""Builder for the parts catalogue: the records in engine/DESIGN.md."""
import math
from . import threads
CORNERS=('fl','fr','rl','rr')
PLACE=dict(fl='front left',fr='front right',rl='rear left',rr='rear right')
def unit(a):
    n=math.sqrt(sum(x*x for x in a));return [x/n for x in a]

def turned(y,x):
    """Euler angles (three.js XYZ) that turn a shape's own Y to `y` and its X as near as possible to `x`."""
    y=unit(y);d=sum(a*b for a,b in zip(x,y));x=unit([a-d*b for a,b in zip(x,y)]);z=[x[1]*y[2]-x[2]*y[1],x[2]*y[0]-x[0]*y[2],x[0]*y[1]-x[1]*y[0]]
    b=math.asin(max(-1.,min(1.,z[0])))
    return [round(v,6) for v in ((math.atan2(-z[1],z[2]),b,math.atan2(-y[0],x[0])) if abs(z[0])<.99999 else (math.atan2(y[2],y[1]),b,0.))]

class Book:
    def __init__(self):
        self.parts,self.screws,self.adjusters,self.groups={},{},{},[]
        self.tools=[];self.gauges={}
        self.box={}            # part -> size and centre
        self.stated=set()      # parts whose drawing does not show where their mass is: it fills the stated box
        self.count={}
    def group(self,id,name):self.groups.append(dict(id=id,name=name))
    def part(self,id,name,group,mass,pos,mesh,needs=(),parent='',rot=(0,0,0),explode=None,variants=None,default=None,body='chassis',size=None,com=None,data=None):
        """`variants`: list of (id, name, mass, note, data). `size` and `com` replace the drawn shape for inertia and balance."""
        if id in self.parts:raise ValueError('Duplicate part '+id)
        variants=variants or [('standard','Standard',mass,'',{})]
        variants=[dict(id=v[0],name=v[1],mass=round(v[2],4),note=v[3],data={**(data or {}),**v[4]}) for v in variants]
        default=default or variants[0]['id']
        mass=next(v['mass'] for v in variants if v['id']==default)
        self.parts[id]=dict(id=id,name=name,group=group,mass=mass,parent=parent,pos=[round(x,5) for x in pos],rot=list(rot),mesh=mesh,
            explode=list(explode or (0,.3,0)),needs=list(needs),fasteners=[],variants=variants,default=default,body=body)
        if (size or com) and 'glb' not in mesh:self.stated.add(id)
        self.box[id]=(size or extent(mesh),list(com or centre(mesh,pos)))
        return id
    def screw(self,part,onto,pos,axis,thread,length,name='Bolt',grade='10.9',head='hex',lock='none',load=.6,joint=None,system=None,id=None,turns=None,size=None):
        """`load` is the share of yield reached at the specified torque. `joint` is an engine joint; `system` names a local effect."""
        p=self.parts[part];self.count[part]=n=self.count.get(part,0)+1
        id=id or f'{part}.s{n}'
        if id in self.screws:raise ValueError('Duplicate fastener '+id)
        pitch,d,low,high,per,room=threads.constants(thread,grade,length);_,hexagon,socket=threads.THREADS[thread]
        k=threads.torque_constants(d,pitch)[0]
        size=size or (socket if head=='socket' else {4:20,5:25,6:30,8:40}.get(int(d),45) if head=='torx' else 2 if head=='cross' else hexagon)
        torque=k*load*low;torque=round(torque,1) if torque<20 else round(torque)
        self.screws[id]=dict(id=id,name=name,part=part,onto=onto,pos=[round(x,5) for x in pos],axis=[round(x,5) for x in unit(axis)],thread=thread,pitch=pitch,
            diameter=d,grade=grade,head=head,size=size,length=length,turns=turns or max(3,round(min(length,1.4*d)/pitch)),torque=torque,clampPerTurn=round(per),nut=round(k/d*1e3,5),
            **{'yield':round(low)},ultimate=round(high),breakTurns=round(room,4),lock=lock,joint=joint,system=system)
        p['fasteners'].append(id)
        if onto!=part and onto not in p['needs']:p['needs'].append(onto)
        return id
    def ring(self,part,onto,centre,axis,radius,count,thread,length,start=0.,**k):
        """Bolts on a circle about an axis."""
        a=unit(axis);u=unit([a[1],-a[0],0]) if abs(a[2])<.9 else [1,0,0]
        w=[a[1]*u[2]-a[2]*u[1],a[2]*u[0]-a[0]*u[2],a[0]*u[1]-a[1]*u[0]]
        out=[]
        for i in range(count):
            t=start+math.tau*i/count;c,s=math.cos(t)*radius,math.sin(t)*radius
            out.append(self.screw(part,onto,[centre[j]+u[j]*c+w[j]*s for j in range(3)],axis,thread,length,**k))
        return out
    def spots(self,part,onto,places,axis,thread,length,**k):
        return [self.screw(part,onto,p[:3],axis or list(p[3:]) or [math.copysign(1,p[0]),0,0],thread,length,**k) for p in places]          # no axis: its own direction, or out to its own side
    def adjust(self,id,name,part,pos,axis,kind,unit_,low,high,step,default,lock=None):
        if id in self.adjusters:raise ValueError('Duplicate adjuster '+id)
        self.adjusters[id]=dict(id=id,name=name,part=part,pos=[round(x,5) for x in pos],axis=[round(x,5) for x in unit(axis)],kind=kind,unit=unit_,
                                min=low,max=high,step=step,default=default,lock=lock)
        return id
    def gauge(self,id,name,part,tool,unit_,low,high,step,on=(),off=(),change=None,gain=None,effect=None):
        """Something a gauge reads on `part`: it reads in `step`, belongs between `low` and `high`, and is put right by the adjuster `change` or a new part.
        `on` must be fitted and `off` must be off for the gauge to reach it. `gain` is how far the reading moves per unit of `change`,
        `effect` says in a sentence what being outside the range does."""
        self.gauges[id]=dict(id=id,name=name,part=part,tool=tool,unit=unit_,low=low,high=high,step=step,on=list(on),off=list(off),change=change,**({'gain':gain} if gain else {}),**({'effect':effect} if effect else {}));return id
    def tool(self,id,name,heads,sizes,most,reads):self.tools.append(dict(id=id,name=name,heads=heads,sizes=sizes,maxTorque=most,reads=reads))
    def json(self):
        return dict(parts=[self.parts[i] for i in self.order],variants=[dict(v,part=p['id']) for p in self.parts.values() for v in p['variants']],
                    fasteners=list(self.screws.values()),adjusters=list(self.adjusters.values()),tools=self.tools,gauges=list(self.gauges.values()),groups=self.groups)

def extra(*shapes):
    """Shapes that are drawn but do not count for the part's size and balance: tabs, flanges, stays."""
    return [dict(m,extra=True) for m in shapes]
def points(m):
    if m.get('shape')=='group':return [q for x in m['parts'] if not x.get('extra') for q in points(x)]
    at=m.get('at',[0,0,0]);out=[m[k] for k in ('from','to') if k in m]+m.get('path',[])+m.get('points',[])
    r=m.get('radius',0) if out else 0
    if not out:
        half=[x/2 for x in solid(m)];out=[[-x for x in half],half]
    return [[at[i]+q[i]+e for i in range(3)] for q in out for e in (-r,r)]
def solid(m):
    if 'size' in m:return m['size']
    if m.get('shape')=='wing':return [m['span'],m['thickness'],m['chord']]
    r=m.get('radius',.02);out=[2*r]*3;out['xyz'.index(m.get('axis','y'))]=m.get('length',m.get('width',2*r))
    return out
def extent(m):
    if 'glb' in m:return [.5,.2,.5]
    p=points(m);return [max(q[i] for q in p)-min(q[i] for q in p) for i in range(3)]
def centre(m,pos):
    if 'glb' in m:return pos
    p=points(m);return [pos[i]+(max(q[i] for q in p)+min(q[i] for q in p))/2 for i in range(3)]
