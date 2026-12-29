"""Checks of crash damage, wear, repair and the standard builds. Expected values are worked out by hand from the tube and bolt sizes.

python test_damage.py
"""
import copy, json, math, shutil, subprocess, tempfile, time, unittest
from pathlib import Path
import assembly as A
import builds, damage, statics
from parts.tables import *
from workshop import WRENCH
def outcome(car):return car.spec(),car.installed_joints()
def texts(car):return [p['text'] for p in car.inspect()['problems']]
class Loads(unittest.TestCase):
    def test_tube_strength(self):
        # Front tie rod: 20 mm chromoly tube, 2 mm wall, .404 m long. Euler and squash loads by hand.
        car=A.Assembly();load,tear,L=car.tube('tie.fl');area=math.pi/4*(20**2-16**2);I=math.pi/64*(20**4-16**4)
        euler=math.pi**2*205e3*I/(L*1e3)**2;squash=area*700;self.assertLess(load,min(euler,squash));self.assertGreater(load,.83*min(euler,squash))
        self.assertAlmostEqual(tear,area*850,delta=1)
        # The engine buckles the tube. Its joint slips where the bracket gives, and tears where the tube does, as the engine has no tearing load for it.
        x=car.joint('link_in.4');self.assertEqual(x[2],round(min(m['bend'] for m in car.members('link_in.4') if m['kind']!='tube'),1));self.assertGreater(x[2],1.6*load);self.assertAlmostEqual(x[3],tear,delta=1)
        t=A.Assembly();t.variant['tie.fl']='titanium';self.assertEqual(t.joint('link_in.4')[:3],x[:3]);self.assertNotEqual(t.tube('tie.fl')[0],load)
        # A 2 mm shorter tube is bowed by half of sqrt(2 mm * 2 L) and folds when the load on that arm reaches the plastic moment.
        car.fold('tie.fl',.002);bow=math.sqrt(2*(2*L*1e3-2))/2;self.assertAlmostEqual(bow,20.1,delta=.1);self.assertAlmostEqual(car.tube('tie.fl')[0],700*4/3*(10**3-8**3)/bow,delta=5);self.assertEqual(car.joint('link_in.4'),x)
    def test_engine_bends_the_link(self):
        car=A.Assembly();base=car.inspect()['sheet'];new=car.spec();none=[0.]*20;by=lambda **x:[x.get(f'l{n}',0.) for n in range(20)]
        self.assertEqual(car.damage(dict(link_shortening=by(l4=5e-6),link_fractured=none))['damage'],[]);self.assertEqual(car.harm,{})
        hit=dict(link_shortening=by(l4=.002),link_fractured=none);r=car.damage(hit);self.assertEqual([d['part'] for d in r['damage']],['tie.fl'])
        s=car.spec();self.assertEqual(s['link_len'],new['link_len']);self.assertEqual(s['link_set'],by(l4=.002));x=car.inspect();self.assertTrue(x['ready']);self.assertIn('Tie rod, front left: bent, 2.0 mm too short',texts(car))
        self.assertAlmostEqual(x['sheet']['toe'][0]-base['toe'][0],math.degrees(.002/.1185),delta=.12)     # the arm is ahead of the axle, so a short rod pulls the wheel in
        # The engine reports the whole loss each time, so the same number is the same bend.
        self.assertEqual(car.damage(hit)['damage'],[]);car.damage(dict(link_shortening=by(l4=.003)));self.assertEqual(car.harm['tie.fl']['length'],-.003)
        back=A.Assembly(json.loads(json.dumps(car.save())));self.assertEqual(outcome(back),outcome(car))
        # Slip in the joint bends the bracket it sits in, never the tube as well.
        car=A.Assembly();limit=car.joint('link_in.4')[2];self.assertEqual(car.damage(dict(joints={'link_in.4':(.9*limit,0,0)}))['damage'],[])
        car.damage(dict(joints={'link_in.4':(1.05*limit,.002,0)}));self.assertEqual(list(car.harm),['pickup_tie.fl'])
        # So crooked that the wheel drags: the garage refuses to start.
        car=A.Assembly();car.damage(dict(link_shortening=by(l14=.03)));self.assertFalse(car.inspect()['ready']);self.assertTrue(any(t.startswith('The rear left wheel points 12 degrees out') for t in texts(car)),texts(car))
    def test_torn_link(self):
        """A tube that tears at its kink opens the joint in the engine at a load the screws can hold, so they stay whole."""
        short=[0.]*20;torn=[0.]*20;short[4]=.0594;torn[4]=1.
        for wear in (False,True):
            car=A.Assembly();row={'link_out.4':(2e4,0.,1)}
            if wear:car.heard(row,.2);self.assertEqual(car.harm['tie.fl']['kind'],'broken')
            car.damage(dict(link_shortening=short,link_fractured=torn,**({} if wear else dict(joints=row))))
            self.assertEqual(list(car.harm),['tie.fl']);self.assertEqual((car.harm['tie.fl']['kind'],car.harm['tie.fl']['length']),('broken',-.0594))
            self.assertTrue(all(car.screws[f][3]==1 for f in A.PARTS['tie.fl']['fasteners']));self.assertEqual(car.joint('link_out.4'),[0.]*4);self.assertFalse(car.inspect()['ready']);self.assertIn('Tie rod, front left: torn apart',texts(car))
            s=car.spec();self.assertGreaterEqual(s['link_set'][4],s['link_len'][4]*(1-math.cos(.5)))
            car.act(dict(op='service',scope=['tie.fl']));self.assertEqual(outcome(car),outcome(A.Assembly()))
        car=A.Assembly();car.damage(dict(joints={'link_out.4':(1.01*car.joint('link_out.4')[3],0.,1)}));self.assertEqual(car.harm['tie.fl']['kind'],'broken')                # pulled apart
    def test_old_save(self):
        """Before the engine bent the links, the length stood in link_len."""
        car=A.Assembly(dict(parts={'tie.rl':dict(damage=dict(kind='bent',amount=.2,length=-.004)),'tie.fr':dict(damage=dict(kind='broken',amount=1.))}));new=A.Assembly().spec();s=car.spec()
        self.assertEqual(s['link_len'],new['link_len']);self.assertEqual([(n,x) for n,x in enumerate(s['link_set']) if x],[(14,.004)]);self.assertEqual(car.joint('link_in.9'),[0.]*4);self.assertIn('Toe link, rear left: bent, 4.0 mm too short',texts(car))
    def test_bolts(self):
        # Overload where bolts are the weakest member: they stretch by the slip over the length they can give.
        car=A.Assembly();ids=['rim.fl.s%d'%i for i in range(1,6)];s=A.SCREWS[ids[0]];room=s['breakTurns']*s['pitch']*1e-3
        car.damage(dict(joints={'wheel.0':(car.joint('wheel.0')[2]*1.01,room/4,0)}));self.assertAlmostEqual(car.screws[ids[0]][3],.75,places=6);self.assertLess(car.screws[ids[0]][1],A.CLAMP[ids[0]])
        self.assertTrue(any(t.startswith('Rim, front left: 5 wheel nuts') for t in texts(car)),texts(car))
        car=A.Assembly();car.damage(dict(joints={'coil_top.1':(3e5,0,1)}));self.assertEqual(car.screws['damper.fr.upper'],[0.,0.,0.,0.]);self.assertEqual(car.joint('coil_top.1'),[0.]*4);self.assertTrue(car.on['damper.fr'])
        self.assertEqual(car.screws['damper.fr.lower'],list(A.RIGHT['damper.fr.lower']))
    def test_wheel_torn_off(self):
        car=A.Assembly();car.damage(dict(joints={'wheel.1':(4e5,0,1)}))
        self.assertFalse(car.on['rim.fr'] or car.on['tyre.fr']);self.assertTrue(car.on['caliper.fr'] and car.on['disc.fr'] and car.on['rim.fl']);self.assertEqual(car.screws['rim.fr.s1'][3],0.);self.assertIn('Rim, front right: torn off',texts(car))
        car=A.Assembly();car.damage(dict(joints={'hub.1':(4e5,0,1)}));self.assertFalse(car.on['disc.fr'] or car.on['hub.fr']);self.assertTrue(car.on['caliper.fr'])
        with self.assertRaises(ValueError):car.act(dict(op='fit',id='bell.fr'))               # the hub comes first
        car.act(dict(op='fit',id='hub.fr'));car.act(dict(op='fit',id='bell.fr'))
        with self.assertRaises(ValueError):car.act(dict(op='fit',id='disc.fr'))               # the caliper is in the way
        car.act(dict(op='service',scope='all'));self.assertEqual(car.state(),A.Assembly().state())
    def test_wear_collects_for_damage(self):
        car=A.Assembly();limit=car.joint('link_in.4')[2]
        for slip in (.001,.0005):car.heard({'link_in.4':(limit*1.02,slip,0)},.2)
        
        car.damage({});self.assertAlmostEqual(math.hypot(*car.moved('pickup_tie.fl',0)),.0015,places=5);self.assertNotIn('tie.fl',car.harm);self.assertEqual(car.damage({})['damage'],[])
