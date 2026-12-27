"""What somebody in the garage can see, and nothing else.

A screw that is missing, broken or stands off its seat is seen. How tight it is shows only to the hand that turns it. So nobody is told of a loose
or forgotten screw, neither the owner nor an agent: the car says it on the road. Every answer of the garage goes through here.
"""
from assembly import PARTS,SCREWS,USERS
GAP=.5                                    # mm that a head has to stand off before the eye sees it (estimate)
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
def state(car):
    s=car.state();s.pop('fatigue',None);return dict(s,screws={i:screw(i,v) for i,v in s['screws'].items()})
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
