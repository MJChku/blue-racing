"""The mechanic's hands in the solver (engine/hands_work.cpp, physics/grasp.hpp): one general law for all screws and parts, in real time, and answers that say only what hands and eyes notice."""
import math,re,subprocess,sys,time,unittest
import numpy as np
from pathlib import Path
import bay,jobs,mechanic
from assembly import Assembly,PARTS,SCREWS,USERS
from mechanic import IDS,PART,SCREW,TOOL
from workshop import UNDO,WRENCH
HERE=Path(__file__).resolve().parent
def bits(f):return {'socket':'hex ','torx':'T','cross':'PH'}.get(f['head'],'')+format(f['size'],'g')
bay.TWO=False                             # the numbers here are those of one person of 1.75 m; test_pair.py has the two
class Case(unittest.TestCase):
    def setUp(self):self.car=Assembly();self.shop=bay.Bay(self.car).shop
    def do(self,*steps,ok=True):
        """The steps one after the other. Returns the last answer; all have to work, or with ok=False the last one has to fail."""
        for k,s in enumerate(steps):
            r=self.shop.perform(s,self.car);self.shop.write(self.car);self.assertEqual(r['ok'],ok or k<len(steps)-1,r)
        return r
    def at(self,kind,i):return next(r for r in self.shop.changed(0)[1] if r[0]==kind and r[1]==i)
class Screws(Case):
    NUT='rim.fl.s1'
    def test_the_thread_law_is_that_of_the_engine(self):
        """A wrench in the hands leaves a screw exactly as the law of the thread does when it is asked directly."""
        self.do(dict(do='take',what='breaker_12',size=21),dict(do='on',screw=self.NUT),dict(do='turn',turns=-.4),dict(do='off'),dict(do='put',what='breaker_12'),
            dict(do='take',what='torque_mid',size=21),dict(do='set',torque=120),dict(do='on',screw=self.NUT));self.assertIn('Click at 120',self.do(dict(do='turn',until='click'))['said'])
        same=Assembly();same.act(dict(op='turn',id=self.NUT,tool=WRENCH[self.NUT],turns=-.4));same.act(dict(op='torque',id=self.NUT,tool=WRENCH[self.NUT],target=120))
        for mine,law,near in zip(self.car.screws[self.NUT],same.screws[self.NUT],(.003,250,.6,0)):self.assertAlmostEqual(mine,law,delta=near+1e-12)
    def test_a_crossed_thread_is_felt(self):
        """A screw that went in askew turns hard long before its head is down. Turned back until it drops, it finds its way, and then goes in lightly."""
        s='seats.s1';self.car.on.update({p:False for p in ('mirror.r','window.r','door_beam.r','window_lift.r','speaker.r','door.r')})
        self.car.screws[s][:]=[.02,0.,0.,1.];self.car.marks[s]=(1.,1.,.12,1.,0.);self.shop.sync(self.car)
        crossed=self.do(dict(do='on',screw=s,fingers=True),dict(do='turn',turns=4),ok=False);self.assertNotIn('cross',crossed['said']);self.assertLess(self.car.screws[s][0],3)
        self.do(dict(do='turn',until='out'),dict(do='on',screw=s));r=self.do(dict(do='turn',turns=4));self.assertFalse(r.get('said'));self.assertAlmostEqual(self.car.screws[s][0],4.02,delta=.05)
        self.assertNotIn(s,[f for f,m in self.car.marks.items() if m[2]>0])
    def test_the_wrong_socket_does_not_go_on(self):
        self.do(dict(do='take',what='breaker_12',size=19),dict(do='on',screw=self.NUT),ok=False);self.assertAlmostEqual(self.car.screws[self.NUT][2],136,delta=1)
        for wrong in ('hex 21','T99','x'):
            with self.assertRaises(ValueError):self.shop.perform(dict(do='socket',size=wrong),self.car)
    def test_fingers_do_not_move_a_tight_nut(self):
        r=self.do(dict(do='on',screw=self.NUT,fingers=True),dict(do='turn',turns=-1),ok=False);self.assertIn('no further',r['said']);self.assertAlmostEqual(self.car.screws[self.NUT][2],136,delta=1)
    def test_a_person_turns_the_same_way_as_an_agent(self):
        """A drag clockwise closes, one the other way opens, also when the bar meets the wheel arch and has to be set on again."""
        self.do(dict(do='take',what='breaker_12',size=21),dict(do='on',screw=self.NUT));turns=self.car.screws[self.NUT][0];last=[]
        for way in (-1,1):
            for k in range(60):
                if not self.shop.busy:self.shop.lead(twist=.3*way,way=way)
                for _ in range(12):self.shop.step(1/60)
            for _ in range(240):self.shop.step(1/60)
            self.assertFalse(self.shop.busy);self.shop.write(self.car);last.append(self.car.screws[self.NUT][0])
        self.assertLess(last[0],turns-.5);self.assertGreater(last[1],last[0]+.3)
    def test_a_light_hand_stops_where_the_screw_sits(self):
        """Run down with a light hand no small screw breaks, whatever tool turns it; what it has then is far from its torque."""
        pin='pad_outer.fl.pin'
        for n,tool,size in ((pin,'hex_keys',4),(self.NUT,'ratchet_12',21)):
            if n==pin:[self.car.screws.__setitem__(f'rim.fl.s{k}',[0,0,0,1]) for k in range(1,6)];self.car.on['tyre.fl']=self.car.on['rim.fl']=False;self.shop=bay.Bay(self.car).shop
            else:self.setUp()
            self.do(dict(do='take',what=tool,size=size),dict(do='on',screw=n),dict(do='turn',turns=-1.5));r=self.do(dict(do='turn',until='snug'));s=self.car.screws[n]
            self.assertIn('no further',r['said']);self.assertEqual(s[3],1);self.assertGreater(s[0],0);self.assertGreater(s[2],0);self.assertLess(s[2],12);self.assertLess(s[2],1.4*SCREWS[n]['torque'])
    def test_the_pull_of_a_drag_grows_with_the_way(self):
        """Who draws gently feels the small screw sit and stops there; who draws far and fast breaks it. The same law for hand and tool."""
        pin='pad_outer.fl.pin'
        for step,broken in ((.01,False),(.6,True)):
            self.setUp()
            for k in range(1,6):self.car.screws[f'rim.fl.s{k}']=[0,0,0,1]
            self.car.on['tyre.fl']=self.car.on['rim.fl']=False;self.shop=bay.Bay(self.car).shop
            self.do(dict(do='take',what='hex_keys',size=4),dict(do='on',screw=pin),dict(do='turn',turns=-1.5));felt=0
            for _ in range(900):
                self.shop.lead(twist=step,way=1);self.shop.step(1/60);felt=max(felt,self.shop.frame()['job']['torque'])
                if not broken and felt>1.2:break
            self.shop.write(self.car);self.assertEqual(self.car.screws[pin][3]<.5,broken,(step,felt,self.car.screws[pin]))
    def test_down_in_the_knees(self):
        self.do(dict(do='go',to=[2.4,1.4],crouch=1));low=self.shop.frame()['body'];self.assertLess(low[3],.75);self.do(dict(do='go',crouch=0));up=self.shop.frame()['body']
        self.assertGreater(up[3],1.4);self.assertAlmostEqual(low[0],up[0],delta=.01);self.assertAlmostEqual(low[2],up[2],delta=.02)
    def test_an_arm_is_as_long_as_it_is(self):
        """In every picture of the work both wrists are within the reach of their shoulders, and the legs carry the back."""
        import math;far=[];low=[]
        def seen(f):
            x,z,yaw,high,lean=f['body'][:5];low.append(high)
            for h,side in zip(f['hands'],(.19,-.19)):
                a=h['at'];w,qx,qy,qz=a[3:];down=(2*(w*qz-qx*qy),-(1-2*(qx*qx+qz*qz)),-2*(qy*qz+w*qx));wrist=[a[i]+.058*down[i] for i in range(3)]
                far.append(math.dist(wrist,(x+math.sin(yaw)*lean-math.cos(yaw)*side,high,z+math.cos(yaw)*lean+math.sin(yaw)*side)))
        for s in (dict(do='take',what='breaker_12',size=21),dict(do='on',screw=self.NUT),dict(do='turn',turns=-.4),dict(do='off'),dict(do='put',what='breaker_12'),dict(do='take',what='control'),dict(do='lift',height=.6),dict(do='drop'),
            dict(do='on',screw=self.NUT,fingers=True),dict(do='turn',until='out')):r=self.shop.perform(s,self.car,seen);self.assertTrue(r['ok'],r)
        self.assertLess(max(far),.572);self.assertLessEqual(max(low),1.43)
    def test_turning_takes_time(self):
        """Many turns by hand take many seconds, and a second time exactly as many."""
        times=[]
        for _ in range(2):
            self.setUp();self.do(dict(do='take',what='breaker_12',size=21),dict(do='on',screw=self.NUT),dict(do='turn',turns=-.4),dict(do='off'),dict(do='put',what='breaker_12'),dict(do='on',screw=self.NUT,fingers=True))
            times.append((self.do(dict(do='turn',turns=-5))['seconds'],tuple(self.car.screws[self.NUT])))
        self.assertGreater(times[0][0],5);self.assertEqual(*times)
