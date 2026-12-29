"""The door to the home network: who comes in, what a guest may do, and that nothing else does."""
import hashlib,http.client,json,socket,ssl,tempfile,threading,time,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import lan
from arena import Arena,Journal
from garage import Garage
from race_server import Console,FILES
from http.server import ThreadingHTTPServer

HOST,GUEST,THIRD='h'*40,'g'*40,'t'*40

class Case(unittest.TestCase):
    secure=False
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.home=Path(tmp.name)
        self.game=ThreadingHTTPServer(('127.0.0.1',0),Console);self.game.release='r1';self.game.garage=Garage(self.home/'garage')
        self.game.arena=Arena(Journal(self.home/'j.db'),self.game.garage)
        self.net=self.game.network=lan.Network(self.game,port=0,home=self.home/'network',find=lambda:['127.0.0.1'],name=lambda:'anna.local')
        threading.Thread(target=self.game.serve_forever,daemon=True).start()
        self.addCleanup(self.game.arena.shutdown);self.addCleanup(self.game.server_close);self.addCleanup(self.game.shutdown);self.addCleanup(self.net.off)
        if not self.secure:
            p=mock.patch.object(lan,'certificate',lambda *a:None);p.start();self.addCleanup(p.stop)
    def host(self,op,**d):return self.ask(self.game.server_port,'POST','/network',dict(op=op,**d))
    def ask(self,port,method,path,d=None,cookie=None,line=None,**headers):
        """One request. Returns the status, the answer and its headers."""
        c=line or http.client.HTTPConnection('127.0.0.1',port,timeout=20);own=f'127.0.0.1:{port}'
        h={'Host':own,**({'Origin':'http://'+own} if method=='POST' else {}),**({'Cookie':'slipstream='+cookie} if cookie else {}),**headers}
        body=None if d is None else d if isinstance(d,bytes) else json.dumps(d).encode()
        c.putrequest(method,path,skip_host=True,skip_accept_encoding=True)
        for k,v in h.items():
            if v is not None:c.putheader(k,v)
        if body is not None and 'Content-Length' not in h:c.putheader('Content-Length',str(len(body)))
        c.endheaders(body);r=c.getresponse();raw=r.read()
        if line is None:c.close()
        try:out=json.loads(raw)
        except ValueError:out=raw
        return r.status,out,r.headers
    def on(self):
        status,s,_=self.host('on');self.assertEqual(status,200,s);self.port=int(s['addresses'][0].rsplit(':',1)[1].strip('/'));return s
    def pair(self,code=None,**h):return self.ask(self.port,'POST','/pair',dict(code=code or self.net.code),**h)
    def join(self):
        self.net.new_code();self.net.asking.clear();status,_,h=self.pair();self.assertEqual(status,200);c=h['Set-Cookie']
        self.assertIn('HttpOnly',c);self.assertIn('SameSite=Strict',c);return c.split(';')[0].split('=',1)[1]
    def guest(self,cookie,path,d,**h):return self.ask(self.port,'POST',path,d,cookie,**h)

class Door(Case):
    def test_shut_until_the_host_opens_it_and_shut_again(self):
        self.assertEqual(self.host('status')[1],dict(on=False));self.assertFalse(self.net.doors)
        self.assertEqual(self.host('code')[0],400)
        s=self.on();self.assertTrue(s['code']);self.assertIn('anna.local',s['addresses'][0]);self.assertTrue(s['link'].endswith('#'+s['code'].replace('-','')))
        cookie=self.join();self.assertEqual(self.ask(self.port,'GET','/circuit',cookie=cookie)[0],200)
        self.assertEqual(self.host('off')[1],dict(on=False))
        with self.assertRaises(OSError):self.ask(self.port,'GET','/')
        self.on();self.assertEqual(self.ask(self.port,'GET','/circuit',cookie=cookie)[0],401)      # nobody stays in from the last time
    def test_no_home_network_no_door(self):
        self.net.find=lambda:[];status,s,_=self.host('on');self.assertEqual(status,400);self.assertIn('home network',s['error']['message'])
    def test_only_home_addresses(self):
        for a in ('10.1.2.3','172.16.0.9','172.31.255.1','192.168.1.7','169.254.9.9'):self.assertTrue(lan.at_home(a),a)
        for a in ('128.178.1.1','172.32.0.1','100.100.1.1','8.8.8.8','127.0.0.1','::1','fe80::1','x'):self.assertFalse(lan.at_home(a),a)
        self.on();door=self.net.doors[0]
        self.assertFalse(door.verify_request(mock.Mock(),('8.8.8.8',1)));self.assertTrue(door.verify_request(mock.Mock(),('192.168.1.7',1)))
        for name in ('lo','utun3','docker0','br-12','tailscale0','awdl0','bridge100','utun12'):self.assertTrue(lan.NOT_HOME.match(name),name)
        for name in ('en0','eth0','wlan0','enp3s0','wlp2s0','bridge0'):self.assertFalse(lan.NOT_HOME.match(name),name)
    def test_lines_are_limited(self):
        self.on();door=self.net.doors[0];taken=[door.verify_request(mock.Mock(),('192.168.1.7',i)) for i in range(20)]
        self.assertEqual(sum(taken),lan.LINES_EACH);self.assertTrue(door.verify_request(mock.Mock(),('192.168.1.8',1)))

