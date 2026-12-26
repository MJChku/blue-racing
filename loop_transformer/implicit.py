"""Compile piecewise linear silhouettes into local coordinate networks.

A part is a function of local coordinates (u,v). Its hidden units are
ReLU(u-knot), its two outputs are lower and upper v, and a clipped
intersection of half-spaces supplies opacity. Each part has its own affine
world-to-local weights. Bounds are only an acceleration structure.
"""
from math import cos, sin, radians, hypot, atan2, degrees, sqrt
from pathlib import Path

import mlx.core as mx
import numpy as np


def color(c):
    if isinstance(c, str):
        return tuple(v/255 for v in bytes.fromhex(c.lstrip('#')))
    return c


def mix(a, b, t):
    return tuple(x+(y-x)*t for x,y in zip(color(a),color(b)))


def compile_profile(rows):
    """Convert sampled pairs of boundaries into second differences of slope."""
    prev = None
    lo = hi = 0.
    weights = []
    for u, a, b in rows:
        if prev is not None:
            du = u-prev[0]
            if du <= 0:
                raise ValueError("Profile knots must increase")
            da, db = (a-prev[1])/du, (b-prev[2])/du
            weights.append((prev[0], da-lo, db-hi))
            lo, hi = da, db
        prev = (u, a, b)
    return weights


class Field:
    """World coordinates are in 1/720 frame heights, with y positive down."""
    def __init__(self):
        self.nodes, self.weights = [], []

    def profile(self, x, y, rows, fill, angle=0., opacity=1., end=None):
        a = radians(angle)
        c, s = cos(a), sin(a)
        start = len(self.weights)
        self.weights.extend(compile_profile(rows))
        dx = [x+c*u-s*v for u,l,h in rows for v in (l,h)]
        dy = [y+s*u+c*v for u,l,h in rows for v in (l,h)]
        self.nodes.append((min(dx)-2, min(dy)-2, max(dx)+2, max(dy)+2,
                           c, s, -x*c-y*s, x*s-y*c,
                           rows[0][0], rows[-1][0], rows[0][1], rows[0][2],
                           start, len(self.weights), opacity, 0.,
                           *color(fill), 0., *color(end if end is not None else fill), 0.))

    def vertical(self, x, y, rows, fill, angle=0, opacity=1., end=None):
        self.profile(x,y,[(u,-h,-l) for u,l,h in rows],fill,angle+90,opacity,end)

    def oval(self, x, y, rx, ry, fill, angle=0., opacity=1., end=None):
        n = 24 if max(rx,ry)>35 else 12
        knots = [(cos(i*3.14159265/n)*rx, sin(i*3.14159265/n)*ry) for i in range(n,-1,-1)]
        self.profile(x,y,[(u,-v,v) for u,v in knots],fill,angle,opacity,end)

    def stroke(self, a, b, r, fill, tip=None, opacity=1):
        x,y=a
        dx,dy=b[0]-x,b[1]-y
        length=hypot(dx,dy)
        if length < .01:
            return
        tip = r if tip is None else tip
        self.profile(x,y,[(-r,0,0),(-.7*r,-.72*r,.72*r),(0,-r,r),
                          (length,-tip,tip),(length+.7*tip,-.72*tip,.72*tip),
                          (length+tip,0,0)] if tip else
                        [(-r,0,0),(-.7*r,-.72*r,.72*r),(0,-r,r),(length,0,0)],
                     fill,degrees(atan2(dy,dx)),opacity)

    def tensors(self):
        return (mx.array(self.nodes or [[0.]*24], mx.float32),
                mx.array(self.weights or [[0.]*3], mx.float32))


def kernel():
    return mx.fast.metal_kernel(name='implicit_field',
        input_names=['control','nodes','weights','latent'],output_names=['out'],
        source=Path(__file__).with_name('implicit.metal').read_text())


def evaluate(net, parts, controls, latent, w, h):
    nodes, weights = parts.tensors()
    ctrl = mx.array([w, h, len(parts.nodes), *controls], mx.float32)
    pixels, = net(inputs=[ctrl, nodes, weights, latent.astype(mx.float32)],
                  grid=(w,h,1),threadgroup=(16,16,1),output_shapes=[(h,w,3)],
                  output_dtypes=[mx.uint8])
    return np.asarray(pixels)