class Parts(Case):
    def off(self,i,ratchet,ext=None):
        """One way for every part: undo each screw, hold the part when the last one goes, draw it off. Nothing here knows the part."""
        for f in (SCREWS[f] for f in PARTS[i]['fasteners']):
            for e in (None,50,100,150):
                self.shop.perform(dict(do='take',what=ratchet,size=bits(f),**({'extension':e} if e else {})),self.car);r=self.shop.perform(dict(do='on',screw=f['id']),self.car)
                if r['ok']:break
            self.do(dict(do='turn',turns=-1.5),dict(do='off'),dict(do='put',what=ratchet))
        for n,f in enumerate(PARTS[i]['fasteners']):
            if n==len(PARTS[i]['fasteners'])-1:self.do(dict(do='take',what=i,hand='left'))
            self.do(dict(do='on',screw=f,fingers=True,hand='right'),dict(do='turn',until='out'),dict(do='put',what=f,where='bag'))
        self.do(dict(do='pull',part=i),dict(do='put',what=i,where='mat'));self.assertFalse(self.car.on[i]);self.assertEqual(self.at(PART,IDS.index(i))[2],1)
    def test_parts_that_nobody_prepared(self):
        for i in ('mirror.r','endplate.l'):
            with self.subTest(i):self.setUp();self.off(i,'ratchet_14')
    def test_a_screw_holds_the_part(self):
        r=self.do(dict(do='take',what='mirror.l'),dict(do='pull',part='mirror.l'),ok=False);self.assertIn('still in',r['said']);self.assertTrue(self.car.on['mirror.l'])
    def test_what_is_let_go_falls(self):
        self.do(dict(do='take',what='torque_mid'),dict(do='go',to=[3.2,1.2]),dict(do='drop'),ok=False);self.do(dict(do='wait',seconds=2));r=self.at(TOOL,next(k for k,t in enumerate(mechanic.TOOLS) if t['id']=='torque_mid'));self.assertLess(r[4],.12)
    def test_its_own_screws_come_along(self):
        """The bolts that hold a caliper together say nothing about whether it comes off the car, and they stay as tight as they were."""
        i='caliper.fl';own=[f for f in PARTS[i]['fasteners'] if SCREWS[f]['onto']==i];self.assertTrue(own);before={f:list(self.car.screws[f]) for f in own};car=self.car
        for n in ('tyre.fl','rim.fl','pad_outer.fl','pad_inner.fl','brake_hose.fl',i):
            for f in PARTS[n]['fasteners']:
                if f not in own:car.act(dict(op='turn',id=f,tool=UNDO[f],turns=-100))
            if car.on[n]:car.act(dict(op='remove',id=n))
        self.assertFalse(car.on[i]);car.act(dict(op='fit',id=i));self.assertEqual({f:list(car.screws[f]) for f in own},before)
