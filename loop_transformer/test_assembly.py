"""Checks of the parts catalogue and the assembly. Expected values come from standards or hand calculation, not from the code under test.

python test_assembly.py
"""
import json, math, time, unittest
import numpy as np
import assembly as A
import engine
import statics,workshop
from parts import BOOK,build,threads,materials
from parts.placing import blocked,backwards,misses
from parts import geometry as geo
WRENCH=[t for t in BOOK.tools if t['reads']]
def wrench(s):return next(t['id'] for t in WRENCH if s['head'] in t['heads'] and s['size'] in t['sizes'] and s['torque']<=t['maxTorque'])
def spanner(s):return max((t for t in BOOK.tools if s['head'] in t['heads'] and s['size'] in t['sizes']),key=lambda t:t['maxTorque'])['id']
def undo(car,part):
    for f in A.PARTS[part]['fasteners']:car.act(dict(op='turn',id=f,tool=spanner(A.SCREWS[f]),turns=-100))
def strip(car,part):
    """Remove a part and everything that depends on it."""
    for u in A.USERS.get(part,[]):
        if car.on[u]:strip(car,u)
    if car.on[part]:undo(car,part);car.act(dict(op='remove',id=part))
def outcome(car):return car.spec(),car.installed_joints()
def close(a,b,r=1e-6):return abs(a-b)<=r*max(abs(a),abs(b),1e-9)

