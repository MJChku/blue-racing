"""A moment of a drive, kept so that the engine can run it once more.

While a person drives, `Tape` keeps a copy of the engine's world once per second and everything the engine was told since: what every car did
with its controls, what came loose, the water under the wheels. When something happens, the seconds before it stay. After the drive the same
seconds can run again from that copy, and nothing is estimated in it: the engine gives the same motion to the last bit. `what_if` changes one
thing and lets the built-in driver steer. The copies live in memory only, so they are gone when the game is closed: the engine has no way to
write its world to a file.
"""
import hashlib,math,threading
from collections import OrderedDict
from copy import copy
import numpy as np
from assembly import Assembly,CORNERS
from circuit import LENGTH,index
from driver import HALF,HEAD,LINE,clip
from engine import HELD,HOLD,SPEC,World,pack,size
from native import Handle,fault,lib,load,ok
import racing
TICK=.025
BEFORE,AFTER=6.,2.5                           # seconds kept on both sides of a moment
SLOWER=10/3.6;EARLIER=.5
CHANGES=('hands','slower','earlier','tyres','dry')      # what one can ask; `hands` changes nothing but who steers
TOLD={'car_add','car_remove','car_respec','car_input','car_joint','car_joint_clamp','car_adjust','car_hands','car_clutch','car_starter','car_mount_rates','car_seat','car_hold','world_air','world_step','car_feel','car_joint_feedback'}      # the last two empty a register in the engine

BROKEN={'car_joint','car_joint_clamp','car_mount_rates','car_respec','car_adjust','car_seat','car_hold','car_refit_whole'}      # how the game tells the engine what came loose or bent

class Tape:
    """Stands in front of the engine's world and passes everything on. The tape itself is in C++ (game/room/tape.hpp) and hears the race there; of the calls from here it only counts the numbers."""
    def __init__(self,world):self.world=world;self._t=Handle(lib.tape_new(),lib.tape_free);self.calls=OrderedDict();self.count=0
    n=property(lambda self:lib.tape_at(self._t))
    def __getattr__(self,name):
        f=getattr(self.world,name)
        if name not in TOLD:return f
        def tell(*x,**y):
            r=f(*x,**y);self.count+=1;self.calls[self.count]=(name,tuple(v.copy() if isinstance(v,np.ndarray) else v for v in x),y);lib.tape_made(self._t,self.count,name=='world_step')
            if len(self.calls)%256==0:
                old=lib.tape_oldest(self._t)
                while self.calls and next(iter(self.calls))<old:self.calls.popitem(last=False)
            return r
        self.__dict__[name]=tell;return tell                             # the next call finds it without asking
    def keep(self,car):
        """Between two steps. `car` is the car of the person, as Python knows it."""
        ok(lib.tape_keep(self._t,self.world._w,car.driver._c))
def tape(room):
    if not isinstance(room.world,Tape):room.world=Tape(room.world)
    return room.world