class Work(Case):
    """A wheel comes off, lies on the mat and goes on again: in every moment of it the hands touch what they hold, and the eyes see what the hands do."""
    def test_the_arm_is_a_real_one(self):
        """Over a whole wheel, off and on again: the hands move and turn no faster than an arm does it, stay above the floor, and the wrists within their range nearly all the time."""
        import jobs;shop,car=self.shop,self.car;last={};fast=[];low=[];far=[]
        def look(f):
            t=f['time']
            for h in range(2):
                a=f['hands'][h]['at']
                if h in last and t>last[h][0]+1e-9:d=t-last[h][0];turn=2*math.acos(min(1.,abs(sum(p*q for p,q in zip(a[3:7],last[h][1][3:7])))));fast.append((math.dist(a[:3],last[h][1][:3])/d,turn/d,round(t,2)))
                last[h]=(t,list(a[:7]));low.append((a[1],round(t,2)));b=shop.bent(h);far.append(b[0]>math.radians(75) or b[1]>math.radians(35))
        def do(s):r=shop.perform(s,car,look);shop.write(car);return r
        self.assertTrue(jobs.Planner(shop,lambda:car,do,lambda s:None,jobs.experience()).change(['rim.fl'],False))
        quick=[x for x in fast if x[0]>2.7 or x[1]>math.radians(650)];self.assertLess(len(quick),.01*len(fast),quick[:9]);self.assertLess(max(x[0] for x in fast),4.);self.assertLess(max(x[1] for x in fast),math.radians(1000))
        self.assertGreater(min(low)[0],-.03,min(low));self.assertLess(sum(far),.10*len(far))
    def test_hands_and_eyes(self):
        shop,car=self.shop,self.car;NUTS=[f'rim.fl.s{k}' for k in (1,3,5,2,4)];holds=[];sight=[];near=[]
        for n in NUTS:car.screws[n][:]=[car.screws[n][0]*.4,0,0,1]
        self.shop=shop=bay.Bay(car).shop;step=shop.step;tick=[0]
        def look(dt):
            step(dt);tick[0]+=1
            if tick[0]%4:return
            f=shop.frame()
            for h in range(2):
                k=f['hands'][h]['kind'];o=shop.touches(h)
                if not k or o is None:continue
                palm,*pads,deep=o;on=[x<.004 for x in pads];holds.append((f['time'],k,deep<.006 and (on[0] and any(on[1:]) if k in (SCREW,4) else palm<.004 or sum(on)>1)))
            u=shop.unseen()
            if u>=0:sight.append(u)
            h=f['hands']
            if h[0]['kind']==h[1]['kind']==PART and h[0]['i']==h[1]['i']:r=self.at(PART,h[0]['i']);near.append((shop.line[6],[float(x) for x in r[3:10]],shop.line[77:80]))
        self.do(dict(do='take',what='control'),dict(do='lift',height=.6),dict(do='drop'));shop.step=look
        self.do(*(s for n in NUTS for s in (dict(do='on',screw=n,fingers=True),dict(do='turn',until='out'),dict(do='put',what=n,where='bag'))),
            dict(do='take',what='rim.fl'),dict(do='pull',part='rim.fl'),dict(do='put',what='rim.fl',where='mat'),dict(do='take',what='rim.fl'),dict(do='fit',part='rim.fl'),
            dict(do='drop'),dict(do='take',what=NUTS[0]),dict(do='on',screw=NUTS[0]),dict(do='turn',turns=3))
        bad=[h for h in holds if not h[2]];self.assertGreater(len(holds),250);self.assertLess(len(bad),.08*len(holds),bad[:20])
        # A hand opens, closes or is laid on anew now and then, but no longer than for half a second.
        run=[];
        for t,k,_ in bad:
            if run and run[-1][1]==k and t-run[-1][2]<.1:run[-1][2]=t
            else:run.append([t,k,t])
        self.assertLess(max((b-a for a,_,b in run),default=0),.7,run)
        self.assertLess(sum(u>.5 for u in sight),.25*len(sight))        # the studs disappear behind the wheel at the end
        # The wheel is carried upright and never comes into his face.
        self.assertGreater(len(near),60)
        for lift,at,eye in near[::4]:
            w,x,y,z=at[3:];d=[eye[k]-at[k] for k in range(3)];self.assertGreater(sum(v*v for v in d)**.5,.12)
    def test_he_kneels_in_front_of_what_he_looks_at(self):
        """At the nuts of a car on its wheels: he looks at them from in front, and goes down no faster than a leg can."""
        step=self.shop.step;high=[]
        def look(dt):step(dt);high.append((self.shop.frame()['time'],self.shop.line[3]))
        self.shop.step=look
        self.do(dict(do='take',what='breaker_12',size=21),dict(do='on',screw='rim.fl.s1'))
        for n in ('rim.fl.s1','rim.fl.s3'):
            self.do(dict(do='on',screw=n));e,g=self.shop.line[77:80],self.shop.line[80:83];d=[a-b for a,b in zip(e,g)];self.assertGreater(d[0]/sum(x*x for x in d)**.5,.5)
        between=sum(b-a for (a,x),(b,y) in zip(high,high[1:]) if .90<=y<=.95 and x!=y);self.assertLess(min(h for _,h in high),.9);self.assertGreater(between,.2)
    def test_a_slow_page_does_not_slow_the_work(self):
        import time;b=bay.Bay(self.car);b.shop.begin(dict(do='take',what='breaker_12',size=21),self.car);t=b.shop.frame()['time'];b.at=time.monotonic()-1.5;b.advance()
        self.assertAlmostEqual(b.shop.frame()['time']-t,1.5,delta=.1)
    def test_the_wrench_clicks_on_a_screw_that_is_too_tight(self):
        s=self.car.screws['rim.fl.s1'];s[0]+=.15;s[1]*=1.8;s[2]*=1.8;self.shop=bay.Bay(self.car).shop
        for n in (100,150):
            self.do(dict(do='take',what='torque_mid',size=21)) if n==100 else None
            self.assertIn(f'Click at {n}',self.do(dict(do='set',torque=n),dict(do='on',screw='rim.fl.s1'),dict(do='turn',until='click'))['said'])
        self.assertAlmostEqual(self.car.screws['rim.fl.s1'][0],s[0],3)
    def test_play_is_felt_where_it_is(self):
        """One loose end of a link: the wheel that hangs on it knocks, the link itself, and nothing at the other corners; the links beside it are firm."""
        self.assertEqual({self.shop.slack(i,self.car) for i in PARTS},{0.});s=self.car.screws['lower_rear.fr.outer'];s[0]-=.7;s[1]=s[2]=0.
        play=lambda i:round(self.shop.slack(i,self.car)*1000,2)
        self.assertGreater(play('rim.fr'),.3);self.assertEqual(play('rim.fr'),play('lower_rear.fr'));self.assertGreater(play('caliper.fr'),0);self.assertEqual([play(i) for i in ('rim.fl','rim.rr','upper_rear.fr','lower_front.fr','tie.fr','tub')],[0]*6)
