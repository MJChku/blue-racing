"""The car as an assembly of parts, in C++ (game/car) against Python (assembly.py), which the garage still uses. Both get the same work and have to say the same, to the last digit where both use plain arithmetic."""
import copy,json,os,random,unittest
import numpy as np
import arena,engine,look,native,pit,sight
from assembly import Assembly
from parts.tables import *
import internals,slack,ctypes as C
from slack import SPOTS
P,S,L,D=C.c_void_p,C.c_char_p,C.c_longlong,C.c_void_p;lib=native.lib
for name,answer,given in (('new',P,[S,L]),('copy',P,[P]),('free',None,[P]),('ask',P,[P,S]),('take',P,[P,D,D,D]),('board',None,[P])):f=getattr(lib,'assembly_'+name);f.restype,f.argtypes=answer,given
class Fault(Exception):pass
class Twin:
    """The C++ one."""
    def __init__(self,saved=None,seed=0):self.p=lib.assembly_new(json.dumps(saved).encode() if saved else b'',seed);assert self.p
    def __del__(self):lib.assembly_free(self.p)
    def ask(self,ask,x=None):return self.said(lib.assembly_ask(self.p,json.dumps(dict(ask=ask,x=x)).encode()))
    def said(self,p):
        r=json.loads(native.text(p))
        if 'fault' in r:raise Fault(r['fault'])
        if 'error' in r:raise ValueError(r['error'])
        return r['answer']
    def take(self,world,i):s,p,k=(np.ascontiguousarray(x,float) for x in world.car_held(i));return self.said(lib.assembly_take(self.p,s.ctypes.data,p.ctypes.data,k.ctypes.data))
def plain(x):
    """As JSON has it."""
    if isinstance(x,np.ndarray):return x.tolist()
    if isinstance(x,np.floating):return float(x)
    if isinstance(x,np.bool_):return bool(x)
    if isinstance(x,dict):return {str(k):plain(v) for k,v in x.items()}
    return [plain(v) for v in x] if isinstance(x,(list,tuple)) else x
def text(x):return json.dumps(plain(x),sort_keys=True)          # 1 is not 1.0 here
def first(a,b,at=''):
    """Where two answers part."""
    if isinstance(a,dict) and isinstance(b,dict):
        for k in [*a,*b]:
            if k not in a or k not in b:return f'{at}/{k}: {a.get(k,"nothing")} | {b.get(k,"nothing")}'
            if text(a[k])!=text(b[k]):return first(a[k],b[k],f'{at}/{k}')
    if isinstance(a,list) and isinstance(b,list) and len(a)==len(b):
        for n,(x,y) in enumerate(zip(a,b)):
            if text(x)!=text(y):return first(x,y,f'{at}/{n}')
    return f'{at}: {str(a)[:300]} | {str(b)[:300]}'
def same(test,want,got,what=''):
    if text(want)!=text(got):test.fail(f'{what} {first(plain(want),plain(got))}   (Python | C++)')
# In these tables numpy turns and measures shapes, with matrix products and norms whose last digit depends on the machine and on the version of numpy. Everything else, also in these tables, is plain arithmetic and has to be equal.
SHAPED=dict(pieces=('piece',('leaves',)),ties=('tie',('at','to','axis','reach')),shapes=('shape',('at','half','turn')),pushes=('push',('force','moment')))
def tables(test,want,got,what=''):
    """The ten tables for the engine: equal, and where numpy has turned a shape within 1e-12 of its size, which is a few of the last digits."""
    for name,x,y in zip('pieces screws ties shapes pushes rows seats knobs machine stack'.split(),want,got,strict=True):
        test.assertEqual(len(x),len(y),f'{what} {name}')
        if not len(x):continue
        x,y=np.asarray(x,float),np.asarray(y,float);test.assertEqual(x.shape,y.shape,f'{what} {name}');most=np.zeros(x.shape[1]);kind,columns=SHAPED.get(name,('',()))
        for c in columns:most[engine.HELD['hold_'+kind][c]]=1e-12
        bad=np.argwhere(~((x==y)|(abs(x-y)<=most*np.maximum(1,abs(x)))));test.assertFalse(len(bad),f'{what} {name}: {len(bad)} differ, first {[(*map(int,q),float(x[tuple(q)]),float(y[tuple(q)])) for q in bad[:6]]}')
def tried(f):
    try:return dict(answer=f())
    except ValueError as e:return dict(error=str(e))
