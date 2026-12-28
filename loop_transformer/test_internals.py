"""The inside of the engine: assembly, measuring, and what a wrong assembly does. Run python3 test_internals.py."""
import json, math, os, unittest
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS'):os.environ.setdefault(k,'1')
import assembly as A
import engine as E
import internals as I
from workshop import UNDO
from parts.internals import HEAD
def new(seed=7):return A.Assembly(seed=seed)
def service(car,scope,**k):return car.act(dict(op='service',scope=scope,**k))
def undo(car,part):
    """Take a part off with everything in its way, as an owner does."""
    if not car.on[part]:return
    for p in [part,*(r for r in I.RIDES.get(part,()) if car.on[r])]:
        for n in I.USERS.get(p,()):
            if car.on[n] and I.rider(n)!=part:undo(car,n)
    for f in A.PARTS[part]['fasteners']:car.act(dict(op='turn',id=f,tool=UNDO[f],turns=-100))
    car.act(dict(op='remove',id=part))
def fit(car,part):
    for n in A.PARTS[part]['needs']:
        if not car.on[n]:fit(car,n)
    car.act(dict(op='fit',id=part))
def run(car,seconds,speed=20.,gear=2,gas=1.):
    """Drive the car straight on in one gear and return the last state."""
    w=E.World();w.car_add(E.pack(car.spec()),speed=speed)
    for k,(name,row) in enumerate(car.installed_joints().items()):w.car_joint(0,k,row)
    for _ in range(max(1,round(seconds/.05))):w.car_input(0,[0.,gas,0.,gear,0.,0.,0.,0.]);w.world_step(.05)
    return w.car_state(0)
