"""Wear and maintenance: how fast each part ages, what that does to the car, and what the service book says.

The engine adds up what a drive puts the parts through (engine/ageing.cpp): heat, turns, slide, load cycles. Here each sum uses up a share of a part's
life, and a worn part changes the numbers that the engine drives with. Nothing fails by chance: a part gives way when its life is used up.
Lives are in hours at the pace of the reference lap, about 150 km each. They are estimates, held against a few published overhaul
intervals of GT race cars, see engine/NOTES.md. AGEING is the one factor for the pace of the game; 1 is real.
"""
import functools, math, os, time
from contextlib import contextmanager
from internals import draw,OIL_HOT
import json
import numpy as np
import engine
from native import lib,ok
from parts.tables import *
from parts import geometry as geo
AGEING=float(os.environ.get('SLIPSTREAM_AGEING') or 10.)      # each kilometre driven ages the car like this many. Tread, pads, disc thickness and rubber wear in the engine at the real rate
PACE=150.                                                     # km an hour on the reference lap
def kind_of(i):return i.split('.')[0]
# Sums of one hour of the reference lap: standard car, dry, Push, 20.6 km in 497 s. Lists are per corner, side, link or gear. First and second gear are given as much as a start needs.
REFERENCE=dict(run_time=3600.,distance=150e3,crank_turns=4.04e5,oil_heat=5360.,coolant_heat=3240.,exhaust_heat=4420.,ring_work=8.47e10,rod_cycles=8.39e4,pressure_cycles=8.2e4,fuel_used=60.6,air_used=773.,
    turbo_slide=1.58e5,clutch_work=1.39e6,gear_load=[500.,500.,2160.,5370.,7480.,4500.,2610.],shift_work=[6400.,6400.,3.42e4,5.28e4,3.6e4,1.62e4,3560.],final_load=1.66e4,diff_work=5.56e5,shaft_load=1.97e4,
    bearing_load=[3e5,3e5,7e5,7e5],hub_load=[6e6,6e6,3e7,3e7],joint_work=[15500.,15700.,7400.,7350.,7300.]*2+[12900.,14900.,14400.,14600.,4000.]*2,damper_work=[1.29e5]*2+[2.38e5]*2,damper_slide=[168.]*2+[212.]*2,
    spring_load=[3350.]*2+[11900.]*2,rack_work=2.89e5,mount_load=1240.,rubber_heat=1400.,disc_swings=[1.2]*2+[.9]*2,fluid_heat=1480.,line_work=[2.7e9]*2+[3.04e9]*2,starts=1.)
