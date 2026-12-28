"""Wear and maintenance: every part has a life or a reason to last, wear is felt, a neglected part fails, and work makes it good again."""
import json,math,sys,tempfile,unittest
from pathlib import Path
import assembly as A, wear as W, engine
from rig import Rig
from garage import Garage
from parts.tables import PARTS,CORNERS,GAUGES,ADJUST
OWNER='w'*40
MANY=dict(fluid_heat=4,rubber_heat=4,shaft_load=2)
def drive(car,hours,**more):
    """What the engine adds up in this many hours at the pace of the reference lap."""
    use={k:[x*hours for x in v] if isinstance(v,list) else [v*hours]*MANY.get(k,1) for k,v in W.REFERENCE.items() if k!='starts'};return car.age({**use,**more})
def worn(**kinds):
    car=A.Assembly()
    for i in PARTS:
        if W.kind_of(i) in kinds:car.worn[i]=kinds[W.kind_of(i)]
    return car
class Table(unittest.TestCase):
    def test_every_part(self):
        kinds={W.kind_of(i) for i in PARTS};lasts={k for v in W.LASTS.values() for k in v.split()};wears=set(W.LIVES)|W.MEASURED|W.SEATS
        self.assertEqual(kinds,lasts|wears);self.assertFalse(lasts&wears);self.assertEqual(sum(W.kind_of(i) in lasts|wears for i in PARTS),len(PARTS))
        for k,(uses,at,end,feel) in W.LIVES.items():
            self.assertTrue(uses or k=='valve_seat',k);self.assertTrue(0<at<1 and feel,k);self.assertTrue(all(u in W.REFERENCE and h>0 for u,h in uses.items()),k)
        self.assertEqual(set(W.REFERENCE)-{'starts'}-set(engine.AGEING),set())
    def test_new_car_is_unchanged(self):
        """Wear of nothing changes nothing, to the last bit."""
        car=A.Assembly();a=car.spec();car.worn.update(dict.fromkeys(PARTS,0.));self.assertEqual(a,car.spec());self.assertEqual(a['fluid_water'],[0.]*2)
        self.assertEqual({k:v for k,v in car.save().items() if v},{});self.assertEqual(car.record()['km'],0)
class Ageing(unittest.TestCase):
    def test_lives(self):
        """At the reference pace a part lasts what the table says, within the scatter of parts."""
        car=A.Assembly();car.pace=1.;car.spec();drive(car,1.)
        for i,k,_ in W.WEARERS:
            if W.LIVES[k][0] and 'starts' not in W.LIVES[k][0]:self.assertAlmostEqual(car.worn[i]*W.life(k),1,delta=.2,msg=i)
        self.assertAlmostEqual(car.km,150);self.assertAlmostEqual(car.hours,1)
    def test_pace(self):
        a,b=A.Assembly(),A.Assembly();b.pace=1.;drive(a,.1);drive(b,1.);self.assertAlmostEqual(a.worn['drive_belt'],b.worn['drive_belt'],places=9);self.assertAlmostEqual(a.km*10,b.km)
    def test_old_oil_wears_the_engine(self):
        def rate(**k):car=worn(**k);w=car.worn['main_shell.1u'];drive(car,.1);return car.worn['main_shell.1u']-w
        fresh=rate();self.assertGreater(rate(engine_oil_type=1.),3.5*fresh);self.assertGreater(rate(oil_filter=1.),2*fresh)
        car=A.Assembly();car.on['air_filter.l']=False;drive(car,.1);self.assertGreater(car.worn['turbo.l'],4*car.worn['turbo.r'])
    def test_same_car_same_wear(self):
        a,b=A.Assembly(seed=7),A.Assembly(seed=7);c=A.Assembly(seed=8)
        for x in (a,b,c):drive(x,.5)
        self.assertEqual(a.worn,b.worn);self.assertNotEqual(a.worn,c.worn);self.assertEqual(A.Assembly(json.loads(json.dumps(a.save()))).save(),a.save())
    def test_battery_runs_flat(self):
        car=A.Assembly();car.on['drive_belt']=False;_,_,minutes=car.current();self.assertGreater(minutes,20);drive(car,minutes/60*1.05)
        self.assertTrue(car.flat());self.assertEqual(car.spec()['engine_health'],[0.]);self.assertTrue(any('flat' in p['text'] for p in car.inspect()['problems']))
    def test_neglect(self):
        """Without any service a car loses power first and then stops."""
        car=A.Assembly();car.spec();power=[];n=0
        while car.inspect()['ready'] and n<60:drive(car,.2);n+=1;power.append(car.inspect()['sheet']['power_kw'])
        self.assertLess(car.km,1500);self.assertGreater(car.km,200);self.assertTrue(all(b<=a+1 for a,b in zip(power,power[1:])),power);self.assertLess(power[-2],.97*power[0])
