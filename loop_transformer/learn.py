"""What the game explains: the parts of the car, small experiments, two short courses, your own car, and a look back after a drive.

The words stand in learn/<language>/*.json and the numbers do not: a text asks for them by name, `{pressure_front:.2f} bar`, and `numbers` reads
them from the car as it stands in the garage. An experiment changes one thing on a copy of the car and runs both cases in the engine that
drives the races. The look back uses only what was recorded on the road. Nothing here speaks while somebody drives.
Reads {trial, car, choice} as JSON and answers with JSON when it is started as a program; garage.py does that in a process of its own.
"""
import json,math,os,random,re,subprocess,sys,tempfile,threading,traceback
from collections import deque
from functools import lru_cache
from pathlib import Path
import numpy as np
from assembly import Assembly,CLAMP,CORNERS,PARTS,SCREWS,TOOLS,USERS
from circuit import LENGTH,STEP,index,section
from damage import kind_of
from engine import World
from internals import BORE,PUMP,RELIEF,ROD,THROW
import again,compare,moment
HERE=Path(__file__).resolve().parent/'learn'
DEPTHS=('short','how','physics')              # one text that goes deeper on demand
FIELDS=('wears','worn','loose','missing','check','own','race')      # also `game`, where the simulation is simpler than the real thing
G=9.80665

# ---------- the words ----------
def languages():return sorted(p.name for p in HERE.iterdir() if (p/'words.json').is_file())
def over(base,new):
    """`new` on top of `base`, so that a translation may be unfinished."""
    if not isinstance(base,dict) or not isinstance(new,dict):return new
    return {**base,**{k:over(base[k],v) if k in base else v for k,v in new.items()}}
@lru_cache(64)
def words(name,lang='en'):
    """One file of words. What a language lacks comes in English."""
    if lang not in languages():lang='en'
    read=lambda l:json.loads((HERE/l/(name+'.json')).read_text(encoding='utf-8')) if (HERE/l/(name+'.json')).is_file() else {}
    return read('en') if lang=='en' else over(read('en'),read(lang))
@lru_cache(1)
def plan():
    """What belongs together, whatever the language: which kinds of parts share a text, its sources, and the experiment that shows it."""
    return json.loads((HERE/'index.json').read_text(encoding='utf-8'))
def entry(part):
    """The text for a part id or a kind of part, or None as long as nobody has written it."""
    kind=kind_of(part);return next((k for k,v in plan()['parts'].items() if kind in v['kinds']),None)
class Asked(dict):
    def __missing__(self,k):raise ValueError(f'No number called {k}')
def fill(text,n):
    """Put the numbers in. Other braces do not occur in the texts."""
    return re.sub(r'(?<=\d) (?=(?:%|s|m|km|km/h|mm|bar|°C)(?![\w/]))','\u00a0',text.format_map(Asked(n))) if isinstance(text,str) else [fill(t,n) for t in text] if isinstance(text,list) else text

# ---------- the numbers ----------
def numbers(car,part=None):
    """Everything a text may ask for, from the car itself: its specification for the engine, its sheet and its catalogue."""
    s={k:np.ravel(np.asarray(v,float)) for k,v in car.spec().items()};f=lambda k,i=0:float(s[k][i]);sheet=car.inspect()['sheet'];mass=float(sheet['total_mass']);v100=100/3.6;air=lambda v:.6*v*v
    line=[f('pedal_force')*f('pedal_ratio')*x/f('master_area',a) for a,x in enumerate((f('balance_bar'),1-f('balance_bar')))];grip=max(s['pad_mu'][:5]);turn=2*grip*line[0]*2*f('piston_area')*f('pad_radius')
    load=[float(x)*G for x in sheet['corner_weight']];stroke,bore,rod=2*THROW,BORE,ROD;top=f('limiter');w=top*math.pi/30;heat=.5*mass*v100**2;n=int(f('gears'));down=sum(sheet['downforce_250'])
    out=dict(mass=mass,front_share=100*sheet['front_share'],rear_share=100-100*sheet['front_share'],height=1000*sheet['cg'][1],power=sheet['power_kw'],torque_most=sheet['torque_nm'],
        energy_50=heat/4000,energy_100=heat/1000,energy_200=heat/250,
        pedal=f('pedal_force'),lever=f('pedal_ratio'),bore_front=2000*math.sqrt(f('master_area')/math.pi),line_front=line[0]/1e5,line_rear=line[1]/1e5,brake_front=100*sheet['brake_front'],brake_turn=turn,
        pad_cold=f('pad_mu'),pad_best=grip,pad_hot=f('pad_mu',4),pad_mm=1000*f('pad_depth'),pad_push=line[0]*2*f('piston_area')/2000,disc_mass=f('disc_mass'),disc_rise=heat*sheet['brake_front']/2/(f('disc_mass')*f('disc_specific_heat')),disc_radius=1000*f('pad_radius'),abs_slip=100*f('abs_slip'),
        pressure_front=f('tyre_pressure')/1e5,pressure_rear=f('tyre_pressure',2)/1e5,load_front=load[0],load_rear=load[2],patch_front=1e4*load[0]/f('tyre_pressure'),patch_rear=1e4*load[2]/f('tyre_pressure',2),tyre_best=f('tyre_temp_best'),tyre_radius=1000*f('tyre_radius'),spin_100=v100/f('tyre_radius')*30/math.pi,
        unsprung=f('wheel_mass')+f('upright_mass'),spring=f('spring_rate')/1000,spring_rear=f('spring_rate',2)/1000,wheel_rate=sheet['wheel_rate'][0]/1000,hop=sheet['frequency'][0],damper_bump=f('damper_bump',3),damper_rebound=f('damper_rebound',3),stop_rate=f('stop_rate')/1000,stop_gap=1000*f('stop_gap'),motion=sheet['motion_ratio'][0],
        arb_front=f('arb_rate')/1000,arb_rear=f('arb_rate',1)/1000,roll_share=100*sheet['roll_share'],camber_front=sheet['camber'][0],camber_rear=sheet['camber'][2],toe_front=sheet['toe'][0],toe_rear=sheet['toe'][2],track=sheet['track'][0],caster=sheet['caster'][0],
        steer_ratio=f('steer_ratio'),rack_most=1000*f('rack_max'),assist=f('steer_assist'),
        limiter=top,idle=f('idle'),piston_speed=2*stroke*top/60,piston_g=stroke/2*w*w*(1+stroke/2/rod)/G,sparks=top/120,crank_hz=top/60,litres=math.pi/4*bore*bore*stroke*1000*sum(kind_of(i)=='piston' for i in PARTS),boost=f('boost_ref')/1e5,boost_ratio=1+f('boost_ref')/101325,oil_bar=float(sheet['oil_pressure'][-1]),oil_litres=float(car.set['oil_level']),valve_hit=float(max(s['valve_hit_rpm'])),crank_inertia=f('crank_inertia'),
        ratio_1=f('ratio',1),ratio_top=f('ratio',n),final=f('final'),wheel_1=sheet['torque_nm']*f('ratio',1)*f('final')*f('drive_efficiency'),wheel_top=sheet['torque_nm']*f('ratio',n)*f('final')*f('drive_efficiency'),speed_1=sheet['gear_speed'][0],speed_top=sheet['gear_speed'][n-1],clutch=f('clutch_torque'),clutch_spare=f('clutch_torque')/sheet['torque_nm'],loss=100*(1-f('drive_efficiency')),shaft=f('shaft_strength'),diff_power=100*f('diff_power'),diff_coast=100*f('diff_coast'),
        coolant=f('coolant_mass')/1.05,drag_100=float(sheet['drag_area'])*air(v100),drag_200=float(sheet['drag_area'])*air(2*v100),down_250=down,down_125=down/4,down_kg=down/G,wing_100=air(v100)*sheet['wing_area'],wing_200=air(2*v100)*sheet['wing_area'],driver=f('driver_mass'))
    belt=out['driver']*(50/3.6)**2/2/.5;out.update(belt_50=belt/1000,belt_50_t=belt/G/1000,gas_kn=1e7*math.pi/4*bore*bore/1000,bore_mm=1000*bore,bore_grows=.024*bore*90,battery=sheet['battery_minutes'],rod_kn=out['pedal']*out['lever']/1000,piston_100=out['piston_g']/10,wheel_half=out['wheel_1']/2,diff_way=100*out['track']/(50-out['track']/2))
    out.update(inside(car,s,out))
    if part in PARTS:
        p=PARTS[part];own=[SCREWS[i] for i in p['fasteners']];main=max(own,key=lambda x:x['torque'],default=None);v=next((v for v in p['variants'] if v['id']==car.variant[part]),{})
        out.update(part_mass=float(v.get('mass',p['mass'])),screws=len(own),**(dict(bolt=main['torque'],bolts=sum(x['torque']==main['torque'] for x in own),clamp=CLAMP[main['id']]/1000,thread=main['thread'],bolt_least=min(x['torque'] for x in own)) if main else {}))
    return out
