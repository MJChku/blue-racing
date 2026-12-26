"""Four shared attention heads propagate spatial order on a graph of noun groups."""
from functools import lru_cache

import mlx.core as mx
import numpy as np


@lru_cache(maxsize=1)
def weights():
    # State contains four directional distances and a constant channel.
    # A sharp softmax over the allowed neighbours approximates maximum.
    eye = np.eye(5, dtype=np.float32)
    return {
        'query': mx.array(np.repeat(eye[:,4:], 4, axis=1)),
        'key': mx.array(eye[:,:4] * 24),
        'value': mx.array(eye[:,:4] + eye[:,4:]),
        'readout': mx.array([[1.,0.],[-1.,0.],[0.,1.],[0.,-1.]]),
    }


def masks(n, edges):
    # The only graph-specific input. No position solution is computed here.
    allowed=np.zeros((4,n,n),bool)
    for i,j,(dx,dy) in edges:
        if (abs(dx)+abs(dy))!=1:
            raise ValueError("Expected an axis-aligned ordering")
        h=(0 if dx else 2) + int(dx+dy<0)
        allowed[h,i,j]=allowed[h^1,j,i]=True
    # Empty rows attend to self and receive a zero gate.
    active=allowed.any(-1)
    allowed |= np.eye(n,dtype=bool)[None,:,:] & ~active[:,:,None]
    return mx.array(np.where(allowed,0.,-np.inf),mx.float32), mx.array(active.T)


def ranks(n,edges,passes=None):
    """Each pass adds one edge of reach, independent of vocabulary and graph size."""
    if not 1<=n<=64:
        raise ValueError("Use 1–64 noun groups")
    w=weights()
    bias,active=masks(n,edges)
    steps=n-1 if passes is None else passes
    h=mx.zeros((n,4))
    for _ in range(steps):
        state=mx.concatenate([h,mx.ones((n,1))],axis=1)
        q=(state@w['query']).T[:,:,None]
        k=(state@w['key']).T[:,None,:]
        v=(state@w['value']).T[:,:,None]
        neighbours=(mx.softmax((q@k)+bias,axis=-1)@v).squeeze(-1).T
        # Residual plus a ReLU feed-forward update retains the longest distance.
        h=h+mx.maximum(neighbours-h,0.)*active
    return (h@w['readout'])*.5


def centers(nodes,edges):
    if not edges:
        return {}
    used={k for i,j,_ in edges for k in (i,j)}
    rank=np.array(ranks(len(nodes),edges))
    # Normalize each axis into the safe area of the output frame.
    scale=np.minimum(.39,.74/np.maximum(1,np.ptp(rank,axis=0)))
    pos=(rank-(rank.min(0)+rank.max(0))*.5)*scale+.5
    return {i:pos[i].tolist() for i in used}
