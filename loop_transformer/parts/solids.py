"""The metal of each drawn part, as race/partmesh.js builds it, for checks of where parts and screws sit.

`Solid(part)` gives the distance from any point to the part's metal. Panels taken from car.glb have no solid here.
"""
import math
import numpy as np
def rotation(r):
    """three.js Euler XYZ: Rx Ry Rz."""
    (a,b,c),(d,e,f)=[math.cos(x) for x in r],[math.sin(x) for x in r]
    return np.array([[1,0,0],[0,a,-d],[0,d,a]])@np.array([[b,0,e],[0,1,0],[-e,0,b]])@np.array([[c,-f,0],[f,c,0],[0,0,1]])
AXES={'y':np.eye(3),'x':rotation((0,0,-math.pi/2)),'z':rotation((math.pi/2,0,0))}
def facing(d):
    """A frame whose y points along d."""
    y=np.array(d,float);y=y/max(np.linalg.norm(y),1e-12) if np.linalg.norm(y)>1e-9 else np.array([0,1.,0]);x=np.cross(y,(0,0,1.) if abs(y[2])<.9 else (1.,0,0));x/=np.linalg.norm(x);return np.array([x,y,np.cross(x,y)]).T
def form(kind,at,turn,half,inner=0.,sector=math.pi,hole=0.):
    """The same shape as numbers for engine/hands_work.cpp: 0 box, 1 tube or bar about y, open where it is more than `sector` away from z, 2 bar with round
    ends from `at` along y. A box may have a round `hole` along x."""
    return [float(kind),*map(float,at),*np.asarray(turn,float).T.ravel().tolist(),*map(float,half),float(inner),float(sector),float(hole)]
def rows(f):
    """The rows of `form` of one piece. The common pieces work them out only here, for the hands: the start of the game asks for thousands of pieces and no rows."""
    if callable(f.forms):f.forms=f.forms()
    return f.forms
def forms(mesh):
    """All pieces of a drawn shape as rows of `form`, in the frame of the part."""
    out=[]
    def add(m,at):
        at=at+np.array(m.get('at',(0,0,0)),float)
        if m['shape']=='group':
            for x in m['parts']:add(x,at)
        else:
            axis=AXES[m.get('axis','y')]
            for f in shapes(m):
                for r in rows(f):r=list(r);r[1:4]=(axis@np.array(r[1:4])+at).tolist();r[4:13]=(axis@np.array(r[4:13]).reshape(3,3).T).T.ravel().tolist();out.append(r)
    add(mesh,np.zeros(3));return out
def join(d):
    """Distance to a shape that is the product of its sides: `d` holds the distance beyond each side."""
    return np.sqrt((np.maximum(d,0)**2).sum(0))+np.minimum(d.max(0),0)
def box(size,at=(0,0,0),turn=None):
    h,at=np.array(size)/2,np.array(at,float)
    def f(p):
        q=p-at;q=q if turn is None else q@turn
        return join((abs(q)-h).T)
    f.forms=lambda:[form(0,at,np.eye(3) if turn is None else turn,h)]
    f.matter=[(0,1.,at,*(np.eye(3) if turn is None else np.array(turn).T)[:2],np.array(size,float))];f.box=(h,at,np.eye(3) if turn is None else np.array(turn));return f
def cylinder(r,l,inner=0.,at=(0,0,0),along=(0,1,0)):
    at,d=np.array(at,float),np.array(along,float);d/=np.linalg.norm(d)
    def f(p):
        q=p-at;t=q@d;s=np.sqrt(np.maximum((q*q).sum(1)-t*t,0));return join(np.array([abs(t)-l/2,np.maximum(s-r,inner-s) if inner else s-r]))
    f.cylinder=(at,d,r,l,inner or -9.);f.forms=lambda:[form(1,at,facing(d),(r,l/2,r),inner)]
    f.cylinder=(at,d,r,l,inner or -9.);f.matter=[(1,1.,at,(0.,0.,0.),d,(r,inner,l))];return f
def between(a,b,r,inner=0.):
    a,b=np.array(a,float),np.array(b,float);return cylinder(r,np.linalg.norm(b-a),inner,(a+b)/2,b-a)
