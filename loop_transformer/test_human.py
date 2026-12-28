"""A person at the wheel, the figures of their drive, and the conversation with the mechanic."""
import json,math,random,shutil,subprocess,tempfile,threading,time,unittest
from pathlib import Path
from arena import Arena,Journal,LENGTH,LINE,HEAD,Room,index,secret
from driver import Driver
from garage import Garage
from human import CAREFUL,HOLD,Pilot
from test_garage_agent import Case,OWNER,OTHER
import garage_agent
from assembly import Assembly
from engine import SPEC
from engine import FEEL,World,unpack
HERE=Path(__file__).resolve().parent

pull=lambda a:0. if a.felt is None else float(a.felt[FEEL['wheel_pull']][0])
class Seat:
    """A room without a clock of its own, in which each tick follows one message from the person."""
    def __init__(self,alone=True,own='a'*40):
        self.tmp=tempfile.TemporaryDirectory();home=Path(self.tmp.name);self.garage=Garage(home/'g');self.arena=Arena(Journal(home/'j.db'),self.garage);self.own=own
        s=self.arena.request(dict(op='practice',owner=own,name='Me',person=True,alone=alone));self.key=s['manager'];self.room,self.a,_=self.arena.session(dict(key=self.key))
        end=time.monotonic()+120
        while not all(c.ready for c in self.room.cars):
            if time.monotonic()>end:raise TimeoutError
            time.sleep(.05)
        self.room.run='racing';self.clock=time.monotonic();self.hands=Driver(self.a.driver.skill,1.);self.hands.seed=1.;self.told=[];self.was=0.
        # The delay of the built-in driver counts the .06 s in which a muscle takes up its force. Here the arms of the engine take that time themselves (arms::muscle in engine/hands.cpp).
        slow=self.hands.delay;self.hands.delay=lambda car:slow(car)-.06
    def close(self):self.arena.shutdown() if hasattr(self.arena,'shutdown') else None;self.tmp.cleanup()
    def tick(self,silent=False,**d):
        self.room.wall=self.clock;self.clock+=.025;self.a.last=self.clock
        if not silent:self.a.pilot.hear(d,self.clock)
        self.room.step();self.told+=self.a.events;self.a.events.clear()
    def drive(self,seconds,until=None,pace=.9,**more):
        """Hands that know the road."""
        end=self.room.t+seconds
        while self.room.t<end and self.a.finish is None and not (until and until()):
            a,d=self.a,self.hands;j=index(a.s+a.v*.1);w,g,b=d.drive(a,d.goal(a)*pace,LINE[j],HEAD[j]);d.sense(a,.025)
            push=max(-1.,min(1.,(150*(w-a.steering)-pull(a))/20-.1*(a.steering-self.was)/.025));self.was=a.steering       # they know the angle, and push the wheel until it is there
            self.tick(**{**dict(steer=push,throttle=g,brake=b,do='take' if not a.pilot.on else None),**more})

