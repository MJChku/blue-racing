"""Normal-use experiments with the game Room and catalogue build, SI unless labelled."""
from pathlib import Path
import argparse
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine.check_engine import _game
from engine import World, SPEC
import circuit


def grid():
    game=_game()
    room=game.Room(True,None)
    room.log=lambda *_:None
    car=game.Car("handling",2,owner="local",assembly=game.Assembly())
    car.study()
    car.driver.seed=1.
    room.cars.append(car)
    room.place(car)
    room.run="racing"
    return room,car


def limits(car):
    skill=car.driver.skill
    speed=np.array([20.,40.,70.])
    print("learned speed m/s, lateral and braking m/s²",np.round([speed,
          [skill.corner(v) for v in speed],[skill.brakes(v) for v in speed]],3),flush=True)


def lap():
    room,car=grid()
    names=["Quiddelbacher Höhe","Flugplatz","Fuchsröhre","Karussell","Pflanzgarten","Sprunghügel"]
    samples={name:[] for name in names}
    start=car.s
    while car.s<start+circuit.LENGTH and car.finish is None and room.t<750:
        room.step()
        a=car.raw
        name=circuit.section(car.s)
        if name in samples:
            samples[name].append((car.s,car.speed*3.6,sum(a["load"]),a["acceleration"][1],min(a["load"])))
    for name,rows in samples.items():
        if not rows:continue
        data=np.array(rows)
        lo=data[data[:,2].argmin()];hi=data[data[:,2].argmax()]
        print(name,"min/max kN, station m, speed km/h",np.round([lo[2]/1000,lo[0],lo[1],hi[2]/1000,hi[0],hi[1]],2),
              "airborne samples",np.sum(data[:,2]<1),flush=True)
    print("lap seconds, distance m, incidents",round(room.t,2),round(car.s-start),car.incidents,flush=True)
    assert car.s>=start+circuit.LENGTH


def put(world,car,at,speed,offset=0.,changes=None):
    i=world.car_add(changed_spec(car,changes or {}),at,offset,speed)
    for j,values in car.joints.items():world.car_joint(i,j,values)
    return i


def station(car,speed,offset=0.,changes=None,at=18500.):
    w=World(_game().TRACK)
    return w,put(w,car,at,speed,offset,changes)


def run(w,i,u,seconds,dt=.01):
    rows=[]
    for _ in range(round(seconds/dt)):
        w.car_input(i,u);w.world_step(dt);rows.append(w.car_state(i))
    return rows


def following(car):
    samples={}
    span=np.ptp(car.spec[SPEC['hull']].reshape(2,3)[:,2])
    for gap,offset in [(None,0),(10,0),(20,0),(40,0),(10,3),(0,2.6),(0,-2.6)]:
        w,i=station(car,200/3.6);lead=None
        if gap is not None:lead=put(w,car,18500+(gap+span if gap else 0),200/3.6,offset)
        def control(wheel):
            u=[wheel,.45,0,0];w.car_input(i,u)
            if lead is not None:w.car_input(lead,u)
        control(0);w.world_step(.06);s=w.car_state(i)
        control(.060);trace=[]
        for _ in range(45):
            w.world_step(.01);a=w.car_state(i);trace.append(abs(a['acceleration'][0]))
        samples[gap,offset]=[-s["aero_force"][2],s["axle_downforce"][0],s["oil_cooler_ua"],max(trace),s["side_draft_force"]]
        print("200 km/h gap, offset, drag/down/front down N, oil UA W/K, inlet deficit m/s, lateral N, peak cornering g",
              gap,offset,np.round([-s['aero_force'][2],-s['aero_force'][1],s['axle_downforce'][0],s['oil_cooler_ua'],s['inlet_deficit'],
                                    s['side_draft_force'],max(trace)/9.81],3),flush=True)

    for k in range(4):
        assert samples[10,0][k]<samples[20,0][k]<samples[40,0][k]<samples[None,0][k]
    assert samples[10,3][0]>samples[10,0][0]
    assert samples[0,2.6][4]<0<samples[0,-2.6][4]
    assert np.isclose(samples[0,2.6][4],-samples[0,-2.6][4],rtol=.01)


