"""What the engine has to know of every part and screw to work on them while the car moves (engine/hold_*.def). Only data, no law.

Masses, places and threads come from the catalogue. The rest stands here with its source, or marked as an estimate. SI units.
"""
import hashlib,json,math
from pathlib import Path
import numpy as np
import engine,kept
from engine import HELD,HOLD,JOINTS as ENGINE_JOINTS,size
from . import BOOK,threads
from .solids import Solid
from .collision import pin
from .geometry import HINGES
from .tables import *
def kind_of(i):return i.split('.')[0]
def corner(i):t=i.rsplit('.',1)[-1][:2];return CORNERS.index(t) if t in CORNERS else -1
def name_of(s):return s['name'].split(',')[0].rstrip(' 0123456789')
AT={t:HELD[t] for t in HOLD};SIGNAL={k:v.start for k,v in AT['hold_signal'].items()}
def rows(layout,data):
    """Rows of a hold_ table from dicts."""
    out=np.zeros((len(data),size(AT[layout])))
    for r,d in zip(out,data):
        for k,v in d.items():r[AT[layout][k]]=v
    return out
# ---------- screws ----------
# Friction of thread and head: threads.FRICTION. A torque wrench may be 4 % off (ISO 6789-1, class A type II), and the friction of one screw differs from the
# next; together the clamp after tightening by torque scatters by +-17 to 23 % (VDI 2230-1, tightening factor 1.4 to 1.6). Each screw has its own value for good.
SCATTER,WIDEST=.07,.17
# N m that a lock resists turning with, at M8. Nylon ring: ISO 2320 asks for .85 at the first removal; under transverse slip a third of it is left, read from the
# residual clamp in Eccles 2010, fig. 5.5h. Adhesive patch: 13 (estimate, medium threadlocker). Tab and wire: until the metal bends (estimates).
# A helical spring washer adds nothing (Eccles 2010, fig. 5.3b). A pin stops the nut.
# Turns back after which a lock is down to 1/e. Nylon: ISO 2320 asks for .85 N m at the first and .6 at the fifth removal of M8, with some 5 turns in the ring each
# time. A film of adhesive breaks within the first quarter turn, a tab, wire or pin bends away as fast (estimates).
KEEPS=dict(nyloc=57.);BREAKS=.25
# Soft gasket: share of its gain in clamp that a bolt right beside loses, and m over which that fades (estimates; Bickford: 10 to 40 % goes in one round).
GASKET=dict(head_bolts=(.10,.12))
# Friction of thread and head over that of a screw as delivered, lightly oiled at .12: VDI 2230-1 has .14 to .24 for clean dry steel and .08 to .10 with paste.
RUB=dict(dry=1.5,oiled=1.,paste=.75)
LOCKED=dict(none=0.,spring=0.,nyloc=.27,patch=13.,tab=20.,wire=30.,pin=1e4)
HOLE={4:.15e-3,5:.15e-3,6:.2e-3,8:.2e-3,10:.25e-3,12:.5e-3,14:.5e-3}      # m of room all round the shank, ISO 273 fine
CENTRED=set('main_cap rod_cap rim bell hub bearing flywheel clutch crank_pulley crown_wheel drive_shaft steering_wheel'.split());FIT=3e-5      # these sit on a spigot, a spline, ring dowels or in a register and have only its fit, m (H7/g6 on 100 mm)
FLATTEN=8e-6                             # m that new faces lose: 3 um in the thread, 3 under the head, 2 between the parts (VDI 2230-1, table 5, Rz below 10 um)
BAND=2*math.pi                           # a clamp round a hose presses all round with 2 pi times its pull
# Friction of the clamped faces: dry steel and alloy; a diamond coated shim, as racing engines have behind crown wheel and cam sprockets (3M names up to .65).
DRY=.15;SHIM=dict(crown_wheel=.5,cam_sprocket_intake=.5,cam_sprocket_exhaust=.5)
CONES=math.pi/math.tan(math.radians(20+8.5))/DRY      # a V clamp draws two flanges with cones of 20 degrees together: they hold like faces with this much friction
ROUND=dict(coolant_pipes=(BAND,.0175),boost_pipe_hot=(BAND,.03),boost_pipe_cold=(BAND,.03),air_filter=(BAND,.05),downpipe=(CONES,.045))
BALL=1e-3                                  # m, pressed ring of the bolts of a drop link: they hold the ball of a rod end, which turns freely
BALLS={'Upper drop link bolt','Lower drop link bolt'}      # what a clamp closes round: grip over its pull, radius in m (estimates)
IDLE=set('seat tank battery column sump exhaust intake cooler gearbox diff'.split())      # joints that the engine only opens and closes; what they hold moves as parts
IDS=list(SCREWS);SPOT={i:n for n,i in enumerate(IDS)};SPOTS={f'{k}.{n}':v.start+n for k,v in ENGINE_JOINTS.items() for n in range(v.stop-v.start)}
def scatter(seed,i):
    """Clamp of screw i over what its torque should give: its own friction and the wrench."""
    h=hashlib.blake2b(f'{seed}:{i}'.encode(),digest_size=16).digest();a,b=(int.from_bytes(h[k:k+8],'big')/2**64 for k in (0,8));return 1+max(-WIDEST,min(WIDEST,SCATTER*math.sqrt(-2*math.log(max(a,1e-12)))*math.cos(math.tau*b)))