class Crash(unittest.TestCase):
    def hit(self,zone,x):
        z=[0.]*8;z[zone]=x;car=A.Assembly();car.damage(dict(damage=z));return car
    def test_energy_is_spent(self):
        for energy in (2e3,2e4,8e4):
            car=A.Assembly();dent=car.dent;used=[]
            def count(i,mode,amount,more,*x):
                rate=damage.EXPOSED[damage.kind_of(i)][0];used.append(more*rate*A.VARIANT[i,car.variant[i]]['mass']);self.assertLessEqual(amount,1.0001);dent(i,mode,amount,more,*x)
            car.dent=count;left=car.crush((1.1,.35,2.33),energy)
            self.assertLess(left,20);self.assertLessEqual(sum(used),energy);self.assertGreater(sum(used),.8*energy)      # the rest went into parts that sprang back
    def test_road_under_the_car(self):
        """The same blow in the same place: the road reaches the splitter or the floor, never the glass or a wheel arch."""
        for point in ([-.08,.2,-.1],[1.03,.13,1.67]):
            for energy in (1000.,20e3):
                car=A.Assembly();car.damage(dict(impacts=[dict(point=point,energy=energy,under=True)]))
                self.assertTrue(car.harm);self.assertLessEqual({damage.kind_of(i) for i in car.harm},damage.UNDER)
    def test_place_and_size(self):
        front=self.hit(0,.3);self.assertTrue(all(BOOK.box[i][1][2]>-.4 for i in front.harm),[i for i in front.harm]);self.assertIn('front_clam',front.harm)
        rear=self.hit(3,.3);self.assertIn('rear_clam',rear.harm);self.assertNotIn('front_clam',rear.harm)
        sizes=[len(self.hit(0,x).harm) for x in (0,.003,.05,.3,1.)];self.assertEqual(sizes[:2],[0,0]);self.assertEqual(sizes,sorted(sizes));self.assertGreater(sizes[-1],15)
        swap=lambda i:i.replace('.fl','.XX').replace('.fr','.fl').replace('.XX','.fr') if i[-2:] in('fl','fr') else i[:-1]+{'l':'r','r':'l'}[i[-1]] if i[-2:] in('.l','.r') else i
        self.assertEqual({swap(i):h['amount'] for i,h in self.hit(0,.6).harm.items() if i!='battery'},{i:h['amount'] for i,h in self.hit(1,.6).harm.items()})      # mirrored
        car=A.Assembly();car.damage(dict(impacts=[dict(point=[1.1,.5,.1],energy=9e3)]));self.assertIn('door.l',car.harm);self.assertNotIn('front_clam',{i for i,h in car.harm.items() if h['amount']>.5})
    def test_every_damage_shows(self):
        base=outcome(A.Assembly());dead=[];n=0
        for i in A.PARTS:
            k=damage.kind_of(i)
            if k not in damage.EXPOSED:continue
            car=A.Assembly();car.dent(i,damage.EXPOSED[k][1],.4,.4,(0,0,-1.),(1.1,.35,2.33));n+=1
            if outcome(car)==base:dead.append(i)
            self.assertIn(i,car.harm);self.assertIn(car.fault(i),texts(car))
            back=A.Assembly(json.loads(json.dumps(car.save())));self.assertEqual(back.state(),car.state());self.assertEqual(outcome(back),outcome(car))
        self.assertEqual(dead,[]);print(f'{n} parts can be crushed, and each damage changes the car')
    def test_bent_upright_moves_the_wheel(self):
        car=A.Assembly();b=car.inspect()['sheet'];car.mark('upright.fl','bent',.4,camber=-1.,toe=-1.2);x=car.inspect()['sheet']
        self.assertAlmostEqual(x['camber'][0]-b['camber'][0],-1.,delta=.05);self.assertAlmostEqual(x['toe'][0]-b['toe'][0],-1.2,delta=.05);self.assertAlmostEqual(x['toe'][1],b['toe'][1],delta=.02)
    def test_bad_records(self):
        car=A.Assembly(dict(parts={'tie.fl':dict(damage=dict(kind='bent',amount=9,length=-5,shift='x')),'rim.fl':dict(damage=dict(kind='magic')),'tub':dict(damage='x')}))
        self.assertEqual(car.harm,{'tie.fl':dict(kind='bent',amount=1.,length=-.1)});car.spec();car.inspect()
        A.Assembly().damage(dict(damage=[math.nan]*8,wear=[math.inf]*4,joints={'link_in.0':(math.nan,0,0),'nothing':(1,1,1)}))
