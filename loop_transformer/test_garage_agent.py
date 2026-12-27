"""An agent's way into the garage: its key, its tools, the protocol, and the news for the page that watches."""
import io,json,tempfile,threading,unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock
import garage as shop
import garage_agent
from garage import Garage,PARTS,SCREWS
from workshop import UNDO,WRENCH
OWNER,OTHER='a'*40,'b'*40

class Case(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.garage=Garage(Path(self.tmp.name)/'garage');self.key=self.garage.grant(OWNER)['key']
        self.agent=garage_agent.Garage(self.key);self.agent.call=self.wire
    def wire(self,path,data=None,timeout=60):
        """The same answers as over HTTP, through JSON."""
        if path=='/parts':return json.loads(self.garage.parts)
        d=json.loads(json.dumps(data));return json.loads(json.dumps(getattr(self.garage,d['op'])(d['owner'],d) if d.get('op') in ('drive','tunnel') else self.garage.request(d)))
    def do(self,name,bad=False,**args):
        text,failed=garage_agent.use(self.agent,name,args);self.assertEqual(failed,bad,text);return text

class Keys(Case):
    def test_opens_one_car_only(self):
        self.do('adjust',id='wing_angle',value=12)
        self.assertEqual(self.garage.car(OWNER).set['wing_angle'],12);self.assertEqual(self.garage.car(OTHER).set['wing_angle'],8)
    def test_only_a_hash_is_kept(self):
        stored=''.join(f.read_text() for f in self.garage.home.iterdir());self.assertNotIn(self.key,stored);self.assertNotIn(OWNER,stored)
    def test_survives_a_restart_and_ends_with_revoke(self):
        again=Garage(self.garage.home);self.assertIs(again.car(self.key),again.car(OWNER))
        self.assertEqual(again.revoke(OWNER)['gone'],1)
        with self.assertRaisesRegex(ValueError,'not valid any more'):again.car(self.key)
    def test_an_agent_cannot_let_others_in(self):
        for f in (self.garage.grant,self.garage.revoke):
            with self.assertRaisesRegex(ValueError,'Only the owner'):f(self.key)
        with self.assertRaises(ValueError):self.garage.request(dict(owner=self.key,op='grant'))
    def test_revoke_leaves_other_owners_alone(self):
        other=self.garage.grant(OTHER)['key'];self.garage.revoke(OWNER);self.garage.car(other)
    def test_the_oldest_key_goes_first(self):
        more=[self.garage.grant(OWNER)['key'] for _ in range(shop.MOST_KEYS)]
        with self.assertRaises(ValueError):self.garage.car(self.key)
        for k in more:self.garage.car(k)

class Count(Case):
    """The numbers under "Work on this build" are what was done, by whom, and only that."""
    def ask(self,*ops,who=OWNER):return self.garage.request(dict(owner=who,ops=list(ops)))
    def test_what_is_counted(self):
        out=self.ask(dict(op='turn',id='rim.fl.s1',tool=UNDO['rim.fl.s1'],turns=-2));self.assertEqual(out['steps']['you'],dict(fitted=0,removed=0,tightened=0,turns=2,adjusted=0,measured=0))
        out=self.ask(dict(op='torque',id='rim.fl.s1',tool=WRENCH['rim.fl.s1']));you=out['steps']['you'];self.assertEqual(you['tightened'],1);self.assertAlmostEqual(you['turns'],4,places=2)
        # The same click once more tightens nothing.
        self.assertEqual(self.ask(dict(op='torque',id='rim.fl.s1',tool=WRENCH['rim.fl.s1']))['steps']['you'],you)
    def test_many_small_pulls_are_one_tightened_screw(self):
        f='rim.fl.s1';self.ask(dict(op='turn',id=f,tool=UNDO[f],turns=-3))
        for _ in range(60):
            if self.garage.car(OWNER).screws[f][2]>=.9*SCREWS[f]['torque']:break
            out=self.ask(dict(op='turn',id=f,tool=UNDO[f],turns=.06))
        self.assertEqual(out['steps']['you']['tightened'],1)
    def test_a_refused_step_does_not_count(self):
        out=self.ask(dict(op='adjust',id='pressure.fl',value=1.5),dict(op='remove',id='hub.fl'));self.assertIn('error',out);self.assertEqual((out['steps']['you']['adjusted'],out['steps']['you']['removed']),(1,0))
        with self.assertRaises(ValueError):self.garage.request(dict(owner=OWNER,op='remove',id='hub.fl'))
        self.assertEqual(self.garage.steps(OWNER)['you']['removed'],0)
    def test_who_did_it(self):
        self.ask(dict(op='adjust',id='pressure.fl',value=1.5));self.ask(dict(op='adjust',id='pressure.fl',value=1.6),who=self.key)
        out=self.ask(dict(op='build',id=next(b['id'] for b in shop.catalogue()['builds'] if b['id']!='standard')))
        self.assertNotIn('error',out);s=out['steps'];self.assertEqual((s['you']['adjusted'],s['agent']['adjusted']),(1,1));self.assertGreater(s['crew']['fitted'],0);self.assertGreater(s['crew']['tightened'],0)
    def test_a_new_build_starts_at_zero(self):
        for op in ('strip','reset'):
            self.ask(dict(op='adjust',id='pressure.fl',value=1.5) if op=='strip' else dict(op='fit',id='tub'));self.assertTrue(self.garage.steps(OWNER));self.assertEqual(self.ask(dict(op=op))['steps'],{})
    def test_kept_with_the_car_but_no_part_of_it(self):
        self.ask(dict(op='adjust',id='pressure.fl',value=1.5));steps=self.garage.steps(OWNER);self.assertNotIn('steps',self.garage.car(OWNER).save())
        again=Garage(self.garage.home);self.assertEqual(again.request(dict(owner=OWNER,op='state'))['steps'],steps)
        again.save(OWNER,shop.Assembly(again.car(OWNER).save()));self.assertEqual(Garage(self.garage.home).request(dict(owner=OWNER,op='state'))['steps'],steps)     # as a race does when it gives the car back
    def test_measuring_changes_nothing(self):
        g=next(g for g in shop.catalogue()['gauges'] if g['id'].startswith('spring_load.'));self.garage.car(OWNER)
        with self.assertRaisesRegex(ValueError,'first'):self.garage.request(dict(owner=OWNER,op='measure',id=g['id']))
        bare=shop.Assembly();bare.act(dict(op='strip'));self.garage.save(OWNER,shop.Assembly(bare.save()));mark=self.garage.request(dict(owner=OWNER,op='since'))['mark'];before=self.garage.car(OWNER).save()
        out=self.ask(*[dict(op='measure',id=g['id'])]*2,who=self.key);self.assertEqual(len(out['measured']),2);self.assertEqual(out['steps']['agent']['measured'],2);self.assertEqual(self.garage.car(OWNER).save(),before)
        self.assertEqual(self.garage.request(dict(owner=OWNER,op='since',mark=mark))['news'][-1]['measured'],out['measured'])       # the page that watches sees it too
    def test_a_change_too_big_for_the_log_sends_the_whole_car(self):
        mark=self.garage.request(dict(owner=OWNER,op='since'))['mark'];self.garage.tell(self.key);self.assertIn('state',self.garage.request(dict(owner=OWNER,op='since',mark=mark)))
    def test_every_stage_can_be_built_in_the_order_of_the_catalogue(self):
        seen=set()
        for p in shop.catalogue()['parts']:self.assertLessEqual(set(p['needs']),seen,p['id']);seen.add(p['id'])

class Work(Case):
    def test_from_loose_parts_to_a_ready_car(self):
        self.assertIn('0 of',self.do('strip'));car=self.garage.car(OWNER);self.assertFalse(any(car.on.values()));calls=0
        self.assertIn('Nothing fitted. rim.fl needs',self.do('fit',bad=True,id='rim.*'))
        while not all(self.garage.car(OWNER).on.values()):
            calls+=1;self.assertLess(calls,1.3*len(PARTS)/25);self.do('fit',id='*',tighten=True)
        self.assertGreaterEqual(calls,14)                         # no single call builds the car
        text=self.do('look');self.assertIn('ready to drive',text);self.assertIn('No problem found',text)
        new=shop.Assembly();car=self.garage.car(OWNER)
        self.assertEqual(car.inspect()['sheet'],new.inspect()['sheet'])
    def test_groups_leave_out_what_cannot_go_on(self):
        self.do('strip');self.do('fit',id='chassis',tighten=True);self.do('fit',id='front');text=self.do('fit',id='front')
        self.assertIn('Cannot go on yet: pickup_tie.fl needs rack',text)
    def test_a_loose_screw_is_seen_and_tightened(self):
        self.do('loosen',id='rim.fl',turns=1);self.assertIn('rim.fl (5, loose',self.do('look'))
        self.do('tighten',id='rim.fl');self.assertIn('No problem found',self.do('look'))
    def test_head_bolts_go_down_in_rounds(self):
        self.do('loosen',id='head_bolts.l',turns=2);self.do('tighten',id='head_bolts.l');car=self.garage.car(OWNER)
        for f in PARTS['head_bolts.l']['fasteners']:self.assertAlmostEqual(car.screws[f][2],112,delta=.1)
    def test_a_torque_below_the_present_one(self):
        self.do('tighten',id='rim.fl.s1',torque=60);self.assertAlmostEqual(self.garage.car(OWNER).screws['rim.fl.s1'][2],60,delta=.5)
        self.do('tighten',id='rim.fl',percent=10);self.assertAlmostEqual(self.garage.car(OWNER).screws['rim.fl.s2'][2],13.6,delta=.2)
    def test_too_much_torque_breaks_it_and_tighten_puts_a_new_one_in(self):
        self.assertIn('broke',self.do('tighten',id='subframe_front.s1',torque=400));self.assertIn('broken',self.do('look'))
        self.do('tighten',id='subframe_front.s1');self.assertIn('No problem found',self.do('look'))
    def test_remove_names_what_stands_on_it(self):
        text=self.do('remove',bad=True,id='hub.fl');self.assertIn('come off first',text);self.assertIn('tyre.fl',text)
    def test_change_a_version(self):
        self.assertIn('`remove` it',self.do('fit',bad=True,id='tyre.fl',version='soft'));self.do('remove',id='tyre.*')
        self.assertIn('comes as',self.do('fit',bad=True,id='tyre.*',version='square'));self.do('fit',id='tyre.*',version='soft',tighten=True)
        self.assertEqual({self.garage.car(OWNER).variant['tyre.'+c] for c in ('fl','fr','rl','rr')},{'soft'});self.assertIn('No problem found',self.do('look'))
    def test_adjusters_and_their_locks(self):
        self.assertIn('moves in steps of',self.do('adjust',id='pressure.f*',value=1.45));self.do('adjust',id='length_tie.f*',value=0)
        self.assertIn('No problem found',self.do('look'));self.assertIn('goes from',self.do('adjust',bad=True,id='wing_angle',value=500))
        self.do('measure');self.do('adjust',id='perch.f*',value=2);self.assertIn('was',self.do('measure'))
    def test_paint_and_builds(self):
        self.assertIn('#0b3d2e',self.do('paint',base='#0b3d2e',number=7));self.do('paint',bad=True,base='green');self.assertIn('as delivered',self.do('paint',base='standard',number='standard') and self.do('paint'))
        self.do('adjust',id='wing_angle',value=14);self.assertIn('Mine',self.do('builds',save='Mine'));self.do('builds',load='standard');self.assertEqual(self.garage.car(OWNER).set['wing_angle'],8)
        self.do('builds',load='mine');self.assertEqual(self.garage.car(OWNER).set['wing_angle'],14);self.do('builds',bad=True,load='nothing')
    def test_wrong_calls_get_an_answer(self):
        self.assertIn('Tools:',self.do('explode',bad=True));self.assertIn('missing id',self.do('fit',bad=True));self.assertIn('Similar',self.do('part',bad=True,id='wheel_front'));self.do('adjust',bad=True,id='wing_angle',value='much')
    def test_every_tip_names_something_real(self):
        self.agent.load()
        for name,where,_ in garage_agent.TIPS:
            for pattern in where.split():
                self.assertTrue(garage_agent.fnmatch.filter([*self.agent.parts,*self.agent.knobs],pattern),(name,pattern))

class Clear(Case):
    """What cost a first mechanic extra calls."""
    def test_fit_tightens_what_is_loose_already(self):
        self.do('loosen',id='rim.fl',turns=1);self.assertIn('5 to',self.do('fit',id='rim.fl',tighten=True));self.assertIn('No problem found',self.do('look'))
        self.do('fit',bad=True,id='rim.fl',tighten=True)
    def test_parts_held_by_the_screws_of_others(self):
        self.assertIn('20 screws tightened',self.do('tighten',id='head.*'))
        text=self.do('tighten',bad=True,id='crankshaft');self.assertIn('no screws of its own',text);self.assertIn('main_cap.1',text)
    def test_torques_are_told_apart(self):
        self.assertRegex(self.do('tighten',id='engine_mount.1'),r'[12] to \S+ N m, [12] to \S+ N m')
    def test_new_rings_say_when_to_read_them(self):
        self.do('strip');said=''
        for _ in range(40):
            said,bad=garage_agent.use(self.agent,'fit',dict(id='ring_top.1',new=True))
            if not bad:break
            garage_agent.use(self.agent,'fit',dict(id='*',tighten=True)) if 'needs' in said else self.do('remove',id='ring_top.1')
        self.assertIn('ring_gap_top.* before you fit',said)

class ByHand(Case):
    """Nothing is done for the agent, so a careless one leaves a careless car."""
    def setUp(self):super().setUp();self.agent.by_hand=True
    def test_torque_must_be_given(self):
        self.do('loosen',id='rim.fl',turns=1);self.assertIn('give the torque',self.do('tighten',bad=True,id='rim.fl'));self.assertIn('136',self.do('part',id='rim.fl'))
        self.do('tighten',id='rim.fl',torque=136);self.assertTrue(self.garage.car(OWNER).inspect()['ready'])
        self.do('fit',bad=True,id='rim.fl',tighten=True);self.assertIn('no crew',self.do('builds',bad=True,load='track'))
    def test_nobody_mentions_a_loose_screw(self):
        self.do('loosen',id='rim.fl');self.do('tighten',id='rim.fl',torque=10);text=self.do('look');self.assertIn('nobody has checked',text);self.assertNotIn('rim.fl',text);self.assertNotIn('No problem',text)
        self.agent.by_hand=False;self.assertIn('rim.fl',self.do('look'))

class Gauges(Case):
    def off(self,*ids):
        """Take parts off with everything that stands on them."""
        car=self.garage.car(OWNER);on=self.agent.on_top if self.agent.book else (self.agent.load(),self.agent.on_top)[1];out=[]
        def up(i):
            for j in on.get(i,()):up(j)
            if i not in out:out.append(i)
        for i in ids:up(i)
        for i in out:
            if self.garage.car(OWNER).on[i]:self.do('remove',id=i)
    def fit(self,ids,**k):
        for _ in range(40):
            if all(self.garage.car(OWNER).on[i] for i in ids):return
            garage_agent.use(self.agent,'fit',dict(id=ids,tighten=True,**k))
        self.fail('not fitted: '+str([i for i in ids if not self.garage.car(OWNER).on[i]]))
    def test_says_what_is_in_the_way(self):
        self.assertIn('Not now: Cam cover, left must come off',self.do('gauge'));self.assertIn('Cannot be read now',self.do('gauge',bad=True,id='lash.1i1'));self.assertIn('Similar',self.do('gauge',bad=True,id='lash.99'))
    def test_the_delivered_engine_is_in_range(self):
        self.off('cam_cover.l');text=self.do('gauge',id='lash.*');self.assertNotIn('should be',text);self.assertIn('In range',text);self.assertIn('16 not read',text)
    def test_new_valves_get_their_shims(self):
        """The mechanic's job from start to end: new valves, feeler gauge, other shims, feeler gauge."""
        self.off('cam_cover.l');before=dict(self.garage.car(OWNER).on);valves=[f'valve.{c}{k}{n}' for c in (1,3,5,7) for k in 'ie' for n in (1,2)];self.off(*valves)
        for v in valves:self.assertIn('`gauge`',self.do('fit',id=v,new=True))
        wrong={'shim.1i1':2.7,'shim.3e2':2.3,'shim.7i2':2.65}                  # far off whatever sizes the new valves have
        self.assertIn('Nothing was done',self.do('adjust',bad=True,id='shim.1i1',value=2.7))      # it is not there yet
        self.fit([j for i in wrong for q in [i[5:]] for j in (f'valve_seal.{q}',f'spring_seat.{q}',f'valve_spring.{q}',f'retainer.{q}',f'keeper.{q}a',f'keeper.{q}b',i)])
        for i,x in wrong.items():self.do('adjust',id=i,value=x)
        rest=[i for i,on in before.items() if on];self.fit(rest);self.off('cam_cover.l');text=self.do('gauge',id='lash.*');import re
        change=re.findall(r'(shim\.\S+) from \S+ to (\S+) mm should read about (\S+)\.\n?',text);self.assertLessEqual(set(wrong),{c[0] for c in change},text)
        self.off(*{f"cam_{'intake' if i[6]=='i' else 'exhaust'}.l" for i,_,_ in change});self.off(*{'tappet.'+i[5:] for i,_,_ in change})
        for i,x,_ in change:self.do('adjust',id=i,value=float(x))
        self.fit([i for i in rest if i!='cam_cover.l' and i not in self.agent.on_top.get('cam_cover.l',())]);self.off('cam_cover.l');text=self.do('gauge',id='lash.*');self.assertNotIn('should be',text)
    def test_new_rings_and_shells(self):
        """New rings come tight and are filed by what the feeler gauge says. A new crank gets the shell grades that Plastigauge asks for."""
        import re
        change=lambda text:{i:float(x) for i,x in re.findall(r'(\S+) from \S+ to (\S+) (?:mm|um|g) should read about',text)}
        before=[i for i,on in self.garage.car(OWNER).on.items() if on];self.assertIn('Not now',self.do('gauge'))
        self.off('head_gasket.l','rod_cap.1','ring_top.1','ring_second.1')
        for i in ('ring_top.1','ring_second.1'):self.assertIn('`gauge`',self.do('fit',id=i,new=True))
        text=self.do('gauge',id=['ring_gap_top.1','ring_gap_second.1']);self.assertIn('the ends meet',text);file=change(text);self.assertEqual(set(file),{'ring_top.1','ring_second.1'})
        for i,x in file.items():self.assertGreater(x,.1);self.do('adjust',id=i,value=x)
        self.assertNotIn('should be',self.do('gauge',id='ring_gap_*.1'))
        self.do('adjust',id='ring_top.1',value=.4);self.assertIn('a new part is needed',self.do('gauge',id='ring_gap_top.1'))      # filed too far
        self.do('remove',id='ring_top.1');self.do('fit',id='ring_top.1',new=True);self.do('adjust',id='ring_top.1',value=change(self.do('gauge',id='ring_gap_top.1'))['ring_top.1'])
        self.off('main_shell.2l');self.fit(['main_shell.2l']);self.do('adjust',id='main_shell.2l',value=-12);self.do('fit',id='main_cap.2',tighten=True)
        text=self.do('gauge',id='bearing_clearance.main2');self.assertIn('oil pressure falls',text);self.assertEqual(change(text),{'main_shell.2l':0.})
        self.off('main_shell.2l');self.fit(['main_shell.2l']);self.do('adjust',id='main_shell.2l',value=0);self.do('fit',id='main_cap.2',tighten=True);self.assertIn('In range',self.do('gauge',id='bearing_clearance.main*'))
        self.fit(before);self.assertTrue(self.garage.car(OWNER).inspect()['ready']);self.off(*[f'plug.{n}' for n in range(1,9)]);self.assertIn('In range',self.do('gauge',id='leak_down.*'))
    def test_every_kind_of_gauge_speaks(self):
        """Each kind says where it is out of range and what puts it right, without an error."""
        car=self.garage.car(OWNER);self.do('gauge');kinds={}
        for g in PARTS and self.agent.book['gauges']:kinds.setdefault(g['id'].split('.')[0],g)
        for k,g in kinds.items():
            a=self.agent.knobs.get(g['change'] or '')
            for value in (g['low']-5*g['step'],g['high']+5*g['step']):
                reply=dict(done=1,measured=[dict(id=g['id'],value=value,unit=g['unit'],low=g['low'],high=g['high'],ok=False)])
                with mock.patch.object(self.agent,'post',return_value=reply),mock.patch.object(self.agent,'fitted',side_effect=lambda n,g=g:n not in g['off']),mock.patch.object(self.agent,'state',return_value=None):text=self.agent.gauge(g['id'])
                self.assertIn('should be',text);self.assertRegex(text,'should read about|moves it|new part is needed|Only another part helps|find where it leaks');self.assertIn(g['effect'],text);self.assertNotRegex(text,r'from (\S+) to \1 ')

class Drive(Case):
    REPLY=dict(finished=True,laps=[487.3],distance_km=20.83,mode='Push',weather='Dry',tyres='Medium',top_speed_kmh=295.,splits=[dict(part='A to B',seconds=98.)],balance_slow=1.6,balance_fast=None,full_throttle=.35,wheels_locked_s=.6,wheelspin_s=.5,bump_stops_s=0.,
        tyre_temp_max=[99]*4,tyre_temp_min=[70]*4,disc_temp_max=[593]*4,coolant_max=102,oil_max=119,tyre_wear=[.02]*4,fuel_used_l=10.9,events=[],touched=[],damaged=[],loosened=[],summary='Lap 8:07.3')
    def test_a_car_that_cannot_start_is_not_driven(self):
        self.do('remove',id='tyre.fl');self.assertIn('Tyre, front left is missing',self.do('test_drive',bad=True))
    def test_compares_with_the_last_drive(self):
        answers=iter([self.REPLY,dict(self.REPLY,laps=[480.])])
        with mock.patch.object(shop.subprocess,'run',side_effect=lambda *a,**k:mock.Mock(returncode=0,stdout=json.dumps(next(answers)))):
            self.do('test_drive',mode='Push');self.assertIn('-7.30 s',self.do('test_drive',mode='Push'))
        self.do('test_drive',bad=True,mode='Fly')
    def test_a_slip_can_be_the_driver(self):
        answers=iter([dict(self.REPLY,events=['Breidscheid: Off track']),dict(self.REPLY,events=['T13: Lost the rear wing'])])
        with mock.patch.object(shop.subprocess,'run',side_effect=lambda *a,**k:mock.Mock(returncode=0,stdout=json.dumps(next(answers)))):
            self.assertIn('can be the driver',self.do('test_drive',mode='Push'));self.assertNotIn('can be the driver',self.do('test_drive',mode='Push'))
    def test_real_lap_leaves_the_car_alone(self):
        before=self.garage.car(OWNER).save();text=self.do('test_drive',mode='Push');self.assertRegex(text,r'Laps: [789]:\d\d');self.assertIn('Largest slide',text);self.assertIn('Slow bends',text);self.assertEqual(self.garage.car(OWNER).save(),before)

class Watch(Case):
    def news(self,mark):r=self.garage.request(dict(owner=OWNER,op='since',mark=mark));return r['mark'],r
    def test_steps_arrive_in_order(self):
        mark,r=self.news(None);self.assertEqual(r['agents'],1);self.assertNotIn('state',r)
        self.do('say',text='New   wing\nangle');self.do('adjust',id='wing_angle',value=11);mark,r=self.news(mark)
        self.assertEqual(r['news'][0]['say'],'New wing angle');self.assertTrue(all(n['agent'] for n in r['news']));self.assertEqual(r['news'][1]['changed']['adjusters'],{'wing_angle':11})
        self.assertEqual(self.news(mark)[1]['news'],[])
        self.garage.request(dict(owner=OWNER,op='adjust',id='map_boost',value=.8));self.assertFalse(self.news(mark)[1]['news'][0]['agent'])
    def test_an_old_mark_gets_the_whole_car(self):
        mark,_=self.news(None)
        for k in range(210):self.garage.tell(self.key,say=str(k))
        self.assertIn('state',self.news(mark)[1]);self.assertIn('state',self.news('other.3')[1])
    def test_nobody_hears_of_other_cars(self):
        self.do('adjust',id='wing_angle',value=11);self.assertNotIn(self.garage.file(OTHER).name,self.garage.news)

class Protocol(Case):
    def talk(self,*messages):
        out=io.StringIO();garage_agent.serve(self.agent,io.StringIO('\n'.join(m if isinstance(m,str) else json.dumps(dict(jsonrpc='2.0',**m)) for m in messages)),out);return [json.loads(l) for l in out.getvalue().splitlines()]
    def test_mcp(self):
        r=self.talk(dict(id=1,method='initialize',params=dict(protocolVersion='2025-06-18')),dict(method='notifications/initialized'),dict(id=2,method='tools/list'),dict(id=3,method='tools/call',params=dict(name='look',arguments={})),
            dict(id=4,method='tools/call',params=dict(name='fit',arguments=dict(id='tub'))),'{broken',dict(id=5,method='resources/list'),dict(id=6,method='ping'))
        self.assertEqual([x['id'] for x in r],[1,2,3,4,None,5,6]);self.assertEqual({t['name'] for t in r[1]['result']['tools']},set(garage_agent.NAMES))
        self.assertIn('ready to drive',r[2]['result']['content'][0]['text']);self.assertTrue(r[3]['result']['isError']);self.assertEqual(r[5]['error']['code'],-32601)
    def test_a_local_model_with_tool_calls(self):
        answers=iter([dict(role='assistant',content=None,tool_calls=[dict(id='1',type='function',function=dict(name='adjust',arguments='{"id":"wing_angle","value":13}'))]),dict(role='assistant',content='Done.')]);seen=[]
        class Reply(io.BytesIO):
            def __exit__(self,*a):return False
        def model(r,timeout=0):seen.append(json.loads(r.data));return Reply(json.dumps(dict(choices=[dict(message=next(answers))])).encode())
        with mock.patch.object(garage_agent,'urlopen',model),mock.patch('sys.stdout',io.StringIO()):garage_agent.ask(self.agent,'http://127.0.0.1:9/v1','m','More wing')
        self.assertEqual(self.garage.car(OWNER).set['wing_angle'],13);self.assertEqual(seen[1]['messages'][-1]['role'],'tool');self.assertNotIn(self.key,json.dumps(seen))
    def test_only_this_computer(self):
        with self.assertRaises(ValueError):garage_agent.Garage('garage-x','http://example.com').call('/parts')

class Server(Case):
    def test_over_http(self):
        from race_server import Console
        s=ThreadingHTTPServer(('127.0.0.1',0),Console);s.garage=self.garage;s.arena=mock.Mock();threading.Thread(target=s.serve_forever,daemon=True).start();self.addCleanup(s.server_close);self.addCleanup(s.shutdown)
        a=garage_agent.Garage('unset',f'http://127.0.0.1:{s.server_port}');r=a.call('/garage',dict(op='grant',owner=OWNER));self.assertTrue(Path(r['program']).is_file())
        a.key=r['key'];self.assertIn('ready to drive',garage_agent.use(a,'look',{})[0]);self.assertFalse(garage_agent.use(a,'adjust',dict(id='wing_angle',value=9))[1]);s.arena.prepare.assert_called_with(a.key)
        a.call('/garage',dict(op='revoke',owner=OWNER));text,bad=garage_agent.use(a,'look',{});self.assertTrue(bad);self.assertIn('not valid any more',text)
    def test_the_catalogue_is_packed_and_not_sent_twice(self):
        import gzip
        from http.client import HTTPConnection
        from race_server import Console
        s=ThreadingHTTPServer(('127.0.0.1',0),Console);s.garage=self.garage;threading.Thread(target=s.serve_forever,daemon=True).start();self.addCleanup(s.server_close);self.addCleanup(s.shutdown)
        def get(**head):
            c=HTTPConnection('127.0.0.1',s.server_port,timeout=30);c.request('GET','/parts',headers={k.replace('_','-'):v for k,v in head.items()});r=c.getresponse();body=r.read();c.close();return r.status,r.headers,body
        code,head,plain=get();self.assertEqual((code,head['Content-Encoding'],int(head['Content-Length'])),(200,None,len(plain)));self.assertEqual(plain,self.garage.parts)
        code,small,body=get(Accept_Encoding='gzip, deflate');self.assertEqual((code,small['Content-Encoding'],small['ETag']),(200,'gzip',head['ETag']));self.assertEqual(gzip.decompress(body),plain);self.assertLess(len(body)*8,len(plain))
        code,_,body=get(Accept_Encoding='gzip',If_None_Match=head['ETag']);self.assertEqual((code,body),(304,b''));self.assertEqual(get(If_None_Match='"other"')[0],200)
        self.assertEqual(len(garage_agent.Garage('unset',f'http://127.0.0.1:{s.server_port}').call('/parts')['parts']),len(PARTS))
    def test_every_file_the_page_imports_is_served(self):
        import re
        from race_server import FILES
        folder=Path(shop.__file__).resolve().parent/'race';seen=set();todo=re.findall(r'src="/?([\w-]+\.js)"',(folder/'index.html').read_text(encoding='utf-8'));self.assertTrue(todo)
        while todo:
            name=todo.pop()
            if name in seen:continue
            seen.add(name);self.assertIn('/'+name,FILES)
            todo+=re.findall(r'''(?:from|import|import\()\s*['"]\.?/([\w-]+\.js)''',(folder/FILES['/'+name][0]).read_text(encoding='utf-8'))
        self.assertGreater(len(seen),8)
if __name__=='__main__':unittest.main()