class Answers(Case):
    def test_the_page_is_not_told_how_tight_a_screw_is(self):
        rows=[r for r in bay.shown(self.shop.changed(0)[1]) if r[0]==SCREW];self.assertEqual(len(rows),len(SCREWS));self.assertTrue(all(r[11]==0 for r in rows))
        self.assertNotIn(round(self.car.screws['rim.fl.s1'][1]),{round(x) for r in rows for x in r if isinstance(x,float)})
    def test_the_arm_feels_how_tight_a_screw_was(self):
        """In words, for an arm is no gauge; and only while the screw is turned."""
        said=[]
        for n,torque in (('rim.fl.s1',None),('rim.fl.s2',12)):
            if torque:self.car.act(dict(op='turn',id=n,tool=UNDO[n],turns=-1));self.car.act(dict(op='torque',id=n,tool=WRENCH[n],target=torque));self.shop.sync(self.car)
            self.do(dict(do='take',what='breaker_12',size=21)) if not said else None;said.append(self.do(dict(do='on',screw=n),dict(do='turn',turns=-.3))['said'])
        self.assertIn('very tight',said[0]);self.assertIn('some force',said[1]);self.assertFalse(re.search(r'\d',''.join(said)))
    def test_a_loose_nut_shows_only_when_it_is_touched(self):
        look=dict(do='look',at='rim.fl');fine=self.do(look).get('said')
        self.car.act(dict(op='turn',id='rim.fl.s2',tool=UNDO['rim.fl.s2'],turns=-.5));self.shop=bay.Bay(self.car).shop;self.assertEqual(self.do(look).get('said'),fine)
        r=self.do(dict(do='on',screw='rim.fl.s2',fingers=True),dict(do='turn',turns=.02));self.assertNotIn('136',r.get('said',''))
    def test_answers_in_plain_words(self):
        for s in (dict(do='take',what='nothing'),dict(do='repair'),dict(do='on'),dict(do='turn',until='never')):
            with self.assertRaises(ValueError):self.shop.perform(s,self.car)
class General(unittest.TestCase):
    def test_no_part_and_no_tool_has_a_name_in_the_solver(self):
        text=''.join((HERE/n).read_text() for n in ('engine/hands_work.cpp','physics/grasp.hpp'));code=re.sub(r'//.*','',text)
        for name in {i for i in [*PARTS,*(t['id'] for t in mechanic.TOOLS)] if '.' in i or '_' in i}:self.assertNotIn('"'+name,code)
        self.assertNotRegex(code,r'"(rim|tyre|pad|caliper|mirror|plug|door)')
    def test_the_page_plays_what_the_solver_says(self):
        """Names of the notes and the order of the numbers are the same on both sides."""
        js=(HERE/'race/mechanic.js').read_text();notes=re.search(r"NOTES='([^']+)'",js)[1].split();cpp=re.search(r'enum Note \{([^}]+)\}',(HERE/'engine/hands_work.cpp').read_text())[1].split(',');self.assertEqual([n.strip() for n in cpp],notes)
    def test_what_the_tools_need_is_in_the_data(self):
        for f in SCREWS.values():
            if f['head']!='pin':self.assertTrue([t for t in mechanic.TOOLS if any(f['head']==h and f['size']==s for h,s in t['fits'])],(f['id'],f['head'],f['size']))
