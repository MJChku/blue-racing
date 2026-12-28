"""The car on the bench: hands on its screws and parts, on the solver of the drive."""
import ctypes as C,math,shutil,subprocess,tempfile,time,unittest
from pathlib import Path
import numpy as np
import assembly as A,engine as E
from rig import Rig
from slack import SPOT,ROW,NAMES
DOOR=A.PARTS['door.l']['fasteners'];STRAP=A.PARTS['door_strap.l']['fasteners']      # two bolts for each hinge and the striker; two screws of the box in the door, then the bolt in the pillar
class Bench(unittest.TestCase):
    def setUp(self):self.r=Rig(A.Assembly(),0.);self.w=self.r.world;self.w.bench(0,.01)
    def turn(self,i,moment,most=100.):return self.w.screw_torque(0,SPOT[i],moment,most)
    def undo(self,ids):
        for i in ids:self.assertTrue(self.turn(i,-3*A.SCREWS[i]['torque'],200.)[0],i)
    def pose(self,part):p=self.w.car_held(0)[1][ROW[part]];return p[0]>.5,p[1]>.5,p[2:5],p[5:8]
    def test_a_wheel_nut(self):
        """M14x1.5 at 136 N m: it takes less to undo than to tighten, by twice the lead, F P / pi."""
        n='rim.fl.s1';s=A.SCREWS[n];_,x=self.turn(n,1.);self.assertEqual(x['angle'],0.);self.assertAlmostEqual(x['on']-x['back'],x['clamp']*s['pitch']*1e-3/math.pi,places=6)
        self.assertFalse(self.turn(n,-.99*x['back'])[0]);self.assertTrue(self.turn(n,-1.01*x['back'],.5)[0])
        self.turn(n,-2*x['back'],math.pi)
        for want in (40.,90.,x['on']):
            _,y=self.turn(n,want);self.assertAlmostEqual(y['on']/want,1.,places=5)
        self.assertLess(abs(x['on']/s['torque']-1),.18);self.assertAlmostEqual(y['clamp']/x['clamp'],1.,delta=.03)      # the friction of this very screw, 17 % at most; its faces have flattened
        _,z=self.turn(n,900.);self.assertEqual((z['good'],z['clamp']),(0.,0.))      # it breaks
    def test_the_angle_is_that_of_the_wrench(self):
        n='rack.s1';self.undo([n]);self.assertTrue(self.w.screw_set(0,SPOT[n],1.)[0]);_,x=self.turn(n,20.,math.pi);self.assertAlmostEqual(x['angle'],math.pi);self.assertAlmostEqual(x['turns'],1.5)
        _,x=self.turn(n,-60.,math.pi);self.assertAlmostEqual(x['turns'],1.)
    def state(self,i):return dict(zip('turns clamp good used bed done locked rub cross thread borne'.split(),self.w.car_held(0)[0][SPOT[i]].tolist()))
    def test_a_wheel_off_and_on(self):
        """A part that a joint of the engine carries goes off and on like any other, and its joint opens and closes with it."""
        ids=A.PARTS['rim.fl']['fasteners'];j=E.JOINTS['wheel'].start;self.assertFalse(self.w.part_take(0,ROW['rim.fl']));self.undo(ids)
        self.undo(A.PARTS['tyre.fl']['fasteners']);self.assertTrue(self.w.part_take(0,ROW['tyre.fl']))      # it would be left hanging in the air
        self.assertTrue(self.w.part_take(0,ROW['rim.fl']));self.assertFalse(self.pose('rim.fl')[0])
        self.assertTrue(self.w.car_joints(0)[j,2]>0);self.assertEqual(self.w.bench(0,.1),0)
        self.w.part_place(0,ROW['rim.fl']);self.w.part_place(0,ROW['tyre.fl'])
        for i in ids+A.PARTS['tyre.fl']['fasteners']:self.assertTrue(self.w.screw_set(0,SPOT[i],1.)[0]);self.turn(i,A.SCREWS[i]['torque'])
        self.w.bench(0,3.);self.assertEqual(self.w.bench(0,.01),0);self.assertTrue(self.pose('rim.fl')[0]);self.assertFalse(self.pose('rim.fl')[1]);self.assertEqual(self.w.car_joints(0)[j,2],0)
        self.r.car.turned(self.w,0);self.assertGreater(min(self.r.car.screws[i][2]/A.SCREWS[i]['torque'] for i in ids),.95)
    def test_a_crossed_thread(self):
        """M6 that leans by 2 degrees finds its flank, by 6 it catches the next one: it goes in hard, clamps less at the same torque and has spoiled half of its thread. Out again at
        once and set straight it is as good as before."""
        n=A.PARTS['ecu']['fasteners'][0];t=A.SCREWS[n]['torque'];_,ok=self.turn(n,t);self.undo([n])
        def drive(lean,back=False):
            self.assertTrue(self.w.screw_set(0,SPOT[n],.05,lean=math.radians(lean))[0]);_,x=self.turn(n,t,2*math.pi)
            if back:self.undo([n]);return self.state(n)
            _,y=self.turn(n,t,200.);return x['on'],y['clamp'],self.state(n)
        cured=drive(6,True);self.assertEqual(cured['cross'],0.);self.assertGreater(cured['thread'],.85)
        easy,full,s=drive(2);self.assertLess(easy,.05);self.assertAlmostEqual(full/ok['clamp'],1.,delta=.03);self.undo([n])
        hard,less,s=drive(6);self.assertGreater(hard,.2);self.assertLess(less,.95*full);self.assertLess(s['thread'],.6)
    def test_locks_and_oil(self):
        """A nylon ring lasts, a film of adhesive is broken by the first quarter turn. A dry thread takes more torque for its clamp, one with paste less."""
        for kind,lo,hi in (('nyloc',.85,.95),('patch',0.,.01)):
            n=next(i for i,s in A.SCREWS.items() if s['lock']==kind and s['part']!='tub' and not s['joint']);self.turn(n,-1e3,2*math.pi*5);q=self.state(n)['locked'];self.assertTrue(lo<=q<=hi,(kind,q))
        n=A.PARTS['ecu']['fasteners'][1];t=A.SCREWS[n]['torque'];clamp=[]
        for rub in (1.5,1.,.75):
            car=A.Assembly();car.screws[n]=[1.,0.,0.,1.];car.marks[n]=(1.,rub,0.,1.,0.);car.cache=None;self.r=Rig(car,0.);self.w=self.r.world;clamp.append(self.turn(n,t)[1]['clamp'])
        self.assertTrue(.65<clamp[0]/clamp[1]<.75 and 1.2<clamp[2]/clamp[1]<1.35,clamp)
    def test_a_gasket_gives(self):
        """Head bolts one after the other: those that went first are slack at the end of the round, after the second round none is. How finely they are turned does not matter."""
        ids=A.PARTS['head_bolts.l']['fasteners'];seen=[]
        for steps in (1,40):
            car=A.Assembly();car.screws.update({i:[1.,0.,0.,1.] for i in ids});car.cache=None;self.r=Rig(car,0.);self.w=self.r.world
            for round_ in range(2):
                for i in ids:
                    for _ in range(3000):
                        if not self.turn(i,A.SCREWS[i]['torque'],200. if steps==1 else math.pi/4)[0]:break
                seen.append(self.w.car_held(0)[0][[SPOT[i] for i in ids],1]/car.given[[SPOT[i] for i in ids],E.HELD['hold_screw']['want'].start])
        self.assertGreater(self.state(ids[0])['borne'],0.)
        self.undo(ids);self.assertTrue(self.w.part_take(0,ROW['head_gasket.l']));self.assertEqual(self.state(ids[0])['borne'],0.)      # the next gasket is a new one
        self.assertLess(seen[0][0],.9);self.assertGreater(seen[1].min(),.98);np.testing.assert_allclose(seen[0],seen[2],atol=.004)
    def test_the_car_hears_of_it(self):
        """What hands turn on the bench stands in the car afterwards; a screw that is out is not lost."""
        c=self.r.car;n='rack.s1';self.undo([n]);self.assertEqual(c.turned(self.w,0),[n]);self.assertEqual(c.screws[n][:2]+c.screws[n][3:],[0.,0.,1.]);self.assertEqual(c.turned(self.w,0),[])
        self.w.screw_set(0,SPOT[n],1.);self.turn(n,.5*A.SCREWS[n]['torque']);c.turned(self.w,0);self.assertGreater(c.screws[n][2],.4*A.SCREWS[n]['torque']);self.assertEqual(A.Assembly(c.save()).screws[n],c.screws[n])
    def test_a_screwed_part_stays(self):
        self.w.grip(0,0,ROW['door.l'],(300.,0,0),at=A.PARTS['door.l']['pos']);self.assertEqual(self.w.bench(0,.5),0);self.assertFalse(self.pose('door.l')[1])
    def pull(self,part,at,goal,seconds):
        """Two hands move a part to a place: a soft pull, at most 350 N each, and they carry its weight."""
        j=ROW[part];where=np.array(A.PARTS[part]['pos'],float)
        for _ in range(int(seconds*100)):
            _,_,x,q=self.pose(part);q=q/2;s=math.sqrt(max(0,1-q@q));cross=lambda r:r+2*s*np.cross(q,r)+2*np.cross(q,np.cross(q,r))
            for h,a in enumerate(at):
                here=where+x+cross(a-where);was=self.last.get(h,here);self.last[h]=here;f=4000*(a+goal-here)-40000*(here-was)+(0,143,0);self.w.grip(0,h,j,f*min(1,350/np.linalg.norm(f)),at=a)
            self.w.bench(0,.01)
    def test_the_door_comes_off_in_the_hands(self):
        """Two hands take the door out once its screws are gone, its strap holds it back, and with that undone it is free. Let go, it falls to the floor."""
        d=ROW['door.l'];pos=np.array(A.PARTS['door.l']['pos']);at=[pos+(0,.25,.4),pos+(0,.25,-.4)];self.last={}
        self.pull('door.l',at,np.array([.02,0,0]),.2);self.assertLess(np.abs(self.pose('door.l')[2]).max(),1e-3)
        self.undo(DOOR)
        up=np.array([1,A.PARTS['door.l']['explode'][1]/A.PARTS['door.l']['explode'][0],0])      # outwards and a little up: straight across, its glass, which leans inwards, would catch between the pillar and the rear body
        for x in (.02,.05,.1,.2,.4,.6):self.pull('door.l',at,x*up,.8)
        self.assertLess(self.pose('door.l')[2][0],.5);self.assertTrue(self.pose('door_strap.l')[0]);self.undo(STRAP[2:])
        for x in (.4,.6,.8):self.pull('door.l',at,x*up,.8)
        self.assertGreater(self.pose('door.l')[2][0],.6);far,by=self.w.part_way(0,d,(1,0,0),1.)[:2];self.assertTrue(by is None or self.w.car_held(0)[1][by,1]>.5,(far,by))      # nothing is in its way but what fell off with it
        self.w.grip(0,0);self.w.grip(0,1);n=0
        while self.w.bench(0,.5) and n<80:n+=1      # a hinge leaf rattles in its gap longer than the door does
        self.assertLess(n,80);self.assertLess(self.pose('door.l')[2][1],-.05)
    def test_loose_things_come_to_rest_and_cost_nothing(self):
        self.undo(DOOR);n=0
        while self.w.bench(0,.5) and n<60:n+=1
        self.assertLess(n,60);t=time.process_time()
        for _ in range(1000):self.assertEqual(self.w.bench(0,1/60),0)
        self.assertLess(time.process_time()-t,.05)
    def test_take_and_put_back(self):
        """A part goes back to its place, its screws go in and hold it like before. Off by more than the holes allow, no screw goes in."""
        p='ecu';ids=A.PARTS[p]['fasteners'];before=self.w.car_held(0)[0][[SPOT[i] for i in ids],1]
        self.assertFalse(self.w.part_take(0,ROW[p]));self.undo(ids);self.assertTrue(self.w.part_take(0,ROW[p]));self.assertFalse(self.pose(p)[0])
        self.w.part_place(0,ROW[p],(.01,0,0));ok,off,*_=self.w.screw_set(0,SPOT[ids[0]],1.);self.assertFalse(ok);self.assertAlmostEqual(off,.01,places=6)
        self.w.part_take(0,ROW[p]);self.w.part_place(0,ROW[p],(1e-4,.002,0))
        for i in ids:
            ok,_,_,up=self.w.screw_set(0,SPOT[i],1.);self.assertTrue(ok);self.assertGreater(up,1e-3)
        for torque in (1.,1.,.5*A.SCREWS[ids[0]]['torque'],A.SCREWS[ids[0]]['torque'],A.SCREWS[ids[0]]['torque']):      # the screws draw it down
            for i in ids:self.turn(i,torque);self.w.bench(0,.05)
        self.w.bench(0,3.)
        self.assertFalse(self.pose(p)[1]);np.testing.assert_allclose(self.w.car_held(0)[0][[SPOT[i] for i in ids],1],before,rtol=1e-3)      # each screw has its own friction, so also its own clamp