class Felt(unittest.TestCase):
    """What each kind of wear changes in the numbers the engine drives with."""
    def test_all_felt(self):
        base=A.Assembly();spec=base.spec();joints=base.installed_joints();readings={g:base.reading(g)[0] for g in GAUGES};silent=[]
        for k,(uses,*_) in W.LIVES.items():
            car=worn(**{k:.95})
            if car.spec()==spec and car.installed_joints()==joints and not any(abs(car.reading(g)[0]-x)>1e-9 for g,x in readings.items()) and car.current()==base.current():silent.append(k)
        # Oil burnt and a dying turbocharger show with time; steel that tires gives no sign before it breaks; a rusty silencer is only loud.
        self.assertEqual(set(silent),{'valve_seal','ring_oil','turbo_oil','starter','retainer','keeper','crank_pulley','input_shaft','output_shaft','downpipe','exhaust'})
    def test_directions(self):
        base=A.Assembly();s=base.spec()
        def change(field,**k):return sum(worn(**k).spec()[field])/sum(s[field])
        for field,k,low in (('torque_nm',dict(plug=1.,coil=1.),.9),('torque_nm',dict(plug=1.),.999),('torque_nm',dict(coil=1.),.999),('torque_nm',dict(header=1.),.999),('torque_nm',dict(air_filter=1.),.999),('boost_max',dict(turbo=1.),.95),('water_flow',dict(water_pump=1.),.9),('water_flow',dict(drive_belt=1.),.8),('clutch_torque',dict(clutch=1.),.7),
                            ('damper_bump',dict(damper=1.),.7),('damper_gas',dict(damper=1.),.6),('spring_free',dict(spring=1.),.98),('diff_preload',dict(diff_plates=1.),.6),('piston_area',dict(caliper=1.),.9),('rack_rate',dict(power_steering=1.),.8),('mount_rate',dict(engine_mount=1.),.7),
                            ('drive_efficiency',dict(crown_wheel=1.),.99),('rod_break_rpm',dict(con_rod=1.),.1),('shaft_strength',dict(drive_shaft=1.),.01)):self.assertLess(change(field,**k),low,(field,k))
        self.assertGreater(change('hose_give',brake_hose=1.),1.3);self.assertGreater(change('turbine_area',turbo=1.),1.05);self.assertGreater(change('bearing_wear',engine_oil_type=1.),1.5);self.assertGreater(change('shift_up_time',shifter=1.),1.5)
        loose=worn(bearing=.95);self.assertGreater(loose.joint('hub.0')[1],1e-4);self.assertGreater(loose.reading('wheel_play.fl')[0],.2);self.assertGreater(loose.spec()['pad_back'][0],3e-4);self.assertGreater(worn(tie=1.).joint('link_out.4')[1],1e-4)
        self.assertEqual(worn(coolant_pipes=1.).spec()['seal_n'],[2.]);old=A.Assembly();old.aged['tyre.fl']=1.;self.assertAlmostEqual(old.spec()['tyre_mu'][0]/s['tyre_mu'][0],.93)
    def test_wet_brake_fluid(self):
        """The dry and wet points of the racing fluid in the car: 312 C, and 205 C with 3 % of water."""
        car=A.Assembly();car.aged['brake_fluid_front']=1.;front,rear=car.boiling();self.assertAlmostEqual(rear-273.15,312,places=6);self.assertTrue(190<front-273.15<205,front);self.assertEqual(car.spec()['fluid_water'],[W.WATER,0.])
    def test_ends(self):
        """Every end leaves a fault that the inspection names, and what the driver needs is gone."""
        for i in ('hub.fl','bearing.rr','tie.fl','spring.rl','drive_shaft.l','timing_chain','con_rod.3','main_shell.2u','water_pump','drive_belt','coil.4','clutch','head_gasket.l','rim.fr','coolant_pipes','brake_hose.fl','fuel_pump','turbo.r','gear.4','crank_pulley'):
            car=A.Assembly();k=W.kind_of(i);car.worn[i]=1.;car.wear_out(i,k);s=car.spec();self.assertIn(i,car.harm,i);self.assertTrue(car.ended([i]),i)
            r=car.inspect();self.assertTrue(any(p['part']==i or k in ('con_rod','timing_chain') for p in r['problems']),i);self.assertEqual(r['ready'],k in W.LIMPS or k in ('head_gasket','rim'),(i,r['problems'][:2]))
            if k in ('hub','bearing'):self.assertEqual(car.joint(f'hub.{CORNERS.index(i[-2:])}'),[0.]*4)
            if k=='water_pump':self.assertEqual(s['cool_area'],[0.])
            if k=='clutch':self.assertEqual(s['clutch_torque'],[0.])
            if k=='gear':self.assertEqual(s['ratio'][4],0.)
            if k=='crank_pulley':self.assertEqual(s['cool_area'],[0.])
            self.assertTrue(all(car.on.values()))