class Trial(Case):
    """What the first agents who had never seen the job stumbled over."""
    NUT='rim.fl.s1'
    def off(self,*parts):
        for p in parts:
            for f in PARTS[p]['fasteners']:self.car.screws[f][:]=[0,0,0,1]
            self.car.on[p]=False
        self.shop.sync(self.car)
    def test_small_parts_go_over_to_the_new_one_on_the_bench(self):
        """A bent damper: spring and bump stop come off it, and go onto the new one before that goes into the car. The old one lies there, and nobody mixes them up."""
        i='damper.fl';self.car.harm[i]=dict(kind='bent',amount=.4);self.off('rim.fl','tyre.fl','perch.fl','spring.fl','bump_stop.fl',i,'front_clam',*USERS['front_clam']);self.shop.deliver(i,None,self.car);self.do(dict(do='wait',**{'for':'delivery'}))
        self.assertIn(i,self.car.harm);self.do(dict(do='take',what=i,new=True));self.assertNotIn(i,self.car.harm);self.assertEqual([(b['part'],b['new']) for b in self.shop.boxes.values()],[(i,False)])
        self.do(dict(do='put',what=i,where='bench'))
        for n in ('bump_stop.fl','spring.fl'):self.do(dict(do='take',what=n),dict(do='fit',part=n),dict(do='drop'));self.assertEqual(self.car.kit.get(n),i)
        self.assertFalse(self.car.on['spring.fl']);self.do(dict(do='take',what=i),dict(do='fit',part=i));self.assertTrue(self.car.on['spring.fl']);self.assertNotIn(i,self.car.harm)
    def test_a_hub_nut_needs_its_wheel_on_the_floor(self):
        """In the air the hub turns with the nut, also when the lift is down and the wheel is off. On its wheel the pin is drawn and the whole weight on the longest bar breaks it loose."""
        f='hub.fl.nut';on=[dict(do='take',what='torque_large',size=46),dict(do='on',screw=f)];self.off('damper.fl','perch.fl','spring.fl','bump_stop.fl','front_clam',*USERS['front_clam'])
        self.do(*on);r=self.do(dict(do='turn',turns=-1));self.assertIn('whole weight',r['said']);self.assertLess(self.car.screws[f][2],1)
    def test_without_a_wheel_the_hub_turns_with_the_nut(self):
        f='hub.fl.nut';self.off('rim.fl','tyre.fl','damper.fl','perch.fl','spring.fl','bump_stop.fl','front_clam',*USERS['front_clam'])
        r=self.do(dict(do='take',what='torque_large',size=46),dict(do='on',screw=f),dict(do='turn',turns=-1),ok=False);self.assertIn('turns with it',r['said'])
    def test_the_car_stands_on_its_wheels(self):
        """Nobody pulls a wheel off from under the car, and without the wheel the car does not go down to the floor."""
        for f in PARTS['rim.fl']['fasteners']:self.car.screws[f][:]=[0.,0.,0.,1.]
        self.shop.sync(self.car);to=lambda h:[dict(do='take',what='control'),dict(do='lift',height=h),dict(do='drop')]
        r=self.do(dict(do='take',what='rim.fl'),dict(do='pull',part='rim.fl'),ok=False);self.assertIn('raised',r['said']);self.do(dict(do='drop'))
        self.do(*to(.6),dict(do='take',what='rim.fl'),dict(do='pull',part='rim.fl'),dict(do='put',what='rim.fl',where='mat'),*to(0));self.assertGreater(self.shop.frame()['lift'],.1)
    def test_a_screw_in_the_hand_is_started_with_the_fingers(self):
        """With or without the word fingers, from either hand; a screw that is elsewhere is not."""
        self.do(dict(do='on',screw=self.NUT.replace('fl','fr'),fingers=True))
        self.car.screws[self.NUT][:]=[0,0,0,1];self.shop.sync(self.car)
        for hand in ('left','right'):
            for fingers in (True,False):
                with self.subTest(hand=hand,fingers=fingers):
                    self.do(dict(do='take',what=self.NUT,hand=hand),dict(do='on',screw=self.NUT,fingers=fingers),dict(do='turn',turns=2));self.assertAlmostEqual(self.car.screws[self.NUT][0],2,delta=.05)
                    self.do(dict(do='turn',until='out'),dict(do='put',what=self.NUT,where='tray'))
        self.assertIn('I do not have it in my hand',self.do(dict(do='on',screw=self.NUT,fingers=True),ok=False)['said'])
    def test_shaking_takes_hold_and_lets_go(self):
        self.assertIn('firm',self.do(dict(do='shake',part='mirror.l'))['said']);self.assertFalse(any(k for k,_ in self.shop.holding()))
        self.do(dict(do='take',what='mirror.l'),dict(do='shake',part='mirror.l'));self.assertIn((PART,IDS.index('mirror.l')),self.shop.holding())       # who has it keeps it
    def test_people_say_the_wheel_at_the_rear_left(self):
        self.car.act(dict(op='turn',id='upper_rear.rl.outer',tool=UNDO['upper_rear.rl.outer'],turns=-1));self.shop.sync(self.car)
        for w in ('rl','wheel.rl'):self.assertIn('moves',self.do(dict(do='shake',part=w))['said'])
        self.do(dict(do='go',to='rr'),dict(do='shake',part='RR'));self.assertIn('"drop" lets go',self.do(dict(do='take',what='mirror.l'),dict(do='put',what='mirror.l',where='mat'),ok=False)['said'])
    def test_what_lies_stays_where_it_lies(self):
        self.off('headlight.l');self.do(dict(do='shake',part='headlight.l'),dict(do='wait',seconds=1));before=self.at(PART,IDS.index('headlight.l'))[3:6].copy()
        self.do(dict(do='shake',part='headlight.l'),dict(do='wait',seconds=1));self.assertLess(abs(self.at(PART,IDS.index('headlight.l'))[3:6]-before).max(),.03)
        self.off('ecu');self.do(dict(do='take',what='ecu'),dict(do='drop'))         # just above the mat it is set down and does not fall
    def test_he_says_which_hand_keeps_him(self):
        self.assertRegex(self.do(dict(do='take',what='control'),dict(do='take',what='torque_mid',hand='left'),ok=False)['said'],'while my right hand holds the switch of the lift')
        self.assertIn('hangs',self.do(dict(do='put',what='control'))['said']);self.do(dict(do='take',what='torque_mid'))
    def test_a_wrench_is_set_only_on_its_scale(self):
        for t in mechanic.TOOLS:
            if t['reads']:self.assertGreater(t['least'],0);self.assertLess(t['least'],t['most'])
        self.assertIn('from 140 to 1000',self.do(dict(do='take',what='torque_large'),dict(do='set',torque=136),ok=False)['said']);self.do(dict(do='set',torque=200));self.do(dict(do='set',torque=1200),ok=False)
        for f,s in SCREWS.items():                 # a cross screw of less than 1 N m is turned by feel
            if s['head']!='cross':self.assertTrue([t for t in mechanic.TOOLS if t['reads'] and (s['head'],float(s['size'])) in t['fits'] and t['least']<=s['torque']<=t['most']],f)
    def test_setting_leaves_the_wrench_on_the_screw(self):
        self.do(dict(do='take',what='torque_mid',size=21),dict(do='on',screw=self.NUT),dict(do='set',torque=100));self.assertIn('Click at 100',self.do(dict(do='turn',until='click'))['said'])
    def test_the_arm_feels_how_far_it_went_before_the_click(self):
        """For two very different screws alike: at once, a little further, or far and light before it got tight."""
        self.off('rim.fr','tyre.fr')
        for f,tool in ((self.NUT,'torque_mid'),('lower_rear.fr.outer','torque_large')):
            s=SCREWS[f];self.do(dict(do='take',what=tool,size=bits(s)),dict(do='set',torque=s['torque']))
            for back,said in ((0,'at once'),(.12,'It moved'),(2.5,'turned lightly for .*then got tight')):
                with self.subTest(screw=f,back=back):
                    if back:self.car.act(dict(op='turn',id=f,tool=UNDO[f],turns=-back));self.shop.sync(self.car)
                    self.do(dict(do='on',screw=f));self.assertRegex(self.do(dict(do='turn',until='click'))['said'],said);self.assertIn('at once',self.do(dict(do='turn',until='click'))['said']);self.do(dict(do='off'))
            self.do(dict(do='put',what=tool))
    def test_a_person_feels_the_same_way_to_the_click(self):
        self.car.act(dict(op='turn',id=self.NUT,tool=UNDO[self.NUT],turns=-2.5));self.shop.sync(self.car);self.do(dict(do='take',what='torque_mid',size=21),dict(do='set',torque=100),dict(do='on',screw=self.NUT));heard=[]
        for rest in (0,60):
            for _ in range(rest):self.shop.step(1/60)
            for _ in range(200):                    # stroke after stroke of the ratchet
                for _ in range(300):
                    self.shop.lead(twist=.3,way=1);self.shop.step(1/60);f=self.shop.frame()
                    if f['note'] in ('clicks','ends'):break
                if f['note']=='clicks':break
                for _ in range(12):self.shop.lead(twist=-.3,way=1);self.shop.step(1/60)
            heard.append(mechanic.spoken(self.shop,f))
        self.assertRegex(heard[0],'Click at 100.*turned lightly for 2 turns');self.assertRegex(heard[1],'at once')
    def test_what_he_draws_to_himself_does_not_pass_through_him(self):
        for n in PARTS['rim.fl']['fasteners']:self.car.screws[n][:]=[self.car.screws[n][0]*.4,0,0,1]
        self.shop=bay.Bay(self.car).shop
        for n in range(1,6):self.do(dict(do='on',screw=f'rim.fl.s{n}',fingers=True),dict(do='turn',until='out'),dict(do='put',what=f'rim.fl.s{n}',where='tray'))
        self.do(dict(do='take',what='rim.fl'));shop=self.shop;start=shop.line[0];side=1 if start>0 else -1;i=IDS.index('rim.fl')
        for k in range(200):                                      # a hand on the mouse draws the wheel two metres and more towards him
            shop.lead((side*.012,0,0));shop.step(.04)
            if k%5:continue
            shop.frame();wheel,eye=self.at(PART,i)[3:6],shop.line[77:80];self.assertGreater(math.dist(eye,wheel),.3,k);self.assertGreater(side*(shop.line[0]-wheel[0]),.2,k)
        self.assertGreater(side*(shop.line[0]-start),1.5)
    def test_who_draws_a_ratchet_round_and_round_gets_to_the_click(self):
        """At the end of its room the hand takes the ratchet back by itself. Nobody has to know that a circle is not the way."""
        self.car.act(dict(op='turn',id=self.NUT,tool=UNDO[self.NUT],turns=-2.5));self.shop.sync(self.car)
        self.do(dict(do='take',what='torque_mid',size=21),dict(do='set',torque=100),dict(do='on',screw=self.NUT));said=set()
        for _ in range(60*90):
            self.shop.lead(twist=.3,way=1);self.shop.step(1/60);said.add(self.shop.frame()['note'])
            if 'clicks' in said:break
        self.assertIn('clicks',said);self.assertNotIn('ends',said)
    def test_a_bolt_that_presses_on_nothing_knocks(self):
        """However little it is out: without clamp the joint has the play of its hole."""
        f='upper_rear.rl.outer';s=SCREWS[f]
        for back in (.8,1.):
            self.setUp();self.car.act(dict(op='turn',id=f,tool=UNDO[f],turns=-back));self.shop.sync(self.car);self.assertLess(self.car.screws[f][1],.04*s['torque']/(s['nut']*s['diameter']*1e-3))
            with self.subTest(back=back):self.assertRegex(self.do(dict(do='shake',part='upper_rear.rl'))['said'],'moves .* and knocks')

