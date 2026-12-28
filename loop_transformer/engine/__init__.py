"""C++17 dynamics with a plain C boundary. Arrays follow the four .def files."""
import functools
import ctypes as C
import hashlib
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
PHYSICS = HERE.parent / 'physics'
CACHE = HERE / '.cache' / 'engine'


def _layout(data):
    text = re.sub(r'/\*.*?\*/', '', data.decode(), flags=re.S)
    result, offset = {}, 0
    for key, count in re.findall(r'(?:X|OPTIONAL)\((\w+),\s*(\d+)\)', text):
        count = int(count)
        result[key] = slice(offset, offset+count)
        offset += count
    return result


_schemas = {HERE / (name+'.def'): (HERE / (name+'.def')).read_bytes()
            for name in ('spec', 'state', 'joints', 'measure', 'cylinder', 'cylinder_out', 'bearing', 'bearing_out', 'oil', 'oil_out', 'slack', 'slack_out', 'tunnel', 'feel')}
SPEC, STATE, JOINTS, MEASURE, CYLINDER, CYLINDER_OUT, BEARING, BEARING_OUT, OIL, OIL_OUT, SLACK, SLACK_OUT, TUNNEL, FEEL = map(_layout, _schemas.values())


# ABI layouts have fixed widths for the lifetime of this loaded library.
_widths={id(layout):max(span.stop for span in layout.values()) for layout in (SPEC,STATE,JOINTS,MEASURE,CYLINDER,CYLINDER_OUT,BEARING,BEARING_OUT,OIL,OIL_OUT,SLACK,SLACK_OUT,TUNNEL,FEEL)}

def size(layout):
    count=_widths.get(id(layout))
    return count if count is not None else max(span.stop for span in layout.values())

# Widths of the original single/quad mount and cooler branches at each schema end.
_spec_ends = (size(SPEC), SPEC['tyre_flat_marks'].stop, SPEC['disc_density'].stop, SPEC['link_set'].stop, SPEC['link_tube'].stop,
              SPEC['intercooler_effectiveness'].stop)
_missing_by_width = {end-n: n for end in _spec_ends for n in (0, 1, 12, 13, 15, 16)}


def pack(values, layout=SPEC):
    if not isinstance(values, dict):
        a = _array(values)
        if layout is SPEC:
            cooler = SPEC['intercooler_effectiveness']
            missing = _missing_by_width.get(a.size, -1)
            if missing in (15,16):
                i = SPEC['mount_rate'].start
                a = np.r_[a[:i], np.repeat(a[i],4), a[i+1:]]
            if missing in (12,13,15,16):
                i = SPEC['mount_pos'].start
                a = np.r_[a[:i], np.zeros(12), a[i:]]
            if missing in (1,13,16):
                a = np.r_[a[:cooler.start], a[SPEC['intercooler']], a[cooler.start:]]
            if a.size < size(SPEC) and a.size in _spec_ends:
                a = np.pad(a, (0, size(SPEC)-a.size))
        return _array(a, size(layout))
    out = np.zeros(size(layout))
    if layout is SPEC and 'intercooler_effectiveness' not in values and 'intercooler' in values:
        out[SPEC['intercooler_effectiveness']] = values['intercooler']
    for key, value in values.items():
        span = layout[key]
        if layout is SPEC and key == 'mount_rate' and np.size(value) == 1:
            out[span] = _array(value,1)[0]
        else:
            out[span] = _array(value, span.stop-span.start)
    return out


def unpack(values, layout=None):
    x = np.asarray(values).reshape(-1)
    if (layout is None or layout is SPEC) and x.size in _missing_by_width:
        x, layout = pack(x), SPEC
    if layout is None:
        layout = next((m for m in (STATE, SPEC, MEASURE) if size(m) == x.size), None)
    if layout is None or size(layout) != x.size:
        raise ValueError('unknown packed array size')
    return {key: float(x[s.start]) if s.stop-s.start == 1 else x[s].tolist()
            for key, s in layout.items()}


def _array(values, count=None):
    a = np.ascontiguousarray(values, dtype=np.float64).reshape(-1)
    if not a.flags.aligned:a=a.copy()
    if count is not None and a.size != count:
        raise ValueError(f'expected {count} doubles, received {a.size}')
    if not np.isfinite(a).all():
        raise ValueError('non-finite input')
    return a


