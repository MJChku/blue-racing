"""Authoritative local race rooms. No browser can submit a position or elapsed time.

A room owns one physics world. Every car in it comes from an assembled build, and drivers only move the controls."""
import json, sqlite3, traceback, math, random, re, secrets, time, threading
from contextlib import nullcontext
from collections import deque
from concurrent import futures
from concurrent.futures import ThreadPoolExecutor
from circuit import LENGTH, STEP, center, height, bend, index, section, np
from room_paths import data_path, host_engine
host_engine()
from engine import World, SPEC, STATE, JOINTS, AGEING, FEEL, pack, size
from parts import BOOK
from assembly import Assembly, ADJUST, CORNERS, JOINED, PARTS, SCREWS, VARIANT
from damage import zone_point,FELT
from garage import Garage
from look import Look,KITS,fallen,fitted,LOOSE_JOINTS,PANELS_OF
from driver import Sensors, Driver, Skill, learn, known, MODES, LINE, HEAD, ARC, HALF, clip
import driver as driving
import sight
driving._KEEP=data_path(driving._KEEP,"drivers")
from long_memory import Journal
from weather import Weather, day, dry_shod, felt, STANDARD
from wear import shelved
import pit
from parts.geometry import LINK
from driver_policy import update_preview, preview_speed
from human import Pilot

LAPS=2
TEST_LAPS=20            # the end of a test drive that nobody ends; the tank is empty long before
OUT=1300.               # m before the line where a test drive begins, on the last straight
COLORS=['#cefa49','#fd6253','#51b8ff','#ffbd42','#ae8aff','#3ae7b2','#fe84cf','#f0f3f6','#1cd4f0','#fb9225']
RIVALS=('Ember','Ion','Vega','Atlas','Sora')
TICK=.025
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
def inside(q,v):
    """World vector v in the frame of a body with quaternion q (w, x, y, z)."""
    w,u=q[0],-np.array(q[1:]);v=np.array(v,float);t=2*np.cross(u,v)
    return (v+w*t+np.cross(u,t)).tolist()
# Where each joint of the engine sits in the car, m: the middle of its screws.
JOINT_AT={}
for _s in SCREWS.values():
    if _s['joint']:JOINT_AT.setdefault(spot(_s['joint']),[]).append(_s['pos'])
JOINT_AT={j:[sum(x)/len(p) for x in zip(*p)] for j,p in JOINT_AT.items()}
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