class Store(unittest.TestCase):
    """What is ordered comes later, by the clock of the bay, and another car takes the old one away."""
    OWNER='a'*40
    def setUp(self):
        import tempfile
        from garage import Garage
        d=tempfile.TemporaryDirectory(dir=HERE);self.addCleanup(d.cleanup);self.garage=Garage(Path(d.name))
    def ask(self,op,**d):return self.garage.request(dict(d,owner=self.OWNER,op=op))
    def shop(self):return self.garage.bay(self.OWNER).shop
    def do(self,*steps):
        s=self.shop();car=self.garage.bay(self.OWNER).car
        for x in steps:r=s.perform(x,car);self.assertTrue(r['ok'],r)
        return r
    def test_a_part_comes_with_the_van(self):
        r=self.ask('order',id=['pad_outer.fl','upright.fl']);self.assertEqual(r['minutes'],45);seen=self.ask('hands',see=None,boxed=-1)['hands'];self.assertEqual((seen['boxes'],len(seen['van'])),([],2))
        self.assertFalse(self.shop().perform(dict(do='take',what='pad_outer.fl',new=True),self.garage.bay(self.OWNER).car)['ok'])
        self.assertIn('still to come',self.do(dict(do='wait',**{'for':'delivery'}))['said']);self.assertEqual([b['part'] for b in self.ask('around')['around']['boxes']],['pad_outer.fl']);self.assertAlmostEqual(self.shop().passed,600,delta=1)
        self.do(dict(do='wait',seconds=1),dict(do='take',what='pad_outer.fl',new=True),dict(do='put',what='pad_outer.fl',where='mat'))
        self.ask('leave');self.garage.bays.clear();self.assertEqual([b['part'] for b in self.ask('around')['around']['coming']],['upright.fl']);self.assertAlmostEqual(list(self.shop().van.values())[0],2100,delta=60)      # the garage was closed in between
        self.do(dict(do='wait',**{'for':'delivery'}));self.assertEqual(len(self.ask('around')['around']['boxes']),2)
        with self.assertRaises(ValueError):self.do(dict(do='wait',**{'for':'delivery'}))
    def test_another_car(self):
        """The tub cannot be changed. Another car can be ordered by the owner only, and until it is here the old one stays."""
        with self.assertRaisesRegex(ValueError,'another car'):self.ask('order',id='tub')
        with self.assertRaises(ValueError):self.garage.request(dict(owner=self.OWNER,op='order',id='car'),agent=True)
        with self.assertRaises(ValueError):self.ask('exchange')
        lost=lambda:self.ask('state')['state']['parts']['mirror.l']['on'];car=self.garage.car(self.OWNER);car.on['mirror.l']=False
        for f in PARTS['mirror.l']['fasteners']:car.screws[f][:]=[0.,0.,0.,1.]
        self.garage.save(self.OWNER,car);self.garage.bays.clear();self.ask('order',id='car');self.ask('order',id='headlight.l');self.assertFalse(lost())
        self.do(dict(do='wait',**{'for':'delivery'}),dict(do='wait',**{'for':'delivery'}));self.ask('hands',see=None,boxed=-1);self.assertTrue(lost());self.assertEqual([b['part'] for b in self.ask('around')['around']['boxes']],['headlight.l'])
    def test_after_a_crash_only_what_shows(self):
        """From beside the car one sees skin, glass and wheels, and no figures. A bent damper has to be found."""
        import sight
        car=Assembly();car.harm.update({'damper.fl':dict(kind='bent',amount=.4),'front_clam':dict(kind='cracked',amount=.07),'mirror.l':dict(kind='lost',amount=1.),'rim.fl':dict(kind='broken',amount=1.)})
        seen=sight.beside(car);self.assertEqual(sorted(x['part'] for x in seen),['front_clam','mirror.l','rim.fl']);self.assertNotRegex(' '.join(x['text'] for x in seen),r'\d|%')
