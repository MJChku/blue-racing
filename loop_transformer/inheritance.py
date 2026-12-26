"""Hand-set semantic memory. Resolve incomplete traits by masked recurrent attention."""
from functools import lru_cache
import re

import mlx.core as mx
import numpy as np
from PIL import ImageColor

# Each entry contains a parent and sparse overrides. Internal concepts start with @.
# Values for shape and movement use a common coordinate system across all families.
FACTS = {
    '@animal': (None, dict(scale=1., legs=78., length=1., bulk=1., neck=15.,
                           snout=26., ear='point', ear_size=1., tail='long',
                           pattern='plain', coat='bc784e', bib='fff0cc', mane=False,
                           antlers=False, gait='trot')),
    '@paw': ('@animal', dict(legs=62., neck=6., snout=14., bulk=.92)),
    '@feline': ('@paw', dict(ear='point', tail='curl', coat='ce8741', snout=8.)),
    'cat': ('@feline', dict(scale=.87)),
    'kitten': ('cat', dict(scale=.59, ear_size=1.18, length=.8)),
    'tabby': ('cat', dict(pattern='striped')),
    'tiger': ('@feline', dict(pattern='striped', coat='ee8432', ear='round', scale=1.28)),
    'leopard': ('@feline', dict(pattern='spotted', coat='e3ac54', ear='round', scale=1.19)),
    'lion': ('@feline', dict(ear='round', mane=True, scale=1.24, coat='d7913e')),
    'panther': ('@feline', dict(ear='round', coat='38354a', bib='6c6374', scale=1.19)),
    '@canine': ('@paw', dict(snout=36., neck=20., legs=79., tail='brush')),
    'dog': ('@canine', dict(ear='floppy', pattern='patches', coat='ce7840')),
    'puppy': ('dog', dict(scale=.68, length=.78, legs=53.)),
    'terrier': ('dog', dict(scale=.81, ear='point')),
    'dalmatian': ('dog', dict(pattern='spotted', coat='fff6e7')),
    'wolf': ('@canine', dict(coat='737d91', scale=1.17)),
    'fox': ('@canine', dict(coat='e85625', ear_size=1.35, legs=67., scale=.94)),
    'fennec': ('fox', dict(ear_size=1.85, coat='f6bb74', scale=.72)),
    'bear': ('@paw', dict(ear='round', bulk=1.30, snout=20., tail='puff', scale=1.3, coat='81543e')),
    'panda': ('bear', dict(coat='fff4df', pattern='masked')),
    'rabbit': ('@paw', dict(tail='puff', ear='tall', snout=5., scale=.74, length=.74,
                            legs=43., coat='ead5c5', gait='hop')),
    'hare': ('rabbit', dict(legs=63., coat='ac8062', scale=.91)),
    '@hoof': ('@animal', dict(neck=60., legs=110., snout=33., ear_size=.77, scale=1.16)),
    'horse': ('@hoof', dict(mane=True, coat='9f5038')),
    'pony': ('horse', dict(legs=85., scale=.91)),
    'zebra': ('horse', dict(pattern='striped', coat='fff4d9')),
    'deer': ('@hoof', dict(tail='puff', antlers=True, bulk=.82, coat='b97442')),
    'fawn': ('deer', dict(pattern='freckles', antlers=False, scale=.82)),
    'giraffe': ('@hoof', dict(neck=141., pattern='patches', coat='ecac40', scale=1.01)),
    'cow': ('@hoof', dict(neck=14., bulk=1.16, pattern='patches', coat='fff8df')),
}
ALIASES={'bunny':'rabbit','bunnies':'rabbit','kitty':'cat','kitties':'cat','wolves':'wolf',
         'foxes':'fox','kittens':'kitten','ponies':'pony','cattle':'cow'}
for _name in FACTS:
    if not _name.startswith('@'):
        ALIASES[_name]=_name
        if _name!='deer':
            ALIASES[_name+'s']=_name

TRAITS = tuple(FACTS['@animal'][1])
NAMES = tuple(FACTS)
PATTERNS = {'striped', 'plain', 'spotted', 'patches', 'masked', 'freckles'}
ACTIONS = {'walk':'walk walks walking strolls strolling trots trotting trot',
           'run':'run runs running sprints sprinting gallops galloping',
           'jump':'hops hop jumps jump jumping hopping bouncing leaps leaping',
           'stand':'stands standing stand stationary still waits waiting stops'}
ACTION = {w:k for k,v in ACTIONS.items() for w in v.split()}


@lru_cache(maxsize=1)
def bank():
    # Rows are concepts, columns are trait slots. A separate mask distinguishes
    # an explicit False or zero from a missing fact.
    n,d=len(NAMES),len(TRAITS)
    links=np.zeros((n,n),np.float32)
    fields=np.zeros((n,d),np.float32)
    for i,name in enumerate(NAMES):
        parent,values=FACTS[name]
        links[i,NAMES.index(parent or name)]=1
        for key in values:
            fields[i,TRAITS.index(key)]=1
    return mx.array(links),mx.array(fields)


