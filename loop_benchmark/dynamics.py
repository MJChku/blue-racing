"""Figures of the standard car as built in the garage, without model inference.

python dynamics.py          # straight line, skid pads, barriers
python dynamics.py Push     # one solo lap in that mode
"""
import sys,math,tempfile
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
from arena import Room,Car,Journal,LENGTH,secret,spot
from driver import _Trial as Trial,ring,_keep,learn
from engine import pack
from assembly import Assembly
from wall import place

def car(track,v):
    a=Assembly();spec=pack(a.spec());joints={spot(k):x for k,x in a.installed_joints().items()}
    return Trial(spec,joints,track,v),learn(spec,joints)
def straight(_):
    wide=ring(6000.);c,skill=car(wide,1.);marks={};top=0
    while c.t<70:
        c.go(_keep(c,1/6000,skill),1,0);top=max(top,c.v)
        for k in (100,200,300):
            if c.v*3.6>=k:marks.setdefault(k,round(c.t,2))
    out=f'0-100 {marks.get(100)} s, 0-200 {marks.get(200)} s, 0-300 {marks.get(300)} s, top {top*3.6:.0f} km/h'
    for v in (100,200):
        c,_=car(wide,v/3.6+1)
        for _ in range(25):c.go(_keep(c,1/6000,skill),.2,0)
        while c.v>v/3.6:c.go(_keep(c,1/6000,skill),0,.1)
        s0=c.s
        while c.speed>.3 and c.t<20:c.go(_keep(c,1/6000,skill),0,1)
        out+=f', {v}-0 {c.s-s0:.1f} m'
    return out
def pads(_):
    k=learn(*(lambda a:(pack(a.spec()),{spot(j):x for j,x in a.installed_joints().items()}))(Assembly()))
    return 'skid pads '+', '.join(f'{v*3.6:.0f} km/h {a/9.81:.2f} g' for v,a in k.lat)+' | understeer '+', '.join(f'{x*1000:.1f}' for _,x in k.under)+' mrad per m/s2'
def barrier(case):
    kmh,angle=case;room=Room(True,None);room.log=lambda *_:None
    a=Car('t',2);room.cars.append(a);room.place(a);place(room,a,kmh,angle);a.owner='x';room.run='racing'
    met=None;room.decide=lambda c,ghost=False:(0.,0. if met else min(1.,max(0.,.25+(kmh/3.6-a.v)*.5)),0.)
    while room.t<9 and a.finish is None:
        before=(a.v,a.yaw+a.beta);room.step()
        if met is None and any(h['other']==-1 for h in a.hits):met=before
    first=next((h for h in a.hits if h['other']==-1),None)
    return (f"barrier, asked {kmh} km/h at {angle} degrees, met it at {met[0]*3.6 if met else 0:.0f} km/h and {abs(math.degrees(met[1])) if met else 0:.1f} degrees: "+(f"closing {first['closing']*3.6:.0f} km/h, impulse {first['impulse']:.0f} N s, " if first else 'no contact, ')+
            f"damage {max(a.many('damage')):.2f}, joints lost {len(a.lost)}, wrecked {a.wrecked}, ends at {a.v*3.6:.0f} km/h, heading {math.degrees(a.yaw):.0f} degrees, on roof {a.roofed}")
def lap(mode):
    with tempfile.TemporaryDirectory() as tmp:
        r=Room(True,Journal(Path(tmp)/'x.db'));a=r.join('test',secret(),False);a.mode=mode;r.run='racing'
        fuel=a.fuel;top=lat=0
        while a.finish is None and r.t<1200 and a.s<LENGTH:r.step();top=max(top,a.v);lat=max(lat,abs(a.ay)/9.81)
        print(f'{mode}: {int(r.t//60)}:{r.t%60:05.2f} top {top*3.6:.0f} km/h lateral {lat:.2f} g fuel {fuel-a.fuel:.1f} L tyres {a.life:.0f}% at {a.temp:.0f} C incidents {a.incidents} {a.note}')
def call(job):return job[0](job[1])
if __name__=='__main__':
    if len(sys.argv)>1:lap(sys.argv[1])
    else:
        with Pool(6) as pool:
            for row in pool.imap(call,[(straight,0),(pads,0),(barrier,(60,10)),(barrier,(120,15)),(barrier,(200,8)),(barrier,(200,25))]):print(row,flush=True)
