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
import struct
import tempfile
import zlib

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


HOLD = [f'hold_{x}' for x in ('piece', 'screw', 'tie', 'shape', 'push', 'row', 'seat', 'knob', 'machine', 'stack', 'signal', 'state')]
_schemas = {HERE / (name+'.def'): (HERE / (name+'.def')).read_bytes()
            for name in ('spec', 'state', 'joints', 'measure', 'cylinder', 'cylinder_out', 'bearing', 'bearing_out', 'oil', 'oil_out', 'tunnel', 'breath', 'breath_out', 'motor', 'motor_out', 'ageing', 'feel', *HOLD)}
SPEC, STATE, JOINTS, MEASURE, CYLINDER, CYLINDER_OUT, BEARING, BEARING_OUT, OIL, OIL_OUT, TUNNEL, BREATH, BREATH_OUT, MOTOR, MOTOR_OUT, AGEING, FEEL, *_hold = map(_layout, _schemas.values())
PART_ROW = 1000                             # world_loose() names a part by this plus its row in car_hold()
HELD = dict(zip(HOLD, _hold))             # layouts of the tables of car_hold() and of the state it keeps


# ABI layouts have fixed widths for the lifetime of this loaded library.
_widths={id(layout):max(span.stop for span in layout.values()) for layout in (SPEC,STATE,JOINTS,MEASURE,CYLINDER,CYLINDER_OUT,BEARING,BEARING_OUT,OIL,OIL_OUT,TUNNEL,BREATH,BREATH_OUT,MOTOR,MOTOR_OUT,AGEING,FEEL,*HELD.values())}

def size(layout):
    count=_widths.get(id(layout))
    return count if count is not None else max(span.stop for span in layout.values())

# Widths of the original single/quad mount and cooler branches at each schema end.
_spec_ends = (size(SPEC), SPEC['tyre_flat_marks'].stop, SPEC['disc_density'].stop, SPEC['link_set'].stop, SPEC['link_tube'].stop,
              SPEC['intercooler_effectiveness'].stop, SPEC['seals'].stop)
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
    x = x.astype(float).tolist()
    return {key: x[i] if one else x[i:j] for key,i,j,one in _rows(layout)}


_spans = {}
def _rows(layout):
    """(name, first, end, single number) of a layout, worked out once: the state of every car is read forty times a second."""
    rows=_spans.get(id(layout)) if id(layout) in _widths else None
    if rows is None:
        rows=[(k,s.start,s.stop,s.stop-s.start==1) for k,s in layout.items()]
        if id(layout) in _widths:_spans[id(layout)]=rows
    return rows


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