def inside(car,s,out):
    """What only the engine and the gearbox ask for."""
    f=lambda k,i=0:float(s[k][i]);valves=[i[6:] for i in PARTS if kind_of(i)=='valve'];lash=lambda side:float(np.mean([car.lash(q) for q in valves if q[1]==side]))
    pots=sum(kind_of(i)=='piston' for i in PARTS);q=valves[0];rate,shut=car.spring(q);z=s['mount_pos'][2::3];span=float(max(z)-min(z)) or 1.;mount=out['wheel_1']/span/2000;soft=float(s['mount_rate'][s['mount_rate']>0].min(initial=np.inf))/1e6;flow=PUMP*out['limiter']*1000
    hot=20+293*(out['boost_ratio']**(.4/1.4)-1)/.72;cool=hot-f('intercooler')*(hot-20);air=1e6*f('bsfc')*out['power']*14.7/f('mixture')        # a compressor of 72 %, air at 20 degrees
    return dict(relief=RELIEF/1e5,end_float=car.end_float(),oil_flow=flow,oil_round=60*out['oil_litres']/flow,lash_in=lash('i'),lash_ex=lash('e'),spring_shut=shut,spring_open=shut+rate*car.now('cam_intake.l')['lift'],keepers_g=2000*PARTS[f'keeper.{q}a']['mass'],
        cam_rpm=out['limiter']/2,fires=out['sparks']*pots,fuel_shot=1e6*f('bsfc')*out['torque_most']*4*math.pi/pots,fuel_full=1e6*f('bsfc')*out['power'],shaft_1=out['torque_most']*out['ratio_1'],tooth_kn=out['torque_most']/30,
        shift_up_ms=1000*f('shift_up_time'),shift_down_ms=1000*f('shift_down_time'),mount_kn=mount,mount_rate=soft,mount_mm=mount/soft,loss_kw=out['loss']*out['power']/100,gear_litres=float(car.set['gear_oil']),
        charge_hot=hot,charge_share=100*f('intercooler'),charge_cool=cool,charge_dense=100*((hot+273)/(cool+273)-1),pipe_kg=out['boost']*1e5*math.pi*.03**2/G,air_shot=air,air_litres=air/1.2,coolant_grows=.04*out['coolant'],driver_n=out['driver']*G,fuel_minute=60*f('bsfc')*out['power']*1000/.745,degree_us=1e6/(6*out['limiter']))
def example(kind):return next(i for i in PARTS if kind_of(i)==kind)
def facts(car,part,lang='en'):
    """All that is written about one part, with the numbers of this car."""
    if not isinstance(part,str):raise ValueError('No such part')
    if part not in PARTS:
        if part not in {kind_of(i) for i in PARTS}:raise ValueError('No such part')
        part=example(part)
    key=entry(part);p=PARTS[part];name=lambda i:dict(id=i,name=PARTS[i]['name'])
    seen=lambda ids:[name(i) for i in list({kind_of(i):i for i in reversed(ids)}.values())[::-1]][:8]
    out=dict(id=part,name=p['name'],written=bool(key),sits_on=seen(list(p['needs'])),carries=seen(list(USERS.get(part,()))),screws=len(p['fasteners']))
    if key:
        about=plan()['parts'][key];text=words('parts',lang)[key]
        n=numbers(car,next((i for i in [part,*map(example,about['kinds'])] if PARTS[i]['fasteners']),part))      # a gasket is held by the bolts of its neighbour
        out.update({k:fill(v,n) for k,v in text.items() if k!='name'},key=key,topic=text['name'],sources=[dict(plan()['sources'][s],id=s) for s in about['sources']],trials=about.get('trials',[]),drawing=about.get('drawing'))
    return out

# ---------- the experiments ----------
def fitting(i,reads=False):
    s=SCREWS[i];return max((t for t,v in TOOLS.items() if s['head'] in v['heads'] and s['size'] in v['sizes'] and (v['reads'] or not reads)),key=lambda t:TOOLS[t]['maxTorque'])
def slack(car,screws,share):
    """Undo these screws and pull them again with the wrench set to a share of the torque in the manual."""
    for i in screws:car.act(dict(op='turn',id=i,tool=fitting(i),turns=-3.));car.act(dict(op='torque',id=i,tool=fitting(i,True),target=SCREWS[i]['torque']*share))
