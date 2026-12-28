"""The car: a low cabin between four pods, air going through it, and the light sitting in the channels where it goes.

Car space: x left, y up, z forward, metres, origin on the ground midway between the axles. Everything is made for x>0 and mirrored.
python3 tools/body/through.py out.glb [cell in mm]
"""
import sys,time
import numpy as np
from surface import Curve as C,ease,soft,both,either,without,skin,split,join,carve,Mesh
from pieces import plate,bar,lathe,tube,turn,along,foil
import glb
O=np.ones_like
AXLE=1.40;WHEEL=dict(f=(.85,.265),r=(.83,.305));RW=.343;GAP=.030;ARCH=RW+GAP+.002
NOSE,TAIL,ROOF=2.255,-2.345,1.135
# ---------- lines of the body, along z ----------
WIDE=C([(-2.45,.800),(-2.2,.872),(-2.0,.938),(-1.78,.993),(-1.4,1.000),(-1.0,.985),(-.5,.935),(.1,.900),(.6,.908),(.95,.960),(1.18,.998),(1.4,1.003),(1.62,.998),(1.82,.958),(2.3,.86)],.09)
CREASE=C([(-2.4,.735),(-1.4,.705),(-.8,.672),(-.2,.612),(.4,.560),(.9,.545),(1.4,.600),(1.9,.56),(2.3,.46)],.12)     # its height
LEAN=C([(-2.4,.26),(-1.4,.14),(-.6,.30),(.2,.42),(.9,.26),(1.15,.09),(1.4,.05),(1.65,.07),(2.3,.20)],.10)                                 # of the side above it
UNDER=C([(-2.4,.42),(-2.0,.22),(-1.4,.05),(-.8,.20),(.2,.30),(.8,.24),(1.4,.06),(2.3,.14)],.12)                                # and below it
CREST=C([(-2.45,.822),(-2.1,.846),(-1.7,.868),(-1.35,.872),(-.9,.832),(-.4,.764),(.15,.722),(.62,.724),(1.02,.778),(1.37,.822),(1.62,.804),(1.82,.722),(1.98,.606),(2.1,.480),(2.35,.22)],.095)
BREAK=C([(-2.4,0),(.9,0),(1.3,1),(1.8,1),(2.1,.3),(2.3,0)],.10)                                             # the quiet middle plane of the bonnet, wider towards the glass
MELT=C([(-2.4,.17),(.4,.17),(1.1,.34),(1.8,.36),(2.3,.30)],.12)                                             # how wide wing and bonnet run into each other
CREST_X=C([(-2.45,.80),(-1.4,.835),(-.4,.80),(.5,.79),(1.4,.812),(1.9,.800),(2.3,.74)],.12)
INWARD=C([(-2.4,.16),(-1.8,.36),(-1.2,.55),(-.4,.55),(.6,.50),(1.15,.05),(1.65,.05),(2.0,.45),(2.3,.6)],.12)                    # slope of a pod towards the middle
OUTWARD=C([(-2.4,.16),(-1.4,.34),(-.4,.42),(.6,.40),(1.4,.16),(2.3,.5)],.12)
CROWNED=C([(-2.4,0),(-.4,0),(.6,2),(1.15,16),(1.65,14),(2.0,6),(2.3,0)],.12)                                            # flat over the tyre, then a wide valley to the bonnet
ROUND=C([(-2.4,.030),(-1.4,.040),(-.4,.045),(.6,.045),(1.4,.055),(2.3,.05)],.12)                                    # radius of the crest
DECK=C([(-2.45,.812),(-2.2,.792),(-1.9,.762),(-1.5,.728),(-1.0,.712),(-.4,.68),(.6,.665),(1.2,.672),(1.45,.656),(1.75,.585),(2.0,.482),(2.2,.378),(2.4,.26)],.08)
SHOULDER=C([(-2.4,.03),(-1.4,.052),(-.4,.045),(.6,.045),(1.4,.050),(2.3,.05)],.12)
FLOOR=C([(-2.4,.44),(-2.15,.375),(-1.95,.290),(-1.75,.232),(-1.0,.232),(-.6,.218),(-.1,.200),(.5,.180),(1.05,.150),(1.8,.108),(2.3,.100)],.06)   # lower edge of the painted skin
# ---------- cabin ----------
CAB=C([(1.62,.20),(1.40,.445),(1.10,.600),(.7,.692),(.2,.728),(-.3,.698),(-.8,.582),(-1.3,.415),(-1.8,.255),(-2.4,.10)],.15)
ROOFLINE=C([(1.65,.555),(1.40,.690),(1.10,.835),(.80,.960),(.50,1.058),(.20,1.118),(-.08,ROOF),(-.42,1.122),(-.85,1.056),(-1.35,.950),(-1.85,.838),(-2.4,.72)],.12)
CAB_LEAN=C([(1.5,.80),(.5,.72),(-.4,.70),(-1.2,.80),(-2.4,.95)],.2)
TENSE=C([(-2.4,.05),(-1.4,.045),(-.6,.022),(.2,.030),(.9,.050),(1.4,.06),(2.3,.06)],.15)                                 # how softly the side turns over that line
def bend(d,e):return np.sqrt(d*d+e*e)-e                       # |d|, rounded
def side(y,z,scoop=True):
    """Half width. The crease splits above the intake: the door goes in under it, and the haunch behind stands out."""
    c=CREASE(z);d=y-c;e=TENSE(z);lo,up=soft(-d,e),soft(d,e);x=WIDE(z)-LEAN(z)*(up+.55*up*up)-UNDER(z)*(lo+.5*lo*lo)
    for w in (AXLE,-AXLE):q=np.hypot(z-w,y-RW);x=x+.009*np.exp(-((q-ARCH-.01)/.070)**2)*ease(.10,.34,y)
    return x-.082*ease(.75,-.75,z)*ease(-.005,.16,c-y)*ease(-1.6,-1.2,z) if scoop else x
