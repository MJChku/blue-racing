"""places.py [--check | --release]: writes loop_transformer/parts/places.json, the place of every screw whose head does not sit where the parts lists put it.

A head sits on metal. The lists give the axis of a screw and about where its head is; the drawn parts say where their metal ends. `placing.settle` slides each
head along its own axis onto the metal that it clamps, by one rule for all screws. Engine, garage and page read the result from the file: {"id": [x,y,z]} in m,
in the axes of the car. Run this after any change of a part or a screw; test_assembly.py fails when it was forgotten. --release also fails as long as a thread runs through air.
"""
import json,sys
from pathlib import Path
HOME=Path(__file__).resolve().parents[1]/'loop_transformer';sys.path.insert(0,str(HOME))
import numpy as np
from parts import BOOK,build
from parts.placing import settle,hidden,housed
from parts.solids import Solid
from parts.holding import BORNE,drawn
from masses import drawn as model
def text():
    """One line for each screw, so that a change can be read."""
    b=build(False);before={i:list(s['pos']) for i,s in b.screws.items()}
    mesh=[i for i,p in b.parts.items() if 'glb' in p['mesh'] and i in model()];settle(b,dict(zip(mesh,drawn(mesh))),BORNE)
    return '{\n'+',\n'.join(f'{json.dumps(i)}: {json.dumps(s["pos"])}' for i,s in b.screws.items() if s['pos']!=before[i])+'\n}\n'
def hollow():
    """Screws whose thread runs through air in the drawing: no metal of the part that they go into anywhere along the shank, though that part is drawn. The page
    hides them with a boss of its own. The drawing has to be put right; parts/hollow.json lists those that wait for it and has to be empty before a version goes out."""
    solids={i:Solid(p) for i,p in BOOK.parts.items()};out=[]
    for i,s in BOOK.screws.items():
        o=solids[s['onto']]
        if s['part']==s['onto'] or not o.known or hidden(i) or housed(s['part'],s['onto']) or housed(s['onto'],s['part']):continue
        at=np.array(s['pos'])-np.array(s['axis'])*np.arange(0,s['length']/1000+2.5e-4,5e-4)[:,None]
        if o.distance(at).min()>s['diameter']/2000+.001:out.append(i)
    return sorted(out)
if __name__=='__main__':
    new={'places.json':text(),'hollow.json':json.dumps(hollow(),indent=0)+'\n'}
    for name,x in new.items():
        file=HOME/'parts'/name
        if '--check' not in sys.argv and '--release' not in sys.argv:file.write_text(x,encoding='utf-8')
        elif file.read_text(encoding='utf-8')!=x:sys.exit(f'parts/{name} is out of date: run python3 tools/places.py')
    n=len(json.loads(new['hollow.json']));print(len(json.loads(new['places.json'])),'screws moved onto their metal,',n,'thread through air')
    if n and '--release' in sys.argv:sys.exit('A version can go out when parts/hollow.json is empty')
