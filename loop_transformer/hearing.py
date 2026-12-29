"""What the person in the car hears of loose things on a drive, in the words of somebody who does not know what it is: from where, how loud, how often, where and when.

The blows come from the engine (engine/feel.cpp, engine/holding.cpp), and so does what the noise of the moment covers (engine/hearing.cpp). They are counted and put
into words in C++ (game/room/ears.cpp); a drive does that by itself (Log in drivelog.py). Here is the door to it, for whoever wants to ask about one car or one blow.
"""
import ctypes as C
import numpy as np
import arena,engine                         # arena tells C++ where the head of the driver is
from native import Handle,lib,load
from parts import BOOK
_P=C.POINTER(C.c_double);_blows=engine._lib.ear_blows;_blows.argtypes=[_P,C.c_int,_P,C.c_double,C.c_double,C.c_double,_P]
EAR=np.array(BOOK.box['driver_seat'][1],float)+[0.,.55,0.]      # m, the head over the seat
def _row(v):return np.ascontiguousarray(v,float)
def place(at):
    """Where a person would point."""
    a=_row(at);return load(lib.ears_place(a.ctypes.data))
def loud(rows,speed,rate,load):
    """dB by which each blow stands out of the noise in the car. Below 0 nobody notices it."""
    a=_row(rows).reshape(-1,6);out=np.zeros(len(a));p=lambda x:x.ctypes.data_as(_P);_blows(p(a),len(a),p(EAR),speed,rate,load,p(out));return out
class Ears:
    def __init__(self):self._e=Handle(lib.ears_new(),lib.ears_free)
    def step(self,a,t):
        """After a tick of the room, whose clock now shows t."""
        now=_row([t,a.v,a.s,a.ay,a.gas,a.brake,a.one('rpm')/60,max(a.many('stop_load'))]);r=_row(a.feel_data().get('feel',{}).get('knocks') or []).reshape(-1,6);lib.ears_step(self._e,now.ctypes.data,r.ctypes.data,len(r))
    def words(self):
        """One line for each place from which something is heard, the loudest first."""
        return load(lib.ears_words(self._e))