def top(x,z):
    x=np.abs(x);u=x-CREST_X(z);r=ROUND(z);pod=CREST(z)-np.where(u<0,INWARD(z),OUTWARD(z))*bend(u,r)-.55*u*u-CROWNED(z)*u**4
    return either(DECK(z)-.030*x*x-.05*BREAK(z)*soft(x-.13-.30*ease(2.05,1.35,z),.02),pod,MELT(z))+.026*ease(-2.13,-2.33,z)
def nose(y):return _NOSE(y)
_NOSE=C([(.05,2.150),(.12,2.200),(.21,2.243),(.295,NOSE),(.40,2.226),(.54,2.12),(.8,1.90)],.050)
_TAIL=C([(.05,-2.02),(.30,-2.16),(.45,-2.225),(.62,-2.262),(.77,-2.292),(.84,TAIL-.004),(1.1,TAIL-.03)],.012)
def plan_front(x):return .235*(np.abs(x)/.95)**2.6+.090*(np.sqrt(x*x+.0144)-.12)                # a soft point in the middle
def plan_rear(x):return .190*(np.abs(x)/.90)**2.5
def ends(f,x,y,z):
    pod=ease(.30,.80,x);front=_NOSE(y)*(1-pod)+(2.222-.92*(y-.33)**2)*pod      # one even curve over the wheel, a sharp nose between them
    return both(f,(front-plan_front(x)-z)*.85,.060+.030*pod)
def leg(y):return .640+.30*(.66-y)                             # where the hollow middle of the tail ends beside the haunch, wider towards the road
def dish(x,y):
    """How far the middle of the tail lies ahead of the haunches: nothing at the light, 90 mm at the opening."""
    return .090*ease(.672,.590,y)*ease(leg(y)+.045,leg(y)-.100,x)
def aft(x,y,z):x=np.abs(x);return _TAIL(y)+plan_rear(x)+dish(x,y)-z
def lower(x,y,z,scoop=True):
    x=np.abs(x);return both(ends(both(side(y,z,scoop)-x,(top(x,z)-y)*.93,SHOULDER(z)),x,y,z),-.95*aft(x,y,z),.028+(.030+.045*ease(.82,.62,y))*ease(.60,.84,x))      # crisp over the light, round where the haunch turns the corner