class Wheel(unittest.TestCase):
    def seat(self,**o):s=Seat(**o);self.addCleanup(s.close);return s
    def test_a_push_turns_the_wheel_and_the_tyres_turn_it_back(self):
        s=self.seat();s.drive(3);v=s.a.v;self.assertGreater(v,25)
        for _ in range(16):s.tick(steer=.2)
        turned=s.a.steering;self.assertGreater(turned,.01);self.assertLess(pull(s.a),-1.)
        for _ in range(12):s.tick(steer=0.)
        self.assertLess(s.a.steering,turned*.6)
    def rig(self,speed,push,seconds,**spec):
        """A car alone on a plain, and the same push on its wheel all the time. Returns what the hands feel and the angle at the front wheels."""
        car=Assembly();w=World();k=w.car_add({**car.spec(),**spec},0,0,speed)
        for j,x in car.joints().items():w.car_joint(k,j,x)
        w.world_step(.5);w.car_hands(k,(push,.25,0.));w.car_feel(k);w.world_step(seconds);s=w.car_state(k);return unpack(w.car_feel(k),FEEL),s
    def test_the_same_push_turns_less_at_speed_and_without_the_motor(self):
        slow,a=self.rig(25,.12,1.);fast,b=self.rig(50,.12,1.);weak,c=self.rig(25,.12,1.,steer_assist=0.)
        self.assertGreater(a['steering'],1.5*b['steering']);self.assertGreater(a['steering'],1.5*c['steering'])
        for f,s in ((slow,a),(fast,b),(weak,c)):self.assertGreater(s['steering'],0);self.assertLess(f['wheel_pull'],-.5);self.assertAlmostEqual(f['wheel_angle'],12*s['steering'],delta=.15)
    def keys(self,speed,held,after,**spec):
        """A key to the right for `held` seconds on a plain, then none: the angle of the steering wheel in degrees every 25 ms."""
        car=Assembly();w=World();k=w.car_add({**car.spec(),**spec},0,0,speed);out=[]
        for j,x in car.joints().items():w.car_joint(k,j,x)
        w.world_step(.5);w.car_feel(k)
        for n in range(round((held+after)/.025)):
            w.car_hands(k,(1. if n*.025<held-1e-9 else 0.,.25,0.,1.));w.world_step(.025);out.append(math.degrees(w.car_feel(k)[FEEL['wheel_angle']][0]))
        return out
    def test_hands_that_stay_on_the_wheel_bring_it_back_to_the_middle(self):
        """The owner: "the wheels are never straight". At any speed the wheel is straight within .75 s after the key, and stays so."""
        for speed in (8,17,33,55):
            for held in (.1,.4):
                with self.subTest(speed=speed,held=held):
                    a=self.keys(speed,held,2.);n=round(held/.025);self.assertGreater(max(a),1.5);self.assertLess(max(map(abs,a[n+30:])),min(2.5,.5*max(a)))
                    self.assertGreater(min(a),-.5*max(a))
    def test_a_short_tap_is_a_small_correction_at_speed(self):
        """With coarse taps nobody holds a line in a fast bend: a tenth of a second turns the wheel far in a hairpin and a few degrees at 200 km/h."""
        slow,mid,fast=(max(self.keys(v,.1,.3)) for v in (8,33,55))
        self.assertGreater(slow,8);self.assertLess(mid,.95*slow);self.assertLess(fast,.5*mid);self.assertGreater(fast,1.5)
    def test_a_key_held_down_turns_until_the_front_tyres_slide_and_no_further(self):
        """Nobody tells the hands a speed: the angle comes from what the tyres do."""
        slow,mid,fast=(self.keys(v,2.,0.) for v in (17,33,55));last=lambda a:sum(a[-20:])/20
        self.assertGreater(last(slow),1.3*last(mid));self.assertGreater(last(mid),1.1*last(fast));self.assertGreater(last(fast),15);self.assertLess(max(slow),150);self.assertLess(max(fast),75)
        weak=self.keys(33,2.,0.,tyre_grip=[.6*x for x in Assembly().spec()['tyre_grip']]) if 'tyre_grip' in Assembly().spec() else None
        if weak:self.assertLess(last(weak),.9*last(mid))
    def test_the_wheel_stands_where_a_tilted_phone_says(self):
        """An angle, not a push: at 30 and at 200 km/h the wheel follows within .4 s and a few degrees, and level is straight on."""
        for speed in (8,30,55):
            for want in (.15,-.3) if speed>20 else (.3,-2.6):
                with self.subTest(speed=speed,want=want):
                    car=Assembly();w=World();k=w.car_add(car.spec(),0,0,speed)
                    for j,x in car.joints().items():w.car_joint(k,j,x)
                    w.world_step(.5);w.car_feel(k);at=lambda:w.car_feel(k)[FEEL['wheel_angle']][0]
                    for _ in range(16 if abs(want)<1 else 28):w.car_hands(k,(want,.25,0.,2.));w.world_step(.025)
                    self.assertAlmostEqual(at(),want,delta=.05+.08*abs(want))
                    for _ in range(16 if abs(want)<1 else 28):w.car_hands(k,(0.,.25,0.,2.));w.world_step(.025)
                    self.assertLess(abs(at()),.05+.04*abs(want))
        p=Pilot();p.hear(dict(angle=.4),0.);self.assertEqual(p.angle,.4);p.hear(dict(steer=1.),0.);self.assertIsNone(p.angle);p.hear(dict(angle=99),0.);self.assertEqual(p.angle,9.)
        for wrong in ('1',True,math.nan):
            with self.assertRaises(ValueError):p.hear(dict(angle=wrong),0.)
    def test_the_page_drives_with_firm_hands_and_programs_with_bare_ones(self):
        p=Pilot();p.hear(dict(steer=1.),0.);self.assertFalse(p.firm);p.hear(dict(steer=1.,firm=True),0.);self.assertTrue(p.firm)
        with self.assertRaises(ValueError):p.hear(dict(firm=1),0.)
        self.assertIn('firm:true',(HERE/'race/controls.js').read_text())
    def test_arms_have_limits(self):
        f,_=self.rig(8,1.,.35);self.assertLess(math.degrees(f['wheel_speed']),700);self.assertGreater(math.degrees(f['wheel_speed']),150)
    def test_a_brake_that_pulls_is_felt_in_the_hands(self):
        """Grease on the pads of one front brake: the car brakes on the other, and the wheel turns by itself. Air in one line does not do that:
        both front brakes hang on one circuit, so they lose their pressure together."""
        def brake(greasy=1.,air=0.):
            car=Assembly();s=dict(car.spec());mu=list(s['pad_mu']);n=len(mu)//4;mu[:n]=[x*greasy for x in mu[:n]];w=World();k=w.car_add({**s,'pad_mu':mu,'brake_air':[air,0.,0.,0.]},0,0,50.)
            for j,x in car.joints().items():w.car_joint(k,j,x)
            w.world_step(.5);w.car_hands(k,(0.,0.,.5));w.car_feel(k);v=w.car_state(k)['velocity'][2];w.world_step(.8);return abs(w.car_feel(k)[FEEL['wheel_angle']][0]),v-w.car_state(k)['velocity'][2]
        still,slow=brake();self.assertGreater(brake(greasy=.2)[0],5*still+.01)
        turned,soft=brake(air=1.);self.assertLess(turned,.01);self.assertLess(soft,.7*slow)
    def test_nothing_steers_for_the_person(self):
        """No answer to a slide, the edge of the road or a bend: only the push and the tyres."""
        body=(HERE/'engine'/'hands.cpp').read_text(encoding='utf-8');body=body[body.index('void Car::steer'):]
        for word in ('road','wake','slip','ratio)','body.','c['):self.assertNotIn(word,body)
        with self.assertRaises(ValueError):s=self.seat();s.arena.request(dict(op='road',key=s.key))
    def test_the_clutch_is_a_foot(self):
        """The computer of the gearbox opens the clutch before wheels that turn backwards drag the engine down; a foot does it as well. The foot takes its time."""
        car=Assembly();low={}
        for foot in(0.,1.):
            w=World();k=w.car_add(car.spec(),0,0,-30.);low[foot]=9e9
            for j,x in car.joints().items():w.car_joint(k,j,x)
            w.car_clutch(k,foot)
            for _ in range(100):w.car_input(k,(0.,0.,0.,2.));w.world_step(.02);low[foot]=min(low[foot],w.car_state(k)['rpm'])
        self.assertGreater(low[0.],800);self.assertGreater(low[1.],900)
        w=World();k=w.car_add(car.spec(),0,0,30.);w.world_step(1.);self.assertGreater(w.car_state(k)['clutch'],.95);w.car_clutch(k,1.)
        w.world_step(.02);self.assertGreater(w.car_state(k)['clutch'],.95);w.world_step(.2);self.assertEqual(w.car_state(k)['clutch'],0.)
        w.car_clutch(k,0.);w.world_step(.6);self.assertGreater(w.car_state(k)['clutch'],.95)
        with self.assertRaises(ValueError):w.car_clutch(k,math.nan)
        s=self.seat();s.drive(1);s.tick(clutch=1.,throttle=.3);self.assertEqual(s.a.clutch,1.);self.assertEqual(s.a.pilot.clutch,1.)
        for _ in range(12):s.tick(clutch=1.,throttle=.3)
        self.assertEqual(s.room.world.car_state(s.a.car)['clutch'],0.);s.tick(do='give');self.assertEqual(s.a.clutch,0.)
    def test_a_stalled_engine_wants_the_starter(self):
        """Nobody presses the button for the person: throttle alone leaves the car standing, a finger on the starter brings the engine back, and one that lets go too soon does not."""
        s=self.seat();s.drive(1);w,k=s.room.world,s.a.car;rpm=lambda:w.car_state(k)['rpm'];whole=s.a.spec.copy();dry=whole.copy();dry[SPEC['limiter']]=0.;w.car_respec(k,dry)
        for _ in range(400):
            s.tick(brake=1.,clutch=1.)
            if rpm()==0:break
        self.assertEqual(rpm(),0.);w.car_respec(k,whole)
        for _ in range(40):s.tick(throttle=1.)
        self.assertEqual(rpm(),0.)
        for _ in range(4):s.tick(starter=True)
        self.assertGreater(rpm(),100);self.assertLess(rpm(),400)
        for _ in range(40):s.tick()
        self.assertEqual(rpm(),0.);n=0
        while rpm()<700 and n<80:s.tick(starter=True);n+=1
        self.assertTrue(12<n<50,n);s.drive(6);self.assertGreater(s.a.v,10)
        with self.assertRaises(ValueError):s.a.pilot.hear(dict(starter=1),0.)
    def test_bad_messages_change_nothing(self):
        p=Pilot()
        for d in (dict(steer=float('nan')),dict(throttle=float('inf')),dict(gear=9),dict(gear=True),dict(tc=1),dict(do='jump'),dict(seq=1.5)):
            with self.assertRaises(ValueError):p.hear(d,0.)
        self.assertEqual(p.hand,(0.,0.,0.,0));p.hear(dict(steer=9,throttle=-3,brake=7),0.);self.assertEqual(p.hand,(1.,0.,1.,0))
    def test_an_overtaken_message_is_dropped(self):
        p=Pilot();p.hear(dict(steer=.1,seq=5),1.);p.hear(dict(steer=.3,seq=4),1.1);self.assertEqual(p.hand[0],.1)
    def test_the_driver_takes_over_when_nothing_comes_and_gives_back(self):
        s=self.seat();s.drive(3)
        self.assertTrue(s.a.pilot.on)
        for _ in range(int(HOLD/.025)+3):s.tick(silent=True)
        self.assertFalse(s.a.pilot.on);self.assertTrue(any(x.startswith('No signal') for x in s.told));self.assertEqual(s.a.pace,CAREFUL)
        for _ in range(1200):s.tick(silent=True)
        self.assertEqual(s.a.incidents,0,'the built-in driver must keep the car on the road');self.assertGreater(s.a.v,8)
        s.drive(1);self.assertTrue(s.a.pilot.on);self.assertIn('You have the wheel',s.told)
    def test_a_hidden_page_hands_over_at_once(self):
        s=self.seat();s.drive(2);s.tick(do='hidden');self.assertFalse(s.a.pilot.on);self.assertEqual(s.a.pilot.why,'hidden')
    def test_a_takeover_in_a_slide_is_left_to_the_physics(self):
        """Nothing catches the car: the built-in driver gets it as it is."""
        s=self.seat();s.drive(5)
        for _ in range(12):s.tick(steer=.5,throttle=1.)
        x=[s.a.many('position'),s.a.many('velocity')];s.a.pilot.give(s.a,'asked');self.assertEqual(x,[s.a.many('position'),s.a.many('velocity')])
    def test_careless_hands_crash(self):
        s=self.seat();s.drive(6)
        for _ in range(400):
            s.tick(steer=.5,throttle=1.,tc=False)
            if s.a.wrecked:break
        self.assertTrue(s.a.incidents);self.assertTrue(s.a.impacts)
    def test_aids_only_take_away(self):
        """Switched off, the car loses what it has; switched on, it gets no more than its own."""
        from engine import SPEC
        s=self.seat();s.drive(.5);own=s.a.spec
        for name,k in (('tc','tc_on'),('abs','abs_on')):
            s.drive(.1,**{name:False});self.assertEqual((s.a.free,s.a.bare),(name=='tc',name=='abs'));s.drive(.1);self.assertEqual((s.a.free,s.a.bare),(False,False));self.assertLessEqual(0.,own[SPEC[k]][0])
    def test_reverse_and_manual_gears(self):
        s=self.seat();s.drive(1)
        while s.a.v>.2:s.tick(brake=1.)
        s0=s.a.s
        for _ in range(120):s.tick(gear=-1,throttle=.4)
        self.assertLess(s.a.s,s0-1)
        # The page must know that the car rolls backwards, and the gearbox must not drive on in the direction that the driver wants to leave.
        back=s.a.telemetry()['along'];self.assertLess(back,-1.5)
        for _ in range(40):s.tick(throttle=1.)
        self.assertGreater(s.a.telemetry()['along'],back-.3)
    def test_the_way_back_from_the_grass(self):
        """Beside the road at rest, throttle and steering towards it: every kind of edge lets the car back, also the kerb."""
        import circuit as C
        for place in (20732,8500,16000,5620):
            for side in (-1,1):
                s=self.seat();w=s.room.world;half=C.half[C.index(place)];rail=(C.rail_right if side>0 else C.rail_left)[C.index(place)];y=side*min(half+2.2,rail-1.15);s.tick(do='take')
                w.car_remove(s.a.car);s.a.car=w.car_add(s.a.spec,float(place),y,0.)
                for j,v in s.a.joints.items():w.car_joint(s.a.car,j,v)
                s.a.refresh(w)
                for i in range(480):
                    err=-side*.45-s.a.yaw;s.tick(steer=max(-1.,min(1.,4*err)),throttle=.8,firm=True)
                    if abs(s.a.y)<half-1:break
                self.assertLess(abs(s.a.y),half-1,(place,side))
    def test_rolling_against_the_gear_does_not_kill_the_engine(self):
        """After a spin the car rolls backwards with first engaged: the clutch opens, and the throttle takes the car forwards again."""
        s=self.seat();w=s.room.world;s.tick(do='take');w.car_remove(s.a.car);s.a.car=w.car_add(s.a.spec,5620.,0.,-8.)
        for j,v in s.a.joints.items():w.car_joint(s.a.car,j,v)
        s.a.refresh(w)
        for _ in range(40):s.tick();self.assertGreater(s.a.rpm,500)
        for _ in range(160):s.tick(throttle=1.)
        self.assertGreater(s.a.telemetry()['along'],5)
    def test_nobody_is_sent_home_for_standing(self):
        s=self.seat();s.drive(1)
        while s.a.v>.2:s.tick(brake=1.)
        for _ in range(int(32/.025)):s.tick(brake=.3)
        self.assertIsNone(s.a.finish)