class Use(unittest.TestCase):
    def test_wear(self):
        car=A.Assembly()
        for w in (.3,.5):car.damage(dict(wear=[w,0,0,0],pad_wear=[w*.01]*4,disc_wear=[w*1e-3,0,0,0]))
        self.assertAlmostEqual(car.worn['tyre.fl'],.65);self.assertAlmostEqual(car.spec()['tyre_tread'][0],.005*.35);self.assertAlmostEqual(car.spec()['pad_depth'][3],.011-.008);self.assertLess(car.spec()['disc_mass'][0],car.spec()['disc_mass'][1])
        car.damage(dict(burst=[0,0,1,0],fuel=7.45));self.assertEqual(car.spec()['tyre_burst'],[0,0,1,0]);self.assertAlmostEqual(car.spec()['fuel'][0],7.45,places=2);self.assertIn('Tyre, rear left: burst',texts(car))
    def test_heat(self):
        for temps,part in ((dict(coolant_temp=131,oil_temp=140),'head_gasket.l'),(dict(coolant_temp=100,oil_temp=172),'crankshaft')):
            car=A.Assembly();h=car.spec()['engine_health'][0];car.damage(dict(engine_health=.8*h,**temps));self.assertIn(part,car.harm);self.assertAlmostEqual(car.spec()['engine_health'][0],.8*h,delta=1e-3)
            car.damage(dict(engine_health=.4*h,**temps));self.assertAlmostEqual(car.spec()['engine_health'][0],.4*h,delta=1e-3)
        car=A.Assembly();car.damage(dict(disc_temp=[800,600,0,0]));self.assertEqual(list(car.harm),['disc.fl']);self.assertAlmostEqual(car.harm['disc.fl']['amount'],.5)
