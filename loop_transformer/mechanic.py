"""The mechanic: what a body with two hands does in the garage, on the engine's solver (engine/hands_work.cpp).

This file hands the catalogue to the solver, turns the words of an agent and the movements of a person into its few hand movements, writes what the
hands have done into the car (assembly.py), and says what hands and eyes notice. It decides nothing: what comes off, what is in the way and how a
screw turns are laws of the solver.
"""
import ctypes as C, json, math, re, threading, time
from functools import lru_cache,wraps
from pathlib import Path
import numpy as np
import engine, kept, sight
from assembly import Assembly,PARTS,SCREWS,USERS,VARIANT,ADJUST,PAD_DEPTH,CORNERS,catalogue
from parts.tables import GAUGES
from internals import rider
from masses import drawn
from slack import ON
from parts import BOOK,threads
from parts.solids import form,forms,rotation
from parts.handtools import TOOLS,PLACES

D,I,P,V=C.c_double,C.c_int,C.POINTER(C.c_double),C.c_void_p
_lib=engine._lib
for _n,_r,_a in [('unseen',D,[V,I]),('unseen_from',D,[V,P]),('before',I,[V,P]),('sleeve',None,[V,I,P]),('bent',None,[V,I,P]),('barred',I,[V,I]),('stance',None,[V,P,P,I,P]),('new',V,[P]),('free',None,[V]),('part',I,[V,P,P,I,P,I]),('need',None,[V,I,I]),('screw',I,[V,I,I,P]),('tool',I,[V,P,P,I]),('box',None,[V,P]),('set_part',None,[V,I,I,P]),
                 ('lay_screw',None,[V,I,I]),('bind',I,[V,V,I]),('lift',None,[V,D]),('body',None,[V,D,D]),('second',None,[V,D,D,D,D,D]),('lifts',D,[V]),('busy',I,[V]),('stop',None,[V]),('do',I,[V,I,I,I,I,P]),('lead',None,[V,P,D,D]),('step',None,[V,D]),('read',I,[V,P]),('read_second',I,[V,P]),
                 ('changed',I,[V,I,C.POINTER(I),P,I]),('way',I,[V,I,P]),('room',I,[V,I,I,D,P]),('gap',D,[V,I,P]),('metal',D,[V,P,I]),('spot',I,[V,I,P,P]),('twin',None,[V,I,I]),('swapped',I,[V]),
                 ('yard',None,[V,P]),('order',None,[V,I,D]),('store',I,[V,P,I]),('shown',D,[V,I]),('shows',I,[V,I,D]),('show',None,[V,C.POINTER(I),I,D]),('touches',None,[V,I,P]),('takes',D,[V,I,I]),('manages',I,[V,I,P]),('rests',I,[V,I]),('low',D,[V,I]),('dragged',I,[V]),('broad',I,[V,I]),('takes_two',I,[V,I]),('called',I,[V,C.POINTER(I)]),('share',None,[V,I])]:
    _f=getattr(_lib,'work_'+_n);_f.restype,_f.argtypes=_r,_a
def _p(a):return a.ctypes.data_as(P)
def row(*x):return np.array([float(v) for v in np.hstack(x)])

# ---------- the catalogue as numbers ----------
def quaternion(m):
    """w x y z of a rotation matrix with columns."""
    w=math.sqrt(max(0.,1+m[0,0]+m[1,1]+m[2,2]))/2
    if w>1e-3:return np.array([w,(m[2,1]-m[1,2])/4/w,(m[0,2]-m[2,0])/4/w,(m[1,0]-m[0,1])/4/w])
    k=int(np.argmax(np.diag(m)));q=np.zeros(4);a,b=(k+1)%3,(k+2)%3;x=math.sqrt(max(1e-12,1+m[k,k]-m[a,a]-m[b,b]))/2;q[0]=(m[b,a]-m[a,b])/4/x;q[1+k]=x;q[1+a]=(m[a,k]+m[k,a])/4/x;q[1+b]=(m[b,k]+m[k,b])/4/x;return q
def turn_of(q):
    w,x,y,z=q;return np.array([[1-2*(y*y+z*z),2*(x*y-w*z),2*(x*z+w*y)],[2*(x*y+w*z),1-2*(x*x+z*z),2*(y*z-w*x)],[2*(x*z-w*y),2*(y*z+w*x),1-2*(x*x+y*y)]])
def dense(p,i,step=.013):
    """Points on triangles, close enough together that a finger does not pass between them."""
    a,b,c=p[i[:,0]],p[i[:,1]],p[i[:,2]];l=np.sqrt(np.max([((b-a)**2).sum(1),((c-b)**2).sum(1),((a-c)**2).sum(1)],0));n=np.minimum(2**np.ceil(np.log2(np.maximum(l/step,1))).astype(int),64);out=[(a+b+c)/3]
    for k in np.unique(n):
        m=n==k;u,v=np.array([(x/k,y/k) for x in range(k+1) for y in range(k+1-x)]).T[:,:,None,None];out.append((a[m]+(b[m]-a[m])*u+(c[m]-a[m])*v).reshape(-1,3))
    q=np.concatenate(out);g=np.floor((q-q.min(0))/(step*.8)).astype(np.int64);_,k=np.unique((g[:,0]*100003+g[:,1])*100003+g[:,2],return_index=True);return q[k]
@lru_cache(1)
def panels():
    """The parts that are drawn from the car model, as they are delivered: their points in the car's frame, and whether they have a shape of their own for each version."""
    out={}
    for i,l in drawn().items():
        i={'#wipers':'windscreen'}.get(i,i);p=PARTS.get(i)
        if not p:continue
        for only,faces in l:
            if only and p['default'] not in only or not len(faces):continue
            q=out.setdefault(i,[[],True]);q[0].append(dense(faces.reshape(-1,3).astype(float),np.arange(3*len(faces)).reshape(-1,3)));q[1]&=bool(only)
    return {i:(np.concatenate(l),own) for i,(l,own) in out.items()}
HEADS=dict(hex=0,nut=1,socket=2,torx=3,cross=4)
IDS=list(PARTS)+['']                      # the last one is what no part claims of the body
BASE=IDS[0]                              # the first in the catalogue, which everything else is built on
AT={i:k for k,i in enumerate(IDS)}
SCREW_IDS=list(SCREWS);SCREW_AT={i:k for k,i in enumerate(SCREW_IDS)}
TOOL_IDS=[t['id'] for t in TOOLS];TOOL_AT={i:k for k,i in enumerate(TOOL_IDS)}
@lru_cache(1)
def drawings():
    """For every part: its row for the solver, its pieces and its points, all in its own frame."""
    def flat():l=[*drawn_up().values()];return dict(rows=np.array([r for r,_,_ in l]),pieces=np.concatenate([f for _,f,_ in l]),points=np.concatenate([c for _,_,c in l]),ends=np.cumsum([(len(f),len(c)) for _,f,c in l],0))
    t=kept.table('drawings',flat);out={};a=b=0
    for i,r,(e,g) in zip(IDS,t['rows'],t['ends'].tolist()):out[i]=(r,t['pieces'][a:e],t['points'][b:g]);a,b=e,g
    return out
