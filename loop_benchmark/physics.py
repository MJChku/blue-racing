"""Fixed-strategy physics check without model inference."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"loop_transformer"))
from arena import *
from tempfile import TemporaryDirectory
from pathlib import Path
with TemporaryDirectory() as tmp:
 for mode in MODES:
  room=Room(True,Journal(Path(tmp)/"check.db"))
  a=room.join("test",secret(),False)
  a.mode=mode
  a.last=1
  room.start()
  peak=0
  while a.finish is None and room.t<1600:
   room.t+=.05
   for b in room.cars:
    if not b.finish:room.step(b,.05,1)
   peak=max(peak,a.v)
  print(mode,round(a.s),round(a.v*3.6),round(peak*3.6),round(a.best or 0,2),round(39-a.fuel,1),round(a.life,1),a.incidents,a.note)