TICK=.01
class Plain:
    """Cars on an endless flat road. The wheel is held so that they run straight, as a person would."""
    def __init__(self,water=0.):self.world=World();self.cars=[];self.water=[water/1000]*4;self.t=0.
    def add(self,car,s,v):
        spec=car.spec();joints=car.installed_joints();weak=car.unsupported(spec,joints)
        if weak:raise ValueError('This car cannot drive. '+'. '.join(p['text'] for p in weak[:3]))
        i=self.world.car_add(spec,s,0.,v)
        for j,x in joints.items():self.world.car_joint(i,j,x)
        self.cars.append(i);self.long=float(spec['hull'][5]-spec['hull'][2]);self.mass=float(car.inspect()['sheet']['total_mass'])
    def states(self):return [self.world.car_state(i) for i in self.cars]
    def go(self,feet):
        """One tick. `feet` has throttle and brake for each car."""
        for i,b,(gas,brake) in zip(self.cars,self.states(),feet):self.world.car_input(i,[float(np.clip(-.025*b['y']-.7*b['yaw'],-.12,.12)),gas,brake,0.,*self.water])
        self.world.world_step(TICK);self.t+=TICK;return self.states()
    def hold(self,v,seconds):
        s=self.states();foot=[.15]*len(s)
        for _ in range(round(seconds/TICK)):
            gone=[v-b['velocity'][2] for b in s];foot=[min(1.,max(0.,f+e*TICK)) for f,e in zip(foot,gone)]      # the foot finds what the wind takes
            s=self.go([(float(np.clip(f+.5*e,0,1)),0.) for f,e in zip(foot,gone)])
        return s
def stop(car,kmh,water=0.):
    """Drive at a steady speed, then press the brake until the car stands. No time to react is in it; the page adds that."""
    road=Plain(water);road.add(car,0.,kmh/3.6);b=road.hold(kmh/3.6,1.)[0];s0,v0=b['s'],b['velocity'][2];t0=road.t;rows=[[0.,0.,v0*3.6]];locked=0
    while b['velocity'][2]>.2 and road.t-t0<40:b=road.go([(0.,1.)])[0];locked+=min(b['slip_ratio'])<-.5;rows.append([road.t-t0,b['s']-s0,b['velocity'][2]*3.6])
    d=rows[-1][1]
    return dict(numbers=dict(kmh=v0*3.6,metres=d,seconds=rows[-1][0],mean_g=v0*v0/2/d/G,energy_kj=.5*road.mass*v0*v0/1000,react_m=v0,whole=v0+d,disc_front=b['disc_temp'][0],disc_rear=b['disc_temp'][2],locked_s=locked*TICK),trace=thin(rows))
def follow(car,kmh,seconds,react=1.):
    """Two equal cars. The first one brakes as hard as it can, and the second does the same `react` seconds later."""
    v=kmh/3.6;road=Plain();road.add(car,0.,v);road.add(car,v*seconds+road.long,v);road.hold(v,1.);t0=road.t;rows=[];hit=None
    while road.t-t0<30:
        t=road.t-t0;b=road.go([(0.,1.) if t>=react else (.15,0.),(0.,1.)]);gap=b[1]['s']-b[0]['s']-road.long;rows.append([road.t-t0,b[0]['s'],b[0]['velocity'][2]*3.6,b[1]['s'],b[1]['velocity'][2]*3.6])
        if gap<=0 or any(e[1]>=0 for e in road.world.world_events()):hit=(rows[-2][2]-rows[-2][4],rows[-2][2]) if len(rows)>1 else (0.,kmh);break
        if t>react and max(x['velocity'][2] for x in b)<.2:break
    zero=rows[0][1];end=rows[-1]
    return dict(numbers=dict(kmh=kmh,gap_s=seconds,gap_m=v*seconds,left_m=max(0.,end[3]-end[1]-road.long),hit=float(bool(hit)),closing=hit[0] if hit else 0.,at_kmh=hit[1] if hit else 0.,react_m=v*react,long=road.long),trace=thin([[r[0],r[1]-zero,r[2],r[3]-zero,r[4]] for r in rows]))
def lap(car,metres,watch,skill):
    """The start of a lap on the real circuit with the built-in driver, who believes in a sound car. Watches the clamp of some screws."""
    from arena import Room,Journal,secret
    from driver import Driver
    random.seed(5)
    with tempfile.TemporaryDirectory() as tmp:
        room=Room(True,Journal(Path(tmp)/'try.db'),'Dry');a=room.join('Trial',secret(),False,assembly=car);room.log=lambda *_:None
        a.driver=Driver(skill,a.talent,0.);a.ready=True;a.driver.seed=1.;room.place(a);room.laps=2;room.run='racing';s0=a.s;rows=[];gone=None
        while a.s-s0<metres and not a.wrecked and a.finish is None and room.t<150:
            room.step();rows.append([room.t,a.s-s0,a.v*3.6,sum(100*car.screws[i][1]/CLAMP[i] for i in watch)/len(watch)])
            if gone is None and any(e.startswith('Lost') for e in a.events):gone=(a.s-s0,a.v*3.6,section(a.s));metres=min(metres,a.s-s0+40)
            a.events.clear()
        off=next((r for r in rows if r[3]<.5),None)
        return dict(numbers=dict(lost=float(bool(gone)),lost_m=gone[0] if gone else 0.,lost_kmh=gone[1] if gone else 0.,slack_m=off[1] if off else 0.,way=rows[-1][1],clamp_start=rows[0][3],clamp_end=rows[-1][3]),place=gone[2] if gone else None,trace=thin(rows,140))
def thin(rows,most=110):
    n=max(1,math.ceil(len(rows)/most));keep=rows[::n]
    if keep[-1] is not rows[-1]:keep.append(rows[-1])
    return [[round(float(x),2) for x in r] for r in keep]
def copy(car,tyres=None):
    c=Assembly(car.save())
    for k in CORNERS if tyres else ():c.variant['tyre.'+k]=tyres
    return c
def braking(car,choice):v=float(choice.split()[0]);return [stop(copy(car),v),stop(copy(car),2*v)]
def rain(car,choice):return [stop(copy(car,'medium'),100),stop(copy(car,'medium'),100,float(choice))]
def grooves(car,choice):return [stop(copy(car,k),float(choice),1.) for k in ('medium','wet')]
def distance(car,choice):return [follow(copy(car),float(choice),gap) for gap in (.5,2.)]
def balance(car,choice):
    out=[]
    for turns in (-3.,6.):c=copy(car);c.set['balance_bar']=turns;r=stop(c,float(choice));r['numbers']['front']=100*float(c.inspect()['sheet']['brake_front']);out.append(r)
    return out
