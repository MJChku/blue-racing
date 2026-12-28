"""What is seen through the glass and in an open car: tub, trim, cage, dashboard, two seats side by side, wheel, pedals, engine cover. Car space, metres.

The driver sits on the left. DRIVER and PASSENGER are their hip joints and how far they lean back; the places in parts/chassis.py and parts/running.py
go with them, and race/driver.js takes the place of the driver from the frame of the steering column.

`nodes()` returns [(part, material, Mesh)], whole and not mirrored. `column()` is the steering wheel in the frame of its column: y points at the
driver and z up, as race/driver.js wants it.
"""
import numpy as np
from surface import *
from pieces import unit,plate,bar,lathe,tube,turn,along,smooth,loft
import through as t
from panels import top_y,side_x,door_front,door_back,cab,over
from seat import Seat,facing,spline,SLOT
O=np.ones_like
def box(c,h,r,lean=0.,swing=0.):
    """A cushion: a box with half sizes h and edges of radius r. lean turns its top backwards, swing turns it about the upright axis. Metres inside."""
    a,b=np.cos(lean),np.sin(lean);p,q=np.cos(swing),np.sin(swing)
    def f(x,y,z):
        x,y,z=x-c[0],y-c[1],z-c[2];x,z=x*p-z*q,x*q+z*p;y,z=y*a-z*b,y*b+z*a
        d=[np.abs(v)-(k-r) for v,k in zip((x,y,z),h)];return r-np.sqrt(sum(np.maximum(v,0)**2 for v in d))-np.minimum(np.maximum.reduce(d),0)
    f.local=lambda x,y,z:(x-c[0],(y-c[1])*a-(z-c[2])*b,(y-c[1])*b+(z-c[2])*a);return f
def any_(r,*fs):
    def f(x,y,z):
        v=fs[0](x,y,z)
        for g in fs[1:]:v=either(v,g(x,y,z),r)
        return v
    return f
DRIVER=((.35,.214,.30),np.radians(19));PASSENGER=((-.35,.214,.20),np.radians(25))
COLUMN=(.35,.5103,1.016)               # a point on the axis of the steering wheel, .25 m in front of its rim
HOOP=-.36
def well_x(y,z):
    """Half width of the inside of the tub: the sill below, the door above it."""
    return .655+.165*ease(.30,.36,y)-.10*ease(.75,1.25,z)
def tub_room(x,y,z):
    x=np.abs(x);rear=-.50;return both(both(both(well_x(y,z)-x,y-.098,.03),both(1.30-z,z-rear,.03),.03),-t.room(t.AXLE)(x,y,z)-.014,.04)      # the front wheels take their room from the foot wells
def clear(m):
    """What of a piece stands outside the room that the front wheels need."""
    return split(m,lambda x,y,z:-t.room(t.AXLE)(np.abs(x),y,z)-.006)[0]
def inside(y,z):
    """Half width of the tub there, wheel houses included."""
    x=np.linspace(.30,.90,241);k=tub_room(x,y+0*x,z+0*x)>.010;return float(x[k][-1]) if k.any() else .30
def sheet(G,d,angle=60):
    """A surface through a grid of points, facing d."""
    return facing(loft(np.asarray(G,float),closed=False,angle=angle),d)
def sweep(X,rows,angle=60):
    """One section for each x: rows(x) gives its (y,z) points."""
    return np.array([[(x,y,z) for y,z in rows(x)] for x in X])
def flank(z,d,n=60):
    """Points across the shoulder of the cabin at z, d(over) inside the skin, with `over`: metres along the skin from the rail, + to the roof."""
    a=np.radians(np.linspace(-8,86,n));o=np.array([.16,.74]);s=np.linspace(.05,.75,176);X=o[0]+np.cos(a)[:,None]*s;Y=o[1]+np.sin(a)[:,None]*s;v=t.cabin(X,Y,z+0*X)<0;k=np.maximum(np.argmax(v,1),1);r0,r1=s[k-1],s[k]
    for _ in range(14):m=(r0+r1)/2;out=t.cabin(o[0]+np.cos(a)*m,o[1]+np.sin(a)*m,z+0*m)<0;r1=np.where(out,m,r1);r0=np.where(out,r0,m)
    P=np.stack([o[0]+np.cos(a)*r1,o[1]+np.sin(a)*r1,z+0*r1],1);g=over(*P.T)*.72;k=np.argsort(g);return P[k],g[k]
def at_rail(z,g,d):
    """Points of the section at z where `over` is g, d inside."""
    P,v=flank(z,0);q=np.stack([np.interp(g,v,P[:,k]) for k in range(3)],1);n=gradient(t.cabin,q);n[:,2]=0;return q+n/np.linalg.norm(n,axis=1)[:,None]*np.asarray(d)[:,None]
def belt_line(z):
    """The foot of the side window at z: where cabin and shoulder of the body meet."""
    ys=np.linspace(.64,.84,100);x=side_x(ys,z);k=int(np.argmax(np.where(np.isnan(x),-1,cab(np.nan_to_num(x),ys,z))>0));return float(x[k]),float(ys[k])
def round_box(w,h,r,n=6):
    """Corners of a rounded rectangle, n points each."""
    a=np.linspace(0,np.pi/2,n);return np.concatenate([np.stack([sx*(w-r)+r*np.cos(a+q),sy*(h-r)+r*np.sin(a+q)],1) for sx,sy,q in ((1,1,0),(-1,1,np.pi/2),(-1,-1,np.pi),(1,-1,1.5*np.pi))])
def disc(p,n=96):
    """Turned parts given from the foot (x,r) up to the face."""
    return lathe(p[::-1],n)
def button(c,n,r,h=.006,ring=.0025):
    """A round button on a face with normal n: (cap, ring)."""
    n=np.asarray(n,float)/np.linalg.norm(n);c=np.asarray(c,float);return along(disc([(0,r),(h*.7,r),(h,r*.86),(h*.9,0)],20),n).moved(c),along(disc([(0,r+ring),(h*.55,r+ring),(h*.6,r+ring*.4),(h*.3,r)],20),n).moved(c)
