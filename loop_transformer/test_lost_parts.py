"""A car that loses parts on the road: the engine hears in the same tick what the car is like without them, and the race can be repeated."""
import random,unittest
import numpy as np
import again,arena
from engine import SPEC
from parts.tables import SCREWS

def grid(prepare):
    random.seed(4);room=arena.Room(True,None);room.log=lambda *_:None;c=arena.Car('me',2,owner='local');prepare(c.assembly);c.build();c.study();c.driver.seed=0.;room.cars.append(c);room.place(c);room.run='racing';return room,c
def loose(a):
    for i,v in a.screws.items():
        if SCREWS[i]['part'].startswith('wing'):v[0]*=.02;v[1]*=.001;v[2]*=.001
def drive(seconds=9.):
    """The way of a car whose wing falls off after some seconds, the specifications that the engine got, and when the wing had gone."""
    room,c=grid(loose);way=[];specs=[];now=c.spec;gone=None
    while room.t<seconds:
        room.step();way.append((c.s,c.y,c.v,c.gas));new=c.spec
        if not np.array_equal(new,now):now=new;specs.append((round(room.t,3),now))
        if gone is None and not c.assembly.on['wing']:gone=round(room.t,3)
    return way,specs,gone,c
class Lost(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.way,cls.specs,cls.gone,cls.car=drive()
    def test_the_engine_hears_of_it_in_the_same_tick(self):
        self.assertIsNotNone(self.gone);at=dict(self.specs);self.assertIn(self.gone,at);self.assertFalse(self.car.assembly.on['wing'])
        new=self.car.assembly.spec();self.assertTrue(np.allclose(arena.pack(new)[SPEC['mass']],self.car.spec[SPEC['mass']],rtol=.02))
    def test_the_same_race_again(self):
        way,specs,gone,_=drive();self.assertEqual((way,gone),(self.way,self.gone));self.assertEqual([t for t,_ in specs],[t for t,_ in self.specs])
        for (_,a),(_,b) in zip(specs,self.specs):np.testing.assert_array_equal(a,b)
    def test_whoever_asks_changes_nothing(self):
        """Python reads the parts out of C++ in every tick, or never."""
        room,c=grid(loose);way=[]
        while room.t<9:room.step();way.append((c.s,c.y,c.v,c.gas))
        self.assertEqual(way,self.way);a,b=c.assembly,self.car.assembly;self.assertEqual(a.save(),b.save())
    def test_a_copy_leaves_the_car_alone(self):
        car=self.car.assembly;before=car.save();copy=arena.Assembly(car.save());copy.tear('diffuser');copy.spec();self.assertEqual(self.car.assembly.save(),before);self.assertTrue(car.on['diffuser'])
    def test_a_bearing_that_fails_lets_go_at_once(self):
        """Its joint gets the play and the hold of the ruin in the tick in which it is heard of, and the specification too."""
        room,c=grid(lambda a:a.worn.update({'bearing.fl':.99995}));w=again.tape(room)
        while room.t<4:room.step()
        w.keep(c)
        while room.t<8 and not any('bearing' in x for x in c.events):room.step()
        at=room.t;self.assertAlmostEqual(at,5.,delta=.06);self.assertIn('bearing.fl',c.assembly.harm);room.step()            # what it was told since its last step is on the tape before the next one
        *_,before,now=again.Kept(w,c,room.t-1,room.t).steps
        told=[x for x in now if x[0]=='car_seat' and x[1][1]==arena.spot('hub.0')];self.assertEqual(len(told),1);self.assertGreater(told[0][1][2][0],0.)
        self.assertIn('car_adjust',[x[0] for x in now]);self.assertNotIn('car_adjust',[x[0] for x in before])
if __name__=='__main__':unittest.main()