def share(state):return state['engine_health']
class Valves(unittest.TestCase):
    def test_delivered(self):
        """Nominal everywhere: every gauge reads inside its range, and the engine makes what engines of its size make."""
        car=new();s=car.spec()
        # Mean effective pressure of four litres, bar: 11 to 13 breathing by itself, and for each bar in the plenum 9 to 11 with turbochargers on 98 octane (published engines, engine/NOTES.md).
        bar=lambda x:x*4*math.pi/A.SWEPT/1e5
        self.assertTrue(10.<bar(max(s['torque_low']))<13.,bar(max(s['torque_low'])));self.assertTrue(9.<bar(max(s['torque_nm']))/1.813<11.5,bar(max(s['torque_nm'])))
        undo(car,'cam_cover.l');undo(car,'cam_cover.r')
        for g in I.GAUGES:
            if g.startswith(('lash','lobe')):
                m=car.act(dict(op='measure',id=g))['measured'];self.assertTrue(m['ok'],m);self.assertEqual(set(m),{'id','value','unit','low','high','ok'})
        self.assertEqual(new().save(),{'parts':{},'screws':{},'adjusters':{}})
    def test_gauge_needs_access(self):
        car=new()
        with self.assertRaisesRegex(ValueError,'cam cover'):car.act(dict(op='measure',id='lash.1i1'))
        with self.assertRaisesRegex(ValueError,'Remove bucket tappet'):car.act(dict(op='adjust',id='shim.1i1',value=2.4))
        undo(car,'tappet.1i1');car.act(dict(op='adjust',id='shim.1i1',value=2.4));self.assertAlmostEqual(car.lash('1i1'),.30)
    def test_new_valve_needs_its_shim(self):
        """A new valve has a tip height of its own. The same garage draws the same one after a restart; another garage another."""
        car=new();undo(car,'valve.3e1');car.act(dict(op='fit',id='valve.3e1',new=True));fit(car,'shim.3e1');gap=car.lash('3e1');self.assertNotAlmostEqual(gap,.30,places=3);self.assertLess(abs(gap-.30),.061)
        self.assertEqual(A.Assembly(json.loads(json.dumps(car.save()))).lash('3e1'),gap)
        other=new(8);undo(other,'valve.3e1');other.act(dict(op='fit',id='valve.3e1',new=True));fit(other,'shim.3e1');self.assertNotEqual(other.lash('3e1'),gap)
    def test_crew_sets_the_lash(self):
        car=new();ids=[i for i in A.PARTS if i.startswith('valve.')]
        for i in ids:car.worn[i]=.9
        r=service(car,ids,record=True);self.assertTrue(car.inspect()['ready'],car.inspect()['problems'][:3])
        for i in ids:self.assertLessEqual(abs(car.lash(i[6:])-I.LASH[i[7]]),.0261);self.assertEqual(car.serial[i],1)
        self.assertGreater(sum(o['op']=='adjust' for o in r['ops']),3)
    def test_head_comes_off_whole(self):
        """The valves travel on their head and come back as they were; a new head is bare."""
        car=new();car.worn['valve.1e1']=.3;undo(car,'head.l');self.assertFalse(car.on['valve.1e1']);self.assertTrue(car.part('valve.1e1')['kit'])
        car=A.Assembly(car.save());self.assertEqual(car.kit['valve.1e1'],'head.l');car.act(dict(op='fit',id='head.l'));self.assertTrue(car.on['valve.1e1']);self.assertEqual(car.worn['valve.1e1'],.3);self.assertEqual(car.kit,{})
        car.act(dict(op='remove',id='head.l'));r=car.act(dict(op='fit',id='head.l',new=True));self.assertFalse(car.on['valve.1e1']);self.assertNotIn('kit',r['changed']['parts']['valve.1e1'])
        service(car,'all');self.assertEqual(car.inspect()['problems'],[])
    def test_old_save(self):
        """A save from before these parts existed: springs came as one part per head, and a car in pieces stays in pieces."""
        car=A.Assembly({'parts':{'valve_springs.l':{'variant':'race'}},'screws':{},'adjusters':{},'steps':{}});self.assertEqual(car.variant['valve_spring.1i1'],'race');self.assertEqual(car.variant['valve_spring.2i1'],'standard')
        self.assertTrue(car.inspect()['ready'])
        off=['cam_cover.l','cam_intake.l','cam_exhaust.l','cam_sprocket_intake.l','cam_sprocket_exhaust.l','timing_chain','timing_cover','head.l']
        car=A.Assembly({'parts':{i:{'on':False} for i in off}});self.assertFalse(car.on['valve.1i1']);service(car,'all');self.assertEqual(car.inspect()['problems'],[])
    def test_what_stays_on_after_a_crash_is_saved(self):
        """A disc torn off leaves its caliper on the upright, in new saves and in those from before the engine had these parts."""
        car=new();car.on['disc.fl']=False;car.on['tappet.1i1']=False;back=A.Assembly(car.save());self.assertEqual(back.on,car.on);self.assertEqual(back.save(),car.save())
        back=A.Assembly({'parts':{'disc.fl':{'on':False}}});self.assertTrue(back.on['caliper.fl'] and back.on['rim.fl'])
    def test_lash_law(self):
        """Too tight: the exhaust valve never shuts when hot, leaks and burns. Too loose: it opens less and lands hard."""
        good=new().cylinder(1);tight=new();tight.set['shim.1e1']=2.75;loose=new();loose.set['shim.1e1']=2.0;t,l=tight.cylinder(1),loose.cylinder(1)
        self.assertLess(t['work'][0],.95*good['work'][0]);self.assertGreater(t['valve_temp'][2],good['valve_temp'][2]+100);self.assertGreater(t['burn_rate'][0],1/86400);self.assertEqual(good['burn_rate'][0],0)
        self.assertGreater(l['seat_speed'][2],3*good['seat_speed'][2]);loose.set['shim.1i1']=loose.set['shim.1i2']=2.;self.assertLess(loose.cylinder(1)['work'][13],.997*good['work'][13]);self.assertAlmostEqual(good['valve_temp'][2],1000,delta=15)
        car=new();car.variant['valve.1e1']='titanium';self.assertGreater(car.warm_lash('1e1'),new().warm_lash('1e1'))      # titanium grows less than steel
        end=run(tight,3.,speed=30,gear=3);self.assertGreater(end['valve_burnt'][0],0.);self.assertLess(end['valve_burnt'][1],1e-6)
    def test_float(self):
        """w^2 = F/(m |h''|) on the nose of the cam, by hand: 260 N + 32.0 kN/m of 10 mm, moving mass from the parts, curvature 3.24 L/b^2 plus the ramp's."""
        car=new();r=car.cylinder(1);q='1i1';m=sum(A.VARIANT[p,car.variant[p]]['mass'] for p in ('valve.'+q,'retainer.'+q,'shim.'+q,'tappet.'+q,f'keeper.{q}a',f'keeper.{q}b'))+A.VARIANT['valve_spring.'+q,'standard']['mass']/3
        self.assertAlmostEqual(m,.1075,delta=.001);b=math.radians(72);w=math.sqrt((260+32003*.0100)/(m*(3.24*.010/b**2+.0004)));self.assertTrue(.92<r['float_rpm'][0]/(2*w*30/math.pi)<1)               # a little way off the nose the spring is shorter and lets go first
        for variant,low,high in (('race',1.06,1.2),('light',.8,.95)):
            car=new()
            for v in I.VALVES:car.variant['valve_spring.1'+v]=variant
            k=car.cylinder(1)['float_rpm'][0]/r['float_rpm'][0];self.assertTrue(low<k<high,(variant,k))
        car=new();car.variant['valve.1i1']='titanium';self.assertGreater(car.cylinder(1)['float_rpm'][0],1.07*r['float_rpm'][0])
    def test_missing_keeper_drops_the_valve(self):
        car=new();self.assertEqual(share(run(car,1.)),1.);car.on['keeper.5e1a']=False;s=car.spec()
        self.assertEqual(s['valve_hit_rpm'][4],1.);self.assertLess(s['torque_nm'][8],.88*new().spec()['torque_nm'][8]);end=run(car,1.)
        self.assertEqual(end['valve_bent'],[0,0,0,0,1,0,0,0]);self.assertAlmostEqual(share(end),.875,places=6)
        car.damage(dict(engine_health=end['engine_health'],valve_bent=end['valve_bent'],valve_burnt=end['valve_burnt'],oil_temp=90,coolant_temp=90));self.assertEqual(list(car.harm),['valve.5e1']);self.assertIn('bent',car.fault('valve.5e1'))
    def test_missed_shift(self):
        """First gear at 28 m/s drags the crank past the point where the exhaust valves lose their cams and meet the pistons."""
        car=new();end=run(car,.6,speed=28,gear=1);self.assertEqual(sum(end['valve_bent']),8.);self.assertLess(share(end),.01)
        r=car.damage(dict(engine_health=end['engine_health'],oil_temp=90,coolant_temp=90));self.assertEqual({i[:6] for i in car.harm},{'valve.'});self.assertIn('The engine will not run',[p['text'] for p in car.inspect()['problems']])        # also from a report that does not name the valves
        service(car,'all');self.assertEqual(car.inspect()['problems'],[])
        stiff=new()
        for i in A.PARTS:
            if i.startswith('valve_spring.'):stiff.variant[i]='race'
            if i.startswith('valve.'):stiff.variant[i]='titanium'
        self.assertGreater(stiff.spec()['valve_hit_rpm'][0] or 14000,new().spec()['valve_hit_rpm'][0]+800)
        self.assertEqual(sum(run(new(),3.,speed=12,gear=1)['valve_bent']),0)                 # against the limiter nothing happens
    def test_cam_timing(self):
        """A new sprocket is off by up to 3 degrees, which only the degree wheel shows."""
        car=new();service(car,'cam_cover.l')
        car.serial['cam_sprocket_intake.l']=1;late=car.cam_angle('l','intake');self.assertNotEqual(late,0);undo(car,'cam_cover.l')
        m=car.act(dict(op='measure',id='lobe_centre_intake.l'))['measured'];self.assertAlmostEqual(m['value'],110+late,delta=.26)
    def test_running_wears_the_seats(self):
        car=new();car.running(3600.);small=car.worn['valve.1e1'];self.assertTrue(0<small<.01);loose=new();loose.set['shim.1e1']=2.;loose.running(3600.);self.assertGreater(loose.worn['valve.1e1'],8*small)
        dry=new();dry.on['valve_seal.1i1']=False;dry.running(3600.);self.assertAlmostEqual(dry.set['oil_level'],8-.06,places=3)
