"""A car that was put together carelessly: what its slack screws do while it drives, and that a careful car notices nothing of it."""
import math,unittest
import assembly as A,engine as E
from engine import pack
from slack import IDLE,TIGHTNESS,SEALED
def car_with(which,share):
    """A standard car with the chosen screws at `share` of their clamp."""
    car=A.Assembly();ids=[i for i,s in A.SCREWS.items() if which(s)];assert ids
    for i in ids:car.screws[i]=A.seated(A.SCREWS[i],share*A.CLAMP[i])
    car.cache=car.watched=None;return car
FULL=dict(rpm=8000.,load=1.,torque=520.,speed=70.,boost=.8e5,ratio=1.63,overall=8.4,oil=5.5e5,line=[60e5,60e5,40e5,40e5],foot=0.,mass=1300.,engine_mass=310.)
def work(car,seconds,step=.2,**k):
    """Let the running car work on its screws. Returns the parts that came off, with the time."""
    off={}
    for n in range(round(seconds/step)):
        for i in car.service(dict(FULL,**k),step):off.setdefault(i,round((n+1)*step,1))
    return off
def world(car,speed=40.):
    w=E.World();i=w.car_add(pack(car.spec()),speed=speed)
    for j,x in car.installed_joints().items():
        n,k=j.split('.');w.car_joint(i,E.JOINTS[n].start+int(k),x)
    return w,i
def drive(w,i,seconds,gas=.6,brake=0.,gear=3):
    w.car_input(i,[0.,gas,brake,gear,0.,0.,0.,0.]);w.world_step(seconds);return w.car_state(i)
class Careful(unittest.TestCase):
    def test_nothing_to_do(self):
        car=A.Assembly();self.assertEqual(car.slack(),[]);self.assertEqual(car.seals(),[]);before={k:list(v) for k,v in car.screws.items()}
        self.assertEqual(work(car,5.),{});self.assertEqual(before,car.screws)
        s=car.spec();self.assertEqual(s['seal_n'],[0.]);self.assertEqual(car.cam_share('l'),1.);self.assertEqual(car.gripped(),1.)
        w,i=world(car);z=drive(w,i,5.);self.assertEqual((z['oil_lost'],z['gear_oil_lost'],z['gears_scuffed']),(0.,0.,0.));self.assertEqual(z['brake_fluid_lost'],[0.]*4)
    def test_every_row_has_a_place(self):
        """Every screw that the engine has no joint for is in one row, and the clamp of a full row holds its seal."""
        self.assertEqual(sum(map(len,TIGHTNESS.values())),sum(not s['joint'] or s['joint'].split('.')[0] in IDLE for s in A.SCREWS.values()))
        for k,q in SEALED.items():
            p={0:5.5e5,1:3e3,2:1.2e5,3:4e5,8:3e3}.get(q['fluid'],100e5);clamp=sum(A.CLAMP[i] for i in TIGHTNESS[k])*(math.tau if k[0]=='coolant_pipes' else 1.)
            self.assertGreater(clamp,p*(q['area']+q['factor']*q['contact']),k)
class Friction(unittest.TestCase):
    row=dict(screws=4,mass=5.,lever=1.,shear=0.,pull_low=0.,pull_high=0.,rate=1.,shake=[100.,0.,0.],shake_rate=[250.,0.,0.],room=1.5e-4,friction=.15,share=.2)
    def test_holds_or_slides(self):
        self.assertEqual(E.slack(clamp=10000.,**self.row)['slide'][0],0.);r=E.slack(clamp=1000.,**self.row)
        self.assertAlmostEqual(r['slide'][0],4*250*100/(2*math.pi*250)**2,places=9);self.assertAlmostEqual(r['bear'][0],125.)
        lifted=E.slack(clamp=1000.,**dict(self.row,pull_high=2000.));self.assertEqual(lifted['faces'][0],0.);self.assertAlmostEqual(lifted['swing'][0],625.-200*0-(250.-.2*125),places=6)
    def test_shake(self):self.assertAlmostEqual(E.shake(.5,.04,.14,6000.),4*.5*.04*(200*math.pi)**2*.04/.14,places=6)
