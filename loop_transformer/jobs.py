"""Whole jobs, for an owner who has no mechanic connected: the same mechanic with the same hands works out what to do and does it, step by step.

There is no list of steps for any job. What has to come off is what is found to be in the way, what holds a part are its screws in the catalogue, and which
tool goes on is tried like a mechanic tries it. What was found once is remembered (`known`), and it is only a first try the next time. Nothing here
changes the car: every step goes through `do`, exactly as an agent's step does, and it can fail like one.

The planner knows no page and no server. It needs the shop (mechanic.Shop), the car, `do(step) -> {ok, said, note, who}` and `say(text)`.
"""
import json,math,re
from pathlib import Path
from assembly import BOOK,PARTS,SCREWS,USERS
from sight import SKIN
from mechanic import TOOLS,TOOL,PART,SCREW
from parts.handtools import TOOLS as KITS
FILE=Path(__file__).resolve().parent/'parts/experience.json'
HEIGHTS=(.8,.4,1.2,0.)                    # m of lift that are tried when the arms do not get there
LITTLE,LIMITS=280.,(900.,500.,300.,200.,0.)                  # s of work: what is taken off without much thought to make room, and what is still worth it for a part, for a part in the way of that, and so on
HANDY='ratchet_14 ratchet_38 ratchet_12 hex_keys torx_keys screwdriver_ph2 spanners torque_small breaker_12 torque_mid impact_gun breaker_34 ratchet_34 torque_large'.split()      # what one reaches for first
LEVER={t['id']:t['row'][0]*(9 if t['id']=='impact_gun' else 1) for t in TOOLS}

def experience():
    """What earlier work has shown: jobs that ran to the end, what had to come off first for a part, and the tool that got to a screw."""
    try:return json.loads(FILE.read_text(encoding='utf-8'))
    except (OSError,ValueError):return dict(jobs=[],first={},tools={})
def bench(i):return 'bench '+i.split('.')[0]           # what was learned at one corner holds at the others
def name(i):return PARTS[i]['name'].lower()
def bit(f,e=None):
    """Socket or bit for a screw, as a step names it."""
    s=SCREWS[f];return dict(size={'socket':'hex ','torx':'T','cross':'PH'}.get(s['head'],'')+format(s['size'],'g'),**(dict(extension=round(e*1000)) if e else {}))
ONE_HAND=9.                               # kg that one holds with one hand and still sees to a screw
GUN=60.                                   # N·m from which one reaches for the impact gun to get a screw out
AROUND=.75;LOOKS=24;RUINED={'bent','broken','burst','lost'}      # m around a corner; and what no mechanic puts back
PULL=350.                                 # N that one pulls with at a lever without the whole weight
def fitting(f):
    """The tools that this head takes, with each extension: first those with a lever that is long enough for the torque in the book."""
    s=SCREWS[f];key=(s['head'],float(s['size']));l=[t for t in TOOLS if t['id'] in HANDY and key in [tuple(x) for x in t['fits']]]
    return [(t['id'],e) for t in sorted(l,key=lambda t:(t['row'][0]*PULL<s['torque'] and t['id']!='impact_gun',HANDY.index(t['id']))) for e in (None,*t['extensions'])]
READS={t['id']:t for t in KITS if t['id'].startswith('torque')}
def crosswise(l):
    """The screws of a part one after the other, each as far as can be from the last one, so that the part goes down evenly."""
    l=list(l);out=l[:1];l=l[1:]
    while l:l.sort(key=lambda f:-round(math.dist(SCREWS[f]['pos'],SCREWS[out[-1]]['pos']),3));out.append(l.pop(0))
    return out
def riders(i):
    """Everything that sits on a part, and on that."""
    out=[i]
    for n in out:out+=[u for u in USERS.get(n,()) if u not in out]
    return out