# kind: ({sum: hours}, share of the life at which the manual renews it, what happens at the end, what is felt before). Several sums add. `starts` counts starts, not hours.
# Ends: a verb phrase, and with it the part is broken; a word in ENDS does something else; None: it only gets worse.
LIVES=dict(
    # engine
    engine_oil_type=({'oil_heat':14.,'fuel_used':30.},.7,None,'thinner oil with less additive: the bearings lose their film and wear, and so does all that slides'),
    oil_filter=({'crank_turns':20.},.5,None,'less oil pressure, and once it is full the oil goes round it unfiltered'),
    plug=({'crank_turns':25.},.6,None,'the gap grows and its edges get round: it asks more of the coil and misfires under boost once that is tired too'),
    coil=({'coolant_heat':300.},.6,'has died','less voltage: worn plugs misfire under boost, then a dead cylinder'),
    injector=({'fuel_used':200.},.5,None,'less fuel at full power'),
    valve_seat=({},.5,None,'the valves sink, their lash closes'),
    valve_seal=({'oil_heat':120.},.6,None,'the engine burns oil'),
    valve_spring=({'crank_turns':90.},.6,'has broken','less spring load, so the valves float earlier; a broken one drops its valve'),
    retainer=({'crank_turns':400.},.5,'has cracked','the valve drops'),keeper=({'crank_turns':400.},.5,'has cracked','the valve drops'),
    shim=({'crank_turns':300.},.5,None,'more valve lash'),tappet=({'crank_turns':250.},.5,None,'more valve lash'),
    cam_intake=({'crank_turns':300.},.5,None,'less valve lift, less power'),cam_exhaust=({'crank_turns':300.},.5,None,'less valve lift, less power'),
    cam_cap_intake=({'crank_turns':500.},.5,None,'oil leaks past the camshaft, less oil pressure'),cam_cap_exhaust=({'crank_turns':500.},.5,None,'oil leaks past the camshaft, less oil pressure'),
    cam_sprocket_intake=({'crank_turns':300.},.5,None,'late cams'),cam_sprocket_exhaust=({'crank_turns':300.},.5,None,'late cams'),
    timing_chain=({'crank_turns':150.},.6,'chain','it gets longer and the cams run late; when it breaks, the valves hit the pistons'),
    chain_tensioner=({'crank_turns':200.},.6,None,'late cams'),chain_guide=({'crank_turns':150.},.6,None,'late cams'),
    ring_top=({'ring_work':400.},.15,None,'blow-by: less compression and power'),ring_second=({'ring_work':400.},.15,None,'blow-by: less compression and power'),
    ring_oil=({'ring_work':300.},.2,None,'the engine burns oil'),
    block=({'ring_work':600.},.3,None,'wider bores, so wider ring gaps'),
    piston=({'pressure_cycles':200.,'ring_work':400.},.45,'rod','it cracks and takes its rod along'),
    con_rod=({'rod_cycles':150.},.45,'rod','it breaks and goes through the block'),rod_cap=({'rod_cycles':150.},.45,'rod','it breaks and lets the rod go'),
    wrist_pin=({'pressure_cycles':500.},.2,None,'knocks'),
    crankshaft=({'crank_turns':350.},.3,'has broken','wider bearings'),
    main_shell=({'crank_turns':100.},.6,'seize','oil pressure falls, then the bearing seizes'),rod_shell=({'crank_turns':100.},.6,'seize','oil pressure falls, then the bearing seizes'),
    thrust_washer=({'crank_turns':200.,'clutch_work':200.},.6,None,'the crankshaft walks'),
    oil_pump=({'crank_turns':300.},.4,None,'less oil pressure at low revs'),
    sump_gasket=({'oil_heat':150.},.7,None,'oil weeps out'),timing_cover_gasket=({'oil_heat':150.},.7,None,'oil weeps out'),cam_cover_gasket=({'oil_heat':130.},.7,None,'oil weeps out'),
    crank_seal=({'crank_turns':200.,'oil_heat':250.},.6,None,'oil weeps out'),
    head_gasket=({'pressure_cycles':130.},.6,'blown','compression and coolant are lost'),
    core_plug=({'coolant_heat':600.},.3,None,'coolant weeps out'),
    engine_mount=({'mount_load':150.},.6,'has torn','the engine moves more'),
    crank_pulley=({'crank_turns':300.},.5,'has come apart','it throws the belt'),
    flywheel=({'clutch_work':250.},.4,None,'heat cracks: the clutch holds less'),
    alternator=({'crank_turns':200.},.6,'has died','less current, then none'),
    drive_belt=({'crank_turns':80.,'coolant_heat':160.},.6,'has snapped','it slips: the water pump and the alternator slow down, then stop'),
    starter=({'starts':2000.},.6,'has died','the engine does not start'),
    # turbochargers and air
    turbo=({'turbo_slide':120.,'exhaust_heat':200.},.6,'has seized','slower to spool, less boost'),
    turbo_oil=({'oil_heat':150.},.6,None,'carbon in the pipe starves the turbocharger'),
    wastegate=({'exhaust_heat':200.},.6,None,'it leaks, less boost'),
    header=({'exhaust_heat':180.},.6,'crack','scale and warped flanges hold the gas back: less power'),header_gasket=({'exhaust_heat':100.},.7,None,'it leaks before the turbine, less boost'),
    downpipe=({'exhaust_heat':250.},.6,'crack','loud'),exhaust=({'exhaust_heat':300.},.6,'crack','loud'),
    intercooler=({'distance':300.},.4,None,'oil film and dirt: hotter air, less power'),
    boost_pipe_hot=({'coolant_heat':200.},.6,'has burst','no boost'),boost_pipe_cold=({'coolant_heat':250.},.6,'has burst','no boost'),
    air_filter=({'air_used':25.},.5,None,'less power at the top'),
    intake_gasket=({'coolant_heat':300.},.7,None,'it leaks, less boost'),
    throttle_body=({'air_used':250.},.4,None,'deposits: slower to open'),
    blow_off=({'crank_turns':200.},.6,None,'its diaphragm leaks, less boost'),
    # cooling
    radiator=({'distance':150.},.5,None,'grit in the fins: hotter coolant'),oil_cooler=({'distance':200.},.5,None,'grit in the fins: hotter oil'),
    radiator_fan=({'run_time':300.},.6,'has died','hotter when slow'),
    water_pump=({'crank_turns':120.},.6,'has seized','less coolant flow, then the engine boils'),
    water_pump_gasket=({'coolant_heat':200.},.6,None,'coolant weeps out'),
    thermostat=({'coolant_heat':200.},.6,None,'its wax drifts and it opens late: hotter coolant'),
    coolant_pipes=({'coolant_heat':150.},.6,'has burst','the hoses go hard, then one bursts and the coolant is gone in a minute'),
    oil_cooler_lines=({'oil_heat':200.},.6,'has burst','a hose bursts and the oil is gone in a minute'),
    # fuel and electrics
    fuel_pump=({'run_time':150.},.6,'has died','less fuel at full power, then none'),
    fuel_regulator=({'fuel_used':250.},.6,None,'less fuel pressure'),
    fuel_filter=({'fuel_used':60.},.5,None,'less fuel at full power'),
    battery=({'run_time':250.,'starts':1500.},.6,None,'it runs flat sooner'),
    # chassis
    bearing=({'bearing_load':60.},.5,'has collapsed','play at the wheel, then the wheel comes off'),
    hub=({'hub_load':120.},.5,'has broken','the wheel comes off'),
    upright=({'hub_load':300.},.5,'crack','it bends more'),
    **{l:({'joint_work':70.},.5,'has pulled out of its joint','play in the joint: vague steering, knocking') for l in geo.LINK},
    damper=({'damper_slide':60.,'damper_work':60.},.7,None,'thin oil and lost gas: the car floats and the wheel hops'),
    spring=({'spring_load':200.},.5,'has broken','it sets, and the car sits lower at that corner'),
    bump_stop=({'damper_slide':120.},.6,None,'softer on the stops'),
    arb_clamp=({'damper_slide':80.},.6,None,'play in the bushes: the bar works late'),
    arb_link=({'damper_slide':80.},.6,'has pulled out of its joint','play: the bar works late'),
    rack=({'rack_work':150.},.5,None,'play in the steering'),
    power_steering=({'rack_work':200.},.6,'has died','slower steering'),
    # wheels and brakes
    rim=({'hub_load':140.},.5,'crack','a cracked rim loses its air'),
    bell=({'disc_swings':60.},.5,None,'the disc rattles on its bobbins'),
    caliper=({'fluid_heat':1500.,'line_work':50.},.5,None,'the pistons stick: less braking; in the end it weeps'),
    brake_hose=({'line_work':120.,'run_time':150.},.5,'has burst','it swells: a long pedal; when it bursts, that circuit is gone'),
    master_front=({'line_work':120.},.5,None,'fluid slips past its seal: a long pedal'),master_rear=({'line_work':120.},.5,None,'fluid slips past its seal: a long pedal'),
    # gearbox
    clutch=({'clutch_work':45.},.6,'has burnt out','it holds less, slips at full torque and burns'),
    gear=({'gear_load':180.,'shift_work':80.},.6,'has lost its teeth','pitted teeth and round dogs: a little drag, then no gear'),
    shift_forks=({'shift_work':120.},.6,None,'slower changes'),shifter=({'shift_work':200.},.6,None,'slower changes'),
    diff_plates=({'diff_work':50.},.6,None,'less lock: the inside wheel spins'),
    crown_wheel=({'final_load':100.},.6,'has lost its teeth','drag'),
    diff_carrier=({'final_load':150.},.6,None,'worn bearings: drag'),input_shaft=({'final_load':250.},.5,'has broken','no drive'),output_shaft=({'final_load':250.},.5,'has broken','no drive'),
    gear_oil_type=({'distance':40.},.6,None,'a thinner film: the gears pit faster, the differential locks less'),
    drive_shaft=({'shaft_load':60.},.6,'has broken','no drive'),
    skirt=({'distance':60.},.6,None,'its edge wears off: less downforce'),
)
MEASURED={'tyre','pad_inner','pad_outer','disc'}              # wear in the engine, by friction work and temperature
SEATS={'valve'}                                               # by the energy of each landing, see age()
# What does not wear within the life of this car, and why.
LASTS={'carbon and structure: designed for more load cycles than the car will see; only a crash hurts them':'tub subframe_front subframe_rear crash_front crash_rear firewall splitter canard_lower canard_upper vents floor floor_hatch diffuser wing_post wing endplate gurney front_clam rear_clam door door_strap door_latch roof arch fin door_beam wheel_arch luggage_box brake_duct plenum ballast_nose ballast_left ballast_right ballast_tail',
    'glass, lamps and trim: scratches and age do not change how it drives':'window windscreen rear_window mirror headlight rear_lights window_lift speaker climate_unit insulation headliner airbags infotainment seats driver_seat harness dashboard mats extinguisher battery_cover side_radiator condenser climate_compressor lift_system alarm heat_shield',
    'steel or alloy that nothing rubs on, far below its fatigue limit':'pickup_lower_front pickup_lower_rear pickup_upper_front pickup_upper_rear pickup_tie perch arb_front arb_rear arb_blade steering_column steering_wheel paddle pedal_box balance_bar brake_line_front brake_line_rear reservoir_front reservoir_rear oil_plug head_dowel oil_jet main_cap pin_clip oil_pickup sump head spring_seat head_bolts cam_cover fuel_rail timing_cover header_tank intake_manifold gear_case diff gear_cover gear_oil_cooler fuel_tank',
    'electronics: they fail by chance, not by wear, and this game has no chance failures':'ecu chassis_computer yaw_sensor loom wheel_sensor abs_unit',
    'soft copper: one use, then new':'drain_washer'}
# Not parts of their own: the fluids and the age of rubber and iron. They stand in `aged`.
FLUIDS={'coolant':({'coolant_heat':150.},.6,'its inhibitors are used up: the water pump and the core plugs corrode'),
    'brake_fluid_front':({'run_time':30.,'fluid_heat':600.},.6,'it takes up water and boils at a lower temperature: the pedal goes to the floor'),
    'brake_fluid_rear':({'run_time':30.,'fluid_heat':600.},.6,'it takes up water and boils at a lower temperature: the pedal goes to the floor')}
