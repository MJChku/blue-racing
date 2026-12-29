"""The owner's car ages in the race in C++ (game/room/parts.cpp). A twin in Python that reads the same screws and sums out of the engine must age alike, to the last bit. (What the joints bore can be read only once, and the car itself has done that.)"""
import random,unittest
import arena,pit
from engine import AGEING

def drive(seconds,worn=0.,weather='Dry',twin=True):
    """The car after a drive, its twin, and how often the twin aged."""
    random.seed(4);room=arena.Room(True,None,weather);room.log=lambda *_:None;c=arena.Car('me',2,owner='local')
    if worn:
        r=random.Random(7);a=c.assembly
        for i in a.worn:a.worn[i]=r.uniform(0,worn)
        a.aged.update(coolant=.3,metal=4.,flat=.1,**{'tyre.fl':.2});a.km=812.;c.build()
    c.study();c.driver.seed=0.;room.cars.append(c);room.place(c);room.run='racing';p=arena.Assembly(c.assembly.save());p.become(c.assembly.whole());p.given=p.screw_rows();p.spec();heard=0;last=room.world.car_ageing(c.car);at=room.t;aged=0
    while room.t<seconds:
        room.step()
        if not twin or c.last_wear==heard:continue
        w=room.world;p.take(w,c.car);heard=c.last_wear
        if heard-at>=5:
            now=w.car_ageing(c.car);at=heard;more=now-last;last=now;aged+=1
            if p.age({k:more[x].tolist() for k,x in AGEING.items()}):p.spec()
    return c.assembly,p,aged,room,c

class Ageing(unittest.TestCase):
    def same(self,*how):
        a,p,aged,_,_=drive(*how);self.assertGreater(aged,how[0]//5-2);self.assertGreater(a.km,.5)
        for k in ('worn','aged','km','hours','fitted_at','aside'):self.assertEqual(getattr(a,k),getattr(p,k),k)
        self.assertGreater(sum(a.worn.values()),0)
    def test_a_new_car(self):self.same(47.)
    def test_an_old_car(self):self.same(66.,.62)
    def test_in_the_rain(self):self.same(31.,.3,'Rain')
class Oil(unittest.TestCase):
    def test_the_metal_stays_until_the_oil_is_changed(self):
        """A pit stop for tyres and fuel once lost it."""
        c=drive(11.,.6,twin=False)[-1];before=c.assembly.aged['metal'];self.assertGreater(before,4.)
        done=pit.work(c.assembly,dict(tyres=True,fuel=5),20.,10.)[0];self.assertEqual(done.aged['metal'],before);self.assertNotIn('tyre.fl',done.aged)
        self.assertEqual(arena.Assembly(done.save()).aged['metal'],before)
        done.act(dict(op='service',scope=['engine_oil_type','oil_filter'],limit=0.));self.assertNotIn('metal',done.aged)
    def test_a_stop_in_the_race(self):
        """The same through the crew of the race and back into C++."""
        *_,room,c=drive(11.,.6,twin=False);before=c.assembly.aged['metal'];room.call(c,pit.check(dict(tyres=True,repair=False,fuel=1)));room.world.car_remove(c.car);c.car=room.world.car_add(c.spec,c.box_s,pit.SIDE,0.)
        for j,x in c.joints.items():room.world.car_joint(c.car,j,x)
        room.board(c);c.refresh(room.world);c.stop['state']='in'
        room.service(c,arena.TICK);self.assertEqual(c.stop['state'],'work')
        while c.stop:room.service(c,arena.TICK)
        a=c.assembly
        self.assertNotIn('tyre.fl',a.aged);self.assertGreaterEqual(a.aged['metal'],before)
if __name__=='__main__':unittest.main()
