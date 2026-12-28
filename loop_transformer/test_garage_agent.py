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
    def crew(self,*ops,who=OWNER):
        """Straight into the car, past the hands: only for what a test needs beforehand."""
        out=self.garage.request(dict(owner=who,ops=list(ops)),crew=shop.OPS);self.assertNotIn('error',out);return out
    def hands(self,*steps,bad=False):
        text=self.do('hands',bad=bad,steps=list(steps));n=0
        while self.garage.request(dict(owner=self.key,op='around'))['around']['working']:text+=self.do('go_on');n+=1;self.assertLess(n,40)
        return text

class Keys(Case):
    def test_opens_one_car_only(self):
        self.crew(dict(op='adjust',id='pressure.fl',value=1.5),who=self.key)
        self.assertEqual(self.garage.car(OWNER).set['pressure.fl'],1.5);self.assertNotEqual(self.garage.car(OTHER).set['pressure.fl'],1.5)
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
    def ask(self,*ops,who=OWNER):return self.garage.request(dict(owner=who,ops=list(ops)),crew=shop.OPS)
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
        with self.assertRaises(ValueError):self.garage.request(dict(owner=OWNER,op='remove',id='hub.fl'),crew=shop.OPS)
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
        with self.assertRaisesRegex(ValueError,'first'):self.garage.request(dict(owner=OWNER,op='measure',id=g['id']),crew=shop.OPS)
        bare=shop.Assembly();bare.act(dict(op='strip'));self.garage.save(OWNER,shop.Assembly(bare.save()));mark=self.garage.request(dict(owner=OWNER,op='since'))['mark'];before=self.garage.car(OWNER).save()
        out=self.ask(*[dict(op='measure',id=g['id'])]*2,who=self.key);self.assertEqual(len(out['measured']),2);self.assertEqual(out['steps']['agent']['measured'],2);self.assertEqual(self.garage.car(OWNER).save(),before)
        self.assertEqual(self.garage.request(dict(owner=OWNER,op='since',mark=mark))['news'][-1]['measured'],out['measured'])       # the page that watches sees it too
    def test_a_change_too_big_for_the_log_sends_the_whole_car(self):
        mark=self.garage.request(dict(owner=OWNER,op='since'))['mark'];self.garage.tell(self.key);self.assertIn('state',self.garage.request(dict(owner=OWNER,op='since',mark=mark)))
    def test_every_stage_can_be_built_in_the_order_of_the_catalogue(self):
        seen=set()
        for p in shop.catalogue()['parts']:self.assertLessEqual(set(p['needs']),seen,p['id']);seen.add(p['id'])

