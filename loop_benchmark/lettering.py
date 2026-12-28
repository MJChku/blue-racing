"""No writing beside the road or on it may be mirrored, and chevrons point the way the road goes: checked on the triangles that world.js builds."""
import json,shutil,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]/'loop_transformer';sys.path.insert(0,str(ROOT))
from race_server import course
with tempfile.TemporaryDirectory() as d:
    d=Path(d);(d/'assets').mkdir();(d/'package.json').write_text('{"type":"module"}')      # Node takes .js files for modules only with this
    for f in ('track.js','world.js','light.js','film.js','forest.js','assets/three.js','assets/terrain.bin'):shutil.copyfile(ROOT/'race'/f,d/f)
    code=subprocess.run(['node',str(Path(__file__).with_suffix('.mjs')),str(d)],input=json.dumps(course()),text=True).returncode
sys.exit(code)
