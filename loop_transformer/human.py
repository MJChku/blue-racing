"""A person at the wheel.

The page (or a phone) sends what hands and feet do: how hard the hands push the steering wheel, throttle, brake, clutch, starter button and gear. `Pilot` holds
the last of it for the car and passes it to the engine, which knows nothing of who drives. There is no help: nothing here knows the road,
the slide or the grip. The gearbox opens the clutch before the wheels can stop the engine; one that stands wants the starter. A key has no angle, so it says
only which way: arms, steering wheel, feet and pedals are bodies in the engine (engine/hands.cpp). With `firm` the hands stay on the wheel: they turn it
until they feel the front tyres begin to slide, and back to the middle when no key is down. Without it `steer` is a bare push, as from a program that has
hands of its own. What the person feels comes from the
engine too (engine/feel.cpp); this file passes both on.
Traction control and ABS are systems of the car. The driver can switch them off, and they never do more than what is fitted.
When nothing arrives for HOLD seconds, or the person lets go, the built-in driver takes the car over from where it is, and says so.
It keeps it until the person takes it back.
"""
import math
from circuit import LENGTH,index,section
from drivelog import Log,clock
from driver import LINE,HALF,clip
from engine import FEEL
from learn import Recorder
HOLD=.5                    # seconds without a word from the person until the built-in driver takes over. Wi-Fi falls silent for .1 to .3 s now and then
CAREFUL=.85                # its pace then, as a share of its usual one
TOLD=dict(signal='No signal from your controls · your driver has the car',hidden='You looked away · your driver has the car',asked='Your driver has the car',pit='Your driver takes the car into the box')
class Pilot:
    def __init__(self):
        self.on=False;self.why='start';self.hand=(0.,0.,0.,0);self.clutch=0.;self.starter=False;self.at=-math.inf;self.wish=None
        self.tc=self.abs=True;self.firm=False;self.angle=None;self.log=None;self.seq=0;self.holding=False
    # ---------- from the person; any thread ----------
    def hear(self,d,now):
        """Take in one message. The room acts on it at its next tick."""
        values=[float(d.get(k,0.)) for k in ('steer','throttle','brake','clutch')];gear=d.get('gear',0)
        if not all(map(math.isfinite,values)):raise ValueError('Steering and pedals must be finite numbers')
        if type(gear) is not int or not -1<=gear<=7:raise ValueError('gear is -1 for reverse, 0 for automatic, or 1 to 7')
        for k in ('tc','abs','starter','firm'):
            if type(d.get(k,False)) is not bool:raise ValueError(f'{k} must be true or false')
        angle=d.get('angle')
        if angle is not None and (type(angle) not in (int,float) or not math.isfinite(angle)):raise ValueError('angle is where the steering wheel should stand, in rad')
        do=d.get('do');seq=d.get('seq',0)
        if do not in (None,'take','give','hidden'):raise ValueError('do is take, give or hidden')
        if type(seq) is not int:raise ValueError('seq is a whole number that grows')
        if seq and seq<=self.seq:return                                  # overtaken on the way by a newer one
        self.seq=seq or self.seq;self.tc,self.abs=(d.get(k,True) for k in ('tc','abs'));self.firm=d.get('firm',False);self.angle=None if angle is None else clip(float(angle),-9.,9.)
        self.hand=clip(values[0],-1.,1.),clip(values[1],0.,1.),clip(values[2],0.,1.),gear;self.clutch=clip(values[3],0.,1.);self.starter=d.get('starter',False);self.at=now
        if do:self.wish=do
    # ---------- the room, once per tick ----------
    def hold(self,room,a):
        """Steering, throttle and brake of the person, or None while the built-in driver has the car."""
        wish,self.wish=self.wish,None
        if wish=='take' and not self.on:self.take(a)
        elif wish in ('give','hidden') and self.on:self.give(a,'asked' if wish=='give' else wish)
        if self.on and room.wall is not None and room.wall-self.at>HOLD:self.give(a,'signal')
        if self.on and a.stop:
            if a.stop['state']=='called':room.approach(a,math.inf,0.,0.)      # is it time to slow down for the box?
            if a.stop and a.stop['state']!='called':self.give(a,'pit')
        if not self.on:self.let_go(room,a);return None
        push,gas,brake,a.driver.gear=self.hand;room.world.car_hands(a.car,(push,gas,brake,float(self.firm)) if self.angle is None else (self.angle,gas,brake,2.));a.clutch,a.starter=self.clutch,self.starter;self.holding=True
        return a.steering,gas,brake
    def let_go(self,room,a):
        """The car is out of the person's hands: a wreck, or the end of the drive."""
        if self.holding:room.world.car_hands(a.car,None);self.holding=False
    def take(self,a):
        if a.stop and a.stop['state']!='called' or a.exit_station is not None:return     # the crew's rules in the pit lane
        if self.why!='start':a.events.append('You have the wheel')
        self.on=True;self.why='';a.pace=1.;a.back=None;a.jam=0.
    def give(self,a,why):
        """The built-in driver goes on from what the car does now, not from where it last had it."""
        d=a.driver;i=index(a.s);half=HALF[i]
        self.on=False;self.why=why;a.pace=CAREFUL;a.back=None;a.jam=0.
        a.swing=clip(a.y,1.5-half,half-1.5)-LINE[i];a.sway=a.pull=0.
        d.wheel,d.gas,d.brake=a.steering,a.gas,a.brake;d.past=d.hands=();d.extra=None;d.sliding=d.easing=d.spun=False;d.gear=d.held=0;d.wide=0.;d.aim=None
        a.events.append(TOLD[why])
    def data(self,felt=None):
        pull=lambda k:round(float(felt[FEEL[k]][0]),3)
        return dict(by='you' if self.on else 'driver',why=self.why,tc=self.tc,abs=self.abs,**(dict(wheel_pull=pull('wheel_pull'),effort=pull('effort')) if felt is not None else {}))      # N m on the steering wheel, and how hard the arms push, both right positive
    # ---------- the drive ----------
    def begin(self,room,a):self.log=Hand(a,self);self.room=room
    def report(self,a,room,fuel):
        """What the garage keeps of this drive, or None for one that was hardly begun. One that ends in a crash counts from where it began, even before the line."""
        log=self.log
        if not log or (a.s-log.notes.start<100 if a.wrecked else a.s-log.start<1000) or log.held<min(1200,.5*log.n):return None      # half a minute at the wheel, or half of the drive
        laps=[round(x,2) for x in a.laps_done];n=max(1,log.n);best=min(laps) if laps else None;t=room.t
        out=dict(by='owner',kind='test drive' if room.alone else 'race' if not room.solo else 'practice race',finished=bool(laps),laps=laps,
                 **log.result(a,t,log.fuel-fuel,weather=room.weather.kind if room.weather else 'Dry'),by_hand=round(log.held/n,2),
                 systems_on=[k for k,on in (('traction control',self.tc),('ABS',self.abs)) if on],places=log.table(),story=log.notes.story(a))
        bad=len(log.off)
        out['summary']=(f'Lap {clock(best)}' if laps else f'{out["distance_km"]:.1f} km, no whole lap')+f', {out["weather"].lower()}, '+(f'{bad} incident{"s" if bad>1 else ""}' if bad else 'clean')+('' if out['by_hand']>.98 else f', {out["by_hand"]:.0%} of it by you')
        return out