def lip(y,z):return -.600-.74*(CREASE(z)-y)                    # leading edge of the haunch
CROWN=C([(1.7,.50),(1.3,.36),(.8,.17),(.2,.080),(-.8,.075),(-2.4,.10)],.15)
def cabin(x,y,z):
    x=np.abs(x);t=ROOFLINE(z);d=y-.74;h=np.maximum(t-.62,.03);w=CAB(z)-CAB_LEAN(z)*d-.10*d*d
    return both((w-x)*.82,(t-CROWN(z)*x*x-y)*.95,np.minimum(.115*(1-np.exp(-h/.115)),.9*h))
def body(x,y,z):
    x=np.abs(x);f=lower(x,y,z);f=np.maximum(f,both(lower(x,y,z,False),lip(y,z)-z,.010))
    f=either(f,ends(both(cabin(x,y,z),np.minimum(y-.60,1.66-z),.01),x,y,z),.022)
    return both(both(f,-.95*aft(x,y,z),.012),y-FLOOR(z),.012)
# ---------- hollows ----------
def opening(w):
    """The painted edge round a wheel: 32 mm off the tyre. More over a front wheel and low behind it, where it swings out at full lock and where the opening bonnet passes it, and low before it, where it hangs at full droop."""
    return lambda x,y,z:ARCH+(.052*ease(.10,.40,w-z)*ease(.50,.16,y)+.018*ease(.22,.38,y-RW)+.024*ease(.05,.25,z-w)*ease(.27,.15,y) if w>0 else 0)-np.hypot(z-w,y-RW)
def room(w):
    """What the tyre sweeps through between the ends of rack and damper, see envelope.py. The skin stays 5 mm thick over it."""
    inner,ahead,behind=(.485,.392,.396) if w>0 else (.575,.362,.362)
    def f(x,y,z):
        u=(z-w)/np.where(z>w,ahead,behind);v=soft(y-.42,.03)/.392;return both(both((1-(np.abs(u)**2.6+np.abs(v)**2.6)**(1/2.6))*.38,(x-inner)*.9,.05),both(.985*side(y,z,False)-x,top(x,z)-.006-y,.02),.02)
    return f
def well(w):return lambda x,y,z:np.where(x>.93,opening(w)(x,y,z),np.minimum(np.minimum(ARCH-np.hypot(z-w,y-RW),x-.60),np.where(x<.86,top(x,z)-.022-y,1.)))
def _FIN(y):return .715+.34*(y-.54)+.35*(y-.54)**2
def channel(x,y,z):
    """The head lamp: a slim upright slot in the front of the wing, 80 mm deep, closed by clear glass."""
    x=np.abs(x);v=(y-.540)/.165;return both(both((.060-.012*v)*(1-.42*np.abs(v)**2.4)-np.abs(x-_FIN(y))*.95,.165-np.abs(y-.540),.050),np.minimum(z-1.5,.085-lower(x,y,z)),.004)
def corner_duct(x,y,z):
    """Air for the front brakes: a small opening low in each corner."""
    x=np.abs(x);v=y-.196;return both(both(.048-.18*soft(.70-x,.02)-np.abs(v),np.minimum(x-.605-.35*v,.845-.25*v-x)*.9,.030),z-1.83,.02)
def outlet(x,y,z):
    """On the bonnet: a narrow slot on each side of the middle plane lets the air of the radiators out."""
    x=np.abs(x);e=1.640-.95*(x-.10)**2;return both(both(both(.160-np.abs(x-.305),np.minimum(e-z,z-e+.050),.022),y-(top(x,z)-.060),.004),1.03-y,.004)
def mouth(x,y,z):
    x=np.abs(x);return both(both(.034-np.abs(y-.172),(.470-.8*np.abs(y-.172)-x)*.8,.028),z-1.93,.03)
def duct(x,y,z):
    """Behind the leading edge of the haunch the air goes on into the car."""
    x=np.abs(x);c=CREASE(z);d=lip(y,z)-z;inner=side(y,z)-.050*ease(-.105,.03,d)+.0015
    return both(both(np.minimum(x-inner,side(y,z,False)-.018-x),np.minimum(c-.050-y,y-FLOOR(z)-.030),.012),np.minimum(z+1.0,.105+d),.002)