class Repair(unittest.TestCase):
    def off(self,car,i):
        for u in A.USERS.get(i,[]):
            if car.on[u]:Repair.off(self,car,u)
        for f in A.PARTS[i]['fasteners']:
            if car.screws[f][0]>0:car.act(dict(op='turn',id=f,tool='bar' if A.SCREWS[f]['head'] in('hex','nut') else 'gun',turns=-100))
        car.act(dict(op='remove',id=i))
    def test_by_hand(self):
        car=A.Assembly();new=car.tube('tie.fl')[0];car.fold('tie.fl',.003)
        with self.assertRaises(ValueError):car.act(dict(op='repair',id='tie.fl'))                             # still on the car
        self.off(car,'tie.fl');car.act(dict(op='fit',id='tie.fl',variant='steel'));self.assertEqual(car.harm['tie.fl']['length'],-.003)      # the old part goes back bent
        self.off(car,'tie.fl');car.act(dict(op='repair',id='tie.fl'));car.act(dict(op='fit',id='tie.fl'))
        for f in A.PARTS['tie.fl']['fasteners']:car.act(dict(op='torque',id=f,tool=WRENCH[f],target=A.SCREWS[f]['torque']))
        self.assertAlmostEqual(car.harm['tie.fl']['length'],-.00015);self.assertTrue(.5*new<car.tube('tie.fl')[0]<.99*new);self.assertLess(car.spec()['link_tube'][4*4+3],700e6);self.assertAlmostEqual(car.spec()['link_set'][4],.00015);self.assertTrue(car.inspect()['ready'])
        with self.assertRaises(ValueError):car.act(dict(op='repair',id='tie.fl'))
        self.off(car,'tie.fl');car.act(dict(op='fit',id='tie.fl',new=True));self.assertNotIn('tie.fl',car.harm);self.assertIn('damage',A.Assembly(dict(parts={'tub':dict(damage=dict(kind='cracked',amount=.3))})).state()['parts']['tub'])
        for i,h,v in (('tie.fl','bent','titanium'),('rim.fl','bent','magnesium'),('windscreen','broken',None),('radiator','cracked',None)):
            car=A.Assembly();car.variant[i]=v or car.variant[i];car.mark(i,h,.2);self.off(car,i)
            with self.assertRaises(ValueError):car.act(dict(op='repair',id=i))
    def wreck(self):
        car=A.Assembly();L=car.joint('link_in.5')[2]
        car.damage(dict(damage=[.5,.2,0,.1,.3,0,0,0],wear=[.4]*4,burst=[1,0,0,0],disc_temp=[760]*4,engine_health=.7,oil_temp=170,joints={'wheel.0':(4e5,0,1),'link_in.7':(9e4,.004,0),'link_in.5':(3e5,.01,1),'coil_bottom.2':(4e5,0,1),'aero.7':(1e5,0,1)}));return car
    def test_service_does_it_all(self):
        car=self.wreck();self.assertGreater(len(car.harm),20);self.assertFalse(car.inspect()['ready']);twin=A.Assembly(car.save())
        # A twin wreck follows the recorded steps by hand.
        r=car.act(dict(op='service',scope='all',record=True));self.assertTrue(car.inspect()['ready']);self.assertEqual({h['kind'] for h in car.harm.values()}|{'repaired'},{'repaired'})
        self.assertTrue(all(t.endswith('weaker than new') for t in texts(car)))
        for i in list(car.harm):self.assertIn(i,('tub','subframe_front','subframe_rear'))
        for o in json.loads(json.dumps(r['ops'])):twin.act(o)
        self.assertEqual(twin.state(),car.state());car.harm={};car.act(dict(op='service',scope='all'));self.assertEqual(car.state(),A.Assembly().state());self.assertLess(max(abs(x-y) for x,y in zip(car.spec()['torque_nm'],A.Assembly().spec()['torque_nm'])),.5)      # new journals and shells are a few um off
        car.serial={};car.cache=None;self.assertEqual(outcome(car),outcome(A.Assembly()))
        self.assertGreater(len(r['work']),25);self.assertGreater(r['seconds'],300);self.assertIn('Tyre, front left: new part fitted',[w['text'] for w in r['work']]);self.assertEqual(car.act(dict(op='service'))['work'],[])
    def test_pit_stop(self):
        car=A.Assembly();car.damage(dict(wear=[.5]*4));r=car.act(dict(op='service',scope='wheels',wheels=True));self.assertEqual(len(r['work']),4);self.assertEqual(car.state(),A.Assembly().state())
        self.assertTrue(15<r['seconds']<60,r['seconds']);one=A.Assembly();one.damage(dict(wear=[.5]*4));alone=one.act(dict(op='service',scope='wheels',wheels=True,crew=1))['seconds'];self.assertTrue(3.7*r['seconds']<alone<=4*r['seconds'])      # rear tyres are heavier
        car.damage(dict(wear=[.5]*4,fuel=5.));r=car.act(dict(op='service',scope='wheels',variants={'tyre.'+c:'wet' for c in CORNERS},adjusters={'fuel':60}));self.assertEqual(car.set['fuel'],60);self.assertEqual(car.variant['tyre.rr'],'wet')
        with self.assertRaises(ValueError):car.act(dict(op='service',scope=['nothing']))
        with self.assertRaises(ValueError):car.act(dict(op='service',variants={'tyre.fl':'cheese'}))
    def test_speed(self):
        t=time.process_time()
        for _ in range(5):self.wreck()
        self.assertLess((time.process_time()-t)/5,.06)
        cars=[self.wreck() for _ in range(5)];t=time.process_time();[c.act(dict(op='service',scope='all')) for c in cars];self.assertLess((time.process_time()-t)/5,.3)      # the engine turns each of about 900 screws by itself
