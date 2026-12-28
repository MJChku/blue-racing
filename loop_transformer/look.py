"""What an assembled car looks like: the parts that are missing, their versions, the settings that show, and the damage.

A look is a small dictionary named by a hash of its content. Cars carry only the name, and a client asks for the looks it does not
know, so nothing is sent twice. race/look.js draws it.
"""
import hashlib,json
from assembly import ADJUST,Assembly,CORNERS,JOINTS,JOINED,PARTS
from engine import PART_ROW
from parts.holding import IDLE,OWNER,NAMES as HELD_NAMES
SHOWN={'front_clam','rear_clam','arch','fin','skirt','canard_lower','canard_upper','mirror','wing','endplate','gurney','splitter','diffuser','vents','roof','seats','driver_seat','exhaust','rim','tyre','disc','caliper','window','rear_window'}
PLAIN={'fibreglass','aluminium'}         # under paint nobody sees the material of a panel
SETTINGS=('wing_angle','wing_height','splitter_reach','diffuser_angle')
# The same exposed geometry as Showroom.inside, outside and corner in race/look.js.
OUTSIDE={'arch','fin','splitter','canard_lower','canard_upper','diffuser','wing_post','wing','endplate','gurney','skirt',
         'rim','tyre','disc','bell','caliper'}
HUB={'upright','hub','bearing','brake_hose','wheel_sensor','brake_duct','pad_inner','pad_outer'}
INTERNAL=set('core_plug oil_plug head_dowel sump_gasket drain_washer cam_cover_gasket timing_cover_gasket chain_tensioner chain_guide header_gasket intake_gasket water_pump_gasket piston con_rod rod_cap rod_shell main_shell thrust_washer crank_seal oil_jet oil_pickup engine_oil_type wrist_pin pin_clip ring_top ring_second ring_oil crankshaft main_cap gear input_shaft output_shaft shift_forks diff diff_plates diff_carrier crown_wheel clutch flywheel valve valve_seat valve_seal spring_seat valve_spring retainer keeper shim tappet cam_cap_intake cam_cap_exhaust head_bolts cam_intake cam_exhaust head_gasket plug oil_pump speaker insulation headliner gear_oil_type driver_seat harness infotainment airbags door_beam door_strap door_latch window_lift'.split())
EXTERIOR=frozenset(i for i,p in PARTS.items() if (p['mesh'].get('glb') and p['group'] in ('chassis','aero','body')) or i.split('.')[0] in OUTSIDE)
FITTED=frozenset(o for o,n in zip(OWNER,HELD_NAMES) if o!=n)      # what the page draws as `fittings` of the catalogue: hinge leaves, strikers, straps
def visible(car,i):
    if i in EXTERIOR or i in FITTED:return True
    kind,_,corner=i.partition('.')
    if kind in HUB and corner in CORNERS:
        return not car.on['rim.'+corner] or not car.on['front_clam' if corner[0]=='f' else 'rear_clam']
    if PARTS[i]['group']=='cabin':
        return kind in ('mats','dashboard','seats','driver_seat','harness','extinguisher') and any(
            not car.on[panel] for panel in ('door.l','door.r','roof'))
    if kind in INTERNAL:return False
    p=PARTS[i];z=p['pos'][2]
    return ((not car.on['front_clam'] and z>1.15 and p['group']!='cabin' and kind!='steering_column') or
            (not car.on['rear_clam'] and z<-.5))

def look(car,public=False):
    """(name, look) of an assembly. Whatever is as delivered is left out."""
    d={}
    off=[i for i,x in car.on.items() if not x]
    if public:off=[i for i in off if visible(car,i)]
    if off:d['off']=off;lost=[i for i in off if car.harm.get(i,{}).get('kind')=='lost'];d.update({'lost':lost} if lost else {})
    variants={i:v for i,v in car.variant.items() if v!=PARTS[i]['default'] and i.split('.')[0] in SHOWN and v not in PLAIN}
    if public:variants={i:v for i,v in variants.items() if visible(car,i)}
    if variants:d['variant']=variants
    settings={i:car.set[i] for i in SETTINGS if car.set[i]!=ADJUST[i]['default']}
    if settings:d['set']=settings
    harm={i:[h['kind'],round(h['amount'],1)] for i,h in car.harm.items() if car.on[i] and h['kind'] in ('bent','cracked','broken','burst') and h['amount']>=.05}
    if public:harm={i:v for i,v in harm.items() if visible(car,i)}
    if harm:d['harm']=harm
    if car.paint:d['paint']=dict(car.paint)
    if car.dents:d.update(dents=car.dents,**({'mended':car.mended} if car.mended else {}))
    if public and 'mended' in d:d['mended']={i:v for i,v in d['mended'].items() if visible(car,i)}
    return hashlib.sha1(json.dumps(d,sort_keys=True).encode()).hexdigest()[:10],d