class Car(Look,Sensors):
    def __init__(self,name,slot,owner=None,external=False,assembly=None):
        self.name,self.owner,self.external=name,owner,external
        self.id=secret()[:10]
        self.key=secret()
        self.color=COLORS[slot%len(COLORS)]
        self.talent=.85+.025*(slot%6) if not owner else 1.
        self.luck=random.random()*1000  # where this driver misjudges
        self.chased=0.                  # seconds that a faster car has been held up
        self.last=0 if owner else math.inf
        self.camera=''
        self.messages,self.events=[],deque(maxlen=128)
        self.wear_base={};self.drained={}      # litres that had run out when the garage last heard of it
        self.settled=False
        self.air=felt(STANDARD)                 # in which its driver has tried it
        self.action_seq=-1;self.radio_ack=0;self.image_clock=None
        self.caution=set();self.crooked=False
        self.slot=slot
        self.assembly=assembly or Assembly()
        self.car=None                   # index in the world
        self.gas=self.brake=self.clutch=self.foot=self.turn=self.line=0.;self.starter=self.button=False      # foot and button: what an agent that steers by itself asks of clutch and starter
        self.preview=self.forecast_time=None
        self.visual_turn=0.
        self.mode='Balanced'
        self.pace=1.
        self.direct=None
        self.life,self.stress=100.,22.
        self.workload=dict(acceleration=0.,throttle=0.,traffic=0.,incident=0.)
        self.finish=None;self.crossed=False
        self.lapstart=0.;self.laps_done=[]
        self.exit_station=None;self.pit_advice=None;self.aligned=self.askew=0.     # mean front toe as set up in degrees, and what a blow has added
        self.best=None
        self.incidents=0
        self.strayed=False              # report each excursion once
        self.turned=self.slid=0.;self.spins=0;self.whole=0.;self.shaken=-99.        # rad between nose and course now, and at most in this slide; damage before it; time of the last big moment
        self.cool=-10;self.what='';self.worst=0.   # latest incident: time, kind, closing speed
        self.pause=False
        self.note=''
        self.wrecked=self.gone=self.withdrawn=False;self.end='car failure';self.box_s=pit.station(slot);self.giving=-99.;self.last_wear=0.;self.recent=[];self.saved=self.version=None      # why a wrecked car is out, its place in the pits, when it last let another by
        self.still=0.                   # seconds at rest
        self.impact=0.                  # strongest closing speed so far, m/s
        self.knock=0.                   # m/s that the speed of the body has changed within a fifth of a second, from the engine
        self.hits=deque(maxlen=24);self.clock=0.   # recent contacts, for the view and the sound
        self.lost=[]                    # joints that separated
        self.stop=None                  # pit stop: order, state, time
        self.stops=0
        self.stored_tyres={}            # dry parts set aside when the crew fits loan wets
        self.use,self.loss=17.,31.
        self.back=None;self.jam=0.              # reversing out: where it began, and the time stood still before
        self.switched=-99.                      # when a rival last changed its mode
        self.easy=1.;self.coast=math.inf        # pace as driven, and the speed limit of a car without commands
        self.sway=self.pull=0.                   # sideways speed of the swing below, and how it grows
        self.swing=0.                           # metres off the usual line, for traffic
        self.free=self.bare=False               # traction and stability control switched off; ABS switched off
        self.felt=None;self.blows_w=np.zeros(size(JOINTS));self.blows_hz=np.zeros(size(JOINTS))
        self.pilot=self.report=None             # a person at the wheel, see human.py, and what the garage keeps of the drive
        self.bill=[]                            # damage found after the race: part and text
        self.blows={};self.peaks={};self.impacts=[];self.bumps={};self.scars=[0.]*4   # for the garage: hottest values, hits, dents the pit crew left
        self.noticed,self.adjusted=None,0.      # slack screws when the engine last heard of them
        self.aged_at,self.aged_sum,self.begun=0.,0.,False;self.told_at,self.unsaid,self.solving=0.,[],None      # what the engine had added up when the parts last aged
        self.crush_recorded=[0.]*8;self.crush_cells={};self.scraped={};self.look_revision=0
        self.build()
    def wet_fraction(self):
        """Share of the wheels that carry rain tyres."""
        return sum(self.assembly.variant.get('tyre.'+c)=='wet' for c in CORNERS)/4
    def command_lease(self):
        return 1. if self.direct is not None else 8. if self.external else 3.
    def build(self):
        """Read the assembled car: its specification, its joints and what the driver learns from it."""
        self.spec=pack(self.assembly.spec())
        self.joints={spot(k):v for k,v in self.assembly.installed_joints().items()}
        self.redline=float(self.spec[SPEC['limiter'].start]) or 9000.
        skill=known(self.spec,self.joints,self.air);self.ready=False  # study also prepares the current mode
        self.driver=Driver(skill or Skill(),self.talent,self.wet_fraction());self.driver.seed=self.luck;self.driver.ordered=bool(self.owner);self.fit()
    def breathe(self,air):
        """On a hotter or colder day the driver tries the car again."""
        if self.air!=felt(air):self.air=felt(air);self.ready=False
    def study(self):
        """Try the car, unless its driver knows it already. Takes about a second."""
        if self.ready:return
        spec,joints=self.spec,self.joints
        try:driver=Driver(learn(spec,joints,self.air),self.talent,self.wet_fraction());driver.seed=self.luck;driver.ordered=bool(self.owner);driver.limit(self.mode)
        except Exception:                       # a car nobody could try still starts, with a careful driver
            traceback.print_exc();driver=self.driver
        if spec is self.spec:
            self.driver=driver;self.ready=True
    def fit(self):
        self.dry_mass=sum(float(self.spec[SPEC[k]].sum()) for k in ('mass','driver_mass','upright_mass','wheel_mass','link_mass'))
        self.used=[self.assembly.worn['tyre.'+c] for c in CORNERS]
        self.fitted=dict(tyres=self.compound(),fuel=round(float(self.spec[SPEC['fuel'].start])/pit.DENSITY,1))
    def compound(self):
        kinds=[v['variant'] for k,v in self.assembly.state()['parts'].items() if k.startswith('tyre.') and isinstance(v,dict)]
        return '/'.join(dict.fromkeys(k.capitalize() for k in kinds)) or 'Medium'
    def loose(self):
        """A drift needs traction and stability control off. On a wet road the driver holds the car straight and wants both."""
        if self.pilot and self.pilot.on:return not self.pilot.tc
        return self.mode=='Drift' and (self.external or not self.driver.film)
    def unguarded(self):
        """Only a person may want to brake without ABS."""
        return bool(self.pilot and self.pilot.on and not self.pilot.abs)
    def switch(self,world):
        """The switches on the steering wheel for traction and stability control."""
        self.free=self.loose();self.bare=self.unguarded();spec=self.spec.copy()
        if self.free:spec[SPEC['tc_on']]=0.;spec[SPEC['esc_gain']]=0.
        if self.bare:spec[SPEC['abs_on']]=0.
        # Everything that changes while driving stays as it is now.
        for k in ('fuel','engine_health'):spec[SPEC[k]]=self.raw[k]
        spec[SPEC['tyre_burst']]=np.maximum(spec[SPEC['tyre_burst']],self.raw['burst'])
        world.car_respec(self.car,spec)
        self.installed_fuel=float(spec[SPEC['fuel'].start])
    def mark(self,other,point):
        """Where a contact lies on the car, and which way it pushes the metal."""
        q=self.one('quaternion');on=inside(q,[u-v for u,v in zip(point,self.one('position'))]);flank=abs(on[0])>.8 and abs(on[2])<1.7
        if other==-2:way=[0.,1.,0.]
        elif other==-1:
            k=index(self.s);x,z=center[k];tx,tz=center[index(self.s+STEP)]-center[k];n=math.hypot(tx,tz);side=math.copysign(1.,(point[2]-z)*tx-(point[0]-x)*tz);way=inside(q,[tz*side/n,0.,-tx*side/n])
        else:way=[-math.copysign(1.,on[0]),0.,0.] if flank else [0.,0.,-math.copysign(1.,on[2])]
        return dict(on=[round(v,3) for v in on],way=[round(v,3) for v in way])
    def sense(self,world):
        """What the person in the car would feel and hear, from the engine (engine/feel.def). The blows of loose joints are averaged over a third of a second."""
        self.felt=f=world.car_feel(self.car);keep=math.exp(-TICK/.33);blows=f[FEEL['knock']];self.blows_w*=keep;self.blows_w+=(1-keep)*blows
        at=np.flatnonzero(blows);self.blows_hz[at]=f[FEEL['knock_rate']][at]
    def feel_data(self):
        """For sound, picture and gamepad: how seat and steering wheel shake, and every loose thing that strikes, as [left, up, ahead, W, Hz, kg].
        Joints with play and every part that moves on its own strike in the engine's motion (car_feel, car_held)."""
        if self.felt is None:return {}
        r=lambda k,n=2:[round(v,n) for v in self.felt[FEEL[k]].tolist()]
        knocks=[(JOINT_AT.get(int(j),(0.,.4,0.)),self.blows_w[j],self.blows_hz[j],2.) for j in np.flatnonzero(self.blows_w>1e-5)]
        knocks+=[x for x in self.assembly.knocks.values() if x[1]>1e-5]
        knocks.sort(key=lambda x:-x[1]);return dict(feel=dict(seat=r('seat'),seat_rate=r('seat_rate',1),rim=r('rim')[0],rim_rate=r('rim_rate',1)[0],knocks=[[round(float(v),5) for v in (*at,w,hz,kg)] for at,w,hz,kg in knocks[:8]]))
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
        self.peaks,self.impacts,self.bumps,self.crush_cells={},[],{},{};return out['damage']
    def grow_old(self,world,over=False):
        """Let the parts age by what the engine has added up since the last time. Returns those that it should hear of. A start counts when the drive is over."""
        now=world.car_ageing(self.car);more=now-self.aged_sum;use={k:more[at].tolist() for k,at in AGEING.items()};self.aged_sum=now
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
    def refresh(self,world):
        out=world.car_state(self.car);self.read(out);self.raw=out;self.astray=self.assembly.out_of_place(world,self.car)
        f=out.__getitem__
        self.fuel=f('fuel')/pit.DENSITY;self.knock=f('jolt')
        self.turned=abs(math.atan2(self.side,self.ahead)) if self.speed>4 and self.gear>=0 else 0.
        self.engine=1-clip(f('engine_health'),0,1)
        self.offroad=sum(self.many('surface')[i]>=1.5 for i in range(4))
        self.locked=sum(x<-.5 for x in self.slips) if self.v>4 else 0
        self.spinning=sum(x>.35 for x in self.slips[2:]) if self.v>2 else 0
        self.temps=self.many('tread_temp');self.temp=sum(self.temps)/4
        self.tyre_life=[100*(1-u)*(1-clip(w,0,1)) for u,w in zip(self.used,self.stint_wear('wear'))]
        self.life=min(self.tyre_life)
        self.roofed=f('on_roof')>.5
        # The page asks at most every other tick: a blow on a kerb or a bump stop fades over a few ticks instead of falling between two answers.
        self.blows={k:tuple(max(x,.75*y) for x,y in zip(f(k),self.blows.get(k,(0.,)*4))) for k in ('kerb_load','stop_load')}
    def many(self,n):
        return tuple(self.raw[n])
    def one(self,n):return self.raw[n]
    def towed(self):return self.raw['wake_speed']>.5          # in the disturbed air of another car
    def zones(self):
        """Damage at the four corners, for the small car diagram."""
        d=self.many('damage');return [max(d[i],d[i+4],self.scars[i]) for i in range(4)]
    def telemetry(self):
        r=lambda x,n=4:[round(v,n) for v in x]
        return dict(id=self.id,name=self.name,box=round(self.box_s,1),look=self.appearance()[0],s=self.s,y=self.y,road_half=round(HALF[index(self.s)],2),v=self.v,along=round(self.ahead,2),yaw=self.yaw,steering=self.steering,gear=self.gear,
                    roll=self.ay,pitch=self.ax,body=self.zones(),wrecked=self.wrecked,offroad=self.offroad,locked=self.locked,spinning=self.spinning,
                    slip=self.beta,color=self.color,brake=self.brake,gas=self.gas,rpm=round(self.rpm),human=bool(self.owner),finish=self.finish,gone=self.gone,incidents=self.incidents,spins=self.spins,
                    pose=r(self.many('position')+self.many('quaternion')),moved=self.astray,wheels=r(self.many('wheel_position')+self.many('wheel_quaternion')),spin=r(self.many('spin_speed'),2),
                    slip_ratio=r(self.slips,3),slip_angle=r(self.angles,3),loads=r(self.loads,0),surface=r(self.many('surface'),0),damage=r(self.many('damage'),3),
                    kerb_load=r(self.blows['kerb_load'],0),stop_load=r(self.blows['stop_load'],0),soil_cover=r(self.many('soil_cover'),2),rail_set=round(self.one('rail_set'),3),
                    coolant_leak_area=round(self.one('coolant_leak_area'),6) if self.one('coolant_remaining')>.2 else 0.,       # what steams, not how much is left
                    boost=round(self.one('boost'),3),**self.gears(),push=[round(-self.many('seat_push')[0],3),round(self.many('seat_push')[2],3)],on_roof=self.roofed,hits=[h for h in self.hits if self.clock-h['t']<3],pit=bool(self.stop and self.stop['state']!='called'))
    def gears(self):
        """The last change of gear as [from, to, race clock when it was asked for, s without drive], and when the automatic will ask for which gear, as far as the revs tell."""
        was,to,age,cut=self.many('change');due,gear=self.many('change_due');name=lambda g:int(g) or -1
        return dict(shift=[name(was),name(to),round(self.clock-age,4),round(cut,4)] if age<3 else None,due=[round(self.clock+due,3),int(gear)] if due<.6 else None)
    def trackside_details(self):
        details=dict(lost=self.visible_joints,separated=len(self.visible_joints))
        # Smoke colour and squeal use a broad heat band only during a slide.
        if self.spinning or self.locked or abs(self.beta)>.1:
            details['tread_temp']=[40*round(v/40) for v in self.temps]
        if self.visible_engine:details['engine_health']=round(1-self.engine,3)
        return details
    def public(self):
        entry=self.telemetry()
        entry.update(self.trackside_details())
        return entry
    def data(self,public=None):
        return dict(self.telemetry() if public is None else public,**(dict(pilot=self.pilot.data(self.felt)) if self.pilot else {}),**self.feel_data(),limiter=self.redline,
                    tread_temp=[round(v) for v in self.temps],flat_depth=[round(x,6) for x in self.many('flat_depth')],wake_buffet=round(self.one('wake_buffet'),2),abs_fraction=[round(x,2) for x in self.many('abs_fraction')],
                    lost=self.lost,separated=len(self.lost),engine_health=round(1-self.engine,3),slope=self.slope,ax=self.ax,ay=self.ay,temps=self.temps,discs=self.many('disc_temp'),pressures=self.many('pressure'),
                    carcass=self.many('carcass_temp'),travel=self.many('travel'),camber=self.many('camber_deg'),coolant=self.one('coolant_temp'),oil=self.one('oil_temp'),oil_pressure=round(self.one('oil_pressure')),
                    engine=self.engine,suspension=min(1.,len(self.lost)/4),setup=self.fitted,impact=self.impact,mode=self.mode,
                    fuel=self.fuel,life=self.life,tyre_life=self.tyre_life,laps_done=list(self.laps_done),action_seq=self.action_seq,radio_ack=self.radio_ack,pace=self.pace,image_clock=self.image_clock,temp=self.temp,stress=self.stress,turn=self.visual_turn if self.preview else self.turn,
                    lapStart=self.lapstart,best=self.best,usage=self.use,wear=self.loss,section=section(self.s),
                    memory=sorted(self.caution),bill=self.bill,damaged=bool(self.bill),line=self.line,external=self.external,note=self.note,pit_advice=self.pit_advice,
                    stop=self.stop and {k:self.stop[k] for k in ('state','jobs','left','total','order')},stops=self.stops)