class Work(Case):
    def test_nobody_works_for_you(self):
        """No request of the page or of an agent turns, fits, sets or repairs anything: only the hands do."""
        for who in (OWNER,self.key):
            before=self.garage.car(OWNER).save()
            for op in (dict(op='service',scope='all'),dict(op='build',id='track'),dict(op='strip'),dict(op='reset'),dict(op='fit',id='tub'),dict(op='remove',id='tyre.fl'),dict(op='turn',id='rim.fl.s1',tool=UNDO['rim.fl.s1'],turns=-1),
                dict(op='torque',id='rim.fl.s1',tool=WRENCH['rim.fl.s1']),dict(op='adjust',id='wing_angle',value=5),dict(op='repair',id='tie.fl'),dict(op='measure',id='lash.1i1')):
                with self.assertRaises(ValueError,msg=op):self.garage.request(dict(op,owner=who))
                try:self.assertIn('error',self.garage.request(dict(owner=who,ops=[op])),op)
                except ValueError:pass
            self.assertEqual(self.garage.car(OWNER).save(),before)
        self.assertFalse({'fit','remove','tighten','loosen','adjust','repair','service','gauge'}&set(garage_agent.NAMES))
    def test_a_nut_by_hand(self):
        """The wrench turns the thread, the car keeps what was done, and only the wrench tells how tight it is."""
        plain=self.do('look');text=self.hands(dict(do='take',what='breaker_12',size=21),dict(do='on',screw='rim.fl.s2'),dict(do='turn',turns=-.4),dict(do='off'),dict(do='put',what='breaker_12'))
        self.assertNotRegex(text,'N.m');v=self.garage.car(OWNER).screws['rim.fl.s2'];self.assertAlmostEqual(v[0],SCREWS['rim.fl.s2']['turns']-.4+self.garage.car(OWNER).screws['rim.fl.s1'][0]-SCREWS['rim.fl.s2']['turns'],delta=.03);self.assertLess(v[2],5)
        self.assertEqual(self.do('look'),plain)                     # from two metres away nobody sees that a nut is loose
        text=self.hands(dict(do='take',what='torque_mid',size=21),dict(do='set',torque=136),dict(do='on',screw='rim.fl.s2'),dict(do='turn',until='click'),dict(do='off'),dict(do='put',what='torque_mid'));self.assertIn('Click at 136',text)
        v=self.garage.car(OWNER).screws;self.assertAlmostEqual(v['rim.fl.s2'][2],136,delta=1);self.assertAlmostEqual(v['rim.fl.s2'][0],v['rim.fl.s1'][0],delta=.01)
        self.assertEqual(self.garage.steps(OWNER)['agent']['tightened'],1)
    def test_a_list_stops_at_what_does_not_work(self):
        text=self.hands(dict(do='take',what='breaker_12',size=19),dict(do='on',screw='rim.fl.s1'),dict(do='turn',turns=-1));self.assertIn('STOPPED at on',text)
        self.assertAlmostEqual(self.garage.car(OWNER).screws['rim.fl.s1'][2],136,delta=1)
        text=self.hands(dict(do='put',what='breaker_12'),dict(do='take',what='rim.fl'),dict(do='pull',part='rim.fl'));self.assertIn('STOPPED at pull',text);self.assertIn('still in',text);self.assertTrue(self.garage.car(OWNER).on['rim.fl'])
    def test_find_names_versions(self):
        self.assertIn('tyre.fl',self.do('find',text='tyre'));self.assertRegex(self.do('manual',id='tyre.fl'),'Versions: .*soft')
    def test_find_knows_screws_sizes_and_things_of_the_room(self):
        self.assertRegex(self.do('find',text='wheel nut'),'screws Wheel nut, .*rim.fl.s1');self.assertRegex(self.do('find',text='hex 10 socket'),'tool ratchet_12: ');self.assertIn('control: ',self.do('find',text='lift'))
        self.assertIn('Nothing found',self.do('find',text='hex 999'))
    def test_the_manual_names_only_wrenches_whose_scale_has_the_torque(self):
        self.agent.load()
        for f,s in self.agent.screws.items():
            for t in self.agent.fits(s):
                t=next(x for x in self.agent.tools if x['id']==t);self.assertTrue(not t['reads'] or t['least']<=s['torque']<=t['most'],(f,t['id']))
    def test_nobody_paints(self):
        """Paint cannot be sprayed by hand yet, so it is not done at all, and the answer says so."""
        before=self.garage.car(OWNER).coat()
        for agent in (False,True):
            with self.assertRaisesRegex(ValueError,'booth'):self.garage.request(dict(owner=OWNER,op='paint',base='#0b3d2e'),agent=agent)
        self.assertEqual(self.garage.car(OWNER).coat(),before);self.assertNotIn('paint',garage_agent.NAMES)
    def test_builds(self):
        self.assertIn('Mine',self.do('builds',save='Mine'));self.assertIn('Mine',self.do('builds'));self.do('builds',bad=True,load='standard')
    def test_wrong_calls_get_an_answer(self):
        self.assertIn('Tools:',self.do('explode',bad=True));self.assertIn('missing id',self.do('manual',bad=True));self.assertIn('Similar',self.do('manual',bad=True,id='wheel_front'));self.assertIn('A step is one of',self.do('hands',steps=[dict(do='repair',part='rim.fl')]))
    def test_every_tip_names_something_real(self):
        self.agent.load()
        for name,where,_ in garage_agent.TIPS:
            for pattern in where.split():
                self.assertTrue(garage_agent.fnmatch.filter([*self.agent.parts,*self.agent.knobs],pattern),(name,pattern))