class Code(Case):
    def test_works_once(self):
        self.on();code=self.net.code;self.assertEqual(self.pair(code.lower()[:4]+'-'+code.lower()[4:])[0],200)
        self.assertIsNone(self.host('status')[1]['code']);status,d,_=self.pair(code);self.assertEqual(status,403);self.assertIn('run out',d['error']['message'])
    def test_five_wrong_tries_spoil_it(self):
        self.on();code=self.net.code
        for _ in range(lan.TRIES):self.net.asking.clear();self.assertEqual(self.pair('AAAAAAAA')[0],403)
        self.net.asking.clear();self.assertEqual(self.pair(code)[0],403);s=self.host('status')[1];self.assertTrue(s['spoilt']);self.assertIsNone(s['code'])
        self.net.asking.clear();self.assertTrue(self.host('code')[1]['code']);self.assertEqual(self.pair()[0],200)
    def test_runs_out(self):
        self.on();self.net.until=time.monotonic()-1;self.assertEqual(self.pair()[0],403);self.assertIsNone(self.host('status')[1]['code'])
    def test_quick_tries_are_slowed(self):
        self.on();self.assertEqual([self.pair('AAAAAAAA')[0] for _ in range(4)],[403,403,403,429]);self.assertEqual(self.pair(self.net.code)[0],429)
    def test_odd_input(self):
        self.on()
        for d in (b'{',b'[]',b'"x"',b'{"code":5}',b'{"code":null}',b'{"code":"'+b'A'*300+b'"}',json.dumps(dict(code='ä'*8)).encode()):
            self.net.asking.clear();self.assertIn(self.ask(self.port,'POST','/pair',d)[0],(400,403),d)
        self.assertTrue(self.net.code)
    def test_the_secret_is_kept_only_as_a_hash(self):
        self.on();cookie=self.join();self.assertEqual(list(self.net.people),[hashlib.sha256(cookie.encode()).digest()]);self.assertGreaterEqual(len(cookie),43)
        self.assertNotIn(cookie,json.dumps(self.host('status')[1]))

