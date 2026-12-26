"""Bind new names to visual descriptions in the current prompt only.

Grammar: "A name is a [color] part [relation another part ...]."
Definitions may reuse earlier names, but cannot recurse or import external data.
"""
from math import cos, pi, sin
import re

from PIL import ImageColor

from layout import RELATIONS, tokenize
from spatial import centers

SHAPES = {'circle','oval','square','rectangle','triangle','trapezoid','diamond',
          'star','bar','ring','semicircle','heart','crescent'}
PREFIX = {'a','an','the','one'}
SIZES = {'tiny':.34,'small':.6,'large':1.3,'big':1.3,'wide':1.5}
MOTIONS = {'ground','drift','drifts','drifting','move','moving','moves','float','floating',
           'floats','rise','rises','rising','fall','falls','falling','up','down',
           'upward','downward','spin','spins','spinning','bounce','bounces','bouncing',
           'glide','glides','gliding','sail','sails','sailing','slowly','quickly'}
PATTERN = re.compile(r'^\s*(?:(?:a|an|the)\s+)?([a-z]+)\s+(?:is|means)\s+(.+?)\s*$',re.I)
CODES = {name:value.lstrip('#') for name,value in ImageColor.colormap.items()}


def part(words, lexicon):
    names = [w for w in words if w not in PREFIX]
    if not names:
        raise ValueError('Expected a shape or a previously defined name.')
    shape = names.pop()
    if shape not in lexicon and shape not in SHAPES:
        raise ValueError(f'Unknown part “{shape}”. Describe it with shapes first.')
    scale = 1.
    inverted = False
    paint = None
    for w in names:
        if w in CODES or w.startswith('#'):
            paint = CODES.get(w,w.lstrip('#'))
        elif w == 'inverted':
            inverted = True
        elif w in SIZES:
            scale = SIZES[w]
        else:
            raise ValueError(f'Unknown modifier “{w}” in definition.')
    if shape in SHAPES:
        return [dict(shape=shape,color=paint or 'f8e8b6',x=0.,y=0.,scale=scale,inverted=inverted)]
    shift = -scale if inverted else scale
    return [dict(p,color=paint or p['color'],x=shift*p['x'],y=shift*p['y'],
                 inverted=p['inverted']!=inverted,scale=scale*p['scale']) for p in lexicon[shape]]


def extents(cluster,axis):
    # Tight horizontal and vertical bounds keep nested parts in contact.
    def bounds(p):
        size = p['scale']
        if axis==0:
            return p['x']-size, p['x']+size
        low,high={'rectangle':(-.6,.6),'bar':(-.2,.2),'oval':(-.58,.58),
                  'trapezoid':(-1.,0.)}.get(p['shape'],(-1.,1.))
        if p['inverted']:
            low,high=-high,-low
        return p['y']+size*low,p['y']+size*high
    intervals=[bounds(p) for p in cluster]
    return min(lo for lo,_ in intervals),max(hi for _,hi in intervals)


def compile_parts(description, lexicon):
    """Pack parts using the same recurrent ordering module as scene objects."""
    clauses=[[]]
    relations=[]
    for w in tokenize(description):
        if w in RELATIONS or w=='inside':
            relations.append(w)
            clauses.append([])
        else:
            clauses[-1].append(w)
    if len(clauses)>16:
        raise ValueError('Use up to 16 terms per definition.')
    clusters = [part(clauses[0],lexicon)]
    edges=[]
    for rel,clause in zip(relations,clauses[1:]):
        new=part(clause,lexicon)
        if rel=='inside':
            inner=clusters.pop()
            clusters.append(new+[dict(p,x=p['x']*.52,y=p['y']*.52,scale=p['scale']*.52) for p in inner])
        else:
            idx=len(clusters)
            edges.append((idx-1,idx,RELATIONS[rel]))
            clusters.append(new)
    if sum(map(len,clusters))>64:
        raise ValueError('Use up to 64 primitive parts in one definition.')
    if len(clusters)==1:
        return clusters[0]
    sites=centers(clusters,edges)
    # Pack ranks by actual extent, so e.g. two wheels meet a bar above them.
    offsets=[]
    for axis in range(2):
        groups={}
        for i,cluster in enumerate(clusters):
            groups.setdefault(round(sites[i][axis],5),[]).append(i)
        offset={}
        cursor=0.
        for rank,indices in sorted(groups.items()):
            spans=[extents(clusters[i],axis) for i in indices]
            origin=cursor-min(lo for lo,_ in spans)
            for i in indices:
                offset[i]=origin
            cursor=origin+max(hi for _,hi in spans)
        offsets.append(({i:v-cursor/2 for i,v in offset.items()},cursor))
    radius=max(length for _,length in offsets)*.5
    return [dict(p,x=(offsets[0][0][i]+p['x'])/radius,
                 y=(offsets[1][0][i]+p['y'])/radius,scale=p['scale']/radius)
            for i,cluster in enumerate(clusters) for p in cluster]


