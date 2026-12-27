"""One solo lap in each mode past the places where the road itself throws the car about: crests, both banked Karussells and the kerbs.
Prints speed, place across the road, the lightest and heaviest sum of tyre loads, time in the air, and how fast wheels met a kerb. About a minute.
Usage: places.py [mode ...]"""
import random,sys,tempfile
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
import numpy as np
from arena import Room,Journal,secret,LINE,TICK,index
from circuit import LENGTH,section
SPOTS=(('Quiddelbacher Höhe',2250,2450),('Flugplatz',2800,2950),('Fuchsröhre',4650,4850),('Karussell',12060,12250),('Pflanzgarten',14900,15100),('Mini-Karussell',17000,17150),('Döttinger Höhe',18400,19900))
def lap(mode):
    random.seed(5)
    with tempfile.TemporaryDirectory() as tmp:room=Room(True,Journal(Path(tmp)/'r.db'),'Dry');a=room.join('t',secret(),False)
    room.log=lambda *_:None;a.mode=mode;a.study();room.run='racing';s0=600.;w=room.world
    w.car_remove(a.car);a.car=w.car_add(a.spec,s0,LINE[index(s0)],a.driver.limit(mode)[index(s0)]*.95)
    for j,x in a.joints.items():w.car_joint(a.car,j,x)
    a.refresh(w);room.t=20.;rows=[];off=[];kerb={}
    while a.s<s0+LENGTH and not a.wrecked and room.t<900:
        room.step();rows.append((a.s%LENGTH,a.y,a.v*3.6,sum(a.many('load'))/1000));off+=[e for e in a.events if e.startswith(('Off','Hit'))];a.events.clear()
        if 1 in map(round,a.many('surface')):k=section(a.s);kerb[k]=max(kerb.get(k,0),round(a.v*3.6))
    return mode,np.array(rows),off,kerb,room.t-20
if __name__=='__main__':
    modes=sys.argv[1:] or ['Balanced','Push','Protect tyres','Drift']
    with Pool(len(modes)) as p:
        for mode,r,off,kerb,t in p.imap(lap,modes):
            print(f'{mode}: {t:.1f} s, off {off}, fastest on a kerb {kerb} km/h')
            for name,a,b in SPOTS:
                q=r[(r[:,0]>=a)&(r[:,0]<b)]
                if len(q):print(f'  {name:19} {q[:,2].min():4.0f}-{q[:,2].max():3.0f} km/h, y {q[:,1].min():+.1f} to {q[:,1].max():+.1f}, tyre load {q[:,3].min():5.1f}-{q[:,3].max():4.1f} kN, in the air {(q[:,3]<.3).sum()*TICK:.2f} s')