class Bent(unittest.TestCase):
    def test_a_bent_upright_leans_the_wheel_the_same_in_the_garage_and_on_the_road(self):
        import numpy as np
        from arena import pack,spot
        from engine import World
        def road(car):
            r=np.zeros((500,5));r[:,0]=np.arange(500)*4.;w=World(r);c=w.car_add(pack(car.spec()),200.,0.,20.)
            for k,v in car.installed_joints().items():w.car_joint(c,spot(k),v)
            for _ in range(150):w.car_input(c,(0.,)*8);w.world_step(.005)
            s=w.car_state(c);return s['camber_deg'][0],s['toe_deg'][0]
        whole,bent=A.Assembly(),A.Assembly();bent.harm['upright.fl']=dict(kind='bent',amount=.5,camber=-1.5,toe=-1.8)
        a,b=(c.inspect()['sheet'] for c in (whole,bent));(ca,ta),(cb,tb)=road(whole),road(bent)
        self.assertAlmostEqual(cb-ca,-1.5,delta=.15);self.assertAlmostEqual(tb-ta,-1.8,delta=.2)
        self.assertAlmostEqual(b['camber'][0]-a['camber'][0],cb-ca,delta=.15);self.assertAlmostEqual(b['toe'][0]-a['toe'][0],tb-ta,delta=.2)
class Dented(unittest.TestCase):
    def test_a_rim_dent_from_the_road_stays_until_it_is_repaired(self):
        from arena import Room,Car,Journal
        import pit,tempfile,pathlib
        with tempfile.TemporaryDirectory() as tmp:
            room=Room(True,Journal(pathlib.Path(tmp)/'race.db'));a=Car('Test',2,owner='test',external=True,assembly=A.Assembly());room.cars.append(a);room.place(a)
            a.raw=dict(a.raw,rim_crush_m=[.0031,0.,0.,0.]);told=a.settle(room=room)
            self.assertEqual(told,[dict(part='rim.fl',text='Rim, front left: dented, 3.1 mm')]);self.assertEqual(a.settle(room=room),[])       # told once
        car=A.Assembly(json.loads(json.dumps(a.assembly.save())));self.assertEqual(car.harm,{'rim.fl':dict(kind='bent',amount=.155,dent=.0031)})
        x=car.inspect();self.assertTrue(x['ready']);self.assertIn('Rim, front left: dented, 3.1 mm',texts(car));self.assertEqual(car.spec()['tyre_gas_mass'],A.Assembly().spec()['tyre_gas_mass'])   # it still seals
        car.damage(dict(rim_crush=[.001]*4));self.assertEqual([car.harm['rim.'+c]['dent'] for c in A.CORNERS],[.0031,.001,.001,.001])                 # the deepest counts
        done,jobs,_,seconds,left=pit.work(a.assembly,dict(repair=True),20.,10.);self.assertEqual((done.harm,left,jobs),({},[],['1 repair']));self.assertLess(seconds,60)      # a complete wheel
        whole=A.Assembly(a.assembly.save());whole.act(dict(op='service',scope='all'));self.assertEqual(whole.harm,{})
        Repair.off(self,car,'rim.fl');car.act(dict(op='repair',id='rim.fl'));self.assertEqual(car.harm['rim.fl']['kind'],'repaired');self.assertAlmostEqual(car.harm['rim.fl']['dent'],.000155)
        car.damage(dict(rim_crush=[0.,.05,0.,0.]));self.assertEqual(car.harm['rim.fr']['kind'],'broken');self.assertFalse(car.inspect()['ready'])
