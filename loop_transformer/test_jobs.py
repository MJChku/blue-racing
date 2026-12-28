"""Whole jobs of the mechanic (jobs.py): asked for in words, done by the same hands step by step, and honest when they do not work."""
import re,time,unittest
from pathlib import Path
import jobs
from assembly import PARTS,SCREWS
from test_garage_agent import Case,OWNER,OTHER

class Jobs(Case):
    def ask(self,**d):return self.garage.request(dict(owner=OWNER,op='job',**d))
    def heard(self):return [m['text'] for m in self.garage.request(dict(owner=OWNER,op='talk'))['messages']]
    def at_work(self):return bool(self.garage.bay(OWNER).work)
    def until(self,f,most=110):
        t=time.monotonic()
        while not f():self.assertLess(time.monotonic()-t,most,self.heard());time.sleep(.05)
    def test_new_pads_from_asking_to_the_last_click(self):
        self.garage.revoke(OWNER);job=next(j for j in jobs.experience()['jobs'] if len(j['parts'])==2 and all(PARTS[i]['group']=='brakes' for i in j['parts']));old=self.garage.car(OWNER);before=old.save()
        for i in job['parts']:old.worn[i]=.9
        self.ask(id=job['id']);self.assertEqual(self.garage.presence(OWNER),'doing')
        self.assertTrue(all(self.garage.car(OWNER).worn[i]==.9 for i in job['parts']))      # asking alone changes nothing
        self.until(lambda:not self.at_work());car=self.garage.car(OWNER)
        self.assertTrue(all(car.on[i] and car.worn[i]<.01 for i in job['parts']));self.assertTrue(all(car.on.values()));self.assertEqual(self.garage.presence(OWNER),'none')
        self.assertEqual([f for f in SCREWS if car.screws[f][2]<.9*SCREWS[f]['torque'] and before['screws'].get(f,[0,0,SCREWS[f]['torque']])[2]>=.9*SCREWS[f]['torque']],[])
        self.assertTrue(car.inspect()['ready']);l=self.heard();self.assertEqual(l[0],job['name']);self.assertTrue(l[-1].startswith('It is done'),l);self.assertGreater(len(l),6)
    def test_stop_leaves_the_car_as_it_is_and_says_so(self):
        self.ask(id=next(j['id'] for j in jobs.experience()['jobs'] if any('tyre' in i for i in j['parts'])));self.until(lambda:not all(self.garage.car(OWNER).on.values()))
        self.garage.request(dict(owner=OWNER,op='hands',stop=True));self.until(lambda:not self.at_work(),20);self.assertIn('Off the car',self.heard()[-1]);self.assertFalse(all(self.garage.car(OWNER).on.values()))
    def test_only_what_was_seen_to_work_is_offered(self):
        for d in (dict(id='engine'),dict(parts=['block']),dict(do='paint'),dict(parts='no list')):
            with self.assertRaises(ValueError):self.ask(**d)
        self.assertTrue(all(j['minutes']>0 and all(i in PARTS for i in j['parts']) for j in jobs.experience()['jobs']))
    def test_one_job_at_a_time(self):
        self.ask(do='look')
        with self.assertRaisesRegex(ValueError,'still busy'):self.ask(do='look')
        self.until(lambda:not self.at_work());self.assertIn('outside',' '.join(self.heard()[-2:]))
    def test_an_agent_has_them_too(self):
        self.assertIn('look (walk',self.do('job',True,what='nothing like this'));self.do('job',what='look');self.until(lambda:not self.at_work())
        with self.assertRaises(ValueError):self.garage.request(dict(owner=OTHER,op='job',id='none'))
    def test_no_part_is_named_in_the_planner(self):
        code=Path(jobs.__file__).read_text(encoding='utf-8');kinds={i.split('.')[0] for i in PARTS}|set(PARTS)
        self.assertEqual({w for w in re.findall(r"'([a-z_.0-9]+)'",code) if w in kinds},{'head','floor'})      # a field of a screw and a place to put things
if __name__=='__main__':unittest.main()
