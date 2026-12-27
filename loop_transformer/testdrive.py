"""One or two laps alone with a given car, and what a driver and a mechanic would say about it afterwards.

Reads {car, mode, weather, laps} as JSON and answers with JSON. garage.py runs it in a process of its own; the car in the garage is not touched.
"""
import json,random,sys,tempfile
from pathlib import Path
from arena import Room,Journal,secret
from assembly import Assembly
from circuit import LENGTH
from drivelog import Log,clock
def drive(car,mode='Balanced',weather='Dry',laps=1):
    random.seed(5)                           # the same driver on the same day, so that two test drives differ only in the car
    with tempfile.TemporaryDirectory() as tmp:
        room=Room(True,Journal(Path(tmp)/'test.db'),weather);a=room.join('Test',secret(),False,assembly=Assembly(car));room.log=lambda *_:None
        if room.weather:room.weather.shoe(room.cars);a.build()
        a.mode=mode;a.study();a.driver.seed=1.;room.place(a);room.laps=laps+1;room.run='racing'
        log=Log(a);fuel=log.fuel;times=log.times
        while len(times)<laps and not a.wrecked and a.finish is None and room.t<1500:room.step();log.step(a,room.t)
        used=fuel-float(a.fuel);ok=len(times)==laps
        a.settle(world=room.world)
    out=dict(finished=ok,laps=times,**log.result(a,room.t,used,mode=mode,weather=weather));off=log.off;km=(a.s-log.start)/1000
    best=min(times) if times else None
    out['summary']=(f'Lap {clock(best)}, {mode}, {weather.lower()}, {off and str(len(off))+" incident"+("s" if len(off)>1 else "") or "clean"}' if ok else f'Did not finish: stopped after {km:.1f} km. '+(off[-1] if off else ''))
    return out
if __name__=='__main__':
    # Whatever the game prints must not end up in the answer.
    real,sys.stdout=sys.stdout,sys.stderr;d=json.load(sys.stdin);out=drive(d['car'],d['mode'],d['weather'],d['laps']);real.write(json.dumps(out));real.flush()