def curve(points,n=16):
    """Centripetal Catmull-Rom through the points, as THREE.CatmullRomCurve3."""
    p=[np.array(x,float) for x in points]
    if len(p)==2:return p
    p=[2*p[0]-p[1]]+p+[2*p[-1]-p[-2]];out=[]
    for i in range(1,len(p)-2):
        t=[0.]
        for j in range(3):t.append(t[-1]+max(np.linalg.norm(p[i+j]-p[i+j-1]),1e-6)**.5)
        for u in np.linspace(t[1],t[2],n,endpoint=False):
            L=lambda x,y,s,e:(x*(e-u)+y*(u-s))/(e-s)
            a=[L(p[i-1+j],p[i+j],t[j],t[j+1]) for j in range(3)];b=[L(a[j],a[j+1],t[j],t[j+2]) for j in range(2)];out.append(L(b[0],b[1],t[1],t[2]))
    return out+[p[-2]]
def pipe(points,r):
    q=np.array(points,float);a,d=q[:-1],q[1:]-q[:-1];n=(d*d).sum(1)
    def f(p):
        v=p[:,None]-a;t=np.clip((v*d).sum(2)/n,0,1);w=v-t[...,None]*d;return np.sqrt((w*w).sum(2).min(1))-r
    # Every third knee is enough to touch and grip it.
    k=[*range(0,len(q)-1,3 if len(q)>4 else 1),len(q)-1];f.forms=lambda:[form(2,q[i],facing(q[j]-q[i]),(r,np.linalg.norm(q[j]-q[i]),r)) for i,j in zip(k,k[1:])]
    f.matter=[m for p,v,l in zip(a,d,np.sqrt(n)) if l>1e-5 for m in cylinder(r,l,0,p+v/2,v).matter];return f
def bent(slabs,R,a,at,flat,up,n=8):
    """Slabs (width, depth, height over R, place across) bent round the radius R through the angle a to each side, as n blocks each.
    `flat` is the axis they are bent about and `up` the one that points along the other way from the middle."""
    out=[]
    for i in range(n):
        t=a*((2*i+1)/n-1);x=np.zeros(3);x[flat]=1.;r=np.zeros(3);r[1 if flat==0 else 2]=math.cos(t) if flat==0 else -math.cos(t);r[up]=math.sin(t)
        for w,d,k,off in slabs:out+=box((w,d,2*a/n*(R+k)),np.array(at,float)+x*off+r*(R+k),np.array([x,r,np.cross(x,r)]).T).matter
    return out
def line(m):
    return m.get('path') or ([m['from'],m['to']] if 'from' in m else [(0,-m.get('length',.3)/2,0),(0,m.get('length',.3)/2,0)])
