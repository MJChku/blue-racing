"""Four-tyre vehicle dynamics, collisions and damage. SI units; right and forward are positive.

Each tyre has its own vertical load, slip angle, friction ellipse, temperature and wear. Load moves with
braking, cornering, downforce, gradient, crests and dips. The body rolls and pitches on its springs. The
race runs at 200 Hz; short forecasts use the same code at 40 Hz. Traction control and ABS are modelled
as ideal limiters, so wheel spin and lock-up are not simulated.
"""
import math

G=9.81
MASS,INERTIA=1565.,2250.
WHEELBASE=2.79
FRONT=1.62            # centre of gravity to front axle: 42/58 weight distribution
REAR=WHEELBASE-FRONT
TRACK=1.66
CG=.46
LENGTH_CAR,WIDTH_CAR=4.4,2.0
DRAG=.5*1.2*.68       # half rho CdA
DOWN=.5*1.2*1.05      # half rho ClA
AERO_FRONT=.36
ROLLING=.013
RADIUS=.343
GRIP=1.33             # peak friction coefficient at the static load of a warm tyre
STIFF=(10.5,14.)      # slip stiffness of the front and the wider rear tyres
SHAPE=1.45
ROLL_FRONT=.56        # front share of lateral load transfer
RATIOS=(3.08,2.19,1.63,1.29,1.03,.84,.69)
FINAL,EFFICIENCY=5.14,.90
IDLE,SHIFT,REDLINE=1000.,8700.,9000.
TORQUE=((1000,300),(2000,380),(3250,440),(4500,490),(6000,540),(7500,510),(9000,445),(9200,0))
MAX_BRAKE=21500.
BIAS=.60
ROAD=6.0              # half width of the tarmac
RAIL=8.4              # guard rail
FATAL=13.             # closing speed in m/s that ends the race
FL,FR,RL,RR=range(4)

def clip(v,a,b):return min(max(v,a),b)

def torque(rpm):
    if rpm<=TORQUE[0][0]:return TORQUE[0][1]
    for (r0,t0),(r1,t1) in zip(TORQUE,TORQUE[1:]):
        if rpm<=r1:return t0+(t1-t0)*(rpm-r0)/(r1-r0)
    return 0.

def revs(v,gear):
    return max(IDLE,v/RADIUS*RATIOS[gear-1]*FINAL*60/math.tau)

def lateral_limit(v,grip=1.):
    """Steady cornering acceleration available on flat ground."""
    return GRIP*grip*.93*(G+DOWN*v*v/MASS)

def warmth(t):
    """Tyre grip against temperature: best near 90 C, less when cold or overheated."""
    return clip(1-.000045*(t-90)**2,.72,1.)