class Hand(Log):
    """The log of a drive by a person: also each place on its own."""
    def __init__(self,a,pilot):
        super().__init__(a,LENGTH*round(a.s/LENGTH));self.pilot=pilot;self.held=0;self.places={};self.parts=[];self.best=math.inf;self.lap_from=0.;self.notes=Recorder(a)
    def events(self,a):pass                           # they belong to the page; Room.log tells `note`
    def note(self,text):
        if len(self.off)<200:self.off.append(text)
    def step(self,a,t):
        super().step(a,t);on=self.pilot.on;self.held+=on;self.notes.step(a,self.pilot.room,self.angle,on)
        if not on:
            if self.bend:(self.slow if a.v<36 else self.fast).pop()
            return
        p=self.places.setdefault(section(a.s),dict(n=0,use=0.,low=999.,high=0.,front=0.,rear=0.,bend=0,angle=0.,lock=0,lift=0,wide=0))
        p['n']+=1;p['use']+=a.v/max(1.,a.driver.limit('Balanced')[index(a.s)]);p['low']=min(p['low'],a.v);p['high']=max(p['high'],a.v);p['angle']=max(p['angle'],self.angle);p['lock']+=self.lock;p['lift']+=a.gas<.05 and a.brake<.05;p['wide']+=a.offroad>0
        if self.bend:p['front']+=self.bend[0];p['rear']+=self.bend[1];p['bend']+=1
    def lap(self,a,crossing,out=False):
        """The car has crossed the line. `out`: that was only the way to it."""
        time=crossing-self.lap_from
        if time<self.best and not out:
            self.best=time;self.parts=self.splits
        self.splits=[];self.lap_from=self.mark=crossing;self.s0=round(a.s/LENGTH)*LENGTH;self.times=[]
    def result(self,a,t,used,**about):
        self.splits=self.parts or self.splits;self.s0=0.;return super().result(a,t,used,**about)
    def table(self):
        """Every place, in the order in which it was reached. pace: speed as a share of what the built-in driver plans there with this car."""
        s=self.room_tick;deg=math.degrees
        return [dict(place=k,slowest_kmh=round(p['low']*3.6),fastest_kmh=round(p['high']*3.6),pace=round(p['use']/p['n'],2),balance=round(deg((p['front']-p['rear'])/p['bend']),1) if p['bend']>12 else None,
                     largest_slide=round(p['angle'],1),wheels_locked_s=round(p['lock']*s,1),coasting_s=round(p['lift']*s,1),off_the_road_s=round(p['wide']*s,1)) for k,p in self.places.items()]
    room_tick=.025
