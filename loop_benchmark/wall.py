"""A straight road that turns away from a car driving straight on, so that the car meets the rail at a known angle and speed."""
import math,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
from circuit import LENGTH,STEP
from arena import World
START=400.
def road(angle):
    """Centre line x, z, height, bend. The car starts in the middle; the rail is 10 m from it."""
    turn=math.radians(angle);n=int(LENGTH/STEP);first=int((START+24)/STEP);many=max(1,round(turn*12/STEP));out=np.zeros((n,5));x=z=h=0.
    for i in range(n):
        k=-turn/(many*STEP) if first<=i<first+many else 0.
        out[i]=x,z,0.,k,0.;h+=k*STEP;x+=STEP*math.cos(h);z+=STEP*math.sin(h)
    return out
def place(room,car,kmh,angle):
    """Put a car of this room on such a road. Returns the new world."""
    room.world=World(road(angle));car.car=room.world.car_add(car.spec,START,0.,kmh/3.6)
    for j,x in car.joints.items():room.world.car_joint(car.car,j,x)
    car.refresh(room.world)
