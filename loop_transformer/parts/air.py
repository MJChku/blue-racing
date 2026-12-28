"""Where the car meets the air: the pieces of its shape, for the engine. Only geometry, in m and m^2; every force comes from physics/panel.hpp.

A piece says what it is, which part it belongs to and under which of 16 surfaces the engine reports it, where it stands, where it faces and how large it is (engine/spec.def, `air`).
The skin is measured on the drawn car by tools/measure_skin.py, and the engine integrates the pressure over it (physics/hull.hpp). Areas of openings and how much a duct holds back are estimates and say so.
"""
import functools,json,math,pathlib
import numpy as np
import engine
from . import shells
from .geometry import AXLE,FLOOR,HALF_TRACK,NOSE,ROOF,TAIL
from . import BOOK
REGIONS=('tub','front_clam','rear_clam','door.l','door.r','window.l','window.r','windscreen','roof','rear_window')      # the skin, by the part that shows it
def outline(grid,longtail=False):
    """Hands a grid of tools/measure_skin.py to the engine and returns the number of the shape. The long tail goes on behind the end of the standard one and closes in."""
    P=np.array(grid['corners'],float);end=TAIL
    if longtail:
        T=shells.TAIL;t=T['length']*np.clip((LONG[0]-P[...,2])/(LONG[0]-LONG[1]),0,1);half=T['width']/2;P=np.stack([P[...,0]*(1-t*math.tan(T['taper'])/half),P[...,1],P[...,2]-t],-1);end-=T['length']
    side=lambda s:np.array([REGIONS.index(p if p in REGIONS else p+s) for p in grid['parts']]+[-1])[np.array(grid['part'])]      # -1, no part, is the last
    return engine.hull(P,side('.l'),side('.r'),grid['share'],len(REGIONS),ROOF,NOSE-end,FLOOR,.82)
LONG=(-1.70,-1.95)                             # m, where the long tail begins to stretch and where the back wall begins, which moves as a whole
@functools.lru_cache(2)
def shape(longtail=False):return outline(json.loads((pathlib.Path(__file__).parent/'skin.json').read_text()),longtail)
FREE,SKIN,GROUND,DUCT,SKIRT,COVER=range(6)
UP,DOWN,AHEAD,BACK=(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)
ROW={i:n+1 for n,i in enumerate(BOOK.parts)}                 # the row of a part in the tables of parts/holding.py, plus one
# The 16 surfaces that the engine reports, and the parts of each. The rest belongs to the tub, 0.
PARTS=[None,'splitter',('canard_lower.l','canard_upper.l'),('canard_lower.r','canard_upper.r'),'vents','floor','diffuser',('wing','wing_post.l','wing_post.r','endplate.l','endplate.r'),'gurney','skirt.l','skirt.r',
    ('front_clam','arch.fl','arch.fr'),('rear_clam','arch.rl','arch.rr','fin'),'door.l','door.r',('mirror.l','mirror.r')]
HOLDER={i:n for n,l in enumerate(PARTS) if l for i in ((l,) if isinstance(l,str) else l)}|{'rear_window':12,'window.l':13,'window.r':14}
LEADS={i:n for i,n in HOLDER.items() if i.split('.')[0] in 'splitter canard_lower canard_upper vents floor diffuser wing gurney skirt front_clam rear_clam door mirror'.split()}      # without these the surface is gone; the others only belong to it
# Small covers that the drawn skin does not know as pieces of their own: m2 on which the pressure there pulls, and where they face (estimates).
COVERS={**{f'arch.{c}':(.05,(1 if c[1]=='l' else -1,0,0)) for c in ('fl','fr','rl','rr')},**{f'wheel_arch.{s}{e}':(.35,DOWN) for s in 'lr' for e in 'fr'},'rear_lights':(.11,BACK),**{f'headlight.{s}':(.05,(0,.3,.95)) for s in 'lr'},'vents':(.25,UP)}
GLASS=('windscreen','rear_window','window.l','window.r')
def piece(kind,part,at,out,ahead,span,chord,thick=.004,camber=0.,rough=0.,round=1.,tips=0.,flap=0.,flap_part=None,extra=0.,share=1.,open=0.):
    return [float(x) for x in (kind,HOLDER.get(part,0),*at,*out,*ahead,span,chord,thick,camber,rough,round,tips,flap,ROW.get(flap_part,0),extra,share,open,ROW.get(part,0))]
def bluff(part,at,area,round,wide=.3,share=1.):
    """Something that stands in the stream with its broad side. `round`: its load over that of a sharp plate."""
    return piece(FREE,part,at,AHEAD,UP,wide,area/wide,round=round,share=share)
def duct(part,at,out,area,loss,share=1.,core=0):       # core: 1 radiator, 2 oil cooler, 3 intercoolers
    p=piece(DUCT,part,at,out,AHEAD if out!=AHEAD else UP,area/.1,.1,extra=loss,share=share);p[19]=float(core);return p