class Screws(unittest.TestCase):
    def test_standards(self):
        for thread,area in {'M5x0.8':14.2,'M6x1':20.1,'M8x1.25':36.6,'M10x1.5':58.0,'M12x1.75':84.3,'M14x1.5':125.,'M16x1.5':167.}.items():   # ISO 898-1 tables, mm^2
            p=threads.THREADS[thread][0];d=float(thread[1:].split('x')[0]);self.assertAlmostEqual(threads.stress_area(d,p)*1e6,area,delta=.006*area)
    def test_preload_from_torque(self):
        # VDI 2230: M = F (0.159 P + 0.577 d2 mu + mu Dkm / 2), here with Dkm = 1.3 d and mu = .12.
        car=A.Assembly();f='rim.fl.s1';s=A.SCREWS[f];car.act(dict(op='turn',id=f,tool='gun',turns=-100));car.act(dict(op='torque',id=f,tool='torque_mid',target=120))
        d,p=.014,.0015;d2=d-.6495*p;force=120/(.159*p+.577*d2*.12+.12*.65*d);self.assertAlmostEqual(car.screws[f][1],force,delta=.005*force)
    def test_yield_and_break(self):
        car=A.Assembly();f='rim.fl.s1';s=A.SCREWS[f];v=car.screws[f];elastic=s['yield']/s['clampPerTurn']
        car.act(dict(op='turn',id=f,tool='bar',turns=-100));car.act(dict(op='turn',id=f,tool='bar',turns=s['turns']+.98*elastic));self.assertEqual(v[3],1.)
        car.act(dict(op='turn',id=f,tool='bar',turns=.25));self.assertLess(v[3],1.);self.assertGreater(v[1],s['yield']);at,peak=v[0],v[1]
        car.act(dict(op='turn',id=f,tool='bar',turns=-.25));self.assertLess(v[1],.98*elastic*s['clampPerTurn'])     # the stretched screw holds less at the old angle
        self.assertAlmostEqual(peak-v[1],.25*s['clampPerTurn'],delta=1)                                               # it unloads along the elastic line
        for _ in range(40):
            if v[3]==0:break
            r=car.act(dict(op='turn',id=f,tool='bar',turns=.05))
        self.assertEqual(v[3],0.);self.assertEqual(v[1],0.);self.assertLess(v[0]-s['turns'],elastic*1.6+s['breakTurns'])
        with self.assertRaises(ValueError):car.act(dict(op='turn',id=f,tool='bar',turns=1))
        car.act(dict(op='fit',id=f));self.assertEqual(v is car.screws[f] or car.screws[f][3],1.)
    def test_garage_joint_forces(self):
        car=A.Assembly()
        nuts=[i for i in A.PARTS['rim.fl']['fasteners'] if A.SCREWS[i]['joint']=='wheel.0']
        for i in nuts:
            d=A.SCREWS[i];tool=wrench(d)
            car.act(dict(op='turn',id=i,tool=tool,turns=-100))
            car.act(dict(op='torque',id=i,tool=tool,target=.7*d['torque']))
        report=car.inspect()
        self.assertTrue(report['ready'])
        self.assertTrue(any(set(p.get('screws',()))==set(nuts) for p in report['problems']))
        clamp=sum(car.screws[i][1] for i in nuts)
        np.testing.assert_allclose(report['sheet']['joint_forces']['wheel.0'],[clamp,.15*clamp])
        # A slide measured by the simulator already includes the joint travel.
        start=car.screws[nuts[0]][0];slip=.001
        car.wear({'wheel.0':(1e5,slip,0,0,0,1e5)},.2)
        d=A.SCREWS[nuts[0]]
        self.assertAlmostEqual(start-car.screws[nuts[0]][0],.35*threads.loosen(slip,d['diameter'],d['lock']))

    def test_thread_runs_out(self):
        car=A.Assembly();f='rim.fl.s1';s=A.SCREWS[f];car.act(dict(op='turn',id=f,tool='ratchet',turns=-1));self.assertEqual(car.screws[f][1],0.)
        r=car.act(dict(op='turn',id=f,tool='ratchet',turns=-(s['turns']-1)-.5));self.assertEqual(car.screws[f][0],0.);self.assertEqual(r['message'],'The screw is out')
    def test_tools(self):
        car=A.Assembly()
        for op in (dict(op='turn',id='rim.fl.s1',tool='keys',turns=1),dict(op='turn',id='rim.fl.s1',tool='none',turns=1),dict(op='torque',id='rim.fl.s1',tool='bar',target=50),dict(op='turn',id='nothing',tool='bar',turns=1),dict(op='turn',id='rim.fl.s1',tool='bar',turns=math.nan)):
            with self.assertRaises(ValueError):car.act(op)
        for s in A.SCREWS.values():wrench(s);spanner(s)
        car.act(dict(op='turn',id='rim.fl.s1',tool='spanners',turns=3));self.assertLessEqual(car.screws['rim.fl.s1'][2],180.5)      # a hand spanner stalls
    def test_loosening(self):
        car=A.Assembly();a,b='rim.fl.s1','sump.s1'
        car.act(dict(op='service',scope='all'));before=[car.screws[x][1] for x in (a,'pickup_tie.fl.bolt1')]
        for _ in range(20):car.wear({'wheel.0':(9000,.0004,0),'link_in.4':(9000,.0004,0)},.2)
        lost=[1-car.screws[x][1]/y for x,y in zip((a,'pickup_tie.fl.bolt1'),before)];self.assertGreater(lost[0],0);self.assertGreater(lost[0],4*lost[1])   # the patch lock holds better
        # Load beyond friction makes a joint slide and work loose; load within it does nothing.
        calm,hard=A.Assembly(),A.Assembly();f=calm.friction('link_in.0');calm.wear({'link_in.0':(.9*f,0,0,0,0,.9*f)},10);hard.wear({'link_in.0':(1.1*f,0,0,0,0,1.1*f)},10);self.assertEqual(calm.state(),A.Assembly().state());self.assertLess(hard.screws['lower_front.fl.inner'][1],calm.screws['lower_front.fl.inner'][1])
        for _ in range(4000):
            car.wear({'wheel.0':(9000,.02,0)},.2)
            if car.screws[a][3]<0:break
        self.assertEqual(car.screws[a][3],-1.);self.assertEqual(car.joint('wheel.0'),[0.,0.,0.,0.])
        car=A.Assembly();car.wear([0.]*(3*len(A.JOINTS)),.2);self.assertEqual(car.save(),A.Assembly().save())
        car.act(dict(op='turn',id='tie.fl.lock1',tool='spanners',turns=-1));self.assertNotEqual(car.wear({'link_out.4':(4000,.002,0)},.2),{});self.assertNotEqual(car.set['length_tie.fl'],A.ADJUST['length_tie.fl']['default'])

