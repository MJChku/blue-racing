"""Workshop orders. Each is a choice of parts and adjuster positions; the workshop turns it into the steps that get a car there."""
import json
from collections import Counter
import paint
from parts.tables import *
FL,FR,RL,RR=CORNERS;FRONT_,REAR_=CORNERS[:2],CORNERS[2:]
def each(name,front,rear=None):
    """The same setting on both sides of each axle."""
    return {**{f'{name}.{c}':front for c in FRONT_},**({f'{name}.{c}':front if rear is None else rear for c in REAR_})}
def camber(front,rear,toe_front,toe_rear):
    """Turns of both upper links, and of the tie rods that keep the toe right with them."""
    return {**each('length_upper_front',front,rear),**each('length_upper_rear',front,rear),**each('length_tie',toe_front,toe_rear)}
BUILDS={
 'standard':dict(name='Standard',note='As delivered',variants={},adjusters={}),
 'sprint':dict(name='Dry sprint',note='Soft tyres, little fuel, more downforce and boost',
    variants={**each('tyre','soft'),'arb_front':'stiff','diffuser':'seven','diff':'d3060',**each('rim','magnesium'),'battery':'lithium'},
    adjusters={'fuel':25,'wing_angle':4,'splitter_reach':5,'map_boost':.9,**each('perch',0.,11.),**each('pressure',1.42,1.46),**camber(-5.75,-4.5,-.375,-.625)}),
 'endurance':dict(name='Endurance',note='Hard tyres and pads that last, big coolers, full tank, calm engine',
    variants={**each('tyre','hard'),**each('pad_inner','endurance'),**each('pad_outer','endurance'),**each('brake_duct','large'),'radiator':'large','oil_cooler':'large','fuel_tank':'long','oil_filter':'race',**each('bearing','ceramic')},
    adjusters={'fuel':85,'wing_angle':3,'map_boost':.72,'map_mixture':.9,'map_limiter':8600,'rack_stop':4,**{f'map_up.{g}':8200 for g in range(1,7)},**each('perch',.5,10.5)}),
 'drift':dict(name='Drift',note='More steering lock, a locked differential, hard rear tyres, no driver aids',
    variants={'rack':'drift','diff':'locked','tyre.fl':'soft','tyre.fr':'soft','tyre.rl':'hard','tyre.rr':'hard','arb_front':'soft','wing':'low','crown_wheel':'f571','clutch':'triple'},
    adjusters={'rack_stop':0,'fuel':30,'map_tc':0,'map_esc':0,'map_abs':1,'balance_bar':-1.5,**each('pressure',1.4,1.9),**camber(-8.,-2.,-.5,-.25)}),
 'wet':dict(name='Wet',note='Wet tyres, soft springs and bars, gentle throttle, more traction control',
    variants={**each('tyre','wet'),**each('spring','soft'),'arb_front':'soft','arb_rear':'soft','diff':'d6060'},
    adjusters={'wing_angle':3,'splitter_reach':5,**each('perch',3.,13.),**each('blanket',45),**each('pressure',1.6,1.66),'balance_bar':-1.,'map_pedal25':14,'map_pedal50':36,'map_pedal75':64,'map_esc':45,**{f'map_tc_slip.{g}':8 for g in range(1,8)}})}
def measured(name):
    """The variants and adjusters of a fast build found by search; engine/PERFORMANCE.md has the measurements."""
    return json.loads((Path(__file__).resolve().parent/'engine'/f'{name}_setup.json').read_text())
# `cost` compares with the standard car over the same two dry laps (engine/PERFORMANCE.md).
BUILDS['track']=dict(name='Track day',note='Fast and stable. 568 kW, 94 kg lighter. Ideal lap 7:12, driven 7:36',cost=[
    'Tyres: the tread wears about twice as fast, 0.47 mm in two laps instead of 0.22 mm.',
    'Fuel: 26 L for two laps instead of 23 L. The tank holds 40 L, enough for about three laps.',
    'Brakes: the hottest disc reaches 555 °C, about 115 °C cooler than standard.',
    'Driving: easy. It finished all eight practice runs of two laps, with laps of 7:45 in Balanced and 7:36 in Push. The turbos are slow below 4,000 rpm, so keep the revs up.'],**measured('track'))