class Pair:
    """The same car twice."""
    def __init__(self,test,saved=None,seed=0):self.test,self.a,self.b=test,Assembly(copy.deepcopy(saved),seed),Twin(saved,seed)
    def act(self,**op):
        want,got=tried(lambda:self.a.act(dict(op))),tried(lambda:self.b.ask('act',op))
        # Which of several missing parts Python names first is chance: it goes through a set.
        if not(op['op']=='service' and all(x.get('error','').startswith('Fit ') for x in (want,got))):same(self.test,want,got,op)
        return want
    def check(self,what=''):
        a,b,t=self.a,self.b,self.test;same(t,a.save(),b.ask('save'),f'{what} save');same(t,a.state(),b.ask('state'),f'{what} state');same(t,a.installed_joints(),b.ask('joints'),f'{what} joints')
        same(t,dict(slack=a.slack(),seals=[[float(x) for x in r] for r in a.seals()],cams=[a.cam_share(s) for s in 'lr'],charged=a.charged(),state=[float(x) for x in a.state_of_slack()],gripped=a.gripped()),b.ask('slack'),f'{what} slack')
        same(t,{**{k:[a.firm(k),a.firm(k,.02)] for k in SYSTEM},**{'tight '+k:a.tight(k) for k in ('oil','water','gear_oil','fuel')}},b.ask('firm'),f'{what} firm')
def work(r,a):
    """A job that somebody could do, or try to do."""
    kind=r.choices(('turn','torque','remove','fit','adjust','paint','measure','flush','strip','reset'),(20,12,16,14,12,3,8,1,.0,.02))[0];screw=r.choice(list(SCREWS));part=r.choice(list(PARTS));s=SCREWS[screw];fits=[t for t,x in TOOLS.items() if s['head'] in x['heads'] and s['size'] in x['sizes']]
    if kind in('turn','torque'):
        tool=r.choice(fits or list(TOOLS)) if r.random()<.95 else r.choice([*TOOLS,'spoon'])
        return dict(op=kind,id=screw if r.random()<.98 else 'nothing',tool=tool,**(dict(turns=r.choice((r.uniform(-3,3),r.uniform(-20,20),-100,1,.25,0))) if kind=='turn' else dict(target=s['torque']*r.choice((1,1,.5,.1,1.4,2.5))) if r.random()<.7 else {}))
    if r.random()<.15:return bench(r,a)
    if kind=='remove':return dict(op=kind,id=r.choice((screw,part)))
    if kind=='fit':
        off=[i for i in PARTS if not a.on[i]]
        if off and r.random()<.7:part=r.choice(off)
        return dict(op=kind,id=r.choice((screw,part,part)),**(dict(variant=r.choice([*(v['id'] for v in PARTS[part]['variants']),'gold'])) if r.random()<.4 else {}),**(dict(new=True) if r.random()<.3 else {}))
    if kind=='adjust':i=r.choice(list(ADJUST));q=ADJUST[i];return dict(op=kind,id=i,value=r.choice((q['min'],q['max'],q['default'],r.uniform(q['min']-1,q['max']+1),round(r.uniform(q['min'],q['max'])))))
    if kind=='paint':return dict(op=kind,**{r.choice(('base','second','rims')):r.choice(('#1F5fe0','#12345','',None)),r.choice(('finish','pattern')):r.choice(('gloss','matt','carbon','plain','stripes','fade')),'name':r.choice(('Blue  Racing',' x ','-a','a'*17,'Ünal')),'number':r.choice((7,'007',1000,'x',True,None))} if r.random()<.5 else r.choice(({},dict(number=r.randrange(1000)),dict(pattern='split',second='#aa00bb'),dict(name='Team 7'))))
    if kind=='measure':return dict(op=kind,id=r.choice([*GAUGES]) if r.random()<.97 else 'x')
    if kind=='flush':return dict(op=kind,id=r.choice(('coolant','brake_fluid_front','brake_fluid_rear','tea')))
    return dict(op=kind)
def bench(r,a):
    """What the mechanic does with parts that are off the car: a small part comes off a big one or goes over to it, a new one comes out of its box."""
    away=[i for i in PARTS if not a.on[i]];kind=r.choice(('unpack','fit','fit','remove','remove','with'))
    if kind=='with' or not away:i=r.choice(list(PARTS));return dict(op='remove',id=i,**{'with':r.sample([n for n in PARTS if i in PARTS[n]['needs']]+r.sample(list(PARTS),2),2)})
    if kind=='unpack':i=r.choice(away);return dict(op=kind,id=i,**(dict(variant=r.choice([*(v['id'] for v in PARTS[i]['variants']),'gold'])) if r.random()<.3 and len(PARTS[i]['variants'])>1 else {}))
    if kind=='remove' and a.kit:i=r.choice(list(a.kit));return dict(op='remove',id=i,**({'with':r.sample(list(a.kit),1)} if r.random()<.4 else {}))
    pairs=[(i,n) for i in away for n in PARTS[i]['needs'] if not a.on[n]];i,n=r.choice(pairs) if pairs and r.random()<.9 else (r.choice(away),r.choice(away))
    return dict(op='fit',id=i,onto=n,**(dict(new=True) if r.random()<.3 else {}))
