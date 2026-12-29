"""A car that loses parts on the road: its new specification is worked out beside the race (Room.work_out) and must not depend on how long that takes."""
import random,time,unittest
from unittest.mock import patch
import numpy as np
import arena,engine
from parts.tables import SCREWS

def drive(slow=0.,plain=False,seconds=9.):
    """The way of a car whose wing falls off after some seconds, and the specifications that the engine got."""
    random.seed(4);room=arena.Room(True,None);room.log=lambda *_:None;c=arena.Car('me',2,owner='local')
    for i,v in c.assembly.screws.items():
        if SCREWS[i]['part'].startswith('wing'):v[0]*=.02;v[1]*=.001;v[2]*=.001
    c.build();c.study();c.driver.seed=0.;room.cars.append(c);room.place(c);room.run='racing';way=[];specs=[];submit,now=arena._bench.submit,c.spec
    def late(f):
        def g():time.sleep(slow);return f()
        return submit(g)
    with patch.object(arena._bench,'submit',late),patch.object(engine.World,'car_prepared',(lambda *_:None) if plain else engine.World.car_prepared):
        while room.t<seconds:
            room.step();way.append((c.s,c.y,c.v,c.gas))
            if c.spec is not now:now=c.spec;specs.append((round(room.t,3),now.copy()))
    return way,specs,c
class Lost(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.way,cls.specs,cls.car=drive()
    def same(self,other):
        way,specs,_=other;self.assertEqual(way,self.way);self.assertEqual([t for t,_ in specs],[t for t,_ in self.specs])
        for (_,a),(_,b) in zip(specs,self.specs):np.testing.assert_array_equal(a,b)
    def test_the_engine_hears_of_it(self):self.assertGreater(len(self.specs),0);self.assertFalse(self.car.assembly.on['wing'])
    def test_a_slow_computer_drives_the_same_race(self):self.same(drive(slow=.3))
    def test_prepared_is_the_same_as_built_in_place(self):self.same(drive(plain=True))
    def test_the_copy_leaves_the_car_alone(self):
        car=self.car.assembly;before=car.save();copy=car.frozen();copy.tear('diffuser');copy.spec();self.assertEqual(car.save(),before);self.assertTrue(car.on['diffuser'])
    def test_a_part_that_fails_lets_go_at_once(self):
        """Only what the car is like without it comes later: the joint of a collapsed bearing changes in the tick in which it is heard of, also while another specification is on its way."""
        for busy in (False,True):
            random.seed(4);room=arena.Room(True,None);room.log=lambda *_:None;c=arena.Car('me',2,owner='local');a=c.assembly;a.worn['bearing.fl']=.99995
            c.build();c.study();c.driver.seed=0.;room.cars.append(c);room.place(c);room.run='racing';told=[]
            real=engine.World.car_seat;adjust=engine.World.car_adjust
            with patch.object(engine.World,'car_seat',lambda w,i,j,s:(told.append(('joint',round(room.t,3),j,s[0])),real(w,i,j,s))[1]),patch.object(engine.World,'car_adjust',lambda w,i,s:(told.append(('spec',round(room.t,3))),adjust(w,i,s))[1]):
                while room.t<8 and sum(x[0]=='spec' for x in told)<1+busy:
                    if busy and c.pending is None and 4.8<room.t<5:room.work_out(c,c.assembly.frozen())
                    room.step()
            joint=[x for x in told if x[0]=='joint' and x[2]==arena.spot('hub.0')];ended=next(k for k in c.events if 'bearing' in k);self.assertTrue(ended)
            self.assertAlmostEqual(joint[0][1],5.,delta=.06);self.assertGreater(joint[0][3],0.);self.assertEqual(told[-1][0],'spec');self.assertGreater(told[-1][1],joint[0][1]+.3);self.assertLess(told[-1][1],joint[0][1]+(.9 if busy else .5))
if __name__=='__main__':unittest.main()