class Pistons(unittest.TestCase):
    def test_delivered(self):
        car=new()
        for part in ('head.l','rod_cap.1','plug.1'):undo(car,part)
        for g in ('ring_gap_top.1','ring_gap_second.1'):self.assertTrue(car.act(dict(op='measure',id=g))['measured']['ok'],g)
        undo(car,'con_rod.1');self.assertEqual(car.kit['ring_top.1'],'con_rod.1');fit(car,'con_rod.1');self.assertTrue(car.on['ring_top.1'])
        undo(car,'piston.1');fit(car,'piston.1');self.assertAlmostEqual(car.act(dict(op='measure',id='piston_mass.1'))['measured']['value'],322.)
    def test_new_rings_are_filed(self):
        """A new ring comes .15 mm too tight. Filing only opens it; the crew does it with the feeler gauge."""
        car=new();undo(car,'ring_top.1');car.act(dict(op='fit',id='ring_top.1',new=True));gap=car.ring_gap('top',1);self.assertTrue(.28<gap<.36,gap)
        r=car.act(dict(op='measure',id='ring_gap_top.1'))['measured'];self.assertFalse(r['ok']);self.assertAlmostEqual(r['value'],gap,delta=.0051)
        car.act(dict(op='adjust',id='ring_top.1',value=.15))
        with self.assertRaisesRegex(ValueError,'does not come back'):car.act(dict(op='adjust',id='ring_top.1',value=.05))
        car=new();ids=[i for i in A.PARTS if i.startswith('ring_')]
        for i in ids:car.worn[i]=.5
        service(car,ids);self.assertEqual(car.inspect()['problems'],[])
        for n in range(1,9):
            for k in ('top','second'):self.assertLess(abs(car.ring_gap(k,n)-car.ring_want(k)),.021)
    def test_ring_gap_law(self):
        """Hot gap by hand: 86 mm round, steel ring 200 K and bore 110 K above cold: .47 - 270.2 (12e-6 200 - 14e-6 110) = .238 mm."""
        car=new();r=car.cylinder(1);self.assertAlmostEqual(r['ring_warm'][0]*1e3,.2376,delta=.001);self.assertEqual(r['scuff_rate'][0],0)
        car.serial['ring_top.1']=1;tight=car.cylinder(1);self.assertGreater(tight['work'][0],r['work'][0]);self.assertEqual(tight['scuff_rate'][0],0)       # not filed: a little better, until it is worked harder
        iron=new();iron.variant['block']='iron';iron.serial['ring_top.1']=1;self.assertGreater(iron.cylinder(1)['scuff_rate'][0],.0005)
        car.set['map_boost']=1.3;car.variant.update({'turbo.l':'big','turbo.r':'big'});self.assertGreater(car.cylinder(1,(1.013+1.3)/(1.013+.8))['scuff_rate'][0],0)
        end=run(iron,3.,speed=30,gear=3);self.assertGreater(end['ring_scored'][0],0.);self.assertEqual(end['ring_scored'][1],0.)
        worn=new()
        for k in ('top','second'):worn.worn[f'ring_{k}.1']=.9
        w=worn.cylinder(1);self.assertLess(w['work'][0]/r['work'][0],w['work'][8]/r['work'][8]);self.assertLess(w['work'][0],.985*r['work'][0]);self.assertGreater(worn.leak_down(1),15.)          # blow-by costs most at low revs
        gone=new()
        for k in ('top','second'):gone.on[f'ring_{k}.1']=False
        self.assertLess(gone.cylinder(1)['work'][0],.6*r['work'][0]);self.assertGreater(gone.leak_down(1),95.)
    def test_rod_bolts(self):
        """The cap lifts when .8 of the inertia pull equals the clamp: 0.580 kg (1 + .3007) and 0.298 kg on 43 mm against 57.5 kN."""
        car=new();r=car.cylinder(1);w=math.sqrt(57534/.8/(.043*(.580*1.3007+.298)));self.assertAlmostEqual(r['rod_open_rpm'][0],w*30/math.pi,delta=5)
        light=new();light.variant.update({'con_rod.1':'titanium','wrist_pin.1':'light'});self.assertGreater(light.cylinder(1)['rod_open_rpm'][0],1.1*r['rod_open_rpm'][0])
        loose=new()
        for i in ('con_rod.1.s1','con_rod.1.s2'):loose.screws[i]=[.5,0.,0.,1.]
        self.assertLess(loose.cylinder(1)['rod_break_rpm'][0],r['rod_break_rpm'][0]);end=run(loose,21.,speed=12,gear=2,gas=.35);self.assertEqual(end['rod_failed'][0],1.);self.assertEqual(share(end),0.)
        loose.damage(dict(engine_health=0.,rod_failed=end['rod_failed'],valve_bent=end['valve_bent'],oil_temp=90,coolant_temp=90));self.assertEqual({i for i,h in loose.harm.items() if h['kind']=='broken'},{'con_rod.1','rod_cap.1','piston.1'})
        self.assertFalse(loose.inspect()['ready']);service(loose,'all');self.assertEqual(loose.inspect()['problems'],[])
        self.assertEqual(run(new(),2.)['rod_failed'],[0.]*8)
    def test_masses(self):
        """New pistons and rods are heavier than the drawing by up to 6 and 8 g; the crew takes that off."""
        car=new();ids=[f'{p}.{n}' for p in ('piston','con_rod') for n in range(1,9)]
        for i in ids:car.worn[i]=.5
        service(car,ids);spread=[car.grams('piston',n) for n in range(1,9)];self.assertLess(max(spread)-min(spread),.6);self.assertTrue(any(car.set[f'piston_trim.{n}']>1 for n in range(1,9)))
