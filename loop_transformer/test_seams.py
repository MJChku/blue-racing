"""Cross-module race regressions with private garages and production native worlds."""
import hashlib
import json
import sqlite3
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import arena
import bay
import sight


class Seams(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.app=arena.Arena(arena.Journal(self.root/'journal'),arena.Garage(self.root/'garage'))
        self.addCleanup(self.app.shutdown)

    def send(self,op,**data):
        return self.app.request(dict(op=op,**data))

    def test_early_profile_and_base_journal(self):
        owner='b'*40
        # Produced by Assembly.save() at 3d3ac71 after one loose rim fastener.
        historical={'parts':{'tyre.fl':{'wear':.375}},
                    'screws':{'rim.fl.s1':[12.357474550944607,0.,0.,1.]},
                    'adjusters':{'fuel':43}}
        home=self.root/'garage';home.mkdir(exist_ok=True)
        (home/(hashlib.sha256(owner.encode()).hexdigest()[:40]+'.json')).write_text(json.dumps(historical))
        car=self.app.garage.car(owner)
        self.assertEqual(car.save(),historical)
        journal=self.root/'baseline'
        with sqlite3.connect(journal) as db:
            db.execute('CREATE TABLE journal(owner TEXT,race TEXT,kind TEXT,place TEXT,body TEXT,ts INTEGER DEFAULT(unixepoch()))')
            db.execute('CREATE INDEX personal ON journal(owner,race)')
            db.execute('INSERT INTO journal VALUES(?,?,?,?,?,?)',(owner,'old','manager','T13','天気 ☂',42))
        self.assertEqual(arena.Journal(journal).read(owner)[0]['text'],'天気 ☂')

    def test_fuel_meter(self):
        car=arena.Assembly()
        for start,order,expected in [(12.6,.15,.15),(89.9,1.,.1),(12.6,0.,0.)]:
            prepared,_,addition,_,_=arena.pit.work(car,dict(fuel=order),start,0)
            self.assertAlmostEqual(addition,expected)
            self.assertAlmostEqual(prepared.set['fuel'],start+expected)

    def test_flat_spot_follows_its_tyre(self):
        owner='d'*40
        self.app.garage.request(dict(owner=owner,op='adjust',id='map_abs',value=0),crew=('adjust','service','measure'))
        home=self.send('host',owner=owner,external=True)
        room=self.app.rooms[home['room']];car=room.cars[0]
        # Brake the assembled rolling car on a level plate until both front tyres lock.
        room.world=arena.World();car.car=None;room.place(car)
        room.world.car_input(car.car,[0,0,1]);room.world.world_step(2);car.refresh(room.world)
        native=room.world.car_tread_marks(car.car)
        before=car.many('flat_depth')
        self.assertGreater(min(before[:2]),.00002)
        room.close(car);self.app.keep(room)
        parked=arena.Garage(self.root/'garage').car(owner)
        world=arena.World()
        def fitted():
            i=world.car_add(parked.spec())
            return world.car_tread_marks(i)
        self.assertEqual(fitted().tolist(),native.tolist())
        parked.act(dict(op='service',scope=['tyre.fl'],limit=0))
        restored=fitted()
        self.assertFalse(restored[0].any())
        self.assertEqual(restored[1:].tolist(),native[1:].tolist())

    def test_partial_work_order(self):
        owner='a'*40
        garage=self.app.garage
        reply=garage.request(dict(owner=owner,ops=[
            dict(op='adjust',id='fuel',value=43),
            dict(op='service',scope=[],variants={'tyre.fl':'soft'},adjusters={'fuel':'invalid'})]),crew=('adjust','service','measure'))
        self.assertEqual(reply['done'],1)
        self.assertIn('error',reply)
        parked=arena.Garage(self.root/'garage').car(owner)
        self.assertEqual(parked.set['fuel'],43)
        self.assertEqual(parked.variant['tyre.fl'],'medium')

    def test_local_addresses(self):
        from agent_client import local_url
        self.assertEqual(local_url('http://localhost:8081/arena'),'http://127.0.0.1:8081/arena')
        self.assertEqual(local_url('http://[::1]/v1'),'http://[::1]/v1')
        for url in ('http://192.0.2.1','file:///tmp/file','http://name@127.0.0.1'):
            with self.assertRaises(ValueError):local_url(url)

    def test_unicode_and_radio(self):
        name='🏁中é'*25
        home=self.send('host',name=name,external=True)
        self.assertEqual(home['car']['name'],name[:18])
        for message in ('',' \t','\ud800',None):
            with self.assertRaises(ValueError):
                self.send('message',key=home['manager'],message=message)
        self.send('message',key=home['manager'],message='🏁 Équipe 日本語')
        radio=self.send('observe',key=home['agent'])['messages']
        self.assertEqual(radio,[dict(seq=1,text='🏁 Équipe 日本語')])

    def test_damage_account(self):
        host=self.send('host',external=True)
        self.send('join',code=host['room'],external=True)
        room=self.app.rooms[host['room']]
        left,right=room.cars
        left.raw['crush_energy_j'][0]=3000.
        right.raw['crush_energy_j'][1]=9000.
        # One pair event carries a single relative closing speed and impulse.
        with patch.object(room.world,'world_events',return_value=[(left.car,right.car,12.,6000.,*left.one('position'))]):
            room.contacts()
        room.contacts()
        self.assertEqual([sum(x['energy'] for x in c.impacts) for c in room.cars],[3000.,9000.])

    def test_fuel_wear_and_damage_at_wet_stop(self):
        host=self.send('host',external=True,weather='Changing')
        room=self.app.rooms[host['room']];a=room.cars[0]
        room.run='racing';a.saved=a.assembly.save()
        a.raw['wear']=[.30,.20,.10,.05]
        a.s=a.box_s;a.y=arena.pit.SIDE;a.speed=a.v=0.
        room.call(a,arena.pit.check(dict(tyres=True,compound='Wet',fuel=5,repair=False)))
        a.stop['state']='in';room.service(a,arena.TICK)
        a.still=1.;a.fuel=0.;a.before=a.s;a.raw['fuel']=0.;a.wrecked=True
        a.assembly.mark('wing','bent',.33);a.hand_over()
        room.follow(a,arena.TICK)
        self.assertIsNone(a.finish)
        while a.stop:room.service(a,arena.TICK)
        self.assertEqual(a.stops,1)
        self.assertAlmostEqual(a.fuel,5.,places=2)
        self.assertEqual(a.assembly.harm['wing']['kind'],'bent')
        room.close(a);self.app.keep(room)
        saved=arena.Garage(self.root/'garage').car(a.owner)
        for c,used in zip(arena.CORNERS,(.30,.20,.10,.05)):
            self.assertNotEqual(saved.variant['tyre.'+c],'wet')
            self.assertAlmostEqual(saved.worn['tyre.'+c],used,places=6)

    def test_closed_body_hides_internal_joint_from_rivals(self):
        host=self.send('host',external=True)
        other=self.send('join',code=host['room'],external=True)
        room=self.app.rooms[host['room']];a=room.cars[0]
        head=arena.spot('head.0')
        a.lost.append(head);a.engine=.25
        def visible():
            own=self.send('observe',key=host['agent'])['car']
            rivals=self.send('observe',key=other['agent'])['grid']
            rival=next(x for x in rivals if x['id']==a.id)
            self.assertEqual((own['lost'],own['engine_health']),([head],.75))
            return rival
        self.assertNotIn(head,visible()['lost'])
        self.app.run_room(room)
        self.assertNotIn('engine_health',visible())
        self.assertNotIn(head,visible()['lost'])
        def open_body(stamp):
            a.assembly.on['rear_clam']=False;a.hand_over();a.look_revision+=1;a.clock+=1
        room.live.submit(open_body)
        rival=visible()
        self.assertIn(head,rival['lost'])
        self.assertEqual(rival['engine_health'],.75)

    def test_rim_replacement_in_pit(self):
        host=self.send('host',external=True)
        room=self.app.rooms[host['room']];a=room.cars[0]
        a.s=a.box_s;a.y=arena.pit.SIDE;a.speed=0.
        room.call(a,arena.pit.check(dict(tyres=False,repair=False,fuel=0,
                    work=[dict(op='swap',id='rim.rr',variant='cast')])))
        a.stop['state']='in';room.service(a,arena.TICK)
        while a.stop:
            if a.bay['solved']:new=a.bay['parts'],a.bay['links']
            room.service(a,arena.TICK)
        self.assertEqual(a.assembly.variant['rim.rr'],'cast')
        self.assertEqual(new,(1<<15,0))         # nothing but the rim is new to the engine

    def test_seven_departures_one_finish_and_rematch(self):
        host=self.send('host',external=True)
        guests=[self.send('join',code=host['room'],external=True) for _ in range(7)]
        room=self.app.rooms[host['room']]
        self.send('start',key=host['manager'])
        arena.futures.wait(room.preparation)
        self.send('state',key=host['manager'])
        self.app.run_room(room);live=room.live
        def park(stamp):
            for a in room.cars[1:8]:
                room.world.car_remove(a.car)
                a.car=room.world.car_add(a.spec,a.box_s,arena.pit.SIDE,0.)
                for j,x in a.joints.items():room.world.car_joint(a.car,j,x)
                room.board(a);a.refresh(room.world)
                room.call(a,arena.pit.check(dict(tyres=False,repair=False,fuel=1)))
                a.stop['state']='in';room.service(a,arena.TICK)
                self.assertEqual(a.stop['state'],'work')
        live.submit(park)
        for g in guests:self.send('leave',key=g['manager'])
        def finish(stamp):
            # Final service tick for all seven, with the host crossing at the same time.
            for c in room.cars[1:8]:c.stop['left']=arena.TICK
            a=room.cars[0];a.before=arena.LAPS*arena.LENGTH-.3;a.s=a.before+.6
            room.follow(a,arena.TICK)
        live.submit(finish)
        # The crew gets one tick instead of its 5 seconds. Seven cars at once need about 4 s until their engines are worked out, and wait for that in their boxes.
        end=time.monotonic()+30
        while room.run!='finished' and time.monotonic()<end:time.sleep(.01)
        self.assertEqual(room.run,'finished')
        self.assertTrue(all(c.settled and c.stops==1 for c in room.cars[1:8]))
        self.assertTrue(all(c.finish is not None and not c.stop for c in room.cars))
        self.assertEqual(len(list((self.root/'garage').glob('*.json'))),8)
        waiting=self.send('rematch',key=host['manager'])
        self.assertEqual((waiting['room'],waiting['clock'],len(waiting['grid'])),(host['room'],0.,1))
        self.assertNotEqual(waiting['race'],host['race'])
        self.assertEqual(waiting['car']['laps_done'],[])
        with self.assertRaisesRegex(ValueError,'previous race'):
            self.send('action',key=host['agent'],seq=42,race=host['race'],pace=0.)
        self.app.garage.request(dict(owner=host['owner'],op='service',scope='all'),crew=('service',))
        again=self.send('start',key=host['manager'])
        self.assertEqual(len(again['grid']),6)
        self.assertEqual(again['car']['id'],host['car']['id'])

    def test_full_grid_classification(self):
        for crossing in (True,False):
            host=self.send('host',external=True)
            for _ in range(7):self.send('join',code=host['room'],external=True)
            room=self.app.rooms[host['room']]
            room.run='racing';room.t=200.;room.laps=3
            for i,c in enumerate(room.cars):
                if crossing:
                    # All eight cross during the same 25 ms tick, in reverse grid order.
                    c.before=room.laps*arena.LENGTH-(8-i)/10.
                    c.s=c.before+1.
                else:
                    c.fuel=0.;c.speed=0.;c.still=1.;c.before=c.s
                room.follow(c,arena.TICK)
            self.assertTrue(room.finish_if_done())
            self.assertTrue(all(c.settled and c.crossed==crossing for c in room.cars))
            if crossing:
                self.assertEqual(room.order(),room.cars[::-1])
                for i,c in enumerate(room.cars):
                    self.assertAlmostEqual(c.finish,200.-arena.TICK+arena.TICK*(8-i)/10.)
            self.app.keep(room)
            self.assertFalse(room.ended)

    def test_restart_practice(self):
        h=self.send('practice',external=True)
        r=self.app.rooms[h['room']]
        arena.futures.wait(r.preparation);self.send('state',key=h['manager'])
        a=r.cars[0];a.raw['wear'][0]=.125
        new=self.send('restart',key=h['manager'])
        self.assertEqual(new['room'],h['room'])
        self.assertNotEqual(new['race'],h['race'])
        self.assertEqual(len(new['grid']),6)
        self.assertAlmostEqual(new['car']['tyre_life'][0],87.5)

    def test_page_draws_the_physical_road(self):
        import numpy as np
        from circuit import circuit
        from engine import World
        from race_server import course
        d=course();n=len(d['height']);plain=circuit()
        self.assertEqual({k:d[k] for k in plain},plain)   # the fields that scene.js reads stay as they were
        self.assertEqual((len(d['crossfall']),len(d['rise'])),(n,n))
        world=World(arena.TRACK);worst=0.
        for i in range(0,n,23):
            x,z=d['center'][i];tx,tz=np.subtract(d['center'][(i+1)%n],d['center'][i-1]);l=np.hypot(tx,tz);fall=d['crossfall'][i]
            half,lane=d['half'][i],d['lane'][i]
            for y in (-.95*half,-.7*half,-.4*half,0.,.4*half,.7*half,.95*half):   # right is positive; the banked lane begins lip metres inside the low edge
                low=y if fall>0 else -y
                drawn=d['height'][i]+d['rise'][i]+abs(fall)*min(0.,max(-lane,low+half-d['lip']-lane))+.035*(1-(y/half)**2)
                worst=max(worst,abs(drawn-world.world_ground(x-tz/l*y,z+tx/l*y)))
        self.assertLess(worst,.01)

    def meanwhile(self,work,ask,rest=.02,first=20):
        """What `work` gives in its own thread, how often others asked until it was done, and whether one of them waited for it: a good deal longer than the same question takes when nobody works.
        Who waited for the work waited for nearly all of it, on a slow computer too."""
        def wait():at=time.monotonic();ask();time.sleep(rest);return time.monotonic()-at-rest
        alone=max((wait() for _ in range(first)),default=0.);out=[];start=time.monotonic();t=threading.Thread(target=lambda:out.append((work(),time.monotonic()-start)));t.start();time.sleep(.2);waits=[]
        while t.is_alive():waits.append(wait())
        t.join();done,took=out[0];return done,len(waits),max(waits)>alone+.5*took

    def test_nobody_in_the_lobby_waits_for_hands(self):
        """An agent works on its car by hand before the race. Its answer comes when the hands are done, and the others talk and start meanwhile."""
        host=self.app.request(dict(op='host',owner='1'*40,name='Host'),hosted=True);bot=self.send('join',code=host['room'],owner='2'*40,name='Agent',external=True);key=host['manager']
        b=self.app.garage.bay('2'*40);b.seen=time.monotonic()+1e6                                       # somebody watches, so a second of work takes a second
        did,asked,waited=self.meanwhile(lambda:self.send('garage',key=bot['agent'],do=dict(op='hands',steps=[dict(do='wait',seconds=3)])),lambda:self.send('message',key=key,message='Hello'))
        self.assertTrue(did['garage']['did'][0]['ok'],did['garage']);self.assertFalse(did['garage']['working']);self.assertEqual(did['state'],'waiting')
        self.assertGreater(asked,3);self.assertFalse(waited)
        with self.assertRaisesRegex(ValueError,'Garage work is'):self.send('garage',key=bot['agent'],do='all')
        def start():
            if self.send('state',key=key)['state']=='waiting':self.send('start',key=key)
        did,*_=self.meanwhile(lambda:self.send('garage',key=bot['agent'],do=dict(op='hands',steps=[dict(do='wait',seconds=2)])),start,first=0)
        self.assertNotEqual(did['state'],'waiting');self.assertTrue(did['garage']['did'][0]['ok'])
        with self.assertRaisesRegex(ValueError,'closed once the race'):self.send('garage',key=bot['agent'],do=dict(op='hands',go_on=True))

    def test_nobody_waits_for_a_look_at_a_car(self):
        """State, look, inspection, and the whole car for a page that was away: the garage is open to all while the numbers are worked out."""
        garage=self.app.garage;owner='k'*40;free=[]
        def others():
            got=garage.lock.acquire(blocking=False);free.append(got)
            if got:garage.lock.release()
        def watched(f):
            def g(*a,**k):t=threading.Thread(target=others);t.start();t.join();return f(*a,**k)
            return g
        with patch.object(sight.Still,'inspect',watched(sight.Still.inspect)),patch.object(sight.Still,'state',watched(sight.Still.state)):
            for op,n in (('state',2),('look',1),('inspect',1),('since',1)):
                free.clear();out=garage.request(dict(op=op,owner=owner,**({'mark':'old.3'} if op=='since' else {})));self.assertEqual(free,[True]*n,op);self.assertNotIn('still',out)
        self.assertEqual(json.dumps(out['state']),json.dumps(sight.state(garage.car(owner))))
    def test_nobody_waits_while_another_garage_opens(self):
        g=self.app.garage;me='1'*40;look=lambda o:g.request(dict(op='hands',owner=o,see=0,boxed=0));look(me);first=g.bay(me);made=[];real=bay.Bay
        def slow(*a):made.append(1);time.sleep(1.);return real(*a)
        def both():
            l=[threading.Thread(target=look,args=(o*40,)) for o in '2233'];[t.start() for t in l];[t.join() for t in l];return len(made)
        with patch.object(bay,'Bay',slow):n,asked,waited=self.meanwhile(both,lambda:look(me))
        self.assertEqual(n,2)                                                                           # who comes for the same garage waits and gets the same
        self.assertGreater(asked,3);self.assertFalse(waited);self.assertIs(g.bay(me),first);self.assertIsNot(g.bay('2'*40),g.bay('3'*40))

    def test_another_car_comes_once(self):
        """Two pages of one owner that both see the van do not both change the car."""
        g=self.app.garage;o='1'*40;b=g.bay(o);b.shop.deliver_car(0.01);b.shop.step(.1);self.assertTrue(b.shop.car_came);before=g.version(o)
        g.exchange(o,b);g.exchange(o,b);self.assertEqual(g.version(o),before+1);self.assertIsNot(g.bay(o),b)


if __name__=='__main__':
    unittest.main()
