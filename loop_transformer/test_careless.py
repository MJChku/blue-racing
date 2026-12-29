"""A car that was put together carelessly: what its slack screws and loose parts do on the road, and that a careful car notices nothing of it."""
import math,sys,unittest
from pathlib import Path
import numpy as np
import assembly as A,engine as E
from parts import holding as H
from engine import pack
from rig import Rig,car_with
from slack import BOOK,IDLE,TIGHTNESS,SEALED,ROW,NAMES
DOOR=A.PARTS['door.l']['fasteners']                    # two bolts of the lower hinge, two of the upper one, two of the striker
STRAP,LATCH=(A.PARTS[k+'.l']['fasteners'] for k in('door_strap','door_latch'))      # two screws of the strap's box and its bolt in the pillar; three screws of the latch
def without(ids):
    car=A.Assembly()
    for i in ids:car.screws[i]=[0.,0.,0.,-1.]
    car.cache=car.watched=None;return car
def part(rig,name):
    """There, loose, how far it has moved (m) and turned (rad) in the axes of the car."""
    p=rig.world.car_held(rig.i)[1][ROW[name]];return p[0]>.5,p[1]>.5,p[2:5],p[5:8]
class Careful(unittest.TestCase):
    def test_nothing_to_do(self):
        car=A.Assembly();self.assertEqual(car.slack(),[]);self.assertEqual(car.seals(),[]);before={k:list(v) for k,v in car.screws.items()}
        r=Rig(car);z=r.drive(10.);self.assertEqual(r.off,{});self.assertLess(max(1-car.screws[i][1]/v[1] for i,v in before.items()),.03)       # new faces flatten a little, no more
        s=car.spec();self.assertEqual(s['seal_n'],[0.]);self.assertEqual(car.cam_share('l'),1.);self.assertEqual(car.gripped(),1.)
        self.assertEqual((z['oil_lost'],z['gear_oil_lost'],z['gears_scuffed']),(0.,0.,0.));self.assertEqual(z['brake_fluid_lost'],[0.]*4)
    def test_every_row_has_a_place(self):
        """Every screw that the engine has no joint for is in one row, and the clamp of a full row holds its seal."""
        self.assertEqual(sum(map(len,TIGHTNESS.values())),sum(not s['joint'] or s['joint'].split('.')[0] in IDLE for s in A.SCREWS.values()))
        for k,q in SEALED.items():
            p={0:5.5e5,1:3e3,2:1.2e5,3:4e5,8:3e3}.get(q['fluid'],100e5);clamp=sum(A.CLAMP[i] for i in TIGHTNESS[k])*(math.tau if k[0]=='coolant_pipes' else 1.)
            self.assertGreater(clamp,p*(q['area']+q['factor']*q['contact']),k)
    def test_standing_still(self):
        """In the garage nothing moves and nothing loosens, however long the car stands."""
        car=A.Assembly();r=Rig(car,0.);before={k:list(v) for k,v in car.screws.items()};r.drive(20.,0.,0.,0);self.assertEqual(r.off,{});self.assertLess(max(1-car.screws[i][1]/v[1] for i,v in before.items()),.03)
