"""A bucket seat: a carbon shell with wings at hip, shoulder and head, padded inside, with slots for the belts. Car space, metres.

`Seat(hip,lean)` stands at the hip joint of who sits in it. Every point of its inside has two numbers: s from the lip of the pan (0) to the top of
the head rest (1), and u from the right edge (-1) to the left one (1).
"""
import numpy as np
from surface import Mesh,join,split,ease
from pieces import loft,plate,bar,lathe,tube,along,unit
X_=np.array([1.,0,0])
# The middle of the shell and the edge of its wings, seen from the side: on the pan (z,y) from the hip; on the back (up,behind) along it.
PAN=[((.440,-.050),(.440,-.040),.200),((.468,-.010),(.455,.018),.212),((.430,.010),(.420,.052),.222),((.300,-.008),(.300,.078),.226),((.150,-.050),(.180,.088),.222),((.020,-.088),(.085,.092),.216)]
BACK=[((.000,.128),(.105,.012),.214),((.120,.150),(.155,.020),.216),((.270,.152),(.270,.040),.222),((.420,.152),(.415,.094),.236),((.540,.150),(.540,.056),.246),((.640,.148),(.632,.092),.226),((.715,.144),(.705,.110),.176),((.800,.140),(.790,.074),.160),((.870,.140),(.850,.092),.146),((.900,.156),(.880,.140),.118)]
def spline(p,s):
    """Catmull-Rom through p at the places k/(n-1)."""
    p=np.asarray(p,float);n=len(p);q=np.concatenate([[2*p[0]-p[1]],p,[2*p[-1]-p[-2]]]);s=np.clip(np.asarray(s,float),0,1)*(n-1);i=np.minimum(s.astype(int),n-2);f=(s-i)[...,None];a,b,c,d=q[i],q[i+1],q[i+2],q[i+3]
    return .5*(2*b+(c-a)*f+(2*a-5*b+4*c-d)*f*f+(3*b-a-3*c+d)*f**3)