# ---------- fittings ----------
# A door hangs by two hinge leaves with two bolts each on their pins, its latch round a striker with two bolts, a seal and its check strap. Loads of hinge and latch:
# FMVSS 206, 11 kN along and 8.9 kN across the car. Seal of 280 N in all, 4 mm pressed, of rubber with a loss factor of .3 (at the 8 Hz of a 25 kg door on it 6 ms behind), and 70 degrees of opening: estimates; so are the pins, 10 mm thick in 30 mm of bush, and the bar, 12 mm in 12 mm of latch.
# Its rivet and the box in which it slides are tight and take .1 N m each to turn (estimate).
# The strap goes from a bracket on the pillar through a box in the door, 28 cm behind the hinge. It is a steel strip (S355: 355 and 490 MPa) of 16 x 2.5 mm with a hole of 6.5 mm for the rivet
# of its bracket. The two screws of the box pull on 1.2 mm of alloy sheet (EN AW-6016 T6: 120 and 230 MPa); sheet lets a head through at
# .6 pi d t fu (EN 1993-1-8, table 3.4), d = 10.5 mm. The weaker of the two yields and breaks. A strip with a hole is detail 90 of EN 1993-1-9: it stands a
# swing of 90 MPa 2 million times. Its sizes are estimates. Its screws and those of the latch are screws like all others.
STRAP=(.016-.0065)*.0025;THROUGH=2*.6*math.pi*.0105*.0012
STRAP_YIELD=min(355e6*STRAP,THROUGH*120e6);STRAP_BREAKS=min(490e6*STRAP,THROUGH*230e6)
# New bushes are pressed on their pins and the latch grips its bar with a wedge: play of .02 mm along and across and .1 mm (estimates). A door with more would rattle.
class Fitting:
    """What a door brings along that stays on the car: `pieces`, each with its screws, its mass in kg and half its size in m. The sizes and masses are estimates."""
    def __init__(self,door,s):
        p=PARTS[door]['fasteners'];pos=lambda ids:np.mean([SCREWS[i]['pos'] for i in ids],0);self.door,self.side=door,s;self.strap,self.latch=(door.replace('door',k) for k in('door_strap','door_latch'));bolt=PARTS[self.strap]['fasteners'][2:]
        leaf=(.025,.04,.0064);self.pieces=[(f'{door}:upper hinge',p[2:4],.4,leaf),(f'{door}:lower hinge',p[:2],.4,leaf),(f'{door}:striker',p[4:6],.4,(.0064,.04,.025)),(f'{self.strap}:arm',bolt,.25,(.012,.02,.02))]
        x,z=pin(BOOK,door);self.pins=[np.array([x,pos(ids)[1],z]) for _,ids,*_ in self.pieces[:2]];self.bar=pos(p[4:6]);self.end=pos(bolt)+(.024*s,0,0);self.box=np.array(PARTS[self.strap]['pos'],float)      # the rivet on which the strap turns
    def ties(self,at):
        d,t=at[self.door],at['tub'];s=self.side;out=[dict(kind=0,b=d,a=at[n],at=q,axis=(0,1,0),room=2e-5,reach=5e-5,rate=3e7,**{'yield':8e3},strength=11e3,rod=.005,bush=.03) for (n,*_),q in zip(self.pieces,self.pins)]
        out.append(dict(kind=0,b=at[self.latch],a=at[self.pieces[2][0]],at=self.bar,axis=(0,0,1),room=1e-4,reach=.015,rate=3e7,**{'yield':7e3},strength=8.9e3,open=1,rod=.006,bush=.012))
        size,c=BOOK.box[self.door];out+=[dict(kind=2,b=d,a=t,at=(c[0],c[1]+y*size[1]/2,c[2]+z*size[2]/2),axis=(s,0,0),room=.004,reach=.004,rate=70/.004,lag=6e-3,**{'yield':1e30},strength=1e30) for y in(-1,1) for z in(-.9,.8)]
        p,q=self.box,self.end;c,w=math.cos(HINGES[self.door][2]),s*math.sin(abs(HINGES[self.door][2]));r=p-self.pins[0];open_=self.pins[0]*(1,0,1)+(r[0]*c-r[2]*w,p[1],r[2]*c+r[0]*w)      # where the box is when the door is wide open
        return out+[dict(kind=1,b=at[self.strap],a=at[self.pieces[3][0]],at=p,to=q,axis=(0,1,0),reach=np.linalg.norm(open_-q),rod=.1,rate=1e6,**{'yield':STRAP_YIELD},strength=STRAP_BREAKS,area=STRAP,limit=45e6)]
