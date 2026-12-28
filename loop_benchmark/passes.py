"""Overtaking all round the lap: the field starts slowest car first at twenty places and races for 70 s. Counts passes, contacts and departures, and says where.
Takes about a minute. Usage: passes.py [seed ...] [--mixed], the latter with standard, track and qualifying builds"""
import random,re,sys,tempfile
from collections import Counter
from multiprocessing import Pool
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
import mechanic
from arena import Room,Journal,LINE,secret,index
from circuit import LENGTH,section
from driver_policy import traffic
MIXED='--mixed' in sys.argv
def chase(case):
    start,seed=case;random.seed(seed*1000+start)
    with tempfile.TemporaryDirectory() as tmp:
        room=Room(True,Journal(Path(tmp)/'race.db'));a=room.join('Player',secret(),False);a.mode=random.choice(('Balanced','Push'));room.start();w=room.world
        if MIXED:mechanic.mix(room)
        field=sorted(room.cars,key=lambda c:c.driver.worth(c));s=start
        for c in field:                                     # the slowest in front
            w.car_remove(c.car);c.car=w.car_add(c.spec,s,LINE[index(s)],.75*c.driver.limit(c.mode)[index(s)]);c.assembly.board(w,c.car)
            for j,x in c.joints.items():w.car_joint(c.car,j,x)
            c.refresh(w);c.slope=0.;c.swing=0.;s-=random.uniform(13,24)
        n=0;moves=[];news=[];order=[c.name for c in sorted(room.cars,key=lambda c:-c.s)]
        while room.t<70:
            if n%6==0:a.pace=traffic(room,a)
            room.step();n+=1
            for c in room.cars:
                news+=[(room.t,c.s,c.name,e) for e in c.events if e.startswith(('Contact','Hit','Off','Lost','Heavy'))];c.events.clear()
            if n%20==0:
                now=[c.name for c in sorted(room.cars,key=lambda c:-c.s)]
                moves+=[(round(room.t),section(next(c.s for c in room.cars if c.name==x)),x,y) for i,x in enumerate(now) for y in now[i+1:] if order.index(x)>order.index(y)];order=now
        return start,moves,news
if __name__=='__main__':
    seeds=[int(x) for x in sys.argv[1:] if x!='--mixed'] or [1];cases=[(600+round(k*(LENGTH-700)/20),s) for s in seeds for k in range(20)];passes=Counter();total=Counter()
    with Pool(18) as pool:
        for start,moves,news in pool.imap(chase,cases):
            pairs=Counter(frozenset(m[2:]) for m in moves);total['passes']+=len(moves);total['back and forth']+=sum(n-1 for n in pairs.values() if n>1)
            for t,s,name,e in news:total[e.split(' ')[0]]+=1
            print(f"{start:6} m: {len(moves)} passes ({', '.join(f'{k} {v}' for k,v in Counter(m[1] for m in moves).items())})"+(' | '+'; '.join(f'{t:.0f} s {n}: {e}' for t,_,n,e in news[:7]) if news else ''),flush=True)
    print(dict(total))