def recess(x,y,z):
    """The slot of the rear light: 48 mm high in the middle, 80 mm at the corners, and 85 mm deep."""
    x=np.abs(x);return both(both(both(.024+.016*ease(.30,.78,x)-np.abs(y-LIGHT(x)),np.minimum(-2.030-z,.085-lower(x,y,z)),.004),.900-x,.004),y-.5,.004)
def LIGHT(x):return .716-.03*x*x                                # height of its middle
def gill(x,y,z):
    """An upright slot in each corner of the tail lets the air out from behind the wheel. It leans like the edge of the hollow beside it."""
    x=np.abs(x);v=(y-.530)/.070;return both(both((.0165*np.sqrt(np.maximum(1-.55*v*v,.01))-np.abs(x-leg(y)-.120)),.070-np.abs(y-.530),.012),np.minimum(-1.98-z,.055-lower(x,y,z)),.004)
PIPE=(.125,.497)
def blade(x,y,z):
    """Across the open rear: a wing-like bar that swells round the two pipes, and under it the cover of the crash structure."""
    x=np.abs(x);c=.497+.030*ease(.22,.62,x);h=.017+.070*ease(.42,.10,x);rear=-2.200+.120*x*x+.10*soft(np.abs(y-c)-.4*h,.006)
    bar=both(h-np.abs(y-c),np.minimum(z-rear,-1.985-z),.012);keel=both(both(np.minimum(.46-y,y-.236),.385-.10*(y-.236)-x,.030),np.minimum(z+2.158+.22*soft(y-.36,.02)-.55*soft(x-.245,.012)+.012*ease(.035,.050,x)*ease(.250,.235,x),-1.97-z),.010)
    f=either(bar,keel,.022);rim=.0665+.45*soft(rear+.016-z,.004);return both(both(f,np.hypot(x-PIPE[0],y-PIPE[1])-rim,.003),leg(y)-.030-x,.004)
def rear_void(x,y,z):
    x=np.abs(x);return both(both(np.minimum(.582-.035*x*x-y,y-.02),leg(y)-.040-x,.055),-1.93-z,.03)
def foot(x,y,z):
    """Carbon below the paint behind each rear wheel: the haunch goes on down to the end of the diffuser."""
    x=np.abs(x);return both(both(lower(x,y,z)-.0065,np.minimum(FLOOR(z)+.018-y,y-.190-.30*soft(x-.74,.02)-.20*soft(-1.86-z,.02)),.010),np.minimum(x-.5*(leg(y)+.705)+.008,-1.785-z),.010)
# ---------- dark structure below ----------
SILL=C([(-1.1,.945),(-.7,.962),(-.2,.935),(.4,.895),(.8,.868),(1.1,.850)],.12)
_z=np.linspace(-1.2,1.2,61);_DOOR=C(list(zip(_z,side(FLOOR(_z)+.012,_z)-.0)),.03)
def under(x,y,z):
    x=np.abs(x);s=SILL(z);q=soft(s-x,.006);wall=_DOOR(z)-.004;reach=np.maximum(s-wall,.03);k=np.minimum(q/reach,1.);blade=both(both(.090+.05*k+(FLOOR(z)-.134)*k**2.4-.4*np.clip(q/reach-1,0,.03)-y,y-.058,.006),np.minimum(s-x,1.04-np.abs(z)),.008)
    tub=both(both(.60-x,.40-y,.02),np.minimum(y-.058,both(1.62-z,z+1.60,.02)),.02);f=either(blade,tub,.03)
    front=both(np.minimum(FLOOR(z)+.03-y,y-LIP-.004),np.minimum(side(.16*O(y),z)-.022-x,both(_NOSE(.13*O(y))-.02-plan_front(x)-z,z-1.60,.01)),.01);return either(f,front,.005)
RAMP=lambda z:.060+np.tan(np.radians(9))*.02*np.logaddexp(0,(-1.62-np.asarray(z,float))/.02)      # rises by the 9 degrees that the adjuster shows as delivered; race/look.js turns it from there
LIP=.0625                                       # middle of the splitter: its underside is level with the flat floor, y .058
def lamp_blade(x,y,z):
    """What carries the head lamp: a fin in the channel, thick in front and thin behind."""
    x=np.abs(x);v=(y-.54)/.155;front=_front(y)-.026;t=.0215-.030*soft(front-.03-z,.02)-.009*v*v
    return both(both(t-np.abs(x-_FIN(y)),np.minimum(front-z,z-front+.09),.008),np.minimum(y-.398,.682-y),.008)
