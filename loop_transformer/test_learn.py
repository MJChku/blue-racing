"""What the game explains: every text can be filled from the car, every experiment comes from the engine, and the look back says only what was recorded."""
import json,math,random,re,unittest
from pathlib import Path
from unittest import mock
import numpy as np
import again,compare,garage_agent,learn,moment
from assembly import Assembly,PARTS
from damage import kind_of
from test_garage_agent import Case,OWNER
from test_human import Seat
WEB=Path(__file__).resolve().parent/'race'

class Words(unittest.TestCase):
    def test_every_text_is_whole_and_filled(self):
        car=Assembly();book=learn.plan();text=learn.words('parts');kinds={kind_of(i) for i in PARTS};seen=[]
        self.assertEqual(set(text),set(book['parts']))
        for key,v in book['parts'].items():
            self.assertEqual({*learn.DEPTHS,*learn.FIELDS,'name'},set(text[key])-{'game'},key);self.assertLessEqual(set(v['kinds']),kinds,key);seen+=v['kinds']
            self.assertLessEqual(set(v['sources']),set(book['sources']),key);self.assertLessEqual(set(v.get('trials',[])),set(learn.TRIALS),key);self.assertTrue(v['sources'],key)
            for kind in v['kinds']:
                f=learn.facts(car,learn.example(kind));self.assertFalse([k for k in learn.DEPTHS+learn.FIELDS if re.search(r'[{}]|nan|inf\b',f[k])],kind)
        groups=[v['group'] for v in book['parts'].values()];self.assertEqual(sum(a!=b for a,b in zip(groups,groups[1:])),len(set(groups))-1,'each group stands together in the list')
        self.assertEqual(len(seen),len(set(seen)),'one text per kind');self.assertEqual(set(seen),kinds,'every kind has a text')
    def test_numbers_follow_the_car(self):
        """No number in a text is written down: another part in the car gives another number."""
        a,b=Assembly(),Assembly();b.variant['spring.fl']=next(v['id'] for v in PARTS['spring.fl']['variants'] if v['id']!=a.variant['spring.fl']);b.set['pressure.fl']=a.set['pressure.fl']+.3
        self.assertNotEqual(learn.facts(a,'spring.fl')['physics'],learn.facts(b,'spring.fl')['physics']);self.assertNotEqual(learn.facts(a,'tyre.fl')['physics'],learn.facts(b,'tyre.fl')['physics'])
    def test_a_translation_may_be_unfinished(self):
        self.assertEqual(learn.over({'a':{'b':'one','c':'two'}},{'a':{'b':'eins'}}),{'a':{'b':'eins','c':'two'}});self.assertEqual(learn.words('words','xx'),learn.words('words'))
    def test_a_part_without_a_text_says_so(self):
        with mock.patch.object(learn,'entry',return_value=None):f=learn.facts(Assembly(),'block')
        self.assertFalse(f['written']);self.assertNotIn('short',f)
    def test_questions_for_the_mechanic(self):
        """Ten questions for the trial with a small language model. They may only ask for what the game can tell."""
        q=json.loads((learn.HERE/'questions.json').read_text(encoding='utf-8'));self.assertEqual(len({x['id'] for x in q}),10);n=learn.numbers(Assembly(),'rim.fl')
        for x in q:self.assertIn(x['tool'],garage_agent.NAMES);self.assertLessEqual(set(x['about']),set(learn.plan()['parts']));self.assertLessEqual(set(x['live']),set(n));self.assertGreaterEqual(len(x['must']),2);self.assertGreaterEqual(len(x['never']),2)
    def test_lessons_and_page(self):
        acts=learn.plan()['lessons']
        self.assertGreaterEqual(len(acts),6)
        for course in learn.words('lessons').values():
            for k,l in course['lessons'].items():
                self.assertTrue(acts[k]['acts'] and acts[k]['sources']);self.assertLessEqual(set(acts[k]['sources']),set(learn.plan()['sources']))
                for i,s in enumerate(l['steps']):
                    act=acts[k]['acts'].get(str(i));self.assertEqual(bool(act),'do' in s,(k,i));self.assertNotRegex(s['text'],r'[{}]')        # something to do needs its button, and the other way round
                    if act in ('star','circle'):self.assertIn('right',s)
                    if act=='star':self.assertIn('wrong',s)
                for i,act in acts[k]['acts'].items():
                    self.assertLess(int(i),len(l['steps']));name=act.split(':')
                    if name[0]=='trial':self.assertIn(name[1],learn.TRIALS)
                    if name[0]=='garage' and len(name)>1:self.assertIn(name[1],PARTS)
        page=(WEB/'learn.js').read_text(encoding='utf-8')+(WEB/'lookback.js').read_text(encoding='utf-8');self.assertNotIn('innerHTML',page);self.assertNotIn('eval(',page)
        w=learn.words('words')
        for k in re.findall(r'\bW\.(\w+)',page):self.assertIn(k,w)
        for k in re.findall(r"row\('(\w+)'",page):self.assertIn(k,w)
        for k in re.findall(r'\bL\.(\w+)',(WEB/'lookback.js').read_text(encoding='utf-8')):self.assertIn(k,w['look'])

