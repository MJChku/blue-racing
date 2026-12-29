"""The road and the hands of the built-in driver, for Python that measures them. The driver is C++ (game/drive); a race never comes here."""
import json,math
import numpy as np
import native
from circuit import STEP
from engine import World

G=9.81
MODES={'Balanced':(82,.92),'Push':(92,.98),'Save fuel':(70,.80),'Slow down':(47,.60),'Protect tyres':(71,.78),'Drift':(75,.80)}      # m/s, share of the grip; the same as in game/drive/driver.cpp
ARC,LINE,HEAD,HALF,SLOPE,CREST=(native.ask(None,op='table',name=n) for n in ('arc','line','drift','half','slope','crest'))      # for each station: bend 1/m, metres of the line right of the centre, its course, half the width; the hills
def clip(v,a,b):return min(max(v,a),b)
class Sensors:
    """Reads the engine's state for one car into plain attributes. Right is positive for y, yaw, side, ay and rate."""
    calm=1.;depths=(0.,)*4
    def read(self,out):
        f=many=out.__getitem__;self.s,self.y,self.yaw=f('s'),f('y'),f('yaw');left,_,ahead=many('velocity');self.v,self.side,self.ahead=max(0.,ahead),-left,ahead;self.speed=math.hypot(left,ahead)
        self.rate=-many('angular_velocity')[1];gl,_,gz=many('acceleration');self.ax,self.ay=gz,-gl;self.steering=f('steering');self.rpm,self.gear=f('rpm'),int(f('gear'))
        self.slips=many('slip_ratio');self.angles=many('slip_angle');self.loads=many('load');self.beta=math.atan2(self.side,max(self.v,3.));return self
def ring(radius):
    """A closed circular track, turning right."""
    n=max(24,round(math.tau*radius/STEP));t=np.arange(n)*math.tau/n
    return np.stack([radius*np.sin(t),radius*(1-np.cos(t)),0*t,0*t+1/radius,0*t],1)
class Trial(Sensors):
    """One car alone on a track of its own. water: metres of it under every wheel."""
    water=0.
    def __init__(self,spec,joints,track,v,air=()):
        self.w=World(track)
        if air:self.w.world_air(*air)
        self.i=self.w.car_add(spec,8.,0.,v)
        for j,x in joints.items():self.w.car_joint(self.i,j,x)
        self.t=0.;self.read(self.w.car_state(self.i))
    def go(self,steer,gas,brake,gear=0,dt=.02):
        self.w.car_input(self.i,(steer,gas,brake,gear,*(self.water,)*4));self.w.world_step(dt);self.t+=dt;return self.read(self.w.car_state(self.i))

# What the driver does with any readings, also with some that no race ever had.
_USUAL=dict(s=0.,y=0.,yaw=0.,v=0.,side=0.,ahead=0.,speed=0.,rate=0.,ax=0.,ay=0.,steering=0.,rpm=4000.,gear=3,beta=0.,slips=(0.,)*4,angles=(0.,)*4,loads=(3500.,)*4,temps=(80.,)*4,depths=(0.,)*4,brake=0.,stress=22.,life=100.,mode='Balanced')
def _seen(car):
    d={k:getattr(car,k,u) for k,u in _USUAL.items()};t=getattr(car,'towed',False)
    return json.loads(json.dumps(dict(d,towed=bool(t() if callable(t) else t)),default=lambda v:v.tolist() if hasattr(v,'tolist') else list(v)))
def ask(driver,what,car,*x):return native.ask(driver._at,op=what,car=_seen(car),x=[float(v) for v in x])
_minds={}
def mind(skill):
    """A driver with this skill who only steers."""
    k=skill._at;m=_minds.get(k)
    if m is None or m[0] is not skill:m=_minds[k]=skill,__getattr__('Driver')(skill)
    return m[1]
def keep(car,curve,skill,target=0.):
    """Steering that holds this curvature."""
    return ask(mind(skill),'steer',car,curve,target)
def hand(driver,car,v):return ask(driver,'hand',car,v)                 # the gear for a slide at speed v
def slide_speed(curve,skill):return native.ask(None,op='slide_speed',curve=curve,skill=facts(skill))
def swing(angle,ahead,dt):return native.ask(None,op='drift',angle=angle,ahead=ahead,dt=dt)       # the next wanted body slip before this bend, its rate, and where it goes
def hold(car,curve,skill,want,change=0.):return ask(mind(skill),'hold',car,curve,want,change)
BODY=native.ask(None,op='body')                                       # what a person can do: see Body in game/drive/driver.hpp
def facts(skill):return {k:getattr(skill,k) for k in ('lat','stop','go','under','bite','peak','rear','pedal','ratios','redline','tc','trail','wet','damp','lean','wetroad')}
def __getattr__(name):
    """Driver and learn come from racing.py, which reads the road above when it is loaded."""
    if name in('Driver','learn'):import racing;return getattr(racing,name)
    raise AttributeError(name)
