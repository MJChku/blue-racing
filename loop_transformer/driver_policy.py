"""Short-horizon safety layer for the built-in driver. Forecasts run in a copy of the world, never in the race."""
from copy import copy
from math import remainder
from circuit import LENGTH

HORIZON=1.4

def risky(room,a):
    """Quick screen without physics: is anyone about to share this piece of road?"""
    out=[]
    for b in room.cars:
        if b is a or b.gone:continue
        ds=remainder(b.s-a.s,LENGTH);reach=max(0.,a.v-b.v)*HORIZON
        if -9<ds<9+reach+3:out.append((abs(ds),b))
    return [b for _,b in sorted(out,key=lambda x:x[0])[:2]]

def ghost(room,a,others):
    """A private room with the same cars. Copy it while the room is locked."""
    g=copy(room)
    g.world=room.world.world_copy();g.log=lambda *_:None
    g.cars=[]
    for c in room.cars:
        if c.gone:continue
        if c is not a and c not in others:g.world.car_remove(c.car);continue
        x=copy(c);x.driver=copy(c.driver);x.stop=copy(c.stop) if c.stop and c.stop['state']=='work' else None;g.cars.append(x)
        if c is a:g.me=x
    return g

def forecast(base,pace,seconds=HORIZON,dt=.05):
    """Seconds until contact or leaving the road, up to the horizon, and the distance covered."""
    g=copy(base);g.world=base.world.world_copy();g.cars=[copy(c) for c in base.cars]
    for c in g.cars:c.driver=copy(c.driver)
    me=g.cars[base.cars.index(base.me)];me.pace=pace;start=me.s;t=0.
    while t<seconds-1e-9:
        for c in g.cars:
            wheel,gas,brake=g.decide(c,True);g.world.car_input(c.car,(wheel,gas,brake,float(c.driver.gear),*c.depths))
        g.world.world_step(dt);t+=dt
        for c in g.cars:c.refresh(g.world)
        if any((e[0]==me.car or e[1]==me.car) and e[2]>.4 for e in g.world.world_events()) or me.offroad>=2 and not base.me.offroad:return t,me.s-start
    return seconds,me.s-start

def traffic(room,a):
    """Pace factor for the next moments: 1, or the fastest slower pace that avoids trouble. Call without the room lock."""
    with room.lock:
        if a.external or a.finish is not None or a.wrecked or a.pause or a.stop or room.run!='racing':return 1.
        others=risky(room,a)
        if not others:return 1.
        base=ghost(room,a,others)
    best=forecast(base,1.)
    if best[0]>=HORIZON:return 1.
    choice=1.
    for pace in (.87,.68,.42,.12):
        found=forecast(base,pace)
        if found>best:best,choice=found,pace
        if best[0]>=HORIZON:break
    return choice