def drawn_up():
    catalogue();out={};model=panels()
    for i in IDS:
        p=PARTS.get(i);f=np.zeros((0,19));c=np.zeros((0,3));at=np.zeros(3);q=np.array([1.,0,0,0])
        if p is None or 'glb' in p['mesh']:
            c,own=model.get(i,(c,False))
            if len(c):at=np.array(p['pos'],float) if own else (c.min(0)+c.max(0))/2;c=np.ascontiguousarray(c-at)
            elif p:at=np.array(p['pos'],float);f=np.array([form(0,(0,0,0),np.eye(3),np.array(BOOK.box[i][0])/2)])       # drawn as a child of something else: a block of its size
        else:f=np.array(forms(p['mesh']));at=np.array(p['pos'],float);q=quaternion(rotation(p['rot']))
        body=(p or {}).get('body','chassis');group=int(body[6:])+1 if body.startswith('wheel.') else 0
        out[i]=(row((p or {}).get('mass',99),at,q,(p or {}).get('explode',(0,0,0)),group,-1),f,c)
    return out

@lru_cache(1)
def standard():
    """A car as delivered, only to have one on the bench: its screws come from the real one, see Shop.hold."""
    return kept.table('standard',lambda:dict(spec=engine.pack(Assembly().spec())))['spec']
_first=threading.Lock()
def ready():
    """What every bay needs and what is the same for all of them. It takes seconds, so the server does it before somebody opens the garage."""
    with _first:drawings();standard()

# ---------- words ----------
NOTES='none done far blocked held sits heavy full empty nothing wrong stalls spins clicks out broke stretched fell shut stays loose lost under home seated ends off beyond slips stiff low bears'.split()
SURFACES=('mat','mat2','floor','back','scrap','cart','bench')      # to put things on
SCREW_WHERE='in the car,in the tray,in the hand,in the socket,on the floor,in the bag'.split(',')
OPS=dict(go=0,take=1,release=2,put=3,stow=4,fetch=5,pull=6,fit=7,set_on=8,turn=9,socket=10,scale=11,lift=12,shake=13,hold=14,off=15,wait=16,rub=17,load=18)
TOOL,PART,SCREW,CONTROL=1,2,3,4
STEP=1/30                                 # s between two pictures of the work
BAD={'far','blocked','held','sits','heavy','full','empty','nothing','wrong','stalls','spins','broke','fell','lost','under','off','beyond','slips','low','bears'}      # where a list of steps stops

STORE=json.loads((Path(__file__).resolve().parent/'parts/store.json').read_text(encoding='utf-8'))
def delivery(i):
    """How long the store takes for a part, or for 'car', in s of the clock of the bay. The times are estimates, see parts/store.json."""
    k=i.split('.')[0];return 60.*STORE['minutes'].get(k,STORE['groups'].get(PARTS[i]['group'],STORE['other']) if i in PARTS else STORE['other'])

def alone(f):
    """One caller at a time in a garage: its engine keeps lists that also a question changes, and the page asks while the mechanic works."""
    @wraps(f)
    def locked(self,*a,**k):
        with self.lock:return f(self,*a,**k)
    return locked