class Rubber(unittest.TestCase):
    def test_rubber_hardens_on_the_road(self):
        """A tyre that gets old while it drives grips as one that was that old at the start."""
        import engine as E
        def stop(before,after):
            car=A.Assembly()
            for c in A.CORNERS:car.aged['tyre.'+c]=before
            w=E.World();i=w.car_add(E.pack(car.spec()),speed=50.)
            for c in A.CORNERS:car.aged['tyre.'+c]=after
            car.cache=None;w.car_adjust(i,E.pack(car.spec_aged()));
            for _ in range(20):w.car_input(i,[0.,0.,1.,0,0.,0.,0.,0.]);w.world_step(.1)
            return float(math.hypot(*w.car_state(i)['velocity']))
        fresh,late,early=stop(0.,0.),stop(0.,1.),stop(1.,1.)
        self.assertGreater(late,fresh+.3);self.assertAlmostEqual(late,early,delta=.02)
    def test_it_is_told_every_tenth(self):
        car=A.Assembly();car.aged['tyre.fl']=.0999;self.assertIn('tyre.fl',drive(car,.05))
class WorkTimes(unittest.TestCase):
    """What a job takes in the garage. A pit stop is another matter: test_damage.py."""
    def took(self,ids,km=0.,**k):
        car=A.Assembly();car.km=km
        for i in ids:car.worn[i]=1.
        return car.act(dict(op='service',scope=ids,**k))
    def test_times_are_those_of_a_workshop(self):
        for ids,low,high in ((['engine_oil_type','oil_filter'],30,75),(['clutch'],120,480),(['water_pump'],45,204),(['bearing.fl'],45,150),(['tyre.fl'],10,30),(['drive_belt'],5,30)):
            self.assertTrue(low<self.took(ids,crew=1)['seconds']/60<high,(ids,self.took(ids,crew=1)['seconds']/60))
    def test_a_hot_car_has_to_cool_first(self):
        cold,hot=self.took(['water_pump']),self.took(['water_pump'],100.);self.assertAlmostEqual(hot['seconds']-cold['seconds'],7200,delta=1);self.assertEqual(hot['wait']-cold['wait'],7200)
        self.assertEqual(self.took(['pad_inner.fl'],100.)['wait'],0);self.assertGreater(self.took(['turbo.l'],100.)['wait'],self.took(['turbo.l'])['wait'])
    def test_what_is_opened_is_filled_and_bled(self):
        says=lambda *ids:' '.join(w['text'] for w in self.took(list(ids))['work'])
        self.assertIn('Coolant drained',says('radiator'));self.assertIn('Oil drained',says('oil_filter'));self.assertIn('Brakes bled, front',says('brake_hose.fl'));self.assertNotIn('rear',says('brake_hose.fl'))
        self.assertIn('Wheels measured',says('tie.fl'));self.assertNotIn('drained',says('pad_inner.fl'))
        self.assertEqual(A.Assembly().act(dict(op='service',scope='all'))['work'],[])
