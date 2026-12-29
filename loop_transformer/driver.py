"""The built-in driver. It learns a car from short trials in a private world, plans a speed for every part of the lap,
and steers with preview, slip feedback and countersteer. It reads sensors only; it never changes the car's physics."""
import json, math, os, random, hashlib, threading
from bisect import bisect
from copy import copy
from functools import lru_cache
from pathlib import Path
import numpy as np
from circuit import LENGTH, STEP, bend, slope, crest, line, drift, arc, index, section
from engine import World, SPEC, _lib, _index, _nord_surface
import circuit

G=9.81
WHEELBASE=2.79
MODES={'Balanced':(82,.92),'Push':(92,.98),'Save fuel':(70,.80),'Slow down':(47,.60),'Protect tyres':(71,.78),'Drift':(75,.80)}
# Chance of misjudging a corner, as a fraction of entry speed.
ERROR={'Balanced':.022,'Push':.035,'Save fuel':.013,'Slow down':.005,'Protect tyres':.013,'Drift':.02}
# The road as the engine has it: the crests are sharper than in the smoothed profile, and the Karussells are banked.
_surface,_rise=_nord_surface(circuit);_h=circuit.height+_rise
def _change(x,k):return (np.roll(x,-k)-np.roll(x,k))/(2*k*STEP)
crest=circuit.smooth(_change(_change(_h,1),2),3);_sharp=_change(_change(_h,1),1)
BEND,SLOPE,CREST,LINE,HEAD,ARC=(x.tolist() for x in (bend,slope,crest,line,drift,arc))
FLY=np.where(_sharp<-.0004,.97*np.sqrt(9.81/np.maximum(-_sharp,1e-6)),200.).tolist()       # m/s at which the tyres still press on a crest
BANK=_surface[:,1].tolist()                                                                # tan of the bank angle, positive with the left lane sunk
HALF=circuit.half.tolist()                                                                 # metres from the centre line to the edge of the tarmac
TILT=.20                                                                                   # share of the banking's help that a driver trusts: the concrete is rough and the lane ends in a lip
def tilt(i,y,grip):
    """How much more a bend can take in the banked lane, for a car at y with this grip in g."""
    b=BANK[i]
    if not b or ARC[i]*b>0 or not SLAB[0]<HALF[i]+math.copysign(1,b)*y<SLAB[1]+circuit.lane[i]:return 1.
    t=abs(b);return 1+TILT*((grip+t)/max(.3,1-grip*t)/max(.1,grip)-1)
SLAB=circuit.LIP+.9,circuit.LIP-.9                          # metres from the low edge at which a car is in the concrete lane, all but the outer shoulders of its tyres
def clip(v,a,b):return min(max(v,a),b)

class Sensors:
    calm=1.                                             # how hard the hands answer a slide: less at high speed, for someone who feels it late
    held=0.;giving=-99.                                 # when this car last made room for a faster one
    depths=(0.,)*4;floated=-99.;advised=0       # rain only: metres of water under each wheel, last aquaplaning, laps with advice
    """Reads the engine's state for one car into plain attributes. Right is positive for y, yaw, side, ay and rate."""
    def read(self,out):
        f=many=out.__getitem__
        self.s,self.y,self.yaw=f('s'),f('y'),f('yaw')
        left,_,ahead=many('velocity')
        self.v,self.side,self.ahead=max(0.,ahead),-left,ahead
        self.speed=math.hypot(left,ahead)
        self.rate=-many('angular_velocity')[1]
        gl,_,gz=many('acceleration')
        self.ax,self.ay=gz,-gl
        self.steering=f('steering')
        self.rpm,self.gear=f('rpm'),int(f('gear'))
        self.slips=many('slip_ratio');self.angles=many('slip_angle');self.loads=many('load')
        self.beta=math.atan2(self.side,max(self.v,3.))      # body slip angle at the centre of gravity
        return self

# ---------- learning ----------
def ring(radius):
    """A closed circular track, turning right."""
    n=max(24,round(math.tau*radius/STEP));t=np.arange(n)*math.tau/n
    return np.stack([radius*np.sin(t),radius*(1-np.cos(t)),0*t,0*t+1/radius,0*t],1)

def interpolate(pairs,x,square=False,inverse=False):
    """Scalar linear interpolation on the few measured points of a driving trial."""
    i=1 if inverse else 0
    previous=None
    for pair in pairs:
        right=pair[i]*pair[i] if square else pair[i]
        value=pair[1-i]
        if x<right:
            if previous is None:return value
            return last_value+(value-last_value)/(right-previous)*(x-previous)
        previous,last_value=right,value
    return last_value

class Skill:
    """What the driver knows about one car."""
    lat=((20.,10.),(40.,11.),(70.,13.))     # speed, steady lateral acceleration
    stop=((15.,9.),(45.,10.),(75.,12.))     # speed, deceleration at the brake pressure in `pedal`
    go=((10.,6.),(30.,5.),(50.,3.),(80.,.8))
    under=((20.,.003),(40.,.002),(70.,.002))   # speed, extra steering per m/s^2 in a steady corner
    peak=.12                                # front slip angle at the limit
    rear=.10
    bite=((0.,0.),(.85,10.),(1.,10.))        # deceleration for each pedal position
    pedal=.85
    ratios=(0.,);redline=8000.               # engine rpm per m/s in each gear, limiter
    tc=1.                                   # traction control in the car
    wetroad=False                           # which of the HANDS
    damp=1.                                 # share of the dry grip that the water leaves here and now
    wet=()                                  # share of the dry grip for each of DEPTHS at each of PACES, once tried
    trail=.45                               # share of the braking given up where a bend takes all grip, for a tail that stays in line
    lean=1.                                 # what the banking under the car adds
    def corner(self,v):return max(.6,self.damp*self.lean*interpolate(self.lat,v*v,square=True))
    def brakes(self,v):return max(.5,self.damp*interpolate(self.stop,v))
    def left(self,depth,v):
        """Share of the dry grip at speed v that is left in water of this depth in mm."""
        if depth<=0 or not self.wet:return 1.
        i=bisect(DEPTHS,depth)-1;f=0. if i>=len(DEPTHS)-1 else (depth-DEPTHS[i])/(DEPTHS[i+1]-DEPTHS[i]);i=min(i,len(DEPTHS)-1);k=min(i+1,len(DEPTHS)-1)
        j=min(max(bisect(PACES,v)-1,0),len(PACES)-2);g=min(1.,max(0.,(v-PACES[j])/(PACES[j+1]-PACES[j])));a,b=self.wet[i],self.wet[k]
        return (a[j]+(a[j+1]-a[j])*g)*(1-f)+(b[j]+(b[j+1]-b[j])*g)*f
    def spare(self,car,curve,goal,trust=1.):
        """Share of the braking that cornering leaves over, and somewhat more when the car is too fast for the bend."""
        used=max(abs(car.ay),car.v*car.v*abs(curve))/(self.corner(car.v)*trust);return max(math.sqrt(max(.03,1-min(1,used)**2)),clip(.2+4*(car.v/max(goal,1.)-1.02),.2,.75))
    def press(self,slow):
        """Pedal for a deceleration in m/s2, as this car's brakes answer."""
        return interpolate(self.bite,slow,inverse=True) if slow>0 else 0.
    def extra(self,v):return interpolate(self.under,v)
    def pull(self,v):return interpolate(self.go,v)

DEPTHS=(0.,.12,.3,.6,1.,1.6,2.6,4.5);PACES=(12.,20.,30.,42.,56.,72.)      # mm of water, m/s

class _Trial(Sensors):
    water=0.                                # metres under every wheel
    def __init__(self,spec,joints,track,v,air=()):
        self.w=World(track)
        if air:self.w.world_air(*air)
        self.i=self.w.car_add(spec,8.,0.,v)
        for j,x in joints.items():self.w.car_joint(self.i,j,x)
        self.t=0.;self.read(self.w.car_state(self.i))
    def go(self,steer,gas,brake,gear=0,dt=.02):
        self.w.car_input(self.i,(steer,gas,brake,gear,*(self.water,)*4));self.w.world_step(dt);self.t+=dt
        return self.read(self.w.car_state(self.i))

