"""Where the car meets the air: the pieces of its shape, for the engine. Only geometry, in m and m^2; every force comes from physics/panel.hpp.

A piece says what it is, which of the 16 parts of the engine holds it, where it stands, where it faces and how large it is (engine/spec.def, `air`).
The skin is measured on the drawn car by tools/measure_facets.py. Areas of openings and how much a duct holds back are estimates and say so.
"""
import json,math,pathlib
from . import shells
from .geometry import AXLE,FLOOR,HALF_TRACK
FACETS=json.loads((pathlib.Path(__file__).parent/'facets.json').read_text())
FREE,SKIN,GROUND,DUCT,SKIRT=range(5)
UP,DOWN,AHEAD,BACK=(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)
HOLDER={'front_clam':11,'rear_clam':12,'rear_window':12,'door.l':13,'door.r':14,'window.l':13,'window.r':14}      # the rest belongs to the tub, 0
GLASS=('windscreen','rear_window','window.l','window.r')
def piece(kind,holder,at,out,ahead,span,chord,thick=.004,camber=0.,rough=0.,round=1.,tips=0.,flap=0.,flap_holder=0,extra=0.,share=1.,open=0.):
    return [float(x) for x in (kind,holder,*at,*out,*ahead,span,chord,thick,camber,rough,round,tips,flap,flap_holder,extra,share,open)]
def bluff(holder,at,area,round,wide=.3,share=1.):
    """Something that stands in the stream with its broad side. `round`: its load over that of a sharp plate."""
    return piece(FREE,holder,at,AHEAD,UP,wide,area/wide,round=round,share=share)
