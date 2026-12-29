"""Whole jobs of the mechanic (jobs.py): asked for in words, done by the same hands step by step, and honest when they do not work."""
import re,time,unittest,unittest.mock
from pathlib import Path
import jobs,mechanic
from assembly import Assembly,PARTS,SCREWS
from mechanic import BOOK,Shop
from test_garage_agent import Case,OWNER,OTHER

class Jobs(Case):
    def ask(self,**d):return self.garage.request(dict(owner=OWNER,op='job',**d))
    def heard(self):return [m['text'] for m in self.garage.request(dict(owner=OWNER,op='talk'))['messages']]
    def at_work(self):return bool(self.garage.bay(OWNER).work)
    def until(self,f,most=110):
        t=time.monotonic()
        while not f():self.assertLess(time.monotonic()-t,most,self.heard());time.sleep(.05)
    def test_new_pads_from_asking_to_the_last_click(self):
        self.garage.revoke(OWNER);job=next(j for j in jobs.experience()['jobs'] if len(j['parts'])==2 and all(PARTS[i]['group']=='brakes' for i in j['parts']));old=self.garage.car(OWNER);before=old.save()
        for i in job['parts']:old.worn[i]=.9
        self.ask(id=job['id']);self.assertEqual(self.garage.presence(OWNER),'doing')
        self.assertTrue(all(self.garage.car(OWNER).worn[i]==.9 for i in job['parts']))      # asking alone changes nothing
        self.until(lambda:not self.at_work());car=self.garage.car(OWNER)
        self.assertTrue(all(car.on[i] and car.worn[i]<.01 for i in job['parts']));self.assertTrue(all(car.on.values()));self.assertEqual(self.garage.presence(OWNER),'none')
        self.assertEqual([f for f in SCREWS if car.screws[f][2]<.9*SCREWS[f]['torque'] and before['screws'].get(f,[0,0,SCREWS[f]['torque']])[2]>=.9*SCREWS[f]['torque']],[])
        self.assertTrue(car.inspect()['ready']);l=self.heard();self.assertEqual(l[0],job['name']);self.assertTrue(l[-1].startswith('It is done'),l);self.assertGreater(len(l),6)
    def test_a_bent_corner_is_found_by_looking(self):
        """He says what he sees and orders that, also what is clearly cracked; a little crack holds. A corner without damage gets no parts."""
        said=[];car=Assembly();shop=Shop(car);n='upright.fl';c=n.split('.')[-1];hurt=[i for i in PARTS if i.endswith('.'+c) and BOOK.box.get(i) and i.startswith('rim')]
        def do(s):
            try:return shop.perform(s,car)
            except ValueError as e:return dict(ok=False,said=str(e),note='refused')
        p=jobs.Planner(shop,lambda:car,do,said.append);p.change=lambda parts,new,region,lost:said.append(('change',list(parts),list(lost)))
        self.assertTrue(p.mend(n));self.assertIn('nothing bent',said[-1]);car.harm[hurt[0]]=dict(kind='bent',amount=.4);car.harm['canard_lower.l']=dict(kind='cracked',amount=.4);car.harm['canard_upper.l']=dict(kind='cracked',amount=.1)
        p.mend(n);self.assertEqual((said[-1][0],set(said[-1][1]),said[-1][2]),('change',{*hurt,'canard_lower.l'},[]));self.assertIn('I see damage',said[-2])
    def test_nothing_stays_open_unsaid(self):
        """A brake disc with everything that hangs on it: at the end every screw is in again, also that of the hose that stayed on the car. One that is missing is named."""
        car=Assembly();shop=Shop(car);said=[]
        def do(s):
            try:r=shop.perform(s,car)
            except ValueError as e:return dict(ok=False,said=str(e),note='refused')
            shop.write(car);return r
        p=jobs.Planner(shop,lambda:car,do,said.append,jobs.experience());self.assertTrue(p.change(['disc.rr'],False),said[-3:]);self.assertEqual([f for f in SCREWS if car.screws[f][0]<=0 or car.screws[f][3]<=0],[]);self.assertTrue(car.inspect()['ready'])
        p.used={'brake_hose.rr.banjo'};car.screws['brake_hose.rr.banjo'][0]=0.;self.assertEqual(p.gaps(),['brake_hose.rr']);self.assertIn('not with all its screws',said[-1])
    def test_a_repair_takes_nothing_off_twice(self):
        """Wheel and tyre broken, liner and trim torn off: everything goes on in one order, the wheel once off, once on, the car once up and once down."""
        car=Assembly();off={'wheel_arch.lf','arch.fl'};said=[];n=dict(off={},on={},down=0);up=[0.]
        for i in off:
            car.on[i]=False;car.harm[i]=dict(kind='lost',amount=1.)
            for f in PARTS[i]['fasteners']:car.screws[f][:]=[0.,0.,0.,-1.]
        car.harm['rim.fl']=dict(kind='broken',amount=.8);car.harm['tyre.fl']=dict(kind='burst',amount=1.);shop=Shop(car)
        def do(s):
            if s['do']=='order':shop.deliver(s['id'],None,car);return dict(ok=True)
            try:r=shop.perform(s,car);shop.write(car)
            except ValueError as e:return dict(ok=False,said=str(e),note='refused')
            if r['ok'] and s['do'] in('pull','fit'):k=n['off' if s['do']=='pull' else 'on'];k[s['part']]=k.get(s['part'],0)+1
            if r['ok'] and s['do']=='lift':n['down']+=s['height']<.05<up[0];up[0]=s['height']
            return r
        self.assertTrue(jobs.Planner(shop,lambda:car,do,said.append,jobs.experience()).repair(),said);self.assertTrue(all(car.on.values()));self.assertFalse(car.harm);self.assertTrue(car.inspect()['ready'])
        self.assertEqual(({i:k for i,k in n['off'].items() if k>1},{i:k for i,k in n['on'].items() if k>1},n['down']),({},{},1),said);self.assertIn('All that I saw broken is new',said[-1])
    def whole(self,car,run,shut=lambda s:False,**k):
        """A job by the planner that ships with the game, with a van that is always there. Returns whether it went well and what he said."""
        shop=Shop(car);said=[]
        def do(s):
            if s['do']=='order':shop.deliver(s['id'],None,car);return dict(ok=True)
            if shut(s):self.shut+=1;return dict(ok=False,said='There is no room for it',note='blocked',who=(0,''))
            try:r=shop.perform(s,car);shop.write(car)
            except ValueError as e:return dict(ok=False,said=str(e),note='refused')
            if shop.fell is not None:self.fell.append((shop.part_of(shop.fell),s));shop.fell=None
            return r
        self.fell=[];self.shut=0;return run(jobs.Planner(shop,lambda:car,do,said.append,jobs.experience())),said
    def test_a_repair_renews_what_is_cracked(self):
        """A whole repair leaves no crack in a part that he is known to renew; what is too heavy for one person stays, and he names it."""
        car=Assembly();easy=('canard_upper.l','mirror.l')
        for i in easy:car.harm[i]=dict(kind='cracked',amount=.05)
        car.harm['door.r']=dict(kind='cracked',amount=.05);ok,said=self.whole(car,lambda p:p.repair());self.assertTrue(ok,said)
        self.assertEqual(list(car.harm),['door.r'],said);self.assertTrue(any('I left it' in t and 'door, right' in t for t in said),said);self.assertTrue(car.inspect()['ready']);self.assertTrue(set(easy)<=set(jobs.experience()['renews'])<=set(PARTS))
    def test_nothing_falls_and_no_screw_is_forced(self):
        """A big curved panel is let down until it lies, not dropped; and no screw gets more than its torque, a thin one or one that no torque wrench reaches."""
        big=max((i for i in PARTS if PARTS[i]['group']=='body' and PARTS[i]['fasteners'] and i in jobs.experience()['renews']),key=lambda i:PARTS[i]['mass']);thin=min((f for f in SCREWS if PARTS[SCREWS[f]['part']]['group'] in('body','aero')),key=lambda f:SCREWS[f]['torque'])
        car=Assembly();ok,said=self.whole(car,lambda p:p.change([big,SCREWS[thin]['part']],False));self.assertTrue(ok,said);self.assertEqual(self.fell,[],said)
        self.assertEqual([p['text'] for p in car.inspect()['problems'] if 'torque' in p['text']],[],said)
    def test_a_part_without_room_for_both_hands_comes_off_with_what_carries_it(self):
        """Somebody orders only the smallest screwed part of the body: while one hand holds it, what it sits on leaves no room for the other one."""
        i=min((i for i in PARTS if PARTS[i]['group'] in('body','aero') and PARTS[i]['fasteners']),key=lambda i:PARTS[i]['mass']);car=Assembly();ok,said=self.whole(car,lambda p:p.change([i],False))
        self.assertTrue(ok,said);self.assertEqual(self.fell,[],said);self.assertTrue(all(car.on.values()));self.assertEqual(car.inspect()['problems'],[],said)
    def test_the_way_of_that_part_is_found_without_experience(self):
        """The same job when nobody has told him the order: he finds it himself, and lets nothing fall."""
        i=min((i for i in PARTS if PARTS[i]['group'] in('body','aero') and PARTS[i]['fasteners']),key=lambda i:PARTS[i]['mass']);car=Assembly()
        def run(p):p.first.pop(i);return p.change([i],False)
        ok,said=self.whole(car,run);self.assertTrue(ok,said);self.assertEqual(self.fell,[],said);self.assertTrue(all(car.on.values()));self.assertEqual(car.inspect()['problems'],[],said)
    def test_a_job_that_cannot_be_done_ends_with_everything_on(self):
        """A place is shut on purpose. A part that does not come out is screwed tight again; one that does not go in again is the only one that is off; both times he says which part and why."""
        i='canard_lower.l'
        for act in ('pull','fit'):
            car=Assembly();ok,said=self.whole(car,lambda p:p.change([i],False),lambda s:s['do']==act and s['part']==i);self.assertFalse(ok,said);self.assertTrue(0<self.shut<20,self.shut);self.assertEqual(self.fell,[],said)
            self.assertEqual([n for n in PARTS if not car.on[n]],[i] if act=='fit' else [],said);self.assertTrue(any(PARTS[i]['name'].lower() in t.lower() and 'no room' in t for t in said),said)
            self.assertEqual([p for p in car.inspect()['problems'] if p.get('part')!=i or act=='pull'],[],said)
    def test_what_he_cannot_hold_alone_stays_on_the_car(self):
        """Neither for itself nor to make room for something else does he take off what he could not get on again: no screw of it is loosened, and he names it."""
        car=Assembly();shop=Shop(car);l=[i for i in PARTS if PARTS[i]['group']=='body' and PARTS[i]['fasteners'] and not shop.manages(i)[0]];self.assertTrue(l);i=l[0];was={f:list(car.screws[f]) for f in PARTS[i]['fasteners']}
        ok,said=self.whole(car,lambda p:p.change([i],False));self.assertFalse(ok);self.assertTrue(any(PARTS[i]['name'].lower() in t and 'Too heavy' in t for t in (x.lower().replace('too heavy','Too heavy') for x in said)),said)
        self.assertTrue(all(car.on.values()));self.assertEqual({f:list(car.screws[f]) for f in was},was)
        car=Assembly();n='rear_window'
        def run(p):p.first[n]=[i,*p.first.get(n,())];return p.change([n],False)       # a bad habit: he once took it off for this
        ok,said=self.whole(car,run);self.assertTrue(ok,said);self.assertTrue(all(car.on.values()),said);self.assertEqual({f:list(car.screws[f]) for f in was},was);self.assertEqual(self.fell,[],said);self.assertEqual(car.inspect()['problems'],[],said)
    def test_a_crack_under_the_car_is_found(self):
        """Nothing shows from outside, so a repair has to look under the car, too, before it says that all is new."""
        i=min((i for i in jobs.experience()['renews'] if PARTS[i]['group']=='aero' and PARTS[i]['fasteners']),key=lambda i:jobs.BOOK.box[i][1][1]);car=Assembly();car.harm[i]=dict(kind='cracked',amount=.04);ok,said=self.whole(car,lambda p:p.repair())
        self.assertTrue(ok,said);self.assertEqual(car.inspect()['problems'],[],said)
    def test_what_was_broken_loose_is_tight_again(self):
        """The wheel nuts are broken loose before the car goes up. Also when the wheel then stays on, they get their torque at the end."""
        car=Assembly();ok,said=self.whole(car,lambda p:p.change(['canard_lower.l'],False));self.assertTrue(ok,said)
        self.assertEqual([f for f in SCREWS if car.screws[f][0]<=0 or car.screws[f][3]<=0],[]);self.assertEqual([p for p in car.inspect()['problems'] if 'below' in str(p)],[],said)
    def test_a_full_workshop_does_not_hold_him_for_ever(self):
        """Where no place is left for a part he asks each place once, puts it down where he stands, and goes on with his hands free."""
        l=[];car=Assembly();shop=Shop(car);i=next(i for i in PARTS if PARTS[i]['group']=='body' and len(PARTS[i]['fasteners'])==3 and not any(i in p['needs'] for p in PARTS.values()))
        def do(s):
            try:r=shop.perform(s,car)
            except ValueError as e:r=dict(ok=False,said=str(e),note='refused')
            shop.write(car);l.append((s['do'],s.get('what'),s.get('where'),r['ok'],shop.frame()['note']));return r
        small={n:(p[0],p[1],p[0]+.01,p[1]+.01,p[4]) for n,p in mechanic.PLACES.items() if n not in ('room','cart')}
        with unittest.mock.patch.dict(mechanic.PLACES,small):
            p=jobs.Planner(shop,lambda:car,do,lambda t:None,jobs.experience());p.change([i],False);p.free()
        asked=[x[2] for x in l if x[0]=='put' and x[1]==i];self.assertGreater(len(asked),4);self.assertLess(len(asked),40)
        self.assertEqual([h['kind'] for h in shop.frame()['hands']],[0,0]);self.assertLess(len(l),400)
    def test_what_somebody_else_left_open_is_closed(self):
        """Screws left over in the bag belong to a job that nobody finished: a repair puts them back, with the torque they need."""
        said=[];car=Assembly();i=next(i for i in PARTS if PARTS[i]['group']=='body' and len(PARTS[i]['fasteners'])==3 and not any(i in p['needs'] for p in PARTS.values()));f=PARTS[i]['fasteners'][0];car.screws[f][:]=[0,0,0,1];shop=Shop(car)
        def do(s):
            try:r=shop.perform(s,car)
            except ValueError as e:r=dict(ok=False,said=str(e),note='refused')
            shop.write(car);return r
        self.assertTrue(jobs.Planner(shop,lambda:car,do,said.append,jobs.experience()).finish(),said)
        self.assertGreater(car.screws[f][2],.9*SCREWS[f]['torque']);self.assertTrue(any('left over' in t for t in said),said)
    def test_every_place_is_free_floor(self):
        """The places for parts keep clear of each other and of what stands in the workshop, and the corner for old parts takes the biggest panels."""
        names=('mat','mat2','floor','back','scrap');P=mechanic.PLACES
        for k,a in enumerate(names):
            for b in [P[n] for n in names[k+1:]]+[(r[0],r[2],r[3],r[5]) for r in P['room'] if r[1]<.3]:
                a_=P[a];self.assertFalse(min(a_[2],b[2])-max(a_[0],b[0])>.16 and min(a_[3],b[3])-max(a_[1],b[1])>.16,(a,b))
        s=P['scrap'];big=sorted((BOOK.box[i][0] for i in PARTS if max(BOOK.box[i][0])>1.9 and min(BOOK.box[i][0])>.4),key=max);self.assertTrue(big)
        self.assertGreater(s[2]-s[0],max(b[0] for b in big));self.assertGreater(s[3]-s[1],1.5*sum(b[2] for b in big))
    def test_stop_leaves_the_car_as_it_is_and_says_so(self):
        self.ask(id=next(j['id'] for j in jobs.experience()['jobs'] if any('tyre' in i for i in j['parts'])));self.until(lambda:not all(self.garage.car(OWNER).on.values()))
        self.garage.request(dict(owner=OWNER,op='hands',stop=True));self.until(lambda:not self.at_work(),20);self.assertIn('Off the car',self.heard()[-1]);self.assertFalse(all(self.garage.car(OWNER).on.values()))
    def test_only_what_was_seen_to_work_is_offered(self):
        for d in (dict(id='engine'),dict(parts=['block']),dict(do='paint'),dict(parts='no list')):
            with self.assertRaises(ValueError):self.ask(**d)
        self.assertTrue(all(j['minutes']>0 and all(i in PARTS for i in j['parts']) for j in jobs.experience()['jobs']))
    def test_repair_on_a_sound_car_finds_nothing(self):
        """One press, no AI: he looks, finds nothing broken, and leaves the car as it is."""
        self.ask(do='repair');self.until(lambda:not self.at_work());said=' '.join(self.heard());self.assertIn('Repair the damage',said);self.assertIn('Nothing is off the car',said)
        car=self.garage.car(OWNER);self.assertTrue(all(car.on.values()));self.assertTrue(car.inspect()['ready'])
    def test_one_job_at_a_time(self):
        self.ask(do='look')
        with self.assertRaisesRegex(ValueError,'still busy'):self.ask(do='look')
        self.until(lambda:not self.at_work());self.assertIn('outside',' '.join(self.heard()[-2:]))
    def test_an_agent_has_them_too(self):
        self.assertIn('look (walk',self.do('job',True,what='nothing like this'));self.do('job',what='look');self.until(lambda:not self.at_work())
        with self.assertRaises(ValueError):self.garage.request(dict(owner=OTHER,op='job',id='none'))
    def test_no_part_is_named_in_the_planner(self):
        code=Path(jobs.__file__).read_text(encoding='utf-8');kinds={i.split('.')[0] for i in PARTS}|set(PARTS)
        self.assertEqual({w for w in re.findall(r"'([a-z_.0-9]+)'",code) if w in kinds},{'head','floor'})      # a field of a screw and a place to put things
if __name__=='__main__':unittest.main()