FITTINGS=[Fitting('door.l',1),Fitting('door.r',-1)]
def fittings():
    """The hinge leaves, strikers and straps for the picture, as the catalogue describes a part (sizes are estimates)."""
    out=[]
    for f in FITTINGS:
        for (n,ids,*_),pin_ in zip(f.pieces,[*f.pins,None,'strap']):
            at=[np.array(SCREWS[i]['pos']) for i in ids];c=np.mean(at,0);heads=[dict(shape='tube',**{'from':[*(p-c)],'to':[*(p-c+(np.array([-.007*f.side,0,0]) if pin_ is None or isinstance(pin_,str) else np.array([0,0,-.007])))]},radius=.0065,inner=.001,finish='black') for p in at]
            if isinstance(pin_,str):to=f.box-c;shape=[dict(shape='plate',size=[.005,.05,.045],at=[0,0,0],finish='black'),dict(shape='plate',size=[.024,.03,.012],at=[.012*f.side,0,0],finish='black'),dict(shape='tube',path=[[.024*f.side,0,0],[*to],[*(to+(-.004*f.side,0,-.11))]],radius=.005,finish='steel')]
            elif pin_ is None:shape=[dict(shape='plate',size=[.005,.085,.034],at=[0,0,0],finish='steel'),dict(shape='tube',path=[[0,-.018,.0],[.034*f.side,-.018,0],[.040*f.side,-.012,0],[.040*f.side,.012,0],[.034*f.side,.018,0],[0,.018,0]],radius=.0055,finish='steel')]
            else:shape=[dict(shape='plate',size=[.05,.11,.006],at=[0,0,0],finish='black'),dict(shape='plate',size=[.012,.05,abs(pin_[2]-c[2])+.01],at=[pin_[0]-c[0],0,(pin_[2]-c[2])/2],finish='black'),dict(shape='tube',**{'from':[pin_[0]-c[0],-.032,pin_[2]-c[2]],'to':[pin_[0]-c[0],.032,pin_[2]-c[2]]},radius=.009,inner=.001,finish='steel')]
            out.append(dict(id=n,pos=c.round(4).tolist(),rot=[0,0,0],mesh=dict(shape='group',parts=[{k:np.round(v,4).tolist() if k in('from','to','path','at') else v for k,v in s.items()} for s in shape+heads])))
    return out
