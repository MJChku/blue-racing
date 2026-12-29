"""The ageing of the owner's car in C++ (game/room/ageing.cpp) against Wear.age() of wear.py: the same drive twice, and every part must have aged alike to the last bit."""
import random,unittest
import arena
from wear import Wear

def drive(native,seconds,worn=0.,weather='Dry'):
    """Everything that a drive leaves in the assembly, and how often each of the two let the parts age."""
    count=dict(python=0,native=0);age,lend,take=Wear.age,Wear.lend_ages,Wear.take_ages
    def counted(self,*a,**k):count['python']+=1;return age(self,*a,**k)
    def taken(self,c):
        r=take(self,c);count['native']+=r is not None;return r
    Wear.age,Wear.take_ages=counted,taken
    if not native:Wear.lend_ages=lambda *_:None
    try:
        random.seed(4);room=arena.Room(True,None,weather);room.log=lambda *_:None;c=arena.Car('me',2,owner='local')
        if worn:
            r=random.Random(7)
            for i in c.assembly.worn:c.assembly.worn[i]=r.uniform(0,worn)
            c.assembly.aged.update(coolant=.3,metal=4.,flat=.1,**{'tyre.fl':.2});c.assembly.km=812.;c.build()
        c.study();c.driver.seed=0.;room.cars.append(c);room.place(c);room.run='racing';trail=[]
        while room.t<seconds:
            room.step()
            if len(trail)<4000:trail.append((c.s,c.y,c.v))
        a=c.assembly;return dict(save=a.save(),worn=dict(a.worn),aged=dict(a.aged),km=(a.km,a.hours),ran=a.ran,sum=list(c.aged_sum),at=c.aged_at,unsaid=list(c.unsaid),told=c.told_at,spec=c.spec.tolist(),trail=trail),count
    finally:Wear.age,Wear.lend_ages,Wear.take_ages=age,lend,take

class Ageing(unittest.TestCase):
    def same(self,*how):
        a,n=drive(True,*how);b,m=drive(False,*how)
        for k in b:self.assertEqual(a[k],b[k],k)
        return n,m
    def test_a_new_car(self):
        n,m=self.same(47.);self.assertGreater(n['native'],0);self.assertLess(n['python'],m['python']/2)
    def test_an_old_car(self):self.same(66.,.62)
    def test_in_the_rain(self):self.same(31.,.3,'Rain')
if __name__=='__main__':unittest.main()