_edge=None
def _front(y):
    """z of the pod's front beside the channel."""
    global _edge
    if _edge is None:
        yy=np.linspace(.1,.75,40);z=np.arange(2.35,1.5,-.004);v=np.stack([lower(_FIN(yy),yy,np.full(yy.shape,q)) for q in z]);_edge=C(list(zip(yy,z[np.argmax(v>0,0)])),.02)
    return _edge(y)
# ---------- wing and mirrors ----------
def lip_edge(x,out=.030):return _NOSE(.11*O(x))+out-plan_front(x)-.03*(x/.9)**4            # the splitter follows the bumper
def plates():
    """Everything that is a plate or a wing."""
    X=np.linspace(0,.900,60);y0=LIP
    l=[plate(np.stack([X,O(X)*y0+.004*ease(.5,.9,X),lip_edge(X)],1),np.stack([X,y0*O(X),1.74*O(X)],1),.009,(0,1,0),14,.0035)]
    Z=np.linspace(-1.52,-2.205,40);end=lambda x:.05*(x/.8)**2;l.append(plate(np.stack([0*Z,RAMP(Z),Z],1),np.stack([.690*O(Z),RAMP(Z),Z+end(.690)*ease(-1.6,-2.20,Z)],1),.010,(0,1,0),10,.003))
    for k in (0,.23,.46,.687):
        zz=Z[4:]-.012;xk=k+.05*k*(-1.9-zz);low=np.maximum(.066,RAMP(zz)-.13);l.append(plate(np.stack([xk,RAMP(zz)-.004,zz+end(k)],1),np.stack([xk,np.minimum(low,RAMP(zz)-.006),zz+end(k)],1),.007,(1,0,0)))
    w=WING;h=w['span']/2;c=lambda x:w['chord']*(1-.28*(x/h)**4);place=lambda x:(w['y']+.010*np.cos(x/h*np.pi/2)-.030*ease(.80*h,h,x),w['z']+w['chord']*.25-.035*(x/h)**2*-1,-.12-.04*np.cos(x/h*np.pi/2));l.append(foil(np.linspace(0,h,46),c,place,camber=.024,thick=.085))
    n=_K;t=np.gradient(n,axis=0);t/=np.linalg.norm(t,axis=1)[:,None];side_=np.stack([-t[:,1],t[:,0]],1)*_KW[:,None];f=lambda v:np.stack([.42*O(v[:,0]),v[:,1],v[:,0]],1);l.append(plate(f(n+side_),f(n-side_),.012,(1,0,0),3))
    return join(l)
WING=dict(y=.955,z=-2.150,span=1.60,chord=.26)
_NECK=np.array([(-1.80,.72),(-1.86,.815),(-1.94,.905),(-2.01,.965),(-2.075,.990),(-2.13,.972)])
_s=np.linspace(0,1,40);_K=np.stack([C(list(zip(np.linspace(0,1,6),_NECK[:,k])),.05)(_s) for k in (0,1)],1);_KW=np.interp(_s,[0,.35,.7,1],[.066,.050,.036,.028])
MIRROR=(.980,.876,.66)
def mirror(x,y,z):
    x=np.abs(x);a,b,c=(x-MIRROR[0])/.090,(y-MIRROR[1]-.012*(x-.975)/.09)/.036,z-MIRROR[2];g=1-.62*np.clip((c+.02)/.13,0,1)**2
    return both((1-(np.abs(a/(.55+.45*g))**3.2+np.abs(b/g)**2.4)**(1/2.8))*.036,both(c+.055,.112-c,.02),.012)
def stalk(x,y,z):
    x=np.abs(x);t=np.clip((x-.78)/(.95-.78),0,1);yy=.752+.112*t;w=.056-.016*t;zz=MIRROR[2]+.030-.015*t;q=(np.abs((y-yy)/.0135)**3+np.abs((z-zz)/w)**3+1e-9)**(1/3);return both((1-q)*.0135,np.minimum(x-.72,.965-x),.004)
