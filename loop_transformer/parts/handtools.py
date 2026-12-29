"""Tools as things, from the same file that draws them (race/shop/tools.json): the frame of a tool has its origin on the head of the screw, y away from
the screw and z along the handle. This file says which heads each one fits with its sockets and bits, and where it lies: ready on the cart at the car."""
import json,math
from functools import lru_cache
from pathlib import Path
import numpy as np
from .solids import form,forms
from . import BOOK
DATA=json.loads((Path(__file__).resolve().parents[1]/'race'/'shop'/'tools.json').read_text(encoding='utf-8'))
HEADS=dict(hex=0,nut=1,socket=2,torx=3,cross=4)
SET={s['drive']:s for s in DATA['sets'].values()}
# The cart stands in front of the car, on its left: x and z of its corner, height and size of its top.
CART=dict(x=.75,z=2.95,y=.93,w=1.45,d=.66)
def scale(t):
    """The ends of the scale of a torque wrench in N m, as its grip turns over it."""
    return next((m['range'] for m in t.get('moves',()) if m.get('unit')=='N m'),(0,t['turn']['most']))
def fits(t):
    """(head, size) of every screw that the tool can hold, and the lengths of its extensions."""
    s=SET.get(t['fits'].get('drive')) if t['turn']['bits'] else None
    if not s:return {(h,float(x)) for h in t['fits']['heads'] if h in HEADS for x in t['fits']['sizes']},[]
    out={(h,float(x)) for h in ('hex','nut') for x in s['sockets']}|{('socket' if k=='hex' else k,float(x)) for k,l in s['bits'].items() for x in l}
    return {(h,x) for h,x in out if h in t['fits']['heads'] or h=='cross'},s['extensions']
def quaternion(m):
    w=math.sqrt(max(0.,1+np.trace(m)))/2
    return [w,(m[2,1]-m[1,2])/4/w,(m[0,2]-m[2,0])/4/w,(m[1,0]-m[0,1])/4/w]
def lying(f,x,z,top,along=False):
    """On its side on a surface: the axis of the screw along x and the handle towards the front, or for a long tool the handle along x."""
    y,zz=(np.array((0,0,-1.)),np.array((1.,0,0))) if along else (np.array((1.,0,0)),np.array((0,0,1.)));m=np.array([np.cross(y,zz),y,zz]).T
    low=min((m@r[1:4])[1]-np.abs(m@(np.array(r[4:13]).reshape(3,3).T)@np.diag(r[13:16]))[1].sum() for r in f);return [x,top-low+.001,z,*quaternion(m)]
def _tools():
    out=[];rows=[[CART['x']+.05,CART['z']+.075+.082*k] for k in range(4)];x=CART['x']+.055;tx=1.25
    where=dict(torque_large=0,breaker_34=1,breaker_12=2,torque_mid=3,ratchet_34=3,ratchet_12=2)
    order={t['id']:t for t in DATA['tools'] if t.get('turn') and 'slot' not in t['fits']['heads']}
    for t in sorted(order.values(),key=lambda t:-t['turn']['lever']):
        u=t['turn'];f=[[float(v) for v in r] for r in forms(t['solid'])];hold,ext=fits(t);side=max(abs(r[1])+max(r[13:16]) for r in f)
        if t['id'] in where:r=rows[where[t['id']]];at=lying(f,r[0],r[1],CART['y'],True);r[0]+=u['lever']+.12
        else:at=lying(f,x,CART['z']+.43,CART['y']);x+=.052+(.10 if u['impact'] else u['neck'] if u['axial'] else .02)
        out.append(dict(id=t['id'],name=t['name'],least=scale(t)[0],most=u['most'],reads=u['reads'],fits=sorted(hold),bits=u['bits'],extensions=ext,forms=f,
            row=[u['lever'],u['most'],u['bar'],u['neck'],u['ratchet'],u['reads'],u['axial'],u['impact'],u['bits'],0,sum({1<<HEADS[h] for h,_ in hold}),*at,t['mass'],*(ext+[0,0,0])[:3],scale(t)[0]]))
    drawn={t['name'].split(',')[0].lower():t for t in DATA['tools']};names=['Vernier caliper','Work lamp','Tread depth gauge','Tyre pressure gauge',*dict.fromkeys(g['tool'] for g in BOOK.gauges.values())]
    for n in names:
        t=drawn.get(n.lower()) or (drawn['dial gauge with magnetic foot'] if n=='Dial gauge' else None);near=n in names[:4]
        f=[[float(v) for v in r] for r in forms(t['solid'])] if t else [form(0,(0,.030,0),np.eye(3),(.030,.030,.045)).tolist() if hasattr(form(0,(0,0,0),np.eye(3),(1,1,1)),'tolist') else list(form(0,(0,.030,0),np.eye(3),(.030,.030,.045)))]
        g=t['grips'][0] if t else dict(at=[0,.03,0],axis=[0,1,0],radius=.03);axial=abs(g['axis'][1])>.5
        if near:at=lying(f,x,CART['z']+.43,CART['y']);x+=.055+(.09 if axial else 0)
        else:at=lying(f,tx,-4.05,.966);tx+=.075
        out.append(dict(id=t['id'] if t else n.lower().replace(' ','_').replace('-','_'),name=n,least=0,most=0,reads=False,fits=[],bits=False,extensions=[],gauge=True,drawn=bool(t),forms=f,
            row=[g['at'][2],0,g['radius'],g['at'][1],0,0,axial,0,0,1,0,*at,t['mass'] if t else .4,0,0,0,0]))
    return out
# x, y, z of two opposite corners; what a body cannot pass, as the workshop is drawn (race/shop/room.js).
PLACES=dict(
 room=[tuple(b['lo']+b['hi']) for b in DATA['room']['boxes'] if b.get('stands')]+[(CART['x'],0,CART['z'],CART['x']+CART['w'],CART['y'],CART['z']+CART['d'])],
 # x, z, x, z, height of a surface to put things on
 mat=(1.98,-1.70,4.6,3.10,.012),mat2=(-4.62,-2.85,-1.98,3.05,.012),box=(2.45,2.0,4.6,3.10,.012),floor=(-4.5,3.4,.4,5.5,0),back=(-5.4,-5.2,1.1,-3.0,0),scrap=(4.64,-5.0,6.74,5.5,0),cart=(CART['x'],CART['z'],CART['x']+CART['w'],CART['z']+CART['d'],CART['y']),bench=(-6.1,-5.95,.0,-5.34,.95))
TOOLS=_tools()
def listed():
    """The tools for a list on a page or for an agent."""
    return [dict(id=t['id'],name=t['name'],least=t['least'],most=t['most'],reads=t['reads'],gauge=bool(t.get('gauge')),fits=[[h,x] for h,x in t['fits']],extensions=[round(e*1000) for e in t['extensions']],row=[float(x) for x in t['row'][:10]]) for t in TOOLS]