def off(a,part):
    """The jobs that take a part off, with what stands on it: a mechanic with the right tools."""
    jobs=[]
    def go(i):
        if not a.on[i] or i in seen:return
        seen.add(i);rides=set(PARTS[i].get('rides',()))
        for u in PARTS:
            if i in PARTS[u]['needs'] and PARTS[u].get('carrier')!=i:go(u)
        for f in PARTS[i]['fasteners']:jobs.extend((dict(op='turn',id=f,tool=max((t for t,x in TOOLS.items() if SCREWS[f]['head'] in x['heads'] and SCREWS[f]['size'] in x['sizes']),key=lambda t:TOOLS[t]['maxTorque']),turns=-200),dict(op='remove',id=f)))
        jobs.append(dict(op='remove',id=i))
    seen=set();go(part);return jobs
def used(r,hard=.5):
    """The save of a car that has seen something: other versions, wear, damage, settings and screws."""
    d=dict(parts={},screws={},adjusters={},driven=[r.uniform(0,9000),r.uniform(0,60)],seed=r.randrange(9),aged={},fitted_at={},fatigue={},marks={},bedded={});many=r.choice((.01,.1,.5))*hard*2
    for i,p in PARTS.items():
        e={}
        if r.random()<many:e['variant']=r.choice(p['variants'])['id']
        if r.random()<many:e['wear']=r.choice((r.random(),r.random()**4,1.))
        if r.random()<many:e['serial']=r.randrange(1,5)
        if r.random()<many*.1:
            k=r.choice(('bent','cracked','broken','burst','blown','scored','burnt','repaired'));e['damage']=dict(kind=k,amount=round(r.random(),4))
            if r.random()<.5:e['damage'].update(r.choice((dict(length=-round(r.uniform(0,.05),6)),dict(dent=round(r.uniform(0,.02),6)),dict(camber=round(r.uniform(-3,3),4),toe=round(r.uniform(-3,3),4)),dict(weak=round(r.uniform(.3,1),4)),dict(shift={str(r.randrange(4)):[round(r.uniform(-.02,.02),5) for _ in range(3)]}))))
        if i.startswith('tyre.') and r.random()<many:e['flat_marks']=[x for n in range(24) for x in (r.uniform(-3,3),r.uniform(0,.004))]
        if r.random()<many*.02:e['on']=False
        if e:d['parts'][i]=e
    for i,s in SCREWS.items():
        if r.random()<many*.3:c=CLAMP[i]*r.random()**2;d['screws'][i]=[s['turns']+c/s['clampPerTurn'] if c else r.random()*s['turns'],c,s['nut']*s['diameter']*1e-3*c,r.choice((1.,1.,1.,r.random(),0.))]
        if r.random()<many*.1:d['fatigue'][i]=r.random();d['marks'][i]=[r.random(),r.uniform(.5,3),r.random()*.1,r.random(),r.random()*1e4];d['bedded'][i]=[r.random()*1e-5,r.random()]
    for i,a in ADJUST.items():
        if r.random()<many:d['adjusters'][i]=r.uniform(a['min'],a['max'])
    for i in ('coolant','brake_fluid_front','brake_fluid_rear',*('tyre.'+c for c in CORNERS),*('disc.'+c for c in CORNERS)):
        if r.random()<many:d['aged'][i]=r.random()*1.2
    if r.random()<many:d['aged'].update(flat=r.random(),metal=r.random()*300)
    if r.random()<many:d['paint']=dict(finish=r.choice(('matt','gloss','carbon')),pattern='fade',number=7,name='x')
    return d
class Tables_(unittest.TestCase):
    def test_what_never_changes(self):
        for seed in (0,1,7,123456):same(self,[slack.scatter(seed,i) for i in slack.IDS],Twin(None,seed).ask('spread'),'own friction')
        want,got=Assembly().tables(),Twin().ask('tables');tables(self,want,got)
        for n,row,column in ((3,861,13),(3,0,3),(0,5,14),(0,5,1),(1,9,20)):      # and it does see a difference
            other=[np.array(x,float) for x in got];other[n][row,column]+=1e-9
            with self.assertRaises(AssertionError):tables(self,want,other)
