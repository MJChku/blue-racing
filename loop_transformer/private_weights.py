"""Private, fixed-size online weights. No stored frames, token keys or values."""
import os
from collections import OrderedDict
from contextlib import closing
from pathlib import Path
import sqlite3
import numpy as np

WIDTH=128
CHANNELS=3584
SHAPES=((WIDTH,WIDTH),(5,WIDTH))
BYTES=4*sum(r*c for r,c in SHAPES)
DEFAULT=Path(__file__).parent/'.cache'/'driver-weights.sqlite3'

def unit(x):
    return x/max(1.e-6,float(np.linalg.norm(x)))

def limit(x,maximum):
    return x*min(1.,maximum/max(float(np.linalg.norm(x)),1.e-6))

class Plastic:
    """Predict a compressed feature of the next frame and calibrate steering."""
    def __init__(self,version=0,blob=None):
        self.version=version
        flat=np.zeros(BYTES//4,dtype='<f4') if blob is None else np.frombuffer(blob,dtype='<f4').copy()
        if flat.nbytes!=BYTES or not np.all(np.isfinite(flat)):
            raise ValueError("Invalid private weight checkpoint")
        self.transition=flat[:WIDTH*WIDTH].reshape(SHAPES[0])
        self.readout=flat[WIDTH*WIDTH:].reshape(SHAPES[1])

    def dump(self):
        return self.transition.astype('<f4').tobytes()+self.readout.astype('<f4').tobytes()

    def forecast(self,x):
        return limit(self.transition@x,1.)

    def learn_transition(self,previous,current):
        # Normalized delta rule. Learned from the *next* observation only.
        error=current-self.transition@previous
        self.transition=limit(.9995*self.transition+.10*np.outer(error,previous),6.)
        self.version+=1

    def logits(self,x):
        return limit(self.readout@x,1.5)

    def learn_road(self,x,probabilities,target):
        # Delayed supervision, only when the car has passed the target point.
        error=-probabilities.copy()
        error[target]+=1
        self.readout=limit(.999*self.readout+.25*np.outer(error,x),8.)

class PrivateStore:
    """SQLite holds only parameters. One-step observations live in bounded RAM."""
    def __init__(self,path=DEFAULT):
        self.path=Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        fd=os.open(self.path,os.O_CREAT|os.O_RDWR,0o600)
        os.close(fd)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute('CREATE TABLE IF NOT EXISTS fast_v1(owner TEXT PRIMARY KEY, version INTEGER, weights BLOB)')
        self.recent=OrderedDict()

    def begin(self,owner,run,distance,clock):
        with closing(sqlite3.connect(self.path)) as db:
            row=db.execute('SELECT version,weights FROM fast_v1 WHERE owner=?',(owner,)).fetchone()
        w=Plastic(*row) if row else Plastic()
        event=(owner,run)
        last=self.recent.get(event)
        update=last is None or (clock>last[0] and distance>last[1]+.1)
        stale=last is None or clock-last[0]>4 or distance-last[1]>200
        previous=None if stale else last[2]
        pending=[] if stale else list(last[3])
        return Step(self,event,w,clock,distance,update,previous,pending)

class Step:
    def __init__(self,store,event,weights,clock,distance,update,previous,pending):
        self.store,self.event,self.w=store,event,weights
        self.clock,self.distance,self.update=clock,distance,update
        self.previous,self.pending=previous,pending

    def feedback(self,hidden):
        # The same 28-channel grouping is used to compress and lift the hidden state.
        small=hidden.reshape(-1,WIDTH,CHANNELS//WIDTH).mean(axis=(0,2))
        self.x=unit(small-small.mean())
        forecast=self.w.forecast(self.x)
        return np.repeat(forecast,CHANNELS//WIDTH)*np.sqrt(WIDTH)*.018

    def finish(self,probabilities,observed):
        # Predict first. The current target can only affect subsequent decisions.
        if not self.update:return
        if self.previous is not None:
            self.w.learn_transition(self.previous,self.x)
        remaining=[]
        for point,x,p in self.pending:
            if point<=self.distance:
                self.w.learn_road(x,p,observed(point))
            else:
                remaining.append((point,x,p))
        remaining.append((self.distance+26,self.x,probabilities.copy()))
        if self.previous is not None or len(remaining)<=len(self.pending):
            with closing(sqlite3.connect(self.store.path)) as db,db:
                db.execute('INSERT OR REPLACE INTO fast_v1 VALUES(?,?,?)',
                           (self.event[0],self.w.version,self.w.dump()))
        self.store.recent[self.event]=(self.clock,self.distance,self.x,remaining[-8:])
        self.store.recent.move_to_end(self.event)
        while len(self.store.recent)>32:self.store.recent.popitem(last=False)
