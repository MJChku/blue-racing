"""What a drive says about the car: lap and split times, balance, temperatures, slides, what touched.

`Log` watches one car tick by tick. testdrive.py reads it after a lap by the built-in driver, human.py after a person has driven.
"""
import math
from assembly import CLAMP,CORNERS,PARTS,SCREWS
from circuit import LENGTH,section
PLACES=dict(zip(CORNERS,('front left','front right','rear left','rear right')))
SPLITS=5                                      # parts of the lap that are timed separately
def clock(t):return f'{int(t//60)}:{t%60:04.1f}'
def balance(rows):
    """Mean difference of the front and rear slip angles in bends, in degrees: positive when the front slides more."""
    return round(math.degrees(sum(f-r for f,r in rows)/len(rows)),2) if len(rows)>40 else None

class Log:
    def __init__(self,a,s0=None):
        self.begin=a.assembly.save();self.start=a.s;self.s0=a.s if s0 is None else s0;self.fuel=float(a.fuel);self.life=[a.assembly.worn['tyre.'+c] for c in CORNERS]
        self.times=[];self.splits=[];self.last=self.mark=self.top=self.slide=0.;self.off=[];self.peak=dict(disc=[0.]*4,tyre=[-99.]*4,coolant=0.,oil=0.);self.low=[999.]*4
        self.slow,self.fast=[],[];self.blows=self.locked=self.spun=self.full=self.bumps=self.n=self.slides=self.spins=0;self.touched=[];self.where='';self.sliding=self.round_=False
    def step(self,a,t):
        """After a tick of the room, whose clock now shows t."""
        self.n+=1;done=a.s-self.s0;self.top=max(self.top,a.v);temps,discs=a.temps,a.many('disc_temp');peak=self.peak
        peak['disc']=[max(x) for x in zip(peak['disc'],discs)];peak['tyre']=[max(x) for x in zip(peak['tyre'],temps)]
        if done>LENGTH/3:self.low=[min(x) for x in zip(self.low,temps)]
        peak['coolant']=max(peak['coolant'],a.one('coolant_temp'));peak['oil']=max(peak['oil'],a.one('oil_temp'))
        self.bend=None
        if abs(a.ay)>6 and a.v>12:
            f,r=(sum(map(abs,x))/2 for x in (a.angles[:2],a.angles[2:]));self.bend=(f,r);(self.slow if a.v<36 else self.fast).append(self.bend)
        self.lock=a.brake>.2 and min(a.slips)<-.2
        self.locked+=self.lock;self.spun+=a.gas>.2 and max(a.slips[2:])>.2;self.full+=a.gas>.94;self.bumps+=max(a.many('stop_load'))>1500
        left,_,ahead=a.many('velocity');angle=self.angle=abs(math.degrees(math.atan2(left,ahead))) if math.hypot(left,ahead)>5 else 0.      # between where the car points and where it goes
        if angle>self.slide:self.slide,self.where=angle,section(a.s)
        if angle>8 and not self.sliding:self.slides+=1;self.sliding=True
        if angle<4:self.sliding=self.round_=False
        if angle>90 and not self.round_:self.spins+=1;self.round_=True
        now=len(a.impacts)+len(a.bumps)
        road=all(x.get('under') for x in a.impacts) and all(x['other']==-2 for x in a.bumps.values())      # so far only the road under the car
        if now>self.blows and (not self.touched or self.touched[-1][0]!=section(a.s)):self.touched.append((section(a.s),round(a.v*3.6),road))
        self.blows=now
        self.events(a)
        if done>=(len(self.splits)+1)*LENGTH/SPLITS:self.splits.append(round(t-self.mark,2));self.mark=t
        if done>=(len(self.times)+1)*LENGTH:self.times.append(round(t-self.last,2));self.last=t
    def events(self,a):
        for e in a.events:
            if e.startswith(('Off','Hit','Heavy','Lost','Car f','The ')):self.off.append(f'{section(a.s)}: {e}')
        a.events.clear()
    def loosened(self,after):
        loose=[];begin=self.begin
        for i,v in after.screws.items():
            was=begin['screws'].get(i) if isinstance(begin.get('screws'),dict) else None;was=was[1] if was else CLAMP[i]
            if after.on[SCREWS[i]['part']] and was>0 and v[1]<.98*was:loose.append((v[1]/was,i))
        return [dict(id=i,clamp_left=round(x,2)) for x,i in sorted(loose)]
    def result(self,a,t,used,**about):
        """The figures of the whole drive, once the assembly has heard of it. `used` is the fuel in litres."""
        after=a.assembly;n=max(1,self.n);km=(a.s-self.start)/1000;share=lambda x:round(x*t/n,1);begin=self.begin
        names=[section(self.s0+k*LENGTH/SPLITS+30) for k in range(SPLITS+1)]
        return dict(distance_km=round(km,2),**about,tyres=a.fitted['tyres'],top_speed_kmh=round(self.top*3.6,1),
            splits=[dict(part=f'{names[k]} to {names[k+1]}',seconds=x) for k,x in enumerate(self.splits[:SPLITS])],
            balance_slow=balance(self.slow),balance_fast=balance(self.fast),full_throttle=round(self.full/n,3),wheels_locked_s=share(self.locked),wheelspin_s=share(self.spun),bump_stops_s=share(self.bumps),
            largest_slide=round(self.slide,1),slide_at=self.where,slides=self.slides,spins=self.spins,
            tyre_temp_max=[round(x) for x in self.peak['tyre']],tyre_temp_min=[round(x) for x in self.low] if km>LENGTH/3000 else None,disc_temp_max=[round(x) for x in self.peak['disc']],coolant_max=round(self.peak['coolant']),oil_max=round(self.peak['oil']),
            tyre_wear=[round(after.worn['tyre.'+c]-w,4) for c,w in zip(CORNERS,self.life)],fuel_used_l=round(used,1),events=self.off[:12],touched=[dict(place=p,kmh=v,road=r) for p,v,r in self.touched[:12]],
            damaged=[PARTS[i]['name'] for i,h in after.harm.items() if i not in begin.get('harm',{})][:20],loosened=self.loosened(after)[:20])