FLUID_NAMES=dict(coolant='Coolant',brake_fluid_front='Brake fluid, front',brake_fluid_rear='Brake fluid, rear')
PLAIN=dict(engine_oil_type='Engine oil',gear_oil_type='Gearbox oil')
SCATTER=.15                                                  # greatest share by which the life of one part differs from that of its kind (estimate; fatigue scatters more). It belongs to the part and does not change
WATER=.037                                                    # share of water in worn-out brake fluid, the wet point of the DOT 4 standard; dry 310 C, wet about 200 C
RUBBER={'rubber_heat':10.,'starts':12.}                       # a tyre hardens with heat and with each time it is warmed up
CRACKS=60.                                                    # hours of heat swings until a disc is cracked right through
# What a worn part does to its numbers: a share at the end of its life, or '+' for an amount.
FADES={'air_filter':{'pipe':.8},'radiator':{'area':-.25},'oil_cooler':{'area':-.25},'intercooler':{'cool':-.15},'upright':{'stiff':-.2},'fuel_filter':{'flow':-.35},'fuel_pump':{'flow':-.25},'injector':{'flow':-.12},'thermostat':{'opens':('+',7.)},
    'turbo':{'nozzle':.10},'header':{'pipe':.3},'throttle_body':{'time':.4},'clutch':{'torque':-.4},'power_steering':{'rate':-.4},'shifter':{'up':1.,'down':1.},'diff_plates':{'plates':-.6},
    'gear_oil_type':{'viscous':-.3},'damper':{'bump':-.45,'rebound':-.5},'bump_stop':{'rate':-.4},'engine_mount':{'rate':-.35},'brake_hose':{'swell':('+',1.2)}}
# Free play in m that a worn joint has at the end of its life, by the joint of the engine that feels it. Nothing up to a third of its life.
PLAYS={'hub':('bearing',.00012),'arb_link':('arb_link',.0005),'arb_mount':('arb_clamp',.0006),'rack':('rack',.0004),'disc':('bell',.0003),'link_in':('link',.00020),'link_out':('link',.00020)}
SET=.005                                                      # m that a spring has got shorter at the end of its life
# Seals that weep once they are hard: fluid as in engine/spec.def, m2 of the hole at the end of their life. A burst hose is a hole at once.
WEEPS={'sump_gasket':(1,3e-7),'timing_cover_gasket':(1,2e-7),'cam_cover_gasket':(1,2e-7),'crank_seal':(1,3e-7),'water_pump_gasket':(2,3e-7),'core_plug':(2,2e-7),'caliper':(4,2e-10),'drain_washer':(1,1e-7),'coolant_pipes':(2,1.5e-7),'oil_cooler_lines':(0,1e-7)}
BURSTS={'coolant_pipes':(2,2e-5),'oil_cooler_lines':(0,1.2e-5),'brake_hose':(4,7e-6)}
WEEPING=.7
# A gasket that has been hot under load has taken its shape. Fitted again it seals worse: so much of its life is gone. The workshop always takes a new one.
HOT=.1                                                        # km after which a gasket has been hot (the book keeps metres)
REUSE=dict(head_gasket=.5,sump_gasket=.3,timing_cover_gasket=.3,cam_cover_gasket=.25,water_pump_gasket=.3,header_gasket=.4,intake_gasket=.3,drain_washer=.8,crank_seal=.3)
LIMPS=set('coil engine_mount turbo radiator_fan alternator arb_link power_steering boost_pipe_hot boost_pipe_cold gear crank_pulley'.split())      # the car still drives without it
METAL=dict(main_shell=20.,rod_shell=12.5,ring_top=60.,ring_second=60.,block=400.,cam_intake=60.,cam_exhaust=60.,tappet=4.,timing_chain=60.,turbo=40.,oil_pump=60.,crankshaft=100.,thrust_washer=40.)      # ppm of metal in the oil that the whole life of one such part leaves (estimates)
FILM=set('engine_oil_type oil_filter oil_pump main_shell rod_shell crankshaft thrust_washer cam_cap_intake cam_cap_exhaust'.split())      # what the oil film of the crankshaft depends on. Solving it again takes most of the time of a new spec
OFTEN=4                                                       # the engine hears of worn parts at each quarter of their life, and at once when one fails
HARDER=10                                                      # the same for rubber: it hears of each tenth by which it has hardened

def seconds_ran(use):return use.get('run_time',[0.])[0]>0
def slot(i,key):
    """Place of part i in a sum that has several."""
    ref=REFERENCE[key]
    if not isinstance(ref,list) and key not in ('shaft_load','fluid_heat','rubber_heat'):return 0
    k,_,q=i.partition('.')
    if key in ('gear_load','shift_work'):return int(q)-1 if k=='gear' else None        # forks and actuator feel every change
    if key=='joint_work':return 5*CORNERS.index(q)+geo.LINK.index(k)
    if key=='shaft_load':return 'lr'.index(q)
    if q in CORNERS:return CORNERS.index(q)
    return 2 if i.endswith('rear') else 0
def rows(i,uses):
    """(sum, place, share of the life that one unit takes) for part i."""
    out=[]
    for key,hours in uses.items():
        n,ref=slot(i,key),REFERENCE[key]
        if n is None:out+=[(key,j,1/(hours*sum(ref))) for j in range(len(ref))]
        else:out.append((key,n,1/(hours*(ref[n] if isinstance(ref,list) else ref))))
    return out
WEARERS=[(i,kind_of(i),rows(i,LIVES[kind_of(i)][0])) for i in PARTS if kind_of(i) in LIVES]
AGERS=[(i,rows(i,uses)) for i,(uses,*_) in FLUIDS.items()]
SEAT_LIFE=300.                                                # hours of a valve seat at .35 m/s of landing speed (estimate)
# A dead one does the same as none at all. What breaks otherwise has its own place: rods and shafts lose strength, links and hubs open their joint, hoses leave a hole.
DEAD=set('coil valve_spring retainer keeper crankshaft alternator drive_belt starter turbo boost_pipe_hot boost_pipe_cold radiator_fan water_pump fuel_pump power_steering timing_chain gear'.split())
def life(kind):
    """Hours at the pace of the reference lap that a part of this kind lasts."""
    uses=(LIVES.get(kind) or FLUIDS.get(kind) or ({},))[0]
    if kind in ('valve','valve_seat'):return SEAT_LIFE
    return 1/sum(1/h for k,h in uses.items() if k!='starts' or len(uses)==1)
def renew_at(kind):return .5 if kind=='valve' else (LIVES.get(kind) or FLUIDS.get(kind))[1]
def tidy(x):
    """A round number, as a manual would print it."""
    step=10**math.floor(math.log10(x))/2;return round(x/step)*step
INTERVAL={k:tidy(renew_at(k)*life(k)*PACE/AGEING) for k in [*LIVES,*FLUIDS,'valve'] if k!='starter'}      # km on the car's own odometer

