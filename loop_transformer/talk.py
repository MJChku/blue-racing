"""The owner and the mechanic: their conversation, the owner's last drive, and the mechanic's last job, which can be undone as a whole.

Everything lies beside the car in its garage folder, so a key that opens one garage reads one conversation. All of it is text and numbers;
the owner's words are never run as commands, and the page shows the mechanic's words as plain text.
"""
import json,os,tempfile,threading,time
from pathlib import Path
from assembly import Assembly,ADJUST,PARTS,SCREWS
KEEP=200                   # messages kept
LONGEST=dict(you=1000,agent=2500)
WAIT=50.                   # seconds that an agent may wait for a message in one request
WAITERS=4                  # agents waiting at one garage
HERE=75.                   # seconds after its last request that an agent still counts as present
PLACES=('parts','screws','adjusters','fatigue','strayed','paint')      # what a job may change in a saved car

def changes(before,after):
    """What differs between two saved cars, in words for the owner."""
    out=[];a,b=(Assembly(x) for x in (before,after));name=lambda i:PARTS[i]['name'].lower();version=lambda i,v:next((x['name'] for x in PARTS[i]['variants'] if x['id']==v),v)
    def group(rows):                              # the same change on several corners is one line
        by={}
        for text,at in rows:by.setdefault(text,[]).append(at)
        return [f"{at[0]}{f' and {len(at)-1} more' if len(at)>1 else ''}: {text}" for text,at in by.items()]
    out+=group([(f'now {version(i,b.variant[i])}, was {version(i,a.variant[i])}',PARTS[i]['name']) for i in PARTS if b.on[i] and a.variant[i]!=b.variant[i]])
    out+=group([(f"{a.set[i]:g} to {b.set[i]:g} {ADJUST[i]['unit']}".rstrip(),ADJUST[i]['name']) for i in ADJUST if a.set[i]!=b.set[i]])
    for word,l in (('Taken off',[name(i) for i in PARTS if a.on[i] and not b.on[i]]),('Fitted',[name(i) for i in PARTS if b.on[i] and not a.on[i]]),
                   ('Renewed',[name(i) for i in PARTS if a.on[i] and b.on[i] and a.variant[i]==b.variant[i] and (b.worn[i]<a.worn[i] or a.serial.get(i)!=b.serial.get(i) or i in a.harm and i not in b.harm)])):
        if l:out.append(f"{word}: {', '.join(l[:6])}"+(f' and {len(l)-6} more' if len(l)>6 else ''))
    n=sum(a.screws[i]!=b.screws[i] and a.on[SCREWS[i]['part']] and b.on[SCREWS[i]['part']] and abs(a.screws[i][2]-b.screws[i][2])>.02*SCREWS[i]['torque'] for i in SCREWS)
    if n:out.append(f"{n} screw{'s' if n>1 else ''} with another torque")
    if a.paint!=b.paint:out.append('New paint')
    return out

def take_back(before,after,now):
    """The car `now` without what led from `before` to `after`. What happened since stays: wear and damage of parts the job left alone, and adjusters the owner has moved."""
    out=json.loads(json.dumps(now))
    for k in PLACES:
        a,b,n=(x.get(k) or {} for x in (before,after,now));m=dict(n)
        for i in {*a,*b}:
            if a.get(i)==b.get(i) or k in('adjusters','paint') and n.get(i)!=b.get(i):continue
            if i in a:m[i]=a[i]
            else:m.pop(i,None)
        if m or k in PLACES[:3]:out[k]=m
        else:out.pop(k,None)
    return out

