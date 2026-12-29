"""Saved cars, one per owner. Work on them is done by hand (bay.py), and every change goes through Assembly; see engine/DESIGN.md."""
import gzip, hashlib, json, os, secrets, subprocess, sys, tempfile, threading, time, zlib
from collections import OrderedDict, deque
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from assembly import Assembly, PARTS, SCREWS, catalogue, short
from room_paths import data_path
from look import look, stance, held
from builds import plan, target
from weather import dry_shod
from wear import shelved
from parts.tables import CORNERS
from parts.holding import fittings
from talk import Talk
from bay import Bay,Hands
from parts.handtools import PLACES,listed
import kept,mechanic,sight

HOME=Path(__file__).resolve().parents[1]/'.cache'/'garage'
MOST_BUILDS=20
OPS={'flush','turn','torque','remove','fit','adjust','measure','service','repair','build','reset','strip','paint'}
# None of them can be ordered from outside: all work is done by hand, see bay.py.
NOBODY={'paint':'Paint is sanded, masked, sprayed and dried in a booth. That cannot be done by hand in this garage yet, so the car keeps the paint it has'}
MOST_KEYS=5                              # agents one owner can let in at the same time
KEY='garage-'                            # how an agent's key starts; it opens one garage and nothing else

@lru_cache(1)
def page():return kept.table('page',written)
def written():
    plain=json.dumps(dict(catalogue(),joined=held(),fittings=fittings(),handtools=listed(),places=PLACES,order=list(PARTS)),separators=(',',':')).encode();return dict(plain=plain,small=gzip.compress(plain,6,mtime=0))
@lru_cache(1)
def drawings():
    """The catalogue as JSON, built once per process in a thread: placing the screws takes seconds and must not hold up the server."""
    pool=ThreadPoolExecutor(1);job=pool.submit(lambda:page()['plain']);pool.shutdown(wait=False)
    threading.Thread(target=lambda:(job.exception(),mechanic.ready(),Bay(Assembly())),daemon=True).start();return job      # and then what every bay needs: the first one costs more, so nobody waits for that one

@lru_cache(1)
def packed():
    """The catalogue as it goes over the line: plain, gzipped, and the tag of this version."""
    body=drawings().result();return body,page()['small'],'"'+hashlib.sha256(body).hexdigest()[:20]+'"'

COUNTS=('fitted','removed','tightened','turns','adjusted','measured')
class Counted(Assembly):
    """A car that counts what is done to it. `tally` holds the counts by who did it: you, agent, or the crew inside a whole job."""
    def __init__(self,saved=None,seed=0,tally=None,who='you'):
        self.tally={k:dict(v) for k,v in (tally or {}).items()};self.who=who;super().__init__(saved,seed)
    def count(self,what,n=1):
        t=self.tally.setdefault(self.who,dict.fromkeys(COUNTS,0));t[what]=round(t.get(what,0)+n,3)
    def noted(self,op,do):
        """A screw is tightened when its torque passes four fifths of what is specified, by whatever tool and in however many pulls."""
        v=self.screws.get(op.get('id'));was=tuple(v) if v else None;out=do(op);v=self.screws[op['id']];enough=.8*SCREWS[op['id']]['torque']
        self.count('turns',abs(v[0]-was[0]))
        if was[2]<enough<=v[2] and v[3]>0:self.count('tightened')
        return out
    def do_turn(self,op):return self.noted(op,super().do_turn)
    def do_torque(self,op):return self.noted(op,super().do_torque)
    def do_fit(self,op):
        out=super().do_fit(op)
        if op['id'] in PARTS:self.count('fitted')
        return out
    def do_remove(self,op):
        out=super().do_remove(op)
        if op['id'] in PARTS:self.count('removed')
        return out
    def do_adjust(self,op):out=super().do_adjust(op);self.count('adjusted');return out
    def do_flush(self,op):out=super().do_flush(op);self.count('adjusted');return out
    def do_measure(self,op):
        f=getattr(super(),'do_measure',None)
        if not f:raise ValueError('Nothing to measure')
        out=f(op);self.count('measured');return out
    def by_crew(self,op,do):
        me,self.who=self.who,'crew'
        try:return do(op)
        finally:self.who=me
    def do_service(self,op):return self.by_crew(op,super().do_service)
    def do_build(self,op):return self.by_crew(op,super().do_build)
    # Taking the car apart, or getting it back as delivered, begins a new build.
    def do_strip(self,op):out=self.by_crew(op,super().do_strip);self.tally={};return out
    def do_reset(self,op):
        who,out=self.who,super().do_reset(op);self.tally,self.who={},who;return out

