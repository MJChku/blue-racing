"""A puddle the player sees must be the puddle the tyre meets: the depth under the tyres against the page's shader, at ten places and 2,000 more."""
import json,random,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
import numpy as np
from circuit import LENGTH
from weather import Weather
r=random.Random(4);w=Weather('Rain',1);rows=[]
for n in range(2010):
    if n%10==0:w.water,w.rain=r.uniform(.2,2.6),r.uniform(0,1)
    s,y=r.uniform(0,LENGTH-1),r.uniform(-5.9,5.9)
    if n<10:s,y=max(((s+d,e) for d in np.arange(0,40,1.) for e in np.arange(-5,5,.5)),key=lambda p:w.at(*p)) if n%2 else (s,y)      # half of the ten in a puddle
    rows.append(dict(along=float(s),y=float(y),line=float(np.interp(s,np.arange(len(w.middle))*4.,w.middle)),water=w.water,rain=w.rain,depth=w.at(s,y),show=n<10))
sys.exit(subprocess.run(['node',str(Path(__file__).with_suffix('.mjs'))],input=json.dumps(rows),text=True).returncode)