def pieces(a,tyres):
    """All pieces of the car `a` as it stands. `tyres`: widths of the four tyres, 0 without one."""
    whole=lambda p:1-a.hurt(p);on,v=a.on,a.set;q=lambda p,n,off=0.:a.now(p).get(n,off) if on[p] else off;hurt=lambda p:a.hurt(p);out=[];put=lambda *x,**k:out.append(piece(*x,**k));SIDES=(('l',1),('r',-1))
    # ---------- skin ----------
    loose=dict(front_clam=.3*(1-a.firm('trim')),rear_clam=.3*(1-a.firm('trim')),tub=.5*(1-a.firm('shell')))
    for i,p in enumerate(REGIONS):          # the engine knows where a region lies and how large it is
        put(SKIN,p,[0,0,0],UP,AHEAD,1.,1.,rough=min(1.,(0. if p in GLASS else hurt(p) if p!='tub' else 0.)+loose.get(p,loose['tub'])),extra=i,open=0. if p=='tub' else 1. if not on[p] else hurt(p) if p in GLASS else 0.)
    for p,z in (('front_clam',.90),('rear_clam',-.55),('door.l',-.7),('door.r',-.7)):          # the steps along the shut lines of a softer shell
        if q(p,'step'):put(FREE,p,[.8 if p[-2:]=='.l' else -.8 if p[-2:]=='.r' else 0,.6,z],AHEAD,UP,q(p,'step')/.002,.002,round=.36)
    # ---------- under the car: from the lip to the end of the diffuser ----------
    # Nose and lip are curved; both count with the mean over their width, which is where the flat facet of the nose stands.
    nose,rear=2.08,1.74;lip=max(0.,.03+.01*(v['splitter_reach']-2)+q('splitter','reach'))
    lip*=on['splitter'];put(GROUND,'splitter',[0,FLOOR,(nose+lip+rear)/2],DOWN,AHEAD,1.50,nose+lip-rear,rough=hurt('splitter'),tips=lip,extra=1,share=0.,open=float(not on['splitter']))
    if lip:put(SKIN,'splitter',[0,FLOOR+.009,nose+lip/2],UP,AHEAD,1.50,lip,rough=hurt('splitter'),share=0.)         # the upper face of what stands out ahead of the nose; no hollow part behind it
    # Beside the wheels the gap opens into the wheel houses: 15 cm of height are free around the tyre (estimate).
    for z,l,house in ((1.38,.64,.15),(0,2.12,0.),(-1.28,.44,.15)):
        size,_=BOOK.box['floor_hatch'];hatch=size[0]*size[2]/(1.64*l)*(z==0)      # the oil service hatch is a small share of the middle of the floor
        put(GROUND,'floor',[0,FLOOR,z],DOWN,AHEAD,1.64,l,rough=min(1.,hurt('floor')+hatch*hurt('floor_hatch')),extra=1,share=house,open=float(not on['floor']) or hatch*(not on['floor_hatch']))
    t=math.radians(v['diffuser_angle']);c,s=math.cos(t),math.sin(t);put(GROUND,'diffuser',[0,FLOOR+.30*s/c,-1.90],[0,-c,-s],[0,-s,c],1.32,.60/c,rough=hurt('diffuser'),extra=q('diffuser','fins',1),share=0.,open=float(not on['diffuser']))
    for i,(s,g) in enumerate(SIDES):
        if on['skirt.'+s]:put(SKIRT,'skirt.'+s,[.902*g,v['skirt_gap.'+s]*1e-3+.004*a.worn['skirt.'+s]+.023,0]      # a skirt at the end of its life has lost 4 mm of its edge (estimate)
               ,[g,0,0],AHEAD,.046,2.04,.012,rough=hurt('skirt.'+s),extra=q('skirt.'+s,'ledge'))
    # ---------- wings ----------
    for i,(s,g) in enumerate(SIDES):
        for e,x,y,z in (('lower',.90,.300,1.945),('upper',.93,.420,1.885)):
            id=f'canard_{e}.{s}'
            if on[id]:t=math.radians(v[f'canard_angle_{e}.{s}']);put(FREE,id,[x*g,y,z],[0,math.cos(t),math.sin(t)],[0,-math.sin(t),math.cos(t)],.06*q(id,'size'),.20,.005,rough=hurt(id))
    posts=[s for s,_ in SIDES if on['wing_post.'+s]]
    if on['wing'] and posts:
        y,z=.955+v['wing_height']*1e-3,-2.15+v['wing_setback']*1e-3;lean=6*sum(hurt('wing_post.'+s) for s in 'lr')/2         # bent posts let the wing lean back
        t=math.radians(v['wing_angle']+1.17-lean);span,chord=q('wing','span'),q('wing','chord');plates=[(s,g,q('endplate.'+s,'height')*whole('endplate.'+s)*a.firm('endplate.'+s)) for s,g in SIDES if on['endplate.'+s]]
        put(FREE,'wing',[0,y,z],[0,math.cos(t),math.sin(t)],[0,-math.sin(t),math.cos(t)],span,chord,.022,q('wing','camber'),hurt('wing'),tips=sum(h for *_,h in plates)/2,flap=q('gurney','height')*whole('gurney') if on['gurney'] else 0.,flap_part='gurney')
        for s,g,h in plates:
            if h>0:put(FREE,'endplate.'+s,[span/2*g,y-.03,z],[g,0,0],AHEAD,h,.29,.006,rough=hurt('endplate.'+s))
        if on['gurney']:put(FREE,'gurney',[0,y+.033,z-chord/2],AHEAD,UP,span-.08,q('gurney','height'))
        for s in posts:put(FREE,'wing_post.'+s,[.42 if s=='l' else -.42,y-.13,-1.98],[1,0,0],AHEAD,.30,.13,.012)
    if on['fin'] and q('fin','area'):put(FREE,'fin',[0,1.06,-1.24],[1,0,0],AHEAD,q('fin','area')/.95,.95,.018,rough=hurt('fin'))
    # ---------- what stands out ----------
    for s,g in SIDES:
        if on['mirror.'+s]:out.append(bluff('mirror.'+s,[.95*g,.86,.68],q('mirror.'+s,'frontal'),.35+.4*hurt('mirror.'+s),.18))
    wide=lambda c:q('arch.'+c,'area')*whole('arch.'+c)
    for k,(c,g) in enumerate((('fl',1),('fr',-1),('rl',1),('rr',-1))):
        z=AXLE if k<2 else -AXLE;hidden=1. if k<2 or not wide('f'+c[1]) else math.sqrt(shells.SHADOW)
        if wide(c):out.append(bluff('arch.'+c,[1.01*g,.45,z],wide(c),.25,.03,hidden))
        if tyres[k]:out.append(bluff(None,[HALF_TRACK[k//2]*g,.065,z+.30],tyres[k]*.13,.5,tyres[k],1. if k<2 else .7))       # 13 cm of it stand below the floor of the arch; behind, in the wake of the front one
    # A cracked trim, liner or lamp: 2 cm of torn edge stand out along .5 m at worst (estimate).
    for c in ('arch.fl','arch.fr','arch.rl','arch.rr','wheel_arch.lf','wheel_arch.rf','wheel_arch.lr','wheel_arch.rr','headlight.l','headlight.r','rear_lights','fin'):
        if on[c] and hurt(c):
            g=0 if c in('rear_lights','fin') else 1 if c[-2:] in('fl','rl','lf','lr','.l') else -1;front=c.endswith(('.fl','.fr','lf','rf')) or c[0]=='h'
            out.append(bluff(c,[.95*g,1.05 if c=='fin' else .50,1.93 if c[0]=='h' else AXLE if front else -1.24 if c=='fin' else -2.24 if g==0 else -AXLE],.01*hurt(c),1.,.5,.3 if c=='rear_lights' else 1.))
    # ---------- air that goes through: outlets and what they hold back are estimates ----------
    shut=1-v['radiator_tape']/100;core=q('radiator','area')*shut;vent=q('vents','outlet') if on['vents'] else .09
    if core>0:
        if on['vents']:out.append(duct('vents',[0,.66,1.58],(0,.94,-.34),vent*.35,.3+.9/core**2,core=1))
        out.append(duct(None,[0,.20,.95],BACK,max(.004,.030-.3*vent),.3+.9/core**2,core=1))
    if on['front_clam'] and q('front_clam','slots'):out.append(duct('front_clam',[0,.78,1.40],(0,.94,-.34),q('front_clam','slots')*.2,1.5))
    out.append(duct(None,[-.80,.30,-.70],BACK,.006,.5+1/max(.1,q('oil_cooler','area',1.))**2,core=2))
    # The core resists with eight ram pressures (louvred fins 5 cm deep, estimate), here counted in those of its outlet of .018 m^2.
    for s,g in SIDES:
        if on['side_radiator.'+s]:out.append(duct('side_radiator.'+s,[.78*g,.53,-.62],BACK,.018,.5+8*(.018/.0624)**2,core=1))
    for s,g in SIDES:out.append(duct(None,[.75*g,.42,-.95],BACK,.007,.5+1/max(.1,q('intercooler.'+s,'cool',1.))**2,core=3))
    for k,c in enumerate(('fl','fr','rl','rr')):
        flow=(q('brake_duct.'+c,'flow') if on['brake_duct.'+c] else 1.)*v['duct_shutter.'+c]/4
        if flow>0:out.append(duct(None,[HALF_TRACK[k//2]*(1 if k%2==0 else -1),.30,AXLE if k<2 else -AXLE],(1 if k%2==0 else -1,0,0),.0014*flow,.5))
    if on['roof'] and q('roof','scoop'):out+=[bluff('roof',[0,1.16,-.15],shells.SCOOP['area'],.25,.36),duct('roof',[0,1.0,-1.9],BACK,.012,1.,core=3)]
    for p,(area,way) in COVERS.items():
        if on[p]:put(COVER,p,BOOK.box[p][1],way,AHEAD if abs(way[2])<.5 else UP,math.sqrt(area),math.sqrt(area),rough=hurt(p))
    if len(out)>80:raise ValueError('Too many pieces')
    return out
