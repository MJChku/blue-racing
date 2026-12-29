"""Authoritative local race rooms. No browser can submit a position or elapsed time.

A room owns one physics world. Every car in it comes from an assembled build, and drivers only move the controls."""
import json, sqlite3, traceback, math, random, re, secrets, time, threading, weakref
from pathlib import Path
from collections import deque
from concurrent import futures
from concurrent.futures import ThreadPoolExecutor
from circuit import LENGTH, STEP, center, height, bend, index, section, np
from room_paths import data_path, host_engine
host_engine()
from engine import World, SPEC, STATE, JOINTS, AGEING, PART_ROW, pack, size
from parts import BOOK
from assembly import Assembly, ADJUST, CORNERS, JOINED, PARTS, SCREWS, VARIANT
from damage import zone_point,FELT,kind_of
from garage import Garage
from look import Look,KITS,fallen,fitted,LOOSE_JOINTS,PANELS_OF
from driver import MODES, LINE, HEAD, ARC, HALF, clip
import native,racing,sight
from native import C,CARS,ROOMS,Handle,LiveDict,Raw,fields,lib,listed,load,ok,text
native.open_(data_path(Path(native.folder)/'drivers',"drivers").parent)
from long_memory import Journal
from weather import day, dry_shod, felt, STANDARD
from wear import shelved,FILM
from slack import NAMES as PIECES,N_PARTS
import pit
from parts.geometry import LINK
from racing import Driver,Pilot,Skill,Weather,known,learn

LAPS=2
TEST_LAPS=20            # the end of a test drive that nobody ends; the tank is empty long before
OUT=1300.               # m before the line where a test drive begins, on the last straight
COLORS=['#cefa49','#fd6253','#51b8ff','#ffbd42','#ae8aff','#3ae7b2','#fe84cf','#f0f3f6','#1cd4f0','#fb9225']
RIVALS=('Ember','Ion','Vega','Atlas','Sora')
TICK=.025
LATE=.4                                     # s until the engine hears what a car is like without what it has lost, see Room.work_out()
HURT=11.            # change of speed within a fifth of a second that ends the driver's race, m/s
TRACK=np.stack([center[:,0],center[:,1],height,bend,0*bend],1)
def secret():return secrets.token_hex(20)
def room_text(value,limit,label):
    if not isinstance(value,str):raise ValueError(f'{label} must be text')
    value=value.strip()[:limit]
    if not value:raise ValueError(f'{label} is empty')
    try:value.encode('utf-8')
    except UnicodeEncodeError:raise ValueError(f'{label} must contain valid Unicode') from None
    return value
def spot(joint):
    """Engine joint number for a name such as `wheel:2`, `wheel.2` or a plain number."""
    if isinstance(joint,int):return joint
    name,_,k=re.sub(r'[.\[\]]',':',str(joint)).strip(':').partition(':')
    if name not in JOINTS:
        m=re.fullmatch(r'(\w+?)_?(\d+)',name)
        name,k=m.groups()
    at,n=JOINTS[name].start,JOINTS[name].stop-JOINTS[name].start;k=int(k or 0)
    if not 0<=k<n:raise ValueError('Unknown joint '+str(joint))
    return at+k
PLACES=('front left','front right','rear left','rear right')
FLUIDS=dict(oil_lost=(('oil_level',),1.),gear_oil_lost=(('gear_oil',),1.),brake_fluid_lost=(('brake_fluid_front',)*2+('brake_fluid_rear',)*2,1000.),coolant_lost=(('coolant',),1.))      # state: settings, and their units in a litre
SEEN_KG=.5                               # smallest part that somebody beside the road sees fall (estimate)
class Refused(ValueError):
    """A car that cannot start. `reason` tells a program what the message tells a person."""
    def __init__(self,name,faults,damaged):
        super().__init__(name+' cannot start. '+'. '.join(f['text'] for f in faults[:4])+'. Repair the car in the garage.')
        self.reason=dict(code='car_not_ready',name=name,damaged=damaged,parts=[f['part'] for f in faults if f['part']],faults=faults)
# Where each joint of the engine sits in the car, m: the middle of its screws.
JOINT_AT={}
for _s in SCREWS.values():
    if _s['joint']:JOINT_AT.setdefault(spot(_s['joint']),[]).append(_s['pos'])