# The glass of a door runs in a rubber channel at its front and rear edge, free to go up and down (estimates).
RAILS=[dict(kind=0,b=f'window.{s}',a=f'door.{s}',at=np.array(BOOK.box[f'window.{s}'][1])+(0,0,z),axis=(0,1,0),room=5e-4,reach=.4,rate=2e5,**{'yield':1.5e3},strength=3e3,open=1) for s in 'lr' for z in(-.55,.55)]
# Pins that keep a part from turning on its one bolt: 6 mm of steel in a bore (estimates).
RAILS+=[dict(kind=0,b=i,a='block',at=np.array(SCREWS[PARTS[i]['fasteners'][0]]['pos'])+d,axis=(0,0,1),room=2e-5,reach=.006,rate=5e7,**{'yield':8e3},strength=1.3e4,open=1) for i,d in (('drive_belt',(-.045,-.04,0)),)]
# A brake pad slides between two faces of its caliper, with .3 mm of room, away from the axle and towards it. Its pin keeps it from doing that; without the
# pin the rim stops it on the outside and the bell of the disc on the inside, after 8 mm (estimates).
def outward(i,c):v=np.subtract(BOOK.box[i][1],BOOK.box[f'disc.{c}'][1]);v[0]=0;return v/np.linalg.norm(v)
RAILS+=[dict(kind=0,b=f'pad_{s}.{c}',a=f'caliper.{c}',at=BOOK.box[f'pad_{s}.{c}'][1],axis=outward(f'pad_{s}.{c}',c),room=3e-4,reach=.008,rate=5e7,**{'yield':2e4},strength=4e4,rod=.02,bush=.04) for s in('inner','outer') for c in CORNERS]
# A shaft in its bearings. Drawn they stand in each other, so this says where they meet: half the clearance across (.05 mm in the engine's bearings, .06 in those of the
# cams), and along the shaft the end float. The part that is put on last is b. The rate is that of a steel journal on its thin shell (estimate).
def bore(b,a,at,d,width,room,reach):return dict(kind=3,b=b,a=a,at=at,axis=(0,0,1),room=room,reach=reach,rate=1e8,**{'yield':1e30},strength=1e30,rod=d/2,bush=width)      # neither shaft nor shell tears here
def bores():
    mid=lambda i:np.array(BOOK.parts[i]['pos'],float);out=[]
    for n in range(1,6):
        at=mid('crankshaft')*(1,1,0)+mid(f'main_cap.{n}')*(0,0,1)
        for b,a in ((f'main_cap.{n}','crankshaft'),('crankshaft',f'main_shell.{n}u'),(f'main_shell.{n}l','crankshaft')):out.append(bore(b,a,at,.060,.022,2.5e-5,.0006 if b!=f'main_cap.{n}' else .02))
    out+=[bore('crankshaft','thrust_washer.'+e,mid('thrust_washer.'+e),.060,.0023,.002,1.5e-4) for e in 'fr']
    out+=[bore('thrust_washer.'+e,'block',mid('thrust_washer.'+e),.086,.0023,2e-4,5e-5) for e in 'fr']      # each lies in a recess of the block
    for n in range(1,9):
        shell=np.mean([mid(f'rod_shell.{n}{h}') for h in 'ul'],0)
        for b,a in ((f'rod_cap.{n}','crankshaft'),(f'con_rod.{n}','crankshaft')):out.append(bore(b,a,shell,.050,.017,2.5e-5,.0003))
    for i in PARTS:
        if kind_of(i) in('cam_cap_intake','cam_cap_exhaust'):cam=kind_of(i).replace('_cap','')+'.'+i.rsplit('.',1)[1][0];out.append(bore(i,cam,mid(cam)*(1,1,0)+mid(i)*(0,0,1),.026,.022,3e-5,.0003))
    return out
RAILS+=bores()
BORNE={i:n for f in FITTINGS for n,ids,*_ in f.pieces for i in ids}                          # screw -> the fitting that it holds
NAMES=list(PARTS)+[n for f in FITTINGS for n,*_ in f.pieces];ROW={i:n for n,i in enumerate(NAMES)};OWNER=[i.split(':')[0] for i in NAMES]
# ---------- where a part belongs ----------
ROOT={'tub':0,'block':5,**{'upright.'+c:1+k for k,c in enumerate(CORNERS)}}
def hosts(i):return [SCREWS[f]['onto'] for f in PARTS[i]['fasteners'] if SCREWS[f]['onto']!=i]
def under(i):return next(iter(hosts(i)+PARTS[i]['needs']),None)
def base(i,seen=()):
    if i in ROOT:return ROOT[i]
    n=under(i);return 0 if n is None or n in seen else base(n,(*seen,i))
# The bearings of an anti-roll bar are a joint of the engine too, but neither clamps nor bar go anywhere in it.
STAYS=IDLE|{'arb_mount'}
def driven(i):
    """Whether a joint of the engine moves this part, or nothing bears it."""
    return under(i) is None or any((j:=SCREWS[f]['joint']) and j.split('.')[0] not in STAYS and not j.startswith('aero') and SCREWS[f]['onto']!=i for f in PARTS[i]['fasteners'])