# ---------- materials on the skin ----------
def on_cabin(x,y,z):return cabin(x,y,z)-lower(x,y,z)-.004
ARC=C([(1.7,-.012),(1.2,-.030),(.6,-.040),(-.3,-.044),(-1.1,-.032),(-1.9,-.018),(-2.4,-.015)],.15)
def arc(x,y,z):
    """The painted arc follows the shoulder of the cabin from the foot of the windscreen to the tail. Negative on it."""
    x=np.abs(x);d=y-.74;a=(CAB(z)-CAB_LEAN(z)*d-.10*d*d-x)*.82;b=(ROOFLINE(z)-CROWN(z)*x*x-y)*.95;return np.abs(a-b-ARC(z))*.72-.0095
def glass(x,y,z):return np.minimum(np.minimum(on_cabin(x,y,z),arc(x,y,z)),np.minimum(z+2.02,np.minimum(y-.64,1.60-z)))
# ---------- wheels ----------
RIM=.288;ARMS=5
def wheels():
    out=dict(tyre=[],rim=[],disc=[],caliper=[],dark=[])
    for zw,(xc,w) in ((AXLE,WHEEL['f']),(-AXLE,WHEEL['r'])):
        h=w/2;R=RIM;put=lambda k,m:out[k].append(m.moved((xc,RW,zw)))
        put('tyre',lathe([(h*.90,R-.002),(h*.955,R+.005),(h*.985,R+.016),(h,R+.029),(h*.988,.330),(h*.955,.3380),(h*.90,.3415),(h*.7,RW),(0,RW),(-h*.88,.3420),(-h,R+.03),(-h*.9,R)],120))
        face=h*.915;put('rim',lathe([(face-.004,R+.001),(face,R-.001),(face+.002,R-.004),(face,R-.010),(face-.012,R-.0145),(face-.020,R-.022),(face-.075,R-.032),(-h*.9,R-.036)],120))
        hub=face-(.050 if zw>0 else .066);r=np.linspace(.040,R-.012,12);v=(r-r[0])/(r[-1]-r[0]);x=hub+(face-.010-hub)*v**2.0
        for k in range(ARMS):
            for s in (1,-1):
                a=s*(.10+.215*v**.85);c=np.stack([x,r*np.sin(a),r*np.cos(a)],1);radial=np.stack([0*a,np.sin(a),np.cos(a)],1);across=np.stack([0*a,np.cos(a),-np.sin(a)],1);t=np.gradient(c,axis=0);t/=np.linalg.norm(t,axis=1)[:,None];out_=np.cross(t,across);out_*=np.sign(out_[:,:1])
                put('rim',turn(bar(c-out_*.014,across,out_,.0165+.006*(1-v),.030-.004*v,.22),k*2*np.pi/ARMS+.2))
        put('rim',lathe([(hub+.010,.0),(hub+.010,.026),(hub+.004,.031),(hub-.002,.046),(hub-.006,.066),(hub-.040,.070)],60));put('dark',lathe([(-h*.45,.07),(-h*.45,R-.034)],48))
        put('disc',lathe([(h*.16,.07),(h*.16,.112),(h*.13,.115),(h*.13,.200),(h*.115,.202),(-h*.12,.202)],96))
        def cal(x,y,z):r=np.hypot(y,z);a=np.arctan2(y,-z*np.sign(zw));return both(both(np.minimum(.236-r,r-.135),.052-np.abs(x-h*.03),.014),.36*r-np.abs(a-.25)*r,.012)
        put('caliper',skin(cal,(-.10,-.25,-.25),(.12,.25,.25),.008,half=False))
    return {k:join(v) for k,v in out.items()}
