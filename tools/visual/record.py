"""Record a real race from the engine for pictures and films: every car, 40 states a second, as the page receives them.

python tools/visual/record.py out.json.gz [seconds] [Dry|Rain] [seed]
The room, the drivers and the physics are those of the game; only the steering advice of the language model is left at zero.
"""
import gzip,json,random,sys,tempfile
from pathlib import Path
GAME=Path(__file__).resolve().parents[2]/'loop_transformer';sys.path.insert(0,str(GAME))
import arena
from arena import Room,secret,wire
from long_memory import Journal

def main(out,seconds=100.,weather='Dry',seed=5):
    random.seed(seed)
    with tempfile.TemporaryDirectory() as tmp:
        room=Room(True,Journal(Path(tmp)/'race.db'),weather);room.seed=seed;me=room.join('Nova',secret(),False);me.mode='Push';room.start();looks={};frames=[]
        while room.t<seconds:
            room.step()
            for a in room.cars:
                key,look=a.shown;looks.setdefault(key,look)
            grid=[json.loads(wire({**a.public(),**a.data({})})) for a in room.cars]
            for g in grid:
                for k in ('memory','bill','setup','name','note','pit_advice','laps_done','pressures','carcass','travel','camber','mode'):g.pop(k,None)
            frames.append(dict(clock=room.t,cars=grid,**({'weather':room.weather.data(me)} if room.weather else {})))
            if len(frames)%400==0:print(round(room.t),[(a.name,round(a.s),round(a.y,1),round(a.v*3.6),a.wrecked) for a in room.order()],flush=True)
        with gzip.open(out,'wt') as f:json.dump(dict(me=me.id,looks=looks,frames=frames),f)
if __name__=='__main__':main(sys.argv[1],*(f(x) for f,x in zip((float,str,int),sys.argv[2:])))
