"""Production garage, learner, ideal line and two dry laps. Run from any directory."""
import argparse
import json
import math
from pathlib import Path
import random
import sys

import numpy as np

GAME = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(GAME), str(GAME.parent / 'loop_benchmark')]
import arena
import driver
import ideal
from assembly import Assembly
from engine import pack

# Keep these offline experiments out of the player's learned-car cache.
driver._KEEP = GAME / 'engine' / '.cache' / 'performance-skills'

def assembly(recipe):
    a = Assembly()
    if recipe:
        a.act(dict(op='service', scope=[], **recipe))
    return a


def ingredients(a):
    return pack(a.spec()), {arena.spot(k): v for k, v in a.installed_joints().items()}


def score(a):
    spec, joints = ingredients(a)
    skill = driver.learn(spec, joints)
    model = ideal.Car(skill)
    k, length = ideal.path(np.asarray(arena.LINE))
    v = ideal.drive(model, k, length, ideal.bends(model, k))
    return dict(ideal=float(np.sum(length/v)), pads=skill.lat, go=skill.go, stop=skill.stop,
                g200=float(model.side(200/3.6)/9.80665))


def straight(a, start=0., stage=0.):
    spec, joints = ingredients(a)
    track = driver.ring(6000.)
    skill = driver.learn(spec, joints)
    car = driver._Trial(spec, joints, track, start)
    steer = lambda: driver._keep(car, 1/6000., skill)
    while car.t < stage-1e-8:
        car.go(steer(), 1., 1.)
    marks, changes, samples = {}, [], []
    last_speed = car.v
    gear = car.gear
    origin = car.t
    while car.t-origin < 100:
        previous = car.v
        car.go(steer(), 1., 0.)
        t = car.t-origin
        if t <= 95.: last_speed = car.v
        for k in (10, 30, 50, 70, 100, 150, 200, 300):
            if k not in marks and previous < k/3.6 <= car.v:
                marks[k] = round(t-.02*(car.v-k/3.6)/(car.v-previous), 3)
        if car.gear != gear:
            changes.append((round(t,2),round(3.6*car.v,1),car.gear))
            gear = car.gear
        if t < 6 and round(t/.02)%10 == 1:
            state = car.w.car_state(car.i)
            samples.append([round(q,3) for q in (t,3.6*car.v,car.rpm,state['clutch'],
                            state['boost']/1.e5,state['tc_fraction'],car.slips[2],car.ax)])
    top = car.v
    stops = {}
    for k in (100,200):
        car = driver._Trial(spec,joints,track,k/3.6+1)
        for _ in range(25): car.go(steer(),.2,0.)
        while car.v > k/3.6 and car.t < 15: car.go(steer(),0.,.1)
        if car.v > k/3.6: raise ValueError('Could not establish the brake entry speed')
        s = car.s
        while car.speed>.3 and car.t<20: car.go(steer(),0.,1.)
        stops[k] = round(car.s-s,2)
    return dict(start_mps=start,stage_s=stage,marks=marks,shifts=changes,top_kmh=round(3.6*top,2),
                final_acceleration_mps2=round((top-last_speed)/5,4),stops=stops,samples=samples)


def pull(a):
    """Fixed fifth-gear WOT sweep. Include boost and actual shaft torque, with no upshift."""
    spec,joints=ingredients(a)
    skill=driver.learn(spec,joints)
    car=driver._Trial(spec,joints,driver.ring(6000.),11.)
    spec_map=a.spec()
    rows=[]
    while car.t<55:
        car.go(driver._keep(car,1/6000.,skill),1,0,5)
        b=car.w.car_state(car.i)
        if car.gear==5 and b['clutch']>.995 and car.t>.5 and b['tc_fraction']>.99:
            rows.append((car.rpm,b['engine_torque'],b['boost']/1e5))
        if car.rpm>spec_map['limiter'][0]-40 and car.gear==5:break
    if not rows: raise ValueError('The fifth-gear pull never reached full clutch and torque')
    rows=np.array(rows)
    rows=rows[rows[:,0].argsort()]
    at=(2000,3250,4500,6000,7500,8500,8900)
    return dict(curve={r:[round(np.interp(r,rows[:,0],rows[:,j]),2) for j in (1,2)]
                       for r in at if rows[0,0]<=r<=rows[-1,0]},
                peak_kw=round(max(rows[:,0]*rows[:,1])*math.pi/30000,2))


