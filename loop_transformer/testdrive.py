"""One or two laps alone with a given car, and what a driver and a mechanic would say about it afterwards.

Reads {car, mode, weather, laps} as JSON and answers with JSON. garage.py runs it in a process of its own; the car in the garage is not touched.
"""
import json,math,random,sys,tempfile
from pathlib import Path
from arena import Room,Journal,secret
from assembly import Assembly,CLAMP,CORNERS,PARTS,SCREWS
from circuit import LENGTH,section
PLACES=dict(zip(CORNERS,('front left','front right','rear left','rear right')))
SPLITS=5                                      # parts of the lap that are timed separately
def clock(t):return f'{int(t//60)}:{t%60:04.1f}'
def balance(rows):
    """Mean difference of the front and rear slip angles in bends, in degrees: positive when the front slides more."""
    return round(math.degrees(sum(f-r for f,r in rows)/len(rows)),2) if len(rows)>40 else None
def drive(car,mode='Balanced',weather='Dry',laps=1):
    random.seed(5)                           # the same driver on the same day, so that two test drives differ only in the car
    with tempfile.TemporaryDirectory() as tmp:
        room=Room(True,Journal(Path(tmp)/'test.db'),weather);a=room.join('Test',secret(),False,assembly=Assembly(car));room.log=lambda *_:None
        if room.weather:room.weather.shoe(room.cars);a.build()
        a.mode=mode;a.study();a.driver.seed=1.;room.place(a);room.laps=laps+1;room.run='racing'
        begin=a.assembly.save();s0=a.s;fuel=float(a.fuel);life=[a.assembly.worn['tyre.'+c] for c in CORNERS]
        times=[];splits=[];last=mark=0.;top=0.;off=[];peak=dict(disc=[0.]*4,tyre=[-99.]*4,coolant=0.,oil=0.);low=dict(tyre=[999.]*4)
        slow,fast=[],[];blows=0;touched=[];locked=spun=full=bumps=n=0;slide=0.;where='';slides=spins=0;sliding=round_=False
        while len(times)<laps and not a.wrecked and a.finish is None and room.t<1500:
            room.step();n+=1;done=a.s-s0;top=max(top,a.v);temps,discs=a.temps,a.many('disc_temp')
            peak['disc']=[max(x) for x in zip(peak['disc'],discs)];peak['tyre']=[max(x) for x in zip(peak['tyre'],temps)]
            if done>LENGTH/3:low['tyre']=[min(x) for x in zip(low['tyre'],temps)]
            peak['coolant']=max(peak['coolant'],a.one('coolant_temp'));peak['oil']=max(peak['oil'],a.one('oil_temp'))
            if abs(a.ay)>6 and a.v>12:
                f,r=(sum(map(abs,x))/2 for x in (a.angles[:2],a.angles[2:]));(slow if a.v<36 else fast).append((f,r))
            locked+=a.brake>.2 and min(a.slips)<-.2;spun+=a.gas>.2 and max(a.slips[2:])>.2;full+=a.gas>.94;bumps+=max(a.many('stop_load'))>1500
            left,_,ahead=a.many('velocity');angle=abs(math.degrees(math.atan2(left,ahead))) if math.hypot(left,ahead)>5 else 0.      # between where the car points and where it goes
            if angle>slide:slide,where=angle,section(a.s)
            if angle>8 and not sliding:slides+=1;sliding=True
            if angle<4:sliding=round_=False
            if angle>90 and not round_:spins+=1;round_=True
            now=len(a.impacts)+len(a.bumps)
            road=all(x.get('under') for x in a.impacts) and all(x['other']==-2 for x in a.bumps.values())      # so far only the road under the car
            if now>blows and (not touched or touched[-1][0]!=section(a.s)):touched.append((section(a.s),round(a.v*3.6),road))
            blows=now
            for e in a.events:
                if e.startswith(('Off','Hit','Heavy','Lost','Car f','The ')):off.append(f'{section(a.s)}: {e}')
            a.events.clear()
            if done>=(len(splits)+1)*LENGTH/SPLITS:splits.append(round(room.t-mark,2));mark=room.t
            if done>=(len(times)+1)*LENGTH:times.append(round(room.t-last,2));last=room.t
        used=fuel-float(a.fuel);km=(a.s-s0)/1000;ok=len(times)==laps
        a.settle(world=room.world);after=a.assembly
    loose=[]
    for i,v in after.screws.items():
        was=begin['screws'].get(i) if isinstance(begin.get('screws'),dict) else None;was=was[1] if was else CLAMP[i]
        if after.on[SCREWS[i]['part']] and was>0 and v[1]<.98*was:loose.append((v[1]/was,i))
    loose=[dict(id=i,clamp_left=round(x,2)) for x,i in sorted(loose)]
    names=[section(s0+k*LENGTH/SPLITS+30) for k in range(SPLITS+1)]
    out=dict(finished=ok,laps=times,distance_km=round(km,2),mode=mode,weather=weather,tyres=a.fitted['tyres'],top_speed_kmh=round(top*3.6,1),
        splits=[dict(part=f'{names[k]} to {names[k+1]}',seconds=x) for k,x in enumerate(splits[:SPLITS])],
        balance_slow=balance(slow),balance_fast=balance(fast),full_throttle=round(full/max(1,n),3),wheels_locked_s=round(locked*room.t/max(1,n),1),wheelspin_s=round(spun*room.t/max(1,n),1),bump_stops_s=round(bumps*room.t/max(1,n),1),
        largest_slide=round(slide,1),slide_at=where,slides=slides,spins=spins,
        tyre_temp_max=[round(x) for x in peak['tyre']],tyre_temp_min=[round(x) for x in low['tyre']] if km>LENGTH/3000 else None,disc_temp_max=[round(x) for x in peak['disc']],coolant_max=round(peak['coolant']),oil_max=round(peak['oil']),
        tyre_wear=[round(after.worn['tyre.'+c]-w,4) for c,w in zip(CORNERS,life)],fuel_used_l=round(used,1),events=off[:12],touched=[dict(place=p,kmh=v,road=r) for p,v,r in touched[:12]],
        damaged=[PARTS[i]['name'] for i,h in after.harm.items() if i not in begin.get('harm',{})][:20],loosened=loose[:20])
    best=min(times) if times else None
    out['summary']=(f'Lap {clock(best)}, {mode}, {weather.lower()}, {off and str(len(off))+" incident"+("s" if len(off)>1 else "") or "clean"}' if ok else f'Did not finish: stopped after {km:.1f} km. '+(off[-1] if off else ''))
    return out
if __name__=='__main__':
    # Whatever the game prints must not end up in the answer.
    real,sys.stdout=sys.stdout,sys.stderr;d=json.load(sys.stdin);out=drive(d['car'],d['mode'],d['weather'],d['laps']);real.write(json.dumps(out));real.flush()