_marks = {}                                     # what a saved world must agree with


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
    layout = hashlib.sha256(str((platform.machine(), sys.platform)).encode())
    for p in headers:
        layout.update(str(p.relative_to(HERE.parent)).encode()+b'\0'+files[p])
    _marks.update(layout=layout.digest()[:16], engine=digest.digest()[:16])
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / ('engine-'+digest.hexdigest()[:20]+('.dylib' if sys.platform == 'darwin' else '.so'))
    if not path.exists():
        import fcntl
        with path.with_suffix('.lock').open('ab') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            if path.exists():return _load_library(path)
            print('Building the physics of the car. This takes about a minute, only once after each download.',file=sys.stderr,flush=True)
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
    ('world_new',V,[P,I,D]), ('world_new_course',V,[P,I,D,P]), ('world_new_road',V,[P,I,D,P,P]), ('world_land',I,[V,C.c_char_p,C.c_long,C.c_char_p,I,I,D,D]), ('world_copy',V,[V]), ('world_free',None,[V]),
    ('world_assign',None,[V,V]), ('world_step',None,[V,D]), ('world_air',I,[V,D,D,D]), ('world_ground',D,[V,D,D]),
    ('world_scrapes',I,[V,P,I]), ('world_save',C.c_long,[V,C.c_char_p,C.c_long]), ('world_load',I,[V,C.c_char_p,C.c_long]), ('car_grip',I,[V,I,P]),
    ('car_mount_rates',I,[V,I,P]), ('world_events',I,[V,P,I]), ('world_loose',I,[V,P,I]), ('car_add',I,[V,P,D,D,D]), ('cars_ahead',I,[V,I,P,P]), ('car_remove',None,[V,I]),
    ('car_refit_ahead',I,[V,I,P,I,I]), ('car_refit_whole',I,[V,I,P,I]),
    ('car_refit_installed',I,[V,I,P,C.c_uint,C.c_uint,P,I]), ('car_refit_joints',I,[V,I,P,C.c_uint,C.c_uint,P,I]), ('car_refit',I,[V,I,P,C.c_uint,C.c_uint]), ('car_respec',None,[V,I,P]), ('car_adjust',I,[V,I,P]), ('car_respec_parts',I,[V,I,P,C.c_uint]), ('car_input',None,[V,I,P]), ('car_state',I,[V,I,P]),
    ('car_ageing',I,[V,I,P]), ('age_filter',D,[D]), ('age_blend',D,[D,D,D]), ('age_boil',D,[D,D,D]),
    ('car_uprights',I,[V,I,P]), ('car_tread_bands',I,[V,I,P]), ('car_tread_marks',I,[V,I,P]),
    ('car_joints',I,[V,I,P]), ('car_joint_loads',I,[V,I,P]), ('car_joint_feedback',I,[V,I,P]), ('car_joint_clamp',I,[V,I,I,D,D]), ('car_joint',None,[V,I,I,P]), ('car_measure',I,[P,P,P]), ('car_measure_installed',I,[P,P,P,P]),
    ('engine_cylinder',I,[P,P]), ('engine_breath',I,[P,P]), ('engine_motor',I,[P,P]), ('engine_rated',I,[P,P]), ('engine_matter',I,[P,I,P]), ('engine_weigh',I,[P,I,I,P]),
    ('world_passed',I,[V,I,P,C.POINTER(I),I]),
    ('car_hold',I,[V,I,C.POINTER(P),C.POINTER(I)]), ('car_held',I,[V,I,P,P,P]), ('car_holds',I,[V,I,C.POINTER(I)]), ('car_ties',I,[V,I,P,I]), ('car_moving',I,[V,I,P,I]), ('car_seat',I,[V,I,I,P]), ('car_work',I,[V,I,P,D]), ('joint_state',I,[P,I,P,I,P,P,P]), ('screw_turn',I,[P,D]), ('car_screw_torque',I,[V,I,I,D,D,P]), ('car_screw_set',I,[V,I,I,D,D,D,D,P]), ('bench_grip',I,[V,I,I,I,P,P,P]), ('car_bench',I,[V,I,D,P,D]), ('car_part_place',I,[V,I,I,P,P]), ('car_part_take',I,[V,I,I]), ('car_part_hook',I,[V,I,I,I]), ('car_part_way',I,[V,I,I,P,D,P]), ('screw_turns_for',D,[P,D]), ('screw_gives',D,[P,P,D]),
    ('car_hands',I,[V,I,P]), ('car_clutch',I,[V,I,D]), ('car_starter',I,[V,I,I]), ('engine_start',I,[P,P]), ('car_feel',I,[V,I,P]),
    ('engine_hull',D,[P,I,I,C.c_void_p,C.c_void_p,P,I,D,D,D,D]), ('engine_hull_home',None,[C.c_char_p]), ('engine_metal',I,[C.c_char_p]), ('engine_skin',I,[D,P,P,I]), ('engine_stream',I,[D,P,P]), ('engine_gap',I,[P,I,P,P]), ('engine_under',I,[D,D,D,P]),
     ('car_tunnel',I,[V,I,P,D,P]), ('car_air',I,[V,I,P,I]), ('air_flow',I,[V,V,D,P,I,V,I,V,P]),
    ('bolt_clamp',D,[P,D]), ('bolt_torque',D,[P,D]), ('bolt_loosen',D,[P,D,D,D])]:
    _fn = getattr(_lib,_name)
    _fn.restype, _fn.argtypes = _result, _args


def _ptr(a):
    return a.ctypes.data_as(P)


_solvers = {'cylinder': (CYLINDER, CYLINDER_OUT), 'bearing': (BEARING, BEARING_OUT), 'oil': (OIL, OIL_OUT), 'breath': (BREATH, BREATH_OUT), 'motor': (MOTOR, MOTOR_OUT)}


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



def breath(**values):
    """The pipes of the engine (breath.def): pressures at the valves at every speed (breath_out.def)."""
    return _solved('breath', _row('breath', values))


def motor(**values):
    """All cylinders together (motor.def): torque at the crank and what rubs (motor_out.def)."""
    return _solved('motor', _row('motor', values))


