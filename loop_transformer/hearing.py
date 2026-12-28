"""What the person in the car hears of loose things on a drive, in the words of somebody who does not know what it is: from where, how loud, how often, where and when.

The blows come from the engine (engine/feel.cpp, engine/holding.cpp), and so does what the noise of the moment covers (engine/hearing.cpp). Here they are only
counted and put into words. No part is named, and none is known here.
"""
import ctypes as C
from collections import Counter
import numpy as np
import engine
from circuit import section
from parts import BOOK
_P=C.POINTER(C.c_double);_blows=engine._lib.ear_blows;_blows.argtypes=[_P,C.c_int,_P,C.c_double,C.c_double,C.c_double,_P]
EAR=np.array(BOOK.box['driver_seat'][1],float)+[0.,.55,0.]      # m, the head over the seat
WHEN={'over bumps':'bumps','under braking':'brake','in left-hand bends':'left','in right-hand bends':'right','with the foot off the gas':'coast'}
LEAST=1.                                   # s: what is shorter in all is a stone on the road
def place(at):
    """Where a person would point."""
    left,_,ahead=(float(a-e) for a,e in zip(at,EAR));end='front' if ahead>.6 else 'rear' if ahead<-.8 else '';x=float(at[0]);side='left' if x>.3 else 'right' if x<-.3 else ''
    return ' '.join(w for w in (end,side) if w) or 'close by'
def loud(rows,speed,rate,load):
    """dB by which each blow stands out of the noise in the car. Below 0 nobody notices it."""
    a=np.ascontiguousarray(rows,float).reshape(-1,6);out=np.zeros(len(a));p=lambda x:x.ctypes.data_as(_P);_blows(p(a),len(a),p(EAR),speed,rate,load,p(out));return out
class Ears:
    def __init__(self):self.all=Counter();self.time=self.top=0.;self.heard={};self.then=None
    def step(self,a,t):
        """After a tick of the room, whose clock now shows t."""
        dt=0. if self.then is None else max(0.,min(.2,t-self.then));self.then=t;self.top=max(self.top,a.v)
        if dt<=0:return
        now=dict(brake=a.brake>.2,left=a.ay<-3,right=a.ay>3,coast=a.gas<.05 and a.brake<.05,bumps=max(a.many('stop_load'))>1500);now=[k for k,v in now.items() if v];self.time+=dt
        for k in now:self.all[k]+=dt
        rows=a.feel_data().get('feel',{}).get('knocks') or ()
        if not len(rows):return
        best={}
        for r,x in zip(rows,loud(rows,a.v,a.one('rpm')/60,a.gas)):
            w=place(r[:3])
            if x>0 and x>best.get(w,(0,))[0]:best[w]=(float(x),r[4],r[5])
        for w,(x,hz,kg) in best.items():
            h=self.heard.setdefault(w,dict(time=0.,levels=[],rates=[],masses=[],first=section(a.s),when=Counter(),speeds=[]));h['time']+=dt
            for k in now:h['when'][k]+=dt
            for k,v in (('levels',x),('rates',hz),('masses',kg),('speeds',a.v)):h[k].append(v)
    def words(self):
        """One line for each place from which something is heard, the loudest first."""
        out=[]
        for w,h in self.heard.items():
            if h['time']<LEAST:continue
            x,hz,kg,v=(float(np.percentile(h[k],q)) for k,q in (('levels',80),('rates',50),('masses',50),('speeds',90)));share=h['time']/self.time
            sort=('a rattle' if kg<1 else 'a clatter') if hz>5 else 'a tapping' if kg<1 else 'a knocking'
            often='all the time' if share>.6 else 'again and again' if share>.1 else 'now and then'
            when=[k for k,n in WHEN.items() if h['when'][n]>.4*h['time'] and h['when'][n]*self.time>1.8*h['time']*self.all[n]]
            out.append((x,f"{'loud' if x>14 else 'clear' if x>6 else 'faint'}, {w}: {sort}, {often}"+(', most of all '+' and '.join(when) if when else '')+(f", only below {round(v*3.6,-1):.0f} km/h" if share<.9 and v<.6*max(1.,self.top) else '')+f". First at {h['first']}"))
        return [t for _,t in sorted(out,reverse=True)]
