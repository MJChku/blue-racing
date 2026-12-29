"""Spins come from the tyres alone, and drivers feel them late, catch most of them and drive on after the rest."""
import math,random,sys,tempfile,unittest
from pathlib import Path
import numpy as np
import arena,driver,native
from arena import Assembly,Car,Room,HALF,LENGTH,index,spot
from driver import BODY,Driver,Trial,ask,hand,keep,learn,ring
from engine import SPEC,pack

def build(aids=True,rearward=0):
    """`rearward`: turns of the brake balance bar toward the rear wheels, then also without ABS."""
    a=Assembly()
    if rearward:a.set.update(balance_bar=-rearward,map_abs=0);a.cache=None
    if not aids:
        for k in('map_tc','map_esc'):a.act(dict(op='adjust',id=k,value=0))
    spec=pack(a.spec());joints={spot(k):x for k,x in a.installed_joints().items()};return spec,joints,learn(spec,joints)

def hands_still(kind,radius,aids,rearward=0,share=.96,foot=.35):
    """Hold a bend at this share of the grip, then make the mistake and leave the hands where they are. The most the car turns away from its course, in degrees."""
    spec,joints,skill=build(aids,rearward);v=share*math.sqrt(10.4*radius);t=Trial(spec,joints,ring(radius),v);gear=hand(Driver(skill),t,v);most=0.
    while t.t<2.5:held=keep(t,1/radius,skill);t.go(held,.35 if t.v<v else .1,0,gear)
    while t.t<12 and t.speed>3:
        t.go(*dict(throttle=(held,1.,0.),brake=(held,0.,foot))[kind],gear);most=max(most,math.degrees(abs(math.atan2(t.side,t.ahead))) if t.speed>3 else 0.)
    return most

def braked(radius,rearward):
    """How many of eight firm brakings in the bend end in a spin."""
    return sum(hands_still('brake',radius,False,rearward,share,foot)>90 for share in(.90,.94,.96,.98) for foot in(.5,.7))

def alone(s=2600.,v=0.,mode='Push'):
    room=Room(True,None);room.log=lambda *_:None;c=Car('alone',2,owner='local');c.study();c.driver.seed=0.;room.cars.append(c);room.place(c);c.mode=mode;room.run='racing';room.t=20.
    room.world.car_remove(c.car);c.car=room.world.car_add(c.spec,s,arena.LINE[index(s)],v)
    for j,x in c.joints.items():room.world.car_joint(c.car,j,x)
    c.assembly.board(room.world,c.car);c.refresh(room.world);return room,c

