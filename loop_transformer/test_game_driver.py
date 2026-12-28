"""The C++ driver beside the Python one: learning, planning, and every single call of real races, each with the same state before it. All must agree to the last bit."""
import copy,json,random,sys,time
import numpy as np
import native,circuit,driver,weather,arena
from engine import _nord_surface,_index,pack
_,rise=_nord_surface(circuit);table=lambda n,v:native.lib.game_table(n.encode(),np.ascontiguousarray(v,float).ctypes.data_as(native.C.POINTER(native.C.c_double)),len(v))
for n,v in (('rise',rise),('crest',driver.CREST),('fly',driver.FLY)):assert table(n,np.array(v))
SKILL='lat stop go under bite peak rear pedal ratios redline tc trail wet damp lean wetroad'.split()
plain=lambda x:json.loads(json.dumps(x,default=lambda v:v.item() if hasattr(v,'item') else float(v)))
def skill(s):return plain({k:getattr(s,k) for k in SKILL}|{'wetroad':bool(s.wetroad)})
NUM='level feel clutch dead since angle mix foot wheel gas brake step wide bow hurt trim pause fast lost doubt light'.split();FLAG='sliding starter easing resting spun ordered tried'.split()
def state(d):return plain({'skill':skill(d.skill),**{k:float(getattr(d,k)) for k in NUM},**{k:bool(getattr(d,k)) for k in FLAG},**{k:getattr(d,k) for k in ('gear','held','extra','aim','mode','old')},'past':d.past,'hands':d.hands,'usual':d.usual,'lately':d.lately})
def car(c):return plain({**{k:getattr(c,k) for k in 's y yaw v side ahead speed rate ax ay steering rpm gear beta slips angles loads temps depths brake stress life mode'.split()},'towed':bool(c.towed()) if hasattr(c,'towed') else False})
bad=0;calls={}
def differ(name,a,b,path=''):
    if isinstance(a,dict):return next((x for k in a if (x:=differ(name,a[k],b.get(k),path+'.'+k))),None)
    if isinstance(a,list) and isinstance(b,list) and len(a)==len(b):return next((x for i,(p,q) in enumerate(zip(a,b)) if (x:=differ(name,p,q,f'{path}[{i}]'))),None)
    return None if a==b else f'{name}{path}: Python {a!r}, C++ {b!r}'
def check(name,want,got):
    global bad
    calls[name]=calls.get(name,0)+1;d=differ(name,want,got)
    if d:
        bad+=1
        if bad<12:print('BAD',d,flush=True)
    return d
# ---------- learning ----------
def args(spec,joints,air):return dict(spec=np.asarray(spec,float).tolist(),joints=[[_index(j),list(map(float,x))] for j,x in joints.items()],air=list(air) or None)
keep=driver._KEEP;import tempfile;from pathlib import Path
tmp=tempfile.TemporaryDirectory();driver._KEEP=Path(tmp.name)/'py';native.open_(tmp.name)
cars=[('standard',arena.Assembly(),())]+[(n,arena.tuned(n),weather.felt((12.,1e5,.9))) for n in arena.RIVALS]
for name,a,air in cars:
    spec=pack(a.spec());joints={arena.spot(k):v for k,v in a.installed_joints().items()};q=args(spec,joints,air)
    t=time.perf_counter();want=skill(driver.learn(spec,joints,air));t1=time.perf_counter();got=native.ask(None,op='learn',**q);t2=time.perf_counter()
    d=check('learn '+name,want,got);t3=time.perf_counter();want=skill(driver.soak(spec,joints,air));t4=time.perf_counter();got=native.ask(None,op='soak',**q);t5=time.perf_counter();e=check('soak '+name,want,got)
    print('BAD' if d or e else 'ok ',name,f'learn {t1-t:.2f} s, C++ {t2-t1:.2f}; soak {t4-t3:.2f} s, C++ {t5-t4:.2f}',flush=True)
    s=driver.learn(spec,joints,air);check('rooms',driver.rooms(s),native.ask(None,op='rooms',skill=skill(s)))