class Drawn(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'),'needs Node.js')
    def test_dents_are_drawn_a_little_in_each_picture(self):
        """The page bends the panels over several pictures: the same shape in the end, no panel half done, and no blow lost."""
        race=Path(__file__).resolve().parent/'race'
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);shutil.copytree(race/'shop',d/'shop');(d/'assets').mkdir();(d/'package.json').write_text('{"type":"module"}')
            for f in race.glob('*.js'):shutil.copy(f,d)
            shutil.copy(race/'assets/three.js',d/'assets');shutil.copy(race.parent/'test_dents.mjs',d);r=subprocess.run(['node',d/'test_dents.mjs',d],capture_output=True,text=True,timeout=120)
            self.assertEqual(r.returncode,0,(r.stderr or r.stdout)[-1500:])
class Builds(unittest.TestCase):
    def test_builds(self):
        base=A.Assembly();b=base.spec();sheet=base.inspect()['sheet'];made={}
        for n in builds.BUILDS:
            ops=json.loads(json.dumps(builds.operations(n)));car=A.Assembly();[car.act(o) for o in ops];made[n]=car;x=car.inspect();self.assertTrue(x['ready']);self.assertEqual(x['problems'],[],n)
            self.assertTrue({o['op'] for o in ops}<={'turn','torque','remove','fit','adjust'})
            v,s=builds.target(n);self.assertEqual(car.variant,v)
            for i in s:self.assertAlmostEqual(car.set[i],s[i],delta=1e-3,msg=i)
        self.assertEqual(made['standard'].state(),base.state())
        s,h=made['sprint'].spec(),made['sprint'].inspect()['sheet'];self.assertGreater(s['tyre_mu'][0],b['tyre_mu'][0]);self.assertLess(h['total_mass'],sheet['total_mass']-20);self.assertGreater(h['power_kw'],sheet['power_kw']+10);self.assertGreater(sum(h['downforce_250']),1.05*sum(sheet['downforce_250']))
        s=made['endurance'].spec();self.assertAlmostEqual(s['fuel'][0],85*.745);self.assertLess(s['tyre_wear_rate'][2],.7*b['tyre_wear_rate'][2]);self.assertGreater(s['core'][0],b['core'][0]);self.assertLess(s['limiter'][0],b['limiter'][0])
        s=made['drift'].spec();self.assertGreater(s['rack_max'][0],b['rack_max'][0]+.014);self.assertGreater(s['diff_preload'][0],2000);self.assertEqual((s['tc_on'],s['esc_gain']),([0.],[0.]));self.assertGreater(s['tyre_mu'][0],s['tyre_mu'][2]);self.assertLess(made['drift'].inspect()['sheet']['camber'][0],-3.4)
        s,h=made['wet'].spec(),made['wet'].inspect()['sheet'];self.assertGreater(s['tyre_tread'][0],b['tyre_tread'][0]);self.assertLess(h['frequency'][0],sheet['frequency'][0]-.2);self.assertLess(s['throttle_map'][1],b['throttle_map'][1]);self.assertLess(h['brake_front'],sheet['brake_front'])
        for n,car in made.items():
            for t in car.inspect()['sheet']['toe'][2:]:self.assertTrue(-.01<t<.4,(n,t))      # no toe-out behind
        # From one build to another, and from a wreck.
        car=made['drift'];car.act(dict(op='build',id='wet'));self.assertEqual(car.state(),made['wet'].state())
        with self.assertRaises(ValueError):car.act(dict(op='build',id='banana'))
