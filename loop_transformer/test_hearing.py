"""What the driver hears of loose things: from where, how loud, never which part."""
import re,tempfile,unittest
from pathlib import Path
import numpy as np
import assembly as A,hearing
from hearing import EAR,Ears,loud,place
NAMES={p['name'].lower() for p in A.PARTS.values()}
def drive(loose,seconds):
    """The words after a drive with these screws in place but hardly tightened."""
    from arena import Room,Journal;from drivelog import Log
    car=A.Assembly()
    for i in loose:car.screws[i][:]=A.seated(A.SCREWS[i],.02*A.CLAMP[i])
    car.cache=None
    with tempfile.TemporaryDirectory() as t:
        room=Room(True,Journal(Path(t)/'t.db'),'Dry');a=room.join('T','a'*40,False,assembly=car);room.place(a);room.laps=2;room.run='racing';log=Log(a)
        while room.t<seconds and not a.wrecked:room.step();log.step(a,room.t)
        return log.ears.words()
class Hearing(unittest.TestCase):
    def test_places(self):
        self.assertEqual(place([.8,.3,1.4]),'front left');self.assertEqual(place([-.8,.3,-1.4]),'rear right');self.assertEqual(place(EAR+[0,-.3,.1]).split()[-1] in ('left','right','by'),True)
    def test_the_noise_of_the_car_covers_a_blow(self):
        row=[.8,.3,1.4,.05,8.,2.];still,fast=(float(loud([row],v,n,g)[0]) for v,n,g in ((8.,30.,.0),(70.,130.,1.)));self.assertGreater(still,fast+20)
        near=float(loud([[*EAR[:2]-.1,EAR[2]+.3,.05,8.,2.]],8.,30.,0.)[0]);self.assertGreater(near,still)
        self.assertAlmostEqual(float(loud([[*row[:3],.5,8.,2.]],8.,30.,0.)[0])-still,10,places=3)      # ten times the power is 10 dB
    def test_a_bend_to_the_right_loads_the_left_wheels(self):
        class Car:                                      # what Ears asks of a car
            v,s,brake,gas=30.,100.,0.,.5;ay=8.
            def many(self,n):return [0.]*4
            def one(self,n):return 1200.
            def feel_data(self):return dict(feel=dict(knocks=[[.8,.3,1.4,60.,8.,9.]] if self.ay>0 else []))
        c,e=Car(),Ears()
        for k in range(400):c.ay=8. if k//50%2 else -8.;e.step(c,k*.1)
        l=e.words();self.assertEqual(len(l),1);self.assertIn('front left',l[0]);self.assertIn('right-hand bends',l[0]);self.assertNotIn('left-hand',l[0])
    def test_a_whole_car_makes_no_sound_of_its_own(self):self.assertEqual(drive([],25.),[])
    def test_loose_wheel_nuts_are_heard_from_their_corner(self):
        l=drive([f'rim.fl.s{k}' for k in (1,2,3,4,5)],40.);self.assertTrue(l);self.assertIn('front left',l[0])
        for w in l:self.assertFalse([n for n in NAMES if re.search(rf'\b{re.escape(n)}\b',w.lower())],w)
if __name__=='__main__':unittest.main()
