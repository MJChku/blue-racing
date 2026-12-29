"""Tables that are worked out from the catalogue once and then read from a file, so that the game does not think about its own parts anew at every start.

A table is a dict of arrays and bytes, and comes back bit for bit. Its file lies beside the engine build in engine/.cache, one for each table, and carries a fingerprint
of everything that a table is made from: all our Python, the lists of parts, the model of the car, the engine and the numpy that did the sums. What does not fit or is
damaged is worked out anew. A file is written whole under another name and then renamed, so nobody ever reads half of one, and two starts at once do no harm.
"""
import functools,hashlib,importlib,json,os,struct,sys,tempfile,time
from pathlib import Path
import numpy as np
import engine
HERE=Path(__file__).resolve().parent
FOLDER=engine.CACHE.parent/'tables';MAGIC=b'blue-racing tables 1\n';KEEP=3      # files of one table: whoever goes back to another version finds it again
def sources():
    """Every file of ours that a table could come from. Too many rather than one too few: a table for nothing costs seconds, a wrong one a wrong car."""
    return sorted([p for d in ('.','parts','engine') for p in (HERE/d).glob('*.py') if not p.name.startswith(('test_','check_'))]+[p for d in ('parts','engine','race/shop') for p in (HERE/d).glob('*.json')]+[HERE/'race/assets/car.glb'])
def instructions():
    """What numpy may use of this processor: it can change the last digit. Older versions of numpy have the list under another name."""
    for home in ('numpy._core','numpy.core'):
        try:return sorted(k for k,v in importlib.import_module(home+'._multiarray_umath').__cpu_features__.items() if v)
        except (ImportError,AttributeError):pass
    return []
@functools.lru_cache(1)
def fingerprint():
    h=hashlib.blake2b(MAGIC+engine._marks['engine'],digest_size=16);h.update(repr((sys.version,np.__version__,sys.byteorder,instructions())).encode())
    for p in sources():b=p.read_bytes();h.update(f'\n{p.relative_to(HERE).as_posix()} {len(b)}\n'.encode());h.update(b)
    return h.digest()
def read(path,mark):
    """The table in this file, or None."""
    try:
        with open(path,'rb') as f:
            head=f.read(len(MAGIC)+40)
            if len(head)<len(MAGIC)+40 or not head.startswith(MAGIC) or head[len(MAGIC):][:16]!=mark:return None
            n=struct.unpack('<q',head[-8:])[0]
            if n!=os.fstat(f.fileno()).st_size-len(head) or n<8:return None
            body=np.fromfile(f,np.uint8)
        if hashlib.blake2b(body,digest_size=16).digest()!=head[len(MAGIC)+16:-8]:return None
    except OSError:return None
    body.flags.writeable=False;start=8+int(body[:8].view('<i8')[0]);out={}      # who shares a table does not change it
    for name,kind,shape,at,size in json.loads(body[8:start].tobytes()):
        x=body[start+at:start+at+size];out[name]=x.tobytes() if kind=='bytes' else x.view(kind).reshape(shape)
    return out
def write(path,mark,table):
    rows,data,at=[],[],0
    for name,x in table.items():
        raw=x if type(x) is bytes else np.ascontiguousarray(x).tobytes();rows.append((name,'bytes' if type(x) is bytes else x.dtype.str,None if type(x) is bytes else x.shape,at,len(raw)))
        raw+=bytes(-len(raw)%64);data.append(raw);at+=len(raw)
    head=json.dumps(rows).encode();head+=b' '*(-(len(head)+8)%64);body=struct.pack('<q',len(head))+head+b''.join(data)
    path.parent.mkdir(parents=True,exist_ok=True);fd,new=tempfile.mkstemp(dir=path.parent,suffix='.new')
    try:
        with os.fdopen(fd,'wb') as f:f.write(MAGIC+mark+hashlib.blake2b(body,digest_size=16).digest()+struct.pack('<q',len(body))+body);f.flush();os.fsync(f.fileno())
        os.replace(new,path)
    finally:Path(new).unlink(missing_ok=True)
def tidy(name):
    """Older files of this table go. A program that still uses one has it in memory."""
    old=sorted(FOLDER.glob(name+'-*.table'),key=lambda p:p.stat().st_mtime,reverse=True)
    for p in old[KEEP:]+[p for p in FOLDER.glob('*.new') if time.time()-p.stat().st_mtime>3600]:p.unlink(missing_ok=True)      # .new: somebody was stopped in the middle
def table(name,make):
    """The table of this name: from its file, or from make() when there is none that fits."""
    mark=fingerprint();path=FOLDER/f'{name}-{mark.hex()[:20]}.table';out=read(path,mark)
    if out is None:
        out=make()
        try:write(path,mark,out);tidy(name)
        except OSError:pass                                     # a full or a locked disk: then it is worked out again next time
    return out