class Company(unittest.TestCase):
    def test_a_person_races_among_others(self):
        s=Seat(alone=False);self.addCleanup(s.close);self.assertEqual(len(s.room.cars),6);s.drive(60,pace=.75)           # these hands do not look at other cars, so they stay behind them
        self.assertTrue(s.a.pilot.on);self.assertGreater(s.a.s,1000);self.assertFalse(s.a.wrecked);self.assertIn('grid',s.arena.request(dict(op='state',key=s.key)))
    def test_the_driver_does_the_pit_stop_and_gives_the_car_back(self):
        s=Seat();self.addCleanup(s.close);self.assertIsNone(s.arena.request(dict(op='crew',key=s.key,message='it pushes in fast bends'))['said'])
        self.assertTrue(s.arena.request(dict(op='crew',key=s.key,message='box, tyres only'))['said'])
        s.drive(120,until=lambda:s.a.stop and s.a.stop['state']!='called');self.assertEqual((s.a.pilot.on,s.a.pilot.why),(False,'pit'))
        end=s.room.t+240
        while s.room.t<end and (s.a.stop or s.a.exit_station is not None):s.tick(do='take')      # asking for the wheel in the pit lane changes nothing
        self.assertIsNone(s.a.stop);s.drive(20);self.assertTrue(s.a.pilot.on);self.assertGreater(s.a.v,10);self.assertEqual(s.a.incidents,0,s.told)