class Reach(Case):
    def test_a_tool_starts_a_screw_where_fingers_have_no_room(self):
        f='wing.l2';take=dict(do='take',what='ratchet_14',size=13,hand='right')
        self.do(take,dict(do='on',screw=f),dict(do='turn',until='out'),dict(do='put',what=f,where='bag'),dict(do='take',what=f,hand='left'),dict(do='put',what=f,where='tool'));self.assertEqual(self.car.screws[f][0],0)
        self.do(dict(do='on',screw=f));self.assertGreater(self.car.screws[f][0],0)
    def test_the_other_hand_holds_a_wheel_against_the_wrench(self):
        """In the air a wheel turns with the wrench. A hand on the tyre holds as much as it can pull so far from the axle: enough for a screw of 40 N m, not for a wheel nut of 136."""
        f='rim.fl.s1';self.do(dict(do='take',what='control'),dict(do='lift',height=.8),dict(do='drop'))
        for held,torque,ok in ((False,40.,False),(True,40.,True),(True,136.,False)):
            self.car.act(dict(op='turn',id=f,tool=WRENCH[f],turns=-30));self.car.act(dict(op='torque',id=f,tool=WRENCH[f],target=torque));self.shop.sync(self.car)
            self.do(dict(do='take',what='ratchet_12',size=21,hand='right'),*([dict(do='take',what='tyre.fl',hand='left')] if held else []),dict(do='on',screw=f));r=self.shop.perform(dict(do='turn',turns=-.1),self.car);self.assertEqual(r['ok'],ok,(held,torque,r));self.do(dict(do='off'),*([dict(do='drop',hand='left')] if held else []),dict(do='put',what='ratchet_12'))
    def test_what_was_tightened_by_feel_is_said(self):
        """Nobody announces how tight it is. That there was no scale, the hand knows."""
        f='wing.l2';loose=dict(do='turn',turns=-.6)
        self.do(dict(do='take',what='ratchet_14',size=13),dict(do='on',screw=f),loose);r=self.do(*[dict(do='turn',turns=.08)]*7,dict(do='off'))['said'];self.assertIn('by feel',r);self.assertNotRegex(r,r'\d')
        self.shop.no_room.add(list(SCREWS).index(f));self.assertIn('No torque wrench',self.do(dict(do='on',screw=f),loose,*[dict(do='turn',turns=.08)]*7,dict(do='off'))['said'])
        self.assertNotIn('by feel',self.do(dict(do='on',screw=f),loose,dict(do='off')).get('said',''))
    def test_an_arm_says_how_hard_it_pulls(self):
        f='wing.l2';self.do(dict(do='take',what='ratchet_14',size=13),dict(do='on',screw=f),dict(do='turn',turns=-.6));self.assertRegex(self.do(*[dict(do='turn',turns=.08)]*6)['said'],'about (15|20) N·m')
class Body(Case):
    """A man is not a ghost: nothing of him goes through metal, and he goes where a man would go."""
    off=Trial.off
    def lift(self,h):
        mechanic._lib.work_lift(self.shop.w,h);self.shop.sync(self.car)
    def lies(self):return self.shop.line[91]
    def under(self):return next(i for i,s in SCREWS.items() if s['axis'][1]<-.9 and s['part']=='floor' and abs(s['pos'][2])<.6)
    def test_low_under_the_car_he_lies_on_the_board(self):
        s=self.under();size='T%g'%SCREWS[s]['size'];self.lift(.55)
        self.do(dict(do='take',what='torx_keys',size=size),dict(do='on',screw=s),dict(do='turn',turns=-1));l=self.shop.line
        self.assertEqual(l[91],1);self.assertLess(l[3],.3);self.assertLess(math.hypot(l[92]-l[0],l[93]-l[1]),.3)              # the board is under him
        here=l[92:94]
        self.do(dict(do='off'),dict(do='put',what='torx_keys'));self.assertEqual(self.lies(),0);self.assertGreater(self.shop.line[3],.9)
        self.assertLess(abs(here[0]-self.shop.line[92])+abs(here[1]-self.shop.line[93]),4)                                 # it stays where he got up, beside the car
        self.assertGreater(max(abs(self.shop.line[92])-1.0,abs(self.shop.line[93])-1.9),0)
    def test_high_under_the_car_he_stands(self):
        s=self.under();self.lift(1.6);self.do(dict(do='take',what='torx_keys',size='T%g'%SCREWS[s]['size']),dict(do='on',screw=s));self.assertEqual(self.lies(),0)
    def test_no_arm_goes_through_metal(self):
        """What is behind a shut door cannot be reached, and what is in the way is named: the door, its window, or the floor for who tries it from below. With the door off it can."""
        s='seats.s1';take=dict(do='take',what='ratchet_38',size=SCREWS[s]['size'])
        self.do(take);r=self.do(dict(do='on',screw=s),ok=False)['said'].lower();self.assertTrue(any(PARTS[p]['name'].lower() in r for p in ('door.r','window.r','floor')),r)
        self.off('mirror.r','window.r','door_beam.r','window_lift.r','speaker.r','door.r');self.do(dict(do='on',screw=s))
        for h in (0,1):self.assertGreater(min(d for d,_ in self.shop.sleeve(h)),-.01)      # an arm may touch the sill
    def test_what_lies_under_the_car_can_be_picked_up(self):
        """A part whose last screw is out falls, and a screw that is let go does too. A car on its wheels lets no hand get there, and the answer says what to do."""
        self.off('endplate.l','endplate.r','gurney','wing','wing_post.l','wing_post.r','rear_window')
        for n in PARTS['fin']['fasteners']:
            for e in (None,50,100,150):
                if self.shop.perform(dict(do='take',what='ratchet_14',size=bits(SCREWS[n]),**({'extension':e} if e else {})),self.car)['ok'] and self.shop.perform(dict(do='on',screw=n),self.car)['ok']:break
                self.do(dict(do='put',what='ratchet_14'))
            if n=='fin.s1':self.do(dict(do='turn',until='out'),dict(do='take',what=n,hand='left'));self.shop.perform(dict(do='drop',hand='left'),self.car);self.do(dict(do='put',what='ratchet_14'))
            else:self.do(dict(do='turn',until='out'),dict(do='put',what=n,where='bag'),dict(do='put',what='ratchet_14'))
        for k in range(200):self.shop.step(.02)
        self.assertLess(self.at(PART,IDS.index('fin'))[4],.3);low=[]
        for what in ('fin','fin.s1'):
            r=self.shop.perform(dict(do='take',what=what),self.car)
            if r['ok']:self.do(dict(do='put',what=what,where='floor' if what=='fin' else 'bag'))
            else:self.assertIn('raised',r['said'],what);low.append(what)
        self.assertIn('fin',low);self.do(dict(do='take',what='control'),dict(do='lift',height=1.6),dict(do='drop'))
        for what in low:self.do(dict(do='take',what=what),dict(do='put',what=what,where='floor' if what=='fin' else 'bag'))
    def test_eyes_see_what_nothing_hides(self):
        """The dent in the rim shows although the tyre sits on it. The bent link behind the wheel shows when the car is up, and the bearing in the hub does not show at all."""
        for i in ('rim.rl','tie.fl','bearing.fl'):self.car.harm[i]=dict(kind='bent',amount=.4)
        see=lambda i:self.do(dict(do='look',at=i))['said']
        self.assertIn('bent',see('rim.rl'));self.assertIn('hardly to be seen',see('tie.fl'));self.assertNotIn('bent',see('tie.fl'))
        self.do(dict(do='take',what='control'),dict(do='lift',height=1.2),dict(do='drop'));self.assertIn('bent',see('tie.fl'));self.assertNotIn('bent',see('bearing.fl'))
    def test_a_wide_part_is_taken_at_its_near_edge(self):
        self.off('endplate.l','endplate.r','gurney','wing','wing_post.l','wing_post.r')
        for f in PARTS['rear_window']['fasteners']:self.car.screws[f][:]=[0,0,0,1]
        self.shop.sync(self.car);self.do(dict(do='take',what='rear_window'),dict(do='pull',part='rear_window'))
        self.assertEqual([k for k,_ in self.shop.holding()],[PART,PART])