class Kept:
    """The seconds round one moment."""
    def __init__(self,tape,a,t,now,cars=()):
        """At `now`, a moment that was at t on the same clock."""
        k=lib.tape_cut(tape._t,tape.n-round((now-t)/TICK))
        if not k:raise fault()
        self._k=Handle(k,lib.kept_free);d=load(lib.kept_told(self._k,0));self.at,self.whole=d['at'],d['whole'];self.calls={k:tape.calls[k] for k in d['made']};self.said=None
        self.car=copy(a);self.car.driver=racing.Driver(None,own=Handle(lib.kept_driver(self._k),lib.mind_free));self.car.pilot=None;self.car.events=[];self.car.stop=None;self.wide=float(np.abs(a.spec[SPEC['hull']][[0,3]]).max());self.done={};self.cars=[copy(c) for c in cars if not c.gone and c is not a]
    def world_copy(self):w=object.__new__(World);w._w=lib.kept_world(self._k);return w
    @property
    def steps(self):
        """All calls of these seconds, tick by tick: (name, what was given, by name)."""
        if self.said is None:
            def said(c):
                if type(c) is int:return self.calls[c]
                name,car,v=c
                return (name,(v[0],) if name=='world_step' else (car,) if name in('car_remove','car_feel','car_joint_feedback') else (car,np.array(v)) if name in('car_respec','car_adjust','car_refit_whole') else (car,int(v[0]),v[1:]) if name=='car_seat' else (car,_tables(v)) if name=='car_hold' else (car,v[0]) if name in('car_clutch','car_starter') else (car,tuple(v) or None),{})
            self.said=[[said(c) for c in l] for l in load(lib.kept_told(self._k,1))['steps']]
        return self.said
    def run(self,change=None):
        """The same seconds again: `change` None is exactly what happened. Returns rows of [t, s, y, v, wheels off the road, slide in degrees] and what was touched."""
        w=self.world_copy();me=copy(self.car);me.car=self.car.car;d=me.driver=copy(self.car.driver);rows=[];hit=None;k=me.car;self.blow={}
        me.back=me.stop=me.direct=None;me.mode='Balanced';me.refresh(w);ours=lambda c:c[1] and c[1][0]==k
        steps=self.steps
        def say(calls):
            for name,x,y in calls:
                if name=='car_input' and change=='dry':x=(x[0],(*x[1][:4],0.,0.,0.,0.))
                getattr(w,name)(*x,**y)
        if change is None:
            for calls in steps:say(calls);hit=self.note(w,me,rows,hit)
            return rows,hit
        # What the person did at each place, so that a car with another speed does it at the same place and not at the same time.
        was,_=self.run();self.blow={};s0=was[0][1];          # the blows of that run stay with it: a touch of the road would count as the crash
        mark=next((r[1] for r in was if r[0]>=0),was[-1][1]);own=[next(c[1][1] for c in calls if c[0]=='car_input' and ours(c)) for calls in steps];feet=[]
        hands=(0.,0.,0.)
        for calls,u in zip(steps,own):
            for name,x,_ in calls:
                if name=='car_hands' and x[0]==k:hands=x[1]
            feet.append((hands[1],hands[2]) if hands else (u[1],u[2]))
        S,V=[r[1] for r in was],[r[3] for r in was];i=0;brakes=[j for j,f in enumerate(feet[:self.at+1]) if f[1]>.15]
        start=None
        if brakes:                                  # the braking that led to the moment: the last one that began before it
            start=brakes[-1]
            while start-1 in brakes or start-2 in brakes:start-=1
        if change=='tyres':self.renew(w,me)
        w.car_hands(k,None);w.car_clutch(k,0.);w.car_starter(k,False);d.wheel,d.gas,d.brake=me.steering,*feet[0];d.forget();d.extra=None;d.sliding=d.easing=d.spun=False;d.gear=0;d.aim=None;d.wide=0.
        off=clip(me.y,1.5-HALF[index(me.s)],HALF[index(me.s)]-1.5)-LINE[index(me.s)];lost=0
        # What broke after the moment broke in the crash that these hands may avoid. It stays out; what came loose before it remains loose.
        for n in range(len(steps)+round(2/TICK)):
            if n>=len(steps) and me.s>mark+25:break
            say([c for c in steps[n] if c[0]!='world_step' and not (ours(c) and (c[0] in('car_input','car_hands','car_clutch','car_starter') or n>=self.at and c[0] in BROKEN))] if n<len(steps) else [])
            while i<len(S)-1 and S[i]<me.s:i+=1
            past=me.s>=mark;j=index(me.s+me.v*.1);off*=math.exp(-TICK/1.5);target=clip(LINE[j]+off,1.3-HALF[j],HALF[j]-1.3)
            goal=min(d.goal(me)*.9,me.v+.5) if past else V[i]-(SLOWER if change=='slower' else 0.)
            wheel,gas,brake=d.drive(me,max(0.,goal),target,HEAD[j])
            if not past:
                gas,brake=feet[i]
                if change=='slower':a=(V[min(len(V)-1,i+4)]-V[i])/(4*TICK);gas,brake=(clip(gas+.25*(goal-me.v),0.,1.),0.) if a>-1 and me.v<goal+.3 else (0.,clip(d.skill.press(max(0.,-a+1.5*(me.v-goal))),0.,1.))
                if change=='earlier' and start is not None and me.s>=S[start]-EARLIER*V[start] and i<=start:gas,brake=0.,max(f[1] for f in feet[start:start+12])
            depths=me.depths if n>=len(steps) else own[n][4:]
            w.car_input(k,(wheel,gas,brake,0.,*(depths if change!='dry' else (0.,)*4)));w.world_step(TICK);hit=self.note(w,me,rows,hit);d.sense(me,TICK)
        return rows,hit
    def note(self,w,me,rows,hit):
        me.refresh(w);slide=math.degrees(abs(math.atan2(me.side,me.ahead))) if me.speed>4 else 0.;rows.append([(len(rows)+1-self.at)*TICK,me.s,me.y,me.v,me.offroad,slide])
        for i,other,closing,impulse,*_ in w.world_events():
            if me.car not in (int(i),int(other)):continue
            other=int(other) if int(i)==me.car else int(i);t=rows[-1][0];h=self.blow.get(other)
            if not h or t-h['last']>.12:h=self.blow[other]=dict(t=t,impulse=0.,closing=0.,other=other,v=me.v)
            h['impulse']+=impulse;h['last']=t;h['closing']=max(h['closing'],min(closing,h['impulse']/max(1.,.25*(me.dry_mass+me.raw['fuel']))))     # as Room.contacts judges it
            if h.get('ahead') is None and other>=0:h['ahead']=(float(w.car_state(other)['s'])-me.s+LENGTH/2)%LENGTH-LENGTH/2>0
            if h['closing']>(3. if other==-2 else .8) and (hit is None or h['closing']>hit['closing']):hit=h
        return hit
    def frames(self):
        """Every car twenty times per second, in the words of the page, for its replay."""
        w=self.world_copy();out=[];cars=[copy(c) for c in (self.car,*self.cars)]
        for n,calls in enumerate(self.steps):
            for name,x,y in calls:getattr(w,name)(*x,**y)
            if n%2:continue
            row=[]
            for c in cars:
                try:c.refresh(w);row.append(dict(c.telemetry(),**(dict(limiter=c.redline) if c is cars[0] else {})))
                except IndexError:pass                               # not on the track any more
            out.append(dict(clock=round((n+1-self.at)*TICK,3),cars=row))
        return out
    def renew(self,w,me):
        """The same tyres with all their rubber, as warm as the worn ones were."""
        c=Assembly(me.assembly.save());spec=np.array(me.spec,float)
        for k in CORNERS:c.worn['tyre.'+k]=0.;c.tread_marks.pop('tyre.'+k,None)
        new=pack(c.spec())
        for key in SPEC:
            if key.startswith('tyre_'):spec[SPEC[key]]=new[SPEC[key]]
        for key in ('fuel','engine_health'):spec[SPEC[key]]=me.raw[key]
        spec[SPEC['tyre_temp']]=me.raw['carcass_temp']
        if me.free:spec[SPEC['tc_on']]=0.;spec[SPEC['esc_gain']]=0.
        if me.bare:spec[SPEC['abs_on']]=0.
        w.car_respec(me.car,spec,tyres=range(4))
    def what_if(self,change):
        """One change, and what became of the moment. The first question also checks that the engine repeats what was recorded."""
        if change not in CHANGES:raise ValueError('Choose one of '+', '.join(CHANGES))
        if not self.whole:raise ValueError('The seconds before this moment were not kept in full, so the engine cannot run it again')
        for c in dict.fromkeys(('was','hands',change)):
            if c not in self.done:rows,hit=self.run(None if c=='was' else c);self.mark=next(r[1] for r in rows if r[0]>=0) if c=='was' else self.mark;self.done[c]=outcome(rows,hit,self.mark,self.wide)
        return self.done['was'],self.done['hands'],self.done[change]
