"""A drive that its page left: the damage reaches the garage once, before the work that follows, and never on top of it."""
import threading,time,unittest
from test_lan import Case,HOST,GUEST

TYRE='tyre.fl'
class Left(Case):
    def setUp(self):
        super().setUp();self.arena=self.game.arena;self.arena.realtime=True;self.on();self.cookie=self.join()
    def garage(self,op,owner=HOST,**d):
        status,out,_=self.ask(self.game.server_port,'POST','/garage',dict(op=op,owner=owner,**d));self.assertEqual(status,200,out);return out
    def worn(self,owner=HOST):
        return self.arena.garage.car(owner).worn[TYRE]
    def seen(self,owner=HOST):
        """What the page finds when the garage opens."""
        self.garage('state',owner);return self.worn(owner)
    def mend(self,ask):
        """Nobody mends by a button. The quickest work that ends with a sound car: another one is ordered, and the hands wait for the van."""
        ask('order',id='car');ask('hands',step={'do':'wait','for':'delivery'})
        end=time.monotonic()+60
        while ask('hands',see=None,boxed=-1)['hands'].get('van'):self.assertLess(time.monotonic(),end,'the van does not come');time.sleep(.1)
        ask('hands',see=None,boxed=-1);return ask('state')
    def race(self,op,key=None,**d):
        status,out,_=self.ask(self.game.server_port,'POST','/arena',dict(op=op,key=key,**d));self.assertEqual(status,200,out);return out
    def start(self,op='practice',**d):
        s=self.race(op,owner=HOST,name='Host',person=True,**d);return s['manager'],self.arena.session(dict(key=s['manager']))[1]
    def until(self,true,seconds=180,keep=()):
        end=time.monotonic()+seconds
        while not true():
            self.assertLess(time.monotonic(),end,'it did not happen in time')
            for speak in keep:speak()
            time.sleep(.05)
    def drive(self,a,room,keep):
        """Until the race runs; then the tyre is spoilt, as an accident would do it."""
        self.until(lambda:room.run=='racing' and room.t>.2,keep=[keep])
        with room.lock:a.assembly.worn[TYRE]=.6;a.hand_over()
    def alone(self,**d):
        key,a=self.start(**d);room=self.arena.session(dict(key=key))[0];self.drive(a,room,lambda:self.race('state',key));return key,a,room
    def expire(self,room):
        """The minute is over: what is still out comes back now."""
        live=room.live
        with live.condition:
            for k in live.presence:live.presence[k]-=live.grace
        self.until(lambda:live.stopping,10)

    def test_a_look_into_the_garage_shows_the_damage_at_once(self):
        key,a,room=self.alone();self.assertLess(self.worn(),.1);start=time.monotonic()
        worn=self.seen();self.assertGreaterEqual(worn,.6);self.assertLess(time.monotonic()-start,8)
        self.assertTrue(a.settled);self.assertEqual(self.seen(),worn)                                    # once
        self.assertEqual(self.ask(self.game.server_port,'POST','/arena',dict(op='state',key=key))[0],410)
    def test_a_repair_within_the_minute_stays(self):
        key,a,room=self.alone();self.assertGreaterEqual(self.seen(),.6);self.mend(self.garage);self.assertLess(self.worn(),.1)     # the damage was there to be repaired
        time.sleep(1.5);self.assertLess(self.worn(),.1);self.assertTrue(room.live.stopping)
    def test_the_next_race_starts_with_the_damage(self):
        self.alone(alone=True);key,b=self.start();self.assertGreaterEqual(b.assembly.worn[TYRE],.6)
    def test_a_page_that_is_still_there_keeps_its_drive(self):
        key,a,room=self.alone();stop=threading.Event();faults=[]
        def page():
            while not stop.wait(.1):
                try:self.race('state',key)
                except BaseException as e:faults.append(e);return
        t=threading.Thread(target=page);t.start()
        try:
            start=time.monotonic();self.garage('state');self.assertLess(time.monotonic()-start,2);time.sleep(3);self.garage('state')
            self.assertFalse(a.settled)
            # Garage work beside a running drive makes a newer car, whatever it is. The drive does not overwrite it.
            self.mend(self.garage)
        finally:stop.set();t.join()
        self.assertFalse(faults);self.race('leave',key);self.assertTrue(a.settled);self.assertLess(self.worn(),.1)
        self.assertIn('newer build',' '.join(a.events))
    def test_a_measurement_beside_the_drive_costs_nothing(self):
        key,a,room=self.alone();garage=self.arena.garage
        with garage.lock:garage.save(HOST,garage.car(HOST),newer=False)
        self.race('leave',key);self.assertGreaterEqual(self.worn(),.6)
    def test_the_look_of_a_page_that_comes_back_does_not_end_its_drive(self):
        key,a,room=self.alone();time.sleep(2.7);self.garage('look');self.assertFalse(a.settled);self.assertEqual(self.race('state',key)['state'],'racing')
    def test_an_agent_may_think(self):
        s=self.race('practice',owner=HOST,name='Host',external=True);room,a,_=self.arena.session(dict(key=s['manager']))
        self.until(lambda:room.run=='racing',keep=[lambda:self.race('state',s['manager'])]);time.sleep(2.7);self.garage('state');self.assertFalse(a.settled)

class Two(Left):
    """The same with a guest in the room, who goes on driving."""
    def guests(self,op,**d):
        status,out,_=self.guest(self.cookie,'/arena',dict(op=op,**d));self.assertEqual(status,200,out);return out
    def alone(self,**d):
        key,a=self.start('host');room=self.arena.session(dict(key=key))[0]
        g=self.guests('join',code=room.code,owner=GUEST,name='Guest',person=True)['manager'];self.other=next(c for c in room.cars if c.owner==GUEST)
        self.speak=lambda:self.guests('state',key=g);both=lambda:(self.race('state',key),self.speak())
        self.race('start',key);self.drive(a,room,both);return key,a,room
    def goes_on(self,room):
        self.assertFalse(room.live.stopping);t=room.t;self.until(lambda:room.t>t+.5,20,[self.speak]);self.assertIsNone(self.other.finish);self.assertFalse(self.other.settled)
    def test_a_look_into_the_garage_shows_the_damage_at_once(self):
        key,a,room=self.alone();worn=self.seen();self.assertGreaterEqual(worn,.6);self.goes_on(room);self.assertEqual(self.seen(),worn)
    def test_a_repair_within_the_minute_stays(self):
        key,a,room=self.alone();self.mend(self.garage);self.assertLess(self.worn(),.1);self.goes_on(room)
        with room.live.condition:self.assertNotIn(a.id,room.live.presence)
        self.assertLess(self.worn(),.1)
    def test_the_other_way_round(self):
        """The guest leaves and repairs; the host drives on."""
        key,a,room=self.alone()
        with room.lock:self.other.assembly.worn[TYRE]=.6;self.other.hand_over()
        def guest(op,**d):
            status,out,_=self.guest(self.cookie,'/garage',dict(op=op,owner=GUEST,**d));self.assertEqual(status,200,out);return out
        guest('state');self.assertGreaterEqual(self.worn(GUEST),.6)
        self.mend(guest);self.assertLess(self.worn(GUEST),.1)
        self.assertLess(self.worn(HOST),.1)

if __name__=='__main__':unittest.main()