def _load_library(path):
    try:
        return C.CDLL(str(path))
    except OSError as exc:
        raise RuntimeError(f'Cannot load the {platform.machine()} engine at {path}: {exc}') from exc


def _build():
    sources = sorted(p for p in HERE.glob('*.cpp') if not p.name.startswith('check_')) + sorted(p for p in PHYSICS.glob('*.cpp') if not p.name.startswith('test_'))
    headers = sorted(p for p in HERE.glob('*.h*') if not p.name.startswith('check_')) + sorted(HERE.glob('*.def')) + sorted(PHYSICS.glob('*.hpp'))
    compiler = shutil.which(os.environ.get('CXX', 'c++'))
    linux_x86 = sys.platform == 'linux' and platform.machine() == 'x86_64'
    if linux_x86 and 'CXX' not in os.environ:
        compiler = shutil.which('clang++') or compiler
    if not compiler:
        raise RuntimeError('Install a C++17 compiler. On macOS run xcode-select --install.')
    flags = ['-std=c++17', '-O3', '-ffp-contract=off', '-fno-math-errno', '-Wall', '-Wextra', '-fPIC', '-fvisibility=hidden',
             '-dynamiclib' if sys.platform == 'darwin' else '-shared']
    # The Linux kernel advertises AVX2 only when the OS can save the extended registers.
    # Keep a separate cache key and the portable baseline on every other target.
    if sys.platform == 'darwin':
        # Target the running interpreter, including x86_64 Python under Rosetta.
        flags.extend(['-arch', platform.machine(), '-Wl,-install_name,@rpath/libblue-racing.dylib'])
    if sys.platform == 'linux':
        flags.append('-pthread')                 # the threads of physics/lattice.cpp, before glibc 2.34
    if linux_x86:
        try:
            cpu_info = Path('/proc/cpuinfo').read_text()
            cpu_flags = re.findall(r'^flags\s*:\s*(.*)$',cpu_info,re.M)
        except OSError:
            cpu_flags = []
        if cpu_flags and all('avx2' in row.split() for row in cpu_flags):
            flags.append('-mavx2')
            if 'AuthenticAMD' in cpu_info and re.search(r'^cpu family\s*:\s*23$',cpu_info,re.M):
                flags.extend(['-mtune=znver2','-mprefer-vector-width=128'])
    # Build every translation unit against the exact bytes defining the Python ABI.
    files = {p: _schemas[p] if p in _schemas else p.read_bytes() for p in sources + headers}
    digest = hashlib.sha256(str((platform.machine(), sys.platform, compiler, flags)).encode())
    # Compile the small native library as one translation unit. Ordinary -O3
    # can then inline the contact and heat laws without a linker plugin.
    unit = ''.join(f'#include "{p.relative_to(HERE.parent).as_posix()}"\n' for p in sources)
    digest.update(unit.encode())
    binary = Path(compiler).resolve()
    stat = binary.stat()
    digest.update(str((binary, stat.st_size, stat.st_mtime_ns)).encode())
    try:
        digest.update(subprocess.check_output([compiler, '--version'],stderr=subprocess.STDOUT))
    except subprocess.CalledProcessError as exc:
        hint=' On macOS run xcode-select --install.' if sys.platform=='darwin' else ''
        raise RuntimeError('C++17 compiler unavailable.'+hint+' '+exc.output.decode(errors='replace').strip()) from exc
    if sys.platform=='darwin':
        digest.update(repr(tuple(os.environ.get(k) for k in ('SDKROOT','MACOSX_DEPLOYMENT_TARGET','DEVELOPER_DIR'))).encode())
    for p, data in files.items():
        digest.update(str(p.relative_to(HERE.parent)).encode()+b'\0'+data)
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / ('engine-'+digest.hexdigest()[:20]+('.dylib' if sys.platform == 'darwin' else '.so'))
    if not path.exists():
        import fcntl
        with path.with_suffix('.lock').open('ab') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            if path.exists():return _load_library(path)
            with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
                root = Path(tmp)
                (root/'engine').mkdir()
                (root/'physics').mkdir()
                for p, data in files.items():
                    (root/p.relative_to(HERE.parent)).write_bytes(data)
                source = root/'library.cpp'
                source.write_text(unit)
                try:
                    subprocess.run([compiler, *flags, str(source), '-o', str(root/path.name)], check=True)
                except subprocess.CalledProcessError as exc:
                    hint=' Check the selected Apple command line tools with xcode-select -p.' if sys.platform=='darwin' else ''
                    raise RuntimeError('The C++17 engine build failed. See the compiler output above.'+hint) from exc
                os.replace(root/path.name, path)
    return _load_library(path)


