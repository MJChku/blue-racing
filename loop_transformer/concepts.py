"""Composable word bindings for the experimental implicit visual head."""
from inheritance import ALIASES, bind_animals, borrow, read_types
from quadruped import draw_animals
from timeline import actions, at_time
from definitions import definitions, draw, trajectory, MOTIONS
from layout import PLURAL, groups, instances, tokenize
from math import pi, sin, cos
import numpy as np
from PIL import ImageColor

from implicit import Field, color, mix, kernel, evaluate
from figure import figure, travel, footprints

VOCAB = {
    'place': {'beach':'beach beaches shore shoreline shores coast seaside seashore sand sandy',
              'lake':'lake water lakes ocean sea river lakeside',
              'hills':'field fields hills meadow grass park forest valley countryside',
              'desert':'dunes desert deserts dune',
              'peaks':'mountains mountain snowy alps snow peaks'},
    'hour': {'sunset':'evening sunset dusk golden', 'day':'day sunny daylight noon midday',
             'night':'night moon nighttime midnight stars moonlight', 'dawn':'morning sunrise dawn'},
    'verb': {'walk':'walk walks walking strolling strolls stroll',
             'stand':'still standing stands stand waiting stop stops pause pauses', 'run':'run runs running jogging',
             'wave':'waving waves wave'},
    'heading': {'left':'left leftward west', 'right':'right rightward east'},
    'actor':{'woman':'lady woman girl female traveler traveller person',
             'man':'man guy male boy gentleman', 'boat':'boat sailboat yacht ship',
             'bird':'bird birds seabird seagull seagulls gull gulls flock',
             'palm':'palms palm', 'pine':'pines pine trees tree'},
    'clothes':{'hat':'hat sunhat straw', 'pants':'trousers pants jeans', 'dress':'dress gown skirt'},
}
# Zenith, horizon, distant and near colors, and sun
SKY = {
    'sunset':('554993','ffa16b','826699','ffbe7a','fff3bd'),
    'day':('1779c2','b9f0f6','068da8','f9db9a','fffbe0'),
    'night':('141933','7168ad','363864','9983a1','fde9d0'),
    'dawn':('8275be','ffbfad','90759b','ffcea4','fff8d6'),
}
WORDS = {w:(group,k) for group, opts in VOCAB.items() for k,words in opts.items() for w in words.split()}
FILLER=set('a an the my then some and in with over her his their of on near by at to along from is are across wearing i want please show me generate make video animated animation cartoon cinematic'.split())


def interpret(prompt):
    prompt,local=read_types(prompt)
    if any(k in WORDS or k in FILLER for k in local):
        raise ValueError("Use a new name for your animal.")
    scene,lexicon=definitions(prompt,WORDS)
    words=tokenize(scene)
    aliases={form:name for name in lexicon for form in [name,name+'s']}
    animal_names={**ALIASES,**{w:k for k in local for w in (k,k+'s')}}
    owned,skip=borrow(words,animal_names)
    grouped={k:[] for k in VOCAB}
    animal_words={}
    colors=[]
    unknown=[]
    for i,word in enumerate(words):
        if i in skip:
            continue
        if word in aliases:
            grouped['actor'].append((i,aliases[word]))
            continue
        if word in animal_names:
            label=animal_names[word]
            root,donors=local.get(label,(label,{}))
            animal_words[i]=root,{**donors,**owned.get(i,{})}
            grouped['actor'].append((i,label))
            continue
        if lexicon and word in MOTIONS:
            continue
        word=PLURAL.get(word,word)
        if word in WORDS:
            g,k=WORDS[word]
            # Distinguish a palm tree from an additional generic tree.
            if word in ('tree','trees') and i and words[i-1] in ('palm','pine'):
                continue
            grouped[g].append((i,k))
        elif word in ImageColor.colormap or word.startswith('#'):
            colors.append((i,'%.2x%.2x%.2x'%ImageColor.getrgb(word)))
        elif word not in FILLER and word not in ('hair','blonde','blond','brunette'):
            unknown.append((i,word))
    def nearest(group, i, default):
        return min(grouped[group],key=lambda pair: abs(pair[0]-i),default=(0,default))[1]
    nodes,edges,used=groups(words,grouped['actor'])
    items=instances(nodes,edges)
    for it in items:
        if it['word'] in animal_words:
            it['animal']=True
    used.update(bind_animals(words,items,animal_words))
    unknown=[word for i,word in unknown if i not in used]
    colors=[(i,c) for i,c in colors if i not in used]
    for item in items:
        if item['kind'] in lexicon:
            i=item['word']
            end=min((j for j,_ in grouped['actor'] if j>i),default=len(words))
            item['trajectory']=trajectory(words,i,end)
    if sum(len(lexicon.get(it['kind'],[])) for it in items)>384:
        raise ValueError("The expanded scene is too complex. Use fewer repeats.")
    people=[(it['word'],it['kind']) for it in items if it['kind'] in ('woman','man')]
    props=[it['kind'] for it in items if it['kind'] not in ('woman','man')]
    actors=[]
    for i,kind in people:
        # Each color modifies the nearest garment, hair token, or person.
        clothing=nearest('clothes',i,'pants' if kind=='man' else 'dress')
        costume='ffefca' if kind=='woman' else '28736e'
        hair='442039'
        for j,col in colors:
            target=min(range(len(words)),key=lambda k:
                (abs(j-k) if words[k] in ('hair','dress','shirt','gown','pants','skirt','woman','girl','man') else 10000,
                 k<j))
            if min(people,key=lambda p:abs(target-p[0]))[0]!=i:
                continue
            if words[target]=='hair': hair=col
            else: costume=col
        if 'blond' in words or 'blonde' in words: hair='d99149'
        actors.append(dict(kind=kind, clothing=costume, hair=hair, hat=('hat' in [c[1] for c in grouped['clothes']]
                    or (kind=='woman' and not grouped['clothes'])), trousers=clothing=='pants',
                    heading=nearest('heading',i,'right'),verb=nearest('verb',i,'walk' if len(people)==1 else 'stand')))
        seq=actions(words,i,[j for j,_ in people],grouped['verb'],actors[-1]['verb'])
        actors[-1]['verb']=seq[0]
        if len(seq)>1:
            actors[-1]['sequence']=seq
    if not actors and not props and not grouped['place']:
        raise ValueError('No grounded subject or place. Use --vocab to inspect the current visual vocabulary.')
    return dict(place=nearest('place',len(words),'lake' if 'boat' in props else 'hills'),
                hour=nearest('hour',len(words),'sunset'),actors=actors,props=props,items=items,definitions=lexicon,unmapped=unknown)


