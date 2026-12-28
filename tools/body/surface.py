"""Smooth shapes from formulas, and meshes of them. numpy only. Metres.

A solid is a function f(x,y,z) that is positive inside. `skin` finds its surface on a grid that is refined only where the surface runs,
puts every vertex exactly on it and takes the normal from the function itself, so that highlights run without facets. `split` cuts a mesh
along the line where another function is zero, which is how panels, windows and openings are made.
"""
import multiprocessing,os
import numpy as np
JOBS=int(os.environ.get('JOBS',10));_work=None
def _call(x):return _work(x)
def share(work,parts):
    """work(part) for every part, on several cores."""
    global _work;parts=list(parts)
    if JOBS<2 or len(parts)<2 or multiprocessing.current_process().daemon:return [work(p) for p in parts]
    _work=work
    with multiprocessing.get_context('fork').Pool(min(JOBS,len(parts))) as pool:return pool.map(_call,parts,1)

class Curve:
    """A line through points (t,v), sorted by t, rounded over a length `soft`. Never swings beyond its points, and is smooth to every order."""
    def __init__(self,points,soft=.08,step=.01):
        p=np.array(sorted(points),float);t,v=p[:,0],p[:,1];h=np.diff(t);d=np.diff(v)/h;m=np.zeros(len(t))
        if len(t)>2:
            a,b=d[:-1],d[1:];w1,w2=2*h[1:]+h[:-1],h[1:]+2*h[:-1]
            with np.errstate(divide='ignore',invalid='ignore'):m[1:-1]=np.where(a*b>0,(w1+w2)/(w1/a+w2/b),0)
        m[0],m[-1]=d[0],d[-1];pad=4*soft+4*step;self.a=t[0]-pad;n=int(np.ceil((t[-1]+pad-self.a)/step))+1;s=self.a+np.arange(n)*step
        i=np.clip(np.searchsorted(t,s)-1,0,len(h)-1);u=(s-t[i])/h[i];q=np.clip(u,0,1);g=(1+2*q)*(1-q)**2*v[i]+q*(1-q)**2*h[i]*m[i]+q*q*(3-2*q)*v[i+1]+q*q*(q-1)*h[i]*m[i+1]
        g=np.where(s<t[0],v[0]+(s-t[0])*m[0],np.where(s>t[-1],v[-1]+(s-t[-1])*m[-1],g))
        if soft>0:
            r=int(np.ceil(3.5*soft/step));k=np.exp(-.5*(np.arange(-r,r+1)*step/soft)**2);k/=k.sum();e=np.concatenate([g[0]+(np.arange(-r,0))*step*m[0],g,g[-1]+np.arange(1,r+1)*step*m[-1]]);g=np.convolve(e,k,'valid')
        self.g=g;self.m=np.gradient(g);self.step=step;self.n=n
    def __call__(self,t):
        u=np.clip((np.asarray(t)-self.a)/self.step,0,self.n-1.001);i=u.astype(np.int32);u=u-i;g,m=self.g,self.m;w=1-u
        return (1+2*u)*w*w*g[i]+u*w*w*m[i]+u*u*(3-2*u)*g[i+1]-u*u*w*m[i+1]

def ease(a,b,x):x=np.clip((x-a)/(b-a),0,1);return x*x*x*(x*(6*x-15)+10)
def soft(x,e):
    """max(x,0) with a bend of about e."""
    return e*np.logaddexp(0,x/e)
def both(a,b,r):
    """Intersection of two solids, its edge rounded with radius about r."""
    h=np.maximum(r-np.abs(a-b),0)/np.maximum(r,1e-9);return np.minimum(a,b)-h*h*h*r/6
def either(a,b,r):
    """Union, with a fillet of about r."""
    h=np.maximum(r-np.abs(a-b),0)/np.maximum(r,1e-9);return np.maximum(a,b)+h*h*h*r/6
def without(a,b,r):return both(a,-b,r)

def gradient(f,P,e=2e-4):
    G=np.empty_like(P)
    for k in range(3):
        d=np.zeros(3);d[k]=e;G[:,k]=(f(*(P+d).T)-f(*(P-d).T))/(2*e)
    return G

