"""Saved cars, one per owner. Every change goes through Assembly.act; see engine/DESIGN.md."""
import hashlib, json, os, tempfile, threading
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from assembly import Assembly, catalogue
from room_paths import data_path
from look import look, stance, held
from builds import plan, target

HOME=Path(__file__).resolve().parents[1]/'.cache'/'garage'
MOST_BUILDS=20
OPS={'turn','torque','remove','fit','adjust','service','repair','build','reset'}

@lru_cache(1)
def drawings():
    """The catalogue as JSON, built once per process in a thread: placing the screws takes seconds and must not hold up the server."""
    pool=ThreadPoolExecutor(1);job=pool.submit(lambda:json.dumps(dict(catalogue(),joined=held()),separators=(',',':')).encode());pool.shutdown(wait=False);return job

class Garage:
    def __init__(self,home=None):
        self.legacy=HOME if home is None else Path(home)
        self.home=data_path(HOME,"garage") if home is None else Path(home);self.lock=threading.RLock();self.open=OrderedDict()
        self.pending_sync=False
        drawings()
    @property
    def parts(self):return drawings().result()
    def file(self,owner):
        if not isinstance(owner,str) or len(owner)!=40 or not owner.isalnum():raise ValueError('Invalid profile')
        return self.home/(hashlib.sha256(owner.encode()).hexdigest()[:40]+'.json')
    def car(self,owner):
        """The owner's assembly, from memory or disk."""
        with self.lock:
            self.sync_directory()
            f=self.file(owner);car=self.open.pop(f.name,None)
            if car is None:
                source=f if f.exists() else self.legacy/f.name
                car=Assembly(json.loads(source.read_text()) if source.is_file() else None)
            self.open[f.name]=car
            while len(self.open)>16:self.open.popitem(last=False)
            return car
    def save(self,owner,candidate=None):
        with self.lock:
            f=self.file(owner);self.home.mkdir(parents=True,exist_ok=True)
            if candidate is None:candidate=self.car(owner)
            fd,new=tempfile.mkstemp(dir=self.home,suffix='.new')
            try:
                with os.fdopen(fd,'w',encoding='utf-8') as stream:
                    json.dump(candidate.save(),stream,separators=(',',':'))
                    stream.flush();os.fsync(stream.fileno())
                os.replace(new,f)
                self.open.pop(f.name,None)
                self.pending_sync=hasattr(os,'O_DIRECTORY')
            finally:
                Path(new).unlink(missing_ok=True)
            self.sync_directory()
            self.open[f.name]=candidate
            while len(self.open)>16:self.open.popitem(last=False)
    def sync_directory(self):
        # If the rename succeeded but its directory flush failed, retry before
        # serving the new file or acknowledging a pending race settlement.
        if self.pending_sync:
            directory=os.open(self.home,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(directory)
            finally:os.close(directory)
            self.pending_sync=False
    # ---------- the owner's own builds: versions and adjuster positions under a name ----------
    def shelf(self,owner):return self.file(owner).with_suffix('.builds')
    def mine(self,owner):
        f=self.shelf(owner)
        try:return json.loads(f.read_text(encoding='utf-8')) if f.is_file() else []
        except ValueError:return []
    def keep(self,owner,name,car=None):
        """Store the car under `name`, or delete that name when no car is given."""
        name=' '.join(name.split())[:40] if isinstance(name,str) else ''
        if not name:raise ValueError('Give the build a name')
        same=lambda b:b['name'].casefold()==name.casefold();old=self.mine(owner);out=[b for b in old if not same(b)]
        if car is None:
            if len(out)==len(old):raise ValueError('No saved build has this name')
        else:
            if len(out)>=MOST_BUILDS:raise ValueError(f'You can keep {MOST_BUILDS} builds. Delete one first')
            standard=target('standard');out.append(dict(name=name,variants={i:v for i,v in car.variant.items() if v!=standard[0][i]},adjusters={i:v for i,v in car.set.items() if v!=standard[1][i]}))
        f=self.shelf(owner);f.parent.mkdir(parents=True,exist_ok=True);fd,new=tempfile.mkstemp(dir=f.parent,suffix='.new')
        try:
            with os.fdopen(fd,'w',encoding='utf-8') as stream:json.dump(out,stream,separators=(',',':'))
            os.replace(new,f)
        finally:Path(new).unlink(missing_ok=True)
        return dict(mine=[b['name'] for b in out])
    def order(self,owner,d):
        """The build a request names: `id` for the workshop's own, `own` for one the owner saved."""
        if d.get('own') is None:return d.get('id')
        b=next((b for b in self.mine(owner) if b['name']==d['own']),None)
        if not b:raise ValueError('No saved build has this name')
        return dict(variants=b['variants'],adjusters=b['adjusters'])
    def request(self,d):
        """One operation in `op`, or a list in `ops` that stops at the first refusal."""
        with self.lock:
            owner=d.get('owner');car=self.car(owner);op=d.get('op');out={}
            if op=='state':return dict(state=car.state(),inspect=car.inspect(),mine=[b['name'] for b in self.mine(owner)])
            if op=='look':name,d=look(car);return dict(name=name,look=d,stance=stance(car))
            if op=='inspect':return dict(inspect=car.inspect())
            if op=='keep':return self.keep(owner,d.get('name'),car)
            if op=='drop':return self.keep(owner,d.get('name'))
            if op=='plan':return dict(plan=plan(car,self.order(owner,d)))
            if op=='build' and d.get('own') is not None:d={k:v for k,v in d.items() if k!='own'}|{'id':self.order(owner,d)}
            many='ops' in d;ops=d['ops'] if many else [{k:v for k,v in d.items() if k not in ('owner','inspect')}]
            if not isinstance(ops,list) or not 0<len(ops)<=2000:raise ValueError('Choose between 1 and 2,000 garage jobs')
            car=Assembly(car.save())
            changed={'parts':{},'screws':{},'adjusters':{}};done=0
            for x in ops:
                try:
                    if not isinstance(x,dict) or x.get('op') not in OPS:raise ValueError('Unknown garage operation')
                    # Service and builds perform several workshop operations. A
                    # later adjustment may fail after a part has been replaced.
                    candidate=Assembly(car.save()) if x['op'] in ('service','build') else car
                    result=candidate.act(x)
                    car=candidate
                except (KeyError,TypeError,ValueError) as e:
                    if not many:raise ValueError(str(e))
                    out['error']=str(e);break
                for k,v in result.pop('changed',{}).items():changed.setdefault(k,{}).update(v)
                out.update(result);done+=1
            if done:self.save(owner,car)
            out.update(changed=changed,done=done)
            if d.get('inspect'):out['inspect']=car.inspect()
            return out