class Front(Case):
    def test_strangers_see_only_the_way_in(self):
        self.on()
        status,page,h=self.ask(self.port,'GET','/');self.assertEqual(status,200);self.assertIn(b'pair.js',page);self.assertNotIn(b'race.js',page);self.assertIn("default-src 'none'",h['Content-Security-Policy'])
        for path in [p for p in FILES if p not in ('/','/race')]+['/circuit','/parts','/health','/driver','/rooms','/v1','/v1/models','/build/r1/race.js','/lan.py','/../lan.py','/network']:
            self.assertEqual(self.ask(self.port,'GET',path)[0],401,path)
        for path in ('/arena','/garage','/network','/drive','/radio','/v1/chat/completions'):self.assertEqual(self.ask(self.port,'POST',path,dict(op='state'))[0],401,path)
        for method in ('PUT','DELETE','OPTIONS','HEAD','TRACE'):self.assertEqual(self.ask(self.port,method,'/')[0],501,method)
    def test_names_and_origins(self):
        self.on();cookie=self.join();p=self.port;own=f'127.0.0.1:{p}';named=f'anna.local:{p}'
        get=lambda **h:self.ask(p,'GET','/circuit',cookie=cookie,**h)[0]
        self.assertEqual(get(),200);self.assertEqual(get(Host=named),200)
        for host in ('evil.example','evil.example:%d'%p,'127.0.0.1','localhost:%d'%p,named+'.','',None):self.assertEqual(get(Host=host),403,host)
        self.assertEqual(get(Origin='http://evil.example'),403);self.assertEqual(get(Origin='null'),403);self.assertEqual(get(**{'Sec-Fetch-Site':'cross-site'}),403)
        post=lambda **h:self.guest(cookie,'/garage',dict(op='look',owner=GUEST),**h)[0]
        self.assertEqual(post(),200);self.assertEqual(post(Host=named,Origin='http://'+named),200)
        for origin in (None,'null','http://evil.example','https://'+own,'http://'+named,'http://127.0.0.1'):self.assertEqual(post(Origin=origin),403,origin)
        self.assertEqual(self.pair(Origin='http://evil.example')[0],403)
    def test_two_hosts_and_chunks(self):
        self.on();cookie=self.join()
        with socket.create_connection(('127.0.0.1',self.port),5) as s:
            own=f'127.0.0.1:{self.port}';s.sendall(f'GET /circuit HTTP/1.1\r\nHost: {own}\r\nHost: evil\r\nCookie: slipstream={cookie}\r\n\r\n'.encode());self.assertIn(b' 403 ',s.recv(200))
        self.assertEqual(self.guest(cookie,'/garage',dict(op='look',owner=GUEST),**{'Transfer-Encoding':'chunked'})[0],403)
    def test_the_page_knows_that_it_is_a_guest(self):
        self.on();cookie=self.join();status,page,_=self.ask(self.port,'GET','/',cookie=cookie);self.assertEqual(status,200);self.assertIn(b'class="menu guest"',page);self.assertIn(b'/build/r1/',page)
        self.assertNotIn(b'guest"',self.ask(self.game.server_port,'GET','/')[1])
    def test_one_line_for_many_requests(self):
        self.on();cookie=self.join();line=http.client.HTTPConnection('127.0.0.1',self.port,timeout=10)
        for _ in range(3):self.assertEqual(self.ask(self.port,'POST','/garage',dict(op='look',owner=GUEST),cookie,line)[0],200)
        self.assertIsNotNone(line.sock);self.assertEqual(len(self.net.lines),1);line.close()
    def test_too_many_requests(self):
        self.on();cookie=self.join();next(iter(self.net.people.values())).pace=lan.Bucket(2,.001)
        self.assertEqual([self.guest(cookie,'/garage',dict(op='look',owner=GUEST))[0] for _ in range(3)],[200,200,429])