class Shop:
    """One garage: the car on the lift, the room, and one mechanic."""
    def __init__(self,car,kept=None):
        self.lock=threading.RLock();ready();self.trying,self.no_room=None,set();d=drawings();self.w=_lib.work_new(_p(row(*[PARTS['hub.'+c]['pos'] for c in CORNERS])));self.owner_of={}
        for b in PLACES['room']:_lib.work_box(self.w,_p(row(b)))
        for n in ('box','mat','mat2','floor','back','scrap'):_lib.work_yard(self.w,_p(row(PLACES[n])))
        for i in IDS:r,f,c=d[i];_lib.work_part(self.w,_p(r),_p(f),len(f),_p(c),len(c))
        for i,p in PARTS.items():
            for n in p['needs']:_lib.work_need(self.w,AT[i],AT[n])
        for s in SCREWS.values():
            _lib.work_screw(self.w,AT[s['part']],AT[s['onto']],_p(row(s['pos'],s['axis'],HEADS[s['head']],s['size'],s['length'],s['pitch'],s['diameter'])))
        for t in TOOLS:f=np.array(t['forms']);_lib.work_tool(self.w,_p(row(t['row'])),_p(f),len(f))
        self.buf=np.zeros(256);self.rows=np.zeros((6000,13));self.known={};self.boxes={};self.boxed=time.monotonic_ns()//10**6;self.van={};self.passed=0.;self.car_came=False;self.load=np.zeros(200);self.extra=[];self.felt={};self.at=0.;self.landed=self.fell=None;self.line=[];self.world=engine.World();self.world.car_add(standard());self.sync(car,kept)
        for b in (kept or {}).get('boxes',()):
            if (b['part'],b['variant']) in VARIANT:self.deliver(b['part'],b['variant'],car,b)
        if 'car' in (kept or {}):self.deliver_car(kept['car'])
        self.seen=self.changed(0)[0]
    def __del__(self):
        if getattr(self,'w',None):_lib.work_free(self.w);self.w=None
    # ---------- the car and the solver ----------
    def sync(self,car,kept=None):
        """What is on the car now, and where everything else lies. Called again when something else changed the car, such as a race."""
        kept=kept or {};out=[];lies=kept.get('parts',{})
        for i in PARTS:
            now=self.on(car,i)
            if self.known.get(i)==now:continue
            self.known[i]=now;gone=car.harm.get(i,{}).get('kind')=='lost' and not car.on[i];there=now is False and not gone and i in lies
            _lib.work_set_part(self.w,AT[i],0 if now is True else 4|AT[now]<<4 if now else 1 if there else 3,_p(row(lies[i])) if there else None)
            if now is False and not gone and not there:out.append(i)
        for i in sorted(out,key=lambda i:-PARTS[i]['mass']):self.lay(AT[i],'mat')
        for j,v in car.screws.items():
            now=v[0]>0
            if self.known.get(j)!=now:_lib.work_lay_screw(self.w,SCREW_AT[j],0 if now else 1);self.known[j]=now
        self.hold(car)
        if 'lift' in kept:_lib.work_lift(self.w,kept['lift'])
    def hold(self,car):
        """Give the screws of the car to the engine, where the hands turn them. The solver of the hands knows which parts are there, so to the bench all of them are."""
        t=car.tables();t[0][:,ON]=1.;t[2]=[];t[9]=[];self.world.car_hold(0,t)
        if _lib.work_bind(self.w,self.world._w,0):raise ValueError('The engine has not all the screws')
    @staticmethod
    def on(car,i):
        """True on the car, the part it still sits on when that is off, or False."""
        return True if car.on[i] else car.kit.get(i,False)
    def lay(self,k,where):
        for n in (where,'mat','mat2','floor','back','scrap'):
            at=row(np.zeros(7))
            if _lib.work_spot(self.w,k,_p(row(PLACES[n])),_p(at)):_lib.work_set_part(self.w,k,1,_p(at));return
        _lib.work_set_part(self.w,k,3,None)
    def keep(self):
        """Where things are, for the next time the garage opens."""
        return dict(parts={IDS[int(r[1])]:[round(float(x),4) for x in r[3:10]] for r in self.changed(0)[1] if r[0]==PART and r[2]==1 and r[1]<len(PARTS)},lift=round(self.frame()['lift'],4),
            boxes=[dict(self.boxes[int(r[1])],at=[round(float(x),4) for x in r[3:10]]) for r in self.changed(0)[1] if r[0]==PART and r[1]>=len(IDS) and r[2] in (1,2)]+[dict(self.boxes[k],left=round(t,1)) for k,t in self.van.items() if k>=0],
            **({'car':round(self.van[-1],1)} if -1 in self.van else {}))
    def changed(self,since):
        mark=I(0);n=_lib.work_changed(self.w,int(since),C.byref(mark),_p(self.rows),len(self.rows));return mark.value,self.rows[:n].copy()
    def works(self,tall,kilos=None):
        """How tall (m) and heavy (kg) the mechanic is: arms, shoulders and legs go with the height, strength with the weight."""
        _lib.work_body(self.w,tall,kilos or 24.5*tall*tall)
    def lifts(self):
        """How many kg he lifts off the floor, with the helper when there is one."""
        return _lib.work_lifts(self.w)
    def dragged(self):
        """Whether the last screw turned hard before its head was down."""
        return _lib.work_dragged(self.w)>0
    WHY={1:'The {} is too heavy for one. {} helps me.',2:'The {} is too heavy for one hand while the other turns its screws. {} holds it.',3:'The {} is too wide for one. {} takes the other side.',4:'The {} has to be turned over. {} helps me.'}
    def calls(self):
        """The sentence with which the other one is asked to come, once for each time; None when nobody is asked."""
        if not self.two:return
        why=C.c_int();i=_lib.work_called(self.w,C.byref(why))
        if i>=0:return self.WHY[why.value].format(PARTS[self.part_of(i)]['name'][0].lower()+PARTS[self.part_of(i)]['name'][1:],self.partner)
    partner='My colleague'
    def takes_two(self,i):
        """Whether it is too much for one body, and the two who are here can do it."""
        return _lib.work_takes_two(self.w,AT[i])>0
    def broad(self,i):
        """Whether it takes two to lay it down without letting it fall."""
        return _lib.work_broad(self.w,AT[i])>0
    two=False                                                # whether somebody helps
    def helper(self,tall,kilos=None,at=(-2.6,3.4,2.4)):
        """Somebody who stands by at x, z, yaw and helps with what is too heavy for one."""
        _lib.work_second(self.w,tall,kilos or 24.5*tall*tall,*at);self.two=True
    def him(self):
        b=self.second();return dict(body=b[:6],tall=b[7],hands=[dict(at=b[13+26*h:20+26*h],kind=int(b[37+26*h]),i=int(b[38+26*h])) for h in range(2)]) if b else None
    def frame(self):
        """The pose as race/pose.js has it."""
        n=_lib.work_read(self.w,_p(self.buf));b=self.buf[:n].tolist();hands=[];self.line=b
        if b[73] and b[73]>(self.landed or (0,0))[1]:self.landed=(int(b[74]),b[73]);self.fell=self.landed[0] if b[73]>1.6 else self.fell
        for h in range(2):x=b[11+26*h:37+26*h];hands.append(dict(at=x[:7],bend=x[7:24],kind=int(x[24]),i=int(x[25])))
        j=b[63:];return dict(body=b[:6],tall=b[95],lift=b[6],spin=b[7:11],hands=hands,job=dict(on=j[0]>0,tool=int(j[1]),screw=int(j[2]),torque=j[3],angle=j[4],went=b[87],easy=b[88]),note=NOTES[int(j[5])],who=[int(j[6]),int(j[7])],value=j[8],time=j[9])
    def second(self):
        """The one who helps, in numbers as work_read_second has them; empty when there is nobody."""
        return self.buf[:_lib.work_read_second(self.w,_p(self.buf))].tolist() if self.two else []
    def step(self,dt):
        _lib.work_step(self.w,dt)
        if self.van:self.store()
    def store(self):
        """What is on its way, s of work of the bay until it is here: {number of the box, or -1 for another car: s}."""
        n=_lib.work_store(self.w,_p(self.load),99);b=self.load;van={int(b[2+2*k]):float(b[3+2*k]) for k in range(n)}
        if van.keys()!=self.van.keys():self.boxed+=1
        self.van=van;self.passed=float(b[0]);self.car_came=b[1]>0
    def unseen(self,arms=True):
        """How much of what the hands work on the mechanic's eyes do not see, 0 to 1."""
        return _lib.work_unseen(self.w,int(arms))
    def unseen_from(self,p):
        """The same for somebody who stands at p, with the mechanic's own body in the way."""
        return _lib.work_unseen_from(self.w,_p(row(p)))
    def before(self):
        """The places that the mechanic looks at, and what is before each: None, 'tool', 'arm' or a part."""
        o=np.zeros((64,5));n=_lib.work_before(self.w,_p(o));return [(r[:3].tolist(),float(r[3]),{-1:None,-2:'tool',-3:'arm'}.get(int(r[4])) if r[4]<0 else self.part_of(int(r[4]))) for r in o[:n]]
    def takes(self):
        """About how long each part takes to come off and to go on, in minutes of the clock of the bay."""
        return {i:[round(_lib.work_takes(self.w,AT[i],on)/60) for on in (0,1)] for i in PARTS}
    def low(self,i):
        """How high the lowest point of a part on the car is over the floor when the car is down, in m; far up when it is not on the car."""
        return _lib.work_low(self.w,AT[i])
    def touches(self,h):
        """How hand h touches what it holds, in m: the gap of the palm, of thumb and fingers, and how deep a bone is in it. None for an empty hand."""
        o=np.zeros(7);_lib.work_touches(self.w,h,_p(o));return None if o[0]>8.9 and o[1]>8.9 else o.tolist()
    def bent(self,h):
        """How far a wrist is bent, rad: up or down, and sideways."""
        x=np.zeros(2);_lib.work_bent(self.w,h,_p(x));return abs(float(x[0])),abs(float(x[1]))
    def sleeve(self,h):
        """How far the middle of forearm and upper arm is from the car, in m, and which part that is."""
        o=np.zeros(4);_lib.work_sleeve(self.w,h,_p(o));return [(float(o[k]),IDS[int(o[2+k])] if o[2+k]>=0 else None) for k in (0,1)]
    def stance(self,body,p,h):
        """Whether somebody could stand like this (x, z, yaw, high, lean) with the wrist of hand h at p: strain of the arm in m, the ground (0 free, 1 under something, 2 not), what back or head would be in, what the arm would go through."""
        o=np.zeros(4);_lib.work_stance(self.w,_p(row(body)),_p(row(p)),h,_p(o));who=lambda k:None if k<0 else self.part_of(int(k)) or 'the bodywork'
        return float(o[0]),int(o[1]),who(o[2]),who(o[3])
    def barred(self,h):
        """The part that the arm of hand h goes through as he stands, whichever way the elbow swings; None if there is a way round."""
        k=_lib.work_barred(self.w,h);return self.part_of(k) or 'the bodywork' if k>=0 else None
    @property
    def busy(self):return bool(_lib.work_busy(self.w))
    def stop(self):_lib.work_stop(self.w)
    def id(self,kind,k):return TOOL_IDS[k] if kind==TOOL else self.part_of(k) if kind==PART else SCREW_IDS[k] if kind==SCREW else 'control'
    def here(self,i):return any(r[0]==PART and r[1]==AT[i] and r[2]!=3 for r in self.changed(0)[1])      # in the workshop, on the car or off it
    def lying(self):
        """What lies in the workshop by itself: (part, True for a new one, 'old' for an exchanged one, None for the car's own; where it is, x and z)."""
        out=[]
        for r in self.changed(0)[1]:
            if r[0]!=PART or r[2]!=1:continue
            k=int(r[1]);i=self.part_of(k);b=self.boxes.get(k)
            out.append((i,(True if b['new'] else 'old') if b else None,(float(r[3]),float(r[5]))))
        return out
    def part_of(self,k):return IDS[k] if k<len(IDS) else self.boxes[k]['part']
    def named(self,f):
        """What the last note is about: (kind, id)."""
        k,i=f['who'];return (k,self.id(k,i) if k and i>=0 else '')
    def touched(self):
        """Whether write() has anything to write."""
        return bool(self.extra) or any(r[0]==SCREW or r[0]==PART for r in self.changed(self.seen)[1])
    def write(self,car):
        """Write into the car what the hands did since the last time. Returns what changed on it."""
        self.seen,rows=self.changed(self.seen);out={}
        def add(c):
            for k,v in c.get('changed',{}).items():out.setdefault(k,{}).update(v)
        while self.extra:add(self.extra.pop(0))
        k=_lib.work_swapped(self.w);box=self.boxes.get(k);fresh=box if box and box['new'] else None
        if fresh:old=car.variant[box['part']]
        was={j:tuple(car.screws[j]) for r in rows if r[0]==SCREW for j in (SCREW_IDS[int(r[1])],)}
        turned=car.turned(self.world,0) if was else []
        if turned:add(car.changed(screws=turned))
        for j in turned:
            v=car.screws[j];old=was.get(j,v);self.known[j]=v[0]>0
            if hasattr(car,'count'):
                car.count('turns',abs(v[0]-old[0]))
                if old[2]<.8*SCREWS[j]['torque']<=v[2]:car.count('tightened')
        now={}
        for r in rows:
            if r[0]==PART and r[1]<len(PARTS):i=IDS[int(r[1])];now[i]=True if r[2]==0 else IDS[int(r[10])] if r[2]==4 and r[10]<len(PARTS) else False
        moved=[i for i in now if now[i]!=self.known[i]]
        for i in moved:                                         # what came off, with all that sits on it
            if now[i] is False and self.known[i]:add(car.act(dict(op='remove',id=i,**{'with':[n for n in moved if now[n]==i]})))
        for i in moved:
            if now[i] is False or self.known[i] and now.get(self.known[i],0) is not False or now[i] is not True and now[i] in moved and now[now[i]] is False and self.known[i] is True:continue
            new=fresh and fresh['part']==i;held={f:(list(car.screws[f]),car.marks.get(f),car.tired.get(f),car.bedded.get(f)) for f in PARTS[i]['fasteners'] if not(new and SCREWS[f]['onto']==i)}
            if self.on(car,i)==now[i]:continue
            add(car.act(dict(op='fit',id=i,**(dict(onto=now[i]) if now[i] is not True else {}),**(dict(new=True,variant=fresh['variant']) if new else {}))))
            for f,(v,*more) in held.items():                     # some were started before this was noted
                if v[0]<=0:continue
                car.screws[f][:]=v
                for of,x in zip((car.marks,car.tired,car.bedded),more):
                    if x is None:of.pop(f,None)
                    else:of[f]=x
        unpacked=fresh and fresh['part'] not in moved and not car.on[fresh['part']]
        if unpacked:add(car.act(dict(op='unpack',id=fresh['part'],variant=fresh['variant'])))
        if moved or unpacked:
            for n in PARTS:self.known[n]=self.on(car,n)
            for f in SCREWS:
                if self.known[f]!=(car.screws[f][0]>0):self.known[f]=car.screws[f][0]>0;_lib.work_lay_screw(self.w,SCREW_AT[f],0 if self.known[f] else 1)
            self.hold(car)
        if fresh:fresh.update(new=False,variant=old);self.boxed+=1
        return out
    # ---------- parts from the store ----------
    def deliver(self,i,variant,car,kept=None):
        """A new part in its box. It comes with the van when its time is over, and has to be fitted like any other."""
        variant=variant or car.variant.get(i)
        if (i,variant) not in VARIANT:raise ValueError('The store does not have this')
        if len(self.boxes)>=60:raise ValueError('There is no room for more boxes. Fit some of the parts first')
        r,f,c=drawings()[i];r=r.copy();r[0]=VARIANT[i,variant].get('mass',r[0]);r[12]=-1;k=_lib.work_part(self.w,_p(r),_p(f),len(f),_p(c),len(c));_lib.work_twin(self.w,k,AT[i])
        self.boxes[k]=dict(part=i,variant=variant,new=not kept or kept['new']);self.boxed+=1
        if kept and 'at' in kept:_lib.work_set_part(self.w,k,1,_p(row(kept['at'])))
        else:_lib.work_order(self.w,k,kept['left'] if kept else delivery(i));self.store()
        return k
    def deliver_car(self,left=None):
        """Another car. The van that brings it takes the old one along."""
        self.store()
        if -1 in self.van:raise ValueError('Another car is on its way already')
        _lib.work_order(self.w,-1,delivery('car') if left is None else left);self.store()
    # ---------- hand movements ----------
    def do(self,op,hand=0,kind=0,i=-1,*a):
        x=np.zeros(8);x[:len(a)]=a
        if _lib.work_do(self.w,OPS[op],hand,kind,i,_p(x))<0:raise ValueError('I do not know how to do that')
    def lead(self,move=(0,0,0),twist=0.,way=0.):_lib.work_lead(self.w,_p(row(move)),float(twist),float(way))
    def thing(self,what,new=False):
        """(kind, number) of a tool, part or screw by its id. `new`: the one that came from the store; 'old': the one that was exchanged."""
        if what in SCREW_AT:return SCREW,SCREW_AT[what]
        if what in TOOL_AT:return TOOL,TOOL_AT[what]
        if what in PARTS:
            if new=='old':
                k=next((k for k,b in self.boxes.items() if b['part']==what and not b['new']),None)
                if k is None:raise ValueError('It is not here')
                return PART,k
            if new:
                k=next((k for k,b in self.boxes.items() if b['part']==what and b['new']),None)
                if k is None:raise ValueError(f"There is no new {PARTS[what]['name'].lower()} here. Order it first")
                return PART,k
            return PART,AT[what]
        if what=='control':return CONTROL,0
        # People say the wheel at the rear left: what they mean is what can be taken hold of there.
        c=str(what).lower();c=c[6:] if c.startswith('wheel.') else c
        if c in CORNERS:return PART,AT[next((i+c for i in ('rim.','hub.') if self.known.get(i+c)),'upright.'+c)]
        raise ValueError(f'There is nothing here called {str(what)[:60]}')
    def holding(self,f=None):return [(h['kind'],h['i']) for h in (f or self.frame())['hands']]
    def his(self):
        """The same of the helper, who may be the only one that has it."""
        return [(h['kind'],h['i']) for h in self.him()['hands'] if h['kind']] if self.two else []
    @staticmethod
    def size_of(k,s):
        """The number of a socket or bit for the solver, when the tool has it and this extension. A size alone is a socket if there is one; 'hex 8', 'T30' and 'PH2' are bits."""
        t=TOOLS[k];x=str(s.get('size') if s.get('size') is not None else '').strip().lower();code=None
        if x:
            have={(HEADS[h] if HEADS[h]>1 else 0,n) for h,n in t['fits']};m=re.fullmatch(r'(hex|key|bit|t|torx|ph|cross)?[ -]*(\d+(?:\.\d+)?)(?: ?mm)?',x)
            want={None:(0,2,3,4),'t':(3,),'torx':(3,),'ph':(4,),'cross':(4,)}.get(m[1],(2,)) if m else ();code=next((n for n in ((c,float(m[2])) for c in want) if n in have),None)
            if code is None:
                l=[f"{('','','hex ','T','PH')[c]}{n:g}{' mm' if c<3 else ''}" for c,n in sorted(have)];raise ValueError(f"{t['name']}: there is {', '.join(l) or 'no socket'}")
            code=code[1]+1000*code[0]
        e=float(s.get('extension') or 0)/1000
        if e and e not in t['extensions']:raise ValueError(f"{t['name']}: the extensions are {', '.join(f'{1000*n:.0f}' for n in t['extensions'])} mm" if t['extensions'] else f"{t['name']} takes no extension")
        return code
    def free_hand(self,kind,wish=None):
        if wish in ('left','right'):return int(wish=='left')
        h=self.holding();first=1 if kind==PART else 0
        return first if not h[first][0] else 1-first
    def hand_of(self,kind=None,wish=None):
        """The hand that holds a thing of this kind."""
        if wish in ('left','right'):return int(wish=='left')
        return next((n for n,(k,_) in enumerate(self.holding()) if k and (kind is None or k in kind)),0)
    def begin(self,s,car):
        """Start one step of a mechanic, as an agent writes it (STEPS). Returns what is to be said when it is done: a function of the last frame, or None."""
        do=s.get('do');wish=s.get('hand');f=self.frame();h=self.holding(f)
        def point(w):
            if isinstance(w,(list,tuple)) and len(w)==2:return (float(w[0]),0.,float(w[1])),False,(0,-1)
            if w=='lift':return (1.86,1.25,.06),True,(0,-1)
            if w in SURFACES:                      # to the edge that is nearest
                a,z,c,e,y=PLACES[w];b=f['body'];m=.25;return (min(max(b[0],a+m),c-m),max(.4,y+.07),min(max(b[1],z+m),e-m)),y>.3,(0,-1)
            t=self.thing(w,bool(s.get('new')));i=self.part_of(t[1]) if t[0]==PART else None;t=next((x for x in h if i and x[0]==PART and self.part_of(x[1])==i),t);p=self.where(t);return p,True,t        # who has one of them in the hand means that one
        if do=='go':
            # `crouch`, 0 to 1: how far down in the knees, here or there.
            low=max(0.,min(1.,float(s.get('crouch') or 0)));b=f['body'];at,near,_=point(s['to'] if s.get('to') is not None else [b[0],b[1]]);self.do('go',0,0,-1,*((at[0],low,at[2]) if not near else at),1 if near else 0)
        elif do=='look':
            at,_,t=point(s.get('at'));self.do('go',0,*t,*at,1);return lambda f:self.see(t,car)
        elif do=='take':
            self.fell=None
            t=self.thing(s.get('what'),s.get('new'));n=self.free_hand(t[0],wish)
            if t[0]==SCREW:self.do('fetch',n,SCREW,t[1],1 if s.get('new') else 0)
            else:
                size=self.size_of(t[1],s) if t[0]==TOOL else None
                self.do('take',n,*t,1 if wish in ('left','right') else 0,t[0]==PART and self.boxes.get(t[1],{}).get('new',0),bool(s.get('over')))
                if size is not None:self.do('socket',n,0,-1,size,float(s.get('extension') or 0)/1000)
        elif do=='socket':
            n=self.hand_of((TOOL,),wish)
            if h[n][0]!=TOOL:raise ValueError('Take a tool first')
            size=self.size_of(h[n][1],s)
            if size is None:raise ValueError('Which size?')
            self.do('socket',n,0,-1,size,float(s.get('extension') or 0)/1000)
        elif do=='set':self.do('scale',self.hand_of((TOOL,),wish),0,-1,float(s['torque']))
        elif do=='on':
            t=self.thing(s.get('screw'));n=h.index(t) if t in h else self.hand_of((TOOL,),wish) if any(k in (TOOL,SCREW) for k,_ in h) and not s.get('fingers') else self.free_hand(SCREW,wish);self.trying=t[1] if h[n][0]==TOOL and TOOLS[h[n][1]]['reads'] else None;self.do('set_on',n,*t)
        elif do=='turn':
            snug=s.get('until')=='snug'               # with a light hand, until it sits
            x=float(s['turns']) if s.get('turns') is not None else 99. if s.get('until') in ('click','snug') else -99. if s.get('until')=='out' else None
            if x is None or not math.isfinite(x):raise ValueError("turn needs turns (minus loosens), or until: 'click', 'snug' or 'out'")
            self.do('turn',0,0,-1,x,15. if snug else 0.)
            if snug:return lambda f:'It did not move, it sits already' if f['job']['went']/math.tau<AT_ONCE else f"It sat after {amount(f['job']['went']/math.tau)}"
            if s.get('turns') is not None and x>0:return pulled
        elif do=='pull':
            t=self.thing(s.get('part'));d=s.get('direction') or (0,0,0);self.do('pull',0,*t,*map(float,d))
        elif do=='fit':t=self.thing(s.get('part'));t=next((x for x in [*h,*self.his()] if x[0]==PART and self.part_of(x[1])==s['part']),t);self.do('fit',0,*t)
        elif do=='put':
            w=s.get('what');to=s.get('where')
            held=[x for x in h if x[0]];t=held[0] if w is None and held else self.thing(w) if w else (0,-1);t=next((x for x in [*held,*self.his()] if x[0]==t[0]==PART and self.part_of(x[1])==self.part_of(t[1])),t)
            carries=next((n for n,x in enumerate(h) if x[0]==TOOL),None)
            if t[0]==CONTROL:
                if t not in h:raise ValueError('The switch of the lift is not in my hand')
                self.do('release',h.index(t));return lambda f:'The switch hangs in its place again'
            if t[0]==SCREW and to=='tool':
                if t not in h:raise ValueError('Take the screw into a hand first')
                self.do('load',h.index(t))
            elif t[0]==SCREW and to in (None,'bag'):self.do('stow',h.index(t) if t in h else carries if carries is not None else 0)
            else:
                p=PLACES.get({'tray':'cart'}.get(to,to) if t[0]==SCREW else to or 'mat') if not isinstance(to,(list,tuple)) else None
                if isinstance(to,(list,tuple)) and len(to)==2:         # beside a point, on whatever surface is there
                    x,z=map(float,to);p=next(((max(a,x-.5),max(b,z-.5),min(c,x+.5),min(d,z+.5),y) for a,b,c,d,y in (PLACES[n] for n in ('cart','bench','mat','mat2')) if a<=x<=c and b<=z<=d),(x-.5,z-.5,x+.5,z+.5,0))
                if not p or to=='room':raise ValueError('Put it on mat, mat2, floor, cart or bench, or a screw into the bag or tray')
                self.do('put',0,*t,p[0],0,p[1],p[2],0,p[3],p[4],bool(s.get('over'))+2*bool(s.get('together')))      # together: only where both can lay it down
        elif do=='drop':self.do('release',{'right':0,'left':1}.get(wish,2))
        elif do=='off':
            f=self.frame()['job'];x=f['screw'];feel=f['on'] and f['tool']>=0 and not TOOLS[f['tool']]['reads'] and f['went']/math.tau>AT_ONCE and car.screws[SCREW_IDS[x]][1]>0;self.do('off')
            if feel:return lambda _:'It is tightened by feel. No torque wrench fitted there' if x in self.no_room else 'It is tightened by feel, not with a torque wrench'
        elif do=='lift':self.do('lift',0,0,-1,float(s['height']))
        elif do=='shake':
            t=self.thing(s.get('part'));part=self.part_of(t[1]);x=self.slack(part,car);self.do('shake',0,*t,min(x,.02))
            if not car.on.get(part):return lambda f:'It is off the car, and moves as a whole'
            return lambda f:f"It moves {x*1000:.1f} mm and knocks" if x>.0001 else 'It is firm. Nothing moves or knocks'
        elif do=='measure':
            t=self.thing(s.get('part') or GAUGES[s['gauge']]['part'] if s.get('part') or s.get('gauge') in GAUGES else s.get('part'));n=self.hand_of((TOOL,),wish);k=h[n]
            if k[0]!=TOOL or not TOOLS[k[1]].get('gauge'):raise ValueError('Take a gauge first')
            self.do('hold',n,0,-1,*self.where(t));tool=TOOLS[k[1]]['name'];return lambda f:self.measure(tool,t,s.get('gauge'),car)
        elif do=='adjust':
            a=ADJUST.get(s.get('id'))
            if not a:raise ValueError('There is no such adjuster. The manual names them')
            x=float(s['value']);n=abs(x-car.set[a['id']])/(a['step'] or 1);self.do('rub',0,0,-1,*self.on_part(a['part'],a['pos']),min(40.,1.5+.4*n),.004)
            def set_(f):
                r=car.act(dict(op='adjust',id=a['id'],value=x));self.extra.append(r);return f"{a['name']} stands at {car.set[a['id']]:g} {a['unit']}".rstrip()
            return set_
        elif do=='wait' and s.get('for')=='delivery':
            if not self.van:raise ValueError('Nothing is on its way')
            self.do('wait',0,0,-1,-1.);return lambda f:self.arrived()
        elif do=='wait':self.do('wait',0,0,-1,min(60.,max(0.,float(s.get('seconds',1)))))
        else:raise ValueError('A step is one of '+', '.join(STEPS))
        return None
    def arrived(self):
        self.store();return 'The van is here'+(f'. {len(self.van)} still to come' if self.van else '')
    def perform(self,s,car,frame=None):
        """One step from beginning to end. `frame` is called after every STEP seconds, and again when it is over. Returns what was noticed."""
        t=self.frame()['time']
        try:tell=self.begin(s,car)
        except (KeyError,TypeError) as e:raise ValueError(f"The step {s.get('do')} needs {e}" if isinstance(e,KeyError) else 'This step is not written the right way') from None
        while True:
            self.step(STEP);f=self.frame()
            if frame:frame(f)
            if not self.busy:break
            if f['time']-t>900:self.stop();raise ValueError('This takes too long')
        out=dict(step=s,seconds=round(f['time']-t,1),ok=f['note'] not in BAD,note=f['note'],who=self.named(f));said=spoken(self,f)
        if tell and out['ok']:said='. '.join(x for x in (said,tell(f)) if x)
        if said:out['said']=said
        return out
    def on_part(self,i,pos):
        """Where a place of the car is now, by the part that it is on."""
        r=next(x for x in self.changed(0)[1] if x[0]==PART and x[1]==AT[i]);at,q=drawings()[i][0][1:4],drawings()[i][0][4:8]
        return tuple(map(float,r[3:6]+turn_of(r[6:10])@(turn_of(q).T@(np.array(pos)-at))))
    def where(self,t):
        _,r=self.changed(0);r=next(x for x in r if x[0]==t[0] and x[1]==t[1]);p=r[3:6]
        if t[0]==PART and t[1]<len(IDS):
            _,f,c=drawings()[IDS[t[1]]];q=turn_of(r[6:10]);m=(c.min(0)+c.max(0))/2 if len(c) else np.average(f[:,1:4],axis=0);p=p+q@m
        return tuple(map(float,p))
    # ---------- what eyes, hands and gauges tell ----------
    def slack(self,i,car):
        """Play in m that a hand feels at a part: that of its own joints, and of everything that carries it."""
        def joints(n):
            """How far a part can move at each thing that it is screwed to: what holds it at one end does not hold the other."""
            ends={};[ends.setdefault(SCREWS[f]['onto'],[]).append(f) for f in PARTS[n]['fasteners'] if SCREWS[f]['onto']!=n]
            def play(l):
                tight=[car.screws[f][1] for f in l if car.screws[f][3]>0];need=sum(SCREWS[f]['torque']/(SCREWS[f]['nut']*SCREWS[f]['diameter']*1e-3) for f in l)
                return .0003+min(max(0.,SCREWS[f]['turns']-car.screws[f][0])*SCREWS[f]['pitch']*1e-3 for f in l) if sum(tight)<.04*need else 0.
            return {o:play(l) for o,l in ends.items()}
        hangs=lambda n:n!=BASE and not PARTS[n]['needs'] and not joints(n);seen,todo,x=set(),[i],0.
        while todo:
            n=todo.pop()
            if n in seen or not car.on.get(n):continue
            seen.add(n);own=joints(n)
            if own:x+=max(own.values());todo+=[o for o in own if not hangs(o)] or list(own)      # a link sits firmly at its fixed end
            elif not hangs(n):todo+=PARTS[n]['needs']
            else:
                # Nothing of its own holds it: it hangs between the links that are screwed to it, and moves as far as the loosest lets it.
                links=[u for u in USERS.get(n,()) if car.on[u] and len(joints(u))>1];seen.update(links)
                if links:x+=max(max(joints(u).values()) for u in links);todo+=[o for u in links for o in joints(u) if o!=n]
        return x
    def eyes_over(self,l):
        """Works out which of these parts show, all at once, for the questions to shows() that follow."""
        l=[AT[i] for i in dict.fromkeys(l)];_lib.work_show(self.w,(I*len(l))(*l),len(l),SEEN)
    def shows(self,i,car):
        """What eyes learn of a part from where the mechanic stands: whether it is open to them at all, its damage in a word, its wear, and the screws that are not in or stand off."""
        open_=bool(_lib.work_shows(self.w,AT[i],SEEN));h=car.harm.get(i)       # what stands before it hides its faults
        return open_,sight.hurt(h) if h and h['kind']!='repaired' and h['amount']>=.005 else None,car.worn.get(i,0.),[f for f in PARTS[i]['fasteners'] if car.on[i] and (lambda v,s:v[3]<=0 or v[0]<s['turns'])(sight.screw(f,car.screws[f]),SCREWS[f])]
    def rests(self,i):
        """Whether it would stay in its place without a screw and without a hand."""
        return bool(_lib.work_rests(self.w,AT[i]))
    def manages(self,i):
        """Whether one body can hold it in its place until the first screw does, with all that sits on it, and its weight in kg."""
        ok=_lib.work_manages(self.w,AT[i],_p(self.load));return bool(ok),self.load[0]
    def effort(self,i):
        """About how long it takes to get a part off, in s."""
        return _lib.work_takes(self.w,AT[i],0)
    def see(self,t,car):
        if t[0]==SCREW:
            j=SCREW_IDS[t[1]];v=sight.screw(j,car.screws[j]);s=SCREWS[j]
            if v[3]<=0:return 'It is broken off'
            if v[0]<=0:return 'It is not in'
            return f"{s['name']}, {s['head']} {s['size']} mm"+('. Its head stands off' if v[0]<s['turns'] else '. Its head sits flat. How tight it is shows only to a tool')
        if t[0]!=PART:return ''
        if t[1] in self.boxes:b=self.boxes[t[1]];return PARTS[b['part']]['name']+', '+('new, from the store' if b['new'] else 'the old one, off the car')
        if t[1]>=len(PARTS):return ''
        i=IDS[t[1]];p=PARTS[i];out=[p['name']]
        if not car.on[i]:out.append('off the car')
        open_,hurt,w,off=self.shows(i,car)
        if not open_:out.append('hardly to be seen from here')
        if open_ and hurt:out.append(hurt)
        if open_ and w>.15:out.append('little worn' if w<.4 else 'half worn' if w<.7 else 'nearly worn out' if w<.95 else 'worn out')
        if off:out.append('not in or standing off: '+', '.join(SCREWS[f]['name'].lower()+' '+f for f in off[:6]))
        on=[PARTS[n]['name'].lower() for n in USERS.get(i,()) if car.on[n]]
        if on:out.append('on it: '+', '.join(on[:8]))
        marks=[f"{a['name'].lower()} at {car.set[k]:g} {a['unit']}".rstrip() for k,a in ADJUST.items() if a['part']==i and a['kind'] in ('thread','hole','click')]
        if marks and open_:out.append('; '.join(marks[:6]))
        return '. '.join(out)
    def measure(self,tool,t,gauge,car):
        if gauge:
            if GAUGES[gauge]['tool']!=tool:raise ValueError(f"This needs the {GAUGES[gauge]['tool'].lower()}")
            r=car.act(dict(op='measure',id=gauge))['measured'];return f"{GAUGES[gauge]['name']}: {r['value']} {r['unit']}, wanted {r['low']} to {r['high']}"
        i=self.part_of(t[1]);b=self.boxes.get(t[1]);worn=(0. if b['new'] else b.get('worn',1.)) if b else car.worn.get(i,0.)
        if tool=='Work lamp':return self.see(t,car)
        if tool!='Vernier caliper':raise ValueError(f'The {tool.lower()} does not measure this')
        deep=LINING.get(i.split('.')[0])
        if deep:return f"{deep[0]} {deep[1]*(1-worn)*1000:.1f} mm, new {deep[1]*1000:.0f} mm"
        _,f,c=drawings()[i];s=np.sort(solid_size(i))[::-1]*1000;return 'About '+' x '.join(f'{x:.0f}' for x in s)+' mm'