class Work(unittest.TestCase):
    def test_a_new_car(self):Pair(self).check('new')
    def test_random_jobs(self):
        for seed in range(int(os.environ.get('SEEDS',6))):
            r=random.Random(seed);p=Pair(self,seed=seed%3)
            if seed%2:p.a.km,p.a.hours=100.,1.;p.b.ask('drive',[100.,1.])
            done=0
            for n in range(700):
                jobs=[work(r,p.a)] if r.random()<.97 else off(p.a,r.choice(list(PARTS)))
                for op in jobs:done+='answer' in p.act(**op)
                if n%100==99:p.check(f'seed {seed} job {n}')
            self.assertGreater(done,300);saved=p.a.save();q=Pair(self,saved,seed+5);q.check('from a save');tables(self,q.a.tables(),q.b.ask('tables'),f'seed {seed}')
    def test_whole_jobs(self):
        """The crew works on used, hurt and half stripped cars: the same steps in the same order, the same time, the same words and the same car afterwards."""
        r=random.Random(12);groups=[g['id'] for g in BOOK.groups];lowest={}
        for n in range(int(os.environ.get('SEEDS',6))*10):
            p=Pair(self,used(r,r.choice((.1,.5,1.))) if n%8 else None,r.randrange(5))
            if n%3==0:
                for x in off(p.a,r.choice(list(PARTS))):p.act(**x)
            if r.random()<.4:p.act(**bench(r,p.a))
            for _ in range(2):
                op=dict(op='service',record=True)
                if r.random()<.8:op['scope']=r.choice(('all',r.choice(groups),r.choice(list(PARTS)),r.sample([*PARTS],6),['tyre.'+c for c in CORNERS],[],'nothing' if r.random()<.1 else 'tub'))
                if r.random()<.5:op['limit']=r.choice((0.,.05,.5))
                if r.random()<.5:op['wheels']=True
                if r.random()<.5:op['crew']=r.choice((1,2,8,30))
                if r.random()<.4:op['variants']={i:r.choice([v['id'] for v in PARTS[i]['variants']]+['gold']*(r.random()<.05)) for i in r.sample([*PARTS],3)}
                if r.random()<.4:op['adjusters']={a:r.choice((ADJUST[a]['min'],ADJUST[a]['max'],r.uniform(ADJUST[a]['min'],ADJUST[a]['max']))) for a in r.sample([*ADJUST],3)}
                got=p.act(**op);k='ops' if 'answer' in got and got['answer']['ops'] else 'nothing' if 'answer' in got else got['error'].split()[0];lowest[k]=lowest.get(k,0)+1
            same(self,p.a.save(),p.b.ask('save'),f'{n} {op}')
            hurt=[i for i in p.a.harm] or [r.choice(list(PARTS))];p.act(op='repair',id=r.choice(hurt))
        self.assertGreater(lowest['ops'],20,lowest)
SPEC=[f'{k}/{n}' for k,x in engine.SPEC.items() for n in range(x.stop-x.start)]
# Numpy also adds up the bodies of the car from their parts. These too may differ in a last digit; all else in a specification may not.
WEIGHED=np.zeros(engine.size(engine.SPEC))
for k in ('mass','com','inertia','driver_mass','driver_pos','driver_inertia','upright_mass','upright_com','upright_inertia','wheel_mass','wheel_spin_inertia','wheel_diam_inertia','engine_mass','engine_pos','engine_inertia'):WEIGHED[engine.SPEC[k]]=1e-12
def one(row,layout):return engine.pack({k:v for k,v in row.items()},layout).tolist()
class Spec(unittest.TestCase):
    def alike(self,p,what=''):
        want,got=tried(lambda:p.a.spec()),tried(lambda:p.b.ask('spec'))
        if 'error' in want or 'error' in got:return same(self,want,got,what)
        x,y=engine.pack(want['answer']),np.array(got['answer']);bad=np.flatnonzero(~((x==y)|(abs(x-y)<=WEIGHED*np.maximum(1,abs(x)))));self.assertFalse(len(bad),f'{what}: {len(bad)} differ: '+', '.join(f'{SPEC[n]} {x[n]!r} {y[n]!r}' for n in bad[:8]))
        same(self,p.a.engine_health(),p.b.ask('health'),what);same(self,[*p.a.supply(),*p.a.current()],p.b.ask('supply'),what)
    def test_a_new_car(self):self.alike(Pair(self),'new')
    def test_other_cars(self):
        for seed in range(int(os.environ.get('SEEDS',4))):
            r=random.Random(seed+1000);p=Pair(self,seed=seed)
            for n in range(500):p.act(**work(r,p.a))
            self.alike(p,f'seed {seed}')
    def test_used_cars(self):
        fires=0
        for seed in range(int(os.environ.get('SEEDS',12))):
            p=Pair(self,used(random.Random(seed)),seed);p.check(f'used {seed}');self.alike(p,f'used {seed}');s=tried(p.a.spec);fires+=max(s.get('answer',{}).get('torque_nm',[0]))>100
        self.assertGreater(fires,2)          # some of them run
AGE=engine.AGEING;WIDE=engine.size(AGE)
USUAL=dict(run_time=3e3,distance=1e5,crank_turns=3e5,oil_heat=3e3,coolant_heat=3e3,exhaust_heat=3e3,ring_work=1e11,rod_cycles=1e5,pressure_cycles=1e6,fuel_used=60,air_used=900,turbo_slide=1e6,clutch_work=1e7,clutch_temp=200,clutch_peak=400,gear_load=1e5,shift_work=1e5,final_load=1e4,diff_work=1e7,shaft_load=1e4,bearing_load=1e5,hub_load=1e5,
    joint_work=1e6,damper_work=1e7,damper_slide=1e4,spring_load=3e3,rack_work=1e5,mount_load=3e3,rubber_heat=3e3,disc_swings=300,fluid_heat=3e3,fluid_temp=150,fluid_peak=250,line_work=1e10)
