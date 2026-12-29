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
from mechanic import SCREW_IDS,TOOLS,TOOL,PART,SCREW,PLACES,MARKS
from parts.handtools import TOOLS as KITS
FILE=Path(__file__).resolve().parent/'parts/experience.json'
HEIGHTS=(.8,.4,1.2,.2,0.)                    # m of lift that are tried when the arms do not get there
LITTLE,LIMITS=280.,(900.,500.,300.,200.,0.)                  # s of work: what is taken off without much thought to make room, and what is still worth it for a part, for a part in the way of that, and so on
HANDY='ratchet_14 ratchet_38 ratchet_12 hex_keys torx_keys screwdriver_ph2 spanners torque_small breaker_12 torque_mid impact_gun breaker_34 ratchet_34 torque_large'.split()      # what one reaches for first
LEVER={t['id']:t['row'][0]*(9 if t['id']=='impact_gun' else 1) for t in TOOLS}

def experience():
    """What earlier work has shown: jobs that ran to the end, what had to come off first for a part, and the tool that got to a screw."""
    try:return json.loads(FILE.read_text(encoding='utf-8'))
    except (OSError,ValueError):return dict(jobs=[],first={},tools={})
def kind(i):return i.split('.')[0]
def bench(i):return 'bench '+kind(i)           # what was learned at one corner holds at the others
def name(i):return PARTS[i]['name'].lower()
def bit(f,e=None):
    """Socket or bit for a screw, as a step names it."""
    s=SCREWS[f];return dict(size={'socket':'hex ','torx':'T','cross':'PH'}.get(s['head'],'')+format(s['size'],'g'),**(dict(extension=round(e*1000)) if e else {}))
ONE_HAND=9.                               # kg that one holds with one hand and still sees to a screw
BOTH_ARMS=33.5                            # kg that one lifts off the floor and still puts in its place
TRIES=8                                                  # fits of one part in one job, before he goes on with something else
PATIENCE=1800.                            # s of trying after which he takes nothing more off to get one part on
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

def between(u,i):
    """Whether part u is screwed to part i and to something else as well: then it can stay there when i goes. Nobody lets the bigger one of the two hang."""
    l=riders(i);m=riders(u)
    if sum(PARTS[n]['mass'] for n in m)>=sum(PARTS[n]['mass'] for n in l if n not in m):return False
    own=[SCREWS[f]['onto'] for f in PARTS[u]['fasteners'] if SCREWS[f]['onto']!=u];return any(o in l for o in own) and any(o not in l for o in own)

def unit(i):
    """What the car rolls on comes and goes with the part that it is mounted on: nobody draws a tyre off at the car."""
    n=PARTS[i]['needs'];s,c=BOOK.box[i];return n[0] if len(n)==1 and c[1]-s[1]/2<.03 else i

