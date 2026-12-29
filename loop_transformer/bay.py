"""The work bay: one mechanic at one car. It moves the hands for a person at the page, works through the steps of an agent, and shows the page every movement.

The solver (engine/hands_work.cpp through mechanic.py) has one clock, the working time. A person's work runs with the clock on the wall. An agent's steps
run as fast as they can when nobody watches, and at the speed that the owner has chosen while the page is open. The steps are the same.
"""
import threading,time,weakref
from collections import OrderedDict,deque
from assembly import PARTS,SCREWS
import jobs,sight
from mechanic import Shop,PART,SCREW,IDS,SCREW_IDS,STEP,STEPS,BAD,TOOLS,spoken

PICTURES=20.                              # pictures of the work per second on the wall
APART=1.                                  # s of work between two pictures at most, so that who walks round the car is not seen to go through it
WATCHED=3.                                # s after its last question that a page still counts as watching
AWAY=900.                                 # s without a word after which a bay is closed
LONGEST=80                                # steps in one list
HOLD=45.                                  # s that one request of an agent waits for its steps
SPEEDS=(1.,2.,4.,8.,16.,32.,64.,128.)     # how fast the work goes at most; Bay.real is what the computer keeps up with
THINKS=12.                                # s after its last step that an agent counts as at work: it thinks about the next
TWO=True                                  # the second mechanic
PEOPLE=dict(nico=('Chen',1.82,80.),lea=('Lin',1.68,58.))      # name, m and kg; one leads, the other helps
LEADS='nico'                              # until the owner chooses
HALT='The owner told you to stop'
class Halt(Exception):pass

