"""Shell panels, wheel arches and paint: mass, air loads, fit, looks and saving."""
import json,re,tempfile,unittest
from pathlib import Path
import assembly as A,engine,look as looks,paint
from builds import BUILDS
from garage import Garage,OPS
from look import look
from parts import shells
def car(**variants):
    c=A.Assembly();c.variant.update({k.replace('__','.'):v for k,v in variants.items()});return c
def all4(kind,v):return {f'{kind}.{c}':v for c in A.CORNERS}
def sheet(c):return c.inspect()['sheet']
def with_(d):c=A.Assembly();c.variant.update(d);return c
BASE=sheet(A.Assembly())
def charge(c):
    """The car after 8 s of full throttle from 45 m/s."""
    w=engine.World();w.car_add(engine.pack(c.spec()),speed=45.)
    for k,row in enumerate(c.installed_joints().values()):w.car_joint(0,k,row)
    w.car_input(0,[0.,1.,0.,5,0.,0.,0.,0.]);w.world_step(8.);return w.car_state(0)
class Shells(unittest.TestCase):
    def test_materials(self):
        """The three materials follow from skin areas, thicknesses and densities, and a softer panel leaves more drag at its edges."""
        for i in ('front_clam','rear_clam','door.l'):
            m={v['id']:v for v in A.PARTS[i]['variants']};self.assertLess(m['carbon']['mass'],m['aluminium']['mass']);self.assertLess(m['aluminium']['mass'],m['fibreglass']['mass'])
            self.assertAlmostEqual(sheet(with_({i:'aluminium'}))['total_mass']-BASE['total_mass'],m['aluminium']['mass']-m['carbon']['mass'],delta=.02)
            self.assertGreater(sheet(with_({i:'fibreglass'}))['drag_area'],BASE['drag_area'])
        self.assertGreater(shells.bulge('aluminium'),shells.bulge('fibreglass'));self.assertGreater(shells.bulge('fibreglass'),shells.bulge('carbon'))
    def test_standard_unchanged(self):
        """The car as delivered: its weight, and what the engine measures on its springs at 250 km/h."""
        self.assertAlmostEqual(BASE['total_mass'],1538.23,delta=.1);self.assertAlmostEqual(BASE['drag_area'],.813,delta=.003);self.assertAlmostEqual(sum(BASE['downforce_250']),8083,delta=60)
    def test_air(self):
        s=lambda **d:sheet(car(**d));f=lambda x:x['downforce_250'];d=lambda x:x['drag_area']
        a=s(front_clam='louvred');self.assertGreater(f(a)[0],f(BASE)[0]+20);self.assertGreater(d(a),d(BASE))
        self.assertAlmostEqual(d(s(rear_clam='longtail')),d(BASE),delta=.012);self.assertGreater(d(s(roof='scoop')),d(BASE)+.01)
        cold,warm=charge(car(roof='scoop')),charge(car());self.assertGreater(cold['cooling_air'][2],1.2*warm['cooling_air'][2]);self.assertLess(cold['charge_temp'],warm['charge_temp']-1)      # more air through the intercoolers
        z=lambda c:(lambda p:p['yaw']/p['side'])(engine.air_areas(c.spec(),side=5.))       # where side wind pushes
        self.assertLess(z(car(rear_clam='longtail')),z(car())-.03);self.assertLess(z(car(fin='tall')),z(car(fin='short')));self.assertLess(z(car(fin='short')),z(car()))
        c=car(fin='tall');c.on['fin']=False;self.assertAlmostEqual(z(c),z(car()),places=3)
    def test_arches(self):
        """Wide arches add frontal area, less at the back when the front ones are wide too, and make room for wider tyres and spacers."""
        d=lambda x:sheet(with_(x))['drag_area']-BASE['drag_area'];front={k:v for k,v in all4('arch','wide').items() if k[5]=='f'};rear={k:v for k,v in all4('arch','wide').items() if k[5]=='r'}
        self.assertTrue(.2*shells.ARCH['front']['area']<d(front)<shells.ARCH['front']['area'],d(front));self.assertGreater(d(rear),d(front));          # rounded, so well below a flat plate of both
        self.assertLess(d({**front,**rear}),d(front)+d(rear))
        c=with_(all4('arch','wide'));self.assertGreater(c.spec()['hull'][3],A.Assembly().spec()['hull'][3])
        c=with_(all4('rim','broad'));self.assertFalse(c.inspect()['ready']);self.assertIn('tyre stands 8 mm too far out',c.inspect()['problems'][0]['text'])
        c=with_({**all4('rim','broad'),**all4('arch','wide')});self.assertTrue(c.inspect()['ready']);self.assertEqual([round(x,3) for x in c.spec()['tyre_width']],[.315,.315,.355,.355])
        self.assertGreater(sheet(c)['total_mass'],BASE['total_mass']+15)
        c=A.Assembly()
        for i in A.CORNERS:c.set['spacer.'+i]=17
        self.assertTrue(c.inspect()['ready']);c.set['spacer.fl']=18;self.assertFalse(c.inspect()['ready']);c.variant['arch.fl']='wide';self.assertTrue(c.inspect()['ready'])
    def test_fitting(self):
        """An arch comes off with its own screws, before its clamshell."""
        c=A.Assembly()
        with self.assertRaises(ValueError):c.act(dict(op='remove',id='arch.fl'))
        for f in A.PARTS['front_clam']['fasteners']:c.act(dict(op='turn',id=f,tool='gun' if A.SCREWS[f]['size'] in A.TOOLS['gun']['sizes'] else 'torx',turns=-100))
        with self.assertRaises(ValueError):c.act(dict(op='remove',id='front_clam'))
        r=c.act(dict(op='service',scope=[],variants={'arch.rl':'wide','rear_clam':'longtail','fin':'tall'},record=True));self.assertTrue({'arch.rl','rear_clam','fin'}<={o['id'] for o in r['ops'] if o['op']=='fit'})
