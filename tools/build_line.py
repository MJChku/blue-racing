"""Find the minimum-curvature racing line inside the tarmac. Writes loop_transformer/race/line.json."""
import json, sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]/'loop_transformer'
sys.path.insert(0,str(ROOT))
from circuit import bend, STEP, LENGTH
WIDTH,SKIP=3.9,3                       # keep the car's edge on the road; solve every 12 m
n=len(bend)//SKIP;h=LENGTH/n
k=np.interp(np.arange(n)*h,np.arange(len(bend))*STEP,(np.roll(bend,1)+bend+np.roll(bend,-1))/3,period=LENGTH)
D=(np.roll(np.eye(n),1,axis=1)-2*np.eye(n)+np.roll(np.eye(n),-1,axis=1))/h**2
J=(np.roll(D,-1,axis=0)-D)/h            # curvature change, for a line that can be steered
A=D.T@D+250*J.T@J+1e-9*np.eye(n);b=-D.T@k-250*J.T@((np.roll(k,-1)-k)/h)
y=np.zeros(n);z=y.copy();u=y.copy();rho=2e-6
inverse=np.linalg.inv(A+rho*np.eye(n))
for _ in range(1500):                   # ADMM: smooth line on one side, road edges on the other
    y=inverse@(b+rho*(z-u));z=np.clip(y+u,-WIDTH,WIDTH);u+=y-z
line=np.interp(np.arange(len(bend))*STEP,np.arange(n)*h,z,period=LENGTH)
w=np.hanning(9);w/=w.sum()
line=np.convolve(np.r_[line[-4:],line,line[:4]],w,'valid')
(ROOT/'race/line.json').write_text(json.dumps(line.round(3).tolist()))
c=bend+(np.roll(line,-1)-2*line+np.roll(line,1))/STEP**2
print('offset',line.min().round(2),line.max().round(2),'curvature rms centre',np.sqrt((bend**2).mean()).round(5),'line',np.sqrt((c**2).mean()).round(5),'peak',abs(bend).max().round(4),abs(c).max().round(4))