def _tables(v):
    """The ten tables of World.car_hold(), which the tape keeps in one row behind their lengths."""
    out=[];at=10
    for n,name in zip(v[:10],HOLD):wide=size(HELD[name]);out.append(np.reshape(v[at:at+int(n)*wide],(-1,wide)));at+=int(n)*wide
    return out
def outcome(rows,hit,mark,body):
    there=min(rows,key=lambda r:abs(r[1]-mark));edge=min(HALF[index(r[1])]-abs(r[2]) for r in rows)-body;wide=max(r[4] for r in rows)
    return dict(result='behind' if hit and hit.get('ahead') is False else 'contact' if hit else 'off' if wide>=2 else 'slide' if max(r[5] for r in rows)>12 else 'held',kmh=round(there[3]*3.6),closing=round(hit['closing']*3.6) if hit else 0,hit_t=round(hit['t'],1) if hit else None,edge=round(max(0.,edge),1),slide=round(max(r[5] for r in rows)),
                rows=[[round(r[0],2),round(r[1],1),round(r[2],2),round(r[3]*3.6,1)] for r in rows[::4]],last=[round(rows[-1][1],3),round(rows[-1][2],3)])

# ---------- what stays until the next drive ----------
_kept=OrderedDict();_lock=threading.Lock();_busy=threading.Semaphore(1)
def name(owner):return hashlib.sha256(owner.encode()).hexdigest()[:40]+'.json'       # the same name as the owner's file in the garage
def keep(owner,drive,moments):
    with _lock:
        _kept[name(owner)]=(drive,moments);_kept.move_to_end(name(owner))
        while len(_kept)>8:_kept.popitem(last=False)
def kept(file,drive,k):
    """The moment number k of this drive, or None when its memory is gone."""
    with _lock:was=_kept.get(file)
    return was[1][k] if was and was[0]==drive and type(k) is int and 0<=k<len(was[1]) else None
def again(file,drive,k,change):
    m=kept(file,drive,k)
    if not m:return None
    with _busy:return m.what_if(change)