class Planner:
    def __init__(self,shop,car,do,say,known=None):
        self.shop,self.car_,self.step,self.say=shop,car,do,say;k=known or {};self.first={i:list(v) for i,v in k.get('first',{}).items()};self.tools=dict(k.get('tools',{}))
        self.said='';self.note='';self.who=(0,'');self.gone=[];self.todo=[];self.late=[];self.short=[];self.last={};self.blame={};self.weak=0.;self.cracked=set();self.moved=set();self.slack=0;self.hangs=set()
    @property
    def car(self):return self.car_()
    # ---------- single steps ----------
    def do(self,*steps):
        for s in steps:
            if self.kept:
                # The tool stayed in the hand for the next screw of the same size.
                if s['do']=='take' and self.same(s):self.kept=False;continue
                if not(s['do']=='put' and s.get('where')=='bag'):self.free()
            if s['do']=='set' and self.scale==s['torque']:continue
            r=self.step(s)
            if s['do']=='fit':(self.hangs.add if r.get('note')=='stays' else self.hangs.discard)(s['part'])
            if s['do']=='take' and s.get('what') in LEVER:self.grip={k:s.get(k) for k in ('what','size','extension')};self.scale=0.
            if s['do']=='set':self.scale=s['torque']
            self.said,self.note,self.who=r.get('said') or '',r.get('note') or '',r.get('who') or (0,'')
            if not r['ok']:return False
        return True
    kept=False;grip=None;scale=0.
    def same(self,s):h=self.shop.frame()['hands'][int(s.get('hand')=='left')];return h['kind']==TOOL and self.grip=={k:s.get(k) for k in ('what','size','extension')}
    def rest(self):
        """The tool comes off the screw and stays in the hand; everything else goes out of the hands."""
        note=self.said,self.note,self.who
        if self.shop.frame()['job']['on']:self.do(dict(do='off'))
        for n,h in enumerate(self.shop.frame()['hands']):
            if h['kind'] and h['kind']!=TOOL:return self.free()
        self.kept=self.holds(TOOL);self.said,self.note,self.who=note
    def free(self):
        """Both hands empty: tools back to the cart, screws into the bag."""
        note=self.said,self.note,self.who;self.kept=False
        for n in (1,0,1):
            h=self.shop.frame()['hands'][n]
            if h['kind']==PART and not self.there(self.shop.part_of(h['i'])):self.lay(self.shop.part_of(h['i']))      # nothing is dropped on the floor
            elif h['kind']==PART and self.falls(self.shop.part_of(h['i'])):      # it would fall: off again, until it can be held long enough for its first screw
                i=self.shop.part_of(h['i']);self.do(dict(do='pull',part=i),dict(do='put',what=i,where='mat')) or self.drop(n)
            elif h['kind'] and h['kind']!=TOOL:self.drop(n)
        for h in self.shop.frame()['hands']:
            if h['kind']==TOOL:
                if self.shop.frame()['job']['on']:self.do(dict(do='off'))
                if self.holds(TOOL):self.do(dict(do='put',what=self.shop.id(TOOL,h['i'])))
        self.said,self.note,self.who=note                       # what stopped the work counts, not the clearing away
    def falls(self,i):
        """Fitted, but neither a screw nor its own seat holds it; the hands felt that when it went on."""
        return i not in self.hangs and bool(PARTS[i]['fasteners']) and all(self.out(f) for f in PARTS[i]['fasteners'])
    def lay(self,i):return any(self.do(dict(do='put',what=i,where=p)) for p in ('mat','mat2','box','floor'))
    def let_go(self):
        for n,h in enumerate(self.shop.frame()['hands']):
            if h['kind']==SCREW:self.drop(n)
    def holds(self,kind):return any(h['kind']==kind for h in self.shop.frame()['hands'])
    def drop(self,n):
        if self.shop.frame()['hands'][n]['kind']:self.do(dict(do='drop',hand=('right','left')[n]))
    @property
    def blocker(self):return self.who[1] if self.note=='blocked' and self.who[0]==PART and self.who[1] in PARTS else None
    def there(self,i):return bool(self.shop.known.get(i))      # on the car, or still on a part that lies
    def out(self,f):return self.car.screws[f][0]<=0            # all this can be seen: a screw is in, out, or its head stands off
    def sits(self,f):return self.car.screws[f][0]>SCREWS[f]['turns']-.4
    def loose(self,i):return isinstance(self.shop.known.get(i),str)
    def root(self,i):
        """The part that lies here and carries this one."""
        while self.loose(i):i=self.shop.known[i]
        return i
    keep=()                                                  # old parts that stay because something does not come off them
    def new_one(self,i):return dict(what=i,new=True) if i not in self.keep and any(b['part']==i and b['new'] and k not in self.shop.van for k,b in self.shop.boxes.items()) else dict(what=i)
    # ---------- the lift ----------
    @property
    def lift(self):return self.shop.frame()['lift']
    def height(self,h):
        if abs(self.lift-h)<.02:return True
        self.free();ok=self.do(dict(do='take',what='control'),dict(do='lift',height=h));self.free();return ok and abs(self.lift-h)<.02
    def stands(self,i):
        """Whether the car stands on this part, or on something that sits on it."""
        return any(self.shop.low(n)<.03 for n in riders(i) if self.shop.known.get(n) is True)
    # ---------- one screw ----------
    def choices(self,sign,f,l):
        """The tools to try, one after the other: first what got to this screw before, or to the last one of the same part."""
        i=SCREWS[f]['part'];t=self.tools.get(sign+f);last=self.last.get(sign+i);head=[tuple(x) for x in (t,last) if x and x!='feel' and tuple(x)[:2] in l];self.blame={};self.weak=0.;none=0
        rest=[x for x in l if x not in [h[:2] for h in head]]
        for x in head+[x for x in rest if not x[1]]+[x for x in rest if x[1]]:       # every tool first, then the extensions
            if LEVER[x[0]]<=self.weak*1.1 or x[1] and x not in head and (none>7 or max((n for w,n in self.blame.items() if self.loosens(w,i) and self.shop.effort(w)<=LITTLE),default=0)>=(3 if t is None else 4)):continue       # a lever that was too short is not tried again, and what is in the way of three tools is in the way
            yield x
            if self.note=='stalls':self.weak=max(self.weak,LEVER[x[0]])
            if self.blocker:self.blame[self.blocker]=self.blame.get(self.blocker,0)+1
            none=none+1 if self.note=='blocked' and not self.blocker else 0      # room, floor or cart are in the way
    def loosens(self,w,i):
        """Whether something in the way of part i could be taken off for it."""
        return w!=i and self.car.on[w] and w not in PARTS[i]['needs'] and bool(PARTS[w]['fasteners'])
    def got(self,sign,f,t):self.tools[sign+f]=self.last[sign+SCREWS[f]['part']]=list(t);return True
    def undo(self,f,out=True):
        """Loosen a screw with a tool. Returns whether it turned, and notes what was in the way."""
        how=dict(until='out') if out else dict(turns=-1.2)
        for t in self.choices('-',f,sorted(fitting(f),key=lambda t:t[0]!='impact_gun' or SCREWS[f]['torque']<GUN)):
            if len(t)>2:
                if self.against(f,t,how):return self.got('-',f,(*t[:2],1))
                continue
            if self.do(dict(do='take',what=t[0],**bit(f,t[1])),dict(do='on',screw=f),dict(do='turn',**how)):return self.got('-',f,t)
            if self.note=='spins' and self.against(f,t,how):return self.got('-',f,(*t[:2],1))
            self.free()
        return False
    def against(self,f,t,how,*more):
        """What the screw sits in turns with it: the left hand holds that, on the widest thing that turns along."""
        b=PARTS[SCREWS[f]['part']]['body'];self.free()
        for n in sorted((n for n in PARTS if PARTS[n]['body']==b!='chassis' and self.car.on[n]),key=lambda n:-max(BOOK.box[n][0])):
            if self.do(dict(do='take',what=t[0],hand='right',**bit(f,t[1])),*more,dict(do='take',what=n,hand='left'),dict(do='on',screw=f),dict(do='turn',**how)):return True
            self.free()
            if self.note in ('spins','stalls'):break
        return False
    def thread(self,f):
        """On with a tool that is on the screw, a few threads first: a screw that turns hard from the beginning is crooked and goes out again."""
        for _ in range(8):
            if self.do(dict(do='turn',turns=.5)) and self.note!='stiff' and self.do(dict(do='turn',turns=1.5)) and self.note!='stiff':
                self.do(dict(do='turn',until='snug'))
                if self.sits(f):return True
            if not self.do(dict(do='turn',until='out'),dict(do='on',screw=f)):return False
        return False
    def start(self,f):
        """A screw from the bag into its hole until it sits: with the fingers, or in the socket of a tool where they find no room."""
        i=SCREWS[f]['part'];l=[t for t in fitting(f) if not t[0].startswith('torque') and t[0]!='impact_gun']
        if '+'+f not in self.tools:
            for _ in range(6):
                if not self.do(*([] if self.holds(SCREW) else [dict(do='take',what=f,hand='right')]),dict(do='on',screw=f)):break
                self.do(dict(do='turn',until='snug'))
                if self.sits(f):self.let_go();return True         # the book says how many turns; one that sat too early went in crooked
                if not self.out(f) and self.note=='stalls':       # the fingers are not strong enough: on with a tool, and the part hangs on this screw meanwhile
                    self.free()
                    for t in l:
                        if self.do(dict(do='take',what=t[0],**bit(f,t[1])),dict(do='on',screw=f)) and self.thread(f):self.free();return True
                        self.free()
                if not self.out(f) and not self.do(dict(do='turn',until='out')):self.do(dict(do='on',screw=f,fingers=True),dict(do='turn',until='out'))
            self.free()
        held=self.there(i) and any(not self.out(x) for x in PARTS[i]['fasteners'])
        for alone in (False,True):                               # alone: nothing holds the part yet and it takes a hand, so the screw goes into the tool first and then both to the place
            if alone and held or not alone and not self.there(i):continue
            for t in self.choices('+',f,l):
                if not alone and not self.there(i):break
                load=[dict(do='take',what=t[0],hand='right',**bit(f,t[1])),*([dict(do='take',what=f,hand='left'),dict(do='put',what=f,where='tool')] if self.out(f) else [])]
                if self.do(*load) and (not alone or self.do(dict(do='take',hand='left',**self.new_one(i)),dict(do='fit',part=i))) and self.do(dict(do='on',screw=f)):
                    if self.thread(f):self.rest();return self.got('+',f,t)
                    self.do(dict(do='turn',until='out'))
                why=self.said,self.note,self.who
                if self.out(f):self.do(dict(do='put',what=f,where='bag'))
                self.free();self.said,self.note,self.who=why
        return False
    def tighten(self,f):
        """To the torque of the book, with a torque wrench until it clicks; by feel where no such wrench gets to it."""
        M=SCREWS[f]['torque'];w=[t for t in fitting(f) if t[0] in READS and READS[t[0]]['least']<=M and .92*M<=READS[t[0]]['most']];click=dict(until='click');felt=self.tools.get('=' +f)=='feel'
        for t in self.choices('=',f,w) if not felt else ():
            set_=dict(do='set',torque=min(M,READS[t[0]]['most']))
            if len(t)>2:
                if self.against(f,t,click,set_):return self.got('=',f,(*t[:2],1))
            elif self.do(dict(do='take',what=t[0],**bit(f,t[1])),set_,dict(do='on',screw=f),dict(do='turn',**click)):return self.got('=',f,t)
            elif self.note=='spins' and self.against(f,t,click,set_):return self.got('=',f,(*t[:2],1))
            self.free()
            if self.note=='spins':return False
        # No torque wrench reaches it: by feel, a little further each time, as far as the arm says.
        blame=self.blame if not felt else {}
        for t in self.choices('~',f,[t for t in fitting(f) if not t[0].startswith('torque') and t[0]!='impact_gun']):
            if self.do(dict(do='take',what=t[0],**bit(f,t[1])),dict(do='on',screw=f)):
                for _ in range(120):
                    if not self.do(dict(do='turn',turns=.02)):break
                    m=re.findall(r'(\d+(?:\.\d+)?) N·m',self.said)
                    if m and float(m[-1])>=.92*M:self.short.append(f);self.do(dict(do='off'));self.tools['='+f]='feel';return self.got('~',f,t)
            self.free()
        self.blame=blame or self.blame;return False
    # ---------- one part ----------
    def clear(self,i,path,only=9e9):
        """Make room at part i: take off what was found in the way when that is little work, stand or lift the car differently, and only then take off more. False when it is not worth it."""
        was=self.cap;self.cap=min(only,was/2 if path else was)      # making room for making room has to be less work each time
        try:return self.room(i,path)
        finally:self.cap=was
    cap=9e9
    def room(self,i,path):
        most=min(self.cap,LIMITS[min(len(path),len(LIMITS)-1)]);l=sorted((x for x in self.blame if x not in path and self.loosens(x,i) and self.shop.effort(x)<=most),key=lambda x:-self.blame[x]**2/self.shop.effort(x))
        if not self.car.on[i] and self.loose(i) and not l:
            # It sits on something that lies here: that goes where there is more room around it.
            h=self.root(i)
            if h in self.moved:return False
            self.moved.add(h);self.free();ok=self.do(dict(do='take',what=h)) and any(self.do(dict(do='put',what=h,where=p)) for p in ('bench','mat2','box','mat'));self.free();return ok
        for l in ([x for x in l if self.shop.effort(x)<=LITTLE],None,l):
            if l is None:
                if self.reach():return True
                continue
            for w in l:
                if self.there(w) and self.off(w,path+(i,),i):
                    if w not in self.first.setdefault(i,[]):self.first[i].append(w)
                    return True
        return False
    def crack(self,i):
        """Its screws broken loose, no more, while the car stands on it."""
        for f in crosswise(PARTS[i]['fasteners']):
            if not self.out(f):self.undo(f,False);self.rest()
    def ground(self,path_parts):
        """Break loose what the car stands on before it goes up."""
        l=[i for i in path_parts if self.car.on[i] and self.stands(i) and any(self.car.on[n] for n in USERS.get(i,())) and any(not self.out(f) for f in PARTS[i]['fasteners']) and i not in self.cracked]
        if not l:return
        if self.lift>.02 and not self.height(0):return
        self.say('I break the screws loose while the car stands on its wheels. In the air the wheel would turn with them.')
        for i in l:self.crack(i);self.cracked.add(i)
    def above(self,i,seen=None):
        """What earlier work found to be in the way of a part, with what was in the way of that, in the order in which it comes off."""
        seen=[] if seen is None else seen
        for n in self.first.get(i,()):
            if n not in seen:self.above(n,seen)
        if i not in seen:seen.append(i)
        return seen
    def off(self,i,path=(),why=None):
        """Take a part off, with whatever turns out to be in the way."""
        if not self.there(i):return True
        if i in path or len(path)>6:return False
        for n in list(self.first.get(i,())):
            if n not in path and self.there(n):self.off(n,path+(i,),i)
        if not self.there(i):return True
        if self.car.on[i] and self.lift<.05 and self.stands(i):
            self.ground([i])
            if not self.height(HEIGHTS[0]):return False
        self.say(f'I take off the {name(i)}. It is in the way of the {name(why)}.' if why else f'I take off the {name(i)}.')
        own=[f for f in PARTS[i]['fasteners'] if not self.out(f) and SCREWS[f]['onto']!=i]
        for k,f in enumerate(own):
            last=k==len(own)-1
            for _ in range(6):
                if self.undo(f,not last):break
                if not self.clear(i,path):return False
            else:return False
            if not last:self.do(dict(do='put',what=f,where='bag'));self.rest();continue
            # The last one with the fingers, while the other hand holds the part.
            self.free();self.do(dict(do='take',what=i,hand='left')) and self.do(dict(do='on',screw=f,fingers=True),dict(do='turn',until='out'),dict(do='put',what=f,where='bag'))
            if not self.out(f):
                self.free()
                if not self.undo(f):return False
                self.do(dict(do='put',what=f,where='bag'));self.free()
        eased=set();heavy=0
        if sum(PARTS[n]['mass'] for n in riders(i) if self.car.on[n])>ONE_HAND:self.free();heavy=1         # it takes both arms
        for _ in range(14):
            if (any(h['kind']==PART for h in self.shop.frame()['hands']) or self.do(dict(do='take',what=i))) and (self.do(dict(do='pull',part=i)) or self.note=='off') and self.lay(i):self.gone.append(i);return True
            why_,who,w=self.note,self.who,self.blocker or (self.who[1] if self.note=='sits' else None);self.free()
            if why_=='held' and who[0]==SCREW and self.undo(who[1]):self.do(dict(do='put',what=who[1],where='bag'));self.free();continue
            if why_=='heavy' and not heavy:heavy=1;continue            # now with both hands
            if why_ in ('heavy','far'):
                u=next((u for u in sorted(USERS.get(i,()),key=lambda u:-PARTS[u]['mass']) if self.car.on[u] and u not in path and u not in eased),None)
                if u:
                    eased.add(u)
                    if self.off(u,path+(i,),i):continue
            if why_ in ('low','bears','under','far') and self.reach():continue
            if not w or w==i or w not in PARTS or not self.off(w,path+(i,),i):return False
            if w not in self.first.setdefault(i,[]):self.first[i].append(w)
        return False
    tried_=()
    def reach(self):
        """Another height of the lift, where the arms may get there. False when all were tried without anything done in between."""
        t=(len(self.gone),len(self.todo));k,n=self.tried_ or (t,0);n=n if k==t else 0
        while n<len(HEIGHTS):
            h=HEIGHTS[n];n+=1;self.tried_=(t,n)
            if h<.12 and any(self.wheel(i) for i in self.gone+self.todo):continue
            if h<.12 and self.late:
                if self.down():return True
                continue
            if abs(self.lift-h)>.05 and self.height(h):return True
        return False
    def on(self,i,path=()):
        """A part to its place: every screw started by hand, then tightened to the book."""
        if i in path or len(path)>6:return False
        p=PARTS[i];new='new' in self.new_one(i)
        if self.there(i) and not self.loose(i) and all(not self.out(f) for f in p['fasteners']):return True
        for n in p['needs']:                                     # what it sits on goes first
            if not self.there(n) and n in self.todo:
                self.todo.remove(n)
                if not self.on(n,path+(i,)):self.free();self.todo.append(n);return False
        self.say(f'I fit the new {name(i)}.' if new else f'The {name(i)} goes back on.')
        own=crosswise(f for f in p['fasteners'] if SCREWS[f]['onto']!=i and (self.out(f) or not self.there(i)));its=[f for f in p['fasteners'] if SCREWS[f]['onto']==i] if new else []
        if its and self.do(dict(do='take',**self.new_one(i)),dict(do='put',what=i,where='bench')):
            # What is screwed together within the part gets its torque here, where there is room.
            self.free();its=[f for f in its if not(self.tighten(f) or self.free())];self.free()
        if not p['fasteners']:
            # No screw of its own: it hangs on others. The first of them goes into the other hand, and both to the place together.
            for u in [u for u in self.todo if u in PARTS and i in PARTS[u]['needs'] and all(self.there(n) for n in PARTS[u]['needs'] if n!=i) and PARTS[u]['mass']<3]:
                ok=self.do(dict(do='take',hand='right',**self.new_one(u)),dict(do='take',hand='left',**self.new_one(i)),dict(do='fit',part=i),dict(do='fit',part=u),dict(do='drop',hand='right'));self.free()
                if ok:self.todo.remove(u);self.todo.insert(0,u);return True
        heavy=0
        for _ in range(10):
            if self.there(i) and (own or self.car.on[i]):break
            if self.do(dict(do='take',**self.new_one(i)),dict(do='fit',part=i)):break
            why,w=self.note,self.blocker;self.free()
            if why=='heavy' and not heavy:heavy=1;continue
            if why in ('far','low','under') and self.reach():continue
            n=len(self.gone)
            if not w or w in p['needs'] or w in path or self.shop.effort(w)>self.cap or not self.off(w,path+(i,),i):return False
            self.later(n)
        else:return False
        first=True;bad=[]
        for f in own+own:
            if not self.out(f) and self.sits(f):continue
            if first:self.drop(0)       # one hand stays on the part until the first screw holds it
            if self.start(f):
                if first:self.free();first=False
                continue
            if first and self.root(i)!=i:self.free();return False      # a part that lies there gives no room for it: better on the car
            self.free()
            if not self.there(i):
                if not self.do(dict(do='take',**self.new_one(i)),dict(do='fit',part=i)):return False
                self.drop(0)
            n=len(self.gone);self.clear(i,path,LITTLE) and self.later(n)
        self.free();bad=[f for f in own if self.out(f)]
        for f in own+its:
            if f in bad:continue
            if self.lift>.02 and self.lands(i):self.late.append(f);continue        # with the wheel on the floor, later
            if not self.tighten(f):
                spins=self.note=='spins';self.free()
                if spins:self.late.append(f);continue
                n=len(self.gone);ok=False
                while not ok and self.reach():ok=self.tighten(f);self.free()
                if not ok and self.clear(i,path,LITTLE):self.later(n);ok=self.tighten(f)
                if not ok:bad.append(f)
            self.rest()
        # Once more round: when the last ones pull the part down, the first ones lose some of their hold.
        done=[f for f in own if f not in bad and f not in self.late]
        if len(done)>2:self.round(done)
        self.free();self.slack=len(bad)
        if bad:self.say(f"Not tight at the {name(i)}: {len(bad)} of {len(own+its)} screws. I do not get there with a tool.")
        return self.there(i) and not any(self.out(f) for f in own)
    def round(self,l):
        """Every screw once more to the click, until all of them click at once."""
        for _ in range(3):
            moved=False
            for f in l:
                if self.tools.get('='+f)=='feel':continue
                moved|=self.tighten(f) and self.note=='clicks' and 'at once' not in self.said;self.rest()
            if not moved:return
    def later(self,n):
        """What was taken off on the way goes back on next."""
        while len(self.gone)>n:self.todo.insert(0,self.gone.pop(n))
    def lands(self,i):
        """Whether the car will stand on what is screwed on here: then its screws get their torque on the floor."""
        return any(self.shop.low(n)<.12 for n in riders(i) if self.shop.known.get(n) is True) or any(self.lowest_new(n) for n in riders(i) if n in self.todo)
    def wheel(self,i):return any(self.lowest_new(n) for n in riders(i) if PARTS[n]['body']==PARTS[i]['body'])
    def lowest_new(self,n):s,c=BOOK.box[n];return c[1]-s[1]/2<.03
    def down(self):
        """The car on its wheels, and the screws that waited for that."""
        if self.late or self.lift>.02:
            if not self.height(0):return False
        if self.late:self.say('The car is down. Now the wheel cannot turn, and its screws get their torque.')
        l=list(self.late)
        for f in l:
            self.late.remove(f)
            if not self.out(f) and not self.tighten(f):self.say(f"I do not get the {SCREWS[f]['name'].lower()} of the {name(SCREWS[f]['part'])} tight. {self.said}")
            self.rest()
        if len(l)>2:self.round([f for f in l if not self.out(f)])
        self.free()
        return True
    # ---------- whole jobs ----------
    def look(self,parts=None):
        """Walk round the car, look, and say what shows. How tight a screw is does not show."""
        self.free();l=parts or [i for i in PARTS if i.split('.')[0] in SKIN or 'wheel' in PARTS[i]['body']];l=sorted((i for i in l if self.car.on[i]),key=lambda i:math.atan2(BOOK.box[i][1][0],BOOK.box[i][1][2]));seen={}
        self.say('I walk round the car and look at everything that shows.')
        for i in l:
            if i in seen or not self.do(dict(do='look',at=i)):continue
            for n in PARTS:                                      # the eyes also meet what is beside it
                if n not in seen and self.car.on[n] and math.dist(BOOK.box[n][1],BOOK.box[i][1])<.9:
                    open_,hurt,worn,off=self.shop.shows(n,self.car)
                    if open_:seen[n]=[x for x in (hurt,'worn out' if worn>.95 else 'nearly worn out' if worn>.7 else None,f"{len(off)} screw{'s' if len(off)>1 else ''} missing or standing off" if off else None) if x]
        bad={i:', '.join(v) for i,v in seen.items() if v};gone=[i for i in PARTS if not self.car.on[i]]
        for i,v in bad.items():self.say(f'{PARTS[i]["name"]}: {v}.')
        if gone:self.say(f"Not on the car: {', '.join(name(i) for i in gone[:12])}{f' and {len(gone)-12} more' if len(gone)>12 else ''}.")
        self.say('That is all I see from outside.' if bad or gone else 'I see nothing wrong from outside.');self.say('What is loose or worn inside shows only to a hand, a tool or a gauge.');return list(bad)
    def finish(self):
        """Fit whatever is off the car and lies here."""
        self.gone=[i for i in reversed(BOOK.order) if not self.car.on[i] and (self.loose(i) or self.car.harm.get(i,{}).get('kind')!='lost' or 'new' in self.new_one(i))]
        if not self.gone:self.say('Nothing is off the car.');return True
        self.say(f"I put back what is off: {', '.join(name(i) for i in self.gone[:12])}{f' and {len(self.gone)-12} more' if len(self.gone)>12 else ''}.");self.back();self.down();off=[i for i in self.gone_all if not self.car.on[i]]
        self.say(f"These parts are still off: {', '.join(name(i) for i in off)}." if off else 'Everything is on the car again.');return not off
    def repair(self):
        """After a crash: look, mend the corners that can be mended, then the single jobs whose parts are broken, put back the rest, and say what stays broken."""
        self.look();known=experience()['jobs'];bad=lambda i:self.car.harm.get(i,{}).get('kind') in RUINED or not self.car.on[i]
        for j in known:
            if j['do']=='mend':
                at=j['parts'][0];c=at.split('.')[-1];mine=[n for n in self.region(at) if n.split('.')[-1]==c]
                if any(bad(i) for i in mine):self.say(f"{j['name']}.");self.mend(at)
        for j in known:
            if j['do']=='change' and any(self.car.harm.get(i,{}).get('kind') in RUINED for i in j['parts']):self.say(f"{j['name']}.");self.change(j['parts'])
        lost=[i for i in PARTS if not self.car.on[i] and not self.loose(i)]
        if lost:self.order(lost);self.fetch(lost)
        self.finish();left=[i for i in PARTS if bad(i)]
        self.say(f"This is still broken or missing, and I cannot repair it yet: {', '.join(name(i) for i in left[:12])}{f' and {len(left)-12} more' if len(left)>12 else ''}." if left else 'I have repaired everything that was broken.');return not left
    def region(self,i):
        """The parts around this one, as far as an arm reaches from it."""
        c=BOOK.box[i][1];return [n for n in PARTS if math.dist(BOOK.box[n][1],c)<AROUND]
    def broken(self,l):
        """Those of which one sees that they do not go on the road again. Cracks stay."""
        out=[];l=[n for n in l if self.there(n)];met=set()
        for n in sorted(l,key=lambda n:-PARTS[n]['mass'])[:LOOKS]:              # one look after the other, at the big parts; what is beside them shows as well
            if n in met or not self.do(dict(do='look',at=n)):continue
            met|={x for x in l if self.shop.shows(x,self.car)[0]}
            for x in l:
                if x not in self.seen and self.shop.shows(x,self.car)[0]:self.seen[x]=self.shop.shows(x,self.car)[1]
        for n in l:
            hurt=self.seen.get(n)
            if hurt and self.car.harm.get(n,{}).get('kind') in RUINED:out.append(n)
        return out
    def mend(self,at):
        """Everything around a place that is bent, broken or torn off gets a new part. What is behind it shows when the first parts are away."""
        l=self.region(at);self.seen={};self.free();self.do(dict(do='look',at=at));bad=self.broken(l);lost=[n for n in l if not self.car.on[n] and not self.loose(n)]
        if not bad and not lost:self.say('I see nothing bent, broken or missing there.');return True
        if bad:self.say(f"I see damage: {', '.join(name(i) for i in bad)}.")
        if lost:self.say(f"Torn off: {', '.join(name(i) for i in lost)}.")
        return self.change(bad,True,l,lost)
    def change(self,parts,new=True,region=(),lost=()):
        """Exchange parts for new ones of the same version, or only take them off and put them on again. Everything that had to come off goes back on."""
        parts=[parts] if isinstance(parts,str) else list(parts);t0=self.clock()
        if not all(i in PARTS for i in parts):raise ValueError('There is no such part')
        if new:self.order([*parts,*lost])
        self.gone[:0]=[i for i in reversed(BOOK.order) if i in lost]
        self.was_in={f for f in SCREWS if not self.out(f)}
        self.ground([n for i in parts for n in self.above(i) if self.there(n)])
        for i in parts:                                          # who knows the work clears the way first
            for n in self.above(i):
                if n not in parts and self.there(n):self.off(n,why=i)
        stuck=None
        for i in parts:                                          # the list grows when something else shows up behind
            if new and self.tools.get(bench(i))=='no':            # lying there it gives no room for a tool, so what sits on it goes first
                for u in reversed(riders(i)[1:]):
                    if i in PARTS[u]['needs'] and self.there(u) and u not in parts:self.off(u)
            if not self.off(i):stuck=(i,self.said);self.free();break
            if region and i==parts[-1]:
                self.free();self.seen={};more=[n for n in self.broken(region) if n not in parts]
                if more:self.say(f"Now I see more damage: {', '.join(name(n) for n in more)}.");self.order(more);parts+=more
        rode={}
        if new and not stuck:                                    # what sits on the old one goes over to the new one, on the bench
            for i in parts:
                k=len(self.gone)
                for u in reversed(riders(i)[1:]):
                    if self.loose(u) and self.root(u)==i and u not in parts:self.off(u,(i,))
                rode[i]=self.gone[k:];del self.gone[k:]
                still=[u for u in riders(i)[1:] if self.loose(u) and self.root(u)==i and u not in parts]
                if still:self.tools[bench(i)]='no';stuck=(still[0],self.said);self.keep=[*self.keep,i];self.free();break
        if stuck:self.say(f'I do not get the {name(stuck[0])} off. {stuck[1]}. What I took off goes back on.')
        elif new:
            self.fetch([*parts,*lost])
            for i in parts:
                if not rode[i]:continue
                if self.tools.get(bench(i))=='no':self.gone[self.gone.index(i):self.gone.index(i)]=rode[i];continue
                self.free()
                if self.do(dict(do='take',**self.new_one(i))) and any(self.do(dict(do='put',what=i,where=p)) for p in ('bench','mat2','box','mat')):
                    self.free();self.todo=list(reversed(rode[i]))
                    while self.todo:
                        u=self.todo.pop(0)
                        if self.tools.get(bench(i))=='no':ok=False
                        else:ok=self.on(u)
                        if not ok and self.loose(u) and self.root(u)==i:self.free();self.do(dict(do='take',what=u),dict(do='pull',part=u),dict(do='put',what=u,where='mat'))      # not half on
                        if not ok:self.free();self.gone.insert(self.gone.index(i),u)      # then on the car, after the part
                        if not ok or self.slack:self.tools[bench(i)]='no'                # lying there it gives no room for a tool; next time one knows
                else:self.free();self.gone[self.gone.index(i):self.gone.index(i)]=rode[i]
        self.back();self.down();self.tidy(parts)
        ok=not stuck and all(self.car.on[i] for i in [*parts,*lost]) and all(self.car.on[i] and not any(self.out(f) for f in PARTS[i]['fasteners']) for i in self.gone_all)
        off=[i for i in self.gone_all if not self.car.on[i]]
        if off:self.say(f"These parts are still off: {', '.join(name(i) for i in off)}.")
        if ok:
            self.say(f'It is done, after {max(1,round((self.clock()-t0)/60))} minutes on the workshop clock.'+(f' Tightened by feel, because no torque wrench fits there: {len(set(self.short))}.' if self.short else ''))
        return ok
    def tidy(self,parts):
        """What was exchanged does not stay on the mat where one works."""
        for i in parts:
            if any(b['part']==i and not b['new'] for b in self.shop.boxes.values()):
                self.free();self.do(dict(do='take',what=i,new='old')) and any(self.do(dict(do='put',what=i,where=p)) for p in ('bench','box','mat2'))
        self.free()
    def clock(self):return self.shop.passed+self.shop.frame()['time']
    def order(self,parts):
        here=[b['part'] for b in self.shop.boxes.values() if b['new']];l=[i for i in parts if i not in here]
        for i in l:self.step(dict(do='order',id=i))
        if l:self.say(f"I have ordered the new parts: {', '.join(name(i) for i in l)}. The van brings them.")
    def fetch(self,parts):
        if self.shop.van and any(self.shop.boxes[k]['part'] in parts for k in self.shop.van if k>=0):
            self.free();self.say('Now I wait for the van.')
            for _ in range(20):
                if not self.do(dict(do='wait',**{'for':'delivery'})) or not self.shop.van:break
    gone_all=();was_in=()
    def opened(self):
        """Parts that are still on the car, with some of their screws taken out on the way."""
        return [i for i in BOOK.order if self.car.on[i] and any(f in self.was_in and self.out(f) for f in PARTS[i]['fasteners'])]
    def back(self):
        """Everything on again, the last one off first."""
        open_=self.opened();self.gone_all=[*self.gone,*open_];l=list(reversed(self.gone));self.todo=[i for i in l if not self.wheel(i)]+[i for i in l if self.wheel(i)];self.todo[:0]=open_      # what the car stands on goes on last, unless something sits on it
        self.gone=[];again={};self.cap=2*LITTLE                 # what came off will go on again without half of the car in pieces
        while self.todo:
            i=self.todo.pop(0)
            if self.on(i):continue
            self.free();again[i]=again.get(i,0)+1
            if again[i]<4 and self.todo:self.todo.insert(1 if again[i]<2 else len(self.todo),i)           # something else first, then everything else
            elif self.there(i):pass
            else:self.say(f'I do not get the {name(i)} on. {self.said}.')
        for i in self.gone:self.gone_all.append(i)
        self.gone=[];self.cap=9e9
        for i in self.gone_all:                                  # what went on later takes some of the load off the screws of the part that it sits on
            if self.car.on[i] and any(i in PARTS[u]['needs'] for u in self.gone_all) and not any(self.there(n) for n in self.first.get(i,())):self.round([f for f in PARTS[i]['fasteners'] if not self.out(f) and f not in self.late])
        self.free()