class Mesh:
    """Triangles with points and normals (outwards)."""
    def __init__(self,P,N,F):self.P,self.N,self.F=np.asarray(P,float).reshape(-1,3),np.asarray(N,float).reshape(-1,3),np.asarray(F,np.int64).reshape(-1,3)
    def tidy(self):
        used=np.zeros(len(self.P),bool);used[self.F]=True;to=np.cumsum(used)-1;return Mesh(self.P[used],self.N[used],to[self.F])
    def welded(self):
        """Joins equal points with equal normals."""
        k=np.concatenate([self.P.round(6),self.N.round(3)],1);_,a,b=np.unique(k,axis=0,return_index=True,return_inverse=True);return Mesh(self.P[a],self.N[a],b.reshape(-1)[self.F])
    def mirrored(self):
        s=np.array([-1.,1,1]);return Mesh(self.P*s,self.N*s,self.F[:,[0,2,1]])
    def both_sides(self):return join([self,self.mirrored()])
    def turned(self):return Mesh(self.P,-self.N,self.F[:,[0,2,1]])
    def moved(self,d):return Mesh(self.P+np.asarray(d,float),self.N,self.F)
def join(l):
    l=[m for m in l if m is not None and len(m.F)]
    if not l:return Mesh([],[],[])
    o=np.cumsum([0]+[len(m.P) for m in l]);return Mesh(np.concatenate([m.P for m in l]),np.concatenate([m.N for m in l]),np.concatenate([m.F+k for m,k in zip(l,o)]))

