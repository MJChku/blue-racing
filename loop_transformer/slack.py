"""Screws that were not tightened, at work: what shakes and pulls at every part, how that turns its slack screws out, and what follows.

A sound joint never gets here: `slack()` lists clusters whose clamp is below half of the specified one, and a careful car has none. For each of them
`service()` works out the load on the faces from the running state, asks the engine whether friction still holds (engine/slack.def), turns the screws
by the distance that the faces slid and tires them. It goes on after the clamp is gone, until the last thread has let go and the part comes off.
Joints of the chassis get their loads from the engine itself, in `wear()`. SI units. Loads are of a 4 litre V8 with a flat crank at up to 9,000 rpm.
"""
import math
import numpy as np
from parts import threads
from parts.tables import *
from parts import air
import engine
HALF=.5                                    # share of the clamp below which a cluster is watched
FRICTION={'oil_filter':.5,'coolant_pipes':.5,'boost_pipe_hot':.5,'boost_pipe_cold':.5,'air_filter':.5,'boot':.5}      # faces of rubber; metal has STATIC_FRICTION
ROOM=.0003                                 # m that a screw can move in its hole, both ways together (ISO 273 fine to medium holes)
SLOW=.15                                   # turn per metre slid against threads.loosen(): a screw in a transverse vibration test turns .1 to .3 degrees a cycle of 1 mm or so (estimate)
FIRED=4                                    # power strokes a turn of a V8
def kind_of(i):return i.split('.')[0]
def corner(i):t=i.rsplit('.',1)[-1][:2];return CORNERS.index(t) if t in CORNERS else -1
ENGINE=('block','head','cam_cover','crankshaft','cam_intake','cam_exhaust','intake_manifold','plenum','turbo','oil_pump','oil_cooler_lines','flywheel','gear_case','sump','downpipe','fuel_rail','wastegate','water_pump','thermostat','con_rod','diff','diff_carrier','output_shaft','input_shaft','clutch')
WHEEL=('upright','hub','caliper','bearing','rim','damper')
def place(i):
    """What a part stands on: 'wheel', 'engine' or 'body'."""
    k=kind_of(i);return 'wheel' if k in WHEEL else 'engine' if k in ENGINE else 'body'
def shakes(where,e):
    """Vibrations (m/s2, Hz) of the engine, the body and a wheel carrier.

    Engine: the second-order force of two banks of four at 90 degrees, on its mass. Body: the road at 15 Hz, 15 m/s2 peak at 60 m/s, and what the
    solid mounts pass on of the engine. Wheel carrier: its hop at 12 Hz, 120 m/s2 at 60 m/s. The road figures are estimates for a rough circuit.
    """
    rpm,v=e['rpm'],min(1.5,e['speed']/60);machine=math.sqrt(2)*engine.shake(e['slide'],e['throw'],e['rod'],rpm)/e['engine_mass'],2*rpm/60
    if where=='engine':return [machine,(0.,0.),(0.,0.)]
    if where=='body':return [(15*v,15.),(machine[0]*e['engine_mass']/e['mass'],machine[1]),(0.,0.)]
    return [(120*v,12.),(0.,0.),(0.,0.)]