# Letters as strokes on a grid of 4 by 6, printed beside the switches.
LETTERS=dict(A='00 04 26 44 40|02 42',B='00 06 36 45 44 33 03|33 42 41 30 00',C='41 30 10 01 05 16 36 45',D='00 06 26 44 42 20 00',E='40 00 06 46|03 33',F='00 06 46|03 33',G='45 36 16 05 01 10 30 41 43 23',H='00 06|40 46|03 43',I='20 26',K='00 06|46 03 40',
    L='06 00 40',M='00 06 23 46 40',N='00 06 40 46',O='10 01 05 16 36 45 41 30 10',P='00 06 36 45 44 33 03',R='00 06 36 45 44 33 03|23 40',S='01 10 30 41 42 33 13 04 05 16 36 45',T='06 46|26 20',W='06 10 23 30 46',X='00 46|06 40')
def label(text,c,right,up,h=.0030,w=.00030):
    """Printed letters, h high, middle at c, on the face that `right` and `up` span."""
    c,right,up=np.asarray(c,float),unit(np.asarray(right,float)),unit(np.asarray(up,float));n=np.cross(right,up);q=h/6;l=[]
    for i,ch in enumerate(text):
        for line in LETTERS[ch].split('|'):
            p=np.array([[int(a),int(b)] for a,b in line.split()],float);p=(p-[2,3])*q+[(i-(len(text)-1)/2)*5.6*q,0]
            for a,b in zip(p,p[1:]):
                d=(b-a)/np.linalg.norm(b-a);a,b=a-d*w,b+d*w;e=np.array([-d[1],d[0]])*w;l.append(Mesh([c+right*x+up*y for x,y in (a-e,b-e,b+e,a+e)],[n]*4,[[0,1,2],[0,2,3]]))
    return join(l)
def switch(text,c,n,right,up,cap='Interior 1',r=.0046,drop=.0098,h=.0030):
    """A small button in a metal rim with its name under it: [(material, Mesh)]."""
    c,n,up=(np.asarray(v,float) for v in (c,n,up));at=lambda p:along(disc(p,20),n).moved(c)
    return [(cap,at([(0,r),(.0026,r),(.0034,r*.84),(.0029,0)])),('Hardware',at([(0,r+.0017),(.0014,r+.0017),(.0021,r+.0011),(.0021,r+.0004),(.0008,r)])),('Button|print',label(text,c+unit(n)*.0004-unit(up)*drop,right,up,h))]
def door_card(add):
    """The left door from inside: carbon below, padding with an arm rest above, a strap to pull, lever, window switch, loudspeaker."""
    # Below the sill it lies close behind the skin, down to the edge of the door: the sill of the tub stands inside that skirt. It crosses over above the sill.
    foot_=lambda z:t.FLOOR(z)+.012;low_=lambda y,z:np.nan_to_num(side_x(np.maximum(y,foot_(z)),z),nan=.72)
    ys=np.r_[.180,.27,.350,.361,.366,.385,.42,.455,.475,.49,.515,.54,.552,.566,.60,.64,.67];Z=np.linspace(-1.0,1.0,801);n=52;u=np.linspace(0,1,n);level=lambda y,z:foot_(z)+(.350-foot_(z))*(y-.180)/.170 if y<.350 else y+0*z
    def span(y):
        y=level(y,Z);x=low_(y,Z);ok=(door_front(x,y,Z)<-.022)&(door_back(x,y,Z)<-.022);k=np.nonzero(ok)[0];return Z[k[0]],Z[k[-1]]
    ends=np.array([span(y) for y in ys]);e=np.pad(ends[:,0],1,'edge');ends[:,0]=np.max([e[:-2],e[1:-1],e[2:]],0);e=np.pad(ends[:,1],1,'edge');ends[:,1]=np.min([e[:-2],e[1:-1],e[2:]],0);ends[:,1]=np.convolve(np.pad(ends[:,1],1,'edge'),[.25,.5,.25],'valid');ends[:,0]=np.convolve(np.pad(ends[:,0],1,'edge'),[.25,.5,.25],'valid');rows=[]
    for y,(a,b) in zip(ys,ends):
        z=a+(b-a)*u;name=y;y=level(y,z);x=low_(y,z);low=x-.030;rest=ease(-.10,.02,z)*ease(.66,.52,z)*np.interp(y,[.455,.475,.49,.54,.552,.566],[0,.030,.036,.036,.030,0]);up=np.minimum(.728-.012*ease(.56,.67,y)-rest,low);rows.append(np.stack([low if name<.363 else up,y,z],1))
    z=np.clip(ends[-1,0]+(ends[-1,1]-ends[-1,0])*u,-.52,.86);foot=np.array([belt_line(q) for q in z]);top=[]
    for f,dx in ((.45,.0),(.85,.006),(1.,.022)):top.append(np.stack([np.minimum(rows[-1][:,0]+dx,foot[:,0]-.006),.67+(foot[:,1]-.004-.67)*f,z],1))
    top.append(np.stack([foot[:,0]-.002,foot[:,1]+.001,z],1));G=np.stack(rows+top);side=np.stack([low_(G[:,k,1],G[:,k,2])-.029 for k in (0,-1)],1);side=np.maximum(side,G[:,[0,-1],0]);first,last=G[:,:1].copy(),G[:,-1:].copy();first[:,0,0],last[:,0,0]=side[:,0],side[:,1];first[:,0,2]-=.004;last[:,0,2]+=.004
    add('door.l','Interior 3',sheet(np.concatenate([first,G,last],1),(-1,0,0),35))
    z=np.linspace(.12,.40,18);xs=.690;s=np.sin(np.linspace(0,np.pi,18));add('door.l','Belt',bar(np.stack([xs-.004-.030*s**.7,.600+.012*s,z],1),(0,1,0),(1,0,0),.030,.0035))
    for q in (.12,.40):add('door.l','Hardware',along(disc([(0,.013),(.004,.013),(.006,.010),(.006,0)],20),(-1,0,0)).moved((.7205,.600,q)))
    add('door.l','Paint 3',bar([(.691,.553,.03),(.691,.553,.52)],(1,0,0),(0,1,0),.040,.006,.3));add('door.l','Hardware',bar(smoothed([(.716,.655,.50),(.700,.652,.53),(.697,.645,.60)],10),(0,1,0),(1,0,0),.018,.007));add('door.l','Interior 1',box_mesh((.722,.655,.55),(.006,.024,.075),.005))
    for k,q in enumerate((.42,.465)):add('door.l','Button',box_mesh((.690,.558,q),(.011,.004,.015),.003))
    p=np.array([.7265,.500,.72]);add('door.l','Interior 1',along(disc([(0,.080),(.006,.080),(.008,.074),(.002,.071)],40),(-1,0,0)).moved(p));add('door.l','Grille',along(disc([(.003,.072),(.006,.03),(.0065,0)],40),(-1,0,0)).moved(p))