SHOP="""
#include "%s/shop.hpp"
#include <cstdio>
#define SAY(x) if(!(x)){std::printf("line %%d: %%s\\n",__LINE__,#x);bad++;}
extern "C" int shop(World* w,int n,int part,double torque,double* time){
 using phys::Stop;int bad=0;const auto* s=bench::screw(w,0,n);SAY(s && s->holds() && !bench::screw(w,0,bench::screws(w,0)));const int mark=s->mark;
 auto o=bench::turn(w,0,n,.5*phys::resists(*s,1),1);SAY(o.turns==0 && o.why==Stop::reached && s->mark==mark);
 SAY(!bench::take(w,0,part));
 for(int i=0;i<bench::screws(w,0);i++){const auto* q=bench::screw(w,0,i);if(q->part==part)SAY(bench::turn(w,0,i,-1e4,1e3).why==Stop::out);}
 SAY(s->mark>mark && s->good==1 && s->turns==0);SAY(bench::take(w,0,part) && !bench::there(w,0,part) && !bench::take(w,0,part));
 SAY(!bench::bite(w,0,n,.05,0));SAY(bench::put(w,0,part) && !bench::put(w,0,part));SAY(bench::bite(w,0,n,.05,0) && !bench::bite(w,0,n,.05,0));
 o=bench::turn(w,0,n,torque,2);SAY(o.why==Stop::turned && !o.met && o.turns>1.99);
 o=bench::turn(w,0,n,torque,99);SAY(o.why==Stop::reached && o.met && !o.flowed && s->clamp>0);const double clamp=s->clamp;
 bench::turn(w,0,n,-1e4,1);SAY(s->clamp==0);SAY(bench::treat(w,0,n,.75,1) && s->rub==.75);o=bench::turn(w,0,n,torque,99);SAY(o.why==Stop::reached && s->clamp>1.2*clamp);
 o=bench::turn(w,0,n,-1e4,1e3);SAY(o.why==Stop::out);SAY(bench::treat(w,0,n,1,-1) && bench::bite(w,0,n,.05,0));o=bench::turn(w,0,n,50*torque,1e3);SAY(o.why==Stop::broke && s->good==0);
 SAY(!bench::bite(w,0,n,.05,0));SAY(bench::fresh(w,0,n) && bench::bite(w,0,n,.05,0));o=bench::turn(w,0,n,.01*torque,.5,.003);SAY(o.why==Stop::turned && s->clamp==0);
 for(int i=0;i<1000;i++)time[0]+=bench::turn(w,0,n,torque,.01).turns;
 return bad;
}
"""
class Shop(unittest.TestCase):
    def test_other_code_works_on_the_same_screws(self):
        """engine/shop.hpp from outside: undo, take away, put back, start, tighten, oil, break, a new screw."""
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'shop.cpp';out=Path(d)/'shop.so';src.write_text(SHOP%Path(E.__file__).parent);so=Path(E._lib._name)
            subprocess.run([shutil.which('c++') or shutil.which('g++') or shutil.which('clang++'),'-std=c++17','-O2','-shared','-fPIC',str(src),str(so),'-Wl,-rpath,'+str(so.parent),'-o',str(out)],check=True)
            r=Rig(A.Assembly(),0.);n='ecu';i=A.PARTS[n]['fasteners'][0];lib=C.CDLL(str(out));lib.shop.argtypes=[C.c_void_p,C.c_int,C.c_int,C.c_double,C.POINTER(C.c_double)]
            t=time.process_time();self.assertEqual(lib.shop(r.world._w,SPOT[i],ROW[n],A.SCREWS[i]['torque'],C.byref(C.c_double())),0);t=time.process_time()-t;print(f'{t*1e3:.1f} ms');self.assertLess(t,.2)
if __name__=='__main__':unittest.main()