# ---------- seals ----------
# kind of part: fluid as in engine/spec.def, area under pressure m2, contact m2, perimeter m, factor, unevenness m, bore m2 once the part is gone.
# Factors are the gasket factors m of ASME BPVC VIII-1 appendix 2: 1 for soft rubber (.5 to 1), 4.75 for a flat copper washer; 2 for a metal cone
# (estimate). Unevenness: .03 to .2 mm for machined to pressed flanges (estimates).
def ring(d,width):return math.pi/4*d*d,math.pi*d*width,math.pi*d
def seal(fluid,area,contact,perimeter,factor,gap,bore):return dict(fluid=fluid,area=area,contact=contact,perimeter=perimeter,factor=factor,gap=gap,bore=bore)
COPPER=lambda fluid,d,bore:seal(fluid,*ring(d,.0015),4.75,3e-5,bore)
CONE=lambda fluid,d:seal(fluid,*ring(d,.001),2.,5e-5,math.pi/4*d*d)
SEALING={
    'Filter bolt':seal(0,*ring(.070,.003),1.,1e-4,1.2e-4),
    'Oil line union':seal(0,*ring(.016,.002),1.,5e-5,1.2e-4),
    'Oil banjo bolt':COPPER(0,.012,1.5e-5),
    'Sump bolt':seal(1,.144,.009,1.5,1.,2e-4,1e-3),
    'Drain plug':COPPER(1,.014,1.2e-4),
    'Cam cover bolt':seal(1,.0376,.0044,1.1,1.,2e-4,2e-4),'Timing cover bolt':seal(1,.09,.0068,1.7,1.,1e-4,4e-4),
    'Water pump bolt':seal(2,*ring(.126,.004),1.,1e-4,8e-4),'Thermostat bolt':seal(2,*ring(.060,.003),1.,1e-4,8e-4),
    'Gearbox drain plug':COPPER(8,.014,1.2e-4),'Rear cover bolt':seal(8,.078,.0067,1.12,1.,5e-5,1e-3),'Gearbox cooler bolt':seal(8,*ring(.016,.002),1.,1e-4,2e-4),
    'Fuel union':seal(3,*ring(.012,.002),1.,5e-5,5e-5),
    'Bleed screw':CONE(4,.004),'Banjo bolt':COPPER(4,.012,7e-6),'Hose union':CONE(4,.005),'Pipe union':CONE(4,.005),
    'Caliper bridge bolt':seal(4,None,3e-5,.044,1.,1e-4,2e-5)}
HOSE=dict(coolant_pipes=(2,.035,8e-4))                         # a clamp presses all round, 2 pi times its pull, against pressure that wants the hose off its spigot
ROUND={'coolant_pipes','boost_pipe_hot','boost_pipe_cold','air_filter'}      # hoses with a clamp round them
CIRCUIT={'front':0,'rear':2}
def name_of(s):return s['name'].split(',')[0].rstrip(' 0123456789')
def seal_of(i):
    """The seal that screw i presses, with its fluid, or None."""
    s=SCREWS[i];k=kind_of(s['part']);n=name_of(s)
    if k in HOSE and 'hose clamp' in n.lower():
        fluid,d,bore=HOSE[k];area,contact,perimeter=ring(d,.010);return seal(fluid,area/.5,contact,perimeter,1.,1e-4,bore)
    q=SEALING.get(n)
    if q and q['fluid']==4:
        k=corner(s['part']);q=dict(q,fluid=4+(k if k>=0 else CIRCUIT[s['part'].rsplit('_',1)[-1]]))
        if q['area'] is None:q['area']=.00275 if k<2 else .00142                 # the pistons push the halves of the caliper apart
    return q
IDLE=set('seat tank battery column sump exhaust intake cooler gearbox diff'.split())      # joints of the engine that it only opens and closes: it records no load there
TIGHTNESS={}                               # (part, onto, name) -> screws: one row of equal screws between two parts
for _i,_s in SCREWS.items():
    if not _s['joint'] or _s['joint'].split('.')[0] in IDLE:TIGHTNESS.setdefault((_s['part'],_s['onto'],name_of(_s)),[]).append(_i)
SEALED={k:q for k,ids in TIGHTNESS.items() if (q:=seal_of(ids[0]))}
PLACED=BOOK.box.__getitem__          # size and centre of a part
def span(k):
    """Half width of the pattern of screws, and how far the centre of the part stands off it, m."""
    ids=TIGHTNESS[k];pos=[SCREWS[i]['pos'] for i in ids];mid=[sum(p[j] for p in pos)/len(pos) for j in range(3)];ax=SCREWS[ids[0]]['axis'];size,c=PLACED(k[0])
    off=abs(sum((c[j]-mid[j])*ax[j] for j in range(3)));wide=max((math.dist(p,mid) for p in pos),default=0.);return max(wide,.65e-3*SCREWS[ids[0]]['diameter']),off
