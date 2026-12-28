"""Track and weather in C++ against the Python ones. Whatever is plain arithmetic must be the same to the last bit; the short waves of the crests come out of numpy's convolution, which adds in another order."""
import json,random,sys
import numpy as np
import native,circuit,weather,driver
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
same('rise',rise,table('rise'),1e-12);same('crest',driver.CREST,table('crest'),1e-13);same('fly',driver.FLY,table('fly'),1e-7)
p=native.lib.game_ask(None,b'{"op":"circuit"}');text=native.C.string_at(p).decode();native.lib.game_free(p)
want=json.dumps(dict(answer=circuit.circuit()),separators=(',',':'));print('ok ' if text==want else 'BAD','the page\'s circuit, byte for byte',len(want));bad+=text!=want
r=random.Random(4)
for s in [r.uniform(-9999,60000) for _ in range(300)]:bad+=native.ask(None,op='section',s=s)!=circuit.section(s)
for k in weather.KINDS:
    for seed in (None,5,2**63+11):
        a=native.ask(None,op='day',kind=k,seed=str(seed));b=list(weather.day(k,seed));bad+=a!=b
        if a!=b:print('BAD day',k,seed,a,b)
for k,seed,dt,traffic in (('Rain',7,.5,300.),('Changing',2**64-5,1.,250.),('Changing',99,.7,0.),('Rain',12345,.025,80.)):
    places=[[r.uniform(0,20832),r.uniform(-7,7),r.uniform(-.4,.4)] for _ in range(60)];got=native.ask(None,op='weather',kind=k,seed=str(seed),dt=dt,traffic=traffic,places=places);w=weather.Weather(k,seed);wrong=0
    for n,(p,g) in enumerate(zip(places,got)):
        for _ in range(40):w.step(dt,traffic)
        car=type('C',(),dict(s=p[0],y=p[1],yaw=p[2]));want=[w.rain,w.water,w.at(p[0],p[1]),list(w.wheels(car)),w.ahead(500.),w.words('medium'),weather.lap('wet' if n%2 else 'dry',w.water)]
        if n%20==0:want.append(w.path().reshape(6,-1).tolist())
        if g!=want:wrong+=1;wrong<3 and print('  first differences',[(i,a if i!=7 else '...',b if i!=7 else float(np.abs(np.array(a)-np.array(b)).max())) for i,(a,b) in enumerate(zip(want,g)) if a!=b])
    bad+=bool(wrong);print('ok ' if not wrong else 'BAD',k,seed,'60 moments,',wrong,'differ')
print('all the same' if not bad else f'{bad} wrong');sys.exit(bool(bad))