class OnTheRoad(unittest.TestCase):
    """The engine adds up what it does to the parts, and a worn part acts while the car drives."""
    def world(self,car,speed=40.,**change):
        spec=dict(car.spec(),**change);w=engine.World();i=w.car_add(engine.pack(spec),speed=speed)
        for n,x in car.installed_joints().items():k,_,q=n.partition('.');w.car_joint(i,engine.JOINTS[k].start+int(q),x)
        return w,i
    def test_sums(self):
        w,i=self.world(A.Assembly())
        for _ in range(10):w.car_input(i,[0.,1.,0.,0,0.,0.,0.,0.]);w.world_step(.5)
        a=w.car_ageing(i);g=lambda k:a[engine.AGEING[k]]
        self.assertAlmostEqual(g('run_time')[0],5,delta=.05);self.assertTrue(190<g('distance')[0]<330,g('distance'))
        for k in ('crank_turns','oil_heat','ring_work','pressure_cycles','fuel_used','air_used','turbo_slide','final_load','rubber_heat','bearing_load'):self.assertTrue(all(x>0 for x in g(k)),k)
        self.assertEqual(g('gear_load')[6],0.)
    def test_a_new_gasket_is_new(self):
        """After odd metres on the clock a service fits gaskets that count as new, and a second look finds nothing to do."""
        car=A.Assembly();drive(car,.2);car.km+=.0004
        for i in car.worn:
            if i.startswith('main_shell'):car.worn[i]=.7
        car.act(dict(op='service',scope='all'));self.assertEqual({i:x for i,x in car.worn.items() if W.kind_of(i) in W.REUSE and x>.05},{});self.assertEqual(car.act(dict(op='service',scope='all'))['work'],[])
    def test_a_worn_ball_leaves_its_bolt_tight(self):
        """The knocks of a worn tie rod end stay inside it: its bolt keeps its clamp, and the play grows by wear alone."""
        car=worn(tie=.9);n='link_out.4';before=car.joint(n);self.assertGreater(before[1],1e-5);clamp={i:car.screws[i][1] for i in car.screws}
        r=Rig(car);r.work({n:(5000.,.05,0.,-20.,20.,5000.)},100.,.5)
        self.assertEqual(car.joint(n),before);self.assertEqual(clamp,{i:car.screws[i][1] for i in car.screws})
    def test_a_hair_of_play_changes_nothing(self):
        """A hub with 3 um of play brakes, steers and loads its bolts like one without; .12 mm lets the wheel lean, and the bolts still hold."""
        seen={}
        for play in (0.,3e-6,1.2e-4):
            w,i=self.world(A.Assembly(),50.);n=engine.JOINTS['hub'].start
            for k in range(4):w.car_joint(i,n+k,[1.,play,*A.Assembly().installed_joint(f'hub.{k}')[2:]])
            most=0.;lean=0.
            for t in range(60):
                w.car_input(i,[.35 if t>25 else 0.,0.,.5 if t<=25 else 0.,0,0.,0.,0.,0.]);w.world_step(.05);s=w.car_state(i);most=max(most,*(w.car_joint_feedback(i)[n+k][0] for k in range(4)));lean=max(lean,*map(abs,s['camber_deg']))
            seen[play]=(math.hypot(*s['velocity'][::2]),most,lean,s['position'])
        a,b,c=(seen[x] for x in (0.,3e-6,1.2e-4))
        self.assertAlmostEqual(b[0],a[0],delta=.2);self.assertLess(math.dist(a[3],b[3]),1.5);self.assertLess(b[1],60000);self.assertAlmostEqual(b[2],a[2],delta=.5);self.assertLess(c[1],70000)
    def test_wet_fluid_boils(self):
        """The same hard stops: dry fluid stays liquid, wet fluid makes vapour and the brake loses its pressure."""
        air={}
        for name,x in (('dry',585.15),('wet',309.)):
            w,i=self.world(A.Assembly(),60.,fluid_boil=[x],fluid_wet=[min(x,478.15)]);most=0.
            for _ in range(8):
                for gas,brake,n in ((1.,0.,8),(0.,.8,6)):
                    for _ in range(n):w.car_input(i,[0.,gas,brake,0,0.,0.,0.,0.]);w.world_step(.5);most=max(most,*w.car_state(i)['brake_vapour'])
            air[name]=most
        self.assertEqual(air['dry'],0.);self.assertGreater(air['wet'],.01,air)