def after(car,impacts,lost,burst,dents=()):
    """The same car after hits that its garage has not heard about yet: the assembly's own damage rules, tried on a copy."""
    new=Assembly(car.save());loads={k:list(v) for k,v in car.loads.items()}
    for j in lost:loads[j]=[*loads.get(j,(0.,0.))[:2],1.]
    new.damage(dict(joints=loads,impacts=impacts,burst=burst,dents=dents))
    return new
def stance(car):
    """How the car stands on its wheels, for the menu, where no physics runs."""
    try:s=car.inspect()['sheet'];return {k:s[k] for k in ('camber','toe','ride_front','ride_rear') if k in s}
    except (ValueError,ArithmeticError,KeyError):return {}
NAMES=list(JOINTS)
LOOSE_JOINTS={n for n,j in enumerate(NAMES) if j.startswith('aero') or j.split('.')[0] in IDLE}
def PANELS_OF(parts):
    """The outer panels of the car, as joints of the engine, that these parts were."""
    return [n for n,j in enumerate(NAMES) if j.startswith('aero.') and any(p in parts for p,_ in JOINED.get(j,()))]
def fallen(row,at):
    """What broke off: the joint that let go, or the part with the place on the car that its body has its origin at."""
    if row<PART_ROW:return dict(joint=row)
    i=OWNER[row-PART_ROW];own=HELD_NAMES[row-PART_ROW]
    if own!=i:return dict(joint=row,part=PARTS[i]['name']+', '+own.split(':')[1],id=own,at=at)      # a hinge leaf, a striker: not the door itself
    panel=PANELS_OF([i]);return dict(joint=panel[0] if panel else row,part=PARTS[i]['name'],id=i,at=at)
def held():
    """The parts on each aero joint, by the number of the joint in the engine."""
    return {n:sorted({p for p,_ in JOINED[j]}) for n,j in enumerate(NAMES) if j.startswith('aero.') and j in JOINED}
_held=held()
def fitted(car,j):
    """Did the engine's joint j hold anything on this car? A panel that was never fitted cannot be lost."""
    return j not in _held or any(car.on[p] for p in _held[j])
def each(**kinds):
    """One version for all four corners, or 'front/rear'."""
    return {f'{k}.{c}':(v.split('/')*2)[n//2] for k,v in kinds.items() for n,c in enumerate(CORNERS)}
# What each rival crew has chosen for its car.
KITS=dict(
 Ember={**each(rim='magnesium',caliper='ten/six'),'exhaust':'straight','diffuser':'seven'},
 Ion={**each(rim='wide'),'wing':'low','splitter':'short','endplate.l':'small','endplate.r':'small'},
 Vega={**each(rim='cast',caliper='four/two'),'wing':'high','splitter':'long','gurney':'mm20'},
 Atlas={**each(tyre='hard',disc='ceramic'),'diffuser':'three','exhaust':'steel'},
 Sora={**each(rim='magnesium',tyre='soft',caliper='four/two'),'vents':'closed','endplate.l':'small','endplate.r':'small'})
class Look:
    """Mixin for a racing car: keeps `look` in step with its assembly and with the hits since the start."""
    shown=('',{});seen=None;checked=-9.
    def appearance(self):
        burst=[float(x>.5) for x in self.raw['burst']] if getattr(self,'raw',None) else [0.]*4
        key=(self.assembly,tuple(self.lost),tuple(burst),self.look_revision,len(self.assembly.harm),len(self.assembly.dents))
        # Sliding along a rail adds a hit at every step, so look at most twice a second unless something came off.
        if self.seen is None or key[:3]!=self.seen[:3] or (key!=self.seen or self.assembly.harm) and not 0<=self.clock-self.checked<.5:
            self.seen,self.checked=key,self.clock
            viewed=after(self.assembly,self.impacts,[NAMES[j] for j in self.lost],burst,self.bumps.values()) if self.lost or self.impacts or self.bumps or any(burst) else self.assembly
            self.shown=look(viewed,public=True)
            self.visible_joints=[j for j in self.lost if any(visible(viewed,part.replace('head_bolts','head'))        # a torn head shows, its bolts do not
                                 for part,_ in JOINED.get(NAMES[j],{}))]
            self.visible_engine=visible(viewed,'block')
        return self.shown
