"""Build the elevation profile and the terrain grid from public Terrarium tiles.

python tools/build_terrain.py <tile cache directory>
Writes loop_transformer/race/elevation.json and race/assets/terrain.bin.
"""
import json, math, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]/'loop_transformer'
sys.path.insert(0,str(ROOT))
from circuit import raw, px, center

ZOOM,CELL,MARGIN=14,20,1300
URL='https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{}/{}/{}.png'
cache=Path(sys.argv[1]); cache.mkdir(parents=True,exist_ok=True)
lon0,lat0=raw['coordinates'][0]
KX=111320*math.cos(math.radians(lat0))

def pixel(x,z):
    lon,lat=lon0+x/KX,np.radians(lat0-z/111320)
    n=2**ZOOM*256
    return (lon+180)/360*n,(1-np.arcsinh(np.tan(lat))/math.pi)/2*n
lo=px.min(0)-MARGIN; hi=px.max(0)+MARGIN
u0,v0=pixel(*lo); u1,v1=pixel(*hi)
tx=range(int(u0//256),int(u1//256)+1); ty=range(int(v0//256),int(v1//256)+1)
def tile(t):
    f=cache/f'{ZOOM}-{t[0]}-{t[1]}.png'
    if not f.exists():f.write_bytes(urllib.request.urlopen(URL.format(ZOOM,*t),timeout=30).read())
    a=np.asarray(Image.open(f).convert('RGB')).astype(float)
    return t,a[...,0]*256+a[...,1]+a[...,2]/256-32768
dem=np.zeros((len(ty)*256,len(tx)*256))
with ThreadPoolExecutor(8) as pool:
    for (x,y),a in pool.map(tile,[(x,y) for x in tx for y in ty]):
        dem[(y-ty[0])*256:(y-ty[0]+1)*256,(x-tx[0])*256:(x-tx[0]+1)*256]=a
def sample(x,z):
    u,v=pixel(x,z); u=u-tx[0]*256-.5; v=v-ty[0]*256-.5
    i,j=np.floor(u).astype(int),np.floor(v).astype(int); a,b=u-i,v-j
    return (dem[j,i]*(1-a)+dem[j,i+1]*a)*(1-b)+(dem[j+1,i]*(1-a)+dem[j+1,i+1]*a)*b

# The model is about 30 m wide per sample, so remove bumps shorter than that.
h=sample(*center.T)
kernel=np.exp(-.5*(np.arange(-60,61)/17)**2); kernel/=kernel.sum()
h=np.convolve(np.r_[h[-60:],h,h[:60]],kernel,'valid')
base=math.floor(dem.min())
(ROOT/'race/elevation.json').write_text(json.dumps(dict(
    source='Terrain Tiles (Mapzen, AWS Open Data); Europe data produced using Copernicus data funded by the European Union - EU-DEM layers',
    height=h.round(2).tolist())))
nx,nz=(np.ceil((hi-lo)/CELL)+1).astype(int)
gx,gz=np.meshgrid(lo[0]+np.arange(nx)*CELL,lo[1]+np.arange(nz)*CELL)
grid=((sample(gx,gz)-base)*50).round().astype('<u2')
out=ROOT/'race/assets'; out.mkdir(exist_ok=True)
(out/'terrain.bin').write_bytes(np.array([nx,nz,CELL,base],'<i4').tobytes()+lo.astype('<f4').tobytes()+grid.tobytes())
g=(np.roll(h,-1)-np.roll(h,1))/8
print('height',h.min().round(1),h.max().round(1),'grade %',(100*g.min()).round(1),(100*g.max()).round(1),'grid',nx,nz)