def box_mesh(c,h,r,lean=0.,swing=0.,cell=None):
    """A box with rounded edges as a light mesh."""
    n=5;q=round_box(h[0],h[2],min(r*1.6,h[0]*.9,h[2]*.9),n);R=[]
    for y,i in ((-h[1],r*.7),(-h[1]+r*.35,r*.2),(-h[1]+r,0),(h[1]-r,0),(h[1]-r*.35,r*.2),(h[1],r*.7)):R.append(np.stack([q[:,0]*(1-i/h[0]),0*q[:,0]+y,q[:,1]*(1-i/h[2])],1))
    m=loft(np.array(R),angle=50);a,b=np.cos(lean),np.sin(lean);p,s=np.cos(swing),np.sin(swing);A=np.array([[1,0,0],[0,a,b],[0,-b,a]]);B=np.array([[p,0,s],[0,1,0],[-s,0,p]]);M=B@A;return Mesh(m.P@M.T+np.asarray(c,float),m.N@M.T,m.F)
def screen(c,w,h,lean,uv):
    """A display: (glass with its part of the picture, housing). lean turns its top forward."""
    U=np.array([0,np.cos(lean),np.sin(lean)]);N=np.array([0,np.sin(lean),-np.cos(lean)]);q=np.array([[a*w,0,0]+U*b*h for a,b in ((1,-1),(-1,-1),(-1,1),(1,1))])+np.asarray(c);u0,v0,u1,v1=uv
    s=Mesh(q+N*.0075,np.tile(N,(4,1)),[[0,2,1],[0,3,2]]);s=s if np.cross(s.P[s.F[0,1]]-s.P[s.F[0,0]],s.P[s.F[0,2]]-s.P[s.F[0,0]])@N>0 else Mesh(s.P,s.N,s.F[:,[0,2,1]]);s.U=np.array([[u0,v1],[u1,v1],[u1,v0],[u0,v0]],float)
    r=round_box(w+.010,h+.008,.008);R=[];E=np.array([1.,0,0])
    for d,i in ((-.012,.004),(-.010,0),(.005,0),(.008,.003),(.0068,.008)):k=r*(1-i/np.array([w,h]));R.append(np.asarray(c)+E*k[:,:1]+U*k[:,1:]+N*d)
    return s,loft(np.array(R),angle=40)
def vent(c,n,r=.026):
    """A round air vent with vanes: (ring, vanes)."""
    n=np.asarray(n,float)/np.linalg.norm(n);c=np.asarray(c,float);ring=along(disc([(-.004,r),(.004,r),(.007,r-.002),(.006,r-.005),(-.014,r-.007),(-.016,0)],32),n).moved(c);u=np.array([1.,0,0]);v=np.cross(n,u);out=[]
    for k in np.linspace(-.6,.6,4):w=(r-.007)*np.sqrt(1-k*k);out.append(bar([c+v*k*r*.78-u*w-n*.002,c+v*k*r*.78+u*w-n*.002],v,n,.0022,.010))
    out.append(along(disc([(.002,.007),(.004,.006),(.004,0)],16),n).moved(c));return ring,join(out)
def dash_line(x):return .985-.075*(x/.725)**2,.690-.020*(x/.725)**2
def cowl(X,edge):
    """From the front edge of the dashboard to the foot of the windscreen, up over the wheel houses: nothing shows between the two."""
    from panels import windscreen
    zz=np.linspace(.9,1.7,161);Y=np.linspace(.50,.90,201);q=np.linspace(0,1,49);a=np.abs(X);A,Z=np.meshgrid(a,zz,indexing='ij');top=np.nan_to_num(top_y(A,Z),nan=.6);glass=windscreen(A,top,Z)>0
    end=np.maximum(np.where(glass.any(1),zz[len(zz)-1-glass[:,::-1].argmax(1)]+.012,0),1.33);z0=edge[:,0,2]-.012
    # Outside, the wheels cut the dashboard short: there the cowl begins under its pad.
    z0=z0+(np.minimum(z0,.965)-z0)*ease(.36,.46,a);y0=np.array([np.interp(v,e[::-1,2],e[::-1,1]) for v,e in zip(z0,edge)])-.004-.010*ease(.36,.46,a);last=np.array([np.interp(e,zz,r) for e,r in zip(end,top)])
    z=z0[:,None]+(end-z0)[:,None]*q;x=A[:,:1]+0*z;skin=np.nan_to_num(top_y(x,z),nan=.6);y=y0[:,None]+(np.minimum(last-.010,.70)-y0)[:,None]*q**1.5
    held=t.room(t.AXLE)(x[...,None],Y+0*z[...,None],z[...,None]+0*Y)>-.006;y=np.where(held.any(2),np.maximum(y,Y[len(Y)-1-held[...,::-1].argmax(2)]+.002),y)
    m=sheet(np.stack([np.asarray(X)[:,None]+0*z,np.minimum(y,skin-.022),z],-1),(0,1,0),50);return split(m,lambda x,y,z:np.minimum(t.room(t.AXLE)(np.abs(x),y-.03,z)+.03,np.abs(x)-.50))[1].both_sides()      # above the wheels is the arch of the clamshell
def outlet():
    """The net in the open tail behind the bar with the pipes, with its frame. It stays clear of the diffuser at the steepest setting of 16 degrees."""
    place=lambda k,y:np.stack([k*(t.leg(y)-.032),y+0*k,-2.050+.03*k*k],-1);k=np.linspace(-1,1,33);y=np.linspace(.212,.590,12)
    way=np.concatenate([place(-1+0*y[::-1],y[::-1]),place(k,.212+0*k)[1:-1],place(1+0*y,y)]);return sheet([place(k,q+0*k) for q in y],(0,0,-1)),tube(smoothed(way,90),.0055,n=8)