BASE={i:base(i) for i in PARTS};FIXED={i for i in PARTS if driven(i)}
# What sits on what. A part without screws of its own is clamped in such a stack by the screws of others; the engine finds them (Holding::find_pinches).
STACK=[(i,n) for i in PARTS for n in PARTS[i]['needs']]
# These need no clamp to stay: pressed in, wedged, clipped, or locked by a part that is. A valve hangs in its guide by its two keepers, with spring and retainer
# between; a perch is itself a thread on the damper, which its ring only keeps from turning; the shafts of the gearbox run in bearings that are no parts of the list.
FITS=set('core_plug oil_plug head_dowel crank_seal valve_seat valve_seal valve keeper retainer valve_spring spring_seat piston wrist_pin pin_clip ring_oil ring_second ring_top perch input_shaft output_shaft'.split())
CARGO=dict(fuel_tank=29.,driver_seat=75.,sump=7.,gear_case=20.)      # kg of fuel, driver, oil and gears that hang on the part as well
# Share of its weight that the screws of a part bear. The rest hangs on splines, guides, clips and cable ties, which stay (estimates).
BEARS=dict(gear=.1,pad_inner=.2,pad_outer=.2,loom=.2)
# ---------- what else holds a part ----------
# Hoses and plugs that are no parts of their own keep hold of these when their screws are gone: free length in m, pull at which that lets go in N (estimates: a
# plug 80, a hose with its spring clip 300, a pipe 2,000). Cables under a nut hold as long as the nut does. Whatever hangs on a hose or pipe of the parts list hangs on the screws of that.
CORD={**dict.fromkeys('infotainment airbags ecu chassis_computer yaw_sensor wheel_sensor speaker alarm window_lift radiator_fan coil'.split(),(.15,80.)),'loom':(.05,800.),'battery':(.10,2000.),'alternator':(.1,2000.),'starter':(.1,2000.),
    **dict.fromkeys('climate_unit climate_compressor condenser side_radiator gear_oil_cooler reservoir_front reservoir_rear power_steering lift_system fuel_pump fuel_regulator injector'.split(),(.10,300.)),
    **dict.fromkeys('abs_unit fuel_rail master_front master_rear'.split(),(.05,2000.))}
NUTS={'battery':('Positive terminal nut','Negative terminal nut'),'alternator':('Charge cable nut',),'starter':('Starter cable nut',)}
def cords():
    """The ropes of CORD, one for each nut that holds one: part names, and the row of the nut."""
    return [dict(kind=1,b=i,a=under(i),at=BOOK.box[i][1],to=BOOK.box[i][1],axis=(0,1,0),reach=r,rate=2e4,strength=n,by=by,**{'yield':1e30}) for i in PARTS if (c:=CORD.get(kind_of(i))) for r,n in [c]
        for by in ([1+SPOT[f] for f in PARTS[i]['fasteners'] if SCREWS[f]['name'] in NUTS[i]] if i in NUTS else [0])]
# What a housing closes round: the box that holds all of it.
INSIDE={'block':'main_cap rod_cap oil_jet oil_pump oil_pickup chain_tensioner chain_guide timing_chain flywheel clutch cam_sprocket_intake cam_sprocket_exhaust'.split(),'gear_case':'gear shift_forks crown_wheel diff_plates'.split(),
    'tub':'seats driver_seat harness dashboard mats extinguisher battery_cover headliner infotainment airbags climate_unit pedal_box balance_bar steering_wheel firewall insulation'.split(),'head.l':('cam_cap_intake.l','cam_cap_exhaust.l'),'head.r':('cam_cap_intake.r','cam_cap_exhaust.r'),
    **{f'door.{s}':(f'door_beam.{s}',f'door_strap.{s}',f'door_latch.{s}',f'window_lift.{s}',f'speaker.{s}',f'window.{s}') for s in 'lr'},**{f'caliper.{c}':(f'pad_inner.{c}',f'pad_outer.{c}') for c in CORNERS}}
def belongs(i,names):return any(i==n or kind_of(i)==n or i.startswith(n) and '.' in n for n in names)
# ---------- what the running car does to a part ----------
# N, N m or m2 for each unit of a signal of the engine (hold_signal.def). Areas, radii and the loads marked so are estimates for a 4 litre V8.
PORTS=dict(header=('exhaust',.0064),intake_manifold=('boost',.012),plenum=('boost',.012),throttle_body=('boost',.005),blow_off=('boost',.002),boost_pipe_hot=('boost',.0028),boost_pipe_cold=('boost',.0028))      # m2 that the gas pushes on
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
CIRCUIT={'front':0,'rear':2}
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
# What crosses the joint of a cylinder head, m2 and m of edge: twelve holes of 10 mm for the coolant, one of 6 mm for the oil that goes up to the cams (estimates).
def passages(n,d):return n*math.pi/4*d*d,n*math.pi*d
LID_WATER,LID_OIL=passages(12,.010),passages(1,.006)
TIGHTNESS={}                               # (part, onto, name) -> screws: one row of equal screws between two parts
for _i,_s in SCREWS.items():
    if not _s['joint'] or _s['joint'].split('.')[0] in IDLE:TIGHTNESS.setdefault((_s['part'],_s['onto'],name_of(_s)),[]).append(_i)