class Parts(unittest.TestCase):
    def test_catalogue(self):
        c=A.catalogue();json.dumps(c);kinds={i.split('.')[0] for i in A.PARTS}
        self.assertTrue(150<=len(kinds)<=300,len(kinds));self.assertGreaterEqual(len(A.SCREWS),600)
        mechanical=sum(a['kind']!='map' for a in A.ADJUST.values())+sum(len(p['variants'])>1 for p in A.PARTS.values());self.assertGreaterEqual(mechanical,200)
        self.assertIn('drift',[b['id'] for b in c['builds']]);groups={g['id'] for g in c['groups']}
        for p in c['parts']:
            self.assertIn(p['group'],groups);self.assertTrue(p['mass']>0,p['id'])
        for x in c['fasteners']+c['adjusters']+[p for p in c['parts']]:                       # inside the bodywork of car.glb, plus the wing and mirrors
            for v,lo,hi in zip(x['pos'],(-1.1,.02,-2.35),(1.1,1.4,2.26)):self.assertTrue(lo<=v<=hi,(x['id'],x['pos']))
        for x in c['fasteners']+c['adjusters']:self.assertAlmostEqual(sum(v*v for v in x['axis']),1,places=3)
        self.assertEqual(len({tuple(s['pos']+s['axis']) for s in c['fasteners']}),len(c['fasteners']))         # no two screws in one hole
    def test_tool_room(self):
        """No head lies inside its own part, the part it goes into or anything fitted before it, and a tool fits in front of it."""
        A.catalogue();self.assertEqual(blocked(BOOK,BOOK.solids),[])
        for s in A.SCREWS.values():self.assertEqual(misses(s,BOOK.solids[s['part']],BOOK.solids[s['onto']]),[None,None],s['id'])      # each shank meets the metal of both parts
        s=A.SCREWS['gear_case.s1'];was=s['pos'];s['pos']=[0,.27,-1.36]                      # the middle of the gearbox
        try:self.assertIn('gear_case.s1',[x[0] for x in blocked(BOOK,BOOK.solids)])
        finally:s['pos']=was
    def test_axes(self):
        """Every axis points out of the head, away from the joint, in the layout as designed."""
        b=build();self.assertEqual(backwards(b),[])
        wrong={'crash_front.s1','caliper.fl.mount1','head.l.s1','rack.s1','gear_cover.s1'}
        for i in wrong:b.screws[i]['axis']=[-x for x in b.screws[i]['axis']]
        self.assertEqual({x[0] for x in backwards(b)},wrong)
    def test_order(self):
        car=A.Assembly()
        with self.assertRaises(ValueError):car.act(dict(op='remove',id='upright.fl'))             # links and bearing are still on
        with self.assertRaises(ValueError):car.act(dict(op='remove',id='mats'))                   # its screws are in
        strip(car,'upright.fl');self.assertFalse(car.on['rim.fl'] or car.on['caliper.fl'] or car.on['damper.fl'])
        with self.assertRaises(ValueError):car.act(dict(op='fit',id='rim.fl'))
        with self.assertRaises(ValueError):car.act(dict(op='fit',id='tub'))
        with self.assertRaises(ValueError):car.act(dict(op='adjust',id='length_tie.fr',value=1))  # lock nut is tight
        for i in ('stop','remove','adjust'):
            with self.assertRaises(ValueError):car.act(dict(op=i,id='nothing',value=1))
    def test_strip_and_rebuild(self):
        car=A.Assembly();want=outcome(car);state=car.state();parts=BOOK.order
        for p in reversed(parts):undo(car,p);car.act(dict(op='remove',id=p))
        self.assertFalse(any(car.on.values()));bare=car.spec();self.assertLess(bare['mass'][0],1);self.assertFalse(car.inspect()['ready'])
        for p in parts:
            car.act(dict(op='fit',id=p))
            for _ in range(4 if p.startswith('head_bolts') else 1):                  # one gasket under them all: each round slackens the bolts before
                for f in A.PARTS[p]['fasteners']:car.act(dict(op='torque',id=f,tool=wrench(A.SCREWS[f]),target=A.SCREWS[f]['torque']))
        got=outcome(car)
        for n in want[0]:
            for a,b in zip(want[0][n],got[0][n]):self.assertTrue(close(a,b),(n,a,b))
        for n in want[1]:
            for a,b in zip(want[1][n],got[1][n]):self.assertTrue(close(a,b,1e-3),(n,a,b))
        now=car.state();self.assertEqual(state['parts'],now['parts']);self.assertEqual(state['adjusters'],now['adjusters'])
        for f,v in state['screws'].items():
            for a,b in zip(v,now['screws'][f]):self.assertTrue(close(a,b,2e-3),f)
        self.assertTrue(car.inspect()['ready']);self.assertEqual(car.inspect()['problems'],[])
    def test_every_choice_matters(self):
        base=outcome(A.Assembly());dead=[]
        for i,a in A.ADJUST.items():
            for x in (a['min'],a['max']):
                if x==a['default']:continue
                car=A.Assembly();car.set[i]=x
                if outcome(car)==base:dead.append((i,x))
        self.assertEqual(dead,[])
        n=0
        for i,p in A.PARTS.items():
            for v in p['variants']:
                if v['id']==p['default']:continue
                car=A.Assembly();car.variant[i]=v['id'];n+=1
                if outcome(car)==base:dead.append((i,v['id']))
        self.assertEqual(dead,[]);print(f'{len(A.ADJUST)} adjusters and {n} alternative parts each change the car')
    def test_every_screw_matters(self):
        base=outcome(A.Assembly());quiet=[];car=A.Assembly();sets={}
        for i,s in A.SCREWS.items():sets.setdefault((s['part'],s.get('joint'),s.get('system')),[]).append(i)
        silent=[]
        for key,ids in sets.items():
            car=A.Assembly()
            for i in ids:car.screws[i]=[0.,0.,0.,1.]
            if outcome(car)==base:silent.append(key[0])
        # Lock rings do nothing until the car shakes: then the thread they hold creeps.
        self.assertEqual(sorted(silent),['balance_bar']+[f'perch.{c}' for c in ('fl','fr','rl','rr')])
        for part,lock,setting in [('balance_bar','balance_bar.lock','balance_bar')]+[(f'perch.{c}',f'perch.{c}.ring',f'perch.{c}') for c in ('fl','fr','rl','rr')]:
            car=A.Assembly();car.screws[lock]=[0.,0.,0.,1.]
            for _ in range(50):car.wear({f'coil_top.{k}':(9000,.002,0) for k in range(4)},.2)
            self.assertNotEqual(car.set[setting],A.ADJUST[setting]['default'],lock)
        car=A.Assembly()
        for i in A.SCREWS:
            v=car.screws[i];car.screws[i]=[0.,0.,0.,1.]
            if outcome(car)==base:quiet.append(i)
            car.screws[i]=v
        print(f'{len(A.SCREWS)-len(quiet)} of {len(A.SCREWS)} screws change the simulated car when they are out; one missing from the others is within the margin of its joint')
        self.assertLess(len(quiet),.15*len(A.SCREWS))
        for i in quiet:car.screws[i]=[0.,0.,0.,1.]
        self.assertEqual(set(quiet),{f for p in car.inspect()['problems'] for f in p.get('screws',[])})             # but the inspection finds them all
    def test_missing_parts(self):
        full=A.Assembly();a,j=outcome(full)
        car=A.Assembly();strip(car,'wing');s,_=outcome(car);down=lambda x:engine.air_areas(x)['panels'][7,1];self.assertEqual(down(s),0);self.assertGreater(down(a),.4);self.assertLess(s['mass'][0],a['mass'][0]-7)
        car=A.Assembly();strip(car,'plug.3');s,_=outcome(car);self.assertAlmostEqual(s['torque_nm'][8]/a['torque_nm'][8],7/8,delta=.01)
        car=A.Assembly();strip(car,'rim.rr');_,k=outcome(car);self.assertEqual(k['wheel.3'],[0.,0.,0.,0.]);r=car.inspect();self.assertFalse(r['ready']);self.assertIn('Rim, rear right is missing',[p['text'] for p in r['problems']])
        car=A.Assembly();strip(car,'crankshaft');self.assertEqual(car.spec()['engine_health'],[0.])
        car=A.Assembly();undo(car,'gear_case');self.assertLess(car.spec()['drive_efficiency'][0],a['drive_efficiency'][0]-.05)          # the oil has run out
        car=A.Assembly();car.act(dict(op='turn',id='sump.drain1',tool='keys',turns=-100));self.assertEqual(car.spec()['oil_mass'],[0.])
        car=A.Assembly();undo(car,'arb_link.fl');self.assertEqual(car.joint('arb_link.0')[3],0)
        car=A.Assembly();car.act(dict(op='turn',id='caliper.fl.bleed1',tool='spanners',turns=-1));self.assertGreater(car.spec()['brake_air'][0],.2);self.assertEqual(car.spec()['brake_air'][1],0)
        car=A.Assembly();undo(car,'pad_outer.fl');self.assertLess(car.spec()['piston_area'][0],a['piston_area'][0])
        for f in A.PARTS['tie.fl']['fasteners']:car.act(dict(op='turn',id=f,tool=spanner(A.SCREWS[f]),turns=-A.CLAMP[f]/A.SCREWS[f]['clampPerTurn']-.02))
        x=car.joint('link_in.4');self.assertGreater(x[1],2e-4);self.assertLess(x[0],j['link_in.4'][0]*.2);self.assertLess(car.friction('link_in.4'),1.);self.assertGreater(x[3],1e4)      # loose: play and no friction, but still attached
        car=A.Assembly();car.act(dict(op='turn',id='tie.fl.lock1',tool='spanners',turns=-100));x=car.joint('link_in.4');self.assertTrue(5e-5<x[1]<5e-4);self.assertGreater(x[3],1e4)      # a missing lock nut only adds backlash
    def test_save(self):
        car=A.Assembly();strip(car,'gurney');car.act(dict(op='turn',id='rim.fl.s1',tool='bar',turns=-.2));car.act(dict(op='adjust',id='wing_angle',value=9)) if car.free('wing.l1') else None
        car.act(dict(op='adjust',id='pressure.fl',value=1.7));strip(car,'spring.rl');car.act(dict(op='fit',id='spring.rl',variant='stiff'));car.worn['tyre.fl']=.4
        saved=json.loads(json.dumps(car.save()));back=A.Assembly(saved);self.assertEqual(back.state(),car.state());self.assertEqual(outcome(back),outcome(car));self.assertLess(len(json.dumps(saved)),6000)
        self.assertEqual(A.Assembly().save(),dict(parts={},screws={},adjusters={}));A.Assembly(dict(parts={'gone':{}},screws={'gone':[1,2,3,4]},adjusters={'gone':1}))
        car.act(dict(op='service',scope='all'));self.assertTrue(car.inspect()['ready']);self.assertEqual(car.variant['spring.rl'],'stiff');car.act(dict(op='reset'));self.assertEqual(car.state(),A.Assembly().state())
    def test_speed(self):
        car=A.Assembly();ops=[dict(op='turn',id='rim.fl.s1',tool='ratchet',turns=-.5),dict(op='torque',id='rim.fl.s1',tool='torque_mid',target=100),dict(op='adjust',id='pressure.fl',value=1.6),dict(op='service',scope='rim.fl')]
        for o in ops+[dict(op='service',scope='all'),dict(op='reset')]:                       # processor time, so that a busy computer does not matter
            t=time.process_time();[car.act(o) for _ in range(50)];self.assertLess((time.process_time()-t)/50,.005,o)
        car.act(ops[2]);car.act(ops[0]);r=car.act(dict(op='reset'))['changed'];self.assertEqual((r['parts'],list(r['screws']),r['adjusters']),({},['rim.fl.s1'],{'pressure.fl':A.ADJUST['pressure.fl']['default']}))