def console_top(z):return np.interp(z,[-.20,.02,.30,.46,.64,.80,.93,1.02],[.395,.395,.385,.362,.368,.430,.530,.610])
def nodes():
    out=[];add=lambda part,mat,m:out.append((part,mat,m))
    # ---------- tub ----------
    room=skin(lambda x,y,z:np.minimum(tub_room(x,y,z),t.body(np.abs(x),np.clip(y,.35,.45),z)-.05),(0,.05,-1.0),(.95,.80,1.40),.022);room=split(room,lambda x,y,z:np.minimum(.685-.05*np.clip((z-1.1)/.15,0,1)-y,-np.minimum.reduce([y-.322,x-.700,z+.56,.93-z])))[0].turned()
    ledge,room=split(room,lambda x,y,z:np.minimum.reduce([x-.640+0*y,y-.20,.90-z,z+.45]));add('tub','Interior 2',room.both_sides());add('tub','Paint 3',ledge.both_sides())
    sill=np.linspace(-.52,.84,30);A=np.stack([.692*O(sill),.336*O(sill),sill],1);B=np.stack([np.minimum(.868,t.side(.33*O(sill),sill)-.050),.336*O(sill),sill],1);add('tub','Paint 3',plate(A,B,.012,(0,1,0),4,.003).both_sides())
    down=np.linspace(0,1,7);wall=[];                                      # its outer face, 16 mm inside the skirt of the door
    for q in down:y=.331+(t.FLOOR(sill)+.004-.331)*q;wall.append(np.stack([np.minimum(.866,t.side(y,sill)-.051),y,sill],1))
    add('tub','Paint 3',sheet(np.array(wall),(1,0,0)).both_sides())
    # Behind the seats: panels beside the bulkhead, a shelf over the engine up to the rear screen; and the shelf in front of the windscreen.
    ys=np.r_[np.linspace(.36,.70,8),np.linspace(.76,.872,6)];xo=np.array([min(.716 if y<.66 else .612-.62*max(0,y-.73),float(np.nan_to_num(side_x(y,-.442),nan=.7))-.05) if y<.73 else float(side_x(y,-.442,t.cabin))-.020 for y in ys]);add('tub','Interior 2',plate(np.stack([.545*O(ys),ys,-.442*O(ys)],1),np.stack([xo,ys,-.442*O(ys)],1),.008,(0,0,1),3).both_sides())
    Z=np.linspace(-.43,-.80,9);xe=np.array([float(side_x(.872,z,t.cabin))-.018 for z in Z]);add('tub','Interior 2',plate(np.stack([-xe,.872*O(Z),Z],1),np.stack([xe,.872*O(Z),Z],1),.008,(0,1,0),6))
    X=np.linspace(-.47,.47,41);y1=np.array([top_of(x,-.80)-.022 for x in X]);add('tub','Interior 2',plate(np.stack([X,np.minimum(.86,y1-.004),-.80*O(X)],1),np.stack([X,y1,-.80*O(X)],1),.012,(0,0,1),2))
    X=np.linspace(-.74,.74,41);zf=1.365-.30*X**2;yf=np.array([top_of(x,z)-.020-.03*max(0,abs(x)-.5)/.24 for x,z in zip(X,zf)]);add('tub','Interior 2',clear(plate(np.stack([X,yf,zf],1),np.stack([X,.60*O(X),1.16-.10*X**2],1),.010,(0,1,.3),8)))
    # The corners beside the dashboard: the wheel house, and the wing from below up to the windscreen.
    house=lambda x,y,z:np.minimum.reduce([-t.room(t.AXLE)(np.abs(x),y,z)-.004,t.body(np.abs(x),y,z)-.016,.86-x]);w=skin(house,(.40,.48,.86),(.90,.86,1.40),.014,False).turned();w=split(w,lambda x,y,z:np.maximum.reduce([t.room(t.AXLE)(np.abs(x),y-d,z) for d in (.02,.05,.10,.16)])+.004)[1]      # only behind the wheel: what is above it belongs to the clamshell
    add('tub','Interior 2',split(w,lambda x,y,z:np.minimum.reduce([.030-cab(x,y,z),.84-x,1.36-z,z-.958]))[0].both_sides())
    # Cage: along the shoulder of the cabin, hoops at the windscreen and behind the seats with a bar for the harness, braces to the rear.
    Z=np.linspace(.96,-.72,42);side_=np.array([shoulder(z) for z in Z]);cage=[tube(side_,.019)]
    foot=side_[0];cage.append(tube(smoothed([foot,(foot[0]+.010,foot[1]-.090,foot[2]+.030),(.585,.45,.985),(.560,.105,.965)]),.019))
    for z,down in ((HOOP,True),(.30,False)):
        s=shoulder(z);w=np.linspace(-1,1,31);xs=w*s[0];cage.append(tube(np.stack([xs,np.minimum(s[1]+np.array([top_of(x,z)-.050-s[1] for x in xs]),9),z*O(xs)],1),.019))
        if down:cage.append(tube(smoothed([s,(s[0]+.075,.80,z-.006),(.628,.52,z-.012),(.625,.105,z-.012)]),.019))
    cage.append(tube(smoothed([shoulder(-.72),(.45,.77,-.88),(.40,.66,-1.05)]),.016));cage.append(tube([(0,.655,HOOP),(.3,.655,HOOP),(.622,.655,HOOP-.01)],.016));cage.append(along(disc([(0,.045),(.006,.045),(.006,.02),(0,.02)],24),(0,1,0)).moved((.625,.104,HOOP-.012)))
    m=join(cage);add('tub','Cage',join([m,m.mirrored()]))
    # The jamb behind the door: from the rear wall back past the end of the door, then out to the edge of the rear body. The striker of the latch stands on it.
    shut=[]
    for y in np.linspace(.20,.62,29):
        x,z=.80,-.6
        for _ in range(12):z=.5*z+.5*(z+float(door_back(np.float64(x),np.float64(y),np.float64(z))));x=float(np.nan_to_num(side_x(y,z),nan=.80))
        room=.022 if z>-.670 else .062;z=float(np.clip(z-.020,-.690,-.506));edge_=max(.712,min(x-room,.785 if z<-.60 else 1.));      # low down the door goes on behind it, and it stays inside the skirt of the door
        shut.append([(.705,y,-.500),(.705,y,z),(edge_,y,z)])
    jamb=sheet(np.array(shut),(0,0,1),30).both_sides();add('tub','Paint 3',join([jamb,jamb.mirrored()]))
    # ---------- bulkhead and carpet ----------
    a,b=np.meshgrid(np.linspace(.46,.868,37),np.linspace(-.548,.548,97),indexing='ij');q=np.abs(((a/.075+b/.095)%1)-.5),np.abs(((a/.075-b/.095)%1)-.5);h=.006*np.sqrt(np.clip(1-(np.maximum(*q)*2)**6,0,1));add('firewall','Interior 3',sheet(np.stack([b,a,-.434+h],-1),(0,0,1),50));add('firewall','Alloy',plate([(-.55,.42,-.442),(.55,.42,-.442)],[(-.55,.872,-.442),(.55,.872,-.442)],.006,(0,0,1)))
    deck=[(-.168,.104,.640),(-.176,.20,.640),(-.186,.32,.655),(-.190,.360,.715),(-.193,.415,.720),(-.200,.438,.720),(-.222,.449,.720),(-.30,.487,.720),(-.40,.540,.720),(-.437,.558,.720)];X=np.linspace(-1,1,17);add('insulation','Interior 2',sheet([[(x*w,y,z) for x in X] for z,y,w in deck],(0,.7,.7),45))
    for x0,x1,line in ((.045,.640,((-.165,.103),(.30,.103),(.80,.103),(1.17,.103),(1.225,.125),(1.262,.21),(1.283,.36),(1.29,.56))),(-.640,-.045,((-.165,.103),(.30,.103),(.70,.103),(.985,.103),(1.012,.115),(1.055,.20),(1.080,.27),(1.20,.292),(1.262,.32),(1.285,.42),(1.29,.56)))):
        q=np.linspace(0,1,13);rows=[]
        for z,y in line:lim=inside(y,z);a0,b0=np.clip([x0,x1],-lim,lim);rows.append([(a0+(b0-a0)*k,y,z) for k in q])
        add('insulation','Interior 2',clear(sheet(rows,(0,.8,-.4),35)))
    # The console between the seats: arm rest, selector, buttons of the gearbox, switches on the slope up to the dashboard.
    Z=np.linspace(-.168,1.02,60);Y=console_top(Z);Y=np.convolve(np.pad(Y,4,'edge'),np.ones(9)/9,'valid');w=.074;R=[]
    for z,y in zip(Z,Y):R.append([(k*a,b,z) for k,l in ((1,((w+.016,.104),(w+.010,.20),(w+.003,.30))),) for a,b in l]+[(w+.002,y-.018,z),(w-.001,y-.007,z),(w-.008,y-.001,z),(w-.013,y,z)])
    R=np.array(R);n=R.shape[1];L=R*[-1,1,1];add('insulation','Interior 3',join([sheet(R,(1,.2,0),50),sheet(L,(-1,.2,0),50)]));add('insulation','Paint 3',sheet(np.stack([R[:,-1],R[:,-1]*[.33,1,1],L[:,-1]*[.33,1,1],L[:,-1]],1),(0,1,0),50));add('insulation','Interior 3',sheet([[(k*w,.104 if j==0 else y,-.168) for k in (-1,0,1)] for j,y in ((0,0),(1,Y[0]))],(0,0,-1)))
    face=lambda z:(float(np.interp(z,Z,Y)),np.array([0,1.,-float(np.interp(z,Z,np.gradient(Y,Z)))]))
    add('insulation','Interior 3',box_mesh((0,Y[0]+.012,.10),(.064,.020,.165),.014))
    def knob(x,z,r,mat,h=.006):y,nn=face(z);a_,b_=button((x,y,z),nn,r,h);add('insulation',mat,a_);add('insulation','Hardware',b_)
    for k,x in enumerate((-.036,0,.036)):knob(x,.470,.0095,('Interior 1','Interior 1','Belt')[k])
    y,nn=face(.385);dial=disc([(0,.030),(.004,.030),(.006,.024),(.020,.023),(.024,.020),(.024,0)],36);add('insulation','Hardware',along(dial,nn).moved((0,y,.385)));add('insulation','Belt',bar([(0,y+.0245,.375),(0,y+.0245,.364)],(1,0,0),(0,1,0),.003,.002))
    for i,z in enumerate((.70,.755)):
        for x in (-.048,-.016,.016,.048):
            y,nn=face(z);nn=nn/np.linalg.norm(nn);c=np.array([x,y,z]);add('insulation','Hardware',along(disc([(0,.0085),(.003,.0085),(.005,.006),(.005,0)],14),nn).moved(c));tip=nn*.021+np.array([0,.0,.010 if (i+x>0) else -.010]);add('insulation','Hardware',tube([c+nn*.003,c+nn*.003+tip*.6,c+nn*.003+tip],.0026,n=8))
    knob(-.030,.835,.017,'Belt',.009);knob(.030,.835,.011,'Interior 1')
    # ---------- lining ----------
    G=np.linspace(-1,1,11);Z=np.linspace(-.50,1.03,58);rail=sheet([at_rail(z,.004+G*np.interp(z,[.24,.42],[.036,.024]),.005+.018*float(ease(.68,.84,z))+.008*float(ease(-.34,-.42,z))+.016*np.sqrt(np.clip(1-G**2,0,1))) for z in Z],(-1,-.3,0),60);add('headliner','Lining',rail.both_sides())
    q=np.linspace(0,1,40);k=np.linspace(0,1,15);xe=lambda z:float(at_rail(z,np.array([.031]),np.array([.012]))[0,0]);rows=[]
    for s in q:
        z0=-.465+s*.735;w=xe(z0);x=k*w;z=-.465+s*(.752-.30*x*x);rows.append(np.stack([x,top_y(x,z)-.006-.020*np.minimum(1,(1-(2*s-1)**10)*(1-k**8)),z],1))
    add('headliner','Lining',sheet(rows,(0,-1,0),60).both_sides())
    for x in (.35,-.35):
        z=np.linspace(.115,.255,8);A,B=[np.stack([x+k*.135*O(z),np.array([top_of(abs(x+k*.135),v) for v in z])-.034,z],1) for k in (-1,1)];lip=np.stack([A[-1],(A[-1]+B[-1])/2,B[-1]])+[0,-.004,.007]
        add('headliner','Interior 3',plate(A,B,.013,(0,1,0),6,.005));add('headliner','Hardware',tube(lip+np.array([[-.005,0,0],[0,.0,0],[.005,0,0]]),.004,n=8))
    # ---------- dashboard ----------
    X=np.linspace(-.722,.722,81)
    def section(x):
        z,y=dash_line(x);h=np.exp(-((x-DRIVER[0][0])/.205)**4);c=np.exp(-(x/.135)**4);z=z-.020*h-.018*c;return [(y-.045,z+.275),(y-.002+.010*h,z+.17),(y+.006+.024*h,z+.075),(y+.003+.026*h,z+.022),(y-.004+.024*h,z+.005),(y-.014+.020*h,z),(y-.024+.014*h,z+.004),(y-.030+.010*h,z+.014),(y-.034+.008*h,z+.034),
            (y-.036+.006*h,z+.038),(y-.092,z+.040),(y-.096,z+.036),(y-.097,z+.016),(y-.102,z+.004),(y-.112,z-.002),(y-.135,z),(y-.158,z+.010),(y-.176,z+.034),(y-.184,z+.08),(y-.165,z+.23)]
    end=lambda x,q:[(y,min(z,1.30-.32*float(ease(.56,.70,abs(x))))) for y,z in q]
    R=sweep(X,lambda x:end(x,section(x)));add('dashboard','Interior 3',clear(sheet(R[:,:9],(0,1,-.4),50)));add('dashboard','Paint 3',clear(sheet(R[:,8:12],(0,0,-1),40)));add('dashboard','Interior 2',clear(sheet(R[:,11:],(0,-.5,-.6),50)))
    add('dashboard','Interior 3',cowl(X,R[:,:4]))
    for j,d in ((4,.0012),(13,.0012)):q=R[2:-2,j]+[0,.0006,-.0012];add('dashboard','Cage',tube(q,.0009,n=6))
    s,frame=screen((.35,.751,1.012),.150,.0375,np.radians(22),(0,0,1,1/3));add('dashboard','Dashboard',s);add('dashboard','Interior 1',frame);add('dashboard','Interior 1',box_mesh((.35,.700,1.03),(.055,.026,.020),.008))
    s,frame=screen((0,.722,.952),.098,.049,np.radians(18),(0,1/3,1,1));add('dashboard','Dashboard',s);add('dashboard','Interior 1',frame);add('dashboard','Interior 1',box_mesh((0,.690,.985),(.050,.024,.022),.008))
    for x in (-.640,-.165,.165,.640):
        z,y=dash_line(x);h=np.exp(-((x-DRIVER[0][0])/.205)**4);c=np.exp(-(x/.135)**4);ring,vanes=vent((x,y-.0635,z-.020*h-.018*c+.036),(0,.05,-1));add('dashboard','Hardware',ring);add('dashboard','Interior 1',vanes)
    # Before the passenger a bar to hold on to; switches between the vents of the driver.
    z,y=dash_line(.35);grab=smoothed([(-.545,y-.066,z+.030),(-.525,y-.064,z-.012),(-.40,y-.062,z-.022),(-.28,y-.064,z-.012),(-.260,y-.066,z+.030)],30);add('dashboard','Hardware',tube(grab,.008))
    for i,x in enumerate((.245,.285,.415,.455)):
        c=np.array([x,y-.064,z+.0140])
        for m_,g in switch(('IGN','FAN','LT','HOT')[i],c,(0,.05,-1),(-1,0,0),(0,1,.05),('Belt','Interior 1','Interior 1','Interior 1')[i],.0056,.0125,.0040):add('dashboard',m_,g)
    # The column in its shroud, with the paddles' box.
    add('dashboard','Interior 1',loft(np.array([np.array([.35,COLUMN[1]+.3694*v,COLUMN[2]-.9293*v])+np.stack([q[:,0],q[:,1]*.9293,q[:,1]*.3694],1) for v,(w_,h_) in ((-.06,(.050,.042)),(.02,(.050,.042)),(.09,(.042,.036)),(.150,(.034,.030)),(.158,(.028,.024))) for q in [round_box(w_,h_,.02)]]),angle=50))
    # ---------- seats ----------
    drv,pas=Seat(*DRIVER),Seat(*PASSENGER)
    for seat,part,plain,trimmed in ((drv,'driver_seat','carbon','sport'),(pas,'seats','shells','leather')):
        shell,ring=seat.shell();add(part,'Paint 3',shell);add(part,'Interior 1',join([ring,seat.frame()]))
        middle,wing=seat.pads(True);thin=seat.pads(False);add(part+'?'+trimmed,'Interior 3',middle);add(part+'?'+trimmed,'Interior 2',wing)
        if part=='driver_seat':add(part+'?'+plain,'Interior 3',thin[0]);add(part+'?'+plain,'Interior 2',thin[1])
        web,metal=seat.belts();to=('harness','harness') if part=='driver_seat' else (part,part);add(to[0],'Belt',web);add(to[1],'Hardware',metal)
        # Over the back through the slots to the bar of the cage, and from the hips to the floor.
        x0=seat.hip[0];H=seat.hip+seat.up*SLOT[1]-seat.out*seat.depth(SLOT[1]);w=[];iron=[]
        for k in (1,-1):
            x=x0+k*SLOT[0];w.append(bar(smoothed([H+[k*SLOT[0],.004,.045],H+[k*SLOT[0],0,-.005],[x,(H[1]+.665)/2-.004,(H[2]+HOOP)/2],[x,.676,HOOP+.004],[x,.672,HOOP-.020]],16),(1,0,0),(0,1,0),.046,.0028,.1));iron.append(bar([(x,.671,HOOP+.03),(x,.671,HOOP-.018)],(1,0,0),(0,1,0),.050,.006))
            a=seat.lift(np.array([seat.back(0)-.075]),np.array([k*.72]),np.array([.045]))[0];w.append(bar([a,a+(np.array([x0+k*.215,.125,seat.hip[2]-.06])-a)*.96],(0,.4,1),(1,.2,0),.046,.0028,.1));iron.append(along(disc([(0,.016),(.008,.016),(.012,.009),(.020,.009),(.020,0)],16),(0,1,0)).moved((x0+k*.215,.106,seat.hip[2]-.06)))
        add(to[0],'Belt',join(w));add(to[1],'Hardware',join(iron))
    # ---------- floor ----------
    for x,w,a,b in ((.35,.195,.62,1.03),(-.35,.195,.62,.97)):z=np.linspace(a,b,6);add('mats','Floormat',clear(plate(np.stack([x-w*O(z),.106*O(z),z],1),np.stack([x+w*O(z),.106*O(z),z],1),.010,(0,1,0),2,.004)))
    add('mats','Hardware',join([plate([(.35-.16,.112,.94),(.35-.16,.112,1.06)],[(.35+.12,.112,.94),(.35+.12,.112,1.06)],.003,(0,1,0))]+[bar([(.35-.15,.1142,z),(.35+.11,.1142,z)],(0,0,1),(0,1,0),.006,.0022) for z in np.linspace(.955,1.045,7)]))
    y,n=.225,np.array([0,.80,-.60]);u=np.array([0,.60,.80]);e=np.array([1.,0,0]);foot=np.array([-.305,.238,1.058]);add('mats','Hardware',join([plate([foot-e*.14-u*.055,foot-e*.14+u*.055],[foot+e*.14-u*.055,foot+e*.14+u*.055],.004,n)]+[bar([foot-e*.128+u*k+n*.003,foot+e*.128+u*k+n*.003],u,n,.006,.0024) for k in np.linspace(-.040,.040,5)]))
    # Pedals that stand on the floor: throttle and, for the left foot, the brake. Their shaft reaches to the balance bar.
    metal=[plate([(.20,.108,1.17),(.20,.108,1.275)],[(.475,.108,1.17),(.475,.108,1.275)],.010,(0,1,0),2,.002),tube([(.205,.140,1.235),(.35,.140,1.235),(.470,.140,1.235)],.010)]+[bar([(x,.110,1.235),(x,.152,1.235)],(0,0,1),(1,0,0),.036,.008) for x in (.205,.35,.466)]
    n=np.array([0,.36,-.93]);u=np.array([0,.93,.36]);pads=[]
    for x,w,h,y in ((.255,.030,.075,.205),(.435,.040,.045,.225)):
        c=np.array([x,y,1.166]);metal.append(tube(smoothed([(x,.140,1.235),(x,y-.02,1.212),(x,y+.01,1.180)],12),.009,.014));pads.append(plate([c-e*w-u*h,c-e*w+u*h],[c+e*w-u*h,c+e*w+u*h],.007,n,2,.002))
        for k in np.linspace(-.78,.78,7 if h>.06 else 5):pads.append(bar([c-e*w*.82+u*h*k+n*.005,c+e*w*.82+u*h*k+n*.005],u,n,.005,.004))
    add('pedal_box','Interior 1',join(metal));add('pedal_box','Hardware',join(pads))
    # The extinguisher lies beside the console before the passenger's seat, the fuel cell behind the seats under the carpet.
    c=np.array([-.158,.172,.800]);Z_=(0,0,1);add('extinguisher','Belt',along(disc([(-.135,0),(-.135,.030),(-.125,.050),(-.110,.056),(.090,.056),(.110,.048),(.122,.026),(.122,0)],36),Z_).moved(c));add('extinguisher','Hardware',join([along(disc([(k-.011,.0565),(k-.011,.0585),(k+.011,.0585),(k+.011,.0565)],36),Z_).moved(c+[0,0,0]) for k in (-.06,.06)]+[along(disc([(.120,.018),(.152,.018),(.152,0)],20),Z_).moved(c)]));add('extinguisher','Interior 1',join([box_mesh(c+[0,-.055,k],(.050,.012,.020),.004) for k in (-.06,.06)]+[box_mesh(c+[0,.010,.148],(.010,.007,.012),.004)]))
    add('fuel_tank','Paint 2',box_mesh((0,.25,-.34),(.43,.15,.10),.02));add('fuel_tank','Alloy',join([along(disc([(0,.080),(.006,.080),(.006,.055),(.010,.055),(.010,0)],36),(0,1,0)).moved((-.25,.40,-.345)),along(disc([(0,.045),(.020,.045),(.020,0)],28),(0,1,0)).moved((.24,.40,-.345))]))
    card=[];door_card(lambda p,m_,g:card.append((p,m_,g)));out.extend(card);out.extend((p.replace('.l','.r'),m_,g.mirrored()) for p,m_,g in card)
    # ---------- what the rear screen shows while everything is closed ----------
    E=[]
    def cover(x,y,z):
        x=np.abs(x);v=both(both(.055-np.abs(y-.655),.125-np.abs(x-.200)+.25*(y-.655),.02),.235-np.abs(z+.93),.02);return v
    E.append(skin(cover,(0,.55,-1.25),(.42,.75,-.62),.012,True).both_sides());runners=[tube(smoothed([(x*.45,.735,z),(x*.60,.760,z),(x,.705,z)]),.020) for z in (-.76,-.93,-1.10) for x in (.19,-.19)];E+=runners
    add('#dummy','Alloy',join(E));add('#dummy','Paint 3',skin(box((0,.735,-.93),(.090,.045,.24),.035),(-.12,.66,-1.2),(.12,.80,-.66),.010,False))
    gear=skin(lambda x,y,z:any_(.03,box((0,.42,-1.55),(.155,.15,.34),.05),box((0,.42,-1.84),(.20,.115,.05),.03))(x,y,z)+.004*np.cos(z*150)*(np.abs(x)<.2),(0,.2,-1.95),(.3,.62,-1.15),.012).both_sides();add('#dummy','Alloy',gear)
    floor_=np.linspace(-1.95,-.86,8);add('#dummy','Liner',plate(np.stack([-.55*O(floor_),.52*O(floor_),floor_],1),np.stack([.55*O(floor_),.52*O(floor_),floor_],1),.004,(0,1,0),2))
    return out
