"""Authoritative local race rooms. No browser can submit a position or elapsed time."""
import math, secrets, time, threading
from circuit import LENGTH, bend, index, section, np
from long_memory import Journal

LAPS=2
MODES={'Balanced':(82,.9),'Push':(90,1.),'Save fuel':(68,.73),'Slow down':(47,.60),'Protect tyres':(71,.78)}
COLORS=['#cefa49','#fd6253','#51b8ff','#ffbd42','#ae8aff','#3ae7b2','#fe84cf','#f0f3f6','#1cd4f0','#fb9225']
def clip(v,a,b):return min(max(v,a),b)
def secret():return secrets.token_hex(20)
# Brake envelope in m/s, including an approach to the next bend.
limit=np.sqrt(19.0/np.maximum(abs(bend),.0001)).clip(18,92)
for _ in range(95):
    limit=np.minimum(limit,np.sqrt(np.roll(limit,-1)**2+2*14*4))
limit=limit.tolist()

class Car:
    def __init__(self,name,slot,owner=None,external=False):
        self.name,self.owner,self.external=name,owner,external
        self.id=secret()[:10]
        self.key=secret()
        self.color=COLORS[slot%len(COLORS)]
        self.skill=.85+.025*(slot%6) if not owner else 1.
        self.last=0 if owner else math.inf
        self.camera=''
        self.messages=[]
        self.events=[]
        self.caution=set()
        self.slot=slot
        self.reset()
    def reset(self):
        self.s=115.-self.slot*10
        self.y=1.65*(-1)**self.slot
        self.yaw=self.steering=self.gas=self.brake=self.turn=self.line=0.
        self.v=41.
        self.mode='Balanced'
        self.temp,self.life,self.fuel,self.stress=82.,100.,39.,22.
        self.use,self.loss=17.,31.
        self.finish=None
        self.lapstart=0.
        self.best=None
        self.incidents=0
        self.cool=-10
        self.pause=False
        self.note=''
        self.pace=1.
        self.direct=None
        self.events.clear()
        self.messages.clear()
    def public(self):
        return dict(id=self.id,name=self.name,s=self.s,y=self.y,v=self.v,color=self.color,brake=self.brake,
                    human=bool(self.owner),finish=self.finish,incidents=self.incidents)
    def data(self):
        return dict(self.public(),yaw=self.yaw,steering=self.steering,gas=self.gas,mode=self.mode,
                    fuel=self.fuel,life=self.life,temp=self.temp,stress=self.stress,turn=self.turn,
                    lapStart=self.lapstart,best=self.best,usage=self.use,wear=self.loss,section=section(self.s),
                    memory=sorted(self.caution),line=self.line,external=self.external,note=self.note)

