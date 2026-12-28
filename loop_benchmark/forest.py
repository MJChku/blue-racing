"""The scenery's trees stand where the woodland map has them, clear of road, rails and cameras, and within the triangle budget of README."""
import json,shutil,subprocess,sys,tempfile
from pathlib import Path
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]/'loop_transformer';sys.path.insert(0,str(ROOT))
from race_server import course
with tempfile.TemporaryDirectory() as d:
    d=Path(d);(d/'assets').mkdir();(d/'package.json').write_text('{"type":"module"}')
    for f in ('track.js','world.js','light.js','film.js','sight.js','forest.js','gauge.js','assets/three.js','assets/terrain.bin'):shutil.copyfile(ROOT/'race'/f,d/f)
    wood=np.asarray(Image.open(ROOT/'race/assets/wood.webp').convert('RGB'));(d/'wood.bin').write_bytes(np.array(wood.shape[1::-1],'<i4').tobytes()+wood[...,0].tobytes()+wood[...,1].tobytes())
    code=subprocess.run(['node',str(Path(__file__).with_suffix('.mjs')),str(d)],input=json.dumps(course()),text=True).returncode
sys.exit(code)