def nuts(car,choice):
    from driver import learn
    from arena import spot
    from engine import pack
    l=[f'rim.fl.s{k}' for k in range(1,6)];cars=[copy(car),copy(car)];out=[]
    for c,share in zip(cars,(1.,float(choice)/100)):slack(c,l,share)
    skill=learn(pack(cars[0].spec()),{spot(k):v for k,v in cars[0].installed_joints().items()})
    for c,share in zip(cars,(100.,float(choice))):
        kn=sum(c.screws[i][1] for i in l)/1000;r=lap(c,1500.,l,skill);r['numbers'].update(share=share,torque=SCREWS[l[0]]['torque']*share/100,clamp_kn=kn);out.append(r)
    return out
# What runs, what the player may choose, and which of the guesses in trials.json is right: that is decided by the numbers of this run.
near=lambda x,l:min(range(len(l)),key=lambda i:abs(math.log(max(1e-6,x)/l[i])))
shorter=lambda a,b:1 if abs(a['metres']-b['metres'])<.02*a['metres'] else 0 if a['metres']<b['metres'] else 2
TRIALS=dict(
    speed=dict(run=braking,choices=('50 and 100','30 and 60','100 and 200'),unit='km/h',answer=lambda a,b:near(b['metres']/a['metres'],(1.,2.,4.,8.))),
    distance=dict(run=distance,choices=('100','50','130'),unit='km/h',answer=lambda a,b:3 if not a['hit'] and not b['hit'] else 0 if a['hit'] and b['hit'] else 1 if a['hit'] else 2),
    nuts=dict(run=nuts,choices=('5','20','50'),unit='%',answer=lambda a,b:0 if not b['lost'] else 2 if b['lost_m']<1200 else 1),
    rain=dict(run=rain,choices=('1','0.5','2'),unit='mm',answer=lambda a,b:near(b['metres']/a['metres'],(1.,1.2,1.5,3.))),
    grooves=dict(run=grooves,choices=('100','60','130'),unit='km/h',answer=shorter),
    balance=dict(run=balance,choices=('130','100','200'),unit='km/h',answer=shorter))
def experiment(trial,car=None,choice=None):
    """Both cases, the right guess, and the numbers for the sentence. The car as delivered, unless one is given."""
    t=TRIALS.get(trial) if isinstance(trial,str) else None
    if not t:raise ValueError('No such experiment')
    choice=t['choices'][0] if choice is None else str(choice)
    if choice not in t['choices']:raise ValueError('Choose one of '+', '.join(t['choices']))
    a,b=t['run'](Assembly(car),choice);x,y=a['numbers'],b['numbers'];both={**{'a_'+k:v for k,v in x.items()},**{'b_'+k:v for k,v in y.items()},'choice':choice}
    if 'metres' in x:both.update(ratio=y['metres']/x['metres'],more=y['metres']-x['metres'],energy_ratio=y['energy_kj']/x['energy_kj'])
    return dict(trial=trial,choice=choice,cases=[a,b],answer=t['answer'](x,y),numbers={k:round(float(v),3) if not isinstance(v,str) else v for k,v in both.items()},own=car is not None)
def told(r,lang='en'):
    """The result in one sentence, why, and what it means on the road."""
    w=words('trials',lang)[r['trial']];n=dict(r['numbers']);return dict(says=fill(w['result'][r['answer']] if isinstance(w['result'],list) else w['result'],n),why=fill(w['why'],n),road=fill(w['road'],n),cases_named=[fill(x,n) for x in w['cases']])

# ---------- after a drive ----------
EYE,LAMP,FAR=1.1,.6,400                      # height of the driver's eyes and of what has to be seen, and how far to look, m (as in road design; estimates here)
@lru_cache(1)
def sight():
    """How far ahead the road can be seen from each place, m. The view ends at the rails and behind crests; hills beside the road are not in it."""
    import circuit as c
    n=FAR//STEP;x,z=c.center.T;h=c.height;N=len(x);out=np.full(N,float(STEP));open_=np.ones(N,bool);i=np.arange(N);tx,tz=np.roll(x,-1)-np.roll(x,1),np.roll(z,-1)-np.roll(z,1);l=np.hypot(tx,tz);tx,tz=tx/l,tz/l
    for j in range(2,n+1,2):
        far=(i+j)%N;step=np.arange(1,j);k=(i[:,None]+step)%N;f=step/j
        px=x[:,None]+(x[far]-x)[:,None]*f-x[k];pz=z[:,None]+(z[far]-z)[:,None]*f-z[k];side=pz*tx[k]-px*tz[k];ray=(h+EYE)[:,None]+(h[far]+LAMP-h-EYE)[:,None]*f
        open_&=((side<c.rail_right[k])&(side>-c.rail_left[k])&(ray>h[k])).all(1);out[open_]=j*STEP
    return out
def stopping(skill,v,react=1.,share=1.):
    """Metres until the car stands: the way during the reaction, then the braking that this car showed in its trial."""
    d=v*react
    while v>.1:d+=v*.05;v-=max(.5,skill.brakes(v)*share)*.05
    return d
def held(skill,k,depth=0.):
    """The highest speed at which these tyres hold a bend of curvature k in this water, m/s."""
    f=lambda v:v*v*abs(k)<=skill.corner(v)*skill.left(depth,v)
    if f(95.):return 95.
    lo,hi=3.,95.
    for _ in range(16):m=(lo+hi)/2;lo,hi=(m,hi) if f(m) else (lo,m)
    return lo