def top_of(x,z):return float(top_y(x,z))
def shoulder(z,d=.042):
    """A point under the shoulder of the cabin, d inside: where a tube of the cage runs."""
    return at_rail(z,np.array([.004]),np.array([d]))[0]
def smoothed(p,n=24):
    """A round curve through a few points."""
    p=np.array(p,float);q=np.concatenate([[2*p[0]-p[1]],p,[2*p[-1]-p[-2]]]);s=np.linspace(0,len(p)-1,n);i=np.minimum(s.astype(int),len(p)-2);f=(s-i)[:,None];a,b,c,d=q[i],q[i+1],q[i+2],q[i+3];return .5*(2*b+(c-a)*f+(2*a-5*b+4*c-d)*f*f+(3*b-a-3*c+d)*f**3)
def column():
    """[(material, Mesh)] of the wheel, in the frame of the column. The hands hold it at (+-.155,.25,.004)."""
    a=np.linspace(0,2*np.pi,97)[:-1];e=2/3.2;c,s=np.cos(a),np.sin(a);x=.157*np.sign(c)*np.abs(c)**e;z=.118*np.sign(s)*np.abs(s)**e+.004;P=np.stack([x,.25+0*x,z],1);P=np.concatenate([P,P[:1]])
    ring=[];T=np.gradient(np.concatenate([P[-3:-1],P,P[1:3]]),axis=0)[2:-2];T/=np.linalg.norm(T,axis=1)[:,None];U=np.array([0,1.,0]);V=np.cross(T,U);b=np.arange(16)*2*np.pi/16
    rim_=smooth(*tubed(P[:-1],V[:-1],U,.0165,.0145,b),80);grip,rest=split(rim_,lambda x,y,z:.074-np.abs(z-.004)-.0*(x));out=[('Interior 3',grip),('Paint 3',rest)]
    solid=any_(.02,box((0,.243,.004),(.055,.012,.038),.010),*[box((k*.095,.246,.010),(.055,.007,.0225),.006) for k in (1,-1)],box((0,.246,-.055),(.014,.006,.05),.005));hub=skin(solid,(-.17,.21,-.14),(.17,.28,.08),.005,False);out.append(('Paint 3',hub))
    for k in (1,-1):
        for dx,dz,name,cap in ((.071,.0235,'PIT','Belt'),(.0915,.0235,'N','Interior 1'),(.071,.0035,'LIM','Interior 1'),(.0915,.0035,'RAD','Interior 1')) if k>0 else ((.071,.0235,'MAP','Interior 1'),(.0915,.0235,'OK','Interior 1'),(.071,.0035,'LT','Interior 1'),(.0915,.0035,'WIP','Interior 1')):
            out+=switch(name,(k*dx,.2532,dz),(0,1,0),(-1,0,0),(0,0,1),cap,.0043,.0092,.0029)
        # A dial with a mark on it: traction control left, brakes right.
        ys=np.linspace(.24,.27,301);face_at=lambda x,z:float(ys[solid(x+0*ys,ys,z+0*ys)<0][-1])
        at=lambda p:along(lathe(p[::-1],28),(0,1,0)).moved((k*.033,.2548,-.017));out+=[('Interior 1',at([(0,.0078),(.0060,.0070),(.0068,.0060),(.0068,0)])),('Hardware',at([(0,.0098),(.0012,.0098),(.0017,.0090),(.0017,.0078)])),
            ('Button',bar([(k*.033,.2618,-.0165),(k*.033,.2618,-.0112)],(1,0,0),(0,1,0),.0010,.0006)),('Button|print',label('TC' if k>0 else 'ABS',(k*.033,face_at(k*.033,-.0020)+.0003,-.0020),(-1,0,0),(0,0,1),.0029))]
        # The fork that carries the pin of a shift paddle.
        for z in (-.0065,.0305):out.append(('Hardware',bar([(k*.034,PIVOT[1],z),(k*(PIVOT[0]+.006),PIVOT[1],z)],(0,1,0),(0,0,1),.011,.004)))
    out.append(('Interior 1',skin(box((0,.206,.012),(.040,.028,.024),.008),(-.05,.17,-.02),(.05,.24,.05),.005,False)))      # the box with the switches of the paddles
    out.append(('Badge',along(lathe([(.004,0),(.004,.013),(.002,.016),(0,.016)],32),(0,1,0)).moved((0,.255,.010))));out.append(('Interior 1',along(lathe([(.245,0),(.245,.020),(.05,.022),(0,.030)],24),(0,1,0))))
    return out