class Spins(unittest.TestCase):
    def test_physics_spins_the_car(self):
        """Too much throttle in the middle of a bend, or the brake with too much of it on the rear wheels, turns the car round when nobody countersteers."""
        for radius in(40.,110.):
            with self.subTest(kind='throttle',radius=radius):self.assertGreater(hands_still('throttle',radius,False),90.)
        for radius in(110.,300.):
            with self.subTest(kind='brake',radius=radius):self.assertGreaterEqual(braked(radius,6),7)
    def test_brake_balance_keeps_it_straight(self):
        """As delivered the front wheels do most of the braking, and the ABS lets the light inner one go first: the car slides, but seldom goes round."""
        for radius in(110.,300.):
            with self.subTest(radius=radius):self.assertLessEqual(braked(radius,0),3)
    def test_bars_move_the_balance(self):
        """Steady circle of 100 m at 0.9 g: with more of the load transfer in front the front tyres need more slip against the rear ones."""
        def slip(front,rear):
            a=Assembly();a.set.update(map_tc=0,map_esc=0);s=a.spec();s['arb_rate']=[s['arb_rate'][0]*front,s['arb_rate'][1]*rear];spec=pack(s);joints={spot(k):x for k,x in a.installed_joints().items()};skill=build(False)[2]
            v=math.sqrt(900.);t=Trial(spec,joints,ring(100.),v);gear=hand(Driver(skill),t,v);gas=.2;seen=[]
            while t.t<6:
                gas+=.005*(v-t.v);t.go(keep(t,.01,skill),driver.clip(gas+.12*(v-t.v),0,1),0,gear)
                if t.t>4.5:seen.append((abs(t.angles[0]+t.angles[1])-abs(t.angles[2]+t.angles[3]))/2)
            return math.degrees(np.mean(seen))
        soft,middle,stiff=slip(.25,3.),slip(1.,1.),slip(3.,.25);self.assertGreater(middle,soft+.04);self.assertGreater(stiff,middle+.04)
    def test_traction_control_helps(self):
        """The same foot with traction control: the car slides, but less far."""
        self.assertLess(hands_still('throttle',40.,True),60.)
    def test_delivered_aids(self):
        """A race car: ABS and traction control on, no stability control."""
        spec=build()[0];self.assertEqual((spec[SPEC['abs_on'].start],spec[SPEC['tc_on'].start],spec[SPEC['esc_gain'].start]),(1.,1.,0.))
    def test_driver_feels_late(self):
        """A sudden slide reaches the hands after the reaction time, and not before."""
        class Seat:v=speed=ahead=40.;s=2600.;y=yaw=side=rate=ay=ax=beta=0.;slips=angles=(0.,)*4;stress=20.;gear=5
        d=Driver(build()[2]);seat=Seat()
        for _ in range(30):ask(d,'look',seat)
        seat.beta=.2;seat.yaw=-.2;late=0
        while abs(ask(d,'look',seat)[0])<.1:late+=1
        self.assertAlmostEqual(late*d.step,ask(d,'delay',seat),delta=d.step);self.assertGreaterEqual(late*d.step,.1)
        seat.stress=100.;self.assertGreater(ask(d,'delay',seat),late*d.step-.5*d.step)
        d.talent=.85;self.assertGreater(ask(d,'delay',seat),BODY['react'])
    def test_driver_misses_lost_downforce(self):
        """In fast bends the car slides further than it used to for the same force: the driver gets careful, then plans with less grip at speed. Slow bends, rain and another car's air tell nothing."""
        class Seat:v=55.;s=2600.;y=beta=brake=0.;wake=False;towed=lambda c:c.wake
        def drive(d,seat,front=1.,rear=1.,seconds=60.):
            """Bends in which each axle holds this share of what it held in the trials."""
            s=d.skill;load=driver.clip(1+seat.v**2*driver.CREST[index(seat.s)]/driver.G,.4,1.4)*s.corner(seat.v);new=0
            for n in range(round(seconds/.05)):
                use=.7+.1*math.sin(n/9);seat.ay=use*load*(-1)**(n//150);x=[]
                for hold,limit in((front,s.peak),(rear,s.rear)):
                    a=0.
                    while a<.999 and 3*a-3*a*a+a**3<use/hold:a+=.002
                    x+=[a*limit]*2
                seat.angles=x;new+=ask(d,'compare',seat,.05)
            return new
        for front,rear,told in((1.,1.,False),(.99,.985,False),(.90,1.,True),(1.03,.93,True)):
            with self.subTest(front=front,rear=rear):
                d=Driver(build()[2]);seat=Seat();self.assertEqual(drive(d,seat),0);fast,slow=d.skill.corner(65.),d.skill.corner(20.);new=drive(d,seat,front,rear,40.)
                self.assertEqual(new>0,told);self.assertEqual(d.feel<1,told);self.assertEqual(d.skill.corner(65.)<.98*fast,told);self.assertGreater(d.skill.corner(20.),.985*slow)
        for change in(dict(v=30.),dict(wake=True)):
            with self.subTest(**change):
                d=Driver(build()[2]);seat=Seat();drive(d,seat);seat.__dict__.update(change);self.assertEqual(drive(d,seat,.9,.9,40.),0)
        d=Driver(build()[2]);seat=Seat();drive(d,seat);native.ask(d._at,op='film');self.assertEqual(drive(d,seat,.9,.9,40.),0)
    def test_hands_and_feet_take_time(self):
        """No jump of the wheel or the pedals in a whole stretch of attack."""
        room,c=alone(2600.,40.);most=math.radians(BODY['hands'])/BODY['rack']*arena.TICK;last=None
        while room.t<50:
            room.step();now=(c.driver.wheel,c.gas,c.brake)
            if last:
                self.assertLessEqual(abs(now[0]-last[0]),most+1e-9);self.assertLessEqual(max(now[1]-last[1],now[2]-last[2]),BODY['press']*arena.TICK+1e-9)
            last=now
    def test_after_a_spin(self):
        """Turned round on the narrow road, in both directions: hard on the brake, stand, turn, drive on, and tell the pit wall."""
        for way in(-1,1):
            with self.subTest(way=way):
                room,c=alone(18800.,24.);feet=[];told=[];spec=c.spec.copy();spec[SPEC['tc_on']]=0.;room.world.car_respec(c.car,spec)
                for n in range(400):                                                  # a flick to the other side with the throttle wide open and no traction control, and no help afterwards
                    room.world.car_input(c.car,(way*(.2 if n<12 else -.24),1. if n<60 else 0.,0. if n<60 else 1.,2.));room.world.world_step(arena.TICK);c.refresh(room.world);room.slide(c);self.assertFalse(any(e[1]==-1 for e in room.world.world_events()),'this spin must stay off the rail')
                    if c.turned>1.8:break
                self.assertGreater(c.turned,1.7,'the car did not go round')
                while room.t<110 and not(c.v>25 and abs(c.yaw)<.3):
                    room.step();told+=[e for e in c.events if e.startswith('I spun')];c.events.clear()
                    if c.driver.spun:feet.append((c.gas,c.brake))
                self.assertFalse(c.wrecked,c.note);self.assertGreater(c.v,25,f'still at {c.s:.0f} m, y {c.y:.1f}, {math.degrees(c.yaw):.0f} degrees, {c.back}');self.assertEqual(c.spins,1);self.assertEqual(len(told),1)
                self.assertTrue(any(g==0 and b>.9 for g,b in feet))
    def test_a_spin_does_not_stall_the_engine(self):
        """Five spins that go backwards fast with the gear in. The clutch opens by itself before the wheels stop the crank, also for a driver who forgets the pedal."""
        def stalls(foot):
            n=0
            for seed in(117,152,176,303,324):
                random.seed(seed);room,c=alone(18800.,24.);spec=c.spec.copy();spec[SPEC['tc_on']]=0.;room.world.car_respec(c.car,spec);press=room.world.car_clutch
                c.driver.forgetful=not foot
                for n_ in range(400):
                    room.world.car_input(c.car,((.2 if n_<12 else -.24),1. if n_<60 else 0.,0. if n_<60 else 1.,2.));press(c.car,float(foot and c.turned>1.1));room.world.world_step(arena.TICK);c.refresh(room.world);room.slide(c)
                    if c.turned>1.8:break
                low=9e9
                until=room.t+15
                while room.t<until:room.step();low=min(low,room.world.car_state(c.car)['rpm'])
                n+=low<50
                if low<50:self.assertGreater(room.world.car_state(c.car)['rpm'],800,seed);self.assertGreater(c.v,5)
            return n
        self.assertEqual(stalls(True),0);self.assertEqual(stalls(False),0)
    def test_others_lift(self):
        """A car across the road: the one behind slows down in time and does not hit it."""
        room,a=alone(17000.,0.);b=Car('behind',3,owner='other');b.study();room.cars.append(b);room.place(b);room.world.car_remove(b.car);b.car=room.world.car_add(b.spec,16700.,arena.LINE[index(16700.)],50.)
        for j,x in b.joints.items():room.world.car_joint(b.car,j,x)
        b.refresh(room.world);a.pause=True;hit=[];seen=b.v
        for _ in range(640):
            room.world.car_input(a.car,(0.,0.,1.,0.));a.turned=1.5;b.a=0
            wheel,b.gas,b.brake=room.decide(b);room.world.car_input(b.car,(wheel,b.gas,b.brake,0.));room.world.world_step(arena.TICK);b.refresh(room.world);a.refresh(room.world);a.turned=1.5;room.t+=arena.TICK
            hit+=[e for e in room.world.world_events() if e[1]>=0]
            if b.s<a.s:seen=min(seen,b.v)
        self.assertFalse(hit);self.assertLess(seen,42.);self.assertGreater(b.s,a.s,'the car behind never got past')
    def test_only_the_jolt_ends_a_drive(self):
        """Along the rail at 300 km/h: the body feels a hard jolt once, however many small pushes the rail gives after it. Hard braking alone is none."""
        def most(s,v,controls,seconds):
            room,a=alone(s,v);top=0.
            for _ in range(round(seconds/arena.TICK)):
                a.direct=None;a.direct=controls or (room.decide(a)[0],0.,1.);room.step();top=max(top,a.knock)
            return top
        rail=most(2000.,85.,(-.5,0.,0.),4.);self.assertGreater(rail,arena.HURT);self.assertLess(rail,32.)
        self.assertLess(most(17200.,60.,None,1.5),5.)
    def test_any_wreck_can_retire(self):
        """A car that others mark as wrecked retires with a reason and does not stop the room."""
        room,c=alone(2600.,0.);c.wrecked=True
        for _ in range(60):room.step()
        self.assertEqual(c.note,'Retired · car failure')
    def test_wet_lane_moves(self):
        """In the rain a move across the road ends on the road: it is stopped in time, also when the tyres are busy."""
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);random.seed(4)
        room=Room(True,arena.Journal(Path(tmp.name)/'race.db'),'Rain');a=room.join('Player',arena.secret(),False);a.mode='Balanced';room.start();worst=0.
        while room.t<78:
            room.step()
            for c in room.cars:
                i=index(c.s)
                if c.v>15 and c.turned<.3:worst=max(worst,abs(arena.LINE[i]+c.swing)+.95-arena.HALF[i])
        self.assertLess(worst,.5)
    def test_a_wet_race_does_not_depend_on_earlier_ones(self):
        """The first race of a car in the rain, when nobody has tried it yet, goes like the second one, to the last bit."""
        import subprocess,sys;tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        race="""if 1:
            import sys,random,arena;from pathlib import Path
            arena.native.open_(Path(sys.argv[1])/'cars');random.seed(4);room=arena.Room(True,arena.Journal(Path(sys.argv[1])/'race.db'),'Rain');room.join('Player',arena.secret(),False);room.start()
            while room.t<8:room.step()
            print([(c.s,c.y,c.v) for c in room.cars])"""
        go=lambda:subprocess.run([sys.executable,'-B','-c',race,tmp.name],cwd=Path(__file__).parent,capture_output=True,text=True,check=True).stdout.splitlines()[-1]
        first=go();self.assertTrue(any((Path(tmp.name)/'cars').rglob('*.json')));self.assertEqual(first,go())
    def test_no_traction_control(self):
        """The drift build has no traction control. Its driver gets away from a normal dry start all the same."""
        room=Room(True,None);room.log=lambda *_:None
        for i in range(4):
            a=Assembly();a.act(dict(op='build',id='drift'));c=Car('d',i,owner='local',assembly=a);c.study();c.driver.seed=float(i);room.cars.append(c);room.place(c)
        room.run='racing'
        while room.t<45:room.step()
        for c in room.cars:self.assertFalse(c.wrecked or c.spins,c.note);self.assertGreater(c.s,1000.)

if __name__=='__main__':unittest.main()
