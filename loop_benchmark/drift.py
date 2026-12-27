"""Drift checks for the standard car and the drift build, with wheel and pedals only.
Steady slides on a skid pad, left-right links of the circuit in Drift mode. For big slides that must be caught see slides.py."""
import math,random,sys,tempfile
from multiprocessing import Pool
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
from driver import _Trial as Trial,_keep,hold,swing,lean_to,ring,learn,clip,slide_speed,Driver,SLIDE
from engine import pack,SPEC
from assembly import Assembly
from arena import Room,Journal,secret,spot,index,LINE,ARC,TICK

NAMES=('standard car','drift build')
BENDS=((240,120),(1052,112),(1360,92),(1516,100),(3892,176),(5248,92),(6236,100),(6520,140),(7056,176),(7476,96),(7984,164),(8972,180),(11648,180),(12080,164),(14076,172),(14500,148),(17016,160))
def build(kind):
    a=Assembly()
    if kind:a.act(dict(op='build',id='drift'))
    spec=pack(a.spec());joints={spot(k):x for k,x in a.installed_joints().items()};skill=learn(spec,joints)
    free=spec.copy();free[SPEC['tc_on']]=0.;free[SPEC['esc_gain']]=0.
    return a,free,joints,skill
def link(radius):
    """Right, left, right, left; each arc 2.2 radii long, with 16 m from one to the next."""
    n=int(radius*2.2/4);k=1/radius;bends=[]
    for s in (1,-1,1,-1):bends+=[s*k]*n+[s*k*(1-j/2.5) for j in range(1,5)]
    x=z=h=0.;out=[]
    for k in bends+[0.]*60:out.append((x,z,0.,k,0.));x+=4*math.cos(h);z+=4*math.sin(h);h+=4*k
    return np.array(out)
def pad(case):
    kind,radius,both=case;_,spec,joints,skill=build(kind);k=1/radius;track=link(radius) if both else ring(radius);pace=slide_speed(k,skill)
    c=Trial(spec,joints,track,pace*.95);gear=Driver(skill).hand(c,pace);arc=lambda s:track[int(s/4)%len(track),3]
    end=len(track)*4-250 if both else 1e9;angle=0.;start=None;slip=[];wide=0.;good=n=0;how='held';sides=set()
    while c.t<(30 if both else 20) and c.s<end:
        now=arc(c.s+c.v*.1);want=lean_to(arc(c.s+c.v*SLIDE['see']))
        if c.t<.5:c.go(_keep(c,k,skill),.4,0,gear);continue
        if start is None and c.beta>-.13:
            c.go(_keep(c,k,skill)+SLIDE['kick'],1.,0,gear)
            if c.t>4:how='no slide started';break
            continue
        if start is None:start=c.t;angle=want
        angle,change=swing(angle,want,.02)
        if gear<len(skill.ratios)-1 and skill.ratios[gear]*c.v*1.08>skill.redline:gear+=1
        w,g,b=hold(c,now,0.,0.,skill,angle,change);c.go(w,g,b,gear)
        if c.t>start+1.5:
            n+=1;good+=.17<abs(c.beta)<.87;slip.append(math.degrees(abs(c.beta)));wide=max(wide,abs(c.y))
            if abs(c.beta)>.17:sides.add((c.s//(len(track)*4/4.6 if both else 1e9),c.beta>0))
        if abs(c.beta)>1.2:how='spun';break
        if abs(c.y)>7:how='left the road';break
    mean=sum(slip)/max(1,len(slip));sd=math.sqrt(sum((x-mean)**2 for x in slip)/max(1,len(slip)))
    what='left-right links' if both else 'steady slide'
    return f'{NAMES[kind]}, {what} at {radius} m: {how}, {good*.02:.1f} s of {n*.02:.1f} s beyond 10 degrees, body slip {mean:.0f} +/- {sd:.0f} degrees, {c.v*3.6:.0f} km/h at the end, up to {wide:.1f} m off the middle'+(f', got {min(1.,c.s/end)*100:.0f}% through' if both else '')
def bend(case):
    kind,s,n,seed=case;a0,_,_,_=build(kind);random.seed(seed)
    with tempfile.TemporaryDirectory() as tmp:
        room=Room(True,Journal(Path(tmp)/'race.db'));a=room.join('t',secret(),False,a0);a.study();room.run='racing';room.log=lambda *_:None
    room.world.car_remove(a.car);a.mode='Drift';p=max(5,s-110);a.car=room.world.car_add(a.spec,p,LINE[index(p)],min(60,a.driver.limit('Drift')[index(p)]))
    for j,x in a.joints.items():room.world.car_joint(a.car,j,x)
    a.free=False;a.refresh(room.world);slide=off=0.;peak=0.;end='through'
    while a.s<s+n+70 and room.t<28:
        room.step();x=abs(a.beta) if a.v>6 else 0.;slide+=TICK*(.14<x<.95);off+=TICK*(a.offroad>=2);peak=max(peak,x)
        if any(h['other']==-1 for h in a.hits):end='rail';break
        if x>1.4:end='spun';break
    return kind,s,n,end,slide,off,math.degrees(peak)
if __name__=='__main__':
    with Pool(16) as pool:
        for row in pool.imap(pad,[(k,r,False) for k in (0,1) for r in (25,40,70)]+[(k,r,True) for k in (0,1) for r in (30,40,50)]):print(row,flush=True)
        rows=pool.map(bend,[(k,)+b+(seed,) for k in (0,1) for b in BENDS for seed in (1,2,3)],chunksize=1)
    for k in (0,1):
        r=[x for x in rows if x[0]==k];slid=[x for x in r if x[3]=='through' and x[4]>.8]
        print(f"{NAMES[k]}, {len(BENDS)} bends in Drift mode, three drivers each, {len(r)} runs: {sum(x[3]=='through' for x in r)} without touching the rail, {len(slid)} of them in a slide (mean {np.mean([x[4] for x in slid]) if slid else 0:.1f} s, peak {np.mean([x[6] for x in slid]) if slid else 0:.0f} degrees), {sum(x[3]=='rail' for x in r)} into the rail at {[x[1] for x in r if x[3]=='rail']}, {sum(x[3]=='spun' for x in r)} spun, wheels off the road {np.mean([x[5] for x in r]):.1f} s a bend")
