"""Two mechanics (engine/two.hpp): the second one comes for what one body cannot do, takes the other end, and goes out of the way again. Whoever leads, it works."""
import unittest
import bay,jobs
from assembly import Assembly,PARTS
from mechanic import PART
BIG,SMALL=(1.82,80),(1.68,58)
class Pair(unittest.TestCase):
    def garage(self,lead,helps):
        car=Assembly();b=bay.Bay(car);s=b.shop;s.works(*lead)
        if helps:s.helper(*helps)
        self.fell=[];self.came=set();step=s.step
        def watched(dt):
            step(dt);h=s.him()
            if h:self.came|={s.part_of(x['i']) for x in h['hands'] if x['kind']==PART}
        s.step=watched;return car,b,s
    def planner(self,car,s):
        self.said=[]
        def do(x):
            if x['do']=='order':s.deliver(x['id'],None,car);return dict(ok=True)
            try:r=s.perform(x,car);s.write(car)
            except ValueError as e:return dict(ok=False,said=str(e),note='refused')
            if s.fell is not None:self.fell.append((s.part_of(s.fell),x));s.fell=None
            return r
        return jobs.Planner(s,lambda:car,do,self.said.append,jobs.experience())
    def clean(self,car):
        i=car.inspect();self.assertTrue(i['ready'],self.said);self.assertEqual((car.harm,i['problems'],[n for n in PARTS if not car.on[n]]),({},[],[]),self.said)
    def home(self,s):
        h=s.him();self.assertEqual([x['kind'] for x in h['hands']],[0,0])
    def test_two_renew_a_door_whoever_leads(self):
        """Too heavy for one hand while the other turns the last screw: the other one holds it. One alone leaves it on."""
        two=[i for i in jobs.experience()['renews with two']];self.assertTrue(two)
        for lead,helps in ((BIG,SMALL),(SMALL,BIG)):
            car,b,s=self.garage(lead,helps);car.harm[two[0]]=dict(kind='cracked',amount=.05);p=self.planner(car,s)
            self.assertTrue(p.repair(),self.said);self.clean(car);self.assertIn(two[0],self.came);self.home(s)
    def test_a_broad_panel_is_laid_down_and_not_dropped(self):
        """Both edges of it in the hands, the arms of one person end before the floor."""
        for lead,helps in ((BIG,SMALL),(SMALL,BIG)):
            car,b,s=self.garage(lead,helps);s.deliver('windscreen',None,car);self.planner(car,s);s.perform({'do':'wait','for':'delivery'},car)
            for where in ('mat','back','floor','mat2'):
                for x in (dict(do='take',what='windscreen',new=True),dict(do='put',what='windscreen',where=where,new=True)):r=s.perform(x,car);self.assertTrue(r['ok'],(x,r))
                self.assertIsNone(s.fell,where)
            self.assertIn('windscreen',self.came)
    def test_they_get_it_out_from_between_other_goods(self):
        """Three big panels in one corner: what is carried over them is lifted higher, and what was put there comes out again."""
        l=('rear_clam','front_clam','windscreen')
        for lead,helps in ((BIG,SMALL),(SMALL,BIG)):
            car,b,s=self.garage(lead,helps);self.planner(car,s)
            for i in l:s.deliver(i,None,car)
            while s.van:s.perform({'do':'wait','for':'delivery'},car)
            for x in [*(x for i in l for x in (dict(do='take',what=i,new=True),dict(do='put',what=i,where='scrap',new=True))),*(x for i in l for x in (dict(do='take',what=i,new=True),dict(do='put',what=i,where='back' if i!='windscreen' else 'mat2',new=True)))]:
                r=s.perform(x,car);self.assertTrue(r['ok'],(lead,x,r));self.assertIsNone(s.fell,(lead,x))
    def test_who_is_left_with_it_lays_it_down(self):
        """Stopped just when only the second one holds it: the next step neither fails nor breaks the engine."""
        for lead,helps in ((BIG,SMALL),(SMALL,BIG)):
            for then in (dict(do='put',what='windscreen',where='back',new=True),dict(do='look',at='tub')):
                car,b,s=self.garage(lead,helps);s.deliver('windscreen',None,car);self.planner(car,s);s.perform({'do':'wait','for':'delivery'},car);old=s.step;seen=[]
                def step(dt):
                    old(dt);mine=[h['kind'] for h in s.frame()['hands']];his=[h['kind'] for h in s.him()['hands']]
                    if not seen and PART in his and PART not in mine:seen.append(1);raise KeyboardInterrupt
                s.step=step;s.perform(dict(do='take',what='windscreen',new=True),car)
                for where in ('mat','mat2','floor','back'):
                    try:s.perform(dict(do='put',what='windscreen',where=where,new=True),car)
                    except KeyboardInterrupt:s.stop();break
                    s.perform(dict(do='take',what='windscreen',new=True),car)
                self.assertTrue(seen);r=s.perform(then,car);self.assertTrue(r['ok'],(lead,then,r))
                for _ in range(1800):s.step(1/30)
                self.home(s);self.assertIn('windscreen',[i for i,_,_ in s.lying()])
    def test_a_crooked_screw_goes_out_again(self):
        """It turned hard before its head was down: some of the torque would stay in the thread. He feels that and begins anew."""
        car,b,s=self.garage(BIG,SMALL);p=self.planner(car,s);seen=[];l=iter([True,True,False]);old=p.do
        def do(*x):seen.extend(q['until'] for q in x if q.get('until') in ('out','snug'));return True
        p.do=do;p.sits=lambda f:True;s.dragged=lambda:next(l);p.note='';self.assertTrue(p.thread('gurney.s1'));self.assertEqual(seen,['snug','out','snug','out','snug'])
    def test_he_does_not_come_for_what_one_can_do(self):
        car,b,s=self.garage(BIG,SMALL);h=s.him()['body'][:2];p=self.planner(car,s);self.assertTrue(p.change(['mirror.l'],True),self.said);self.clean(car);self.assertEqual(self.came,set());self.assertEqual(s.him()['body'][:2],h)
    def test_one_switch_brings_the_second_one(self):
        """Off until he is drawn: then one person of the old size works, and the picture is as long as before."""
        self.assertFalse(bay.TWO);s=bay.Bay(Assembly()).shop;self.assertFalse(s.two);self.assertIsNone(s.him())
        try:
            bay.TWO=True;s=bay.Bay(Assembly()).shop;self.assertTrue(s.two);self.assertAlmostEqual(s.frame()['tall'],bay.PEOPLE[0][0]);self.assertAlmostEqual(s.him()['tall'],bay.PEOPLE[1][0])
        finally:bay.TWO=False
    def test_the_pictures_hold_whoever_helps(self):
        """What there was of a picture stays where it was, so old recordings can be shown; the second one comes after it."""
        car,b,s=self.garage(BIG,None);s.frame();one=bay.line(s);self.assertEqual((s.him(),s.second()),(None,[]));s.helper(*SMALL);s.frame();two=bay.line(s);self.assertEqual(two[:len(one)],one);self.assertEqual(len(two)-len(one),65)
        self.assertAlmostEqual(two[len(one)+7],SMALL[0]);self.assertGreater(s.lifts(),40)
if __name__=='__main__':unittest.main()