T,S,V,GAS,BRAKE,Y,SLIDE,OFF,KERB,LOCK,GAP,LEAD,WATER,POWER,SIDE,WHEEL,ON,FRONT,REAR=range(19)
class Recorder:
    """Notes ten times per second what the car did. It costs the race next to nothing and tells nobody before the end."""
    EVERY,TENTH=4,.1
    def __init__(self,a):
        threading.Thread(target=sight,daemon=True).start()       # it takes a second the first time, which the end of a race does not have
        self.rows=[];self.events=[];self.n=0;self.kerb=self.off=0;self.sliding=False;self.last={};self.newest=max((h['id'] for h in a.hits),default=0);self.start=a.s;s=a.assembly.spec();self.ratio=math.degrees(float(s['steer_ratio'][0]));self.long=float(np.ptp(np.reshape(s['hull'],(2,3))[:,2]))
        self.a=a;self.room=None;self.looks=deque(maxlen=round((moment.BEFORE+moment.AFTER+2)*20));self.open=None;self.last_event=-99.;self.moments=[];self.lost=[];self.visible=moment.visible(a.assembly);self.share=float(a.assembly.inspect()['sheet']['brake_front'])
    def step(self,a,room,angle,on):
        self.n+=1;t=room.t;self.room=room;again.tape(room).keep(a)
        if self.n%2:self.looks.append(moment.look(a,room,self.ratio))
        if len(a.lost)>len(self.lost):self.lost+=[(t,j) for j in a.lost[len(self.lost):]]
        if self.open and t>=self.open['t']+moment.AFTER:self.close(a,room)
        self.kerb|=max(a.many('kerb_load'))>0;self.off=max(self.off,a.offroad)
        for h in a.hits:
            if h['id']<=self.newest:continue
            self.newest=h['id']
            if on and h['closing']>1 and (h['other']!=-2 or h['closing']>3):self.note('car' if isinstance(h['other'],str) else 'hit',a,t,round(h['closing']*3.6))
        if on and a.offroad>=2:self.note('off',a,t,a.offroad)
        if angle>12 and not self.sliding:
            self.sliding=True
            if on:self.note('slide',a,t,round(angle))
        elif self.sliding and on and self.events and self.events[-1]['kind']=='slide':self.events[-1]['size']=max(self.events[-1]['size'],round(angle))
        if angle<5:self.sliding=False
        if self.n%self.EVERY:return
        gap=lead=None
        for b in room.cars:
            d=(b.s-a.s)%LENGTH-self.long
            if b is not a and not b.gone and 0<d<150 and abs(b.y-a.y)<2. and (gap is None or d<gap):gap,lead=d,b.v
        depths=getattr(a,'depths',None) or (0.,)*4;use=[100*moment.force(x) for x in moment.grip(a.spec,a.slips,a.angles,[a.driver.skill.left(1000*d,a.v) for d in depths])];self.rows.append((t,a.s,a.v,a.gas,a.brake,a.y,angle,self.off,self.kerb,min(a.slips)<-.3 and a.brake>.2,gap,lead,1000*sum(depths)/len(depths),max(a.slips[2:])>.2 and a.gas>.3,a.ay,a.steering*self.ratio,on and not a.wrecked,max(use[:2]),max(use[2:])));self.kerb=self.off=0
        if len(self.rows)>40000:del self.rows[:10000]
    def note(self,kind,a,t,size):
        if t-self.last.get(kind,-99)>3:
            self.events.append(dict(kind=kind,t=t,s=a.s,v=a.v,size=size))
            if t-self.last_event>=5:
                if self.open:self.close(a,self.room)
                b=[max(0.,-min(x[1]['slip_ratio'][i:i+2])) for i in (0,2) for x in list(self.looks)[-12:]];n=len(b)//2;locked='rear' if n and max(b[n:])>.5 and next((k for k,x in enumerate(b[n:]) if x>.5))<next((k for k,x in enumerate(b[:n]) if x>.5),99) else ''
                said=moment.parts(a,a.raw,self.visible,dict(tc=a.free,abs=a.bare,braked=any(x[3]>.3 for x in list(self.looks)[-40:]),locked=locked,share=self.share,lost=[moment.lost(j) for at,j in self.lost if at<t-.3],knocks=moment.knocks(a)))
                self.open=dict(t=t,s=a.s,car=said[0],gauges=said[1])
            self.last_event=t
        self.last[kind]=t
    def close(self,a,room):
        """The seconds after a moment are over: keep what was seen of it, and the engine's own copy."""
        o,self.open=self.open,None;skill=a.driver.skill
        limit=lambda s,mm:held(skill,_arc(s),mm);self.moments.append(dict(o,look=moment.seconds(self.looks,o['t'],a.spec,skill,limit),again=again.Kept(room.world,a,o['t'],room.t,room.cars)))
        if len(self.moments)>14:del self.moments[1]
    def story(self,a):
        try:
            if self.open:self.close(a,self.room)
            out=story(self.rows,self.events,a.driver.skill,[float(x) for x in a.used],self.start,self.moments)
            if out:
                kept=[next((k['again'] for k in self.moments if abs(k['t']-m['at_t'])<.01),None) for m in out['moments']];out['id']=hex(random.getrandbits(48))[2:]
                if a.owner:again.keep(a.owner,out['id'],kept)
                self.kept=kept;out.update(lap=compare.line(self.rows,T,S,V,Y,BRAKE,GAS,FRONT,REAR,ON),race=None if self.room.solo else self.room.race,who=a.name,wrecked=bool(a.wrecked))
            return out
        except Exception:traceback.print_exc();return None       # a mistake in the explanation must not stop a race
GRAVE=('car','hit','off','slide')             # the graver one names the moment
def _arc(s):
    from driver import ARC
    return ARC[index(s)]
