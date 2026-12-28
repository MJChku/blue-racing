"""Write what the page asks the server for, once: python tools/visual/data.py folder -> circuit.json, parts.json"""
import sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'loop_transformer'))
import json
from race_server import course
from garage import Garage
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
(out/'circuit.json').write_text(json.dumps(course()))
with tempfile.TemporaryDirectory() as tmp:(out/'parts.json').write_bytes(Garage(Path(tmp)/'garage').packed[0])