def use(r):
    """What a drive could have added up, from a lap to far too much."""
    much=10**r.uniform(-3,2.5);d={}
    for k,at in AGE.items():
        heat=k.endswith(('_temp','_peak'));d[k]=[USUAL[k]*(r.uniform(.2,1.6) if heat else much*r.random()**2*2) if r.random()<.95 else 0. for _ in range(at.stop-at.start)]
    if r.random()<.5:d['starts']=[float(r.randrange(1,5))]
    return d
def aged(t,p,u,pace=None,what=''):
    row=[x for k in AGE for x in u[k]]+u.get('starts',[0.]);passed=p.a.age(copy.deepcopy(u),pace);got=p.b.ask('age',[row,pace])
    same(t,dict(passed=passed,ended=p.a.ended(passed),any=bool(p.a.ended_of(passed)),joints=p.a.joints_of(passed)),got,what);worn(t,p,what);return passed
def worn(t,p,what=''):
    a=p.a;same(t,dict(found=a.wear_found(),record=a.record(),boiling=a.boiling(),weep=len(a.weeping())),p.b.ask('wear'),f'{what} wear')
    same(t,[i for i in [*PARTS,'coolant','brake_fluid_front','brake_fluid_rear'] if a.spent(i)],p.b.ask('spent'),f'{what} spent')
def seen(t,p,what=''):
    """What the gauges and the laws say of the inside of the engine."""
    a,b=p.a,p.b;read={}
    for g in GAUGES:
        try:read[g]=list(a.reading(g))
        except ValueError as e:read[g]=str(e)
    got=b.ask('read')
    for g,x in read.items():
        y=got[g]
        if isinstance(x,str) or isinstance(y,str):same(t,x,y,f'{what} {g}')
        elif [float(v) for v in x]!=[float(v) for v in y]:t.fail(f'{what} {g}: {x} | {y}')
    want=[]
    for n in range(1,9):
        c=a.cylinder(n);m=a.meeting(n);want+=[[float(v) for k in engine.CYLINDER_OUT for v in np.ravel(c[k])],[v in m for v in internals.VALVES]]
    same(t,want,b.ask('inside'),f'{what} inside');same(t,{f'{i}/{k}':v for i in PARTS for k,v in a.matched(i).items()},b.ask('matched'),f'{what} matched')
def report(r):
    """Something a race could tell, with any of its keys left out."""
    some=lambda n,most,often=.3:[r.random()**3*most if r.random()<often else 0. for _ in range(n)];names=[j for j in SPOTS if j];d={}
    whole=dict(joints=lambda:{j:(10**r.uniform(2,5.7),r.choice((0.,r.uniform(0,.004),r.uniform(0,.05))),r.random()<.15) for j in r.sample(names,r.randrange(0,12))},link_shortening=lambda:some(20,.09),link_fractured=lambda:[float(r.random()<.05) for _ in range(20)],
        rim_crush=lambda:some(4,.03),damage=lambda:some(8,1.),impacts=lambda:[dict(point=[r.uniform(-1,1),r.uniform(0,1.2),r.uniform(-2.3,2.3)],energy=10**r.uniform(1,5.5),**({'under':True} if r.random()<.2 else {})) for _ in range(r.randrange(4))],
        wear=lambda:some(4,1.,.8),burst=lambda:[float(r.random()<.1) for _ in range(4)],disc_temp=lambda:[r.uniform(20,1300) for _ in range(4)],pad_wear=lambda:some(4,.01,.8),disc_wear=lambda:some(4,.002,.8),coolant_temp=lambda:r.uniform(20,150),oil_temp=lambda:r.uniform(20,190),
        engine_health=lambda:r.choice((1.,r.random(),0.)),fuel=lambda:r.uniform(0,70),valve_bent=lambda:[float(r.random()<.15) for _ in range(8)],valve_burnt=lambda:some(8,1.),ring_scored=lambda:some(8,1.),rod_failed=lambda:[float(r.random()<.04) for _ in range(8)],bearing_worn=lambda:some(13,1.2),
        dents=lambda:[dent(r) for _ in range(r.randrange(5))])
    for k,f in whole.items():
        if r.random()<.5:d[k]=f()
    if 'impacts' in d and r.random()<.5:d.pop('damage',None)
    return d
def dent(r):
    way=[r.gauss(0,1) for _ in range(3)];n=sum(x*x for x in way)**.5;return dict(on=[r.uniform(-1.1,1.1),r.uniform(0,1.2),r.uniform(-2.4,2.4)],way=[x/n for x in way],closing=r.uniform(0,25),impulse=10**r.uniform(1,4.8),other=r.choice((-2,-1,0,3)))