def skin(f,lo,hi,cell,half=True,block=8,slack=1.8):
    """The surface of f in a box. With `half` only x>=0 is made, and it ends exactly in the plane x=0."""
    lo,hi=np.array(lo,float),np.array(hi,float)
    if half:lo[0]=-.5*cell
    B=cell*block;n=np.ceil((hi-lo)/B).astype(int);c=np.stack(np.meshgrid(*[np.arange(k) for k in n],indexing='ij'),-1).reshape(-1,3)
    m=lo+(c+.5)*B;v=f(*m.T);near=np.abs(v)<B*12;c,m,v=c[near],m[near],v[near];c=c[np.abs(v)<B*np.sqrt(3)/2*np.maximum(slack,1.5*np.linalg.norm(gradient(f,m,.2*B),axis=1))]
    k=np.arange(block+1);g=np.stack(np.meshgrid(k,k,k,indexing='ij'),-1).reshape(-1,3);S=(block+1);dims=n*block+1;key=lambda q:(q[...,0]*dims[1]+q[...,1])*dims[2]+q[...,2]
    off=np.array([(a,b,d) for a in(0,1) for b in(0,1) for d in(0,1)],float)
    def some(part):
        ids=[];pts=[];quads=[]
        q=(part[:,None,:]*block+g[None]);V=f(*(lo+q.reshape(-1,3)*cell).T).reshape(-1,S,S,S);I=V>0
        cor=[I[:,a:a+block,b:b+block,d:d+block] for a in(0,1) for b in(0,1) for d in(0,1)];w=np.argwhere(np.logical_or.reduce(cor)&~np.logical_and.reduce(cor))
        if len(w):
            val=np.stack([V[w[:,0],w[:,1]+a,w[:,2]+b,w[:,3]+d] for a in(0,1) for b in(0,1) for d in(0,1)],1);sm=np.zeros((len(w),3));cnt=np.zeros(len(w))
            for i in range(8):
                for j in range(i+1,8):
                    if np.abs(off[i]-off[j]).sum()!=1:continue
                    x=(val[:,i]>0)!=(val[:,j]>0);t=np.where(x,val[:,i]/np.where(x,val[:,i]-val[:,j],1),0)[:,None];sm+=np.where(x[:,None],off[i]+(off[j]-off[i])*t,0);cnt+=x
            c0=part[w[:,0]]*block+w[:,1:];P=lo+(c0+sm/cnt[:,None])*cell
            for _ in range(4):
                G=gradient(f,P);v=f(*P.T);P=P-G*np.clip(v/np.maximum((G*G).sum(1),.05),-.5*cell,.5*cell)[:,None]
            ids.append(key(c0));pts.append(P)
        for ax in range(3):
            sl=[slice(None)]+[slice(0,block)]*3;s2=list(sl);s2[ax+1]=slice(1,block+1);e=np.argwhere(I[tuple(sl)]!=I[tuple(s2)])
            if not len(e):continue
            base=part[e[:,0]]*block+e[:,1:];inside=I[e[:,0],e[:,1],e[:,2],e[:,3]];a,b=(ax+1)%3,(ax+2)%3;ea,eb=np.eye(3,dtype=int)[a],np.eye(3,dtype=int)[b]
            Q=np.stack([key(base-ea-eb),key(base-eb),key(base),key(base-ea)],1);ok=(base[:,a]>0)&(base[:,b]>0);Q=np.where(inside[:,None],Q,Q[:,::-1]);quads.append(Q[ok])
        return ids,pts,quads
    got=share(some,[p for p in np.array_split(c,max(1,len(c)//250)) if len(p)])
    ids,P,Q=[np.concatenate([x for r in got for x in r[k]]) for k in range(3)];o=np.argsort(ids);ids,P=ids[o],P[o]
    at=np.clip(np.searchsorted(ids,Q),0,len(ids)-1);Q=at[(ids[at]==Q).all(1)]
    mid=P[:,0]<.5*cell if half else np.zeros(len(P),bool)
    if half:P[mid&(np.abs(P[:,0])<.51*cell),0]=0
    G=np.concatenate(share(lambda p:gradient(f,p),np.array_split(P,max(1,len(P)//20000))))
    if half:G[P[:,0]==0,0]=0
    N=-G/np.maximum(np.linalg.norm(G,axis=1),1e-9)[:,None]
    # Cut each quad along the diagonal that bends less.
    d1=np.abs((N[Q[:,0]]*N[Q[:,2]]).sum(1));d2=np.abs((N[Q[:,1]]*N[Q[:,3]]).sum(1));k=d1>=d2
    F=np.concatenate([Q[k][:,[0,1,2]],Q[k][:,[0,2,3]],Q[~k][:,[0,1,3]],Q[~k][:,[1,2,3]]])
    return Mesh(P,N,F).tidy()

def split(m,g,f=None):
    """Cuts a mesh along g=0, g being a function of x,y,z. Returns the part with g>0 and the part with g<0. New points go onto f=0 if f is given."""
    v=g(*m.P.T);v=np.where(np.abs(v)<1e-7,1e-7,v);S=v[m.F]>0;c=S.sum(1);plus,minus=[m.F[c==3]],[m.F[c==0]]
    X=m.F[(c==1)|(c==2)];s=v[X]>0
    if not len(X):return Mesh(m.P,m.N,plus[0]).tidy(),Mesh(m.P,m.N,minus[0]).tidy()
    lone=np.where(s.sum(1)==1,np.argmax(s,1),np.argmin(s,1));r=np.arange(len(X));a,b,d=X[r,lone],X[r,(lone+1)%3],X[r,(lone+2)%3];up=v[a]>0
    e=np.concatenate([np.stack([a,b],1),np.stack([a,d],1)]);es=np.sort(e,1);u,inv=np.unique(es,axis=0,return_inverse=True);inv=inv.reshape(-1)
    A,B=m.P[u[:,0]],m.P[u[:,1]];va,vb=v[u[:,0]].copy(),v[u[:,1]].copy();t=np.clip(va/(va-vb),0,1)
    for _ in range(3):                                      # the function is not straight between the points
        q=A+(B-A)*t[:,None];w=g(*q.T);lo=np.sign(w)==np.sign(va);t=np.clip(np.where(lo,t+(1-t)*np.where(w-vb!=0,w/(w-vb),0),t*np.where(va-w!=0,va/(va-w),1)),0.,1.)
    q=A+(B-A)*t[:,None];n=m.N[u[:,0]]*(1-t)[:,None]+m.N[u[:,1]]*t[:,None]
    if f is not None:
        for _ in range(2):G=gradient(f,q);q=q-G*np.clip(f(*q.T)/np.maximum((G*G).sum(1),.05),-.004,.004)[:,None]
        G=gradient(f,q);n=-G
    n/=np.maximum(np.linalg.norm(n,axis=1),1e-9)[:,None];o=len(m.P);k=len(X);ab,ad=o+inv[:k],o+inv[k:]
    one=np.stack([a,ab,ad],1);two=np.concatenate([np.stack([ab,b,d],1),np.stack([ab,d,ad],1)]);uu=np.concatenate([up,up])
    P,N=np.concatenate([m.P,q]),np.concatenate([m.N,n])
    return Mesh(P,N,np.concatenate([plus[0],one[up],two[~uu]])).tidy(),Mesh(P,N,np.concatenate([minus[0],one[~up],two[uu]])).tidy()

def refine(m,g,size,reach,f):
    """Halves edges longer than `size` where |g| < reach, so that a line drawn along g=0 gets fine triangles. New points go onto f=0."""
    for _ in range(4):
        v=np.abs(g(*m.P.T));E=np.concatenate([m.F[:,[0,1]],m.F[:,[1,2]],m.F[:,[2,0]]]);S=np.sort(E,1);l=np.linalg.norm(m.P[S[:,0]]-m.P[S[:,1]],axis=1);k=(l>size)&(np.minimum(v[S[:,0]],v[S[:,1]])<reach)
        if not k.any():return m
        o=len(m.P);key=S[:,0]*o+S[:,1];u=np.unique(key[k]);at=np.searchsorted(u,key).clip(0,len(u)-1);has=u[at]==key;a,b=u//o,u%o;q=(m.P[a]+m.P[b])/2
        for _ in range(2):G=gradient(f,q);q=q-G*np.clip(f(*q.T)/np.maximum((G*G).sum(1),.05),-.004,.004)[:,None]
        G=gradient(f,q);n=-G/np.maximum(np.linalg.norm(G,axis=1),1e-9)[:,None];mid=(m.P[a][:,0]==0)&(m.P[b][:,0]==0);q[mid,0]=0
        F=len(m.F);h=has.reshape(3,F).T;M=(at+o).reshape(3,F).T;c=h.sum(1);out=[m.F[c==0]]
        for j in range(3):
            x,y,z=m.F[:,j],m.F[:,(j+1)%3],m.F[:,(j+2)%3];p,q1,r=M[:,j],M[:,(j+1)%3],M[:,(j+2)%3]      # p on xy, q1 on yz, r on zx
            t=(c==1)&h[:,j];out+=[np.stack([x,p,z],1)[t],np.stack([p,y,z],1)[t]]
            t=(c==2)&~h[:,j];out+=[np.stack([z,r,q1],1)[t],np.stack([r,x,q1],1)[t],np.stack([x,y,q1],1)[t]]
        t=c==3;x,y,z=m.F[t].T;p,q1,r=M[t].T;out+=[np.stack(w,1) for w in((x,p,r),(p,y,q1),(r,q1,z),(p,q1,r))]
        m=Mesh(np.concatenate([m.P,q]),np.concatenate([m.N,n]),np.concatenate(out))
    return m
def edges(m,open_=lambda P:np.zeros(len(P),bool)):
    """The free edges of a mesh as pairs of points, in the sense of their triangle. Those with both ends where open_ is true are left out, and so is the middle plane."""
    E=np.concatenate([m.F[:,[0,1]],m.F[:,[1,2]],m.F[:,[2,0]]]);n=len(m.P);k=np.sort(E,1);k=k[:,0]*n+k[:,1];_,i,c=np.unique(k,return_index=True,return_counts=True);E=E[i[c==1]]
    o=(m.P[:,0]==0)|open_(m.P);return E[~(o[E[:,0]]&o[E[:,1]])]
def rim(m,E,rows):
    """A strip along free edges E. rows: (out, in, a): distance outwards along the surface, below it, and the angle of the normal between surface (0) and edge (90 degrees)."""
    if not len(E):return Mesh([],[],[])
    P,N=m.P,m.N;d=P[E[:,1]]-P[E[:,0]];T=np.zeros_like(P);np.add.at(T,E[:,0],d);np.add.at(T,E[:,1],d);v=np.unique(E);T=T[v];n=N[v];p=P[v];s=np.cross(T,n);l=np.linalg.norm(s,axis=1);s/=np.maximum(l,1e-9)[:,None];s[l<1e-9]=0
    mid=p[:,0]==0;s[mid,0]=0;at=np.zeros(len(P),int);at[v]=np.arange(len(v));A,B=at[E[:,0]],at[E[:,1]];k=len(v);Q=[];M=[];F=[]
    for i,(o,b,a) in enumerate(rows):
        a=np.radians(a);Q.append(p+s*o-n*b);M.append(n*np.cos(a)+s*np.sin(a))
        if i:c,e=(i-1)*k,i*k;F+=[np.stack([A+c,e+A,B+c],1),np.stack([B+c,e+A,e+B],1)]
    return Mesh(np.concatenate(Q),np.concatenate(M),np.concatenate(F))
def carve(shell,f,cuts,cell,lo,hi):
    """Cuts hollows out of a skin with exact, sharp edges. shell: the skin of f; cuts: [(name, function, cell or None)].
    Returns what is left of the skin and the walls of each hollow by name, the front of the walls towards the hollow."""
    walls={}
    for k,(name,c,size) in enumerate(cuts):
        shell=split(shell,c)[1]
        w=skin(lambda x,y,z:both(c(x,y,z),f(x,y,z)+.02,.0),lo,hi,size or cell);w=split(w,f)[0]
        for j,(_,d,_) in enumerate(cuts):
            if j!=k:w=split(w,d)[1]
        walls[name]=w.turned()
    return shell,walls