def vessel(f,x,y,s,t):
    b=y+3*sin(t*1.9)
    f.profile(x,b,[(s*u,s*v,s*w) for u,v,w in [(-48,0,0),(-34,1,9),(28,1,10),(49,0,0)]],'402c50')
    f.stroke((x,b),(x,b-82*s),1.3*s,'4b2d49')
    f.vertical(x,b,[(-77*s,3*s,3*s),(-8*s,3*s,40*s)],'ffcc93',end='fff4df')
    f.vertical(x,b,[(-65*s,-4*s,-4*s),(-9*s,-36*s,-4*s)],'fb8c67',end='ffd39f')
    for i in range(6):
        f.oval(x+5*sin(i+t*2),b+17+i*5,31*s-i*2*s,1.5,'643556',opacity=.34)


def tree(f,x,y,scale,t,palm):
    c='29233d'
    direction=1 if x<640 else -1
    if not palm:
        f.stroke((x,y),(x,y-185*scale),5*scale,c)
        for i in range(5):
            w,h=(46-6*i)*scale, y-(30*i+20)*scale
            f.vertical(x,h,[(-78*scale,0,0),(0,-w,w),(8*scale,-.4*w,.4*w)],c)
        return
    dx=direction*63*scale
    f.vertical(x,y,[(-411*scale,dx-8*scale,dx+8*scale),(-263*scale,-8*scale,16*scale),
                   (-136*scale,-25*scale,3*scale),(0,-22*scale,24*scale)],c)
    for i in range(11):
        theta=-165+i*17+sin(t*1.6+i)*2
        length=(145+48*sin(i*7.4))*scale
        f.profile(x+dx,y-409*scale,[(u*length,l*scale,r*scale) for u,l,r in
            [(0,0,1),(.18,-13,3),(.36,-14,11),(.5,-7,18),(.68,9,30),(.81,27,40),(1,69,70)]],c,theta)