# ---------- the same calls in races ----------
twins={}
def twin(d):
    t=twins.get(id(d))
    if t is None or t[1] is not d:t=twins[id(d)]=native.lib.driver_new(json.dumps(dict(skill=skill(d.skill),talent=d.talent,rain=d.rain,seed=d.seed)).encode()),d,{}
    return t
deep=0
def shadow(name,before=lambda *x:x):
    old=getattr(driver.Driver,name)
    def f(self,c,*x):
        global deep
        if deep:return old(self,c,*x)
        t=twin(self);s=state(self);k=car(c);x_=plain(before(*x));deep+=1
        # The twin keeps its own plans. Where Python has thrown its plans away or made new ones, both have to agree on them first.
        for m,l in list(self.plans.items()):
            if t[2].get(m) is not l:native.ask(t[0],op='set',state=s);t[2][m]=l if not check('plan '+m,l,native.ask(t[0],op='limit',mode=m)) else None
        try:out=old(self,c,*x)
        finally:deep-=1
        r=native.ask(t[0],op=name,state=s,car=k,x=x_);check(name,plain(out),r['out'] if not isinstance(out,tuple) else r['out']);check(name+' state',state(self),r['state']);return out
    setattr(driver.Driver,name,f)
for n in ('drive','goal','sense','compare','notice','pedals','worth','restart'):shadow(n)
old_replan=driver.Driver.replan
def replan(self):
    t=twin(self);s=state(self);old_replan(self);native.ask(t[0],op='replan',state=s);t[2].clear()
    for m,l in self.plans.items():check('replan '+m,l,native.ask(t[0],op='limit',mode=m));t[2][m]=l
driver.Driver.replan=replan
old_expect=driver.Driver.expect
def expect(self,w,spec,joints,air=(),wet=False):
    t=twin(self);s=state(self);old_expect(self,w,spec,joints,air,wet);r=native.ask(t[0],op='expect',state=s,water=w.water,rain=w.rain,wet=bool(wet),**args(spec,joints,air));t[2].clear()
    check('expect',state(self),r['state']);check('film',plain(self.film),r['film'])
    for m,l in self.plans.items():check('wet plan '+m,l,native.ask(t[0],op='limit',mode=m));t[2][m]=l
driver.Driver.expect=expect
old_runway=driver.Driver.runway
def runway(self,mode):
    out=old_runway(self,mode);t=twin(self)
    if t[2].get(('way',mode)) is not out and t[2].get(mode) is self.plans.get(mode):t[2]['way',mode]=out;native.ask(t[0],op='set',state=state(self));check('runway',out,native.ask(t[0],op='runway',mode=mode))
    return out
driver.Driver.runway=runway
def race(weather_,seconds,modes,seed,hit=False):
    random.seed(seed);np.random.seed(seed);room=arena.Room(True,arena.Journal(Path(tmp.name)/f'j{seed}.db'),weather_);room.log=lambda *_:None;t=time.time();n=sum(calls.values())
    for i,m in enumerate(modes):a=room.join(f'Car {i}',arena.secret(),False,assembly=arena.tuned(arena.RIVALS[i-1]) if i else arena.Assembly());a.mode=m;a.learn() if hasattr(a,'learn') else None
    for a in room.cars:
        if not a.ready:a.prepare() if hasattr(a,'prepare') else a.study()
        a.ready=True;room.place(a)
    if room.weather:room.weather.shoe(room.cars)
    room.laps=2;room.run='racing'
    for k in range(round(seconds/.025)):
        room.step()
        if hit and k==1500:room.cars[1].driver.wheel=.4                    # hands that slip once
        if hit and k==2500:room.cars[2].mode='Slow down'
    print('ok ' if not bad else 'BAD',weather_,modes,f'{seconds} s of driving, {sum(calls.values())-n} comparisons, {time.time()-t:.0f} s; at',[round(a.s) for a in room.cars],flush=True)
if __name__=='__main__':
    short='--short' in sys.argv
    race('Dry',12 if short else 90,['Push','Balanced','Drift','Save fuel','Protect tyres','Slow down'],3,True)
    race('Rain',8 if short else 60,['Push','Balanced','Drift'],8)
    print({k:v for k,v in sorted(calls.items())});print('all the same' if not bad else f'{bad} of {sum(calls.values())} differ');sys.exit(bool(bad))
