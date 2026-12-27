"""Measure the width of the Nordschleife and its guard rails in open orthophotos: loop_transformer/race/width.json.

    python tools/build_width.py FOLDER [--picture strip.ppm]

FOLDER keeps the downloaded pictures (about 220 MB), so a second run needs no network.
Pictures: Digitale Orthophotos DOP20, 0.2 m per pixel, flown on 7 September 2023,
(c) GeoBasis-DE / LVermGeoRP (2023), dl-de/by-2-0, https://www.lvermgeo.rlp.de [data processed].

1. The pictures are resampled into one strip: a row every metre along our centre line, a column every 0.1 m across.
2. On each side the best continuous line is found over the closed lap. A good edge has asphalt inside, a thin light
   line (the painted edge line) on it, and something that is not asphalt outside. A lasting light line nearer to the
   middle wins, because the one behind it is the guard rail.
3. The first thin light line outside the edge, with a shadow or grass on both sides, is the guard rail.
The road ends LINE metres outside the inner side of the painted line, where the light strip ends in the grass."""
import argparse
import json
import struct
import sys
import time
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'loop_transformer'))
import circuit

URL=('https://geo4.service24.rlp.de/wms/rp_dop20.fcgi?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS=rp_dop20&STYLES='
     '&CRS=EPSG:25832&WIDTH=600&HEIGHT=600&FORMAT=image/png;%20mode=24bit&BBOX=')
N,STATIONS=circuit.LENGTH,len(circuit.bend)
SIDE=22.                     # half width of the strip
M=round(2*SIDE*10)+1
MID=M//2
LINE=.45                     # from the inner side of the painted line to the end of the pavement, half height, median
HIDDEN=[(8780,9045,0)]       # from, to, side (0 left): the edge is under tree crowns, seen by eye; interpolated
GAP=9.                       # the rail is never put farther than this from the edge
ROOM=1.5                     # ... nor nearer

def lonlat(x,y):
    """Undo the projection of circuit.py."""
    lon,lat=circuit.raw['coordinates'][0][:2]
    return lon+x/(111320*np.cos(np.deg2rad(lat))),lat-y/111320

def utm(lon,lat):
    """ETRS89 / UTM zone 32 (EPSG:25832), Krueger series to the third order."""
    f=1/298.257222101
    n=f/(2-f)
    scale=.9996*6378137/(1+n)*(1+n*n/4+n**4/64)
    alpha=n/2-2/3*n*n+5/16*n**3,13/48*n*n-3/5*n**3,61/240*n**3
    e=2*np.sqrt(n)/(1+n)
    p,l=np.deg2rad(lat),np.deg2rad(lon-9)
    t=np.sinh(np.arctanh(np.sin(p))-e*np.arctanh(e*np.sin(p)))
    xi,eta=np.arctan2(t,np.cos(l)),np.arcsinh(np.sin(l)/np.hypot(t,np.cos(l)))
    east=eta+sum(a*np.cos(2*j*xi)*np.sinh(2*j*eta) for j,a in enumerate(alpha,1))
    north=xi+sum(a*np.sin(2*j*xi)*np.cosh(2*j*eta) for j,a in enumerate(alpha,1))
    return 5e5+scale*east,scale*north

def png(data):
    """Pixels of an 8-bit RGB or RGBA picture of 600 x 600."""
    assert data[:8]==b'\x89PNG\r\n\x1a\n'
    at,packed=8,b''
    while at<len(data):
        size,kind=struct.unpack('>I4s',data[at:at+8])
        body=data[at+8:at+8+size]
        at+=12+size
        if kind==b'IHDR':
            w,h,depth,colour,_,_,interlace=struct.unpack('>IIBBBBB',body)
            assert (w,h,depth,interlace)==(600,600,8,0) and colour in (2,6)
            c=3 if colour==2 else 4
        elif kind==b'IDAT':
            packed+=body
        elif kind==b'IEND':
            break
    raw=np.frombuffer(zlib.decompressobj().decompress(packed,h*(w*c+1)),np.uint8).reshape(h,w*c+1)
    out=np.zeros((h+1,w*c),np.uint8)
    for y in range(h):
        kind,row,up=raw[y,0],raw[y,1:],out[y]
        if kind==0:
            out[y+1]=row
        elif kind==1:
            out[y+1]=np.cumsum(row.reshape(w,c),0,dtype=np.uint8).ravel()
        elif kind==2:
            out[y+1]=row+up
        else:                # average, Paeth
            row,up,now=row.tolist(),up.tolist(),[0]*(w*c)
            for i in range(w*c):
                a,b,d=(now[i-c],up[i],up[i-c]) if i>=c else (0,up[i],0)
                if kind==3:
                    guess=(a+b)//2
                else:
                    pa,pb,pd=abs(b-d),abs(a-d),abs(a+b-2*d)
                    guess=a if pa<=pb and pa<=pd else b if pb<=pd else d
                now[i]=(row[i]+guess)&255
            out[y+1]=now
    return out[1:].reshape(h,w,c)[:,:,:3]

