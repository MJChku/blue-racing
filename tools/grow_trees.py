"""Grow the trees and bushes of the scenery and paint them into two atlases. Everything here is computed; only the grass cell is a picture.

python tools/grow_trees.py tools/grass.webp loop_transformer/race/assets
grass.webp: one 512 x 1024 cell with a tuft of grass (rendered from the CC0 Poly Haven model grass_medium_02).
Writes trees.webp (colour and cover) and trees-n.webp: the direction a leaf faces (x right, y up, seen from the front) and in blue how much sky it sees.
Prints the outline of each cell, which race/world.js holds as hull.
Cells: 0-2 spruce, 3 birch, 4 beech, 5 oak, 6 bush, 7 grass.
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
CW,CH,FINE=512,1024,2
WIDE=(.50,.46,.50,.62,.86,.86,1.25)          # width of each cell relative to its height, as in race/world.js

def unit(v):return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-9)
def ball(r,n):return unit(r.normal(size=(n,3)))

class Plant:
    """Collects leaves and wood as points with a colour, a normal and the place that decides how much sky they see."""
    def __init__(self,kind,seed):
        self.kind,self.wide=kind,WIDE[kind];self.r=np.random.default_rng(seed);self.parts=[];self.density=[]
    def add(self,p,n,c,leafy=True):
        self.parts.append((p.astype('f4'),n.astype('f4'),c.astype('f4'),np.full(len(p),leafy)))
    def leaves(self,at,normal,size,color,slim=.55):
        """Flat oval leaves: a few points across, enough to close the picture."""
        r=self.r;n=len(at);m=max(3,int(size*CH*FINE*1.15));k=max(2,int(m*slim))
        u,v=np.meshgrid(np.linspace(-.5,.5,m),np.linspace(-.5,.5,k));u,v=u.ravel(),v.ravel();keep=v*v<.25*(1-(2*u)**2)*(1-.35*u)+1e-6;u,v=u[keep],v[keep]
        normal=unit(normal);a=unit(np.cross(normal,ball(r,n)));b=np.cross(normal,a);s=size*r.uniform(.7,1.25,n)[:,None]
        p=at[:,None]+a[:,None]*(u[None,:,None]*s[:,None])+b[:,None]*(v[None,:,None]*slim*s[:,None])
        # The two halves of a leaf are folded a little along the rib.
        fold=normal[:,None]+b[:,None]*np.sign(v)[None,:,None]*.25
        c=np.repeat(color[:,None],len(u),1)*(1-.18*(np.abs(v)<.08))[None,:,None]
        self.density.append(at);self.add(p.reshape(-1,3),fold.reshape(-1,3),c.reshape(-1,3))
    def limb(self,path,r0,r1,color,light=None):
        """A branch along a list of points."""
        path=np.asarray(path,float);seg=np.linalg.norm(np.diff(path,axis=0),axis=1);n=max(2,int(seg.sum()*CH*FINE*1.3));t=np.interp(np.linspace(0,seg.sum(),n),np.r_[0,seg.cumsum()],np.arange(len(path)))
        p=np.stack([np.interp(t,np.arange(len(path)),path[:,k]) for k in range(3)],1);d=unit(np.gradient(p,axis=0));side=unit(np.cross(d,[0,0,1.]));front=np.cross(side,d);front*=np.where(front[:,2:]<0,-1,1)
        rad=(r0+(r1-r0)*np.linspace(0,1,n))[:,None];m=max(2,int(r0*2*CH*FINE*1.3));out=[]
        for a in np.linspace(-1.45,1.45,m):
            q=side*np.sin(a)+front*np.cos(a);c=np.tile(color,(n,1))*(1+.25*np.sin(p[:,1:2]*900+a*7))*self.r.uniform(.8,1.15,(n,1))
            if light is not None:c=light(p,a,c)
            self.add(p+q*rad,q,c,False)
    def paint(self):
        P,N,C,L=(np.concatenate(x) for x in zip(*self.parts));W,H=CW*FINE,CH*FINE;wide=self.wide
        # How much sky each point sees: leaves counted in cells, then light followed from outside through them.
        g=np.array([28,56,28]);lo=np.array([-wide/2,0,-wide/2]);size=np.array([wide,1.,wide]);D=np.zeros(g)
        for q in self.density:
            i=np.clip(((q-lo)/size*g).astype(int),0,g-1);np.add.at(D,tuple(i.T),1.)
        D/=max(1e-9,np.percentile(D[D>0],80));sky=np.zeros(g);dirs=[(0,1,0,1.),(.7,.7,0,.8),(-.7,.7,0,.8),(0,.7,.7,.8),(0,.7,-.7,.8),(0,.15,1,.9),(1,.1,.2,.4),(-1,.1,.2,.4)]
        idx=np.stack(np.meshgrid(*[np.arange(k) for k in g],indexing='ij'),-1).reshape(-1,3).astype(float)+.5;cell=size/g;step=.035
        for dx,dy,dz,w in dirs:
            d=unit(np.array([dx,dy,dz],float));through=np.zeros(len(idx))
            for k in range(1,12):
                j=(idx+d*step*k/cell).astype(int);ok=((j>=0)&(j<g)).all(1);through[ok]+=D[tuple(j[ok].T)]
            sky+=(np.exp(-through*.42)*w).reshape(g)
        sky/=sum(d[3] for d in dirs)
        f=(P-lo)/size*g-.5;i=np.clip(f.astype(int),0,g-2);t=np.clip(f-i,0,1);S=0
        for a in (0,1):
            for b in (0,1):
                for c in (0,1):S=S+sky[i[:,0]+a,i[:,1]+b,i[:,2]+c]*np.abs(1-a-t[:,0])*np.abs(1-b-t[:,1])*np.abs(1-c-t[:,2])
        N=unit(N);N=np.where(N[:,2:]<0,N*[1,1,-1],N)
        x=((P[:,0]/wide+.5)*W).astype(int);y=((1-P[:,1])*H).astype(int);ok=(x>=2)&(x<W-2)&(y>=0)&(y<H);x,y,P,N,C,S=x[ok],y[ok],P[ok],N[ok],C[ok],S[ok]
        order=np.argsort(P[:,2],kind='stable');at=(y*W+x)[order];last=np.full(W*H,-1);last[at]=order          # the nearest point wins
        hit=last>=0;img=np.zeros((W*H,8),'f4');q=last[hit];img[hit]=np.concatenate([C[q],np.ones((len(q),1)),N[q],S[q,None]],1)
        img=img.reshape(CH,FINE,CW,FINE,8).mean((1,3));a=img[...,3:4];img[...,:3]/=np.maximum(a,1e-6);img[...,4:]/=np.maximum(a,1e-6)
        print(self.kind,'cover',round(float(a.mean()),3),'sky',np.percentile(S,[5,50,95]).round(2),flush=True);return img

BARK=np.array([.085,.070,.055])
def shades(r,n,base,spread=.16,warm=.12):
    c=np.tile(base,(n,1))*(1+spread*r.normal(size=(n,1)));w=r.uniform(-1,1,(n,1))*warm;return np.clip(c*(1+w*np.array([1.,.15,-.6])),.004,.6)

def broadleaf(kind,seed,base,low,clumps,leaf,count,shape,trunk):
    t=Plant(kind,seed);r=t.r;half=t.wide*.5*.95
    def reach(h):                               # crown radius at a height, 0..1 within the crown
        return half*shape(h)
    # Clumps of foliage near the surface of the crown; every one hangs on a branch of its own.
    C=[]
    for k in range(clumps*60):
        if len(C)>=clumps:break
        h=r.uniform(.02,.97);a=r.uniform(0,2*np.pi);q=r.uniform(.25,1)**.5;size=r.uniform(.062,.112)*(1.15-.35*h);R=max(0,reach(h)-size*.9)
        c=np.array([np.cos(a)*q*R,low+(1-low)*h*.93-size*.3,np.sin(a)*q*R])
        if all(np.linalg.norm((c-d)*[1,1.25,1])>.50*(size+s) for d,s in C):C.append((c,size))
    lean=r.uniform(-.03,.03,2);top=low+(1-low)*.62
    stem=lambda y:np.array([lean[0]*y+.012*np.sin(y*9),y,lean[1]*y])
    t.limb([stem(y) for y in np.linspace(0,top,9)],trunk,trunk*.32,BARK)
    t.limb([[ -.0,0,0],[0,.03,0]],trunk*1.5,trunk,BARK)
    for c,size in C:
        y=max(low*.55,min(top,c[1]-.05-.55*np.hypot(c[0],c[2])));s=stem(y);m=(s+c)/2+np.array([0,.035,0]);t.limb([s,(s+m)/2+[0,.006,0],m,c],trunk*.17,trunk*.05,BARK*.7)
    total=sum(s**2 for _,s in C)
    for c,size in C:
        n=int(count*size**2/total);sprays=max(6,n//11);d=ball(r,sprays);d[:,1]=np.where(d[:,1]<-.45,-d[:,1]*.6,d[:,1]);ragged=1+.30*np.sin(d[:,0]*5+c[0]*90)*np.sin(d[:,1]*6+c[1]*70)*np.sin(d[:,2]*5)
        at=c+d*(size*r.uniform(.45,1.12,(sprays,1))**.6*ragged[:,None])*[1.15,.82,1.15]
        # A spray: a twig that points outward and droops, with leaves on both sides, all turned to the light.
        out=unit(d+.45*ball(r,sprays)+[0,-.18,0]);k=np.repeat(np.arange(sprays),11);along=np.tile(np.linspace(-.5,.5,11),sprays)[:,None]
        p=at[k]+out[k]*along*leaf*4.6+ball(r,len(k))*leaf*.8;crown=unit(c-[0,low+.30*(1-low),0]+1e-6)
        n_=unit(d[k]*.75+crown*.35+[0,.50,.0]+ball(r,len(k))*.52)
        bright=(.80+.34*np.clip((p[:,1:2]-c[1])/size,-1,1)*.5+.22*r.uniform(-1,1,(sprays,1))[k]*.6)
        t.leaves(p,n_,leaf,shades(r,len(k),base)*bright)
    return t.paint()

def spruce(kind,seed,base,full):
    t=Plant(kind,seed);r=t.r;half=t.wide*.5*.96
    t.limb([[0,y,0] for y in np.linspace(0,.992,5)],.0105,.0012,BARK*[1,.92,.85])
    y=.045
    while y<.985:
        f=1-y;R=half*min(1,(f*1.16)**1.02+.012)*(.80+.2*min(1,y/.12))*full;n=int(r.integers(6,9));a0=r.uniform(0,6.28)
        for k in range(n):
            a=a0+k*2*np.pi/n+r.normal()*.22;L=R*r.uniform(.72,1.08);dirn=np.array([np.cos(a),0,np.sin(a)]);side=np.array([-dirn[2],0,dirn[0]])
            u=np.linspace(0,1,9)[:,None];rise=.10*f**.0*(1-y*.2)*(y-.35)              # branches hang low on the tree and reach up near the top
            path=np.array([0,y,0])+dirn*L*u+np.array([0,1,0])*(L*(rise*4*u-.42*(1-y*.6)*u*(1-u)*1.6-.16*u+.20*u**3))
            t.limb(path,.0026*(L/.2+.3),.0007,BARK*.8)
            # Twigs on both sides, hanging like a curtain; needles all round them.
            m=max(5,int(L*CH*.36));s=r.uniform(.10,1,m)**.8;b=np.stack([np.interp(s,u[:,0],path[:,j]) for j in range(3)],1);g=r.choice([-1,1],m)[:,None]
            l=(L*.36*np.sin(np.pi*np.clip(s*.86+.12,0,1))+.003)[:,None]*r.uniform(.6,1.15,(m,1));ahead=s[:,None]**2;d=unit(dirn*(.65+1.3*ahead)+side*g*r.uniform(.4,1.1,(m,1))*(1-.55*ahead)+np.array([0,-.30,0])*r.uniform(.3,1.9,(m,1)))
            q=max(5,int(.085*CH));w=np.linspace(0,1,q)[None,:,None];p=(b[:,None]+d[:,None]*l[:,None]*w+np.array([0,-1,0])*(l[:,None]*w**2*.24)).reshape(-1,3)
            c=np.repeat(shades(r,m,base,.17,.10),q,0)*np.tile(np.linspace(.72,1.28,q),m)[:,None]    # young needles at the tips are lighter
            needles=3;p=np.repeat(p,needles,0);h=ball(r,len(p))*.7+np.repeat(np.repeat(d,q,0),needles,0)*.75;nn=unit(h*.55+[0,.62,0]+dirn*.55);t.density.append(p[::29])
            v=np.linspace(0,1,4)[None,:,None];pp=(p[:,None]+h[:,None]*.0052*v).reshape(-1,3);t.add(pp,np.repeat(nn,4,0),np.repeat(np.repeat(c,needles,0),4,0)*r.uniform(.85,1.15,(len(pp),1)))
        y+=(.017+.020*f)*r.uniform(.85,1.15)
    return t.paint()

def dome(h):return np.sin(np.pi*min(1,h*.80+.17))**.62
def wide_dome(h):return np.sin(np.pi*min(1,h*.74+.20))**.5

def birch(seed):
    t=Plant(3,seed);r=t.r;half=t.wide*.5*.93;stem=lambda y:np.array([.018*np.sin(y*7),y,.01*np.sin(y*5+1)])
    def white(p,a,c):
        mark=(np.sin(p[:,1]*310+a*1.1)+np.sin(p[:,1]*97)*.9>1.15)|(p[:,1]<.05);return np.where(mark[:,None],.035,.46)*np.array([1,.97,.90])*r.uniform(.85,1.1,(len(p),1))
    t.limb([stem(y) for y in np.linspace(0,.93,12)],.0095,.0016,BARK,white);base=np.array([.082,.112,.030])
    for k in range(62):
        y=r.uniform(.20,.95);a=r.uniform(0,6.28);h=(y-.18)/.82;R=half*(np.sin(np.pi*min(1,h*.92+.10))**.75)*r.uniform(.55,1.);s=stem(y);d=np.array([np.cos(a),0,np.sin(a)])
        u=np.linspace(0,1,8)[:,None];path=s+d*R*u+np.array([0,1,0])*(R*(.95*u-.80*u*u));t.limb(path,.0030,.0007,BARK*1.0)
        m=int(26*R/half)+8
        for q in r.uniform(.25,1,m):
            b=np.array([np.interp(q,u[:,0],path[:,j]) for j in range(3)]);n=int(r.integers(34,62));l=r.uniform(.05,.125);w=np.linspace(0,1,n)[:,None];o=unit(d+ball(r,1)[0]*.8)
            p=b+o*[1,.2,1]*l*.42*np.sqrt(w)+np.array([0,-1,0])*l*w**1.4+ball(r,n)*.0065;t.leaves(p,unit(ball(r,n)*.6+d*.5+[0,.45,0]),.0062,shades(r,n,base,.18,.14)*r.uniform(.8,1.15),.7)
    return t.paint()

def bush(seed):
    t=Plant(6,seed);r=t.r;half=t.wide*.5*.96;C=[]
    for k in range(6000):
        if len(C)>=64:break
        x,z=r.uniform(-1,1,2);q=np.hypot(x,z)
        if q>1:continue
        dome=(1-q**2.4)**.55*(.86+.14*np.sin(x*6+1)*np.cos(z*5));size=r.uniform(.10,.17);y=r.uniform(.0,1)*dome*.95
        c=np.array([x*(half-size*.9),max(size*.55,y-size*.6),z*(half-size*.9)])
        if all(np.linalg.norm(c-d)>.42*(size+s) for d,s in C):C.append((c,size))
    for c,size in C:t.limb([[c[0]*.15,0,c[2]*.15],c*[.6,.55,.6],c],.006,.002,BARK)
    for i,(c,size) in enumerate(C):
        base=np.array([[.070,.100,.030],[.088,.112,.030],[.060,.090,.032]][i%3]);n=int(62000*size**2);d=ball(r,n);d[:,1]=np.where(d[:,1]<-.6,-d[:,1],d[:,1])
        p=c+d*size*(r.uniform(.35,1.1,(n,1))**.55)*(1+.25*np.sin(d[:,:1]*6+i)*np.sin(d[:,1:2]*7));p[:,1]=np.abs(p[:,1])
        t.leaves(p,unit(d*.8+[0,.5,0]+ball(r,n)*.6),.0165,shades(r,n,base,.2,.14)*(.86+.2*r.uniform()),.6)
    return t.paint()

def grass(path):
    x=np.asarray(Image.open(path).convert('RGBA').resize((CW,CH))).astype('f4')/255;c=x[...,:3]**2.2;l=c@[.3,.6,.1];y=np.linspace(1,0,CH)[:,None]
    m=float(l[x[...,3]>.5].mean());c=np.array([.112,.120,.050])*(np.clip(l/m,.35,2.2)**.45*(.8+.45*y))[...,None];up=np.dstack([np.zeros((CH,CW)),np.full((CH,CW),.75),np.full((CH,CW),.66),np.broadcast_to(.35+.65*y,(CH,CW))]);return np.dstack([c,x[...,3],up])

def bleed(rgb,a):
    """Colour spreads outward under the clear parts, so the small copies of the picture have no dark rim."""
    acc,w=rgb*a,a.copy();out=rgb.copy();have=a>.02
    for k in range(1,9):
        s=2**k
        A,B=(np.asarray(z).reshape(CH//s,s,-1,s,z.shape[-1]).mean((1,3)).repeat(s,0).repeat(s,1) for z in (acc,w));ok=~have&(B>1e-4);out=np.where(ok,A/np.maximum(B,1e-6),out);have|=ok
    return np.where(have,out,acc.sum((0,1))/max(1e-6,w.sum()))

if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    beech=np.array([.066,.100,.026]);oakleaf=np.array([.078,.098,.028]);needle=np.array([.034,.050,.022])
    with ProcessPoolExecutor(7) as pool:
        jobs=[pool.submit(spruce,0,11,needle,1.),pool.submit(spruce,1,23,needle*[1.05,1.,.9],.95),pool.submit(spruce,2,37,needle*[.95,1.,1.1],.97),pool.submit(birch,5),
              pool.submit(broadleaf,4,8,beech,.10,118,.0082,165000,dome,.017),pool.submit(broadleaf,5,19,oakleaf,.13,96,.0088,135000,wide_dome,.021),pool.submit(bush,4)]
        cells=[j.result() for j in jobs]
    cells.append(grass(sys.argv[1]));out=Path(sys.argv[2]);color,facing=[],[]
    for c in cells:
        a=c[...,3:4];color.append(np.dstack([bleed(c[...,:3],a)**(1/2.2),np.clip(a*1.12,0,1)]));facing.append(np.dstack([bleed(c[...,4:6],a)*.5+.5,bleed(c[...,7:8],a)]))
    # Outline of every plant: half widths at four heights, straight in between, so the card covers few empty pixels.
    at=np.array([0,.33,.68,1.]);rows=(np.arange(CH)[::-1]+.5)/CH
    for c in cells:
        a=c[...,3]>.02;far=np.array([np.abs(np.nonzero(q)[0]/(CW-1)-.5).max() if q.any() else 0. for q in a])+.006;w=np.full(4,.5)
        for step in (.05,.01):
            for i in [3,2,1,0]*12:
                t=w.copy();t[i]=max(.01,t[i]-step)
                if (np.interp(rows,at,t)>=np.minimum(far,.5)).all():w=t
        print('hull',','.join(f'{2*v:.2f}' for v in w))
    save=lambda x,n,m,q:Image.fromarray((np.clip(np.concatenate(x,1),0,1)*255+.5).astype('uint8'),m).save(out/n,quality=q,method=6,**({'exact':True} if m=='RGBA' else {}))
    save(color,'trees.webp','RGBA',76);save(facing,'trees-n.webp','RGB',72)