SEALED={k:q for k,ids in TIGHTNESS.items() if (q:=seal_of(ids[0]))}
FLUID=('oil','crankcase','water','fuel','line','line','line','line','crankcase')      # signal of the engine for each fluid of a seal
def loads():
    """The pushes of the running car on parts and screws: rows of hold_push.def, with part names and screw ids."""
    out=[];x_,y_,z_=np.eye(3)
    def push(part,signal,force=(0,0,0),moment=(0,0,0),nth=0,air=0,screw=None):
        if screw is None and part not in PARTS:return
        out.append(dict(piece=-1 if screw else ROW[part],screw=SPOT[screw] if screw else -1,signal=SIGNAL[signal]+nth,air=air,force=force,moment=moment))
    def between(part,host,signal,force=(0,0,0),moment=(0,0,0),**k):
        """A load inside the machine: what it does to a part, its host feels the other way round."""
        push(part,signal,force,moment,**k);f=-np.array(force,float);push(host,signal,f,np.cross(np.subtract(BOOK.box[part][1],BOOK.box[host][1]),f)-np.array(moment,float),**k)
    axis=lambda i:np.array(SCREWS[PARTS[i]['fasteners'][0]]['axis'])
    for i in PARTS:
        k=kind_of(i)
        if k=='clutch':push(i,'torque',moment=z_);between(i,'flywheel','clutch',axis(i))         # its cover holds the diaphragm spring
        elif k=='crank_pulley':push(i,'running',moment=20*z_)                 # belt and twist of the nose (estimate)
        elif k in('cam_sprocket_intake','cam_sprocket_exhaust'):push(i,'running',moment=25*z_)      # valve springs to and fro (estimate)
        elif k in('cam_cap_intake','cam_cap_exhaust'):push(i,'running',1500*axis(i))      # valve springs of one cylinder at full lift (estimate)
        elif k=='main_cap':push(i,'saddle',2.42e-3*axis(i));push(i,'lean',2.2e-3*x_);push(i,'slide',.27*axis(i)*(i=='main_cap.3'))      # what engine_bearing() says of these bearings, see test_caps; the middle one has the next pistons stop together
        elif k=='rod_cap':between(i,'con_rod.'+i.split('.')[1],'slide',1.82*axis(i))      # piston, rod and their second order as they stop at the top
        elif k=='plug':push(i,'fire',1.3e-4*axis(i))
        elif k=='injector':push(i,'fire',5e-5*axis(i))
        elif k in('chain_tensioner','chain_guide'):push(i,'running',300*x_)         # half the swing of the chain pull (estimate)
        elif k in('alternator','drive_belt','climate_compressor'):push(i,'running',250*x_)      # swing of the belt pull (estimate)
        elif k in('shift_forks','shifter'):between(i,'gear_case','shift',1500*z_)           # each change of gear (estimate)
        elif k=='pedal_box':push(i,'pedal',z_)
        elif k in('master_front','master_rear'):push(i,'line',3.3e-4*axis(i),nth=CIRCUIT[k[7:]])
        elif k=='steering_column':push(i,'running',100*x_)
        elif k=='gear_case':push(i,'torque',moment=z_);push(i,'axle',moment=-x_)      # shafts and gears turn against their housing
        elif k=='crown_wheel':between(i,'diff','axle',moment=x_)
        elif k=='diff_carrier':between(i,'gear_case','axle',.25/.09*axis(i))                # a quarter of the tooth load at a radius of 90 mm pushes sideways (estimate)
        if k in PORTS:push(i,PORTS[k][0],PORTS[k][1]*axis(i))
    for n,s in enumerate('lr'):between(f'head.{s}','block','lid',np.array(SCREWS[PARTS[f'head_bolts.{s}']['fasteners'][0]]['axis']),nth=n)      # the gas lifts the head and presses as hard on the pistons
    for (part,onto,_),q in SEALED.items():
        ids=TIGHTNESS[part,onto,_];n=len(ids)
        for f in ids:push(None,FLUID[q['fluid']],np.array(SCREWS[f]['axis'])*q['area']/n,nth=max(0,q['fluid']-4) if q['fluid']<8 else 0,screw=f)
    for n,f in enumerate(FITTINGS):
        for k,e in enumerate((x_,y_,z_)):push(f.door,'blow',e,nth=3*n+k,air=1)
    return rows('hold_push',out)
