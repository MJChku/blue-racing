"""Warm, fully fuelled mid-engined reference assembly, SI."""
import math
import numpy as np
from . import SPEC


PIECES=SPEC['air'].stop-SPEC['air'].start


def piece(kind,holder,at,out,ahead,span,chord,thick=0.,round=1.,extra=0.,share=1.):
    """One piece of what meets the air, in the order of spec.def."""
    return [kind,holder,*at,*out,*ahead,span,chord,thick,0,0,round,0,0,0,extra,share,0,0]


def air(pieces):
    return dict(air_n=len(pieces),air=sum(pieces,[])+[0.]*(PIECES-24*len(pieces)))


def blunt(holder,at,area):
    """A square plate that faces ahead with this drag area. Its coefficient is 1.128 (Viterna, aspect ratio 1)."""
    a=math.sqrt(area/1.128)
    return piece(0,holder,at,(0,0,1),(0,1,0),a,a)


def flank(holder,at,area):
    a=math.sqrt(area/1.128)
    return piece(0,holder,at,(1,0,0),(0,0,1),a,a,.12*a)


def wing(holder,at,down):
    """A thick wing of aspect ratio 6 at a lift coefficient of about .6 that presses down with this area."""
    chord=math.sqrt(down/.6/6);t=.1345
    return piece(0,holder,at,(0,math.cos(t),math.sin(t)),(0,-math.sin(t),math.cos(t)),6*chord,chord,.12*chord)