def story(rows,events,skill,worn,start=0.,seen=()):
    """The moments of a drive with what led to them, its habits, and what went well: names and numbers. The words are in review.json."""
    from driver import ARC
    r=[x for x in rows if x[ON]];tick=Recorder.TENTH
    if len(r)<20:return None
    groups=[]
    for e in events:groups[-1].append(e) if groups and e['t']-groups[-1][-1]['t']<5 else groups.append([e])
    moments=[]
    for g in groups:
        first=g[0];worst=min(g,key=lambda e:GRAVE.index(e['kind']));w=[x for x in rows if first['t']-9<=x[T]<=first['t']+1.5]
        if len(w)<10:continue
        limit=[held(skill,ARC[index(x[S])],x[WATER]) for x in w]
        m=dict(kind=worst['kind'],t=round(first['t'],1),at_t=first['t'],s=round(first['s'],1),place=section(first['s']),kmh=round(first['v']*3.6),size=worst['size'],causes=because(first,worst['kind'],w,limit,skill,worn))
        k=next((k for k in seen if abs(k['t']-first['t'])<.01),None)
        if k:
            hit=min((e for e in g if e['kind'] in('car','hit')),key=lambda e:e['t'],default=None)
            m.update(look=k['look'],car=k['car'],gauges=k['gauges'],chain=moment.chain(worst['kind'],k['look'],hit,rows,sight(),first['t'],first['s'],lambda v,mm:stopping(skill,v,1.,skill.left(mm,v)),lambda s,mm:held(skill,_arc(s),mm)))
            m['sure']=moment.sure(m['kind'],m['causes'],m['chain'])
        moments.append(m)
    kept=sorted(sorted(moments,key=lambda m:(GRAVE.index(m['kind']),-m['kmh']))[:6],key=lambda m:m['t']);habits,good=[],[]
    # Habits
    seen=[x for x in r if x[GAP] is not None and x[V]>14];close=[x for x in seen if x[GAP]<x[V]]
    if len(close)*tick>2:m=min(close,key=lambda x:x[GAP]/x[V]);habits.append(dict(id='close',seconds=round(len(close)*tick),gap=round(m[GAP]),gap_s=round(m[GAP]/m[V],1 if m[GAP]>.1*m[V] else 2),kmh=round(m[V]*3.6),react=round(m[V]),place=section(m[S])))
    elif not close and len(seen)*tick>5:good.append(dict(id='kept',seconds=round(len(seen)*tick),least=round(min(x[GAP]/x[V] for x in seen),1)))
    see=sight();table={};blind=[]
    for x in r[::3]:
        if x[V]<14:continue
        key=(round(x[V]),round(x[WATER],1))
        if key not in table:table[key]=stopping(skill,x[V],1.,skill.left(x[WATER],x[V]))
        far=see[index(x[S])]
        if far<FAR and table[key]>far:blind.append((table[key]-far,table[key],far,x))
    if len(blind)*3*tick>3:_,need,far,x=max(blind,key=lambda b:b[0]);habits.append(dict(id='sight',seconds=round(len(blind)*3*tick),kmh=round(x[V]*3.6),need=round(need),far=round(far),place=section(x[S])))
    elif r[-1][S]-r[0][S]>2000:good.append(dict(id='sight'))
    wet=[x for x in r if x[WATER]>.15 and x[V]>10]
    if len(wet)>.2*len(r):x=max(wet,key=lambda x:x[V]);left=skill.left(x[WATER],x[V]);habits.append(dict(id='wet',water=round(sum(q[WATER] for q in wet)/len(wet),1),kmh=round(x[V]*3.6),dry=round(stopping(skill,x[V])),need=round(stopping(skill,x[V],1.,left)),left=round(100*left)))
    if max(worn)>.4:habits.append(dict(id='tired',worn=round(100*max(worn))))
    locked=sum(bool(x[LOCK]) for x in r)*tick
    if locked>1.5:habits.append(dict(id='locked',seconds=round(locked,1)))
    # What went well
    stops=[];last=r[0][T];fresh=True
    for x in r:                                    # one braking lasts until the pedal has been free for a second
        if x[BRAKE]>.25:
            if fresh:stops.append(False);fresh=False
            stops[-1]|=x[LOCK]
        if x[BRAKE]>.05:last=x[T]
        elif x[T]-last>1:fresh=True
    if len(stops)>3 and stops.count(False)>.8*len(stops):good.append(dict(id='brakes',n=len(stops),clean=stops.count(False)))
    def own(a,b):return sum(x[V] for x in r if a<=x[S]<=b)*tick          # metres that the person drove: the built-in driver may have had the car in between
    at=[r[0][S],*(e['s'] for e in events),r[-1][S]];k=max(range(len(at)-1),key=lambda i:own(at[i],at[i+1]));way=own(at[k],at[k+1])
    if way>1000:good.append(dict(id='clean',km=round(way/1000,1),start=section(at[k]),end=section(at[k+1])))
    totals=dict(seconds=round(len(r)*tick,1),close=round(len(close)*tick,1),met=bool(seen),blind=round(len(blind)*3*tick,1),stops=len(stops),clean=stops.count(False))
    return dict(version=2,totals=totals,km=round(own(r[0][S],r[-1][S])/1000,1),minutes=round(len(r)*tick/60,1),fastest=round(max(x[V] for x in r)*3.6),moments=kept,more=len(moments)-len(kept),habits=habits,good=good,line=thin([[x[S]-start,x[V]*3.6] for x in r],220),marks=[round(e['s']-start) for e in events][:40])
def because(first,kind,w,limit,skill,worn):
    """What the recording shows in the seconds before, the most telling first. Only what can be read from it; otherwise nothing."""
    out=[];t0=first['t'];before=[(x,l) for x,l in zip(w,limit) if t0-4<=x[T]<=t0+.3] or [(w[0],limit[0])]
    if kind=='car':
        g=[x for x,_ in before if x[GAP] is not None and x[V]>5 and x[BRAKE]<.2]
        if g and (x:=min(g,key=lambda x:x[GAP]/x[V]))[GAP]<1.2*x[V]:out.append(dict(id='close',gap=round(x[GAP]),gap_s=round(x[GAP]/x[V],1),kmh=round(x[V]*3.6),react=round(x[V])))
    x=min((x for x,_ in before),key=lambda x:skill.left(x[WATER],x[V]));left=skill.left(x[WATER],x[V])
    if x[WATER]>.1 and left<.8:out.append(dict(id='water',water=round(x[WATER],1),kmh=round(x[V]*3.6),left=round(100*left)))
    ratio,x,l=max(((x[V]/l,x,l) for x,l in before),key=lambda q:q[0])
    if l<94 and ratio>1.03:
        out.append(dict(id='fast',kmh=round(x[V]*3.6),limit=round(l*3.6),over=round(100*(ratio-1)),force=round(100*(ratio*ratio-1))));start=next((y for y in w if y[BRAKE]>.3 and y[T]<=x[T]),None)
        if start:
            had=x[S]-start[S];v=start[V];need=0.
            while v>l:need+=v*.05;v-=max(.5,skill.brakes(v)*skill.left(x[WATER],v))*.05
            if need>had+3:out.append(dict(id='late',start=round(start[V]*3.6),end=round(l*3.6),need=round(need),had=round(had)))
    late=[x for x,_ in before if x[T]>t0-1.5]
    if first['kind'] in ('slide','off') and any(x[KERB] for x in late):out.append(dict(id='kerb'))
    # How far the road turned in the last two seconds, and how far the car did, in degrees.
    from driver import ARC
    pairs=[(a,b) for (a,_),(b,_) in zip(before,before[1:]) if a[T]>t0-2];road=math.degrees(abs(sum(ARC[index(a[S])]*(b[S]-a[S]) for a,b in pairs)));car=math.degrees(abs(sum(a[SIDE]/max(3.,a[V])*(b[T]-a[T]) for a,b in pairs)))
    if first['kind'] in ('off','hit') and road>4 and car<.6*road:out.append(dict(id='straight',road=round(road),car=round(car),wheel=round(max((abs(a[WHEEL]) for a,_ in pairs),default=0)),kmh=round(first['v']*3.6),react=round(first['v'])))
    still=[x for x in w if t0-4<=x[T]<=t0]
    if first['kind'] in ('off','hit') and not any(c['id']=='straight' for c in out) and still and still[-1][T]-still[0][T]>2 and max(x[WHEEL] for x in still)-min(x[WHEEL] for x in still)<6 and abs(still[-1][Y])-abs(still[0][Y])>.8:
        out.append(dict(id='still',seconds=round(still[-1][T]-still[0][T]),side=round(abs(still[-1][Y]-still[0][Y]),1),kmh=round(first['v']*3.6)))
    # Braking or lifting while the car turns: both by the sideways force that was measured, as a share of what these tyres hold.
    turning=[(abs(x[SIDE])/max(1.,skill.corner(x[V])*skill.left(x[WATER],x[V])),x) for x in late if x[SLIDE]<8]
    both=[(u,x) for u,x in turning if u>.35 and x[BRAKE]>.2]
    if both and first['kind']!='car':u,x=max(both,key=lambda q:q[0]);out.append(dict(id='both',kmh=round(x[V]*3.6),bend=round(100*min(1.,u)),rest=round(100*math.sqrt(max(0.,1-u*u))),brake=round(100*x[BRAKE])))
    elif any(u>.5 and p[GAS]>.4 and x[GAS]<.1 for (_,p),(u,x) in zip(turning,turning[3:])):out.append(dict(id='lift',kmh=round(first['v']*3.6)))
    turn=max((abs(b[WHEEL]-a[WHEEL]) for a,b in zip(late,late[4:]) if b[SLIDE]<8),default=0.)       # degrees in 0.4 s
    if first['kind']!='car' and turn>90:out.append(dict(id='wheel',turn=round(turn),kmh=round(first['v']*3.6)))
    if any(x[LOCK] for x,_ in before):out.append(dict(id='locked'))
    if any(x[POWER] for x in late):out.append(dict(id='power'))
    if max(worn)>.5:out.append(dict(id='tired',worn=round(100*max(worn))))
    return out[:3]
