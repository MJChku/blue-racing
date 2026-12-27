"""The wind tunnel: the car as it stands in the garage, held over a moving belt and blown at.

Every force comes from the engine that drives the races (engine/tunnel.cpp holds the car and reads Car::aero), so both use the
same laws. The belt is flat; what a real road does to the ground effect is in engine/NOTES.md. Screws work loose and panels leave by the same rules as in a race. The work is done on a copy of the car.
`flow` computes the air around the drawn shape on a coarse grid (physics/lattice.cpp). It is for looking at, and no force is taken from it.
Reads JSON and answers with JSON. garage.py runs it in a process of its own.
"""
import base64,gzip,json,math,sys
import numpy as np
from engine import World,JOINTS,air_flow
from assembly import Assembly,CLAMP,JOINED,PARTS,SCREWS
AIR=1.2                                   # kg/m3, as in Car::aero
FASTEST,MOST_YAW=350.,20.                 # km/h and degrees
HEIGHTS=(15.,120.)                        # mm, the reach of the blocks
TICK,RAMP,SETTLE,READ=.1,20.,1.5,.3       # s between two looks at the screws, m/s gained per second, s until the springs rest, s of reading
SURFACES=[('Body',(0,)),('Splitter',(1,)),('Dive planes',(2,3)),('Front vents',(4,)),('Floor',(5,)),('Diffuser',(6,)),('Rear wing',(7,)),('Gurney flap',(8,)),('Side skirts',(9,10)),('Nose',(11,)),('Tail',(12,)),('Doors',(13,14)),('Mirrors',(15,))]
SWEEPS=dict(speed=(80,120,160,200,240,280,320),yaw=(0,2.5,5,7.5,10,12.5,15),height=(20,30,40,50,60,70,80,90))
SHAFT=JOINTS['shaft']