class Doors(unittest.TestCase):
    def test_no_screws(self):
        """The bend that pushes it out lets it fall out of its opening until the check strap holds it; the other bend keeps it in. Without the screw of the strap nothing holds it: it is gone."""
        r=Rig(without(DOOR+STRAP[2:]),35.);r.drive(2.,.5,steer=.1);self.assertFalse(part(r,'door.l')[0])
        r=Rig(without(DOOR),35.);r.drive(2.,.5,steer=.1);_,loose,moved,_=part(r,'door.l');self.assertTrue(loose);self.assertGreater(np.linalg.norm(moved),.1)
        r=Rig(without(DOOR),25.);r.drive(2.,.5,steer=-.1);self.assertLess(np.linalg.norm(part(r,'door.l')[2]),.03)      # at 35 m/s the car slides after 1.3 s, and then the suction on door and glass (280 N) beats their inertia
    def test_no_striker(self):
        """It swings on its hinges, away from the bend, and stays on the car."""
        r=Rig(without(DOOR[4:]),35.);r.drive(4.,.5,steer=.1);there,_,moved,turned=part(r,'door.l');self.assertTrue(there);self.assertGreater(abs(turned[1]),.05);self.assertLess(np.hypot(turned[0],turned[2]),.02)
    def test_the_picture(self):
        """The page gets the door where the engine has it, with all that moves along: the same motion of space brings the door's middle to its place. A car in order sends nothing."""
        car=without(DOOR[4:]);r=Rig(car,35.);r.drive(4.,.5,steer=.1);seen=car.out_of_place(r.world,r.i);self.assertEqual(seen['door.l:striker'],0)
        group,x=next((k.split('|'),v) for k,v in seen.items() if 'door.l' in k.split('|'));self.assertIn('mirror.l',group)
        q=np.array(x[3:]);w=math.sqrt(1-q@q)
        box=np.array(BOOK.box['door.l'][1]);at=box+2*np.cross(q,np.cross(q,box)+w*box)+x[:3]-box;np.testing.assert_allclose(at,part(r,'door.l')[2],atol=.002)
        r=Rig(A.Assembly(),35.);r.drive(2.,.5,steer=.1);self.assertEqual(r.car.out_of_place(r.world,r.i),{})
    def test_one_hinge(self):
        """One hinge and the latch still carry it: it sags by the play of its pins."""
        r=Rig(without(DOOR[2:4]),35.);r.drive(4.,.5,steer=.1);there,_,moved,_=part(r,'door.l');self.assertTrue(there);self.assertLess(np.linalg.norm(moved),.01);self.assertEqual(r.off,{})
    def test_forces_reach_the_road(self):
        """A door that hangs down to the road drags on it: with the same pedal the car is slower."""
        slow,fast=Rig(without(DOOR),35.),Rig(A.Assembly(),35.);a,b=(np.linalg.norm(x.drive(6.,.3,steer=.1)['velocity']) for x in (slow,fast));self.assertLess(a,b-.1)
class Strike(unittest.TestCase):
    def test_bolts_of_the_wing(self):
        """The same strike against the rail at 120 km/h and 25 degrees, with the bolts of the wing at several clamps.

        What to expect: wing, endplates and flap, m = 7.9 kg, sit on their two posts with four M8 bolts of 20.4 kN each; dry faces with friction .15 hold 4 x 20.4 kN x .15 / m = 158 g.
        The height of the wing's middle over the faces does not change that: it presses one edge harder by what it takes from the other, and the sum of the clamps stays.
        The strike gives the wing about 50 g at its peak and more than 20 g for 40 ms. So at full clamp nothing slides: what moves is the give of the metal.
        At 30 % the faces hold 47 g, as much as the peak: a block may slide by nothing or by millimetres (.02 mm with friction .2, .3 with .15, 7 with .12), and nothing is claimed here.
        At 10 % (16 g) and 5 % (8 g) a block without bolts would slide 34 cm and more, so the faces slide until the shanks meet the wall of their holes (.2 mm of room all round), and there the shanks hold the wing.
        How far its middle gets then: that room, and the lean that the room of two bolts allows over the 57 mm between them, at the wing and once more at the foot of the post, on the lever from the post's middle to the wing's."""
        from parts.holding import HOLE,DRY
        course=Path(__file__).resolve().parents[1]/'loop_benchmark'
        if str(course) not in sys.path:sys.path.insert(0,str(course))
        import wall
        own=A.PARTS['wing']['fasteners'];bolts=[f for p in ('wing','wing_post.l','wing_post.r') for f in A.PARTS[p]['fasteners']];mass=sum(A.PARTS[p]['mass'] for p in ('wing','endplate.l','endplate.r','gurney'));way={}
        for share in (1.,.1,.05):
            car=A.Assembly()
            for f in bolts:car.screws[f]=A.seated(A.SCREWS[f],share*A.CLAMP[f])
            car.cache=car.watched=None;w=E.World(wall.road(25));i=w.car_add(pack(car.spec()),s=wall.START,speed=120/3.6);after=0;pace=[];seen=[]
            for n,x in car.installed_joints().items():k,_,q=n.partition('.');w.car_joint(i,E.JOINTS[k].start+int(q),x)
            car.board(w,i)
            for _ in range(1800):
                w.car_input(i,[0.,0.,0.]);w.world_step(.002);after+=bool(after) or any(r[1]==-1 for r in w.world_events())
                if after:a=w.car_state(i);pace.append(np.array(a['velocity'])+np.cross(a['angular_velocity'],[0.,1.,-2.1]));p=w.car_held(i)[1];seen.append(p[ROW['wing']][2:5]-p[ROW['wing_post.l']][2:5])
                if after>300:break
            self.assertGreater(after,300);self.assertEqual(w.car_held(i)[1][ROW['wing']][0],1.);way[share]=np.linalg.norm(seen,axis=1).max()
            holds=share*sum(A.CLAMP[f] for f in own)*DRY/mass;peak=np.linalg.norm(np.diff(pace,axis=0)[:,[0,2]],axis=1).max()/.002      # the premise: far over the strike, or far under it
            self.assertTrue(holds>2*peak if share==1. else holds<.5*peak,(share,holds,peak))
        room=lambda f:HOLE[int(A.SCREWS[f]['diameter'])];apart=lambda F:max(math.dist(A.SCREWS[a]['pos'],A.SCREWS[b]['pos']) for a in F for b in F)
        near=[f for f in own if f.startswith('wing.l')];foot=A.PARTS['wing_post.l']['fasteners'];lever=math.dist(BOOK.box['wing'][1][1:],BOOK.box['wing_post.l'][1][1:])      # seen from the side
        most=room(near[0])+lever*(2*room(near[0])/apart(near)+2*room(foot[0])/apart(foot))
        self.assertLess(way[1.],.0006,way)
        for share in (.1,.05):self.assertGreater(way[share],.95*room(near[0]),way);self.assertLess(way[share],most,way)