def review(s,lang='en'):
    """The story in words."""
    if not s:return None
    w=words('review',lang);put=lambda group,x:dict(id=x['id'],**{k:fill(v,x) for k,v in w[group][x['id']].items()});how=w['how']
    def moment_(m):
        out=dict(m,title=fill(w['moments'][m['kind']]['title'],m),what=fill(w['moments'][m['kind']]['what'],m),causes=[put('causes',c) for c in m['causes'] or [dict(id='unknown')]])
        if 'look' not in m:return out
        out['chain']=[dict(step=k,title=t,links=[dict(text=fill(w['chain'][k][c['id']],dict(c,side=how.get(c.get('side'),''),when=fill(how['at'] if abs(c.get('at',0))<.1 else how['before'] if c.get('at',0)<0 else how['after'],dict(n=abs(c.get('at',0)))))),by=w['by'][c['by']]) for c in m['chain'] if c['step']==k]) for k,t in w['steps'].items()]
        out.update(sure=w['sure'][m['sure']],car=[dict(put('car',c),part=c['part']) for c in m['car']],no_car=w['no_car'],road=moment.road(min(m['look']['s'])-12,max(m['look']['s'])+30))
        out['again']={k:ran(m,k,v,lang) for k,v in (m.get('again') or {}).items()};return out
    return dict(s,moments=[moment_(m) for m in s['moments']],habits=[put('habits',h) for h in s['habits']],good=[put('good',g) for g in s['good']])
def ran(m,change,r,lang='en'):
    """One question of the kind "what if" in words: what became of it, and what that says."""
    w=words('review',lang)['again'];hands,now=r['hands'],r['now'];fine=lambda x:x['result'] in('held','slide')
    means='' if 'behind' in(now['result'],hands['result']) else ('hands_held' if fine(now) else 'hands_not') if change=='hands' else ('either' if fine(hands) else 'enough') if fine(now) else 'not'
    return dict(name=w['names'][change],about=w['about'][change],says=fill(w['results'][now['result']],now),means=w['means'][means],result=now['result'],rows=now['rows'],was=r['was']['rows'],xz=[place(now['rows']),place(r['was']['rows'])])
def place(rows):
    """The way of a car over the road, from above."""
    import circuit as c
    out=[]
    for _,s,y,_ in rows:
        k=s%LENGTH/STEP;i=int(k)%len(c.center);n=(i+1)%len(c.center);a,b=c.center[i],c.center[n];t=(b-a)/np.hypot(*(b-a));p=a+(b-a)*(k-int(k));out.append([round(float(p[0]-t[1]*y),1),round(float(p[1]+t[0]*y),1)])
    return out
def questions(m):
    """What can be asked about this moment: only changes that would change something."""
    wet=max((c['water'] for c in m.get('chain',()) if c['id']=='wet'),default=0);return ['hands','slower',*(['earlier'] if any(c['id']=='braked' for c in m.get('chain',())) else []),*(['tyres'] if min(m['gauges']['rubber'])<92 else []),*(['dry'] if wet else [])]

# ---------- the garage asks ----------
_running=threading.BoundedSemaphore(2)
def run(trial,car,choice):
    """The experiment in a process of its own, so that races on this host keep their pace."""
    if not isinstance(trial,str) or trial not in TRIALS:raise ValueError('No such experiment. There are '+', '.join(TRIALS))
    if not _running.acquire(blocking=False):raise ValueError('Two experiments are already running. Try again in a few seconds')
    try:
        r=subprocess.run([sys.executable,str(Path(__file__))],input=json.dumps(dict(trial=trial,car=car,choice=choice)),capture_output=True,text=True,encoding='utf-8',timeout=240,env=dict(os.environ,OPENBLAS_NUM_THREADS='1',PYTHONUTF8='1'))
        if r.returncode:raise RuntimeError('The experiment failed: '+(r.stderr.strip().splitlines() or ['no message'])[-1])
        out=json.loads(r.stdout)
    except subprocess.TimeoutExpired:raise RuntimeError('The experiment took too long') from None
    finally:_running.release()
    if 'refused' in out:raise ValueError(out['refused'])
    return out
def search(text,lang='en'):
    """Entries that fit the words of a question, best first."""
    ask={w for w in re.findall(r'\w+',str(text).lower()) if len(w)>2};score={}
    for key,v in plan()['parts'].items():
        names=' '.join([key,words('parts',lang)[key]['name'],*v['kinds'],*v.get('words',[]),*(PARTS[example(k)]['name'] for k in v['kinds'])]).lower().replace('_',' ');body=' '.join(map(str,words('parts',lang)[key].values())).lower()
        score[key]=sum(4*bool(re.search(r'\b'+re.escape(a[:-1] if a.endswith('s') and len(a)>4 else a),names))+(a in body) for a in ask)
    return [k for k in sorted(score,key=score.get,reverse=True) if score[k]>3][:4]