for _n,_f in list(vars(Shop).items()):           # every way in; `perform` is a list of them and lets others in between
    if isinstance(_f,property):setattr(Shop,_n,property(alone(_f.fget)))
    elif callable(_f) and not isinstance(_f,staticmethod) and _n not in ('__init__','__del__','perform'):setattr(Shop,_n,alone(_f))

@lru_cache(None)
def solid_size(i):
    _,f,c=drawings()[i]
    if len(c):return np.ptp(c,axis=0)
    lo,hi=[],[]
    for r in f:e=np.abs(np.array(r[4:13]).reshape(3,3).T)@np.array(r[13:16]);lo.append(r[1:4]-e);hi.append(r[1:4]+e)
    return np.max(hi,0)-np.min(lo,0)
LINING={'pad_inner':('Lining',PAD_DEPTH),'pad_outer':('Lining',PAD_DEPTH)}
STEPS='go look take socket set on turn pull fit put drop off lift shake measure adjust wait'.split()

# How a screw feels when it breaks loose. An arm is no gauge, so these are words and no numbers.
LOOSENS='It turns without any force','It comes loose easily','It comes loose with some force','It is tight and breaks loose with a pull','It is very tight and breaks loose with a jerk','It breaks loose only with the whole weight on the bar'
def amount(turns):
    """An angle as an arm knows it."""
    return next((w for x,w in ((.06,'a little'),(.18,'about an eighth of a turn'),(.37,'about a quarter of a turn'),(.62,'about half a turn'),(.88,'almost a whole turn'),(1.25,'about a turn'),(1.75,'about one and a half turns')) if turns<x),f'about {turns:.0f} turns')