def duct(holder,at,out,area,loss,share=1.):return piece(DUCT,holder,at,out,AHEAD if out!=AHEAD else UP,area/.1,.1,extra=loss,share=share)
def pieces(a,tyres):
    """All pieces of the car `a` as it stands. `tyres`: widths of the four tyres, 0 without one."""
    whole=lambda p:1-a.hurt(p);on,v=a.on,a.set;q=lambda p,n,off=0.:a.now(p).get(n,off) if on[p] else off;hurt=lambda p:a.hurt(p);out=[];put=lambda *x,**k:out.append(piece(*x,**k));SIDES=(('l',1),('r',-1))
    # ---------- skin ----------
    loose=dict(front_clam=.3*(1-a.firm('trim')),rear_clam=.3*(1-a.firm('trim')),tub=.5*(1-a.firm('shell')));tail=a.variant.get('rear_clam')=='longtail';T=shells.TAIL
    for f in FACETS:
        p,area,at=f['part'],f['area'],f['at'];n=f['out'];side=math.sqrt(area);gone=0. if p=='tub' else 1. if not on[p] else hurt(p) if p in GLASS else 0.
        if p=='rear_clam' and tail and n[2]<-.9:area-=T['length']*math.tan(T['taper'])*(T['width']+2*T['height']);at=[at[0],at[1],at[2]-T['length']]      # a longer, narrower tail leaves a smaller end
        d=n[2];ahead=[-d*n[0],-d*n[1],1-d*d] if abs(d)<.99 else [0,1,0]
        put(SKIN,HOLDER.get(p,0),at,n,ahead,area/side,side,rough=min(1.,(0. if p in GLASS else hurt(p) if p!='tub' else 0.)+loose.get(p,loose['tub'])),open=gone)
    if tail:
        for s,g in SIDES:put(SKIN,12,[.80*g,.55,-2.40],[g*math.cos(T['taper']),0,-math.sin(T['taper'])],[-g*math.sin(T['taper']),0,-math.cos(T['taper'])],T['side']/T['length'],T['length'])
    for p,z,h in (('front_clam',.90,11),('rear_clam',-.55,12),('door.l',-.7,13),('door.r',-.7,14)):          # the steps along the shut lines of a softer shell
        if q(p,'step'):put(FREE,h,[.8 if p[-2:]=='.l' else -.8 if p[-2:]=='.r' else 0,.6,z],AHEAD,UP,q(p,'step')/.002,.002,round=.36)
    # ---------- under the car: from the lip to the end of the diffuser ----------
    # Nose and lip are curved; both count with the mean over their width, which is where the flat facet of the nose stands.
    nose,rear=2.08,1.74;lip=max(0.,.03+.01*(v['splitter_reach']-2)+q('splitter','reach'))
    lip*=on['splitter'];put(GROUND,1,[0,FLOOR,(nose+lip+rear)/2],DOWN,AHEAD,1.50,nose+lip-rear,rough=hurt('splitter'),tips=lip,extra=1,share=0.,open=float(not on['splitter']))
    if lip:put(SKIN,1,[0,FLOOR+.009,nose+lip/2],UP,AHEAD,1.50,lip,rough=hurt('splitter'),share=0.)         # the upper face of what stands out ahead of the nose; no hollow part behind it
    # Beside the wheels the gap opens into the wheel houses: 15 cm of height are free around the tyre (estimate).
    for z,l,house in ((1.38,.64,.15),(0,2.12,0.),(-1.28,.44,.15)):put(GROUND,5,[0,FLOOR,z],DOWN,AHEAD,1.64,l,rough=hurt('floor'),extra=1,share=house,open=float(not on['floor']))
    t=math.radians(v['diffuser_angle']);c,s=math.cos(t),math.sin(t);put(GROUND,6,[0,FLOOR+.30*s/c,-1.90],[0,-c,-s],[0,-s,c],1.38,.60/c,rough=hurt('diffuser'),extra=q('diffuser','fins',1),share=0.,open=float(not on['diffuser']))
    for i,(s,g) in enumerate(SIDES):
        if on['skirt.'+s]:put(SKIRT,9+i,[.902*g,v['skirt_gap.'+s]*1e-3+.023,0],[g,0,0],AHEAD,.046,2.04,.012,rough=hurt('skirt.'+s),extra=q('skirt.'+s,'ledge'))
    # ---------- wings ----------
    for i,(s,g) in enumerate(SIDES):
        for e,x,y,z in (('lower',.90,.300,1.945),('upper',.93,.420,1.885)):
            id=f'canard_{e}.{s}'
            if on[id]:t=math.radians(v[f'canard_angle_{e}.{s}']);put(FREE,2+i,[x*g,y,z],[0,math.cos(t),math.sin(t)],[0,-math.sin(t),math.cos(t)],.06*q(id,'size'),.20,.005,rough=hurt(id))
    posts=[s for s,_ in SIDES if on['wing_post.'+s]]
    if on['wing'] and posts:
        y,z=.955+v['wing_height']*1e-3,-2.15+v['wing_setback']*1e-3;lean=6*sum(hurt('wing_post.'+s) for s in 'lr')/2         # bent posts let the wing lean back
        t=math.radians(v['wing_angle']+1.17-lean);span,chord=q('wing','span'),q('wing','chord');plates=[(s,g,q('endplate.'+s,'height')*whole('endplate.'+s)*a.firm('endplate.'+s)) for s,g in SIDES if on['endplate.'+s]]
        put(FREE,7,[0,y,z],[0,math.cos(t),math.sin(t)],[0,-math.sin(t),math.cos(t)],span,chord,.022,q('wing','camber'),hurt('wing'),tips=sum(h for *_,h in plates)/2,flap=q('gurney','height')*whole('gurney') if on['gurney'] else 0.,flap_holder=9)
        for s,g,h in plates:
            if h>0:put(FREE,7,[span/2*g,y-.03,z],[g,0,0],AHEAD,h,.29,.006,rough=hurt('endplate.'+s))
        if on['gurney']:put(FREE,8,[0,y+.033,z-chord/2],AHEAD,UP,span-.08,q('gurney','height'))
        for s in posts:put(FREE,7,[.42 if s=='l' else -.42,y-.13,-1.98],[1,0,0],AHEAD,.30,.13,.012)
    if on['fin'] and q('fin','area'):put(FREE,12,[0,1.06,-1.24],[1,0,0],AHEAD,q('fin','area')/.95,.95,.018,rough=hurt('fin'))
    # ---------- what stands out ----------
    for s,g in SIDES:
        if on['mirror.'+s]:out.append(bluff(15,[.95*g,.86,.68],q('mirror.'+s,'frontal'),.35+.4*hurt('mirror.'+s),.18))
    wide=lambda c:q('arch.'+c,'area')*whole('arch.'+c)
    for k,(c,g) in enumerate((('fl',1),('fr',-1),('rl',1),('rr',-1))):
        z=AXLE if k<2 else -AXLE;hidden=1. if k<2 or not wide('f'+c[1]) else math.sqrt(shells.SHADOW)
        if wide(c):out.append(bluff(11 if k<2 else 12,[1.01*g,.45,z],wide(c),.25,.03,hidden))
        if tyres[k]:out.append(bluff(0,[HALF_TRACK[k//2]*g,.065,z+.30],tyres[k]*.13,.5,tyres[k],1. if k<2 else .7))       # 13 cm of it stand below the floor of the arch; behind, in the wake of the front one
    # A cracked trim, liner or lamp: 2 cm of torn edge stand out along .5 m at worst (estimate).
    for c in ('arch.fl','arch.fr','arch.rl','arch.rr','wheel_arch.lf','wheel_arch.rf','wheel_arch.lr','wheel_arch.rr','headlight.l','headlight.r','rear_lights','fin'):
        if on[c] and hurt(c):
            g=0 if c in('rear_lights','fin') else 1 if c[-2:] in('fl','rl','lf','lr','.l') else -1;front=c.endswith(('.fl','.fr','lf','rf')) or c[0]=='h'
            out.append(bluff(11 if front else 12,[.95*g,1.05 if c=='fin' else .50,1.93 if c[0]=='h' else AXLE if front else -1.24 if c=='fin' else -2.24 if g==0 else -AXLE],.01*hurt(c),1.,.5,.3 if c=='rear_lights' else 1.))
    # ---------- air that goes through: outlets and what they hold back are estimates ----------
    shut=1-v['radiator_tape']/100;core=q('radiator','area')*shut;vent=q('vents','outlet') if on['vents'] else .09
    if core>0:
        if on['vents']:out.append(duct(4,[0,.66,1.58],(0,.94,-.34),vent*.35,.3+.9/core**2))
        out.append(duct(0,[0,.20,.95],BACK,max(.004,.030-.3*vent),.3+.9/core**2))
    if on['front_clam'] and q('front_clam','slots'):out.append(duct(11,[0,.78,1.40],(0,.94,-.34),q('front_clam','slots')*.2,1.5))
    out.append(duct(0,[-.80,.30,-.70],BACK,.006,.5+1/max(.1,q('oil_cooler','area',1.))**2))
    for s,g in SIDES:out.append(duct(0,[.75*g,.42,-.95],BACK,.007,.5+1/max(.1,q('intercooler.'+s,'cool',1.))**2))
    for k,c in enumerate(('fl','fr','rl','rr')):
        flow=(q('brake_duct.'+c,'flow') if on['brake_duct.'+c] else 1.)*v['duct_shutter.'+c]/4
        if flow>0:out.append(duct(0,[HALF_TRACK[k//2]*(1 if k%2==0 else -1),.30,AXLE if k<2 else -AXLE],(1 if k%2==0 else -1,0,0),.0014*flow,.5))
    if on['roof'] and q('roof','scoop'):out+=[bluff(0,[0,1.16,-.15],shells.SCOOP['area'],.25,.36),duct(0,[0,1.0,-1.9],BACK,.012,1.)]
    if len(out)>80:raise ValueError('Too many pieces')
    return out
PARTS=[None,'splitter',('canard_lower.l','canard_upper.l'),('canard_lower.r','canard_upper.r'),'vents','floor','diffuser',('wing','wing_post.l','wing_post.r','endplate.l','endplate.r'),'gurney','skirt.l','skirt.r',
    ('front_clam','arch.fl','arch.fr'),('rear_clam','arch.rl','arch.rr','fin'),'door.l','door.r',('mirror.l','mirror.r')]      # what each of the 16 holds