class Physics(unittest.TestCase):
    def test_mass_and_balance(self):
        car=A.Assembly();s=car.spec();dry=sum(p['mass'] for p in A.PARTS.values());fluids=8*.87+12*1.05+2.8*.88+.21;want=dry+fluids+39*.745+80
        m=s['mass'][0]+s['fuel'][0]+s['driver_mass'][0]+sum(s['upright_mass'])+sum(s['wheel_mass'])+sum(s['link_mass']);self.assertAlmostEqual(m,want,delta=.5);self.assertAlmostEqual(m,1540,delta=25)
        x=statics.measure(s,car.installed_joints());self.assertAlmostEqual(x['total_mass'],m,delta=.1);self.assertAlmostEqual(x['front_share'],.42,delta=.01)
        # Moments about the rear axle, taken separately from the solve.
        self.assertAlmostEqual(x['front_share'],(x['cg'][2]+1.4)/2.8,delta=.002);self.assertAlmostEqual(x['left_share'],.5+x['cg'][0]/1.97,delta=.001)
    def test_symmetry(self):
        s=A.Assembly().spec()
        for n in ('link_len','link_mass','spring_rate','spring_seat','upright_mass','wheel_mass','wheel_spin_inertia','pad_mu','piston_area','tyre_mu','damper_bump'):
            w=len(s[n])//4
            for a in (0,2):self.assertEqual(s[n][a*w:a*w+w],s[n][a*w+w:a*w+2*w],n)
        for n in ('link_in','link_out'):
            for a in (0,2):
                l,r=s[n][a*15:a*15+15],s[n][a*15+15:a*15+30];self.assertEqual(l[0::3],[-x for x in r[0::3]]);self.assertEqual(l[1::3]+l[2::3],r[1::3]+r[2::3])
        self.assertLess(abs(s['com'][0]),.01);p=engine.air_areas(s)['panels'];self.assertAlmostEqual(p[2,1],p[3,1],places=9)
    def test_link_tubes(self):
        """The engine gets each rod as a tube, in the order of link_len: outer radius, wall, Young's modulus, yield stress."""
        car=A.Assembly();s=car.spec();self.assertEqual((len(s['link_tube']),s['link_set']),(80,[0.]*20));self.assertEqual([s['link_tube'][4*i] for i in range(5)],[.014,.014,.011,.011,.010])
        self.assertEqual(s['link_tube'][16:20],[.010,.002,205e9,700e6]);car.act(dict(op='service',scope=[],variants={'tie.rr':'titanium'}));t=car.spec()
        self.assertEqual(t['link_tube'][76:],[.010,.0025,114e9,860e6]);self.assertEqual(t['link_tube'][:76],s['link_tube'][:76]);self.assertEqual(t['link_len'],s['link_len'])
    def test_springs(self):
        self.assertAlmostEqual(materials.coil_rate(.010,.100,5),79.3e9*1e-8/(8*1e-3*5),delta=1e-3)       # hand calculation, 19.8 N/mm
        self.assertAlmostEqual(materials.torsion_rate(.01,0,1,'steel'),80e9*math.pi*.02**4/32,delta=1e-6)
        x=statics.measure(A.Assembly().spec())
        for k in range(4):self.assertAlmostEqual(x['frequency'][k],2.5,delta=.12)
        s=A.Assembly().spec();unsprung=math.sqrt((x['tyre_rate'][0]+x['wheel_rate'][0])/(s['upright_mass'][0]+s['wheel_mass'][0]))/math.tau;self.assertTrue(10<unsprung<14,unsprung)
    def test_kinematics(self):
        s=A.Assembly().spec()
        # With the design link lengths the wheel stands upright and the instant centre follows from the front view of the arms.
        s['link_len']=[math.dist(s['link_in'][3*i:3*i+3],s['link_out'][3*i:3*i+3]) for i in range(20)];s['rack_offset']=[0.]
        for i in range(4):                                                             # default shims are the design position
            self.assertAlmostEqual(s['link_in'][15*i],geo.corner(i)[0][0][0])
        c=statics.Corner(s,0);camber,toe,_,x=c.at(0.)[:4];self.assertAlmostEqual(camber,0,places=6);self.assertAlmostEqual(toe,0,places=6);T=geo.HALF_TRACK[0];self.assertAlmostEqual(x,T,places=6)
        inner,outer=geo.corner(0)[:2];mean=lambda p,i,j:sum(p[q][j] for q in i)/2
        # Front view at the outer joints' plane: where each arm's plane crosses x of the outer joint, by its pivot axis.
        def line(i):
            a,b=inner[i[0]],inner[i[1]];z=mean(outer,i,2);t=(z-a[2])/(b[2]-a[2]);y=a[1]+(b[1]-a[1])*t;m=(mean(outer,i,1)-y)/(mean(outer,i,0)-a[0]);return m,y-m*a[0]
        (m1,c1),(m2,c2)=line((0,1)),line((2,3));X=(c2-c1)/(m1-m2);Y=m1*X+c1
        self.assertAlmostEqual(c.slope(0.)[0]*1e-3,-math.degrees(1e-3/(T-X)),delta=.0008)                    # camber change per mm of bump
        self.assertAlmostEqual(c.slope(0.)[3]*T,T*Y/(T-X),delta=.003)                                    # roll centre height
        # The two links of each arm point at one spot outside the upright; the wheel steers about the line through both spots.
        def meet(i,j):
            a,b=np.array(outer[i]),np.array(outer[j]);u,v=a-inner[i],b-inner[j];t=np.linalg.lstsq(np.column_stack([u,-v]),b-a,rcond=None)[0];return (a+u*t[0]+b+v*t[1])/2
        low,high=meet(0,1),meet(2,3);d=high-low;r=c.at(0.);ground=low-d*low[1]/d[1]
        self.assertAlmostEqual(r[7],d[2]/d[1],delta=.004);self.assertAlmostEqual(r[8],ground[0],delta=.004);self.assertAlmostEqual(r[9],ground[2],delta=.004)
    def test_adjusters_act_like_their_real_counterparts(self):
        base=A.Assembly();b=base.inspect()['sheet']
        def after(**k):
            car=A.Assembly();car.set.update({i.replace('__','.'):v for i,v in k.items()});return car.inspect()['sheet']
        x=after(length_tie__fl=A.ADJUST['length_tie.fl']['default']+1);self.assertAlmostEqual(x['toe'][0]-b['toe'][0],-math.degrees(.0025/.1185),delta=.12)  # one turn, 2.5 mm, on a 118 mm arm in front of the axle: toe out
        one=A.ADJUST['length_upper_front.fl']['default']-1;x=after(length_upper_front__fl=one,length_upper_rear__fl=one);self.assertAlmostEqual(x['camber'][0]-b['camber'][0],-math.degrees(.0025/.314),delta=.06)
        x=after(perch__fl=2,perch__fr=2);rise=3.0*1e-3/b['motion_ratio'][0];self.assertAlmostEqual(x['ride_front']-b['ride_front'],rise,delta=.0005)      # two turns of 1.5 mm, over the motion ratio
        x=after(perch__fl=3);self.assertGreater(x['corner_weight'][0]+x['corner_weight'][3],b['corner_weight'][0]+b['corner_weight'][3]+10)               # a raised corner takes diagonal weight
        x=after(balance_bar=2);self.assertGreater(x['brake_front'],b['brake_front']+.03)
        x=after(length_upper_front__fl=-5.5,length_upper_rear__fl=-3.5);self.assertGreater(abs(x['caster'][0]-b['caster'][0]),.05)
        x=after(wing_angle=10);self.assertGreater(x['downforce_250'][1],b['downforce_250'][1]*1.05);self.assertLess(x['downforce_250'][0],b['downforce_250'][0]);self.assertGreater(x['drag_area'],b['drag_area'])
        self.assertTrue(385<b['power_kw']<395);self.assertTrue(310<b['gear_speed'][6]<335)