LEVER={k:min(4.,span(k)[1]/span(k)[0]) for k in TIGHTNESS}
# Share of the weight that a row carries: rows share it by their screws, and some only locate a part that something else carries.
CARRIES={k:0. if kind_of(k[0]) in ('gear','tyre','rod_cap') else sum(CLAMP[i] for i in ids)/sum(CLAMP[i] for i in PARTS[k[0]]['fasteners']) for k,ids in TIGHTNESS.items()}
# These stay where they are without their screws, on hoses, plugs and wires or shut in by others. What they do is worse all the same.
HANGS=set('''loom coolant_pipes brake_hose brake_line_front brake_line_rear turbo_oil oil_cooler_lines insulation mats headliner dashboard harness infotainment airbags climate_unit
    firewall ecu chassis_computer yaw_sensor abs_unit fuel_regulator fuel_filter fuel_pump fuel_rail reservoir_front reservoir_rear header_tank wheel_sensor speaker window_lift door_beam luggage_box
    lift_system alarm extinguisher condenser side_radiator intercooler radiator_fan seats power_steering steering_column shift_forks gear oil_jet tyre input_shaft output_shaft perch wheel_arch
    chain_tensioner chain_guide fuel_tank battery driver_seat radiator oil_cooler crown_wheel diff_carrier exhaust header downpipe gear_case pad_inner pad_outer bell cam_cover timing_cover oil_pump'''.split())
RADIUS={k:sum(math.dist(SCREWS[i]['pos'],PLACED(k[0])[1]) for i in ids)/len(ids) for k,ids in TIGHTNESS.items()}
# ---------- covers in the wind ----------
# Covers whose screws no joint of the engine knows, and the area, m2, on which the wind can pull them off. The pressure on it is the engine's.
COVER=dict(roof=0,window=0,rear_window=0,windscreen=0,arch=.05,wheel_arch=.35,rear_lights=.11,headlight=.05,fin=0,endplate=0)      # 0: its own size
THIN={'fin','endplate'}                    # these have the stream on both faces
EXTRA=dict(fuel_tank=29.,driver_seat=75.,sump=7.,gear_case=45.)      # kg of fuel, driver, oil and gears that hang on the part as well
SHED=dict(headlight='headlight',rear_lights='rear lights')
def wind(car,part,e):
    """Pull off the car and push along it, N, that the air puts on a cover: the engine's answer for the pieces of the skin that the part has, or
    else for the nearest one. `e` brings the air of the race as it is now; without it the car stands in the wind tunnel at that speed."""
    if 'air' not in e:
        s=car.spec();w=engine.World();i=w.car_add(s);low=s['hull'][1];w.car_tunnel(i,max(.1,e['speed']),.002,heights=(low,low));e['air']=lambda got=(np.reshape(s['air'],(-1,23)),w.car_air(i)):got
    shape,rows=e['air']()
    shape=shape[:len(rows)];kind=kind_of(part);free=kind in THIN;at=PLACED(part)[1];mine=[n for n,f in enumerate(air.FACETS) if f['part']==part]
    if not mine:
        d=np.linalg.norm(shape[:,2:5]-at,axis=1)+1e3*(shape[:,0]!=(air.FREE if free else air.SKIN));mine=[int(d.argmin())]
    force=rows[mine,2:5]
    if free:return 0.,float(np.linalg.norm(force.sum(0)))
    out=shape[mine,5:8];size=shape[mine,11]*shape[mine,12];pull=(force*out).sum(1);along=np.linalg.norm(force-out*pull[:,None],axis=1);share=COVER[kind]/size.sum() if COVER[kind] else 1.
    return float(pull.sum()*share),float(along.sum()*share)
