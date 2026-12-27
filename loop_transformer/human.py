"""A person at the wheel.

The page (or a phone) sends what hands and feet do: the angle of the front wheels, throttle, brake and gear. `Pilot` holds the last
of it for the car and passes it to the engine, which knows nothing of who drives. Nothing here changes the grip. What helps is an aid
that a car could have, each can be switched off, and all of them only move the controls:
  steering help   the front tyres pull the wheel towards the way the car goes, as they do in a real car, and the hands let part of it
                  happen. A key or a thumb on glass feels none of that pull. The wheel also goes light where more lock gives nothing.
  traction control, ABS   as the car has them. They can be switched off, and never do more than the car's own.
When nothing arrives for HOLD seconds, or the person lets go, the built-in driver takes the car over from where it is, and says so.
It keeps it until the person takes it back.
"""
import math
from circuit import LENGTH,index,section
from drivelog import Log,clock
from driver import LINE,HALF,WHEELBASE,clip
HOLD=.3                    # seconds without a word from the person until the built-in driver takes over
CAREFUL=.85                # its pace then, as a share of its usual one
LOCK=.7                    # rad at the front wheels that anyone may ask for; the rack ends earlier
FREE,PULL=(.06,.10),.6     # body slip in rad from which the wheel turns with the slide, over which this grows, and how much of it the hands allow
LIGHT=1.35                 # slip of the front tyres at which the wheel is light, as a multiple of the slip at their peak
TOLD=dict(signal='No signal from your controls · your driver has the car',hidden='You looked away · your driver has the car',asked='Your driver has the car',pit='Your driver takes the car into the box')
TRACE=4                    # ticks between two points of the ghost

class Pilot:
    def __init__(self):
        self.on=False;self.why='start';self.hand=(0.,0.,0.,0);self.at=-math.inf;self.wish=None
        self.help=self.tc=self.abs=True;self.log=None;self.seq=0
    # ---------- from the person; any thread ----------
    def hear(self,d,now):
        """Take in one message. The room acts on it at its next tick."""
        values=[float(d.get(k,0.)) for k in ('steer','throttle','brake')];gear=d.get('gear',0)
        if not all(map(math.isfinite,values)):raise ValueError('Steering, throttle and brake must be finite numbers')
        if type(gear) is not int or not -1<=gear<=7:raise ValueError('gear is -1 for reverse, 0 for automatic, or 1 to 7')
        for k in ('help','tc','abs'):
            if type(d.get(k,True)) is not bool:raise ValueError(f'{k} must be true or false')
        do=d.get('do');seq=d.get('seq',0)
        if do not in (None,'take','give','hidden'):raise ValueError('do is take, give or hidden')
        if type(seq) is not int:raise ValueError('seq is a whole number that grows')
        if seq and seq<=self.seq:return                                  # overtaken on the way by a newer one
        self.seq=seq or self.seq;self.help,self.tc,self.abs=(d.get(k,True) for k in ('help','tc','abs'))
        self.hand=clip(values[0],-LOCK,LOCK),clip(values[1],0.,1.),clip(values[2],0.,1.),gear;self.at=now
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
        if not self.on:return None
        steer,gas,brake,a.driver.gear=self.hand
        return self.feel(a,steer) if self.help else steer,gas,brake
    def feel(self,a,steer):
        if a.ahead<4:return steer
        free=a.beta+.58*WHEELBASE*a.rate/a.speed                      # the angle at which the front wheels just roll
        steer+=PULL*clip((abs(a.beta)-FREE[0])/FREE[1],0,1)*(clip(free,-LOCK,LOCK)-steer)
        if a.v>8:light=LIGHT*a.driver.skill.peak;steer=clip(steer,free-light,free+light)
        return clip(steer,-LOCK,LOCK)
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
    def data(self):return dict(by='you' if self.on else 'driver',why=self.why,help=self.help,tc=self.tc,abs=self.abs)
    # ---------- the drive ----------
    def begin(self,room,a):self.log=Hand(a,self);self.room=room
    def report(self,a,room,fuel):
        """What the garage keeps of this drive, or None for one that was hardly begun."""
        log=self.log
        if not log or a.s-log.start<1000 or log.held<min(1200,.5*log.n):return None      # half a minute at the wheel, or half of the drive
        laps=[round(x,2) for x in a.laps_done];n=max(1,log.n);best=min(laps) if laps else None;t=room.t
        out=dict(by='owner',kind='test drive' if room.alone else 'race' if not room.solo else 'practice race',finished=bool(laps),laps=laps,
                 **log.result(a,t,log.fuel-fuel,weather=room.weather.kind if room.weather else 'Dry'),by_hand=round(log.held/n,2),
                 aids=[k for k,on in (('steering help',self.help),('traction control',self.tc),('ABS',self.abs)) if on],places=log.table())
        bad=len(log.off)
        out['summary']=(f'Lap {clock(best)}' if laps else f'{out["distance_km"]:.1f} km, no whole lap')+f', {out["weather"].lower()}, '+(f'{bad} incident{"s" if bad>1 else ""}' if bad else 'clean')+('' if out['by_hand']>.98 else f', {out["by_hand"]:.0%} of it by you')
        return out

class Hand(Log):
    """The log of a drive by a person: also each place on its own, and the path of the best lap for the ghost."""
    def __init__(self,a,pilot):
        super().__init__(a,LENGTH*round(a.s/LENGTH));self.pilot=pilot;self.held=0;self.places={};self.parts=[];self.best=math.inf;self.lap_from=0.;self.path=[];self.ghost=None;self.pure=False
    def events(self,a):pass                           # they belong to the page; Room.log tells `note`
    def note(self,text):
        if len(self.off)<200:self.off.append(text)
    def step(self,a,t):
        super().step(a,t);on=self.pilot.on;self.held+=on;self.pure&=on
        if self.n%TRACE==1:self.path.append((round(t-self.lap_from,3),round(a.s%LENGTH,2),round(a.y,2),round(a.yaw,3),round(a.v,1)))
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
            if self.pure and len(self.path)>50:self.ghost=dict(lap=round(time,3),path=self.path)
        self.splits=[];self.path=[];self.lap_from=self.mark=crossing;self.s0=round(a.s/LENGTH)*LENGTH;self.times=[];self.pure=self.pilot.on
    def result(self,a,t,used,**about):
        self.splits=self.parts or self.splits;self.s0=0.;return super().result(a,t,used,**about)
    def table(self):
        """Every place, in the order in which it was reached. pace: speed as a share of what the built-in driver plans there with this car."""
        s=self.room_tick;deg=math.degrees
        return [dict(place=k,slowest_kmh=round(p['low']*3.6),fastest_kmh=round(p['high']*3.6),pace=round(p['use']/p['n'],2),balance=round(deg((p['front']-p['rear'])/p['bend']),1) if p['bend']>12 else None,
                     largest_slide=round(p['angle'],1),wheels_locked_s=round(p['lock']*s,1),coasting_s=round(p['lift']*s,1),off_the_road_s=round(p['wide']*s,1)) for k,p in self.places.items()]
    room_tick=.025