class Wear:
    pace=AGEING
    def start_wear(self):
        self.km=self.hours=0.                    # odometer and running hours of the engine
        self.fitted_at={}                        # part or fluid -> odometer and hours when it was fitted, for those that did not come with the car
        self.aside={}                            # part off the car -> the same when it came off
        self.aged={}                             # fluids, rubber of tyres and heat cracks of discs: share of the life used; `metal`: ppm in the oil
        self.book=[]                             # service book, see note()
        self.seat_speed={}                       # cylinder -> speeds in m/s at which its valves land, from the last spec()
    # ---------- how old ----------
    def ran_km(self,i):
        """km and hours that part or fluid i has run in this car."""
        k,h=self.fitted_at.get(i,(0.,0.));k1,h1=self.aside.get(i,(self.km,self.hours));return max(0.,k1-k),max(0.,h1-h)
    def born(self,i):
        """Part or fluid i is new now."""
        self.aside.pop(i,None);self.fitted_at.pop(i,None)
        if self.km:self.fitted_at[i]=(round(self.km,3),round(self.hours,4))
        if i.startswith(('tyre.','disc.')):self.aged.pop(i,None)
        if i=='engine_oil_type':self.aged.pop('metal',None)
        if i=='battery':self.aged.pop('flat',None)
    def put_aside(self,i):
        if self.km:self.aside[i]=(self.km,self.hours)
    def taken_back(self,i):
        """The same part goes on again. The time it lay on the shelf does not count, and a gasket that was hot has taken its shape."""
        ran=self.ran_km(i)[0];off=self.aside.pop(i,None)
        if off:
            k,h=self.fitted_at.get(i,(0.,0.));now=(round(k+self.km-off[0],3),round(h+self.hours-off[1],4))
            if now[0]>0:self.fitted_at[i]=now
        if ran>HOT and kind_of(i) in REUSE:self.worn[i]=min(1.,self.worn[i]+REUSE[kind_of(i)])
    def failed(self,i):
        """Whether part i is as good as missing."""
        h=self.harm.get(i);return bool(h) and h['kind']=='broken' and kind_of(i) in DEAD
    # ---------- what wears faster ----------
    def grime(self):
        """How much faster the inside of the engine wears than with fresh oil: used-up additives, and dirt that a full or missing filter lets round."""
        filth=max(0.,self.worn['oil_filter']-.7)/.3 if self.on['oil_filter'] else 2.;return 1+3*self.worn['engine_oil_type']**2+1.5*filth
    def dust(self,s=None):
        """How much faster bores and compressor wheels wear with the air that comes in."""
        one=lambda s:(1.5 if self.variant['air_filter.'+s]=='foam' else 1.) if self.on['air_filter.'+s] else 6.
        return one(s) if s else (one('l')+one('r'))/2
    def stress(self,i,k,grime,dust):
        """Factor on the wear of part i of kind k by what is around it."""
        if k in GRIMY:return grime*(dust if k in ('ring_top','ring_second','ring_oil','block','piston') else 1.)
        if k=='turbo':return .5*(1+grime)*self.dust(i[-1])*(1+2*self.worn['turbo_oil.'+i[-1]])
        if k=='gear':return (1+2*self.worn['gear_oil_type'])
        if k in ('crown_wheel','diff_carrier'):return 1+2*self.worn['gear_oil_type']
        if k=='drive_belt':t=self.set['belt_tension'];return 1+.25*abs(t)
        if k in ('water_pump','core_plug'):return (1+2*min(1.5,self.aged.get('coolant',0.)))*(1+.2*max(0.,self.set['belt_tension']) if k=='water_pump' else 1.)
        if k=='bearing':return .75 if self.variant[i]=='ceramic' else 1.
        if k=='con_rod':return 1.4 if self.variant[i]=='titanium' else 1.
        if k=='valve_spring' and self.variant[i]!='standard':return 1.3        # more stress in the same wire
        return 1.
    def crowding(self):
        """Factor on the pitting of gear teeth. The case bends under the tooth load, which crowds it onto one end of the teeth: KHb = 1 + c Fby/(2 Fm/b)
        (ISO 6336-1) with c = 20 N/mm/um, 540 N/mm of face and 8 um of bending for the alloy case (estimate). Life falls with contact stress to the
        power 13.2, so with KHb to the 6.6. Oil film thickness goes with viscosity to the power .7 (Dowson-Higginson)."""
        crowd=lambda stiff:1+20*8/stiff/(2*540);return (crowd(self.now('gear_case')['stiff'])/crowd(1.))**6.6/self.now('gear_oil_type')['viscous']**.7
    # ---------- driving ----------
    def age(self,use,pace=None):
        """Let a drive age the car. `use` holds what the engine added up since the last call, as engine/ageing.def names it, and `starts`.
        Returns the parts that the engine should hear of: those that passed another quarter of their life or came to its end."""
        pace=self.pace if pace is None else pace;use={k:v if isinstance(v,(list,tuple)) else [float(v)] for k,v in use.items()};none=[0.]*20;self.ran=0.
        self.km=round(self.km+use.get('distance',none)[0]/1e3,4);self.hours=round(self.hours+use.get('run_time',none)[0]/3600,5)
        worn,on,harm=self.worn,self.on,self.harm;grime,dust=self.grime(),self.dust();crowd=self.crowding();passed=[];metal=0.
        def add(i,k,more):
            nonlocal metal
            old=worn[i]
            if more<=0 or old>=1:return
            more/=1+SCATTER*draw(self.seed,i,self.serial.get(i,0),'life');new=worn[i]=min(1.,old+more);metal+=METAL.get(k,0.)*(new-old)
            if new>=1:passed.append(i);self.wear_out(i,k)
            elif int(new*OFTEN)>int(old*OFTEN):passed.append(i)
        for i,k,uses in WEARERS:
            if not on[i] or i in harm and harm[i]['kind']=='broken':continue
            more=0.
            for key,n,share in uses:
                x=use.get(key,none)[n]
                if x>0:more+=x*share*(crowd if key=='gear_load' else 1.)       # dogs and forks do not mind a case that bends
            if more:add(i,k,more*pace*self.stress(i,k,grime,dust))
        # A seat gives way with the energy of each landing. At the .35 m/s of the ramp it lasts 300 hours.
        hours=use.get('crank_turns',none)[0]/REFERENCE['crank_turns']
        if hours>0:
            for n,speeds in self.seat_speed.items():
                for v,speed in zip(('i1','i2','e1','e2'),speeds):
                    for k in ('valve','valve_seat'):
                        i=f'{k}.{n}{v}'
                        if on[i]:add(i,k,(speed/.35)**2*hours*pace/SEAT_LIFE)
            self.burn_oil(hours*pace)
        old=self.aged.get
        for i,uses in AGERS:
            more=sum(use.get(key,none)[n]*share for key,n,share in uses)
            if more>0:
                self.aged[i]=round(min(2.,old(i,0.)+more*pace),6)
                if int(self.aged[i]*OFTEN)>int((self.aged[i]-more*pace)*OFTEN):passed.append(i)
        for n,c in enumerate(CORNERS):
            t,d='tyre.'+c,'disc.'+c;more=use.get('rubber_heat',none)[n]/REFERENCE['rubber_heat']/RUBBER['rubber_heat']+use.get('starts',none)[0]/RUBBER['starts']
            if more>0 and on[t]:
                x=old(t,0.);self.aged[t]=round(min(1.,x+more),6)
                if int(self.aged[t]*HARDER)>int(x*HARDER):passed.append(t)
            more=use.get('disc_swings',none)[n]/REFERENCE['disc_swings'][n]/CRACKS*pace
            if more>0 and on[d]:
                self.aged[d]=round(min(1.,old(d,0.)+more),6)
                if self.aged[d]>.5 and 2*self.aged[d]-1>self.hurt(d)+.05:self.mark(d,'cracked',2*self.aged[d]-1);passed.append(d)
        if metal:self.aged['metal']=round(old('metal',0.)+metal,4)
        # What the alternator does not give comes out of the battery.
        need,give,minutes=self.current();empty=clip(old('flat',0.)+use.get('run_time',none)[0]/60*(1-give/need)/max(.1,minutes),0.,1.) if seconds_ran(use) else 0.
        if empty>1e-6:
            if empty>=1>old('flat',0.):passed.append('battery')
            self.aged['flat']=round(empty,5)
        else:self.aged.pop('flat',None)
        if passed:self.cache=None
        return passed
    def lend_ages(self,c,ran,told_at,waiting):
        """C++ goes on with age() while nobody has to hear of it (game/room/ageing.cpp). `ran`: what the engine had added up when the parts last aged; `waiting`: parts of which it has not heard since told_at."""
        book=ages();worn,old=self.worn,self.aged.get;key=(self.seed,tuple(self.serial.items()))
        if getattr(self,'spans',(None,))[0]!=key:self.spans=key,np.array([1+SCATTER*draw(self.seed,i,self.serial.get(i,0),'life') for i in PARTS])
        by=[self.stress(i,k,0.,0.) if a==0 else 0. for (i,k,_),a in zip(WEARERS,book['around'])]
        seats=[(self.seat_speed[n][j]/.35)**2 if n in self.seat_speed else -1. for n,j in book['landing']]
        kept=[self.km,self.hours,*(old(i,0.) for i in FLUIDS),*(old('tyre.'+x,0.) for x in CORNERS),*(old('disc.'+x,0.) for x in CORNERS),old('metal',0.),old('flat',0.)]
        use,give,hours=self.supply()
        fixed=[*(self.hurt('disc.'+x) for x in CORNERS),self.dust('l'),self.dust('r'),self.dust(),self.crowding(),self.set['belt_tension'],use,give,hours,float(not any(self.failed(i) for i in ('alternator','drive_belt','crank_pulley'))),self.pace,told_at,float(bool(waiting))]
        a=[np.array(x,float) for x in ([worn[i] for i in PARTS],self.spans[1],by,seats,np.broadcast_to(ran,engine.size(engine.AGEING)),kept,fixed)]
        lib.quiet_age(c,*(x.ctypes.data for x in a),bytes(i in self.harm and self.harm[i]['kind']=='broken' for i in PARTS))
    def take_ages(self,c):
        """What has aged meanwhile. Returns what the engine had added up by then and when that was, or None."""
        worn,kept,ran,at=np.empty(len(PARTS)),np.empty(15),np.empty(engine.size(engine.AGEING)),np.empty(1);touched=np.zeros(len(kept),np.int8)
        if not lib.quiet_aged(c,*(x.ctypes.data for x in (worn,kept,touched,ran,at))):return None
        self.worn.update(zip(PARTS,worn.tolist()));self.km,self.hours,*rest=kept.tolist()
        for i,x,new in zip([*FLUIDS,*('tyre.'+x for x in CORNERS),*('disc.'+x for x in CORNERS),'metal','flat'],rest,touched[2:].tolist()):
            if new:
                if i=='flat' and not x:self.aged.pop(i,None)
                else:self.aged[i]=x
        return ran,float(at[0])
    def burn_oil(self,hours):
        """Oil that goes down the valve guides and past the rings: .06 l an hour for each open guide, half a litre for a missing oil ring (estimates)."""
        w=self.worn;past=sum(1. if not self.on[i] else .5*w[i]**2 for i in GUIDES)+sum(8. if not self.on[i] else 6*w[i]**2 for i in OIL_RINGS)
        if past*hours*.06>5e-4:self.stray('oil_level',round(max(0.,self.set['oil_level']-past*hours*.06),3))
    def frozen(self):
        """A copy as the car is now, to work something out from while the race goes on."""
        new=object.__new__(type(self))
        for k,v in self.__dict__.items():new.__dict__[k]={i:list(x) if type(x) is list else dict(x) if type(x) is dict else x for i,x in v.items()} if type(v) is dict else list(v) if type(v) is list else v
        return new
    def keep_solved(self,other):
        """Take over what spec() of that copy has worked out besides the numbers for the engine."""
        for k in ('film','film_dry','film_args','kept_masses','gallery','seat_speed'):
            if hasattr(other,k):setattr(self,k,getattr(other,k))
    def spec_aged(self):
        """The spec after parts `passed` a step of their life while driving, with the oil films as they were solved last."""
        self.same_film=self.film is not None or self.kept_masses is not None
        try:return self.spec()
        finally:self.same_film=False
    def wear_out(self,i,k):
        """Part i is at the end of its life."""
        end=LIVES[k][2] if k in LIVES else None
        if not end:return
        if end.startswith('has '):self.mark(i,'broken',1.)
        elif end=='crack':self.mark(i,'cracked',max(self.hurt(i),.5))
        elif end=='blown':self.mark(i,'blown',max(self.hurt(i),.5))
        elif end=='seize':
            self.mark(i,'scored',1.)
            if self.on['crankshaft']:self.mark('crankshaft','scored',1.)
        elif end=='rod':
            n=i.split('.')[1]
            for p in (f'con_rod.{n}',f'rod_cap.{n}',f'piston.{n}'):
                if self.on[p]:self.mark(p,'broken',1.)
        elif end=='chain':
            self.mark(i,'broken',1.)
            for n in range(1,9):
                for v in ('i1','i2','e1','e2'):          # half the valves of an engine stand open when it stops
                    if (n+(v[0]=='e'))%2 and self.on[f'valve.{n}{v}']:self.mark(f'valve.{n}{v}','bent',1.)
    def running(self,seconds,bearings=True):
        """The wear of this many seconds at the pace of the reference lap, for a drive that did not say more."""
        if seconds<=0:return
        spec=self.spec();h=seconds/3600;km,hours,aged=self.km,self.hours,dict(self.aged)
        self.age({k:[x*h for x in v] if isinstance(v,list) else [v*h]*(4 if k in ('fluid_heat','rubber_heat','shaft_load') else 1) for k,v in REFERENCE.items() if k!='starts'},1.)
        self.km,self.hours,self.aged=km,hours,aged
        if bearings:
            for k,b in enumerate(BEARINGS):self.overlay(b,seconds*(spec['bearing_wear'][5*k+2]+spec['bearing_wear'][5*k+3])/2)
    def ended_of(self,passed):
        """Whether one of these is at the end of its life."""
        return any(self.worn.get(i,0)>=1 or i=='battery' for i in passed)
    def ended(self,passed):
        """What has just worn out on the road, as sentences: one for each kind of part."""
        out={}
        for i in passed:
            k=kind_of(i);end=LIVES[k][2] if k in LIVES else None
            if end and self.worn[i]>=1:out.setdefault(k,(i,[]))[1].append(i)
        said=[]
        for k,(i,l) in out.items():
            n=PARTS[i]['name'];n='The '+(n if n[:2].isupper() else n[0].lower()+n[1:]);end=LIVES[k][2];end=dict(crack='has cracked',blown='has blown',seize='has seized',rod='has broken',chain='has broken').get(end,end)
            if n.split(',')[0].endswith('s') and end.startswith('has '):end='have '+end[4:]
            said.append(n+' '+end+(f', and {len(l)-1} more like it' if len(l)>1 else ''))
        return said+(['The battery is flat'] if 'battery' in passed and self.flat() else [])
    def joints_of(self,passed):
        """Joints whose play or hold depends on these parts."""
        out=[]
        for i in passed:
            k,_,q=i.partition('.')
            if k in ('bearing','hub'):out.append(f'hub.{CORNERS.index(q)}')
            elif k in geo.LINK:out+=[f'link_{e}.{5*CORNERS.index(q)+geo.LINK.index(k)}' for e in ('in','out')]
            elif k=='arb_link':out.append(f'arb_link.{CORNERS.index(q)}')
            elif k=='arb_clamp':out.append(f'arb_mount.{CORNERS.index(q)//2}')
            elif k=='rack':out.append('rack.0')
            elif k=='bell':out.append(f'disc.{CORNERS.index(q)}')
        return list(dict.fromkeys(out))
    # ---------- what it does ----------
    def faded(self,i,k,x):
        """Property k of part i, which is x when new."""
        f=FADES.get(kind_of(i),{}).get(k)
        if f is None or not x and not isinstance(f,tuple):return x
        if isinstance(x,(tuple,list)):return (x[0]*(1+f*self.worn[i]),*x[1:])      # a pipe: what it holds back, and its bore
        return x+f[1]*self.worn[i] if isinstance(f,tuple) else x*(1+f*self.worn[i])
    @contextmanager
    def without_dead(self):
        """Inside this, what has died counts as missing."""
        off=[i for i in self.harm if self.failed(i) and self.on[i]]
        if any(kind_of(i)=='crank_pulley' for i,h in self.harm.items() if h['kind']=='broken') and self.on['drive_belt']:off.append('drive_belt')
        for i in off:self.on[i]=False
        try:yield
        finally:
            for i in off:self.on[i]=True
    def left(self,i):
        """Strength that a part has left when cracks grow in it: the last tenth of its life takes most of it. It breaks when the load is more than that."""
        w=self.worn[i];return max(1e-3,1-w**4) if w else 1.
    def rod_left(self,n):
        """Share of its speed at which rod n parts from its cap or its piston. The load goes with the square of the speed."""
        return math.sqrt(min(self.left(f'{p}.{n}') for p in ('con_rod','rod_cap','piston'))*(1-.2*self.worn[f'wrist_pin.{n}']))
    def broken(self,i):return self.harm.get(i,{}).get('kind')=='broken'
    def parted(self,name):
        """Whether a joint has let go because a part of it broke: a wheel bearing or hub, or the end of a drop link."""
        stem,_,n=name.partition('.')
        if stem=='hub':return self.broken('bearing.'+CORNERS[int(n)]) or self.broken('hub.'+CORNERS[int(n)])
        return stem=='arb_link' and self.broken('arb_link.'+CORNERS[int(n)])
    def drives(self):
        """0 when something between engine and wheels has broken through."""
        return float(not any(self.broken(i) for i in ('clutch','crown_wheel','input_shaft','output_shaft')))*(1-.15*self.worn['flywheel'])
    def sagged(self,c):
        """m that the spring of corner c has got shorter. A broken one has lost its end coil."""
        return SET*self.worn['spring.'+c]+.025*self.broken('spring.'+c)
    def supple(self,t):
        """Share of its grip that the rubber of tyre t still has: hard rubber follows the road less."""
        x=self.aged.get(t);return 1-.07*x if x else 1.
    def spark_gap(self,n):return self.set[f'plug_gap.{n}']+.25*self.worn[f'plug.{n}']
    def spark_reach(self,n):
        """The gap as the spark finds it: it starts from sharp edges, and rounded ones ask for a third more voltage (estimate)."""
        return self.spark_gap(n)*(1+.3*self.worn[f'plug.{n}'])
    def airtight(self):
        """Share of the boost that old gaskets and valves keep in, and what a cracked manifold loses before the turbine."""
        w=self.worn;old=lambda i:max(0.,2*w[i]-1);return (1-.08*w['blow_off'])*math.prod((1-.05*w['turbo.'+s])*(1-.02*old('boost_pipe_hot.'+s))*(1-.02*old('boost_pipe_cold.'+s))*(1-.06*old('intake_gasket.'+s))*(1-.04*old('header_gasket.'+s))*(1-.15*self.hurt('header.'+s)) for s in 'lr')
    def belt_grip(self):
        """Share of the turn that a worn belt still passes on."""
        w=self.worn['drive_belt'];return 1-.5*((w-.6)/.4)**2 if w>.6 else 1.
    def oil_filter_flow(self):
        """Flow through the oil filter. Its bypass opens at .7 bar of loss, so the engine always gets two thirds."""
        w=self.worn['oil_filter'];return max(.65,engine.filter_flow(.8*w)) if w else 1.
    def cap_wear(self):return sum(self.worn[i] for i in CAM_CAPS)/len(CAM_CAPS)
    def used_oil(self,oil):
        """Viscosities of the oil as it is now: shear breaks up its thickener, and fuel gets past the rings (up to 4 %, estimates)."""
        w=self.worn['engine_oil_type']
        return {k:engine.oil_blend(v*(1-.12*w),PETROL[k],.04*w) for k,v in oil.items()} if w else oil
    def flat(self):return self.aged.get('flat',0.)>=1
    def slop(self,name):
        """Play in m that wear has given a joint of the engine."""
        stem,_,n=name.partition('.');who=PLAYS.get(stem)
        if not who:return 0.
        kind,most=who;n=int(n)
        ids=[f'{geo.LINK[n%5]}.{CORNERS[n//5]}'] if kind=='link' else [f'{kind}.{c}' for c in CORNERS[2*n:2*n+2]] if stem=='arb_mount' else ['rack'] if stem=='rack' else [f'{kind}.{CORNERS[n]}']
        w=max(self.worn[i] for i in ids);first=.5 if stem=='hub' else .35         # the preload of a bearing wears away before it has play
        return most*(w-first)/(1-first) if w>first else 0.
    def bearing_play(self,c):
        """Play in m of the wheel bearing at corner c. The wheel moves by it in the engine, and the disc pushes its pads back."""
        return self.slop(f'hub.{CORNERS.index(c)}')
    def weeping(self):
        """Holes in seals and hoses that are at the end of their life, as rows for engine/spec.def: (size, row)."""
        out=[]
        for i,fluid,hole in SEALING:
            w=self.worn[i]
            if w<=WEEPING or not self.on[i]:continue
            if hole<0:
                if w>=1:out.append((-hole,[fluid,0.,1.,0.,1.,0.,-hole]))
            else:a=hole*((w-WEEPING)/(1-WEEPING))**2;out.append((a,[fluid,0.,1.,0.,1.,0.,a]))
        return out
    def fluid_water(self,n):
        """Share of water in the brake fluid of an axle, front or rear."""
        return WATER*self.aged.get('brake_fluid_'+n,0.)
    def boiling(self):
        """Boiling point in K of the brake fluid in front and at the rear."""
        d=PARTS['reservoir_front']['variants'][0]['data'];return [engine.boiling_point(273.15+d['boil'],273.15+d['wet'],self.fluid_water(n)) for n in ('front','rear')]
    # ---------- measuring ----------
    def reading(self,g):
        """What a gauge of parts/service.py reads, and its range. It answers for what the mechanic can see, never with a share of the life."""
        k,_,q=g.partition('.');w=self.worn;f=READS.get(k)
        if not f:return super().reading(g)
        d=GAUGES[g];low,high=d['low'],d['high']
        if k=='disc_thickness':new=36+2*(self.variant['disc.'+q]=='ceramic');return new-2e3*self.now('disc.'+q)['spare']*w['disc.'+q],new-1.6e3*self.now('disc.'+q)['spare'],new+.1
        if k=='tread':return 1e3*self.now(d['part']).get('tread',.005)*(1-w[d['part']]),low,high
        return f(self,q,d['part']),low,high
    def crack(self,i):
        """mm of the longest crack in part i. A tired part shows none before half of its life is gone."""
        return 8*max(0.,2*w-1)**2 if (w:=self.worn[i])<1 else 20.
    def squeezed(self,n):
        """bar that a compression tester reads on cylinder n: the inlet closes late, so a fourth of the stroke is lost."""
        return 1.013*max(1.,.75*self.compression(n))**1.3*(1-.6*self.leak_down(n)/100) if self.on[f'piston.{n}'] else 0.
    # ---------- maintenance ----------
    def do_flush(self,op):
        """New fluid: coolant, brake_fluid_front or brake_fluid_rear, filled to the mark. Engine and gearbox oil are parts and are fitted new."""
        i=op.get('id')
        if i not in FLUIDS:raise ValueError('flush takes '+', '.join(FLUIDS))
        if not self.on[ADJUST[i]['part']]:raise ValueError(PARTS[ADJUST[i]['part']]['name']+' is not fitted')
        self.aged.pop(i,None);self.strayed.pop(i,None);self.born(i);self.set[i]=ADJUST[i]['default'];return self.changed(adjusters=[i],message='New '+FLUID_NAMES[i].lower())
    def spent(self,i):
        """Whether the workshop would renew part or fluid i now."""
        if i in FLUIDS:return self.aged.get(i,0.)>.8*renew_at(i)
        if not self.worn[i] and i not in self.aged:return False
        k=kind_of(i)
        if k in MEASURED:return self.worn[i]>.05 or k=='tyre' and self.aged.get(i,0.)>.5
        return (k in LIVES or k in SEATS) and self.worn[i]>.8*renew_at(k) or k in REUSE and self.worn[i]>.5
    def hot_gasket(self,i):return kind_of(i) in REUSE and self.ran_km(i)[0]>HOT
    def booked(self,i):return kind_of(i) in LIVES or kind_of(i) in SEATS
    def wear_found(self):
        """Warnings for the parts that are worn past what the manual allows, one for each kind, and for old fluids."""
        out={}
        for i,w in self.worn.items():
            if w>=.5 and self.on[i] and self.booked(i) and w>=max(.5,renew_at(kind_of(i))) and i not in self.harm:out.setdefault(kind_of(i),[]).append(i)
        said=[]
        for k,l in out.items():
            l.sort(key=lambda i:-self.worn[i]);n=PLAIN.get(l[0]) or PARTS[l[0]]['name'];feel=LIVES[k][3] if k in LIVES else 'the lash closes'
            said.append(dict(level='warn',part=l[0],worn=True,text=f"{n} is {self.worn[l[0]]:.0%} worn"+(f", and {len(l)-1} more like it" if len(l)>1 else '')+f'. What it does: {feel}'))
        said+=[dict(level='warn',part=ADJUST[i]['part'],worn=True,text=f'{FLUID_NAMES[i]} is old: {v[2]}') for i,v in FLUIDS.items() if self.aged.get(i,0.)>=v[1]]
        return said
    def due(self):
        """What the service book calls for: [{part, name, count, every, ran, left}] in km, for what has run nine tenths of its interval, the most urgent first."""
        out={}
        if not self.km:return []
        for i in [*PARTS,*FLUIDS]:
            k=kind_of(i);every=INTERVAL.get(k)
            if not every or i in PARTS and not self.on[i]:continue
            ran=self.ran_km(i)[0]
            if ran<.9*every:continue
            d=out.get(k)
            if d is None:out[k]=dict(part=i,name=FLUID_NAMES.get(i) or PLAIN.get(i) or PARTS[i]['name'].split(',')[0].rstrip(' 0123456789'),count=1,every=every,ran=round(ran,1),left=round(every-ran,1))
            else:
                d['count']+=1
                if ran>d['ran']:d.update(part=i,ran=round(ran,1),left=round(every-ran,1))
        return sorted(out.values(),key=lambda d:d['left']/d['every'])
    def note(self,op,out):
        """Write a job in the service book. A car that has not been driven has no history yet."""
        k=op.get('op')
        if not self.km or k in ('paint','reset','strip') or op.get('quiet'):return
        who='crew' if k in ('service','build') else getattr(self,'who','crew');at=round(self.km,1);last=self.book[-1] if self.book else None
        if not last or last['km']!=at or last['who']!=who:
            last=dict(km=at,hours=round(self.hours,2),date=time.strftime('%Y-%m-%d'),who=who);self.book.append(last)
        def put(key,ids):l=last.setdefault(key,[]);l+=[i for i in ids if i not in l];del l[60:]
        if k in ('service','build'):
            new=[w['part'] for w in out.get('work',()) if w['text'].endswith('new part fitted')]
            if new:put('new',new)
            fluids=[w['part'] for w in out.get('work',()) if 'new fluid' in w['text']]
            if fluids:put('fluids',fluids)
            n=len(out.get('work',()));last['jobs']=last.get('jobs',0)+n
        elif k=='fit' and op.get('id') in PARTS:put('new' if self.fitted_at.get(op['id'],(0,))[0]==round(self.km,3) else 'refitted',[op['id']])
        elif k=='flush':put('fluids',[op['id']])
        elif k=='adjust':put('set',[op['id']])
        elif k=='repair':put('repaired',[op['id']])
        elif k=='torque':last['screws']=last.get('screws',0)+1
        elif k=='measure' and out.get('measured'):m=last.setdefault('measured',{});m[op['id']]=out['measured']['value'];[m.pop(next(iter(m))) for _ in range(len(m)-40)]
        if len(last)==4:self.book.pop()                 # nothing worth a line
        del self.book[:-40]
    def record(self):
        """Odometer, fluids and service book, for the garage."""
        return dict(km=round(self.km,1),hours=round(self.hours,2),pace=self.pace,fluids={i:dict(name=FLUID_NAMES[i],ran=round(self.ran_km(i)[0],1),every=INTERVAL[i],wear=round(self.aged.get(i,0.),3)) for i in FLUIDS},book=[dict(e) for e in self.book],due=self.due(),fitted={i:round(v[0],1) for i,v in self.fitted_at.items()},aside={i:round(v[0],1) for i,v in self.aside.items()})
    def save_wear(self,out):
        if self.km:out['driven']=[self.km,self.hours];out['seed']=self.seed
        for k in ('fitted_at','aside','aged'):
            v=getattr(self,k)
            if v:out[k]={i:list(x) if isinstance(x,tuple) else x for i,x in v.items()}
        if self.book:out['book']=[dict(e) for e in self.book]
    def load_wear(self,d):
        num=lambda x:type(x) in (int,float) and math.isfinite(x) and x>=0
        a=d.get('driven')
        if isinstance(a,list) and len(a)==2 and all(map(num,a)):self.km,self.hours=map(float,a)
        for k in ('fitted_at','aside'):
            for i,v in (d.get(k) or {}).items():
                if (i in PARTS or i in FLUIDS) and isinstance(v,list) and len(v)==2 and all(map(num,v)):getattr(self,k)[i]=(float(v[0]),float(v[1]))
        for i,v in (d.get('aged') or {}).items():
            if num(v) and (i in FLUIDS or i in ('metal','flat') or i in PARTS and kind_of(i) in ('tyre','disc')):self.aged[i]=clip(float(v),0.,1e4 if i=='metal' else 2.)
        if isinstance(d.get('book'),list):self.book=[dict(e) for e in d['book'][-40:] if isinstance(e,dict) and num(e.get('km')) and num(e.get('hours')) and isinstance(e.get('who'),str)]
