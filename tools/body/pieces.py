"""Meshes made directly from lines: plates, bars, lathed rings, tubes and wings. Metres, normals outwards."""
import numpy as np
from surface import Mesh,join
unit=lambda v:v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12)
def smooth(P,F,angle=40):
    """Points, triangles -> mesh with normals that turn over an edge only if the faces meet at less than `angle` degrees."""
    P,F=np.asarray(P,float),np.asarray(F);n=np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]]);ok=np.linalg.norm(n,axis=1)>1e-14;F,n=F[ok],n[ok];u=unit(n)
    key=np.unique(P.round(6),axis=0,return_inverse=True)[1].reshape(-1)[F];c=np.cos(np.radians(angle));N=np.zeros((len(F),3,3))
    order=np.argsort(key.reshape(-1),kind='stable');k=key.reshape(-1)[order];start=np.r_[0,np.nonzero(np.diff(k))[0]+1,len(k)];face=order//3
    size=np.diff(start)
    for m in np.unique(size):                                   # all corners that share a point with m-1 others
        s=start[:-1][size==m];idx=face[s[:,None]+np.arange(m)];near=np.einsum('aid,ajd->aij',u[idx],u[idx])>c;w=np.einsum('aij,ajd->aid',near.astype(float),n[idx]);N.reshape(-1,3)[order[s[:,None]+np.arange(m)]]=w
    return Mesh(P[F].reshape(-1,3),unit(N.reshape(-1,3)),np.arange(len(F)*3).reshape(-1,3)).welded()
def loft(rings,closed=True,caps=True,angle=40):
    """Skin over sections with the same number of points."""
    R=np.asarray(rings,float);m,n=R.shape[:2];j=np.arange(n if closed else n-1);F=[]
    i=np.arange(m-1)[:,None];a,b=(i*n+j).ravel(),(i*n+(j+1)%n).ravel();c,d=a+n,b+n;F=np.concatenate([np.stack([a,b,c],1),np.stack([b,d,c],1)])
    P=R.reshape(-1,3)
    if closed and caps:
        for k,flip in((0,True),(m-1,False)):
            o=len(P);P=np.concatenate([P,R[k].mean(0)[None]]);t=np.stack([k*n+j,k*n+(j+1)%n,np.full(n,o)],1);F=np.concatenate([F,t[:,[1,0,2]] if flip else t])
    v=np.einsum('ij,ij->i',P[F[:,0]],np.cross(P[F[:,1]],P[F[:,2]])).sum()
    if closed and v<0:F=F[:,[0,2,1]]
    return smooth(P,F,angle)
def plate(A,B,t,normal,steps=1,edge=.0012):
    """Between two lines of points, t thick along `normal`, with chamfered edges."""
    A,B=np.asarray(A,float),np.asarray(B,float);h=unit(np.broadcast_to(np.asarray(normal,float),A.shape))*t/2;e=unit(B-A)*edge;l=np.linspace(0,1,steps+1)[1:-1]
    top=[A+e]+[A+(B-A)*q for q in l]+[B-e];q=h*(1-min(.8,edge/(t/2)))
    ring=[x+h for x in top]+[B+q,B-q]+[x-h for x in top[::-1]]+[A-q,A+q];return loft(np.stack(ring,1),angle=30)
def bar(C,W,D,width,depth,chamfer=.2):
    """Along points C, `width` in direction W and `depth` in direction D, with cut corners."""
    C=np.asarray(C,float);w=np.broadcast_to(np.asarray(width,float),len(C))[:,None]/2;d=np.broadcast_to(np.asarray(depth,float),len(C))[:,None]/2;W,D=unit(np.broadcast_to(W,C.shape)),unit(np.broadcast_to(D,C.shape));k=np.minimum(w,d)*chamfer*2
    return loft(np.stack([C+W*a*(w-(k if p else 0))+D*b*(d-(0 if p else k)) for a,b,p in((1,1,0),(1,1,1),(-1,1,1),(-1,1,0),(-1,-1,0),(-1,-1,1),(1,-1,1),(1,-1,0))],1),angle=25)
def lathe(p,n=96,angle=35):
    """p: (x, r), from outside to inside. Turns about x."""
    p=np.array(p,float);t=np.arange(n)*2*np.pi/n;R=np.stack([np.repeat(p[:,0][:,None],n,1),p[:,1][:,None]*np.sin(t),p[:,1][:,None]*np.cos(t)],-1);m=len(p);i=np.arange(m-1)[:,None];j=np.arange(n);a,b=(i*n+j).ravel(),(i*n+(j+1)%n).ravel();c,d=a+n,b+n
    return smooth(R.reshape(-1,3),np.concatenate([np.stack([a,b,c],1),np.stack([b,d,c],1)]),angle)
def tube(p,r,h=None,n=14):
    """A rod along points, r half its depth and h half its height."""
    h=h or r;p=np.asarray(p,float);t=unit(np.gradient(p,axis=0));ref=np.where(np.abs(t[:,1:2])>.75,np.array([[0,0,1.]]),np.array([[0,1.,0]]));u=unit(ref-t*(ref*t).sum(1)[:,None]);v=np.cross(t,u);a=np.arange(n)*2*np.pi/n
    return loft(p[:,None]+u[:,None]*np.sin(a)[None,:,None]*h+v[:,None]*np.cos(a)[None,:,None]*r,angle=80)
def turn(m,a,b=(0,1,0)):
    """Turns a mesh made about x by the angle a about x, or lays its axis along `b`."""
    c,s=np.cos(a),np.sin(a);M=np.array([[1,0,0],[0,c,s],[0,-s,c]]);return Mesh(m.P@M.T,m.N@M.T,m.F)
def along(m,d):
    """Lays the x axis of a mesh along d."""
    x=unit(np.array(d,float));y=np.array([0,1.,0]) if abs(x[1])<.9 else np.array([0,0,1.]);y=unit(y-x*(x@y));M=np.stack([x,y,np.cross(x,y)],1);return Mesh(m.P@M.T,m.N@M.T,m.F)
def foil(span,chord,place,n=28,camber=.028,thick=.13):
    """A wing: span is a list of x; chord(x) in m; place(x) -> (y,z,angle) of the quarter point. Upside down: it pulls to the road."""
    s=(1-np.cos(np.linspace(0,np.pi,n)))/2;t=5*thick*(.2969*np.sqrt(s)-.126*s-.3516*s*s+.2843*s**3-.1015*s**4)+.0025;k=-camber*4*s*(1-s)*1.0;up,lo=k+t,k-t
    a=np.r_[s,s[::-1]];b=np.r_[up,lo[::-1]];R=[]
    for x in span:c=chord(x);y,z,g=place(x);u,v=(.25-a)*c,b*c;R.append(np.stack([np.full(len(a),x),y+v*np.cos(g)-u*np.sin(g),z+u*np.cos(g)+v*np.sin(g)],1))
    return loft(R,angle=50)