class Loads(unittest.TestCase):
    """The load path: what holds the car together, what loosens and tires its screws, and what lighter parts cost."""
    def out(self,car,ids,torque=0):
        for i in ids:
            car.act(dict(op='turn',id=i,tool=workshop.UNDO[i],turns=-100))
            if torque:car.act(dict(op='torque',id=i,tool=workshop.WRENCH[i],target=torque))
    def why(self,ids,torque=0):
        car=A.Assembly();self.out(car,ids,torque);r=car.inspect();return r['ready'],[p['text'] for p in r['problems'] if p['level']=='stop'],[p['text'] for p in r['problems'] if p['level']=='warn']
    def screws(self,joint,part):return next(c for (p,_),c in A.JOINED[joint].items() if p==part)
    def test_wrench_from_out(self):
        """The wrench runs a screw down and clicks at its torque, or tells that the screw broke."""
        for f in ('rim.fl.s1','head.l.s1','sump.s1'):
            s=A.SCREWS[f];car=A.Assembly();self.out(car,[f]);self.assertEqual(car.screws[f][0],0.)
            top=s['ultimate']*s['nut']*s['diameter']*1e-3;tool=next(t['id'] for t in A.TOOLS.values() if t['reads'] and s['size'] in t['sizes'] and s['head'] in t['heads'] and t['maxTorque']>=1.05*top)
            r=car.act(dict(op='torque',id=f,tool=tool,target=1.05*top));self.assertFalse(r['click']);self.assertIn('broke',r['message']);self.assertEqual(car.screws[f][3],0.)
            for share in (.01,.5,1.,.97*top/s['torque']):
                car=A.Assembly();self.out(car,[f]);r=car.act(dict(op='torque',id=f,tool=tool,target=share*s['torque']));self.assertTrue(r['click']);self.assertAlmostEqual(car.screws[f][2]/(share*s['torque']),1.,delta=.02);self.assertGreaterEqual(car.screws[f][0],s['turns'])
    def test_ready(self):
        """A car that stands on its wheels may drive, whatever has been forgotten. One that gives way when it is let down may not."""
        frame=self.screws('subframe.0','subframe_front');head=self.screws('head.1','head_bolts.r');nuts=self.screws('wheel.0','rim.fl')
        for ids in (frame,frame[:7],head,self.screws('gearbox.0','gear_case'),self.screws('rack.0','rack'),nuts,self.screws('hub.2','bearing.rl'),['tie.fl.inner'],['damper.rr.upper'],
                    [f'engine_mount.{i}.case' for i in (1,2,3,4)],['engine_mount.1.case','engine_mount.2.case'],['engine_mount.1.case','engine_mount.4.case']):
            ok,stop,_=self.why(ids);self.assertFalse(ok,ids);self.assertTrue(stop and all(stop),ids)
        for ids,torque in ((frame,1.),(nuts,1.),(self.screws('rack.0','rack'),1.),(nuts[:1],0),(nuts[:4],0),(self.screws('caliper.1','caliper.fr'),0),(['engine_mount.1.case'],0),(frame[:2],0)):
            ok,stop,warn=self.why(ids,torque);self.assertTrue(ok,(ids,stop));self.assertTrue(warn)
        self.assertFalse(self.why(head,1.)[0])                   # finger tight holds no compression
    def test_lever(self):
        """Fewer screws carry less than their share, because the load then acts beside them (Shigley's eccentric bolt group)."""
        whole=A.Assembly().joint('wheel.0')[3];left=[]
        for n in range(1,5):
            car=A.Assembly();self.out(car,self.screws('wheel.0','rim.fl')[:n]);left.append(car.joint('wheel.0')[3]/whole)
        self.assertTrue(all(x<(5-n)/5 for n,x in enumerate(left,1)),left);self.assertLess(left[3],.05)
        door=A.Assembly();self.out(door,[f'door.l.s{i}' for i in (1,2,3,4)]);self.assertLess(door.joint('aero.13')[3],.03*A.Assembly().joint('aero.13')[3])
        # Two bolts 100 mm apart, the load 300 mm beside their middle, no moment from friction: each gets half of the force and 300/100 of it from the moment.
        self.assertAlmostEqual(A.engine.lever([-.05,0,0,.05,0,0],[.3,0,0],1e-6),7.,places=3)
    def test_direction_of_load(self):
        """A tensile load takes clamp off the faces and unwinds nothing while they touch; with it, less shear makes them slide."""
        name='wheel.0';C=sum(A.CLAMP[i] for i in self.screws(name,'rim.fl'));fresh=A.Assembly().save()
        def after(axial,shear):car=A.Assembly();car.wear({name:(max(axial,shear),0,0,0.,axial,shear)},5.);return car.screws==A.Assembly().screws
        self.assertTrue(after(.7*C,0.));self.assertTrue(after(0.,.1*C));self.assertFalse(after(.7*C,.1*C));self.assertFalse(after(0.,.16*C));self.assertFalse(after(1.3*C,0.))
        # The engine's flat array may have three or six columns.
        for width in (3,6):
            a=np.zeros((len(A.JOINTS),width));a[A.JOINTS.index(name)]=((.16*C,.001,0,0,0,.16*C))[:width];car=A.Assembly();self.assertEqual(list(car.wear(a,.2)),[name])
        car=A.Assembly();car.wear(np.zeros((len(A.JOINTS),6)),.2);self.assertEqual(car.save(),fresh)
    def test_fatigue(self):
        """M14x1.5 10.9: stress area 124.55 mm^2, limit .85 (150/14 + 45) = 47.36 MPa. 70 kN per nut on and off swings the bolt by .2 of that, +-56.2 MPa."""
        car=A.Assembly();ids=self.screws('wheel.0','rim.fl');row={'wheel.0':(35e4,0,0,0.,35e4,0.)};car.wear(row,10.)
        life=10*A.SHAKE/2e6*(.2*7e4/2/124.55e-6/47.357e6)**3;self.assertAlmostEqual(car.tired[ids[0]]/life,1.,delta=.01);self.assertEqual(car.screws,A.Assembly().screws)
        self.assertAlmostEqual(A.Assembly(json.loads(json.dumps(car.save()))).tired[ids[0]],car.tired[ids[0]])
        slack=A.Assembly();self.out(slack,ids,10.);slack.wear({'wheel.0':(35e4,0,0,0.,35e4,0.)},10.);self.assertGreater(slack.tired[ids[0]],20*car.tired[ids[0]])     # without preload the bolt feels it all
        car.wear(row,.6/life*10);self.assertTrue(any('fatigue' in p['text'] and len(p['screws'])==5 for p in car.inspect()['problems']));self.assertGreater(car.state()['fatigue'][ids[0]],.5)
        again=A.Assembly(car.save());again.act(dict(op='service',scope='all'));self.assertFalse(any(again.tired.get(i) for i in ids));self.assertEqual(again.inspect()['problems'],[])
        car.wear(row,.5/life*10);self.assertEqual(car.joint('wheel.0'),[0.]*4)
    def test_brake_area(self):
        """One bank of 30, 34 and 38 mm pistons is 2748.9 mm^2. Balance of a car stopping at 1 g needs a little over half in front."""
        s=A.Assembly().spec();self.assertAlmostEqual(s['piston_area'][0],2748.9e-6,delta=1e-7);self.assertAlmostEqual(s['piston_area'][2],1420e-6,delta=1e-6)
        front,t=A.brake_share(s);force=sum(t)/.343;m=s['mass'][0]+s['fuel'][0]+80+4*45
        self.assertTrue(.58<front<.68,front);self.assertTrue(.3<.25*force/m/9.81<.6);self.assertTrue(1.3<force/m/9.81<2.2)            # hot pads, no aerodynamic help
    def test_open_diff(self):
        car=A.Assembly();car.act(dict(op='service',scope=[],variants={'diff':'open'},adjusters={'diff_preload':1.2}));s=car.spec();self.assertEqual((s['diff_preload'],s['diff_viscous'],s['diff_power']),([0.],[0.],[0.]))
    def test_light_versions(self):
        """Lighter parts have the price that physics puts on them, and no other."""
        car=A.Assembly();stock=car.inspect()['sheet']['battery_minutes'];car.act(dict(op='service',scope=[],variants=dict(battery='lithium',gear_case='magnesium',crash_front='carbon')))
        self.assertAlmostEqual(car.inspect()['sheet']['battery_minutes']/stock,12.6/35,places=3);self.assertTrue(car.inspect()['ready'])
        self.out(car,['drive_belt.tensioner']);self.assertTrue(any('battery lasts' in p['text'] for p in car.inspect()['problems']))
        # Case stiffness goes with E t, and t with mass / density: 34/47 * 45/72 * 2680/1800 = .673. Load factor 1.220 against 1.148, to the 6.6.
        car,plain=A.Assembly(car.save()),A.Assembly()
        for x in (car,plain):x.wear({'shaft.0':(9000,0,0)},3600.)
        self.assertAlmostEqual(plain.worn['gear.3'],1/60,places=6);self.assertAlmostEqual(car.worn['gear.3']/plain.worn['gear.3'],(1.2201/1.1481)**6.6,delta=.01)
        car.harm['crash_front']=dict(kind='cracked',amount=.2)
        with self.assertRaises(ValueError):car.act(dict(op='repair',id='crash_front'))
    def test_mounts(self):
        """Each mount keeps its own rate; the engine gets them singly as soon as its spec has room for four."""
        car=A.Assembly();car.act(dict(op='service',scope=[],variants={'engine_mount.2':'solid'}));self.assertEqual(car.spec()['mount_rate'],[6e6*3/4+4e7/4] if A.COUNT['mount_rate']==1 else [6e6,4e7,6e6,6e6])
        old=A.COUNT['mount_rate'];A.COUNT['mount_rate']=4
        try:self.assertEqual(car.spec()['mount_rate'],[6e6,4e7,6e6,6e6])
        finally:A.COUNT['mount_rate']=old

if __name__=='__main__':unittest.main()