# ---------- own loads ----------
def loads(car,k,e):
    """What part k[0] itself does to its screws: (pull low, pull high, shear) in N on the whole cluster, and how often, Hz."""
    part,onto,name=k;kind=kind_of(part);rpm,load=e['rpm'],e['load'];hz=rpm/60;torque=abs(e['torque'])
    peak=(25+75*load)*1e5*(rpm>300)                                        # Pa over a piston when it fires
    if kind=='flywheel':return 0.,0.,torque*(1+load)/RADIUS[k],FIRED*hz                  # each power stroke gives about twice the mean torque
    if kind=='clutch':return e['clutch']/.054*.95,e['clutch']/.054,torque*(1+load)/RADIUS[k],FIRED*hz      # the cover holds the diaphragm spring: torque over 2 faces, mu .3, radius .09 m
    if kind=='crank_pulley':return 0.,0.,(15+.0073*.0017*(FIRED*math.tau*hz)**2)/.036,FIRED*hz          # belt, and .1 degree of twist at the nose (estimate) times inertia, on the two faces of the hub
    if kind.startswith('cam_sprocket'):return 0.,0.,25*(rpm>300)/(.012 if 'Sprocket' in name else RADIUS[k]),FIRED*hz/2       # 25 N m of valve springs to and fro (estimate)
    if kind.startswith('cam_cap'):lift=2*car.spring_open(part)*(rpm>300);return 0.,lift,.2*lift,hz
    if kind=='main_cap':down=1.3*2*e['slide']*e['throw']*(math.tau*hz)**2;return 0.,down*(1. if 'side' not in name else .3),0.,hz       # two pistons that stop at the top
    if kind=='plug':return .1*peak*1.3e-4,peak*1.3e-4,0.,hz/2
    if kind=='injector':return .1*peak*5e-5,peak*5e-5,0.,hz/2
    if kind in('chain_tensioner','chain_guide'):return 0.,0.,300.*(rpm>300),FIRED*hz/2      # half the swing of the chain pull (estimate)
    if kind in('alternator','drive_belt','climate_compressor'):return 0.,0.,250.*(rpm>300),FIRED*hz      # swing of the belt pull (estimate)
    if kind in('shift_forks','shifter'):return 0.,0.,1500.*(e['speed']>5),.3                    # each change of gear (estimate)
    if kind=='pedal_box':return 0.,e['foot']*2,e['foot'],.1
    if kind.startswith('master_'):p=e['line'][CIRCUIT[kind[7:]]]*3.3e-4;return 0.,p,0.,.1
    if kind=='harness':return 0.,1500.*(e['speed']>20),0.,.1
    if kind=='steering_column':return 0.,0.,100.,2.
    if kind=='gear_case' and part!=onto:return 0.,0.,e['ratio']*torque/RADIUS[k],.5             # the housing holds the torque behind the gears, on and off the throttle
    if kind=='crown_wheel':return 0.,0.,e['overall']*torque/RADIUS[k],.5
    if kind=='diff_carrier':return 0.,.25*e['overall']*torque/.09,0.,.5                 # a quarter of the tooth load at a radius of 90 mm pushes sideways (estimate)
    if kind in PORTS:pull=PORTS[kind]*(1.5e5*load if kind=='header' else max(0.,e['boost']));return 0.,pull,0.,hz*FIRED/2
    if kind=='wastegate':return 0.,150.*load,40.*load,hz*FIRED/2
    if kind in COVER:                                                      # with eddies as in Car::flutter: three tenths of the load, half of that sideways
        pull,along=wind(car,part,e);return .7*max(0.,pull),1.3*max(0.,pull),along+.15*abs(pull),max(.5,.2*e['speed'])
    s=SEALED.get(k)
    if s:p=pressure(s['fluid'],e);return .9*p*s['area'],p*s['area'],0.,.1 if 4<=s['fluid']<8 else FIRED*hz/2 
    return 0.,0.,0.,1.
PORTS=dict(header=.0064,intake_manifold=.012,plenum=.012,throttle_body=.005,blow_off=.002,boost_pipe_hot=.0028,boost_pipe_cold=.0028)      # m2 that the gas pushes on
def pressure(fluid,e):return e['oil'] if fluid==0 else 3e3 if fluid in(1,8) else 1.2e5 if fluid==2 else 4e5 if fluid==3 else e['line'][fluid-4]

