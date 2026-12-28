"""The wind tunnel: its balance against the road, what it does to a badly bolted car, the flow around a shape, and the agent's tool."""
import base64,gzip,json,math,subprocess,unittest
import numpy as np
import tunnel
from assembly import Assembly,SCREWS,PARTS
from engine import World,air_flow
from slack import ROW
CARS={}                                    # runs that more than one test looks at
def car(**knobs):
    a=Assembly()
    for k,v in knobs.items():a.set[k]=v
    a.cache=None;return a
def run(a,**wish):
    a=a.save();key=json.dumps([a,wish],sort_keys=True,default=str)
    if key not in CARS:CARS[key]=tunnel.balance(a,**wish)
    return CARS[key]
def barely(a,part,turns):
    """Every screw of a part a little way in, by hand."""
    for f in PARTS[part]['fasteners']:a.screws[f][:]=[0,0,0,1.];a.run(SCREWS[f],a.screws[f],turns)
    a.cache=None;return a

def forgotten(a,part):
    """The part laid in its place, and nobody put its screws in."""
    for f in PARTS[part]['fasteners']:a.screws[f][:]=[0.,0.,0.,-1.]
    a.cache=None;return a

class Balance(unittest.TestCase):
    def road(self,a,speed):
        """The car drives at this speed under its own power, over a flat road, by the engine of the race."""
        w=World();i=w.car_add(a.spec(),speed=speed);[w.car_joint(i,j,x) for j,x in a.installed_joints().items()];integral=0.;rows=[]
        for n in range(3000):
            s=w.car_state(i);error=speed-s['velocity'][2];integral+=error*.005;w.car_input(i,[0.,min(1.,max(0.,.3+.4*error+.4*integral)),0.]);w.world_step(.005)
            if n>=2200:rows.append([*s['aero_force'],*s['axle_downforce'],s['velocity'][2],*s['load']])
        return np.mean(rows,0)
    def test_agrees_with_the_road(self):
        for a,kmh in ((car(),250.),(car(wing_angle=13,splitter_reach=4),180.)):
            with self.subTest(kmh=kmh):
                road=self.road(a,kmh/3.6);r=run(a,speed=kmh);self.assertAlmostEqual(road[5]*3.6,kmh,delta=.3)
                for name,here,there in (('drag',r['drag'],-road[2]),('front',r['front'],road[3]),('rear',r['rear'],road[4])):self.assertAlmostEqual(here/(-road[2] if name=='drag' else -road[1]),there/(-road[2] if name=='drag' else -road[1]),delta=.01,msg=name)      # the driven wheels lift the rear a little on the road
                self.assertAlmostEqual(sum(r['wheel_load'])/sum(road[6:]),1,delta=.01)
    def test_agrees_with_the_set_up_sheet(self):
        """Both have the car on its springs at 250 km/h."""
        a=car();sheet=a.inspect()['sheet'];r=run(a);down=sum(sheet['downforce_250'])
        for q in (0,1):self.assertAlmostEqual((r['front'],r['rear'])[q]/down,sheet['downforce_250'][q]/down,delta=.01)
        self.assertAlmostEqual(r['cda'],sheet['drag_area'],delta=.005)
    def test_struts_hold_what_the_air_pushes(self):
        s=tunnel.Stand(car().save());s.measure(60.);r=s.world.car_tunnel(s.i,60.,2.)
        # On its wheels the struts carry the drag and the rolling of the tyres, one to two per cent of the weight.
        rolling=r['strut_force'][2]+r['force'][2];self.assertGreater(rolling,0);self.assertLess(rolling/sum(r['wheel_load']),.025)
        weight=sum(s.still['wheel_load']);self.assertAlmostEqual(sum(r['wheel_load'])-weight,-r['force'][1],delta=.01*weight)
        r=s.world.car_tunnel(s.i,60.,.2,heights=(.06,.06))
        for k in (1,2):self.assertAlmostEqual(-r['strut_force'][k]/r['force'][k],1,delta=.002)
    def test_parts_add_up(self):
        for wish in (dict(),dict(yaw=8)):
            r=run(car(),**wish)
            for k in ('front','rear','drag','side'):self.assertAlmostEqual(sum(p[k] for p in r['parts']),r[k],delta=1.5)
    def test_pressure_grows_with_the_square_of_speed(self):
        a=run(car(),speed=100.,height=60);b=run(car(),speed=300.,height=60);self.assertAlmostEqual(b['drag']/a['drag'],9,delta=.01);self.assertAlmostEqual(b['cla'],a['cla'],delta=.002)
    def test_yaw_is_a_mirror(self):
        a,b=run(car(),yaw=10),run(car(),yaw=-10);self.assertLess(a['side'],-50);self.assertGreater(b['side'],50)
        self.assertAlmostEqual(a['side'],-b['side'],delta=.02*abs(a['side']));self.assertAlmostEqual(a['drag'],b['drag'],delta=3)
    def test_what_a_mechanic_changes(self):
        base=run(car());wing=run(car(wing_angle=8));low=run(car(),height=25);high=run(car(),height=80);lip=run(car(splitter_reach=5))
        self.assertGreater(wing['rear'],base['rear']+200);self.assertGreater(wing['drag'],base['drag']+10);self.assertLess(wing['front'],base['front'])
        self.assertGreater(lip['front'],base['front']+25);self.assertGreater(lip['balance'],base['balance'])      # at a fixed height the lip gives 26 to 30 N in every version of the car. On its springs it gave 55 with standard springs behind, because the nose sank with it, and gives 33 with soft ones
        self.assertGreater(low['front']+low['rear'],1.2*(high['front']+high['rear']));self.assertLess(base['ride'][1],base['standing'][1]-8)      # it sinks on its springs
    def test_lift_is_reported_as_it_is(self):
        a=car();a.on['wing']=a.on['gurney']=False;a.cache=None;r=run(a);self.assertNotIn('Rear wing',[p['name'] for p in r['parts']]);self.assertEqual(r['lost'],[])
        body=next(p for p in r['parts'] if p['name']=='Body');self.assertLess(body['front'],0)