class Rights(Case):
    def race(self,cookie,op,owner=GUEST,**d):return self.guest(cookie,'/arena',dict(op=op,owner=owner,name='Bea',person=True,**d))
    def test_one_garage_of_their_own(self):
        self.on();a,b=self.join(),self.join();port=self.game.server_port
        self.assertEqual(self.ask(port,'POST','/garage',dict(op='state',owner=HOST))[0],200)
        self.assertEqual(self.guest(a,'/garage',dict(op='state',owner=HOST))[0],403)
        self.assertEqual(self.guest(a,'/garage',dict(op='state',owner=GUEST))[0],200)
        self.assertEqual(self.guest(b,'/garage',dict(op='state',owner=GUEST))[0],403)
        self.assertEqual(self.guest(a,'/garage',dict(op='state',owner=THIRD))[0],403)
        self.assertEqual(self.race(a,'practice',THIRD)[0],403);self.assertEqual(self.guest(b,'/garage',dict(op='state',owner=THIRD))[0],200)
        key=self.ask(port,'POST','/garage',dict(op='grant',owner=HOST))[1]['key']
        for c in (a,b):self.assertEqual(self.guest(c,'/garage',dict(op='state',owner=key))[0],403)
    def test_work_chat_and_no_more(self):
        self.on();c=self.join();g=lambda **d:self.guest(c,'/garage',dict(owner=GUEST,**d))
        self.assertEqual(g(op='turn',id='wheel.fl.nut',turns=.1)[0] in (200,400),True);self.assertEqual(g(op='write',text='Hello')[0],200);self.assertEqual(g(op='talk')[0],200)
        for op in ('grant','revoke','wait','say','other','__class__',None,5):
            status,d,_=g(op=op);self.assertEqual(status,403,op);self.assertNotIn(str(Path(lan.__file__).parent),json.dumps(d))
        self.assertEqual(g(ops=[dict(op='grant')])[0],403);self.assertEqual(g(ops='x')[0],403)
    def test_the_mechanic_works_for_a_guest(self):
        """A guest asks for a job as the host does, on the own car only, and can stop it."""
        self.on();c,other=self.join(),self.join();g=lambda **d:self.guest(c,'/garage',dict(owner=GUEST,**d))
        self.assertEqual(g(op='state')[0],200);self.assertEqual(self.guest(other,'/garage',dict(op='job',do='look',owner=GUEST))[0],403);self.assertEqual(g(op='job',do='other')[0],400)
        status,d,_=g(op='job',do='look');self.assertEqual(status,200,d);self.assertTrue(self.game.garage.bay(GUEST).work);end=time.monotonic()+60
        while not any('walk round the car' in m['text'] for m in g(op='talk',after=0)[1]['messages']):self.assertLess(time.monotonic(),end);time.sleep(.1)
        self.assertEqual(self.guest(c,'/garage',dict(op='job',do='look',owner=HOST))[0],403)
        self.assertEqual(g(op='hands',stop=True)[0],200)
    def test_a_guest_works_with_his_own_hands(self):
        """On the second computer too all work on the car is done by hand: tools, parts from the store, the way out. Lists of steps are for agents, and those stay at home."""
        self.on();c=self.join();g=lambda **d:self.guest(c,'/garage',dict(owner=GUEST,**d))
        self.assertEqual(g(op='hands',step=dict(do='take',what='torque_mid',size='21'))[0],200);end=time.monotonic()+60
        while True:
            status,d,_=g(op='hands',see=None,boxed=-1);self.assertEqual(status,200,d);self.assertLess(time.monotonic(),end)
            if any(x['kind']==1 for x in self.game.garage.bay(GUEST).shop.frame()['hands']):break
            time.sleep(.1)
        self.assertEqual(g(op='order',id='rim.fl')[0],200);self.assertEqual(g(op='leave')[0],200)
        for more in (dict(steps=[dict(do='wait',seconds=1)]),dict(go_on=True)):self.assertEqual(g(op='hands',**more)[0],403)
        self.assertEqual(self.guest(c,'/garage',dict(op='hands',owner=HOST,see=None))[0],403)
    def test_a_list_of_steps_opens_nothing_else(self):
        """A request with `ops` is a list of work on the car. Another `op` beside it goes through the same check as alone."""
        self.on();c=self.join();g=lambda **d:self.guest(c,'/garage',dict(owner=GUEST,**d))
        self.assertEqual(g(ops=[dict(op='turn',id='rim.fl.s1',tool='gun',turns=-1.)])[0],200)
        for op in ('grant','revoke','wait','shell',5,['grant']):self.assertIn(g(op=op,ops=[])[0],(400,403),op)
        self.assertEqual(g(op='learn',what='files',ops=[])[0],403);self.assertFalse(self.game.garage.keys())
    def test_drives_belong_to_their_driver(self):
        """The host and a guest raced together, and both have a drive in their garage. Neither can read or change the other's, unless both agree to lay them side by side."""
        import compare,learn
        kept=json.loads((learn.HERE/'examples.json').read_text(encoding='utf-8'));garage=self.game.garage;port=self.game.server_port;line=dict(first=100,**{k:[100]*300 for k in compare.FIELDS})
        def drove(owner,which,id,who):
            s=json.loads(json.dumps(kept[which]));garage.driven(owner,dict(kind='race',weather='Dry',places=[],story=dict(s,id=id,lap=line,race='race-1',who=who,wrecked=False)))
        self.on();a,b=self.join(),self.join();learn_=lambda c,owner,**d:self.guest(c,'/garage',dict(op='learn',owner=owner,**d));home=lambda **d:self.ask(port,'POST','/garage',dict(op='learn',owner=HOST,**d))
        self.assertEqual(home(what='drive')[0],200);self.assertEqual(learn_(a,GUEST,what='drive')[1]['review'],None)
        drove(HOST,'hasty','host-secret','Anna');drove(GUEST,'calm','bea-drive','Bea')
        files=lambda:{f.name:f.read_bytes() for f in garage.home.iterdir() if f.name.startswith(garage.file(HOST).stem)};was=files();self.assertGreaterEqual(len(was),2)
        # In the name of the host, with every page and with the ways around it: nothing, neither for this guest nor for one who has no garage yet.
        for c in (a,b):
            for d in ({'op':'lastdrive'},{'op':'learn','what':'drive'},*({'op':'learn','what':w,'moment':0,'change':'slower','with':'host-secret','yes':True,'id':'rim.fl','trial':'speed','own':True} for w in lan.LEARN)):
                for more in ({},{'ops':[]}):self.assertEqual(self.guest(c,'/garage',dict(d,owner=HOST,**more))[0],403,(d,more))
        self.assertEqual(self.guest(b,'/garage',dict(op='learn',owner=GUEST,what='drive'))[0],403)                 # nor another guest's
        # Under their own name they see their own drive, and of the host only the name and that he has not agreed.
        status,mine,_=learn_(a,GUEST,what='drive');self.assertEqual(status,200);self.assertEqual(mine['review']['id'],'bea-drive');self.assertNotIn('host-secret',json.dumps(mine));self.assertEqual(mine['others'],dict(mine=False,others=[dict(k=0,who='Anna',yes=False)]))
        self.assertNotIn('host-secret',json.dumps(self.guest(a,'/garage',dict(op='lastdrive',owner=GUEST))[1]))
        beside=lambda with_:learn_(a,GUEST,what='beside',**{'with':with_})[0]
        for with_ in ('host-secret',0,True,-1,None,[0]):self.assertGreaterEqual(beside(with_),400,with_)
        self.assertEqual(learn_(a,GUEST,what='agree',yes=True)[1]['others']['others'][0]['yes'],False);self.assertGreaterEqual(beside(0),400)      # one yes is not enough
        self.assertEqual(files(),was)
        self.assertEqual(home(what='agree',yes=True)[0],200);self.assertEqual(beside(0),200);self.assertGreaterEqual(beside('host-secret'),400)
        self.assertEqual(home(what='agree',yes=False)[0],200);self.assertGreaterEqual(beside(0),400);self.assertEqual(files(),was)                 # and the host can take it back
    def test_races(self):
        self.on();a,b=self.join(),self.join();port=self.game.server_port
        status,mine,_=self.ask(port,'POST','/arena',dict(op='host',owner=HOST,name='Anna',person=True));self.assertEqual(status,200)
        self.assertEqual(self.ask(self.port,'GET','/rooms',cookie=a)[1],dict(rooms=[dict(code=mine['room'],host='Anna')]))
        status,s,_=self.race(a,'join',code=mine['room']);self.assertEqual(status,200,s);self.assertEqual(s['agent'],'')
        key=lambda c,k,op='state',**d:self.guest(c,'/arena',dict(op=op,key=k,**d))
        self.assertEqual(key(a,s['manager'])[0],200);self.assertEqual(key(a,s['manager'],'wheel',steer=0.)[0],200)
        self.assertEqual(key(b,s['manager'])[0],410);self.assertEqual(key(a,mine['manager'])[0],410);self.assertEqual(key(a,mine['manager'],'leave')[0],410)
        self.assertEqual(key(a,s['manager'],'start')[0],400)                                  # only the host of the room
        for op in ('observe','action','garage','frame','other'):self.assertEqual(key(a,s['manager'],op)[0],403,op)
        self.assertEqual(self.race(b,'join',THIRD,code=mine['room'],external=True)[0],403)
        self.assertEqual(self.guest(b,'/arena',dict(op='join',owner=THIRD,code=mine['room']))[0],403)            # the host's language model
        names=[g['name'] for g in self.host('status')[1]['guests']];self.assertEqual(names,['Bea',''])
        for path in ('/network','/drive','/radio','/v1/chat/completions'):self.assertEqual(self.guest(a,path,dict(op='status',key=s['manager']))[0],404,path)
        for path in ('/driver','/v1','/health','/lan.py','/race/../lan.py','/build/r1/../lan.py','/%2e%2e/lan.py'):self.assertEqual(self.ask(self.port,'GET',path,cookie=a)[0],404,path)
    def test_thrown_out(self):
        self.on();a,b=self.join(),self.join();status,s,_=self.race(a,'host');self.assertEqual(status,200,s);self.assertIn(s['room'],self.game.arena.rooms)
        line=http.client.HTTPConnection('127.0.0.1',self.port,timeout=10);self.assertEqual(self.ask(self.port,'GET','/rooms',None,a,line)[0],200)
        who=next(g['id'] for g in self.host('status')[1]['guests'] if g['name']=='Bea');left=self.host('out',id=who)[1]['guests'];self.assertEqual(len(left),1)
        self.assertNotIn(s['room'],self.game.arena.rooms);self.assertEqual(self.guest(a,'/arena',dict(op='state',key=s['manager']))[0],401)
        with self.assertRaises((OSError,http.client.HTTPException)):
            line.auto_open=0;self.ask(self.port,'GET','/rooms',None,a,line)
        self.assertEqual(self.guest(b,'/garage',dict(op='look',owner=THIRD))[0],200);self.host('out',id='nobody')
    def test_old_races_are_left(self):
        self.on();a=self.join();rooms=[self.race(a,'host')[1]['room'] for _ in range(4)];self.assertEqual([r in self.game.arena.rooms for r in rooms],[False,False,True,True])
    def test_one_simulation_at_a_time(self):
        self.on();a=self.join();self.guest(a,'/garage',dict(op='look',owner=GUEST));p=next(iter(self.net.people.values()))
        with p.heavy:self.assertEqual(self.guest(a,'/garage',dict(op='tunnel',owner=GUEST))[0],429)