class Slack:
    crept=False                              # an adjuster without its lock has turned
    watched=None                             # clusters with too little clamp; found again after each change in the workshop
    noise={}                                 # loose parts that strike: (W, Hz, kg)
    env=None                                 # running state, from the race; without it wear() falls back to a few shakes a second
    def spring_open(self,cap):
        """Force in N of a valve spring on the cam under this cap at full lift."""
        kind,_,rest=cap.partition('.');n=rest.rsplit('.',1)[-1];s='l' if 'l' in rest else 'r';v=('i' if 'intake' in kind else 'e')
        q=f"{1 if s=='l' else 2}{v}1";rate,load=self.spring(q);return load+rate*self.now(f"cam_{'intake' if v=='i' else 'exhaust'}.{s}")['lift']
    def slack(self):
        """(cluster, screws that still hold) for every row of screws with less than half its clamp."""
        if self.watched is None:
            self.watched=[]
            for k,ids in TIGHTNESS.items():
                if not self.on[k[0]] or not self.on[k[1]]:continue
                clamp=want=0.
                for i in ids:v=self.screws[i];want+=CLAMP[i];clamp+=v[1]*(v[0]>0 and v[3]>0)
                if clamp<HALF*want:self.watched.append(k)
        return self.watched
    def cam_share(self,s):
        """Share of its work that a bank still does with its camshafts as they lie. A cap that has backed off its screws lets the shaft rise, and
        the valves open by that much less; without a cap it rises by the whole lift. A sprocket without its bolt no longer turns the shaft."""
        out=1.
        for cam in ('intake','exhaust'):
            bolt,*vernier=PARTS[f'cam_sprocket_{cam}.{s}']['fasteners']
            if not self.holds(bolt) or not any(map(self.holds,vernier)):return 0.
            lift=self.now(f'cam_{cam}.{s}')['lift']*1e3 if self.on[f'cam_{cam}.{s}'] else 9.;rise=0.
            for p in CAPS[cam,s]:
                ids=PARTS[p]['fasteners'];rise+=min(lift,sum(max(0.,SCREWS[i]['turns']-self.screws[i][0])*SCREWS[i]['pitch'] if self.holds(i) else lift for i in ids)/len(ids))
            out*=max(0.,1-rise/len(CAPS[cam,s])/lift)
        return out
    def charged(self):
        """Whether the turbos can press air into the plenum: one open pipe or a missing blow-off valve lets it all out, and the engine breathes by itself."""
        pipes=[f'boost_pipe_{e}.{s}' for e in ('hot','cold') for s in 'lr']
        return all(self.on[p] and all(map(self.holds,PARTS[p]['fasteners'])) for p in pipes) and self.on['blow_off'] and any(map(self.holds,PARTS['blow_off']['fasteners']))
    def seals(self):
        """The seals with too little clamp, for engine/spec.def: rows of fluid, clamp, area, contact, perimeter, factor, unevenness."""
        rows=[]
        for k,q in SEALED.items():
            ids=TIGHTNESS[k]
            if k[0]!=k[1] and not self.on[k[0]]:
                if self.harm.get(k[0],{}).get('kind')=='lost' and self.on[k[1]]:rows.append((q['bore'],[q['fluid'],0.,1.,0.,1.,0.,q['bore']]))      # an open hole
                continue
            if not self.on[k[1]]:continue
            held=[self.screws[i][1] for i in ids if self.holds(i)];clamp=sum(held)*(math.tau if k[0] in HOSE else 1.)
            if not held:rows.append((q['bore'],[q['fluid'],0.,1.,0.,1.,0.,q['bore']]))
            elif clamp<HALF*sum(CLAMP[i] for i in ids)*(math.tau if k[0] in HOSE else 1.):
                # Clamp is spread evenly; a row with screws missing leaks where they are.
                rows.append((q['gap']*q['perimeter'],[q['fluid'],clamp*len(held)/len(ids),q['area'],q['contact'],q['perimeter'],q['factor'],q['gap']]))
        rows.sort(key=lambda r:-r[0]);rows=[r[1] for r in rows[:24]];return rows
    def gone_joints(self):
        """Joints of the chassis whose parts are all gone."""
        return [j for j,c in JOINED.items() if not any(self.on[p] and self.on[o] for p,o in c) or j.split('.')[0] in IDLE and not self.joint(j)[0]]
    def state_of_slack(self):
        """Changes whenever a slack cluster has moved enough for the car to notice."""
        out=[len(self.slack()),sum(self.on.values())]
        for k in self.slack():
            for i in TIGHTNESS[k]:v=self.screws[i];r=v[1]/CLAMP[i];out.append((v[3]>0 and v[0]>0)*(1+(round(40*r) if r<.1 else round(10*r))))
        out+=[round(8*self.set[a]) for a in CREEP if self.set[a]!=ADJUST[a]['default']];return tuple(out+[round(self.set[a]) for a in TIMING])
    def service(self,e,seconds):
        """Let the running car work on its slack screws. Returns the parts that came off."""
        off=[];e=dict(e,**self.moving_parts());self.noise=noise={}
        for k in list(self.slack()):
            part,onto,_=k;ids=TIGHTNESS[k]
            if not self.on[part] or not self.on[onto]:self.watched=None;continue
            held=[i for i in ids if self.holds(i)];n=len(held);self.strikes(k,held,e,noise)
            if n:
                s=SCREWS[held[0]];clamp=sum(self.screws[i][1] for i in held)*(math.tau if kind_of(part) in ROUND else 1.);low,high,shear,rate=loads(self,k,e);area=threads.stress_area(s['diameter'],s['pitch']);bands=shakes('wheel' if corner(onto)>=0 and place(onto)=='wheel' else place(onto),e)
                r=engine.slack(clamp=clamp,screws=n,mass=VARIANT[part,self.variant[part]]['mass']*CARRIES[k]+EXTRA.get(part,0.) if part!=onto else n*8000*area*1.6*s['length']*1e-3,lever=LEVER[k],shear=shear,pull_low=low,pull_high=high,rate=rate,shake=[a for a,_ in bands],shake_rate=[f for _,f in bands],
                    room=ROOM/2,friction=FRICTION.get(kind_of(part),STATIC_FRICTION),share=threads.SHARE)
                slide,bear,swing,often=r['slide'][0]*seconds,r['bear'][0],r['swing'][0],r['rate'][0];limit=threads.endurance(s['diameter'],s['grade'])
                if slide and part.startswith('cam_sprocket') and rate:          # the cam runs later and later
                    a='cam_timing_'+part[13:];self.stray(a,min(ADJUST[a]['max'],self.set[a]+DRIFT*2*math.degrees(slide/.02)))
                strain=math.sqrt((swing/(2*area))**2+3*(bear/area)**2)
                for i in held:
                    v=self.screws[i]
                    if strain>.1*limit:
                        self.tired[i]=d=self.tired.get(i,0.)+threads.used(strain,limit,often*seconds)
                        if d>=1:self.tired[i]=1.;v[:]=[0.,0.,0.,0.];continue
                    back=SLOW*threads.loosen(slide,s['diameter'],s['lock'])*(1. if v[1]<.5*CLAMP[i] else .35)
                    if back>1e-9:
                        self.run(SCREWS[i],v,-min(back,v[0]))
                        if v[0]<=1e-9:v[:]=[0.,0.,0.,-1.]
            if part!=onto and kind_of(part) not in HANGS and not any(map(self.holds,PARTS[part]['fasteners'])):
                self.tear(part);off.append(part);self.watched=None
            elif not any(map(self.holds,ids)) and k not in self.told:self.told.add(k);off.append(ids[0])
        return off
    def strikes(self,k,held,e,noise):
        """What a loose part does to be heard and felt: (W, Hz, kg) of its blows, from the engine. Without a screw it has a millimetre (estimate)."""
        part,onto,_=k;s=SCREWS[TIGHTNESS[k][0]];bands=shakes('wheel' if corner(onto)>=0 and place(onto)=='wheel' else place(onto),e);low,high,shear,rate=loads(self,k,e)
        clamp=sum(self.screws[i][1] for i in held);room=ROOM if held else .001;mass=VARIANT[part,self.variant[part]]['mass'] if part!=onto else 8000*threads.stress_area(s['diameter'],s['pitch'])*1.6*s['length']*1e-3
        slide=engine.slack(clamp=clamp,screws=max(1,len(held)),mass=mass,lever=LEVER[k],shear=shear,pull_low=low,pull_high=high,rate=rate,shake=[a for a,_ in bands],shake_rate=[f for _,f in bands],
            room=room/2,friction=FRICTION.get(kind_of(part),STATIC_FRICTION),share=threads.SHARE)['slide'][0]
        if slide>0:
            power,hz=engine.blows(mass,slide,room);old=noise.get(part,(0.,0.,0.))
            if power>old[0]:noise[part]=(power,hz,mass)
    def jolt(self,onto):
        """m/s that the faces of a loose joint slide on part `onto`, from the vibration there."""
        e=dict(self.env,**self.moving_parts());return sum(4*min(ROOM/2,a/(math.tau*f)**2)*f for a,f in shakes('wheel' if corner(onto)>=0 and place(onto)=='wheel' else place(onto),e) if f)
    def moving_parts(self):
        slide,_=self.moving(1);return dict(slide=slide or .5,throw=.043,rod=.143,clutch=self.now('clutch')['torque'] if self.on['clutch'] else 0.)
CAPS={(c,s):[p for p in PARTS if p.startswith(f'cam_cap_{c}.') and s in p.partition('.')[2]] for c in ('intake','exhaust') for s in 'lr'}
TIMING=[a for a in ADJUST if a.startswith('cam_timing_')]
DRIFT=.02                                  # share of the slip of a sprocket on its cam that stays: the drive always pulls the same way (estimate)
CREEP=[a['id'] for a in ADJUST.values() if a['lock'] and a['kind']=='thread']
