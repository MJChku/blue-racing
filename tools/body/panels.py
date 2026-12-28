"""The outer skin of the car cut into its panels. Every panel gets a rolled edge, a return flange behind it and an inner skin, so that a shut
line has depth and an open door has a back. The lines are functions (see through.py) and cut exactly, whatever the triangles are.

`pieces(cell)` returns [dict(part, only, mats=[(material, Mesh)])] for the left half and the middle; game.py mirrors them and adds the rest.
"""
import numpy as np
from surface import *
from pieces import plate,lathe,tube,along,smooth
import through as t
O=np.ones_like
GAP,R=.0035,.0012                      # shut lines, and the radius of their edges
FLANGE=.014
# ---------- lines on the skin: positive on one side, metres along the surface ----------
def true(g,f=t.body):
    """g measured along the surface of f near its zero line."""
    def h(x,y,z):
        x,y,z=np.broadcast_arrays(x,y,z);v=np.array(g(x,y,z),float);k=np.abs(v)<.05
        if k.any():
            P=np.stack([x[k],y[k],z[k]],-1);G=gradient(g,P);N=gradient(f,P);N/=np.maximum(np.linalg.norm(N,axis=1),1e-9)[:,None];G-=N*(G*N).sum(1)[:,None];v[k]=v[k]/np.clip(np.linalg.norm(G,axis=1),.15,6)
        return v
    return h
cab=lambda x,y,z:np.minimum(t.on_cabin(x,y,z),np.minimum(y-.62,np.minimum(1.62-z,z+2.0)))
def over(x,y,z):
    """Which side of the shoulder of the cabin: positive on roof and screens, negative on the side glass."""
    x=np.abs(x);d=y-.74;a=(t.CAB(z)-t.CAB_LEAN(z)*d-.10*d*d-x)*.82;b=(t.ROOFLINE(z)-t.CROWN(z)*x*x-y)*.95;return a-b-t.ARC(z)
RAIL=.0115
upper=lambda x,y,z:over(x,y,z)*.72-RAIL
aside=lambda x,y,z:-over(x,y,z)*.72-RAIL
rail=lambda x,y,z:RAIL-np.abs(over(x,y,z))*.72
roof_front=lambda x,y,z:z-(.300-.30*x*x)       # + on the windscreen
roof_back=lambda x,y,z:-(z-(-.455+.25*x*x))    # + on the rear screen
quarter=lambda x,y,z:-(z-(-.468+.55*(y-.90)))  # + on the dark quarter behind the side window
rail_end=lambda x,y,z:-(z+.500)                # + on the clamshell
door_front=lambda x,y,z:z-(.945-.13*(y-.20))   # + on the front clamshell
def door_back(x,y,z):                          # + on the rear clamshell
    c=t.CREASE(z)-y;swing=np.maximum(.885-np.abs(x),0)**2/2.75      # the edge follows the circle that it describes about the hinge
    return -(z-(-.590+swing+(t.lip(y,z)+.112+.590)*ease(.0,.060,c)))
nose_line=lambda x,y,z:np.where(z>1.45,y-(.352+.085*np.abs(x)**2.2),1.)       # bumper below, bonnet above
disc=lambda y0,z0,r:lambda x,y,z:np.where(np.abs(x)>.82,r-np.hypot(y-y0,z-z0),-1.)
flap=disc(.770,-1.13,.062)
def handle(x,y,z):return np.where(np.abs(x)>.6,.017-np.hypot(np.maximum(np.abs(z+.330)-.082,0),y-(.660+.06*(z+.33))),-1.)
tow=lambda x,y,z:np.where(z>1.8,.024-np.hypot(np.abs(x)-.560,(y-.262)*1.0),-1.)
def arches(x,y,z):
    x=np.abs(x);return np.maximum(np.minimum(t.opening(t.AXLE)(x,y,z),x-.6),np.minimum(t.opening(-t.AXLE)(x,y,z),x-.6))
