"""Six-car physics replay of recorded model outputs at controlled camera latency.

Uses the nearest recorded position (95 + 20*i metres, private_driver.py).
Traffic forecasting is disabled in both arms to isolate the camera correction.
"""
import json
from pathlib import Path
import random
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
from arena import Room,secret
from long_memory import Journal


def run(turns,delay,filtered):
    random.seed(7)
    with tempfile.TemporaryDirectory() as tmp:
        room=Room(True,Journal(Path(tmp)/'run.sqlite'))
        car=room.join('Driver',secret(),False)
        room.start()
        position,clock=car.s,room.t
        active=None
        motion=stale=last=0.
        events=[]
        while car.s<1035 and room.t<90 and car.finish is None:
            if room.t-clock>=delay-1e-6:
                car.turn=turns[round((position-95)/20)]
                active=position
                if filtered:car.preview=(position,clock)
                position,clock=car.s,room.t
            room.step()
            events.extend(car.events)
            car.events.clear()
            turn=car.visual_turn if filtered else car.turn
            if active is not None and car.before-active>=52:stale+=abs(turn)*50
            motion+=abs(turn-last)*50
            last=turn
        print(dict(delay=delay,filtered=filtered,time=round(room.t,2),metres=round(car.s),
                   correction_travel_m=round(motion,2),expired_shift_sum_m=round(stale,2),
                   contacts=sum(e.startswith('Contact') for e in events),
                   offtrack=sum(e.startswith('Off') for e in events)),flush=True)
        assert car.s>=1035
        if filtered:assert stale==0


if __name__=='__main__':
    rows=json.loads(Path(__file__).with_name('private_driver.json').read_text())['frames']
    turns=[sum(x*y for x,y in zip(row['online'],[-.010,-.004,0,.004,.010])) for row in rows]
    for delay in (.35,.75,1.5):
        for filtered in (False,True):run(turns,delay,filtered)