class Chassis:
    """State lives on the car as plain values and tuples so forecasts can shallow-copy it."""
    def reset_chassis(self,v):
        self.v=v
        self.side=self.rate=0.          # lateral speed and yaw rate
        self.ax=self.ay=self.slope=0.
        self.roll=self.pitch=0.
        self.gear=1
        while self.gear<7 and revs(v,self.gear)>7200:self.gear+=1
        self.shift=0.
        self.rpm=revs(v,self.gear)
        self.load=1.
        self.loads=(3224.,3224.,4452.,4452.)
        self.temps=(82.,)*4
        self.slip=0.
        self.offroad=0                  # wheels on the grass
        # Damage from 0 to 1. Zones: front left, front right, rear left, rear right.
        self.body=(0.,)*4
        self.engine=self.suspension=0.
        self.impact=0.                  # strongest closing speed so far, m/s
        self.wrecked=False

    def drive(self,dt,steer,gas,brake,curve,slope,crest,wear=1.,fine=True):
        n=max(1,math.ceil(dt/(.00501 if fine else .0251)))
        for _ in range(n):self._drive(dt/n,steer,gas,brake,curve,slope,crest,wear)

    def _drive(self,dt,steer,gas,brake,curve,slope,crest,wear):
        v=max(self.v,.1)
        crush=self.body
        # A bent corner pulls the steering to its own side.
        pull=.035*self.suspension*(1 if crush[FR]>=crush[FL] else -1)
        self.steering+=clip(steer-self.steering,-.9*dt,.9*dt)
        delta=self.steering+pull
        self.slope=slope
        self.load=clip(1+v*v*crest/G,.35,1.7)
        # Body motion lags the tyre forces, which delays load transfer.
        lag=1-math.exp(-dt/.09)
        self.roll+=(self.ay-self.roll)*lag
        self.pitch+=(self.ax-self.pitch)*lag
        nose=max(crush[FL],crush[FR]);tail=max(crush[RL],crush[RR])
        static=MASS*G*self.load/math.sqrt(1+slope*slope)
        aero=DOWN*v*v
        long=MASS*self.pitch*CG/WHEELBASE
        front=max(0.,static*REAR/WHEELBASE+aero*AERO_FRONT*(1-.8*nose)-long)
        rear=max(0.,static*FRONT/WHEELBASE+aero*(1-AERO_FRONT)*(1-.8*tail)+long)
        across=MASS*self.roll*CG/TRACK
        df=clip(across*ROLL_FRONT,-front/2,front/2);dr=clip(across*(1-ROLL_FRONT),-rear/2,rear/2)
        # Accelerating to the right loads the left tyres.
        loads=(front/2+df,front/2-df,rear/2+dr,rear/2-dr)
        self.loads=loads
        # Friction under each tyre, including grass beside the tarmac.
        c,s=math.cos(self.yaw),math.sin(self.yaw)
        half=TRACK/2
        spots=(self.y+FRONT*s-half*c,self.y+FRONT*s+half*c,self.y-REAR*s-half*c,self.y-REAR*s+half*c)
        mu=[];off=0
        base=GRIP*wear*(1-.35*self.suspension)
        for i in range(4):
            grass=abs(spots[i])>ROAD+.35
            off+=grass
            nominal=3224. if i<2 else 4452.
            mu.append(base*warmth(self.temps[i])*clip(1.07-.07*loads[i]/nominal,.7,1.07)*(1.05 if i>1 else 1.)*(.42 if grass else 1.))
        self.offroad=off
        self.rpm=revs(v,self.gear)
        if self.shift>0:self.shift-=dt
        elif self.rpm>SHIFT and self.gear<7:
            self.gear+=1;self.shift=.09
        elif self.gear>1 and revs(v,self.gear-1)<(7600 if brake>.1 else 6300):
            self.gear-=1;self.shift=.07
        ratio=RATIOS[self.gear-1]*FINAL
        push=0. if self.shift>0 else torque(self.rpm)*gas*ratio*EFFICIENCY/RADIUS*(1-.75*self.engine)
        if gas<.05:push-=(35+.006*self.rpm)*ratio/RADIUS*min(1.,v/5)
        stop=MAX_BRAKE*brake*min(1.,v/1.5)
        slipf=math.atan2(self.side+FRONT*self.rate,max(v,3.))-delta
        slipr=math.atan2(self.side-REAR*self.rate,max(v,3.))
        force=turn=spin=0.
        heat=[]
        for i in range(4):
            hold=mu[i]*loads[i]
            alpha=slipf if i<2 else slipr
            lateral=-hold*math.sin(SHAPE*math.atan(STIFF[i>1]*alpha))
            want=-stop*BIAS/2 if i<2 else (push-stop*(1-BIAS))/2
            # ABS and traction control keep cornering force first when the driver asks for power.
            room=hold*math.sqrt(max(.04,1-(lateral/max(hold,1.))**2)) if want>0 else .93*hold
            fx=clip(want,-(.90 if i<2 else .78)*hold,room)
            if fx<0:lateral*=math.sqrt(max(.05,1-(fx/max(hold,1.))**2))
            if i<2:
                fx,lateral=fx*math.cos(delta)-lateral*math.sin(delta),lateral*math.cos(delta)+fx*math.sin(delta)
            force+=fx;turn+=lateral
            spin+=lateral*(FRONT if i<2 else -REAR)+fx*(half if i%2==0 else -half)
            # Sliding power warms the tyre; air and road cool it.
            slide=abs(lateral*math.sin(alpha))*v+.012*abs(fx)*v
            t=self.temps[i]
            heat.append(t+((slide*.00042 if slide<9000 else 3.78+(slide-9000)*.0001)+.055*v-(t-38)*(.022+.0007*v))*dt)
        self.temps=tuple(heat)
        self.slip=slipr
        drag=(DRAG*(1+.5*nose)+.9*off*loads[0]/3224.)*v*v
        self.ay=turn/MASS
        self.ax=(force-drag)/MASS-(ROLLING+.05*off)*G*min(1.,v)
        if v>4:
            self.side+=(self.ay-v*self.rate)*dt
            self.rate+=spin/INERTIA*dt
        else:
            self.rate=v*math.tan(delta)/WHEELBASE;self.side=REAR*self.rate
        self.side=clip(self.side,-30,30)
        self.v=clip(v+(self.ax-G*slope/math.sqrt(1+slope*slope)+self.side*self.rate)*dt,0,95)
        progress=(self.v*c-self.side*s)/max(.5,1-self.y*curve)
        self.s+=progress*dt
        self.y+=(self.v*s+self.side*c)*dt
        self.yaw=clip(self.yaw+(self.rate-curve*progress)*dt,-1.5,1.5)

    def hit(self,closing,zones):
        """Crush the struck corners. Energy grows with the square of the closing speed."""
        self.impact=max(self.impact,closing)
        harm=clip(((closing-1.2)/FATAL)**2 if closing>1.2 else 0.,0,1)
        self.body=tuple(min(1.,b+harm*(1. if i in zones else .15)) for i,b in enumerate(self.body))
        self.suspension=min(1.,self.suspension+harm*.8)
        # The engine sits behind the driver, and the radiators sit in the nose.
        self.engine=min(1.,self.engine+harm*(.7 if RL in zones or RR in zones else .45))
        if closing>=FATAL or self.suspension>=.85:self.wrecked=True

    def rail(self,curve):
        """Guard-rail contact. Returns the closing speed, or zero."""
        reach=LENGTH_CAR/2*abs(math.sin(self.yaw))+WIDTH_CAR/2*math.cos(self.yaw)
        if abs(self.y)+reach<=RAIL:return 0.
        out=math.copysign(1,self.y)
        c,s=math.cos(self.yaw),math.sin(self.yaw)
        along=self.v*c-self.side*s;across=self.v*s+self.side*c
        self.y=out*(RAIL-reach)
        closing=across*out
        if closing<=0:return 0.
        # Steel yields: little rebound, plus friction along the rail.
        across=-.22*across
        along=max(0.,along-.38*closing*1.22)
        ahead=(self.yaw*out)>0
        self.yaw*=.35
        self.rate=curve*along-out*.02*closing
        c,s=math.cos(self.yaw),math.sin(self.yaw)
        self.v=max(0.,along*c+across*s);self.side=across*c-along*s
        right=out>0
        self.hit(closing,((FR if right else FL),) if ahead else ((RR if right else RL),))
        return closing

