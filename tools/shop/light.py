"""Works out the light in the workshop and writes race/assets/shop-light.jpg, shop-light.bin and shop-light-low.bin.

    python tools/shop/light.py [--node NODE] [--rays 96] [--cores 8]

Needs Node 22, g++, numpy and Pillow. Run it again after every change of race/shop/room.js, kit.js or the room in tools.json: the light belongs to
the corners of the shapes in their order. A test compares their number.
"""
import argparse,subprocess,tempfile
from pathlib import Path
import numpy as np
from PIL import Image
HERE=Path(__file__).resolve().parent;ASSETS=HERE.parents[1]/'loop_transformer/race/assets';BRIGHT=8.
def smooth(p,s):
    """Gauss, with the edge repeated."""
    n=int(3*s+.5);k=np.exp(-.5*(np.arange(-n,n+1)/s)**2);k/=k.sum()
    for axis in(0,1):p=np.apply_along_axis(np.convolve,axis,np.pad(p,[(n,n) if a==axis else (0,0) for a in range(3)],'edge'),k,'valid')
    return p
def main():
    a=argparse.ArgumentParser();a.add_argument('--node',default='node');a.add_argument('--rays',type=int,default=96);a.add_argument('--cores',type=int,default=8);o=a.parse_args()
    with tempfile.TemporaryDirectory() as d:
        d=Path(d);head=subprocess.run([o.node,HERE/'solids.mjs',d/'in'],check=True,capture_output=True,text=True).stdout.split();corners,w,h,fine=int(head[1]),int(head[3]),int(head[4]),int(head[5])
        subprocess.run(['g++','-O3','-march=native','-ffast-math','-std=c++17','-pthread',HERE/'light.cpp','-o',d/'light'],check=True)
        FACES=np.fromfile(d/'in','f4')[5:5+13*int(head[2])].reshape(-1,13)[:,9:].astype(int);print(subprocess.run([d/'light',d/'in',d/'out',str(o.rays),str(o.cores)],check=True,capture_output=True,text=True).stdout.strip());e=np.fromfile(d/'out','f4').reshape(-1,2,3)
    v=e[:corners].sum(1)@[.2126,.7152,.0722];b=(np.sqrt(np.clip(v/BRIGHT,0,1))*255+.5).astype('u1').tobytes();(ASSETS/'shop-light.bin').write_bytes(b[:fine]);(ASSETS/'shop-light-low.bin').write_bytes(b[fine:])
    # The noise of the rays is taken out face by face: what other faces send on changes slowly, so it can be smoothed far more than the shadows of the lamps.
    p=e[corners:].reshape(h,w,2,3);out=np.zeros((h,w,3))
    for x,y,a,b in FACES:
        x,y,a,b=x-3,y-3,a+6,b+6;q=p[y:y+b,x:x+a];out[y:y+b,x:x+a]=smooth(q[:,:,0],1.3)+smooth(q[:,:,1],6.)
    p=np.clip(out/BRIGHT,0,1);p=np.where(p<.0031308,p*12.92,1.055*p**(1/2.4)-.055)
    Image.fromarray((p*255+.5).astype('u1')).save(ASSETS/'shop-light.jpg',quality=88,subsampling=2)
    print('light at the corners: middle %.2f, tenth %.2f, ninetieth %.2f'%tuple(np.quantile(v,[.5,.1,.9])),'| floor',round(float(out[4:964,4:1204].mean()),2),[(ASSETS/f'shop-light.{x}').stat().st_size for x in('jpg','bin')])
if __name__=='__main__':main()