def rated(spec):
    """Greatest W and N m with the pedal down, front share of the brakes, and the torque of each brake in N m."""
    out = np.empty(7)
    if _lib.engine_rated(_ptr(pack(spec)), _ptr(out)):
        raise ValueError('non-finite input')
    return dict(power=float(out[0]), torque=float(out[1]), front=float(out[2]), brakes=[float(x) for x in out[3:]])


def starting(spec):
    """The starter on this engine without fuel (engine/starter.cpp): whether it can start, its turns a minute, the volts at the starter and the current, all as means of its second second."""
    out=np.empty(4)
    if _lib.engine_start(_ptr(pack(spec)),_ptr(out)):raise ValueError('non-finite input')
    return dict(starts=bool(out[0]),rpm=float(out[1]),volts=float(out[2]),amps=float(out[3]))


def bearing(**values):
    """One crankshaft bearing as built (bearing.def): its film, friction and wear (bearing_out.def)."""
    return _solved('bearing', _row('bearing', values))


def oil(**values):
    """The oil system as built (oil.def): pressure and what reaches the bearings (oil_out.def)."""
    return _solved('oil', _row('oil', values))


def filter_flow(cake):
    """Flow left of a filter whose cake has `cake` times the resistance of the clean medium."""
    return _lib.age_filter(cake)


def oil_blend(a, b, share):
    """Viscosity of oil of viscosity `a` with this share of a liquid of viscosity `b` in it."""
    return _lib.age_blend(a, b, share)


def boiling_point(dry, wet, water):
    """Boiling point in K of a brake fluid with this share of water, from those when fresh and with 3 % of it."""
    return _lib.age_boil(dry, wet, water)


def joint_state(rows, screws, seat):
    """One functional joint from its rows (hold_row.def), its screws (hold_screw.def, `row` counted from 0) and what else it has (hold_seat.def).
    Returns per row (holds, stiffness factor, play, bending load, parting load, clamp), and for the joint (stiffness factor, play, bending load, parting load, clamp, friction limit)."""
    rows, screws = np.ascontiguousarray(rows, float), np.ascontiguousarray(screws, float)
    each, out = np.empty((len(rows), 6)), np.empty(6)
    if rows.shape[1] != size(HELD['hold_row']) or screws.shape[1] != size(HELD['hold_screw']) or _lib.joint_state(_ptr(rows), len(rows), _ptr(screws), len(screws), _ptr(_array(seat, 4)), _ptr(each), _ptr(out)):
        raise ValueError('not a joint')
    return each.tolist(), out.tolist()


SCREW_STATE = size(HELD['hold_screw'])-HELD['hold_screw']['turns'].start


def screw_turn(screw, turns):
    """Turn a screw (a row of hold_screw.def): its new state, as in the rows of car_held()."""
    a = _array(screw, size(HELD['hold_screw'])).copy()
    if _lib.screw_turn(_ptr(a), turns):
        raise ValueError('non-finite input')
    return a[-SCREW_STATE:].tolist()


def screw_gives(screw, other, before):
    """N of clamp that `other` loses when `screw`, on the same gasket, has gained clamp over `before`."""
    return _lib.screw_gives(*(_ptr(_array(x, size(HELD['hold_screw']))) for x in (screw, other)), before)


def screw_turns_for(screw, clamp):
    """The position at which a screw clamps with this force while it only stretches elastically."""
    return _lib.screw_turns_for(_ptr(_array(screw, size(HELD['hold_screw']))), clamp)


def matter(rows):
    """Where a uniform shape has its mass: centre (3) and inertia of 1 kg about it (xx yy zz xy yz zx). Rows of 14, see engine/weigh.cpp."""
    a,out=np.array(rows,float).reshape(-1,14),np.empty(9)
    if _lib.engine_matter(_ptr(a),len(a),_ptr(out)):raise ValueError('a shape without matter')
    return tuple(out.tolist())


def weigh(rows,bodies):
    """Mass, centre and inertia of each body from its parts, rows of (body, mass, centre 3, inertia of 1 kg 6)."""
    a,out=np.array(rows,float).reshape(-1,11),np.empty((bodies,10))
    if _lib.engine_weigh(_ptr(a),len(a),bodies,_ptr(out)):raise ValueError('invalid parts')
    return out