JOINT_AT={j:[sum(x)/len(p) for x in zip(*p)] for j,p in JOINT_AT.items()}
def joint_group(j):return next(name for name,span in JOINTS.items() if span.start<=j<span.stop)
def joint_name(j):
    """Plain name of an engine joint, for messages."""
    for name,span in JOINTS.items():
        if span.start<=j<span.stop:
            k,n=j-span.start,span.stop-span.start
            if name in ('link_in','link_out'):return PLACES[k//5]+(' tie rod' if k%5==4 else ' suspension link')
            if n==4 and name not in ('engine_mount','shaft'):return PLACES[k]+' '+name.replace('_',' ')
            if name=='aero' and JOINED.get(f'aero.{k}'):return 'rear wing' if k==7 else PARTS[next(iter(JOINED[f'aero.{k}']))[0]]['name'].lower()
            return dict(aero='bodywork',coil_top='damper').get(name,name.replace('_',' '))
    return 'part'
def _falls(row):
    try:return {'part':joint_name(row),**fallen(row,[])}
    except (KeyError,IndexError):return {}
def _names():
    """Tells the C++ race what can break off, and where its joints sit."""
    ok(lib.game_names(json.dumps(dict(parts=N_PARTS,ear=(np.array(BOOK.box['driver_seat'][1],float)+[0.,.55,0.]).tolist(),pieces=list(PIECES),at=[JOINT_AT.get(j,(0.,.4,0.)) for j in range(size(JOINTS))],fallen=[_falls(row) for row in range(PART_ROW+len(PIECES))])).encode()))
_names();_RAW=next(off for name,_,off,_ in load(lib.game_fields(b'car')) if name=='raw')
def tuned(name):
    """The standard car with a rival crew's own small choices, the same on both sides."""
    car=Assembly();r=random.Random(name);own={}
    pair=dict(fl='fr',fr='fl',rl='rr',rr='rl',l='r',r='l')
    free=[a for a in ADJUST if re.match(r'(wing_angle|arb_blade|bump_|rebound_|pressure|map_boost|balance_bar|diff_preload|splitter_reach)',a)]
    for id in r.sample(free,min(6,len(free))):
        a=ADJUST[id];stem,_,end=id.rpartition('.')
        for x in (id,f'{stem}.{pair.get(end)}'):
            if x in ADJUST:own[x]=clip(a['default']+r.choice((-2,-1,1,2))*a['step'] if x==id else own[id],a['min'],a['max'])
    car.act(dict(op='service',scope=[],adjusters=own,variants=KITS.get(name,{})))
    return car
_rivals={}

@fields('car',_visible_engine='visible_engine',_build='build',_advice='advice',_car='car',_workload='workload')
class Car(Look):
    """The assembled car and its garage. What moves, drives and is told of it lies in C++ (game/room/car.hpp) under the same names."""
    def __init__(self,name,slot,owner=None,external=False,assembly=None):
        self._hold(Handle(lib.car_new(),lib.car_free));self._pilot=self._assembly=None;self._door=threading.RLock()
        self.name,self.owner,self.external=name,owner,external
        self.id=secret()[:10]
        self.key=secret()
        self.color=COLORS[slot%len(COLORS)]
        self.talent=.85+.025*(slot%6) if not owner else 1.
        self.luck=random.random()*1000  # where this driver misjudges
        self.last=0 if owner else math.inf
        self.camera=''
        self.messages=[]
        self.wear_base={};self.drained={}      # litres that had run out when the garage last heard of it
        self.air=felt(STANDARD)                 # in which its driver has tried it
        self.slot=slot
        self.assembly=assembly or Assembly()
        self.box_s=pit.station(slot);self.recent=[];self.saved=self.version=None      # its place in the pits; what its garage held at the start
        self.stored_tyres={}            # dry parts set aside when the crew fits loan wets
        self.report=None                        # what the garage keeps of a drive by a person
        self.peaks={}                           # for the garage: hottest values
        self.noticed,self.adjusted=None,0.      # slack screws when the engine last heard of them
        self.aged_at,self.aged_sum,self.begun=0.,0.,False;self.told_at,self.unsaid,self.pending=0.,[],None      # what the engine had added up when the parts last aged
        self.build()
    # ---------- what lies in C++ ----------
    def _hold(self,c):self._c=c;self._at=lib.car_at(c);CARS[self._at]=self
    def __copy__(self):
        """The same car with a driver of its own, to look ahead with."""
        self.assembly;new=object.__new__(Car);new.__dict__=vars(self).copy();new._hold(Handle(lib.car_twin(self._c),lib.car_free));return new
    events,lost,laps_done,visible_joints,bill,impacts,hits,preview,stop,back,mode=map(listed,('events','lost','laps_done','visible_joints','bill','impacts','hits','preview','stop','back','mode'))
    caution=listed('caution',set,sorted);bumps=listed('bumps',lambda l:{h['id']:h for h in l},lambda d:list(d.values()));direct=listed('direct',lambda x:x and tuple(x));air=listed('air',tuple)
    pit_advice=property(lambda self:self._advice or None,lambda self,v:setattr(self,'_advice',v or ''))
    car=property(lambda self:None if self._car<0 else self._car,lambda self,v:setattr(self,'_car',-1 if v is None else v))      # index in the world
    workload=property(lambda self:dict(zip(('acceleration','throttle','traffic','incident'),self._workload)))
    raw=property(lambda self:Raw(self._at+_RAW,STATE),lambda self,v:self.raw.update(v))
    fitted=property(lambda self:dict(tyres=self.tyres,fuel=self.tank))
    @property
    def owner(self):return self._owner
    @owner.setter
    def owner(self,v):self._owner=v;self.owned=bool(v)
    @property
    def driver(self):return Driver(None,own=Handle(lib.car_driver(self._c),lib.mind_free))
    @driver.setter
    def driver(self,d):lib.car_driver_set(self._c,d._c)
    @property
    def pilot(self):return self._pilot
    @pilot.setter
    def pilot(self,p):self._pilot=p;lib.car_pilot_set(self._c,p and p._c)
    @property
    def spec(self):return self._spec
    @spec.setter
    def spec(self,v):self._spec=np.ascontiguousarray(v,float);lib.car_spec_set(self._c,self._spec.ctypes.data)
    @property
    def joints(self):return self._joints
    @joints.setter
    def joints(self,v):self._joints=v;ok(lib.car_set(self._c,b'joints',json.dumps([[j,[float(y) for y in x]] for j,x in v.items()]).encode()))
    @property
    def assembly(self):
        """While nothing happens to its screws, C++ keeps count of them. Whoever asks for the assembly gets it up to date."""
        with self._door:
            if lib.quiet_wake(self._c):
                hot=self._assembly.wake(self._c);self._knocks=None;old=self._assembly.take_ages(self._c)
                if old:self.aged_sum,self.aged_at=old
                if self.owner:p=self._peaks;p['coolant_temp'],p['oil_temp'],p['disc_temp']=max(p.get('coolant_temp',0.),hot[0]),max(p.get('oil_temp',0.),hot[1]),[max(x) for x in zip(p.get('disc_temp',(0.,)*4),hot[2:])]
            return self._assembly
    @property
    def peaks(self):self.assembly;return self._peaks
    @peaks.setter
    def peaks(self,v):self._peaks=v
    @assembly.setter
    def assembly(self,v):self.assembly;self._assembly=v;self.build_=getattr(self,'build_',0)+1;self._fitted=self._knocks=None;self.heard()
    @property
    def wear_base(self):return self._wear_base
    @wear_base.setter
    def wear_base(self,v):
        def put(d):self.worn_before=d.get('wear',(0.,)*4)
        self._wear_base=LiveDict(v,put);put(v)
    @property
    def felt(self):v=load(lib.car_get(self._c,b'felt'));return v and np.array(v)
    def heard(self):
        """The C++ car hears what has changed on the assembly: what is fitted, bent and dented, and what strikes."""
        if lib.quiet_asleep(self._c):return      # then nothing has changed
        car=self._assembly;self._build=self.build_;self.harmed,self.dents,self.shed=len(car.harm),len(car.dents),bool(car.shed)
        on=bytes(map(bool,map(car.on.__getitem__,PIECES[:N_PARTS])))
        if on!=self._fitted:self._fitted=on;lib.car_fitted(self._c,on,len(on))
        knocks=[(tuple(map(float,at)),float(w),float(hz),float(kg)) for at,w,hz,kg in car.knocks.values()]
        if knocks!=self._knocks:self._knocks=knocks;ok(lib.car_set(self._c,b'knocks',json.dumps(knocks).encode()))
    def wet_fraction(self):
        """Share of the wheels that carry rain tyres."""
        return sum(self.assembly.variant.get('tyre.'+c)=='wet' for c in CORNERS)/4
    def command_lease(self):
        return 1. if self.direct is not None else 8. if self.external else 3.
    def build(self):
        """Read the assembled car: its specification, its joints and what the driver learns from it."""
        self.pending=None;self.spec=pack(self.assembly.spec())
        self.joints={spot(k):v for k,v in self.assembly.installed_joints().items()}
        self.fit();self.heard();ok(lib.car_renew(self._c,0))                    # study also prepares the current mode
    def breathe(self,air):
        """On a hotter or colder day the driver tries the car again."""
        if self.air!=felt(air):self.air=felt(air);self.ready=False
    def study(self):
        """Try the car, unless its driver knows it already. Takes about a second."""
        try:ok(lib.car_study(self._c))
        except ValueError:traceback.print_exc();self.ready=True      # a car nobody could try still starts, with a careful driver
    def fit(self):
        self.tyres,self.wet_share=self.compound(),self.wet_fraction();lib.car_fit(self._c,native.numbers([self.assembly.worn['tyre.'+c] for c in CORNERS]))
    def compound(self):
        kinds=[v['variant'] for k,v in self.assembly.state()['parts'].items() if k.startswith('tyre.') and isinstance(v,dict)]
        return '/'.join(dict.fromkeys(k.capitalize() for k in kinds)) or 'Medium'
    def feel_data(self):d=self.data();return dict(feel=d['feel']) if 'feel' in d else {}
    def stint_wear(self,key):
        raw=self.many(key);base=self.wear_base.get(key,(0.,)*4)
        if key=='wear':
            return [max(0.,end-start)/max(1e-12,1-start) for start,end in zip(base,raw)]
        return [max(0.,end-start) for start,end in zip(base,raw)]
    def settle(self,fuel=True,world=None):
        """Tell the assembly what the drive did to it: wear, heat, hits and broken joints. Once per stint."""
        f=self.raw.__getitem__
        if world is not None and self.owner:self.grow_old(world,True)
        wear=self.stint_wear('wear')
        tyres=['tyre.'+corner for corner in CORNERS]
        if world is not None and any(self.many('flat_depth')):
            for tyre,marks in zip(tyres,world.car_tread_marks(self.car)):
                if self.assembly.on[tyre] and any(marks[1::2]):self.assembly.tread_marks[tyre]=marks.tolist()
        # Tread was consumed before a final impact could tear the part off.
        consumed={p:1-(1-self.assembly.worn[p])*(1-clip(w,0,1))
                  for p,w in zip(tyres,wear) if self.assembly.on[p]}
        # The engine adds up what a bearing has lost since it was built, also over a pit stop. The shells take only what is new.
        bearings=dict(bearing_worn=[1. if x>=1 else x-(y if x>=y else 0.) for x,y in zip(self.many('bearing_worn'),self.wear_base.get('bearing_worn',(0.,)*13))]) if 'bearing_worn' in STATE else {}
        out=self.assembly.damage(dict(self.peaks,impacts=self.impacts,dents=self.bumps.values(),wear=wear,burst=self.many('burst'),pad_wear=self.stint_wear('pad_wear'),disc_wear=self.stint_wear('disc_wear'),
                                      rim_crush=self.many('rim_crush_m'),link_shortening=self.many('link_shortening'),link_fractured=self.many('link_fractured'),engine_health=f('engine_health'),fuel=f('fuel') if fuel else None,
                                      **{k:list(self.many(k)) for k in ('valve_bent','valve_burnt','ring_scored','rod_failed') if k in STATE},**bearings))     # an engine without such parts does not report them
        for p,amount in consumed.items():
            if not self.assembly.on[p]:self.assembly.worn[p]=amount
        self.assembly.running_=False
        for k,(names,scale) in FLUIDS.items():
            now=[max(0.,float(self.spec[SPEC['coolant_mass'].start])-self.raw['coolant_remaining'])/1.05] if k=='coolant_lost' else [self.raw[k]] if isinstance(self.raw[k],float) else list(self.raw[k]);was=self.drained.get(k,[0.]*len(now));gone=[max(0.,x-(y if x>=y else 0.)) for x,y in zip(now,was)];self.drained[k]=now
            for n,x in zip(names,gone):
                if x>1e-3:self.assembly.stray(n,max(0.,round(self.assembly.set[n]-x*scale,3)))
        self.used=[self.assembly.worn[p] for p in tyres]
        self.wear_base={k:self.many(k) for k in ('wear','pad_wear','disc_wear','bearing_worn') if k in STATE}
        self.look_revision+=1
        self.peaks,self.impacts,self.bumps={},[],{};self.heard();return out['damage']
    def grow_old(self,world,over=False):
        """Let the parts age by what the engine has added up since the last time. Returns those that it should hear of. A start counts when the drive is over."""
        self.assembly;now=world.car_ageing(self.car);more=now-self.aged_sum;use={k:more[at].tolist() for k,at in AGEING.items()};self.aged_sum=now
        if over and not self.begun and now[AGEING['run_time'].start]>0:self.begun=True;use['starts']=[1.]
        return self.assembly.age(use)
    def feel(self):
        """Remember the highest temperatures."""
        p=self.peaks
        for k in ('coolant_temp','oil_temp'):p[k]=max(p.get(k,0.),self.raw[k])
        p['disc_temp']=[max(x) for x in zip(p.get('disc_temp',(0.,)*4),self.many('disc_temp'))]
    def faults(self):
        report=self.assembly.inspect()
        return [dict(part=p.get('part'),text=p['text']) for p in report['problems'] if p['level']=='stop'] if not report['ready'] else []
    def refresh(self,world):ok(lib.car_refresh(self._c,world._w))
    def many(self,n):
        return tuple(self.raw[n])
    def one(self,n):return self.raw[n]
    def appearance(self):
        """What others see of it: (name, look)."""
        self.heard();ok(lib.car_look(self._c));return self.shown
    def telemetry(self):self.heard();return load(lib.car_telemetry(self._c))
    def public(self):return {**self.telemetry(),**load(lib.car_trackside(self._c))}
    def data(self):return {**self.telemetry(),**load(lib.car_cockpit(self._c))}

@fields('room',run='state',_loose='loose',_clocked='live')
class Room:
    """One race. The world, the clock, the drivers and the marshals are C++ (game/room/room.cpp); what the parts of a car go through is still here."""
    def __init__(self,solo,journal,weather='Dry',air=None,alone=False):
        self._r=Handle(lib.room_new(),lib.room_free);self._at=lib.room_at(self._r);self._weather=None;self._grid=None;self.meet()
        self.laps=TEST_LAPS+1 if alone else LAPS
        self.alone=alone            # a test drive: nobody else on the road, from the line, until the driver has had enough
        self.seed=random.getrandbits(64)
        if weather!='Dry':self.weather=Weather(weather,self.seed)       # a dry race has none and computes nothing
        self.code=secrets.token_hex(3).upper()
        self.solo,self.journal=solo,journal
        self.lock=threading.RLock()
        self.world=World(TRACK);self.air=air or day(weather,self.seed);self.world.world_air(*self.air)
        self.cars=[]
        self.last=time.monotonic()
        self.race=secret()[:12]
        self.space=12.              # metres between cars on the grid
        self.ended=[]              # cars whose drive is over and whose garage has not heard yet
        self.live=None
    # ---------- what lies in C++ ----------
    def meet(self):
        """The C++ race asks this one. After a rematch the old object goes on with a new race."""
        ROOMS[self._r._as_parameter_.value]=self
    @property
    def world(self):return self._world
    @world.setter
    def world(self,w):self._world=w;lib.room_world_set(self._r,w._w);lib.room_tape(self._r,getattr(w,'_t',None))
    @property
    def air(self):return self._air
    @air.setter
    def air(self,v):self._air=v;lib.room_air(self._r,native.numbers(v))
    @property
    def weather(self):return self._weather
    @weather.setter
    def weather(self,w):ok(lib.room_weather_set(self._r,w and w._at));self._weather=w and Weather(w.kind,at=lib.room_weather_at(self._r),own=self._r)
    @property
    def live(self):return self._live
    @live.setter
    def live(self,v):self._live=v;self._clocked=v is not None
    @property
    def loose(self):return json.loads(self._loose)
    def _do(self,call,*x):
        """A call to the C++ race, which first hears who is on the grid."""
        if self.cars!=self._grid:self._grid=list(self.cars);lib.room_cars(self._r,(C.c_void_p*len(self._grid))(*(c._c._as_parameter_.value for c in self._grid)),len(self._grid))
        return ok(call(self._r,*x))
    def _part(self,what,a=None,dt=TICK,*given):out=(C.c_double*4)(*given);self._do(lib.room_part,what,a and a._c,dt,out);return out[:]
    def step(self,dt=TICK):
        """Advance the whole room by one control step."""
        self._do(lib.room_step,dt)
    def contacts(self,events=None):
        """`events`: rows as the engine gives them, for tests."""
        if events is None:self._part(0)
        else:self._do(lib.room_met,native.numbers([x for e in events for x in e]),len(events))
    def follow(self,a,dt):self._part(1,a,dt)
    def service(self,a,dt):self._part(2,a,dt)
    def attend(self,a,dt):self._part(3,a,dt)
    def slide(self,a):self._part(4,a)
    def close(self,a):
        """The drive is over: work out what it did to the parts."""
        self._part(5,a)
    def decide(self,a):return tuple(self._part(7,a)[:3])
    def back_out(self,a,dt):out=self._part(8,a,dt);return tuple(out[:3]) if out[3] else None
    def debris(self):self._part(10);return self.loose
    def incident(self,a,what,closing=0.):self._do(lib.room_incident,a._c,what.encode(),closing)
    def call(self,a,order):
        """Radio call: come in at the end of this lap, or stay out."""
        return text(lib.room_call(self._r,a._c,json.dumps(order).encode()))
    def _told(self,a):self._do(lambda r:0);return lib.room_page(self._r,a._c)
    def log(self,a,kind,text):
        if a.owner:
            if a.pilot and a.pilot.log and kind=='incident':a.pilot.log.note(text)
            self.journal.add(a.owner,self.race,kind,section(a.s),text)
            if self.live:a.recent=self.journal.read(a.owner,12);self.live.inform(a)
    def place(self,a):
        """Put a car on its grid slot, or put it back there after garage work."""
        a.box_s=pit.station(a.slot)
        if a.car is not None:self.world.car_remove(a.car)
        s=LENGTH-OUT if self.alone else 170.-(a.slot-2)*self.space;a.car=self.world.car_add(a.spec,s,clip(LINE[index(s)]+1.2*(-1)**a.slot,1.5-HALF[index(s)],HALF[index(s)]-1.5),ROLLING)      # rolling start
        for j,x in a.joints.items():self.world.car_joint(a.car,j,x)
        a.assembly.board(self.world,a.car)
        a.refresh(self.world);a.slope=0.;a.swing=a.y-LINE[index(a.s)];a.aligned=sum(map(float,a.many('toe_deg')[:2]))/2;a.askew=0.
    def join(self,name,owner,external,assembly=None,car=None):
        if self.run!='waiting' or len(self.cars)>=8:
            raise ValueError('Grid closed. Create a new room.')
        a=car or Car(name,len(self.cars)+2,owner,external,assembly)
        a.breathe(self.air)
        a.slot=len(self.cars)+2;a.color=COLORS[a.slot%len(COLORS)]
        a.caution=self.journal.caution(owner)
        self.cars.append(a);self.place(a)
        return a
    def start(self,wait=None):
        """Begin the race. The drivers try their cars first; after `wait` seconds the room answers in the state `preparing` and starts by itself."""
        if self.run!='waiting':raise ValueError('Race already started')
        for a in self.cars:
            faults=a.faults()
            if faults:raise Refused(a.name,faults,any(p.get('damage') for p in a.assembly.state()['parts'].values()))
        n=len(self.cars);seeds=random.Random(self.seed)
        for car in () if self.alone else fill([(name,i if i<2 else n+i) for i,name in enumerate(RIVALS)]):
            # Every race finds the rivals in another form.
            car.breathe(self.air);car.talent=car.driver.talent=clip(car.talent+seeds.gauss(0,.02),.82,1.);self.cars.append(car)
        self.space=min(12.,110./max(1,len(self.cars)-1))
        if self.weather:self.weather.shoe(self.cars)
        for a in self.cars:
            a.luck=a.driver.seed=seeds.random()*1000;self.place(a)
            if a.pilot:a.pilot.begin(self,a)
        jobs=[_pool.submit(a.study) for a in self.cars]
        self.preparation=jobs
        if self.live:self.live.jobs.extend(jobs)
        futures.wait(jobs,timeout=wait)
        self.run='racing' if all(a.ready for a in self.cars) else 'preparing'
        self.last=time.monotonic()
        for a in self.cars:self.log(a,'start',a.name+' · '+self.code)
    def ungrid(self,a):
        self.cars.remove(a);self.world.car_remove(a.car)
        if self.run=='waiting':
            for slot,entry in enumerate(self.cars,2):
                if entry.slot!=slot:
                    entry.slot=slot;entry.color=COLORS[slot%len(COLORS)];self.place(entry)
    def order(self):
        def rank(a):
            if a.finish is None:return (1,-a.s)
            return (0,a.finish) if a.crossed else (2,-a.s)
        return sorted(self.cars,key=rank)
    def attrition(self,cars=None):
        """Feed joint loads to the assembly, which works screws loose, and return the changed joints to the world."""
        for a in self.cars if cars is None else cars:
            seconds=self.t-a.last_wear
            if a.gone or seconds<=0:continue
            a.last_wear=self.t
            loads=np.empty((size(JOINTS),6))
            if not lib.quiet_loads(a._c,loads.ctypes.data):loads=self.world.car_joint_feedback(a.car)      # else C++ has just read them
            for j in np.flatnonzero(loads[:,2]>.5).tolist():
                if j in a.lost or not fitted(a.assembly,j) or j in LOOSE_JOINTS:continue      # what hangs on those falls as parts, see come_loose()
                a.lost.append(j)
                if len(a.lost)<=4:
                    text='Lost the '+joint_name(j)+' · '+section(a.s);a.events.append(text);self.log(a,'incident',text)
            if a.pending and self.t>=a.pending[0]-1e-9:
                self.take_in(a)
                if not a.settled and a.assembly.ended_of(a.unsaid):self.tell_worn(a)       # it failed while another specification was on its way
            if a.settled:continue
            off=a.assembly.take(self.world,a.car);a.assembly.heard(loads,seconds);self.come_loose(a,off)
            if a.owner:
                a.feel()
                if self.t-a.aged_at>=5:a.aged_at=self.t;self.wear_out(a)
            a.heard();car=a.assembly
            if a.noticed is None and not a.pending and car.running_ and not car.slack() and not car.crept:
                car.lend(a._c,loads,a.aged_at)
                if a.owner:car.lend_ages(a._c,a.aged_sum,-60. if car.ended_of(a.unsaid) else a.told_at,a.unsaid)
    def come_loose(self,a,off):
        """What the engine has shaken off, and what the car is like without it."""
        car=a.assembly
        # The marshals see what lies on the road when it is big enough. Of a small part or a screw nobody hears.
        off=[i for i in off if i in PARTS and VARIANT[i,car.variant[i]]['mass']>=SEEN_KG]
        for n,i in enumerate(off[:3]):
            text='Lost the '+PARTS[i]['name'].lower()
            if any(e.startswith(text) for e in list(a.events)[-3:]):continue                  # its joint in the engine said so already
            text+=(f' and {len(off)-2} more parts' if n==2 and len(off)>3 else '')+' · '+section(a.s);a.events.append(text);self.log(a,'incident',text)
        for j in PANELS_OF(off):
            if j not in a.lost:a.lost.append(j)
        if not off and not car.slack() and not car.crept and a.noticed is None:return      # once something was slack, the engine has to hear of the last loss too
        if a.noticed is None:a.noticed=()
        if a.pending or self.t-a.adjusted<1:return
        now=car.state_of_slack()
        if now!=a.noticed:a.noticed,a.adjusted=now,self.t;self.work_out(a,car.frozen())
    def work_out(self,a,frozen,passed=()):
        """What a car is like without its lost or worn parts takes 40 ms and more, so it is worked out beside the race from a copy. The engine takes it in LATE seconds later, always
        at the same tick, however long it took, so that a race can be repeated."""
        ready=self.world.car_prepare(a.car);a.pending=self.t+LATE,_bench.submit(lambda:ready(frozen.spec_aged() if passed else frozen.spec())),frozen,ready
    def take_in(self,a):
        _,job,frozen,ready=a.pending;a.pending=None;a.spec=job.result();self.world.car_prepared(a.car,ready);self.world.car_adjust(a.car,a.spec)
        if a.settled:return
        a.assembly.keep_solved(frozen)
    def seat(self,a,parts):
        """The joints of these parts have the play and hold what the parts are now. This never waits for the new specification: what breaks gives way at once."""
        for k in a.assembly.joints_of(parts):self.world.car_seat(a.car,spot(k),a.assembly.seat(k))
    def wear_out(self,a):
        """The parts age. The engine hears of it when one has passed another quarter of its life or come to its end."""
        passed=a.grow_old(self.world);car=a.assembly;said=car.ended(passed) if passed else []
        for text in said[:3]:text+=' · '+section(a.s);a.events.append(text);self.log(a,'incident',text)
        a.unsaid+=passed;over=[i for i in passed if car.ended_of([i])]
        if over:self.seat(a,over)
        self.tell_worn(a)
    def tell_worn(self,a):
        """What has only aged can wait for company; what has ended cannot."""
        car=a.assembly
        if a.pending or not a.unsaid or not car.ended_of(a.unsaid) and self.t-a.told_at<30:return
        passed,a.unsaid,a.told_at=a.unsaid,[],self.t;self.seat(a,passed);frozen=car.frozen()
        if any(kind_of(i) in FILM for i in passed):frozen.film=None           # the oil films have changed as well
        self.work_out(a,frozen,passed)
    def closed(self,a):
        """The drive is over: what it did to the parts."""
        self.attrition([a]);fuel=a.fuel
        a.settle(False,self.world);a.bill=sight.beside(a.assembly);a.settled=True
        if a.pilot:a.report=a.pilot.report(a,self,fuel)
        if a.bill:self.log(a,'driver',f'Damaged parts ({len(a.bill)}) · '+', '.join(x['text'] for x in a.bill[:3]))
        self.ended.append(a)
    # ---------- pit stops ----------
    def crew(self,a,begin):
        """The car stands in its box: work out the stop, or do the work."""
        stop=a.stop
        if begin:
            self.attrition([a]);a.settle(world=self.world)
            _,jobs,_,seconds,_=pit.work(a.assembly,stop['order'],a.fuel,a.use*(self.laps-a.s/LENGTH)*1.06+1)
            a.stop=dict(stop,jobs=jobs,left=seconds,total=seconds,state='work')
            a.events.append(f"In the box · {', '.join(jobs) or 'no work'} · about {seconds:.0f} s")
        else:
            # Loads, heat and fuel keep changing while the native car sits
            # here. Apply the ordered work to its current assembly.
            self.attrition([a]);a.settle(world=self.world)
            serviced,stop['jobs'],stop['fuel'],seconds,stop['failed']=pit.work(a.assembly,stop['order'],a.fuel,a.use*(self.laps-a.s/LENGTH)*1.06+1)
            if seconds>stop['total']+.1:
                stop['left']=seconds-stop['total'];stop['total']=seconds
                return
            if stop['failed']:a.events.append('Pit crew · not done: '+', '.join(pit.plain(x) for x in stop['failed'][:3]))
            old=a.assembly;spec=pack(serviced.spec())
            def renewed(part):
                return (old.on[part]!=serviced.on[part] or old.variant[part]!=serviced.variant[part]
                        or serviced.worn[part]<old.worn[part] or part in old.harm and part not in serviced.harm)
            tyres=[];discs=[];pads=[];links=[];rims=[]
            for i,c in enumerate(CORNERS):
                if renewed('tyre.'+c) or any(job.endswith(' tyres') for job in stop['jobs']):
                    tyres.append(i)
                if renewed('rim.'+c):rims.append(i)
                if renewed('disc.'+c):discs.append(i)
                links+=[5*i+j for j,l in enumerate(LINK) if renewed(f'{l}.{c}')]
                if any(renewed('pad_'+side+'.'+c) for side in ('inner','outer')):pads.append(i)
                # Native counters already represent this material lost in service.
                # Keep their original reference dimensions on all retained parts.
                for key,changed in [('tyre_tread',tyres),('disc_mass',discs),('pad_depth',pads)]:
                    k=SPEC[key].start+i
                    if i not in changed:spec[k]=a.spec[k]
            spec[SPEC['fuel']]=a.raw['fuel']+stop['fuel']*pit.DENSITY
            # A spec identical to the installed fill means retain current fuel in the C ABI.
            k=SPEC['fuel'].start
            if stop['fuel'] and spec[k]==getattr(a,'installed_fuel',a.spec[k]) and spec[k]!=a.raw['fuel']:
                spec[k]=math.nextafter(spec[k],math.inf)
            active=spec.copy()
            if a.free:active[SPEC['tc_on']]=0.;active[SPEC['esc_gain']]=0.
            if a.bare:active[SPEC['abs_on']]=0.
            fresh=serviced.installed_joints();ends=[f'link_{e}.{n}' for n in links for e in ('in','out')]
            for j in ends:self.world.car_joint(a.car,spot(j),fresh[j])          # a new link needs its ends before the wheel is set up
            try:self.world.car_respec(a.car,active,tyres=tyres,discs=discs,pads=pads,rims=rims,links=links)
            except ValueError as exc:
                # Native respec is transactional. The old car can leave the box.
                for j in ends:self.world.car_joint(a.car,spot(j),a.joints[spot(j)])
                a.stop=None;a.still=0.;a.fit()
                a.events.append(f'Pit crew · work refused: {exc}')
                self.log(a,'driver',a.events[-1])
                return
            joints={}
            for joint_id,x in fresh.items():
                j=spot(joint_id);joints[j]=x
                repaired=j in a.lost and x[0] and x[3] and x!=old.installed_joint(joint_id)
                if repaired or x!=a.joints.get(j):
                    self.world.car_joint(a.car,j,x)
                    if repaired:a.lost.remove(j)
            if tyres:
                parts=old.save()['parts']
                for i in tyres:
                    p='tyre.'+CORNERS[i]
                    if old.variant[p]!='wet' and serviced.variant[p]=='wet':
                        a.stored_tyres[p]=parts.get(p,{})
            serviced.board(self.world,a.car)
            a.assembly=serviced;a.pending=None;a.spec=spec;a.joints=joints;a.installed_fuel=float(spec[SPEC['fuel'].start])
            a.exit_station=stop.get('station',a.s);a.still=0.;a.stops+=1;a.stop=None
            for key,changed in [('wear',tyres),('disc_wear',discs),('pad_wear',pads)]:
                a.wear_base[key]=tuple(0. if i in changed else v for i,v in enumerate(a.wear_base[key]))
            a.fit();a.refresh(self.world)
            if tyres:a.driver.feel=.9
            if stop['order'].get('work') or tyres or discs or pads or links:self._part(6,a)      # its driver learns the car anew, and drives on with what he knew meanwhile
            a.events.append('Pit stop done · go')
            self.log(a,'driver','Pit stop · '+', '.join(stop['jobs']))
    # ---------- clock ----------
    def tick(self,now):
        elapsed=clip(now-self.last,0,.75)
        if self.run=='preparing' and all(a.ready for a in self.cars):self.run='racing';self.last=now;return
        if self.run!='racing':self.last=now;return
        if self.solo and (self.cars[0].pause or now-self.cars[0].last>3):self.last=now;return
        self.wall=now
        self.last=now-elapsed
        while now-self.last>=TICK:
            self.step();self.last+=TICK
        self.finish_if_done()
    def finish_if_done(self):
        if self.run!='racing' or any(a.finish is None for a in self.cars if a.owner):return False
        for car in self.cars:
            if car.finish is None:
                car.finish=self.t;car.note='Classified at race end';car.stop=None;car.exit_station=None
        self.run='finished'
        return True
    def host(self):
        return next((c for c in self.cars if c.owner and not getattr(c,'withdrawn',False)),None)
    def snapshot(self,a):
        for c in self.cars:c.heard()
        return dict(load(self._told(a)),lag=self.live.skipped if self.live else 0.,connected=time.monotonic()-a.last<a.command_lease())

_pool=ThreadPoolExecutor(6)
_bench=ThreadPoolExecutor(4)              # new specifications of cars that have lost something, see Room.work_out()
ROLLING=26.             # m/s at the start
def fill(entries):
    """Rivals in their own cars. The physics library releases the interpreter lock, so trials run side by side."""
    def one(e):
        name,slot=e
        if name not in _rivals:_rivals[name]=tuned(name).save()
        return Car(name,slot,assembly=Assembly(_rivals[name]))
    return list(_pool.map(one,entries))

native.WORK[:]=[lambda room,a,*_:room.attrition([a]),lambda room,a,*_:a.view(),lambda room,a,kind,text,_:room.log(a,kind,text),lambda room,a,_,__,begin:room.crew(a,bool(begin)),lambda room,a,*_:room.closed(a),lambda room,a,_,__,begin:a.pilot.log.notes.moment(a,room,bool(begin))]
def learnt(car):learn(pack(car.spec()),{spot(k):v for k,v in car.installed_joints().items()},felt(STANDARD))

def wire(value):
    return json.dumps(value,separators=(',',':'),allow_nan=False).encode()


class Gone(ValueError):
    """This key opens no race any more: the car has left, or its page was silent for too long."""
    status=410

class ActionRate(ValueError):
    """The driver has submitted actions faster than the simulation samples them."""


class LiveRoom:
    """One writer for a hosted room. Reader-visible telemetry consists of immutable JSON bytes."""
    grace=60.
    quiet=2.5            # a page speaks many times a second, so after this long without a word its drive was left

    def __init__(self,arena,room):
        self.arena,self.room=arena,room
        self.condition=threading.Condition()
        self.stage=Handle(lib.stage_new(),lib.stage_free)    # what the pages read, see game/room/stage.hpp
        self.commands=deque()
        self.private={}
        self.presence={};self.pages={};self.budgets={}
        self.jobs=list(getattr(room,"preparation",()));self.stopping=False
        self.skipped=0.;self.active=False;self.cpu=0.
        self.thread=threading.Thread(target=self.run,name='race-'+room.code,daemon=True)

    def register(self,a):
        now=time.monotonic()
        with self.condition:
            self.presence[a.id]=self.pages[a.id]=now
            lib.stage_enter(self.stage,a.id.encode())
            self.budgets[a.id]=(now,4.)
        a.recent=self.arena.journal.read(a.owner,12)

    def admit_action(self,a):
        # Bound work before the simulation queue. A burst accommodates jitter,
        # and each team earns one further action per physics control tick.
        with self.condition:
            if a.id not in self.budgets:raise Gone('Session unavailable')
            before,tokens=self.budgets[a.id];now=time.monotonic()
            tokens=min(4.,tokens+(now-before)/TICK)
            if tokens<1:raise ActionRate('Driver action limit is 40 per second. Observe again after 25 ms.')
            self.budgets[a.id]=now,tokens-1

    def submit(self,operation):
        future=futures.Future()
        with self.condition:
            if self.stopping:raise ValueError('Room closed')
            if len(self.commands)>=128:raise ValueError('Room busy; retry shortly')
            self.commands.append((time.monotonic(),operation,future))
            self.condition.notify()
        return future.result()

    def touch(self,a,manager):
        with self.condition:
            if self.stopping or a.id not in self.presence:raise Gone('Session unavailable')
            self.presence[a.id]=time.monotonic()
            if manager:
                self.pages[a.id]=self.presence[a.id]
                if self.room.solo and not self.active:self.condition.notify()

    def inform(self,a):
        """What changes seldom and only an agent gets: the messages, the journal, the picture of its camera."""
        stamp=(a.messages[-1]['seq'] if a.messages else 0,a.recent,a.camera)
        if self.private.get(a.id)!=stamp:self.private[a.id]=stamp;lib.stage_inform(self.stage,a.id.encode(),wire(dict(messages=a.messages,memory=a.recent,image=a.camera))[1:-1])
    def publish(self):
        """A new picture for every page, after something else than a tick has changed the race."""
        r=self.room
        for a in r.cars:
            a.heard();a.present=a.id in self.presence
            if a.present:self.inform(a)
        r._do(lambda c:lib.stage_show(self.stage,c,self.skipped,self.active))
    @property
    def edition(self):return lib.stage_newest(self.stage)
    def next(self,seen):
        """Wait for the first state after `seen`, but not longer than two ticks: a race that stands still has no news."""
        return lib.stage_next(self.stage,seen)
    def mail(self,a):return load(lib.stage_mail(self.stage,a.id.encode()))
    def look(self,name):return text(lib.stage_look(self.stage,name.encode()))
    def read(self,a,agent,encoded):
        now=time.monotonic();body=text(lib.stage_read(self.stage,a.id.encode(),agent,now)) if a.id in self.presence else ''
        if not body:raise Gone('Session unavailable')
        return body.encode() if encoded else json.loads(body)

    def withdraw(self,a):
        r=self.room
        if a.finish is None:
            if r.run=='racing':r.close(a)
            a.finish=r.t;a.note='Retired · disconnected'
            r.log(a,'result',a.note)
        self.arena.keep(r)
        if r.run in ('waiting','preparing'):r.ungrid(a)
        self.arena.release(r,a)

    def advance(self,now):
        r=self.room
        if r.run=='preparing' and all(a.ready for a in r.cars):
            r.run='racing';r.last=now
        owner=next((a for a in r.cars if a.owner and a.id in self.presence),None)
        expired_work=owner and now-self.presence[owner.id]>=self.grace and owner.stop and owner.stop['state']=='work'
        previously_active=self.active
        self.active=(r.run=='racing' and owner is not None and
                     (not r.solo or expired_work or not owner.pause and now-self.pages[owner.id]<3))
        changed=False
        if self.active:
            if not previously_active:r.last=max(r.last,now)
            skipped=C.c_double(self.skipped);r._do(lambda c:lib.stage_run(self.stage,c,now,C.byref(skipped)));self.skipped=skipped.value
        else:r.last=now
        for a in list(r.cars):
            stamp=self.presence.get(a.id)
            if stamp is None or now-stamp<self.grace:continue
            if r.run=='racing' and a.finish is None and a.stop and a.stop['state']=='work':continue
            self.withdraw(a);changed=True
        if r.finish_if_done():self.active=False;changed=True
        self.arena.keep(r)
        return changed

    def run(self):
        r=self.room
        cpu_start=time.thread_time()
        try:
            while True:
                with self.condition:
                    if self.stopping:break
                    cmd=self.commands.popleft() if self.commands else None
                try:
                    with r.lock:
                        before=(r.run,self.active)
                        stamp=cmd[0] if cmd else time.monotonic()
                        changed=self.advance(stamp)
                        if cmd:
                            try:result=cmd[1](stamp)
                            except Exception as exc:cmd[2].set_exception(exc)
                            else:
                                self.publish()
                                cmd[2].set_result(result)
                        elif changed or (r.run,self.active)!=before:self.publish()
                except (OSError,sqlite3.Error) as exc:
                    if cmd and not cmd[2].done():cmd[2].set_exception(exc)
                    traceback.print_exc()
                    with self.condition:self.condition.wait(.25)
                self.cpu=time.thread_time()-cpu_start
                self.jobs[:]=[j for j in self.jobs if not j.done()]
                with self.condition:
                    if not self.commands and not self.stopping:
                        delay=max(0.,r.last+TICK-time.monotonic()) if self.active else .1
                        self.condition.wait(delay)
        finally:
            with self.condition:
                self.stopping=True
                if 'cmd' in locals() and cmd and not cmd[2].done():cmd[2].set_exception(ValueError('Room closed'))
                while self.commands:self.commands.popleft()[2].set_exception(ValueError('Room closed'))
            for job in self.jobs:job.cancel()
            futures.wait(self.jobs)
            with self.arena.lock:self.arena.workers.discard(self)

    def stop(self):
        with self.condition:
            self.stopping=True;self.condition.notify_all()
        if threading.current_thread() is not self.thread:self.thread.join()


class Arena:
    def __init__(self,journal=None,garage=None,*,realtime=False):
        self.realtime=realtime;self.closed=False;self.preparing=set();self.workers=set()
        self.lock=threading.RLock()
        self.journal=journal or Journal()
        self.garage=garage or Garage()
        self.rooms={};self.trials={}
        self.access={}
    def prepare(self,owner=None):
        """Let drivers try cars ahead of time: the rivals and the standard car at the start, and an owner's build when garage work pauses."""
        if owner is None:
            def field():
                for name in RIVALS:
                    if self.closed:return
                    if name not in _rivals:_rivals[name]=tuned(name).save()
                for saved in [None]+[_rivals[n] for n in RIVALS]:
                    if self.closed:return
                    learnt(Assembly(saved))
            with self.lock:
                if self.closed:return
                self.preparing.add(_pool.submit(field))
            return
        with self.lock:
            if self.closed:return
            self.preparing={job for job in self.preparing if not job.done()}
            old=self.trials.pop(owner,None)
            if old:old.cancel()
            def build():
                with self.lock:
                    if self.closed or self.trials.get(owner) is not t:return
                    self.trials.pop(owner,None)
                    self.preparing.add(_pool.submit(lambda:learnt(Assembly(self.built(owner)))))                 # not a car that can drive yet
            t=self.trials[owner]=threading.Timer(1.2,build);t.daemon=True;t.start()
    def built(self,owner):
        """A private copy of the owner's garage car, so later garage work cannot touch a running race."""
        return self.take(owner)[0]
    def take(self,owner):
        """The same copy, with the version of the garage car that it is."""
        with self.garage.lock:return self.garage.car(owner).save(),self.garage.version(owner)
    def settle(self,owner):
        """Before the owner's car is looked at, worked on or raced again: end the drives that nobody is at any more, so that their damage comes first.

        A page that is still there says so within moments, and its drive goes on. An agent may think for longer than `quiet`, so its drive ends after `grace`."""
        name=self.garage.file(owner).name;start=time.monotonic()
        with self.lock:out=[(r,a) for r in self.rooms.values() if r.live and r.run=='racing' for a in r.cars if a.owner and not a.external and not a.settled and self.garage.file(a.owner).name==name]
        for room,a in out:
            live=room.live
            def left():
                with live.condition:heard=live.presence.get(a.id)
                return None if heard is None or heard>start else time.monotonic()-heard
            while (silent:=left()) is not None and silent<live.quiet:time.sleep(min(.05,live.quiet-silent))
            if silent is None:continue
            def end(stamp):
                if left() is not None and not a.settled:live.withdraw(a)
            try:live.submit(end)
            except ValueError:
                if not live.stopping:raise
            if live.stopping:live.stop()                       # what it still had to write is written
    def request(self,d,*,encoded=False,hosted=False):
        op=d['op']
        if op in ('practice','host','join'):return self.enter(d,op,hosted)
        room,a,agent=self.session(d)
        live=room.live
        if live:
            if (agent and op=='observe' and a.external) or (not agent and op=='state'):
                live.touch(a,not agent)
                if a.pilot:a.last=time.monotonic()
                return live.read(a,agent,encoded)
            if op=='wheel' and not agent and a.pilot:
                # Hands and feet do not wait for their turn: the next tick takes what is here by then, and its state is the answer.
                now=time.monotonic();seen=live.edition;a.pilot.hear(d,now);a.last=now;live.touch(a,True);live.next(seen)
                return live.read(a,agent,encoded)
            if not agent and op=='history':
                live.touch(a,True)
                return dict(history=self.journal.read(a.owner,100,max(0,int(d.get('offset',0)))))
            if not agent and op=='look':
                live.touch(a,True)
                return dict(looks={k:json.loads(x) for k in d.get('ids',[]) if (x:=live.look(str(k)))})
            if agent and op=='action':live.admit_action(a)
            def command(stamp):
                self.session(d)
                result=self.serve(d,op,room,a,agent,stamp)
                if op!='leave':live.touch(a,not agent)
                return result
            result=live.submit(command)
            if op=='leave' and live.stopping:live.stop()
            return result
        with room.lock:return self.serve(d,op,room,a,agent)
    def run_room(self,room):
        # Embedders which step manually never create a background thread.
        with room.lock:
            if room.live:return
            live=room.live=LiveRoom(self,room)
            for a in room.cars:
                if a.owner:live.register(a)
            live.publish()
            with self.lock:
                if self.closed:raise ValueError('Server closing')
                self.workers.add(live);live.thread.start()
    def release(self,room,a):
        with self.lock:
            a.withdrawn=True
            self.access={key:entry for key,entry in self.access.items() if entry[1] is not a}
            live=room.live
            if live:
                with live.condition:
                    live.presence.pop(a.id,None);live.pages.pop(a.id,None);lib.stage_leave(live.stage,a.id.encode());live.private.pop(a.id,None)
                    live.budgets.pop(a.id,None)
                    empty=not live.presence
                    if empty:live.stopping=True
                    live.condition.notify_all()
            else:empty=not any(entry[0] is room for entry in self.access.values())
            if empty:self.rooms.pop(room.code,None)
    def shutdown(self):
        with self.lock:
            self.closed=True
            rooms=list(self.rooms.values());workers=list(self.workers);timers=list(self.trials.values())
            self.trials.clear()
        for worker in workers:
            with worker.condition:
                worker.stopping=True;worker.condition.notify_all()
        for timer in timers:timer.cancel()
        for timer in timers:timer.join()
        for job in self.preparing:job.cancel()
        futures.wait(self.preparing)
        for worker in workers:worker.stop()
        for room in rooms:
            with room.lock:
                for a in room.cars:
                    if room.run=='racing' and a.owner and a.finish is None:
                        room.close(a);a.finish=room.t
                self.keep(room)
        with self.lock:self.rooms.clear();self.access.clear()
    def enter(self,d,op,hosted=False):
        owner=d.get('owner') or secret()
        if not isinstance(owner,str) or len(owner)!=40 or not owner.isalnum():raise ValueError('Invalid profile')
        name=room_text(d.get('name') or 'Nova',18,'Driver name')
        now=time.monotonic()
        with self.lock:
            if self.closed:raise ValueError('Server closing')
            if op=='join':
                room=self.rooms.get(str(d['code']).strip().upper())
                if not room:raise ValueError('Room not found. Check the code and try again.')
            else:
                for code,stale in list(self.rooms.items()):
                    if not stale.live and now-stale.last>3600:
                        self.rooms.pop(code)
                        self.access={k:v for k,v in self.access.items() if v[0] is not stale}
                room=Room(op=='practice',self.journal,d.get('weather') or 'Dry',alone=op=='practice' and d.get('alone') is True)
        self.settle(owner)
        saved,version=self.take(owner)
        car=Car(name,2,owner,bool(d.get('external')),Assembly(saved));car.saved,car.version=saved,version
        if d.get('person') is True and not car.external:car.pilot=Pilot()
        def add(stamp):
            with self.lock:
                if self.closed:raise ValueError('Server closing')
            if room.live and room.live.stopping:raise ValueError('Room closed')
            a=room.join(name,owner,car.external,car=car)
            if room.solo:room.start(.3)
            manager=secret()
            with self.lock:
                if self.closed:raise ValueError('Server closing')
                self.rooms[room.code]=room
                self.access[manager]=(room,a,False)
                self.access[a.key]=(room,a,True)
            if room.live:
                room.live.register(a)
            elif hosted or self.realtime:self.run_room(room)
            return dict(room.snapshot(a),owner=owner,manager=manager,agent=a.key if a.external else '')
        with room.lock:
            worker=room.live
            if worker is None:return add(time.monotonic())
        return worker.submit(add)
    def keep(self,room):
        """Put cars back in their owners' garages as the race left them, unless somebody has worked on the car there since."""
        while room.ended:
            a=room.ended[-1]
            if a.report:self.garage.driven(a.owner,a.report);a.report=None
            with self.garage.lock:
                car=self.garage.car(a.owner)
                if car.save()==a.saved and a.version in (None,self.garage.version(a.owner)):
                    saved_parts={**a.saved['parts'],**a.stored_tyres}
                    parked=dry_shod(a.assembly.save(),{'parts':saved_parts})
                    shelved(parked,a.saved,[t for t in ('tyre.'+c for c in CORNERS) if a.assembly.variant[t]=='wet' and parked['parts'].get(t,{}).get('variant')!='wet'])
                    for corner in CORNERS:
                        tyre='tyre.'+corner
                        if a.assembly.variant[tyre]=='wet' and not a.assembly.on[tyre]:
                            parked['parts'].setdefault(tyre,{})['on']=False
                    candidate=Assembly(parked)
                    candidate.set['fuel']=car.set['fuel']
                    self.garage.save(a.owner,candidate)
                else:
                    note='Garage kept the newer build. This race result is in the journal.'
                    room.log(a,'result',note);a.events.append(note)
                room.ended.pop()
    def rematch(self,room,host):
        if room.run!='finished':raise ValueError('Finish this race before starting another')
        with self.lock:
            present={car for r,car,agent in self.access.values() if r is room and not agent}
        teams=[car for car in room.cars if car in present]
        if not teams or teams[0] is not host:raise ValueError('Only the room host can do that')
        self.keep(room)
        fresh=Room(room.solo,self.journal,room.weather.kind if room.weather else 'Dry',alone=room.alone)
        for team in teams:
            saved,version=self.take(team.owner)
            car=fresh.join(team.name,team.owner,team.external,Assembly(saved))
            car.id,car.key,car.action_seq,car.saved,car.version=team.id,team.key,team.action_seq,saved,version
            if team.pilot:car.pilot=Pilot()
        # Keep the objects referenced by the worker, API sessions and queued
        # readers. Nothing from the previous physical world goes on the grid.
        for team,car in zip(teams,fresh.cars):
            team.__dict__=vars(car).copy();CARS[team._at]=team
        fresh.cars=teams;fresh._grid=None
        fresh.lock,fresh.code,fresh.live=room.lock,room.code,room.live
        room.__dict__=vars(fresh).copy();room.meet()
        if room.live:
            live=room.live
            with live.condition:
                live.skipped=0.;live.active=False;live.private.clear()
                for car in teams:
                    lib.stage_clear(live.stage,car.id.encode())
                    car.recent=self.journal.read(car.owner,12)
    def update(self,room):
        """Fit the latest garage work of every team before the start."""
        for a in room.cars:
            saved,a.version=self.take(a.owner)
            if saved!=a.saved:
                a.assembly,a.saved=Assembly(saved),saved
                a.build();room.place(a)
    def serve(self,d,op,room,a,agent,now=None):
        if now is None:now=time.monotonic()
        if not room.live:room.tick(now);self.keep(room)
        if agent:
            if not a.external:raise ValueError('Local model has control')
            extra={}
            if op=='action':
                if d.get('race',room.race)!=room.race:raise ValueError('Stale driver command from the previous race. Observe again.')
                seq=d.get('seq')
                if seq is not None and (type(seq) is not int or seq<=a.action_seq):
                    raise ValueError(f'Stale driver command sequence. Observe again; last accepted seq is {a.action_seq}.')
                vals=[float(d.get(k,v)) for k,v in [('line',a.line),('pace',a.pace)]]
                if not all(math.isfinite(x) for x in vals):raise ValueError('Pace and line must be finite numbers')
                mode=d.get('mode',a.mode)
                if mode not in MODES:raise ValueError('Choose a driving mode from '+', '.join(MODES))
                if 'controls' in d:
                    controls=d['controls']
                    if not isinstance(controls,dict) or set(controls)-{'clutch','starter'}!={'steer','throttle','brake'}:
                        raise ValueError('controls requires steer in radians, throttle and brake, and may have clutch and starter')
                    values,foot=tuple(float(controls[k]) for k in ('steer','throttle','brake')),float(controls.get('clutch',0.));button=controls.get('starter',False)
                    if type(button) is not bool:raise ValueError('starter must be true or false')
                    if not all(math.isfinite(x) for x in (*values,foot)):raise ValueError('Steering and pedals must be finite numbers')
                    direct=(clip(values[0],-.6,.6),clip(values[1],0,1),clip(values[2],0,1))
                else:
                    direct=None;foot=0.;button=False
                ack=d.get('radio_ack',a.radio_ack)
                if type(ack) is not int or not a.radio_ack<=ack<=(a.messages[-1]['seq'] if a.messages else 0):
                    raise ValueError('Invalid radio acknowledgement')
                reply=room_text(d['reply'],450,'Radio reply') if d.get('reply') else None
                if 'pit' in d:room.call(a,'cancel' if d['pit'] is False else pit.check(d['pit']))
                if seq is not None:a.action_seq=seq
                a.radio_ack=ack
                a.direct=direct;a.foot=clip(foot,0,1);a.button=button
                a.mode=mode
                a.line=clip(vals[0],-4,4)
                a.pace=clip(vals[1],0,1.08)
                a.last=now
                if reply:
                    a.events.append(reply)
                    room.log(a,'driver',reply)
                if d.get('brief') is True:return dict(seq=a.action_seq,clock=room.t)
            elif op=='garage':
                if room.run!='waiting':raise ValueError('The garage is closed once the race starts')
                do=d.get('do')
                if not isinstance(do,(dict,list)):raise ValueError('Garage work is an operation or a list of operations')
                work=dict(ops=do) if isinstance(do,list) else dict(do)
                extra=dict(garage=self.garage.request(dict(work,owner=a.owner,inspect=bool(d.get('inspect',True))),agent=True))
            elif op!='observe':raise ValueError('Agent access only')
            return dict(room.snapshot(a),image=a.camera,messages=a.messages[-30:],memory=a.recent if room.live else self.journal.read(a.owner,12),**extra)
        if op=='restart':
            if not room.solo:raise ValueError('Only a solo practice can restart during a race')
            if a.stop and a.stop['state']=='work':raise ValueError('Finish pit work before restarting practice')
            if a.finish is None:
                if room.run=='racing':room.close(a)
                a.finish=room.t;a.note='Practice restarted';room.log(a,'result',a.note)
            room.run='finished';self.rematch(room,a)
            try:room.start(.3)
            except Refused:
                # The new lobby exists even when the settled car needs repairs.
                if room.live:room.live.publish()
                raise
        elif op=='rematch':
            self.rematch(room,a)
        elif op=='finish':
            if not room.alone:raise ValueError('Only a test drive ends when you like')
            if a.stop and a.stop['state']=='work':raise ValueError('The crew is still working on the car')
            if a.finish is None and room.run=='racing':
                room.close(a);a.finish=room.t;a.note='Drive ended';room.log(a,'result',f'Test drive · {a.s/1000:.1f} km');room.finish_if_done();self.keep(room)
        elif op=='crew':
            if not a.pilot:raise ValueError('The built-in driver has this car. Talk to the driver')
            text=room_text(d['message'],320,'Radio message');said=self.radio_reply(room,a,text) if pit.parse(text) else None;return dict(said=said)
        elif op=='wheel':
            if not a.pilot:raise ValueError('The built-in driver has this car. Choose You drive in the menu')
            a.pilot.hear(d,now);a.last=now
        elif op=='start':
            if room.cars[0] is not a:raise ValueError('Only the room host can do that')
            if room.run=='waiting':self.update(room)
            room.start(.3)
        elif op=='pause':
            if not room.solo:raise ValueError('Shared races cannot pause')
            if 'paused' in d and type(d['paused']) is not bool:raise ValueError('paused must be a boolean')
            a.pause=d.get('paused',not a.pause)
        elif op=='pit':
            room.call(a,'cancel' if d.get('order') is False else pit.check(d.get('order',True)))
        elif op=='frame':
            if not a.external:raise ValueError('This car uses the built-in driver')
            frame=d['image']
            if not isinstance(frame,str) or len(frame)>200000:raise ValueError('Expected a base64 JPEG under 200001 characters')
            a.camera=frame;a.image_clock=room.t
        elif op=='message':
            msg=room_text(d['message'],320,'Radio message')
            seq=a.messages[-1]['seq']+1 if a.messages else 1
            a.messages.append(dict(seq=seq,text=msg))
            del a.messages[:-30]
            room.log(a,'manager',msg)
        elif op=='history':
            return dict(history=self.journal.read(a.owner,100,max(0,int(d.get('offset',0)))))
        elif op=='leave':
            if room.live and a.finish is None and a.stop and a.stop['state']=='work':
                # Revoke the departed client now. The crew holds this entry until its job ends.
                with self.lock:
                    a.withdrawn=True
                    self.access={key:entry for key,entry in self.access.items() if entry[1] is not a}
                    with room.live.condition:
                        room.live.presence[a.id]=room.live.pages[a.id]=now-room.live.grace-1
                return {}
            if a.finish is None:
                room.log(a,'result',f'Left at {room.t:.1f} s · Incidents: {a.incidents}')
                if room.run=='racing':room.close(a)
                a.finish=room.t
            self.keep(room)
            if room.run in ('waiting','preparing'):room.ungrid(a)
            else:room.finish_if_done()
            self.release(room,a)
            return {}
        elif op=='look':
            want=d.get('ids') or [];return dict(looks=dict(x for x in (b.appearance() for b in room.cars) if x[0] in want))
        elif op!='state':raise ValueError('Unknown operation')
        prior=[]
        if room.live:
            with room.live.condition:prior=room.live.mail(a)
        res=dict(room.snapshot(a),events=prior+list(a.events))
        a.events.clear()
        return res
    def radio(self,room,a,text):
        """Instructions that the model's strategy head does not know. Returns True when one was given."""
        return self.radio_reply(room,a,text) is not None
    def radio_reply(self,room,a,text):
        order=pit.parse(text)
        if order:
            try:return room.call(a,order)
            except ValueError as e:
                a.events.append(str(e));return str(e)
        if re.search(r'\b(drift|slide it|sideways|hang the (tail|rear) out)',text.lower()) and not re.search(r"\b(no|stop|don.?t)\b",text.lower()):
            a.mode='Drift';return 'Drift mode selected'
        return None
    def session(self,d):
        with self.lock:
            if d.get('key') not in self.access:raise Gone('Session unavailable')
            return self.access[d['key']]