class Garage(Talk,Hands):
    def __init__(self,home=None):
        self.begin_talk();self.begin_hands()
        self.legacy=HOME if home is None else Path(home)
        self.home=data_path(HOME,"garage") if home is None else Path(home);self.lock=threading.RLock();self.open=OrderedDict()
        self.pending_sync=False
        self.versions={}                                  # file name -> how often that car was saved: a drive returns only the version that it took
        self.tallies={}                                   # file name -> what was done to that car, see Counted
        self.epoch=secrets.token_hex(4);self.news={}      # what changed lately in each garage, for a page that watches an agent work
        self.driving=threading.BoundedSemaphore(2);self.blowing=threading.BoundedSemaphore(2)
        drawings()
    @property
    def parts(self):return drawings().result()
    @property
    def packed(self):return packed()
    def file(self,owner):
        if isinstance(owner,str) and owner.startswith(KEY):
            name=self.keys().get(hashlib.sha256(owner.encode()).hexdigest(),{}).get('car')
            if not name:raise ValueError('This garage key is not valid any more. Ask the owner for a new one')
            return self.home/name
        if not isinstance(owner,str) or len(owner)!=40 or not owner.isalnum():raise ValueError('Invalid profile')
        return self.home/(hashlib.sha256(owner.encode()).hexdigest()[:40]+'.json')
    def car(self,owner):
        """The owner's assembly, from memory or disk."""
        with self.lock:
            self.sync_directory()
            f=self.file(owner);car=self.open.pop(f.name,None)
            if car is None:
                source=f if f.exists() else self.legacy/f.name
                saved=json.loads(source.read_text()) if source.is_file() else None;car=Assembly(saved,zlib.crc32(f.name.encode()));self.tallies[f.name]=(saved or {}).get('steps') or {}
            self.open[f.name]=car
            while len(self.open)>16:self.open.popitem(last=False)
            return car
    def counted(self,owner):
        """The same car, as one that counts what is done to it."""
        with self.lock:
            car=self.car(owner);name=self.file(owner).name
            if not isinstance(car,Counted):car=Counted(car.save(),car.seed,self.tallies.get(name));self.open[name]=car
            return car
    def version(self,owner):
        with self.lock:return self.versions.get(self.file(owner).name,0)
    def save(self,owner,candidate=None,newer=True):
        """Store the car. `newer` is False when somebody only measured it: then a drive that is still out may bring its car back."""
        with self.lock:
            f=self.file(owner);self.home.mkdir(parents=True,exist_ok=True)
            if candidate is None:candidate=self.car(owner)
            fd,new=tempfile.mkstemp(dir=self.home,suffix='.new')
            try:
                with os.fdopen(fd,'w',encoding='utf-8') as stream:
                    # The counts stand beside the car: two cars that are built the same are equal however they came to be.
                    json.dump(dict(candidate.save(),steps=self.tallies.get(f.name,{})),stream,separators=(',',':'))
                    stream.flush();os.fsync(stream.fileno())
                os.replace(new,f)
                self.open.pop(f.name,None)
                if newer:self.versions[f.name]=self.versions.get(f.name,0)+1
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
    # ---------- agents: a key that opens this garage only, and what they do in it ----------
    def keys(self):
        f=self.home/'agents.json'
        try:return json.loads(f.read_text(encoding='utf-8')) if f.is_file() else {}
        except ValueError:return {}
    def write_keys(self,keys):
        self.home.mkdir(parents=True,exist_ok=True);fd,new=tempfile.mkstemp(dir=self.home,suffix='.new')
        try:
            with os.fdopen(fd,'w',encoding='utf-8') as stream:json.dump(keys,stream)
            os.replace(new,self.home/'agents.json')
        finally:Path(new).unlink(missing_ok=True)
    def grant(self,owner):
        """A new key for an agent. Only its hash is kept, and the oldest one goes when there are too many."""
        with self.lock:
            if isinstance(owner,str) and owner.startswith(KEY):raise ValueError('Only the owner can let an agent in')
            car=self.file(owner).name;keys=self.keys();mine=[k for k,v in keys.items() if v['car']==car]
            for k in mine[:max(0,len(mine)-MOST_KEYS+1)]:del keys[k]
            key=KEY+secrets.token_urlsafe(24);keys[hashlib.sha256(key.encode()).hexdigest()]=dict(car=car);self.write_keys(keys)
            return dict(key=key,agents=min(len(mine)+1,MOST_KEYS))
    def revoke(self,owner):
        with self.lock:
            if isinstance(owner,str) and owner.startswith(KEY):raise ValueError('Only the owner can send agents away')
            car=self.file(owner).name;keys=self.keys();left={k:v for k,v in keys.items() if v['car']!=car};self.write_keys(left);return dict(agents=0,gone=len(keys)-len(left))
    def tell(self,owner,changed=None,**more):
        """Note a change for whoever watches this garage."""
        n=self.news.setdefault(self.file(owner).name,dict(rev=0,log=deque(maxlen=200)));n['rev']+=1;n['log'].append(dict(rev=n['rev'],agent=str(owner).startswith(KEY),**(dict(changed=changed) if changed else {}),**more))
    def since(self,owner,mark):
        """News after `mark`, as the page last saw it. Too old a mark gets the whole car, as the text of sight.still()."""
        n=self.news.get(self.file(owner).name,dict(rev=0,log=()));now=f"{self.epoch}.{n['rev']}";epoch,_,rev=str(mark or '').partition('.')
        car=self.file(owner).name;out=dict(mark=now,agents=sum(v['car']==car for v in self.keys().values()))
        if epoch!=self.epoch or not rev.isdigit() or int(rev)>n['rev']:return out if not mark else dict(out,still=sight.still(self.car(owner)))
        log=[x for x in n['log'] if x['rev']>int(rev)]
        if len(log)<n['rev']-int(rev):return dict(out,still=sight.still(self.car(owner)))
        # A change too big for the log is not in it, so the page gets the whole car.
        if any(not {'changed','say','talk','drive'}&x.keys() for x in log):return dict(out,still=sight.still(self.car(owner)),steps=self.steps(owner))
        return dict(out,news=log)
    def steps(self,owner):
        """What was done to this car since it was last delivered or taken apart, by who did it."""
        with self.lock:return {k:dict(v) for k,v in self.tallies.get(self.file(owner).name,{}).items()}
    def shown(self,owner,op,agent):
        """The car for whoever looks at it. The others wait only while it is written down, not while the answer is worked out."""
        with self.lock:text=sight.still(self.car(owner));steps=self.steps(owner)
        car=sight.seen(text)
        if op=='look':name,d=look(car);return dict(name=name,look=d,stance=stance(car))
        found=dict(inspect=sight.moves(car));return found if op=='inspect' else dict(state=sight.state(car,agent),steps=steps,**found,mine=[b['name'] for b in self.mine(owner)])
    def drive(self,owner,d):
        """A test drive with a copy of the car, in a process of its own so that races on this host keep their pace.
        With `counts` it is the car itself: its wear, damage and kilometres stay on it."""
        counts=bool(d.get('counts'));mode=d.get('mode','Balanced');weather=d.get('weather','Dry');laps=d.get('laps',1)
        if mode not in ('Balanced','Push','Save fuel','Protect tyres','Drift','Slow down'):raise ValueError('mode is one of Balanced, Push, Save fuel, Protect tyres, Drift, Slow down')
        if weather not in ('Dry','Rain'):raise ValueError('weather is Dry or Rain')
        if laps not in (1,2):raise ValueError('laps is 1 or 2')
        with self.lock:car=self.car(owner);saved=car.save();text=sight.still(car)
        found=sight.seen(text).inspect()
        if not found['ready']:raise ValueError('The car cannot start. '+'. '.join(p['text'] for p in found['problems'] if p['level']=='stop')[:600])
        if not self.driving.acquire(blocking=False):raise ValueError('Two test drives are already running. Try again in a few seconds')
        try:
            self.tell(owner,say=f'Test drive, {mode}, {weather.lower()} road')
            r=subprocess.run([sys.executable,str(Path(__file__).with_name('testdrive.py'))],input=json.dumps(dict(car=saved,mode=mode,weather=weather,laps=laps,counts=counts)),capture_output=True,text=True,encoding='utf-8',timeout=240,env=dict(os.environ,OPENBLAS_NUM_THREADS='1',PYTHONUTF8='1'))
            if r.returncode:raise RuntimeError('The test drive failed: '+(r.stderr.strip().splitlines() or ['no message'])[-1])
            out=json.loads(r.stdout)
        except subprocess.TimeoutExpired:raise RuntimeError('The test drive took too long') from None
        finally:self.driving.release()
        with self.lock:
            back=out.pop('car',None)
            if back is not None:
                out['counted']=self.car(owner).save()==saved
                if out['counted']:
                    if weather=='Rain':back=shelved(dry_shod(back,saved),saved,['tyre.'+c for c in CORNERS if saved['parts'].get('tyre.'+c,{}).get('variant')!='wet'])
                    old=self.car(owner);car=Assembly(back);car.set['fuel']=old.set['fuel'];self.save(owner,car);self.tell(owner,None)
            self.tell(owner,say=out['summary'])
        return dict(drive=out)
    def wind(self,job,seconds):
        if not self.blowing.acquire(blocking=False):raise ValueError('The wind tunnel is in use. Try again in a few seconds')
        try:
            r=subprocess.run([sys.executable,str(Path(__file__).with_name('tunnel.py'))],input=json.dumps(job),capture_output=True,text=True,encoding='utf-8',timeout=seconds,env=dict(os.environ,OPENBLAS_NUM_THREADS='1',PYTHONUTF8='1'))
            if r.returncode:raise RuntimeError('The wind tunnel failed: '+(r.stderr.strip().splitlines() or ['no message'])[-1])
            out=json.loads(r.stdout)
        except subprocess.TimeoutExpired:raise RuntimeError('The wind tunnel took too long') from None
        finally:self.blowing.release()
        if 'refused' in out:raise ValueError(out['refused'])
        return out
    def tunnel(self,owner,d):
        """A copy of the car on the balance of the wind tunnel (tunnel.py)."""
        with self.lock:saved=self.car(owner).save()
        out=self.wind(dict(car=saved,**{k:d.get(k) for k in ('speed','yaw','height','sweep')}),120)
        with self.lock:self.tell(owner,say=out['summary'])
        return dict(tunnel=out)
    def flow(self,owner,d):
        """The air around the shape that the page draws. It changes nothing on the car and gives no force of it."""
        with self.lock:self.car(owner)
        return dict(flow=self.wind({k:d.get(k) for k in ('size','solid','wheels','yaw','cell')},180))
    def learn(self,owner,d):
        """What the game explains: parts, experiments, lessons, the last drive. It changes nothing on the car."""
        import learn
        return learn.ask(self,owner,d)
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
            standard=target('standard');out.append(dict(name=name,variants={i:v for i,v in car.variant.items() if v!=standard[0][i]},adjusters={i:v for i,v in car.set.items() if v!=standard[1][i]},paint=dict(car.paint)))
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
        return dict(variants=b['variants'],adjusters=b['adjusters'],**({'paint':b['paint']} if 'paint' in b else {}))      # builds from before there was paint leave it alone
    def exchange(self,owner,b):
        """Another car has come, as it is delivered. What was fitted, set and painted on the old one goes with it; what else was ordered stays."""
        with b.lock:
            if b.work:raise ValueError('The mechanic is at work on this car')
            name=self.file(owner).name
            with self.lock:                                            # until the new car is saved nobody opens the garage with the old one
                with self.opening:
                    if self.bays.get(name) is not b:return             # somebody else has just done it
                    del self.bays[name]
                new=Counted(None,self.car(owner).seed);self.tallies[name]=new.tally;self.save(owner,new);self.write(owner,'bay',{k:v for k,v in b.shop.keep().items() if k=='boxes'});self.tell(owner)
        self.post(owner,'garage','The other car is here, as delivered. The old one is gone.')
    def request(self,d,agent=False,crew=()):
        """One request from the page or a mechanic. Work on the car is `hands` (bay.py). `crew` has the operations of assembly.py that the caller may use directly;
        requests from outside never have any, only the game itself and its tests do."""
        owner=d.get('owner');op=d.get('op');key=str(owner).startswith(KEY);agent=agent or key
        if key:self.heard[self.file(owner).name]=time.monotonic()
        # The hands take their time, so they must not hold the lock of all garages.
        if op=='hands':return self.hands(owner,d,agent)
        if op=='order':return self.order_parts(owner,d,agent)
        if op=='job':return self.job(owner,d,agent)
        if op=='around':return dict(around=self.around(owner))
        if op=='leave':return self.leave(owner)
        if op in ('state','look','inspect'):return self.shown(owner,op,agent)
        if op=='since':
            with self.lock:self.car(owner);out=dict(self.since(owner,d.get('mark')),mechanic=self.presence(owner))
            return out if 'still' not in out else dict({k:v for k,v in out.items() if k!='still'},state=sight.state(sight.seen(out['still'])))
        with self.lock:
            car=self.car(owner);out={}
            if op=='talk':return self.talk(owner,d)
            if op=='write':return dict(message=self.post(owner,'agent' if agent else 'you',d.get('text'),**({'lang':'zh'} if d.get('lang')=='zh' and not agent else {})))
            if op=='lastdrive':return dict(drive=self.read(owner,'drive',None))
            if op=='say':
                self.file(owner);self.tell(owner,say=' '.join(str(d.get('text','')).split())[:240]);return dict(said=True)
            if op=='keep':return self.keep(owner,d.get('name'),car)
            if op=='drop':return self.keep(owner,d.get('name'))
            if op=='plan':return dict(plan={k:v for k,v in plan(car,self.order(owner,d)).items() if k in ('id','parts','adjusters')})      # what to do, not how the car is
            if op=='build' and d.get('own') is not None:d={k:v for k,v in d.items() if k!='own'}|{'id':self.order(owner,d)}
            many='ops' in d;ops=d['ops'] if many else [{k:v for k,v in d.items() if k not in ('owner','inspect')}]
            if not isinstance(ops,list) or not 0<len(ops)<=2000:raise ValueError('Choose between 1 and 2,000 garage jobs')
            tally=self.tallies.get(self.file(owner).name);who='agent' if agent else 'you';before=car.save();car=Counted(before,car.seed,tally,who);measured=[]
            changed={'parts':{},'screws':{},'adjusters':{}};done=0;pulls,felt=[],{}
            for x in ops:
                try:
                    if not isinstance(x,dict) or x.get('op') not in OPS:raise ValueError('Unknown garage operation')
                    if x['op'] not in set(crew):raise ValueError(NOBODY.get(x['op'],'Nobody does that for you. All work on the car is done by hand'))
                    # Service and builds perform several workshop operations. A
                    # later adjustment may fail after a part has been replaced.
                    candidate=Counted(car.save(),car.seed,car.tally,who) if x['op'] in ('service','build') else car
                    turned=x['op'] in ('turn','torque') and x.get('id') in SCREWS;was=tuple(car.screws[x['id']]) if turned else None
                    result=candidate.act(x)
                    if turned:seen,felt[x['id']]=sight.pull(x,was,short(candidate.screws[x['id']]),result);pulls.append(seen)
                    if 'measured' in result:measured.append(result.pop('measured'))
                    car=candidate
                except (KeyError,TypeError,ValueError) as e:
                    if not many:raise ValueError(str(e))
                    out['error']=str(e);break
                for k,v in result.pop('changed',{}).items():changed.setdefault(k,{}).update(v)
                out.update(result);done+=1
            changed=sight.changed(changed,felt);more=dict(measured=measured) if measured else {}
            if done:
                name=self.file(owner).name;old=self.tallies.get(name);self.tallies[name]=car.tally
                try:self.save(owner,car,any(x['op']!='measure' for x in ops[:done]) or car.save()!=before)
                except BaseException:self.tallies[name]=old or {};raise
                if agent and car.save()!=before:self.worked(owner,before,car.save())
                more['steps']=self.steps(owner);more['log']=car.record();self.tell(owner,changed if len(json.dumps(changed))<200000 else None,**more)
            out.update(changed=changed,done=done,**(dict(pulls=pulls) if pulls else {}),**more)
            if d.get('inspect'):out['inspect']=sight.report(car) if crew else sight.moves(car)
            return out