class Room:
    def __init__(self,solo,journal,weather='Dry',air=None,alone=False):
        self.laps=TEST_LAPS+1 if alone else LAPS
        self.alone=alone            # a test drive: nobody else on the road, from the line, until the driver has had enough
        self.seed=random.getrandbits(64)
        self.weather=None if weather=='Dry' else Weather(weather,self.seed)       # a dry race has none and computes nothing
        self.code=secrets.token_hex(3).upper()
        self.solo,self.journal=solo,journal
        self.lock=threading.RLock()
        self.world=World(TRACK);self.air=air or day(weather,self.seed);self.world.world_air(*self.air)
        self.cars=[]
        self.run='waiting'
        self.last=time.monotonic()
        self.t=0.
        self.race=secret()[:12]
        self.count=0                # contacts so far
        self.fresh=[]                           # hits still under way
        self.loose=[];self.space=12.   # metres between cars on the grid
        self.ended=[]              # cars whose drive is over and whose garage has not heard yet
        self.live=None
        self.phase=0
        self.wall=None              # wall-clock time of the latest tick, None in benchmarks
    def log(self,a,kind,text):
        if a.owner:
            if a.pilot and a.pilot.log and kind=='incident':a.pilot.log.note(text)
            self.journal.add(a.owner,self.race,kind,section(a.s),text)
            if self.live:a.recent=self.journal.read(a.owner,12)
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
    # ---------- incidents ----------
    def incident(self,a,what,closing=0.):
        """Log an incident. The physics has already applied its forces and damage."""
        # One slide along the rail is one incident, unless a harder hit follows.
        if self.t-a.cool<3 and (closing<4 or what==a.what and closing<1.5*a.worst):a.cool=self.t;return
        a.incidents+=1
        a.cool,a.what,a.worst=self.t,what,closing
        a.workload['incident']+=min(100-a.stress,10+4*closing)
        a.stress=min(100,a.stress+10+4*closing)
        description=what+' · '+section(a.s)
        if a.finish is None:a.note=description
        text=description
        if closing>1.2:
            text+=f' · impact closing speed {closing*3.6:.0f} km/h'
            if a.engine>.15:text+=f' · engine health {100-round(100*a.engine)}%'
        a.events.append(text)
        self.log(a,'incident',description+' at '+str(round(a.v*3.6))+' km/h')
    def slide(self,a):
        """Notice slides and spins, as the car makes them: the driver tells the strategist, and the next minutes are harder."""
        if a.turned>SLIDE:
            if not a.slid:a.whole=max(a.many('damage'))
            if a.turned>1.75>=a.slid:                         # past 100 degrees: this one is not caught any more
                a.spins+=1;a.stress=min(100,a.stress+25);self.log(a,'incident','Spun · '+section(a.s)+' at '+str(round(a.speed*3.6))+' km/h')
            a.slid=max(a.slid,a.turned)
        elif a.slid and a.turned<.5*SLIDE:
            top,a.slid=a.slid,0.
            if top>1.75:a.events.append('I spun · '+section(a.s)+(' · no damage' if max(a.many('damage'))<a.whole+.02 else ' · the car is hurt'))
            elif a.mode!='Drift':
                a.stress=min(100,a.stress+30*top)
                if top>MOMENT and self.t-a.shaken>15:a.shaken=self.t;a.events.append('Big moment there · '+section(a.s));self.log(a,'driver','Big moment · '+section(a.s)+f' · {math.degrees(top):.0f} degrees sideways')
    def contacts(self):
        """Turn the engine's contacts into hits for the view, and into incidents."""
        by={a.car:a for a in self.cars}
        met={}
        for i,other,closing,impulse,x,y,z in self.world.world_events():
            a=by.get(int(i));b=by.get(int(other)) if other>=0 else None
            if a is None:continue
            for c,o in ((a,b),(b,a)):
                if c is None:continue
                m=met.setdefault((c.id,o.id if o else int(other)),[c,o,0.,0.,None])
                m[2]+=impulse
                if m[4] is None or closing>m[3]:m[3],m[4]=closing,[x,y,z]
        points={}
        for (_,kind),(c,o,impulse,closing,point) in met.items():
            # The surface of a turning wheel moves fast even where it only rubs. A hit is never harder than the momentum it delivers:
            # about a quarter of the car's mass answers at a corner.
            old=next((h for h in reversed(c.hits) if h['other']==kind and self.t-h['t']<.12),None)
            hard=min(closing,(impulse+(old['impulse'] if old else 0.)) / max(1.,.25*(c.dry_mass+c.raw['fuel'])))
            if old:
                old['impulse']+=impulse
                if hard>old['closing']:old.update(closing=hard,point=point,**c.mark(kind,point))
            elif hard>.3:
                self.count+=1;old=dict(id=self.count,t=self.t,point=point,closing=hard,impulse=impulse,other=kind,**c.mark(kind,point))
                c.hits.append(old);self.fresh.append((c,old,'Contact with '+o.name if o else 'Hit the barrier' if kind==-1 else 'Hit the ground',.8 if o or kind==-1 else 2.5))
            if old and old['closing']>.5 and len(c.bumps)<200:
                c.bumps[old['id']]=old;c.look_revision+=1
            c.impact=max(c.impact,hard)
            points.setdefault(c.id,[]).append((point,kind==-2))
        for c in self.cars:
            values=c.raw['crush_energy_j']
            if values==c.crush_recorded:continue
            # The engine partitions plastic work between both cars and the rail.
            # Aggregate it once, per material zone, even after the event ring drains.
            q,at=c.one('quaternion'),c.one('position')
            local=[(inside(q,[u-v for u,v in zip(p,at)]),road) for p,road in points.get(c.id,())]
            under=bool(local) and all(road and p[1]<.3 for p,road in local);local=[p for p,_ in local]       # the floor scrapes the road
            for zone,(end,start) in enumerate(zip(values,c.crush_recorded)):
                energy=end-start
                if energy<=0:continue
                centre=zone_point(zone)
                point=min(local,key=lambda p:math.dist(p,centre)) if local else centre
                last,scrape=c.scraped.get(zone,(-9.,0.))
                if not local and self.t-last<.5:under=True                      # the last of a scrape can arrive a step late
                if under:
                    # Every scrape counts for itself: many that only mark the paint do not add up to a broken part.
                    scrape=scrape*(self.t-last<=.5)+energy;c.scraped[zone]=self.t,scrape
                    if scrape<=FELT:continue
                    if scrape-energy<=FELT:energy=scrape
                cell=c.crush_cells.get((zone,under))
                if cell is None:
                    cell=dict(point=list(point),energy=0.,**(dict(under=True) if under else {}))
                    c.impacts.append(cell);c.crush_cells[zone,under]=cell
                cell['energy']+=energy
                fraction=energy/cell['energy']
                cell['point']=[x+(y-x)*fraction for x,y in zip(cell['point'],point)]
            c.crush_recorded=values;c.look_revision+=1
        # An incident is judged once the hit is complete.
        for f in [f for f in self.fresh if self.t-f[1]['t']>=.12]:
            self.fresh.remove(f);c,h,what,least=f
            if h['closing']>least and not c.gone:self.incident(c,what,h['closing'])
    def debris(self):
        """Parts that broke off and move on their own: which car, which joint let go, pose and velocity."""
        by={a.car:a for a in self.cars};r=lambda x,n:[round(float(v),n) for v in x];out=[]
        for row in self.world.world_loose():
            a=by.get(int(row[0]))
            if a:out.append(dict(car=a.id,pos=r(row[2:5],4),quat=r(row[5:9],4),velocity=r(row[9:12],2),**{'part':joint_name(int(row[1])),**fallen(int(row[1]),r(row[12:15],4))}))
        return out
    def attrition(self,cars=None):
        """Feed joint loads to the assembly, which works screws loose, and return the changed joints to the world."""
        for a in self.cars if cars is None else cars:
            seconds=self.t-getattr(a,'last_wear',0.)
            if a.gone or seconds<=0:continue
            a.last_wear=self.t
            loads=self.world.car_joint_feedback(a.car)
            for j in np.flatnonzero(loads[:,2]>.5).tolist():
                if j in a.lost or not fitted(a.assembly,j) or j in LOOSE_JOINTS:continue      # what hangs on those falls as parts, see come_loose()
                a.lost.append(j)
                if len(a.lost)<=4:
                    text='Lost the '+joint_name(j)+' · '+section(a.s);a.events.append(text);self.log(a,'incident',text)
            if a.settled:continue
            off=a.assembly.take(self.world,a.car);a.assembly.heard(loads,seconds);self.come_loose(a,off)
            if a.owner:
                a.feel()
                if self.t-a.aged_at>=5:a.aged_at=self.t;self.wear_out(a)
                elif a.solving:
                    try:next(a.solving)
                    except StopIteration:a.solving=None;a.assembly.cache=None;self.tell(a,[])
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
        now=car.state_of_slack()
        if now!=a.noticed and self.t-a.adjusted>=1:a.noticed,a.adjusted=now,self.t;a.spec=pack(car.spec());self.world.car_adjust(a.car,a.spec)
    def wear_out(self,a):
        """The parts age. The engine hears of it when one has passed another quarter of its life or come to its end."""
        passed=a.grow_old(self.world);car=a.assembly;said=car.ended(passed) if passed else []
        for text in said[:3]:text+=' · '+section(a.s);a.events.append(text);self.log(a,'incident',text)
        a.unsaid+=passed
        # A new spec takes some 10 ms of the room's time. What has only aged can wait for company; what has ended cannot.
        if not a.unsaid or not said and not any(car.worn.get(i,0)>=1 for i in passed) and self.t-a.told_at<30:return
        passed,a.unsaid,a.told_at=a.unsaid,[],self.t;a.solving=a.solving or car.film_work(passed)
        self.tell(a,passed)
    def tell(self,a,passed):
        """The engine takes over what has worn. Oil films that are being solved again follow in some 30 ticks."""
        car=a.assembly;a.spec=pack(car.spec_aged());self.world.car_adjust(a.car,a.spec)
        for k in car.joints_of(passed):
            self.world.car_seat(a.car,spot(k),car.seat(k))
    # ---------- driving ----------
    def decide(self,a,ghost=False):
        """One driver's controls: steering, throttle, brake."""
        now=self.wall
        if a.wrecked or a.finish is not None or a.gone:
            if a.pilot:a.pilot.let_go(self,a)
            return 0.,0.,.4 if not a.roofed else 0.
        if a.stop and a.stop['state']=='work':return 0.,0.,.65
        if a.exit_station is not None or a.stop and 'station' in a.stop and a.s>=a.stop['station']-a.box_s-120:
            return pit.dock(self,a)
        if a.direct is not None and (now is None or now-a.last<1) and not a.stop and a.exit_station is None:a.clutch,a.starter=a.foot,a.button;return a.direct
        if a.pilot and (hands:=a.pilot.hold(self,a)):return hands
        i=index(a.s);me=a.driver
        # Agents and the camera model shift the car from the racing line.
        bend_input=a.visual_turn if a.preview else a.turn
        j=index(a.s+a.v*.10);shift=a.line if a.external else clip(bend_input*50,-.6,.6)
        side=clip(shift,-WIDE[0][j],WIDE[1][j]);target,heading=LINE[j]+side,HEAD[j]
        if side!=shift:heading+=(clip(shift,-WIDE[0][index(j*STEP+8)],WIDE[1][index(j*STEP+8)])-side)/8
        goal=me.goal(a) if not ghost else me.limit(a.mode)[i]*math.sqrt(me.feel)
        goal*=(a.easy if a.external else a.pace)*(1-.2*a.engine)
        if not a.external:
            if a.preview:goal=preview_speed(a,goal,MODES[a.mode][1])
            elif a.turn:goal=min(goal,math.sqrt(15*MODES[a.mode][1]/max(.001,abs(a.turn))))
        if a.caution and section(a.s) in a.caution:goal*=.93
        goal=min(goal,a.coast)
        if a.fuel<=0:goal=0.
        if a.stop:goal,target,heading=self.approach(a,goal,target,heading)
        goal,target,heading=self.share(a,goal,target,heading,ghost)
        out=me.drive(a,max(0.,goal),target,heading);a.clutch,a.starter=me.clutch,me.starter;return out
    def back_out(self,a,dt):
        """A car that stands nose-in at the rail, or across the road, backs out when no one is coming. Returns its controls, or None."""
        if a.wrecked or a.finish is not None or a.stop or a.fuel<=0 or a.pilot and (a.pilot.on or a.pilot.wish) or a.direct is not None and (self.wall is None or self.wall-a.last<1) or a.coast<1.:a.back=None;return None
        half=HALF[index(a.s)];side=1 if a.y>0 else -1;across=abs(a.yaw)>.5;pinned=abs(a.y)>half-.5 and side*a.yaw>.06
        coming=any(c is not a and not c.gone and c.v>4 and -10<(a.s-c.s+LENGTH/2)%LENGTH-LENGTH/2<40+5*c.v for c in self.cars) if a.back or abs(a.y)>half else False
        if not a.back:
            if coming and abs(a.y)>half and a.speed<6 and a.held<7:return 0.,0.,.6       # look before driving back onto the road
            # Off the road any car that wants to go and does not is stuck, whichever way it points: a flat tyre or the rail holds it.
            stuck=abs(a.y)>half-.5 and a.gas>.05
            a.jam=a.jam+dt*(1 if across or pinned else .4) if a.speed<.7 and self.t>10 and (across or pinned or stuck) else 0.
            if a.jam<1.2:return None
            # With the nose already toward the road there is no need to reverse. A wheel at full lock only ploughs the grass, so it pulls away with little.
            away=not across and not pinned
            a.back=dict(s=a.s,y=a.y,t=self.t,state='pull' if away else 'wait')
            if not away:a.events.append('Backing out · '+section(a.s))
        b=a.back
        moved=math.hypot(a.s-b['s'],a.y-b['y'])
        if b['state']=='wait':
            # The tail swings into the road, so let the others pass first. After a long wait take a smaller gap.
            if coming and self.t-b['t']<25:return 0.,0.,.6
            b.update(state='back',t=self.t,s=a.s,y=a.y)
        if b['state']=='back':
            # Keep the nose slightly toward the rail until the rear is on
            # the tarmac. Straightening on the verge can leave the car pinned.
            desired=side*min(.65,max(0.,(abs(a.y)-half+1.7)*.27))
            # A slow reverse can take longer on grass. Keep going while it gains lateral clearance.
            timeout=18 if abs(b['y'])-abs(a.y)>1. else 9
            done=abs(a.yaw)<.20 and abs(a.y)<half-.8 or moved>11 or moved>2.5 and a.y*(a.y-b['y'])>0 and abs(a.y)>half+.5 or self.t-b['t']>timeout
            if not done:
                a.driver.gear=-1;speed=-a.one('velocity')[2]
                return clip(1.6*(a.yaw-desired),-.5,.5),clip(.32-.16*speed,0,.35),clip((speed-2.6)*.4,0,.5)
            b.update(state='go',t=self.t)
        if a.speed>.7 and a.driver.gear==-1 or coming and self.t-b['t']<12:return 0.,0.,.7                      # stop first, and wait for a gap
        if b['state']=='go':b.update(state='pull',t=self.t)
        off=abs(a.y)>half-1.
        if a.speed<(7 if off else 4) and self.t-b['t']<(12 if off else 6):
            # Pull away with a little lock before asking for the racing line.
            a.driver.gear=1
            return clip(-a.yaw-.025*a.y,-.18,.18),.35,0.
        a.back=None;a.jam=-3.;a.swing=clip(a.y,1.5-half,half-1.5)-LINE[index(a.s)];a.sway=a.pull=0.
        return None
    def share(self,a,goal,target,heading,ghost):
        """Share the road: brake for cars ahead by what this car can do, and take the free place across the road that is fastest."""
        me=a.driver;top=me.limit(a.mode);queue=a.s<FORMATION
        power=.55*me.skill.brakes(a.v)                       # deceleration that leaves a reserve
        reach=max(70.,a.v*a.v/(2*power)+40)
        # Pass only where two cars fit side by side for long enough: `way` is the road left before the next real bend.
        way=me.runway(a.mode)[index(a.s)];mind=me.worth(a);clear=not queue and (way>max(50.,(WETMOVE[2] if me.film else 1.3)*a.v) or a.v<.45*top[index(a.s)])      # at walking pace there is always room
        def let(b):return self.t-b.giving<.5 and clear           # this car is being let past
        def fits(b,gap,closing):                             # share of the road that is left once a pass is complete, below 0 if it is not
            gain=max(closing,1.+.5*a.v*max(0.,mind/b.driver.worth(b)-1));return 1-(gap+7)/gain*a.v/max(1.,way)
        half=HALF[index(a.s+a.v*.10)];base=LINE[index(a.s+a.v*.10)];mine=a.y-LINE[index(a.s)]          # the line at this place, and how far this car is from it
        def tow(b,gap,closing,slow):                         # a long straight, and still far enough to pull out later
            return not slow and not queue and self.t-b.giving>.5 and a.v>45 and way>LONG*a.v and 12+2.2*closing<gap<60 and (gap>30 or abs(b.y-a.y)<1.8)
        free_line=not a.external or (a.mode=='Push' and abs(a.line)<.02)
        roadblock=overtake=False;ahead=[];beside=[]
        for b in self.cars:
            if b is a or b.gone:continue
            gap=math.remainder(b.s-a.s,LENGTH)
            # A faster car that has pulled out gets its place before it is alongside: the line would carry this car across the road meanwhile.
            if not (-6.5-(max(0.,b.v-a.v) if abs(b.y-a.y)>1.8 and not queue else 0.))<gap<reach:continue
            if gap<6.5 and not (queue and not b.wrecked) and not (gap<-3 and b.v<6):    # beside: keep to this side, a car's width away
                # Both lines may lead the cars together before either driver can react.
                side=1 if a.y>b.y else -1;soon=b.y+clip(LINE[index(b.s+.8*b.v)]-LINE[index(b.s)],-1.5,1.5);own=clip(LINE[index(a.s+.7*a.v)]-base,-1.5,1.5);beside.append((b,side,max(side*b.y,side*soon)+2.5+max(0.,-side*own)))
                if gap<=0:continue
            if gap<=0:continue
            closing=max(0.,a.v-b.v);when=min(gap/max(3.,closing),3.);k=index(b.s+b.v*when)
            # Both follow their lines, so compare distances from the line, now and where they will meet.
            now=b.y-LINE[index(b.s)];there=clip(LINE[k]+now+b.v*math.sin(b.yaw+b.beta-HEAD[index(b.s)])*min(when,1.),1.2-HALF[k],HALF[k]-1.2)-LINE[k]+base
            slow=b.wrecked or b.finish is not None or b.turned>.6 or b.v<(8. if queue else .5*top[index(b.s)])
            ahead.append((b,gap,closing,there,slow))
            roadblock|=slow and gap<30+4.5*closing
            # A car across the road, or on its way back onto it: everyone in sight lifts, as under a yellow flag.
            if (b.turned>.6 or b.back) and gap<40+4*a.v:goal=min(goal,max(14.,.75*a.v))
        ahead.sort(key=lambda x:x[1])
        if ahead and clear and free_line and a.mode!='Slow down':
            overtake=True;last=0.                              # a pass must reach the first gap in the train that is long enough to return to the line
            for b,gap,closing,_,_ in ahead:
                if gap>45 or last and gap-last>22:break
                last=gap;overtake=overtake and (let(b) or fits(b,gap,closing)>0)
        n=0;chosen=target
        if roadblock or overtake or any(side*target<edge for _,side,edge in beside):
            places=[target]+[(half-1.5)*k/8 for k in range(-8,9)]
            penalties=[.3*abs(c-target)+.35*abs(c-target-a.swing) for c in places]
            worth=[goal-p for p in penalties]
            free=[all(side*c>=edge for _,side,edge in beside) for c in places]
            for b,gap,closing,there,slow in ahead:
                wide=2.9 if slow or let(b) else 2.45
                if tow(b,gap,closing,slow):                          # stay in the hole that car makes in the air, and pull out late
                    for k,c in enumerate(places):worth[k]-=min(2.,.8*abs(c-there))
                    continue
                available=b.v+.3*max(0.,gap-10-2.2*closing)
                boxing=b.stop and b.stop['state']=='in' and b.v<25         # it will turn right to its box: only the left is free
                for k,c in enumerate(places):
                    if abs(c-there)<wide or boxing and c>there:worth[k]=min(worth[k],available-penalties[k])
            best=max(range(len(places)),key=worth.__getitem__)
            some=[n for n in range(len(places)) if free[n]]
            n=max(some,key=lambda n:worth[n]) if some else None
            if n is not None and beside and any(slow and gap<25 and abs(places[n]-there)<2.45 for b,gap,_,there,slow in ahead):n=None;goal=0.      # the free side is blocked: wait for the car alongside
            for b,_,_ in beside:                                 # the car behind gives way when both want the same place, or before a bend, but not next to a car that lets it by
                if math.remainder(b.s-a.s,LENGTH)>0 and b.v>3 and (not clear or self.t-a.giving<5 or fits(b,math.remainder(b.s-a.s,LENGTH),a.v-b.v)<-.15 and self.t-b.giving>.5 or n is None or abs(places[best]-places[n])>.5 and not let(b)):goal=min(goal,max(6. if b.v>6 else 0.,b.v-(7. if self.t-a.giving<5 or way<90 else 2.5)))
            chosen=a.y if n is None else places[n]
        want=chosen-target
        # Before a bend the car behind gives way, also when each could still keep to its own line.
        for b,_,_ in beside:
            if math.remainder(b.s-a.s,LENGTH)>0 and b.v>12 and not clear:goal=min(goal,b.v-(7. if self.t-a.giving<5 or way<90 else 2.5))
        # A clearly slower car lets the one behind it by where the pass can be finished: it keeps to its side and lifts.
        # In a queue only every other car lifts, or nobody would gain on anybody.
        if a.chased>3 and not queue and free_line and (not a.owner or a.mode in EASY) and not roadblock:
            c=max((c for c in self.cars if -max(18.,.65*a.v)<math.remainder(c.s-a.s,LENGTH)<9 and c is not a and not c.gone and c.finish is None),key=lambda c:math.remainder(c.s-a.s,LENGTH),default=None)
            if c and self.t-c.giving>.5 and c.driver.worth(c)>1.01*mind:
                side=-1 if c.y>a.y else 1;over=side*max(min(2.8,half-1.5),min(side*c.y+2.9,half-1.5),side*target,*(min(edge,half-1.5) for _,s,edge in beside if s==side))-target
                lead=math.remainder(c.s-a.s,LENGTH)
                if way>7.5*(9-lead) or self.t-a.giving<.3 and (clear or lead>0 and way>25):      # once begun it is finished, also where the line would lead back across the road; where the road ends, the car in front goes first
                    own=top[index(a.s)];want=over;goal=min(goal,.85*own,max(.55*own,c.v-8.))
                    if not ghost:a.giving=self.t
        if roadblock and a.v<20:                             # one at a time through the gap: the car behind waits
            block=min(g for b,g,_,_,slow in ahead if slow)
            for b,gap,_,_,slow in ahead:
                if gap<min(12.,block) and b.v>.7 and not b.wrecked:goal=min(goal,max(0.,(gap-7.5)*.8))
        if abs(want)<.02:want=0.
        for b,gap,closing,there,slow in ahead:
            off=mine-b.y+LINE[index(b.s)] if gap>12 else a.y-b.y
            beyond=(2.7 if slow else 2.45)-min(abs(off),abs(target+want-there) if (off>0)==(target+want>there) else 0.)       # metres across still missing
            if beyond<=0:
                if slow:goal=min(goal,max(b.v+20.,14.))
                # The bend comes before the pass is done. Fall back in good time, not when the cars already overlap.
                elif not clear and not queue and b.v>12:goal=min(goal,b.v-2.5+math.sqrt(power*max(0.,gap-7)))
                continue
            stand=8+2.2*beyond if slow else 7                # room to steer round: there is no reverse gear
            # A car that brakes hard ahead stops in less road than this car would take.
            most=math.sqrt(b.v*b.v*power/max(power,clip(-b.ax,0,12)-1)+2*power*max(0.,gap-stand))
            # Keep a gap in time, so a field that brakes for a bend does not bunch up.
            if not slow and gap<70:most=min(most,max(0,b.v+(gap-7-(.12 if clear else .22)*a.v)*.6-.25*closing))
            # On a long straight nobody lifts behind a car that is flat out as well: stay on the throttle, draw up and pull out.
            if not slow and not queue and a.v>45 and way>LONG*a.v and gap>9+1.6*closing and b.ax>-3:most=max(most,b.v+4)
            near=5+2.4*(beyond-.25)-.4*max(0.,a.held-1) if beyond>.5 else 0.     # the bodies are 2 m wide: 2.2 m to the side is past it
            if slow and n and gap>near:most=max(most,min(3.,.8*(gap-near+.4)))      # creep round it, while there is room to turn
            goal=min(goal,most)                              # the nearest obstacle decides, whatever the others allow
        # Move across smoothly: the sideways speed builds up and dies away, as a car's does.
        dt=TICK*(2 if ghost else 1);fast=min(2.5,.3+.1*a.v)  # forecasts take double steps
        if a.coast<ROLLING*.8:want=math.copysign(half-1.5,a.y)-target;fast*=.4      # a car without a driver draws aside, on its own side
        if WETSTOP and me.film and not roadblock:fast=min(fast,WETMOVE[1])
        edge=max(abs(target),half-clip(1.3+.014*a.v,1.5,2.0))     # keep further from the grass at speed
        later=[]                                             # the line may lead towards the edge sooner than the driver can steer back
        for x in (.6,1.2,1.8):d=LINE[index(a.s+a.v*x)]-base;later.append(math.copysign(max(0.,abs(d)-.55*fast*(x-.5)),d))
        want=clip(want,-edge-target-min(0,*later),edge-target-max(0,*later))-a.swing
        # Nobody swerves with tyres that are busy braking or cornering, unless the road is blocked.
        busy=min(1.,math.hypot(a.ax,a.ay)/me.skill.corner(a.v));push=3.5 if roadblock or a.v<15 else (WETMOVE[0] if me.film else 3.5)*max(.25,math.sqrt(1-busy*busy))
        if me.film and not roadblock:
            fast=min(fast,WETMOVE[1])
            if WETSTOP:
                # A move that cannot be stopped in time ends on the verge: no faster than the tyres can end it, and ending it comes first.
                fast=min(fast,math.sqrt(1.4*push*abs(want)))
                if a.sway*(clip(1.4*want,-fast,fast)-a.sway)<0:push=max(push,WETSTOP)
        ease=(WETMOVE[3] if me.film and not roadblock else EASE[1])*dt;a.pull+=clip(clip(EASE[0]*(clip(1.4*want,-fast,fast)-a.sway),-push,push)-a.pull,-ease,ease);a.sway+=a.pull*dt;a.swing+=a.sway*dt
        me.bow=clip(a.pull/max(6.,a.v)**2,-.01,.01)          # the move across bends the path as well
        heading+=clip(a.sway/max(6.,a.v),-.15,.15)
        return goal*(1-min(.14,7*abs(a.swing*ARC[index(a.s+a.v*.6)]))),target+a.swing,heading
    def attend(self,a,dt):
        """What a driver without commands does: hold the rolling-start speed for a while, then ease off. Changes of pace come gently."""
        if not a.external and a.preview:update_preview(a,self.t,dt)
        a.easy+=clip(a.pace-a.easy,-.07*dt,.5*dt)
        a.held=clip(a.held+(dt if a.v<1.5 else -.4*dt),0,8)   # seconds stuck in a queue: then a smaller gap will do
        # Is a faster car held up behind? Rivals also choose how hard to drive: attack the car ahead, and everyone on the last kilometres.
        near=[(d,b) for b in self.cars if b is not a and not b.gone and b.finish is None
              if -max(18.,.65*a.v)<(d:=math.remainder(b.s-a.s,LENGTH))<70]
        held=any(d<0 and b.driver.worth(b)>1.01*a.driver.worth(a) for d,b in near)
        a.chased=clip(a.chased+(dt if held else -.5*dt),0,12)
        if not a.owner and a.s>FORMATION:
            want='Push' if a.s>self.laps*LENGTH-5000 or any(d>0 for d,_ in near) else 'Balanced'
            if want!=a.mode and self.t-a.switched>8:a.mode,a.switched=want,self.t
        if self.wall is None:return
        if a.last and self.wall-a.last<a.command_lease():a.coast=math.inf
        elif not a.last and self.t<PATIENCE:a.coast=ROLLING
        else:a.coast=max(0.,min(a.coast,a.v+.5)-2.2*dt)
    def step(self,dt=TICK):
        """Advance the whole room by one control step."""
        # Tiny NumPy and ctypes calls repeatedly release the GIL. Keep Python
        # driver batches together across rooms; native integration can overlap.
        gate=_driver_gate if self.live else nullcontext()
        with gate:
            cars=[a for a in self.cars if not a.gone]
            self.controls(cars,dt)
        self.world.world_step(dt)
        self.readout(cars,dt,gate)
    def controls(self,cars,dt):
        if self.weather:self.weather.work(self,cars,dt)
        for a in cars:
            a.clutch,a.starter=0.,False;self.attend(a,dt);back=self.back_out(a,dt);wheel,a.gas,a.brake=back or self.decide(a)
            if back:a.starter=a.driver.restart(a)
            if a.loose()!=a.free or a.unguarded()!=a.bare:a.switch(self.world)
            self.world.car_input(a.car,(wheel,a.gas,a.brake,float(a.driver.gear),*a.depths));self.world.car_clutch(a.car,a.clutch);self.world.car_starter(a.car,a.starter)
    def readout(self,cars,dt,gate):
        self.t+=dt
        with gate:
            for a in cars:
                a.before=a.s;a.refresh(self.world);a.clock=self.t
                if a.owner:a.sense(self.world)
            self.contacts()
            for a in cars:
                if a.assembly.leaving:self.attrition([a])       # what falls is on the road in the same picture in which it is gone from the car
            if any(a.lost or a.assembly.shed for a in cars) or self.loose:self.loose=self.debris()
            # One read-and-clear per car per eight ticks, with distributed phases.
            batch=self.cars[self.phase::8]
            if batch:self.attrition(batch)
            self.phase=(self.phase+1)%8
            if not any(a.stop or a.wrecked or a.s>=self.laps*LENGTH for a in cars):
                for a in cars:self.follow(a,dt)
                return
        for a in cars:self.follow(a,dt)
    def follow(self,a,dt):
        """Bookkeeping for one car after the physics step."""
        a.slope=(height[(index(a.s)+1)%len(height)]-height[index(a.s)-1])/(2*STEP)
        a.still=a.still+dt if a.speed<.4 else 0.
        # A rear wheel knocked out of line steers the car. The driver feels it, slows down and comes in when a box lies ahead.
        toe=[float(x) for x in a.many('toe_deg')];crooked=max(abs(x) for x in toe[2:])
        # The front wheels steer, so only their difference shows a bent link, and only on a straight.
        if abs(a.steering)<.05:a.askew+=(abs(sum(toe[:2])/2-a.aligned)-a.askew)*min(1,dt/.3)
        a.driver.hurt=max(max(a.many('damage')),clip((max(crooked,a.askew)-.6)/4,0,1))
        if crooked>2.5 and not a.crooked and a.finish is None and not a.wrecked:
            a.crooked=True;left=a.s<(self.laps-1)*LENGTH-900;a.events.append('A rear wheel is out of line · '+('box for repairs?' if left else 'the car pulls to one side'))
            if left and not a.owner and not a.stop:self.call(a,dict(tyres=True,compound='Medium',fuel=None,repair=True))
        if a.finish is not None:
            # Marshals clear a stopped car after a while; finishers leave the track.
            if a.s>=self.laps*LENGTH or self.t-a.finish>25:a.gone=True;self.world.car_remove(a.car)
            return
        a.driver.sense(a,dt)
        if a.driver.compare(a,dt):
            if self.live:self.live.jobs.append(_pool.submit(a.driver.replan))
            else:a.driver.replan()
        if a.stop:self.service(a,dt)
        self.slide(a)
        if a.pilot and a.pilot.log:a.pilot.log.step(a,self.t)
        if a.offroad>=2 and not a.strayed:
            a.strayed=True
            self.incident(a,'Off track')
        if a.offroad==0:a.strayed=False
        near=any(b is not a and not b.gone and 0<math.remainder(b.s-a.s,LENGTH)<60 for b in self.cars)
        work=min(1.2,math.hypot(a.ax,a.ay)/a.driver.skill.corner(a.v))**2
        # Track the relative sources of workload over the same time window
        # for radio reports. The traces never feed back into the controls.
        if a.owner and not a.external:
            for name,value in (('acceleration',65*work),('throttle',8*a.gas),('traffic',10 if near else 0),('incident',0)):
                a.workload[name]+=(value-a.workload[name])*dt*.36
        a.stress=clip(a.stress+(13+65*work+8*a.gas+(10 if near else 0)-a.stress)*dt*.36,0,100)
        gone=max(1.,a.v*dt)
        if a.v>8:
            # Averages per lap at the present rate, over about 46 s.
            a.fuelwas,a.lifewas=getattr(a,'fuelwas',a.fuel),getattr(a,'lifewas',a.life)
            a.use+=((a.fuelwas-a.fuel)*LENGTH/(a.v*dt)-a.use)*dt/46
            a.loss+=(max(0,a.lifewas-a.life)*LENGTH/(a.v*dt)-a.loss)*dt/46
        a.fuelwas,a.lifewas=a.fuel,a.life
        if math.floor(a.s/LENGTH)>max(len(a.laps_done),math.floor(a.before/LENGTH)):
            crossing=self.t-dt*(a.s-math.floor(a.s/LENGTH)*LENGTH)/(a.s-a.before)
            out=self.alone and a.s<2*LENGTH                 # the way to the line is no lap
            if not out:a.laps_done.append(crossing-a.lapstart);a.best=min(a.laps_done)
            if a.pilot and a.pilot.log:a.pilot.log.lap(a,crossing,out)
            a.lapstart=crossing
            a.pit_advice=None
        broken=any(joint_group(j) in ('wheel','hub','link_out','link_in','coil_top','coil_bottom','rack') for j in a.lost)
        # A bent suspension can also leave a wheel standing across the car. Both front wheels steer together, so only their difference counts.
        broken=broken or abs(sum(toe[:2]))>ACROSS or crooked>ACROSS
        # Without gearbox, differential or drive shaft the engine turns and the car stands.
        broken=broken or a.still>10 and a.gas>.05 and any(joint_group(j) in ('shaft','gearbox','diff') for j in a.lost)
        if not a.wrecked and (a.knock>HURT or a.engine>=.95 or a.roofed and a.speed<3 or broken and (a.v<12 or abs(a.y)>HALF[index(a.s)]+1.)):
            a.wrecked=True;a.end='engine failure' if a.engine>=.95 else 'heavy crash' if a.impact>5 else 'car failure';a.events.append(a.end.capitalize()+' · '+section(a.s))
        stuck=a.still>25 and not a.stop and not a.pause and self.wall is None and not (a.pilot and a.pilot.on)      # a person who works a car free, or thinks, stays in the drive
        working=a.stop and a.stop['state']=='work'
        retired=(a.wrecked and a.still>.8 or (a.fuel<=0 or a.life<=0) and a.still>.5 or stuck)
        if a.s>=self.laps*LENGTH or retired and not working:
            line=self.laps*LENGTH
            a.crossed=a.s>=line
            a.finish=(self.t-dt*(a.s-line)/(a.s-a.before)
                      if a.before<line<=a.s else self.t)
            a.note='Chequered flag' if a.s>=self.laps*LENGTH else 'Retired · '+a.end if a.wrecked else 'Retired'
            self.close(a)
            self.log(a,'result',f'{a.note} · {self.t:.1f} s · Incidents: {a.incidents} · {a.mode}')
    def close(self,a):
        """The drive is over: work out what it did to the parts."""
        a.stop=None;a.exit_station=None
        if not a.owner or a.settled:return
        self.attrition([a]);fuel=a.fuel
        a.settle(False,self.world);a.bill=sight.beside(a.assembly);a.settled=True
        if a.pilot:a.report=a.pilot.report(a,self,fuel)
        if a.bill:self.log(a,'driver',f'Damaged parts ({len(a.bill)}) · '+', '.join(x['text'] for x in a.bill[:3]))
        self.ended.append(a)
    # ---------- pit stops ----------
    def call(self,a,order):
        """Radio call: come in at the end of this lap, or stay out."""
        if order=='cancel':
            a.pit_advice=None
            if a.stop and a.stop['state']=='called':
                a.stop=None;a.events.append('Pit stop cancelled');return a.events[-1]
            return 'Already in the pits' if a.stop else 'Staying out'
        if a.stop and a.stop['state']!='called':raise ValueError('The car is already in the pits')
        if a.finish is not None or a.wrecked:raise ValueError('The race is over for this car')
        a.pit_advice=None
        a.stop=dict(order=order,state='called',jobs=[],left=0.,total=0.)
        a.events.append('Box this lap · '+', '.join(filter(None,(order.get('compound','')+' tyres' if order.get('tyres') else '','fuel' if order.get('fuel') !=0 else '','repairs' if order.get('repair') else ''))).strip())
        return a.events[-1]
    def approach(self,a,goal,target,heading):
        stop=a.stop
        gap=pit.distance(a.s,a.box_s)
        decel=min(5.,.5*a.driver.skill.brakes(a.v)) if self.weather else 5.
        if stop['state']=='called':
            if gap>=max(700.,a.v*a.v/(2*decel)+60) or gap<a.v*a.v/(2*decel)+5:
                return goal,target,heading
            stop['station']=a.s+gap
            stop['state']='in';a.events.append('Pit stop · slowing for the box')
        gap=stop.get('station',a.s+gap)-a.s
        goal=min(goal,math.sqrt(2*decel*max(0.,gap-.35)))
        to_entry=gap-a.box_s+120
        goal=min(goal,math.sqrt(7.**2+2*decel*max(0.,to_entry)))
        if to_entry<100:target,heading=pit.LANE,0.
        if gap<65:goal=min(goal,7.)
        return goal,target,heading
    def service(self,a,dt):
        stop=a.stop
        if stop['state']=='in' and 'station' in stop:
            overshoot=a.s-stop['station']
            if overshoot>2. or (overshoot>=-.15 and a.speed<.4 and abs(a.y-pit.SIDE)>=1.1):
                a.events.append('Missed the pit box · request another stop')
                a.exit_station=stop['station'];a.stop=None
                return
        if stop['state']=='in' and a.speed<.5 and abs((a.s-a.box_s+LENGTH/2)%LENGTH-LENGTH/2)<2 and abs(a.y-pit.SIDE)<1.1:
            self.attrition([a]);a.settle(world=self.world)
            _,stop['jobs'],_,stop['total'],_=pit.work(a.assembly,stop['order'],a.fuel,a.use*(self.laps-a.s/LENGTH)*1.06+1)
            stop['left']=stop['total'];stop['state']='work'
            a.events.append(f"In the box · {', '.join(stop['jobs']) or 'no work'} · about {stop['total']:.0f} s")
        elif stop['state']=='work':
            stop['left']=max(0.,stop['left']-dt)
            if stop['left']<=0:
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
                a.assembly=serviced;a.spec=spec;a.joints=joints;a.installed_fuel=float(spec[SPEC['fuel'].start])
                a.exit_station=stop.get('station',a.s);a.still=0.;a.stops+=1;a.stop=None
                for key,changed in [('wear',tyres),('disc_wear',discs),('pad_wear',pads)]:
                    a.wear_base[key]=tuple(0. if i in changed else v for i,v in enumerate(a.wear_base[key]))
                a.fit();a.refresh(self.world)
                if tyres:a.driver.feel=.9
                if stop['order'].get('work') or tyres or discs or pads or links:
                    if self.live:self.live.jobs.append(_pool.submit(self.relearn,a))
                    else:self.relearn(a)
                a.events.append('Pit stop done · go')
                self.log(a,'driver','Pit stop · '+', '.join(stop['jobs']))
    def relearn(self,a):
        spec=a.spec
        driver=Driver(learn(spec,dict(a.joints),a.air),a.talent,a.wet_fraction())
        for m in (a.mode,'Balanced'):driver.limit(m)
        with self.lock:
            if a.spec is spec and not a.gone:
                driver.seed=a.driver.seed;driver.ordered=a.driver.ordered;a.driver=driver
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
    def common(self):
        """Public scalar fields shared by both embedded and hosted snapshots."""
        return dict(room=self.code,solo=self.solo,**(dict(alone=True) if self.alone else {}),race=self.race,state=self.run,
                    clock=self.t,air=dict(zip(('celsius','pascal','humidity'),self.air)),ready=sum(a.ready for a in self.cars),laps=self.laps,length=LENGTH,
                    loose=self.loose)
    def snapshot(self,a):
        return dict(self.common(),box=dict(s=a.box_s,y=pit.SIDE),**self.sky(a),host=self.host() is a,car=a.data(),grid=[b.public() for b in self.order()],
                    lag=self.live.skipped if self.live else 0.,paused=a.pause,connected=time.monotonic()-a.last<a.command_lease())
    def sky(self,a):
        """The weather with the words for this car; nothing when the race is dry."""
        return {'weather':self.weather.data(a)} if self.weather else {}

