"""Two solo laps with other cars than the standard one: the two fast builds that come with the engine, and random valid ones from the garage.
Shows whether the driver recognises from its own trials what a build can do. Reports lap times, departures, hits and the hottest disc.
`--luck` changes the driver's form, so that the misjudged bends lie elsewhere.
Usage: mechanic.py [name|recipe.json|n ...] [--mode Push,Balanced] [--laps 2] [--luck 1] [--trace]. A number n is the random build with that seed. Without names it runs all twelve, in about three minutes."""
import json,random,sys,tempfile
from multiprocessing import Pool
from pathlib import Path
GAME=Path(__file__).resolve().parents[1]/'loop_transformer';sys.path.insert(0,str(GAME))
from arena import Room,Journal,LINE,HEAD,ARC,index,secret
from assembly import Assembly,PARTS,VARIANT,ADJUST,clip
from circuit import LENGTH,section
SHOP=('tyre rim spring damper bump_stop arb_front arb_rear disc caliper pad brake_duct wing gurney endplate splitter diffuser canard turbo intercooler map piston plenum header exhaust '
      'gear crown_wheel diff diff_plates battery tub rack fuel_tank ballast_nose ballast_tail radiator oil_cooler').split()
TUNE=dict(splitter_reach=1,canard_angle_lower=1,canard_angle_upper=1,diffuser_angle=.6,wing_angle=1,fuel=.3,perch=.25,bump_slow=.6,bump_fast=.6,rebound_slow=.6,rebound_fast=.6,pressure=.3,blanket=.4,arb_blade=1,
          balance_bar=.6,map_boost=1,length_tie=.05,length_upper_front=.25,diff_preload=.7,duct_shutter=.5)       # share of its range around the default that a mechanic would use
def recipe(seed):
    """A valid car that somebody could have built: the same on both sides, with every third choice changed."""
    r=random.Random(f'build {seed}')
    for _ in range(50):
        variants,adjusters={},{};kinds={}
        for i,x in VARIANT:kinds.setdefault(i,[]).append(x)
        def group(i):
            a,_,c=i.partition('.');side=c.rstrip('0123456789');return a.removesuffix('_inner').removesuffix('_outer'),{'fl':'f','fr':'f','rl':'r','rr':'r'}.get(side,'')
        picks={}
        for i,x in sorted(kinds.items()):
            g=group(i);x=[v for v in x if v!='wet']
            if g[0] not in SHOP or len(x)<2:continue
            if g not in picks:picks[g]=r.choice(x) if r.random()<.35 else None
            if picks[g] in x:variants[i]=picks[g]
        for i,a in sorted(ADJUST.items()):
            g=group(i)
            if g[0] not in TUNE:continue
            if g not in picks:picks[g]=r.uniform(-1,1) if r.random()<.5 else 0
            span=TUNE[g[0]]*(a['max']-a['min'])/2;v=clip(a['default']+picks[g]*span,a['min'],a['max']);v=a['default']+round((v-a['default'])/a['step'])*a['step']
            if picks[g]:adjusters[i]=round(clip(v,a['min'],a['max']),6)
        order=dict(variants=variants,adjusters=adjusters)
        try:
            a=build(order)
            if a.inspect()['ready']:return order
        except ValueError:pass
    raise ValueError('No valid build')
def build(order):
    a=Assembly()
    if order:a.act(dict(op='service',scope=[],**order))
    return a
def load(name):
    if name=='standard':return {}
    if name in('track','qualifying'):return json.loads((GAME/'engine'/f'{name}_setup.json').read_text())
    return recipe(int(name)) if name.isdigit() else json.loads(Path(name).read_text())
def mix(room,names=('standard','track','qualifying')):
    """Give the field of a started room different cars, in turn along the grid, and put it back on the grid."""
    for i,c in enumerate(room.cars):c.assembly=build(load(names[(i+int(room.seed or 0))%len(names)]))
    if room.weather:room.weather.shoe(room.cars)
    for c in room.cars:luck=c.luck;c.build();c.study();c.driver.seed=luck;c.driver.talent=c.talent;room.place(c)
def run(case):
    name,mode,laps,trace,luck=case;random.seed(5)
    with tempfile.TemporaryDirectory() as tmp:room=Room(True,Journal(Path(tmp)/'r.db'),'Dry');a=room.join('t',secret(),False,assembly=build(load(name)))
    room.log=lambda *_:None;a.mode=mode;a.study();a.driver.seed=luck;room.laps=laps+1;room.run='racing';times=[];events=[];seen=[];disc=0.;last=room.t;s0=a.s
    while len(times)<laps and not a.wrecked and a.finish is None and room.t<1400:
        room.step();disc=max(disc,max(a.many('disc_temp')));i=index(a.s)
        if trace:seen.append(f't{room.t:.1f} s{a.s:.0f} y{a.y:+.1f} l{LINE[i]:+.1f} v{a.v*3.6:.0f}/{a.driver.limit(mode)[i]*3.6:.0f} b{a.beta:+.2f} g{a.gas:.1f} b{a.brake:.2f} st{a.one("steering"):+.2f} f{(a.angles[0]+a.angles[1])/2:+.2f} r{(a.angles[2]+a.angles[3])/2:+.2f} slip{[round(x,2) for x in a.slips]} load{[round(x/1000,1) for x in a.loads]} T{[round(x) for x in a.temps]} ay{a.ay:+.1f} feel{a.driver.feel:.2f}')
        for e in a.events:
            if e.startswith(('Off','Hit','Heavy','Lost','Car f')):
                events.append(f'{a.s%LENGTH:.0f} m {e}')
                if trace and e.startswith(('Off','Hit')):events.append('\n    '+'\n    '.join(seen[-240::10])+'\n   ')
        a.events.clear()
        if a.s-s0>=(len(times)+1)*LENGTH:times.append(round(room.t-last,1));last=room.t
    s=a.driver.skill;lat=' '.join(f'{x/9.81:.2f}' for _,x in s.lat)
    return name,mode,times,len(times)==laps,events,f'learned grip {lat} g, brakes {s.stop[-1][1]/9.81:.2f} g, disc {disc:.0f} C, tyres {max(a.temps):.0f} C'
if __name__=='__main__':
    args=sys.argv[1:];trace='--trace' in args;args=[x for x in args if x!='--trace'];opt=lambda k,d:(args.pop(args.index(k)+1),args.remove(k))[0] if k in args else d
    modes=opt('--mode','Push,Balanced').split(',');laps=int(opt('--laps','2'));luck=float(opt('--luck','1'));names=args or ['track','qualifying',*map(str,range(1,11))];lost=0
    with Pool(18) as p:
        for name,mode,times,ok,events,about in p.imap(run,[(n,m,laps,trace,luck) for n in names for m in modes],chunksize=1):
            lost+=not ok;print(f"{name:10} {mode:8} {'finished' if ok else 'LOST    '} {times} {about} | {len([e for e in events if ' Off' in e])} off, {len([e for e in events if ' Hit' in e])} hits: {'; '.join(events[:200 if trace else 6])}",flush=True)
    sys.exit(lost>0)