class Inside(unittest.TestCase):
    def test_same_list_on_both_sides(self):
        """look.py and race/look.js name the same parts that cannot be seen from outside, and only parts that exist."""
        js=re.search(r"const INNER=/\^\((.+?)\)\$/",(Path(__file__).parent/'race'/'look.js').read_text(encoding='utf-8'))[1].split('|')
        self.assertEqual(sorted(js),sorted(looks.INTERNAL));self.assertEqual(looks.INTERNAL-{i.split('.')[0] for i in A.PARTS},set())

class Paint(unittest.TestCase):
    def test_check(self):
        c=A.Assembly();r=c.act(dict(op='paint',base='#FF8800',finish='pearl',number='7',name='  Blue   Racing '));self.assertEqual(c.paint,dict(base='#ff8800',finish='pearl',number=7,name='Blue Racing'))
        self.assertEqual(set(r['changed']['paint']),set(paint.KEYS));c.act(dict(op='paint',base=None,pattern='stripes'));self.assertEqual(c.paint,dict(finish='pearl',number=7,name='Blue Racing',pattern='stripes'))
        for bad,word in ((dict(base='red'),'hexadecimal'),(dict(second='#12345'),'hexadecimal'),(dict(finish='chrome'),'gloss, metallic, pearl'),(dict(pattern='tiger'),'stripes'),(dict(number=1000),'999'),(dict(number=True),'999'),(dict(number=1.5),'999'),
                         (dict(name='<b>x</b>'),'Allowed are letters'),(dict(name='x'*17),'16'),(dict(name=5),'16'),(dict(name='\u202eabc'),'Allowed'),(dict(rims=['#ffffff']),'hexadecimal'),({},'base, second')):
            before=dict(c.paint)
            with self.assertRaises(ValueError) as e:c.act(dict(op='paint',**bad))
            self.assertIn(word,str(e.exception));self.assertEqual(c.paint,before)
        c.act(dict(op='reset'));self.assertEqual(c.paint,{})
    def test_mass(self):
        full,bare,wrap=(paint.mass(dict(finish=f)) for f in('gloss','carbon','vinyl'));self.assertTrue(1.8<full<4);self.assertLess(bare,.35*full);self.assertLess(wrap,.7*full)
        c=A.Assembly();c.act(dict(op='paint',base='#ffffff',rims='#ffffff'));self.assertAlmostEqual(sheet(c)['total_mass'],BASE['total_mass'],places=3)          # another colour weighs the same
        c.act(dict(op='paint',finish='carbon'));self.assertAlmostEqual(sheet(c)['total_mass']-BASE['total_mass'],bare-paint.mass({}),delta=.01)
        for k in('drag_area','downforce_250'):
            for a,b in zip(*(x if isinstance(x,list) else [x] for x in(sheet(c)[k],BASE[k]))):self.assertAlmostEqual(a,b,delta=12)      # it stands a hair higher, and the floor feels that
    def test_look(self):
        """Paint is public, small and part of the look's name."""
        c=A.Assembly();plain=look(c,public=True);self.assertEqual(plain[1],{})
        c.act(dict(op='paint',base='#101010',second='#f0f0f0',finish='matt',pattern='split',number=999,name='W'*16,rims='#c0a040',calipers='#d01010'));a=look(c,public=True);self.assertEqual(a[1]['paint'],c.paint);self.assertNotEqual(a[0],plain[0])
        c.variant.update({**all4('arch','wide'),'front_clam':'louvred','rear_clam':'longtail','fin':'tall','roof':'scoop','mirror.l':'camera','mirror.r':'camera','skirt.l':'footplate','skirt.r':'footplate',**all4('rim','broad')})
        n,d=look(c,public=True);self.assertLess(len(json.dumps(d)),1200);self.assertEqual(d['variant'],{k:v for k,v in c.variant.items() if v!=A.PARTS[k]['default']});self.assertNotEqual(n,a[0]);self.assertEqual(n,look(A.Assembly(c.save()),public=True)[0])
        c.variant['front_clam']='aluminium';self.assertNotIn('front_clam',look(c,public=True)[1]['variant'])                # painted sheet metal looks like painted carbon
    def test_save(self):
        c=A.Assembly();c.act(dict(op='paint',number=0,calipers='#ff0000'));back=A.Assembly(json.loads(json.dumps(c.save())));self.assertEqual(back.paint,dict(number=0,calipers='#ff0000'))
        self.assertEqual(A.Assembly(dict(paint=dict(base='x',number=12,name='<script>',other=1))).paint,dict(number=12));self.assertEqual(A.Assembly(dict(paint=[1])).paint,{});self.assertEqual(A.Assembly({}).paint,{})
        with tempfile.TemporaryDirectory() as t:
            g=Garage(Path(t));o='a'*40;g.request(dict(owner=o,op='paint',base='#00ff00',pattern='fade'),crew=('paint',));self.assertEqual(g.request(dict(owner=o,op='state'))['state']['paint']['pattern'],'fade')
            g.request(dict(owner=o,op='service',scope=[],variants={'fin':'tall'}),crew=OPS);g.request(dict(owner=o,op='keep',name='Green'));g.request(dict(owner=o,op='paint',base='#0000ff'),crew=OPS)
            r=g.request(dict(owner=o,op='build',own='Green'),crew=OPS);self.assertEqual(r['changed']['paint']['base'],'#00ff00');self.assertEqual(g.car(o).paint,dict(base='#00ff00',pattern='fade'))
            r=g.request(dict(owner=o,op='build',id='track'),crew=OPS);self.assertEqual(g.car(o).paint,dict(base='#00ff00',pattern='fade'))                                     # the workshop's builds leave the paint
            f=g.shelf(o);l=json.loads(f.read_text());del l[0]['paint'];f.write_text(json.dumps(l));g.request(dict(owner=o,op='build',own='Green'),crew=OPS);self.assertEqual(g.car(o).variant['fin'],'tall')          # saved before there was paint
            with self.assertRaisesRegex(ValueError,'finish must be'):g.request(dict(owner=o,op='paint',finish='gold'),crew=OPS)
if __name__=='__main__':unittest.main()