class Forgetful(Case):
    """A mechanic who forgets screws gets no hint: not from the tools, not from the server, not from the owner's page. Only the drive shows it."""
    WORDS='screw|bolt|pin fell|loose|tight|torque|fasten'
    def quiet(self,part):
        """Nothing that anybody can ask names the part or its screws as a problem."""
        text='\n'.join(l for l in self.do('look').splitlines() if 'lie in the tray' not in l);self.assertNotIn('cannot move',text)     # screws that are left over lie there for all to see;self.assertNotIn(part,text)
        for who in (OWNER,self.key):
            r=self.garage.request(dict(owner=who,op='state'));self.assertTrue(r['inspect']['ready']);self.assertFalse([p for p in r['inspect'].get('problems',[]) if p.get('screws') or p.get('part')==part],r['inspect']);self.assertNotIn('sheet',r['inspect'])
    def test_the_hinge_bolts(self):
        for i in (1,2,3,4):self.crew(dict(op='turn',id=f'door.l.s{i}',tool=UNDO[f'door.l.s{i}'],turns=-30))
        self.quiet('door.l');drive=self.garage.drive(OWNER,{})['drive']      # strap and latch still hold it, see test_careless.py
        self.assertNotRegex(' '.join(drive['events']),'(?i)'+self.WORDS)
    def test_the_page_is_not_told_how_tight(self):
        self.crew(dict(op='turn',id='rim.fl.s1',tool=UNDO['rim.fl.s1'],turns=-.2));self.assertEqual(self.garage.request(dict(owner=OWNER,op='state'))['state']['screws']['rim.fl.s1'][1:],[None,None,1.])

class Drive(Case):
    REPLY=dict(finished=True,laps=[487.3],distance_km=20.83,mode='Push',weather='Dry',tyres='Medium',top_speed_kmh=295.,splits=[dict(part='A to B',seconds=98.)],balance_slow=1.6,balance_fast=None,full_throttle=.35,wheels_locked_s=.6,wheelspin_s=.5,bump_stops_s=0.,
        tyre_temp_max=[99]*4,tyre_temp_min=[70]*4,disc_temp_max=[593]*4,coolant_max=102,oil_max=119,tyre_wear=[.02]*4,fuel_used_l=10.9,events=[],touched=[],damaged=[],summary='Lap 8:07.3')
    def test_a_car_that_cannot_start_is_not_driven(self):
        self.crew(*[dict(op='turn',id=f,tool=UNDO[f],turns=-30) for f in PARTS['tyre.fl']['fasteners']],dict(op='remove',id='tyre.fl'));self.assertIn('Tyre, front left is missing',self.do('test_drive',bad=True))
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

class Service(Case):
    """A used car through the tools: the book, measuring, new fluid and parts, and a drive that counts."""
    def used(self,**worn):
        car=self.garage.car(OWNER);car.km,car.hours=420.,2.9
        for i in car.worn:
            if i.partition('.')[0] in worn:car.worn[i]=worn[i.partition('.')[0]]
        car.cache=None;return car
    def test_book_and_work(self):
        self.assertIn('has run 0 km',self.do('service_book'));car=self.used(engine_oil_type=.95,plug=.9);text=self.do('service_book')
        for x in ('has run 420 km','engine_oil_type','brake_fluid_front'):self.assertIn(x,text)
        with self.assertRaisesRegex(ValueError,'done by hand'):self.garage.request(dict(owner=self.key,op='flush',id='brake_fluid_front'))
        self.crew(dict(op='flush',id='brake_fluid_front'),dict(op='flush',id='brake_fluid_rear'),dict(op='service',scope='all'),who=self.key)
        self.assertEqual(self.garage.car(OWNER).worn['engine_oil_type'],0);text=self.do('service_book');self.assertIn('an agent',text);self.assertIn('new fluid',text);self.assertIn('0 of',text)
    def test_wear_shows_only_to_who_measures(self):
        self.used(plug=.95,tyre=.9,drive_belt=.85)
        for text in (self.do('look'),self.do('manual',id='plug.1'),self.hands(dict(do='look',at='tyre.fl'))):self.assertNotRegex(text,r'\d+ ?% worn')
    def test_a_drive_that_counts(self):
        car=self.garage.car(OWNER);self.do('test_drive',mode='Push');self.assertEqual(car.km,0)
        self.assertIn('the car itself',self.do('test_drive',mode='Push',real=True));car=self.garage.car(OWNER);self.assertGreater(car.km,20);self.assertGreater(car.worn['engine_oil_type'],.05);self.assertIn('has run 21 km',self.do('service_book'))