AT_ONCE=.012                              # turns, about 4 degrees: less is the give of wrench and arm
SEEN=.15                                # share of the looks at it that have to meet it before a part shows how it is (estimate)
MARKS=(1,1.5,2,3,4,5,7,10,15,20,30,40,50,70,100,150,200,300,400,500)
def pulled(f):
    """What an arm says of its own pull: no scale, so only to about a fifth (estimate)."""
    v=f['job']['torque'];return f"I pull with about {min(MARKS,key=lambda x:abs(math.log(x/v)))} N·m" if v>.8 else ''
def before_click(f):
    """What the arm felt before the wrench clicked, from the turns that the screw really made."""
    w,e=f['job']['went']/math.tau,f['job']['easy']/math.tau
    if w<AT_ONCE:return 'It clicked at once'
    return f'It moved {amount(w)} further' if e<.06 else f'It turned lightly for {amount(e)[6:] if amount(e).startswith("about ") else amount(e)}, then got tight within {amount(w-e)}'
def called(shop,kind,k):
    if kind==TOOL:it=TOOLS[k]['name'].split(',')[0];return it[:1].lower()+it[1:]
    if kind==PART:return PARTS[shop.part_of(k)]['name'].lower() if shop.part_of(k) else 'the bodywork'
    if kind==SCREW:return SCREWS[SCREW_IDS[k]]['name'].lower()+' '+SCREW_IDS[k]
    return 'the switch of the lift' if kind==CONTROL else ''