class Workshop(unittest.TestCase):
    def test_service_renews_what_is_due(self):
        car=A.Assembly();car.spec();drive(car,.8);due={W.kind_of(d['part']) for d in car.due()};self.assertIn('engine_oil_type',due)
        r=car.act(dict(op='service',scope='all'));new={w['part'] for w in r['work'] if 'new' in w['text']};self.assertIn('engine_oil_type',new);self.assertNotIn('con_rod.1',new);self.assertNotIn('engine_oil_type',{W.kind_of(d['part']) for d in car.due()});self.assertEqual(car.worn['engine_oil_type'],0.)
        self.assertEqual(car.book[-1]['who'],'crew');self.assertIn('engine_oil_type',car.book[-1]['new']);self.assertAlmostEqual(car.book[-1]['km'],120,delta=.1)
    def test_flush(self):
        car=A.Assembly();drive(car,2.);self.assertLess(car.boiling()[0],500);car.act(dict(op='flush',id='brake_fluid_front'));self.assertAlmostEqual(car.boiling()[0],585.15,places=6);self.assertLess(car.boiling()[1],500)
        self.assertEqual(car.ran_km('brake_fluid_front')[0],0.);self.assertAlmostEqual(car.ran_km('brake_fluid_rear')[0],300)
        with self.assertRaises(ValueError):car.act(dict(op='flush',id='engine_oil'))
    def test_shelf(self):
        """Kilometres on the shelf do not count, and a gasket that was hot seals worse when it goes on again."""
        car=A.Assembly();drive(car,.2);i='water_pump_gasket'
        car.put_aside('tie.fl');drive(car,.2);car.taken_back('tie.fl');self.assertAlmostEqual(car.ran_km('tie.fl')[0],30,places=2);self.assertAlmostEqual(car.ran_km('tie.fr')[0],60,places=2)
        w=car.worn[i];car.put_aside(i);car.taken_back(i);self.assertAlmostEqual(car.worn[i],w+W.REUSE[i])
    def test_gauges_tell(self):
        """In range on a new car, out of range on a neglected one, without a word about shares of a life."""
        car=A.Assembly()
        for g in GAUGES:x,low,high=car.reading(g);self.assertTrue(low<=round(x,6)<=high,(g,x,low,high))
        old=worn(**{k:.98 for k in W.LIVES});old.aged.update({i:1.2 for i in W.FLUIDS},metal=300.,**{t+c:.9 for t in ('tyre.','disc.') for c in CORNERS})
        for c in CORNERS:old.worn['tyre.'+c]=old.worn['disc.'+c]=old.worn['pad_outer.'+c]=.95
        fine=[g for g in GAUGES if g.split('.')[0] in W.READS and g!='battery_voltage' and old.reading(g)[1]<=old.reading(g)[0]<=old.reading(g)[2]];self.assertEqual(fine,[])
    def test_garage(self):
        """Wear, kilometres and the book stay with the car on disk; a drive that counts leaves its mark, a trial does not."""
        with tempfile.TemporaryDirectory() as tmp:
            g=Garage(Path(tmp));car=g.car(OWNER);drive(car,.5);g.save(OWNER,car);g.request(dict(owner=OWNER,op='flush',id='coolant'),crew=('flush',));again=Garage(Path(tmp));s=again.request(dict(owner=OWNER,op='state'))
            self.assertEqual(s['state']['log']['km'],75.);self.assertEqual(s['state']['log']['book'][-1]['fluids'],['coolant']);self.assertEqual(s['state']['log']['book'][-1]['who'],'you');self.assertEqual(again.car(OWNER).worn,g.car(OWNER).worn)
class Counts(unittest.TestCase):
    def test_drive_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            g=Garage(Path(tmp));r=g.drive(OWNER,dict(mode='Push'))['drive'];self.assertNotIn('counted',r);self.assertEqual(g.car(OWNER).km,0.)
            q=g.drive(OWNER,dict(mode='Push',counts=True))['drive'];self.assertTrue(q['counted']);self.assertEqual(r['laps'],q['laps']);car=g.car(OWNER);self.assertAlmostEqual(car.km,20.7,delta=.3);self.assertGreater(car.worn['tyre.fl'],.01);self.assertGreater(car.worn['engine_oil_type'],.08);self.assertEqual(car.set['fuel'],A.Assembly().set['fuel'])
if __name__=='__main__':unittest.main()