_lib = _build()
D, I, P, V = C.c_double, C.c_int, C.POINTER(C.c_double), C.c_void_p
for _name, _result, _args in [
    ('world_new',V,[P,I,D]), ('world_new_course',V,[P,I,D,P]), ('world_new_road',V,[P,I,D,P,P]), ('world_copy',V,[V]), ('world_free',None,[V]),
    ('world_assign',None,[V,V]), ('world_step',None,[V,D]), ('world_ground',D,[V,D,D]),
    ('world_scrapes',I,[V,P,I]),
    ('car_mount_rates',I,[V,I,P]), ('world_events',I,[V,P,I]), ('world_loose',I,[V,P,I]), ('car_add',I,[V,P,D,D,D]), ('car_remove',None,[V,I]),
    ('car_refit_installed',I,[V,I,P,C.c_uint,C.c_uint,P,I]), ('car_refit_joints',I,[V,I,P,C.c_uint,C.c_uint,P,I]), ('car_refit',I,[V,I,P,C.c_uint,C.c_uint]), ('car_respec',None,[V,I,P]), ('car_adjust',I,[V,I,P]), ('car_respec_parts',I,[V,I,P,C.c_uint]), ('car_input',None,[V,I,P]), ('car_state',I,[V,I,P]),
    ('car_uprights',I,[V,I,P]), ('car_tread_bands',I,[V,I,P]), ('car_tread_marks',I,[V,I,P]),
    ('car_joints',I,[V,I,P]), ('car_joint_loads',I,[V,I,P]), ('car_joint_feedback',I,[V,I,P]), ('car_joint_clamp',I,[V,I,I,D,D]), ('car_joint',None,[V,I,I,P]), ('car_measure',I,[P,P,P]), ('car_measure_installed',I,[P,P,P,P]),
    ('engine_cylinder',I,[P,P]), ('engine_shake',D,[D,D,D,D]),
    ('car_hands',I,[V,I,P]), ('car_feel',I,[V,I,P]), ('engine_blows',I,[D,D,D,P]), ('engine_lever',D,[P,I,P,D]),
    ('car_tunnel',I,[V,I,P,D,P]), ('car_air',I,[V,I,P,I]), ('air_flow',I,[V,V,D,P,I,V,I,V,P]),
    ('bolt_clamp',D,[P,D]), ('bolt_torque',D,[P,D]), ('bolt_loosen',D,[P,D,D,D])]:
    _fn = getattr(_lib,_name)
    _fn.restype, _fn.argtypes = _result, _args


def _ptr(a):
    return a.ctypes.data_as(P)


_solvers = {'cylinder': (CYLINDER, CYLINDER_OUT), 'bearing': (BEARING, BEARING_OUT), 'oil': (OIL, OIL_OUT), 'slack': (SLACK, SLACK_OUT)}


def _row(name, values):
    """The inputs of a solver in the order of its schema. Plain numbers: this runs many times for each build."""
    row = []
    for key, span in _solvers[name][0].items():
        v = values.pop(key)
        v = [v] if isinstance(v, (int, float)) else v
        if len(v) != span.stop-span.start:
            raise ValueError(f'{key} needs {span.stop-span.start} values')
        row += [round(float(x), 12) for x in v]
    if values:
        raise KeyError(', '.join(values))
    return tuple(row)


@functools.lru_cache(512)
def _solved(name, row):
    given, layout = _solvers[name]
    a, out = np.array(row, float), np.empty(size(layout))
    if getattr(_lib, 'engine_'+name)(_ptr(_array(a, size(given))), _ptr(out)):
        raise ValueError('non-finite input')
    return {k: tuple(out[s]) for k, s in layout.items()}


def cylinder(**values):
    """One cylinder as built (cylinder.def) worked out by the laws (cylinder_out.def). Equal cylinders are computed once."""
    return _solved('cylinder', _row('cylinder', values))



def bearing(**values):
    """One crankshaft bearing as built (bearing.def): its film, friction and wear (bearing_out.def)."""
    return _solved('bearing', _row('bearing', values))


