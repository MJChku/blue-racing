"""Rain, and the water that stands on the road. The puddles are the ones the page draws: `share` is the formula of roadMaterial in race/world.js,
and loop_benchmark/puddles.mjs compares the two. A dry race never touches this module's map."""
import math,random,threading
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from circuit import LENGTH,STEP,half,line,section

KINDS=('Dry','Rain','Changing')
STANDARD=(20.,101325.,.5)                   # the air in which cars are compared: C, Pa at sea level, share of the vapour it can hold
CLIMATE=dict(Dry=(19.,5.,101800.,.50),Rain=(12.,3.5,100700.,.92),Changing=(16.,4.,101200.,.70))     # mean and spread of an afternoon between April and October in the Eifel (estimates after the station Nuerburg)
def day(kind,seed=None):
    """The air of one day: temperature, pressure at sea level, humidity."""
    r=random.Random(f'{seed} air');mean,spread,p,h=CLIMATE[kind];return round(min(34.,max(3.,r.gauss(mean,spread))),1),round(r.gauss(p,500.)),h
def felt(air):
    """The same as a driver remembers it from trying his car: to 10 degrees, at the mean height of the circuit, 520 m."""
    return round(air[0]/10)*10.,95200.,.5
F=np.float32
def h1(x,y):
    """The page's hash. The graphics card works in 32 bits, and the first product decides which bits remain."""
    q=[a-np.floor(a) for a in (F(v)*F(.1031) for v in (x,y,x))]
    d=q[0]*(q[1]+F(33.33))+q[1]*(q[2]+F(33.33))+q[2]*(q[0]+F(33.33));q=[a+d for a in q]
    r=(q[0]+q[1])*q[2];return r-np.floor(r)
def n1(x,y):
    x,y=np.broadcast_arrays(np.asarray(x,F),np.asarray(y,F));i,j=np.floor(x),np.floor(y);f,g=x-i,y-j;f=f*f*(3-2*f);g=g*g*(3-2*g);o=F(1)
    a=h1(i,j);b=h1(i+o,j);c=h1(i,j+o);d=h1(i+o,j+o)
    return (a+(b-a)*f)*(1-g)+(c+(d-c)*f)*g
def smooth(a,b,x):
    t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
def share(s,y,middle,half=6.):
    """How much of the mean depth stands at distance s and y metres right of the centre, before tyres clear their tracks. `middle` is the driven line, `half` half the width of the tarmac: the brim follows the edge."""
    k=6/np.asarray(half)
    hollow=n1(s*.085,y*.36+3.)*.62+n1(s*.33,y*1.4)*.38
    inner=smooth(1.5,4.5,np.abs(middle)*k)*smooth(.5,5.8,y*k*np.sign(middle));brim=smooth(4.3,5.9,np.abs(y)*k)
    return .30+2.4*smooth(.47,.76,hollow)+.9*brim+.7*inner
def cleared(off,water):
    """What the tyre tracks on the driven line leave of it."""
    tracks=math.exp(-((off-.8)/.42)**2)+math.exp(-((off+.8)/.42)**2);t=min(1.,max(0.,(2.6-water)/2.1))
    return 1-.55*tracks*t*t*(3-2*t)

GRID=2.                 # spacing of the values along the driven line, m
_map=None;_lock=threading.Lock()
def table():
    """The random values between which the formula blends, for both sizes of puddle, and the driven line. Computed once and only when it rains."""
    global _map
    with _lock:
        if _map is None:
            grid=lambda n,low,high:h1(*np.meshgrid(np.arange(n),np.arange(low,high),indexing='ij')).astype(float).tolist()
            _map=grid(int(LENGTH*.085)+3,-2,9),grid(int(LENGTH*.33)+3,-15,16),np.r_[line,line[0]].tolist(),np.r_[half,half[0]].tolist()
        return _map
def _blend(rows,low,x,y):
    i=int(x);f=x-i;f=f*f*(3-2*f);j=math.floor(y);g=y-j;g=g*g*(3-2*g);j-=low;a=rows[i];b=rows[i+1]
    return (a[j]+(b[j]-a[j])*f)*(1-g)+(a[j+1]+(b[j+1]-a[j+1])*f)*g
def _rise(a,b,x):
    t=min(1.,max(0.,(x-a)/(b-a)));return t*t*(3-2*t)
