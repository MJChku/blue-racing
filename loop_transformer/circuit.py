"""Resample OpenStreetMap's Nordschleife centerline at 4 m intervals."""
import json
from pathlib import Path
import numpy as np

LENGTH=20832
STEP=4
raw=json.loads(Path(__file__).with_name('race').joinpath('nordschleife.json').read_text())
xy=np.array(raw['coordinates'])
xy=(xy-xy[0])*[111320*np.cos(np.deg2rad(xy[0,1])),-111320]
xy=np.vstack((xy,xy[0]))
dist=np.r_[0,np.linalg.norm(np.diff(xy,axis=0),axis=1).cumsum()]
dist*=LENGTH/dist[-1]
s=np.arange(0,LENGTH,STEP)
px=np.stack([np.interp(s,dist,col) for col in xy.T],axis=1)
def smooth(x,n):
    return sum(np.roll(x,k,axis=0) for k in range(-n,n+1))/(2*n+1)
delta=np.roll(px,-2,axis=0)-np.roll(px,2,axis=0)
heading=np.arctan2(delta[:,1],delta[:,0])
center=smooth(smooth(px,2),2)
bend=np.angle(np.exp(1j*(np.roll(heading,-1)-np.roll(heading,1))))/(2*STEP)
bend=smooth(smooth(bend,2),2).clip(-.046,.046)
# Height above sea level every 4 m; see tools/build_terrain.py.
_profile=Path(__file__).with_name('race')/'elevation.json'
height=np.array(json.loads(_profile.read_text())['height']) if _profile.exists() else np.zeros(len(s))
slope=(np.roll(height,-1)-np.roll(height,1))/(2*STEP)
crest=smooth((np.roll(slope,-2)-np.roll(slope,2))/(4*STEP),3)
# Racing line: offset from the centre, its heading and its curvature; see tools/build_line.py.
_line=Path(__file__).with_name('race')/'line.json'
line=np.array(json.loads(_line.read_text())) if _line.exists() else np.zeros(len(s))
drift=(np.roll(line,-1)-np.roll(line,1))/(2*STEP)
arc=smooth(bend/(1-bend*line)+(np.roll(line,-1)-2*line+np.roll(line,1))/STEP**2,1)
# Half the width of the tarmac and the distance of each rail from the centre line, in metres, every 4 m; see tools/build_width.py.
_width=json.loads(Path(__file__).with_name('race').joinpath('width.json').read_text())
half,rail_left,rail_right=(np.array(_width[k],float) for k in ('half','left','right'))
# Width of the banked concrete lane, measured in the same pictures: the Karussell, then the Mini-Karussell.
# It begins LIP metres inside the tarmac edge on the low side; above it the road is level.
LIP=.7
lane=np.where(s<15000,3.1,3.5)
sections=[(round(dist[i]),name) for name,i in raw['sections'].items()]
def section(position):
    return next((name for d,name in reversed(sections) if d<=position%LENGTH),'T13')
def index(position):
    return int(position%LENGTH//STEP)%len(bend)
def circuit():
    return dict(length=LENGTH,path=px[::5].round(1).tolist(),curve=bend.round(6).tolist(),sections=sections,
                center=center.round(2).tolist(),height=height.round(2).tolist(),line=line.tolist(),
                half=half.tolist(),rail=[rail_left.tolist(),rail_right.tolist()],
                lane=lane.tolist(),lip=LIP)