def reference():
    s = {name: (0. if span.stop-span.start == 1 else [0.]*(span.stop-span.start))
         for name, span in SPEC.items()}
    s.update(mass=1209., com=[0,.49,-.25], inertia=[1950,2160,430,0,0,0],
             fuel=40., tank_pos=[0,.37,-.25], driver_mass=75., driver_pos=[0,.55,.22],
             hull=[-.94,.108,-2.16,.94,1.19,2.19], torsion=1.8e6,
             outline=[0,2.190,.379,2.164,.596,2.086,.719,1.994,.905,1.717,.921,1.645,.912,.911,.900,.150,.912,-.703,.940,-1.708,.930,-1.901,.874,-2.043,.663,-2.097,.402,-2.143,0,-2.160])
    # 49 kg per corner plus 1 kg per link. Engine and body panels are in sprung mass.
    s.update(link_mass=[1.]*20, upright_mass=[22.]*4, wheel_mass=[27.]*4,
             upright_inertia=[.25,.15,.22]*4, wheel_spin_inertia=[1.45]*4,
             wheel_diam_inertia=[.77]*4, coil_bottom_link=[.78]*4,
             damper_gas=[120.]*4, arb_rate=[17000.,26000.], rack_per_rad=.16,
             rack_max=.077, rack_rate=.42, steer_stiffness=9e6)
    for name in ('link_in','link_out','link_len','wheel_pos','upright_com','coil_top','coil_bottom',
                 'spring_rate','spring_free','spring_seat','coil_min','coil_max','stop_gap',
                 'stop_rate','tyre_radius','damper_bump','damper_rebound'):
        s[name]=[]
    s['damper_v']=[0,.025,.05,.1,.2,.4,.7,1.2]
    axle_load=(1209*(-.25)+40*(-.25)+75*.22)/(2*1.395)
    for i in range(4):
        side=1 if i%2==0 else -1
        z=1.395 if i<2 else -1.395
        hub=np.array([side*.83,.343,z])
        lower=np.array([side*.765,.205,z+.015])
        upper=np.array([side*.717,.508,z-.023])
        outer=np.array([lower,lower,upper,upper,[side*.75,.32,z-.155]])
        inner=np.array([[side*.31,.223,z+.265],[side*.31,.202,z-.29],
                        [side*.425,.468,z+.235],[side*.425,.456,z-.24],
                        [side*.325,.312,z-.162]])
        lower_in=inner[:2].mean(axis=0)
        bottom=lower_in+.78*(lower-lower_in)
        top=np.array([side*.54,.68,z])
        length=np.linalg.norm(top-bottom)
        # Virtual unit heave with all five lengths fixed.
        n=outer-inner
        n/=np.linalg.norm(n,axis=1)[:,None]
        J=np.vstack([np.column_stack([n,np.cross(outer-hub,n)]),[0,1,0,0,0,0]])
        twist=np.linalg.solve(J,[0,0,0,0,0,1])
        mr=.78*np.dot((top-bottom)/length,twist[:3]+np.cross(twist[3:],lower-hub))
        sprung=(1324/2+(axle_load if i<2 else -axle_load))/2
        k=(107000 if i<2 else 180000)/mr**2
        preload=((sprung+2.5)*9.81/mr-120)/k
        for name,values in [('wheel_pos',hub),('upright_com',hub),('link_out',outer.ravel()),
                            ('link_in',inner.ravel()),('link_len',np.linalg.norm(outer-inner,axis=1)),
                            ('coil_top',top),('coil_bottom',bottom)]:
            s[name].extend(map(float,values))
        for name,value in [('spring_rate',k),('spring_free',length-.09+preload),('spring_seat',.09),
                           ('coil_min',length-.075),('coil_max',length+.095),('stop_gap',.055),
                           ('stop_rate',6e5),('tyre_radius',.343+(sprung+54)*9.81/200000)]:
            s[name].append(float(value))
        for name,coeff in [('damper_bump',5100),('damper_rebound',7600)]:
            s[name].extend(coeff*v/(1+v/.7) for v in s['damper_v'])
    s.update(tyre_width=[.265,.265,.315,.315], tyre_mu=[1.34]*4, tyre_load_sens=[.09]*4,
             tyre_cornering=[19.,19.,14.,14.],tyre_long=[21.]*4, tyre_pressure=[215000.]*4,
             tyre_carcass_rate=[200000.]*4,tyre_temp_best=[80.]*4,tyre_temp_width=[48.]*4,
             tyre_temp=[70.]*4,tyre_wear_rate=[1.2e-12]*4,tyre_tread=[.007]*4,tyre_gas_mass=[.108]*4)
    # Air: a blunt body with a tall side, and one wing at each end.
    s.update(aero_n=3,aero_pos=[0,.47,.05,0,.17,1.57,0,.91,-1.61]+[0.]*39,aero_joint=list(range(16)),aero_mass=[20.,5.,9.]+[0.]*13,
             **air([blunt(0,(0,.47,.05),.68),flank(0,(0,.47,.05),1.4),wing(0,(0,.47,.05),.20),wing(1,(0,.17,1.57),.27),wing(2,(0,.91,-1.61),.51)]))
    s.update(torque_rpm=[0,800,1200,1800,2400,3000,3500,4000,4500,5000,5500,6000,6500,7000,7500,8000],
             torque_nm=[130,230,300,380,465,535,560,565,566,570,570,565,559,532,492,456],
             boost_ref=85000.,boost_max=85000.,boost_time=.24,boost_rpm=2100.,
             crank_inertia=.16,engine_friction=[14,.0017,1e-7],idle=950.,limiter=8100.,
             throttle_map=[0,.24,.50,.77,1],throttle_time=.048,bsfc=7.3e-8,mixture=1,
             coolant_mass=13.,cool_area=.63,oil_mass=7.,oil_area=.23,intercooler=.78,
             engine_health=1.,engine_mass=203.,engine_pos=[0,.39,-.69],mount_rate=[1.5e6]*4,
             mount_pos=[.30,.37,-.38,-.30,.37,-.38,.28,.37,-1.,-.28,.37,-1.],
             gears=7,ratio=[0,2.37,1.78,1.45,1.17,1,.82,.70],final=3.95,
             drive_efficiency=.92,gear_inertia=.045,clutch_torque=720.,shift_up_time=.08,
             shift_down_time=.13,shift_up_rpm=[7900]*8,shift_down_rpm=[2800]*8,blip=.75,
             shaft_rate=[16000.]*2,shaft_strength=[8000.]*2,diff_preload=110.,diff_power=.38,
             diff_coast=.12,diff_viscous=100.)
    s.update(pedal_force=580.,pedal_ratio=4.6,balance_bar=.595,master_area=[.00031,.00031],
             line_volume=[.00008]*2,brake_time=.048,piston_area=[.0041,.0041,.0036,.0036],
             pad_radius=[.155,.155,.147,.147],pad_temp=[20,150,400,650,900],
             pad_mu=[.37,.43,.44,.40,.23]*4,disc_mass=[8.,8.,6.8,6.8],disc_area=[.23]*4,
             duct_flow=[1.]*4,pad_depth=[.012]*4,abs_on=1.,abs_slip=[.13,.13],
             abs_release=14.,abs_apply=4.,tc_on=1.,tc_slip=[.18]*8,tc_cut=3.,tc_return=1.5,
             esc_gain=.15,esc_threshold=.14,esc_max=.12)
    s.update(master_stroke=.028,hose_give=[4e-14]*2,line_length=[1.2,3.6],brake_reserve=[1e-4]*2,fluid_boil=503.15,pad_face=[.0093,.0093,.0068,.0068],
             pad_mass=[.7]*4,caliper_mass=[3.4,3.4,2.5,2.5],piston_rim=[.64,.64,.38,.38],disc_conductivity=[48.]*4,disc_vent=[1.]*4,disc_radius=[.185,.185,.175,.175])
    s['disc_area']=[2*math.pi*(r*r-.112**2) for r in s['disc_radius']]
    return s