GRIMY=set('shim tappet cam_intake cam_exhaust cam_cap_intake cam_cap_exhaust cam_sprocket_intake cam_sprocket_exhaust timing_chain chain_tensioner chain_guide ring_top ring_second ring_oil block piston wrist_pin crankshaft main_shell rod_shell thrust_washer oil_pump'.split())
CAM_CAPS=[i for i in PARTS if kind_of(i).startswith('cam_cap_')];PETROL=dict(viscosity40=.55e-6,viscosity100=.3e-6)
GUIDES=[i for i in PARTS if kind_of(i)=='valve_seal'];OIL_RINGS=[i for i in PARTS if kind_of(i)=='ring_oil']
BEARINGS=[f'main{i}' for i in range(1,6)]+[f'rod{n}' for n in range(1,9)]
def _fluid(i,f):return f+CORNERS.index(i.rsplit('.',1)[1]) if f==4 else f
SEALING=[(i,_fluid(i,WEEPS[k][0]),WEEPS[k][1]) for i in PARTS if (k:=kind_of(i)) in WEEPS]+[(i,_fluid(i,BURSTS[k][0]),-BURSTS[k][1]) for i in PARTS if (k:=kind_of(i)) in BURSTS]
def lost(share):return lambda c,q,i:100*(1-share*c.worn[i])
READS={**dict.fromkeys(('disc_thickness','tread'),True),
    'rubber':lambda c,q,i:62+14*c.aged.get(i,0.),'pad_depth':lambda c,q,i:1e3*PAD_DEPTH*(1-max(c.worn['pad_inner.'+q],c.worn[i])),
    'disc_crack':lambda c,q,i:50*c.aged.get(i,0.),'wheel_play':lambda c,q,i:.03+2e3*c.bearing_play(q),'joint_play':lambda c,q,i:.02+1e3*max(c.slop(f'link_out.{5*CORNERS.index(q)+j}') for j in range(5)),
    'damper_force':lost(.45),'spring_length':lambda c,q,i:(200 if q[0]=='f' else 205)-1e3*c.sagged(q),'hose_swell':lambda c,q,i:.2+.6*c.worn[i],
    **{'crack_'+k:lambda c,q,i:c.crack(i) for k in ('hub','upright','rim','con_rod','piston')},'shaft_crack':lambda c,q,i:c.crack(i),
    'turbo_play':lambda c,q,i:.05+.17*c.worn[i],'air_drop':lambda c,q,i:10+30*c.worn[i],'cam_lift_intake':lost(.05),'cam_lift_exhaust':lost(.05),'compression':lambda c,q,i:c.squeezed(int(q)),'spark_gap':lambda c,q,i:c.spark_gap(int(q)),
    'oil_metal':lambda c,q,i:5+c.aged.get('metal',0.),'oil_viscosity':lambda c,q,i:100*c.oil_type()['viscosity100']/(c.now(i)['at100']*1e-6),'oil_additives':lost(1.),'oil_filter_drop':lambda c,q,i:min(.7,.2/engine.filter_flow(4*c.worn[i])),
    'gear_oil_sample':lost(1.),'belt_ribs':lambda c,q,i:2.3-1.35*c.worn[i],'chain_stretch':lambda c,q,i:3*(c.worn['timing_chain']+.5*c.worn['chain_guide']+.5*c.worn[i])+.5,
    'battery_health':lost(.5),'battery_voltage':lambda c,q,i:12.72-1.2*c.aged.get('flat',0.),'coolant_inhibitor':lambda c,q,i:100*max(0.,1-c.aged.get('coolant',0.)),'fluid_water':lambda c,q,i:.2+100*WATER*c.aged.get('brake_fluid_'+q,0.),
    'clutch_lining':lambda c,q,i:3.2-1.5*c.worn[i],'gear_backlash':lambda c,q,i:.12+.30*max((c.worn[f'gear.{n}'] for n in range(1,8) if c.on[f'gear.{n}']),default=0.),'final_backlash':lambda c,q,i:.15+.17*c.worn[i],
    'diff_breakaway':lost(.6),'fuel_flow':lambda c,q,i:100*(1-.25*c.worn[i])*(1-.35*c.worn['fuel_filter'])*(1-.10*c.worn['fuel_regulator']),'hose_hardness':lambda c,q,i:65+16*c.worn[i]}