def shapes(m):
    s=m['shape'];g=m.get;w,h,d=g('size',(.1,.1,.1));r=g('radius',.05);l=g('length',.2);q=g('inner',0)
    if s=='plate' or s in('box','pad','tank','battery') and 'size' in m:return [box((w,h,d))]
    if s=='tank':return [cylinder(r,l)]
    if s=='bracket':
        t=min(w,h,d)*.16;out=[box((w,t,d),(0,-h/2+t/2,0)),box((t,h,d),(-w/2+t/2,0,0))];return out+[box((t,h,d),(w/2-t/2,0,0))] if g('bend')=='u' else out
    if s=='housing':
        n=g('ribs',4);out=[box((w*.92,h*.92,d*.94))]
        for i in range(n):z=((i+.5)/n-.5)*d*.84;out+=[box((w,h*.8,d*.018),(0,0,z)),box((w*.78,h,d*.018),(0,0,z))]
        return out+[box((w,h,d*.035),(0,0,e*d*.48)) for e in(-1,1) if g('flange',True)]
    if s=='block':
        a=g('bank',90)*math.pi/360;n=h*.52;out=[box((w*.5,h*.52,d),(0,-h*.2,0)),box((w*.62,h*.06,d*1.02),(0,-h*.44,0)),cylinder(h*.15,d*1.03,0,(0,-h*.26,0),(0,0,1))]
        return out+[box((w*.36,n*.9,d*.96),(e*math.sin(a)*n*.52,math.cos(a)*n*.52,0),rotation((0,0,-e*a))) for e in(-1,1)]
    if s=='head':return [box((w,h*.55,d),(0,-h*.2,0)),box((w*.56,h*.3,d*.95),(0,h*.2,0))]+[cylinder(h*.24,d*.97,0,(e*w*.24,h*.12,0),(0,0,1)) for e in(-1,1)]
    if s=='rod':
        p=[np.array(x,float) for x in line(m)];out=[between(*p,r) if len(p)==2 else pipe(curve(p),r)]
        if g('ends')=='eye':
            for a,b in((p[0],p[1]),(p[-1],p[-2])):v=(a-b)/np.linalg.norm(a-b);out.append(cylinder(r*2.1,r*1.9,r*.55,a,(0,0,1) if abs(v[1])>.8 else (0,1,0)))
        if g('ends')=='ball':out+=[pipe([a,a+1e-6],r*1.5) for a in(p[0],p[-1])]
        return out
    if s=='tube':p=line(m);return [pipe(curve(p),r)] if len(p)>2 else [between(*p,r,g('inner',r*.82))]
    if s=='hose':
        p=line(m)
        if len(p)==2:p=[p[0],[(p[0][i]+p[1][i])/2-(g('sag',.03) if i==1 else 0) for i in range(3)],p[1]]
        return [pipe(curve(p),r)]
    if s=='pipe':
        p=[np.array(x,float) for x in line(m)];out=[pipe(curve(p),r)]
        return out+[cylinder(r*1.45,r*.28,0,a-(a-b)/np.linalg.norm(a-b)*r*.14,a-b) for a,b in((p[0],p[1]),(p[-1],p[-2]))] if g('flange',True) else out
    if s=='upright':
        b=g('bore',.045);hole=cylinder(b,1.,0,(0,0,0),(1,0,0));web=[box((w*.42,h,d*.32)),box((w*.42,h*.78,d*.55)),box((w*.42,h*.4,d*.96))]
        def f(p):return np.maximum(np.min([f(p) for f in web],0),-hole(p))
        f.forms=[[*r[:-1],b] for x in web for r in rows(x)]
        # The web without what its three slabs share, less the bore.
        f.matter=[m for x in (web[0],*(box((w*.42,h*k,d*(b-a)/2),(0,0,e*d*(a+b)/4)) for k,a,b in((.78,.32,.55),(.4,.55,.96)) for e in(-1,1))) for m in x.matter]+[(k,-1.,*r) for k,_,*r in cylinder(b,w*.42,0,(0,0,0),(1,0,0)).matter]
        return [f,cylinder(b*1.42,w*.95,b,(0,0,0),(1,0,0))]+[cylinder(w*.22,h*.09,w*.09,(0,e*h*.465,0)) for e in(-1,1)]
    if s=='shaft':
        out=[cylinder(r,l)]
        if g('joints')=='cv':out+=[cylinder(r*2.9,r*3.4,0,(0,e*(l/2-r*1.7),0)) for e in(-1,1)]
        if g('joints','spline')=='spline':out+=[cylinder(r,r*2.4,0,(0,e*(l/2+r*.9),0)) for e in(-1,1)]
        return out
    if s=='spring':return [cylinder(r+g('wire',.006),l,r-g('wire',.006))]
    if s=='damper':
        out=[cylinder(r*1.05,l*.5,0,(0,-.2*l,0)),cylinder(g('rod',.008),l*.44,0,(0,l*.26,0))]+[cylinder(r*.72,r*.85,r*.24,(0,e*(l/2-r*.4),0),(1,0,0)) for e in(-1,1)]
        return out+[cylinder(r*.8,l*.34,0,(r*2.2,-.22*l,0))] if g('reservoir') else out
    if s=='disc':return [cylinder(g('radius',.19),g('width',.034),g('inner',.11))]
    if s=='ring':return [cylinder(r,g('width',.01),g('inner',r*.8))]
    if s=='gear':return [cylinder(r,g('width',.02),g('inner',.015))]
    if s=='bearing':return [cylinder(r,g('width',.02),q)]
    if s=='belt':
        if 'path' not in m:return [cylinder(r+g('thickness',.005)/2,g('width',.02),r-g('thickness',.005)/2,(0,0,0),(0,0,1))]
        return [pipe(curve(m['path']+m['path'][:1]),g('thickness',.005)*2)]
    if s=='caliper':
        R=g('radius',.19);a=min(1.2,d/2/R)
        def f(p):
            y=p[:,1]+R;k=np.hypot(y,p[:,2])-R;on=(abs(np.arctan2(p[:,2],y))-a)*R;x=abs(p[:,0]);return np.minimum(join(np.array([on,abs(x-w*.34)-w*.15,abs(k+h*.005)-h*.445])),join(np.array([on,x-w*.49,abs(k-h*.425)-h*.125])))
        turn=np.array([[0,0,-1.],[1.,0,0],[0,1.,0]]).T        # y along the axle, z out to the caliper
        f.forms=[form(1,(x,-R,0),turn,(R+out,half,R),R+inn,a) for x,half,inn,out in ((w*.34,w*.15,-h*.45,h*.44),(-w*.34,w*.15,-h*.45,h*.44),(0,w*.49,h*.30,h*.55))]
        f.matter=bent([(w*.30,h*.89,-h*.005,e*w*.34) for e in(-1,1)]+[(w*.38,h*.25,h*.425,0.)],R,a,(0,-R,0),0,2);return [f]
    if s=='turbo':return [cylinder(r*1.15,r*.85,0,(0,e*r*.95,0)) for e in(-1,1)]+[cylinder(r*.42,r*1.4),cylinder(r*.62,r*.7,0,(0,r*1.5,0))]+[f for e in(-1,1) for f in (cylinder(r*.46,r*.8,0,(r*1.14,e*r*.95,-r*.36),(0,0,1)),cylinder(r*.6,r*.09,0,(r*1.14,e*r*.95,-r*.76),(0,0,1)))]
    if s=='radiator':return [box((w,h,d))]
    if s=='wing':return [box((g('span'),g('thickness'),g('chord')),turn=rotation((g('pitch',0),0,0)))]
    if s=='tyre':return [cylinder(g('radius'),g('width')*.98,g('inner'))]
    if s=='rim':return [cylinder(r*1.045,g('width'),r*.865),cylinder(r*.93,g('width')*.10,r*.16,(0,g('width')*.25,0)),cylinder(r*.29,g('width')*.16,.030,(0,g('width')*.23,0))]
    if s=='arch':
        a=math.radians(g('angle',200))/2
        def f(p):k=np.hypot(p[:,0],p[:,2]);t=g('thickness',.004)/2;return join(np.array([abs(p[:,1])-g('width')/2,abs(k-r+t)-t,(abs(np.arctan2(p[:,0],-p[:,2]))-a)*r]))
        f.forms=[form(1,(0,0,0),np.diag([-1.,1.,-1.]),(r,g('width')/2,r),r-g('thickness',.004),a)]
        f.matter=bent([(g('width'),g('thickness',.004),-g('thickness',.004)/2,0.)],r,a,(0,0,0),1,0);return [f]
    if s in('sheet','post'):
        q=np.array(m['outline'],float);a,e=q,np.roll(q,-1,0)-q;n=(e*e).sum(1);u,v,k=dict(xz=(0,2,1),zy=(2,1,0))[m.get('plane','zy')];t=m['thickness']/2
        def f(p):
            c=p[:,[u,v]];w=c[:,None]-a;h=np.clip((w*e).sum(2)/n,0,1);edge=np.sqrt(((w-h[...,None]*e)**2).sum(2).min(1));up=(w[:,:,1]>=0)!=(w[:,:,1]-e[:,1]>=0);cross=w[:,:,0]-w[:,:,1]*e[:,0]/np.where(e[:,1]==0,1e-12,e[:,1])<0
            return join(np.array([np.where((up&cross).sum(1)%2,-edge,edge),abs(p[:,k])-t]))
        # A fan of triangles from one corner; where the outline turns inward they count negative.
        flat=np.zeros((len(q),3));flat[:,[u,v]]=q;fan=[(flat[0],flat[i],flat[i+1]) for i in range(1,len(q)-1)];up=[np.cross(b-a,c-a)[k] for a,b,c in fan];way=1 if sum(up)>0 else -1
        f.matter=[(2,1. if x*way>0 else -1.,*c,(2*t,0.,0.)) for c,x in zip(fan,up) if x]
        # In strips, each as wide as the outline is there.
        lo,hi=q[:,1].min(),q[:,1].max();n=16;f.forms=[]
        for y in lo+(hi-lo)*(np.arange(n)+.5)/n:
            at=sorted(a[i,0]+(y-a[i,1])*e[i,0]/e[i,1] for i in range(len(q)) if (a[i,1]>y)!=(a[i,1]+e[i,1]>y))
            for x0,x1 in zip(at[::2],at[1::2]):
                o,h=np.zeros(3),np.zeros(3);o[u],o[v]=(x0+x1)/2,y;h[u],h[v],h[k]=(x1-x0)/2,(hi-lo)/n/2,t;f.forms.append(form(0,o,np.eye(3),h))
        return [f]
    if s=='ramp':
        q=np.array(m['profile'],float);a,e=q[:-1],q[1:]-q[:-1];n=(e*e).sum(1)
        def f(p):w=p[:,None,1:]-a;h=np.clip((w*e).sum(2)/n,0,1);return join(np.array([np.sqrt(((w-h[...,None]*e)**2).sum(2).min(1))-m['thickness']/2,abs(p[:,0])-m['width']/2]))
        f.matter,f.forms=[],[]
        for (y,z),(dy,dz) in zip(a,e):l=math.hypot(dy,dz);b=box((m['width'],m['thickness'],l),(0,y+dy/2,z+dz/2),np.array([[1,0,0],[0,dz/l,dy/l],[0,-dy/l,dz/l]]));f.matter+=b.matter;f.forms+=rows(b)
        return [f]
    raise ValueError('No solid for '+s)
