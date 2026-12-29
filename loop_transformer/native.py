"""The C++ part of the game, as long as the server is still Python. It is built when it is loaded; make compiles only what changed."""
import ctypes as C,json,os,subprocess,weakref
from collections.abc import Mapping
from pathlib import Path
import engine
HERE=Path(__file__).resolve().parent
def _load(name='game.so'):
    out=HERE/'.cache/native';out.mkdir(parents=True,exist_ok=True)
    import fcntl
    with open(out/'lock','ab') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        r=subprocess.run(['make','-s','-j',str(min(8,os.cpu_count() or 1)),'OUT=.cache/native','.cache/native/'+name],cwd=HERE,capture_output=True,text=True)
        if r.returncode:raise RuntimeError('The game could not be built.\n'+r.stderr[-4000:])
        C.CDLL(engine._lib._name,mode=C.RTLD_GLOBAL)                    # the game calls the engine by name
        lib=C.CDLL(str(out/name))
    lib.game_open.argtypes=[C.c_char_p,C.c_char_p];lib.game_ask.argtypes=[C.c_void_p,C.c_char_p];lib.game_ask.restype=C.c_void_p;lib.game_free.argtypes=[C.c_void_p]
    lib.game_table.argtypes=[C.c_char_p,C.POINTER(C.c_double),C.c_int];lib.driver_new.argtypes=[C.c_char_p];lib.driver_new.restype=C.c_void_p;lib.driver_free.argtypes=[C.c_void_p]
    return lib
lib=_load()
folder='';STATIONS=5208
def open_(data=None):
    global folder;folder=str(data or HERE/'.cache')
    lib.game_open(str(HERE).encode(),folder.encode())
open_()
def ask(handle,**question):
    """One question as JSON to a thing of the game, and its answer. Errors come back as ValueError."""
    p=lib.game_ask(handle,json.dumps(question).encode())
    try:r=json.loads(C.string_at(p))
    finally:lib.game_free(p)
    if 'error' in r:raise ValueError(r['error'])
    return r['answer']

# ---------- the C++ things of a race, as Python sees them until the server is C++ too ----------
# name: answer, arguments. p: a thing, s: a text, d i l u: numbers, D: an array of numbers, t: a text that is ours to free
_CALLS='''game_fault:s game_fields:ts game_text:tp game_text_set:vps game_names:is game_host:vp
car_new:p car_twin:pp car_free:vp car_at:pp car_get:tps car_set:ipss car_spec_set:vpD car_renew:ipi car_fit:vpD car_study:ip car_refresh:ipp car_flip:ipp tape_new:p tape_free:vp tape_at:ip tape_oldest:ip tape_made:vpii tape_keep:ippp tape_cut:ppi kept_free:vp kept_told:tpi kept_world:pp kept_driver:pp diary_new:pddddi diary_free:vp pilot_diary:vpp diary_step:vppd diary_laps:ip diary_data:tp diary_notes:ipD diary_recent:tp diary_looks:tpddD
car_parts_set:ips car_parts_put:ipp car_parts_get:tp car_make:ip car_shoes:ip car_settle:tppi car_seen:tp room_board:ipp car_spec_get:vpD assembly_new:psl assembly_whole:ps assembly_copy:pp assembly_free:vp assembly_ask:tps car_work_out:vp car_driver:pp car_driver_set:vpp
car_loose:ip car_look:ip car_telemetry:tp car_trackside:tp car_cockpit:tp car_pilot:pp car_pilot_set:vpp pilot_new:p pilot_free:vp pilot_copy:pp pilot_at:pp pilot_hear:ipsd pilot_give:ipps pilot_take:ipp pilot_data:tpp
skill_new:ps skill_free:vp skill_get:tp skill_ask:dpiD skill_learn:pDsDi mind_new:ppdd mind_copy:pp mind_free:vp mind_at:pp mind_skill:pp mind_forget:vp mind_blank:vp mind_plan:ipsD mind_speed:dpsi mind_drive:ippdddD
mind_goal:dpp mind_worth:dpp mind_sense:vppd
room_new:p room_free:vp room_at:pp room_world_set:vpp room_tape:vpp room_cars:vppi room_weather_at:pp room_weather_set:ipp room_sky:tpp room_air:vpD room_step:ipd room_part:ipipdD room_met:ipDi room_incident:ippsd room_call:tpps
room_loose:tp room_page:tpp room_pace:ppp room_pace_find:dp diary_heard:tp ears_new:p ears_free:vp ears_step:vpDDi ears_words:tp ears_place:tD weather_new:pss weather_free:vp weather_words:tps weather_wheels:vpdddD weather_at:dpdd weather_ahead:dpd weather_step:vpdd
stage_new:p stage_free:vp stage_run:ippdD stage_show:ippdi stage_read:tpsid stage_mail:tps stage_enter:vps stage_leave:vps stage_clear:vps stage_inform:vpss stage_look:tps stage_next:upu stage_newest:up'''
_TYPE=dict(p=C.c_void_p,s=C.c_char_p,d=C.c_double,i=C.c_int,u=C.c_ulonglong,l=C.c_longlong,D=C.c_void_p,t=C.c_void_p,v=None)
for _c in _CALLS.split():
    _n,_a=_c.split(':');_f=getattr(lib,_n);_f.restype=_TYPE[_a[0]];_f.argtypes=[_TYPE[x] for x in _a[1:]]
broken=[]                                    # what went wrong in Python while C++ was at work
def fault():return broken.pop(0) if broken else ValueError(lib.game_fault().decode())
def ok(r):
    """Every answer below 0 is an error."""
    if broken or r<0:raise fault()
    return r