def shelved(now,before,tyres):
    """Tyres that stood in the garage during the race are as old as before it."""
    if 'driven' not in now:return now
    race=[a-b for a,b in zip(now['driven'],before.get('driven',(0.,0.)))]
    for t in tyres:
        now.get('aged',{}).pop(t,None)
        if t in before.get('aged',{}):now.setdefault('aged',{})[t]=before['aged'][t]
        now.setdefault('fitted_at',{})[t]=[round(a+b,4) for a,b in zip(before.get('fitted_at',{}).get(t,(0.,0.)),race)]
    return now
@functools.lru_cache(1)
def ages():
    """What never changes of age(), handed to C++ once."""
    parts=list(PARTS);at={p:n for n,p in enumerate(parts)};names=list(SCREWS);belt=[names.index(i) for i in SYSTEM['belt']];first=lambda k:engine.AGEING[k].start
    kinds=dict(turbo=3,gear=4,crown_wheel=4,diff_carrier=4,water_pump=5,core_plug=6);around=[kinds.get(k,(2 if k in ('ring_top','ring_second','ring_oil','block','piston') else 1) if k in GRIMY else 0) for _,k,_ in WEARERS]
    uses=lambda r:[[first(key)+n,share,int(key=='gear_load')] for key,n,share in r if key!='starts'];valves=[f'{n}{v}' for n in range(1,9) for v in ('i1','i2','e1','e2')]
    charges,tensioner=next(i for i,s in SCREWS.items() if s['name']=='Charge cable nut'),'drive_belt.tensioner'
    ok(lib.quiet_lives(json.dumps(dict(parts=[[at[i],a,int(i.endswith('.r')),METAL.get(k,0.),uses(r)] for (i,k,r),a in zip(WEARERS,around)],fluids=[uses(r) for _,r in AGERS],guides=[at[i] for i in GUIDES],rings=[at[i] for i in OIL_RINGS],
        valve=[at['valve.'+v] for v in valves],seat=[at['valve_seat.'+v] for v in valves],belt_screws=belt,belt_clamp=[.3*CLAMP[i] for i in SYSTEM['belt']],tyre=[at['tyre.'+c] for c in CORNERS],disc=[at['disc.'+c] for c in CORNERS],
        one=[*(at[i] for i in ('engine_oil_type','oil_filter','gear_oil_type','turbo_oil.l','turbo_oil.r','drive_belt','alternator','battery')),names.index(charges),names.index(tensioner),*(first(k) for k in ('distance','run_time','crank_turns','rubber_heat','disc_swings')),engine.size(engine.AGEING)],
        tension=LOOSE*CLAMP[tensioner],turns_hour=REFERENCE['crank_turns'],rubber_hour=REFERENCE['rubber_heat'],rubber_life=RUBBER['rubber_heat'],swings_hour=REFERENCE['disc_swings'],cracks=CRACKS,seat_life=SEAT_LIFE)).encode()))
    return dict(around=around,landing=[(n,j) for n in range(1,9) for j in range(4)])