# Solving a shape takes seconds, so the result stays beside the compiled engine, under the laws that made it and the number of the shape.
SKINS=str(CACHE/('skin-'+hashlib.sha256(b''.join(p.read_bytes() for p in (PHYSICS/'hull.hpp',PHYSICS/'panel.hpp',PHYSICS/'motion.hpp',HERE/'hull.cpp'))).hexdigest()[:12]+'-'))
_lib.engine_hull_home(SKINS.encode())


def metal(key,surfaces):
    """Hands the engine the drawn metal of the parts (physics/surface.hpp). key: a text that changes with the drawing; surfaces(): a list of arrays of triangles (n,3,3), only
    asked for when no file of this key is there yet."""
    file=CACHE/f'metal-{key}.bin'
    if not file.exists():
        part=file.with_suffix(f'.{os.getpid()}');rows=[np.ascontiguousarray(f,np.float32).reshape(-1,9) for f in surfaces()]
        with open(part,'wb') as out:
            out.write(np.int32(len(rows)).tobytes())
            for f in rows:out.write(np.int32(len(f)).tobytes()+f.tobytes())
        os.replace(part,file)
    if _lib.engine_metal(str(file).encode())<0:raise ValueError('bad surfaces')


def hull(corners,region,other,share,regions,height,length,floor,half):
    """Hands the engine the outer shape of a car (physics/hull.hpp) and returns its number for the spec. corners: (along+1, across+1, 3) points of the left half from the
    tail to the nose and from the middle of the flat underside to the middle of the top; region and other: which region each cell belongs to, left and right, or up to three of them, -1 for none; share: how much of it is skin of that region; floor: height of the underside; half: half the width of the gap below it."""
    three=lambda x,none:np.concatenate([x:=np.atleast_3d(x),np.full((*x.shape[:2],3-x.shape[2]),none,x.dtype)],2)
    a=_array(corners);r,o=(np.ascontiguousarray(three(np.asarray(x),-1),np.int32) for x in (region,other));s=np.ascontiguousarray(three(np.asarray(share,float),0.));n,m,_=r.shape
    if a.size!=(n+1)*(m+1)*3 or o.shape!=r.shape or s.shape!=r.shape:raise ValueError('bad grid')
    id=_lib.engine_hull(_ptr(a),n,m,r.ctypes.data,o.ctypes.data,_ptr(s),regions,height,length,floor,half)
    if id<=0:raise ValueError('not a shape for the air')
    return id


def skin(id,along=(0.,0.,-1.)):
    """Regions of a shape in a stream of this direction: rows of middle (3), area vector (3), area, then over dynamic pressure force (3), moment (3) and mean pressure."""
    d=np.array(along,float);d/=np.linalg.norm(d);out=np.empty((64,14));n=_lib.engine_skin(id,_ptr(d),_ptr(out),64)
    if n<0:raise ValueError('unknown shape')
    return out[:n]


def stream(id,place):
    """Velocity at a place outside a shape for a stream of 1 m/s along each axis, as the columns of a matrix."""
    out=np.empty((3,3));p=_array(place,3)
    if _lib.engine_stream(id,_ptr(p),_ptr(out)):raise ValueError('unknown shape')
    return out.T


def under(id,heights=(0.,0.)):
    """The flow a shape alone makes in the gap below it, as given or with its front and back end at `heights` above the ground, from back to front: rows of place along the car, speed along it and speed at which air comes in at the edges."""
    out=np.empty((97,3))
    if _lib.engine_under(id,*heights,_ptr(out))!=97:raise ValueError('unknown shape')
    return out