class Hits(unittest.TestCase):
    """What the engine says about a crash is what happened to the car, however seldom somebody asks."""
    def crash(self,s,side,v,read):
        """Into the rail with the wheel turned; what was named, and the momentum lost square to the rail, over .12 s from the first touch; how fast it touched."""
        from arena import TRACK,World,pack,spot
        import circuit,numpy as np
        w=World(TRACK);car=A.Assembly();c=w.car_add(pack(car.spec()),s,0.,v);named=0.;first=None;fast=0.
        for k,x in car.installed_joints().items():w.car_joint(c,spot(k),x)
        car.board(w,c);w.car_input(c,(side*.5,)+(0.,)*7)
        def speed(a):
            q,x,y,z=a['quaternion'];turn=np.array([[1-2*(y*y+z*z),2*(x*y-q*z),2*(x*z+q*y)],[2*(x*y+q*z),1-2*(x*x+z*z),2*(y*z-q*x)],[2*(x*z-q*y),2*(y*z+q*x),1-2*(x*x+y*y)]]);return turn@np.array(a['velocity'])
        for n in range(8000):
            a=w.car_state(c);w.world_step(read);E=[e for e in w.world_events() if e[1]==-1];self.assertLess(len(E),2)
            if E and first is None:
                first=n;i=int(a['s']//4);t=circuit.center[i+1]-circuit.center[i];t/=np.linalg.norm(t);out=np.array([-t[1],0,t[0]])*(1 if a['y']>0 else -1);u=speed(a);all_=np.array(a['momentum'])
            named+=sum(e[3] for e in E);fast=max([fast,*(e[2] for e in E if (n-first)*read<=.02)])      # later the tail comes round, faster than that
            if first is not None and (n-first)*read>=.12-1e-9:break
        b=w.car_state(c);return named,float((all_-np.array(b['momentum']))@out),fast,float(u@out),b['jolt']
    def test_named_impulses_are_the_momentum_that_the_car_loses(self):
        """65 and 85 m/s, both sides; in the second a wheel comes off, stays in its arch and hands the push of the rail on. Of all that belongs to the car: engine and loosened parts still swing
        when the shell has already stopped. What is left is the push of the tyres on the road."""
        for job in ((500.,-1,65.),(400.,1,85.),(1000.,1,65.),(5000.,1,85.)):
            named,lost,fast,into,_=self.crash(*job,.0005);self.assertLess(abs(named-lost),.08*lost,(job,named,lost));self.assertLess(abs(fast-into),.2*into,(job,fast,into))
    def test_a_loose_engine_stays_in_its_bay(self):
        """Head-on into the rail at 45 m/s, 50 m before the tightest bend: whether the mounts hold or are undone beforehand, nothing of the engine that weighs more than 3 kg goes through
        a part that is still attached. With the mounts undone it moves, but not farther than the room round it."""
        from arena import TRACK,World,pack,spot
        from parts import holding as H
        import circuit,random,numpy as np
        name=list(H.PARTS)
        for loose in (False,True):
            r=random.Random(1);w=World(TRACK);car=A.Assembly();steer=r.uniform(-.02,.02);c=w.car_add(pack(car.spec()),float(np.argmax(np.abs(circuit.bend))*circuit.STEP-50),r.uniform(-.3,.3),45.)
            for k,x in car.installed_joints().items():w.car_joint(c,spot(k),x)
            car.board(w,c)
            if loose:
                for k in range(4):w.car_joint(c,spot('engine_mount.%d'%k),[1,0,1,1])
            for n in range(120):
                w.car_input(c,[steer]+[0.]*7);w.world_step(.025);off,passed=w.world_passed(c)
                big=[(name[p],name[m]) for p,m in passed if H.BASE[name[p]]==5 and H.BASE[name[m]]==0 and H.PARTS[name[p]]['mass']>3]
                self.assertEqual(big,[],(loose,n*.025));self.assertLess(np.linalg.norm(off),.15,(loose,n*.025))
            self.assertLess(np.linalg.norm(w.car_state(c)['velocity']),25.)
    def test_a_wreck_lies_until_something_touches_it(self):
        """50 m/s into the rail. After some seconds not one figure of its motion changes any more, though the engine still runs; a hand on a joint or another car that runs into it moves it again."""
        from arena import TRACK,World,pack,spot
        import numpy as np
        w=World(TRACK);car=A.Assembly();c=w.car_add(pack(car.spec()),8160.,0.,50.)
        for k,x in car.installed_joints().items():w.car_joint(c,spot(k),x)
        car.board(w,c);speed=lambda:float(np.linalg.norm(w.car_state(c)['velocity'])+np.linalg.norm(w.car_state(c)['angular_velocity']))
        def lies(most):
            for n in range(round(most/.025)):
                w.car_input(c,[.05]+[0.]*7);w.world_step(.025)
                if speed()==0:return True
            return False
        self.assertTrue(lies(30.));at=np.array(w.car_state(c)['position'])
        for _ in range(40):w.world_step(.025)
        self.assertEqual(float(np.abs(np.array(w.car_state(c)['position'])-at).max()),0.)
        k,x=next(iter(car.installed_joints().items()));w.car_joint(c,spot(k),x);w.world_step(.025);self.assertGreater(speed(),0);self.assertTrue(lies(10.))
        a=w.car_state(c);d=w.car_add(pack(A.Assembly().spec()),float(a['s'])-12.,float(a['y']),15.);before=np.array(a['position']);far=0.
        for _ in range(60):w.car_input(d,[0.]*8);w.world_step(.025);far=max(far,float(np.linalg.norm(np.array(w.car_state(c)['position'])-before)))
        self.assertGreater(far,.05)
    def test_no_record_is_lost_between_two_readings(self):
        from arena import TRACK,World,pack
        sums=[]
        for read in (.0005,.1):
            w=World(TRACK);c=w.car_add(pack(A.Assembly().spec()),500.,0.,65.);w.car_input(c,(-.5,)+(0.,)*7);rows=[]
            for _ in range(round(1.5/read)):w.world_step(read);rows+=w.world_events()
            sums+=[[(sum(e[3] for e in rows if e[1]==kind),max(e[2] for e in rows if e[1]==kind)) for kind in (-1,-2)]]
        for (a,fast),(b,quick) in zip(*sums):self.assertGreater(a,100);self.assertAlmostEqual(a/b,1,delta=1e-9);self.assertAlmostEqual(fast,quick,delta=1e-9)
    def test_jolt_is_the_change_of_speed(self):
        """Never more than the car lost in all; a car that only drives and brakes hard stays far below the 11 m/s that end a race."""
        *_,jolt=self.crash(500.,-1,65.,.0005);self.assertTrue(8<jolt<20,jolt)
        from arena import World,pack
        w=World();c=w.car_add(pack(A.Assembly().spec()),0.,0.,60.);w.car_input(c,(0.,0.,1.)+(0.,)*5);most=0
        for _ in range(100):w.world_step(.025);most=max(most,w.car_state(c)['jolt'])
        self.assertTrue(1.5<most<4,most)
class Rail(unittest.TestCase):
    def test_behind_it_is_nothing(self):
        """A car that is already on the other side of the rail, 14 m or 60 m from the middle of the road, touches it no more, however it leans, whole or with its links undone."""
        import sys;from pathlib import Path;import engine as E;from engine import pack
        course=str(Path(__file__).resolve().parents[1]/'loop_benchmark')
        if course not in sys.path:sys.path.insert(0,course)
        import wall
        links=[i for i,s in A.SCREWS.items() if (s['joint'] or '').startswith('link_')]
        for y in (14.,60.):
            for undone in (False,True):
                w=E.World(wall.road(0));car=A.Assembly()
                if undone:
                    for i in links:car.screws[i]=[0.,0.,0.,-1.]
                    car.cache=None
                c=w.car_add(pack(car.spec()),wall.START,y,20.);touched=[]
                for n,x in car.installed_joints().items():k,_,q=n.partition('.');w.car_joint(c,E.JOINTS[k].start+int(q),x)
                car.board(w,c)
                for _ in range(120):w.car_input(c,[0.]*8);w.world_step(.025);touched+=[e for e in w.world_events() if e[1]==-1]
                self.assertEqual(touched,[],(y,undone))
class Threads(unittest.TestCase):
    CRASH="""
import hashlib,numpy as np;import assembly as A;from arena import TRACK,World,pack,spot
w=World(TRACK);C=[]
for k in range(2):
    car=A.Assembly();c=w.car_add(pack(car.spec()),8160.-6.5*k,.5*k,60.+4*k);C.append(c)
    for n,x in car.installed_joints().items():w.car_joint(c,spot(n),x)
    car.board(w,c)
for n in range(110):
    for c in C:w.car_input(c,[0.,1.]+[0.]*6)
    w.world_step(.025)
all_=[w.world_loose(2000)]+[np.ravel(np.array(x,float)) for c in C for x in (*w.car_state(c).values(),*w.car_held(c)[:2],w.car_ties(c))]
print(len(all_[0]),hashlib.sha256(b''.join(np.ascontiguousarray(x).tobytes() for x in all_)).hexdigest())
"""
    def test_the_same_crash_with_any_number_of_threads(self):
        """Two cars into the rail at 60 m/s: after 2.75 s the cars, every part in them and what lies about are where they are and go as they go to the last bit the same with one thread, two, three and four."""
        import os,subprocess,sys
        out={n:subprocess.run([sys.executable,'-c',self.CRASH],env={**os.environ,'BLUE_THREADS':str(n)},cwd=os.path.dirname(os.path.abspath(__file__)),capture_output=True,text=True,check=True).stdout for n in (1,2,3,4)}
        self.assertGreater(int(out[1].split()[0]),20);self.assertEqual(len(set(out.values())),1,out)
if __name__=='__main__':unittest.main()