HOLES=dict(corner=t.corner_duct,arches=arches,lamp=t.channel,mouth=t.mouth,outlet=t.outlet,duct=t.duct,recess=t.recess,gill=t.gill,void=t.rear_void)
def holes(x,y,z):return np.maximum.reduce([h(x,y,z) for h in HOLES.values()])
floor=lambda x,y,z:y-t.FLOOR(z)-.004
def least(*g):return lambda x,y,z:np.minimum.reduce([h(x,y,z) for h in g])
def neg(g):return lambda x,y,z:-g(x,y,z)
def rounded(a,b,r):return lambda x,y,z:both(a(x,y,z),b(x,y,z),r)
OUT=least(true(neg(holes)),floor)
C_,U_,A_,L_=[true(g) for g in (cab,upper,aside,rail)]
DF,DB,NL,RF,RB,QU,RE=[true(g) for g in (door_front,door_back,nose_line,roof_front,roof_back,quarter,rail_end)]
FL,HA,TO=[true(g) for g in (flap,handle,tow)]
door_all=rounded(rounded(rounded(neg(C_),neg(DF),.05),neg(DB),.05),OUT,.02)
front=least(neg(C_),DF,OUT)
def rear(x,y,z):return np.maximum(np.minimum(-C_(x,y,z),DB(x,y,z)),np.minimum(L_(x,y,z),RE(x,y,z)))
windscreen=rounded(rounded(C_,U_,.05),RF,.04)
roof_=least(rounded(rounded(U_,neg(RF),.03),neg(RB),.03),lambda x,y,z:y-.7)
back=rounded(rounded(C_,U_,.04),RB,.03)
window=rounded(rounded(rounded(C_,A_,.03),neg(QU),.03),neg(DF),.02)      # it ends with the door: the triangle before it stands still, or the wing would hold the glass when the door comes off
quarter_=rounded(rounded(C_,A_,.03),QU,.03)
FRIT=lambda g,w=.045:lambda x,y,z:g(x,y,z)-w
# name: (part, region, outer material, inner material or None, frit)
SKINS=[('front_clam',least(front,NL),'Paint 1','Paint 2',None),('front_clam',least(front,neg(NL),neg(TO)),'Paint 1','Paint 2',None),('front_clam',least(TO,OUT),'Paint 1',None,None),
  ('door.l',least(door_all,neg(HA)),'Paint 1','Interior 3',None),('door.l',HA,'Paint 1',None,None),
  ('rear_clam',least(rear,OUT,neg(FL)),'Paint 1','Paint 2',None),('rear_clam',FL,'Paint 1',None,None),
  ('tub',least(L_,C_,neg(RE)),'Paint 1','Interior 2',None),
  ('tub',least(C_,A_,DF),'Paint 3','Interior 2',None),
  ('roof',roof_,'Paint 3','Interior 2',None),
  ('windscreen',windscreen,'Glass',None,(.038,)),('window.l',window,'Glass',None,(.022,)),('rear_window',quarter_,'Glass',None,(.022,)),('rear_window',back,'Glass',None,(.030,))]
def cut_out(shell,region,f,fine=.0045):
    """The part of a skin where region>GAP/2+R, with fine triangles along its edge."""
    e=GAP/2+R;v=region(*shell.P.T);k=(v[shell.F]>-.03).any(1);m=Mesh(shell.P,shell.N,shell.F[k]).tidy()
    if not len(m.F):return m
    g=lambda x,y,z:region(x,y,z)-e;m=refine(m,g,fine,.006,f);return split(m,g,f)[0]
def edge(m,depth=FLANGE,back=True):
    """Rolled edge and return flange along the free edges."""
    E=edges(m);r=R;c=1-np.sqrt(.5);a=[(0,0,0),(r*np.sqrt(.5),r*c,45),(r,r,90)];w=.0018
    return rim(m,E,a),rim(m,E,[(r,r,90),(r,depth,90)]+([(r-w,depth,90)] if 0 else [])),rim(m,E,[(r-w,depth,-90),(r-w,.004,-90)]) if back else None
def inner(m,d=.004):
    """The inner skin, d behind the outer one."""
    return Mesh(m.P-m.N*d,-m.N,m.F[:,[0,2,1]])
def panel(shell,region,f,frit=None,depth=FLANGE):
    """-> dict(outer, flange, frit)"""
    m=cut_out(shell,region,f)
    if not len(m.F):return None
    out=dict(outer=m);roll,fl,bk=edge(m,depth);out['roll'],out['flange'],out['back']=roll,fl,bk
    if frit:
        w=frit[0];g=lambda x,y,z:region(x,y,z)-w;m=refine(m,g,.006,.008,f);clear,band=split(m,g,f);out['outer'],out['band']=clear,band
    return out
def march(P,d,f=t.body,reach=.5,step=.004):
    """Where lines from the points P along d meet the skin: (points, outward normals, hit or not)."""
    P=np.atleast_2d(np.asarray(P,float));d=np.asarray(d,float);d=d/np.linalg.norm(d);s=np.arange(0,reach,step);Q=P[:,None]+s[None,:,None]*d;v=f(*Q.reshape(-1,3).T).reshape(len(P),-1);k=np.argmax(v>0,1);ok=(v>0).any(1);k=np.maximum(k,1);a,b=s[k-1],s[k]
    for _ in range(18):m=(a+b)/2;up=f(*(P+m[:,None]*d).T)>0;b=np.where(up,m,b);a=np.where(up,a,m)
    q=P+b[:,None]*d;n=-gradient(f,q);return q,n/np.maximum(np.linalg.norm(n,axis=1),1e-9)[:,None],ok
def side_x(y,z,f=t.body):
    y,z=np.broadcast_arrays(np.asarray(y,float),np.asarray(z,float));q,_,ok=march(np.stack([1.10*O(y.ravel()),y.ravel(),z.ravel()],1),(-1,0,0),f,.6);return np.where(ok,q[:,0],np.nan).reshape(y.shape)
def top_y(x,z,f=t.body):
    x,z=np.broadcast_arrays(np.asarray(x,float),np.asarray(z,float));q,_,ok=march(np.stack([np.abs(x).ravel(),1.2*O(x.ravel()),z.ravel()],1),(0,-1,0),f,.9);return np.where(ok,q[:,1],np.nan).reshape(x.shape)
def shift(m,d):return Mesh(m.P-m.N*d,m.N,m.F)