class Joints(unittest.TestCase):
    def test_a_forgotten_wing_flies(self):
        """Without its bolts it falls over backwards under its own weight, onto the body. The wind takes it off, a little earlier the more it comes from the side.
        Straight on, or less than 2 degrees from it, the wing rocks on the body and goes at 134 to 154 km/h with standard springs behind and at 131 to 164 with soft ones, without order. So the order is asked from 2 degrees on."""
        a=forgotten(car(),'wing');stand=tunnel.Stand(a.save());p=stand.world.car_held(stand.i)[1][ROW['wing']];self.assertEqual(p[0],1.);self.assertGreater(-2*math.degrees(math.asin(p[5])),40.)
        gone=[]
        for yaw in (0.,2.,4.,5.,6.,10.):
            r=run(a,speed=300.,yaw=yaw);self.assertEqual([x['name'] for x in r['lost']],['Rear wing','Gurney flap'],yaw);self.assertIn('wing',r['lost'][0]['parts']);gone.append(r['lost'][0]['kmh'])      # the flap sits on it
        self.assertTrue(all(90<x<170 for x in gone),gone);gone=gone[1:];self.assertTrue(all(-12<=b-a<=2 for a,b in zip(gone,gone[1:])),gone);self.assertLess(gone[-1],gone[0]-5)
        self.assertLess(r['rear'],run(car(),speed=300.,yaw=10.)['rear']-600);self.assertIn('Came off: rear wing',r['summary'])
    def test_a_tight_car_stays_whole(self):
        r=run(car(),speed=350.);self.assertEqual(r['lost'],[]);self.assertNotIn('loosened',r)
    def test_the_balance_does_not_touch_the_car(self):
        a=barely(car(),'wing',.15);was=json.dumps(a.save(),sort_keys=True,default=str);tunnel.balance(a.save(),speed=300.);self.assertEqual(json.dumps(a.save(),sort_keys=True,default=str),was)
    def test_the_same_car_gives_the_same_numbers(self):
        a=car().save();self.assertEqual(tunnel.balance(a,speed=200.,yaw=5.),tunnel.balance(a,speed=200.,yaw=5.))

class Sweeps(unittest.TestCase):
    def test_all_of_them(self):
        r=run(car(),sweep='all');s=r['sweeps'];self.assertEqual({k:tuple(x['at'] for x in l) for k,l in s.items()},tunnel.SWEEPS)
        self.assertTrue(all(b['drag']>a['drag'] for a,b in zip(s['speed'],s['speed'][1:])));down=[x['downforce'] for x in s['height']];top=down.index(max(down));self.assertEqual(down[top:],sorted(down[top:],reverse=True));self.assertLess(s['height'][top]['at'],40)      # the higher above its best clearance, the less
        self.assertAlmostEqual(s['yaw'][0]['drag'],r['drag'],delta=1);self.assertTrue(all(b['side']<a['side'] for a,b in zip(s['yaw'],s['yaw'][1:])))
        one=run(car(),speed=240);self.assertAlmostEqual(next(x['downforce'] for x in s['speed'] if x['at']==240),one['downforce'],delta=.02*one['downforce'])
    def test_bad_wishes(self):
        for wish in (dict(speed=5),dict(speed=9e9),dict(speed=math.nan),dict(speed='fast'),dict(speed=True),dict(yaw=60),dict(height=2),dict(sweep='tilt'),dict(sweep=[3])):
            with self.subTest(wish),self.assertRaises(ValueError):tunnel.wishes(wish)
        with self.assertRaisesRegex(ValueError,'cannot stand'):
            a=car()
            for p in ('tyre.fl','rim.fl','hub.fl','upright.fl'):a.on[p]=False
            a.cache=None;tunnel.balance(a.save())

def brick():
    """A long box over the belt, mirrored left and right."""
    x,y,z=40,24,80;s=np.zeros((y,x,z),np.uint8);s[1:9,12:28,30:58]=1;return s
