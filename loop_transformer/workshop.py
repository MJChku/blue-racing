"""Putting the car right: repair on the bench, and whole jobs planned as the same steps an owner takes in the garage."""
from parts.tables import *
from internals import RIDES,rider,FITTED
from damage import EXPOSED,CARBON,kind_of
REPAIRABLE=.6                            # damage above this share cannot be put right, only replaced
IN_PLACE={'tub','subframe_front','subframe_rear'}      # repaired on the car: everything else hangs on them
STEEL={'subframe_front','subframe_rear','wing_post','rim','exhaust','crash_front','crash_rear','rack'}|{'pickup_'+l for l in geo.LINK}
# Seconds for one person with everything at hand (estimates from pit and workshop practice).
TIME=dict(gun=2.5,hand=9.,torque=4.,screw=6.,adjust=20.,map=4.,fill=30.)
def lift(i):
    """Time to take a part off or put it on: a reach plus its weight."""
    return min(240.,4.+.8*max(v['mass'] for v in PARTS[i]['variants']))
def area(i):
    """The place around the car where someone works on this part; two people do not get in each other's way in different ones."""
    c=i.rsplit('.',1)[-1];return c if c in CORNERS else PARTS[i]['group']
def undoing(s):
    """The tool that takes a screw out: a gun where it fits, otherwise the longest lever."""
    fits=[t for t in TOOLS.values() if s['head'] in t['heads'] and s['size'] in t['sizes']]
    gun=[t for t in fits if t['id']=='gun' and t['maxTorque']>=s['torque']*1.3];return gun[0]['id'] if gun else max(fits,key=lambda t:t['maxTorque'])['id']
def wrench(s):return next(t['id'] for t in TOOLS.values() if t['reads'] and s['head'] in t['heads'] and s['size'] in t['sizes'] and t['maxTorque']>=s['torque'])
UNDO,WRENCH={i:undoing(s) for i,s in SCREWS.items()},{i:wrench(s) for i,s in SCREWS.items()}

STAGES=(.4,.7,1.,1.,1.,1.)                 # shares of the torque in each round on a cylinder head
def rounds(ids):
    """Head bolts from the middle outwards."""
    z=[SCREWS[f]['pos'][2] for f in ids];m=(min(z)+max(z))/2;return [f for _,_,f in sorted((round(abs(SCREWS[f]['pos'][2]-m),3),k,f) for k,f in enumerate(ids))]