class Caps(unittest.TestCase):
    """The bolts of the main bearings and of the rods under the running engine."""
    def test_loads(self):
        """What pulls at a cap is what the law of the bearing says of it at full charge, and that is gas pressure on the piston, shared by two bearings and leaning by 45 degrees."""
        car=A.Assembly();r,_=car.bearings(8.,[1.9e5]*5);gas=100e5*math.pi/4*.086**2;push={(NAMES[int(p[0])],int(p[2])):p for p in H.PUSHES}
        self.assertAlmostEqual(r['rod1']['peak_down'][0]/gas,1.,delta=.05);sig=H.SIGNAL
        for n in range(1,6):
            q=push[f'main_cap.{n}',sig['saddle']][H.AT['hold_push']['force']];down=np.linalg.norm(q)*100e5;side=np.linalg.norm(push[f'main_cap.{n}',sig['lean']][H.AT['hold_push']['force']])*100e5;b=r[f'main{n}']
            self.assertTrue(.75<down/b['peak_down'][0]<1.35,(n,down,b['peak_down'][0]));self.assertTrue(.75<side/b['peak_side'][0]<1.35,(n,side,b['peak_side'][0]));self.assertTrue(.8<down/(gas/2*math.sqrt(.5))<1.4)
    def wear(self,share,kind='main_cap',seconds=6.):
        ids=[i for i,s in A.SCREWS.items() if s['part'].startswith(kind)];car=A.Assembly(seed=5)
        for i in ids:car.screws[i]=A.seated(A.SCREWS[i],share*A.CLAMP[i])
        car.cache=car.watched=None;r=Rig(car,60.);used=lambda:max(r.world.car_held(0)[0][H.SPOT[i],3] for i in ids);r.drive(3.,1.,gear=5);a=used();z=r.drive(seconds,1.,gear=5);self.assertGreater(z['engine_health'],.99);return (used()-a)/seconds,r
    def test_life(self):
        """As prescribed they last well over 10,000 km with the pedal down (at 65 m/s); at half the clamp the joint opens to the side and they tire ten times as fast."""
        good,_=self.wear(1.);half,_=self.wear(.5);rods,_=self.wear(1.,'rod_cap');km=lambda rate:65/rate/1000
        self.assertGreater(km(good),5e4);self.assertGreater(km(rods),2e4);self.assertGreater(half,4*good);self.assertLess(half,40*good)
    def test_slack(self):
        """At a third they work in their register, the crankshaft stays in its bearings; at a twentieth the clamp is gone in seconds and the bolts tire hundreds of times as fast."""
        good,_=self.wear(1.);third,r=self.wear(1/3);self.assertTrue(any(part(r,f'main_cap.{n}')[1] for n in range(1,6)))
        for i in ('crankshaft',*(f'main_cap.{n}' for n in range(1,6))):self.assertLess(np.linalg.norm(part(r,i)[2][:2]),2e-4,i)
        poor,r=self.wear(.05);self.assertGreater(poor,100*good);self.assertLess(np.linalg.norm(part(r,'crankshaft')[2][:2]),1e-3);self.assertTrue(part(r,'thrust_washer.r')[0])