class Life(unittest.TestCase):
    seeds=range(int(os.environ.get('FROM',0)),int(os.environ.get('FROM',0))+int(os.environ.get('SEEDS',10)))
    def test_age(self):
        """Drives of every length one after the other, with some work in between."""
        ended=0
        for seed in self.seeds:
            r=random.Random(seed);p=Pair(self,used(r,.2) if seed%2 else None,seed)
            for n in range(12):
                ended+=bool(p.a.ended(aged(self,p,use(r),r.choice((None,1.,10.)),f'seed {seed}, drive {n}')))
                for _ in range(8):p.act(**work(r,p.a))
                p.check(f'seed {seed}, drive {n}')
            seen(self,p,f'seed {seed}');Spec.alike(self,p,f'seed {seed}')
        self.assertGreater(ended,len(self.seeds))
    def test_gauges(self):
        for seed in self.seeds:seen(self,Pair(self,used(random.Random(seed)),seed),f'used {seed}')
    def test_bearings(self):
        for seed in self.seeds:
            r=random.Random(seed);p=Pair(self,used(r,.4),seed);charge=[r.uniform(.4e5,2.6e5) for _ in range(5)];late=[r.uniform(0,.3) for _ in range(5)];x=(r.uniform(0,10),charge,r.choice((383.15,423.15,r.uniform(290,430))),r.random()<.2,late)
            out,supply=p.a.bearings(*x[:4],late=late);flat=lambda d,l:[float(v) for k in l for v in np.ravel(d[k])]
            same(self,[*(flat(b,engine.BEARING_OUT) for b in out.values()),flat(supply,engine.OIL_OUT)],p.b.ask('films',x),f'used {seed}')
    def test_damage(self):
        """Reports of all kinds one after the other, on new and on used cars."""
        hurt=0
        for seed in self.seeds:
            r=random.Random(seed+500);p=Pair(self,used(r,.2) if seed%2 else None,seed)
            for n in range(6):
                x=report(r)
                if r.random()<.5:
                    row={j:(10**r.uniform(2,5),r.uniform(0,.003),False) for j in r.sample(list(SPOTS),4)};p.a.heard(row,4.);p.b.ask('heard',[[[j,*v[:2],0] for j,v in row.items()],4.])
                want,got=tried(lambda:p.a.damage(copy.deepcopy(x))),tried(lambda:p.b.ask('damage',x));same(self,want,got,f'seed {seed}, report {n} {x}');hurt+=len(want.get('answer',{}).get('damage',()));p.check(f'seed {seed}, report {n}')
                for _ in range(5):p.act(**work(r,p.a))
            Spec.alike(self,p,f'seed {seed}')
        self.assertGreater(hurt,20)
class Road(unittest.TestCase):
    """Both read what the engine did to the screws of the same car on a road. Python tells of rows that fell out in the order of a set, C++ in the order of the screws."""
    def test_careless(self):
        from rig import Rig
        lost=0
        for seed in [*Life.seeds][:None if 'SEEDS' in os.environ else 4]:
            r=random.Random(seed);p=Pair(self,seed=seed);ids=r.sample(list(SCREWS),60)
            for n in range(60):
                i=ids[n];a=p.a
                fits=[t for t,x in TOOLS.items() if SCREWS[i]['head'] in x['heads'] and SCREWS[i]['size'] in x['sizes']]
                p.act(op='turn',id=i,tool=r.choice(fits),turns=r.choice((-.3,-1,-100)))
            rig=Rig(p.a,30.);p.b.ask('tables');lib.assembly_board(p.b.p)
            for n in range(12):
                rig.world.car_input(rig.i,[r.uniform(-.1,.1),.6,0.,3,0.,0.,0.,0.]);rig.world.world_step(.5);got=p.b.take(rig.world,rig.i);want=p.a.take(rig.world,rig.i);loads=rig.world.car_joint_feedback(rig.i);p.a.heard(loads,.5)
                off=[i for i in want if i in PARTS];same(self,[off,sorted(want[len(off):])],[got[0],sorted(got[1])],f'seed {seed}, {n}');lost+=len(want);heard=p.b.ask('heard',[[[j,*map(float,v[:3])] for j,v in p.a.by_joint(loads).items()],.5]);same(self,[[j,*map(float,v)] for j,v in p.a.loads.items()],heard,f'seed {seed}, {n} loads');p.check(f'seed {seed}, {n}')
            same(self,p.a.damage({}),p.b.ask('damage',{}),f'seed {seed} damage');p.check(f'seed {seed} after');Spec.alike(self,p,f'seed {seed}')
        self.assertGreater(lost,0)
