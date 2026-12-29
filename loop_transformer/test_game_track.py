"""The track in C++ against the one of circuit.py, and the air of a day against weather.py. Whatever is plain arithmetic must be the same to the last bit; the short waves of the crests come out of numpy's convolution, which adds in another order."""
import json,random,sys
import numpy as np
import native,circuit,weather
from engine import _nord_surface
bad=0
def same(name,a,b,bound=0.):
    global bad
    a,b=np.asarray(a,float),np.asarray(b,float);d=float(np.abs(a-b).max()) if a.shape==b.shape else np.inf;ok=d<=bound;bad+=not ok
    print(f'{"ok " if ok else "BAD"} {name:12} {a.size} numbers, largest difference {d:.3g}'+(f', bound {bound:g}' if bound else ''))
table=lambda n:native.ask(None,op='table',name=n)
surface,rise=_nord_surface(circuit)
for n,v in (('px',circuit.px[:,0]),('py',circuit.px[:,1]),('centre_x',circuit.center[:,0]),('centre_y',circuit.center[:,1]),('bend',circuit.bend),('height',circuit.height),('slope',circuit.slope),('line',circuit.line),('drift',circuit.drift),('arc',circuit.arc),
            ('half',circuit.half),('rail_left',circuit.rail_left),('rail_right',circuit.rail_right),('lane',circuit.lane),('crossfall',surface[:,1])):same(n,v,table(n))
same('rise',rise,table('rise'),1e-12)
p=native.lib.game_ask(None,b'{"op":"circuit"}');text=native.C.string_at(p).decode();native.lib.game_free(p)
want=json.dumps(dict(answer=circuit.circuit()),separators=(',',':'));print('ok ' if text==want else 'BAD','the page\'s circuit, byte for byte',len(want));bad+=text!=want
r=random.Random(4)
for s in [r.uniform(-9999,60000) for _ in range(300)]:bad+=native.ask(None,op='section',s=s)!=circuit.section(s)
for k in weather.KINDS:
    for seed in (None,5,2**63+11):
        a=native.ask(None,op='day',kind=k,seed=str(seed));b=list(weather.day(k,seed));bad+=a!=b
        if a!=b:print('BAD day',k,seed,a,b)
print('all the same' if not bad else f'{bad} wrong');sys.exit(bool(bad))