def wear(car):
    """Share of the overlay lost per hour, [oil at 110 or 150 C][bearing][1000 to 9000 rpm]."""
    x=car.spec()['bearing_wear'];return [[[3600*x[65*t+5*b+j] for j in range(5)] for b in range(13)] for t in range(2)]
class Bearings(unittest.TestCase):
    def test_delivered(self):
        car=new();s=car.spec();w=wear(car);self.assertLess(max(x for b in w[0] for x in b[1:]),.05);self.assertLess(max(x for b in w[0] for x in b[2:]),1e-3)
        r,oil=car.bearings(8.,[1.01e5,1.48e5,1.69e5,1.71e5,1.37e5]);self.assertTrue(all(.5e-6<f<20e-6 for b in r.values() for f in b['film']))      # one to a few um, as in any engine at full load
        self.assertGreater(oil['pressure'][0],1.5e5);self.assertAlmostEqual(oil['pressure'][3],5.5e5);self.assertEqual(run(new(),2.)['bearing_worn'][:5],[0.]*5)
    def test_measured_and_graded(self):
        """Plastigauge reads the clearance; a shell 6 um thicker takes 6 um; the crew grades new shells to a new crank."""
        car=new();undo(car,'sump');read=lambda i:car.act(dict(op='measure',id=i))['measured'];self.assertEqual(read('bearing_clearance.main2')['value'],.05)
        with self.assertRaises(ValueError):car.act(dict(op='adjust',id='main_shell.2l',value=6))
        undo(car,'main_shell.2l');fit(car,'main_shell.2l');car.act(dict(op='adjust',id='main_shell.2l',value=6));fit(car,'main_cap.2');self.assertAlmostEqual(read('bearing_clearance.main2')['value'],.044,places=6)
        self.assertEqual(read('crank_end_float')['value'],.15)
        for seed in range(3):
            car=A.Assembly(seed=seed);car.worn['crankshaft']=.5;service(car,'all');graded=[i for i in A.PARTS if '_shell' in i and car.set[i]]
            for b in I.BEARINGS:self.assertLess(abs(car.clearance(b)-I.BEARING[b.rstrip('0123456789')]),.0081,b)
        self.assertTrue(graded)
    def test_clearance(self):
        """Tight bearings run hot and thin, wide ones let the oil out."""
        ends=[]
        for x in (-12,0,12):
            car=new()
            for i in A.PARTS:
                if '_shell' in i:car.set[i]=x
            r,oil=car.bearings(8.,[1.01e5,1.48e5,1.69e5,1.71e5,1.37e5],423.15);ends.append((r['rod1']['flow'][2],r['rod1']['film_temp'][2],oil['pressure'][0]))
        self.assertGreater(ends[0][0],ends[1][0]);self.assertGreater(ends[1][0],ends[2][0]);self.assertLess(ends[0][1],ends[2][1]);self.assertLessEqual(ends[0][2],ends[2][2])
        loose=new()
        for i in A.PARTS['main_cap.3']['fasteners']:loose.screws[i]=[1.,0.,0.,1.]
        loose.spec();self.assertLess(loose.gallery['pressure'][0],.5e5);self.assertGreater(wear(loose)[0][5][0],5*wear(new())[0][5][0]);self.assertIn('do not get enough oil',' '.join(p['text'] for p in loose.inspect()['problems']))      # one open cap starves the rods
        thick=new();thick.variant['engine_oil_type']='w60';self.assertLess(wear(thick)[1][5][0],.6*wear(new())[1][5][0]);self.assertGreater(thick.spec()['engine_friction'][1],new().spec()['engine_friction'][1])
    def test_no_oil_seizes(self):
        """Without a pickup the engine runs, and seizes within a minute or two of driving."""
        car=new();car.on['oil_pickup']=False;self.assertGreater(max(car.spec()['torque_nm']),200);end=run(car,60.,speed=30,gear=3)
        self.assertEqual(max(end['bearing_worn']),1.);self.assertEqual(share(end),0.)
        car.damage(dict(engine_health=0.,bearing_worn=end['bearing_worn'],oil_temp=90,coolant_temp=90));self.assertEqual(car.harm['crankshaft']['kind'],'scored');self.assertTrue(any(i.startswith(('rod_shell','main_shell')) for i in car.harm))
        self.assertFalse(car.inspect()['ready']);service(car,'all');self.assertEqual(car.inspect()['problems'],[])
    def test_end_float(self):
        car=new();car.set['thrust_washer.r']=.15;self.assertAlmostEqual(car.spec()['engine_friction'][0]-new().spec()['engine_friction'][0],.1*.0375*1e8*.03e-3,delta=.05)      # .1 x 3 kN x 37.5 mm
        for i in ('crank_seal.f','crank_seal.r'):
            car=new();car.on[i]=False;self.assertAlmostEqual(car.oil_litres(),4.)
        jet=new();jet.screws['oil_jet.1.s1']=[0,0,0,1];self.assertLess(jet.cylinder(1)['ring_warm'][0],new().cylinder(1)['ring_warm'][0])