# ---------- shapes ----------
MESHED=json.loads((Path(__file__).resolve().parent/'collision.json').read_text(encoding='utf-8'))
FEW=6                                      # pieces of a catalogue part that count, the largest first
def body_of(m):return m['shell'] if 'shell' in m else dict(m,parts=[body_of(x) for x in m['parts'] if not x.get('arm')]) if 'parts' in m else m      # without what slides through it and turns with the other side, see Fitting
def opened(i,boxes):
    """The boxes of a door with the opening through which the arm of its strap goes: the arm stands on the pillar between the panels of the door, which goes past it when it falls out."""
    for f in FITTINGS:
        if f.door!=i:continue
        n,ids,_,half=f.pieces[3];c=np.mean([SCREWS[k]['pos'] for k in ids],0)-.0064*np.array(SCREWS[ids[0]]['axis']);low,high=c-np.array(half)-.05,c+np.array(half)+.05;out=[]      # room for a door that sinks and leans
        for b in boxes:
            a,e=np.array(b[:3])-b[3:],np.array(b[:3])+b[3:]
            if (a[1:]>=high[1:]).any() or (e[1:]<=low[1:]).any() or (a[0]-c[0])*f.side>0:out.append(b);continue      # beside it, or outside of it
            for k in (2,1):
                for x,y in ((a[k],low[k]),(high[k],e[k])):
                    if y-x>.01:p,q=a.copy(),e.copy();p[k],q[k]=x,y;out.append([*(p+q)/2,*(q-p)/2])
                a[k],e[k]=max(a[k],low[k]),min(e[k],high[k])
        return out
    return boxes
def drawn(names):
    """The metal of these parts as the model of the car shows it, in their first version."""
    from masses import drawn as model
    m=model();return [np.concatenate([f for only,f in m[i] if not only or PARTS[i]['variants'][0]['id'] in only] or [m[i][0][1]]) for i in names]
def shapes():
    glb=(Path(__file__).resolve().parent.parent/'race/assets/car.glb').read_bytes();shown={x.get('extras',{}).get('part') for x in json.loads(glb[20:20+int.from_bytes(glb[12:16],'little')])['nodes'] if 'mesh' in x};seen=[i for i in PARTS if i in shown]      # what the model shows touches others as it is drawn, not as the boxes round it
    engine.metal(hashlib.sha256(glb+repr([(i,PARTS[i]['variants'][:1]) for i in seen]).encode()).hexdigest()[:16],lambda:drawn(seen))
    return kept.table('shapes',lambda:dict(rows=hulls(seen)))['rows']
def hulls(seen):
    """Rows of the simple shapes that stand for each part."""
    out=[];one=np.eye(3).ravel()
    for n,i in enumerate(seen):s,c=BOOK.box[i];out.append(dict(piece=ROW[i],kind=3,at=c,half=np.maximum(np.array(s)/2,1e-3),turn=one,metal=n))
    for i,p in PARTS.items():
        if i in MESHED:out+=[dict(piece=ROW[i],kind=0,at=b[:3],half=b[3:],turn=one) for b in opened(i,MESHED[i])];continue
        found=[];p=dict(p,mesh=body_of(p['mesh']))
        for f,axis,at in Solid(p).all:
            if hasattr(f,'cylinder'):c,d,r,l,_=f.cylinder;y=axis@d;x=np.cross(y,(1,0,0) if abs(y[0])<.8 else (0,0,1));x/=np.linalg.norm(x);turn=np.array([x,y,np.cross(x,y)]);found.append((r*r*l*math.pi,dict(kind=1,at=axis@c+at,half=(r,l/2,r),turn=turn)))
            elif hasattr(f,'box'):h,c,t=f.box;found.append((8*np.prod(h),dict(kind=0,at=axis@c+at,half=np.maximum(h,5e-4),turn=(axis@t).T)))
        turn=Solid(p).turn;at=np.array(p['pos'],float)
        for _,d in sorted(found,key=lambda x:-x[0])[:FEW]:out.append(dict(d,piece=ROW[i],at=turn@d['at']+at,turn=(np.asarray(d['turn'])@turn.T).ravel()))
        if not found:s,c=BOOK.box[i];out.append(dict(piece=ROW[i],kind=0,at=c,half=np.maximum(np.array(s)/2,1e-3),turn=one))
    for f in FITTINGS:
        for n,ids,_,half in f.pieces:out.append(dict(piece=ROW[n],kind=0,at=np.mean([SCREWS[i]['pos'] for i in ids],0)-.0064*np.array(SCREWS[ids[0]]['axis']),half=half,turn=one))
    for i,names in INSIDE.items():
        b=[BOOK.box[n] for n in PARTS if belongs(n,names)]+([BOOK.box[i]] if i!='tub' else [])
        low=np.min([np.array(c)-np.array(s)/2 for s,c in b],0)-.01;high=np.max([np.array(c)+np.array(s)/2 for s,c in b],0)+.01;out.append(dict(piece=ROW[i],kind=2,at=(low+high)/2,half=(high-low)/2,turn=one))
    return rows('hold_shape',out)
