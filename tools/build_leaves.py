"""Paint the sprays of leaves, needles, ferns and grass that the forest is made of, from photographed leaves.

python tools/build_leaves.py downloads tools/grass.webp loop_transformer/race/assets
downloads: LeafSet014, 016, 022, 024 (ambientCG, CC0, 1K-PNG, unpacked in acg/NAME) and fir_tree_01 twig, fern_02, nettle_plant (Poly Haven, CC0, 2k, in ph/).
Writes leaves.webp (colour and cover) and leaves-n.webp (the way each leaf faces: x right, y up; blue: how deep it lies in the spray), 4 x 4 cells:
 0-3 beech; 4-5 hazel, 6-7 spruce; 8 four fronds of fern, 9 nettles, 10-11 grass; 12-13 beech from afar, 14 spruce from afar, 15 bramble.
Sprays hang from the middle of the lower edge of their cell; those from afar are round.
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image,ImageFilter
S=1024                                                    # a cell while painting; 512 in the file
D,GRASS,OUT=Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3])
lin=lambda c:c**2.2
def load(p,mode):
    im=Image.open(p)
    if mode=='L' and im.mode.startswith('I'):im=im.point(lambda v:v/257)
    return im.convert(mode)
def tame(q,m):
    """Brightness and hue relative to the piece's own mean, so that a base colour decides both; a third of the hue of the scan stays."""
    w=m if m.ndim==3 else m[...,None];c=(q*w).sum((0,1))/w.sum();g=c.sum()/3;return q/np.maximum(1e-3,g*(c/g)**.8)
def pieces(name):
    """The single leaves of a scan, upright, with their stalks at the bottom: [H,W,4] in linear light, normalised to mean brightness 1."""
    f=D/'acg'/name;c=np.asarray(load(f/f'{name}_1K-PNG_Color.png','RGB'),'f4')/255;a=np.asarray(load(f/f'{name}_1K-PNG_Opacity.png','L'),'f4')/255
    small=np.asarray(Image.fromarray((a*255).astype('u1')).resize((128,128)))>90;lab=np.zeros(small.shape,int);n=0
    for y,x in np.argwhere(small):
        if lab[y,x]:continue
        n+=1;stack=[(y,x)];lab[y,x]=n
        while stack:
            j,i=stack.pop()
            for q,r in ((j+1,i),(j-1,i),(j,i+1),(j,i-1)):
                if 0<=q<128 and 0<=r<128 and small[q,r] and not lab[q,r]:lab[q,r]=n;stack.append((q,r))
    out=[];k=a.shape[0]/128
    for v in range(1,n+1):
        j,i=np.nonzero(lab==v)
        if len(j)<250:continue
        b=[int(max(0,(j.min()-2)*k)),int((j.max()+3)*k),int(max(0,(i.min()-2)*k)),int((i.max()+3)*k)];q=lin(c[b[0]:b[1],b[2]:b[3]]);m=a[b[0]:b[1],b[2]:b[3],None];q=tame(q,m);out.append(np.dstack([q,m]))
    return out
def cut(img,x0,y0,x1,y1):return img[y0:y1,x0:x1].copy()