def straight(car):
    # Paired pulls from the same speed over the finite, graded Döttinger Höhe.
    span=np.ptp(car.spec[SPEC['hull']].reshape(2,3)[:,2])
    for gap in [None,10,20,40]:
        w,i=station(car,260/3.6,at=17960)
        lead=put(w,car,17960+span+gap,260/3.6,changes={
            'torque_nm':1.6*car.spec[SPEC['torque_nm']], 'final':.88*car.spec[SPEC['final']]}) if gap else None
        speeds=[];gaps=[];integral=0.
        while True:
            a=w.car_state(i);v=a['velocity'][2]
            if a['s']>=19200:break
            def steer(b):
                return np.clip(2.8*circuit.bend[circuit.index(b['s'])]-.025*b['y']-.72*b['yaw'],-.12,.12)
            w.car_input(i,[steer(a),1,0])
            if lead is not None:
                b=w.car_state(lead);clear=b['s']-a['s']-span
                error=v+.45*(gap-clear)-b['velocity'][2]
                integral=np.clip(integral+.025*error,-.45,.60)
                gas=.63+.30*error+integral
                w.car_input(lead,[steer(b),np.clip(gas,0,1),np.clip(-gas,0,.4)]);gaps.append(clear)
            w.world_step(.05);speeds.append(v*3.6)
            assert len(speeds)<600
        print("Döttinger Höhe gap, achieved mean m, peak km/h",gap,round(np.mean(gaps),2) if gaps else None,
              round(max(speeds),2),flush=True)