class Workshop:
    def do_repair(self,op):
        """Straighten metal or patch a laminate. The part must be off, except the frames that carry everything. It stays weaker than new."""
        i=op.get('id');h=self.harm.get(i)
        if i not in PARTS:raise ValueError('No such part')
        n=PARTS[i]['name']
        if not h or h['kind'] not in('bent','cracked'):raise ValueError(f'{n} cannot be repaired. Fit a new one' if h and h['kind']!='repaired' else f'{n} needs no repair')
        k=kind_of(i);tube=k in geo.LINK
        if h['amount']>REPAIRABLE:raise ValueError(f'{n} is too badly damaged. Fit a new one')
        if tube and self.variant[i]=='titanium':raise ValueError('Titanium tube tears when it is straightened cold. Fit a new one')
        if k=='rim' and self.variant[i] not in('forged','wide'):raise ValueError('A cast rim cracks when it is straightened. Fit a new one')
        if not(tube or k in STEEL or k in CARBON):raise ValueError(f'{n} cannot be repaired. Fit a new one')
        if k.startswith('crash_') and self.variant[i]=='carbon':raise ValueError('A carbon crash structure crumbles when it is hit. Fit a new one')
        if self.on[i] and i not in IN_PLACE:raise ValueError(f'Take off {n.lower()} first')
        # Cold straightening and patches leave a little of the error and cost strength each time.
        left=dict(kind='repaired',amount=round(.1*h['amount'],4),weak=round(h.get('weak',1.)*(1-.25*h['amount']),4))
        for x in('length','dent','camber','toe'):
            if x in h:left[x]=round(.05*h[x],6)
        if 'shift' in h:left['shift']={q:[round(.05*x,6) for x in v] for q,v in h['shift'].items()}
        self.harm[i]=left;self.smooth([i]);return self.changed(parts=[i],message=f'{n} is straight again' if h['kind']=='bent' else f'{n} is patched')
    def sound(self,f):
        v=self.screws[f];return v[3]>.98 and v[1]<=1.02*CLAMP[f] and self.tired.get(f,0.)<TIRED
    def fasten(self,f,do):
        """Bring one screw to its torque, with a new one when it is broken, lost, stretched or fatigued."""
        v=self.screws[f];s=SCREWS[f]
        if v==RIGHT[f] and self.sound(f):return False
        if not self.sound(f):
            if v[0]>0 and v[3]>0:do(dict(op='turn',id=f,tool=UNDO[f],turns=-100))
            if v[3]<=.98 or self.tired.get(f,0.)>=TIRED:do(dict(op='fit',id=f))
        do(dict(op='torque',id=f,tool=WRENCH[f],target=s['torque']));return True
    def fasten_all(self,ids,do):
        """Bring the screws of one part to their torque. A cylinder head goes down in rounds from the middle outwards, until no bolt gives any more."""
        if not ids or kind_of(SCREWS[ids[0]]['part'])!='head_bolts':return [f for f in ids if self.fasten(f,do)]
        out=[f for f in ids if self.screws[f]!=RIGHT[f] or not self.sound(f)]
        if not out:return out
        row=rounds(ids)
        for f in out:
            if not self.sound(f):
                if self.screws[f][0]>0 and self.screws[f][3]>0:do(dict(op='turn',id=f,tool=UNDO[f],turns=-100))
                if self.screws[f][3]<=.98 or self.tired.get(f,0.)>=TIRED:do(dict(op='fit',id=f))
        for part in STAGES:
            for f in row:
                want=round(part*SCREWS[f]['torque'],1) if part<1 else SCREWS[f]['torque']
                if self.screws[f][2]<want and self.screws[f]!=RIGHT[f]:do(dict(op='torque',id=f,tool=WRENCH[f],target=want))
        return out
    def do_strip(self,op):
        """Take the car apart: every screw out and every part on the floor, in the order that works. `keep` names groups or parts that stay,
        with whatever holds them. The parts keep their version, wear and damage."""
        keep=op.get('keep',[]);keep=[keep] if isinstance(keep,str) else list(keep);groups={g['id'] for g in BOOK.groups};stay=set()
        for x in keep:
            if x in PARTS:stay.add(x)
            elif x in groups:stay|={i for i,p in PARTS.items() if p['group']==x}
            else:raise ValueError('No such part')
        todo=list(stay)
        while todo:
            for n in PARTS[todo.pop()]['needs']:
                if n not in stay:stay.add(n);todo.append(n)
        old=self.snapshot();ops=[]
        def do(x):getattr(self,'do_'+x['op'])(x);ops.append(x)
        for i in reversed(BOOK.order):
            if not self.on[i] or i in stay:continue
            for f in PARTS[i]['fasteners']:
                if self.screws[f][0]>0 and self.screws[f][3]>0:do(dict(op='turn',id=f,tool=UNDO[f],turns=-100))
            do(dict(op='remove',id=i))
        n=sum(o['op']=='remove' for o in ops);out=self.since(old);out['message']=f"{n} part{'' if n==1 else 's'} taken off"
        if op.get('record'):out['ops']=ops
        return out
    def do_service(self,op):
        """The workshop does the whole job in real steps. scope is 'all', a group, a part or a list of these.

        It fits what is missing, renews what is damaged or worn beyond `limit` (.05), sees to every screw, and fits `variants` {part: version}
        and sets `adjusters` {id: value} when asked. Returns work [{part, text, seconds}], the seconds the job takes with `crew` people
        (4), and with record=true the operations themselves. With wheels=true a rim and its tyre are changed as one."""
        scope=op.get('scope','all');limit=float(op.get('limit',.05));variants=dict(op.get('variants') or {});settings=dict(op.get('adjusters') or {});crew=int(clip(int(op.get('crew',4)),1,20))
        groups={g['id'] for g in BOOK.groups};ids=[]
        for x in scope if isinstance(scope,list) else [scope]:
            if x=='all':ids+=PARTS
            elif x in PARTS:ids.append(x)
            elif x in groups:ids+=[i for i,p in PARTS.items() if p['group']==x]
            else:raise ValueError('No such part')
        for i,x in variants.items():
            if (i,x) not in VARIANT:raise ValueError('No such version of this part')
        for i in settings:
            if i not in ADJUST:raise ValueError('No such adjuster')
        chosen=set(ids)|set(variants)
        fix=[i for i in IN_PLACE if i in chosen and self.on[i] and self.harm.get(i,{}).get('kind') in('bent','cracked') and self.hurt(i)<=REPAIRABLE]
        new={i for i in chosen if self.on[i] and i not in fix and (self.worn[i]>limit or self.harm.get(i,{}).get('kind','repaired')!='repaired' or variants.get(i,self.variant[i])!=self.variant[i])}
        absent={i for i in chosen if not self.on[i] and i not in self.kit}
        absent|={i for i in chosen if i in self.kit and rider(i) in absent}|{n for i in chosen if i in absent for n in RIDES.get(i,()) if n in self.kit}
        # What a drive has moved goes back: the length of a link, a cam's timing, the fluids that ran out.
        settings={**{a:x for a,x in self.strayed.items() if ADJUST[a]['part'] in chosen and (self.on[ADJUST[a]['part']] or ADJUST[a]['part'] in absent)},**settings}
        lone={i for i in chosen if i in self.kit and i not in absent and variants.get(i,self.variant[i])!=self.variant[i]};absent|=lone
        for i in list(lone):del self.kit[i]
        for i in chosen:
            if i in self.kit and i not in absent and rider(i) not in absent:raise ValueError(f"Fit {PARTS[rider(i)]['name'].lower()} first")
        for i in absent:
            for n in PARTS[i]['needs']:
                if not self.on[n] and n not in absent:raise ValueError(f"Fit {PARTS[n]['name'].lower()} first")
        # Whatever stands on a part has to come off before it.
        moved=[ADJUST[a]['part'] for a,x in settings.items() if ADJUST[a].get('bare') and self.on[ADJUST[a]['part']] and abs(self.set[a]-x)>1e-9]
        off=set();todo=[*new,*absent,*moved]
        while todo:
            i=todo.pop()
            for u in USERS.get(i,[]):
                # What is mounted on a part comes off with it, unless that part is changed for a new one.
                if self.on[u] and u not in off and not (rider(u)==i and i not in new and i not in moved):off.add(u);todo.append(u)
        off|=new;old=self.snapshot();log={};ops=[]
        def do(x,seconds=None):
            self.cache=None;getattr(self,'do_'+x['op'])(x);ops.append(x);i=x['id'];f=SCREWS.get(i) if x['op']!='adjust' else None
            if seconds is None:seconds=(TIME['gun' if UNDO[i]=='gun' else 'hand'] if x['op']=='turn' else TIME[x['op'].replace('fit','screw')]) if f else lift(i)
            p=f['part'] if f else ADJUST[i]['part'] if x['op']=='adjust' else i;log[p]=log.get(p,0.)+seconds
        for i in fix:do(dict(op='repair',id=i),5400.)
        new|={ADJUST[a]['part'] for a,x in settings.items() if ADJUST[a].get('oneway') and self.on[ADJUST[a]['part']] and x<self.set[a]-1e-9}
        for i in reversed(BOOK.order):
            if i in off:
                for f in PARTS[i]['fasteners']:
                    if self.screws[f][0]>0 and self.screws[f][3]>0:do(dict(op='turn',id=f,tool=UNDO[f],turns=-100))
                do(dict(op='remove',id=i))
                # A wheel comes off the car before its tyre is changed; the new tyre is ready on a rim.
                if kind_of(i)=='tyre':log[i]+=14.
        screws={}
        for i in BOOK.order:
            if i in off or i in absent:
                fresh=i in new or i in absent;x=dict(op='fit',id=i)
                if fresh:x.update(variant=variants.get(i,self.variant[i]),new=True)
                do(x)
            if i in off or i in absent or i in moved:
                # Graded parts and settings on the bench: now, before the next part covers them.
                for a,y in {**(self.matched(i) if i in off or i in absent else {}),**{a:settings[a] for a in FITTED.get(i,()) if a in settings}}.items():
                    if abs(self.set[a]-y)>1e-9:do(dict(op='adjust',id=a,value=y),TIME['adjust'])
            if i in off or i in absent or i in chosen and self.on[i]:
                screws[i]=self.fasten_all(PARTS[i]['fasteners'],do)
        for i,x in settings.items():
            a=ADJUST[i];lock=a['lock']
            if not self.on[a['part']]:raise ValueError(f"Fit {PARTS[a['part']]['name'].lower()} first")
            if abs(self.set[i]-x)<1e-9 or a.get('bare'):continue
            if lock and not self.free(lock):do(dict(op='turn',id=lock,tool=UNDO[lock],turns=-(self.screws[lock][0]-SCREWS[lock]['turns']+.05)))
            do(dict(op='adjust',id=i,value=x),TIME.get(a['kind'],TIME['adjust']))
            if lock:self.fasten(lock,do)
        self.smooth(chosen)
        if op.get('wheels'):         # the pit crew brings complete wheels, so a new rim comes with the tyre in the same time
            for c in CORNERS:
                if 'rim.'+c in new and 'tyre.'+c in off:log['rim.'+c]=0.
        places={}
        for p,x in log.items():places[area(p)]=places.get(area(p),0.)+x
        def text(i):
            n=PARTS[i]['name'];k=len(screws.get(i,()))
            if i in fix:return f'{n}: repaired'
            if i in absent or i in new:return f'{n}: new part fitted'
            if i in off:return f'{n}: taken off and refitted'
            if k:return f"{n}: {k} screw{'s' if k>1 else ''} tightened to the specified torque"
            return f'{n}: adjusted'
        out=self.since(old);out.update(work=[dict(part=i,text=text(i),seconds=round(x,1)) for i,x in log.items()],seconds=round(max([sum(places.values())/crew]+list(places.values())),1) if places else 0.)
        if op.get('record'):out['ops']=ops
        return out
