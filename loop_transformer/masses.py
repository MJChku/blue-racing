"""Which parts belong to which body of the car, and the shapes that say where their mass is. The engine weighs them (engine/weigh.cpp)."""
import functools,json,math,struct
from pathlib import Path
import numpy as np
import engine,kept
from parts import BOOK
from parts import geometry as geo
from parts.solids import matter
BODIES=('chassis',*(f'upright.{k}' for k in range(4)),*(f'wheel.{k}' for k in range(4)),'motor')
NUMBER={b:i for i,b in enumerate(BODIES)}
def block(size,at,density=1.):return [(0,density,*at,1,0,0,0,1,0,*size)]
def bar(a,b,r,density=1.):
    a,b=np.array(a,float),np.array(b,float);l=np.linalg.norm(b-a);return [(1,density,*(a+b)/2,0,0,0,*(b-a)/l,r,0,l)]
@functools.lru_cache(1)
def drawn():
    """The triangles of the model race/assets/car.glb in the axes of the car (its root node moves them by MODEL_OFFSET): part -> [(versions, triangles)]. A panel is a sheet of even thickness."""
    b=(Path(__file__).parent/'race/assets/car.glb').read_bytes();n=struct.unpack('<I',b[12:16])[0];j=json.loads(b[20:20+n]);data=np.frombuffer(b,np.uint8)[28+n:];out={}
    def read(k):
        a=j['accessors'][k];v=j['bufferViews'][a['bufferView']];t=np.dtype({5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]);w=t.itemsize*dict(SCALAR=1,VEC3=3)[a['type']]
        at=v.get('byteOffset',0)+a.get('byteOffset',0);rows=np.lib.stride_tricks.as_strided(data[at:],(a['count'],w),(v.get('byteStride',w),1)).copy().view(t)
        return rows/np.iinfo(t).max if a.get('normalized') else rows
    for x in j['nodes']:
        if 'mesh' not in x or not x.get('extras',{}).get('part'):continue
        q=x.get('rotation',(0,0,0,1));u=np.array(q[:3]);turn=lambda p:p+2*np.cross(u,np.cross(u,p)+q[3]*p)
        for p in j['meshes'][x['mesh']]['primitives']:
            place=turn(read(p['attributes']['POSITION'])*x.get('scale',1.))+x.get('translation',(0,0,0));faces=place[read(p['indices']).reshape(-1,3)]
            out.setdefault(x['extras']['part'],[]).append((x['extras'].get('only'),faces[(abs(faces[:,:,0])<geo.HALF_BODY+.2).all(1)]))
    return out
@functools.lru_cache(1)
def spreads():
    """The same for every part in every version, from the file."""
    def make():
        l=[(i,v['id']) for i,p in BOOK.parts.items() for v in p['variants']];return dict(names=json.dumps(l).encode(),rows=np.array([weighed(*x) for x in l]))
    t=kept.table('spreads',make);return {(i,v):tuple(r) for (i,v),r in zip(json.loads(t['names']),t['rows'].tolist())}
def spread(i,version):
    """Centre of part i and the inertia of 1 kg of it about that centre."""
    return spreads().get((i,version)) or weighed(i,version)
def weighed(i,version):
    p=BOOK.parts[i];model=drawn().get(i) if 'glb' in p['mesh'] else None
    if model:
        t=[f for only,f in model if not only or version in only] or [model[0][1]];t=np.concatenate(t).reshape(-1,9);one=np.ones((len(t),1));return engine.matter(np.hstack([2*one,one,t,one,0*one,0*one]))
    return engine.matter(block(*BOOK.box[i]) if i in BOOK.stated or 'glb' in p['mesh'] else matter(dict(p,mesh=p['mesh'].get('shell',p['mesh']))))
# A man of 1.80 m in a racing seat, as rods and blocks: share of his mass, from joint to joint in m from the place of his seat, thickness (shares and
# lengths after Winter, Biomechanics and Motor Control of Human Movement, table 4.1). Hip, lean (19 degrees) and
# steering wheel from tools/body/positions.json, the bones are .245, .246, .288, .186 and .146 of his height; hands at the wheel, feet at the pedals.
HIP,KNEE,ANKLE,TOE,SHOULDER,ELBOW,HAND=(.09,-.086,.03),(.10,.10,.43),(.10,-.13,.81),(.10,-.04,.90),(.18,.404,-.139),(.19,.35,.19),(.15,.32,.52)
LIMBS=((.100,HIP,KNEE,.075),(.0465,KNEE,ANKLE,.05),(.0145,ANKLE,TOE,.04),(.028,SHOULDER,ELBOW,.045),(.022,ELBOW,HAND,.035))
@functools.lru_cache(4)
def driver(mass):
    """Mass, centre from the place of his seat, and inertia of the driver."""
    body=[(.497,bar((0,-.086,.03),(0,.404,-.139),.14)),(.081,block((.17,.27,.22),(0,.60,-.17)))]
    for share,a,b,r in LIMBS:body+=[(share,bar((s*a[0],*a[1:]),(s*b[0],*b[1:]),r)) for s in(1,-1)]
    return weigh([('chassis',mass*share,engine.matter(rows),(0,0,0)) for share,rows in body])['chassis']
# Where the fluids are, as shares of what is in the car (estimates): the water fills the jackets of the engine, the radiator and the pipes under the floor
# between them, the oil lies in the sump and in cooler and filter.
FLUIDS=dict(oil={'sump':.8,'oil_cooler':.2},water={'block':.35,'head.l':.1,'head.r':.1,'radiator':.2,'coolant_pipes':.25},gear_oil={'gear_case':1.},brake_fluid={'reservoir_front':.5,'reservoir_rear':.5})
@functools.lru_cache(None)
def fluid(place):
    """A fluid fills the part it is in."""
    p=BOOK.parts[place];return engine.matter(matter(p) if place=='coolant_pipes' else block(*BOOK.box[place]))
def weigh(rows):
    """rows: (body, mass, spread, moved by). Gives each body its mass, centre and inertia about it."""
    table=[(NUMBER[b],m,s[0]+d[0],s[1]+d[1],s[2]+d[2],*s[3:]) for b,m,s,d in rows]
    return dict(zip(BODIES,((float(r[0]),r[1:4].tolist(),r[4:].tolist()) for r in engine.weigh(table,len(BODIES)))))