class Block(unittest.TestCase):
    def test_a_car_from_before(self):
        """A save that knows none of these parts: they are there at nominal, except where what they stand on is off."""
        car=A.Assembly({'parts':{'tub':{'wear':0.}}});self.assertEqual(car.state(),new().state())
        car=A.Assembly({'parts':{'sump':{'on':False},'head.l':{'on':False},'timing_chain':{'on':False},'timing_cover':{'on':False}}})
        self.assertFalse(car.on['valve.1i1']);self.assertEqual(car.kit['valve.1i1'],'head.l');self.assertTrue(all(car.on[n] for i in A.PARTS if car.on[i] and i.startswith(('main_','rod_','ring_')) for n in A.PARTS[i]['needs']))
        service(car,'all');self.assertEqual(car.inspect()['problems'],[])
    def test_head_bolts_share_a_gasket(self):
        """One round leaves the first bolts slack (10 to 40 %, Bickford). By hand for the last pair: 10 % of the gain, faded over .144 m by exp(-.144/.12)."""
        car=new();ids=A.PARTS['head_bolts.l']['fasteners'];tool=lambda f:next(t for t in A.TOOLS if A.TOOLS[t]['reads'] and A.TOOLS[t]['maxTorque']>=112 and A.SCREWS[f]['size'] in A.TOOLS[t]['sizes'])
        for f in ids:car.act(dict(op='turn',id=f,tool=UNDO[f],turns=-100))
        def go():
            for f in ids:car.act(dict(op='torque',id=f,tool=tool(f),target=112))
            return [car.screws[f][1]/A.CLAMP[f] for f in ids]
        self.assertEqual(go(),[1.]*len(ids))                     # the old gasket is flat already and gives no more
        for f in ids:car.act(dict(op='turn',id=f,tool=UNDO[f],turns=-100))
        car.marks.clear()                                        # a new one has borne nothing yet; test_bench.py takes the old one off for that
        first=go();self.assertTrue(.80<first[0]<.92);self.assertEqual(first[-1],1.);own=A.spread_of(car.seed)[[A.SPOT[ids[-1]],A.SPOT[ids[-2]]]]      # each screw pulls by its own friction
        self.assertAlmostEqual(first[-2],1-.1*math.exp(-math.dist(A.SCREWS[ids[-1]]['pos'],A.SCREWS[ids[-2]]['pos'])/.12)*own[0]/own[1],places=6)
        second=go();self.assertGreater(second[0],.97);go();self.assertEqual([car.screws[f] for f in ids],[A.RIGHT[f] for f in ids])
        car=new();car.screws[ids[0]]=[0.,0.,0.,1.];r=service(car,'all',record=True);self.assertEqual(car.state(),new().state());self.assertGreater(len(r['ops']),1)
    def test_compression_from_volumes(self):
        """9.8 : 1 by hand: 499.56 cm3 swept over 52 in the head, the gasket's 87 mm ring and the crown's dome."""
        car=new();gasket=math.pi/4*8.7**2*car.now('head_gasket.l')['thick']/10;self.assertAlmostEqual(car.compression(1),1+math.pi/4*8.6**2*8.6/(52+gasket-1.177),places=6)
        car=A.Assembly(seed=3);car.worn['head.l']=car.worn['block']=.9;undo(car,'head_bolts.l');undo(car,'head_gasket.l')
        car.serial.update({'head.l':1,'block':1});undo(car,'head.l') if car.on['head.l'] else None
        got=[car.act(dict(op='measure',id=f'chamber_volume.{n}'))['measured']['value'] for n in (1,3,5,7)];self.assertGreater(max(got)-min(got),0);self.assertTrue(all(51.5<=x<=52.5 for x in got))
        deck=car.act(dict(op='measure',id='deck_height.1'))['measured']['value'];self.assertAlmostEqual(deck,car.deck(1),delta=.0051);self.assertNotEqual(car.compression(1),new().compression(1))
    def test_chain(self):
        car=new();base=car.spec()['torque_nm'];car.on['chain_guide']=False;self.assertEqual(car.cam_angle('l','intake'),3.);self.assertNotEqual(car.spec()['torque_nm'],base)
        undo(car,'cam_cover.l');g=car.act(dict(op='measure',id='lobe_centre_intake.l'))['measured'];self.assertEqual((g['value'],g['ok']),(113.,False))
    def test_no_filler(self):
        """Every kind of part inside the engine changes the car when it is missing, or carries, holds or places one that does."""
        weight={'mass','com','inertia','engine_mass','engine_pos'};outcome=lambda c:({k:v for k,v in c.spec().items() if k not in weight},c.installed_joints())      # its own weight does not count
        base=outcome(new());held={n for p in A.PARTS.values() for n in p['needs']};idle=[];seen=set()
        after=lambda c:(c.running(36000.),(c.set,{k:v for k,v in c.worn.items() if k!=i}))[1];i='';ran=json.loads(json.dumps(after(new())))
        for i,p in A.PARTS.items():
            k=i.split('.')[0]
            if p['group']!='engine' and not k.endswith('gasket') or k in seen:continue
            seen.add(k);car=new();car.on[i]=False
            if outcome(car)!=base:continue
            now=json.loads(json.dumps(after(car)));was=[ran[0],{k:v for k,v in ran[1].items() if k!=i}]
            if now!=was:continue
            idle.append(k)
        print('only hold or place others:',idle);self.assertTrue(all(any(n.split('.')[0]==k for n in held) for k in idle),idle)
class Catalogue(unittest.TestCase):
    def test_records(self):
        """What GET /parts promises: engine parts name their stage of the work, and the list is an order in which everything can be fitted."""
        c=A.catalogue();seen=set()
        for p in c['parts']:
            self.assertTrue(set(p['needs'])<=seen,p['id']);seen.add(p['id'])
            if p['group']=='engine':self.assertIn('sub',p)
        self.assertEqual({g['id'] for g in c['gauges']},set(I.GAUGES))
        for g in c['gauges']:self.assertTrue(g['change'] is None or g['change'] in A.ADJUST);self.assertLess(g['low'],g['high']);self.assertIn('effect',g)
    def test_masses(self):
        """The heads weigh what they did as one lump."""
        self.assertAlmostEqual(sum(A.PARTS[i]['mass'] for i in [*I.RIDES['head.l'],'head.l','head_bolts.l',*(p for p in A.PARTS if p.startswith(('cam_cap_intake.l','cam_cap_exhaust.l')))]),HEAD,delta=.002)
if __name__=='__main__':unittest.main()