class Planner:
    def __init__(self,shop,car,do,say,known=None):
        self.shop,self.car_,self.step,self.say=shop,car,do,say;k=known or {};self.first={i:list(dict.fromkeys(u for u in map(unit,v) if u!=i)) for i,v in k.get('first',{}).items()};self.tools=dict(k.get('tools',{}))
        self.said='';self.note='';self.who=(0,'');self.gone=[];self.todo=[];self.late=[];self.short=[];self.last={};self.blame={};self.weak=0.;self.cracked=set();self.moved={};self.used=set();self.sure=set();self.begun=set();self.slack=0;self.why={};self.stopped=[];self.whole=False;self.seen_ever=set();self.hangs=set()
        self.tries={};self.offs={};self.moves=self.stirred=0;self.pains={};self.full={};self.lain=set();self.eased=[];self.renews=set(k.get('renews',()));self.fitting=False;self.asked=set();self.vain={};self.tried_on=set();self.trouble='';self.waited=0.;self.shifted=set();self.let=set()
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
            if s['do']=='fit' and s['part'] in self.tried_on:
                self.tries[s['part']]=self.tries.get(s['part'],0)+1
                if self.tries[s['part']]%TRIES==0:self.said,self.note,self.who=self.trouble or 'There is no room for it','vain',(0,'');return False      # often enough the same way
                self.say(f"Once more: the {name(s['part'])}. {self.trouble}.")
            r=self.step(s)
            if s['do']=='fit':(self.hangs.add if r.get('note')=='stays' else self.hangs.discard)(s['part'])
            if s['do']=='take' and s.get('what') in LEVER:self.grip={k:s.get(k) for k in ('what','size','extension')};self.scale=0.
            if s['do']=='set':self.scale=s['torque']
            self.said,self.note,self.who=r.get('said') or '',r.get('note') or '',r.get('who') or (0,'')
            if r['ok'] and s['do'] in ('take','put','drop','pull','fit'):self.stirred+=1
            if s['do']=='fit' and r['ok']:self.tried_on.add(s['part']);self.moves+=1
            if not r['ok']:
                if self.note in ('blocked','far','stiff','spins','stalls','low','heavy','bears','under') and self.said:self.trouble=self.said.rstrip('.')
                return False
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
            if h['kind']==PART and not self.there(self.shop.part_of(h['i'])):self.lay(self.shop.part_of(h['i'])) or self.drop(n)      # nothing is dropped on the floor, but nobody works with a panel in his hands
            elif h['kind']==PART and self.falls(self.shop.part_of(h['i'])):      # it would fall: off again, until it can be held long enough for its first screw
                i=self.shop.part_of(h['i']);o=self.shop.frame()['hands'][1-n]
                if self.shop.two and o['kind']==SCREW:self.do(dict(do='put',what=SCREW_IDS[o['i']],where='bag'))      # it takes both hands
                if self.shop.two:(self.do(dict(do='pull',part=i)) or self.note=='off') and self.lay(i) or self.drop(n)
                else:self.do(dict(do='pull',part=i),dict(do='put',what=i,where='mat')) or self.drop(n)
            elif h['kind'] and h['kind']!=TOOL:self.drop(n)
        for h in self.shop.frame()['hands']:
            if h['kind']==TOOL:
                if self.shop.frame()['job']['on']:self.do(dict(do='off'))
                if self.holds(TOOL):self.do(dict(do='put',what=self.shop.id(TOOL,h['i'])))
        self.said,self.note,self.who=note                       # what stopped the work counts, not the clearing away
    def falls(self,i):
        """Fitted, but neither a screw nor its own seat holds it; the hands felt that when it went on."""
        return i not in self.hangs and bool(PARTS[i]['fasteners']) and all(self.out(f) for f in PARTS[i]['fasteners'])
    def lay(self,i,places=(),over=False):
        """Down with it, big panels where nobody works."""
        big=max(BOOK.box[i][0])>1.2
        old=big and i in self.scrap and not any(h['kind']==PART and self.shop.part_of(h['i'])==i and self.shop.boxes.get(h['i'],{}).get('new') for h in self.shop.frame()['hands']) and not any(self.loose(n) and self.root(n)==i and n not in self.scrap for n in riders(i)[1:])
        places=dict.fromkeys((*(('scrap','floor','back') if old else ('floor','back') if big and i in self.scrap and not places else ()),*places,*(('back','floor','scrap') if big else ()),'mat','mat2','back','box','floor','scrap'))      # big scrap goes to the wall: where there is room all round one works
        for both in ((True,False) if self.shop.two and self.shop.broad(i) else (False,)):      # first where the other one can take the other side, and only then alone
            for p in places:
                if self.full.get((i,p))==self.stirred:self.said,self.note,self.who='There is no free place there','full',(0,'');continue      # asked already, and nothing has moved since
                if self.do(dict(do='put',what=i,where=p,**(dict(over=True) if over else {}),**(dict(together=True) if both else {}))):return True
                if self.note in ('sits','empty'):return False
                if self.note=='full':self.full[i,p]=self.stirred
        return False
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
    def new_one(self,i):return dict(what=i,new=True) if i not in self.keep and any(b['part']==i and b['new'] and k not in list(self.shop.van) for k,b in list(self.shop.boxes.items())) else dict(what=i)
    # ---------- the lift ----------
    @property
    def lift(self):return self.shop.frame()['lift']
    def height(self,h):
        if abs(self.lift-h)<.02:return True
        for _ in range(8):
            self.free();ok=self.do(dict(do='take',what='control'),dict(do='lift',height=h));note,who=self.note,self.who;self.free()
            if ok or note!='under' or who[0]!=PART:break
            i=self.root(who[1])                                  # it lies under the car: out of there first
            if self.car.on[i] or not(self.do(dict(do='take',what=i)) and self.lay(i)):break
        return ok and abs(self.lift-h)<.02
    def hides(self,i):
        """The wheels that are carried by the same thing that this part is screwed to: with them off one gets at it."""
        return sorted({unit(x) for n in PARTS[i]['needs'] if self.car.on[i] and len(riders(n))<=len(PARTS)/4 for x in riders(n) if unit(x)!=x and self.car.on[unit(x)]}-set(riders(i)))
    def deep(self,i):
        """All its screws are below the knee."""
        l=[SCREWS[f]['pos'][1] for f in PARTS[i]['fasteners']];return bool(l) and max(l)<.45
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
        return w!=i and self.car.on[w] and w not in PARTS[i]['needs'] and bool(PARTS[w]['fasteners']) and len(riders(w))<=len(PARTS)/4
    eased=()                                                 # broken loose only: these get their torque again, also when the part stayed on
    def got(self,sign,f,t):
        if sign=='=' and f in self.eased:self.eased.remove(f)
        self.tools[sign+f]=self.last[sign+SCREWS[f]['part']]=list(t);return True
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
                if self.sits(f) and not (self.shop.two and self.shop.dragged()):return True      # it turned hard up to its seat: crooked, too
            i=SCREWS[f]['part']
            if self.shop.two and all(self.out(x) or x==f for x in PARTS[i]['fasteners']) and not self.shop.frame()['hands'][0]['kind']:self.do(dict(do='take',what=i,hand='left'))      # it hangs on this one alone
            if not self.do(dict(do='turn',until='out'),dict(do='on',screw=f)):return False
        return False
    def start(self,f):
        """A screw from the bag into its hole until it sits: with the fingers, or in the socket of a tool where they find no room."""
        self.begun.add(f);self.sure.discard(f);i=SCREWS[f]['part'];l=[t for t in fitting(f) if not t[0].startswith('torque') and t[0]!='impact_gun']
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
        for alone in (False,True) if PARTS[i]['mass']<ONE_HAND else (False,):                               # alone: nothing holds the part yet and it takes a hand, so the screw goes into the tool first and then both to the place
            if alone and held or not alone and not self.there(i):continue
            tries=0
            for t in self.choices('+',f,l):
                if self.there(i)==alone or tries>2:break             # it stays there by itself: then only the tool changes
                tries+=alone
                load=[dict(do='take',what=t[0],hand='right',**bit(f,t[1])),*([dict(do='take',what=f,hand='left'),dict(do='put',what=f,where='tool')] if self.out(f) else [])]
                if self.do(*load) and (not alone or self.do(dict(do='take',hand='left',**self.new_one(i)),dict(do='fit',part=i))) and self.do(dict(do='on',screw=f)):
                    if self.thread(f):self.rest();return self.got('+',f,t)
                    self.do(dict(do='turn',until='out'))
                why=self.said,self.note,self.who
                if self.out(f):self.do(dict(do='put',what=f,where='bag'))
                self.free();self.said,self.note,self.who=why
        return False
    def by_feel(self,M):
        """A little further each time, and he stops below M: an arm has no scale, but it feels where the pull becomes the next harder one, and how fast it grows."""
        at=0;l=[]                                                      # turned so far; where the pull changed, and how hard it is there
        while at<2.4:
            step=min(.02,max(.001,at))                                  # a stiff joint goes from nothing to all in a few degrees, and one that was tight already must not get much more
            if l:
                if len(l)>1:grow=(l[-1][1]-l[0][1])/(l[-1][0]-l[0][0]);step=min(step,(.95*M-l[-1][1])/grow-(at-l[-1][0]))
                else:step=max(.001,min(.004,at)) if l[0][1]*1.2<M else 0                  # how fast it grows shows only at the next one
                if step<.001:return True
            if not self.do(dict(do='turn',turns=round(step,4))):return False
            at+=step;m=re.findall(r'(\d+(?:\.\d+)?) N·m',self.said)
            if m:
                k=MARKS.index(min(MARKS,key=lambda x:abs(x-float(m[-1]))));v=MARKS[k]
                if not l:l=[(at,v)];mark=k
                elif k>mark:l.append((at-step/2,math.sqrt(MARKS[k-1]*v)));mark=k
        return False
    def tighten(self,f,feel=True):
        """To the torque of the book, with a torque wrench until it clicks; by feel where no such wrench gets to it."""
        self.sure.add(f);M=SCREWS[f]['torque'];w=[t for t in fitting(f) if t[0] in READS and READS[t[0]]['least']<=M and .92*M<=READS[t[0]]['most']];click=dict(until='click');felt=self.tools.get('=' +f)=='feel'
        for t in self.choices('=',f,w) if not felt else ():
            set_=dict(do='set',torque=min(M,READS[t[0]]['most']))
            if len(t)>2:
                if self.against(f,t,click,set_):return self.got('=',f,(*t[:2],1))
            elif self.do(dict(do='take',what=t[0],**bit(f,t[1])),set_,dict(do='on',screw=f),dict(do='turn',**click)):return self.got('=',f,t)
            elif self.note=='spins' and self.against(f,t,click,set_):return self.got('=',f,(*t[:2],1))
            self.free()
            if self.note=='spins':return False
        if not feel:return False
        # No torque wrench reaches it: by feel, a little further each time, as far as the arm says.
        blame=self.blame if not felt else {}
        for t in self.choices('~',f,[t for t in fitting(f) if not t[0].startswith('torque') and t[0]!='impact_gun']):
            if self.do(dict(do='take',what=t[0],**bit(f,t[1])),dict(do='on',screw=f)):
                if self.by_feel(M):self.short.append(f);self.felt_off=[*self.felt_off,*([f] if self.shop.two and not self.car.on.get(SCREWS[f]['onto'],True) else [])];self.do(dict(do='off'));self.tools['='+f]='feel';return self.got('~',f,t)
            self.free()
        self.blame=blame or self.blame;return False
    # ---------- one part ----------
    def clear(self,i,path,only=9e9):
        """Make room at part i: take off what was found in the way when that is little work, stand or lift the car differently, and only then take off more. False when it is not worth it."""
        if self.enough():return False
        was=self.cap;self.cap=min(only,was/2 if path else was)      # making room for making room has to be less work each time
        try:return self.room(i,path)
        finally:self.cap=was
    cap=9e9
    def room(self,i,path):
        most=min(self.cap,LIMITS[min(len(path),len(LIMITS)-1)]);l=sorted((x for x in self.blame if x not in path and self.loosens(x,i) and self.shop.effort(x)<=most),key=lambda x:-self.blame[x]**2/self.shop.effort(x))
        if not self.car.on[i] and self.loose(i) and not l:
            # It sits on something that lies here: that goes where there is more room around it.
            h=self.root(i)
            return self.elsewhere(h,i)
        for l in ([x for x in l if self.shop.effort(x)<=LITTLE],None,l):
            if l is None:
                if self.reach():return True
                continue
            for w in l:
                if self.there(w) and self.off(w,path+(i,),i):
                    if unit(w) not in self.first.setdefault(i,[]):self.first[i].append(unit(w))
                    return True
        return False
    def lies_at(self,h):return next((at[:3] for i,n,at in self.shop.lying() if i==h),(0,0))
    def elsewhere(self,h,i=None):
        """What lies here goes where there may be more room around it. Two also lay it on its other side, for the sake of part i."""
        two=self.shop.two;k=(h,i) if two else h;n=self.moved.get(k,0);self.moved[k]=n+1
        if n>(4 if two else 2) or two and sum(m for (q,_),m in self.moved.items() if q==h)>12:return False
        l=('bench','mat2','mat','back');l=l[self.wheel(h):];self.free();ok=False
        for over in ((True,False) if two and n%2 else (False,)):
            ok=ok or self.do(dict(do='take',what=h,**(dict(over=True) if over else {}))) and self.lay(h,l[(n//2 if two else n)%len(l):],over);self.free()
        return ok
    def crack(self,i):
        """Its screws broken loose, no more, while the car stands on it."""
        for f in crosswise(PARTS[i]['fasteners']):
            if not self.out(f):self.undo(f,False);self.eased.append(f);self.rest()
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
            if n not in seen and not between(n,i):self.above(n,seen)
        if i not in seen:seen.append(i)
        return seen
    def off(self,i,path=(),why=None):
        """Take a part off, with whatever turns out to be in the way."""
        if not self.there(i):return True
        h=unit(i)
        if h!=i and self.car.on[i] and h not in path:
            if not self.off(h,path,why):return False
            if why:return True                                    # it was only in the way
        if i in path or len(path)>6 or len(riders(i))>len(PARTS)/4:return False      # what carries the car stays where it is
        if self.fitting and self.car.on[i]:                      # the way back has an end: a wheel comes off once in a job, anything else once for what is behind it
            if i in self.asked or self.wheel(i) and self.offs.get(i):return False
            self.asked.add(i)
        now=(self.moves,round(self.lift,1),bool(path))           # nothing has changed since it did not work
        if self.vain.get(i)==now:return False
        if self.off_(i,path,why):self.offs[i]=self.offs.get(i,0)+1;self.moves+=1;self.tried_on.discard(i);return True
        self.vain[i]=(self.moves,round(self.lift,1),bool(path));return False
    def off_(self,i,path,why):
        for n in list(self.first.get(i,())):
            if n not in path and self.car.on[i] and self.car.on[n] and not between(n,i):self.off(n,path+(i,),i)      # what lies here has nothing in its way
        for w in self.hides(i):
            if w not in path and self.off(w,path+(i,),i) and w not in self.first.setdefault(i,[]):self.first[i].append(w)
        if not self.there(i):return True
        if self.car.on[i] and self.lift<.05 and (self.stands(i) or self.deep(i)):      # what sits low is work for the raised car; that costs less than any part in the way
            self.ground([i] if self.stands(i) else [n for n in sorted({unit(x) for x in PARTS if unit(x)!=x}) if math.dist(BOOK.box[n][1],BOOK.box[i][1])<AROUND+max(BOOK.box[i][0])/2])
            if not self.height(HEIGHTS[0]):return False
        if self.car.on[i] and not (m:=self.shop.manages(i))[0]:      # what he would not get on again alone stays where it is
            self.said,self.note,self.who=(f'The {name(i)} is in the way. ' if why else '')+f'Too heavy for one person, about {m[1]:.0f} kg','heavy',(2,i);return False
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
            if not self.in_hand(i,f):
                h=self.carrier(i) if self.note=='blocked' else None      # no room for the other hand; what is too heavy for one hand is a case for two people
                if h and not self.shop.rests(i) and h not in path and self.shop.effort(h)<=self.cap:      # without a hand on it it would come down: what it sits on comes off with it, and there it lies while the screw goes out
                    if self.off(h,path+(i,),i) and h not in self.first.setdefault(i,[]):self.first[i].append(h)
                self.free()
                if not self.undo(f):return False
                self.do(dict(do='put',what=f,where='bag'));self.free()
        eased=set();heavy=0
        if sum(PARTS[n]['mass'] for n in riders(i) if self.car.on[n])>ONE_HAND:self.free();heavy=1         # it takes both arms
        for _ in range(14):
            if (any(h['kind']==PART for h in self.shop.frame()['hands']) or self.do(dict(do='take',what=i))) and (self.do(dict(do='pull',part=i)) or self.note=='off'):
                if self.lay(i):self.gone.append(i);return True
                if self.shop.two and self.note in ('far','full') and not self.car.on[i]:        # nowhere to go with it: back to where it came from, before the arms get tired
                    was=self.said,self.note,self.who
                    if self.do(dict(do='fit',part=i)) or self.car.on[i]:self.hang(i);self.free();self.said,self.note,self.who=was;return False
            why_,who,w=self.note,self.who,self.blocker or (self.who[1] if self.note=='sits' else None);self.hang(i);self.free()
            if why_=='sits' and w in PARTS and self.lets_go(w,i):continue
            if why_=='held' and who[0]==SCREW and self.hung and self.undo(who[1],False) and self.in_hand(i,who[1]):self.shop.two or self.free();continue      # two keep hold of it
            if why_=='held' and who[0]==SCREW and self.undo(who[1]):self.do(dict(do='put',what=who[1],where='bag'));self.free();continue
            if why_=='heavy' and not heavy:heavy=1;continue            # now with both hands
            if why_ in ('heavy','far'):
                u=next((u for u in sorted(USERS.get(i,()),key=lambda u:-PARTS[u]['mass']) if self.car.on[u] and u not in path and u not in eased),None)
                if u:
                    eased.add(u)
                    if self.off(u,path+(i,),i):continue
            if why_ in ('low','bears','under','far'):
                if self.reach():continue
            if not w or w==i or w not in PARTS or not self.off(w,path+(i,),i):return False
            if w in PARTS[i]['needs']:self.tools['ride '+i]=w     # the two only part when they lie here, so they go on as one, too
            if unit(w) not in self.first.setdefault(i,[]):self.first[i].append(unit(w))
        return False
    def carrier(self,i):
        """What this part is screwed to, when that can come off the car with it."""
        l={SCREWS[f]['onto'] for f in PARTS[i]['fasteners'] if SCREWS[f]['onto']!=i};h=l.pop() if len(l)==1 else None
        return h if h in PARTS and self.car.on[h] and PARTS[h]['fasteners'] and len(riders(h))<=len(PARTS)/4 else None
    def in_hand(self,i,f):
        """The last screw with the fingers, while the other hand holds the part."""
        self.free();self.do(dict(do='take',what=i,hand='left')) and self.do(dict(do='on',screw=f,fingers=True),dict(do='turn',until='out'),dict(do='put',what=f,where='bag'));return self.out(f)
    hung=False                                               # one screw went in again only to hold the part
    def hang(self,i):
        """It does not come off like this, and it would come down without his hands: one of its screws goes in again before he lets go."""
        l=[f for f in PARTS[i]['fasteners'] if SCREWS[f]['onto']!=i]
        if not self.car.on[i] or not l or not all(map(self.out,l)) or self.shop.rests(i) or self.shop.frame()['hands'][1]['kind']!=PART:return
        was=self.said,self.note,self.who
        for f in l:
            self.drop(0)
            if self.start(f):self.hung=True;break
        self.said,self.note,self.who=was
    def lets_go(self,u,i):
        """What is held by something else as well can stay there: only its screws into this part come out."""
        l=[n for n in riders(i) if n!=u];own=[f for f in PARTS[u]['fasteners'] if SCREWS[f]['onto']!=u and not self.out(f)];ties=[f for f in own if SCREWS[f]['onto'] in l]
        if not ties or len(ties)==len(own) or (u,i) in self.let or not between(u,i):return False
        self.let.add((u,i));self.say(f'The {name(u)} stays on the car. I only take its screws out of the {name(i)}.')
        for f in ties:
            if not any(self.undo(f) or not self.clear(u,(i,),LITTLE) for _ in range(3)) or not self.out(f):self.free();return False
            self.do(dict(do='put',what=f,where='bag'));self.rest()
        self.free();return True
    tried_=()
    def reach(self):
        """Another height of the lift, where the arms may get there. False when all were tried without anything done in between."""
        t=(len(self.gone),len(self.todo));k,n=self.tried_ or (t,0);n=n if k==t else 0
        while n<len(HEIGHTS):
            h=HEIGHTS[n];n+=1;self.tried_=(t,n)
            if h<.12 and any(self.wheel(i) for i in self.gone+self.todo+(self.wheels or [])):continue
            if h<.12 and self.late:
                if self.down():return True
                continue
            if abs(self.lift-h)>.05 and self.height(h):return True
        return False
    def on(self,i,path=()):
        """A part to its place: every screw started by hand, then tightened to the book."""
        if i in path or len(path)>6:return False
        if path:return self.put_on(i,path)
        t=self.clock();self.pains[i]=self.pains.get(i,0.);self.now=(i,t)
        try:
            ok=self.put_on(i,path)
            if not ok:self.pains[i]+=self.clock()-t
            return ok
        finally:self.now=None
    pains={};now=None
    def enough(self):
        """Whether one part has cost so much trying that the car would only come further apart."""
        return bool(self.now) and self.pains.get(self.now[0],0.)+self.clock()-self.now[1]>PATIENCE
    def put_on(self,i,path):
        p=PARTS[i];new='new' in self.new_one(i)
        if self.there(i) and not self.loose(i) and all(not self.out(f) for f in p['fasteners']):return True
        for n in p['needs']:                                     # what it sits on goes first
            if n in self.stopped and not self.there(n):self.said=f'{PARTS[n]["name"]} is not on yet';return False
            if not self.there(n) and n in self.todo:
                self.todo.remove(n)
                if not self.on(n,path+(i,)):self.free();self.stopped.append(n);self.why[n]=self.said;return False
        if not self.there(i) and all(self.car.on[n] for n in p['needs']):
            for n in list(self.first.get(i,())):
                if self.car.on[n] and n not in path and n not in p['needs'] and not between(n,i):k=len(self.gone);self.off(n,path+(i,),i);self.later(k)
        rides=[u for u in self.todo if self.tools.get('ride '+u)==i and not self.there(i)]
        if rides:                                                # together no more than he can lift: first what another one would cover, then the heavy ones, which are the hardest to hold at the car, and the others as long as there is room
            kilos=p['mass']+sum(PARTS[k]['mass'] for k in riders(i)[1:] if self.loose(k) and self.root(k)==i)
            for u in sorted(rides,key=lambda u:(not any(n in rides for n in self.first.get(u,())),-PARTS[u]['mass'])):
                if kilos+PARTS[u]['mass']<(self.shop.lifts()-.1 if self.shop.two else BOTH_ARMS):kilos+=PARTS[u]['mass']
                else:rides.remove(u)
        if rides and self.do(dict(do='take',**self.new_one(i))) and self.lay(i,('bench',)):
            self.free()
            for u in rides:
                for n in [*(n for n in self.inside_out([n for n in self.todo if n in PARTS[u]['needs']])),u]:
                    if n in self.todo:
                        self.todo.remove(n)
                        if not self.on(n,path+(i,)):self.free();self.todo.insert(0,n)
        self.free() if rides else None
        self.say(f'I fit the new {name(i)}.' if new else f'The {name(i)} goes back on.')
        aside=any(not self.car.on[n] for n in p['needs'])       # onto something that lies here: the screws into the car come later
        own=crosswise(f for f in p['fasteners'] if SCREWS[f]['onto']!=i and (self.out(f) or not self.there(i)) and (not aside or not self.car.on[SCREWS[f]['onto']]) and self.there(SCREWS[f]['onto']) | (SCREWS[f]['onto'] in p['needs']));its=[f for f in p['fasteners'] if SCREWS[f]['onto']==i and not self.out(f)] if new or self.whole else []      # a crash shakes nuts loose, and nobody sees that
        if its and not(self.do(dict(do='take',**self.new_one(i))) and self.lay(i,('bench',))):its=its if new else []
        elif its:
            # What is screwed together within the part gets its torque here, where there is room.
            self.free();its=[f for f in its if not(self.tighten(f) or self.free())] if new else [f for f in its if self.tighten(f) and self.rest()];self.free()      # at an old part this is only a check
        if not p['fasteners'] and sum(PARTS[n]['mass'] for n in riders(i) if self.loose(n) and self.root(n)==i)+p['mass']>ONE_HAND:      # with what sits on it it takes both arms
            for h in dict.fromkeys((self.tools.get('^'+i,HEIGHTS[0]),*HEIGHTS[:4])):
                if not self.height(h):continue
                ok=self.do(dict(do='take',**self.new_one(i)),dict(do='fit',part=i));hangs=self.note=='stays'
                if not hangs and ok:self.do(dict(do='pull',part=i)) and self.lay(i)
                self.free()
                if ok and hangs and self.there(i):self.tools['^'+i]=round(self.lift,1);return True
                if self.note!='far':break
        if not p['fasteners']:
            # No screw of its own: it hangs on others. The first of them goes into the other hand, and both to the place together.
            for u in sorted((u for u in self.todo if u in PARTS and i in PARTS[u]['needs'] and all(self.there(n) for n in PARTS[u]['needs'] if n!=i) and PARTS[u]['mass']<3),key=lambda u:(self.tools.get('with '+i)!=kind(u),self.tools.get('with '+kind(i))!=kind(u),len(PARTS[u]['needs'])<2)):      # best what is held at its other end
                ok=self.do(dict(do='take',hand='right',**self.new_one(u)),dict(do='take',hand='left',**self.new_one(i)),dict(do='fit',part=i),dict(do='fit',part=u),dict(do='drop',hand='right'));self.free()
                if ok:self.tools['with '+i]=kind(u);self.todo.remove(u);self.todo.insert(0,u);return True
        h=self.tools.get('^'+i,HEIGHTS[0])                      # as high as it went well before
        if self.lift>.02 and not self.there(i) and all(self.car.on[n] for n in p['needs']):self.height(h)
        heavy=0
        for _ in range(14):
            if self.there(i) and (own or self.car.on[i]):break
            if own and '+'+own[0] in self.tools and not heavy and self.out(own[0]):      # who knows that a tool is needed puts the first screw into it before both go to the place
                heavy=-1
                if new and not self.there(i):self.do(dict(do='take',**self.new_one(i))) and self.lay(i);self.free()       # out of its box: its screws come with it
                ok=self.start(own[0]);self.free()
                if ok:break
                own=own[1:]+own[:1];continue                    # not with this one: another one of its screws may be easier to begin with
            got=self.do(dict(do='take',**self.new_one(i)))
            if got and self.do(dict(do='fit',part=i)):break
            why,w=self.note,self.blocker;self.free()
            if not got and why=='far' and not self.car.on[i]:    # nobody gets at it where it lies
                if self.around(i) or self.reach():continue       # or the car stands too close to it at this height
                return False
            if why=='heavy' and heavy<1:heavy=1;continue
            if why=='heavy':                                     # what sits on it comes off again, the heaviest first, and goes on later
                top=[u for u in riders(i)[1:] if self.loose(u) and self.root(u)==i and not any(self.loose(n) and self.root(n)==i for n in riders(u)[1:])];u=max(top,key=lambda u:PARTS[u]['mass'],default=None);n=len(self.gone)
                if not u or not self.off(u,path+(i,)):return False
                self.free();self.tools.pop('ride '+u,None);self.todo[:0]=self.gone[n:];self.gone_all+=[u for u in self.gone[n:] if u not in self.gone_all];del self.gone[n:];continue
            low=[h for h in p['needs'] if not self.car.on[h]]        # it goes onto something that lies here: that is moved, not the car
            if why in ('far','blocked') and low:
                if self.elsewhere(self.root(low[0]),low[0]):continue
                return False
            if why in ('far','low','under') and self.reach():continue
            n=len(self.gone)
            if not w or w in p['needs'] or w in path or self.enough() or self.shop.effort(w)>self.cap or not self.off(w,path+(i,),i):return False
            self.later(n)
        else:return False
        if self.lift>.02 and not self.loose(i):self.tools['^'+i]=round(self.lift,1)
        first=True;bad=[];vain=0
        others=min(2,len(own)-1)
        for f in own+own:
            if not self.out(f) and self.sits(f):continue
            if first:self.drop(0)       # one hand stays on the part until the first screw holds it
            if self.start(f):
                if first:self.free();first=False
                continue
            if first and self.root(i)!=i:                        # what lies there gives no room for it: away from the wall with it, and if that is no better it goes on at the car
                h=self.root(i);self.free();at=self.lies_at(h)
                if all(self.shop.two and self.root(b)==h for b in self.blame) and self.elsewhere(h,i) and self.there(i) and (math.dist(at,self.lies_at(h))>.2 or self.shop.two and self.moved[h,i]%2==0):continue
                return False
            self.free()
            if first and others:others-=1;continue               # another one of its screws may be easier to begin with
            if not self.there(i):
                if not self.do(dict(do='take',**self.new_one(i)),dict(do='fit',part=i)):return False
                self.drop(0)
            n=len(self.gone)
            if self.clear(i,path,LITTLE):self.later(n);vain=0
            else:vain+=1
            if first and vain>2:break                            # three of its screws found no tool and nothing can be moved: that is how it is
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
        for f in [f for f in self.felt_off if i in (SCREWS[f]['part'],SCREWS[f]['onto']) and self.car.on.get(SCREWS[f]['onto'],True)]:      # by feel, while it lay on the floor: now a torque wrench may get there
            self.free();self.tools.pop('='+f,None)
            if self.tighten(f,False):self.felt_off.remove(f)
            else:self.tools['='+f]='feel'
            self.free()
        for f in [f for f in (SCREWS if self.shop.two else ()) if i in (SCREWS[f]['part'],SCREWS[f]['onto']) and (f in self.begun and f not in self.sure or f in self.again) and f not in own and not self.out(f)]:      # it only sat, from an earlier try, or no tool got there while this part lay on the floor
            if self.tighten(f):
                self.again=[x for x in self.again if x!=f]
                if self.tools.get('='+f)=='feel' and f not in self.felt_off:self.felt_off=[*self.felt_off,f]      # at the end once more with the torque wrench
            self.free()
        if len(done)>2:self.round(done)
        self.free();self.slack=len(bad)
        self.again=[*self.again,*bad]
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
        while len(self.gone)>n:
            i=self.gone.pop(n)
            if self.wheels is not None and self.wheel(i):self.wheels.append(i)      # a wheel waits until everything behind it is right
            else:self.todo.insert(0,i)
    wheels=None
    def lands(self,i):
        """Whether the car will stand on what is screwed on here: then its screws get their torque on the floor."""
        return any(self.shop.low(n)<.12 for n in riders(i) if self.shop.known.get(n) is True) or any(self.lowest_new(n) for n in riders(i) if n in self.todo)
    def wheel(self,i):return any(self.lowest_new(n) for n in riders(i) if PARTS[n]['body']==PARTS[i]['body'])
    def lowest_new(self,n):s,c=BOOK.box[n];return c[1]-s[1]/2<.03
    def down(self):
        """The car on its wheels, and the screws that waited for that."""
        self.eased=[f for f in self.eased if not self.out(f) and f not in self.late]
        if self.late or self.eased or self.lift>.02:
            if not self.height(0):return False
        if self.late or self.eased:self.say('The car is down. Now the wheel cannot turn, and its screws get their torque.')
        l=[*self.late,*self.eased];bad=[]
        for f in l:
            if f in self.late:self.late.remove(f)
            if sum(SCREWS[b]['part']==SCREWS[f]['part'] for b in bad)>1 or not self.out(f) and not self.tighten(f):bad.append(f)      # after two in vain the others of that part are not tried down here
            self.rest()
        for f in list(bad):                                      # what found no room down here gets its torque in the air
            if self.out(f) or self.tighten(f):bad.remove(f)
            else:
                self.free()
                while f in bad and self.reach():
                    if self.tighten(f):bad.remove(f)
                    self.free()
            if f in bad:self.again=[*self.again,f];self.say(f"I do not get the {SCREWS[f]['name'].lower()} of the {name(SCREWS[f]['part'])} tight. {self.said}")
            self.rest()
        if self.lift>.02:self.round([f for f in l if not self.out(f) and f not in bad]);self.free();return self.height(0)
        if len(l)>2:self.round([f for f in l if not self.out(f)])
        self.free()
        return True
    # ---------- whole jobs ----------
    def under(self):
        """What he has not seen yet, when he walks round and along under the raised car."""
        return [n for n in PARTS if self.whole and self.lift>.3 and self.car.on[n] and n not in self.seen_ever]
    def look(self,parts=None):
        """Walk round the car, look, and say what shows. How tight a screw is does not show."""
        self.free();self.seen={};l=parts or [i for i in PARTS if i.split('.')[0] in SKIN or 'wheel' in PARTS[i]['body']];l=sorted((i for i in l if self.car.on[i]),key=lambda i:math.atan2(BOOK.box[i][1][0],BOOK.box[i][1][2]));seen={}
        self.say('I walk round the car and look at everything that shows.')
        for i in l:
            if i in seen or not self.do(dict(do='look',at=i)):continue
            new=[n for n in PARTS if n not in seen and self.car.on[n] and math.dist(BOOK.box[n][1],BOOK.box[i][1])<.9];self.shop.eyes_over(new)      # the eyes also meet what is beside it
            for n in new:
                open_,hurt,worn,off=self.shop.shows(n,self.car)
                if open_:self.seen[n]=hurt;seen[n]=[x for x in (hurt,'worn out' if worn>.95 else 'nearly worn out' if worn>.7 else None,f"{len(off)} screw{'s' if len(off)>1 else ''} missing or standing off" if off else None) if x]
        self.seen_ever|=set(seen);bad={i:', '.join(v) for i,v in seen.items() if v};gone=[i for i in PARTS if not self.car.on[i]]
        for i,v in bad.items():self.say(f'{PARTS[i]["name"]}: {v}.')
        if gone:self.say(f"Not on the car: {', '.join(name(i) for i in gone[:12])}{f' and {len(gone)-12} more' if len(gone)>12 else ''}.")
        self.say('That is all I see from outside.' if bad or gone else 'I see nothing wrong from outside.');self.say('What is loose or worn inside shows only to a hand, a tool or a gauge.');return list(bad)
    over=frozenset()
    def left_over(self):
        """Screws in his bag that belong to parts on the car: a job that somebody did not finish."""
        self.over=frozenset(f for i in PARTS if self.car.on[i] for f in PARTS[i]['fasteners'] if self.out(f) and self.there(SCREWS[f]['onto']));self.was_in=self.over
        if self.over:self.say(f'There are screws left over in my bag: {len(self.over)}. They go back where they belong.')
        return bool(self.over)
    def together(self,l):
        """What sits on a panel that is off as well goes on here, where there is room for a tool."""
        for u in l:
            h=PARTS[u]['needs'][0] if len(PARTS[u]['needs'])==1 else None
            if h in l and kind(h) in SKIN and u not in self.first.get(h,()):self.tools.setdefault('ride '+u,h)
    def finish(self):
        """Fit whatever is off the car and lies here."""
        self.gone=[i for i in reversed(BOOK.order) if not self.car.on[i] and (self.loose(i) or self.car.harm.get(i,{}).get('kind')!='lost' or 'new' in self.new_one(i))]
        if not self.left_over() and not self.gone:self.say('Nothing is off the car.');return True
        if self.gone:self.say(f"I put back what is off: {', '.join(name(i) for i in self.gone[:12])}{f' and {len(self.gone)-12} more' if len(self.gone)>12 else ''}.")
        self.was_in=self.over|{f for i in PARTS if self.car.on[i] for f in PARTS[i]['fasteners'] if self.out(f) and SCREWS[f]['onto'] in self.gone}      # also what waits for a part that comes now
        self.back();self.down();off=[i for i in BOOK.order if not self.car.on[i]];gaps=self.gaps(True)
        if off or not gaps:self.say(f"These parts are still off: {', '.join(name(i) for i in off)}." if off else 'Everything is on the car again.')
        return not off and not gaps
    def region(self,i):
        """The parts around this one, as far as an arm reaches from it."""
        c=BOOK.box[i][1];return [n for n in PARTS if math.dist(BOOK.box[n][1],c)<AROUND]
    def broken(self,l,places=()):
        """Those of which one sees that they do not go on the road again. Cracks stay."""
        out=[];l=[n for n in l if self.there(n)];met=set(self.seen)
        for n in dict.fromkeys(n for g in places or [l] for n in sorted((n for n in g if n in l),key=lambda n:(n in self.seen_ever,-PARTS[n]['mass']))[:LOOKS]):      # one look after the other, at the big parts of every place, first at those that he has not seen yet; what is beside them shows as well
            if n in met or not self.do(dict(do='look',at=n)):continue
            new=[x for x in l if x not in met];self.shop.eyes_over(new)      # what he has seen already he need not look at again
            for x in new:
                if (v:=self.shop.shows(x,self.car))[0]:self.seen[x]=v[1];self.seen_ever.add(x);met.add(x)
        for n in l:
            hurt=self.seen.get(n)
            easy=self.whole and self.easy(n)                 # a whole repair leaves no damage that he is known to get done
            if hurt and (easy or not self.slight(n)) and (self.car.harm.get(n,{}).get('kind') in RUINED or self.cracks and (easy or not hurt.startswith('a little'))):out.append(n)
        return out
    def easy(self,n):
        """Known to get done; or it is too much for one body, and two are here who can do it."""
        return n in self.renews or self.shop.two and self.shop.takes_two(n)
    cracks=False                                             # whether what is clearly cracked gets a new part, too
    def slight(self,n):
        """Bent so little that it does its work."""
        h=self.car.harm.get(n,{});return h.get('kind')=='bent' and h['amount']<.03
    def left(self):
        """What he saw and did not change is said."""
        l=[i for i in list(self.car.harm) if self.car.on[i] and i in self.seen_ever and (self.car.harm[i]['kind']=='cracked' or self.slight(i)) and i not in self.keep]
        if l:self.say(f"A little damaged, but it holds, and I left it: {', '.join(map(name,l))}.")
        return l
    def mend(self,at):
        """Everything around a place that is bent, broken or torn off gets a new part. What is behind it shows when the first parts are away."""
        self.cracks=True;l=self.region(at);self.seen={};self.free();self.do(dict(do='look',at=at));bad=self.broken(l);lost=[n for n in l if not self.car.on[n] and not self.loose(n)]
        if not bad and not lost:self.say('I see nothing bent, broken or missing there.');return True
        if bad:self.say(f"I see damage: {', '.join(name(i) for i in bad)}.")
        if lost:self.say(f"Torn off: {', '.join(name(i) for i in lost)}.")
        return self.change(bad,True,l,lost)
    def missing(self,i):
        """Not on the car, and not lying here either."""
        return not self.car.on[i] and (self.car.harm.get(i,{}).get('kind') in RUINED or not self.shop.here(i))
    def repair(self):
        """The whole car after a crash: look, then corner by corner, then the rest, and at the end what is still not right, and why."""
        t0=self.clock();self.waited=0.;self.whole=self.cracks=True;bad=self.look()
        if not self.left_over() and not bad and all(self.car.on.values()):
            if self.height(HEIGHTS[0]):under=self.under();bad=self.broken(under,[under])      # from outside nothing shows: once under the car
            if not bad:self.height(0);self.say('Nothing is off the car, and I see nothing broken.');self.whole=False;return True
        corners=sorted({unit(i) for i in PARTS if unit(i)!=i})
        near=[i for at in corners for i in self.region(at)];self.free();bad=self.broken([i for i in PARTS if kind(i) in SKIN or i in near or i in self.seen]);lost=[i for i in BOOK.order if not self.car.on[i]];hurt=[at for at in corners if any(i in bad or i in lost for i in self.region(at))]
        turn=lambda i:min((math.dist(BOOK.box[i][1],BOOK.box[at][1]),k) for k,at in enumerate(corners))[1]
        self.places=[self.region(at) for at in hurt]
        self.unsure=[];self.again=[];self.felt_off=[];self.shaken=[i for at in hurt for i in self.region(at) if PARTS[i]['group'] in ('front','rear') and 'wheel' not in PARTS[i]['body']]
        if hurt:self.ground([i for i in corners if self.car.on[i]])     # which wheels have to come off shows only later, and the car goes up once
        for i in lost:                                             # what lies about goes on again, but not cracked when he can get a new one
            if not self.missing(i) and i not in bad and self.do(dict(do='look',at=i)):
                self.seen_ever.add(i);self.seen[i]=self.shop.shows(i,self.car)[1]
                if self.seen[i] and self.easy(i):bad.append(i);self.say(f'The {name(i)} lies here, and it is damaged: {self.seen[i]}.')
        if not any(self.stands(i) or self.deep(i) for i in bad if self.there(i)) and self.height(HEIGHTS[0]):under=self.under();bad+=[i for i in self.broken(under,[under]) if i not in bad]      # none of this brings him under the car, so he looks there now
        self.change(sorted(bad,key=turn),True,[i for at in hurt for i in self.region(at)],lost)      # everything in one go: one order, once up, once down
        off=[i for i in BOOK.order if not self.car.on[i]]
        if any(i not in self.why for i in off):self.gone_all=[];self.gone=list(reversed(off));self.order([i for i in off if self.missing(i)]);self.fetch(off);self.back();self.down()
        if self.left_over():self.gone=[];self.back();self.down()      # a job broken off earlier: these belong to parts that are on again only now
        self.once_more()
        nuts=[f for at in corners for f in PARTS[at]['fasteners'] if SCREWS[f]['onto']!=at and not self.out(f)]
        if nuts and self.height(0):self.say('At last the torque wrench goes once round all four wheels.');self.round(nuts);self.free()
        off=[i for i in BOOK.order if not self.car.on[i]];still=[i for i in list(self.car.harm) if self.car.on[i] and (self.car.harm[i]['kind'] in RUINED and not self.slight(i) or i in self.keep) and i in self.seen_ever]
        reason=lambda i:name(i)+(f' ({self.why[i]})' if self.why.get(i) else '')
        self.not_sure()
        if off:self.say(f"Still off the car: {', '.join(map(reason,off))}.")
        gaps=self.gaps(True)
        if still:self.say(f"Still broken: {', '.join(map(reason,still))}.")
        left=self.left();took=f'after {max(1,round((self.clock()-t0-self.waited)/60))} minutes of work and {round(self.waited/60)} minutes of waiting for parts.'
        self.say(f'I have to stop here, {took} The car is not finished.' if off or still or gaps else f'I am through, {took}'+('' if left else ' All that I saw broken is new.'))
        self.whole=False;return not off and not still and not gaps
    def change(self,parts,new=True,region=(),lost=()):
        """Exchange parts for new ones of the same version, or only take them off and put them on again. Everything that had to come off goes back on."""
        parts=[parts] if isinstance(parts,str) else list(parts);t0=self.clock();self.waited=self.waited if self.whole else 0.
        if not all(i in PARTS for i in parts):raise ValueError('There is no such part')
        if not self.whole:self.unsure=self.again=();self.felt_off=[]
        if new:self.order([*parts,*(i for i in lost if self.missing(i))]);self.scrap=parts
        self.gone[:0]=[i for i in reversed(BOOK.order) if i in lost]
        self.was_in={f for f in SCREWS if not self.out(f)}|self.over
        self.ground([n for i in parts for n in self.above(i) if self.there(n)])
        for i in parts:                                          # who knows the work clears the way first
            for n in self.above(i):
                if n not in parts and self.there(n):self.off(n,why=i)
        stuck=[]
        for i in parts:                                          # the list grows when something else shows up behind
            if new and self.tools.get(bench(i))=='no':            # lying there it gives no room for a tool, so what sits on it goes first
                for u in reversed(riders(i)[1:]):
                    if i in PARTS[u]['needs'] and self.there(u) and u not in parts and not between(u,i):self.off(u)
            if not self.off(i):stuck.append((i,self.said));self.keep=[*self.keep,i];self.free()
            if region and i==parts[-1]:
                self.free();self.seen={};under=self.under();more=[n for n in self.broken(list(dict.fromkeys([*region,*under])),[*(self.places or [region]),under]) if n not in parts]
                more+=[n for n in self.gone if self.whole and n not in parts and n not in more and n not in lost and self.seen_ever.issuperset((n,)) and (self.car.harm.get(n,{}).get('kind') in RUINED or self.car.harm.get(n,{}).get('kind')=='cracked' and self.car.harm[n]['amount']>=.15)]
                if more:self.say(f"Now I see more damage: {', '.join(name(n) for n in more)}.");self.order(more);parts+=more
        rode={}
        if new:                                                  # what sits on the old one goes over to the new one, on the bench
            for i in parts:
                rode[i]=[];k=len(self.gone)
                if i in self.keep:continue
                for u in reversed(riders(i)[1:]):
                    if self.loose(u) and self.root(u)==i and u not in parts:self.off(u,(i,))
                rode[i]=self.gone[k:];del self.gone[k:]
                still=[u for u in riders(i)[1:] if self.loose(u) and self.root(u)==i and u not in parts]
                if still:self.tools[bench(i)]='no';stuck.append((still[0],self.said));self.gone[self.gone.index(i):self.gone.index(i)]=rode[i];rode[i]=[];self.keep=[*self.keep,i];self.free()
        for t in [t for t in dict.fromkeys([*self.gone,*parts]) if unit(t)!=t and not self.there(t)]:
            h=unit(t)
            if self.car.on[h] or h in self.keep:continue
            rode.setdefault(h,[]).insert(0,t)
            if t in self.gone:self.gone.remove(t)
        if new:                                                  # what is bare now and will not be used again makes room for the work
            for i,n,at in self.shop.lying():
                if i in parts and i not in self.keep and n is None and max(BOOK.box[i][0])>1.2 and PLACES['scrap'][0]>at[0]:self.free();self.do(dict(do='take',what=i)) and self.lay(i)
            self.free()
        for i,why in stuck:self.say(f'I do not get the {name(i)} off. {why}. The old one stays.');self.why[i]=why
        if new and any(i not in self.keep for i in [*parts,*lost]):
            self.fetch([*parts,*lost])
            for i in rode:
                if not rode[i] or i not in self.gone:continue
                if self.tools.get(bench(i))=='no':self.gone[self.gone.index(i):self.gone.index(i)]=rode[i];continue
                self.free()
                if self.do(dict(do='take',**self.new_one(i))) and self.lay(i,() if self.wheel(i) else ('bench',)):
                    self.free();self.todo=self.inside_out(reversed(rode[i]))
                    while self.todo:
                        u=self.todo.pop(0)
                        if self.tools.get(bench(i))=='no':ok=False
                        else:ok=self.on(u)
                        if not ok and self.loose(u) and self.root(u)==i:self.free();self.do(dict(do='take',what=u),dict(do='pull',part=u),dict(do='put',what=u,where='mat'))      # not half on
                        if not ok:self.free();self.gone.insert(self.gone.index(i),u)      # then on the car, after the part
                        if (not ok or self.slack*2>=len(PARTS[u]['fasteners'])>0) and not self.wheel(i):self.tools[bench(i)]='no'                # lying there it gives no room for a tool; next time one knows
                else:self.free();self.gone[self.gone.index(i):self.gone.index(i)]=rode[i]
        self.back();self.down()
        if not self.whole:self.once_more();self.not_sure()
        self.tidy(parts)
        ok=not stuck and all(self.car.on[i] for i in [*parts,*lost]) and all(self.car.on[i] and not any(self.out(f) for f in PARTS[i]['fasteners']) for i in self.gone_all)
        off=[i for i in self.gone_all if not self.car.on[i]]
        if self.cracks and not self.whole:self.left()
        if not self.whole and self.gaps():ok=False
        if off and not self.whole:self.say(f"These parts are still off: {', '.join(name(i) for i in off)}.")
        if ok and not self.whole:
            w=round(self.waited/60);self.say((f'It is done, after {max(1,round((self.clock()-t0-self.waited)/60))} minutes of work and {w} minutes of waiting for parts.' if w else f'It is done, after {max(1,round((self.clock()-t0)/60))} minutes on the workshop clock.')+(f' Tightened by feel, because no torque wrench fits there: {len(set(self.short))}.' if self.short else ''))
        return ok
    def gaps(self,every=False):
        """What is on the car without all the screws that he had in his hands is said; after a repair every one that is out."""
        l=[i for i in PARTS if self.car.on[i] and any((every or f in self.used|self.was_in) and self.out(f) for f in PARTS[i]['fasteners'])]
        if l:self.say(f"On the car, but not with all its screws: {', '.join(map(name,l))}.")
        return l
    def tidy(self,parts):
        """What was exchanged does not stay on the mat where one works."""
        for i in parts:
            if any(b['part']==i and not b['new'] for b in list(self.shop.boxes.values())):
                self.free();self.do(dict(do='take',what=i,new='old')) and self.lay(i,('bench','back'))
        self.free()
    def clock(self):return self.shop.passed+self.shop.frame()['time']
    def order(self,parts):
        here=[b['part'] for b in list(self.shop.boxes.values()) if b['new']];l=[i for i in parts if i not in here]
        for i in l:self.step(dict(do='order',id=i))
        if l:self.say(f"I have ordered the new parts: {', '.join(name(i) for i in l)}. The van brings them.")
    def fetch(self,parts):
        if self.shop.van and any(self.shop.boxes[k]['part'] in parts for k in list(self.shop.van) if k>=0):
            self.free();self.say('Now I wait for the van.');t=self.clock()
            for _ in range(20):
                if not self.do(dict(do='wait',**{'for':'delivery'})) or not self.shop.van:break
            self.waited+=self.clock()-t
    gone_all=();was_in=frozenset();scrap=();places=()
    def around(self,i):
        """What lies so close to a part on the floor that nobody gets at it goes away, the nearest thing first. False when nothing did."""
        new='new' in self.new_one(i);l=self.shop.lying();c=next((at for what,n,at in l if what==i and bool(n is True)==new),None)
        if c is None:return False
        for what,n,at in sorted(l,key=lambda x:math.dist(x[2],c)):
            if math.dist(at,c)>1.2+.5*(max(BOOK.box[i][0])+max(BOOK.box[what][0])):continue
            if what==i and bool(n is True)==new or (what,n) in self.shifted:continue
            self.shifted.add((what,n));self.free()
            if self.do(dict(do='take',what=what,**({'new':n} if n else {}))) and self.lay(what,('floor','bench')):self.free();return True
            self.free()
        return False
    def opened(self):
        """Parts that are still on the car, with some of their screws taken out on the way."""
        return [i for i in BOOK.order if self.car.on[i] and any((f in self.was_in or f in self.used) and self.out(f) for f in PARTS[i]['fasteners'])]
    def inside_out(self,l):
        """In which order things go on: after what they sit on, and before what is known to be in their way."""
        out=[];left=list(l)
        while left:
            i=next((i for i in left if not any(n in left for n in PARTS[i]['needs']) and not any(i in self.first.get(u,()) for u in left if u!=i)),None) or next((i for i in left if not any(n in left for n in PARTS[i]['needs'])),left[0])
            left.remove(i);out.append(i)
        return out
    felt_off=();shaken=();again=();unsure=()                                      # around a blow; and the screws there that no tool got to
    def once_more(self):
        """Before he says that he is through: every screw that he had in his hands and that did not get its torque."""
        l=[f for f in dict.fromkeys([*self.felt_off,*self.again,*(f for f in SCREWS if f in self.begun and f not in self.sure)]) if self.car.on[SCREWS[f]['part']] and not self.out(f)];self.again=[];felt=set(self.felt_off);self.felt_off=[]
        for f in felt:self.tools.pop('='+f,None)                   # done by feel while it lay on the floor: now that it is on the car a torque wrench may get there
        if not l:return
        self.free();self.say('Some of the screws did not get their torque. Now everything else is on, and I try them once more.')
        for h in (HEIGHTS[0],HEIGHTS[1],0.):                 # the lift stands at another height each time
            if l and self.height(h):l=[f for f in l if not self.tighten(f,f not in felt) and (self.free() or True)];self.free()
        self.unsure=[*self.unsure,*(f for f in l if f not in felt)];self.height(0)
    def not_sure(self):
        """What no tool got to is said."""
        if unsure:=[f for f in self.unsure if not self.out(f)]:self.say(f"My tools do not get to every screw of these, so I do not know how tight they are: {', '.join(dict.fromkeys(name(SCREWS[f]['part']) for f in unsure))}.")
    def check(self):
        """Around a wheel that took a blow the torque wrench goes to every screw that was not in his hands."""
        l=[f for i in self.shaken if self.car.on[i] for f in PARTS[i]['fasteners'] if not self.out(f) and f not in self.sure]
        if l:self.say('The blow went through this corner. I check the screws that I had no reason to touch.')
        for f in l:
            self.blame={}
            if not self.tighten(f):self.unsure=[*self.unsure,f];self.free()
            self.rest()
        self.free();self.shaken=()
    def back(self):
        """Everything on again, the last one off first."""
        open_=self.opened();self.gone_all=[*self.gone,*open_];l=list(reversed(self.gone));self.together(l)
        l=[*open_,*(i for i in l if not self.wheel(i)),*(i for i in l if self.wheel(i))]           # what the car stands on goes on last
        self.gone=[];self.cap=2*LITTLE                          # what came off will go on again without half of the car in pieces
        self.used|={f for i in self.gone_all for f in PARTS[i]['fasteners']}
        self.fitting=True;self.moved={} if self.shop.two else self.moved;self.asked=set();self.wheels=[i for i in l if self.wheel(i) and not any(i in PARTS[u]['needs'] and not self.wheel(u) for u in l+open_ for u in (u,*PARTS[u]['needs']))];l=[i for i in l if i not in self.wheels]
        for k in range(4):                                       # from the inside out; what does not go on waits until everything else is on
            if self.wheels and (k>1 or not l):                       # the wheels hide a lot: before they go on everything behind them has to be right
                self.todo=self.opened()
                while self.todo:self.on(self.todo.pop(0)) or self.free()
                self.check();l=[*l,*self.wheels];self.wheels=None
            self.todo=self.inside_out(l);self.stopped=[];n=0
            while self.todo:
                i=self.todo.pop(0)
                if self.on(i):n+=1
                else:
                    self.free()
                    if not self.there(i) and i not in self.stopped:self.stopped.append(i);self.why[i]=self.said
            l=[i for i in self.stopped if not self.there(i)]
            under={i:next((h for h in PARTS[i]['needs'] if h in self.gone_all and self.car.on[h] and not self.wheel(h) and h not in self.lain),None) for i in l}
            for i in l:
                h=self.carrier(i)                                # also when it had not been off, once nothing else helps
                if not under[i] and h and (k or not n) and h not in self.lain and not self.wheel(h):under[i]=h
            if not self.wheels and (not l or not n and not any(under.values())):break
            if l:self.say(f"Not on yet: {', '.join(name(i) for i in l)}. {self.why[l[0]]}.")
            for i in l if k<3 else ():                           # where it does not go on in the car, what it sits on comes down once more, and it goes on here
                h=under[i]
                if not h or not self.car.on[h] or h in self.tools.get('ride '+i,''):continue
                self.lain.add(h);self.tools['ride '+i]=h;self.say(f'There is no room at the car, so I take off the {name(h)} and fit the {name(i)} to it here.');n,cap=len(self.gone),self.cap;self.cap=9e9;self.off(h);self.free();self.cap=cap;l=[*l,*(u for u in reversed(self.gone[n:]) if u not in l)];self.gone_all+=[u for u in self.gone[n:] if u not in self.gone_all];self.gone=self.gone[:n]
        self.todo=self.wheels or [];self.wheels=None
        while self.todo:self.on(self.todo.pop(0)) or self.free()
        self.todo=self.opened()                                 # and once more to every screw that still waits for its counterpart
        while self.todo:self.on(self.todo.pop(0)) or self.free()
        self.fitting=False
        for i in l:
            if not self.there(i):self.say(f'I do not get the {name(i)} on. {self.why.get(i) or self.said}.')
        self.stopped=[]
        for i in self.gone:self.gone_all.append(i)
        self.gone=[];self.cap=9e9
        for i in self.gone_all:                                  # what went on later takes some of the load off the screws of the part that it sits on
            if self.car.on[i] and any(i in PARTS[u]['needs'] for u in self.gone_all) and not any(self.there(n) for n in self.first.get(i,())):self.round([f for f in PARTS[i]['fasteners'] if not self.out(f) and f not in self.late])
        self.free()