def lamps():
    out=dict(lamp=[],tail=[],gloss=[],chrome=[]);y=np.linspace(.408,.672,40);v=(y-.54)/.155
    for s in (1,-1):out['lamp'].append(tube(np.stack([_FIN(y)+s*(.0185-.009*v*v),y,_front(y)-.0265],1),.0024))      # the two edges of the fin
    for k in (.462,.537,.612):                                    # three lenses between them
        at=(_FIN(k),k,_front(np.array(k))-.0250);out['lamp'].append(along(lathe([(.006,.0),(.0045,.008),(0,.0125)],28),(0,.05,1)).moved(at));out['chrome'].append(along(lathe([(0,.0128),(.003,.0140),(.001,.0152),(-.01,.0155)],28),(0,.05,1)).moved(at))
    # Two lines of light round the tail, one in the middle; they part before the corners. Between them blades stand on the floor of the slot.
    t=np.arange(1.10,.2,-.001)
    def at(q,up,deep):
        d=np.array([np.sin(q),-np.cos(q)]);xs=d[0]*t;zs=-1.72+d[1]*t;yy=LIGHT(xs)+up*.026*ease(.40,.80,xs);v=lower(xs,yy,zs);k=np.argmax(v>deep);return xs[k],yy[k],zs[k]
    a=np.concatenate([np.linspace(0,1.10,64),np.linspace(1.13,1.5,20)])
    for up in (1,-1):
        p=np.array([at(q,up,.030+.018*(up<0)) for q in a]);p=p[p[:,2]<-2.056]
        for _ in range(6):p[1:-1]=(p[:-2]+2*p[1:-1]+p[2:])/4
        out['tail'].append(tube(p if up>0 else p[p[:,0]>.44],.0036,.0056))
    for q in np.linspace(.70,1.10,11):
        u=np.array([at(q,e,.030) for e in np.linspace(.75,-.75,5)]);b=np.array([at(q,e,.058) for e in np.linspace(.75,-.75,5)]);out['gloss'].append(plate(u,b,.003,(np.cos(q),0,np.sin(q)),2,.001))
    return {k:join(v) for k,v in out.items()}
def pipes():
    return join([along(lathe([(-.02,.050),(.095,.050),(.099,.0525),(.096,.056),(-.02,.057)],64),(0,.04,-1)).moved((x,.497,-2.115)) for x in (.125,)])
def build(cell=.0095):
    lo,hi=(0,.03,-2.42),(1.05,1.20,2.40);f=body;shell=skin(f,lo,hi,cell);print('skin',len(shell.F),flush=True)
    cuts=[('corner',corner_duct,None),('wells',lambda x,y,z:np.maximum(well(AXLE)(x,y,z),well(-AXLE)(x,y,z)),None),('channel',channel,None),('mouth',mouth,None),('outlet',outlet,.007),('duct',duct,None),('recess',recess,None),('gill',gill,None),('void',rear_void,None)]
    full=shell;shell,walls=carve(shell,f,cuts,cell,lo,hi);g,shell=split(shell,glass,f);band,shell=split(shell,lambda x,y,z:np.minimum(on_cabin(x,y,z),np.minimum(y-.62,np.minimum(z+2.02,1.60-z))),f);cover=split(full,lambda x,y,z:np.minimum(channel(x,y,z)-.001,1),f)[0]
    dark=[walls['corner'],walls['wells'],walls['mouth'],walls['duct'],walls['gill'],walls['void']];U=skin(under,(0,.05,-1.75),(1.02,.45,2.30),cell)
    for w in (AXLE,-AXLE):U=split(U,lambda x,y,z:np.minimum(.385-np.hypot(z-w,y-RW),x-.60))[1]
    part=lambda f,lo,hi,c,half=True:skin(f,lo,hi,c,half)
    out=dict(paint=[shell],glass=[g],lens=[cover],dark=dark,gloss=[band,walls['channel'],walls['outlet'],walls['recess'],part(lamp_blade,(.58,.37,1.70),(.88,.72,2.30),.004,False)],
      carbon=[U,plates(),part(blade,(0,.20,-2.26),(.80,.62,-1.9),.005),part(foot,(.55,.15,-2.35),(1.0,.46,-1.75),.006,False),part(stalk,(.70,.70,.56),(1.0,.92,.80),.005,False)],
      cap=[part(mirror,(.84,.80,.58),(1.10,.94,.80),.005,False)],steel=[pipes()])
    for d in (wheels(),lamps()):
        for k,v in d.items():out.setdefault(k,[]).append(v)
    return {k:join(v).both_sides() for k,v in out.items()}
if __name__=='__main__':
    t=time.time();out=build(float(sys.argv[2])/1000 if len(sys.argv)>2 else .0095);glb.write(sys.argv[1],[('car',list(out.items()))],{k:{} for k in out});print(sum(len(v.F) for v in out.values()),'triangles',round(time.time()-t,1),'s')