def oil(**values):
    """The oil system as built (oil.def): pressure and what reaches the bearings (oil_out.def)."""
    return _solved('oil', _row('oil', values))


def slack(**values):
    """One cluster of slack screws at work (slack.def): how far it slides and what its screws carry (slack_out.def). The load is never the same twice, so nothing is kept."""
    return _solved.__wrapped__('slack', _row('slack', values))


def shake(mass, radius, rod, rpm):
    """Second-order shake in N of four pistons of `mass` kg that go up and down together two by two."""
    return _lib.engine_shake(mass, radius, rod, rpm)


def air_flow(solid,wheels=(),yaw=0.,steps=(900,250,450),threads=0):
    """The air around a shape on a grid (engine/airflow.cpp). solid: bytes shaped (y,x,z), 0 air, 1 body, 2.. the wheels, whose rows are
    centre x, y, z and radius in cells. Returns None when the flow blew up, else velocity, pressure and swing, shaped (5,y,x,z), over the
    speed and the ram pressure of the wind, and the force on body and wheels over the ram pressure in cells squared. No car force comes from here."""
    solid=np.ascontiguousarray(solid,np.uint8);y,x,z=solid.shape;w=_array(np.reshape(wheels,-1),4*len(wheels));out=np.empty((5,y,x,z),np.float32);force=np.empty((1+len(wheels),3))
    three=lambda v:np.array(v,np.int32);size_,steps=three((x,y,z)),three(steps)
    r=_lib.air_flow(size_.ctypes.data,solid.ctypes.data,float(yaw),_ptr(w),len(wheels),steps.ctypes.data,threads,out.ctypes.data,_ptr(force))
    if r<0:raise ValueError('bad grid')
    return (out,force) if r else None


def _index(j):
    if isinstance(j,str) and '.' in j:
        key,num=j.rsplit('.',1)
        j=(key,int(num))
    if isinstance(j, tuple):
        key, num = j
        s = JOINTS[key]
        if not 0 <= num < s.stop-s.start:
            raise IndexError(j)
        return s.start+num
    if isinstance(j, str):
        return JOINTS[j].start
    return int(j)


def car_measure(spec, joints=None):
    s = pack(spec)
    out = np.empty(size(MEASURE))
    clamps=None
    if isinstance(joints,dict):
        table=np.tile([1.,0.,1e30,1e30],(size(JOINTS),1))
        clamps=np.full((size(JOINTS),2),-1.)
        for key,data in joints.items():
            start=_index(key)
            values=np.asarray(data)
            width=6 if values.shape[-1:]==(6,) else 4
            rows=_array(data).reshape(-1,width)
            if start<0 or start+len(rows)>len(table):raise ValueError('joint outside joint table')
            table[start:start+len(rows)]=rows[:,:4]
            if width==6:
                if np.any(rows[:,4:]<0):raise ValueError('negative installed clamp or breakaway')
                clamps[start:start+len(rows)]=rows[:,4:]
    elif joints is None:
        table=None
    else:
        packed=_array(joints)
        if packed.size==6*size(JOINTS):
            rows=packed.reshape(-1,6)
            table=np.ascontiguousarray(rows[:,:4])
            clamps=np.ascontiguousarray(rows[:,4:])
            if not ((clamps>=0).all(axis=1)|(clamps==-1).all(axis=1)).all():
                raise ValueError('invalid installed clamp or breakaway')
        else:
            table=_array(packed,size(JOINTS)*4)
    code=_lib.car_measure_installed(_ptr(s),None if table is None else _ptr(table),
                                    None if clamps is None else _ptr(clamps),_ptr(out))
    if code:
        raise ValueError({-1:'invalid specification',-2:'car cannot stand',-3:'singular linkage'}[code])
    return unpack(out,MEASURE)