def collide(a,b):
    """Equal-mass impact between two cars on the road. Returns the closing speed, or zero."""
    ds,dy=b.s-a.s,b.y-a.y
    over_s,over_y=LENGTH_CAR-abs(ds),WIDTH_CAR-abs(dy)
    if over_s<=0 or over_y<=0:return 0.
    velocity=[]
    for c in (a,b):
        k,s=math.cos(c.yaw),math.sin(c.yaw)
        velocity.append([c.v*k-c.side*s,c.v*s+c.side*k])
    end=over_s<over_y*1.6
    axis=0 if end else 1
    sign=math.copysign(1,ds if end else dy)
    closing=(velocity[0][axis]-velocity[1][axis])*sign
    if end:a.s-=sign*over_s/2;b.s+=sign*over_s/2
    else:a.y-=sign*over_y/2;b.y+=sign*over_y/2
    if closing<=0:return 0.
    swap=closing*(1+.18)/2*sign
    velocity[0][axis]-=swap;velocity[1][axis]+=swap
    for c,(along,across),kick in ((a,velocity[0],1),(b,velocity[1],-1)):
        k,s=math.cos(c.yaw),math.sin(c.yaw)
        c.v=max(0.,along*k+across*s);c.side=across*k-along*s
        if end:c.rate+=kick*clip(dy,-1,1)*closing*.05
    if end:
        lead,chase=(b,a) if ds>0 else (a,b)
        chase.hit(closing*.62,(FL,FR));lead.hit(closing*.62,(RL,RR))
    else:
        right,left=(b,a) if dy>0 else (a,b)
        left.hit(closing*.8,(FR,RR));right.hit(closing*.8,(FL,RL))
    return closing

def steer_for(car,curve,ahead,target):
    """Path tracking: curvature ahead plus lateral and heading feedback, limited to available grip."""
    v=max(car.v,4.)
    want=ahead/(1-clip(car.y*ahead,-.4,.4))
    drift=car.yaw+car.side/v
    side=clip(1.5*(target-car.y)-2.4*v*math.sin(drift),-4.5,4.5)
    limit=lateral_limit(v)
    accel=clip(v*v*want+side,-limit,limit)
    k=accel/(v*v)
    # Countersteer once the rear slides further than the corner needs.
    beta=car.side/v-REAR*k
    slide=beta-clip(beta,-.05,.05)
    return clip(WHEELBASE*k+.0022*accel-.11*(car.rate-v*k)+1.1*slide,-.5,.5)