class ComesLoose(unittest.TestCase):
    def test_flywheel(self):
        car=car_with(lambda s:s['part']=='flywheel',.10);self.assertAlmostEqual(car.spec()['clutch_torque'][0],A.Assembly().spec()['clutch_torque'][0])       # the shanks still drive
        off=work(car,1500.,1.);self.assertIn('flywheel',off);self.assertGreater(off['flywheel'],60.);self.assertEqual(car.spec()['clutch_torque'][0],0.);self.assertFalse(car.on['clutch'])
        self.assertEqual(work(car_with(lambda s:s['part']=='flywheel',.49),1500.,1.),{})
    def test_goes_on_without_clamp(self):
        """The clamp is gone after a fraction of a turn. The screw goes on to the last thread."""
        car=car_with(lambda s:s['part']=='crank_pulley',.10);i=A.PARTS['crank_pulley']['fasteners'][0];work(car,10.)
        self.assertEqual(car.screws[i][1],0.);self.assertGreater(car.screws[i][0],10.);self.assertIn('crank_pulley',work(car,1500.,1.));self.assertEqual(car.screws[i][3],-1.)
    def test_valve_gear(self):
        car=car_with(lambda s:s['part'].startswith('cam_cap'),.10);work(car,20.);some=car.cam_share('l');self.assertTrue(0<some<1);work(car,300.);self.assertEqual(car.cam_share('l'),0.)
        late=car_with(lambda s:s['part']=='cam_sprocket_intake.l',.10);work(late,20.);self.assertGreater(late.set['cam_timing_intake.l'],2.)
    def test_plug_blows_out(self):
        car=car_with(lambda s:s['id']=='plug.1.thread',.05);self.assertIn('plug.1',work(car,1500.,1.));self.assertLess(car.spec()['torque_nm'][8],.95*A.Assembly().spec()['torque_nm'][8])
    def test_harmless(self):
        """A tenth of the torque is enough where nothing pulls: trim, computers, drain plugs, small unions."""
        for part in ('ecu','speaker.l','mats','abs_unit','yaw_sensor'):
            car=car_with(lambda s:s['part']==part,.10);self.assertEqual(work(car,300.,1.),{},part)
        car=car_with(lambda s:'drain' in s['id'],.10);self.assertEqual(work(car,300.,1.),{});self.assertEqual(car.oil_litres(),8.)
    def test_chassis_screws(self):
        """With the running state known, a slack joint of the chassis works at the frequency of its place."""
        for env,least in ((None,.0),(dict(FULL),.05)):
            car=car_with(lambda s:s['part']=='rear_clam',.05);car.env=env;row={j:[0.,0.,0.,0.,0.,0.] for j in A.JOINTS};row['aero.12']=[4000.,0.,0.,-100.,500.,4000.];start=car.screws['rear_clam.s1'][0]
            for _ in range(100):car.wear(row,.2)
            turned=start-car.screws['rear_clam.s1'][0]
            if env:self.assertGreater(turned,5*slow)
            slow=turned
    def test_one_mirror_leaves_the_other_alone(self):
        """Both mirrors, and both dive planes of a side, are one joint for the engine. Only the loose one shakes its screws out."""
        for name,loose,tight in (('aero.15','mirror.l','mirror.r'),('aero.15','mirror.r','mirror.l'),('aero.2','canard_upper.l','canard_lower.l')):
            car=car_with(lambda s:s['part']==loose,.10);sum_=lambda p:sum(car.screws[i][1] for i in A.PARTS[p]['fasteners']);before=sum_(loose),sum_(tight)
            for _ in range(60):car.wear({name:(60.,.0004,0,-10.,20.,55.)},1.)
            self.assertLess(sum_(loose),.9*before[0]);self.assertEqual(sum_(tight),before[1])
class Runs(unittest.TestCase):
    def test_oil_filter(self):
        w,i=world(car_with(lambda s:s['part']=='oil_filter',.05));z=drive(w,i,20.,gas=.9);self.assertGreater(z['oil_lost'],2.);z=drive(w,i,60.,gas=.9)
        self.assertGreater(z['oil_lost'],7.);self.assertLess(z['oil_pressure'],1e5);self.assertEqual(z['engine_health'],0.);self.assertEqual(max(z['bearing_worn']),1.)
        w,i=world(car_with(lambda s:s['part']=='oil_filter',.10));z=drive(w,i,30.,gas=.9);self.assertEqual(z['oil_lost'],0.)
    def test_brakes(self):
        good=drive(*world(A.Assembly()),1.,gas=0.,brake=1.);w,i=world(car_with(lambda s:s['name'].startswith('Banjo') and s['part'].endswith(('fl','fr')),.02));z=drive(w,i,1.,gas=0.,brake=1.)
        self.assertLess(z['brake_pressure'][0],.5*good['brake_pressure'][0]);self.assertGreater(z['brake_pressure'][2],.5*good['brake_pressure'][2]);self.assertGreater(z['brake_fluid_lost'][0],0.)
    def test_coolant(self):
        w,i=world(car_with(lambda s:s['part']=='coolant_pipes',.002));z=drive(w,i,120.,gas=.7);self.assertLess(z['coolant_remaining'],4.);self.assertGreater(z['coolant_temp'],115.)
    def test_gearbox(self):
        car=A.Assembly();s=car.spec();s['seal_n']=[1.];s['seals'][:7]=[8.,0.,1.,0.,1.,0.,1.2e-4];w=E.World();i=w.car_add(pack(s),speed=40.)
        z=drive(w,i,60.,gas=.9);self.assertGreater(z['gear_oil_lost'],1.9);self.assertGreater(z['gears_scuffed'],.05)
    def test_flutter(self):
        car=car_with(lambda s:s['part']=='rear_clam',.02);w,i=world(car,75.);drive(w,i,1.,gas=.9,gear=6);w.car_joint_feedback(i);drive(w,i,2.,gas=.9,gear=6);k=E.JOINTS['aero'].start
        loads=w.car_joint_feedback(i);self.assertGreater(loads[k+12][1],1e-4);self.assertGreater(loads[k+12][1],20*loads[k+11][1])
    def test_adjust_keeps_the_motion(self):
        w,i=world(A.Assembly());a=drive(w,i,2.);s=A.Assembly().spec();s['clutch_torque']=[0.];s['mass']=[900.];w.car_adjust(i,s);b=w.car_state(i)
        for k in ('position','velocity','angular_velocity','quaternion','rpm','coolant_temp'):self.assertEqual(a[k],b[k],k)
        c=drive(w,i,1.);self.assertGreater(c['rpm'],b['rpm'])                 # the engine spins up, nothing drives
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
    def test_blows(self):
        """1 kg that slides 0.1 m/s between stops 1 mm apart: 100 blows a second at .2 m/s, .75 of .02 J each."""
        self.assertAlmostEqual(E.blows(1.,.1,.001)[1],100.,places=6);self.assertAlmostEqual(E.blows(1.,.1,.001)[0],1.5,places=6)