class Watch(Case):
    def news(self,mark):r=self.garage.request(dict(owner=OWNER,op='since',mark=mark));return r['mark'],r
    def test_steps_arrive_in_order(self):
        mark,r=self.news(None);self.assertEqual(r['agents'],1);self.assertNotIn('state',r)
        self.do('say',text='New   wing\nangle');self.crew(dict(op='adjust',id='map_boost',value=.7),who=self.key);mark,r=self.news(mark)
        self.assertEqual(r['news'][0]['say'],'New wing angle');self.assertTrue(all(n['agent'] for n in r['news']));self.assertEqual(r['news'][1]['changed']['adjusters'],{'map_boost':.7})
        self.assertEqual(self.news(mark)[1]['news'],[])
        self.crew(dict(op='adjust',id='map_boost',value=.8));self.assertFalse(self.news(mark)[1]['news'][0]['agent'])
    def test_an_old_mark_gets_the_whole_car(self):
        mark,_=self.news(None)
        for k in range(210):self.garage.tell(self.key,say=str(k))
        self.assertIn('state',self.news(mark)[1]);self.assertIn('state',self.news('other.3')[1])
    def test_nobody_hears_of_other_cars(self):
        self.crew(dict(op='adjust',id='map_boost',value=.7),who=self.key);self.assertNotIn(self.garage.file(OTHER).name,self.garage.news)

class Protocol(Case):
    def talk(self,*messages):
        out=io.StringIO();garage_agent.serve(self.agent,io.StringIO('\n'.join(m if isinstance(m,str) else json.dumps(dict(jsonrpc='2.0',**m)) for m in messages)),out);return [json.loads(l) for l in out.getvalue().splitlines()]
    def test_mcp(self):
        r=self.talk(dict(id=1,method='initialize',params=dict(protocolVersion='2025-06-18')),dict(method='notifications/initialized'),dict(id=2,method='tools/list'),dict(id=3,method='tools/call',params=dict(name='look',arguments={})),
            dict(id=4,method='tools/call',params=dict(name='manual',arguments=dict(id='nothing'))),'{broken',dict(id=5,method='resources/list'),dict(id=6,method='ping'))
        self.assertEqual([x['id'] for x in r],[1,2,3,4,None,5,6]);self.assertEqual({t['name'] for t in r[1]['result']['tools']},set(garage_agent.NAMES))
        self.assertIn('on the ground',r[2]['result']['content'][0]['text']);self.assertTrue(r[3]['result']['isError']);self.assertEqual(r[5]['error']['code'],-32601)
    def test_a_local_model_with_tool_calls(self):
        answers=iter([dict(role='assistant',content=None,tool_calls=[dict(id='1',type='function',function=dict(name='say',arguments='{"text":"I look at the wing first"}'))]),dict(role='assistant',content='Done.')]);seen=[]
        class Reply(io.BytesIO):
            def __exit__(self,*a):return False
        def model(r,timeout=0):seen.append(json.loads(r.data));return Reply(json.dumps(dict(choices=[dict(message=next(answers))])).encode())
        since=lambda m:self.garage.request(dict(owner=OWNER,op='since',mark=m));mark=since(None)['mark']
        with mock.patch.object(garage_agent,'urlopen',model),mock.patch('sys.stdout',io.StringIO()):garage_agent.ask(self.agent,'http://127.0.0.1:9/v1','m','More wing')
        self.assertEqual(since(mark)['news'][-1]['say'],'I look at the wing first');self.assertEqual(seen[1]['messages'][-1]['role'],'tool');self.assertNotIn(self.key,json.dumps(seen))
    def test_only_this_computer(self):
        with self.assertRaises(ValueError):garage_agent.Garage('garage-x','http://example.com').call('/parts')

class Server(Case):
    def test_over_http(self):
        from race_server import Console
        s=ThreadingHTTPServer(('127.0.0.1',0),Console);s.garage=self.garage;s.arena=mock.Mock();threading.Thread(target=s.serve_forever,daemon=True).start();self.addCleanup(s.server_close);self.addCleanup(s.shutdown)
        a=garage_agent.Garage('unset',f'http://127.0.0.1:{s.server_port}');r=a.call('/garage',dict(op='grant',owner=OWNER));self.assertTrue(Path(r['program']).is_file())
        a.key=r['key'];self.assertIn('on the ground',garage_agent.use(a,'look',{})[0]);self.assertFalse(garage_agent.use(a,'hands',dict(steps=[dict(do='wait',seconds=.1)]))[1]);s.arena.prepare.assert_called_with(a.key)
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
