"""Catch slides on the real circuit, with only wheel and pedals.
Oil: a jerk at the wheel, then a slippery patch under the rear tyres for a while. The driver is at work the whole time.
Power: the car enters a bend in a power slide; at the chosen body slip the driver must straighten it.
Results are sorted by body slip when the grip returns or the driver takes over.
Usage: python slides.py [off|on]     stability and traction control; both by default"""
import math,random,sys,tempfile
from multiprocessing import Pool
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
import native
from arena import Room,Journal,secret,index,LINE,ARC,SPEC
PLACES=(9700.,1700.,4400.)        # one straight, two stretches with fast bends
def drift(angle):native.lib.game_table(b'held_drift',native.numbers([angle]),1)
def power(case):
    """Body slip to take over at, start of the bend, electronics on from then."""
    angle,s,help_=case;random.seed(1)
    with tempfile.TemporaryDirectory() as tmp:room=Room(True,Journal(Path(tmp)/'race.db'));a=room.join('t',secret(),False)
    room.log=lambda *_:None;a.study();room.run='racing';room.world.car_remove(a.car);a.mode='Drift';drift(math.radians(angle+6))
    s0=s-110;a.car=room.world.car_add(a.spec,s0,LINE[index(s0)],min(60,a.driver.limit('Drift')[index(s0)]))
    for j,x in a.joints.items():room.world.car_joint(a.car,j,x)
    a.free=False;a.refresh(room.world);state=0;peak=at=rate=v=0.;caught=None
    while room.t<25:
        room.step();b=abs(a.beta) if a.v>4 else 0.
        if any(h['other']==-1 for h in a.hits) or b>1.4:break
        if state==0:
            if b>=math.radians(angle):
                state=1;at,rate,v,start=b,abs(a.rate),a.v*3.6,room.t;a.mode='Balanced'
                if not help_:a.free=False                                    # otherwise the room switches the electronics on at the next step
            continue
        peak=max(peak,b)
        if b<.06 and abs(a.rate-a.v*ARC[index(a.s)])<.2:
            caught=caught or room.t-start
            if room.t-start>caught+1.5:break
        else:caught=None
    drift(.359)
    if not state:return None
    hit=any(h['other']==-1 for h in a.hits);what='rail' if hit else 'spun' if b>1.4 else 'saved'
    return dict(what=what,at=math.degrees(at),rate=rate,peak=math.degrees(peak),time=caught or 0.,hit=0.,speed=v,help=help_,case=case)
BENDS=(240,1052,1360,1516,3892,5248,6236,6520,7056,7476,7984,8972,11648,12080,14076,14500,17016)
def slide(case):
    """Jerk at the wheel in rad, grip left at the rear, seconds of it, speed, place, side, electronics on."""
    jerk,grip,long,speed,s,side,help_=case;random.seed(1)
    with tempfile.TemporaryDirectory() as tmp:room=Room(True,Journal(Path(tmp)/'race.db'));a=room.join('t',secret(),False)
    room.log=lambda *_:None;a.study();room.run='racing';room.world.car_remove(a.car);dry=a.spec.copy()
    if not help_:dry[SPEC['tc_on']]=0.;dry[SPEC['esc_gain']]=0.
    slick=dry.copy();slick[SPEC['tyre_mu']]*=(1.,1.,grip,grip)
    a.car=room.world.car_add(dry,s,LINE[index(s)],speed/3.6)
    for j,x in a.joints.items():room.world.car_joint(a.car,j,x)
    a.refresh(room.world);a.mode='Slow down'
    def change(new):
        new=new.copy();new[SPEC['fuel']]=a.raw['fuel'];room.world.car_respec(a.car,new)
    state=0;peak=at=rate=0.;caught=hit=None;spun=False
    while room.t<16:
        if state==0 and room.t>.5:state=1;change(slick)
        if state==1 and room.t>.5+long:state=2;change(dry);at,rate,start=abs(a.beta),abs(a.rate),room.t
        a.direct=None
        if room.t<.6:room.decide(a);a.direct=(-.7*jerk*side if room.t<.3 else jerk*side,.2,0.)      # the driver keeps watching while somebody jerks the wheel
        room.step();b=abs(a.beta) if a.v>4 else 0.;peak=max(peak,b);spun|=b>1.4 or abs(math.remainder(a.yaw,math.tau))>1.7
        if hit is None:hit=next((h['closing']*3.6 for h in a.hits if h['other']==-1),None)
        if state==2:
            if b<.06 and abs(a.rate)<.25:
                caught=caught or room.t-start
                if room.t-start>caught+1.5:break
            elif caught and room.t-start<caught+1.5:caught=None
        if hit and spun or a.finish is not None:break
    what=('both' if spun else 'rail') if hit else 'spun' if spun else 'saved'
    return dict(what=what,at=math.degrees(at),rate=rate,peak=math.degrees(peak),time=caught or 0.,hit=hit or 0.,speed=speed,help=help_,case=case)
CASES=[(.1,g,l,v,p,k) for g,l in ((.65,1.2),(.55,.8),(.5,.5),(.5,.7),(.45,.5),(.45,.6)) for v in (70,110,150,200) for p in PLACES for k in (-1,1)]
BANDS=((0,8),(8,14),(14,20),(20,27),(27,35),(35,90))
def table(rows):
    for lo,hi in BANDS:
        r=[x for x in rows if lo<=x['at']<hi]
        if not r:continue
        n=lambda w:sum(x['what']==w for x in r);s=[x for x in r if x['what']=='saved']
        groups=[(a,b,[x for x in r if a<=x['speed']<b]) for a,b in ((0,60),(60,90),(90,130),(130,180),(180,300))]
        by=', '.join(f"{a}-{b} km/h {sum(x['what']=='saved' for x in g)}/{len(g)}" for a,b,g in groups if g)
        print(f"  {lo}-{hi} degrees when the grip returns: {n('saved')} of {len(r)} saved, {n('spun')} spun, {n('rail')} hit the rail, {n('both')} both | {by} | turning at {np.mean([x['rate'] for x in r]):.1f} rad/s"+(f", saved ones peaked at {max(x['peak'] for x in s):.0f} degrees and were straight after {np.mean([x['time'] for x in s]):.1f} s" if s else ''),flush=True)
if __name__=='__main__':
    modes=[m for m in (0,1) if len(sys.argv)<2 or sys.argv[1]==('on' if m else 'off')]
    with Pool(16) as pool:
        rows=pool.map(slide,[c+(m,) for m in modes for c in CASES],chunksize=1)
        more=[x for x in pool.map(power,[(g,s,m) for m in modes for g in (14,20,27,34) for s in BENDS],chunksize=1) if x]
    for m in modes:
        print('With stability and traction control' if m else 'No stability or traction control')
        for name,them in (('oil',rows),('power',more)):print(' '+name);table([x for x in them if x['help']==m])