def explained(garage,owner,part,lang):
    """The facts with the numbers of the owner's car. In pieces it has no weight on its wheels: then those of the car as delivered."""
    with garage.lock:saved=garage.car(owner).save()
    try:return dict(facts(Assembly(saved),part,lang),yours=True)
    except (KeyError,IndexError,TypeError,ZeroDivisionError,OverflowError):return dict(facts(Assembly(),part,lang),yours=False)
def ask(garage,owner,d):
    """The one door from the garage: `what` is words, part, why, try or drive."""
    what=d.get('what');lang=str(d.get('lang','en'));garage.file(owner)
    if what=='words':
        t=words('trials',lang);book=plan();text=words('parts',lang)
        return dict(languages=languages(),words=words('words',lang),parts=[dict(key=k,name=text[k]['name'],short=text[k]['short'],group=v['group'],words=' '.join(v['words']),id=example(v['kinds'][0])) for k,v in book['parts'].items()],written=sum(len(v['kinds']) for v in book['parts'].values()),kinds=len({kind_of(i) for i in PARTS}),
            trials=[dict(id=k,choices=v['choices'],unit=v['unit'],**{x:t[k][x] for x in ('name','ask','setup','options','choice')}) for k,v in TRIALS.items()],lessons=words('lessons',lang),acts={k:v for k,v in book['lessons'].items()},own=words('own',lang),sources=book['sources'],from_=dict(trials=book['trials'],own=book['own'],drive=book['drive']))
    if what=='part':return dict(part=explained(garage,owner,d.get('id'),lang))
    if what=='why':return dict(facts=[explained(garage,owner,example(plan()['parts'][k]['kinds'][0]),lang) for k in search(d.get('text',''),lang)[:3]])
    if what=='try':
        car=None
        if d.get('own'):
            with garage.lock:car=garage.car(owner).save();ready=garage.car(owner).inspect()['ready']
            if not ready:raise ValueError('Your car cannot drive at the moment. Run it with the car as delivered')
        r=run(d.get('trial'),car,d.get('choice'));return dict(result=dict(r,**told(r,lang)))
    if what=='drive' and d.get('example'):
        kept=json.loads((HERE/'examples.json').read_text(encoding='utf-8'))
        if not isinstance(d['example'],str) or d['example'] not in kept:raise ValueError('Examples: '+', '.join(kept))
        r=kept[d['example']];out=review(r,lang)
        for m in out['moments']:m['can']=list(m.get('again',()))
        return dict(review=out,when=None,weather=r['weather'],example=d['example'],asked=asked(words('review',lang)))
    if what in('drive','again','replay','beside','agree'):return looking_back(garage,owner,d,what,lang)
    raise ValueError('what is words, part, why, try, drive, again, replay, beside or agree')
def asked(r):
    """The words round the pictures of a drive."""
    w=r['again'];return dict(names=w['names'],limits=w['limits'],gone=w['gone'],first=w['first'])
def looking_back(garage,owner,d,what,lang):
    """The last drive: its story, one moment again with something changed, the moment for the replay, and another drive beside it."""
    file=garage.file(owner).name
    with garage.lock:r=garage.read(owner,'drive',None) or {}
    s=r.get('story');k=d.get('moment');w=words('review',lang)
    if what=='drive':
        out=review(s,lang)
        if out:
            for i,m in enumerate(out['moments']):m['can']=[q for q in questions(s['moments'][i])] if 'look' in m and again.kept(file,s.get('id'),i) else []
        shelf=garage.read(owner,'drives',[]);t=compare.trend(shelf);told_=[fill(w['trend']['place'],x) if x['id']=='place' else fill(w['trend']['cause'],dict(x,name=w['causes'][x['cause']]['name'])) for x in t['repeats']],[fill(w['trend'][x['id']][x['how']],x) for x in t['changes']]
        return dict(review=out,when=r.get('when'),weather=r.get('weather'),asked=asked(w),trend=dict(n=t['n'],drives=t['drives'],repeats=told_[0],changes=told_[1]),
                    others=compare.partners(file,s.get('id')) if s else None,earlier=[dict(id=x['id'],when=x['when'],km=x['km'],weather=x['weather'],kind=x['kind'],end=x.get('end'),moments=len(x['moments'])+x.get('more',0),fastest=x['fastest']) for x in shelf if x.get('line') and s and x['id']!=s.get('id')][::-1])
    if not s:raise ValueError('There is no drive to look at yet')
    if what=='agree':compare.agree(file,s.get('id'),d.get('yes'));return dict(others=compare.partners(file,s.get('id')))
    if what=='beside':
        mine=next((x for x in garage.read(owner,'drives',[]) if x['id']==s.get('id')),None)
        who,other=('',next((x for x in garage.read(owner,'drives',[]) if x['id']==d.get('with')),None)) if isinstance(d.get('with'),str) else compare.theirs(file,s.get('id'),d.get('with'))
        if not mine or not other or not mine.get('line') or not other.get('line'):raise ValueError('That drive is not here any more')
        spots=compare.spots(mine['line'],other['line']);at=d.get('place') or (spots[0]['place'] if spots else None)
        if not at:raise ValueError('The two drives have no place in common')
        q=compare.side(mine['line'],other['line'],at);return dict(beside=dict(q,who=who,spots=spots[:12],facts=[fill(w['beside'][f['id']],dict(f,how=w['how'].get(f.get('how'),''))) for f in q['facts']]))
    if type(k) is not int or not 0<=k<len(s['moments']):raise ValueError('No such moment')
    if what=='replay':
        m=again.kept(file,s.get('id'),k)
        if not m or not m.whole:raise ValueError(w['again']['gone'])
        return dict(replay=dict(frames=m.frames(),me=m.car.id,kind=s['moments'][k]['kind']))
    change=d.get('change');had=(s['moments'][k].get('again') or {}).get(change) if isinstance(change,str) else None
    if not had:
        got=again.again(file,s.get('id'),k,change)
        if not got:raise ValueError(w['again']['gone'])
        had=dict(was=got[0],hands=got[1],now=got[2])
        with garage.lock:                                # the answer stays with the drive, unless a newer drive has come
            r=garage.read(owner,'drive',None) or {}
            if (r.get('story') or {}).get('id')==s['id']:r['story']['moments'][k].setdefault('again',{})[change]=had;garage.write(owner,'drive',r)
    return dict(again=ran(s['moments'][k],change,had,lang))

if __name__=='__main__':
    real,sys.stdout=sys.stdout,sys.stderr;d=json.load(sys.stdin)
    try:out=experiment(d['trial'],d.get('car'),d.get('choice'))
    except ValueError as e:out=dict(refused=str(e))
    real.write(json.dumps(out));real.flush()
