"""The ground beside the road is the drawn one: the engine and the page have the same height behind the rails, it joins the road without a step or a kink, and a car lies on it.
`python test_land.py save` writes test_land.bin, the page's heights for machines without Node.js; do it whenever race/track.js, race/world.js (rows, seams, hills) or terrain.bin change."""
import json,math,shutil,subprocess,sys,unittest,zlib
from pathlib import Path
import numpy as np
import engine
from arena import TRACK,LENGTH,World,pack
from assembly import Assembly
HERE=Path(__file__).resolve().parent;KEPT=HERE/'test_land.bin'
def page(**ask):
    import race_server
    r=subprocess.run(['node','test_land.mjs'],cwd=HERE,input=json.dumps(dict(ask,course=race_server.course())),capture_output=True,text=True,timeout=120)
    if r.returncode:raise RuntimeError(r.stderr[-2000:])
    return np.array(json.loads(r.stdout))
def kept():return np.frombuffer(zlib.decompress(KEPT.read_bytes()),'<f4').reshape(-1,3).astype(float)
class Land(unittest.TestCase):
    def setUp(self):self.world=World(TRACK)
    def heights(self,places):return np.array([engine._lib.world_ground(self.world._w,x,z) for x,z in places])
    def compare(self,a):
        self.assertGreaterEqual(len(a),10000);off=np.abs(self.heights(a[:,:2])-a[:,2]);k=off.argmax();self.assertLess(off[k],.05,a[k])
        self.assertLess(np.median(off),.01)
    def test_engine_and_page_agree(self):self.compare(kept())
    @unittest.skipUnless(shutil.which('node'),'needs Node.js')
    def test_engine_and_page_agree_now(self):self.compare(page(random=10000,seed=5)[:,:3])
    def across(self,s,side):
        """Places from just before the rail to 6 m behind the rail, 2 cm apart, square to the road."""
        w=self.world;i=int(s//4);d=TRACK
        import circuit as c
        p,q=c.center[i],c.center[(i+1)%len(c.center)];t=(q-p)/np.linalg.norm(q-p);left=c.rail_left if side<0 else c.rail_right;r=float(left[i])
        y=np.arange(r-.3,r+6,.02);return y-r,[(p[0]-t[1]*side*v,p[1]+t[0]*side*v) for v in y]
    def test_no_step_and_no_kink_at_the_rail(self):
        for s in range(200,int(LENGTH),517):
            for side in(-1,1):
                y,at=self.across(s,side);h=self.heights(at);d=np.diff(h)
                near=y[1:]<1.15                                    # from 1.2 m on lie flat triangles with edges between them, as they are drawn
                self.assertLess(np.abs(d).max(),.035,(s,side))
                self.assertLess(np.abs(np.diff(d))[near[1:]].max(),.012,(s,side))
    def test_wheels_know_what_they_stand_on(self):
        """Forest floor at one place, grass at another, as the map of the woodland (cover.bin) has it. Both are soft ground."""
        for s,y,kind in((700.,-20.,3),(1000.,20.,2)):
            w=World(TRACK);c=w.car_add(pack(Assembly().spec()),s,y,0.);w.world_step(.05);self.assertEqual(list(w.car_state(c)['surface']),[kind]*4)
    def test_a_car_behind_the_rail_lies_on_the_drawn_ground(self):
        """Set down 14 m and 25 m from the middle of the road at places all round the lap: after 3 s it lies where the ground carries it."""
        for s in range(700,int(LENGTH)-700,2600):
            for y in(-25.,-14.,14.,25.):
                w=World(TRACK);c=w.car_add(pack(Assembly().spec()),float(s),y,0.);w.car_input(c,(0,0,1.)+(0.,)*5);w.world_step(3.)
                a=w.car_state(c);p=a['position'];high=p[1]-engine._lib.world_ground(w._w,p[0],p[2]);self.assertTrue(-.1<high<1.1,(s,y,high))
if __name__=='__main__':
    if sys.argv[1:]==['save']:KEPT.write_bytes(zlib.compress(page(random=10000,seed=2)[:,:3].astype('<f4').tobytes(),9));print(KEPT.stat().st_size)
    else:unittest.main()