class HeldByOthers(unittest.TestCase):
    """Parts without screws of their own are loose when nothing is left that clamps them."""
    # Which part, and what clamps it on a real car.
    CLAMPED={**{f'arb_{e}':[f'arb_clamp.{c}' for c in q] for e,q in (('front',('fl','fr')),('rear',('rl','rr')))},'crankshaft':[f'main_cap.{n}' for n in range(1,6)],'main_shell.2u':[f'main_cap.{n}' for n in range(1,6)],
        'con_rod.3':['rod_cap.3'],'rod_shell.3u':['rod_cap.3'],'head.l':['head_bolts.l'],'head_gasket.l':['head_bolts.l'],'cam_intake.r':[f'cam_cap_intake.r{n}' for n in range(1,6)],'tappet.2i1':[f'cam_cap_intake.r{n}' for n in range(1,6)],
        'cam_exhaust.l':[f'cam_cap_exhaust.l{n}' for n in range(1,6)],'cam_cover_gasket.l':['cam_cover.l'],'sump_gasket':['sump'],'header_gasket.r':['header.r'],'intake_gasket.l':['intake_manifold'],'water_pump_gasket':['water_pump'],
        'timing_cover_gasket':['timing_cover'],'timing_chain':['timing_cover','chain_tensioner','chain_guide'],'diff':['diff_carrier','gear_cover'],'diff_plates':['diff_carrier']}
    def loose(self,out):
        r=Rig(without(out));r.world.world_step(.002);return {NAMES[n] for n in np.flatnonzero(r.world.car_held(r.i)[1][:,1]>.5).tolist()}
    def test_clamps_forgotten(self):
        self.assertEqual(self.loose([]),set())
        for p,by in self.CLAMPED.items():
            ids=[f for q in by for f in A.PARTS[q]['fasteners'] if A.SCREWS[f]['onto']!=q]
            some=[f for f in ids if A.SCREWS[f]['part'] in by[:len(by)//2]] if len(by)>1 else ids[::2]
            with self.subTest(p):
                self.assertIn(p,self.loose(ids))
                if p[:9]!='rod_shell':self.assertNotIn(p,self.loose(some))      # the rest still holds it; a rod cap on one screw slips
    def test_nobody_is_left_out(self):
        """Every part has a screw, or one that clamps it, or a fit of its own. Only liquids and the filter in the fuel hose have none of these."""
        from slack import FITS,FIXED,ROOT,kind_of
        rest={kind_of(i) for i in A.PARTS if not H.hosts(i) and kind_of(i) not in FITS and i not in FIXED and i not in ROOT}
        self.assertEqual(rest-{kind_of(i) for i in self.CLAMPED},{'spring','bump_stop','thrust_washer','shim','drain_washer','engine_oil_type','gear_oil_type','fuel_filter'})
    def test_a_bar_without_clamps_hangs_on_its_links(self):
        r=Rig(without([f for c in ('fl','fr') for f in A.PARTS[f'arb_clamp.{c}']['fasteners']]));r.drive(4.);p=r.world.car_held(r.i)[1][ROW['arb_front']];self.assertEqual(p[0],1.);self.assertGreater(-p[3],.005);self.assertIn('arb_front',r.car.poses)
    def test_a_perch_without_its_ring_stays_on_its_thread(self):
        r=Rig(without(['perch.fl.ring']));r.drive(4.);self.assertEqual(r.off,{});self.assertFalse(r.car.poses)
    def test_a_lost_spring_springs_no_more(self):
        from arena import SPEC
        car=A.Assembly();r=Rig(car);car.tear('spring.fl');r.world.car_adjust(r.i,pack(car.spec()));flat=r.drive(3.,.2)['travel'][0];whole=Rig(A.Assembly()).drive(3.,.2)['travel'][0];self.assertGreater(abs(flat-whole),.02)
class LeftBehind(unittest.TestCase):
    def test_it_lies_where_it_fell(self):
        """A door that nothing holds is on the road in the first second with its strap, named as what it is; once it has come to rest it stays there while the car goes on over hill and dale.
        The latch, a small box that drops 20 cm inside the opening, may come to lie on the sill and ride along for a while: it is on the road or loose in the car, and no longer where it belongs."""
        import tempfile;from pathlib import Path;from arena import Room,Journal;from look import look
        with tempfile.TemporaryDirectory() as t:
            room=Room(True,Journal(Path(t)/'t.db'),'Dry');a=room.join('T','a'*40,False,assembly=without(DOOR+STRAP+LATCH));room.place(a);room.laps=2;room.run='racing';at=[];still=0;ends=None
            while room.t<30 and (ends is None or room.t<ends):
                room.step();fell={x['id']:x for x in room.debris() if 'id' in x};names={i for i in fell if ':' not in i}
                if room.t>1:
                    self.assertEqual(names-{'door_latch.l'},{'door.l','door_strap.l'})      # a hinge leaf or the striker, whose bolts are out as well, may roll out with them
                    if 'door_latch.l' not in names:h=room.world.car_held(a.car)[1][ROW['door_latch.l']];self.assertTrue(h[1]>.5 and np.linalg.norm(h[2:5])>.05)
                if 'door.l' not in fell:continue
                at.append(fell['door.l']['pos'])
                if ends is None:      # at rest: within 2 mm for half a second. From then on it is watched for four seconds
                    still=still+1 if len(at)>1 and math.dist(at[-1],at[-2])<1e-4 else 0
                    if still>=20:ends=room.t+4;at=at[-1:]
            self.assertIsNotNone(ends,'it never comes to rest')
            gone={'door.l:upper hinge','door.l:lower hinge','door_strap.l:arm'}      # the page takes them off the car too; the striker falls on the road or into the cabin
            self.assertEqual({i for i,x in a.public()['moved'].items() if x==0}-{'door.l:striker'},gone);self.assertTrue({'door.l','door_strap.l'}<=set(look(a.assembly,True)[1]['off']))
            self.assertGreater(math.dist(a.public()['pose'][:3],at[-1]),100);self.assertLess(np.ptp(at,0).max(),.02)      # and it does not creep downhill
    def test_a_forgotten_wing_slides_off_in_the_first_bend(self):
        """Its bolts were never put in: it lies on its posts by its weight. In the first bend the driver takes more than 1 g sideways, and dry faces that only lie on each other hold less (friction .5 at most):
        it slides. Then it either falls off at once or lodges against the tail, some 9 cm on, until a later bend shakes it free; where that is depends on the line of the driver. With all bolts tight it stays."""
        import tempfile;from pathlib import Path;from arena import Room,Journal
        for out in (True,False):
            with tempfile.TemporaryDirectory() as t:
                room=Room(True,Journal(Path(t)/'t.db'),'Dry');a=room.join('T','a'*40,False,assembly=without(A.PARTS['wing']['fasteners'] if out else []));room.place(a);room.laps=2;room.run='racing';start=a.s
                while room.t<25 and a.s-start<200:room.step()
                self.assertGreaterEqual(a.s-start,200);off=[x.get('id') for x in room.debris()];p=room.world.car_held(a.car)[1][ROW['wing']]
                if not out:self.assertEqual(off,[]);self.assertLess(np.linalg.norm(p[2:5]),.001)
                elif off:self.assertEqual(off,['wing'])      # with its endplates and flap on it
                else:self.assertGreater(np.linalg.norm(p[2:5]),.05)
class ComesLoose(unittest.TestCase):
    def test_the_less_torque_the_sooner(self):
        """Cam caps that are only touched to the head lose their screws; at a tenth they hold for the half minute, and at full torque nothing turns."""
        left=[]
        for x in (.03,.10,1.):
            car=car_with(lambda s:s['part'].startswith('cam_cap'),x);r=Rig(car);start={i:v[0] for i,v in car.screws.items()};r.drive(20.);left.append(max(start[i]-v[0] for i,v in car.screws.items()))
        self.assertGreater(left[0],1.);self.assertLess(left[2],.02);self.assertLess(left[1],left[0])
    def test_slack_wheel_nuts(self):
        """In fast bends the rim beats the friction of its nuts and creeps round its clearance: not at full torque, a little at a tenth, and at a twentieth the nuts run off."""
        way,back=[],[]
        for x in (1.,.10,.05):
            car=car_with(lambda s:s['part']=='rim.fl' and s['joint']=='wheel.0',x);ids=[i for i,s in A.SCREWS.items() if s['joint']=='wheel.0' and s['part']=='rim.fl'];r=Rig(car,45.);start=[car.screws[i][0] for i in ids]
            for k in range(20 if x<.1 else 8):r.drive(1.,.5,gear=4,steer=.15*(-1)**k)
            way.append(r.world.car_joints(r.i)[A.JOINTS.index('wheel.0'),1]);back.append(max(a-car.screws[i][0] for a,i in zip(start,ids)))
        self.assertEqual(way[0],0.);self.assertGreater(way[1],1e-4);self.assertLess(max(back[:2]),.02);self.assertGreater(back[2],.4)      # .1 turns after 8 s, .8 after 20 and 6 after 32: the looser, the faster
    def test_a_slack_sprocket_slips(self):
        car=car_with(lambda s:s['part']=='cam_sprocket_intake.l',.02);r=Rig(car);r.drive(10.,.9);self.assertNotEqual(part(r,'cam_sprocket_intake.l')[1],False)
    def test_harmless(self):
        """A tenth of the torque is enough for a while where nothing pulls: trim, computers, drain plugs."""
        car=car_with(lambda s:s['part'] in ('ecu','speaker.l','abs_unit','yaw_sensor') or 'drain' in s['id'],.10);r=Rig(car);r.drive(20.);self.assertEqual(r.off,{});self.assertEqual(car.oil_litres(),8.)
    def test_falls_on_the_road(self):
        """What comes off is a body of the world where it was on the car, and the car is lighter by it."""
        car=car_with(lambda s:s['part']=='boost_pipe_hot.l',0.)
        for i in A.PARTS['boost_pipe_hot.l']['fasteners']:car.screws[i]=[0.,0.,0.,-1.]
        car.cache=car.watched=None;r=Rig(car);r.drive(5.);self.assertIn('boost_pipe_hot.l',r.off);self.assertFalse(car.on['boost_pipe_hot.l'])
        rows=[x for x in r.world.world_loose() if x[1]>=E.PART_ROW];self.assertTrue(rows);self.assertIn(ROW['boost_pipe_hot.l'],[int(x[1])-E.PART_ROW for x in rows])
class Runs(unittest.TestCase):
    def test_oil_filter(self):
        r=Rig(car_with(lambda s:s['part']=='oil_filter',.05));z=r.drive(20.,.9);self.assertGreater(z['oil_lost'],1.);z=r.drive(60.,.9)
        self.assertGreater(z['oil_lost'],7.);self.assertLess(z['oil_pressure'],1e5);self.assertEqual(z['engine_health'],0.);self.assertEqual(max(z['bearing_worn']),1.)
        r=Rig(car_with(lambda s:s['part']=='oil_filter',.30));self.assertEqual(r.drive(20.,.9)['oil_lost'],0.)
    def test_brakes(self):
        slack=car_with(lambda s:s['name'].startswith('Banjo') and s['part'].endswith(('fl','fr')),.02);good,z=Rig(A.Assembly()).drive(1.,0.,1.),Rig(slack).drive(1.,0.,1.)
        self.assertLess(z['brake_pressure'][0],.5*good['brake_pressure'][0]);self.assertGreater(z['brake_pressure'][2],.5*good['brake_pressure'][2]);self.assertGreater(z['brake_fluid_lost'][0],0.)
    def test_coolant(self):
        z=Rig(car_with(lambda s:s['part']=='coolant_pipes',.002)).drive(120.,.7);self.assertLess(z['coolant_remaining'],4.);self.assertGreater(z['coolant_temp'],115.)
    def test_head_without_bolts(self):
        # The gas lifts the head at the first shot. That bank pulls no more, and coolant and oil run out through the gap under it.
        ids=A.PARTS['head_bolts.l']['fasteners'];good=Rig(A.Assembly());r=Rig(without(ids));lift=[];pull=[]
        for _ in range(100):
            a,b=good.drive(.1,.9,gear=5),r.drive(.1,.9,gear=5);lift.append(np.linalg.norm(part(r,'head.l')[2]));pull.append((a['engine_torque'],b['engine_torque']))
        a,b=np.array(pull)[5:40].clip(0).mean(0);self.assertLess(b,.65*a);self.assertGreater(max(lift[:5]),2e-4)
        self.assertLess(abs(r.world.car_state(r.i)['yaw']),.02)               # what lifts the head presses as hard on the pistons: nothing pushes the car aside
        z=r.drive(50.,.9,gear=5);self.assertEqual(z['coolant_remaining'],0.);self.assertGreater(z['oil_lost'],4.);self.assertEqual(r.world.car_state(r.i)['engine_health'],0.)
    def test_gearbox(self):
        car=A.Assembly();s=car.spec();s['seal_n']=[1.];s['seals'][:7]=[8.,0.,1.,0.,1.,0.,1.2e-4];w=E.World();i=w.car_add(pack(s),speed=40.)
        w.car_input(i,[0.,.9,0.,3,0.,0.,0.,0.]);w.world_step(60.);z=w.car_state(i);self.assertGreater(z['gear_oil_lost'],1.9);self.assertGreater(z['gears_scuffed'],.05)
    def test_adjust_keeps_the_motion(self):
        r=Rig(A.Assembly());a=r.drive(2.);s=A.Assembly().spec();s['clutch_torque']=[0.];s['mass']=[900.];r.world.car_adjust(r.i,s);b=r.world.car_state(r.i)
        for k in ('position','velocity','angular_velocity','quaternion','rpm','coolant_temp'):self.assertEqual(a[k],b[k],k)
        self.assertGreater(r.drive(1.)['rpm'],b['rpm'])       # the engine spins up, nothing drives
class Heard(unittest.TestCase):
    """What a person notices of loose parts comes from the engine, and a whole car sends nothing."""
    def felt(self,out,seconds=6.):
        import tempfile;from pathlib import Path;from arena import Room,Journal
        car=A.Assembly()
        for i in out:car.screws[i][:]=[0.,0.,0.,1.]
        with tempfile.TemporaryDirectory() as t:
            room=Room(True,Journal(Path(t)/'t.db'),'Dry');a=room.join('T','a'*40,False,assembly=car);room.place(a);room.laps=2;room.run='racing'
            while room.t<seconds:room.step()
            return a.feel_data()['feel'],list(a.events)
    def test_a_pad_without_its_pin_rattles(self):
        f,said=self.felt(['pad_inner.fl.pin']);self.assertEqual(said,[]);self.assertEqual(len(f['knocks']),1)
        left,up,ahead,watts,rate,kg=f['knocks'][0];self.assertGreater(left,.5);self.assertGreater(ahead,1.);self.assertGreater(watts,1e-3);self.assertGreater(rate,1.);self.assertLess(kg,1.)
    def test_a_whole_car_is_quiet(self):
        f,_=self.felt([]);self.assertEqual(f['knocks'],[]);self.assertTrue(all(0<x<8 for x in f['seat']),f)
class Links(unittest.TestCase):
    def test_a_loose_tube_unscrews(self):
        car=car_with(lambda s:s['part']=='upper_front.fl' and 'lock' in s['id'],.003);was=car.set['length_upper_front.fl'];r=Rig(car);n=0
        while car.on['upper_front.fl'] and n<200:r.work({'link_in.2':(3000.,.05,0.,0.,0.,3000.)},4.);n+=1
        self.assertFalse(car.on['upper_front.fl']);self.assertEqual(car.joint('link_in.2'),[0.,0.,0.,0.]);self.assertEqual(car.joint('link_out.2'),[0.,0.,0.,0.]);self.assertTrue(car.crept and was<6)
class Garage(unittest.TestCase):
    def test_what_ran_out_is_missing(self):
        from arena import Car,Room
        a=Car('T',2,'x',False,car_with(lambda s:s['part']=='oil_filter',.05));r=Rig(a.assembly);w=r.world;a.car=r.i;room=Room(True,None);room.world=w
        r.drive(20.,.9);a.refresh(w);lost=a.raw['oil_lost'];self.assertGreater(lost,.5);a.settle(room=room);self.assertAlmostEqual(a.assembly.set['oil_level'],8-lost,places=2)
        a.settle(room=room);self.assertAlmostEqual(a.assembly.set['oil_level'],8-lost,places=2)
        car=A.Assembly(a.assembly.save());car.act(dict(op='service',scope='all'));self.assertEqual(car.set['oil_level'],8);self.assertEqual(car.strayed,{});self.assertEqual(car.inspect()['problems'],[])
    def test_intake(self):
        """An open pipe costs the boost, not the engine."""
        car=without(A.PARTS['boost_pipe_hot.l']['fasteners']);Rig(car).drive(5.);s=car.spec();self.assertEqual(s['boost_max'],[0.]);self.assertEqual(s['engine_health'],[1.])
        z=Rig(car).drive(1.,1.,gear=5);self.assertLess(z['boost'],2e3);self.assertGreater(z['engine_torque'],100.)
if __name__=='__main__':unittest.main()