BUILDS['qualifying']=dict(name='Qualifying',note='For one fast lap. 566 kW, 101 kg lighter. Ideal lap 7:12, driven 7:37',cost=[
    'Driving: hard. It finished all eight practice runs of two laps, but in one of them it left the road and lost 40 seconds. The built-in driver does not find its extra speed: 7:45 in Balanced and 7:37 in Push, no faster than Track day.',
    'Brakes: the hottest disc reaches 788 °C, about 120 °C hotter than standard, and the pads wear more than twice as fast.',
    'Tyres: the tread wears about twice as fast, 0.48 mm in two laps instead of 0.22 mm.',
    'Fuel: it starts with 29 L and uses 26 L for two laps.'],**measured('qualifying'))
# Why an order changes a part or an adjuster, by the first word of its id. Anything else shows the note of the new version.
WHY=dict(tyre='More grip',rim='Less weight at the wheel, so the tyre follows the road better',bearing='Less rolling drag',disc='Takes more heat, and saves 6 kg at each wheel',caliper='More brake force at the rear',
    brake_duct='Keeps the discs cooler',duct_shutter='Closes the ducts a little for less drag and warmer brakes',turbo='More air at high revs',intercooler='Cooler air, so more boost without knock',injector='Feeds the extra power',
    con_rod='Survives higher revs',valve_spring='The valves still close at higher revs',cam_intake='More air at high revs',cam_exhaust='More air at high revs',cam_timing_intake='Moves power towards high revs',cam_timing_exhaust='Moves power towards high revs',
    header='Clears the exhaust at high revs',exhaust='Less back pressure and less weight',plenum='More air at high revs',throttle_body='More air at full throttle',air_filter='Less resistance to the air',piston='Higher compression for more torque',
    clutch='Holds the extra torque',drive_shaft='Carries the extra torque',flywheel='The engine revs up faster',crown_wheel='Taller gearing for the higher top speed',gear='Spaces the gears for the new power',shifter='Shorter gap in the drive at each shift',
    diff='Sets how much the rear wheels help each other out of bends',gear_case='Less weight',gear_oil_type='Less drag in the gearbox',battery='Less weight, low in the car',alternator='Less drag on the engine',fuel_tank='Less weight',seats='Less weight',
    window='Less weight high up',rear_window='Less weight high up',windscreen='Less weight high up',crash_front='Less weight at the end of the car',crash_rear='Less weight at the end of the car',splitter='More downforce at the front',splitter_reach='More downforce at the front',
    canard_angle_lower='More downforce at the front',canard_angle_upper='More downforce at the front',diffuser='More downforce with little drag',wing_angle='More downforce at the rear',spring='Matches the axle to the new downforce',arb_front='Lets the front tyres share the load better',
    balance_bar='Moves brake force between the axles to suit the new brakes',blanket='The tyres start at working temperature',pressure='A larger contact patch once hot',perch='Sets the ride height for the wing and the floor',
    length_upper_front='Sets the camber, so the outer tyre stands flat in bends',length_upper_rear='Sets the camber, so the outer tyre stands flat in bends',length_tie='Keeps the toe right with the new camber',fuel='Only what the run needs',
    map_boost='More pressure from the larger turbos',map_ignition='A little more torque',map_limiter='Uses the higher safe revs',map_up='Shifts where the next gear pulls harder',map_tc_slip='Lets the softer tyre slip to its best grip')
def reach(a,x):
    """The position an adjuster stops at when it is set to x: it moves in whole steps."""
    return x if x==a['default'] else a['min']+round((min(max(x,a['min']),a['max'])-a['min'])/a['step'])*a['step']