def matter(part):
    """Where the metal of a drawn part is, in the axes of the car: rows of engine_matter. Shapes marked `extra` do not count."""
    turn=rotation(part['rot']);out=[]
    def add(m,at):
        at=at+np.array(m.get('at',(0,0,0)),float)
        if m['shape']=='group':
            for x in m['parts']:
                if not x.get('extra'):add(x,at)
            return
        R=turn@AXES[m.get('axis','y')];move=lambda p:turn@at+R@p+part['pos']
        for f in shapes(m):
            for kind,density,a,b,c,size in f.matter:out.append((kind,density,*move(a),*(move(b) if kind==2 else R@b),*(move(c) if kind==2 else R@c),*size))
    add(part['mesh'],np.zeros(3));return out
class Solid:
    def __init__(self,part):
        self.known='glb' not in part['mesh'];self.at,self.turn=np.array(part['pos'],float),rotation(part['rot']);self.pieces=[]
        if self.known:self.add(part['mesh'],np.zeros(3))
        self.all=list(self.pieces)
        # Most pieces are cylinders: measure those together.
        c=[(axis@f.cylinder[0]+at,axis@f.cylinder[1],*f.cylinder[2:]) for f,axis,at in self.pieces if hasattr(f,'cylinder')]
        self.round=[np.array(x) for x in zip(*c)] if c else None;self.pieces=[x for x in self.pieces if not hasattr(x[0],'cylinder')]
    def add(self,m,at):
        at=at+np.array(m.get('at',(0,0,0)),float)
        if m['shape']=='group':
            for x in m['parts']:self.add(x,at)
        else:self.pieces+=[(f,AXES[m.get('axis','y')],at) for f in shapes(m)]
    def distance(self,points):
        """From each point to the metal, m; negative inside."""
        p=(np.atleast_2d(points)-self.at)@self.turn;out=np.full(len(p),9.)
        if self.round:
            c,d,r,l,inner=self.round;v=p[:,None]-c;t=(v*d).sum(2);s=np.sqrt(np.maximum((v*v).sum(2)-t*t,0));e=abs(t)-l/2;s=np.maximum(s-r,inner-s)
            out=(np.hypot(np.maximum(e,0),np.maximum(s,0))+np.minimum(np.maximum(e,s),0)).min(1)
        for f,axis,at in self.pieces:out=np.minimum(out,f((p-at)@axis))
        return out
    def inside(self,points):return self.distance(points)<=0
