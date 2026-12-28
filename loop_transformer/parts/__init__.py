"""The parts catalogue of the car. `BOOK` is built once on import."""
import json
from pathlib import Path
from .book import Book,CORNERS
from .running import running
from .chassis import chassis
from .power import power
from .service import service
def tools(b):
    every=[7,8,10,11,12,13,16,18,19,21,22,24,27,30,32,46,75]
    b.tool('spanners','Open and ring spanners',['hex','nut'],every,180,False)
    b.tool('ratchet','Ratchet and sockets',['hex','nut'],every,240,False)
    b.tool('keys','Hexagon keys',['socket'],[3,4,5,6,8,10,12,14,17],110,False)
    b.tool('torx','Torx drivers',['torx'],[20,25,30,40,45],50,False)
    b.tool('screwdriver','Screwdriver',['cross'],[2],8,False)
    b.tool('gun','Battery impact gun',['hex','nut','socket','torx'],every+[3,4,5,6,14,17,20,25,40,45],520,False)
    b.tool('bar','Breaker bar',['hex','nut'],every,900,False)
    sizes=sorted(set(every+[2,3,4,5,6,14,17,20,25,40,45]))
    b.tool('torque_small','Torque wrench, 1 to 25 N m',['hex','nut','socket','torx','cross'],sizes,25,True)
    b.tool('torque_mid','Torque wrench, 15 to 150 N m',['hex','nut','socket','torx'],sizes,150,True)
    b.tool('torque_large','Torque wrench, 140 to 1000 N m',['hex','nut','socket'],sizes,1000,True)
def build(placed=True):
    """`placed`: with every head on its metal, as tools/places.py found it."""
    b=Book();tools(b);chassis(b);running(b);power(b);service(b)
    for p in b.parts.values():
        p.pop('on',None);p['needs']=[n for n in dict.fromkeys(p['needs']) if n!=p['id']]
    check(b)
    if placed:
        for i,at in json.loads(Path(__file__).with_name('places.json').read_text(encoding='utf-8')).items():b.screws[i]['pos']=at
    return b
def check(b):
    for p in b.parts.values():
        for n in p['needs']:
            if n not in b.parts:raise ValueError(f"{p['id']} needs unknown part {n}")
    for s in b.screws.values():
        if s['onto'] not in b.parts:raise ValueError(f"{s['id']} goes into unknown part {s['onto']}")
    for a in b.adjusters.values():
        if a['part'] not in b.parts or a['lock'] and a['lock'] not in b.screws:raise ValueError('Bad adjuster '+a['id'])
    b.order=order(b)
# Fitted after the parts whose screws they would cover.
LAST=('disc','bell','caliper','pad_outer','pad_inner','brake_hose','shift_forks','climate_compressor','rim','tyre')
# Goes on straight after this part, as in a workshop.
NEXT=dict(block=[*(f'{p}.{n}' for p in ('core_plug','oil_jet') for n in range(1,9)),*(f'oil_plug.{n}' for n in (1,2,3)),*(f'head_dowel.{s}{n}' for s in 'lr' for n in (1,2))],crankshaft=[f'main_cap.{i}' for i in range(1,6)])
# Goes on before this part, though the part could do without: all rods are bolted to the crank before the first head closes a bank.
FIRST={f'head_gasket.{s}':[f'rod_cap.{i}' for i in range(1,9)] for s in 'lr'}
def order(b):
    """An order in which every part can be fitted."""
    done,out=set(),[]
    def visit(id,path):
        if id in done:return
        if id in path:raise ValueError('Parts need each other: '+' > '.join(path+(id,)))
        for n in (*b.parts[id]['needs'],*FIRST.get(id,())):visit(n,path+(id,))
        done.add(id);out.append(id)
        for n in NEXT.get(id,()):visit(n,path)
    for id in sorted(b.parts,key=lambda i:i.split('.')[0] in LAST):visit(id,())
    return out
BOOK=build()