class Room:
    def __init__(self,solo,journal):
        self.code=secrets.token_hex(3).upper()
        self.solo,self.journal=solo,journal
        self.cars=[]
        self.run='waiting'
        self.last=time.monotonic()
        self.t=0.
        self.race=secret()[:12]
    def log(self,a,kind,text):
        if a.owner:
            self.journal.add(a.owner,self.race,kind,section(a.s),text)
    def join(self,name,owner,external):
        if self.run!='waiting' or len(self.cars)>=8:
            raise ValueError('Grid closed. Create a new room.')
        a=Car(name,len(self.cars)+2,owner,external)
        a.caution=self.journal.caution(owner)
        self.cars.append(a)
        return a
    def start(self):
        if self.run!='waiting':raise ValueError('Race already started')
        self.cars.extend(Car(name,i) for i,name in [(0,'Ember'),(1,'Ion'),(len(self.cars)+2,'Vega'),(len(self.cars)+3,'Atlas'),(len(self.cars)+4,'Sora')])
        self.run='racing'
        self.last=time.monotonic()
        for a in self.cars:self.log(a,'start',a.name+' · '+self.code)
    def order(self):
        def rank(a):
            if a.finish is None:return (1,-a.s)
            return (0,a.finish) if a.s>=LAPS*LENGTH else (2,-a.s)
        return sorted(self.cars,key=rank)
    def incident(self,a,what):
        if self.t-a.cool<3:return
        a.incidents+=1
        a.cool=self.t
        a.stress=min(100,a.stress+21)
        a.v*=.78
        a.life=max(0,a.life-1.1)
        a.note=what+' · '+section(a.s)
        a.events.append(a.note)
        self.log(a,'incident',a.note+' at '+str(round(a.v*3.6/.78))+' km/h')
    def tick(self,now):
        elapsed=clip(now-self.last,0,.75)
        self.last=now
        if self.run!='racing':return
        if self.solo and (self.cars[0].pause or now-self.cars[0].last>3):return
        while elapsed>1e-7:
            dt=min(.025,elapsed)
            self.t+=dt
            for a in self.cars:
                if a.finish is None:self.step(a,dt,now)
            elapsed-=dt
        if all(a.finish is not None for a in self.cars if a.owner):self.run='finished'
    def step(self,a,dt,now):
        i=index(a.s)
        k=float(bend[i])
        top,effort=MODES[a.mode]
        grip=clip(1.04-.0025*abs(a.temp-92)-.002*(100-a.life),.64,1.04)
        safe=limit[i]*math.sqrt(grip*effort)
        predicted=abs(a.turn)
        goal=min(top,safe,math.sqrt(26*effort/max(.001,predicted)))*a.skill*a.pace
        if a.caution and section(a.s) in a.caution:goal*=.93
        if now-a.last>3 or a.fuel<=0 or a.life<=0:goal=0.
        target=a.line if a.external else clip(-.9*math.tanh(90*k)+a.turn*140,-2.7,2.7)
        near=min((b for b in self.cars if b is not a and b.finish is None and 0<b.s-a.s<60),
                 key=lambda b:b.s,default=None)
        if near:
            gap=near.s-a.s
            if not a.external and gap<42 and a.mode!='Slow down':
                target=-2.5 if near.y>=0 else 2.5
            if abs(a.y-near.y)<2.15 and gap<17:
                goal=min(goal,max(0,near.v+(gap-9)*1.6))
        # Lateral tyre force is shared between following the arc and changing lanes.
        side=clip(5*(target-a.y)-3.8*a.v*math.sin(a.yaw),-7,7)
        maxg=(16+.0028*a.v*a.v)*grip
        manual=a.direct if now-a.last<1 else None
        if a.direct is not None and manual is None:goal=0.
        demand=a.v*a.v*math.tan(manual[0])/2.9 if manual else a.v*a.v*k+side
        lateral=clip(demand,-maxg,maxg)
        a.steering=math.atan(2.9*lateral/max(16,a.v*a.v))
        a.gas=clip((goal-a.v)*.24+.18,0,effort) if goal>0 else 0
        a.brake=clip((a.v-goal)*.16,0,1)
        if manual:
            a.gas,a.brake=manual[1:]
        accel=min(11,530/max(25,a.v))*a.gas-18*a.brake-.00084*a.v*a.v-.22
        a.v=clip(a.v+accel*dt,0,93)
        a.yaw=clip(a.yaw+(lateral/max(a.v,3)-k*a.v)*dt,-.32,.32)
        a.y+=a.v*math.sin(a.yaw)*dt
        if abs(a.y)>5.05:
            self.incident(a,'Off track')
            a.y=math.copysign(4.95,a.y)
            a.yaw=-math.copysign(.055,a.y)
        if near and gap<4.5 and abs(a.y-near.y)<1.95:
            self.incident(a,'Contact with '+near.name)
            a.s=near.s-4.6
            a.v=min(a.v,near.v)
        before=math.floor(a.s/LENGTH)
        a.s+=a.v*math.cos(a.yaw)*dt
        work=(lateral/maxg)**2+.68*a.brake+.26*a.gas
        burn=.002+.052*a.gas+.016*(a.v/65)**2
        wear=.014+.123*work+.006*max(0,a.temp-112)
        a.fuel=max(0,a.fuel-dt*burn)
        a.life=max(0,a.life-dt*wear)
        a.temp+=(69+51*work-a.temp)*dt*.15
        a.stress=clip(a.stress+(13+65*work+8*a.gas+(10 if near else 0)-a.stress)*dt*.36,0,100)
        a.use+=(burn*LENGTH/max(15,a.v)-a.use)*dt/46
        a.loss+=(wear*LENGTH/max(15,a.v)-a.loss)*dt/46
        if math.floor(a.s/LENGTH)>max(0,before):
            a.best=min(a.best or math.inf,self.t-a.lapstart)
            a.lapstart=self.t
        if a.s>=LAPS*LENGTH or a.fuel<=0 or a.life<=0:
            a.finish=self.t
            a.note='Chequered flag' if a.s>=LAPS*LENGTH else 'Retired'
            self.log(a,'result',f'{a.note} · {self.t:.1f}s · {a.incidents} incidents · {a.mode}')
    def snapshot(self,a):
        return dict(room=self.code,solo=self.solo,host=self.cars[0] is a,race=self.race,state=self.run,
                    clock=self.t,laps=LAPS,car=a.data(),grid=[b.public() for b in self.order()],
                    paused=a.pause,connected=time.monotonic()-a.last<3)