class Fit(unittest.TestCase):
    def test_what_keeps_a_car_from_racing(self):
        """Car.faults() leaves out all that only warns; the rest is what the whole inspection says, in the same words and order."""
        r=random.Random(11);n=0
        for k in range(int(os.environ.get('SEEDS',6))*5):
            a=Assembly(used(r,r.choice((0.,.02,.1,.3))))
            if r.random()<.3:a.set['fuel']=0.
            if r.random()<.4:a.mark(r.choice([i for i in PARTS if a.on[i]]),r.choice(('bent','broken')),.9)
            want=[dict(part=p.get('part'),text=p['text']) for p in a.inspect()['problems'] if p['level']=='stop'];n+=bool(want);c=arena.Car('x',2,owner='l');c.assembly=a;self.assertEqual(c.faults(),want)
        self.assertGreater(n,3)
    def test_who_only_looks_sees_the_car_itself(self):
        """The garage answers from a copy with numbers of C++ (sight.Still): every field, and every list in the same order, as from the car, on used and hurt cars in the middle of work and after drives."""
        ready=0;page=lambda x:json.loads(json.dumps(plain(x)),parse_int=float)          # as a page reads it: 4 and 4.0 are one number there. An adjuster set to 4 is 4.0 after every save
        def told(c):
            for f in (sight.state,lambda c:sight.state(c,True),lambda c:c.inspect(),sight.moves,sight.report,look.look,look.stance,sight.beside):yield tried(lambda:f(c))
        for seed in range(int(os.environ.get('SEEDS',8))*2):
            r=random.Random(seed+90);a=Assembly(used(r,.2) if seed%4 else None,seed)
            for n in range(3):
                if seed%4 and n:a.age(use(r),r.choice((None,1.)));tried(lambda:a.damage(report(r)));a.heard({j:(10**r.uniform(2,5),r.uniform(0,.003),False) for j in r.sample(list(SPOTS),4)},4.)
                if seed>1:
                    for _ in range(8*n):tried(lambda:a.act(work(r,a)))
                before=sight.still(a);got=[*told(sight.seen(before))];self.assertEqual(sight.still(a),before)
                for x,y in zip(told(a),got):same(self,page(x),page(y),f'seed {seed}, {n}')
                ready+=sight.seen(before).inspect()['ready']
        self.assertGreater(ready,2)
    def test_an_answer_depends_on_the_car_alone(self):
        """The air at 250 km/h is kept for the next who asks. A car that differs from the last one only in what holds it up gets its own answer, whoever was asked first."""
        cars=[Assembly() for _ in range(3)];cars[1].harm['damper.rl']=dict(kind='bent',amount=.5);cars[2].set['damper_gas.fl']*=1.4;q=.5*1.1989*(250/3.6)**2;own=[]
        for a in cars:a.cache=None;b=engine.air_areas(a.spec(),250/3.6,springs=True);own.append([q*b['down']*b['front'],q*b['down']*(1-b['front'])])
        self.assertEqual(len({round(x[0],1) for x in own}),3,own)
        for n in (0,1,2,1,0):
            for c in (cars[n],sight.seen(sight.still(cars[n]))):np.testing.assert_allclose(c.inspect()['sheet']['downforce_250'],own[n],rtol=0,atol=1e-3)