def gap(rows,along,aside):
    """Mean pressure coefficients in a gap over moving ground (physics/panel.hpp, Gap and Channel), from front to back. Rows: height in front and behind, length, width, open
    side, its lip, friction, fins, sharp entry, open edge, and if the flow of the shape belongs to a gap that is not level the plain gap at both ends. `along`: speed at the stations, 4 to a piece and both ends, that the shape alone gives; `aside`: the speed there at which air comes in at the sides."""
    a=np.array(rows,float).reshape(len(rows),-1);a=np.hstack([a,np.full((len(a),12-a.shape[1]),a[0,0])]);out=np.empty(len(a))
    if _lib.engine_gap(_ptr(np.ascontiguousarray(a)),len(a),_ptr(_array(np.concatenate([along,aside]),8*len(a)+2)),_ptr(out)):raise ValueError('bad gap')
    return out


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
def _land():
    """What the page draws beyond the rails: the hills (terrain.bin), where trees stand (cover.bin), and between which places the ground is level beside the pit boxes."""
    A=HERE.parent/'race/assets'
    if not (A/'terrain.bin').is_file():return None
    hills=(A/'terrain.bin').read_bytes();w=h=0;trees=None
    if (A/'cover.bin').is_file():
        data=(A/'cover.bin').read_bytes();w,h=np.frombuffer(data,'<i4',2).tolist();trees=np.unpackbits(np.frombuffer(zlib.decompress(data[8:]),np.uint8),count=w*h).tobytes()
    try:
        from .. import pit
    except ImportError:
        import pit
    boxes=[pit.station(k)%pit.LENGTH for k in range(13)]          # as race_server.course gives them to the page
    return hills,len(hills),trees,w,h,min(boxes)-9.,max(boxes)+11.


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
        if course is not None and (land:=_land()) and _lib.world_land(self._w,*land):
            raise ValueError('invalid land')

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

    SAVED = struct.Struct('<8sI16s16sQI')              # name, format, layout and engine that wrote it, length, checksum
    FORMAT = 1

    def world_save(self):
        """The whole world as bytes: every car as it is this moment, what lies on the road, bent rails, air, time and unread events."""
        n = _lib.world_save(self._w,None,0)
        raw = C.create_string_buffer(max(n,0))
        if n <= 0 or _lib.world_save(self._w,raw,n) != n:
            raise MemoryError('world_save')
        packed = zlib.compress(raw.raw,1)
        return self.SAVED.pack(b'BLUEWRLD',self.FORMAT,_marks['layout'],_marks['engine'],n,zlib.crc32(packed))+packed

    def world_load(self,data,exact=True):
        """Go on from saved bytes. This world must have the same road; everything else in it is replaced. ValueError: the file does not fit, and nothing changed.
        A file from an engine with other laws goes on differently, so it is refused too, unless `exact` is False. Load only files that this program wrote."""
        head = self.SAVED.size
        if len(data) < head or bytes(data[:8]) != b'BLUEWRLD':
            raise ValueError('This is not a saved world')
        _, version, layout, engine, n, check = self.SAVED.unpack(data[:head])
        if version != self.FORMAT or layout != _marks['layout'] or exact and engine != _marks['engine']:
            raise ValueError('This world was saved by another version of the engine')
        packed = bytes(data[head:])
        if zlib.crc32(packed) != check:
            raise ValueError('The saved world is damaged')
        raw = zlib.decompress(packed)
        code = _lib.world_load(self._w,raw,len(raw)) if len(raw) == n else -1
        if code:
            raise ValueError('This world was saved on another road' if code == -2 else 'The saved world is damaged')

    def car_add(self,spec,s=0.,y=0.,speed=0.):
        i = _lib.car_add(self._w,_ptr(pack(spec)),s,y,speed)
        if i == -2:
            raise ValueError('incompatible link lengths')
        if i < 0:
            raise ValueError('invalid specification')
        return i

    def cars_ahead(self,specs,places):
        """Works out new cars side by side, so that car_add() has them at once. `places`: their s."""
        a = _array(np.concatenate([pack(s) for s in specs]) if len(specs) else [],size(SPEC)*len(specs));b = _array(places,len(specs))
        if _lib.cars_ahead(self._w,len(specs),_ptr(a),_ptr(b)):raise ValueError('invalid specification')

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

    def car_refit_whole(self,i,row):
        """A refit as one row, see engine.h."""
        row=_array(row);r=_lib.car_refit_whole(self._w,i,_ptr(row),len(row))
        if r:raise ValueError('incompatible link lengths' if r==-2 else 'invalid pit specification or car')
    def car_refit_ahead(self,i,row,steps):
        """Works at that refit for so many of its 8000 steps. Returns how many are left."""
        row=_array(row);r=_lib.car_refit_ahead(self._w,i,_ptr(row),len(row),steps)
        if r<0:raise ValueError('incompatible link lengths' if r==-2 else 'invalid pit specification or car')
        return r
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

    def car_clutch(self,i,pedal):
        """A foot on the clutch: how far it holds the pedal down, 0 to 1, until the next call."""
        if _lib.car_clutch(self._w,i,float(pedal))<0:raise ValueError('no such car, or a pedal that is no number')

    def car_starter(self,i,held):
        """A finger on the starter button, until the next call."""
        if _lib.car_starter(self._w,i,int(bool(held)))<0:raise ValueError('no such car')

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

    def world_air(self,celsius=20.,pascal=101325.,humidity=.5):
        """The air of the day at sea level; higher up the pressure falls. It carries the wings, cools, and burns in the engine."""
        if _lib.world_air(self._w,celsius+273.15,pascal,humidity):raise ValueError('no such air')

    def world_step(self,dt):
        _lib.world_step(self._w,dt)

    def world_ground(self,x,z):
        return _lib.world_ground(self._w,x,z)

    def world_loose(self,maximum=128):
        a = np.empty((maximum,15))
        n = _lib.world_loose(self._w,_ptr(a),maximum)
        return a[:n].tolist()

    def world_passed(self,car,maximum=512):
        # For checks: where the engine stands in the shell against where it was built, m, and (part, part it went out through) by their rows in car_hold().
        at = np.zeros(3); pairs = (C.c_int*(2*maximum))()
        n = _lib.world_passed(self._w,car,_ptr(at),pairs,maximum)
        if n < 0:raise ValueError('no such car')
        return at.tolist(),[(pairs[2*k],pairs[2*k+1]) for k in range(n)]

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

    def car_ageing(self,i):
        """What the drive has put the parts of car i through so far (ageing.def), as one array."""
        a=np.empty(size(AGEING))
        if _lib.car_ageing(self._w,i,_ptr(a))<0:raise IndexError(i)
        return a

    def car_hold(self,i,tables):
        """Give the engine the parts and screws of car i: one array for each of the first nine layouts in HELD. From now on it works on them while the car moves."""
        a=[np.ascontiguousarray(t,float).reshape(-1,size(HELD[n])) for t,n in zip(tables,HOLD[:10],strict=True)]
        if _lib.car_hold(self._w,i,(P*10)(*map(_ptr,a)),(I*10)(*map(len,a))):raise ValueError('The engine cannot take these parts and screws')

    def car_moving(self,i):
        """The parts of car i that are not in their place: rows of (part, leader or -1 when it is gone, shift, last three of the quaternion)."""
        a=np.empty((1000,8));n=_lib.car_moving(self._w,i,_ptr(a),len(a))
        if n<0:raise IndexError(i)
        return a[:n].copy()
    def car_ties(self,i):
        """Hinge pins, latches, seals, straps and hoses of car i: rows of (part, other part, hardest load in N, stretch in m, share of its life gone, gone)."""
        a=np.empty((1000,6));n=_lib.car_ties(self._w,i,_ptr(a),len(a))
        if n<0:raise IndexError(i)
        return a[:n].copy()

    # ---- the car standing in the garage, see engine.h ----
    def screw_torque(self,i,screw,moment,most=2*np.pi):
        """Pull at a screw. Returns whether it turned, and dict(angle, on, back, clamp, turns, good)."""
        out=np.empty(6);r=_lib.car_screw_torque(self._w,i,screw,moment,most,_ptr(out))
        if r<0:raise ValueError('no such screw')
        return bool(r),dict(zip(('angle','on','back','clamp','turns','good'),out.tolist()))

    def screw_set(self,i,screw,turns,good=1.,used=0.,lean=0.):
        """Put a screw into its hole, leaning by `lean` rad as it bites, or take it out with turns 0. Returns whether it went in, how far the holes are off (m), lean (rad), and how far the part stands off (m)."""
        out=np.zeros(3);r=_lib.car_screw_set(self._w,i,screw,turns,good,used,lean,_ptr(out))
        if r<0:raise ValueError('no such screw, or its part is not there')
        return r==0,*out.tolist()

    def grip(self,i,hand,part=-1,force=(0,0,0),moment=(0,0,0),at=(0,0,0)):
        if _lib.bench_grip(self._w,i,hand,part,_ptr(_array(force,3)),_ptr(_array(moment,3)),_ptr(_array(at,3))):raise ValueError('no such hand or part')

    def bench(self,i,seconds,up=(0,1,0),floor=0.):
        """Time passes in the garage. Returns how many parts move."""
        r=_lib.car_bench(self._w,i,seconds,_ptr(_array(up,3)),floor)
        if r<0:raise ValueError('no such car')
        return r

    def part_place(self,i,part,moved=(0,0,0),turned=(0,0,0)):
        if _lib.car_part_place(self._w,i,part,_ptr(_array(moved,3)),_ptr(_array(turned,3))):raise ValueError('it is already there')

    def part_take(self,i,part):
        """Take a part away. Returns False while screws still clamp it."""
        r=_lib.car_part_take(self._w,i,part)
        if r<0:raise ValueError('it is not there')
        return r==0

    def part_hook(self,i,part,on):
        """Undo or fasten the strap and cables of a part by hand. Returns how many."""
        r=_lib.car_part_hook(self._w,i,part,int(on))
        if r<0:raise ValueError('it is not there')
        return r

    def part_way(self,i,part,way,most=1.):
        """How far (m) a part may go this way, the part it then meets (or None), and how many screws and pins hold it."""
        out=np.empty(2);r=_lib.car_part_way(self._w,i,part,_ptr(_array(way,3)),most,_ptr(out))
        if r==-1:raise ValueError('no such part or way')
        return float(out[0]),None if r<0 else r,int(out[1])

    def car_seat(self,i,j,seat):
        """What joint j has besides its screws (hold_seat.def), after its parts have aged."""
        if _lib.car_seat(self._w,i,_index(j),_ptr(_array(seat,4))):raise ValueError('no such joint')

    def car_work(self,i,loads,seconds):
        """Let loads work on the joints of a car on the bench: rows of peak, slip, parted, lowest pull, highest pull, shear."""
        if _lib.car_work(self._w,i,_ptr(_array(np.ravel(loads),6*size(JOINTS))),seconds)<0:raise IndexError(i)

    def car_held(self,i):
        """How they are now: per screw (the state in hold_screw.def, from `turns` on), per part hold_state.def, per knob the turns that it has drifted."""
        n=(C.c_int*3)()
        if _lib.car_holds(self._w,i,n)<1:return None
        out=np.empty((n[0],SCREW_STATE)),np.empty((n[1],size(HELD['hold_state']))),np.empty(max(1,n[2]))
        _lib.car_held(self._w,i,*map(_ptr,out));return out[0],out[1],out[2][:n[2]]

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

    def car_grip(self,i):
        """[FL,FR,RL,RR][N ahead, N to the left, N of load, greatest N this contact could give, share of it in use, share of the contact that slides].
        Costs nothing until it is asked for."""
        a = np.empty((4,6))
        if _lib.car_grip(self._w,i,_ptr(a)) < 0:
            raise IndexError(i)
        return a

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