@unittest.skipUnless(lan.shutil.which('openssl'),'no openssl program')
class Secure(Case):
    secure=True
    def test_certificate(self):
        s=self.on();self.assertTrue(s['secure']);self.assertTrue(s['addresses'][0].startswith('https://'));pem=self.home/'network/door.pem'
        self.assertEqual(pem.stat().st_mode&0o777,0o600);self.assertEqual((self.home/'network').stat().st_mode&0o777,0o700)
        c=ssl.create_default_context(cadata=pem.read_text().split('-----END PRIVATE KEY-----')[1])
        for name in ('anna.local','127.0.0.1'):
            with socket.create_connection(('127.0.0.1',self.port),5) as raw,c.wrap_socket(raw,server_hostname=name) as t:          # both names stand in it
                self.assertEqual(hashlib.sha256(t.getpeercert(True)).hexdigest().upper(),s['fingerprint'].replace(':',''));self.assertIn(t.version(),('TLSv1.2','TLSv1.3'))
        with self.assertRaises(ssl.SSLCertVerificationError),socket.create_connection(('127.0.0.1',self.port),5) as raw:ssl.create_default_context().wrap_socket(raw,server_hostname='anna.local')
        before=pem.read_bytes();self.host('off');self.assertEqual(self.on()['fingerprint'],s['fingerprint']);self.assertEqual(pem.read_bytes(),before)
    def test_game_over_tls_and_a_hint_without(self):
        self.on();own=f'127.0.0.1:{self.port}';c=http.client.HTTPSConnection('127.0.0.1',self.port,timeout=10,context=ssl._create_unverified_context())
        c.request('POST','/pair',json.dumps(dict(code=self.net.code)),{'Origin':'https://'+own});r=c.getresponse();r.read();self.assertEqual(r.status,200);self.assertIn('Secure',r.headers['Set-Cookie'])
        c.request('GET','/circuit',headers={'Cookie':r.headers['Set-Cookie'].split(';')[0]});r=c.getresponse();self.assertEqual(r.status,200);self.assertGreater(len(r.read()),1000);c.close()
        status,_,h=self.ask(self.port,'GET','/');self.assertEqual((status,h['Location']),(301,'https://'+own+'/'))
        with socket.create_connection(('127.0.0.1',self.port),5) as s:s.sendall(b'GET / HTTP/1.1\r\nHost: evil.example\r\n\r\n');s.settimeout(5);self.assertEqual(s.recv(100),b'')
    def test_a_slow_stranger_holds_up_nobody(self):
        self.on()
        with socket.create_connection(('127.0.0.1',self.port),5):
            t=time.monotonic();self.ask(self.port,'GET','/');self.assertLess(time.monotonic()-t,2)

    def test_a_new_address(self):
        self.assertFalse(self.on()['moved']);self.net.find=lambda:['192.168.7.7'];self.assertTrue(self.host('status')[1]['moved'])