def target(build):
    """Every version and adjuster position of a build, with the standard ones for whatever it leaves open. `build` is a name or {variants, adjusters}."""
    b=build if isinstance(build,dict) else BUILDS.get(build) if isinstance(build,str) else None
    if not b:raise ValueError('No such build')
    v,s=b['variants'],b['adjusters']
    return {i:v.get(i,p['default']) for i,p in PARTS.items()},{i:reach(a,s.get(i,a['default'])) for i,a in ADJUST.items()}
def listed():
    """What the garage offers, as shown to the owner."""
    return [dict(id=i,name=b['name'],note=b['note'],cost=b.get('cost',[])) for i,b in BUILDS.items()]
SHEET=('total_mass','power_kw','torque_nm','downforce_250','brake_front','front_share','fuel_litres','drag_area')
def plan(car,build):
    """What an order changes on this car, and why. The work is done on a copy, so the list, the torques and the time are those of the real job."""
    from assembly import Assembly
    variants,settings=target(build);copy=Assembly(car.save());was=car.inspect()['sheet'];r=copy.do_build(dict(id=build));now=copy.inspect()
    parts,knobs,screws={},{},Counter();stem=lambda i:i.split('.')[0]
    changed=[i for i in PARTS if car.variant[i]!=variants[i]]
    for i in changed:parts.setdefault((stem(i),car.variant[i],variants[i]),[]).append(i)
    for i,x in settings.items():
        if abs(car.set[i]-x)>1e-9:knobs.setdefault((stem(i),car.set[i],x),[]).append(i)
    for o in r['ops']:
        if o['op']=='torque':s=SCREWS[o['id']];screws[s['part'],s['name'],s['torque']]+=1
    fitted=set(changed);torques={}
    for (part,name,torque),n in screws.items():
        q=torques.setdefault((part in fitted,name if not re.search(r'\d$',name) else name.rstrip(' 0123456789'),torque),[0,part]);q[0]+=n
    return dict(id=build if isinstance(build,str) else None,ready=now['ready'],seconds=r['seconds'],
        parts=[dict(ids=ids,name=PARTS[ids[0]]['name'],old=VARIANT[ids[0],a]['name'],new=VARIANT[ids[0],b]['name'],variant=b,why=WHY.get(k) if build in ('track','qualifying') and k in WHY else VARIANT[ids[0],b]['note']) for (k,a,b),ids in parts.items()],
        adjusters=[dict(ids=ids,name=ADJUST[ids[0]]['name'],old=a,new=b,unit=ADJUST[ids[0]]['unit'],why=WHY.get(k,'') if build in ('track','qualifying') else '') for (k,a,b),ids in knobs.items()],
        torques=[dict(part=part,name=name,torque=torque,count=n,own=own) for (own,name,torque),(n,part) in sorted(torques.items(),key=lambda x:(not x[0][0],-x[0][2]))],
        paint=[car.coat(),copy.coat()] if copy.paint!=car.paint else None,
        sheet={k:[was.get(k),now['sheet'].get(k)] for k in SHEET})
def do_build(self,op):
    """Turn this car into a build with real steps, whatever state it is in. The answer lists them in ops."""
    b=op.get('id');variants,settings=target(b);out=self.do_service(dict(op='service',scope='all',limit=op.get('limit',.05),crew=op.get('crew',4),variants=variants,adjusters=settings,record=True))
    coat=paint.clean(b['paint']) if isinstance(b,dict) and 'paint' in b else self.paint
    if coat!=self.paint:self.paint=coat;out['changed']['paint']=self.coat();out['ops'].append(dict(op='paint',**self.coat()))
    return out
def operations(build):
    """The steps from the standard car to a build, for act()."""
    from assembly import Assembly
    return Assembly().act(dict(op='build',id=build))['ops']
