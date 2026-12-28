"""Where trees really stand around the circuit, for the scenery: python tools/build_forest.py folder osm.json

Reads the open orthophotos of Rhineland-Palatinate (the ones tools/build_width.py measures the road in) at 1 m per pixel, about twenty pictures,
and the woodland of OpenStreetMap (Overpass: landuse=forest, natural=wood, scrub and tree_row with geometry). Both are kept in `folder`.
Crowns are darker than grass and rough at a scale of metres. A place counts as wooded where the picture says so; the map only decides doubtful places.
Writes loop_transformer/race/assets/wood.webp, 5 m a pixel on the grid of terrain.bin: red the cover with trees, green the share of conifers.
(c) GeoBasis-DE / LVermGeoRP (2023), dl-de/by-2-0, https://www.lvermgeo.rlp.de [data processed]. (c) OpenStreetMap contributors, ODbL 1.0.
"""
import io,json,struct,sys,time,urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'loop_transformer')]
from build_width import lonlat,utm,URL
import circuit
CELL=5;SIZE=2000

def grid():
    d=(ROOT/'loop_transformer/race/assets/terrain.bin').read_bytes();nx,nz,cell,_=struct.unpack('<4i',d[:16]);ox,oz=struct.unpack('<2f',d[16:24]);return ox,oz,(nx-1)*cell,(nz-1)*cell

def fetch(folder,e,n):
    path=folder/f'{e}-{n}.jpg'
    if not path.exists():
        url=URL.replace('WIDTH=600&HEIGHT=600',f'WIDTH={SIZE}&HEIGHT={SIZE}').replace('image/png;%20mode=24bit','image/jpeg')+f'{e},{n},{e+SIZE},{n+SIZE}'
        for wait in (3,10,30,0):
            try:
                data=urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=120).read();assert data[:2]==b'\xff\xd8';break
            except (OSError,AssertionError):
                if not wait:raise
                time.sleep(wait)
        path.write_bytes(data)
    return e,n,np.asarray(Image.open(path).convert('RGB'))

def box(x,r):
    """Mean over (2r+1)^2 pixels."""
    for axis in (0,1):
        c=np.cumsum(np.concatenate([np.repeat(np.take(x,[0],axis),r+1,axis),x,np.repeat(np.take(x,[-1],axis),r,axis)],axis),axis,dtype='f8')
        x=(np.take(c,np.arange(2*r+1,c.shape[axis]),axis)-np.take(c,np.arange(c.shape[axis]-2*r-1),axis))/(2*r+1)
    return x.astype('f4')

def mapped(osm,ox,oz,w,h,scale):
    """Woodland of the map as a picture."""
    lon0,lat0=circuit.raw['coordinates'][0][:2];kx=111320*np.cos(np.deg2rad(lat0));img=Image.new('L',(int(w/scale),int(h/scale)));d=ImageDraw.Draw(img)
    at=lambda g:[(((p['lon']-lon0)*kx-ox)/scale,(-(p['lat']-lat0)*111320-oz)/scale) for p in g]
    outer,inner=[],[]
    for e in osm['elements']:
        if e['type']=='way':(outer if e['geometry'][0]==e['geometry'][-1] else []).append(at(e['geometry']));continue
        for role,bag in (('outer',outer),('inner',inner)):
            open_=[[(q['lon'],q['lat']) for q in m['geometry'] if q] for m in e.get('members',[]) if m.get('role')==role and m.get('geometry')]
            while open_:                                       # join the pieces of a ring
                r=open_.pop()
                while r[0]!=r[-1]:
                    k=next((i for i,x in enumerate(open_) if r[-1] in (x[0],x[-1])),None)
                    if k is None:break
                    x=open_.pop(k);r+=x[1:] if x[0]==r[-1] else x[-2::-1]
                bag.append(at([dict(lon=a,lat=b) for a,b in r]))
    for g in outer:
        if len(g)>2:d.polygon(g,fill=255)
    for g in inner:
        if len(g)>2:d.polygon(g,fill=0)
    return np.asarray(img,'f4')/255

def main(folder,osm):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True);ox,oz,w,h=grid();q=2                 # work at 2 m
    X,Z=np.meshgrid(ox+(np.arange(int(w/q))+.5)*q,oz+(np.arange(int(h/q))+.5)*q);e,n=utm(*lonlat(X,Z));rgb=np.zeros((*X.shape,3),'f4');rough=np.zeros(X.shape,'f4')
    tiles=[(a,b) for a in range(int(e.min()//SIZE)*SIZE,int(e.max())+1,SIZE) for b in range(int(n.min()//SIZE)*SIZE,int(n.max())+1,SIZE)];print(len(tiles),'pictures',flush=True)
    with ThreadPoolExecutor(2) as pool:
        for a,b,img in pool.map(lambda t:fetch(folder,*t),tiles):
            ok=(e>=a)&(e<a+SIZE)&(n>=b)&(n<b+SIZE);j,i=(b+SIZE-n[ok]).astype(int).clip(0,SIZE-1),(e[ok]-a).astype(int).clip(0,SIZE-1);x=img.astype('f4')/255;l=x@np.array([.3,.6,.1],'f4');s=np.sqrt(np.maximum(0,box(l*l,4)-box(l,4)**2))
            rgb[ok]=np.stack([box(x[...,k],1) for k in range(3)],-1)[j,i];rough[ok]=s[j,i]
    np.savez_compressed(folder/'work.npz',rgb=rgb,rough=rough);l=box(rgb@np.array([.3,.6,.1],'f4'),4);green=box(rgb[...,1]-.5*(rgb[...,0]+rgb[...,2]),4);wood=mapped(json.loads(Path(osm).read_text()),ox,oz,w,h,q)[:X.shape[0],:X.shape[1]]
    np.savez_compressed(folder/'terms.npz',l=l,green=green,rough=rough,wood=wood);print({k:np.percentile(v[wood>.5],[5,25,50,75,95]).round(3).tolist()+np.percentile(v[wood<.5],[5,25,50,75,95]).round(3).tolist() for k,v in dict(l=l,green=green,rough=rough).items()})
    dark=np.clip((T_LIGHT-l)/.06,-1,1);coarse=np.clip((rough-T_ROUGH)/.02,-1,1);score=dark+coarse+.7*(2*wood-1);cover=box(np.clip(score*.6+.5,0,1),2)
    pine=np.clip((.30-l)/.06,0,1)*np.clip((.035-green)/.02,0,1);pine=box(pine,6)
    r=CELL/q;size=(int(w/CELL),int(h/CELL));small=[np.asarray(Image.fromarray(c.astype('f4')).resize(size,Image.BOX)) for c in (cover,pine)]
    out=np.dstack([small[0],small[1],small[0]*0]);Image.fromarray((out.clip(0,1)*255+.5).astype('uint8')).save(ROOT/'loop_transformer/race/assets/wood.webp',quality=38,method=6);print('cover',cover.mean(),'pine',pine.mean(),size)
T_LIGHT,T_ROUGH=.36,.055
if __name__=='__main__':main(*sys.argv[1:])