def road(car):
    peaks=[]; flights=[]
    for offset in [0,-4.35]:
        w,i=station(car,30,offset,at=1056)
        rows=run(w,i,[0,.22,0],.68,.001)
        curb=[r for r in rows if max(r['kerb_load'])>0]
        print("Hatzenbach offset, kerb contact ms, wheel peak kN, peak roll rate rad/s",offset,len(curb),
              round(max(max(r['load']) for r in rows)*.001,2),
              round(max(abs(r['angular_velocity'][2]) for r in rows),3),flush=True)
        assert bool(curb)==bool(offset)
        peaks.append(max(max(r["load"]) for r in rows))
    assert peaks[1]>peaks[0]
    for speed in [185,220,250]:
        w,i=station(car,speed/3.6,at=2820)
        rows=run(w,i,[0,.32,0],1.9,.001)
        loads=np.array([sum(r['load']) for r in rows])
        flight=np.flatnonzero(loads<1);flights.append(len(flight))
        print("Flugplatz approach km/h, min load kN, all-four airborne ms, subsequent peak kN",
              speed,round(loads.min()/1000,2),len(flight),round(loads[loads.argmin():].max()/1000,2),flush=True)
    assert flights[0]==0 and 0<flights[1]<flights[2]
    # Compare the bank normal with gravity and centripetal acceleration in the slab centre.
    radius=1/abs(circuit.bend[12160//4]);v=70/3.6;angle=np.deg2rad(30)
    print("Karussell at 70 km/h: local radius, steady N/mg, required lateral friction",
          np.round([radius,np.cos(angle)+v*v*np.sin(angle)/(9.81*radius),
                    (v*v*np.cos(angle)/radius-9.81*np.sin(angle))/(9.81*np.cos(angle)+v*v*np.sin(angle)/radius)],3))


def terminal(car):
    # A stronger pace vehicle can hold station ahead of a following vehicle at maximum power.
    span=np.ptp(car.spec[SPEC['hull']].reshape(2,3)[:,2])
    for gap in [None,10.,20.,40.]:
        w=World();i=put(w,car,0,83.)
        lead=put(w,car,span+gap,83.,changes={'torque_nm':1.6*car.spec[SPEC['torque_nm']],
                                        'final':.88*car.spec[SPEC['final']]}) if gap else None
        tail=[];gaps=[];integral=0.;lateral=[];deficit=[]
        for tick in range(1400):
            a=w.car_state(i)
            def steer(b):return np.clip(-.025*b['y']-.7*b['yaw'],-.12,.12)
            w.car_input(i,[steer(a),1,0])
            if lead is not None:
                b=w.car_state(lead);clear=b['s']-a['s']-span
                target=a['velocity'][2]+np.clip(.45*(gap-clear),-3,3)
                err=target-b['velocity'][2];integral=np.clip(integral+.06*err,-.5,.65)
                gas=.61+.32*err+integral
                w.car_input(lead,[steer(b),np.clip(gas,0,1),np.clip(-gas,0,.4)])
                if tick>=1350:gaps.append(clear);lateral.append(a['y']-b['y']);deficit.append(a['wake_speed'])
            w.world_step(.1)
            if tick>=1350:tail.append(a['velocity'][2]*3.6)
        print("level terminal gap m, achieved gap m, km/h, range last 5 s",gap,
              round(np.mean(gaps),2) if gaps else None,round(np.mean(tail),3),round(np.ptp(tail),3),
              "lateral/deficit",np.round([np.mean(lateral),np.mean(deficit)],2) if gaps else [],flush=True)
        if gaps:assert abs(np.mean(gaps)-gap)<.4 and max(map(abs,lateral))<.5


def controls(car):
    for enabled in [0,1]:
        w,i=station(car,160/3.6,changes={'abs_on':enabled})
        rows=run(w,i,[0,0,1],2.2,.002)
        gain=np.array([r['abs_fraction'][0] for r in rows])
        peaks=np.sum((gain[1:-1]>gain[:-2]) & (gain[1:-1]>=gain[2:]))
        print("ABS, pressure cycles/s, min valve, end km/h, flat mm",enabled,round(peaks/2.2,1),
              round(min(gain),3),round(rows[-1]['velocity'][2]*3.6,1),np.round(1000*np.array(rows[-1]['flat_depth']),2),flush=True)
        flat=run(w,i,[0,.3,0],1.,.0005)
        struck=[r for r in flat if r['flat_runout'][0]>1e-6]
        # Remove the local smooth load trend around each sharp chord passage.
        load=np.array([r['load'][0] for r in flat]);residual=load[2:-2]-(load[4:]+load[:-4])/2
        hit=np.array([r['flat_runout'][0]>1e-6 for r in flat[2:-2]])
        print("released runout peak mm, rotation Hz, peak load pulse over 1 ms N",
              round(1000*max(max(r['flat_runout']) for r in flat),3),
              round(np.mean([r['spin_speed'][0] for r in flat[-100:]])/(2*np.pi),1),
              round(np.max(np.abs(residual[hit])),1) if hit.any() else 0)
        if enabled:assert not any(rows[-1]['flat_depth'])
        else:assert struck and max(rows[-1]['flat_depth'])>0
    driven=[]
    for enabled in [0,1]:
        w,i=station(car,11,changes={'tc_on':enabled})
        rows=run(w,i,[0,1,0,1],1.5,.005)
        cut=np.array([r['tc_fraction'] for r in rows])
        reductions=np.sum((np.diff(cut)<-1e-6) & (np.r_[0,np.diff(cut)[:-1]]>=-1e-6))
        driven.append(np.mean(np.abs([r['slip_ratio'][2:] for r in rows])))
        assert bool(reductions)==bool(enabled)
        print("TC, releases over 1.5 s, min torque fraction, max and mean abs driven slip, end km/h",enabled,reductions,
              round(min(r['tc_fraction'] for r in rows),3),round(max(max(r['slip_ratio'][2:]) for r in rows),2),round(np.mean(np.abs([r['slip_ratio'][2:] for r in rows])),3),
              round(rows[-1]['velocity'][2]*3.6,1))
    assert driven[1]<driven[0]
    balance=[]
    w,i=station(car,30);run(w,i,[.025,.55,0,3],.8)
    for name,u in [('power',[.025,.55,0,3]),('lift',[.025,0,0,3]),('trail',[.025,0,.25,3])]:
        b=w.world_copy();rows=run(b,i,u,.4)
        a=rows[-1]
        balance.append((abs(a["angular_velocity"][1]),sum(a["load"][:2])/sum(a["load"])))
        print(name,"yaw rate rad/s, front load share, longitudinal acceleration",np.round(
            [a['angular_velocity'][1],sum(a['load'][:2])/sum(a['load']),a['acceleration'][2]],3))
    assert np.all(np.diff(balance,axis=0)>0)
    drag=[]
    for gear in [3,5]:
        w,i=station(car,32);rows=run(w,i,[0,0,0,gear],1.3)
        drag.append(np.mean([a["acceleration"][2] for a in rows[-25:]]))
        print("closed throttle gear, rpm, longitudinal acceleration",gear,round(rows[-1]['rpm']),round(np.mean([a['acceleration'][2] for a in rows[-25:]]),2))
    assert drag[0]<drag[1]<0
    w,i=station(car,38);run(w,i,[0,.05,0,3],.8)
    rows=run(w,i,[0,1,0,3],1.5,.005)
    boost=np.array([r['boost'] for r in rows]);m=boost.min();M=boost.max()
    assert M>boost[0]+10000 and boost[0]<boost[1+np.argmax(boost>=m+.9*(M-m))]
    print("boost kPa start/peak, time to 90% rise s",np.round([boost[0]/1000,M/1000,(1+np.argmax(boost>=m+.9*(M-m)))*.005],3))
    rows=run(w,i,[0,1,0,4],.5,.002)
    print("upshift start/end gear, longitudinal acceleration min/max",rows[0]['gear'],rows[-1]['gear'],
          np.round(np.percentile([r['acceleration'][2] for r in rows],[2,98]),2))


def surfaces(car):
    braking=[]
    for offset,wet in [(0,0),(4,0),(8,0),(8,.001)]:
        w,i=station(car,25,offset)
        rows=run(w,i,[0,0,1,0,*([wet]*4)],.55)
        braking.append(-np.mean([a["acceleration"][2] for a in rows[-20:]]))
        print("surface offset m, film mm, tag, mean braking m/s2, cover",offset,wet*1000,rows[-1]['surface'],
              round(-np.mean([a['acceleration'][2] for a in rows[-20:]]),2),np.round(rows[-1]['soil_cover'],2))
    assert all(a>b for a,b in zip(braking,braking[1:]))
    w,i=station(car,23,8)
    rows=run(w,i,[0,.2,0],.28)
    # Steer back onto the asphalt, then follow this straight.
    cover=[]
    for n in range(600):
        a=w.car_state(i);steer=np.clip(-.03*a['y']-.8*a['yaw'],-.07,.07)
        w.car_input(i,[steer,.24,0]);w.world_step(.01)
        if max(a['surface'])==0:cover.append((n*.01,a['s'],max(a['soil_cover'])))
    assert len(cover)>1 and cover[-1][2]<.1<cover[0][2]
    if cover:print("soil after returning to asphalt: first/last seconds, station, covered fraction",np.round([cover[0],cover[-1]],3))
    for initial in [20.,80.]:
        room,c=grid()
        if initial==20:
            room.world.car_respec(c.car,changed_spec(c,{'tyre_temp':[20]*4}),tyres=range(4),discs=range(4))
        start=c.s;rotor=room.world.car_state(c.car)['disc_temp'][0]
        while c.s-start<1000 and room.t<90 and c.finish is None:room.step()
        print("first km, initial rubber/disc C, seconds, tread C, gauge bar, disc C",initial,round(rotor,2),round(room.t,2),
              np.round(c.raw['tread_temp'],1),np.round(np.asarray(c.raw['pressure'])*1e-5,2),np.round(c.raw['disc_temp'],1))
    w,i=station(car,37,changes={'esc_gain':0,'tc_on':0})
    rows=run(w,i,[.14,.95,0,2],1.4)
    hot=max(rows,key=lambda a:max(a['scrub_power']))
    print("slide peak scrub kW, hottest tread C, max pressure bar",round(max(hot['scrub_power'])*.001,1),
          round(max(max(r['tread_temp']) for r in rows),1),round(max(rows[-1]['pressure'])*1e-5,2))


def damaged(car):
    for burst in [False,True]:
        for speed in [0.,34.]:
            updates={'tyre_burst':[int(burst),0,0,0]}
            w,i=station(car,speed,changes=updates)
            rows=run(w,i,[.4 if not speed else 0,.12,0,1 if not speed else 4],2.0)
            print("burst, initial m/s, final front load N, toe shortening mm",burst,speed,
                  round(rows[-1]['load'][0]),round(1000*rows[-1]['link_shortening'][4],4))
            if burst:assert np.mean([a['load'][0] for a in rows[-20:]])>100
    # Paired full-lock manoeuvre in the same space with 0.1 mm permanent rod set.
    for steer in [.30,.40,.64]:
        speeds=[]
        for shorten in [0.,.0001]:
            links=np.zeros(20);links[5]=shorten;w=World()
            i=put(w,car,0,0,changes={'link_set':links})
            velocity=[]
            for n in range(250):
                w.car_input(i,[steer*min(1,n/50),.12,0,1]);w.world_step(.02)
                if n>=150:velocity.append(np.linalg.norm(w.car_state(i)['velocity']))
            speeds.append(float(np.mean(velocity)))
        print("steer rad, intact and 0.1 mm set m/s",steer,np.round(speeds,3))
        assert speeds[0]>1 and abs(speeds[1]-speeds[0])<.1*speeds[0]


def changed_spec(car,changes):
    spec=car.spec.copy()
    for k,v in changes.items():spec[SPEC[k]]=v
    return spec


if __name__=="__main__":
    groups=dict(limits=limits,lap=lap,following=following,terminal=terminal,straight=straight,road=road,controls=controls,surfaces=surfaces,damaged=damaged)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("groups",nargs="*",metavar="GROUP",help=", ".join(groups))
    args=parser.parse_args()
    for name in args.groups or groups:
        if name not in groups:parser.error("unknown experiment "+name)
        if name=="lap":lap()
        else:groups[name](grid()[1])
