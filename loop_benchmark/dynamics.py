"""Vehicle checks: straight-line figures, skid pad, and one flying lap per mode without model inference.

python dynamics.py [mode]   # omit the mode for the straight-line and skid-pad figures
"""
import sys,math,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
from arena import Room,Car,Journal,LENGTH,secret
from vehicle import steer_for

def straight():
    a=Car('t',0);a.s=a.y=0.;a.reset_chassis(.1);t=0;marks={}
    while t<60:
        a.drive(.025,0,1,0,0,0,0);a.yaw=a.y=0;t+=.025
        for k in (100,200):
            if a.v*3.6>=k:marks.setdefault(k,round(t,2))
    top=a.v*3.6
    a.reset_chassis(100/3.6);s0=a.s
    while a.v>.3:a.drive(.025,0,0,1,0,0,0)
    print('0-100',marks.get(100),'0-200',marks.get(200),'top km/h',round(top),'100-0 m',round(a.s-s0,1))
def skidpad():
    for v in (15,30,50,70):
        best=0
        for g in range(60,200,4):
            a=Car('t',0);a.y=a.yaw=a.steering=0.;a.s=0.;a.reset_chassis(v);k=g/100*9.81/v**2
            for _ in range(240):
                a.drive(.025,steer_for(a,k,k,0),.2,0,k,0,0);a.v=v;a.temps=(90.,)*4
            if abs(a.y)<1.5 and abs(a.yaw)<.5:best=g/100
        print('skid pad',round(v*3.6),'km/h',best,'g')
def crashes():
    for kmh,angle in ((60,10),(120,15),(200,8),(200,25),(250,40)):
        a=Car('t',0);a.s=0.;a.steering=0.;a.reset_chassis(kmh/3.6);a.y=5.;a.yaw=math.radians(angle);hits=[]
        for _ in range(160):
            a.drive(.025,0,0,1,0,0,0);h=a.rail(0)
            if h>.4:hits.append(round(h*3.6))
        print('barrier',kmh,'km/h',angle,'deg: closing',hits[:3],'suspension',round(a.suspension,2),'engine',round(a.engine,2),'wrecked',a.wrecked)
def lap(mode):
    with tempfile.TemporaryDirectory() as tmp:
        r=Room(True,Journal(Path(tmp)/'x.db'));a=r.join('test',secret(),False);a.mode=mode;a.last=1
        r.t=0.;top=off=lat=0;grip=0
        while a.finish is None and r.t<1500:
            r.t+=.025;r.step(a,.025,1);top=max(top,a.v);lat=max(lat,abs(a.ay)/9.81);off=max(off,abs(a.y))
        fmt=lambda t:f'{int(t//60)}:{t%60:05.2f}'
        print(f'{mode}: best {fmt(a.best or 0)} avg {LENGTH/(a.best or 1)*3.6:.0f} km/h top {top*3.6:.0f} lateral {lat:.2f} g '
              f'|y| {off:.1f} fuel used {39-a.fuel:.1f} tyres left {a.life:.0f}% temp {a.temp:.0f} incidents {a.incidents} {a.note}')
if __name__=='__main__':
    if len(sys.argv)>1:lap(sys.argv[1])
    else:straight();skidpad();crashes()