class Stand:
    """A car on the balance."""
    def __init__(self,car):
        self.car=Assembly(car);self.spec=self.car.spec();self.span=self.spec['wheel_pos'][2]-self.spec['wheel_pos'][8]
        joints=self.car.installed_joints();weak=self.car.unsupported(self.spec,joints)
        if weak:raise ValueError('The car cannot stand in the tunnel. '+'. '.join(p['text'] for p in weak[:3]))
        self.world=World()
        try:self.i=self.world.car_add(self.spec)
        except ValueError as e:raise ValueError(f'The car cannot stand in the tunnel: {e}') from None
        self.state={}
        for j,x in joints.items():self.state[j]=x;self.world.car_joint(self.i,j,x)
        for k in range(4):self.world.car_joint(self.i,('shaft',k),[0.]*4)        # the belt turns the wheels, not the engine
        self.world.car_joint_feedback(self.i)
        self.speed=0.;self.gone=[];self.on=[any(self.car.on[p] for p,_ in JOINED.get(f'aero.{q}',())) for q in range(16)]      # what the owner fitted, held or not
        self.still=self.blow(0.,1.)
    def copy(self):
        o=object.__new__(Stand);o.__dict__.update(self.__dict__,world=self.world.world_copy(),car=Assembly(self.car.save()),state=dict(self.state),gone=list(self.gone));return o
    def blow(self,end,seconds,yaw=0.,heights=None):
        """Bring the air to `end` m/s in this time. The screws are looked after every TICK, as in a race. Returns the last reading."""
        n=max(1,round(seconds/TICK));start=self.speed;turn=math.radians(yaw)
        for k in range(n):
            a,b=(start+(end-start)*q/n for q in (k,k+1))
            r=self.world.car_tunnel(self.i,a*math.cos(turn),seconds/n,end=b*math.cos(turn),side=b*math.sin(turn),heights=heights)
            loads=self.world.car_joint_feedback(self.i);loads[SHAFT]=0.
            on=[x>.5 for x in r['panel_on']]
            for name,l in SURFACES:
                lost=[q for q in l if self.on[q] and not on[q]]
                if lost:self.gone.append(dict(name=name,kmh=round(b*3.6),parts=sorted({p for q in lost for p,_ in JOINED[f'aero.{q}'] if self.car.on[p]})))
            self.on=[x and y for x,y in zip(self.on,on)]
            for j,x in self.car.wear(loads,seconds/n).items():
                x=self.car.installed_joint(j,x)
                if x!=self.state.get(j):self.state[j]=x;self.world.car_joint(self.i,j,x)
        self.speed=end;return r
    def measure(self,speed,yaw=0.,heights=None):
        """Bring the air to this speed, wait until the car rests, and read the balance."""
        if abs(speed-self.speed)>.01:self.blow(speed,max(.5,abs(speed-self.speed)/RAMP),yaw,heights)
        self.blow(speed,.3 if heights else SETTLE,yaw,heights);return self.report(self.blow(speed,READ,yaw,heights),speed,yaw,heights)
    def report(self,r,speed,yaw,heights):
        q=.5*AIR*speed*speed;f=r['force'];front,rear=r['axle_downforce'];down=front+rear;panel=np.reshape(r['panel_force'],(16,3));n=lambda x,d=1:round(float(x),d)+0.;place=np.reshape(self.spec['aero_pos'],(16,3));z=place[:,2];middle=self.spec['wheel_pos'][8]+self.span/2;share=(z-middle)/self.span+.5;parts=[]
        for name,l in SURFACES:
            l=[k for k in l if r['panel_on'][k]>.5 and np.abs(panel[k]).max()>.5]
            if l:parts.append(dict(name=name,drag=n(-panel[l,2].sum()),front=n(-(panel[l,1]*share[l]).sum()),rear=n(-(panel[l,1]*(1-share[l])).sum()),side=n(panel[l,0].sum())))
        out=dict(speed_kmh=n(speed*3.6),yaw_deg=n(yaw),blocks=bool(heights),drag=n(-f[2]),downforce=n(down),front=n(front),rear=n(rear),side=n(f[0]),yaw_moment=n((panel[:,0]*(z-middle)-panel[:,2]*place[:,0])@np.array(r['panel_on'])),
            balance=n(front/down,4) if abs(down)>1 else None,cda=n(-f[2]/q,4) if q else None,cla=n(down/q,4) if q else None,ratio=n(-down/f[2],3) if f[2]<-1 else None,parts=parts,
            ride=[n(x*1e3) for x in r['ride_height']],standing=[n(x*1e3) for x in self.still['ride_height']],pitch_deg=n(math.degrees(r['pitch']),3),roll_deg=n(math.degrees(r['roll']),3),touches=r['floor_touch']>0)
        if not heights:out.update(wheel_load=[n(x,0) for x in r['wheel_load']],wheel_standing=[n(x,0) for x in self.still['wheel_load']],bump_stops=max(r['stop_load'])>50)
        return out
    def loosened(self,begin):
        """Screws that lost clamp since `begin`, the car as it came in."""
        was=begin.screws;out=[(v[1]/was[i][1],i) for i,v in self.car.screws.items() if was[i][1]>0 and v[1]<.98*was[i][1] and self.car.on[SCREWS[i]['part']]]
        return [dict(id=i,clamp_left=round(x,2)) for x,i in sorted(out)][:20]
def number(d,k,low,high,default,what):
    x=d.get(k);x=default if x is None else x
    if isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or not low<=x<=high:raise ValueError(f'{what} goes from {low:g} to {high:g}')
    return float(x)
def wishes(d):
    """What to measure, checked: speed in km/h, yaw in degrees, height in mm or None for the car on its springs, and a list of sweeps."""
    sweep=d.get('sweep') or [];sweep=[sweep] if isinstance(sweep,str) else sweep
    if sweep==['all']:sweep=list(SWEEPS)
    if not isinstance(sweep,list) or any(x not in SWEEPS for x in sweep):raise ValueError('sweep is speed, yaw, height or all')
    return dict(speed=number(d,'speed',30.,FASTEST,250.,'The speed in km/h'),yaw=number(d,'yaw',-MOST_YAW,MOST_YAW,0.,'The yaw angle in degrees'),
        height=None if d.get('height') is None else number(d,'height',*HEIGHTS,None,'The ride height in mm'),sweep=list(dict.fromkeys(sweep)))
