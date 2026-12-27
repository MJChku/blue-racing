"""Two-lap race with rivals at a fixed strategy, without model inference. Modes run side by side."""
import os,sys,time
from multiprocessing import Pool
from pathlib import Path
from tempfile import TemporaryDirectory
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"loop_transformer"))
from arena import Room,Journal,MODES,secret
from driver_policy import traffic
LIMIT=float(os.environ.get('RACE_SECONDS','55'))     # wall-clock limit per race
def race(mode):
 with TemporaryDirectory() as tmp:
  room=Room(True,Journal(Path(tmp)/"check.db"));a=room.join("test",secret(),False)
  a.mode=mode;fuel=a.fuel;room.start();peak=n=0;began=time.time()
  while a.finish is None and room.t<1600 and time.time()-began<LIMIT:
   if n%6==0:a.pace=traffic(room,a)
   room.step();n+=1;peak=max(peak,a.v)
  took=time.time()-began
  return (f"{mode:13} s {a.s:.0f} after {room.t:.0f} s, best {a.best or 0:.1f} s, peak {peak*3.6:.0f} km/h, fuel {fuel-a.fuel:.1f} L, tyres {a.life:.0f}%, "
          f"incidents {a.incidents}, rivals out {sum(b.wrecked for b in room.cars if b is not a)}, {room.t/took:.0f} times real time, {a.note}")
if __name__=="__main__":
 with Pool(min(len(MODES),os.cpu_count() or 1)) as pool:
  for row in pool.imap(race,MODES):print(row,flush=True)