class Sheet:
    """A cell: premultiplied colour, cover, facing and depth. Later pieces lie in front."""
    def __init__(s,w=S,h=S):s.c=np.zeros((h,w,3),'f4');s.a=np.zeros((h,w,1),'f4');s.n=np.zeros((h,w,2),'f4');s.d=np.zeros((h,w,1),'f4')
    def put(s,tex,x,y,angle,length,squash,colour,face,depth,anchor=1.,shade=None):
        """Lay a piece with its foot at x,y (y down). angle: 0 up, positive to the right. squash: how narrow it looks because it is turned."""
        h,w=tex.shape[:2];k=length/h;ca,sa=np.cos(angle),np.sin(angle);R=int(length*1.25)+3;H,W=s.a.shape[:2];x0,x1,y0,y1=max(0,int(x-R)),min(W,int(x+R)),max(0,int(y-R)),min(H,int(y+R))
        if x1<=x0 or y1<=y0:return
        X,Y=np.meshgrid(np.arange(x0,x1)-x,np.arange(y0,y1)-y);u=(X*ca+Y*sa)/(k*max(.12,squash))+w/2;v=(-X*sa+Y*ca)/k+h*anchor;ok=(u>=0)&(u<w-1)&(v>=0)&(v<h-1)
        if not ok.any():return
        step=max(1,int(.5/k));i,j=u[ok].astype(int),v[ok].astype(int);small=tex
        if step>1:                                      # smaller copy for small leaves
            q=Image.fromarray((tex[...,3]*255).astype('u1')).resize((max(2,w//step),max(2,h//step)),Image.BOX);col=np.stack([np.asarray(Image.fromarray(tex[...,c]).resize(q.size,Image.BOX)) for c in range(3)],-1);small=np.dstack([col,np.asarray(q,'f4')/255]);i,j=(i/step).astype(int).clip(0,q.size[0]-1),(j/step).astype(int).clip(0,q.size[1]-1)
        t=small[j,i];a=t[:,3:4]*1.;col=t[:,:3]*colour
        if shade is not None:col=col*shade(u[ok]/w-.5,1-v[ok]/h)[:,None]
        yy,xx=np.nonzero(ok);yy+=y0;xx+=x0;s.c[yy,xx]=s.c[yy,xx]*(1-a)+col*a;s.a[yy,xx]=s.a[yy,xx]*(1-a)+a;s.n[yy,xx]=s.n[yy,xx]*(1-a)+np.array(face)*a;s.d[yy,xx]=s.d[yy,xx]*(1-a)+depth*a
    def wood(s,path,r0,r1,colour):
        p=np.asarray(path,float);n=int(np.linalg.norm(np.diff(p,axis=0),axis=1).sum())+2;t=np.linspace(0,len(p)-1,n);q=np.stack([np.interp(t,np.arange(len(p)),p[:,k]) for k in (0,1)],1);H,W=s.a.shape[:2]
        for (x,y),r in zip(q,np.linspace(r0,r1,n)):
            i0,i1,j0,j1=int(x-r),int(x+r)+2,int(y-r),int(y+r)+2
            for j in range(max(0,j0),min(H,j1)):
                for i in range(max(0,i0),min(W,i1)):
                    e=(i-x)/max(r,.7)
                    if abs(e)<1:s.c[j,i]=np.array(colour)*(.7+.5*e);s.a[j,i]=1;s.n[j,i]=(e,0);s.d[j,i]=.6
    def paste(s,o,x,y,size,angle,bright,depth):
        """Another sheet, small, as a piece of this one."""
        t=np.dstack([o.c/np.maximum(o.a,1e-4),o.a]);s.put(t,x,y,angle,size,1.,np.array(bright),(np.sin(angle)*.5,np.cos(angle)*.3),depth,.96)

def spray(rng,leaves,base,leaf,twigs,spread,droop,trans=.12,reach=.93,gap=.52):
    """A bough seen from its upper side: a stem from the lower edge, side twigs in two rows, leaves alternating along every twig."""
    s=Sheet();foot=np.array([S/2,S-6.]);length=S*reach
    stem=lambda t:foot+np.array([np.sin(t*2.2+bend)*S*.035-np.sin(bend)*S*.035,-t*length*(1-.05*t)]);bend=rng.uniform(-1,1);jobs=[];tw=[]
    for k in range(twigs):
        t=.10+.88*k/(twigs-1);side=1 if k%2 else -1;q=stem(t);a=side*rng.uniform(.62,1.05)*(1-.55*t);l=S*spread*np.sin(np.pi*min(1,t*.72+.24))**.8*rng.uniform(.75,1.12);tw.append((q,a,l))
    tw.append((stem(.80),0.,S*.17))
    for q,a,l in tw:
        d=np.array([np.sin(a),-np.cos(a)]);pts=[q+d*l*u+np.array([0,droop*l*u*u]) for u in np.linspace(0,1,7)];s.wood(pts,3.4,1.2,[.055,.040,.026]);n=max(3,int(l/(leaf*gap)))
        for i in range(n):
            u=(i+.6)/n;p=np.array([np.interp(u*6,np.arange(7),[z[c] for z in pts]) for c in (0,1)]);b=a+(1 if i%2 else -1)*rng.uniform(.55,1.25)*(1-.75*u**3);jobs.append((rng.uniform(),p,b,u))
    s.wood([stem(t) for t in np.linspace(0,1,12)],7,2,[.060,.045,.030])
    for z,p,b,u in sorted(jobs,key=lambda j:j[0]):
        tilt=rng.normal(0,.55,2);squash=np.cos(np.clip(tilt[0],-1.25,1.25))*.96;light=(.62+.42*z)*rng.uniform(.80,1.20);hue=rng.normal(0,.10);c=np.array(base)*light*np.array([1+hue*1.5,1+hue*.25,1-hue]);l=leaf*rng.uniform(.78,1.18)
        s.put(leaves[rng.integers(len(leaves))],p[0],p[1],b,l,squash,c,(np.sin(tilt[0])*np.cos(b)*.9,np.sin(tilt[1])*.6+np.sin(tilt[0])*np.sin(b)*.6),z,shade=lambda x,y,t=tilt[0]:1+.22*np.sign(x)*np.sign(t)*min(1,abs(t)))
    return s

def bough(rng,twigs,base,rows=11,wide=.36):
    """A spruce branch: flat twigs left and right of a stem, longest below the middle."""
    s=Sheet();foot=np.array([S/2,S-4.]);bend=rng.uniform(-.6,.6);stem=lambda t:foot+np.array([np.sin(t*2+bend)*30-np.sin(bend)*30,-t*S*.80]);s.wood([stem(t) for t in np.linspace(0,1,10)],7,2,[.045,.032,.022]);jobs=[]
    for k in range(rows*2):
        t=.03+.92*(k//2+rng.uniform(0,.7))/rows;side=1 if k%2 else -1;jobs.append((rng.uniform(),stem(t),side*rng.uniform(.80,1.22)*(1-.5*t),S*wide*np.sin(np.pi*min(1,t*.70+.27))**.7*rng.uniform(.85,1.2)))
    jobs.append((1.,stem(.72),0.,S*.31))
    for z,p,a,l in sorted(jobs,key=lambda j:j[0]):s.put(twigs[rng.integers(len(twigs))],p[0],p[1],a,l,rng.uniform(.75,1.05),np.array(base)*(.62+.5*z)*rng.uniform(.85,1.15),(np.sin(a)*.5,.35),z,.985)
    return s

def mass(rng,parts,count,bright=1.,flat=.8):
    """Many small sprays in a round clump, darker at the back: what a crown shows from thirty metres on."""
    s=Sheet();jobs=[]
    for k in range(count):
        a=rng.uniform(0,2*np.pi);r=rng.uniform(0,1)**.62*S*.25;jobs.append((rng.uniform(),S/2+np.cos(a)*r,S/2+S*.10+np.sin(a)*r*flat,np.sin(a+np.pi/2)*0+np.arctan2(np.cos(a),-np.sin(a)*.9)*rng.uniform(.4,1.)+rng.normal()*.35))
    for z,x,y,a in sorted(jobs,key=lambda j:j[0]):b=(.50+.62*z)*(1.12-.28*y/S)*bright*rng.uniform(.88,1.12);s.paste(parts[rng.integers(len(parts))],x,y,S*rng.uniform(.26,.36),a,(b*rng.uniform(.93,1.07),b,b*.97),z)
    return s

def bleed(rgb,a):
    acc,w=rgb*a,a.copy();out=rgb.copy();have=a>.03
    for k in range(1,9):
        t=2**k;A,B=(z.reshape(z.shape[0]//t,t,z.shape[1]//t,t,-1).mean((1,3)).repeat(t,0).repeat(t,1) for z in (acc,w));ok=(~have)&(B>1e-4);out=np.where(ok,A/np.maximum(B,1e-6),out);have=have|ok
    return np.where(have,out,acc.sum((0,1))/max(1e-6,w.sum()))

if __name__=='__main__':
    r=np.random.default_rng(3);beech=pieces('LeafSet024');horn=pieces('LeafSet014');oak=pieces('LeafSet016');long_=pieces('LeafSet022');print(len(beech),len(horn),len(oak),len(long_))
    def plate(n):c=lin(np.asarray(load(D/'ph'/f'{n}_diff_2k.png','RGB'),'f4')/255);return np.dstack([c,np.asarray(load(D/'ph'/f'{n}_alpha_2k.png','L'),'f4')/255])
    def even(t):m=t[...,3:4];q=tame(t[...,:3],m);return np.dstack([q,t[...,3]])
    fir=plate('fir_tree_01_twig');twigs=[even(cut(fir,*b)) for b in ((640,880,1330,1580),(1310,870,2000,1690),(1330,80,1960,760),(390,70,880,650))]
    fern=plate('fern_02');fronds=[even(cut(fern,*b)) for b in ((230,200,520,1960),(680,40,960,1560),(1060,30,1400,980),(1440,210,1760,1800))];nettle=plate('nettle_plant');nl=[even(cut(nettle,*b)) for b in ((30,60,420,520),(700,140,1130,640),(930,60,1180,320),(780,1230,1250,1700),(1010,680,1370,1150))]
    B=[.052,.088,.026];cells=[spray(r,beech,B,64,25,.47,.10,gap=.42),spray(r,beech,B,60,27,.50,.05,gap=.42),spray(r,beech,np.array(B)*[1.15,1.05,.9],66,22,.45,.14,gap=.44),spray(r,beech,np.array(B)*[.92,.97,1.1],58,23,.44,.18,gap=.52)]
    cells+=[spray(r,horn+beech,np.array([.062,.096,.028]),94,17,.46,.08,gap=.44),spray(r,horn+long_[2:],np.array([.054,.088,.030]),100,15,.45,.05,gap=.44),bough(r,twigs[:3],[.030,.046,.026],13,.40),bough(r,twigs[1:3],[.033,.047,.025],12,.42)]
    s=Sheet()
    for k,f in enumerate(fronds):s.put(f,S/8+k*S/4,S-4,0,S*.97,min(1.,(S/4-10)/(f.shape[1]*S*.97/f.shape[0])),np.array([.046,.082,.018])*(1+.12*r.normal()),(0,.5),.8,1.)
    cells.append(s);s=Sheet()
    for k in range(9):
        x=S*(.14+.72*(k+.5)/9)+r.normal()*20;h=S*r.uniform(.55,.95);lean=r.normal()*.10;s.wood([(x+lean*h*t*t,S-h*t) for t in np.linspace(0,1,7)],5,2,[.05,.065,.022])
        for i in range(11):
            t=.18+.80*i/10
            for side in (-1,1):s.put(nl[r.integers(len(nl))],x+lean*h*t*t,S-h*t,side*r.uniform(1.0,1.8)*(1-.35*t),S*.17*(1.15-.55*t)*r.uniform(.8,1.2),r.uniform(.5,1),np.array([.046,.080,.022])*r.uniform(.7,1.25)*(.55+.55*t),(side*.4,.5),t)
    cells.append(s);g=np.asarray(Image.open(GRASS).convert('RGBA').resize((S,S*2)),'f4')/255
    for k in range(2):
        s=Sheet()
        for i in range(7 if k else 5):
            q=g[:,::-1] if i%2 else g;m=np.dstack([lin(q[...,:3]),q[...,3]]);w=m[...,3:4];m[...,:3]=tame(m[...,:3],w).clip(0,2.2);s.put(m,S*(.22+.56*(i+.5)/(7 if k else 5)),S-1,r.normal()*.10,S*r.uniform(.72,.98),r.uniform(.45,.62),np.array([[.074,.088,.030],[.118,.108,.050]][k])*r.uniform(.8,1.2),(r.normal()*.3,.7),i/6)
        if k:
            for i in range(26):
                x=S*r.uniform(.12,.88);h=S*r.uniform(.6,.97);lean=r.normal()*.16;p=[(x+lean*h*t*t,S-h*t) for t in np.linspace(0,1,6)];s.wood(p,1.8,1.,[.17,.145,.075]);s.wood([p[-2]*np.array(1.)+(np.array(p[-1])-p[-2])*.4,p[-1]],3.2,1.5,[.20,.16,.085])
        cells.append(s)
    cells+=[mass(r,cells[:4],64),mass(r,cells[:6],58,1.02,.9),mass(r,cells[6:8],50,1.,.75),spray(r,long_[1:]+horn[:2],np.array([.044,.074,.026]),84,19,.46,.0,gap=.40)]
    colour,face=[],[]
    for c in cells:
        q=lambda x:x.reshape(512,2,512,2,-1).mean((1,3));a=q(c.a);col=q(c.c)/np.maximum(a,1e-4);n=q(c.n)/np.maximum(a,1e-4);d=q(c.d)/np.maximum(a,1e-4);colour.append(np.dstack([bleed(col,a).clip(0,1)**(1/2.2),a]));face.append(np.dstack([bleed(n,a)*.5+.5,bleed(d,a)]))
        print(round(float(a.mean()),3),(c.c.sum((0,1))/c.a.sum()).round(3))
    grid=lambda l:np.concatenate([np.concatenate(l[i:i+4],1) for i in range(0,16,4)],0)
    img=lambda x,m:Image.fromarray((np.clip(x,0,1)*255+.5).astype('u1'),m);img(grid(colour),'RGBA').save(OUT/'leaves.webp',quality=74,method=6,exact=True);img(grid(face),'RGB').resize((1024,1024),Image.BOX).save(OUT/'leaves-n.webp',quality=72,method=6)
