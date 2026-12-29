"""The workshop: its data, shapes, hands and sounds, and that the page gets them."""
import json,math,os,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
HERE=Path(__file__).resolve().parent;SHOP=HERE/'race/shop';DATA=json.loads((SHOP/'tools.json').read_text(encoding='utf-8'))
def places():
    for t in DATA['tools']:
        yield from ((t['id'],p) for p in ([t['home']] if t['home'] else [])+list((t['model'].get('places') or {}).values()))
    for k,s in DATA['sets'].items():yield from ((k,p) for p in [*s['places'].values(),*(s.get('extension_places') or [])] if p)
class Shop(unittest.TestCase):
    def test_every_tool_has_what_a_hand_needs(self):
        ids=[t['id'] for t in DATA['tools']];self.assertEqual(len(ids),len(set(ids)));self.assertGreaterEqual(len(ids),45)
        for t in DATA['tools']:
            with self.subTest(tool=t['id']):
                self.assertTrue(t['name'] and t['use'] and t['care']);self.assertTrue(0<t['mass']<8,t['mass']);self.assertTrue(t['grips'])
                for g in t['grips']:self.assertAlmostEqual(math.hypot(*g['axis']),1,places=3);self.assertTrue(.001<g['radius']<.09 and g['length']>0)
                if t['turn']:self.assertGreater(t['turn']['lever'],0);self.assertGreater(t['turn']['most'],0)
                for m in t['moves']:self.assertIn(m['kind'],('turn','slide','screw'));self.assertAlmostEqual(math.hypot(*m['axis']),1,places=3)
    def test_every_tool_has_a_place_in_the_room(self):
        drawers={d['id'] for d in DATA['room']['trolley']['drawers']};w,h,d=DATA['room']['size']
        for name,p in places():
            self.assertAlmostEqual(math.hypot(*p['turn']),1,places=3,msg=name);x,y,z=p['at']
            self.assertTrue(abs(x)<=w/2 and 0<=y<h and abs(z)<=d/2,(name,p));self.assertTrue(p['on'] in drawers or p['on'] in ('wall','bench','trolley','floor'),p['on'])
    def test_what_hides_a_part_can_itself_be_seen(self):
        from garage import PARTS,SCREWS
        t=json.loads((SHOP/'hidden.json').read_text(encoding='utf-8'));names=t['names'];self.assertLessEqual(set(names),set(PARTS));self.assertEqual(set(names),set(t['prints']))
        for state in ('closed','open'):
            for what,ids in (('parts',set(names)),('screws',set(SCREWS))):
                self.assertLessEqual(set(t[state][what]),ids)
                for k,way in t[state][what].items():
                    self.assertTrue(way,k)
                    for c in way:self.assertNotIn(names[c],t[state]['parts'],k+' would be hidden by something that is not drawn')
        for k,way in t['dark'].items():
            for c in way:self.assertNotIn(names[c],t['dark'],'the shadow of '+k+' would be hidden in one that is not drawn')
        self.assertGreater(len(t['dark']),500);self.assertGreater(len(t['closed']['parts']),300);self.assertGreater(len(t['closed']['screws']),140)      # 147: openings for hands and the wells of the plugs let the eye reach more screws than before
    @unittest.skipUnless(shutil.which('node') and (HERE.parent/'tools/shop/hidden.mjs').exists(),'needs Node.js and the tools')
    def test_the_table_of_hidden_parts_fits_the_car(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);(d/'package.json').write_text('{"type":"module"}');shutil.copytree(HERE/'race',d/'race',ignore=lambda at,names:[n for n in names if Path(at).name=='assets' and n not in ('three.js','car.glb')])
            r=subprocess.run(['node',HERE.parent/'tools/shop/hidden.mjs','--check'],capture_output=True,text=True,timeout=240,env={**os.environ,'PYTHON':sys.executable,'RACE':str(d/'race')})
            self.assertEqual(r.returncode,0,'\n'+(r.stderr or r.stdout)[-1500:])
    def test_the_page_gets_every_file(self):
        from race_server import FILES
        for p in SHOP.iterdir():self.assertIn('/shop/'+p.name,FILES)
        for n in ('shop-floor.jpg','shop-light.jpg','shop-light.bin','shop-light-low.bin','shop-hands.bin','shop-sleeve.bin','shop-leg.bin','shop-figure.bin'):self.assertIn('/assets/'+n,FILES)
        self.assertLess(sum((HERE/'race'/n).stat().st_size for u,(n,_) in FILES.items() if '/shop' in u),3e6)
        plain='\n'.join(p.read_text(encoding='utf-8') for p in SHOP.glob('*.js'));self.assertNotIn('http',plain)
    @unittest.skipUnless(shutil.which('node'),'needs Node.js')
    def test_shapes_hands_and_sounds(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);shutil.copytree(SHOP,d/'shop');(d/'assets').mkdir();(d/'package.json').write_text('{"type":"module"}')
            for n in ('three.js','shop-light.bin','shop-light-low.bin','shop-hands.bin','shop-sleeve.bin','shop-leg.bin','shop-figure.bin'):shutil.copy(HERE/'race/assets'/n,d/'assets')
            shutil.copy(HERE/'race/second.js',d);shutil.copy(HERE/'test_shop.mjs',d);r=subprocess.run(['node',d/'test_shop.mjs',d],capture_output=True,text=True,timeout=240)
            self.assertEqual(r.returncode,0,(r.stderr or r.stdout)[-1500:])
if __name__=='__main__':unittest.main()