def joint_group(j):
    return next(name for name,span in JOINTS.items() if span.start<=j<span.stop)
_pool=ThreadPoolExecutor(6)
_driver_gate=threading.Lock()
# How far a driver may move off the line to the left and to the right, smooth along the road.
def _room(side):
    x=np.maximum(0,np.asarray(HALF)-1.5-side*np.asarray(LINE));x=np.min([np.roll(x,k) for k in range(-9,10)],0)
    for _ in range(3):x=(np.roll(x,2)+np.roll(x,1)+x+np.roll(x,-1)+np.roll(x,-2))/5
    return x.tolist()
WIDE=(_room(-1),_room(1))
FORMATION=430.          # metres into the first lap before anyone may pass
ROLLING=26.             # m/s at the start
LONG=8.            # seconds of free road ahead that make a long straight, where cars follow in the slipstream
EASY=('Save fuel','Slow down','Protect tyres','Drift')      # modes in which a player's car lets faster ones by
WETMOVE=(1.8,1.3,2.,15.) # on a wet road: push in m/s2, sideways speed, s of free road for a pass, m/s3
WETSTOP=1.2             # m/s2 at least to end a move on a wet road
EASE=(8.,40.)            # how a driver moves across the road: 1/s towards the sideways speed, and m/s3 at most
SLIDE,MOMENT=.14,.21     # rad between nose and course: a slide, and one to talk about
ACROSS=30.              # degrees out of line at which a wheel no longer rolls
PATIENCE=20.            # seconds that a car waits for its driver's first command
def fill(entries):
    """Rivals in their own cars. The physics library releases the interpreter lock, so trials run side by side."""
    def one(e):
        name,slot=e
        if name not in _rivals:_rivals[name]=tuned(name).save()
        return Car(name,slot,assembly=Assembly(_rivals[name]))
    return list(_pool.map(one,entries))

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
    catchup=4*TICK

    def __init__(self,arena,room):
        self.arena,self.room=arena,room
        self.condition=threading.Condition()
        self.shown=threading.Condition();self.edition=0      # for a person's page, which waits for each new picture of the race
        self.commands=deque()
        self.frames={};self.looks={};self.mail={};self.private={}
        self.presence={};self.pages={};self.budgets={}
        self.jobs=list(getattr(room,"preparation",()));self.stopping=False
        self.skipped=0.;self.active=False;self.cpu=0.
        self.thread=threading.Thread(target=self.run,name='race-'+room.code,daemon=True)

    def register(self,a):
        now=time.monotonic()
        with self.condition:
            self.presence[a.id]=self.pages[a.id]=now
            self.mail[a.id]=deque(maxlen=128)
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

    def publish(self):
        r=self.room
        # Encode each grid car once, then reuse those bytes in every private frame.
        base={a.id:wire(a.telemetry())[:-1]+b',' for a in r.cars}
        public={a.id:base[a.id]+wire(a.trackside_details())[1:] for a in r.cars}
        common=wire(r.common())[:-1]+b',"grid":['+b','.join(public[a.id] for a in r.order())+b']'
        frames={};looks={}
        for a in r.cars:
            key,look=a.shown
            looks[key]=self.looks.get(key) or wire(look)
            if a.id not in self.presence:continue
            personal=base[a.id]+wire(a.data({}))[1:]
            car=b'"car":'+personal+b','+wire(dict(r.sky(a),box=dict(s=a.box_s,y=pit.SIDE),host=r.host() is a,paused=a.pause))[1:-1]
            last_message=a.messages[-1]['seq'] if a.messages else 0
            stamp=(last_message,a.recent,a.camera)
            previous=self.private.get(a.id)
            if previous is None or previous[0]!=stamp:
                info=wire(dict(messages=a.messages,memory=a.recent,image=a.camera))[1:-1]
                self.private[a.id]=(stamp,info)
            frames[a.id]=(common+b','+car,self.private[a.id][1],a.last+a.command_lease())
        # A client may fetch a hash just after the next tick changes the body.
        cache=self.looks
        if not looks.keys()<=cache.keys():
            cache={key:body for key,body in cache.items() if key not in looks}
            cache.update(looks)
            while len(cache)>64:cache.pop(next(iter(cache)))
        # Copying a snapshot never holds the world lock. Events transfer once per manager.
        with self.condition:
            for a in r.cars:
                if a.id in self.mail:
                    self.mail[a.id].extend(a.events)
                    a.events.clear()
            self.frames=frames;self.looks=cache
            self.published_at=r.last
            self.published_lag=self.skipped
            self.advancing=self.active
        with self.shown:self.edition+=1;self.shown.notify_all()

    def next(self,seen):
        """Wait for the first state after `seen`, but not longer than two ticks: a race that stands still has no news."""
        with self.shown:
            self.shown.wait_for(lambda:self.edition!=seen,2*TICK);return self.edition

    def read(self,a,agent,encoded):
        now=time.monotonic()
        with self.condition:
            if a.id not in self.presence or a.id not in self.frames:raise Gone('Session unavailable')
            base,info,deadline=self.frames[a.id]
            lag=self.published_lag+(max(0.,now-self.published_at-TICK) if self.advancing else 0.)
            if agent:tail=info
            else:
                tail=b'"events":'+wire(list(self.mail[a.id]))
                self.mail[a.id].clear()
        body=base+b','+tail+b',"connected":'+(b'true' if now<deadline else b'false')+b',"lag":'+wire(round(lag,4))+b'}'
        return body if encoded else json.loads(body)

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
            debt=max(0.,now-r.last-self.catchup)
            self.skipped+=debt;r.last+=debt
            while r.last+TICK<=now:
                r.last+=TICK;r.wall=r.last
                r.step()
                with _driver_gate:self.publish()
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
                shown=live.looks
                return dict(looks={k:json.loads(shown[k]) for k in d.get('ids',[]) if k in shown})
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
                    live.presence.pop(a.id,None);live.pages.pop(a.id,None);live.mail.pop(a.id,None);live.private.pop(a.id,None)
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
            team.__dict__=vars(car).copy()
        fresh.cars=teams
        fresh.lock,fresh.code,fresh.live=room.lock,room.code,room.live
        room.__dict__=vars(fresh).copy()
        if room.live:
            live=room.live
            with live.condition:
                live.skipped=0.;live.active=False;live.private.clear()
                for car in teams:
                    live.mail[car.id].clear()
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
            with room.live.condition:
                prior=list(room.live.mail[a.id]);room.live.mail[a.id].clear()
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