def definitions(text, reserved):
    """Return scene text and a local table of fully expanded parts."""
    statements=[s.strip() for s in re.split(r'[.;\n]+',text.lower()) if s.strip()]
    lexicon={}
    while len(statements)>1:
        match=PATTERN.fullmatch(statements[0])
        if not match:
            break
        name,rhs=match.groups()
        if name in (set(reserved)|SHAPES|MOTIONS|set(CODES)|set(RELATIONS)|PREFIX|set(SIZES)|set(lexicon)):
            raise ValueError(f'“{name}” is already defined. Pick a distinct name.')
        lexicon[name]=compile_parts(rhs,lexicon)
        statements.pop(0)
    return ' '.join(statements),lexicon


def trajectory(words, position, end):
    local=words[position+1:end]
    # A velocity is attached to the noun it follows, independent of its shape.
    speed=2. if 'quickly' in local else .5 if 'slowly' in local else 1.
    x=int('right' in local)-int('left' in local)
    y=int(bool(set(local) & {'down','downward','fall','falls','falling'}))
    y-=int(bool(set(local) & {'up','upward','rise','rises','rising'}))
    return dict(dx=x,dy=y,speed=speed,ground='ground' in local,spin=any(s.startswith('spin') for s in local),
                bounce=any(s.startswith('bounc') for s in local))


def primitive(f,p,x,y,r,angle):
    """Local basis for user-defined objects. No object-specific branches."""
    if p["inverted"]:
        angle += 180
    c,shape=p['color'],p['shape']
    if shape in {'circle','oval'}:
        f.oval(x,y,r,r*(.58 if shape=='oval' else 1.),c,angle)
    elif shape in ('star','heart','ring','crescent','semicircle'):
        if shape=='star':
            for i in range(5):
                f.vertical(x,y,[(-r,0.,0.),(-.26*r,-.4*r,.4*r),(.28*r,-.25*r,.25*r)],c,angle+72*i)
        elif shape=='heart':
            for a in (-1,1):
                theta=angle*pi/180.
                f.oval(x+r*(.42*a*cos(theta)+.32*sin(theta)),
                       y+r*(.42*a*sin(theta)-.32*cos(theta)),.57*r,.57*r,c)
            f.vertical(x,y,[(-.14*r,-.96*r,.96*r),(r,0,0)],c,angle)
        else:
            # Split into strips so the inside of a ring stays transparent.
            for i in range(40):
                a=2*pi*i/40
                if shape=='semicircle' and i<20:
                    continue
                inner={'ring':.68,'crescent':.4+.57*(1+cos(a))*.5,'semicircle':0.}[shape]
                f.vertical(x,y,[(inner*r,-.083*r*inner,.083*r*inner),
                                (r,-.083*r,.083*r)],c,angle+90+9*i)
    else:
        profile={
            'triangle':[(-1,0,0),(1,-1,1)],
            'trapezoid':[(-1,-1,1),(0,-.63,.63)],
            'diamond':[(-1,0,0),(0,-.86,.86),(1,0,0)],
            'rectangle':[(-.6,-1,1),(.6,-1,1)],
            'square':[(-1,-1,1),(1,-1,1)],
            'bar':[(-.2,-1,1),(.2,-1,1)],
        }[shape]
        f.vertical(x,y,[(r*u,r*l,r*h) for u,l,h in profile],c,angle)


def draw(f, items, lexicon, t, duration, place):
    custom=[it for it in items if it['kind'] in lexicon]
    for j,it in enumerate(custom):
        m=it['trajectory']
        u=t*m['speed']
        x=1280*(j+1)/(len(custom)+1)
        y=392 if place in ('lake','beach') else 320
        if 'center' in it:
            x,y=it['center'][0]*1280,it['center'][1]*720
        r=min(118.,480/len(custom))*min(1.,it.get('scale',1.)*1.6)
        if m['ground']:
            y=622-r*extents(lexicon[it['kind']],1)[1]
        # Bounded travel retains the full object over the requested duration.
        phase=2*min(1.,u/duration)-1
        x+=m['dx']*min(max(0.,min(x,1280-x)-r),225.)*phase
        y+=m['dy']*min(max(0.,min(y,720-y)-r),170.)*phase
        y+=(-66*abs(sin(3*u)) if m['bounce'] else 0 if m['ground'] else 4*sin(1.5*u+j))
        if m['ground']:
            f.oval(x,624,r*.92,8.,'242034',opacity=.19)
        angle=90*u if m['spin'] else 0.
        a=angle*pi/180.
        for part in lexicon[it['kind']]:
            px=x+r*(part['x']*cos(a)-part['y']*sin(a))
            py=y+r*(part['x']*sin(a)+part['y']*cos(a))
            primitive(f,part,px,py,r*part['scale'],angle)
