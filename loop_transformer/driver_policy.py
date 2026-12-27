"""Short-horizon safety layer for the built-in driver. No simulator mutations in rollouts."""
from copy import copy

def predict(room,driver,pace,steps=52):
    future=copy(room)
    future.cars=[]
    future.journal=None
    future.fine=False
    future.log=lambda *args: None
    for other in room.cars:
        if other.finish is not None or abs(other.s-driver.s)>135:continue
        c=copy(other)
        c.events=[]
        c.last=float('inf')
        if other is driver:
            me=c
            c.pace=pace
        future.cars.append(c)
    start=me.s
    for i in range(steps):
        future.t+=.025
        for c in future.cars:
            if c.finish is None:future.step(c,.025,0.)
        if me.events:
            return i,me.s-start
    return steps,me.s-start

def traffic(room,a):
    if a.external or a.finish is not None or a.pause or room.run!='racing':return 1.
    steps=52
    best=predict(room,a,1.,steps)
    if best[0]==steps:return 1.
    choice=1.
    for pace in (.87,.68,.42,.12):
        candidate=predict(room,a,pace,steps)
        if candidate>best:
            best,choice=candidate,pace
        if best[0]==steps:break
    return choice
