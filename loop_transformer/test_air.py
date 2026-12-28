"""The air about closed shapes (physics/hull.hpp) and in the gap below them (physics/panel.hpp), against exact and published flows, and what it means for the car."""
import functools,json,math,unittest,pathlib
import numpy as np
import engine
from assembly import Assembly
from parts import air
AHEAD=np.array([0,0,-1.])
def ball(n,m,L=0.):
    """A round nose of radius 1 m far above any ground, with a cylinder of length L and a round end behind it."""
    P=np.zeros((n+1,m+1,3));s=np.linspace(-np.pi/2,L+np.pi/2,n+1);a=np.linspace(0,np.pi/2,m+1)
    for i,x in enumerate(s):
        z=min(max(x-L,-L),0);b=x-L-z;P[i]=np.stack([np.cos(b)*np.cos(a),np.cos(b)*np.sin(a),0*a+z+np.sin(b)],1)
    return P
# The body of Ahmed et al. (SAE 840300) with a square back, 50 mm above moving ground.
L,W,H,R=1.044,.389,.288,.1
def body(n,m,h):
    F,B,E=L/2-R,-L/2+.1,.15;c=math.atan2(H,W);T=np.unique(np.r_[np.linspace(-np.pi/2,-c,m//3+1),np.linspace(-c,c,m//3+1),np.linspace(c,np.pi/2,m//3+1)]);S=np.linspace(-E,F-B+E,n+1);P=np.zeros((n+1,len(T),3));t=np.linspace(0,.8,3201)[1:]
    for i,s in enumerate(S):
        z=min(max(s+B,B),F);b=(s+B-z)/E*np.pi/2
        for j,a in enumerate(T):
            p=np.array([0,h+H/2,z])+np.array([np.cos(b)*np.cos(a),np.cos(b)*np.sin(a),np.sin(b)])*t[:,None];x,y,q=abs(p[:,0]),abs(p[:,1]-h-H/2),p[:,2]
            u=np.maximum(0,q-(L/2-R));v,w=np.maximum(0,x-(W/2-R)),np.maximum(0,y-(H/2-R));ok=(x<=W/2)&(y<=H/2)&(abs(q)<=L/2)&((u==0)|((v*v+u*u<=R*R)&(w*w+u*u<=R*R)));k=np.nonzero(ok)[0];P[i,j]=p[k[-1]] if len(k) else p[0]
    F=-np.cross(P[1:,1:]-P[:-1,:-1],P[:-1,1:]-P[1:,:-1]);o=F/np.maximum(1e-12,np.linalg.norm(F,axis=2))[...,None];part=np.where(o[...,1]<-.5,1,0)
    return engine.hull(P,part,part,np.ones(part.shape),2,H+h,L,h,W/2)
@functools.lru_cache(1)
def plain():return body(45,27,.05)
def ahmed(degrees,h=.05,length=.222):
    """Lift and drag over frontal area with a diffuser at the back."""
    f=engine.skin(plain());t=math.radians(degrees);z=[L/2-.6*R,.25,0,(-L/2+length*math.cos(t))/2,-L/2+length*math.cos(t),-L/2];up=length*math.sin(t)
    rows=[[h,h+up*(k==4),z[k]-z[k+1],W,h+.5*up*(k==4),0,.008,1,0,0] for k in range(5)];s=np.concatenate([np.linspace(z[k],z[k+1],5)[:-1] for k in range(5)]+[z[-1:]])
    q=engine.under(plain());along,aside=(np.interp(s,q[:,0],q[:,k]) for k in(1,2));p=engine.gap(rows,along,aside);flat=sum((1-((a+b)/2)**2)*(c-d) for a,b,c,d in zip(along,along[1:],s,s[1:]))
    return (f[:,8].sum()+(sum(x*r[2] for x,r in zip(p,rows))-flat)*W)/(W*H),(-f[:,9].sum()-(p[-1]+.2)*up*W)/(W*H)
class Shapes(unittest.TestCase):
    def test_ball(self):
        """Exact: 1.5 times the speed of the stream at the widest place, 1+R3/2r3 beside it. The wake left open behind the ball takes up to 3 % of it."""
        r=np.zeros((48,24),int);P=ball(48,24);P[...,1]+=0;i=engine.hull(P,r,r,np.ones(r.shape),1,1,2,.02,.5);v=lambda *p:(engine.stream(i,p)@AHEAD)[2]
        self.assertAlmostEqual(-v(0,1.0001,0),1.5,delta=.05);self.assertAlmostEqual(-v(1.5,.001,0),1+.5/1.5**3,delta=.04)
    def test_round_nose_has_no_drag(self):
        """d'Alembert: the suction round the nose carries what pushes on its middle."""
        P=ball(72,16,5.);c=P[:-1,:-1,2];part=(c<-2.5).astype(int);f=engine.skin(engine.hull(P,part,part,np.ones(part.shape),2,1,7,.02,.5));self.assertLess(abs(f[0][9])/(np.pi/2),.02)
    def test_published_body(self):
        """arXiv 2001.11074, moving ground: lift -.23, -.57, -.86, -1.30 with a diffuser of 0, 5, 10 and 20 degrees. The law gives the trend, but less of it: about two thirds at 10 and 20 degrees."""
        got={d:ahmed(d) for d in(0,5,10,20)};lift=[got[d][0] for d in got];self.assertAlmostEqual(lift[0],-.23,delta=.1);self.assertAlmostEqual(lift[1],-.57,delta=.15);self.assertEqual(lift,sorted(lift,reverse=True))
        self.assertTrue(.55<lift[2]/-.86<1.1 and .55<lift[3]/-1.30<1.1,lift);self.assertAlmostEqual(got[0][1],.246,delta=.04)
    def test_the_same_shape_is_solved_once(self):
        a=air.shape();self.assertEqual(a,air.outline(json.loads((pathlib.Path(air.__file__).parent/'skin.json').read_text())));self.assertNotEqual(a,air.shape(True))
class Car(unittest.TestCase):
    @classmethod
    def setUpClass(c):c.car=Assembly()
    def down(self,car=None,heights=(.058,.058)):r=engine.air_areas((car or self.car).spec(),70.,heights=heights);return r['down'],r['front'],r['drag']
    def test_best_clearance(self):
        """Suction grows as the car sinks, is greatest at two and a half to three centimetres, and falls away when friction fills the gap and the wake pushes back."""
        d=[self.down(heights=(h,h))[0] for h in(.12,.08,.058,.04)];self.assertEqual(d,sorted(d));best=max(self.down(heights=(h,h))[0] for h in(.025,.03));self.assertGreater(best,1.05*d[3])
        low=[self.down(heights=(h,h))[0] for h in(.016,.012,.008,.005)];self.assertEqual(low,sorted(low,reverse=True));self.assertGreater(best,low[0]);self.assertLess(low[-1],.8*best)
    def test_nose_down_moves_the_load_ahead(self):
        a,b=self.down(),self.down(heights=(.04,.07));self.assertGreater(b[0]*b[1],1.2*a[0]*a[1])
    def test_parts_of_the_floor(self):
        """Lower skirts, a diffuser, a splitter and a wing each add downforce."""
        base=self.down()[0]
        for gap,sign in((20,1),(48,-1)):
            a=Assembly()
            for s in 'lr':a.set[f'skirt_gap.{s}']=gap
            self.assertGreater(sign*(self.down(a)[0]-base),.05)
        for part,least in(('diffuser',.15),('wing',.18),('splitter',.02)):
            a=Assembly();a.on[part]=0;self.assertLess(self.down(a)[0],(1-least)*base,part)
    def test_low_tail_loses_downforce(self):
        """A tail near the ground chokes the gap and the wake pushes back: from its best clearance on, near 3 cm, the rear loses downforce all the way down, and nothing jumps."""
        q=.6*80*80;rear=[]
        for low in range(29,7,-1):
            r=engine.air_areas(self.car.spec(),80.,heights=(.06,low/1e3));rear.append(q*r['down']*(1-r['front']))
        self.assertTrue((np.diff(rear)<20).all(),rear);self.assertGreater(np.diff(rear).min(),-900,rear)
    def test_front_stays_loaded_at_speed(self):
        """On its springs both axles gain load with speed, up to 340 km/h: the mean of a second. Slowing down brings the same loads back within 4 %."""
        w=engine.World();i=w.car_add(self.car.spec(),speed=30.);last=np.zeros(2);seen={}
        for j,x in self.car.joints().items():w.car_joint(i,j,x)
        for k in range(4):w.car_joint(i,('shaft',k),[0.]*4)
        w.car_tunnel(i,30.,2.);v=30.
        while v<94:
            w.car_tunnel(i,v,.8,end=v+4);v+=4;w.car_tunnel(i,v,1.);f=np.mean([w.car_tunnel(i,v,.05)['axle_downforce'] for _ in range(20)],0);self.assertTrue((f>last).all(),(v*3.6,f,last));last=seen[v]=f
        while v>82:
            w.car_tunnel(i,v,.8,end=v-4);v-=4;w.car_tunnel(i,v,1.);f=np.mean([w.car_tunnel(i,v,.05)['axle_downforce'] for _ in range(20)],0);self.assertLess(np.abs(f/seen[v]-1).max(),.04,(v*3.6,f,seen[v]))
        self.assertEqual([j for j,x in enumerate(w.car_joint_feedback(i)[engine.JOINTS['aero']]) if x[1]>0],[])
if __name__=='__main__':unittest.main()
