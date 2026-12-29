"""Driver, person and weather of a race. They are C++ (game/drive, game/room, game/track); this is how Python sees them until the server is C++ too."""
import json,random
from pathlib import Path
import numpy as np
import native
from native import C,Handle,LiveDict,fields,lib,load,numbers,ok,text
from engine import FEEL,_index
import human,weather

_rows=lambda joints:json.dumps([[_index(j),[float(v) for v in x]] for j,x in joints.items()]).encode()
def _deep(x):return tuple(map(_deep,x)) if isinstance(x,list) else x
@fields('skill')
class Skill:
    """What a driver knows about one car."""
    def __init__(self,own=None,at=None):
        self._own=own or Handle(lib.skill_new(None),lib.skill_free);self._at=at or self._own._as_parameter_.value
    def __getattr__(self,k):                                           # lat, stop, go, under, bite, ratios, wet
        if k in('lat','stop','go','under','bite','ratios','wet'):return _deep(load(lib.skill_get(self._at))[k])
        raise AttributeError(k)
    def _ask(self,what,*x):return lib.skill_ask(self._at,what,numbers(x))
    def corner(self,v):return self._ask(0,v)
    def brakes(self,v):return self._ask(1,v)
    def left(self,depth,v):return self._ask(2,depth,v)
    def spare(self,car,curve,goal,trust=1.):return self._ask(3,car.ay,car.v,curve,goal,trust)
    def press(self,slow):return self._ask(4,slow)
    def extra(self,v):return self._ask(5,v)
    def pull(self,v):return self._ask(6,v)
def home():return Path(native.folder)/'drivers'
def _learn(how,spec,joints,air):
    p=lib.skill_learn(np.ascontiguousarray(spec,float).ctypes.data,_rows(joints),numbers(air) if air else None,how)
    if p:return Skill(Handle(p,lib.skill_free))
    if how or lib.game_fault():raise native.fault()
def known(spec,joints={},air=()):return _learn(0,spec,joints,air)
def learn(spec,joints={},air=()):
    """Skid pads, a full stop and a run through the gears. Takes about a second, once per distinct car."""
    return _learn(1,spec,joints,air)

@fields('driver')
class Driver:
    def __init__(self,skill,talent=1.,rain=0.,own=None):
        self._c=own or Handle(lib.mind_new(skill._at,talent,rain),lib.mind_free);self._at=lib.mind_at(self._c)
        if not own:self.seed=random.random()*1000
    def __setattr__(self,name,v):
        """Everything that a driver knows lies in C++. A name that does not reach it would be lost without a word."""
        if name not in('_c','_at') and not hasattr(Driver,name):raise AttributeError('a driver has no '+name)
        object.__setattr__(self,name,v)
    def __copy__(self):return Driver(None,own=Handle(lib.mind_copy(self._c),lib.mind_free))
    @property
    def skill(self):return Skill(self._c,lib.mind_skill(self._c))
    def limit(self,mode):
        """The planned speed for each station."""
        a=(C.c_double*native.STATIONS)();ok(lib.mind_plan(self._c,mode.encode(),a));return a
    def planned(self,mode,station):return lib.mind_speed(self._c,mode.encode(),station)
    def forget(self):lib.mind_blank(self._c)                          # what it saw and did in the last moments
    def drive(self,car,goal,target,heading):
        a=(C.c_double*3)();ok(lib.mind_drive(self._c,car._c,goal,target,float('nan') if heading is None else heading,a));return tuple(a)
    def goal(self,car):return lib.mind_goal(self._c,car._c)
    def worth(self,car):return lib.mind_worth(self._c,car._c)
    def sense(self,car,dt):lib.mind_sense(self._c,car._c,dt)

HOLD=.5                   # seconds without a word from the person until the built-in driver takes over
CAREFUL=.85               # its pace then, as a share of its usual one
@fields('pilot',_wish='wish',_push='push',_gas='gas',_brake='brake',_gear='gear')
class Pilot:
    """A person at the wheel. `log` writes the drive down, see human.py."""
    def __init__(self,own=None):self._c=own or Handle(lib.pilot_new(),lib.pilot_free);self._at=lib.pilot_at(self._c);self.log=None
    def __copy__(self):return Pilot(Handle(lib.pilot_copy(self._c),lib.pilot_free))
    wish=property(lambda self:self._wish or None,lambda self,v:setattr(self,'_wish',v or ''))
    hand=property(lambda self:(self._push,self._gas,self._brake,self._gear))
    def hear(self,d,now):ok(lib.pilot_hear(self._c,json.dumps(d,default=float).encode(),now))
    def take(self,a):ok(lib.pilot_take(self._c,a._c))
    def give(self,a,why):ok(lib.pilot_give(self._c,a._c,why.encode()))
    def data(self,a=None):return load(lib.pilot_data(self._c,a and a._c))
    def begin(self,room,a):human.again.tape(room);self.log=human.Hand(a,self,room);lib.pilot_diary(self._c,self.log._d);self.logged=True
    def report(self,a,room,fuel):return human.report(self,a,room,fuel)

@fields('weather')
class Weather:
    def __init__(self,kind,seed=None,at=None,own=None):
        self.kind=kind;self._own=own or Handle(lib.weather_new(kind.encode(),str(seed or 0).encode()),lib.weather_free);self._at=at or self._own._as_parameter_.value
    def step(self,dt,traffic=0.):lib.weather_step(self._at,dt,traffic)
    def ahead(self,seconds):return lib.weather_ahead(self._at,seconds)
    def at(self,s,y):return lib.weather_at(self._at,s,y)
    def wheels(self,car):a=(C.c_double*4)();lib.weather_wheels(self._at,car.s,car.y,car.yaw,a);return tuple(a)
    def words(self,tyres):return text(lib.weather_words(self._at,tyres.encode()))
    def data(self,car):
        """What the page draws, and the same in words for agents."""
        return dict(rain=round(self.rain,3),water=round(self.water,3),kind=self.kind,text=self.words(car.fitted['tyres'].lower()))
    def shoe(self,cars):
        """When it rains before the start, the crews fit wet tyres."""
        if self.kind!='Rain':return
        for a in cars:
            if 'Wet' in a.fitted['tyres']:continue
            a.assembly.act(dict(op='service',scope=[],variants={'tyre.'+c:'wet' for c in ('fl','fr','rl','rr')},quiet=True));a.build()
            if a.owner:a.events.append('Rain · the crew fitted wet tyres')