class Drives(unittest.TestCase):
    def test_a_test_drive_is_alone_and_its_figures_are_kept(self):
        s=Seat();self.addCleanup(s.close);self.assertEqual(len(s.room.cars),1);self.assertGreater(s.a.s,LENGTH-2000)
        s.drive(75);state=s.arena.request(dict(op='finish',key=s.key));self.assertIsNotNone(state['car']['finish'])
        d=s.garage.request(dict(op='lastdrive',owner=OWNER))['drive']
        self.assertEqual((d['by'],d['kind'],d['laps']),('owner','test drive',[]));self.assertGreater(d['by_hand'],.99);self.assertGreater(len(d['places']),3)
        self.assertIsNone(s.garage.request(dict(op='lastdrive',owner=OTHER))['drive'])
        for p in d['places']:self.assertLessEqual(p['slowest_kmh'],p['fastest_kmh'])
    def test_a_drive_that_the_person_never_drove_is_not_theirs(self):
        s=Seat();self.addCleanup(s.close)
        for _ in range(1700):s.tick(silent=True)
        s.arena.request(dict(op='finish',key=s.key));self.assertIsNone(s.garage.request(dict(op='lastdrive',owner=OWNER))['drive'])
    def test_a_built_in_driver_has_no_wheel_for_others(self):
        with tempfile.TemporaryDirectory() as t:
            A=Arena(Journal(Path(t)/'j.db'),Garage(Path(t)/'g'));key=A.request(dict(op='practice',owner=OWNER,name='Me'))['manager']
            for op in ('wheel','finish','crew'):
                with self.assertRaises(ValueError):A.request(dict(op=op,key=key,message='box'))
            s=A.request(dict(op='practice',owner=OTHER,name='You',external=True,person=True))
            with self.assertRaises(ValueError):A.request(dict(op='wheel',key=s['agent']))