class Flow(unittest.TestCase):
    STEPS=(300,100,200)
    def test_around_a_box(self):
        s=brick();a,force=air_flow(s,(),0.,self.STEPS,2);self.assertTrue(np.isfinite(a).all());v,cp,swing=a[:3],a[3],a[4]
        self.assertTrue((v[:,s>0]==0).all());self.assertLess(abs(v[0]+v[0][:,::-1]).max(),2e-3);self.assertLess(abs(cp-cp[:,::-1]).max(),5e-3)       # a mirrored shape has mirrored air
        self.assertGreater(cp[4,20,58],.7);self.assertLess(cp[10,20,50],-.2)                # it piles up in front and pulls over the edge
        self.assertAlmostEqual(v[2,12:20,6:34,72].mean(),-1,delta=.08);self.assertGreater(v[2,4,20,24],-.5)                                   # the stream far ahead, the wake behind
        # What enters a box around the body leaves it: walls let no air through.
        m=(1+cp*.5*.11**2*3)*v;mid=lambda q,k,axis:(q.take(k,axis)+q.take(k+1,axis))/2          # flow through the face between two cells
        out=mid(m[2],66,2)[:20,5:35].sum()-mid(m[2],16,2)[:20,5:35].sum()+mid(m[0],34,1)[:20,17:67].sum()-mid(m[0],4,1)[:20,17:67].sum()+mid(m[1],19,0)[5:35,17:67].sum()
        self.assertLess(abs(out)/600,.02,'share of the inflow');self.assertLess(force[0,2],-60)
    def test_yaw_blows_from_the_left(self):
        a,force=air_flow(brick(),(),math.radians(10),self.STEPS,2);self.assertLess(a[0][14:20,4:36,70].mean(),-.12);self.assertLess(force[0,0],0)
    def test_the_job_of_the_page(self):
        s=brick();pack=lambda b:base64.b64encode(gzip.compress(b)).decode();steps,tunnel.STEPS=tunnel.STEPS,(100,20,40)
        self.addCleanup(setattr,tunnel,'STEPS',steps);r=tunnel.flow([40,24,80],pack(s.tobytes()),[]);d=np.frombuffer(gzip.decompress(base64.b64decode(r['data'])),np.int8);self.assertEqual(d.size,5*s.size);self.assertGreater(r['cda'],0)
        for bad in (dict(size=[40,24]),dict(size=[41,24,80]),dict(size=[400,24,80]),dict(solid='x'),dict(solid=pack(b'\1'*9)),dict(solid=pack(bytes(s.size-1)+b'\7')),dict(solid=None),dict(wheels=[[1,2,3]]),dict(wheels=[[1,2,3,math.nan]]),dict(yaw=90)):
            with self.subTest(bad),self.assertRaises(ValueError):tunnel.flow(**{**dict(size=[40,24,80],solid=pack(s.tobytes()),wheels=[]),**bad})

class Grid(unittest.TestCase):
    """physics/test_lattice.cpp: flows with a known answer. All at the same time, one to three threads each."""
    def test_known_flows(self):
        from engine.check_build import native_binary
        import engine
        here=engine.HERE;exe=native_binary(here/'.cache'/'test_lattice',[here.parent/'physics'/n for n in ('lattice.cpp','test_lattice.cpp')],False,here)
        jobs=[(n,subprocess.Popen([str(exe),n,t],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)) for n,t in (('channel','1'),('vortices','1'),('crews','3'),('ball','3'),('beam','1'))]
        for n,p in jobs:
            text=p.communicate()[0];print(text,end='',flush=True)
            with self.subTest(n):self.assertEqual(p.returncode,0,text)
try:from test_garage_agent import Case,SCREWS,UNDO,WRENCH
except ImportError:Case=None
class Agent(Case):
    def test_tool(self):
        text=self.do('wind_tunnel');self.assertRegex(text,r'Drag 2,[34]\d\d N\. Downforce 8,\d\d\d N: front 1,\d\d\d N, rear 6,\d\d\d N');self.assertIn('Rear wing:',text);self.assertNotIn('change against',text)
        lock=next(a['lock'] for a in json.loads(self.garage.parts)['adjusters'] if a['id']=='wing_angle')
        self.crew(dict(op='turn',id=lock,tool=UNDO[lock],turns=-.5),dict(op='adjust',id='wing_angle',value=12),dict(op='torque',id=lock,tool=WRENCH[lock],target=SCREWS[lock]['torque']));text=self.do('wind_tunnel',sweep='speed');self.assertRegex(text,r'rear 6,\d\d\d N \(\+[23]\d\d\)');self.assertRegex(text,r'Rear wing: -\d+ \(-\d+\) \|');self.assertIn('Over speed',text)
        self.assertIn('no comparison',self.do('wind_tunnel',yaw=5));self.assertEqual(self.garage.car('a'*40).set['wing_angle'],12)
        self.assertIn('30 to 350',self.do('wind_tunnel',bad=True,speed=900))
if __name__=='__main__':unittest.main()