# The shift paddles hang behind the wheel on pins along its z axis and turn a little towards the driver. The curled fingers reach 58 mm behind the rim, so the blades stand 66 mm behind it.
PIVOT=(.056,.184,.012)
def paddle(k):
    """[(material, Mesh)] of the left (k 1) or right (k -1) paddle, from its pin. Pulled, its outer edge comes 5 mm towards the driver."""
    x=np.concatenate([np.linspace(0,.066,12),.066+.012*np.sin(np.linspace(0,np.pi/2,8)[1:])]);w=ease(.004,.050,x);end=np.sqrt(np.clip(1-((x-.066).clip(0)/.0125)**2,0,1));mid=.0+.001*w
    low,high=mid-(.0105+.0265*w)*end,mid+(.0105+.0315*w)*end;y=.0015*np.sin(np.pi*w);A,B=np.stack([k*x,y,low],1),np.stack([k*x,y,high],1)
    blade=plate(A,B,.0030,(0,1,0),6,.0010);blade=blade if (blade.N[blade.P[:,1]>y.max()*.5+.001,1].mean()>0) else blade.turned()
    hub=along(lathe([(.0165,0),(.0165,.0052),(-.0165,.0052),(-.0165,0)],24),(0,0,1));pin=along(lathe([(.0222,0),(.0222,.0034),(.0205,.0042),(-.0205,.0042),(-.0222,.0034),(-.0222,0)],20),(0,0,1))
    c=np.array([k*.040,.0033,.003]);signs=[bar([c-[.007,0,0],c+[.007,0,0]],(0,0,1),(0,1,0),.0028,.0006)]+([bar([c-[0,0,.007],c+[0,0,.007]],(1,0,0),(0,1,0),.0028,.0006)] if k<0 else [])
    return [('Paint 3',join([blade,hub])),('Hardware',pin),('Button|print',join(signs))]
def tubed(P,V,U,r,h,b):
    R=P[:,None]+V[:,None]*np.cos(b)[None,:,None]*r+U*np.sin(b)[None,:,None]*h;m,n=R.shape[:2];i=np.arange(m)[:,None];j=np.arange(n);a_,b_=(i*n+j).ravel(),(i*n+(j+1)%n).ravel();c,d=(((i+1)%m)*n+j).ravel(),(((i+1)%m)*n+(j+1)%n).ravel();F=np.concatenate([np.stack([a_,b_,c],1),np.stack([b_,d,c],1)]);Q=R.reshape(-1,3)
    v=np.einsum('ij,ij->i',Q[F[:,0]],np.cross(Q[F[:,1]],Q[F[:,2]])).sum();return Q,(F if v>0 else F[:,[0,2,1]])