def lever(points,at,grip):
    """How many times its equal share the worst bolt of a group carries when the load acts at `at`; grip: friction radius of a head, m."""
    p=_array(points);return _lib.engine_lever(_ptr(p),len(p)//3,_ptr(_array(at,3)),grip)


def blows(mass,slide,room):
    """W and Hz with which a loose part of `mass` kg strikes when it slides `slide` m/s in all between stops `room` m apart."""
    a=np.empty(2)
    if _lib.engine_blows(mass,slide,room,_ptr(a))<0:raise ValueError('invalid loose part')
    return a.tolist()


def bolt_clamp(p,turns):
    return _lib.bolt_clamp(_ptr(_array(p,8)),turns)


def bolt_torque(p,clamp):
    return _lib.bolt_torque(_ptr(_array(p,8)),clamp)


def bolt_loosen(p,clamp,transverse_slip,cycles):
    return _lib.bolt_loosen(_ptr(_array(p,8)),clamp,transverse_slip,cycles)


def _course_surface(a):
    # The old five-column ABI also serves synthetic circuits with the same length.
    # Only attach local course material to a matching centre line and profile.
    if len(a)!=5208 or not (HERE.parent/'circuit.py').is_file():return None
    try:
        from .. import circuit
    except ImportError:
        import circuit
    if not (np.array_equal(a[:,:2],circuit.center) and np.array_equal(a[:,2],circuit.height)
            and np.array_equal(a[:,3],circuit.bend)):return None
    return *_nord_surface(circuit),np.column_stack((circuit.half,circuit.rail_left,circuit.rail_right,circuit.lane))


@functools.lru_cache(maxsize=1)
def _nord_surface(circuit):
    crossfall=np.zeros(len(circuit.s))
    def fade(x):
        x=np.clip(x,0.,1.)
        return x*x*(3-2*x)
    for start,end,angle in [(12052.,12260.,30.),(16990.,17160.,16.)]:
        crossfall+=np.tan(np.deg2rad(angle))*fade((circuit.s-start)/64)*fade((end-circuit.s)/64)
    # The supplied centre profile uses a 68 m Gaussian. Recover the shorter
    # wavelengths supported by the local DEM in the crest and dip sectors.
    path=HERE.parent/'race/assets/terrain.bin'
    delta=np.zeros(len(circuit.s))
    if path.is_file():
        data=path.read_bytes()
        nx,nz,cell,base=np.frombuffer(data,'<i4',4)
        origin=np.frombuffer(data,'<f4',2,16)
        terrain=np.frombuffer(data,'<u2',offset=24).reshape(nz,nx)
        uv=(circuit.center-origin)/cell
        i,j=uv.astype(int).T
        x,z=(uv-np.floor(uv)).T
        raw=base+((1-z)*((1-x)*terrain[j,i]+x*terrain[j,i+1])
                   +z*((1-x)*terrain[j+1,i]+x*terrain[j+1,i+1]))/50
        def filtered(sigma):
            w=np.exp(-.5*(np.arange(-60,61)*4/sigma)**2)
            return np.convolve(np.pad(raw,60,mode='wrap'),w/w.sum(),'valid')
        short=filtered(16)-filtered(32)
        for start,end in [(2320,3039),(4490,4940),(14800,15980)]:
            delta+=short*fade((circuit.s-start)/80)*fade((end-circuit.s)/80)
    return np.column_stack((circuit.line,crossfall)),delta



class World:
    def __init__(self, track=None, step=.0005, width=None):
        """width: a row per station of half the tarmac, left rail, right rail, or None for a 12 m road with rails at 10 m.
        The Nordschleife brings its own measured widths."""
        a = _array([] if track is None else track).reshape(-1,5)
        course=_course_surface(a)
        surface=None
        if course is not None:
            surface,dh,local=course
            a=a.copy();a[:,2]+=dh
            if width is None:width=local
        if width is not None:
            width=_array(width).reshape(len(a),-1)
            if width.shape[1]==3:width=np.column_stack((width,np.full(len(a),3.1)))
            if width.shape[1]!=4:raise ValueError('width needs half, left and right per station')
            width=np.ascontiguousarray(width)
        self._w = _lib.world_new_road(_ptr(a),len(a),step,*(None if x is None else _ptr(x) for x in (surface,width)))
        if not self._w:
            raise ValueError('invalid track or step')

    @classmethod
    def world_new(cls,track=None,step=.0005):
        return cls(track,step)

    def world_free(self):
        if getattr(self,'_w',None):
            _lib.world_free(self._w)
            self._w = None

    __del__ = world_free

    def world_copy(self):
        other = object.__new__(type(self))
        other._w = _lib.world_copy(self._w)
        if not other._w:
            raise MemoryError('world_copy')
        return other

    def world_assign(self,other):
        _lib.world_assign(self._w,other._w)

    def car_add(self,spec,s=0.,y=0.,speed=0.):
        i = _lib.car_add(self._w,_ptr(pack(spec)),s,y,speed)
        if i == -2:
            raise ValueError('incompatible link lengths')
        if i < 0:
            raise ValueError('invalid specification')
        return i

    def car_mount_rates(self,i,rates):
        """Set each bracket stiffness in N/m (FL, FR, RL, RR). Zero removes that support."""
        if _lib.car_mount_rates(self._w,i,_ptr(_array(rates,4))):
            raise ValueError('invalid car or mount stiffness')

    def car_remove(self,i):
        _lib.car_remove(self._w,i)

    def car_respec(self,i,spec,*,tyres=(),discs=(),pads=(),rims=(),links=(),joints=None):
        """Use corner indices for fitted wear parts, and link_len indices (0..19) for replaced rods."""
        mask=0
        for start,items in ((0,tyres),(4,discs),(8,pads),(12,rims)):
            for corner in items:
                if corner not in range(4):raise ValueError('corner must be 0..3')
                mask |= 1 << (start+corner)
        link_mask=0
        for index in links:
            if index not in range(20):raise ValueError('link index must be 0..19')
            link_mask |= 1 << index
        if joints:
            staged=[]
            for j,values in joints.items():
                values=_array(values)
                if len(values)==4: values=np.r_[values,-1.,-1.]
                elif len(values)!=6 or min(values[4:])<0: raise ValueError("invalid installed joint")
                staged.append([_index(j),*values])
            rows=_array(staged)
            result=_lib.car_refit_installed(self._w,i,_ptr(pack(spec)),mask,link_mask,_ptr(rows),len(joints))
        else:
            result=_lib.car_refit(self._w,i,_ptr(pack(spec)),mask,link_mask)
        if result:raise ValueError('incompatible link lengths' if result==-2 else 'invalid pit specification or car')

    def car_input(self,i,controls):
        controls = _array(controls)
        if not 3 <= len(controls) <= 8:
            raise ValueError('expected 3 to 8 control values')
        if len(controls)<8:
            full=np.zeros(8);full[:len(controls)]=controls;controls=full
        _lib.car_input(self._w,i,_ptr(controls))

    def car_hands(self,i,hands):
        """A person at the wheel: push on the steering wheel (-1 to 1, right positive), throttle, brake; or None when they let go for good.

        A fourth value of 1 means hands that stay on the wheel: they turn until the front tyres begin to slide, and back to the middle without a push.
        """
        if hands is not None and len(hands)==3:hands=(*hands,0.)
        if _lib.car_hands(self._w,i,None if hands is None else _ptr(_array(hands,4)))<0:raise ValueError('no such car, or one without a steering wheel')

    def car_feel(self,i):
        """What a person in the car feels, since the last call (feel.def), as one array."""
        a=np.empty(size(FEEL))
        if _lib.car_feel(self._w,i,_ptr(a))<0:raise IndexError(i)
        return a

    def car_adjust(self,i,spec):
        """Take over what loose screws change while the car drives: engine, clutch, cooling, brakes, seals, rod lengths. The motion goes on."""
        values=pack(spec)
        if _lib.car_adjust(self._w,i,_ptr(values)):raise ValueError('The engine cannot take this setup over')

    def car_joint(self,i,j,state):
        values=_array(state)
        if len(values) not in (4,6) or (len(values)==6 and min(values[4:])<0):
            raise ValueError('expected four joint values and optionally clamp and breakaway in N')
        _lib.car_joint(self._w,i,_index(j),_ptr(values))
        if len(values)==6:self.car_joint_clamp(i,j,*values[4:])

    def world_step(self,dt):
        _lib.world_step(self._w,dt)

    def world_ground(self,x,z):
        return _lib.world_ground(self._w,x,z)

    def world_loose(self,maximum=128):
        a = np.empty((maximum,12))
        n = _lib.world_loose(self._w,_ptr(a),maximum)
        return a[:n].tolist()

    def world_scrapes(self,maximum=128):
        a = np.empty((maximum,7))
        n = _lib.world_scrapes(self._w,_ptr(a),maximum)
        return a[:n].tolist()

    def world_events(self,maximum=512):
        a = np.empty((maximum,7))
        n = _lib.world_events(self._w,_ptr(a),maximum)
        return a[:n].tolist()

    def car_state(self,i):
        a = np.empty(size(STATE))
        if _lib.car_state(self._w,i,_ptr(a)) < 0:
            raise IndexError(i)
        return unpack(a,STATE)

    def car_tunnel(self,i,speed,dt,*,end=None,side=0.,heights=None):
        """Hold car i over a moving belt for dt seconds and read the air on it (tunnel.def), averaged over that time.
        speed: along the car, m/s, changing to `end`; side: wind from the left, m/s; heights: ride height front and rear, m, on blocks
        instead of its springs. Only in a world without a track."""
        a=np.empty(size(TUNNEL))
        given=_array([speed,speed if end is None else end,side,heights is not None,*(heights or (0.,0.))],6)
        if _lib.car_tunnel(self._w,i,_ptr(given),float(dt),_ptr(a))<0:raise ValueError('no such car, or the world has a road')
        return unpack(a,TUNNEL)

    def car_air(self,i):
        """The air on every piece of car i: rows of kind, holder, force xyz N and moment xyz N m in body axes, pressure coefficient outside, share open."""
        a=np.empty((80,10));n=_lib.car_air(self._w,i,_ptr(a),80)
        if n<0:raise IndexError(i)
        return a[:n]

    def car_joint_feedback(self,i):
        a = np.empty((size(JOINTS),6))
        if _lib.car_joint_feedback(self._w,i,_ptr(a)) < 0:
            raise IndexError(i)
        return a

    def car_uprights(self,i):
        """World support-body COM xyz, upright quaternion wxyz and separated wheel flag."""
        a = np.empty((4,8))
        if _lib.car_uprights(self._w,i,_ptr(a)) < 0:
            raise IndexError(i)
        return a

    def car_tread_bands(self,i):
        """[FL,FR,RL,RR][inner,centre,outer][temperature °C, wear fraction]."""
        a = np.empty((4,3,2))
        if _lib.car_tread_bands(self._w,i,_ptr(a)) < 0:
            raise IndexError(i)
        return a

    def car_tread_marks(self,i):
        """Wear profile to keep with the fitted tread, in spec field order."""
        marks=np.empty((4,48))
        if _lib.car_tread_marks(self._w,i,_ptr(marks))<0:raise IndexError(i)
        return marks

    def car_joint_loads(self,i):
        a = np.empty((size(JOINTS),3))
        if _lib.car_joint_loads(self._w,i,_ptr(a)) < 0:
            raise IndexError(i)
        return a

    def car_joint_clamp(self,i,j,preload,transverse):
        if _lib.car_joint_clamp(self._w,i,_index(j),preload,transverse) < 0:
            raise ValueError("invalid joint or clamp")

    def car_joints(self,i):
        a = np.empty((size(JOINTS),3))
        if _lib.car_joints(self._w,i,_ptr(a)) < 0:
            raise IndexError(i)
        return a


def air_areas(spec,speed=60.,side=0.,heights=None,springs=False):
    """The air on a car held level over a moving ground, as areas in m2 (force over dynamic pressure): drag, down, front (share of `down` on the
    front axle), side (against the wind), yaw (m3 about the middle between the axles) and `panels`, rows of drag, down and side for each surface.
    With `springs` it stands on its wheels and sinks as far as the air presses it."""
    s=unpack(spec,SPEC) if isinstance(spec,np.ndarray) else spec;low=float(np.ravel(s['hull'])[1]);w=World();i=w.car_add(spec,speed=speed if springs else 0.)
    if springs:
        for k in range(4):w.car_joint(i,('shaft',k),[0.]*4)          # the belt turns the wheels, not the engine
        w.car_tunnel(i,speed,2.5,side=side);r=w.car_tunnel(i,speed,.3,side=side)
    else:r=w.car_tunnel(i,speed,.002,side=side,heights=(low,low) if heights is None else tuple(heights))
    q=.6*speed*speed;f=np.array(r['force'])/q;p=np.reshape(r['panel_force'],(16,3))/q
    z=np.ravel(s['wheel_pos']);c=r['mass_centre'];down=-f[1]
    return dict(drag=-f[2],down=down,front=r['axle_downforce'][0]/q/down if abs(down)>1e-9 else 0.,side=f[0],
                yaw=r['moment'][1]/q+(c[2]-.5*(z[2]+z[8]))*f[0],panels=np.stack([-p[:,2],-p[:,1],p[:,0]],1))