def spoken(shop,f):
    """A note of the solver in words."""
    n=f['note'];v=f['value'];it=called(shop,*f['who'])
    if shop.trying is not None:(shop.no_room.add if n in ('blocked','far') else shop.no_room.discard)(shop.trying);shop.trying=None       # does a torque wrench fit there
    It=it[:1].upper()+it[1:];kind,k=f['who']
    if n in ('done','out') and kind==SCREW and v>0:return LOOSENS[sum(v>x for x in (1,6,25,90,250))]+('. The screw is out' if n=='out' else '')
    if n in ('done','none'):return ''
    if n=='far' and v:h=int(v)-1;return f"My hands do not get there while my {('right','left')[h]} hand holds {called(shop,*shop.holding(f)[h])}"
    if n=='stalls' and f['job']['tool']<0:return 'It turns no further with the fingers'
    if n=='bears':return 'The car stands on it. It has to be raised first'
    if n=='low':return f'{It} lies under the car. The car has to be raised first'
    if n=='beyond':return f"The scale of the {it} goes from {TOOLS[k]['least']:g} to {TOOLS[k]['most']:g} N·m"
    if n=='nothing' and kind==SCREW:return f'{It} is not in its hole, and I do not have it in my hand'
    if n=='sits' and (kind,k) in shop.holding(f):return f'{It} is still on. "drop" lets go of it'
    return dict(far='My hands do not get there',blocked=f'There is no room: {it} is in the way' if it else 'There is no room for it',held=f'It does not move. {It} is still in',sits=f'{It} is still on',
        heavy=f'Too heavy for one person, about {v:.0f} kg',full=f'My hand is full: {it}' if it else 'There is no free place there',empty='It is not in my hand' if it else 'My hand is empty',nothing=f'{It} is not there' if it else 'There is no tool on a screw',
        wrong=f'This does not fit {it}',stalls=f'It does not turn. I pull with about {v:.0f} N·m',spins='The wheel turns with it',clicks=f'Click at {v:.3g} N·m. {before_click(f)}',out='The screw is out',broke='The screw broke',slips='All at once it gives way and turns round without any hold',stiff='It turns hard all the way, though its head is not down yet',
        stretched='It turns and gets no tighter',fell=f'{It} fell',stays='It stays there by itself, but no screw holds it',lost='It is not here',under=f'{It} is under the car' if it else 'Somebody stands under the car',
        seated=f'{It} is in its place',ends='It goes no further',off='It is off already').get(n,n)
