"""Reads the drawn car: every triangle in car space with the name of its node, and the part each node shows."""
import json,pathlib,struct,sys
import numpy as np
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'loop_transformer'))
from parts import BOOK
from parts.geometry import MODEL_OFFSET
KIND={5120:np.int8,5121:np.uint8,5122:np.int16,5123:np.uint16,5125:np.uint32,5126:np.float32};WIDE=dict(SCALAR=1,VEC2=2,VEC3=3,VEC4=4,MAT4=16)
OWN=dict(BodyWindshield='windscreen')           # every other node carries the name of its part
def triangles(path):
    """Corners of every triangle in car space with the name of its node."""
    b=pathlib.Path(path).read_bytes();n=struct.unpack('<I',b[12:16])[0];g=json.loads(b[20:20+n]);raw=memoryview(b)[28+n:]
    def read(i):
        a=g['accessors'][i];v=g['bufferViews'][a['bufferView']];k=KIND[a['componentType']];w=WIDE[a['type']];size=np.dtype(k).itemsize*w;step=v.get('byteStride') or size;at=v.get('byteOffset',0)+a.get('byteOffset',0)
        x=np.ndarray((a['count'],w),k,raw,at,(step,np.dtype(k).itemsize)).astype(float)
        return x/np.iinfo(k).max if a.get('normalized') else x
    def turn(q):x,y,z,w=q;return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
    out=[]
    def walk(i,M,t):
        x=g['nodes'][i]
        if 'matrix' in x:m=np.reshape(x['matrix'],(4,4)).T;A,s=m[:3,:3],m[:3,3]
        else:A,s=turn(x.get('rotation',[0,0,0,1]))*np.array(x.get('scale',[1,1,1])),np.array(x.get('translation',[0,0,0]))
        t=M@s+t;M=M@A
        if 'mesh' in x:
            for p in g['meshes'][x['mesh']]['primitives']:
                if x.get('name','').startswith('door') and g['materials'][p['material']]['name'].startswith(('Interior','Paint 3','Hardware','Belt','Button','Grille')):continue      # the card inside the door hangs down behind the skirt
                v=read(p['attributes']['POSITION'])@M.T+t-np.array(MODEL_OFFSET);k=read(p['indices']).astype(int).ravel() if 'indices' in p else np.arange(len(v));out.append((x.get('name',''),v[k].reshape(-1,3,3)))
        for c in x.get('children',()):walk(c,M,t)
    for i in g['scenes'][g.get('scene',0)]['nodes']:walk(i,np.eye(3),np.zeros(3))
    return out
def owners():return {**OWN,**{i.replace('.','_'):i for i in BOOK.parts}}