def _keep(c,k,skill,target=0.):
    return steer(c,k,k,target,0.,skill)

def _corner(spec,joints,air,skill,radius):
    """Speed rises slowly on a skid pad until the car runs wide, spins or will not go faster."""
    c=_Trial(spec,joints,ring(radius),math.sqrt(6.*radius),air);k=1/radius;goal=c.v;best=(c.v,5.);under=[];smooth=0.;seen=[]
    while c.t<16:
        goal+=.02*min(1.8,.05*radius+.6);c.go(_keep(c,k,skill),clip((goal-c.v)*.5+.15,0,1),clip((c.v-goal-1)*.3,0,1))
        smooth+=(c.v*min(c.v*k,c.rate)-smooth)*.05
        if c.t>1.5 and abs(c.y)<3. and abs(c.beta)<.16 and abs(c.yaw+c.beta)<.03:     # steady, not already running wide
            if smooth>best[1]:best=(c.v,smooth);seen.append((smooth,max(.05,abs(c.angles[0]+c.angles[1])/2),max(.04,abs(c.angles[2]+c.angles[3])/2)))
            under.append((c.steering-WHEELBASE*k)/max(3.,smooth))
        if c.t>2 and (abs(c.y)>4. or abs(c.beta)>.35 or c.v<goal-4):break
    if seen:
        _,skill.peak_seen,skill.rear_seen=next(x for x in seen if x[0]>=KNEE*best[1])      # more slip than this brings next to nothing
        # A car whose tail slides ever more on the last few per cent of grip is not to be held there on a real road.
        early=next(x for x in seen if x[0]>=.97*best[1])[2];best=best[0],best[1]*(1-TAIL*clip((seen[-1][2]/early-1.1)/.2,0,1))
    part=under[len(under)//4:max(1,3*len(under)//4)]
    return best,(sum(part)/len(part) if part else skill.extra(c.v))

def _tighten(skill,v,slowest,share):
    """A road that tightens just as fast as the plan with this share would slow the car down, and that plan."""
    x=y=h=0.;track=[];plan=[]
    for n in range(150):
        u=clip(.2+.72*(n*STEP-60)/70,.2,.92) if n>=15 else 0.
        slow=skill.brakes(v)*(BRAKE[0]+BRAKE[1]*.91)*(1-share*u**TRAIL[1])*math.sqrt(1-.92*u*u) if u and v>slowest else 0.
        k=u*skill.corner(v)/(v*v);track.append((x,y,0.,k,0.));plan.append((v,slow))
        h+=k*STEP;x+=STEP*math.cos(h);y+=STEP*math.sin(h);v=max(slowest,math.sqrt(v*v-2*slow*STEP))
    return np.array(track),plan
def _brake_in(spec,joints,air,skill,v,slowest,share):
    """How far the tail comes out, in rad, and how far the car runs wide, in m, when it brakes into such a bend a little too fast."""
    track,plan=_tighten(skill,v,slowest,share);c=_Trial(spec,joints,track,v,air);worst=wide=0.
    while c.t<9 and c.s<560:
        i=int(c.s/STEP);j=int((c.s+c.v*.12)/STEP);goal=1.06*min(plan[i][0],plan[int((c.s+c.v*.18)/STEP)][0]);k=track[i][3];foot=0.
        if c.v>goal-1 and c.s>50:foot=min(skill.press(plan[j][1]*clip(c.v-goal+1,0,1)+(c.v-goal-.2)*3.2),skill.press(skill.brakes(c.v)*skill.spare(c,k,goal)),skill.pedal)
        c.go(steer(c,k,track[j][3],0.,0.,skill),0. if foot>0 else clip((goal-c.v)*.3+.22,0,.5),foot)
        worst=max(worst,-c.beta)
        if k:wide=max(wide,-c.y)
        if worst>.4 or abs(c.y)>6:return .5,6.
    return worst,wide
def _trail(spec,joints,air,skill):
    """Brake into bends harder and harder, until the tail comes round or the front no longer turns in. The share of the braking to give up, and whether it was the tail in even the gentlest trial."""
    good=.9;calm=[_brake_in(spec,joints,air,skill,*x,good)[0] for x in TIGHTEN]
    for share in (.75,.6,.45):
        found=[(b>c+.065,w>WIDE) for (b,w),c in zip([_brake_in(spec,joints,air,skill,*x,share) for x in TIGHTEN],calm)]
        if any(map(any,found)):return min(.9,good+.05),good>.85 and any(tail for tail,_ in found)
        good=share
    return good,False

def _key(spec,joints,air):
    return hashlib.sha256(_STAMP+np.asarray(spec,float).tobytes()+json.dumps(sorted((_index(j),[float(v) for v in x]) for j,x in joints.items())).encode()+(repr(tuple(air)).encode() if air else b'')).hexdigest()
def known(spec,joints={},air=()):
    """What an earlier trial of this very car showed, from memory or disk, or None."""
    key=_key(spec,joints,air)
    with _lock:
        if key in _known:return _known[key]
    try:data=json.loads((_KEEP/(key+'.json')).read_text(encoding='utf-8'))
    except (OSError,ValueError):return None
    skill=Skill();deep=lambda x:tuple(map(deep,x)) if isinstance(x,list) else x
    for k,v in data.items():setattr(skill,k,deep(v))
    with _lock:_known[key]=skill
    return skill
def learn(spec,joints={},air=()):
    """Skid pads, a full stop and a run through the gears. Takes about a second, once per distinct car."""
    old=known(spec,joints,air)
    if old:return old
    key=_key(spec,joints,air)
    skill=Skill();skill.lat=((0.,30.),);wide=ring(6000.);lat=[];turns=[];x=np.asarray(spec,float)
    turn=x[SPEC['final'].start]*30/math.pi/max(.2,float(x[SPEC['tyre_radius']][2]))
    skill.ratios=tuple(float(g)*turn for g in x[SPEC['ratio']][:1+int(x[SPEC['gears'].start])]);skill.redline=float(x[SPEC['limiter'].start]) or 8000.;skill.tc=float(x[SPEC['tc_on'].start])
    for radius in (35.,110.,400.):
        best,under=_corner(spec,joints,air,skill,radius);lat.append(best);turns.append((best[0],clip(under,-.003,.012)))
        skill.under=((0.,clip(under,-.003,.012)*1.12),)           # the next pad starts from what this one showed
        if radius==110.:skill.peak=clip(skill.__dict__.pop('peak_seen',.12),.05,.25);skill.rear=clip(skill.__dict__.pop('rear_seen',.1),.04,.25)
    skill.under=tuple(sorted(turns))
    skill.lat=tuple(sorted((v,.985*a) for v,a in lat))
    # Press the pedal slowly from 160 km/h to feel how hard it bites, and where more does not help.
    c=_Trial(spec,joints,wide,45.,air);feel=[(0.,0.)];part=[]
    for _ in range(20):c.go(_keep(c,1/6000,skill),.15,0)
    while c.t<4.4 and c.v>10:
        v=c.v;foot=min(1.,(c.t-.4)/3.5);c.go(_keep(c,1/6000,skill),0,foot);part.append((foot,(v-c.v)/.02))
        if len(part)==9:feel.append((sum(p for p,_ in part)/9,max(feel[-1][1]+.01,sum(d for _,d in part)/9)));part=[]
    skill.bite=tuple(feel);most=feel[-1][1]
    skill.pedal=clip(next((p for p,d in feel if d>=.96*most),1.),.2,1.)
    c=_Trial(spec,joints,wide,78.,air);marks={}
    while c.v>8 and c.t<14:
        v=c.v;c.go(_keep(c,1/6000,skill),0,skill.pedal)
        for m in (15,45,72):
            if abs(v-m)<6:marks.setdefault(m,[]).append((v-c.v)/.02)
    skill.stop=tuple((float(m),max(.5,.95*sum(x)/len(x))) for m,x in sorted(marks.items())) or Skill.stop
    c=_Trial(spec,joints,wide,12.,air);marks={}
    while c.t<22:
        v=c.v;c.go(_keep(c,1/6000,skill),1,0);marks.setdefault(round(v/10)*10,[]).append((c.v-v)/.02)
    skill.go=tuple((float(m),max(.05,sum(x)/len(x))) for m,x in sorted(marks.items()))
    skill.trail,loose=_trail(spec,joints,air,skill)
    # A car whose tail comes round in all but the gentlest of these trials leaves no time to catch it: its driver keeps some grip in hand. One that runs wide gives time.
    if loose:skill.lat=tuple((v,a*(1-NERVOUS)) for v,a in skill.lat)
    with _lock:
        if len(_known)>200:_known.clear()
        _known[key]=skill
    _store(key,skill)
    return skill
def _store(key,skill):
    try:
        _KEEP.mkdir(parents=True,exist_ok=True);new=_KEEP/f'{key}.{os.getpid()}-{threading.get_ident()}'
        new.write_text(json.dumps(vars(skill),default=float),encoding='utf-8');os.replace(new,_KEEP/(key+'.json'))
        files=sorted(_KEEP.glob('*.json'),key=lambda f:f.stat().st_mtime)
        for f in files[:-400]:f.unlink(missing_ok=True)
    except OSError:pass                          # the cache only saves time
# What is left of the dry grip on dry and on wet tyres, as the standard car shows it.
USUAL=(((1.,1.,1.,1.,1.,1.),(.96,.95,.95,.95,.95,.95),(.86,.83,.83,.83,.83,.83),(.79,.75,.69,.68,.65,.65),(.76,.65,.54,.45,.36,.34),(.71,.48,.25,.18,.11,.10),(.66,.26,.10,.10,.10,.10),(.66,.26,.10,.10,.10,.10)),
       ((1.,1.,1.,1.,1.,1.),(.96,.96,.96,.96,.95,.95),(.90,.88,.88,.86,.86,.86),(.85,.81,.77,.76,.72,.72),(.84,.78,.68,.65,.61,.57),(.82,.73,.60,.52,.44,.36),(.79,.62,.39,.32,.29,.25),(.75,.48,.18,.10,.10,.10)))
def soak(spec,joints={},air=()):
    """What water does to this car: short jabs at the brake in water of several depths, at several speeds. Under a second, and only when it may rain."""
    skill=learn(spec,joints,air)
    if skill.wet:return skill
    road=ring(6000.)[:80];feet=(0.,1.) if spec[SPEC['abs_on'].start]>0 else (0.,.45,1.)
    def jab(v,depth):
        # The water's own drag stops the car too, but it does not steer it: take it off.
        best=roll=0.
        for foot in feet:
            c=_Trial(spec,joints,road,v,air);c.water=depth/1000
            for _ in range(6):c.go(_keep(c,1/6000,skill),.1,0)
            for n in range(20):
                if n==9:a,t=c.v,c.t
                c.go(_keep(c,1/6000,skill),0,foot*skill.pedal)
            slow=(a-c.v)/(c.t-t)
            if not foot:roll=slow
            elif abs(c.beta)<.1:best=max(best,slow-roll)
        return best
    dry=[jab(v,0.) for v in PACES]
    # Deeper water and more speed never help.
    rows=[[1.]*len(PACES)]
    for depth in DEPTHS[1:]:
        row=[]
        for j,v in enumerate(PACES):
            most=min(rows[-1][j],row[-1] if row else 1.)
            row.append(most if most<=.1 else clip(min(jab(v,depth)/max(1.,dry[j]),most),.10,1.))
        rows.append(row)
    skill.wet=tuple(map(tuple,rows));_store(_key(spec,joints,air),skill)
    return skill
_known={};_lock=threading.Lock();_KEEP=Path(__file__).resolve().parent/'.cache'/'drivers'
# A new engine or a new way to learn makes old results useless.
_STAMP=hashlib.sha256(Path(_lib._name).name.encode()+Path(__file__).read_bytes()).digest()

# ---------- planning ----------
def film(skill,depths,step=2.):
    """Share of the dry grip for every station and each of PACES, from the depths under both wheels at a few places beside the line. A car feels the water over some metres, and the worst of it most."""
    out=[]
    for j in range(len(PACES)):
        g=np.interp(depths,DEPTHS,[row[j] for row in skill.wet]).mean(1);g=.4*g.mean(0)+.6*g.min(0);near=[np.roll(g,k) for k in range(-4,5)];g=.55*np.mean(near,0)+.45*np.min(near,0);out.append(g[::int(STEP/step)])
    return np.array(out).T.tolist()
def _share(row,v):
    if v<=PACES[0]:return row[0]
    if v>=PACES[-1]:return row[-1]
    j=bisect(PACES,v)-1;return row[j]+(row[j+1]-row[j])*(v-PACES[j])/(PACES[j+1]-PACES[j])
def flood(skill,effort,top,wet):
    """The same plan on a wet road: less grip in each bend, longer braking, and no faster than the tyres still touch the road."""
    rows=np.array(wet);paces=np.array(PACES);every=np.arange(len(rows));k=np.maximum(np.abs(ARC),1e-4);rise=np.array(CREST);v=np.full(len(rows),45.);speeds=[a*a for a,_ in skill.lat];holds=[b for _,b in skill.lat]
    lean=np.array([tilt(i,LINE[i],max(.2,skill.corner(20.)/G*row[2])) for i,row in enumerate(wet)])
    for _ in range(9):
        w=np.clip(v,PACES[0],PACES[-1]);j=np.clip(np.searchsorted(paces,w,'right')-1,0,len(PACES)-2);g=rows[every,j]+(rows[every,j+1]-rows[every,j])*(w-paces[j])/(paces[j+1]-paces[j])
        v=np.minimum(.5*v+.5*np.sqrt(effort*g*np.interp(v*v,speeds,holds)*np.clip(1+v*v*rise/G,.45,1.25)*lean/k),140.)
    # Below this share of the grip the tyres float.
    most=np.full(len(rows),200.)
    for j in range(len(PACES)-2,-1,-1):
        a,b=rows[:,j],rows[:,j+1];most=np.where(b<FLOAT,paces[j]+(paces[j+1]-paces[j])*np.clip((a-FLOAT)/np.maximum(1e-6,a-b),0,1),most)
    limit=np.clip(np.minimum(np.minimum(v,most),FLY),7.,top).tolist()
    n=len(limit)
    for i in range(2*n-1,-1,-1):
        i%=n;b=limit[(i+1)%n];v=min(limit[i],b+4)
        if v<=b:limit[i]=v;continue
        g=_share(wet[i],b);used=min(1.,b*b*abs(ARC[i])/(effort*g*skill.corner(b)*lean[i]))
        slow=max(.6,skill.brakes(b)*g*(.5+.3*effort)*(1-skill.trail*used**TRAIL[1])*math.sqrt(1-.92*used*used)*clip(1+b*b*CREST[i]/G,.45,1.15)+G*SLOPE[i])
        limit[i]=min(v,math.sqrt(b*b+2*slow*STEP))
    return limit
FLOAT=.30          # share of the dry grip that a plan keeps in standing water
BRAKE=(.40,.65)    # share of the learned braking that a plan uses: fixed, and with the effort
TRAIL=(.45,2)      # share of that braking given up where the bend already takes all grip, and its power: the rear is light then. Each car's own share is learned
KNEE=.985          # share of a pad's best grip that marks the useful end of the slip
WIDE=.4            # m by which a car may run wide in them: the planned line leaves .6 m between its side and the grass
NERVOUS=.05        # grip kept in hand by the driver of a car that needs all of that share
TAIL=.03           # grip left unused by a car whose tail goes first
TIGHTEN=((60.,28.),(38.,16.))      # m/s at the start and end of the two trials for it
def plan(skill,effort,top):
    """Fastest speed at each station that the learned grip allows, with later braking already included."""
    return list(dry_plan(tuple(map(tuple,skill.lat)),tuple(map(tuple,skill.stop)),skill.trail,skill.damp,effort,top))

@lru_cache(maxsize=96)
def dry_plan(lat,stop,trail,damp,effort,top):
    skill=Skill();skill.lat,skill.stop,skill.trail,skill.damp=lat,stop,trail,damp
    lean=[tilt(i,LINE[i],skill.corner(20.)/G) for i in range(len(ARC))]
    def corner(v):                                      # Skill.corner() for all stations at once
        x=v*v;at=[a*a for a,_ in skill.lat];of=[b for _,b in skill.lat];out=np.full(len(x),of[-1])
        for k in range(len(at)-1,0,-1):out=np.where(x<at[k],of[k-1]+(of[k]-of[k-1])/(at[k]-at[k-1])*(x-at[k-1]),out)
        return np.maximum(.6,skill.damp*skill.lean*np.where(x<at[0],of[0],out))
    k=np.maximum(np.abs(ARC),1e-4)/np.array(lean);v=np.minimum(100.,np.sqrt(effort*skill.corner(30.)/k));c=np.array(CREST)      # near the answer from the start, so that five rounds are enough
    for _ in range(5):v=np.where(v<140,.5*v+.5*np.sqrt(effort*corner(v)*np.clip(1+v*v*c/G,.45,1.25)/k),100.)
    limit=np.clip(np.minimum(v,FLY),7.,top).tolist();n=len(limit)
    for step in range(2*n-1,-1,-1):
        i=step%n;b=limit[(i+1)%n];v=min(limit[i],b+4);was=limit[i]
        if v<=b:                                         # nothing to brake for
            if step<n-1:break
            continue
        used=min(1.,b*b*abs(ARC[i])/(effort*skill.corner(b)*lean[i]))
        slow=max(1.5,skill.brakes(b)*(BRAKE[0]+BRAKE[1]*effort)*(1-trail*used**TRAIL[1])*math.sqrt(1-.92*used*used)*clip(1+b*b*CREST[i]/G,.45,1.15)+G*SLOPE[i])
        limit[i]=min(v,math.sqrt(b*b+2*slow*STEP))
        if step<n-1 and limit[i]==was:break              # from here on the second round finds what the first one left
    return tuple(limit)

# ---------- control ----------
CATCH={'from':0.0424,'gas':0.206,'spin':0.063,'lost':1.,'big':0.34,'fade':0.2,'foot':0.449}     # rad of slide, throttle, wheel spin allowed, rad at which the spin cannot be saved, rad from which the slide is let out slowly, how fast, rad/s, most throttle then
def steer(car,curve,ahead,target,heading,skill,feel=1.,extra=None):
    """Path curvature ahead, position and heading feedback within the car's grip, and countersteer in a slide."""
    v=max(car.speed,4.)
    course=car.yaw+car.beta-heading
    # Rejoin at an angle of 25 degrees at most. This matters at low speed: without it a car leaves one rail and crosses the road into the other.
    # Nor does it take more than half of the grip that a wet road leaves.
    most=min(6.5,.5*skill.corner(v)) if v>15 else 6.5;h=HANDS[skill.wetroad];hold=h['hold'];side=clip(hold[1]*v*(clip(hold[0]*(target-car.y)/v,-.42,.42)-math.sin(course)),-most,most)
    # Less trust in the grip means less speed. It never keeps the hands from turning while the front tyres still answer.
    feel=max(feel,min(1.,1.35-abs(car.angles[0]+car.angles[1])/2/skill.peak))
    grip=skill.corner(v)*feel*1.04
    want=clip(v*v*ahead+side,-grip,grip)
    k=want/(v*v)
    # The rear needs some slip in a corner. Beyond that the car is sliding.
    natural=1.17*k-skill.rear*want/grip
    slide=car.beta-clip(car.beta,natural-.05,natural+.05)
    big=clip(abs(slide)/CATCH['from']-1,0,1)                    # a real slide: more countersteer, and more against the turning
    return clip(WHEELBASE*k+(skill.extra(v) if extra is None else extra)*want*(1-big)-car.calm*(h['turning']+h['turn']*big)*(car.rate-v*k)+car.calm*(h['along']+h['more']*big)*slide,-.7,.7)

# What the hands do on a dry and on a wet road. In the wet they go back to the line gently, add little lock to a slide and let the wheel run: it finds the way by itself.
HANDS=(dict(hold=(1.1,3.1),turning=.16,along=1.1,turn=.177,more=-.022,light=9.,notice=.12,loose=.5,answer=.12),
       dict(hold=(.8,2.4),turning=.16,along=1.1,turn=.177,more=-.022,light=.8,notice=.12,loose=.5,answer=.2))
#      1/s for the way to the line and for the course; s of steering against the turning and share along the slide, and what a big slide adds to both;
#      lock past the self-steering, in front slip at the limit; rad of felt slide at which the driver knows that this is one, and how far the hands then let the wheel go; s in which the car follows the wheel
COAST=.2           # throttle that about cancels the drag of the engine in a bend
DARE=(.08,.03)     # the most speed by which a driver overlooks what a bend allows, on a dry and on a wet road. More than 0.08 costs cars: the rails are 3 m away
FAST,NOTICE=38.,(.955,.975)       # m/s; share of the usual hold of the front and the rear tyres at which a driver feels that something is missing: the front varies more from bend to bend
ROOM_IN=2.6        # metres to the inner edge that a slide needs to start
LATE=.3           # s to look back in the plan per metre more: a car that is wide is still in the bend
MORE=3.           # more lock for a car that turns less than it could, wide of the line
RUN=(.35,.09)        # metres wide of the line in a bend at which the driver lifts, and the share of speed taken off per metre more
PLAN=.96           # share of the learned grip that a plan for a dry road uses in Push at most. With .99 a car in five was lost, with .93 the laps were 4 s slower
TRIM=.012          # rad of steering learned per second and metre beside the line
STRAIGHT=2.5       # m/s2: only where the road asks for less than this does the car show whether it runs straight
PREVIEW=.12        # s that the hands are ahead of the road
SHARED=.68         # two cars do not fit side by side where a plan uses more than this share of what it uses in its hardest bends
DRIFT=0.359        # body slip of a held drift, radians
SLIDE=dict(quit=1.2,near=1.2,shed=3,grip=0.605,                                              # share of the cornering grip that a slide uses
           across=0.222,along=11.2,turn=1.32,wheel=0.121,ahead=0.0704,bite=0.154,lock=0.39, # path offset, course, body slip, yaw rate, basic front slip, its limits into and out of the bend
           gas=0.858,pace=0.114,lack=3.16,again=2.89,spin=1.87,foot=0.259,out=0.482,      # throttle: basic, too slow, too straight, tyres that grip again, wheel spin to aim at and its weight, too wide
           enter=.95,kick=0.0528,early=0.00754,see=0.537,open=0.00771,lean=1.05,swing=0.485,settle=14.1,lead=0.0441,fast=1.19,dab=2.78) # entry speed, flick, curvature to start at, look ahead s, full angle from this curvature on, line, how fast the angle changes, rad/s, how gently it settles, 1/s, look-ahead for the slow hands, s, share of slide speed that is too fast, brake for it
def slide_speed(curve,skill):
    """Speed at which a held drift follows a bend of this curvature."""
    k=max(abs(curve),1e-3);v=math.sqrt(8/k)
    for _ in range(4):v=math.sqrt(SLIDE['grip']*skill.corner(v)/k)
    return v
def rooms(skill):
    """For every station: is there room for a slide that starts here? The bend must be tight and long enough, and the road after it must forgive the speed and the angle a slide ends with."""
    n=len(ARC);out=[False]*n;skill=copy(skill);skill.lean=1.
    for i in range(n):
        k=ARC[i]
        if abs(k)<ROOM['tight']:continue
        turn=math.copysign(1,k);end=0
        while end<60 and turn*ARC[(i+end)%n]>ROOM['bend']:end+=1
        v=ROOM['gain']*min(slide_speed(ARC[(i+j)%n],skill) for j in range(max(1,end)))
        after=range(end,end+round(v*ROOM['time']/STEP))
        light=min(1+v*v*CREST[(i+j)%n]/G for j in range(end+len(after)))
        out[i]=end*STEP>=ROOM['long'] and light>ROOM['light'] and all(turn*ARC[(i+j)%n]>-ROOM['back'] for j in after)
    return out
ROOM=dict(tight=.0085,bend=.006,long=28.,gain=1.2,time=1.4,back=.006,light=.85)     # curvature to start at and to stay in, metres, speed gained, seconds before a bend the other way, load on a crest
def lean_to(curve):
    """Body slip wanted for a bend ahead: the nose points into the bend, and swings through zero between a left and a right."""
    return -DRIFT*clip(curve/SLIDE['open'],-1,1)
def swing(old,want,dt):
    """The next wanted body slip and its rate: a car cannot swing over at once."""
    change=clip(SLIDE['settle']*(want-old),-SLIDE['swing'],SLIDE['swing']);return old+change*dt,change
def hold(car,curve,target,heading,skill,want,change=0.):
    """Hold body slip `want`, which changes by `change` rad/s, through a bend, as a person does it. The front wheels point along the slide and set the yaw rate.
    The throttle sets how fast the rear wheels spin: more spin gives more slide and less side grip.
    Returns steering, throttle and brake."""
    p=SLIDE;v=max(car.speed,4.);turn=-math.copysign(1,want);far=min(1.,abs(want)/DRIFT)
    course=car.yaw+car.beta-heading
    path=v*curve+clip(p['across']*(target-car.y)/v-p['along']*course,-.5,.5)      # yaw rate of the path
    soon=car.beta+p['lead']*(v*curve-car.rate)                  # body slip by the time the hands have moved
    rate=path-change-p['turn']*(want+p['lead']*change-soon)
    # Beyond their peak the front tyres pull less, so there is no use in more lock into the bend.
    # The caster turns the wheel along the slide by itself, at once. Only what the hands add to that comes late.
    free=car.car if isinstance(car,Sight) else car
    delta=free.beta+1.62*free.rate/v+turn*clip(p['ahead']*far+turn*p['wheel']*(rate-car.rate),-p['lock'],p['bite'])
    lack=turn*(car.beta-want)                                   # positive when the car is too straight
    spin=(car.slips[2]+car.slips[3])/2
    slack=clip(1-lack/max(.1,abs(want)),0,1)                    # 0 while the car still has to break loose: then speed must not lift the foot
    gas=p['gas']*(.4+.6*far)+slack*p['pace']*(slide_speed(curve,skill)-v)+p['lack']*lack-p['foot']*(spin-p['spin']*far)-p['out']*clip(turn*(target-car.y),0,6)
    if abs(want)>.1:gas+=p['again']*clip(2*lack/abs(want)-1,0,1.5)*clip((slide_speed(curve,skill)*1.25-v)/2,0,1)      # power over once more
    # Too fast to slide on this radius: a short brake turns the car in and brings the speed down, then power again.
    over=v/slide_speed(curve,skill)-p['fast'];gas*=clip(1-over/.12,0,1)
    # The tail comes round faster than wanted: off the throttle before the angle is there.
    gas*=clip(1-(turn*-(car.beta+.25*(v*curve-car.rate))-abs(want)-.06)/.16,0,1)
    return clip(delta,-.75,.75),clip(gas,0,1),skill.press(clip(over*p['dab'],0,.5)*11)*clip(1.4-2*abs(car.beta)/DRIFT,0,1)

class Sight:
    """The car as its driver knows it at this moment. The road and the car's own way over it are seen in advance, so they are exact.
    What the tyres do comes through the seat and the wheel, late: the slide, the turning, the slip of the wheels.
    The driver knows how the car answers the wheel while it grips, and counts on that for the moments not felt yet. A car that lets go does something else."""
    def __init__(self,car,then,now,lead):
        self.car=car;self.beta,self.rate,self.ay,self.slips,self.angles,mb,mr=then
        self.beta+=lead*(now[5]-mb);self.rate+=lead*(now[6]-mr);self.ay+=lead*(now[6]-mr)*car.v
        self.yaw=car.yaw+car.beta-self.beta;self.calm=min(1.,HUMAN['calm']/max(1.,car.v))
    def __getattr__(self,name):return getattr(self.car,name)

FOOT=(.7,.07,14.)   # pedal strokes per second while the rear wheels grip, the slip that is felt as spinning, and how fast the foot comes back for it
DARING=.04         # so much more of it when the strategist orders Push
KNOW=.35           # how far the driver counts on the own idea of the car between the late senses
TURNING=1.28       # front times rear arm over the square of the radius of gyration
ALERT=dict(react=.12,slow=.01,stress=.02,least=.1)      # the same on a wet road, where the driver waits for the slide: what is expected is answered sooner
HUMAN=dict(react=.16,expect=.07,slow=.03,stress=.06,least=.12,lead=1.,                      # s to feel a slide, and one that the driver started; more for less talent (per .1) and with full stress; share of the delay that knowing the car makes up
           hands=700.,fling=1400.,rack=.1185/.0085,                              # deg/s at the steering wheel, the same where it spins by itself in a drift, and turns of it per turn of the front wheels
           down=(5.,9.),up=(9.,12.),                                             # full pedal strokes per second, throttle and brake: pressing and releasing
           care=.72,                                                             # share of the dry effort that is used on a wet road
           calm=45.,                                                             # m/s from which the hands get gentler
           swing=2.49,                                                            # in a drift: share of the change of the yaw rate that the driver counts on
           faith=0.)                                                                # how far the idea of the grip strays, as a multiple of ERROR
@lru_cache(maxsize=256)
def judgement(station,seed):
    return random.Random(station*7919+seed).gauss(0,1)

DEAF,TRY,REST,STARTED=.5,6.,4.,600.      # s until a driver has noticed that the engine is silent, s on the starter button and s between two tries, and rpm at which he lets go (estimates)
class Driver:
    """One driver's plans and moment-to-moment state."""
    def __init__(self,skill,talent=1.,rain=0.):
        self.rain=rain                                          # share of the wheels with rain tyres
        self.skill,self.talent=copy(skill),talent               # its own copy: `damp` belongs to one car
        self.ways={};self.film=None;self.level=0.                            # grip on the wet road and the water depth it was planned for
        self.plans={};self.feel=1.;self.seed=random.random()*1000;self.sliding=False;self.clutch=0.;self.starter=False;self.dead=0.;self.gear=self.held=0;self.since=0.;self.angle=0.;self.easing=self.resting=False;self.extra=None;self.aim=None
        self.mode=self.old=None;self.mix=1.
    def worth(self,car):
        """Pace in the long run, to compare drivers: an attack does not count."""
        return math.sqrt(min(MODES[car.mode][1],MODES['Balanced'][1])*self.feel)*(.55+.45*self.talent)*self.care()
    def care(self):
        """Share of the pace that is left with a bent car."""
        return 1-.5*clip((self.hurt-.1)/.9,0,1)
    def limit(self,mode):
        if mode not in self.plans:self.plans[mode]=self.think(mode,self.film)
        return self.plans[mode]
    def runway(self,mode):
        """For every station the metres of road ahead on which two cars fit side by side: up to the next bend that needs a good part of the grip."""
        top=self.limit(mode)
        if self.ways.get(mode,(None,))[0] is not top:
            v=np.array(top);s=self.skill;use=np.abs(ARC)*v*v/np.interp(v*v,[a*a for a,_ in s.lat],[b for _,b in s.lat]);n=len(v)
            busy=np.flatnonzero(np.tile(use>SHARED*np.quantile(use,.96),2));at=np.arange(n);k=np.searchsorted(busy,at)
            self.ways[mode]=top,((busy[np.minimum(k,len(busy)-1)]-at)*STEP).tolist()
        return self.ways[mode][1]
    def think(self,mode,wet):
        effort,top=SLIDE['grip']*SLIDE['enter']**2*.92 if mode=='Drift' and wet is None else MODES[mode][1]*(PLAN if wet is None else .93),MODES[mode][0]
        # Rain tyres overheat on a dry road and lose their grip lap by lap.
        if wet is None or self.level<.05:effort*=1-.16*self.rain
        if wet is None:return plan(self.skill,effort,top)
        s=copy(self.skill);s.damp=s.lean=1.;return flood(s,effort*(HUMAN['care']+(DARING if mode=='Push' and self.ordered else 0.)),top,wet)
    def expect(self,weather,spec,joints,air=(),wet=False):
        """Plan for the water that stands on the road now. Runs beside the race: some 50 ms per mode, and seconds once for a car nobody has tried in the wet."""
        if not self.tried:
            old=known(spec,joints,air);self.tried=bool(old and old.wet)
            if self.tried:self.skill.wet=old.wet
            elif not self.skill.wet:self.skill.wet=USUAL[wet]           # what any driver knows; the trial comes next
            else:self.skill.wet=soak(spec,joints,air).wet;self.tried=True
        level=self.level=weather.water;wet=film(self.skill,weather.path()) if level>.02 or weather.rain>.1 else None
        plans={m:self.think(m,wet) for m in {self.mode or 'Balanced','Balanced'}};self.film,self.plans,self.level=wet,plans,level;self.skill.wetroad=wet is not None
    def nerve(self):return .45*math.sin(self.seed)             # some gamble on the weather, some do not
    def notice(self,car,dt):
        """The water ahead, as far as it can be seen, and the light steering of a car that floats. True when it has just begun to float."""
        rows=self.film;v=car.v
        see=min(_share(rows[index(car.s+v*x)],v) for x in (.1,.4)) if rows else 1.
        front=min(self.skill.left(1000*d,v) for d in car.depths[:2]) if v>15 else 1.
        now=sum(self.skill.left(1000*d,v) for d in car.depths)/4 if rows else 1.
        self.skill.damp=clip(min(see,now+.2,self.skill.damp+.8*dt),.10,1.)
        old=self.light;self.light=old+dt if front<.3 else 0.
        return old<.15<=self.light
    spun=False                                        # the car is going round
    ordered=False                                     # a strategist gives this driver orders
    foot=.3                                           # how far the driver dares to press without traction control
    past=hands=();wheel=gas=brake=0.                        # what the car did in the last moments; where hands and feet are now
    step=.025                                         # seconds between two calls of drive()
    wide=0.                                           # metres outside the line in a bend
    bow=0.                                            # curvature that a move across the road adds to the path, 1/m
    hurt=0.                                           # how much the car suffers from damage or a crooked wheel, 0 to 1
    trim=0.                                           # steering that a crooked car needs to run straight, rad
    rooms=None;pause=0.                               # where a slide has room; metres to drive on after one that failed
    fast=0.;usual=lately=();lost=1.                   # seconds in fast bends; what the axles held there all along and in the last ones; share of the grip at speed that is left
    doubt=0.                                          # when the driver began to wonder, in those seconds
    light=0.;busy=tried=False                         # seconds that the front tyres have been floating; a new plan is on its way
    def error(self,car,length,other=0):
        """A smooth error over the road, one part in a hundred or so: larger with stress, worn tyres and less talent."""
        x=car.s/length+self.seed+other;key=int(self.seed*1e6)+other
        i=math.floor(x);f=x-i;f=f*f*(3-2*f)
        return (judgement(i,key)*(1-f)+judgement(i+1,key)*f)*ERROR[car.mode]*(1+.7*max(0,car.stress-45)/55+.5*(100-car.life)/100+1.4*(1-self.talent))
    def misjudge(self,car):
        """How far the driver's idea of the right speed is off."""
        return clip(self.error(car,210.),-.09,DARE[self.skill.wetroad or max(car.depths)>0])          # nobody overlooks more than that
    def believe(self,car):
        """The grip that the driver thinks is there for the pedals, as a share of what the car has shown."""
        return 1+clip(HUMAN['faith']*self.error(car,130.,7),-.12,.4)
    def goal(self,car):
        """Target speed here, a moment ahead of the car."""
        l=self.limit(car.mode);i=index(car.s);j=index(car.s+car.v*.18);best=min(l[i],l[j])
        if self.old and self.mix<1:                             # a calmer instruction takes a few seconds to follow
            o=self.limit(self.old);best=max(best,best*self.mix+min(o[i],o[j])*(1-self.mix))
        # A driver who misjudged the bend notices when the car runs wide of the line, and lifts.
        wide=math.copysign(1,ARC[i])*(self.aim-car.y) if self.aim is not None and abs(ARC[i])>.004 else 0.
        # And a car that is wide is still in the bend: no throttle yet for the straight after it.
        if wide>RUN[0]:best=min(best,l[index(car.s-car.v*LATE*min(wide-RUN[0],2.5))])
        self.wide=wide
        # A bent car is driven with more care.
        return best*self.care()*math.sqrt(self.feel)*(.55+.45*self.talent)*(1+self.misjudge(car)*clip(1.5-wide,0,1))*(1-clip((wide-RUN[0])*RUN[1],0,.15))
    def sense(self,car,dt):
        """Trust in the grip falls while tyres slide more than they should, and returns slowly."""
        if car.mode!=self.mode:self.old,self.mode,self.mix=self.mode,car.mode,0.
        self.mix+=dt/4
        if car.v<8 or car.mode=='Drift' and not self.film:self.extra=None;return
        # How much extra lock the car wants right now. Braking loads the front tyres, so it wants less then.
        if self.extra is None:self.extra=self.skill.extra(car.v)
        side=car.rate*car.v
        if abs(side)>2.5 and abs(car.beta)<.12:self.extra+=(clip((car.steering-WHEELBASE*car.rate/car.v)/side,min(-.001,-.6*WHEELBASE/car.v**2),.016)-self.extra)*min(1,dt/.35)
        elif abs(side)<=2.5:self.extra+=(self.skill.extra(car.v)-self.extra)*min(1,dt/2)
        front=abs(car.angles[0]+car.angles[1])/2;rear=abs(car.angles[2]+car.angles[3])/2
        over=front>1.7*self.skill.peak+.02 or rear>1.8*self.skill.rear+.03
        # Slip in a puddle says nothing about the road after it. In the wet, trust comes back sooner.
        damp=self.skill.damp;self.feel=clip(self.feel+(0. if over and damp<.6 else -.12 if over else .006 if damp>.98 else .03)*dt,.55,1.)
    def compare(self,car,dt):
        """Fast bends hold a car by its bodywork. A driver knows how far this car slides for the force it gives, and feels it when it begins to
        slide further: first more care, then a new idea of the grip at speed. Nothing tells the driver what is missing. True when the plan has to change."""
        s=self.skill;v=car.v;force=abs(car.ay);load=clip(1+v*v*CREST[index(car.s)]/G,.4,1.4)*s.corner(v)
        if self.film or v<FAST or force<.5*load or car.brake>.05 or abs(car.beta)>.1 or abs(car.y)>HALF[index(car.s)]-.5 or car.towed():return False
        use=force/load;now=[]
        for k,(limit,bow) in enumerate(((s.peak,.45),(s.rear,.60))):
            x=clip((abs(car.angles[2*k]+car.angles[2*k+1]))/2/limit,.02,1.)
            now.append(min(1.8,use/(x*(3-3*x+x*x))/(1+.19*(v/50-1)+bow*(use-.75))))          # what the axle holds for this slip, over what the trials promised
        self.fast+=dt;n=self.fast
        if n<=20 or not self.usual:self.usual=self.lately=now if not self.usual else [a+(b-a)*dt/n for a,b in zip(self.usual,now)];return False
        self.lately=[a+(b-a)*dt/10 for a,b in zip(self.lately,now)];self.usual=[a+(b-a)*dt/60*(self.lost==1) for a,b in zip(self.usual,now)]
        front,rear=(a/b for a,b in zip(self.lately,self.usual));left=min(front,rear)
        if self.lost<1 and left>1.03 and not self.doubt:left=min(1.04,1/self.lost)                 # it holds better than feared
        else:
            if not self.doubt and (front<NOTICE[0] or rear<NOTICE[1]):self.doubt=n;self.feel=min(self.feel,.94)      # something is wrong: some care, and a few more bends to be sure
            if not self.doubt or n<self.doubt+12:return False
            self.doubt=0.;left=clip(left,.8,1.)
            if left>.985:return False
        self.lost*=left;self.lately=list(self.usual);s.lat=tuple((a,b*(1-(1-left)*min(1.,(a/60)**2))) for a,b in s.lat);return True
    def replan(self):self.plans={m:self.think(m,self.film) for m in {self.mode or 'Balanced','Balanced'}}
    def pedals(self,car,goal,i):
        """Throttle and brake for a target speed, using only the grip that cornering leaves over."""
        s=self.skill;effort=MODES[car.mode][1]
        gas=clip((goal-car.v)*.30+.22,0,min(1,.35+.65*effort)) if goal>.2 else 0.        # below that the driver means to stand
        # Brake as the plan asks, and more when still too fast.
        l=self.limit(car.mode);k=index(car.s+car.v*.12);plan=max(0.,l[k]**2-l[(k+2)%len(l)]**2)/(4*STEP) if goal>.9*l[i] else 0.
        brake=s.press(plan*clip(car.v-goal+1,0,1)+(car.v-goal-.2)*3.2) if car.v>goal-1 else 0.
        if goal<=.2 and car.v<3:return 0.,max(brake,.5)          # hold the car on a slope
        load=clip(1+car.v**2*CREST[i]/G,.4,1.2)
        used=max(abs(car.ay),car.v*car.v*abs(ARC[i]))/(s.corner(car.v)*self.feel*load*self.believe(car))
        spare=math.sqrt(max(.03,1-min(1,used)**2))
        # In a bend that takes the grip the foot does not come off all the way: the drag of the engine would act on the rear tyres alone and bring the tail round.
        if used>.6 and car.v<1.12*goal:gas=max(gas,COAST*min(1.,(used-.6)/.3))
        return min(gas,.12+spare),min(brake,s.press(s.brakes(car.v)*s.spare(car,ARC[i],goal,self.feel*load)),s.pedal)
    def hand(self,car,v):
        """The gear for a slide at speed v: spinning wheels must stay below the limiter. Held until the slide ends."""
        if car.gear<1 or car.speed<5:return 0
        turns=[0.]+[self.skill.ratios[n]*v*1.3 for n in range(1,len(self.skill.ratios))]
        return next((n for n in range(1,len(turns)) if turns[n]<.95*self.skill.redline),len(turns)-1)
    def delay(self,car):
        """Seconds until the driver feels a slide and the hands begin to move."""
        h=dict(HUMAN,**ALERT) if self.skill.wetroad else HUMAN;return max(h['least'],h['react']+h['slow']*(.95-self.talent)*10+h['stress']*max(0.,car.stress-40)/60)
    def foresee(self,b,r,hands,v,grip):
        """How the car turns and slides when the front wheels follow these angles: two axles with the grip and the slip at the limit that this car has shown."""
        s=self.skill;front,rear=1/s.peak,1/s.rear;a=.58*WHEELBASE;c=WHEELBASE-a;d=self.step/2;turn=TURNING*grip/WHEELBASE
        for wheel in hands:
            for _ in (0,1):
                x=clip((wheel-self.trim-b-a*r/v)*front,-1.,1.);y=clip((c*r/v-b)*rear,-1.,1.)
                x*=3-3*abs(x)+x*x;y*=3-3*abs(y)+y*y          # force of each axle, as a share of its best
                b+=(grip*(.42*x+.58*y)/v-r)*d;r+=turn*(x-y)*d
        return b,r
    def look(self,car):
        # What the car should be doing after the last movements of the hands.
        s=self.skill;late=HANDS[s.wetroad]['answer'];v=max(car.v,4.);grip=s.corner(v);_,_,_,_,_,b,r=self.past[-1] if self.past else (0.,)*5+(car.beta,car.rate)
        turn=clip(self.wheel*v/(WHEELBASE+s.extra(v)*v*v),-grip/v,grip/v);r+=(turn-r)*min(1.,self.step/late)
        b+=(1.17*r/v-s.rear*r*v/grip-b)*min(1.,self.step/late/1.3)
        now=(car.beta,car.rate,car.ay,car.slips,car.angles,b,r);n=max(1,round(self.delay(car)/self.step))
        self.past=(self.past+(now,))[-14:];self.hands=(self.hands+(self.wheel,))[-14:];p=self.past
        if not self.sliding and not s.wetroad:
            # The trials have shown where this car's tyres let go on a dry road, so the driver can follow that in mind. From the slide felt last, through what the hands have done since, to where the car should be by now.
            k=max(-len(p),-1-n);then=p[k];b,r=then[0],then[1]
            if car.ahead>6 and abs(b)<1.:b,r=self.foresee(b,r,self.hands[k+1:],v,grip)
            return Sight(car,then[:5]+then[:2],now[:5]+(b,r),KNOW)
        if not self.sliding:return Sight(car,p[max(-len(p),-1-n)],now,HUMAN['lead'])
        # In a drift the driver waits for the slide, and follows how the car turns under its own path.
        n=max(1,round(HUMAN['expect']/self.step));seen=Sight(car,p[max(-len(p),-1-n)],now,0.);d=n*self.step
        older=p[max(-len(p),-1-2*n)];seen.rate+=HUMAN['swing']*(seen.rate-older[1]);seen.beta+=d*(seen.ay/v-seen.rate);seen.yaw=car.yaw+car.beta-seen.beta
        return seen
    def drive(self,car,goal,target,heading):
        """One control step of a person: late to feel, and with hands and feet that take time to move."""
        seen=self.look(car);wheel,gas,brake=self.think_ahead(seen,goal,target,heading);h=HUMAN;own=HANDS[self.skill.wetroad];d=self.step
        # Without traction control the right foot does its work: it feeds in the power, and comes back when the rear wheels spin.
        if not self.skill.tc and not self.sliding:
            spin=max(seen.slips[2:]);self.foot=clip(min(self.foot,gas+.25)+(FOOT[0] if spin<FOOT[1] else -FOOT[2]*(spin-FOOT[1]))*d,.1,1.);gas=min(gas,self.foot)
        # Pulling away: a foot that hears the rear wheels spin gives less gas, most of all while the car still has to turn.
        if car.v<14 and gas>.15 and not self.sliding:
            spin=max(seen.slips[2:]);gas=max(.12,gas*clip(1.3-spin/.45,.1,1))
        # In a slide the front tyres pull the wheel towards the way the car goes, at once. The hands let part of that happen, and add what they mean to do.
        if not self.sliding and car.ahead>4:
            free=clip((abs(seen.beta)-own['notice'])/.08,0,1)*own['loose']
            wheel+=free*(clip(car.beta+.58*WHEELBASE*car.rate/car.speed,-.7,.7)-wheel)
        # The wheel goes light at once when the front tyres pass their peak: more lock than that gives nothing, and throws the car the other way when the rear grips again.
        if not self.sliding and car.ahead>8:
            free=car.beta+.58*WHEELBASE*car.rate/car.speed;m=HANDS[self.skill.wetroad]['light']*self.skill.peak+abs(self.trim);wheel=clip(wheel,free-m,free+m)
        most=math.radians(h['fling' if self.sliding else 'hands'])/h['rack']*d;self.wheel=clip(wheel,self.wheel-most,self.wheel+most)
        self.gas=clip(gas,self.gas-h['up'][0]*d,self.gas+h['down'][0]*d);self.brake=clip(brake,self.brake-h['up'][1]*d,self.brake+h['down'][1]*d)
        return self.wheel,self.gas,self.brake
    def restart(self,car):
        """A finger on the starter once the engine stands: he hears it, presses until it runs by itself, and lets the battery rest between long tries. After three he knows that it is no use."""
        self.dead=self.dead+self.step if car.rpm<STARTED else 0.
        tries,since=divmod(self.dead-DEAF,TRY+REST);return 0<=tries<3 and since<TRY
    def think_ahead(self,car,goal,target,heading):
        """Steering, throttle and brake for one control step. `gear` is 0 while the gearbox shifts by itself."""
        self.gear=0;self.clutch=0.;self.aim=target;self.starter=self.restart(car)
        # The car goes round: off the throttle, on the brake and the clutch, so that the wheels cannot stop the engine, and hands still, until it stands or points down the road again.
        round_=car.speed>3 and car.car.gear>=0 and car.ahead<.45*abs(car.side)
        self.spun=car.speed>1.5 and (round_ or self.spun and not(abs(car.beta)<.2 and abs(car.rate)<.5 and car.ahead>0))
        if self.spun:self.sliding=self.easing=False;self.extra=None;self.clutch=1.;return 0.,0.,1.
        i=index(car.s);self.skill.lean=1.;self.skill.lean=tilt(i,car.y,self.skill.corner(car.v)/G);ahead=ARC[index(car.s+car.v*PREVIEW)] if heading is not None else BEND[index(car.s+car.v*PREVIEW)]
        ahead+=self.bow
        gas,brake=self.pedals(car,goal,i)
        if car.mode=='Save fuel' and car.v>12:
            # Short shifts keep the engine where it burns least per unit of work, and the car coasts towards a bend instead of braking late.
            l=self.limit(car.mode)
            if car.v>1.03*min(l[index(car.s+car.v*x)] for x in (1.,2.,3.)):gas=0.
            r=self.skill.ratios;n=clip(self.held or car.gear,1,len(r)-1)
            if n<len(r)-1 and r[n]*car.v>.62*self.skill.redline:n+=1
            elif n>1 and r[n-1]*car.v<.48*self.skill.redline:n-=1
            self.held=n
            if brake<=0:self.gear=n
        elif car.mode!='Drift':self.held=0
        # Sliding heats the rear tyres. When they are too hot, drive a few bends normally.
        hot=max(car.temps[2:]);self.resting=hot>(105 if self.resting else 122)
        # In the wet a slide finds no end: the car is held straight.
        if car.mode=='Drift' and goal>8 and car.v>7 and not self.resting and not self.film and self.hurt<.2:
            now=ARC[index(car.s+car.v*.1)];soon=ARC[index(car.s+car.v*SLIDE['see'])]
            k=now if abs(now)>.008 else soon;want=lean_to(soon)
            # The bend may tighten: arrive no faster than a slide can slow down on the way there.
            pace=min(math.sqrt(slide_speed(ARC[index(car.s+d)],self.skill)**2+2*SLIDE['shed']*d) for d in range(0,61,12))
            slip=-math.copysign(1,k)*car.beta                # positive with the nose into the bend
            # Once sliding, swing from bend to bend, and straighten when the road does.
            if self.sliding:self.sliding=(abs(want)>.12 or abs(car.beta)>.10) and abs(car.beta)<1.2
            else:
                # Brake first. The bend must be tight and long enough to be worth it.
                if self.rooms is None:self.rooms=rooms(self.skill)
                inside=math.copysign(1,now)*(car.y+car.v*math.sin(car.yaw+car.beta-(heading or 0.))*.6)
                self.sliding=car.s>self.since+self.pause and self.rooms[i] and now*soon>0 and abs(soon)>.007 and math.copysign(1,now)*ARC[index(car.s+25)]>.75*abs(now) and car.v<pace*SLIDE['enter'] and inside<HALF[i]-ROOM_IN
                if self.sliding:self.pause=0.
                if self.sliding:self.since=car.s;self.angle=want
            # Too fast to hold the angle, or cutting in with a fading one: end the slide and drive on, instead of powering towards the rail.
            if self.sliding and car.s>self.since+25:
                fast=car.v>1.12*slide_speed(k,self.skill) and slip<.45*abs(want)
                self.sliding=not(fast or math.copysign(1,k)*(car.y-target)>SLIDE['near'] and slip<.6*abs(want))
            if self.sliding:
                # Where will the car be soon? Too close to an edge ends the slide, and so does a tail that does not come out.
                there=car.y+car.v*math.sin(car.yaw+car.beta-(heading or 0.))*.8
                if math.copysign(1,k)*there>HALF[i]-1.4 and slip<.6*abs(want) or abs(there)>HALF[i]-.4 or car.s>self.since+14 and slip<.05 :self.sliding=False;self.pause=70.
            if self.sliding:
                self.gear=self.held=self.held or self.hand(car,pace);lean=SLIDE['lean']
                coming=slip-math.copysign(1,k)*.25*(car.v*now-car.rate)        # body slip in a quarter of a second
                if max(slip,coming)<.13 and car.s<self.since+25 and abs(soon)>.007:       # power over
                    self.angle=want
                    return steer(car,BEND[i],ahead,target,heading or 0.,self.skill,self.feel,self.extra)+math.copysign(SLIDE['kick'],k),clip(1-((car.slips[2]+car.slips[3])/2-.35)/.3,.3,1),0.
                self.angle,change=swing(self.angle,want,.025)
                if self.held<len(self.skill.ratios)-1 and self.skill.ratios[self.held]*car.v*1.08>self.skill.redline:self.held+=1
                # Change down when the engine falls out of its power, with room for the wheels to spin afterwards.
                elif self.held>1 and self.skill.ratios[self.held-1]*car.v*1.3<.92*self.skill.redline:self.held-=1
                wheel,power,foot=hold(car,now,clip(target,-lean,lean),heading or 0.,self.skill,self.angle,change)
                return wheel,power,foot
            self.held=0;gas*=clip(1.6-6*max(0,(car.slips[2]+car.slips[3])/2-.04),.1,1)   # no traction control: ease off when the wheels spin
        else:
            self.sliding=False;slide=abs(car.beta)-.05
            # A big slide must not end at once: the rear would grip and throw the car the other way, faster than hands can follow. Let it out slowly.
            if car.v>6 and CATCH['lost']>abs(car.beta)>(CATCH['big'] if not self.easing else .10):
                if not self.easing:self.easing=True;self.angle=car.beta
                old=self.angle;self.angle-=math.copysign(min(abs(old),CATCH['fade']*.025),old)
                if self.angle*car.beta>0:
                    wheel,power,foot=hold(car,ahead,target,heading or 0.,self.skill,self.angle,-math.copysign(CATCH['fade'],old))
                    return wheel,min(power,CATCH['foot']),foot
            self.easing=False
            if slide>CATCH['from'] and car.v>4:
                # Catch it: ease off the brake, and just enough throttle to keep the rear wheels rolling. When it is lost, brake hard to stop on the road.
                spin=(car.slips[2]+car.slips[3])/2
                brake*=clip(1-(slide-CATCH['from'])/.06,0,1);gas=max(min(gas,clip(CATCH['gas']-3*max(0,spin-CATCH['spin']),0,1)),clip(-4*spin,0,.35))     # the engine must not brake the rear wheels either
                if abs(car.beta)>CATCH['lost']:gas,brake=0.,1.
        # A car that pulls to one side ends up beside the line. The hands learn the steady correction within some seconds.
        if car.v>12 and abs(car.beta)<.08 and abs(target-car.y)<2.5 and car.v*car.v*abs(ARC[i])<STRAIGHT:self.trim=clip(self.trim+.025*TRIM*clip(target-car.y,-1,1)*15/car.v,-.09,.09)
        # Wide of the line, with front tyres that can still give more: an understeering car needs more lock the closer it is to its limit.
        extra=self.extra
        if extra and self.wide>RUN[0] and abs(car.angles[0]+car.angles[1])/2<.8*self.skill.peak and abs(car.beta)<.08:
            extra*=1+MORE*clip(1-abs(car.v*car.rate)/(self.skill.corner(car.v)*self.feel),0,.3)
        return clip(steer(car,BEND[i],ahead,target,heading or 0.,self.skill,self.feel,extra)+self.trim,-.7,.7),gas,brake