class Talk:
    """The part of a Garage that is about words. Needs its file(), car(), save(), tell(), and lock."""
    def begin_talk(self):self.bell=threading.Condition();self.waiting={};self.heard={}
    # ---------- files beside the car ----------
    def beside(self,owner,kind):return self.file(owner).with_suffix('.'+kind)
    def read(self,owner,kind,none):
        f=self.beside(owner,kind)
        try:return json.loads(f.read_text(encoding='utf-8')) if f.is_file() else none
        except ValueError:return none
    def write(self,owner,kind,value):
        f=self.beside(owner,kind);f.parent.mkdir(parents=True,exist_ok=True);fd,new=tempfile.mkstemp(dir=f.parent,suffix='.new')
        try:
            with os.fdopen(fd,'w',encoding='utf-8') as stream:json.dump(value,stream,separators=(',',':'))
            os.replace(new,f)
        finally:Path(new).unlink(missing_ok=True)
    # ---------- the owner's drives ----------
    def driven(self,owner,report,ghost=None):
        """Keep a drive by the owner, and the path of their best lap."""
        with self.lock:
            self.write(owner,'drive',dict(report,when=round(time.time(),1)))
            old=self.read(owner,'ghost',None);same=old and old.get('weather')==report['weather']
            if ghost and (not same or ghost['lap']<old['lap']):self.write(owner,'ghost',dict(ghost,weather=report['weather']))
            self.tell(owner,drive=True)
    # ---------- the conversation ----------
    def post(self,owner,who,text,**more):
        text=str(text).replace('\r\n','\n').replace('\r','\n').strip() if isinstance(text,str) else ''
        text=''.join(c for c in text if c=='\n' or c.isprintable())
        if not text:raise ValueError('The message is empty')
        if len(text)>LONGEST.get(who,LONGEST['agent']):raise ValueError(f'A message has at most {LONGEST[who]} characters')
        with self.lock:
            log=self.read(owner,'chat',[]);item=dict(id=(log[-1]['id']+1 if log else 1),who=who,text=text,when=round(time.time(),1),**more);self.write(owner,'chat',(log+[item])[-KEEP:]);self.tell(owner,talk=item['id'])
        with self.bell:self.bell.notify_all()
        return item
    def presence(self,owner):
        """Whether a mechanic is there: waiting for a word, working, away with a key, or none was ever let in."""
        car=self.file(owner).name;at=self.heard.get(car,-1e9)
        if self.waiting.get(car):return 'listening'
        if time.monotonic()-at<HERE:return 'working'
        return 'away' if any(v['car']==car for v in self.keys().values()) else 'none'
    def talk(self,owner,d):
        """The conversation after message `after`, the mechanic's last job and the time of the last drive."""
        with self.lock:
            after=d.get('after',0);after=after if type(after) is int else 0;last=self.read(owner,'drive',None);job=self.read(owner,'job',None)
            return dict(messages=[m for m in self.read(owner,'chat',[]) if m['id']>after],mechanic=self.presence(owner),job=job and dict(changes=changes(job['before'],job['after']),undone=bool(job.get('undone')),message=job['message']),
                        drive=last and {k:last[k] for k in ('when','summary','kind','laps')})
    def wait(self,owner,d):
        """For an agent: hold the request until the owner has written something after message `after`."""
        after=d.get('after',0);seconds=min(WAIT,max(0.,float(d.get('seconds',WAIT))));car=self.file(owner).name
        if type(after) is not int:raise ValueError('after is the number of a message')
        def news():
            self.file(owner)                                     # raises once the owner has sent the agent away
            return [m for m in self.read(owner,'chat',[]) if m['id']>after and m['who']=='you']
        with self.bell:
            if self.waiting.get(car,0)>=WAITERS:raise ValueError('Enough agents are waiting at this garage')
            self.waiting[car]=self.waiting.get(car,0)+1
            try:
                end=time.monotonic()+seconds
                while not (got:=news()) and (left:=end-time.monotonic())>0:self.bell.wait(min(left,5.))
            finally:self.waiting[car]-=1;self.heard[car]=time.monotonic()
        return dict(messages=got)
    # ---------- the mechanic's job ----------
    def worked(self,owner,before,after):
        """The agent has changed the car. All it does after one message of the owner's is one job."""
        log=self.read(owner,'chat',[]);asked=max((m['id'] for m in log if m['who']!='agent'),default=0);job=self.read(owner,'job',None)
        if not job or job.get('undone') or job['message']!=asked:job=dict(message=asked,before=before)
        self.write(owner,'job',dict(job,after=after))
    def undo(self,owner):
        """Take the mechanic's last job back as a whole."""
        with self.lock:
            job=self.read(owner,'job',None)
            if not job or job.get('undone'):raise ValueError('There is no job of the agent to undo')
            now=self.car(owner);what=changes(job['before'],job['after']);old=type(now)(take_back(job['before'],job['after'],now.save()),now.seed)
            self.save(owner,old);self.write(owner,'job',dict(job,undone=True));self.tell(owner)
        self.post(owner,'garage','The owner has undone the last job'+(': '+'; '.join(what[:8]) if what else '')+'.');return dict(undone=what,state=old.state(),inspect=old.inspect())