class ConceptHead:
    def __init__(self, prompt, seed, seconds=6):
        self.seconds=seconds
        self.plan=interpret(prompt)
        self.net=kernel()
        self.seed=seed
        self.rng=np.random.default_rng(seed)
        self.clouds=self.rng.uniform([0,60,60],[1280,268,211],(9,3))
        self.stars=self.rng.uniform([0,0,.55],[1280,310,1.8],(95,3))

    def frame(self,t,latent,width,height):
        f=Field()
        p=self.plan
        place=p['place']
        sky=list(SKY[p['hour']])
        if place=='hills': sky[2:4]=['83a386','254b50']
        if place=='peaks': sky[2:4]=['ada9ce','fef7f2']
        if place=='desert': sky[2:4]=['cb7052','ffc680']
        if place=='lake': sky[3]='25547c'
        wet=place in ('beach','lake')
        horizon=330.
        sun=(906,247)
        shore=483. if place=='beach' else 1100.
        if place=='lake' and (p['actors'] or any(it.get('animal') for it in p['items'])):
            shore=517.
            sky[3]='91a480'
        ctrl=[t,horizon,float(wet),1.,*[q for c in sky for q in color(c)],*sun,shore,self.seed]
        if p['hour']=='night':
            for x,y,r in self.stars:
                f.oval(x,y,r,r,'fff4d1',opacity=.58+.35*sin(x+t*2))
        else:
            for i,(x,y,w) in enumerate(self.clouds):
                u=(x+6*t+240)%1760-240
                f.oval(u,y,w,.038*w,'fff2cd',opacity=.31)
                f.oval(u-w*.16,y-.039*w,.55*w,.071*w,'ffe4c7',opacity=.34)
                f.oval(u+w*.38,y+.085*w,.71*w,.014*w,'fff6de',opacity=.4)
        # Terrain uses the same local basis as the bodies and clothing.
        for j in range(3):
            v=61 if place=='peaks' else 32 if not wet else 16
            rows=[]
            for i in range(66):
                z=i*20
                dy=v*(.94*sin(z*.008+j*1.9)+.30*cos(z*.021-j)+.07*sin(z*.1+j))
                base=horizon+(j-2)*v
                ridge=base+dy if not wet else min(horizon,base+dy+24-62*abs(z/640-1)**3)
                rows.append((z,min(horizon+1,ridge),horizon+1))
            f.profile(0,0,rows,mix(sky[1],'533563',.24+.135*j))
        if not wet:
            for j in range(3):
                f.profile(0,0,[(i*40,345+125*j+39*cos(i*.22+j*5),725) for i in range(34)],
                          mix(sky[2],sky[3],.3*j),opacity=.79)
        if 'boat' in p['props']:
            n_boats=p['props'].count('boat')
            for i,it in enumerate(z for z in p['items'] if z['kind']=='boat'):
                x,y=1280*(i+1)/(n_boats+1),386
                if 'center' in it:
                    x,y=1280*it['center'][0],720*it['center'][1]+36
                vessel(f,x-45*sin(t*.32),y,min(.95,9/n_boats),t)
        if 'bird' in p['props']:
            for i,it in enumerate(z for z in p['items'] if z['kind']=='bird'):
                x=640+(i-(p['props'].count('bird')-1)*.5)*min(59,1090/p['props'].count('bird'))+72*sin(.41*t)
                y=124+31*sin(i+.7*t)+i*4
                if 'center' in it:
                    x=1280*it['center'][0]+21*sin(.45*t)
                    y=720*it['center'][1]+11*sin(i+.7*t)
                for a in (-1,1):
                    tip=8*sin(t*5.7+i)
                    f.stroke((x,y),(x+a*8,y-5+tip*.5),1.7,'44304e',1.)
                    f.stroke((x+a*8,y-5+tip*.5),(x+a*16,y-4+tip),1.,'44304e',0)
        for kind in ('pine','palm'):
            n_trees=p['props'].count(kind)
            for i,it in enumerate(z for z in p['items'] if z['kind']==kind):
                x=76+(i//2)*min(133,1050/n_trees)
                if i%2: x=1280-x
                y=605 if kind=='palm' else 460+17*(i%5)
                s=min(1.2 if kind=='palm' else .8+.13*(i%3),6/n_trees)
                if 'center' in it:
                    s=it['scale']
                    x=1280*it['center'][0]
                    y=720*it['center'][1]+s*(200 if kind=='palm' else 100)
                tree(f,x,y,s,t,kind=='palm')
        draw(f,p["items"],p["definitions"],t,self.seconds,place)
        draw_animals(f,p['items'],t,self.seconds)
        tracking=0.
        people=[it for it in p["items"] if it["kind"] in ("woman","man")]
        for j,a in enumerate(p['actors']):
            n=len(p['actors'])
            scale=1.04 if n==1 else min(.93,3.4/n)
            direction=-1 if a['heading']=='left' else 1
            x=1280*(j+1)/(n+1)-80*direction if n==1 else 1280*(j+1)/(n+1)
            seq=a.get('sequence',[a['verb']])
            pose=at_time(seq,self.seconds,t,lambda action:travel(1.,action,scale))
            distance=pose.distance
            # Track the subject laterally to keep it in frame.
            offset=direction*min(260,445/n)*np.tanh(distance/800.)
            x+=offset
            foot=641
            if 'center' in people[j]:
                anchor=people[j]['center']
                scale=people[j]['scale']
                x=1280*anchor[0]+offset*.17
                foot=720*anchor[1]+210*scale
            if j==0:
                tracking=direction*distance-offset
            if place in ('beach','desert'):
                footprints(f,x,foot,scale,direction,t,pose.source)
            figure(f,x,foot,scale,direction,t,pose.source,a['clothing'],a['hair'],a['hat'],a['trousers'],
                   target=pose.target,blend=pose.blend)
        ctrl.append(tracking)
        return evaluate(self.net,f,ctrl,latent,width,height)