def frame():
    """Centre line and its right-hand normal, every metre."""
    u=np.arange(N)/circuit.STEP
    i=u.astype(int)
    f=(u-i)[:,None]
    j=(i+1)%STATIONS
    c=circuit.center
    d=np.roll(c,-1,0)-np.roll(c,1,0)
    d=d[i]*(1-f)+d[j]*f
    d/=np.linalg.norm(d,axis=1)[:,None]
    return c[i]*(1-f)+c[j]*f,np.stack([-d[:,1],d[:,0]],1)

def tile(folder,k,x,y):
    """The picture of 120 m x 120 m around station k, and its west and north borders."""
    path=folder/f'{k}.png'
    x,y=round(x*5)/5-60,round(y*5)/5-60
    if not path.exists():
        request=urllib.request.Request(URL+f'{x:.1f},{y:.1f},{x+120:.1f},{y+120:.1f}',headers={'User-Agent':'Mozilla/5.0'})
        for wait in (2,5,15,0):
            try:
                data=urllib.request.urlopen(request,timeout=60).read()
                assert data[:4]==b'\x89PNG'
                break
            except (OSError,AssertionError):
                if not wait:
                    raise
                time.sleep(wait)
        path.write_bytes(data)
    return png(path.read_bytes()).astype(np.float32),x,y+120

def survey(folder):
    """The strip: N rows x M columns x RGB."""
    P,R=frame()
    out=np.zeros((N,M,3),np.float32)
    across=(np.arange(M)-MID)*.1
    middle=utm(*lonlat(*circuit.center.T))
    def part(k):
        image,west,north=tile(folder,k,middle[0][k],middle[1][k])
        j=np.arange((k-9)*4,(k+9)*4)%N
        q=P[j][:,None]+R[j][:,None]*across[None,:,None]
        e,n=utm(*lonlat(q[...,0],q[...,1]))
        x,y=(e-west)*5-.5,(north-n)*5-.5
        xi,yi=np.floor(x).astype(int),np.floor(y).astype(int)
        assert xi.min()>=0 and yi.min()>=0 and xi.max()<599 and yi.max()<599
        x,y=(x-xi)[...,None],(y-yi)[...,None]
        out[j]=((image[yi,xi]*(1-x)+image[yi,xi+1]*x)*(1-y)+(image[yi+1,xi]*(1-x)+image[yi+1,xi+1]*x)*y).round()
    with ThreadPoolExecutor(4) as pool:            # gentle to the server
        list(pool.map(part,range(0,STATIONS,18)))
    return out

def box(x,n,axis=0):
    """Mean of n neighbours, around the lap along axis 0."""
    k=n//2
    x=np.moveaxis(x,axis,0)
    pad=(x[-k:],x,x[:k]) if axis==0 else (np.repeat(x[:1],k,0),x,np.repeat(x[-1:],k,0))
    c=np.cumsum(np.concatenate([np.zeros_like(x[:1]),*pad]),0,dtype=np.float64)
    return np.moveaxis(((c[2*k+1:]-c[:-2*k-1])/(2*k+1)).astype(np.float32),0,axis)

def median(x,reach,step=3):
    return np.median(np.stack([np.roll(x,k,0) for k in range(-reach,reach+1,step)]),0)

def total(x):
    return np.concatenate([np.zeros((N,1)),np.cumsum(x,1,dtype=np.float64)],1)

def between(c,a,b):
    """Mean over the columns a..b counted from each column, outwards."""
    i=np.arange(M)
    lo,hi=(i+a).clip(0,M),(i+b+1).clip(0,M)
    return ((c[:,hi]-c[:,lo])/np.maximum(1,hi-lo)).astype(np.float32)

