"""The C++ part of the game, as long as the server is still Python. It is built when it is loaded; make compiles only what changed."""
import ctypes as C,json,os,subprocess
from pathlib import Path
import engine
HERE=Path(__file__).resolve().parent
def _load():
    out=HERE/'.cache/native';out.mkdir(parents=True,exist_ok=True)
    import fcntl
    with open(out/'lock','ab') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        r=subprocess.run(['make','-s','-j',str(min(8,os.cpu_count() or 1)),'OUT=.cache/native'],cwd=HERE,capture_output=True,text=True)
        if r.returncode:raise RuntimeError('The game could not be built.\n'+r.stderr[-4000:])
        C.CDLL(engine._lib._name,mode=C.RTLD_GLOBAL)                    # the game calls the engine by name
        lib=C.CDLL(str(out/'game.so'))
    lib.game_open.argtypes=[C.c_char_p,C.c_char_p];lib.game_ask.argtypes=[C.c_void_p,C.c_char_p];lib.game_ask.restype=C.c_void_p;lib.game_free.argtypes=[C.c_void_p]
    lib.game_table.argtypes=[C.c_char_p,C.POINTER(C.c_double),C.c_int];lib.driver_new.argtypes=[C.c_char_p];lib.driver_new.restype=C.c_void_p;lib.driver_free.argtypes=[C.c_void_p]
    return lib
lib=_load()
def open_(data=None):
    lib.game_open(str(HERE).encode(),str(data or HERE/'.cache').encode())
open_()
def ask(handle,**question):
    """One question as JSON to a thing of the game, and its answer. Errors come back as ValueError."""
    p=lib.game_ask(handle,json.dumps(question).encode())
    try:r=json.loads(C.string_at(p))
    finally:lib.game_free(p)
    if 'error' in r:raise ValueError(r['error'])
    return r['answer']