class Bay:
    def __init__(self,car,kept=None,lead=None):
        self.shop=Shop(car,kept);self.lock=self.shop.lock;self.car=car      # one lock for both, so nobody waits for the other the wrong way round
        self.lead=None
        self.film=deque(maxlen=600);self.number=0;self.mark=self.shop.changed(0)[0];self.shot=0.
        self.seen=-1e9;self.speed=1.;self.at=time.monotonic();self.saved=time.monotonic();self.dirty=False;self.begun=False;self.paused=False;self.agent_at=-1e9;self.stage='';self.real=None;self.went=None;self.asking=set();self.old=None
        self.work=None;self.bell=threading.Condition(self.lock);self.last=None;self.end=None;self.told=None;self.results=[];self.told_up_to=0;self.counted=self.shop.frame()['time'];self.waited=self.shop.passed
        if TWO:self.crew(lead if lead in PEOPLE else LEADS)
    def crew(self,lead):
        """Who leads; the other one stands by. They change places only with empty hands, and he only from where he stands by."""
        if lead not in PEOPLE:raise ValueError('There is no such mechanic')
        if lead==self.lead:return
        s=self.shop;h=s.him()
        if self.work or s.busy or any(x['kind'] for x in s.frame()['hands']+(h['hands'] if h else [])):raise ValueError('My hands are still busy. Choose again when the work is done')
        s.works(*PEOPLE[lead][1:]);name,*size=next(v for k,v in PEOPLE.items() if k!=lead);s.helper(*size,*([h['body'][:3]] if h else []));s.partner=name;self.lead=lead
    def told_why(self):
        """Why the other one comes, once for each part in a job."""
        text=self.shop.calls()
        if text and self.work is not None:
            if text in self.work.setdefault('called',set()):return
            self.work['called'].add(text)
        return text
    @property
    def watched(self):return time.monotonic()-self.seen<WATCHED
    def pace(self,time_=None):
        """Note how fast the work really goes, over the last seconds that somebody watched. Without a time it begins again."""
        now=time.monotonic()
        if time_ is None or self.went is None or now-self.went[0]>5:self.went=None if time_ is None else (now,time_);self.real=None
        elif now-self.went[0]>=1:x=(time_-self.went[1])/(now-self.went[0]);self.real=x if self.real is None else (self.real+x)/2;self.went=(now,time_)
    # ---------- the film ----------
    def shoot(self,always=False):
        """Keep a picture for the page, when one is due."""
        f=self.shop.frame()
        if not always and f['time']-self.shot<min(self.speed/PICTURES,APART)-1e-9:return f
        self.shot=f['time'];self.mark,rows=self.shop.changed(self.mark);landed,self.shop.landed=self.shop.landed,None;self.number+=1
        self.film.append((self.number,line(self.shop),shown(rows),landed));return f
    def pictures(self,since,boxed):
        """What the page has not seen yet; everything when it comes new or too late."""
        out=dict(speed=self.speed,busy=self.shop.busy,agent=bool(self.work) or time.monotonic()-self.agent_at<THINKS,now=self.number,paused=self.paused,stage=self.stage if self.work else '')
        if (self.work or self.shop.busy) and self.real and self.real<.85*self.speed:out['real']=round(self.real,1)      # what the page may say is what is reached
        if self.shop.boxed!=boxed:out.update(boxed=self.shop.boxed,boxes=[dict(b,at=k) for k,b in self.shop.boxes.items() if k not in self.shop.van],
            van=[dict(self.shop.boxes[k],left=round(t)) if k>=0 else dict(part='car',left=round(t)) for k,t in self.shop.van.items()],passed=round(self.shop.passed,1),clock=round(self.shop.passed+self.shop.frame()['time'],1))
        if self.last:out['said']=self.last
        if since is None or not self.film or since<self.film[0][0]-1 or since>self.number:
            self.shoot(True);out['now']=self.number;return dict(out,all=shown(self.shop.changed(0)[1]),pose=self.film[-1][1],takes=self.shop.takes())
        return dict(out,film=[[a,b,*([c] if c else [])] for n,a,b,c in self.film if n>since])
    # ---------- movement ----------
    def advance(self):
        """A person's hands, up to now."""
        now=time.monotonic();dt=min(now-self.at,3. if self.shop.busy else .12);self.at=now      # a step under way keeps to the clock on a slow computer too
        if self.work or dt<=0:return
        dt*=self.speed if self.shop.busy else 1.;was=self.shop.busy;f=None
        while dt>1e-6 and time.monotonic()<now+.25:d=min(dt,STEP);self.shop.step(d);dt-=d;f=self.shoot();why=self.told_why();why and self.say(why)      # and no longer than that: the page waits for the answer
        if was and f:self.pace(f['time'])
        if was and not self.shop.busy:self.finish(self.shoot(True))
    def finish(self,f):
        """A step of a person is over: say what was noticed."""
        tell,self.end=self.end,None;self.say(*told(self.shop,f,tell))
    def say(self,text,note='done'):
        if text or note!='done':self.last=dict(n=(self.last or dict(n=0))['n']+1,text=text,note=note,value=round(self.shop.frame()['value'],3))
    def notice(self):
        """What the hand feels while a person turns or pulls: the click, the end of the thread, a screw that comes out."""
        f=self.shop.frame();now=(f['note'],*f['who'])
        if now!=self.told and not self.shop.busy:
            self.told=now
            if f['note'] not in ('none','done'):self.say(spoken(self.shop,f),f['note'])
    def clear(self):self.end=None;self.told=None

def told(shop,f,tell):
    """What was noticed at the end of a step, and the note of it."""
    said,note=spoken(shop,f),f['note'];fell,shop.fell=shop.fell,None
    if fell is not None:said='. '.join(x for x in (said,f"{PARTS[shop.part_of(fell)]['name']} fell down") if x)
    if tell and note not in BAD:
        try:said='. '.join(x for x in (said,tell(f)) if x)
        except ValueError as e:said,note=str(e),'blocked'
    return said,note