class Trials(unittest.TestCase):
    """The physics is asked again each time. These checks compare with textbooks, not with stored results."""
    def go(self,trial,choice=None,car=None):
        r=learn.experiment(trial,car,choice);t=learn.told(r);self.assertNotRegex(' '.join([t['says'],t['why'],t['road']]),r'[{}]|nan')
        self.assertTrue(0<=r['answer']<len(learn.words('trials')[trial]['options']));self.assertTrue(all(c['trace'] for c in r['cases']));return r,*[c['numbers'] for c in r['cases']]
    def test_twice_the_speed(self):
        r,a,b=self.go('speed','50 and 100');self.assertAlmostEqual(b['energy_kj']/a['energy_kj'],4,delta=.1);self.assertTrue(3.3<b['metres']/a['metres']<4.2);self.assertEqual(r['answer'],2)
        for x in (a,b):v=x['kmh']/3.6;self.assertTrue(.85*v*v/2/9.81/1.6<x['metres']<v*v/2/9.81/.8);self.assertAlmostEqual(x['whole'],x['react_m']+x['metres'])
    def test_the_gap(self):
        r,a,b=self.go('distance','100');self.assertTrue(a['hit'] and not b['hit']);self.assertEqual(r['answer'],1);self.assertAlmostEqual(b['left_m'],b['gap_m']-b['react_m'],delta=2.5)      # equal brakes: only the reaction counts
    def test_wheel_nuts(self):
        r,a,b=self.go('nuts','5');self.assertFalse(a['lost']);self.assertTrue(b['lost']);self.assertLess(b['slack_m'],b['lost_m']);self.assertGreater(a['clamp_end'],99);self.assertAlmostEqual(b['clamp_kn']/a['clamp_kn'],.05,delta=.01)
        r,a,b=self.go('nuts','50');self.assertFalse(b['lost']);self.assertEqual(r['answer'],0)
    def test_water_and_grooves(self):
        _,dry,wet=self.go('rain','1');self.assertGreater(wet['metres'],1.2*dry['metres']);_,bald,cut=self.go('grooves','100');self.assertGreater(bald['metres'],1.1*cut['metres'])
    def test_balance(self):self.go('balance')
    def test_refusals(self):
        for q in (('nothing',None),(['speed'],None),('speed','9')):
            with self.assertRaises(ValueError):learn.experiment(q[0],None,q[1])

class Skill:
    """Tyres that hold 10 m/s2 in every direction, and 60 % of that in water."""
    def corner(self,v):return 10.
    def brakes(self,v):return 10.
    def left(self,mm,v):return 1. if mm<.1 else .6
def rows(n=200,v=30.,s=3000.,**more):
    """A recording: n tenths of a second. A value in `more` may be a function of the index."""
    out=[]
    for i in range(n):
        r=dict(T=i/10,S=s+v*i/10,V=v,GAS=.3,BRAKE=0.,Y=0.,SLIDE=0.,OFF=0,KERB=False,LOCK=False,GAP=None,LEAD=None,WATER=0.,POWER=False,SIDE=0.,WHEEL=0.,ON=True,FRONT=0.,REAR=0.)
        r.update({k:f(i) if callable(f) else f for k,f in more.items()});out.append(tuple(r.values()))
    return out
