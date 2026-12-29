"""What somebody in the garage can see, and nothing else.

A screw that is missing, broken or stands off its seat is seen. How tight it is shows only to the hand that turns it. So nobody is told of a loose
or forgotten screw, neither the owner nor an agent: the car says it on the road. Every answer of the garage goes through here.
"""
import json,threading
from functools import lru_cache
import engine,native
from assembly import Assembly,PARTS,SCREWS,USERS
from damage import EXPOSED,kind_of
SKIN={k for k,(_,how) in EXPOSED.items() if how in ('panel','glass','rim')}-{'floor','diffuser','brake_duct','wheel_arch','gurney'}|{'door','roof','tyre'}      # what faces somebody beside the car
GAP=.5                                    # mm that a head has to stand off before the eye sees it (estimate)
class Still(Assembly):
    """A car as it stood at one moment, for whoever only looks. The garage writes it down (still) and lets others at the car again; what takes time comes after that,
    from this copy, with the numbers worked out in C++. Every answer is the one that the car itself would have given at that moment."""
    def ready(self,text):self.twin=native.Parts(text);self.door=threading.RLock();self.told_state=self.found=self.numbers=None;return self
    def state(self):
        with self.door:
            if self.told_state is None:self.told_state=self.twin.ask('state')
            return self.told_state
    def solved(self):
        """(spec(), installed_joints()), worked out once for all who ask."""
        with self.door:
            if self.numbers is None:
                n=self.twin.ask('still');self.numbers={k:n['spec'][v] for k,v in engine.SPEC.items()},n['joints']
            return self.numbers
    def spec(self):return self.solved()[0]
    def installed_joints(self):return self.solved()[1]
    def inspect(self):
        with self.door:
            if self.found is None:self.found=self.twin.ask('inspect')
            return self.found
def still(car):
    """All that the car is at this moment, as a text. Quick, so it may be asked while everybody waits; seen() makes a car of it."""
    return json.dumps(car.whole())
@lru_cache(8)
def seen(text):s=Still.__new__(Still);s.become(json.loads(text));return s.ready(text)
def screw(i,v):
    """A screw as the eye sees it: [turns, clamp, torque, state] like Assembly.state(), with None for what does not show."""
    s=SCREWS[i]
    if v[3]<=0:return [0.,0.,0.,v[3]]
    if v[0]<=0:return [0.,0.,0.,1.]
    if (s['turns']-v[0])*s['pitch']>GAP:return [round(v[0],1),0.,0.,1.]
    return [s['turns'],None,None,1.]
def covered(car,i):
    """Another part sits on this one, so its own faults are out of sight."""
    return i in PARTS and car.on[i] and any(car.on[n] for n in USERS.get(i,()))
def shown(car,p):
    """Whether a finding of Assembly.inspect() can be seen. What keeps the car from moving always shows, because it does not move."""
    return p['level']=='stop' or not p.get('screws') and not (p.get('part') and (p['part'] in car.harm or 'worn' in p['text']) and covered(car,p['part']))
def report(car,found=None):
    found=found or car.inspect();sheet={k:v for k,v in found['sheet'].items() if k!='joint_forces'}
    return dict(ready=found['ready'],problems=[p for p in found['problems'] if shown(car,p)],sheet=sheet)
def hurt(h):
    """Damage in the word of somebody who looks at it."""
    return 'gone' if h['kind']=='lost' else h['kind'] if h['kind'] in ('burst','broken') else 'a little '*(h['amount']<.15)+h['kind']
def beside(car):
    """What one sees who walks once round the car where it stopped: skin, glass and wheels, in words and not in figures. What is bent or worn behind them
    has to be looked for in the garage, by eye, by hand and with gauges."""
    out=[]
    for i,h in car.harm.items():
        k=kind_of(i)
        if k in SKIN and h['kind']!='repaired':out.append(dict(part=i,text=PARTS[i]['name']+': '+(hurt(h))))
    return out
def moves(car):
    """What everybody notices who tries to drive off: it moves, or it does not, and the first thing that holds it. There is no list of faults; looking for them is work."""
    found=car.inspect();stop=[p for p in found['problems'] if p['level']=='stop'];return dict(ready=found['ready'],problems=[] if found['ready'] else stop[:1])
def state(car,agent=False):
    """The car for the page that draws it. How worn a part is has to be looked at or measured (mechanic.py), so it is not in here; a mechanic is not told of damage either."""
    s=car.state();s.pop('fatigue',None);parts={i:{k:v for k,v in p.items() if k!='wear' and not (agent and k=='damage')} for i,p in s['parts'].items()}
    return dict(s,parts=parts,screws={i:screw(i,v) for i,v in s['screws'].items()})
def changed(c,felt):
    """A change, for whoever watches. `felt` has the screws that were just turned, as the hand felt them."""
    c={k:v for k,v in c.items() if k!='fatigue'}
    return dict(c,screws={i:felt[i] if i in felt else screw(i,v) for i,v in c.get('screws',{}).items()})
def pull(op,was,now,result):
    """What the hand learns from one turn of a tool. A torque wrench that clicks at once tells no more than that."""
    i=op['id'];turned=round(now[0]-was[0],3);out=dict(id=i,turned=turned)
    if op['op']=='torque':
        target=float(op.get('target',SCREWS[i]['torque']));out.update(torque=target,click=bool(result.get('click')))
        if result.get('click') and not turned:now=[SCREWS[i]['turns'],None,target,1.];result['torque']=target
    if result.get('message'):out['message']=result['message']
    return out,now
