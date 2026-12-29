"""A puddle the player sees must be the puddle the tyre meets: the depth under the tyres against the page's shader, at ten places and 2,000 more."""
import json,random,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
import numpy as np
from circuit import LENGTH,half
from racing import Weather
from circuit import line
r=random.Random(4);w=Weather('Rain',1);rows=[]
for n in range(2010):
    if n%10==0:w.water,w.rain=r.uniform(.2,2.6),r.uniform(0,1)
    width=lambda s:float(np.interp(s,np.arange(len(half)+1)*4.,np.r_[half,half[0]]))
    s=r.uniform(0,LENGTH-41);y=r.uniform(-.98,.98)*width(s)
    if n<10:s,y=max(((s+d,e) for d in np.arange(0,40,1.) for e in np.arange(-4,4,.5) if abs(e)<width(s+d)),key=lambda p:w.at(*p)) if n%2 else (s,y)      # half of the ten in a puddle
    rows.append(dict(along=float(s),y=float(y),line=float(np.interp(s,np.arange(len(line)+1)*4.,np.r_[line,line[0]])),half=width(s),water=w.water,rain=w.rain,depth=w.at(s,y),show=n<10))
sys.exit(subprocess.run(['node',str(Path(__file__).with_suffix('.mjs'))],input=json.dumps(rows),text=True).returncode)