class Links(unittest.TestCase):
    def test_a_loose_tube_unscrews(self):
        car=car_with(lambda s:s['part']=='upper_front.fl' and 'lock' in s['id'],.01);row={j:[0.,0.,0.,0.,0.,0.] for j in A.JOINTS};row['link_in.2']=[3000.,.05,0.,0.,0.,3000.];was=car.set['length_upper_front.fl'];n=0
        while car.on['upper_front.fl'] and n<5000:out=car.wear(row,.2);n+=1
        self.assertFalse(car.on['upper_front.fl']);self.assertEqual(out['link_in.2'],[0.,0.,0.,0.]);self.assertEqual(out['link_out.2'],[0.,0.,0.,0.]);self.assertTrue(car.crept and was<6)
class Garage(unittest.TestCase):
    def test_what_ran_out_is_missing(self):
        from arena import Car
        a=Car('T',2,'x',False,car_with(lambda s:s['part']=='oil_filter',.05));w,i=world(a.assembly);a.car=i
        w.car_input(i,[0.,.9,0.,3,0.,0.,0.,0.]);w.world_step(15.);a.refresh(w);lost=a.raw['oil_lost'];self.assertGreater(lost,1.);a.settle(world=w);self.assertAlmostEqual(a.assembly.set['oil_level'],8-lost,places=2)
        a.settle(world=w);self.assertAlmostEqual(a.assembly.set['oil_level'],8-lost,places=2)
        car=A.Assembly(a.assembly.save());car.act(dict(op='service',scope='all'));self.assertEqual(car.set['oil_level'],8);self.assertEqual(car.strayed,{});self.assertEqual(car.inspect()['problems'],[])
    def test_service_after_a_loss(self):
        for which in (lambda s:s['part']=='crank_pulley',lambda s:s['part'].startswith('cam_cap'),lambda s:s['part']=='cam_sprocket_intake.l'):
            car=car_with(which,.10);self.assertTrue(work(car,300.,1.));self.assertTrue(car.inspect()['problems']);car.act(dict(op='service',scope='all'));self.assertEqual(car.inspect()['problems'],[]);self.assertEqual(car.slack(),[])
            self.assertEqual(car.spec(),A.Assembly().spec())
    def test_intake(self):
        """A tenth of the torque holds the intake against the boost. An open pipe costs the boost, not the engine."""
        self.assertEqual(work(car_with(lambda s:s['part'] in ('plenum','throttle_body','blow_off'),.10),300.,1.),{})
        car=car_with(lambda s:s['part']=='boost_pipe_hot.l',0.);work(car,1500.,1.);s=car.spec();self.assertEqual(s['boost_max'],[0.]);self.assertEqual(s['engine_health'],[1.]);self.assertEqual(car.gone_joints(),[])
        w,i=world(car);z=drive(w,i,1.,gas=1.,gear=5);self.assertLess(z['boost'],2e3);self.assertGreater(z['engine_torque'],100.)
    def test_the_engine_hears_of_the_last_loss(self):
        """The only slack part falls off right after an update: no slack row is left, and still the engine has to stop."""
        import tempfile;from pathlib import Path;from arena import Room,Journal,secret
        car=car_with(lambda s:s['part']=='plenum',.02)
        with tempfile.TemporaryDirectory() as tmp:
            room=Room(True,Journal(Path(tmp)/'t.db'),'Dry');a=room.join('T',secret(),False,assembly=car);room.log=lambda *_:None;a.mode='Push';room.place(a);room.laps=2;room.run='racing'
            while room.t<8:room.step()
            for i in A.PARTS['plenum']['fasteners']:a.assembly.screws[i][:]=[.001,0.,0.,1.]
            a.adjusted=room.t+.5;a.noticed=a.noticed or a.assembly.state_of_slack()
            while room.t<14:room.step()
            self.assertFalse(a.assembly.on['plenum']);self.assertEqual(a.assembly.slack(),[]);self.assertEqual(a.joints[A.JOINTS.index('intake.0')] if isinstance(A.JOINTS,list) else a.joints[[*A.JOINTS].index('intake.0')],[0.]*4);self.assertLess(a.raw['engine_torque'],1.)
if __name__=='__main__':unittest.main()
