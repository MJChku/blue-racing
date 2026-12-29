"""What a drive says about the car: lap and split times, balance, temperatures, slides, what touched.

`Log` watches one car tick by tick. testdrive.py reads it after a lap by the built-in driver, human.py after a person has driven.
"""
import math
from types import SimpleNamespace
from native import Handle,lib,load
from assembly import CORNERS,PARTS
from sight import covered
from circuit import LENGTH,section
PLACES=dict(zip(CORNERS,('front left','front right','rear left','rear right')))
SPLITS=5                                      # parts of the lap that are timed separately
def clock(t):return f'{int(t//60)}:{t%60:04.1f}'
def balance(rows):
    """Mean difference of the front and rear slip angles in bends, in degrees: positive when the front slides more."""
    return round(math.degrees(sum(f-r for f,r in rows)/len(rows)),2) if len(rows)>40 else None

class Log:
    """One car, tick by tick. The writing is in C++ (game/room/diary.cpp); here it is read."""
    def __init__(self,a,s0=None,ratio=0.,length=0.,newest=0):
        self.begin=a.assembly.save();self.start=a.s;self.s0=a.s if s0 is None else s0;self.fuel=float(a.fuel);self.life=[a.assembly.worn['tyre.'+c] for c in CORNERS];self.off=[]
        self._d=Handle(lib.diary_new(self.start,self.s0,ratio,length,newest),lib.diary_free)
    laps=property(lambda self:lib.diary_laps(self._d))
    def heard(self):return load(lib.diary_heard(self._d))      # of loose things, as words
    def data(self):return SimpleNamespace(**load(lib.diary_data(self._d)))
    def step(self,a,t):
        """After a tick of the room, whose clock now shows t."""
        lib.diary_step(self._d,a._c,t);self.events(a)
    def events(self,a):
        for e in a.events:
            if e.startswith(('Off','Hit','Heavy','Lost','Car f','Engine f')):self.off.append(f'{section(a.s)}: {e}')
        a.events.clear()
    def result(self,a,t,used,splits=None,s0=None,**about):
        """The figures of the whole drive, once the assembly has heard of it. `used` is the fuel in litres."""
        d=self.data();after=a.assembly;n=max(1,d.n);km=(a.s-self.start)/1000;share=lambda x:round(x*t/n,1);begin=self.begin
        names=[section((d.s0 if s0 is None else s0)+k*LENGTH/SPLITS+30) for k in range(SPLITS+1)]
        return dict(distance_km=round(km,2),**about,tyres=a.fitted['tyres'],top_speed_kmh=round(d.top*3.6,1),
            splits=[dict(part=f'{names[k]} to {names[k+1]}',seconds=x) for k,x in enumerate((splits or d.splits)[:SPLITS])],
            balance_slow=balance(d.slow),balance_fast=balance(d.fast),full_throttle=round(d.full/n,3),wheels_locked_s=share(d.locked),wheelspin_s=share(d.spun),bump_stops_s=share(d.bumps),
            largest_slide=round(d.slide,1),slide_at=d.where,slides=d.slides,spins=d.spins,
            tyre_temp_max=[round(x) for x in d.tyre],tyre_temp_min=[round(x) for x in d.low] if km>LENGTH/3000 else None,disc_temp_max=[round(x) for x in d.disc],coolant_max=round(d.coolant),oil_max=round(d.oil),
            tyre_wear=[round(after.worn['tyre.'+c]-w,4) for c,w in zip(CORNERS,self.life)],fuel_used_l=round(used,1),events=self.off[:12],touched=[dict(place=p,kmh=round(v),road=r) for p,v,r in d.touched[:12]],heard=self.heard(),
            damaged=[PARTS[i]['name'] for i,h in after.harm.items() if i not in begin.get('harm',{}) and not covered(after,i)][:20])
