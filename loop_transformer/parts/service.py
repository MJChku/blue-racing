"""What a workshop measures to know how worn the car is. The readings are in wear.py; the limits are those a manual would give (estimates)."""
from .book import CORNERS,PLACE
SIDE=dict(l='left',r='right')
def service(b):
    g=b.gauge;have=b.parts
    for c in CORNERS:
        at=PLACE[c]
        g('tread.'+c,f'Tread depth, {at}','tyre.'+c,'Tread depth gauge','mm',1.6,9.,.1,effect='Worn tread runs hotter and lets go in the rain. At the end the tyre bursts.')
        g('rubber.'+c,f'Rubber hardness, {at}','tyre.'+c,'Shore A hardness gauge','Shore',55,70,1,effect='Heat makes the rubber hard, and hard rubber grips less.')
        g('pad_depth.'+c,f'Brake lining, {at}','pad_outer.'+c,'Lining gauge','mm',3.,11.5,.1,on=['pad_inner.'+c],effect='A thin lining passes more heat to the fluid and is soon gone: then steel runs on steel.')
        g('disc_thickness.'+c,f'Disc thickness, {at}','disc.'+c,'Micrometer','mm',34.4,36.1,.01,effect='A thin disc holds less heat, runs hotter and cracks.')
        g('disc_crack.'+c,f'Longest heat crack in the disc, {at}','disc.'+c,'Steel rule','mm',0,25,1,effect='Each hard stop lets the cracks grow, until the disc breaks.')
        g('wheel_play.'+c,f'Play of the wheel, {at}','bearing.'+c,'Dial gauge on the rim','mm',0,.1,.01,on=['rim.'+c],effect='The wheel bearing is worn. It will collapse, and the wheel comes off.')
        g('joint_play.'+c,f'Most play in the rod ends, {at}','lower_front.'+c,'Pry bar and dial gauge','mm',0,.10,.01,effect='Loose rod ends make the steering vague. A worn one pulls out of its joint. Read them one by one with the link off, or renew the set.')
        g('damper_force.'+c,f'Damping force, share of its card, {at}','damper.'+c,'Damper dynamometer','%',70,105,1,off=['damper.'+c],effect='Its oil is thin and its gas is lost: the wheel hops and the car floats.')
        g('spring_length.'+c,f'Free length of the spring, {at}','spring.'+c,'Steel rule','mm',197 if c[0]=='f' else 202,201 if c[0]=='f' else 206,.5,off=['spring.'+c],effect='The spring has set. The car sits low on this corner.')
        g('hose_swell.'+c,f'Swelling of the brake hose under pressure, {at}','brake_hose.'+c,'Caliper gauge','mm',0,.5,.05,effect='The pedal gets long. In the end the hose bursts and its circuit is lost.')
        for k,name in (('hub','hub'),('upright','upright'),('rim','rim')):
            g(f'crack_{k}.{c}',f'Longest crack in the {name}, {at}',f'{k}.{c}','Dye penetrant','mm',0,.3,.1,off=[f'{k}.{c}'],effect='A crack that shows does not stop growing.')
    for s,name in SIDE.items():
        g('shaft_crack.'+s,f'Longest crack in the drive shaft, {name}','drive_shaft.'+s,'Dye penetrant','mm',0,.3,.1,off=['drive_shaft.'+s],effect='A crack that shows does not stop growing.')
        g('turbo_play.'+s,f'Play of the turbocharger shaft, {name}','turbo.'+s,'Dial gauge','mm',.02,.15,.01,off=['air_filter.'+s],effect='The wheels touch the housing: less boost, then the turbocharger seizes.')
        g('air_drop.'+s,f'Pressure drop over the air filter, {name}','air_filter.'+s,'Water gauge','mbar',0,25,1,effect='A clogged filter costs power at high revs.')
        for cam in ('intake','exhaust'):
            g(f'cam_lift_{cam}.{s}',f'{cam.capitalize()} cam lift, share of new, {name}',f'cam_{cam}.{s}','Dial gauge','%',97.5,100,.1,off=['cam_cover.'+s],effect='Worn lobes open the valves less, which costs power.')
    for n in range(1,9):
        s='l' if n%2 else 'r'
        g(f'compression.{n}',f'Compression, cylinder {n}','head.'+s,'Compression tester','bar',12,15,.1,off=[f'plug.{n}'],effect='Gas gets past the rings, a valve or the head gasket. The leak-down test says how much.')
        g(f'spark_gap.{n}',f'Gap of the spark plug, cylinder {n}',f'plug.{n}','Feeler gauge','mm',.6,.85,.01,off=[f'plug.{n}'],change=f'plug_gap.{n}',gain=1,effect='Too wide a gap misfires under boost. Too narrow a one burns badly.')
        for k,name in (('con_rod','connecting rod'),('piston','piston')):
            g(f'crack_{k}.{n}',f'Longest crack in the {name}, cylinder {n}',f'{k}.{n}','Dye penetrant','mm',0,.3,.1,off=[f'{k}.{n}'],effect='It breaks at high revs and goes through the block.')
    g('oil_metal','Metal in the engine oil','engine_oil_type','Oil sample','ppm',0,100,1,effect='Something inside the engine wears fast: read the bearings, the cams and the rings.')
    g('oil_viscosity','Viscosity of the engine oil at 100 °C, share of new','engine_oil_type','Oil sample','%',86,101,1,effect='Fuel and shear have thinned it. The bearings lose their film.')
    g('oil_additives','Additives left in the engine oil','engine_oil_type','Oil sample','%',30,100,1,effect='Without additives, everything in the engine that slides wears faster.')
    g('oil_filter_drop','Pressure drop over the oil filter','oil_filter','Oil pressure gauge','bar',.1,.5,.01,effect='Over .7 bar its bypass opens and dirty oil goes to the bearings.')
    g('gear_oil_sample','Additives left in the gearbox oil','gear_oil_type','Oil sample','%',40,100,1,effect='The film gets thin and the gear teeth pit.')
    g('belt_ribs','Rib depth of the drive belt','drive_belt','Belt wear gauge','mm',1.5,2.4,.05,effect='A worn belt slips, then snaps: no coolant flow and no current.')
    g('chain_stretch','Travel of the chain tensioner','chain_tensioner','Depth gauge','mm',0,4,.1,effect='The chain and its guides are worn and the cams run late. When it breaks, the valves hit the pistons.')
    g('battery_health','Capacity of the battery','battery','Battery tester','%',70,100,1,effect='An old battery does not last long without the alternator.')
    g('battery_voltage','Voltage of the battery at rest','battery','Multimeter','V',12.3,12.8,.01,effect='The alternator does not keep up. Look at the belt and the alternator.')
    g('coolant_inhibitor','Corrosion inhibitor left in the coolant','header_tank','Test strip','%',40,100,5,effect='Old coolant eats the water pump and the core plugs. Flush it.')
    for a,name in (('front','front'),('rear','rear')):g('fluid_water.'+a,f'Water in the brake fluid, {name}','reservoir_'+a,'Brake fluid tester','%',0,2.2,.1,effect='Wet fluid boils in a hard stop and the pedal goes to the floor. Flush it.')
    g('clutch_lining','Clutch lining','clutch','Feeler through the inspection hole','mm',2.3,3.3,.05,effect='The clutch slips at full torque, gets hot and burns.')
    g('gear_backlash','Most backlash of the gears','gear_case','Dial gauge','mm',.08,.30,.01,effect='The teeth are pitted and the dogs are round. In the end a gear loses its teeth.')
    g('final_backlash','Backlash of the crown wheel','crown_wheel','Dial gauge','mm',.10,.25,.01,effect='A worn final drive runs hot and loses its teeth.')
    g('diff_breakaway','Breakaway torque of the differential, share of its setting','diff_plates','Torque wrench on a wheel','%',65,105,1,effect='The plates are worn: the inside wheel spins on the way out of a bend.')
    g('fuel_flow','Flow of the fuel pump through its filter, share of new','fuel_pump','Measuring jug','%',80,100,1,effect='The mixture runs lean at full power. Look at the filter first.')
    g('hose_hardness','Hardness of the coolant hoses','coolant_pipes','Shore A hardness gauge','Shore',55,75,1,effect='Hard hoses crack at the clamps, and the coolant is gone in a minute.')
    for i in [x['part'] for x in b.gauges.values()]:
        if i not in have:raise ValueError('Gauge on unknown part '+i)
