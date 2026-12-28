"""Two recorded drives for the page that looks back: one with foresight and one in a hurry. Both are driven in the real engine, by the hands
of the tests, and the story is written by the same recorder that watches a person. `python drives.py` writes learn/examples.json anew."""
import json,math,random,sys,time
from pathlib import Path
from circuit import LENGTH,index
from driver import HEAD,LINE
from learn import questions
from test_human import Seat,pull

class Driver(Seat):
    """Hands that know the road, with a temper: how much of the car's speed they ask for, and how much room they leave to the car in front."""
    def go(self,metres,pace,gap,late=0.,limit=900.):
        a,d=self.a,self.hands;start=a.s;end=self.room.t+limit
        while a.s-start<metres and self.room.t<end and a.finish is None and not a.wrecked:
            j=index(a.s+a.v*.1);goal=d.goal(a)*pace
            if late:goal=max(goal,min(a.v+1,a.driver.limit('Push')[index(a.s-late)]))if a.v>30 else goal        # sees the bend too late
            front=[((b.s-a.s)%LENGTH,b.v) for b in self.room.cars if b is not a and not b.gone and 0<(b.s-a.s)%LENGTH<200 and abs(b.y-a.y)<3]
            if front and gap:
                far,v=min(front);room=far-4.4-gap*a.v;goal=min(goal,max(0.,v+.35*room))
            w,g,b=d.drive(a,goal,LINE[j],HEAD[j]);d.sense(a,.025)
            push=max(-1.,min(1.,(150*(w-a.steering)-pull(a))/20-.1*(a.steering-self.was)/.025));self.was=a.steering
            self.tick(steer=push,throttle=g,brake=b,do='take' if not a.pilot.on else None)
        return self
    def story(self):
        r=self.a.report or self.a.pilot.report(self.a,self.room,0.);out=dict(r['story'],weather=r['weather'])
        for m,k in zip(out['moments'],self.a.pilot.log.notes.kept):
            if k and 'look' in m:m['again']={c:dict(zip(('was','hands','now'),k.what_if(c))) for c in questions(m)}
        out.pop('lap',None);out.pop('race',None);out.pop('who',None);out.pop('wrecked',None);return out
def drives(which,pace=.97,gap=.3,late=8.,seed=5,quiet=1600):
    random.seed(seed)
    s=Driver(alone=False)
    try:
        if which=='calm':s.go(7000,.66,2.4)
        else:s.go(quiet,.85,.6).go(7000-quiet,pace,gap,late)                   # the hurry comes after a while
        print(which,s.a.s,s.room.t,s.a.wrecked,s.told[-12:],file=sys.stderr);return s.story()
    finally:s.close()
if __name__=='__main__':
    out={k:drives(k) for k in (sys.argv[1:] or ('calm','hasty'))};f=Path(__file__).resolve().parent/'learn'/'examples.json'
    old=json.loads(f.read_text()) if f.is_file() else {};f.write_text(json.dumps({**old,**out},ensure_ascii=False)+'\n',encoding='utf-8')
    for k,s in out.items():print(k,json.dumps({x:y for x,y in s.items() if x not in('line',)},ensure_ascii=False)[:3500])