class Arena:
    def __init__(self,journal=None):
        self.lock=threading.RLock()
        self.journal=journal or Journal()
        self.rooms={}
        self.access={}
    def request(self,d):
        with self.lock:
            op=d['op']
            now=time.monotonic()
            if op in ('practice','host','join'):
                if op=='join':
                    room=self.rooms.get(str(d['code']).strip().upper())
                    if not room:raise ValueError('Room does not exist')
                else:
                    for code,stale in list(self.rooms.items()):
                        if now-stale.last>3600:
                            self.rooms.pop(code)
                            self.access={k:v for k,v in self.access.items() if v[0] is not stale}
                    room=Room(op=='practice',self.journal)
                    self.rooms[room.code]=room
                owner=d.get('owner') or secret()
                if not isinstance(owner,str) or len(owner)!=40 or not owner.isalnum():raise ValueError('Invalid profile')
                name=str(d.get('name','Nova')).strip()[:18] or 'Nova'
                a=room.join(name,owner,bool(d.get('external')))
                manager=secret()
                self.access[manager]=(room,a,False)
                self.access[a.key]=(room,a,True)
                if room.solo:room.start()
                return dict(room.snapshot(a),owner=owner,manager=manager,agent=a.key if a.external else '')
            room,a,agent=self.session(d)
            room.tick(now)
            if agent:
                if not a.external:raise ValueError('Local model has control')
                if op=='action':
                    vals=[float(d.get(k,v)) for k,v in [('line',a.line),('pace',a.pace)]]
                    if not all(math.isfinite(x) for x in vals):raise ValueError('Invalid controls')
                    mode=d.get('mode',a.mode)
                    if mode not in MODES:raise ValueError('Invalid mode')
                    if 'controls' in d:
                        controls=d['controls']
                        values=tuple(float(controls[k]) for k in ('steer','throttle','brake'))
                        if not all(math.isfinite(x) for x in values):raise ValueError('Invalid direct controls')
                        a.direct=(clip(values[0],-.35,.35),clip(values[1],0,1),clip(values[2],0,1))
                    else:
                        a.direct=None
                    a.mode=mode
                    a.line=clip(vals[0],-4,4)
                    a.pace=clip(vals[1],0,1.08)
                    a.last=now
                    if d.get('reply'):
                        msg=str(d['reply'])[:450]
                        a.events.append(msg)
                        room.log(a,'driver',msg)
                elif op!='observe':raise ValueError('Agent access only')
                return dict(room.snapshot(a),image=a.camera,messages=a.messages[-30:],memory=self.journal.read(a.owner,12))
            if op=='start':
                if room.cars[0] is not a:raise ValueError('Host only')
                room.start()
            elif op=='pause':
                if not room.solo:raise ValueError('Shared races cannot pause')
                a.pause=not a.pause
            elif op=='frame':
                if not a.external:raise ValueError('Built-in driver')
                a.camera=str(d['image'])[:200000]
            elif op=='message':
                msg=str(d['message'])[:320]
                a.messages.append(dict(seq=len(a.messages)+1,text=msg))
                room.log(a,'manager',msg)
            elif op=='history':
                return dict(history=self.journal.read(a.owner,100,max(0,int(d.get('offset',0)))))
            elif op=='leave':
                if a.finish is None:
                    room.log(a,'result',f'Left at {room.t:.1f}s with {a.incidents} incidents')
                    a.finish=room.t
                if room.run=='waiting':room.cars.remove(a)
                elif room.run=='racing' and all(x.finish is not None for x in room.cars if x.owner):room.run='finished'
                self.access.pop(a.key,None)
                self.access.pop(d['key'],None)
                if not any(t[0] is room for t in self.access.values()):self.rooms.pop(room.code,None)
                return {}
            elif op!='state':raise ValueError('Unknown operation')
            res=dict(room.snapshot(a),events=a.events[:])
            a.events.clear()
            return res
    def session(self,d):
        if d.get('key') not in self.access:raise ValueError('Session unavailable')
        return self.access[d['key']]