class Seat:
    def __init__(self,hip,lean):
        self.hip=np.array(hip,float);s,c=np.sin(lean),np.cos(lean);self.up=np.array([0,c,-s]);self.out=np.array([0,s,c]);rows=[]
        for m,e,w in PAN:rows.append([m[1],m[0],e[1],e[0],w])
        for m,e,w in BACK:rows.append([m[0]*c-m[1]*s,-m[0]*s-m[1]*c,e[0]*c-e[1]*s,-e[0]*s-e[1]*c,w])
        rows=np.array(rows);k=np.r_[0,np.cumsum(np.hypot(*np.diff(rows[:,:2],axis=0).T))];fine=np.linspace(0,1,400);line=spline(rows,fine);l=np.r_[0,np.cumsum(np.hypot(*np.diff(line[:,:2],axis=0).T))];self.length=l[-1];self.line=line;self.l=l/l[-1]
        self.knots=np.interp(np.linspace(0,1,len(rows)),fine,self.l)
    def back(self,a):
        """s at the height a up the back."""
        return float(np.interp(a,[m[0] for m,_,_ in BACK],self.knots[len(PAN):]))
    def at(self,s,u):
        s,u=np.broadcast_arrays(np.asarray(s,float),np.asarray(u,float));v=np.stack([np.interp(s,self.l,self.line[:,k]) for k in range(5)],-1);q=np.abs(u);t=np.clip((q-.62)/.38,0,1);w=v[...,4];r=.055
        x=np.sign(u)*(np.minimum(q/.62,1)*(w-r)+r*np.sin(t*np.pi/2));g=(1-np.cos(t*np.pi/2))*.55+.45*t**1.6;b=.012*(1-np.minimum(q/.62,1)**2)        # the middle is a little hollow
        y=v[...,0]+(v[...,2]-v[...,0])*g;z=v[...,1]+(v[...,3]-v[...,1])*g;P=np.stack([x,y,z],-1)+self.hip;return P
    def normal(self,s,u,e=2e-3):
        a,b=self.at(np.clip(s+e,0,1),u)-self.at(np.clip(s-e,0,1),u),self.at(s,np.clip(u+e,-1,1))-self.at(s,np.clip(u-e,-1,1));return unit(np.cross(b,a))        # towards who sits there
    def lift(self,s,u,d):return self.at(s,u)+self.normal(s,u)*np.asarray(d)[...,None]
    def shell(self,m=56,n=33,t=.011):
        s,u=np.meshgrid(np.linspace(0,1,m),np.sin(np.linspace(-1,1,n)*np.pi/2)*.25+np.linspace(-1,1,n)*.75,indexing='ij');A=self.at(s,u);B=A-self.normal(s,u)*t;edge=A[:,[0,-1]]*.5+B[:,[0,-1]]*.5;w=unit(A[:,[0,-1]]-A[:,[2,-3]])*t*.45;edge=edge+w
        m=loft(np.concatenate([A,edge[:,1:],B[:,::-1],edge[:,:1]],1),angle=50);out=[]
        def slots(x,y,z):
            P=np.stack([x,y,z],-1)-self.hip;a=P@self.up;return np.maximum(np.abs(a-SLOT[1])-.017,np.abs(np.abs(P[...,0])-SLOT[0])-.032)
        m=split(m,slots)[0]
        for k in (1,-1):
            a=np.linspace(0,2*np.pi,33)[:-1];p=np.stack([k*SLOT[0]+.036*np.sign(np.cos(a))*np.abs(np.cos(a))**.4,SLOT[1]+.021*np.sign(np.sin(a))*np.abs(np.sin(a))**.4],1)
            for d in (.002,-.013):
                q=self.hip+X_*p[:,:1]+self.up*p[:,1:]-self.out*(self.depth(p[:,1])-d)[:,None];out.append(tube(np.concatenate([q,q[:1]]),.0045,n=8))
        return m,join(out)
    def depth(self,a):return np.interp(a,[m[0] for m,_,_ in BACK],[m[1] for m,_,_ in BACK])-.0
    def pad(self,s0,s1,u0,u1,T,channels=0,m=22,n=18):
        """A cushion on a patch of the inside, T thick, sewn in `channels` channels across."""
        a,b=np.meshgrid(np.linspace(-1,1,max(m,channels*7+1)),np.linspace(-1,1,n),indexing='ij');a=np.sign(a)*np.abs(a)**.8;b=np.sign(b)*np.abs(b)**.7;h=T*np.sqrt(np.maximum((1-np.abs(a)**8)*(1-np.abs(b)**8),0))
        if channels:h=h*(1-.24*np.exp(-((np.abs((((a+1)/2*channels)%1)-.5)-.5)/.085)**2)*(np.abs(a)<.97)*np.clip((1-np.abs(b))/.12,0,1))
        s=s0+(s1-s0)*(a+1)/2;u=u0+(u1-u0)*(b+1)/2;return facing(loft(self.lift(s,u,h-.001),closed=False,angle=75),self.normal(np.array([(s0+s1)/2]),np.array([(u0+u1)/2]))[0])
    def pads(self,full):
        """(middle, wings): the cushions, on the wings only in a trimmed seat."""
        b=self.back;T=.043;mid=[self.pad(.035,b(.03)-.075,-.60,.60,T,6),self.pad(b(.075),b(.37),-.60,.60,T,6),self.pad(b(.385),b(.578),-.60,.60,T-.004,3),self.pad(b(.735),b(.865),-.60,.60,.034,0)];side=[]
        for k in (1,-1):
            side+=[self.pad(.105,b(.0)-.03,*sorted((k*.68,k*.97)),.020 if full else .010,0,24,10),self.pad(b(.115),b(.385),*sorted((k*.68,k*.97)),.020 if full else .010,0,20,10),self.pad(b(.455),b(.625),*sorted((k*.68,k*.97)),.018 if full else .010,0,16,10)]
            if full:side.append(self.pad(b(.745),b(.855),*sorted((k*.66,k*.96)),.014,0,12,9))
        return join(mid),join(side)
    def frame(self,floor=.100):
        """Two plates from the shell down to rails on the floor."""
        out=[];x0,y0,z0=self.hip
        for k in (1,-1):
            x=x0+k*.190;out.append(loft(np.stack([[(x+d,y0-.020,z0+.33),(x+d,y0-.028,z0-.03),(x+d,floor+.030,z0-.10),(x+d,floor+.016,z0-.12),(x+d,floor+.016,z0+.38),(x+d,floor+.030,z0+.37)] for d in (-.003,.003)]),angle=20))
            out.append(bar([(x,floor+.008,z0-.14),(x,floor+.008,z0+.40)],(1,0,0),(0,1,0),.044,.016,.15))
        return join(out)
    def strap(self,points,width=.046,raise_=.050):
        """A belt that lies on the cushions along (s,u) points."""
        q=spline(points,np.linspace(0,1,26));s,u=q[:,0],q[:,1];n=self.normal(s,u*.6);C=self.at(s,u*.0)+0;P=self.at(s,u);C=P+n*raise_;d=np.gradient(C,axis=0);return bar(C,np.cross(unit(d),n),n,width,.0028,.1)
    def belts(self):
        """(webbing, metal): six belts that lie open on the seat, closed by their buckle."""
        b=self.back;buckle=.60*b(.0);web=[];q=SLOT[0]/(.226-.055)*.62
        for k in (1,-1):web+=[self.strap([(b(SLOT[1]-.004),k*q),(b(.45),k*.30),(b(.24),k*.22),(b(.05)-.03,k*.13),(buckle+.03,k*.05)]),self.strap([(b(.0)-.075,k*.72),(b(.0)-.09,k*.45),(buckle+.012,k*.10)],raise_=.045)]
        web.append(self.strap([(buckle-.02,.03),(.20,.03),(.06,.03)],.040));P=self.lift(np.array([buckle]),np.array([0.]),np.array([.056]))[0];n=self.normal(np.array([buckle]),np.array([0.]))[0]
        disc=along(lathe([(-.010,0),(-.010,.030),(.004,.032),(.008,.027),(.008,.012),(.012,.010),(.012,0)],32),n).moved(P);tongues=[]
        for a in np.radians((60,120,180,0,270)):v=np.cross(n,X_);d=X_*np.cos(a)-v*np.sin(a);tongues.append(bar([P+d*.026,P+d*.058],np.cross(d,n),n,.030,.004))
        return join(web),join([disc,*tongues])
SLOT=(.088,.640)          # belt slots: from the middle, and up the back
def facing(m,d):return m if (m.N@np.asarray(d,float)).mean()>0 else m.turned()