def text(p):
    try:s=C.string_at(p).decode()
    finally:lib.game_free(p)
    if broken:raise broken.pop(0)
    if s[:1]=='!':raise ValueError(s[1:])
    return s
def load(p):return json.loads(text(p))
def numbers(values):return (C.c_double*len(values))(*values)
class Handle:
    """Owns one C++ thing. ctypes keeps it alive for as long as a call with it runs."""
    __slots__=('_as_parameter_','free')
    def __init__(self,p,free):
        self.free=free;self._as_parameter_=None
        if not p:raise fault()
        self._as_parameter_=C.c_void_p(p)
    def __del__(self):
        if self._as_parameter_ is not None:self.free(self._as_parameter_)
class Live(list):
    """A list of a C++ thing: every change goes there."""
    def __init__(self,values,put):super().__init__(values);self.put=put
class LiveDict(dict):
    def __init__(self,values,put):super().__init__(values);self.put=put
def _telling(kind,names):
    def one(n):
        plain=getattr(kind.__base__,n)
        def f(self,*a,**k):r=plain(self,*a,**k);self.put(self);return r
        return f
    for n in names:setattr(kind,n,one(n))
_telling(Live,('append','extend','insert','remove','pop','clear','__setitem__','__delitem__','__iadd__','sort','reverse'));_telling(LiveDict,('__setitem__','__delitem__','update','pop','clear','setdefault'))
def _number(at,off,kind):
    def get(self):return kind.from_address(getattr(self,at)+off).value
    def put(self,v):kind.from_address(getattr(self,at)+off).value=v
    return get,put
def _field(at,kind,off,n):
    if kind=='d' and n>1:
        a=C.c_double*n
        def put(self,v):a.from_address(getattr(self,at)+off)[:]=[float(x) for x in v]
        return property(lambda self:Live(a.from_address(getattr(self,at)+off)[:],lambda v:put(self,v)),put)
    if kind=='s':return property(lambda self:text(lib.game_text(getattr(self,at)+off)),lambda self,v:lib.game_text_set(getattr(self,at)+off,(v or '').encode()))
    if kind=='o':                            # the number, and behind it whether there is one
        def get(self):p=getattr(self,at)+off;return C.c_double.from_address(p).value if C.c_bool.from_address(p+8).value else None
        def set_(self,v):
            p=getattr(self,at)+off
            if v is not None:C.c_double.from_address(p).value=v
            C.c_bool.from_address(p+8).value=v is not None
        return property(get,set_)
    return property(*_number(at,off,dict(d=C.c_double,i=C.c_int,l=C.c_int64,b=C.c_bool)[kind]))
def fields(of,at='_at',**names):
    """Gives a class the plain numbers of the C++ thing `of`, which lies at the address `at`. Names may differ: names=dict(python='cpp')."""
    other={v:k for k,v in names.items()}
    def dress(cls):
        for name,kind,off,n in load(lib.game_fields(of.encode())):
            name=other.get(name,name)
            if name not in cls.__dict__:setattr(cls,name,_field(at,kind,off,n))
        return cls
    return dress
def listed(name,make=lambda x:x,back=lambda x:x):
    """A field that goes to and fro as JSON."""
    key=name.encode()
    def put(self,v):ok(lib.car_set(self._c,key,json.dumps(back(v)).encode()))
    def get(self):
        v=make(load(lib.car_get(self._c,key)));return Live(v,lambda l:put(self,l)) if type(v) is list else LiveDict(v,lambda d:put(self,d)) if type(v) is dict else v
    return property(get,put)
class Raw(Mapping):
    """What the engine said of a car, as it is at this moment. A change goes to the C++ car."""
    def __init__(self,at,spans):self.at,self.spans=at,spans;n=max(x.stop for x in spans.values());self.all=(C.c_double*n)();C.memmove(self.all,at,8*n)
    def __getitem__(self,k):
        s=self.spans[k]
        if s.stop-s.start==1:return self.all[s.start]
        return Live(self.all[s],lambda v:self.__setitem__(k,v))
    def __setitem__(self,k,v):
        s=self.spans[k];v=[v] if s.stop-s.start==1 else list(v);self.all[s]=v;(C.c_double*len(v)).from_address(self.at+8*s.start)[:]=v
    def update(self,v):
        for k in v:self[k]=v[k]
    def __iter__(self):return iter(self.spans)
    def __len__(self):return len(self.spans)
CARS,ROOMS=weakref.WeakValueDictionary(),weakref.WeakValueDictionary()      # by address
WORK=[]                                      # what Python does during a tick, by number: nothing, look, log, crew, close, written, lap
@C.CFUNCTYPE(None,C.c_int,C.c_void_p,C.c_void_p,C.c_char_p,C.c_char_p,C.c_double)
def _asked(what,race,car,a,b,x):
    try:WORK[what](ROOMS[race] if race else None,CARS[car],a.decode(),b.decode(),x)
    except BaseException as e:broken.append(e)
lib.game_host(_asked)
class Parts:
    """An assembly in C++ (game/car). `like`: one of Python, which it copies with everything that a save leaves out, or its whole() as text."""
    def __init__(self,like):
        self.p=lib.assembly_whole((like if isinstance(like,str) else json.dumps(like.whole())).encode())
        if not self.p:raise fault()
    def __del__(self):lib.assembly_free(self.p)
    def ask(self,ask,x=None):
        r=json.loads(text(lib.assembly_ask(self.p,json.dumps(dict(ask=ask,x=x)).encode())))
        if 'answer' not in r:raise ValueError(r.get('error') or r.get('fault'))
        return r['answer']
    def spec(self):import numpy as np;return np.array(self.ask('spec'))
    def joints(self):return self.ask('joints')