BESIDE=(-.7,0.,.7)      # nobody drives exactly on the line: how far beside it a car may be, m
def tracks():
    """Shares under the left and right wheels of a car on the driven line and a little beside it, every GRID metres."""
    s=np.arange(0,LENGTH,GRID);at=np.arange(len(line)+1)*STEP;middle,edge=(np.interp(s,at,np.r_[x,x[0]]) for x in (line,half))
    return np.array([[share(s,middle+o+side,middle,edge) for side in (-.8,.8)] for o in BESIDE],float)

# Lap time against the dry lap on dry tyres, for a mean depth in mm. loop_benchmark/rain.py prints the current values.
MEAN=(0.,.1,.2,.4,.6,.8,1.1);PACE=dict(dry=(1.,1.18,1.24,1.34,1.50,1.68,1.91),wet=(1.13,1.25,1.30,1.36,1.40,1.45,1.53))
def lap(kind,water):return float(np.interp(water,MEAN,PACE[kind]))
STOP=55.                # seconds that a stop for tyres costs
_quiet=ThreadPoolExecutor(1)

FLOOD=1.0               # mean depth in mm that steady heavy rain keeps on the road
SOAK,DRAIN=150.,330.    # seconds for the road to fill, and to drain and dry
class Weather:
    """The shower, and the mean depth of water on the road in mm. `kind` is one of KINDS."""
    def __init__(self,kind,seed=None):
        if kind not in KINDS:raise ValueError('Weather must be Dry, Rain or Changing')
        r=random.Random(seed);self.kind=kind;self.t=self.watch=0.
        self.peak=r.uniform(.55,.85) if kind=='Rain' else r.uniform(.6,1.);self.wave=r.uniform(0,6.28)
        self.begin,self.end=(-900.,1e9) if kind=='Rain' else (r.uniform(90.,420.),0.)
        if kind=='Changing':self.end=self.begin+r.uniform(220.,420.)
        self.rain=self.fall(0.);self.water=FLOOD*self.rain if kind=='Rain' else 0.
        self.big,self.small,self.middle,self.half=table();self.even=tracks()
    def fall(self,t):
        """Strength of the rain, 0 to 1. A shower takes a minute to build up and to pass."""
        edge=min(1.,max(0.,(t-self.begin)/60),max(0.,(self.end-t)/60)) if t<self.end else 0.
        return min(1.,self.peak*max(0.,edge)*(1+.22*math.sin(t/47+self.wave)*math.sin(t/131)))
    def flow(self,water,rain,traffic,dt):
        """Rain fills the road, slopes drain it, and air and tyres dry it. `traffic` is the metres that all cars drive per second."""
        goal=FLOOD*rain;rate=(1/SOAK if goal>water else 1/DRAIN)*(1. if goal>water else 1+water*.4)
        return max(0.,water+(goal-water)*rate*dt-(.00035+traffic/LENGTH*.012*min(1.,water*4))*dt*(rain<.02 or goal<water))
    def step(self,dt,traffic=0.):
        self.t+=dt;self.rain=self.fall(self.t);self.water=self.flow(self.water,self.rain,traffic,dt)
    def ahead(self,seconds,traffic=250.):
        """Mean depth over the next `seconds`, as the crew reads it from the radar."""
        w=self.water;total=0.;n=max(1,int(seconds/10))
        for k in range(n):w=self.flow(w,self.fall(self.t+10*k),traffic,10.);total+=w
        return total/n
    def at(self,s,y):
        """Depth in mm at one place."""
        if self.water<.004:return 0.
        s%=LENGTH;u=s/STEP;i=int(u);middle=self.middle[i]+(self.middle[i+1]-self.middle[i])*(u-i);k=6/(self.half[i]+(self.half[i+1]-self.half[i])*(u-i));w=min(max(y,-9.),9.)
        hollow=_blend(self.big,-2,s*.085,w*.36+3.)*.62+_blend(self.small,-15,s*.33,w*1.4)*.38;size=abs(w)*k
        part=.30+2.4*_rise(.47,.76,hollow)+.9*_rise(4.3,5.9,size)
        if abs(middle)*k>1.5:part+=.7*_rise(1.5,4.5,abs(middle)*k)*_rise(.5,5.8,math.copysign(size,middle*w))
        return part*self.water*cleared(y-middle,self.water)+.10*self.rain
    def wheels(self,car):
        """Metres of water under the four wheels, front left first."""
        if self.water<.004 and self.rain<.004:return 0.,0.,0.,0.
        c,d=math.cos(car.yaw),math.sin(car.yaw)
        return tuple(.001*self.at(car.s+a*c-b*d,car.y+a*d+b*c) for a,b in ((1.2,-.8),(1.2,.8),(-1.26,-.8),(-1.26,.8)))
    def path(self):
        """Depth in mm for each place of BESIDE, under both wheels, every GRID metres. Tyres clear the line, so a way round the puddles gains nothing."""
        return np.stack([[p*self.water*cleared(o+side,self.water) for p,side in zip(pair,(-.8,.8))] for o,pair in zip(BESIDE,self.even)])+.10*self.rain
    def data(self,car):
        """What the page draws, and the same in words for agents."""
        return dict(rain=round(self.rain,3),water=round(self.water,3),kind=self.kind,text=self.words(car.fitted['tyres'].lower()))
    def words(self,tyres):
        """One sentence for a driver who cannot see the water in the camera picture."""
        rain='heavy rain' if self.rain>.6 else 'rain' if self.rain>.25 else 'light rain' if self.rain>.02 else 'no rain now'
        road='flooded in places' if self.water>1.4 else 'wet with puddles' if self.water>.5 else 'damp' if self.water>.05 else 'dry'
        return f"Weather: {rain}, the road is {road}, {self.water:.1f} mm of water on average, on {tyres} tyres."
    # ---------- the race ----------
    def shoe(self,cars):
        """When it rains before the start, the crews fit wet tyres."""
        if self.kind!='Rain':return
        for a in cars:
            if 'Wet' in a.fitted['tyres']:continue
            a.assembly.act(dict(op='service',scope=[],variants={'tyre.'+c:'wet' for c in ('fl','fr','rl','rr')},quiet=True));a.build()
            if a.owner:a.events.append('Rain · the crew fitted wet tyres')
    def work(self,room,cars,dt):
        """One step of rain for the whole room: the water under each wheel, what the drivers make of it, and which tyres suit the next lap."""
        self.step(dt,sum(a.v for a in cars));self.watch+=dt
        for a in cars:
            a.depths=self.wheels(a)
            if a.driver.notice(a,dt) and a.finish is None and room.t-a.floated>60:a.floated=room.t;a.events.append('Aquaplaning · '+section(a.s))
        if self.watch<.5:return
        self.watch=0.;laps=room.laps
        for a in cars:
            d=a.driver
            if a.finish is not None or a.wrecked:continue
            if not d.busy and (not d.tried or abs(self.water-d.level)>max(.03,.12*d.level)):
                d.busy=True
                if room.wall is None:self.rethink(a,d)      # benchmarks run faster than the clock, so they wait for it
                else:_quiet.submit(self.rethink,a,d)
            now=int(a.s//LENGTH)
            if 1900<(a.box_s-a.s)%LENGTH<2700 and now<laps-1 and a.advised<=now and not a.stop:a.advised=now+1;self.advise(room,a,laps-1-now)
    def rethink(self,a,driver):
        """New speeds for more or less water. The first time the driver also tries this car on a wet road."""
        try:driver.expect(self,a.spec,a.joints,a.air,'Wet' in a.fitted['tyres'])
        finally:driver.busy=False
    def advise(self,room,a,laps):
        wet='Wet' in a.fitted['tyres']
        current,alternative=('wet','dry') if wet else ('dry','wet')
        depth=self.ahead(500*laps)
        saving=490*laps*(lap(current,depth)-lap(alternative,depth))
        if a.owner:
            if saving>STOP:
                a.pit_advice=(f"Pit wall · {alternative} tyres would gain about {saving-STOP:.0f} s, "
                              f"stop included. Box for {'dry tyres' if wet else 'wets'}?")
                a.events.append(a.pit_advice)
        elif saving>STOP*(1+a.driver.nerve()):
            room.call(a,dict(tyres=True,compound='Medium' if wet else 'Wet',fuel=0.,repair=False))
def dry_shod(now,before):
    """Wet tyres belong to the race team. The garage gets the owner's own set back."""
    for c in ('fl','fr','rl','rr'):
        i='tyre.'+c;old=before['parts'].get(i)
        if now['parts'].get(i,{}).get('variant')=='wet' and (old or {}).get('variant')!='wet':
            now['parts'].pop(i)
            if old:now['parts'][i]=old
    return now