@unittest.skipUnless(lan.shutil.which('node'),'no Node.js')
class Picture(unittest.TestCase):
    """race/qr.js, read back by the rules of ISO 18004: mask, code words, their correction, and the text."""
    def test_codes(self):
        texts=['A','https://annas-macbook-pro.local:8082/#K7P4QXWM','https://192.168.178.123:8082/#23456789','x'*100,'ä'*75,'y'*213]
        code="import {readFileSync} from 'fs';const {qr}=await import('data:text/javascript,'+encodeURIComponent(readFileSync(process.argv[1],'utf8')));console.log(JSON.stringify(JSON.parse(process.argv[2]).map(t=>qr(t).map(r=>r.map(Number)))))"
        out=lan.subprocess.run(['node','--input-type=module','-e',code,str(Path(lan.__file__).parent/'race/qr.js'),json.dumps(texts)],capture_output=True,text=True,check=True).stdout
        for text,m in zip(texts,json.loads(out)):self.assertEqual(self.read(m),text)
    def read(self,m):
        n=len(m);v=(n-17)//4;mask=[lambda x,y:(x+y)%2,lambda x,y:y%2,lambda x,y:x%3,lambda x,y:(x+y)%3,lambda x,y:(x//3+y//2)%2,lambda x,y:x*y%2+x*y%3,lambda x,y:(x*y%2+x*y%3)%2,lambda x,y:((x+y)%2+x*y%3)%2]
        a=[m[i][8] for i in (0,1,2,3,4,5,7,8)]+[m[8][i] for i in (7,5,4,3,2,1,0)];b=[m[8][n-1-i] for i in range(8)]+[m[n-7+i][8] for i in range(7)];self.assertEqual(a,b)
        form=sum(x<<i for i,x in enumerate(a))^0x5412;r=form
        for i in range(14,9,-1):r^=0x537<<(i-10) if r>>i&1 else 0
        self.assertEqual(r,0);self.assertEqual(form>>13,0)                    # sound, and level M
        step=0 if v==1 else -(-(n-13)//(2*(v//7+2)-2))*2;at=[6]+sorted(n-7-step*i for i in range(v//7+1)) if v>1 else []
        fixed=lambda x,y:x==6 or y==6 or x<9 and y<9 or x>n-9 and y<9 or x<9 and y>n-9 or v>6 and (x<6 and y>n-12 or y<6 and x>n-12) or any(abs(x-c)<3 and abs(y-d)<3 for c in at for d in at if (c,d) not in ((6,6),(6,n-7),(n-7,6)))
        for cx,cy in ((3,3),(n-4,3),(3,n-4)):self.assertEqual([m[cy][cx+i] for i in range(-3,4)],[1,0,1,1,1,0,1])
        bits=[];up=True
        for right in [x for x in range(n-1,6,-2)]+[5,3,1]:
            for y in range(n-1,-1,-1) if up else range(n):bits+=[m[y][x]^(mask[form>>10&7](x,y)==0) for x in (right,right-1) if not fixed(x,y)]
            up=not up
        words=[int(''.join(map(str,bits[i:i+8])),2) for i in range(0,len(bits)//8*8,8)]
        blocks,per=[(1,10),(1,16),(1,26),(2,18),(2,24),(4,16),(4,18),(4,22),(5,22),(5,26)][v-1];data=len(words)-blocks*per;short=blocks-data%blocks;size=data//blocks
        rows=[[] for _ in range(blocks)];k=0
        for i in range(size+1):
            for j in range(blocks):
                if i<size or j>=short:rows[j].append(words[k]);k+=1
        for i in range(per):
            for j in range(blocks):rows[j].append(words[k]);k+=1
        exp=[1]
        for _ in range(254):exp.append(exp[-1]*2^(0x11d if exp[-1]>127 else 0))
        log={x:i for i,x in enumerate(exp)}
        for row in rows:
            for s in range(per):                                             # a sound block is zero at each root of the generator
                z=0
                for w in row:z=(exp[(log[z]+s)%255] if z else 0)^w
                self.assertEqual(z,0)
        stream=''.join(f'{w:08b}' for row in rows for w in row[:-per]);self.assertEqual(stream[:4],'0100');c=8 if v<10 else 16;count=int(stream[4:4+c],2)
        return bytes(int(stream[4+c+8*i:12+c+8*i],2) for i in range(count)).decode()

class Mac(unittest.TestCase):
    def test_name(self):
        run=lambda out:mock.patch.object(lan.subprocess,'run',return_value=SimpleNamespace(stdout=out))
        with mock.patch.object(lan.sys,'platform','darwin'):
            with run('Annas-MacBook\n'):self.assertEqual(lan.local_name(),'annas-macbook.local')
            for odd in ('','a b\n','x\r\nEvil: 1','x'*64):
                with run(odd):self.assertIsNone(lan.local_name())

if __name__=='__main__':unittest.main()
