"""A practice race with a radio pit stop, without model inference. Prints the stop and what it changed."""
import random,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
from arena import Room,Journal,LENGTH,secret
import pit
random.seed(1)      # about one start in a hundred ends with a rival running into the slowing car, which is racing and not the pit stop
with tempfile.TemporaryDirectory() as tmp:
    room=Room(True,Journal(Path(tmp)/'check.db'));a=room.join('test',secret(),False);room.start()
    # Start near the end of the lap to keep the check short.
    for i,c in enumerate(room.cars):
        room.world.car_remove(c.car);c.car=room.world.car_add(c.spec,LENGTH-1500.-12*i,(-1)**i*1.6,45.);c.assembly.board(room.world,c.car);c.refresh(room.world)
    room.call(a,pit.parse('Box this lap, fresh tyres and 10 litres'));fuel=a.fuel;log=[];stopped=None
    while room.t<330 and not (a.stops and a.s>LENGTH+1500) and a.finish is None:
        room.step()
        if a.stop and a.stop['state']=='work' and stopped is None:stopped=(round(a.s-LENGTH,1),round(a.y,1),round(a.stop['total'],1),round(a.life,1))
        for e in a.events:log.append((round(room.t,1),e))
        a.events.clear()
    print(*log,sep='\n')
    print('stopped at (s, y, seconds of work, tyre life)',stopped,'| after: fuel',round(fuel,1),'->',round(a.fuel,1),'life',round(a.life,1),'stops',a.stops)
    assert a.stops==1 and a.s>LENGTH+1000 and a.fuel>fuel