def best(score,stiff):
    """The continuous line with the highest score on the closed lap; it moves at most 0.1 m per metre."""
    k=score.shape[1]
    back=np.zeros((2*N,k),np.int8)
    now=np.zeros(k,np.float32)
    wall=[-1e9]
    for t in range(2*N):
        way=np.stack([np.concatenate([wall,now[:-1]])-stiff,now,np.concatenate([now[1:],wall])-stiff])
        pick=way.argmax(0)
        now=way[pick,range(k)]+score[t%N]
        now-=now.max()
        back[t]=pick-1
    y=np.zeros(2*N,int)
    y[-1]=now.argmax()
    for t in range(2*N-1,0,-1):
        y[t-1]=y[t]+back[t,y[t]]
    return np.roll(y[N//2:N//2+N],N//2)

def trace(strip):
    """Lateral position of the inner side of both edge lines, the gap to both rails, and how clear each rail is."""
    blur=box(strip,3)
    light=blur.mean(2)
    lit=box(np.sqrt(box(light,41,1)),5)
    lit=lit/(lit+5)
    tint=np.stack([blur[...,1]-(blur[...,0]+blur[...,2])/2,blur[...,0]-blur[...,2]],2)/(light+6)[...,None]
    road=median(np.median(tint[:,MID-20:MID+21],1),15,1)
    other=box(np.minimum(3,np.hypot((tint[...,0]-road[:,None,0])/.05,(tint[...,1]-road[:,None,1])/.10)),5)
    y=(np.arange(M)-MID)*.1
    def score(light,lit,other):
        c,d=total(light),total(other)
        inside=between(c,-6,-2)
        step=((between(c,1,3)-inside)/(inside+4)).clip(-.4,.6)
        lasting=box(step,31)
        lasting[:,:MID+22]=0
        nearer=np.concatenate([np.zeros((N,9)),np.maximum.accumulate(lasting,1)[:,:-9]],1)
        change=(between(d,4,14)-between(d,-14,-2))/3
        return 1.2*box(step,3)+1.3*lit**2*change-.5*lit**2*between(d,-30,-3)/3-4*np.maximum(0,nearer-.12)
    fit=[score(x[0],x[1],x[2]) for x in ((light[:,::-1],lit[:,::-1],other[:,::-1]),(light,lit,other))]
    centre,width=np.zeros(N),np.full(N,8.4)
    for weight,reach in ((.05,45),(.07,30),(.07,30)):
        edge=[]
        for sign,s in zip((-1,1),fit):
            want=sign*centre+width/2
            s=s-weight*np.minimum(4,(y[None]-want[:,None])**2)-50*((y<1.2)|(y>13))
            edge.append(sign*(best(s,.35)-MID)*.1)
        left,right=edge
        centre=box(median((left+right)/2,reach)[:,None],21)[:,0]
        width=box(median(right-left,reach)[:,None],21)[:,0]
    gap,clear=[],[]
    row=np.arange(N)[:,None]
    off=np.arange(14,140)
    for sign,edge in ((-1,left),(1,right)):
        c=total(light if sign>0 else light[:,::-1])
        around=(between(c,-6,-3)+between(c,3,6))/2
        ridge=((between(c,-1,1)-around)/(around+5)).clip(-.3,1)
        at=(np.round(sign*edge*10).astype(int)[:,None]+MID+off).clip(0,M-1)
        ridge=box(ridge[row,at],5)
        nearer=np.concatenate([np.zeros((N,8)),np.maximum.accumulate(box(ridge,31),1)[:,:-8]],1)
        k=best(ridge-np.maximum(0,nearer-.10)-.0004*off,.12)
        gap.append(off[k]*.1)
        clear.append(box(ridge,41)[row[:,0],k])
    return np.array([left,right]),np.array(gap),np.array(clear)

def bridge(x,good):
    """Linear over the places that cannot be seen."""
    i=np.flatnonzero(good)
    return np.interp(np.arange(len(x)),np.r_[i[-1]-len(x),i,i[0]+len(x)],np.r_[x[i[-1]],x[i],x[i[0]]])

def gentle(x,slope):
    """The largest curve below x with at most this slope, on the closed lap."""
    x=np.r_[x,x,x]
    for k in range(1,len(x)):
        x[k]=min(x[k],x[k-1]+slope)
    for k in range(len(x)-2,-1,-1):
        x[k]=min(x[k],x[k+1]+slope)
    return x[len(x)//3:2*len(x)//3]

def build(edge,gap,clear):
    edge=edge.copy()
    for a,b,side in HIDDEN:
        good=np.ones(N,bool)
        good[a:b]=False
        edge[side]=bridge(edge[side],good)
    half=median((edge[1]-edge[0])/2+LINE,21)               # shades and joints shorter than 20 m do not count
    half=gentle(box(half[:,None],21)[:,0],.03)
    stations=np.arange(0,N,circuit.STEP)
    out={'half':half[stations]}
    seen=[]
    for side,name in enumerate(('left','right')):
        good=clear[side]>.05
        seen.append(good.mean())
        room=bridge(gap[side]-LINE,good).clip(ROOM,GAP)
        # Inside a bend the rail must stay well before the centre of the bend.
        out[name]=gentle(box((half+room)[:,None],9)[:,0],.10)[stations]
        out[name]=np.maximum(out[name],out['half']+ROOM)
    return {k:v.round(2) for k,v in out.items()},seen

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('--picture',type=Path,help='also write the strip with the lines found, 1300 m per row')
    args=parser.parse_args()
    args.folder.mkdir(parents=True,exist_ok=True)
    strip=survey(args.folder)
    edge,gap,clear=trace(strip)
    data,seen=build(edge,gap,clear)
    hidden=sum(b-a for a,b,_ in HIDDEN)
    source=('Measured in the open orthophotos DOP20 of Rhineland-Palatinate (0.2 m per pixel, flown on 7 September 2023), '
            '(c) GeoBasis-DE / LVermGeoRP (2023), dl-de/by-2-0, https://www.lvermgeo.rlp.de [data processed], '
            'along the centre line of OpenStreetMap. Tarmac: both painted edge lines traced over the whole lap, median over 41 m; '
            f'interpolated only at {", ".join(f"{a}-{b} m" for a,b,_ in HIDDEN)} on one side (tree crowns). '
            f'Rails: seen along {100*seen[0]:.0f} % (left) and {100*seen[1]:.0f} % (right) of the lap, interpolated between; '
            f'kept {ROOM:g} to {GAP:g} m from the tarmac with a slope of at most 0.1. The real road wanders up to 1.8 m around '
            'that centre line; here it is centred on it. Built by tools/build_width.py.')
    out=Path(circuit.__file__).with_name('race')/'width.json'
    out.write_text(json.dumps({'source':source,**{k:v.tolist() for k,v in data.items()}},separators=(',',':'))+'\n')
    w=2*data['half']
    print('width: mean %.2f m, 5 %% %.2f, median %.2f, 95 %% %.2f, least %.2f, most %.2f'%(w.mean(),*np.percentile(w,[5,50,95,0,100])))
    for name in ('left','right'):
        g=data[name]-data['half']
        print(f'{name} rail: {np.percentile(g,[5,50,95]).round(1)} m from the tarmac')
    starts=[*(a for a,_ in circuit.sections),N]
    for (a,name),b in zip(circuit.sections,starts[1:]):
        i=slice(int(a)//4,max(int(a)//4+1,int(b)//4))
        print(f'{name:18s} {int(a):6d} m  width {w[i].mean():5.2f} ({w[i].min():.2f}-{w[i].max():.2f})  rails {(data["left"]-data["half"])[i].mean():.1f} / {(data["right"]-data["half"])[i].mean():.1f}')
    if args.picture:
        rows=[]
        for s in range(0,N,1300):
            j=np.arange(s,s+1300)%N
            v=strip[j].copy()
            for line,colour in ((edge[0],(255,0,0)),(edge[1],(255,255,0)),(edge[0]-gap[0],(0,255,255)),(edge[1]+gap[1],(0,255,255))):
                v[np.arange(1300),(np.round(line[j]*10).astype(int)+MID).clip(0,M-1)]=colour
            rows+=[v.transpose(1,0,2),np.zeros((8,1300,3))]
        v=np.concatenate(rows).astype(np.uint8)
        args.picture.write_bytes(b'P6 %d %d 255\n'%(v.shape[1],v.shape[0])+v.tobytes())
