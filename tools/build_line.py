"""Find the minimum-curvature racing line inside the tarmac. Writes loop_transformer/race/line.json.

    python tools/build_line.py [MARGIN]      metres from the middle of the car to the edge of the tarmac"""
import json, sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]/'loop_transformer'
sys.path.insert(0,str(ROOT))
from circuit import bend, half, lane, LIP, STEP, LENGTH
import circuit
from engine import _nord_surface
MARGIN=float(sys.argv[1]) if len(sys.argv)>1 else 1.6                 # half a car, 1.0 m, and .6 m to spare
SKIP=3                                 # solve every 12 m
SLAB=.45                               # metres that the car may be off the middle of a concrete lane
n=len(bend)//SKIP;h=LENGTH/n
coarse=lambda x:np.interp(np.arange(n)*h,np.arange(len(bend))*STEP,x,period=LENGTH)
k=coarse((np.roll(bend,1)+bend+np.roll(bend,-1))/3)
near=np.min([np.roll(half,j) for j in range(-2,3)],0)-MARGIN
low,high=-near,near.copy()
bank=_nord_surface(circuit)[0][:,1]     # tan of the bank angle; the lane lies on the low side
for a,b in ((11900,12400),(16900,17250)):
    here=np.zeros(len(bend),bool);here[a//STEP:b//STEP]=True
    top=abs(bank[here]).max();here&=abs(bank)>.8*top
    middle=-np.sign(bank[here])*(half-LIP-lane/2)[here]
    low[here],high[here]=middle-SLAB,middle+SLAB
low,high=coarse(low),coarse(high)
D=(np.roll(np.eye(n),1,axis=1)-2*np.eye(n)+np.roll(np.eye(n),-1,axis=1))/h**2
J=(np.roll(D,-1,axis=0)-D)/h            # curvature change, for a line that can be steered
A=D.T@D+250*J.T@J+1e-9*np.eye(n);b=-D.T@k-250*J.T@((np.roll(k,-1)-k)/h)
y=np.zeros(n);z=y.copy();u=y.copy();rho=2e-6
inverse=np.linalg.inv(A+rho*np.eye(n))
for _ in range(1500):                   # ADMM: smooth line on one side, road edges on the other
    y=inverse@(b+rho*(z-u));z=np.clip(y+u,low,high);u+=y-z
line=np.interp(np.arange(len(bend))*STEP,np.arange(n)*h,z,period=LENGTH)
w=np.hanning(9);w/=w.sum()
line=np.convolve(np.r_[line[-4:],line,line[:4]],w,'valid')
(ROOT/'race/line.json').write_text(json.dumps(line.round(3).tolist()))
c=bend+(np.roll(line,-1)-2*line+np.roll(line,1))/STEP**2
print('margin',MARGIN,'offset',line.min().round(2),line.max().round(2),'nearest to the edge',(half-abs(line)).min().round(2),'curvature rms centre',np.sqrt((bend**2).mean()).round(5),'line',np.sqrt((c**2).mean()).round(5),'peak',abs(bend).max().round(4),abs(c).max().round(4))