class LookBack(unittest.TestCase):
    def tell(self,kind,at=10.,r=None,worn=(0.,)*4,size=20):
        r=r or rows();x=r[round(at*10)];return learn.story(r,[dict(kind=kind,t=at,s=x[learn.S],v=x[learn.V],size=size)],Skill(),list(worn),r[0][learn.S])
    def causes(self,*a,**k):return [c['id'] for c in self.tell(*a,**k)['moments'][0]['causes']]
    def test_only_what_was_recorded(self):
        with mock.patch('driver.ARC',[0.]*6000):
            self.assertEqual(self.causes('slide'),[])
            self.assertEqual(self.causes('car',r=rows(GAP=15.)),['close']);self.assertEqual(self.causes('car',r=rows(GAP=70.)),[])
            self.assertEqual(self.causes('slide',r=rows(WATER=1.)),['water']);self.assertIn('kerb',self.causes('off',r=rows(KERB=lambda i:90<i<99)))
            self.assertEqual(self.causes('slide',r=rows(SIDE=7.,BRAKE=.5)),['both']);self.assertEqual(self.causes('slide',r=rows(SIDE=7.,GAS=lambda i:.8 if i<96 else 0.)),['lift'])
            self.assertEqual(self.causes('slide',r=rows(WHEEL=lambda i:0 if i<97 else 120)),['wheel']);self.assertEqual(self.causes('slide',worn=(.7,0,0,0)),['tired'])
        with mock.patch('driver.ARC',[0.]*6000):self.assertEqual(self.causes('off',r=rows(Y=lambda i:.03*i)),['still']);self.assertEqual(self.causes('off',r=rows(Y=lambda i:.03*i,WHEEL=lambda i:10*math.sin(i))),[])
        with mock.patch('driver.ARC',[1/200]*6000):                     # the road turns by 17 degrees in two seconds
            self.assertEqual(self.causes('off'),['straight']);self.assertEqual(self.causes('off',r=rows(SIDE=4.5)),[])
        with mock.patch('driver.ARC',[1/50]*6000):                      # 22.4 m/s is what 10 m/s2 hold on a radius of 50 m
            m=self.tell('slide')['moments'][0];c=m['causes'][0];self.assertEqual((c['id'],c['limit']),('fast',80.));self.assertAlmostEqual(c['over'],34,delta=2)
    def test_words_for_everything(self):
        w=learn.words('review');have=set(re.findall(r"dict\(id='(\w+)'",Path(learn.__file__).read_text(encoding='utf-8')));self.assertEqual(have-{*w['causes'],*w['habits'],*w['good']},set())
        with mock.patch('driver.ARC',[0.]*6000):s=self.tell('hit',r=rows(GAP=12.,WATER=.8,V=lambda i:30.),worn=(.6,)*4)
        r=learn.review(json.loads(json.dumps(s)));self.assertNotRegex(json.dumps(r['moments'][0]['causes']+r['habits']+r['good']),r'\{\w+\}');self.assertIn('close',[h['id'] for h in r['habits']])
    def test_no_pointing_finger(self):self.assertNotRegex(json.dumps(learn.words('review')).lower(),r'your fault|you should have|reckless driver|stupid|score')
    def test_distance_is_what_the_person_drove(self):
        whole=rows();v=sum(x[learn.V] for x in whole)/len(whole)
        gap=[x[:learn.ON]+(0,)+x[learn.ON+1:] if len(whole)//4<=i<len(whole)*3//4 else x for i,x in enumerate(map(tuple,whole))]    # the built-in driver has the car for the middle half
        a,b=(learn.story(r,[],Skill(),[0.]*4,r[0][learn.S]) for r in (whole,gap))
        self.assertAlmostEqual(b['km'],a['km']/2,delta=.11);self.assertLessEqual(b['km']*3600/b['totals']['seconds'],b['fastest']*1.02+.05*3600/b['totals']['seconds'])
    def test_short_drives_have_no_story(self):self.assertIsNone(learn.story(rows(15),[],Skill(),[0.]*4))
    def test_sight(self):
        see=learn.sight();self.assertEqual(len(see),len(learn.index.__globals__['bend']));self.assertGreater(see.max(),300);self.assertLess(see.min(),80);self.assertGreater(learn.stopping(Skill(),30.),30+30**2/20-1)
    def test_a_mistake_in_the_story_does_not_stop_a_race(self):
        r=object.__new__(learn.Recorder);r.start=0      # nothing was written down
        with mock.patch('traceback.print_exc'):self.assertIsNone(r.story(mock.Mock()))
    def test_recorded_examples(self):
        e=json.loads((learn.HERE/'examples.json').read_text(encoding='utf-8'));calm,hasty=learn.review(e['calm']),learn.review(e['hasty'])
        self.assertEqual(calm['moments'],[]);self.assertTrue(calm['good']);self.assertTrue(hasty['moments']);self.assertTrue(any(m['causes'][0]['id']!='unknown' for m in hasty['moments']))

class Drive(unittest.TestCase):
    def test_a_crash_before_the_line_is_explained(self):
        """A test drive begins before the start line. Full throttle and hands that do nothing end it in the rail, and the person can read why."""
        s=Seat();self.addCleanup(s.close);begin=s.a.s
        for _ in range(4000):
            s.tick(steer=0.,throttle=1.,brake=0.,do='take' if not s.a.pilot.on else None)
            if s.a.settled:break
        self.assertTrue(s.a.wrecked);r=s.a.report;self.assertIsNotNone(r);self.assertLess(s.a.s-begin,1300);self.assertTrue(r['story']['moments'])
        m=learn.review(json.loads(json.dumps(r['story'])))['moments'][0];self.assertEqual(len(m['causes']),1);self.assertIn(m['causes'][0]['id'],('still','straight'));self.assertNotIn('sight',[g['id'] for g in r['story']['good']])

class Again(unittest.TestCase):
    """A moment of a real drive in the engine, looked at again."""
    @staticmethod
    def straight_on(seed):
        """Full throttle and no hand on the wheel, until the car is a wreck. The seed gives the air of the day and where the driver misjudges."""
        random.seed(seed);s=Seat()
        for _ in range(4000):
            s.tick(steer=0.,throttle=1.,brake=0.,do='take' if not s.a.pilot.on else None)
            if s.a.settled:return s
    @classmethod
    def setUpClass(cls):
        cls.s=s=cls.straight_on(0)
        cls.story=json.loads(json.dumps(s.a.report['story']));cls.kept=s.a.pilot.log.notes.kept
    @classmethod
    def tearDownClass(cls):cls.s.close()
    def test_the_engine_repeats_the_drive_exactly(self):
        k=self.kept[0];self.assertTrue(k.whole);was=k.what_if('hands')[0];q=self.story['moments'][0]['look']
        for t,s,y,_ in was['rows']:
            i=min(range(len(q['t'])),key=lambda i:abs(q['t'][i]-t))
            if abs(q['t'][i]-t)<.004:self.assertAlmostEqual(q['s'][i],s,delta=.06);self.assertAlmostEqual(q['y'][i],y,delta=.02)
    def test_hands_that_steer_stay_on_the_road(self):
        was,hands,_=self.kept[0].what_if('slower');self.assertNotEqual(was['result'],'held');self.assertEqual(hands['result'],'held')
        # Neither what broke in the crash nor the care of a driver who has just crashed goes with them.
        self.assertGreater(min(r[3] for r in hands['rows']if r[0]>0),.95*hands['kmh']);self.assertEqual(self.kept[0].car.driver.hurt,0.)
        with self.assertRaises(ValueError):self.kept[0].what_if('magic')
    def test_the_crash_does_not_go_with_the_hands(self):
        """Lot 0: the floor touches the road where the blow of the crash was still remembered. Lot 8: the wing that the crash tore off was missing on the car that did not crash."""
        s=self.straight_on(8);self.addCleanup(s.close)
        for k in (self.kept[0],s.a.pilot.log.notes.kept[0]):
            first,again_=k.run('hands'),k.run('hands');self.assertEqual(first,again_);self.assertIsNone(first[1]);self.assertLess(max(r[5] for r in first[0]),5)
            self.assertEqual([k.what_if(c)[2]['result'] for c in ('slower','earlier')],['held','held'])
    def test_nothing_is_kept_for_ever(self):self.assertIsNone(again.again('nobody','x',0,'hands'))
    def test_the_moment(self):
        m=self.story['moments'][0];q=m['look'];n=len(q['t']);self.assertTrue(all(len(q[k])==n for k in ('s','y','v','limit','gas','brake','wheel','grip','slide','at','marks')))
        self.assertLessEqual(q['t'][0],-5);self.assertEqual({c['step'] for c in m['chain']},{'seen','did','could','then'});self.assertTrue(all(c['by'] in('recorded','worked') for c in m['chain']))
        for at,l in zip(q['at'],q['marks']):
            for x in l:self.assertTrue(x is None or 1<math.hypot(x[0]-at[0],x[1]-at[1])<2.5)
        self.assertNotRegex(json.dumps(learn.review(self.story)),r'\{\w+\}|NaN')
class Chain(unittest.TestCase):
    T=[i/10-2 for i in range(41)]
    def test_an_axle_lets_go_only_when_all_its_loaded_tyres_slide(self):
        t=np.array(self.T);g=np.full((41,2),60.);g[15,0]=101;self.assertIsNone(moment.began(t,g));g[18:24]=101;self.assertAlmostEqual(moment.began(t,g),-.2);g[18:24,1]=0;self.assertAlmostEqual(moment.began(t,g),-.2)
    def then(self,front,rear,slide):
        m=dict(t=self.T,v=[100.]*41,limit=[None]*41,gas=[0]*41,brake=[0]*41,wheel=[0]*41,slide=[slide]*41,grip=[[front if i>=18 else 50]*2+[rear if i>=18 else 50]*2 for i in range(41)])
        r=rows();return [c['id'] for c in moment.chain('slide',m,None,r,learn.sight(),10.,r[100][learn.S],lambda v,w:v,lambda s,w:95.) if c['step']=='then']
    def test_names_need_the_body_to_agree(self):
        self.assertEqual(self.then(101,60,2),['front','understeer','kept']);self.assertEqual(self.then(60,101,20),['rear','oversteer','kept']);self.assertEqual(self.then(101,101,30),['all','oversteer','kept'])
        self.assertEqual(self.then(101,60,9),['front','slid','kept']);self.assertEqual(self.then(60,60,1),['kept'])
    def test_words_for_every_link(self):
        w=learn.words('review');code=Path(moment.__file__).read_text(encoding='utf-8');have=re.findall(r"add\('(seen|did|could|then)','(\w+)'",code)
        self.assertGreater(len(have),14);self.assertEqual([x for x in have if x[1] not in w['chain'][x[0]]],[]);body=code[code.index('def parts('):code.index('def visible(')]
        self.assertEqual({x for x in re.findall(r"add\('(\w+)',",body)}-set(w['car']),set());self.assertEqual({x for x in re.findall(r"add\('(\w+)'",Path(compare.__file__).read_text(encoding='utf-8'))}-set(w['beside']),set())
class Drives(unittest.TestCase):
    def line(self,late=0,v=50.):
        r=rows(500,v=v,s=3000.,V=lambda i:v if i<200+late else max(20.,v-(i-200-late)),BRAKE=lambda i:.9 if 200+late<=i<230+late else 0.);L=learn;return compare.line(r,L.T,L.S,L.V,L.Y,L.BRAKE,L.GAS,L.FRONT,L.REAR,L.ON)
    def test_two_drives_at_one_place(self):
        a,b=self.line(8),self.line();spots=compare.spots(a,b);self.assertTrue(spots);q=compare.side(a,b,spots[0]['place']);self.assertIn('time',[f['id'] for f in q['facts']]);self.assertEqual(len(q['a']),len(q['b']));self.assertEqual(next(f['seconds'] for f in q['facts'] if f['id'].startswith('time')),abs(spots[0]['seconds']))
        self.assertNotIn('apart',[f['id'] for f in q['facts']]);c=compare.side(self.line(-60),b,spots[0]['place']) if len(spots) else None
        if c:self.assertNotEqual({'apart','brake'}&{f['id'] for f in c['facts']},{'apart','brake'})
    def test_only_when_both_agree(self):
        with mock.patch.dict(compare._races,clear=True):
            one,two=[dict(id=f'd{i}',when=i,km=5.,weather='Dry',line=self.line(i)) for i in (1,2)];compare.offer('race','a.json','Ann',one);compare.offer('race','b.json','Bob',two)
            o=compare.partners('a.json','d1');self.assertEqual([x['who'] for x in o['others']],['Bob']);k=o['others'][0]['k']
            for yes in (('a.json','d1',True),):
                compare.agree(*yes)
                with self.assertRaises(ValueError):compare.theirs('a.json','d1',k)
            compare.agree('b.json','d2',True);self.assertEqual(compare.theirs('a.json','d1',k)[0],'Bob');compare.agree('a.json','d1',False)
            with self.assertRaises(ValueError):compare.theirs('a.json','d1',k)
class Garage(Case):
    def learn(self,**d):return self.garage.learn(OWNER,dict(op='learn',**d))
    def test_ask(self):
        w=self.learn(what='words');self.assertEqual(w['written'],sum(len(v['kinds']) for v in learn.plan()['parts'].values()));self.assertEqual({t['id'] for t in w['trials']},set(learn.TRIALS))
        self.assertTrue(self.learn(what='part',id='rim.fl')['part']['written'])
        for bad in (dict(what='part',id='x'),dict(what='part',id=['rim.fl']),dict(what='part'),dict(what='?'),dict(what='try',trial='x'),dict(what='try',trial={})):
            with self.assertRaises(ValueError):self.learn(**bad)
    def test_the_car_is_not_changed(self):
        before=self.garage.car(OWNER).save();self.learn(what='part',id='rim.fl');self.learn(what='try',trial='speed',own=True);self.assertEqual(before,self.garage.car(OWNER).save())
    def test_in_pieces(self):
        car=self.garage.car(OWNER)
        for i in car.on:car.on[i]=False
        car.cache=None;f=self.learn(what='part',id='tyre.fl')['part'];self.assertTrue(f['written']);self.assertNotRegex(f['physics'],'nan|inf')
        with self.assertRaises(ValueError):self.learn(what='try',trial='speed',own=True)
    def test_the_mechanic_explains_from_facts(self):
        with mock.patch.object(self.agent,'call',lambda path,data=None,timeout=60:json.loads(json.dumps(self.garage.learn(data['owner'],data))) if data and data.get('op')=='learn' else self.wire(path,data,timeout)):
            t=self.do('explain',about='why are wheel nuts pulled in a star');self.assertIn('Rim and wheel nuts',t);self.assertIn('Friction between the two faces',t)
            self.assertNotIn('physics:',t);self.assertIn('physics:',self.do('explain',about='rim.fl',depth='physics'));self.assertIn('do not make up',self.do('explain',about='qwertz'))
            self.assertIn('speed:',self.do('explain',experiment='list'));self.assertIn('Measured just now',self.do('explain',experiment='speed',choice='30 and 60'))
    def test_the_mechanic_looks_back(self):
        e=json.loads((learn.HERE/'examples.json').read_text(encoding='utf-8'))['hasty'];e['id']='x'
        with self.garage.lock:self.garage.write(OWNER,'drive',dict(story=e,when=1,weather='Dry'))
        with mock.patch.object(self.agent,'call',lambda path,data=None,timeout=60:json.loads(json.dumps(self.garage.learn(data['owner'],data))) if data and data.get('op')=='learn' else self.wire(path,data,timeout)):
            l=json.loads(self.do('look_back'));self.assertEqual(len(l['moments']),len(e['moments']));m=json.loads(self.do('look_back',moment=2));self.assertEqual([c['step'] for c in m['chain']],list(learn.words('review')['steps'].values()))
            self.assertIn('stayed on the road',self.do('look_back',moment=1,what_if='hands'))
if __name__=='__main__':unittest.main()
