"""The air of a day, and what teams know about rain. The shower, the puddles and the crew's advice are C++ (game/track/weather.cpp, game/room)."""
import random

KINDS=('Dry','Rain','Changing')
STANDARD=(20.,101325.,.5)                   # the air in which cars are compared: C, Pa at sea level, share of the vapour it can hold
CLIMATE=dict(Dry=(19.,5.,101800.,.50),Rain=(12.,3.5,100700.,.92),Changing=(16.,4.,101200.,.70))     # mean and spread of an afternoon between April and October in the Eifel (estimates after the station Nuerburg)
def day(kind,seed=None):
    """The air of one day: temperature, pressure at sea level, humidity."""
    r=random.Random(f'{seed} air');mean,spread,p,h=CLIMATE[kind];return round(min(34.,max(3.,r.gauss(mean,spread))),1),round(r.gauss(p,500.)),h
def felt(air):
    """The same as a driver remembers it from trying his car: to 10 degrees, at the mean height of the circuit, 520 m."""
    return round(air[0]/10)*10.,95200.,.5
# Lap time against the dry lap on dry tyres, for a mean depth in mm. loop_benchmark/rain.py prints the current values.
MEAN=(0.,.1,.2,.4,.6,.8,1.1);PACE=dict(dry=(1.,1.18,1.24,1.34,1.50,1.68,1.91),wet=(1.13,1.25,1.30,1.36,1.40,1.45,1.53))      # the same as in game/track/weather.cpp
def dry_shod(now,before):
    """Wet tyres belong to the race team. The garage gets the owner's own set back."""
    for c in ('fl','fr','rl','rr'):
        i='tyre.'+c;old=before['parts'].get(i)
        if now['parts'].get(i,{}).get('variant')=='wet' and (old or {}).get('variant')!='wet':
            now['parts'].pop(i)
            if old:now['parts'][i]=old
    return now