DRIVE=dict(by='owner',kind='test drive',finished=True,laps=[520.1],distance_km=22.,weather='Dry',tyres='Medium',top_speed_kmh=270.,splits=[],balance_slow=1.2,balance_fast=3.1,full_throttle=.4,wheels_locked_s=2.,wheelspin_s=0.,bump_stops_s=0.,largest_slide=12.,slide_at='Fuchsröhre',slides=3,spins=0,
    tyre_temp_max=[90]*4,tyre_temp_min=[60]*4,disc_temp_max=[600]*4,coolant_max=100,oil_max=120,tyre_wear=[.01]*4,fuel_used_l=11.,events=[],touched=[],damaged=[],loosened=[],by_hand=1.,systems_on=['ABS'],summary='Lap 8:40.1, dry, clean',
    places=[dict(place='Fuchsröhre',slowest_kmh=120,fastest_kmh=240,pace=.8,balance=3.,largest_slide=12.,wheels_locked_s=.5,coasting_s=2.,off_the_road_s=0.)])
class Words(Case):
    def wire(self,path,data=None,timeout=60):
        d=data or {}
        if d.get('op')=='wait':return json.loads(json.dumps(self.garage.wait(d['owner'],dict(d,seconds=.3))))
        return super().wire(path,data,timeout)
    def owner(self,**d):return self.garage.request(dict(d,owner=OWNER))
    def test_owner_and_agent_talk(self):
        self.owner(op='write',text='it pushes in <b>fast</b> bends');said=self.do('wait_for_message');self.assertIn('<b>fast</b>',said);self.assertIn('not driven',said)
        self.assertIn('No new message',self.do('wait_for_message'));self.do('reply',text='Where exactly?')
        l=self.owner(op='talk')['messages'];self.assertEqual([m['who'] for m in l],['you','agent'])
    def test_the_agent_gets_the_last_drive(self):
        self.garage.driven(OWNER,DRIVE);self.owner(op='write',text='I am scared at Fuchsröhre');said=self.do('messages')
        self.assertNotIn('as it should be',said)          # how the front slides at a person's own pace has no such band
        for x in ('8:40.10','pace 80%','Fuchsröhre','front slides 3.1 deg more'):self.assertIn(x,said)
        self.assertIn('120 to 240',self.do('last_drive',place='fuchsroehre'));self.assertIn('No place',self.do('last_drive',place='Monza'))
    def test_waiting_ends_with_a_message_and_shows_that_somebody_listens(self):
        self.assertEqual(self.owner(op='since')['mechanic'],'away');got=[]
        t=threading.Thread(target=lambda:got.append(self.garage.wait(self.key,dict(after=0,seconds=20))));t.start()
        for _ in range(200):
            if self.owner(op='since')['mechanic']=='listening':break
            time.sleep(.01)
        self.assertEqual(self.owner(op='since')['mechanic'],'listening');self.owner(op='write',text='hello');t.join(5);self.assertEqual(got[0]['messages'][0]['text'],'hello')
        self.assertEqual(self.garage.presence(OTHER),'none')
    def test_an_agent_sent_away_stops_waiting(self):
        got=[]
        def wait():
            try:self.garage.wait(self.key,dict(after=0,seconds=30))
            except ValueError as e:got.append(str(e))
        t=threading.Thread(target=wait);t.start();time.sleep(.2);self.garage.revoke(OWNER);t.join(8);self.assertTrue(got and 'not valid' in got[0],got)
    def test_messages_have_limits(self):
        for x in ('',' \n ','x'*1001,None,5):
            with self.assertRaises(ValueError):self.owner(op='write',text=x)
        self.owner(op='write',text='a\x00b\x1bc');self.assertEqual(self.owner(op='talk')['messages'][-1]['text'],'abc')
    def test_the_conversation_of_another_garage_stays_closed(self):
        self.garage.request(dict(op='write',owner=OTHER,text='secret'));self.assertNotIn('secret',self.do('messages'))
    def test_each_message_starts_a_new_job(self):
        """The page shows what was done since the last message. Nobody undoes it with a button: what was done by hand is undone by hand."""
        for text,ops in (('one',[dict(op='adjust',id='map_boost',value=.7)]),('two',[dict(op='adjust',id='pressure.fl',value=1.7)])):
            self.owner(op='write',text=text);self.crew(*ops,who=self.key);self.assertEqual(len(self.owner(op='talk')['job']['changes']),len(ops))
        for who in (OWNER,self.key):
            with self.assertRaises(ValueError):self.garage.request(dict(op='undo',owner=who))
    def test_a_model_without_tools_is_told_apart(self):
        class Answer:
            def __init__(self,m):self.m=m
            def __enter__(self):import io;return io.StringIO(json.dumps(dict(choices=[dict(message=self.m)])))
            def __exit__(self,*_):return False
        from unittest import mock
        with mock.patch.object(garage_agent,'urlopen',lambda *a,**k:Answer(dict(role='assistant',content='The car is fine.'))),self.assertRaisesRegex(SystemExit,'does not make tool calls'):garage_agent.talk(self.agent,'http://127.0.0.1:9/v1','m')
        self.assertIn('cannot work on the car',self.owner(op='talk')['messages'][-1]['text'])
    def test_a_model_with_tools_answers_the_owner(self):
        call=lambda name,**a:dict(role='assistant',content=None,tool_calls=[dict(id='1',function=dict(name=name,arguments=json.dumps(a)))]);say=lambda t:dict(role='assistant',content=t)
        l=iter([call('look'),say('ready'),call('hands',steps=[dict(do='adjust',id='pressure.fl',value=1.7)]),say('I let the front left tyre up to 1.7 bar.')])
        class Answer:
            def __enter__(self):import io;return io.StringIO(json.dumps(dict(choices=[dict(message=next(l))])))
            def __exit__(self,*_):return False
        from unittest import mock
        self.owner(op='write',text='too much drag')
        with mock.patch.object(garage_agent,'urlopen',lambda *a,**k:Answer()):garage_agent.talk(self.agent,'http://127.0.0.1:9/v1','m',rounds=1)
        self.assertEqual(self.owner(op='talk')['messages'][-1]['text'],'I let the front left tyre up to 1.7 bar.');self.assertEqual(self.garage.car(OWNER).set['pressure.fl'],1.7)

class Page(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'),'needs Node.js')
    def test_controls(self):
        for f in ('test_controls.mjs','test_sound.mjs'):r=subprocess.run(['node',f],cwd=HERE,capture_output=True,text=True,timeout=60);self.assertEqual(r.returncode,0,r.stdout+r.stderr)
    def test_words_never_become_markup(self):
        for f in ('talk.js','human.js','controls.js'):self.assertNotRegex((HERE/'race'/f).read_text(encoding='utf-8'),r'innerHTML|insertAdjacent|outerHTML|document\.write')
if __name__=='__main__':unittest.main()
