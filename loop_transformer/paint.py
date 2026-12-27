"""The paint of a car: colours, finish, pattern, start number and team name. Stored with the car, checked here, drawn by race/shell.js.

Paint changes the looks and the mass, nothing else. Everything here is shown to other players.
"""
import re
KEYS=('base','second','finish','pattern','number','name','rims','calipers')
COLOURS=('base','second','rims','calipers')
# Dry films, thickness m times density kg/m3 (film builds from refinishing data sheets; densities of dry primer about 1500, base coat
# 1300, clear coat 1150 and cast vinyl with its glue 1350). Bare panels need the surfacer to hide the weave.
SURFACER,CLEAR,VINYL=100e-6*1500,60e-6*1150,80e-6*1350
FINISHES=dict(
 gloss=('Gloss','One solid colour under clear coat',SURFACER+35e-6*1300+CLEAR),
 metallic=('Metallic','Metal flakes in the base coat. The car is delivered with it',SURFACER+20e-6*1300+CLEAR),
 pearl=('Pearl','A mid-coat that shifts the colour towards the second one at a flat angle',SURFACER+45e-6*1300+CLEAR),
 satin=('Satin','Silk clear coat',SURFACER+20e-6*1300+45e-6*1150),
 matt=('Matt','No shine at all',SURFACER+20e-6*1300+40e-6*1150),
 vinyl=('Vinyl wrap','Coloured film on lacquered panels, lighter than paint',30e-6*1150+VINYL),
 carbon=('Bare carbon','Clear lacquer only. The base colour is left off',CLEAR))
# Share of the painted area that a second layer covers, and the layer's kg/m2.
PATTERNS=dict(plain=('Plain','One colour',0.,0.),stripes=('Twin stripes','Two stripes over the middle, nose to tail',.12,VINYL),offset=('Single stripe','One wide stripe left of the middle',.09,VINYL),
 split=('Two halves','The second colour behind a slanted edge in the doors',.45,20e-6*1300),fade=('Fade','From the first colour at the nose to the second at the tail',.60,20e-6*1300),flash=('Side flash','A wedge along the flanks',.10,VINYL))
# Painted area of each part, m2, measured on the car model (tools/measure_shells.mjs).
AREA={'front_clam':2.62,'rear_clam':2.77,'door.l':.93,'door.r':.93,'tub':.76,'mirror.l':.03,'mirror.r':.03}
SIGNS=dict(number=.15,name=.14)            # m2 of vinyl on both sides, and for the name on the tail as well
LONGEST=16
LETTERS="letters A to Z, digits, spaces and - . & ' ! +"
WORD=re.compile(r"[A-Za-z0-9][A-Za-z0-9 .&'!+-]*")
def listed(words):words=list(words);return ', '.join(words[:-1])+' or '+words[-1]
def check(key,v):
    """The value as it is stored, or None to go back to the standard. Raises ValueError with what is allowed."""
    if v is None or v=='':return None
    if key in COLOURS:
        if isinstance(v,str) and re.fullmatch(r'#[0-9a-fA-F]{6}',v):return v.lower()
        raise ValueError(f'{key} must be a colour written as # and six hexadecimal digits, such as #1f5fe0')
    if key=='finish':
        if isinstance(v,str) and v in FINISHES:return v
        raise ValueError(f'finish must be {listed(FINISHES)}')
    if key=='pattern':
        if isinstance(v,str) and v in PATTERNS:return None if v=='plain' else v
        raise ValueError(f'pattern must be {listed(PATTERNS)}')
    if key=='number':
        if type(v) is str and re.fullmatch(r'[0-9]{1,3}',v):v=int(v)
        if type(v) is int and 0<=v<=999:return v
        raise ValueError('number must be a whole number from 0 to 999')
    if key=='name':
        v=' '.join(v.split()) if isinstance(v,str) else 0
        if v=='':return None
        if v and len(v)<=LONGEST and WORD.fullmatch(v):return v
        raise ValueError(f'name may have up to {LONGEST} characters and must start with a letter or a digit. Allowed are {LETTERS}')
    raise ValueError(f'Paint has no {key}. You can set {listed(KEYS)}')
def clean(d):
    """The valid entries of a saved paint job."""
    out={}
    for k in KEYS:
        try:v=check(k,d.get(k)) if isinstance(d,dict) else None
        except ValueError:continue
        if v is not None:out[k]=v
    return out
def layers(paint):
    """kg/m2 of the films on a painted panel."""
    share,film=PATTERNS[paint.get('pattern','plain')][2:];return FINISHES[paint.get('finish','metallic')][2]+share*film
def mass(paint,fitted=lambda i:True):
    """kg of paint and signs on the panels that are fitted."""
    return sum(a for i,a in AREA.items() if fitted(i))*layers(paint)+sum(VINYL*a for k,a in SIGNS.items() if k in paint)
def extra(i,paint):
    """kg that part i weighs more than in the catalogue, whose masses include the metallic paint of delivery."""
    return AREA[i]*(layers(paint)-FINISHES['metallic'][2])+(sum(VINYL*a for k,a in SIGNS.items() if k in paint)/2 if i in('door.l','door.r') else 0.) if paint and i in AREA else 0.
def options():
    """What an owner can choose, for the garage page and for agents."""
    return dict(keys=list(KEYS),longest=LONGEST,letters=LETTERS,finishes=[dict(id=i,name=n,note=t,mass=round(mass(dict(finish=i)),2)) for i,(n,t,_) in FINISHES.items()],
                patterns=[dict(id=i,name=p[0],note=p[1]) for i,p in PATTERNS.items()])