def air_areas(spec,speed=60.,side=0.,heights=None,springs=False,joints=None):
    """The air on a car held level over a moving ground, as areas in m2 (force over dynamic pressure): drag, down, front (share of `down` on the
    front axle), side (against the wind), yaw (m3 about the middle between the axles) and `panels`, rows of drag, down and side for each surface.
    With `springs` it stands on its wheels and sinks as far as the air presses it; `joints`: their states by name, as Assembly.joints gives them; without them the panels hold any load."""
    s=unpack(spec,SPEC) if isinstance(spec,np.ndarray) else spec;low=float(np.ravel(s['hull'])[1]);w=World();i=w.car_add(spec,speed=speed if springs else 0.)
    for j,x in (joints or {('aero',k):(1.,0.,1e9,1e9) for k in range(16)}).items():w.car_joint(i,j,x)
    if springs:
        for k in range(4):w.car_joint(i,('shaft',k),[0.]*4)          # the belt turns the wheels, not the engine
        w.car_tunnel(i,speed,2.5,side=side);r=w.car_tunnel(i,speed,.3,side=side)
    else:
        h=(low,low) if heights is None else tuple(heights);w.car_tunnel(i,speed,.1,side=side,heights=h);r=w.car_tunnel(i,speed,.002,side=side,heights=h)      # the parts act on each other: let that settle
    q=.6*speed*speed;f=np.array(r['force'])/q;p=np.reshape(r['panel_force'],(16,3))/q
    z=np.ravel(s['wheel_pos']);c=r['mass_centre'];down=-f[1]
    return dict(drag=-f[2],down=down,front=r['axle_downforce'][0]/q/down if abs(down)>1e-9 else 0.,side=f[0],
                yaw=r['moment'][1]/q+(c[2]-.5*(z[2]+z[8]))*f[0],panels=np.stack([-p[:,2],-p[:,1],p[:,0]],1))