def limits(a):
    """Hold speed and radius, then compare with the existing short steering input."""
    spec,joints=ingredients(a)
    skill=driver.learn(spec,joints)
    results={}
    for kmh in (75,200):
        target=kmh/3.6
        lo,hi=.65,1.7
        best={}
        for _ in range(9):
            g=(lo+hi)/2
            radius=target**2/(9.80665*g)
            car=driver._Trial(spec,joints,driver.ring(radius),target)
            gas=.22
            rows=[]
            while car.t<6.:
                error=target-car.v
                gas=np.clip(gas+.02*.16*error,0,1)
                car.go(driver._keep(car,1/radius,skill),np.clip(gas+.45*error,0,1),0)
                if abs(car.y)>3. or abs(car.beta)>.25:break
                if car.t>4.:
                    rows.append((car.v,car.y,car.v*car.rate,car.beta,*car.loads))
            if car.t>=6 and rows:
                q=np.array(rows)
                valid=(np.max(np.abs(q[:,1]))<1. and abs(q[:,0].mean()-target)<.3 and
                       np.ptp(q[:,1])<.35 and abs(q[:,2].mean()/9.80665-g)<.03)
            else:valid=False
            if valid:
                lo=g
                best=dict(g=round(q[:,2].mean()/9.80665,3),loads_N=q[:,4:].mean(axis=0).round().tolist(),
                          slip_deg=np.rad2deg(car.angles).round(2).tolist())
            else:hi=g
        results[kmh]=best
    w=arena.World(arena.TRACK)
    i=w.car_add(spec,18500,0,200/3.6)
    for j,x in joints.items():w.car_joint(i,j,x)
    w.car_input(i,(0,.45,0));w.world_step(.06)
    s=w.car_state(i)
    down=-s['aero_force'][1]
    results['aero200']=dict(down_kg=round(down/9.80665,2),front_share=round(s['axle_downforce'][0]/down,4),
                            drag_N=round(-s['aero_force'][2]))
    w.car_input(i,(.060,.45,0))
    ys=[]
    for _ in range(45):
        w.world_step(.01)
        ys.append(abs(w.car_state(i)['acceleration'][0])/9.80665)
    results['steer_peak_g']=round(max(ys),3)
    return results


def stint(a,mode='Push'):
    random.seed(5)
    room = arena.Room(True,None,'Dry')
    room.laps = 5
    room.log = lambda *_: None
    car = arena.Car('test',2,owner='local',assembly=a)
    car.mode = mode
    car.study()
    car.driver.seed = 1.
    room.cars.append(car)
    room.place(car)
    room.run = 'racing'
    s0 = car.s
    peak = np.full(4,-np.inf)
    rows = []
    events = []
    peak_tread = np.full(4,-np.inf)
    oil = coolant = -math.inf
    top = 0.
    while len(rows)<2 and room.t<1450 and car.finish is None and not car.wrecked:
        room.step()
        r = car.raw
        peak = np.maximum(peak,r['disc_temp'])
        peak_tread = np.maximum(peak_tread,r['tread_temp'])
        oil=max(oil,r['oil_temp'])
        coolant=max(coolant,r['coolant_temp'])
        top = max(top,car.speed*3.6)
        events.extend(car.events)
        car.events.clear()
        if car.s-s0 >= (len(rows)+1)*arena.LENGTH:
            rows.append(dict(time=room.t,fuel_l=car.fuel,depth_mm=np.round(1000*np.array(r['tread_depth']),3).tolist(),
                             disc_peak_C=peak.round(1).tolist(),pad_loss_um=np.round(1e6*np.array(r['pad_wear']),2).tolist(),
                             disc_loss_um=np.round(1e6*np.array(r['disc_wear']),2).tolist(),
                             carcass_C=np.round(r['carcass_temp'],1).tolist(),health=r['engine_health'],incidents=car.incidents,
                             oil_peak_C=round(oil,1),coolant_peak_C=round(coolant,1),
                             top_kmh=round(top,1),peak_tread_C=peak_tread.round(1).tolist()))
            top = 0.
            oil = coolant = -math.inf
            peak[:] = peak_tread[:] = -np.inf
    return dict(stint=rows,s=car.s-s0,t=room.t,wrecked=car.wrecked,incidents=car.incidents,events=events)


def flying(a,mode='Push'):
    """Use the benchmark's start, production driver, sampling and lap integration."""
    from unittest.mock import patch
    class PreparedRoom(arena.Room):
        def join(self,name,owner,external):
            return super().join(name,owner,external,assembly=a)
    with patch.object(ideal,'Room',PreparedRoom):
        trial=ideal.lap(mode)
    if trial[2][-1,0]<600+arena.LENGTH:
        return dict(completed=False,events=trial[3])
    with np.errstate(divide='ignore',invalid='ignore'):
        r=ideal.split(trial)
    if not math.isfinite(r['driven']):
        return dict(completed=True,driven=None,events=trial[3],
                    reason='Benchmark station interpolation reached zero speed')
    return {k:r[k] for k in ('ideal','driven','path','corner','throttle','braking','top','off')}


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('test',choices=('score','straight','stint','limits','pull','flying'))
    p.add_argument('--recipe',type=Path)
    p.add_argument('--mode',choices=tuple(driver.MODES),default='Push')
    p.add_argument('--start',type=float,default=0.)
    p.add_argument('--stage',type=float,default=0.)
    opts=p.parse_args()
    a=assembly(json.loads(opts.recipe.read_text()) if opts.recipe else {})
    if opts.test=='straight':
        result=straight(a,opts.start,opts.stage)
    elif opts.test in ('stint','flying'):
        result=globals()[opts.test](a,opts.mode)
    else:
        result=globals()[opts.test](a)
    print(json.dumps(result))
