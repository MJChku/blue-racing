"""A saved world goes on as if nothing had happened, and what each tyre reports about its grip is what moves the car."""
import hashlib,math,subprocess,sys,tempfile,unittest
from pathlib import Path
import numpy as np
import engine
from arena import Assembly,TRACK,spot
from assembly import PARTS
from circuit import LENGTH
from engine import STATE,World,pack

def car(**adjust):
    a=Assembly();a.set.update(adjust);a.cache=None
    return pack(a.spec()),{spot(k):x for k,x in a.installed_joints().items()},a

def scene():
    """Three cars on the real road in the rain. The first meets the rail and loses a wheel, the second follows it, the third has another setup."""
    w=World(TRACK);w.world_air(8.,101000.,.8)
    for n,(at,side,speed) in enumerate(((3000.,0.,50.),(2975.,1.,50.),(2940.,-1.,45.))):
        spec,joints,a=car(**({} if n<2 else dict(fuel=30,map_boost=.9)))
        if n==1:
            for s in PARTS['door.l']['fasteners']:a.screws[s]=[0.,0.,0.,-1.]         # a door that only its latch and strap hold
        i=w.car_add(spec,at,side,speed)
        for j,x in joints.items():w.car_joint(i,j,x)
        a.board(w,i)
    for n in range(30):drive(w,n)
    w.car_joint(0,('wheel',1),[0.]*4)
    for n in range(30,120):drive(w,n)
    return w

def drive(w,n):
    """What the drivers do at tick n of 50 ms, from nothing but the clock and the cars."""
    for i in range(3):
        s=w.car_state(i);steer=(-.25 if i==0 and 5<n<25 else -.03*s['y']-.6*s['yaw'])+.02*math.sin(.7*n+i)
        w.car_input(i,[steer,.5+.4*math.sin(.13*n+i),.6 if n%90>70 else 0.,0,*[.0004*(n%200>100)]*4])
    w.world_step(.05)

def after(w,seconds=60):
    """A fingerprint of everything that can be read, once a second."""
    h=hashlib.sha256()
    for n in range(120,120+round(seconds*20)):
        drive(w,n)
        if n%20==0:
            for i in range(3):h.update(pack(w.car_state(i),STATE).tobytes()+w.car_joints(i).tobytes()+w.car_uprights(i).tobytes()+w.car_grip(i).tobytes()+w.car_tread_marks(i).tobytes()+b''.join(x.tobytes() for x in w.car_held(i))+w.car_ties(i).tobytes())
            h.update(repr((w.world_events(),w.world_loose())).encode())
    return h.hexdigest()

class Saved(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.world=scene();cls.data=cls.world.world_save()
    def test_goes_on_exactly(self):
        """60 s after loading in a new process every bit is as in the run without a break."""
        self.assertTrue(self.world.world_loose());self.assertGreater(sum(self.world.car_state(0)['damage']),0.)
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/'world';file.write_bytes(self.data)
            other=subprocess.Popen([sys.executable,__file__,'--after',str(file)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,cwd=Path(__file__).parent)
            straight=after(self.world.world_copy());out,err=other.communicate()
        self.assertEqual(other.returncode,0,err);self.assertEqual(out.strip(),straight)
        again=World(TRACK);again.world_load(self.data);self.assertEqual(after(again,2),after(self.world.world_copy(),2))
    def test_loose_parts_are_kept(self):
        """The door without its bolts has moved, and a loaded world has every screw and part where it was."""
        w=World(TRACK);w.world_load(self.data);self.assertTrue((w.car_held(1)[1][:,1]>0).any())
        for i in range(3):
            for x,y in zip(w.car_held(i),self.world.car_held(i)):np.testing.assert_array_equal(x,y)
    def test_refuses(self):
        """A file of another version, another engine or another road, a damaged one and one that is none: refused, and the world is as before."""
        w=World(TRACK);i=w.car_add(car()[0],500.,0.,30.);before=w.car_state(i);head=bytearray(self.data)
        def changed(at):d=bytearray(head);d[at]^=1;return bytes(d)
        for data,why in ((changed(8),'version'),(changed(14),'version'),(changed(30),'version'),(changed(len(head)//2),'damaged'),(self.data[:-9],'damaged'),(self.data[:20],'not a saved'),(b'x'*500,'not a saved')):
            with self.assertRaisesRegex(ValueError,why):w.world_load(data)
        with self.assertRaisesRegex(ValueError,'another road'):World().world_load(self.data)
        self.assertEqual(w.car_state(i),before)
        w.world_load(changed(30),exact=False);self.assertEqual(w.car_state(2),self.world.car_state(2))
    def test_empty_world(self):
        w=World();w.world_step(.1);q=World();q.world_load(w.world_save());self.assertGreaterEqual(q.car_add(car()[0]),0)

class Grip(unittest.TestCase):
    def test_peak(self):
        """The greatest force of the contact against a search over all of its states."""
        source=r'''#include "../physics/rubber.hpp"
#include <cstdio>
int main(){for(double m:{0.,.5,.8,1.1,1.2}){double best=0;for(int i=0;i<=200000;i++)best=std::max(best,phys::traction_at_fraction(1.2,m,i/2e5).force);printf("%.9f %.9f\n",best,phys::traction_peak(1.2,m));}}'''
        with tempfile.TemporaryDirectory(dir=Path(engine.__file__).parent/'.cache') as tmp:
            f=Path(tmp)/'t.cpp';f.write_text(source.replace('../physics',str(Path(engine.__file__).parents[1]/'physics')))
            subprocess.run(['c++','-std=c++17',str(f),'-o',str(Path(tmp)/'t')],check=True)
            for row in subprocess.check_output([str(Path(tmp)/'t')],text=True).split('\n')[:5]:
                a,b=map(float,row.split());self.assertAlmostEqual(a,b,7)
    def test_carries_the_car(self):
        """On a level circle the loads are weight and downforce, the forces to the left turn the car, and the share comes near one only where the car slides."""
        import driver;spec,joints,_=car(map_tc=0,map_esc=0);skill=driver.learn(spec,joints);R=100.;share=[]
        for part in (.4,.9,1.1):
            v=math.sqrt(part*skill.lat[0][1]/.985*R);t=driver.Trial(spec,joints,driver.ring(R),v);gear=driver.hand(driver.Driver(skill),t,v)
            while t.t<5:t.go(driver.keep(t,1/R,skill),driver.clip((v-t.v)*.5+.15,0,1),0,gear)
            g=t.w.car_grip(t.i);share.append(g[:2,4].max());s=t.w.car_state(t.i)
            if part<1:
                m=engine.car_measure(spec)['mass'];self.assertAlmostEqual(-g[:,1].sum()/(m*t.v**2/R),1,delta=.04)
                self.assertGreater(g[:,2].sum(),m*9.81);self.assertLess(g[:,2].sum(),m*9.81*1.12)
                np.testing.assert_allclose(g[:,2],s['load'],rtol=1e-12);self.assertTrue((np.hypot(g[:,0],g[:,1])<=g[:,3]).all())
        self.assertLess(share[0],.45);self.assertGreater(share[1],.75);self.assertLess(share[1],.99);self.assertGreater(share[2],.99)

if __name__=='__main__':
    if sys.argv[1:2]==['--after']:
        w=World(TRACK);w.world_load(Path(sys.argv[2]).read_bytes());print(after(w))
    else:unittest.main()
