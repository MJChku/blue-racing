"""A car on the bench for the tests: its parts and screws in the engine, with chosen loads on its joints or on a straight road."""
import numpy as np
import assembly as A,engine as E
from engine import pack
def car_with(which,share):
    """A standard car with the chosen screws at `share` of their clamp."""
    car=A.Assembly();ids=[i for i,s in A.SCREWS.items() if which(s)];assert ids
    for i in ids:car.screws[i]=A.seated(A.SCREWS[i],share*A.CLAMP[i])
    car.cache=car.watched=None;return car
class Rig:
    def __init__(self,car,speed=40.):
        self.car=car;self.world=w=E.World();self.i=w.car_add(pack(car.spec()),speed=speed);self.off={};self.t=0.
        for j,x in car.installed_joints().items():w.car_joint(self.i,j,x)
        car.board(w,self.i)
    def read(self):
        for p in self.car.take(self.world,self.i):self.off.setdefault(p,round(self.t,2))
        return self.off
    def work(self,loads,seconds,step=.2):
        """Loads on joints, {name: (peak, slip, parted, lowest and highest pull, shear)}, once in every step. Returns the parts that came off."""
        a=np.zeros((len(A.JOINTS),6))
        for j,x in loads.items():a[A.JOINTS.index(j),:len(x)]=x
        for _ in range(max(1,round(seconds/step))):self.world.car_work(self.i,a,step);self.t+=step
        self.car.heard(a,seconds);return self.read()
    def drive(self,seconds,gas=.6,brake=0.,gear=3,steer=0.):
        """On a flat road. Returns the state of the car; `off` holds what it has lost, and when."""
        end=self.t+seconds
        while self.t<end-1e-9:
            dt=min(.1,end-self.t);self.world.car_input(self.i,[steer,gas,brake,gear,0.,0.,0.,0.]);self.world.world_step(dt);self.t+=dt;self.read()
        return self.world.car_state(self.i)