def line(shop):return [round(x,4) for x in shop.line[:73]+shop.line[75:87]+shop.line[89:96]+shop.second()]      # whoever helps comes after it
def shown(rows):
    """Rows for the page, with nothing that eyes do not see: how tight a screw is stays between the screw and the hand."""
    out=[]
    for r in rows:
        l=[int(r[0]),int(r[1]),int(r[2]),*(round(float(x),4) for x in r[3:10])]
        if r[0]==SCREW:v=sight.screw(SCREW_IDS[int(r[1])],[float(r[10]),0.,0.,float(r[12])]);l+=[round(float(v[0]),2),0,1 if r[12]>0 else 0]
        else:l+=[round(float(x),4) for x in r[10:13]]
        out.append(l)
    return out

class Hands:
    """The part of a Garage that is work by hand. Needs its file(), car(), save(), tell(), read(), write(), lock and tallies."""
    def begin_hands(self):self.bays=OrderedDict();self.opening=threading.Lock();self.doors=weakref.WeakValueDictionary()      # opening: held only to look something up; doors: one for each garage that is being opened
    def bay(self,owner):
        name=self.file(owner).name
        def known(b=None):
            with self.opening:
                if b:self.bays[name]=b
                elif not (b:=self.bays.get(name)):return
                b.used=time.monotonic()
                for n in [n for n,x in self.bays.items() if n!=name and not x.work and b.used-x.used>AWAY]:del self.bays[n]      # what it held then lies on the mat
                return b
        if b:=known():return b
        with self.opening:door=self.doors.get(name) or self.doors.setdefault(name,threading.Lock())
        with door:                                             # it takes a second, and only who wants the same garage waits for it
            if b:=known():return b
            with self.lock:car=self.counted(owner);kept=self.read(owner,'bay',{})
            return known(Bay(car,kept,self.read(owner,'crew',{}).get('lead')))
    def same(self,b,owner):
        """The car may have been out since: on the road, in the paint shop, or exchanged. The bay lock is held."""
        with self.lock:car=self.counted(owner)
        if car is not b.car:
            if b.old:self.worked(owner,b.old,b.car.save());b.old=None
            b.car=car;b.shop.sync(car)
        return car
    def commit(self,b,owner,who,final=False):
        """Write what the hands did into the car. The bay lock is held."""
        car=self.same(b,owner);t=b.shop.frame()['time']
        with self.lock:
            if who=='agent' and b.old is None and b.shop.touched():b.old=car.save()      # as it was before what the agent has done since it was last written down
            car.who=who
            if t-b.counted>.5:car.count('seconds',round(t-b.counted,1));b.counted=t
            if b.shop.passed>b.waited:car.count('waited',round(b.shop.passed-b.waited));b.waited=b.shop.passed;b.dirty=True
            changed=b.shop.write(car)
            if changed and any(changed.values()):
                b.dirty=True;self.tallies[self.file(owner).name]=car.tally
                self.tell(owner,sight.changed(changed,{}),steps=self.steps(owner))
            if final or (b.dirty or b.old) and time.monotonic()-b.saved>2:
                b.saved=time.monotonic()
                if b.old:
                    now=car.save()
                    if now!=b.old:self.worked(owner,b.old,now)
                    b.old=None
                if b.dirty:self.save(owner,car)
                b.dirty=False;self.write(owner,'bay',b.shop.keep())
        return changed
    # ---------- requests ----------
    def hands(self,owner,d,agent=False):
        """Movements of a person (`step`, `lead`), the steps of an agent (`steps`, `go_on`), and what the page sees (`see`)."""
        b=self.bay(owner);who='agent' if agent else 'you'
        if b.shop.car_came and not b.work:self.exchange(owner,b);b=self.bay(owner)
        if 'steps' in d or 'go_on' in d:return self.listed(b,owner,d)
        me=threading.get_ident();b.asking.add(me)                  # work at full speed lets go of the bay for whoever asks
        with b.lock:
            b.asking.discard(me)
            if 'speed' in d:
                if d['speed'] not in SPEEDS:raise ValueError('The speed is one of '+', '.join(f'{x:g}' for x in SPEEDS))
                b.speed=float(d['speed']);b.pace()
            if 'pause' in d:b.paused=bool(d['pause'])
            if TWO and 'crew' in d and not agent:b.crew(d['crew']);self.write(owner,'crew',dict(lead=b.lead));b.shoot(True)
            if d.get('stop'):
                b.agent_at=-1e9
                if b.work:b.work['halt']=True
                else:b.shop.stop();b.clear()
            if 'see' in d:b.seen=time.monotonic()
            car=self.same(b,owner)
            if d.get('step') or d.get('lead'):
                if b.work:raise ValueError('The mechanic is at work. Stop the work first, or tell the mechanic')
                b.agent_at=-1e9
            if d.get('step'):
                if not isinstance(d['step'],dict):raise ValueError('A step is an object with do')
                self.commit(b,owner,who);b.shop.stop();b.clear();b.last=None if d.get('quiet') else b.last
                try:b.end=b.shop.begin(d['step'],car)
                except (KeyError,TypeError):raise ValueError('This step is not written the right way') from None
                b.begun=True
            elif d.get('lead') and (not b.shop.busy or d['lead'].get('way')):
                l=d['lead'];move=[max(-.5,min(.5,float(x))) for x in (l.get('move') or (0,0,0))][:3]
                b.shop.lead(move,max(-6.3,min(6.3,float(l.get('twist') or 0))),float(l.get('way') or 0));b.begun=True
            b.advance();b.notice()
            if d.get('lead'):b.shoot(True)                      # who draws by hand sees at once what it does
            if b.begun and (not b.shop.busy and time.monotonic()-b.saved>.4):
                self.commit(b,owner,who,final=time.monotonic()-b.saved>2);b.begun=b.dirty
            return dict(hands=b.pictures(d.get('see') if type(d.get('see')) is int else None,d.get('boxed',-1)) if 'see' in d else {})
    def listed(self,b,owner,d):
        """Steps of an agent, one after the other, until one does not work. The answer has what is done within HOLD seconds; `go_on` waits for the rest."""
        with b.lock:
            if 'steps' in d:
                steps=d['steps']
                if b.work:raise ValueError('My hands are still busy with the last steps')
                if not isinstance(steps,list) or not 0<len(steps)<=LONGEST or not all(isinstance(s,dict) for s in steps):raise ValueError(f'Give a list of 1 to {LONGEST} steps, each an object such as {{"do":"look","at":"rim.fl"}}')
                b.shop.stop();b.clear();self.commit(b,owner,'agent');b.results=[];b.told_up_to=0
                b.work=dict(steps=steps,halt=False);threading.Thread(target=self.labour,args=(b,owner,steps),daemon=True).start()
            elif not b.work and not b.results:raise ValueError('My hands are free')
            end=time.monotonic()+min(HOLD,max(0.,float(d.get('seconds',HOLD))))
            while b.work and (left:=end-time.monotonic())>0:b.bell.wait(min(left,1.))
            new=b.results[b.told_up_to:];b.told_up_to=len(b.results);self.heard[self.file(owner).name]=time.monotonic()
            return dict(did=new,working=bool(b.work),left=max(0,len(b.work['steps'])-len(b.results)) if b.work else 0,holds=self.holds(b),lift=round(b.shop.frame()['lift'],2))
    @staticmethod
    def holds(b):
        return {side:b.shop.id(h['kind'],h['i']) for side,h in zip(('right','left'),b.shop.frame()['hands']) if h['kind']}
    def labour(self,b,owner,steps):
        """The steps of an agent, until one does not work."""
        def work():
            due=[time.monotonic()]
            for s in steps:
                r=self.one(b,owner,s,due);b.results.append({k:v for k,v in r.items() if k not in ('note','who')})
                if not r['ok']:return
        self.busy_with(b,owner,work)
    def busy_with(self,b,owner,work):
        try:work()
        except Halt:pass
        except Exception as e:
            with b.lock:b.results.append(dict(ok=False,said='The work stopped: '+str(e)[:200]))
            raise
        finally:
            with b.lock:
                b.work=None;b.at=b.agent_at=time.monotonic();b.paused=False
                try:self.commit(b,owner,'agent',True)
                finally:b.bell.notify_all()
    def one(self,b,owner,s,due,tries=False):
        """One step from beginning to end, at the pace of whoever watches. Returns {ok, said, note, who, seconds}."""
        with b.lock:
            car=self.commit(b,owner,'agent') and b.car or b.car;t0=b.shop.frame()['time']
            if b.work['halt']:return dict(step=s,ok=False,said=HALT,note='halt')
            try:tell=b.shop.begin(s,car)
            except ValueError as e:tries or b.say(str(e),'blocked');return dict(step=s,ok=False,said=str(e),note='refused')
            except (KeyError,TypeError):return dict(step=s,ok=False,said='This step is not written the right way',note='refused')
        while True:
            while b.paused and b.watched and not b.work['halt']:time.sleep(.05);due[0]=time.monotonic();b.pace()
            with b.lock:
                if b.work['halt']:b.shop.stop();b.shoot(True);return dict(step=s,ok=False,said=HALT,note='halt')
                b.shop.step(STEP);f=b.shoot();busy=b.shop.busy;why=b.told_why()
                if f['time']-t0>900:b.shop.stop();return dict(step=s,ok=False,said='This takes too long',note='refused')
            if why:
                if tries:b.stage=why
                self.post(owner,'agent',why)
            if not busy:break
            if b.watched:                         # the owner sees it in the time that it takes, or faster
                fast=b.speed>16;now=time.monotonic();due[0]=max(due[0],now-(1. if fast else .1))+STEP/b.speed;b.pace(f['time'])      # a hard step takes the computer longer, and the easy ones after it make up for that
                if due[0]>now+(.004 if fast else 0):time.sleep(due[0]-now)
                elif b.asking:time.sleep(.0005)
            else:time.sleep(.0005 if b.asking else 0)
        with b.lock:
            f=b.shoot(True);self.commit(b,owner,'agent');who=b.shop.named(f);said,note=told(b.shop,f,tell);ok=note not in BAD
            if b.shop.extra:self.commit(b,owner,'agent')
            if ok or not tries:b.say(said,note)              # whole jobs: another tool or another way is the next step, and no news
            return dict(step=s,ok=ok,seconds=round(f['time']-t0,1),note=note,who=who,**(dict(said=said) if said else {}))
    # ---------- whole jobs (jobs.py) ----------
    def job(self,owner,d,agent=False):
        """The mechanic does a whole job with the same hands: {do: change|refit|look|finish, parts}, or the id of one of the list. It goes on by itself; `hands` shows it and stops it."""
        kind=d.get('do') or 'change';parts=d.get('parts') or [];asked=next((j for j in jobs.experience()['jobs'] if j['id']==d.get('id')),None)
        if d.get('id') is not None:
            if not asked:raise ValueError('The mechanic does not know this job yet')
            kind,parts=asked['do'],asked['parts']
        elif kind in ('change','refit','mend') and not any(set(parts)==set(j['parts']) for j in jobs.experience()['jobs']):raise ValueError('The mechanic does not know this job yet')      # only what was seen to run to the end
        if kind not in ('change','refit','look','finish','mend','repair') or not isinstance(parts,list) or not all(i in PARTS for i in parts):raise ValueError('There is no such job')
        b=self.bay(owner)
        with b.lock:
            if b.work:raise ValueError('My hands are still busy with the last steps')
            b.shop.stop();b.clear();self.commit(b,owner,'agent' if agent else 'you');b.results=[];b.told_up_to=0;b.work=dict(steps=[],halt=False);b.stage=''
        text=(asked or {}).get('name') or dict(look='Look the car over',finish='Put back what is off',repair='Repair the damage').get(kind) or 'Change: '+', '.join(PARTS[i]['name'].lower() for i in parts)
        if not agent:self.post(owner,'you',text,job=True)
        threading.Thread(target=self.perform_job,args=(b,owner,kind,parts),daemon=True).start();return dict(started=text)
    def perform_job(self,b,owner,kind,parts):
        due=[time.monotonic()];known=jobs.experience();mine=self.read(owner,'skill',{})
        for k in ('first','tools'):known[k]={**known[k],**mine.get(k,{})}
        def say(text):b.stage=text;b.results.append(dict(step={},ok=True,said=text));self.post(owner,'agent',text)
        def do(s):
            if s['do']=='order':
                with b.lock:b.shop.deliver(s['id'],None,b.car);b.dirty=True
                return dict(ok=True)
            r=self.one(b,owner,s,due,True)
            if r['note']=='halt':raise Halt
            return r
        p=jobs.Planner(b.shop,lambda:b.car,do,say,known)
        def work():
            try:
                if kind=='look':p.look()
                elif kind=='finish':p.finish()
                elif kind=='mend':p.mend(parts[0])
                elif kind=='repair':p.repair()
                else:p.change(parts,kind=='change')
            except Halt:
                off=[i for i in PARTS if not b.car.on[i]];say('I stop here, as you said.'+(f" Off the car: {', '.join(PARTS[i]['name'].lower() for i in off[:12])}{f' and {len(off)-12} more' if len(off)>12 else ''}." if off else ''))
            finally:self.write(owner,'skill',dict(first=p.first,tools=p.tools))
        self.busy_with(b,owner,work)
    def leave(self,owner):
        """The person goes out: everything done so far counts."""
        b=self.bay(owner)
        with b.lock:
            if not b.work:b.shop.stop();b.clear();self.commit(b,owner,'you',True)
        return {}
    def order_parts(self,owner,d,agent=False):
        """Parts from the store, or 'car' for another car. They come with the van, later, and are not on the car."""
        ids=d.get('id');ids=ids if isinstance(ids,list) else [ids]
        if 'tub' in ids:raise ValueError('The tub is the car itself: it is one piece of carbon, and all else is bolted to it. It cannot be changed or mended here. If it is broken, order another car')
        if ids==['car']:
            if agent:raise ValueError('Only the owner can order another car')
            b=self.bay(owner)
            with b.lock:
                car=self.same(b,owner);b.shop.deliver_car();b.dirty=True;b.shoot(True);self.commit(b,owner,'you',True);left=b.shop.van[-1]
            self.post(owner,'garage','Another car is ordered. The van that brings it takes this one away.');return dict(ordered=ids,minutes=round(left/60))
        if not 0<len(ids)<=40 or not all(i in PARTS for i in ids):raise ValueError('Name 1 to 40 parts of the parts list')
        b=self.bay(owner)
        with b.lock:
            car=self.same(b,owner)
            for i in ids:b.shop.deliver(i,d.get('variant'),car)
            b.dirty=True;b.shoot(True);self.commit(b,owner,'agent' if agent else 'you',True);return dict(ordered=ids,minutes=round(max(b.shop.van.values(),default=0.)/60))
    def around(self,owner):
        """What the eye sees from the middle of the workshop."""
        b=self.bay(owner)
        with b.lock:
            f=b.shop.frame();_,rows=b.shop.changed(0);lies=[(IDS[int(r[1])],r) for r in rows if r[0]==PART and r[1]<len(PARTS) and int(r[2]) in (1,2)]
            on=lambda r:next((n for n,(a,z,c,e,h) in ((n,p) for n,p in PLACES.items() if n in ('mat','mat2','cart','bench','floor','back','scrap')) if a<=r[3]<=c and z<=r[5]<=e),'floor')
            return dict(lift=round(f['lift'],2),holds=self.holds(b),lying=[dict(id=i,place='in the hands' if r[2]==2 else on(r)) for i,r in lies],boxes=[dict(part=x['part'],variant=x['variant'],new=x['new']) for k,x in b.shop.boxes.items() if k not in b.shop.van],
                coming=[dict(part=b.shop.boxes[k]['part'] if k>=0 else 'car',minutes=round(t/60)) for k,t in b.shop.van.items()],
                screws=[SCREW_IDS[int(r[1])] for r in rows if r[0]==SCREW and int(r[2])!=0],working=bool(b.work))
from parts.handtools import PLACES