class Pits(unittest.TestCase):
    """The crew of the race, which works while the others go on. pit.py says what it has to do."""
    def test_orders(self):
        """The same order carried out by pit.work() and by the crew of the race."""
        r=random.Random(3);kinds={}
        for n in range(int(os.environ.get('SEEDS',6))*6):
            saved=used(r,r.choice((.02,.1,.3)));a=Assembly(copy.deepcopy(saved));b=Twin(saved)
            order=dict(tyres=r.random()<.6,repair=r.random()<.6,fuel=r.choice((None,0.,3.4,200.)))
            if r.random()<.6:order['compound']=r.choice(('Hard','Soft','Wet'))
            if r.random()<.6:order['work']=[r.choice((dict(op='adjust',id=(i:=r.choice([*ADJUST])),value=ADJUST[i]['max']),dict(op='swap',id=r.choice(('rim.fl','tyre.rr','wing','disc.fr','nothing'))),dict(op='swap',id='tyre.fl',variant='soft'),work(r,a),dict(op='measure',id='lash.1i1'))) for _ in range(r.randrange(1,4))]
            fuel,need=r.uniform(0,90),r.uniform(0,90);car,jobs,add,seconds,left=pit.work(a,copy.deepcopy(order),fuel,need);got=b.ask('pit',[order,fuel,need])
            # Which of several missing parts Python names first is chance.
            first=lambda l:['Fit something first' if x.startswith('Fit ') and x.endswith(' first') else x for x in l]
            same(self,[car.save(),jobs,add,seconds,first(left)],[*got[:4],first(got[4])],f'{n} {order}');kinds['left' if left else 'done']=kinds.get('left' if left else 'done',0)+1
        self.assertGreater(min(kinds.get(k,0) for k in('left','done')),3,kinds)
    def test_a_refit_worked_out_ahead(self):
        """In slices while the old car goes on or at once: the same world, bit for bit."""
        a=Assembly();spec=engine.pack(a.spec());w=engine.World();i=w.car_add(spec)
        for j,x in a.installed_joints().items():w.car_joint(i,arena.spot(j),x)
        w.car_input(i,(0,0,.65));w.world_step(.5);new=Assembly();new.act(dict(op='service',scope=[],variants={'tyre.fl':'soft'},adjusters={'pressure.rr':1.9}));spec=engine.pack(new.spec());spec[engine.SPEC['fuel']]=30.
        def row(burnt,height=3.):return np.concatenate([[1,0,burnt,height,0],spec])
        for ahead in (0,1):
            c=w.world_copy();left=8000
            for n in range(20):
                if ahead and left:left=c.car_refit_ahead(i,row(0.),900)
                c.world_step(.025)
            if ahead:self.assertEqual(left,0);self.assertEqual(c.car_refit_ahead(i,row(.01),0),0);self.assertEqual(c.car_refit_ahead(i,row(.01,4.),0),8000);self.assertEqual(c.car_refit_ahead(i,row(0.),8000),0)
            c.car_refit_whole(i,row(.01));said=[]
            for _ in range(20):said.append(np.concatenate([engine.pack(c.car_state(i),engine.STATE),np.ravel(c.car_joints(i))]).tolist());c.world_step(.025)
            self.assertAlmostEqual(said[0][engine.STATE['fuel'].start],29.99,places=9);states=(states if ahead else [])+[said]
        self.assertEqual(*states)
        for bad in (row(-1.),row(0.)[:-1],np.concatenate([[1<<16],row(0.)[1:]])):
            with self.assertRaises(ValueError):w.car_refit_whole(i,bad)
    def drive(self,**order):
        random.seed(5);r=arena.Room(True,None);r.log=lambda *_:None;c=arena.Car('me',2,owner='local');r.cars.append(c);other=arena.Car('other',3,owner='else');r.cars.append(other)
        for x in r.cars:x.study();r.place(x)
        r.world.car_remove(c.car);c.car=r.world.car_add(c.spec,c.box_s,pit.SIDE,0.)
        for j,x in c.joints.items():r.world.car_joint(c.car,j,x)
        r.board(c);c.refresh(r.world);r.run='racing';r.step();r.call(c,pit.check(order));c.stop={**c.stop,'state':'in','station':c.box_s};return r,c,other
    def test_the_race_goes_on(self):
        """While the engine of the serviced car is worked out nobody waits, and it leaves with exactly what its parts give."""
        r,c,other=self.drive(tyres=True,compound='Soft',repair=True,fuel=8.);c.assembly.worn['main_shell.3l']=.3;c.hand_over();states=[];s=[]
        for n in range(4000):
            r.step();s.append(other.s);b=c.bay
            if not c.stop:break
            states.append((b['told'],b['solved'],b['ready']))
        self.assertEqual(states[0],(True,False,False));solving,resting=states.count((True,False,False)),states.count((True,True,False));self.assertGreater(solving,1);self.assertEqual(resting,8)
        self.assertAlmostEqual(n*arena.TICK,c.stops*52.5,delta=.1);self.assertTrue(all(b>a+.1 for a,b in zip(s,s[1:]) if a<arena.LENGTH*arena.LAPS-300 and other.finish is None))
        done=c.assembly;self.assertEqual({done.variant['tyre.'+x] for x in CORNERS},{'soft'});want=engine.pack(done.spec());got=np.array(c.spec);keep=[*range(*engine.SPEC['fuel'].indices(9999)),*range(*engine.SPEC['disc_mass'].indices(9999)),*range(*engine.SPEC['pad_depth'].indices(9999))];want[keep]=got[keep]
        self.assertLess(np.max(abs(want-got)/np.maximum(1,abs(want))),1e-3)
    def test_the_tape_knows_a_stop(self):
        """The seconds round the moment in which the car leaves, driven once more from a copy of the world: the refit is done at once there, and the same comes out."""
        import again
        r,c,_=self.drive(tyres=False,repair=False,fuel=5.);t=again.tape(r)
        for n in range(1200):
            left=c.stops;t.keep(c);r.step()
            if c.stops>left:at=r.t
            if c.stops and r.t>at+2:break
        k=again.Kept(t,c,at,r.t);self.assertTrue(k.whole);w=k.world_copy();names=[]
        for tick in k.steps:
            for name,given,more in tick:names.append(name);getattr(w,name)(*given,**more)
        self.assertEqual(names.count('car_refit_whole'),1);self.assertEqual(engine.pack(w.car_state(c.car),engine.STATE).tolist(),engine.pack(r.world.car_state(c.car),engine.STATE).tolist())
    def test_run_into_in_the_box(self):
        """What breaks while the crew works is new work: it looks again, and the car waits for it."""
        r,c,_=self.drive(tyres=True,repair=True,fuel=0.);[r.step() for _ in range(2000)];self.assertTrue(c.bay['ready']);c.assembly.mark('rim.fl','bent',.5);c.hand_over()
        while c.stop and c.stop['left']>arena.TICK/2:r.step()
        n=0
        while c.stop and n<400:r.step();n+=1
        self.assertGreater(n,8);self.assertEqual(c.stops,1);self.assertNotIn('rim.fl',c.assembly.harm)
if __name__=='__main__':unittest.main()