# ---------- the tables of one car ----------
# Modulus of what a screw clamps, by what the part is made of, Pa: steel unless named (usual values; parts of the car model are sheet and castings of light alloy or carbon).
# In plastic and rubber a screw presses on a steel sleeve in the hole, 1.5 d wide outside (estimate): over 1.7 d of grip the shank feels .29 of a pull, as with a cone of 70 GPa.
UNDER=dict(alloy=70e9,cast=70e9,glb=70e9,carbon=60e9,iron=110e9,titanium=114e9,copper=120e9,ceramic=300e9,plastic=70e9,rubber=70e9,steel=205e9,black=205e9,gold=205e9,red=205e9,blue=205e9)
# Painted and anodised parts whose colour does not say what they are made of: forged and cast light alloy.
PAINTED=dict.fromkeys('rim bell caliper perch radiator side_radiator oil_cooler starter ecu chassis_computer cam_cover shifter wing_post power_steering'.split(),'alloy')
def finish(m):return m.get('finish') or (finish(m['parts'][0]) if m.get('parts') else 'glb' if 'glb' in m else None)
def screw_rows():
    """The part of hold_screw.def that never changes."""
    out=[];joint={i:(j,n) for j,c in JOINED.items() for n,ids in enumerate(c.values()) for i in ids}
    for i,s in SCREWS.items():
        d,p=s['diameter'],s['pitch'];lock=LOCKED[s['lock']]*(d/8)**(2 if s['lock']=='nyloc' else 3);into=kind_of(s['part']) if s['part']==s['onto'] else None
        fit=BORNE.get(i);band,wide=ROUND.get(kind_of(s['part']),(1.,0.)) if 'clamp' in s['name'].lower() else (1.,0.)
        if s['part'].startswith('tyre'):into,fit='valve',s['onto']                          # the nut on a valve stem holds the valve in the rim, not the tyre
        out.append(dict(part=ROW[fit or s['part']],host=ROW[s['onto']],joint=SPOTS[s['joint']] if s['joint'] else -1,at=s['pos'],axis=s['axis'],diameter=d*1e-3,pitch=p*1e-3,area=threads.stress_area(d,p),
            modulus=threads.GRADES[s['grade']][2]*1e9,under=UNDER.get(PAINTED.get(kind_of(s['part'])) or finish(PARTS[s['part']]['mesh']),110e9),length=s['length']*1e-3,rate=s['clampPerTurn']/(p*1e-3),**{'yield':s['yield']},ultimate=s['ultimate'],endurance=threads.endurance(d,s['grade']),room=s['breakTurns'],seat=s['turns'],friction=threads.FRICTION,
            hole=0. if into else FIT if kind_of(s['part']) in CENTRED else HOLE.get(int(d),.5e-3),lock=lock,flatten=FLATTEN,band=band,ring=BALL if s['name'] in BALLS else wide,stick=SHIM.get(kind_of(s['part']),DRY),want=CLAMP[i],keeps=KEEPS.get(s['lock'],BREAKS),**dict(zip(('gives','fades'),GASKET.get(kind_of(s['part']),(0.,.12)))),good=1.,done=1.,locked=1.,rub=1.,thread=1.))
    return rows('hold_screw',out)
SCREW_ROWS=screw_rows();PUSHES,SHAPES=loads(),shapes();CLUSTERS=[(j,ids) for j,c in JOINED.items() for ids in c.values()];S=AT['hold_screw'];STATE_AT=slice(S['turns'].start,S['pressed'].stop)
for _n,(_j,_ids) in enumerate(CLUSTERS):
    for _i in _ids:SCREW_ROWS[SPOT[_i],S['row'].start]=_n
for _i in IDS:
    if not SCREWS[_i]['joint']:SCREW_ROWS[SPOT[_i],S['row'].start]=-1
def of_joint(j):
    """Rows of the screws of one joint, with its clusters counted from 0, and the ids."""
    ids=[i for c in JOINED[j].values() for i in c];a=SCREW_ROWS[[SPOT[i] for i in ids]].copy();a[:,S['row'].start]=[n for n,c in enumerate(JOINED[j].values()) for _ in c];return ids,a
JOINT_ROWS={j:of_joint(j) for j in JOINED}