def resolve(names,passes=6,overrides=None):
    """Each head follows one parent per pass until its own slot is filled."""
    if not names:
        return []
    links,known=bank()
    # One-hot queries over concepts. Every slot locks its nearest nonmissing fact.
    overrides=overrides or [{} for _ in names]
    indices=[[NAMES.index(donors.get(slot,name)) for slot in TRAITS]
             for name,donors in zip(names,overrides,strict=True)]
    state=mx.eye(len(NAMES))[mx.array(indices)]
    for _ in range(passes):
        hit=mx.sum(state*known.T,axis=-1,keepdims=True)
        next_row=mx.softmax(48*(state@links),axis=-1)
        state=mx.where(hit>.5,state,next_row)
    out=[]
    for ids in mx.argmax(state,-1).tolist():
        values,origins={},{}
        for slot,idx in zip(TRAITS,ids):
            origin=NAMES[idx]
            if slot in FACTS[origin][1]:
                values[slot]=FACTS[origin][1][slot]
                origins[slot]=origin
        out.append((values,origins))
    return out


def bind_animals(words,items,sources):
    """Bind local adjectives and motion to each occurrence, including repeats."""
    animals=[i for i in items if i.get('animal')]
    used=set()
    positions=sorted(set(it['word'] for it in items))
    roots=[sources[it['word']][0] for it in animals]
    overrides=[sources[it['word']][1] for it in animals]
    for item,(values,origins) in zip(animals,resolve(roots,overrides=overrides)):
        item['base'],item['borrowed']=sources[item['word']]
        i=item['word']
        prev=max((p for p in positions if p<i),default=-1)
        nxt=min((p for p in positions if p>i),default=len(words))
        start=max([prev]+[j for j in range(prev+1,i) if words[j] in ('and','with','beside','above','below','leftof','rightof')])+1
        for j in range(start,i):
            w=words[j]
            if w in PATTERNS:
                values['pattern']=w
                origins['pattern']='prompt'
            elif w in ImageColor.colormap or re.fullmatch('#[0-9a-f]{6}',w):
                values['coat']='%02x%02x%02x'%ImageColor.getrgb(w)
                origins['coat']='prompt'
            elif w in ('small','tiny','large','big'):
                values['scale']*=.68 if w in ('small','tiny') else 1.17
                origins['scale']='prompt'
            else:
                continue
            used.add(j)
        verb='walk'
        direction=1
        for j in range(start,nxt):
            w=words[j]
            if w in ACTION:
                verb=ACTION[w]
            elif w in ('left','right','leftward','rightward'):
                direction=-1 if w.startswith('left') else 1
            elif w not in ('towards','through','beside','across'):
                continue
            used.add(j)
        item.update(traits=values,source=origins,motion=verb,direction=direction)
    return used


# "With rabbit ears" copies only the ear channels, never the donor's whole body.
PARTS = {
    'ears':('ear','ear_size'), 'tail':('tail',), 'antlers':('antlers',),
    'mane':('mane',), 'coat':('coat','bib','pattern'), 'markings':('pattern',),
    'stripes':('pattern',), 'spots':('pattern',), 'legs':('legs',), 'neck':('neck',),
    'snout':('snout',), 'size':('scale',), 'gait':('gait',),
}


def read_types(prompt):
    """Extract local 'A name is a species with ...' declarations before parsing shapes."""
    local={}
    while True:
        match=re.match(r'^\s*(?:a |an )?([a-z]+)\s+(?:is|means)\s+(?:a |an )?([a-z]+)(?:\s+with\s+([^.;]+))?[.;]\s*',prompt,re.I)
        if not match or match[2].lower() not in ALIASES:
            break
        label=match[1].lower()
        if label in ALIASES or label in local:
            raise ValueError(f'Choose a new name instead of {label}.')
        donors={}
        if match[3]:
            for phrase in re.split(r'\s*(?:,|\band\b)\s*',match[3].lower()):
                parts=phrase.split()
                if len(parts)!=2 or parts[0] not in ALIASES or parts[1] not in PARTS:
                    raise ValueError(f'Use a known animal and trait instead of “{phrase}”, such as “rabbit ears”.')
                for slot in PARTS[parts[1]]:
                    donors[slot]=ALIASES[parts[0]]
        local[label]=(ALIASES[match[2].lower()],donors)
        prompt=prompt[match.end():]
    return prompt,local


def borrow(words, aliases):
    """Detect direct 'fox with rabbit ears' modifiers, ignoring ordinary companion nouns."""
    owned={}
    ignore=set()
    for i,name in enumerate(words):
        if name not in aliases or i in ignore:
            continue
        j=i+1
        while j+2<len(words) and words[j] in ('with','and'):
            donor=ALIASES.get(words[j+1])
            fields=PARTS.get(words[j+2])
            if not donor or not fields:
                break
            owned.setdefault(i,{}).update({k:donor for k in fields})
            ignore.update((j,j+1,j+2))
            j+=3
    return owned,ignore