class Swift(unittest.TestCase):
    """The page waits while the engine thinks."""
    def test_the_way_out_of_a_big_panel_is_found_at_once(self):
        """With its screws out and nothing on it any more: no straight way is free, and the search goes round corners."""
        for i in PARTS:
            if PARTS[i]['group']!='body' or PARTS[i]['mass']<10 or not PARTS[i]['fasteners']:continue
            car=Assembly()
            for n in USERS.get(i,()):car.on[n]=False
            for f in PARTS[i]['fasteners']:car.screws[f][0]=0
            shop=bay.Bay(car).shop;o=np.zeros(6);t=time.process_time();mechanic._lib.work_way(shop.w,mechanic.AT[i],mechanic._p(o));t=time.process_time()-t;self.assertLess(t,1.,(i,'it took several seconds once'))
TWO="""
import threading,time,bay
from assembly import Assembly,PARTS
l=[];t=threading.Thread(target=lambda:l.append(bay.Bay(Assembly())));t.start();t.join()      # as the server does: made in a thread of its own, the garage lies elsewhere in the memory
b=l[0];car=b.car;s=b.shop;end=time.monotonic()+12;n=[0,0];wrong=[]
def page():
    while time.monotonic()<end:
        with b.lock:
            if not s.busy:s.begin([dict(do='take',what='control'),dict(do='lift',height=.8 if n[0]%2 else .1),dict(do='drop'),dict(do='look',at='rear_clam')][n[0]%4],car);n[0]+=1
            s.step(1/30);b.shoot();s.changed(0)
def plan():
    while time.monotonic()<end:
        for i in PARTS:s.effort(i);s.shows(i,car);s.rests(i);s.manages(i);n[1]+=1
        s.eyes_over(list(PARTS));s.frame();s.lying()
def safe(f):
    try:f()
    except Exception as e:wrong.append(repr(e))
l=[threading.Thread(target=safe,args=(f,)) for f in (page,plan)]
for t in l:t.start()
for t in l:t.join()
print('fine' if min(n)>3 and not wrong else (n,wrong))
"""
class Together(unittest.TestCase):
    """The page asks for pictures while the mechanic works and plans, each in its own thread."""
    def test_two_threads_in_one_garage(self):
        r=subprocess.run([sys.executable,'-c',TWO],cwd=HERE,capture_output=True,text=True,timeout=300);self.assertEqual((r.returncode,r.stdout.strip()),(0,'fine'),r.stderr[-800:])
    def test_the_engine_knows_the_types_of_every_question(self):
        """Without them the address of the garage is cut to 32 bits, and that shows only where it lies high in the memory."""
        l={n for p in HERE.glob('*.py') for n in re.findall(r'_lib\.(work_\w+)',p.read_text(encoding='utf-8'))};self.assertGreater(len(l),30);self.assertEqual([n for n in sorted(l) if getattr(mechanic._lib,n).argtypes is None],[])
    def test_nobody_asks_the_engine_without_the_lock(self):
        """Also the questions that somebody adds later: each call for a garage that is in use comes from whoever holds its lock."""
        car=Assembly();shop=bay.Bay(car).shop;real=mechanic._lib;bare=set();calls=[0]
        class Watch:
            def __getattr__(self,n):
                f=getattr(real,n)
                if not n.startswith('work_') or n=='work_free':return f
                def call(*a):
                    calls[0]+=1
                    if a and a[0] is shop.w and not shop.lock._is_owned():bare.add(n)
                    return f(*a)
                return call
        def do(s):
            if s['do']=='order':shop.deliver(s['id'],None,car);return dict(ok=True)
            r=shop.perform(s,car);shop.write(car);return r
        mechanic._lib=Watch()
        try:
            p=jobs.Planner(shop,lambda:car,do,lambda t:None,jobs.experience());p.look();p.change(['mirror.l'],False);w=('works','sync','lay','perform','begin','do','size_of','on')
            for n,f in vars(mechanic.Shop).items():      # and each question that needs nothing or only a part
                if n.startswith('_') or n in w or not callable(f):continue
                for a in ((),('mirror.l',),(0,),('mirror.l',car)):
                    try:getattr(shop,n)(*a);break
                    except Exception:pass
        finally:mechanic._lib=real
        self.assertGreater(calls[0],1000);self.assertEqual(bare,set())
if __name__=='__main__':unittest.main()
