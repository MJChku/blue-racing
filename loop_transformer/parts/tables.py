"""The catalogue as look-up tables, shared by the assembly, its damage and its repair."""
import math, re
from pathlib import Path
from . import BOOK,threads
from . import geometry as geo
G=9.81;TAU=math.tau
TIRED=.5                                 # share of its fatigue life after which a screw is replaced
PAD_DEPTH=.011                           # m of friction material on a new pad above its wear limit
P0=101325.
def clip(v,a,b):return min(max(v,a),b)
def mix(a,b,t):return a+(b-a)*t
def table(name):
    """(name, count) lines of a .def file, in order."""
    t=re.sub(r'/\*.*?\*/','',(Path(__file__).resolve().parents[1]/'engine'/name).read_text(),flags=re.S)
    return [(a,int(n)) for a,n in re.findall(r'(?:X|OPTIONAL)\((\w+),\s*(\d+)\)',t)]
JOINTS=[f'{n}.{i}' for n,c in table('joints.def') for i in range(c)]
C=geo;CORNERS=('fl','fr','rl','rr')
PARTS,SCREWS,ADJUST,GAUGES=BOOK.parts,BOOK.screws,BOOK.adjusters,BOOK.gauges
TOOLS={t['id']:t for t in BOOK.tools}
VARIANT={(p['id'],v['id']):v for p in PARTS.values() for v in p['variants']}
USERS={}                                 # part -> parts that need it
for _p in PARTS.values():
    for _n in _p['needs']:USERS.setdefault(_n,[]).append(_p['id'])
JOINED,SYSTEM={},{}                      # joint -> clusters of screws in series; local system -> screws
for _s in SCREWS.values():
    if _s['joint']:JOINED.setdefault(_s['joint'],{}).setdefault((_s['part'],_s['onto']),[]).append(_s['id'])
    if _s['system']:SYSTEM.setdefault(_s['system'],[]).append(_s['id'])
assert all(j in JOINED or j=='aero.0' for j in JOINTS)
MOUNTS={i:[f for f in p['fasteners'] if f not in {x['lock'] for x in ADJUST.values()}] for i,p in PARTS.items()}      # screws that hold the part itself
LOOSE=.04                                # share of the specified clamp below which a lock counts as loose
BACKLASH=.00012                         # m, play of a rod-end thread without its lock nut
LUG=.008                                 # m, thickness of a pick-up lug
CLEARANCE,SHAKE=.00015,4.                # m of slide in a bolt hole, and shakes per second near peak load (estimates)
STATIC_FRICTION=.15                      # clamped dry steel and alloy faces
# Parts the car cannot roll or steer without.
VITAL=['tub','subframe_front','subframe_rear','rack','steering_column','steering_wheel','driver_seat','fuel_tank','block','gear_case','battery','ecu']+\
      [f'{n}.{c}' for c in CORNERS for n in ('upright','bearing','hub','rim','tyre','damper','spring','perch','lower_front','lower_rear','upper_front','upper_rear','tie')]
FIRING=['crankshaft','flywheel','clutch','crank_pulley','timing_chain','oil_pump','sump','head.l','head.r','intake_manifold','plenum','throttle_body','fuel_pump','fuel_regulator','loom','starter','diff','crown_wheel','diff_plates','diff_carrier','input_shaft','output_shaft','shift_forks','shifter',
        'cam_intake.l','cam_exhaust.l','cam_intake.r','cam_exhaust.r','drive_shaft.l','drive_shaft.r']

def seated(s,clamp):
    """The state of a sound screw that carries this clamp."""
    return [threads.turns_for(clamp,s['turns'],s['clampPerTurn'],1.,s['breakTurns']),clamp,s['nut']*s['diameter']*1e-3*clamp,1.]
def clamp_at(s,torque):return torque/(s['nut']*s['diameter']*1e-3)
RIGHT={i:seated(s,clamp_at(s,s['torque'])) for i,s in SCREWS.items()}    # correctly tightened
CLAMP={i:v[1] for i,v in RIGHT.items()}