def rows(name,stand,speed,yaw,heights):
    """One sweep, on a copy of the car as it stood before the air was turned on. Yaw goes to the side that was asked for."""
    s=stand.copy();out=[];gone=0
    for x in SWEEPS[name]:
        if name=='speed':r=s.measure(x/3.6,yaw,heights)
        elif name=='yaw':r=s.measure(speed,math.copysign(x,yaw),heights)
        else:r=s.measure(speed,yaw,at(stand,x))
        out.append(dict(at=x,**{k:r[k] for k in ('drag','downforce','front','rear','balance','side','yaw_moment','ride','touches')},**({'lost':[g['name'] for g in s.gone[gone:]]} if len(s.gone)>gone else {})));gone=len(s.gone)
    return out
def at(stand,front):
    """Blocks for this ride height in front, with the rake that the car has when it stands."""
    f,r=stand.still['ride_height'];return (front/1e3,max(.005,front/1e3+r-f))
def balance(car,**wish):
    """The car on the balance at one speed, yaw and height, and the sweeps that were asked for."""
    w=wishes(wish);speed=w['speed']/3.6;stand=Stand(car);begin=Assembly(car);heights=None if w['height'] is None else at(stand,w['height']);fresh=stand.copy()
    out=stand.measure(speed,w['yaw'],heights);out.update(height_mm=w['height'],lost=stand.gone,loosened=stand.loosened(begin),sweeps={n:rows(n,fresh,speed,w['yaw'],heights) for n in w['sweep']})
    out['summary']=f"Wind tunnel, {w['speed']:.0f} km/h: drag {out['drag']:,.0f} N, downforce {out['downforce']:,.0f} N"+(f", {out['balance']:.0%} in front" if out['balance'] is not None else '')+(f". Came off: {', '.join(x['name'].lower() for x in out['lost'])}" if out['lost'] else '')
    return out
GRID=(120,64,220);STEPS=(900,250,450)               # largest grid, and steps on the coarse grid, before reading and while reading
SCALES=(50.,40.,200.)                      # of velocity, pressure and swing in the bytes of the answer
def flow(size,solid,wheels,yaw=0.,cell=.06,**_):
    """The air around a shape that the page sends as cells: 0 air, 1 body, 2 to 5 the wheels."""
    if not isinstance(size,list) or len(size)!=3 or any(not isinstance(n,int) or n%2 or not 16<=n<=m for n,m in zip(size,GRID)):raise ValueError('The grid does not fit the tunnel')
    x,y,z=size;yaw=number(dict(yaw=yaw),'yaw',-MOST_YAW,MOST_YAW,0.,'The yaw angle in degrees');cell=number(dict(cell=cell),'cell',.02,.2,.06,'The cell in m')
    if not isinstance(wheels,list) or len(wheels)>4 or any(not isinstance(w,list) or len(w)!=4 or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not -9<v<999 for v in w) or w[3]<1 for w in wheels):raise ValueError('The wheels do not fit the tunnel')
    try:
        raw=gzip.decompress(base64.b64decode(solid,validate=True)) if len(solid)<450000 else b''
        shape=np.frombuffer(raw,np.uint8)
    except (ValueError,TypeError,OSError,EOFError):raise ValueError('The shape cannot be read') from None
    if len(shape)!=x*y*z or shape.max(initial=0)>1+len(wheels):raise ValueError('The shape does not fit the grid')
    r=air_flow(shape.reshape(y,x,z),wheels,math.radians(yaw),STEPS)
    if r is None:raise ValueError('The air did not settle around this shape')
    a,force=r;pack=lambda v,k:np.clip(np.rint(v*k),-127,127).astype(np.int8)
    data=np.concatenate([pack(a[:3],SCALES[0]),pack(a[3:4],SCALES[1]),pack(a[4:],SCALES[2])])
    total=force.sum(0)*cell*cell
    return dict(size=size,scales=SCALES,cda=round(-float(total[2]),3),cla=round(-float(total[1]),3),data=base64.b64encode(gzip.compress(data.tobytes(),3)).decode())
if __name__=='__main__':
    real,sys.stdout=sys.stdout,sys.stderr;d=json.load(sys.stdin)
    try:out=flow(**d) if 'solid' in d else balance(d.pop('car'),**d)
    except ValueError as e:out=dict(refused=str(e))
    real.write(json.dumps(out));real.flush()
