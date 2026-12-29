"""The car as an assembly of parts and screws, and what that assembly has become physically. See engine/DESIGN.md.

Nothing here stores a performance number. `spec` works the car out from the parts that are fitted, their data, and how the adjusters and screws stand.
"""
import copy
import math
import engine
import functools
import numpy as np
from parts import BOOK,threads
from parts.tables import *
from parts import geometry as geo
from parts.materials import MATERIALS,CONDUCTIVITY,coil_rate,torsion_rate,blade_rate,shear
from damage import Damage,FLANGE,MOST_DENTS,BREAK_ANGLE,kind_of,section
import engine, masses, statics, paint
from parts import shells,air
from workshop import Workshop
from internals import Internals,RIDES,rider,BASE_RPM
import internals
from slack import HALF,Slack,spread_of,SPOT,SOUND,RATE,GASKET
from wear import Wear,LIMPS,INTERVAL
from parts.internals import VALVES

# How fast the friction of a tyre falls with its load, as a power. Published: .16 for a fitted 205/60 R 15 (pDy1 1.028, pDy2 -.168),
# .18 for the example in Milliken, Race Car Vehicle Dynamics (1.10 at 4 kN, .97 at 8 kN).
LOAD_SENS=.16
SHAFTS=[f'shaft.{i}' for i in range(4)];GEARS=[f'gear.{g}' for g in range(1,8)]
CLUSTERS={j:[(ids,SCREWS[ids[0]]['part']==SCREWS[ids[0]]['onto'] and SCREWS[ids[0]]['head']=='nut') for ids in c.values()] for j,c in JOINED.items()}      # rows of equal screws, and whether they are lock nuts
HELD=.02                                 # share of its clamp with which a seal holds the weight of the fluid over it
GAS=.09                                  # share of its clamp below which the firing pressure lifts a plug or an injector off its seat, see slack.py
def short(v):return [round(v[0],4),round(v[1],1),round(v[2],2),round(v[3],4)]

# Kinds of parts that came after the first saves. Add a new kind here, or a car in pieces from an older save gets it hanging in the air.
TERMINALS=[i for i,s in SCREWS.items() if s['part']=='battery' and 'terminal' in s['name']]      # the two poles of the battery
STARTS,CHARGES=(next(i for i,s in SCREWS.items() if s['name']==n) for n in ('Starter cable nut','Charge cable nut'))
LATER=set('''arch battery_cover cam_cap_exhaust cam_cap_intake cam_cover_gasket chain_guide chain_tensioner core_plug crank_seal drain_washer engine_oil_type fin floor_hatch head_bolts
    head_dowel header_gasket intake_gasket keeper main_shell oil_jet oil_pickup oil_plug paddle pin_clip retainer ring_oil ring_second ring_top rod_cap rod_shell
    shim spring_seat sump_gasket tappet thrust_washer timing_cover_gasket valve valve_seal valve_seat valve_spring water_pump_gasket wrist_pin'''.split())
class Assembly(Wear,Damage,Workshop,Internals,Slack):
    def __init__(self,saved=None,seed=0):
        self.on=dict.fromkeys(PARTS,True)
        self.variant={i:p['default'] for i,p in PARTS.items()}
        self.worn=dict.fromkeys(PARTS,0.)
        self.screws={i:list(v) for i,v in RIGHT.items()}
        self.set={i:a['default'] for i,a in ADJUST.items()}
        self.tread_marks={}                      # fitted tyre -> local losses around its circumference
        self.tired={}                            # screw -> share of its fatigue life used, 1 when it breaks
        self.harm={}                             # part -> its damage, see damage.py
        self.dents,self.mended=[],{}             # what hits left on the shape, and for renewed parts how many of them came before
        self.paint={}                            # what differs from the paint of delivery, see paint.py
        self.reshaped=False
        self.kit={}                              # part that is off the car -> the part it is still mounted on
        self.film,self.film_args,self.kept_masses,self.same_film=None,None,None,False       # the oil films solved last and for what, see Wear.spec_aged()
        self.bedded,self.drifted,self.late,self.poses={},[],{},{};self.struck,self.struck_before,self.knocks={},{},{}      # screw -> metres that its faces have flattened and the share of it that is done; drift of threads and cams, and parts out of their place, on the road
        self.marks={}                            # screw -> what else is not as delivered: lock, friction, lean, thread, load that its gasket has borne (Slack.screw_marks)
        self.serial,self.seed,self.ran={},seed,0.   # part -> how many have been fitted since delivery; draws their sizes, see internals.py; s of hard driving since the last damage()
        self.loads={}                            # joint -> what note() has seen since the last damage()
        self.strayed={}                          # adjuster that a drive has moved, or a fluid that ran out -> what it was set to
        self.told=set()                          # rows of screws whose loss has been reported
        self.start_wear()
        if saved:self.load(saved)
        self.cache=self.watched=None
    # ---------- saving ----------
    def save(self):
        out={'parts':{},'screws':{},'adjusters':{}}
        for i,p in PARTS.items():
            d={}
            if not self.on[i]:d['on']=False
            elif not all(self.on[n] for n in p['needs']):d['on']=True     # held on after what it stands on was torn off: said openly, or `load` could take it for a part that the save does not know
            if i in self.kit:d['kit']=self.kit[i]==rider(i) or self.kit[i]
            if self.serial.get(i):d['serial']=self.serial[i]
            if self.variant[i]!=p['default']:d['variant']=self.variant[i]
            if self.worn[i]:d['wear']=self.worn[i]
            if i in self.tread_marks:d['flat_marks']=self.tread_marks[i][:]
            if i in self.harm:d['damage']=self.harm[i]
            if d:out['parts'][i]=d
        out['screws']={i:list(v) for i,v in self.screws.items() if v!=RIGHT[i]}
        out['adjusters']={i:v for i,v in self.set.items() if v!=ADJUST[i]['default']}
        tired={i:v for i,v in self.tired.items() if v>1e-5}
        if tired:out['fatigue']=tired
        if self.strayed:out['strayed']=dict(self.strayed)
        bedded={i:[round(b,9),round(d,4)] for i,(b,d) in self.bedded.items() if b or d<1}
        if bedded:out['bedded']=bedded
        if self.marks:out['marks']={i:[round(x,6) for x in m] for i,m in self.marks.items()}
        if self.dents:out['dents']=self.shape()
        if self.serial:out['seed']=self.seed
        if self.paint:out['paint']=dict(self.paint)
        self.save_wear(out)
        return out
    def load(self,d):
        """Entries for parts that no longer exist are skipped, so an old save still opens."""
        old=d.get('parts',{})
        for s in 'lr':
            # Springs were one part per head once.
            v=old.get('valve_springs.'+s,{});k=v.get('variant')
            for i in RIDES['head.'+s]:
                if i.startswith('valve_spring.') and k in ('race','light'):self.variant[i]=k
        self.seed=int(d.get('seed',self.seed))
        for i,v in old.items():
            if i not in PARTS:continue
            self.on[i]=bool(v.get('on',True));self.worn[i]=clip(float(v.get('wear',0)),0.,1.)
            if (i,v.get('variant'))in VARIANT:self.variant[i]=v['variant']
            marks=v.get('flat_marks')
            if i.startswith('tyre.') and isinstance(marks,list) and len(marks)==48:
                tread=VARIANT[i,self.variant[i]]['data'].get('tread',.005)
                if (all(type(x) in (float,int) and abs(x)<=math.pi for x in marks[::2])
                        and all(type(x) in (float,int) and 0<=x<=tread for x in marks[1::2])):
                    self.tread_marks[i]=marks[:]
            h=self.clean(i,v.get('damage'))
            if h:self.harm[i]=h
            k=rider(i) if v.get('kit') is True else v.get('kit')
            if k in PARTS and not self.on[i]:self.kit[i]=k
            if isinstance(v.get('serial'),int) and v['serial']>0:self.serial[i]=v['serial']
        # A save from before a part existed says nothing about it. It is there when all it stands on is there.
        for i in BOOK.order:
            if self.on[i] and i not in old and i.split('.')[0] in LATER and not all(self.on[n] for n in PARTS[i]['needs']):
                self.on[i]=False
                if rider(i) and not self.on[rider(i)]:self.kit[i]=rider(i)
        for i,v in d.get('screws',{}).items():
            if i in SCREWS and len(v)==4 and all(math.isfinite(float(x)) for x in v):self.screws[i]=[float(x) for x in v]
        self.paint=paint.clean(d.get('paint'));self.load_wear(d)
        shape=d.get('dents') or {}
        self.dents=[[float(x) for x in v] for v in shape.get('list',[])[:MOST_DENTS] if len(v)==8 and all(math.isfinite(float(x)) and abs(float(x))<3 for x in v)]
        self.mended={i:int(clip(int(n),0,len(self.dents))) for i,n in shape.get('mended',{}).items() if i in PARTS}
        self.tired={i:clip(float(v),0.,1.) for i,v in d.get('fatigue',{}).items() if i in SCREWS and math.isfinite(float(v))}
        self.marks={i:tuple(clip(float(x),0.,h) for x,h in zip(m,(1.,5.,1.,1.,1e6))) for i,m in d.get('marks',{}).items() if i in SCREWS and len(m)==5 and all(math.isfinite(float(x)) for x in m)}
        self.bedded={i:(clip(float(b),0.,1e-3),clip(float(q),0.,1.)) for i,(b,q) in d.get('bedded',{}).items() if i in SCREWS}
        for key,to in (('adjusters',self.set),('strayed',self.strayed)):
            for i,v in d.get(key,{}).items():
                if i in ADJUST and math.isfinite(float(v)):to[i]=clip(float(v),ADJUST[i]['min'],ADJUST[i]['max'])
    def stray(self,i,value):
        """A drive moves adjuster i. The next service puts it back."""
        self.strayed.setdefault(i,self.set[i]);self.set[i]=value
    def part(self,i):
        out=dict(on=self.on[i],variant=self.variant[i],wear=round(self.worn[i],4))
        if i in self.kit:out['kit']=True
        if i in self.harm:out['damage']=dict(self.harm[i],text=self.fault(i))
        return out
    def snapshot(self):return dict(on=dict(self.on),variant=dict(self.variant),worn=dict(self.worn),harm={i:dict(h) for i,h in self.harm.items()},screws={i:tuple(v) for i,v in self.screws.items()},set=dict(self.set),tired=dict(self.tired))
    def since(self,old):
        """Everything that differs from a snapshot, as an answer to the garage."""
        return self.changed([i for i in PARTS if self.harm.get(i)!=old['harm'].get(i) or any(getattr(self,k)[i]!=old[k][i] for k in('on','variant','worn'))],
                            [i for i,v in self.screws.items() if tuple(v)!=old['screws'][i] or self.tired.get(i)!=old['tired'].get(i)],[i for i,v in self.set.items() if v!=old['set'][i]])
    def state(self):
        return dict(parts={i:self.part(i) for i in PARTS},screws={i:short(v) for i,v in self.screws.items()},adjusters=dict(self.set),fatigue={i:round(v,4) for i,v in self.tired.items() if v>1e-3},dents=self.shape(),paint=self.coat(),log=self.record())
    def coat(self):return {k:self.paint.get(k) for k in paint.KEYS}
    # ---------- workshop ----------
    def act(self,op):
        kind=op.get('op');f=getattr(self,'do_'+str(kind),None)
        if not f:raise ValueError('Unknown workshop operation')
        self.cache=self.watched=None;self.running_=False
        out=f(op);self.note(op,out);return out
    def changed(self,parts=(),screws=(),adjusters=(),**k):
        shape=dict(dents=self.shape()) if self.reshaped else {};self.reshaped=False
        tired={i:round(self.tired.get(i,0.),4) for i in screws if self.tired.get(i,0.)>1e-3 or k.get('message')=='New screw'}
        return dict(changed=dict(parts={i:self.part(i) for i in parts},screws={i:short(self.screws[i]) for i in screws},adjusters={i:self.set[i] for i in adjusters},**(dict(fatigue=tired) if tired else {}),**shape),**k)
    def screw(self,op):
        s=SCREWS.get(op.get('id'));t=TOOLS.get(op.get('tool'))
        if not s:raise ValueError('No such screw')
        if not t:raise ValueError('Choose a tool')
        if not self.on[s['part']]:raise ValueError(PARTS[s['part']]['name']+' is not fitted')
        if s['head'] not in t['heads'] or s['size'] not in t['sizes']:
            raise ValueError(f"{t['name']} does not fit a {s['size']} mm {s['head']} head" if s['head']!='torx' else f"{t['name']} does not fit a T{s['size']} head")
        v=self.screws[s['id']]
        if v[3]<0:raise ValueError('This screw is lost. Fit a new one')
        if v[3]==0:raise ValueError('This screw is broken. Fit a new one')
        return s,t,v
    def run(self,s,v,turns):
        """Turn screw s and store the result."""
        i=s['id'];f=float(spread_of(self.seed)[SPOT[i]]);n,clamp,good,_,bed,done,*marks=engine.screw_turn(self.screw_row(i),turns);clamp/=f
        if clamp<=0:self.bedded[i]=(0.,0.)           # the faces are apart: when they meet again they flatten each other anew
        v[:]=[n,clamp,s['nut']*s['diameter']*1e-3*clamp,good];self.screw_marks(i,marks,f)
        return v
    def borne(self,i):return max(self.screws[i][1],self.marks.get(i,SOUND)[4])      # N, the most that the gasket under screw i has carried
    def settle(self,s,was):
        """The screws beside s on a soft gasket give way when it presses harder than the `was` N that the gasket has borne there. Returns those that did."""
        if kind_of(s['part']) not in GASKET:return []
        out=[];row=self.screw_row(s['id'])
        for i in PARTS[s['part']]['fasteners']:
            v=self.screws[i]
            if i==s['id'] or v[1]<=0:continue
            lost=engine.screw_gives(row,self.screw_row(i),was*float(spread_of(self.seed)[SPOT[s['id']]]))
            if lost>0:b,d=self.bedded.get(i,(0.,1.));self.bedded[i]=(b+lost/self.screw_row(i)[RATE],d);self.run(SCREWS[i],v,0.);out.append(i)
        return out
    def do_turn(self,op):
        s,t,v=self.screw(op);turns=float(op.get('turns',0));was=self.borne(s['id'])
        if not math.isfinite(turns) or abs(turns)>200:raise ValueError('Invalid number of turns')
        k=s['nut']*s['diameter']*1e-3;message=None
        if turns>0:
            # The tool stalls at its own limit.
            most=t['maxTorque']/k;stop=self.position(s['id'],most)
            if most<s['ultimate'] and v[0]+turns>stop:
                turns=max(0.,stop-v[0]);message='The tool cannot turn it further'
        elif v[1]>0:
            free=threads.torque_constants(s['diameter'],s['pitch'])[1]*v[1]
            if free>t['maxTorque']:raise ValueError(f"It takes {free:.0f} N·m to loosen this. Use a stronger tool")
        self.run(s,v,turns);others=self.settle(s,was)
        if v[3]==0:message='The screw broke'
        elif v[3]<1 and turns>0 and v[1]>0:message='The screw has stretched'
        elif v[0]==0:message='The screw is out'
        out=self.changed(screws=[s['id'],*others])
        if t['reads']:out['torque']=round(v[2],1)
        if message:out['message']=message
        return out
    def do_torque(self,op):
        s,t,v=self.screw(op);target=float(op.get('target',s['torque']));was=self.borne(s['id'])
        if not t['reads']:raise ValueError('Use a torque wrench')
        if not 0<target<=t['maxTorque']:raise ValueError(f"This wrench measures up to {t['maxTorque']} N·m")
        if v[2]>=target:return self.changed(screws=[s['id']],torque=round(v[2],1),click=True)
        want=clamp_at(s,target)
        # Run the screw down, then pull until the wrench clicks or the screw gives up. An elastic screw gets there in one go; one that
        # yields needs more turns than that, in small steps.
        least=1e-4
        while v[3]>0 and v[1]<want*(1-1e-6):self.run(s,v,max(least,self.position(s['id'],want)-v[0]));least=.004
        if target==s['torque'] and v[3]==1:
            v[:]=RIGHT[s['id']];m=self.marks.get(s['id'])
            if m:self.screw_marks(s['id'],(1.,1.,*m[2:]),1.)                  # as the manual asks: thread cleaned, oiled, and locked anew
            if s['id'] in self.bedded:self.bedded[s['id']]=(0.,self.bedded[s['id']][1])      # the wrench has taken up what the faces had lost
        broke=v[3]==0;out=self.changed(screws=[s['id'],*self.settle(s,was)],torque=round(v[2],1),click=not broke and v[1]>=want*(1-1e-6))
        if broke:out['message']=f"The screw broke at about {s['ultimate']*s['nut']*s['diameter']*1e-3:.0f} N·m, before the wrench clicked"
        elif v[3]<1:out['message']='The screw has stretched'
        return out
    def stays_behind(self,n,l):
        """Part n stays where it is when those of l go: its other end is open, and screws hold it to something else."""
        own=[f for f in PARTS[n]['fasteners'] if SCREWS[f]['onto']!=n];in_=[f for f in own if SCREWS[f]['onto'] in l];tight=lambda f:self.screws[f][0]>0 and self.screws[f][3]>0
        return not any(map(tight,in_)) and any(map(tight,own)) and not all(map(tight,own))
    def do_remove(self,op):
        i=op.get('id')
        if i in SCREWS:
            v=self.screws[i]
            if v[0]>0 and v[3]>0:raise ValueError('Unscrew it first')
            v[:]=[0.,0.,0.,v[3]];return self.changed(screws=[i])
        if i not in PARTS:raise ValueError('No such part')
        if self.kit.pop(i,None):                                    # it comes off something that is off the car itself, with what sits on it
            l=[n for n in op.get('with',()) if n in self.kit];self.kit.update(dict.fromkeys(l,i));return self.changed(parts=[i,*l])
        if not self.on[i]:raise ValueError('It is already off')
        # Riders stay mounted on it and come off with it. `with`: what the hands of the mechanic took along, see engine/hands_work.cpp.
        riders=[n for n in dict.fromkeys([*RIDES.get(i,()),*op.get('with',())]) if self.on[n]]
        for p in [i,*riders]:
            for n in USERS.get(p,[]):
                if self.on[n] and n not in riders and not self.stays_behind(n,[i,*riders]):raise ValueError(f"Remove {PARTS[n]['name'].lower()} first")
        tight=[f for f in PARTS[i]['fasteners'] if SCREWS[f]['onto']!=i and self.screws[f][0]>0 and self.screws[f][3]>0]   # a screw that only goes into the part itself comes along with it
        if tight:raise ValueError(f"{len(tight)} screw{'s' if len(tight)>1 else ''} still in: {SCREWS[tight[0]]['name'].lower()}")
        for n in [i,*riders]:
            self.on[n]=False
            for f in PARTS[n]['fasteners']:
                if f in self.marks:self.screw_marks(f,(*self.marks[f][:4],0.),1.)      # the gasket comes off with it
        for n in [i,*riders]:self.put_aside(n)
        self.kit.update(dict.fromkeys(riders,i));return self.changed(parts=[i,*riders])
    def anew(self,i,variant=None):
        self.variant[i]=variant or self.variant[i];self.worn[i]=0.;self.harm.pop(i,None);self.smooth([i])
        self.tread_marks.pop(i,None);self.renew(i);self.born(i)
    def do_unpack(self,op):
        """The new part out of its box takes the place of the old one, which is off the car and bare. Small parts can go over to it on the bench."""
        i=op.get('id');new=op.get('variant')
        if i not in PARTS:raise ValueError('No such part')
        if self.on[i] or i in self.kit or i in self.kit.values():raise ValueError('The old one is still in use')
        if new is not None and (i,new) not in VARIANT:raise ValueError('No such version of this part')
        self.anew(i,new);own=[f for f in PARTS[i]['fasteners'] if SCREWS[f]['onto']==i]
        for f in own:self.screws[f]=list(RIGHT[f])
        return self.changed(parts=[i],screws=own,adjusters=[a for a in ADJUST if ADJUST[a].get('bare') and ADJUST[a]['part']==i])
    def do_fit(self,op):
        i=op.get('id');new=op.get('variant');bare=[]
        if i in SCREWS:
            if not self.on[SCREWS[i]['part']]:raise ValueError(PARTS[SCREWS[i]['part']]['name']+' is not fitted')
            if self.screws[i][0]>0 and self.screws[i][3]>0:raise ValueError('Unscrew the old one first')
            self.screws[i]=[0.,0.,0.,1.];self.tired.pop(i,None);self.marks.pop(i,None);return self.changed(screws=[i],message='New screw')
        if i not in PARTS:raise ValueError('No such part')
        if self.on[i]:raise ValueError('It is already fitted')
        if new is not None and (i,new) not in VARIANT:raise ValueError('No such version of this part')
        root=op.get('onto')                                        # a part off the car, on the bench, that this one goes on
        for n in PARTS[i]['needs']:
            if not (self.on[n] if root is None else n==root or self.kit.get(n)==root or self.on[n] and any(SCREWS[f]['onto'] in (root,*(k for k,r in self.kit.items() if r==root)) for f in PARTS[i]['fasteners'])):raise ValueError(f"Fit {PARTS[n]['name'].lower()} first")
        for n in USERS.get(i,[]):
            if self.on[n] and not self.stays_behind(n,[i,*(k for k,r in self.kit.items() if r==i)]):raise ValueError(f"Remove {PARTS[n]['name'].lower()} first")
        # The same part goes back on, worn and damaged as it is, unless a new one is asked for, another version is chosen, or the old one is lost.
        if op.get('new') or new not in(None,self.variant[i]) or self.harm.get(i,{}).get('kind')=='lost':
            self.anew(i,new)
            bare=[n for n in list(self.kit) if self.kit[n]==i and self.kit.pop(n)]           # a new one comes without them
        riders=[n for n in self.kit if self.kit[n]==i]
        if root is None:self.on.update(dict.fromkeys([i,*riders],True))
        for n in [i,*riders]:
            self.kit.pop(n,None)
            if root is None:self.taken_back(n)
            else:self.kit[n]=root
        fresh=bool(op.get('new'))
        for f in PARTS[i]['fasteners']:
            if SCREWS[f]['onto']!=i:self.screws[f]=[0.,0.,0.,self.screws[f][3] if self.screws[f][3]>0 else 1.]
            elif fresh:self.screws[f]=list(RIGHT[f])                 # what holds a new part together is as the maker left it
        return self.changed(parts=[i,*riders,*bare],screws=PARTS[i]['fasteners'],adjusters=[a for a in ADJUST if ADJUST[a].get('bare') and ADJUST[a]['part']==i])
    def do_adjust(self,op):
        a=ADJUST.get(op.get('id'));x=float(op.get('value',math.nan))
        if not a:raise ValueError('No such adjuster')
        if not math.isfinite(x):raise ValueError('Invalid value')
        if not self.on[a['part']]:raise ValueError(PARTS[a['part']]['name']+' is not fitted')
        if a.get('oneway') and x<self.set[a['id']]-1e-9:raise ValueError('Metal that is filed off does not come back. Fit a new part')
        if a['lock'] and not self.free(a['lock']):raise ValueError(f"Loosen {SCREWS[a['lock']]['name'].lower()} first")
        for n in USERS.get(a['part'],[]) if a.get('bare') else ():
            if self.on[n]:raise ValueError(f"Remove {PARTS[n]['name'].lower()} first")
        x=a['min']+round((clip(x,a['min'],a['max'])-a['min'])/a['step'])*a['step']
        self.set[a['id']]=round(clip(x,a['min'],a['max']),4);self.strayed.pop(a['id'],None)
        return self.changed(adjusters=[a['id']])
    def do_paint(self,op):
        """Paint the car. Only the entries that are given change; null goes back to the paint of delivery."""
        given={k:paint.check(k,op[k]) for k in paint.KEYS if k in op}
        if not given:raise ValueError(f'Say what to paint: {paint.listed(paint.KEYS)}')
        self.paint={k:v for k,v in {**self.paint,**given}.items() if v is not None}
        out=self.changed();out['changed']['paint']=self.coat();return out
    def do_reset(self,op):
        old=self.snapshot();self.__init__(seed=self.seed);self.reshaped=True;out=self.since(old);out['changed']['paint']=self.coat();return out
    # ---------- screws as joints ----------
    def free(self,i):
        """Is a lock nut or screw loose enough to move what it locks?"""
        v=self.screws[i];return v[1]<LOOSE*CLAMP[i] or v[3]<=0
    def holds(self,i):
        v=self.screws[i];return v[0]>0 and v[3]>0 and self.on[SCREWS[i]['part']]
    def firm(self,system,need=.3):
        """Mean tightness of a local system, 1 once each screw has a fair share of its clamp."""
        ids=SYSTEM[system];return sum(min(1.,self.screws[i][1]/(need*CLAMP[i])) if self.holds(i) else 0. for i in ids)/len(ids)
    def tight(self,system):
        """How well a fluid system at rest holds its fluid: its worst part decides, and an open drain plug empties it. The weight of the fluid hardly pulls,
        so a screw that only just touches is enough. What leaks under pressure runs out while the car drives, see slack.py."""
        if self.running_:return 1.
        groups={}
        for i in SYSTEM[system]:
            f=min(1.,self.screws[i][1]/(HELD*CLAMP[i])) if self.holds(i) else 0.
            if 'drain' in i and not f:return 0.
            groups.setdefault(SCREWS[i]['part'],[]).append(f)
        return min(sum(g)/len(g) for g in groups.values())
    def gripped(self):
        """Share of its torque that the clutch passes on. Loose flywheel bolts still drive by their shanks. A cover that backs off its screws lets
        the diaphragm spring go slack: 2.5 mm of travel (estimate) take all of its force."""
        if not any(self.holds(i) for i in PARTS['flywheel']['fasteners']):return 0.
        ids=PARTS['clutch']['fasteners'];held=[i for i in ids if self.holds(i)]
        gap=sum(max(0.,SCREWS[i]['turns']-self.screws[i][0])*SCREWS[i]['pitch'] for i in held)/max(1,len(held));return max(0.,1-gap/2.5)*bool(held)
    def by_joint(self,loads):
        if isinstance(loads,dict):return loads
        flat=np.asarray(loads,float).ravel().tolist();n=len(flat)//len(JOINTS);return {j:flat[n*k:n*k+n] for k,j in enumerate(JOINTS)}

# ---------- the physical car ----------
GLASS={'window','windscreen','rear_window'}
WING=('wing','gurney','endplate.l','endplate.r')
PORT=(.036,.09)                         # m, bore and length of an exhaust port
OCTANE=98.                               # of the fuel
COIL=30e3                                # V that a racing coil gives
INJECTOR,PUMP_FUEL=.0053,.0424           # kg/s of petrol that one standard injector, and both pumps, give at 3 bar
WATER=dict(standard=(7e-4,0.),high=(8.3e-4,0.),electric=(0.,2.2))      # kg/s for each rpm of the engine, and of a motor of its own (estimates: 250 l/min at 6000)
FAN=.45                                  # m^3/s through the radiator at rest (estimate)
# Cores: W/K of the air side at 10 kg/(m^2 s), face in m^2, W/K of the inner side at 1 kg/s. Louvred fins of 1300 m^2 in a m^3 with a fin efficiency of .9 and 230 W/(m^2 K), which
# Chang and Wang's correlation (Int. J. Heat Mass Transfer 40, 1997) gives for 1.4 mm louvres at this flow. Both intercoolers together, half of each for the air outside and half for the charge.
CORES=dict(radiator=(2930.,.198,5800.),side=(1680.,.125,3300.),oil=(710.,.044,1300.),charge=(2100.,.156,5500.));CORE_HEAT=9400.
SWEPT=8*math.pi/4*internals.BORE**2*2*internals.THROW
PAD_TEMP=(20.,200.,400.,600.,800.)
DAMPER_V=(0.,.025,.05,.10,.20,.40,.80,1.60)
WEIGHED={f'{p}.{n}':(k,n) for n in range(1,9) for p,k in (('piston','piston'),('con_rod','rod'))}      # parts whose own mass counts
# Engine and gearbox, which hang together on the four engine mounts.
@functools.lru_cache(None)
def on_engine(i):
    """Share of part i that moves with engine and gearbox: all of it when it hangs on nothing else, half when it hangs between them and the rest of the car."""
    if i in('block','gear_case'):return 1.
    held=[on_engine(n) for n in PARTS[i]['needs']]
    return held[0] if held and min(held)==max(held) else .5*(max(held)+min(held)) if held else 0.
TANK=BOOK.box['fuel_tank'][0];PAD_FACE={c:math.prod(PARTS['pad_inner.'+c]['mesh']['size'][1:]) for c in CORNERS}       # as drawn: m, m^2
class Spec:
    """Works out every field of engine/spec.def from an assembly."""
    def __init__(self,car):
        self.a=car;self.v=car.set;self.out={};self.whole=lambda i:1-car.hurt(i)       # share of a part that damage has left
    def fitted(self,i):return self.a.on[i]
    def data(self,i,k,off=None):
        """Property k of the version of part i that is fitted, or `off` when the part is missing or this version has no such property."""
        if off is not None and not self.a.on[i]:return off
        d=VARIANT[i,self.a.variant[i]]['data'];x=d[k] if off is None else d.get(k,off);return self.a.faded(i,k,x) if self.a.worn[i] else x
    def mass(self,i):
        if not self.a.on[i]:return 0.
        if i in WEIGHED:return self.a.grams(*WEIGHED[i])*1e-3
        m=VARIANT[i,self.a.variant[i]]['mass']+paint.extra(i,self.a.paint)
        return m*self.size(i[5:]) if i.startswith('tyre.') else m      # a wider tyre of the same make has that much more tread and belt
    def size(self,c):
        """Width of the tyre on corner c over that of the standard one: tyres come in the size that the rim takes."""
        w=shells.STANDARD_TYRE[c[0]];return self.data('rim.'+c,'tyre',w)/w
    def build(self):
        self.masses()
        with self.a.without_dead():
            for f in (self.suspension,self.tyres,self.aero,self.engine,self.drivetrain,self.brakes,self.electronics):f()
        rows=self.a.seals();self.out.update(seal_n=[float(len(rows))],seals=sum(rows,[])+[0.]*(168-7*len(rows)))
        return self.out
    def fluids(self):
        a,v=self.a,self.v
        self.oil=.87*a.oil_litres();self.water=v['coolant']*1.05*a.tight('water')*a.sealed('water')*max(0.,1-3*max(map(a.hurt,('radiator','side_radiator.l','side_radiator.r')))) if all(a.on[i] for i in ('radiator','side_radiator.l','side_radiator.r')) else 0.
        self.gear_oil=v['gear_oil']*.88*a.tight('gear_oil')*max(0.,1-3*a.hurt('gear_case')) if a.on['gear_case'] else 0.       # a cracked case leaks
    def masses(self):
        self.fluids();a,v,o=self.a,self.v,self.out;rows=[]
        if a.same_film and a.kept_masses:o.update(a.kept_masses);return            # the engine takes new masses at a stop, not while the car drives
        for i,p in PARTS.items():
            if not a.on[i]:continue
            b=p['body'].split('.');b='chassis' if b[0] in ('chassis','coil') else p['body'];where=(0,0,0)
            if b.startswith('link'):continue                 # the engine hangs half a link on each of its ends
            if i=='battery':where=(0,0,v['battery_place']*1e-3)
            elif i=='driver_seat':where=(0,0,v['seat_slide']*1e-3)
            elif i in WING or i.startswith('wing_post'):where=[x-y for x,y in zip(self.place(i),BOOK.box[i][1])]
            # With all its screws out a part lies loose, and has slid back and down a little (the distance is an estimate).
            if b=='chassis' and MOUNTS[i] and not any(map(a.holds,MOUNTS[i])):where=[x-y for x,y in zip(where,(0,.02,.04))]
            row=(self.mass(i),masses.spread(i,a.variant[i]),where);rows.append((b,*row))
            if on_engine(i):rows.append(('motor',row[0]*on_engine(i),*row[1:]))
        wet=dict(oil=self.oil,water=self.water,gear_oil=self.gear_oil,brake_fluid=(v['brake_fluid_front']+v['brake_fluid_rear'])*1.05e-3)
        rows+=[('chassis',m*share,masses.fluid(n),(0,0,0)) for f,m in wet.items() for n,share in masses.FLUIDS[f].items()]
        rows+=[('motor',m*share*on_engine(n),masses.fluid(n),(0,0,0)) for f,m in wet.items() for n,share in masses.FLUIDS[f].items()]
        rows+=[(f'wheel.{k}',v['balance.'+c]*1e-3,masses.spread('rim.'+c,a.variant['rim.'+c]),(0,0,0)) for k,c in enumerate(CORNERS) if a.on['rim.'+c]]
        body=masses.weigh(rows);o['mass'],o['com'],o['inertia']=[body['chassis'][0]],*body['chassis'][1:]
        seat=[x+y for x,y in zip(PARTS['driver_seat']['pos'],(0,0,v['seat_slide']*1e-3))];m,c,I=masses.driver(80.);o.update(driver_mass=[m],driver_pos=[x+y for x,y in zip(c,seat)],driver_inertia=I)
        litres=min(v['fuel'],self.data('fuel_tank','size',0.));w,h,d=TANK;x,y,z=BOOK.box['fuel_tank'][1];o.update(fuel=[litres*.745],tank_pos=[x,y-h/2,z],tank_size=[w,h,d])
        o['hull']=[-geo.HALF_BODY,geo.FLOOR,geo.TAIL+.30*a.hurt('crash_rear'),geo.HALF_BODY,geo.ROOF,geo.NOSE-.30*a.hurt('crash_front')]      # a folded crash box leaves the car shorter
        o['torsion']=[self.data('tub','torsion',1e5)*(1-.7*a.hurt('tub'))*(1-.25*a.hurt('subframe_front')-.25*a.hurt('subframe_rear')-.15*a.hurt('roof'))*(.5+.25*a.joint('subframe.0')[0]+.25*a.joint('subframe.1')[0])]
        for i,(x,s) in enumerate(((0,'r'),(3,'l'))):o['hull'][x]+=(2*i-1)*max(self.data('arch.'+a+s,'wide',0.) for a in 'fr')
        h=o['hull'];o['outline']=[c for x,z in geo.OUTLINE for c in (x*min(h[3],-h[0])/geo.HALF_BODY,z*(h[5]/geo.NOSE if z>0 else h[2]/geo.TAIL))]
        for n in ('upright_mass','wheel_mass','wheel_spin_inertia','wheel_diam_inertia','upright_com','upright_inertia','link_mass'):o[n]=[]
        for k,c in enumerate(CORNERS):
            m,at,I=body[f'upright.{k}']
            if not m:m,at,I=1.,[(geo.HALF_TRACK[k//2]-.08)*(1-2*(k%2)),geo.WHEEL_Y,geo.AXLE*(1 if k<2 else -1)],[.0083,.0017,.0083]       # the engine needs something there
            o['upright_mass'].append(m);o['upright_com']+=at;o['upright_inertia']+=I[:3];o['link_mass']+=[max(.05,self.mass(f'{l}.{c}')) for l in geo.LINK]
            m,_,I=body[f'wheel.{k}'];o['wheel_mass'].append(max(m,.5));o['wheel_spin_inertia'].append(max(I[0],.005));o['wheel_diam_inertia'].append(max((I[1]+I[2])/2,.005))
        m,at,I=body['motor'];o['engine_mass'],o['engine_pos'],o['engine_inertia']=[m or 1.],at if m else [0,.3,-1],I
        a.kept_masses=dict(o)
    def suspension(self):
        a,v,o=self.a,self.v,self.out;names=['link_in','link_out','link_len','wheel_pos','wheel_camber','wheel_toe','wheel_offset','coil_top','coil_bottom','coil_bottom_link','spring_rate','spring_rise','spring_free','spring_seat','coil_min','coil_max','stop_gap','stop_rate','damper_bump','damper_rebound','damper_gas']
        for n in names:o[n]=[]
        o['damper_v']=list(DAMPER_V);o['link_tube'],o['link_set']=[],[]
        for k,c in enumerate(CORNERS):
            inner,outer,w,top,bottom,f=geo.corner(k);s=1-2*(k%2);design=[math.dist(x,y) for x,y in zip(inner,outer)]
            out=(v['shim_upper_in.'+c]-4)*1e-3
            for i in (2,3):inner[i][0]+=s*out
            inner[2][1]+=v['shim_upper_front_height.'+c]*1e-3;inner[3][1]+=v['shim_upper_rear_height.'+c]*1e-3
            for i in (0,1):inner[i][1]+=v['shim_lower_height.'+c]*1e-3
            inner[4][1]+=v['shim_tie_height.'+c]*1e-3;outer[4][1]+=v['spacer_tie_outer.'+c]*1e-3
            frame='subframe_front' if k<2 else 'subframe_rear'
            for i,l in enumerate(geo.LINK):inner[i]=[x+y+z for x,y,z in zip(inner[i],a.moved(f'pickup_{l}.{c}',k),a.moved(frame,k))]
            top=[x+y for x,y in zip(top,a.moved(frame,k))]
            o['link_in']+=sum(inner,[]);o['link_out']+=sum(outer,[])
            # Rod ends: M14x1.25 left and right hand, so each turn moves both.
            lengths=[design[i]+v[f'length_{l}.{c}']*2*1.25e-3 for i,l in enumerate(geo.LINK)];o['link_len']+=lengths
            for i,l in enumerate(geo.LINK):
                p=f'{l}.{c}';h=a.harm.get(p,{}) if a.on[p] else {};o['link_tube']+=section(i,a.variant[p],h.get('weak',1.))
                # What a bend took off the length. One that tore at its kink must read as torn in the engine too.
                torn=lengths[i]*(1-math.cos(BREAK_ANGLE));short=abs(h.get('length',0.));o['link_set'].append(torn*(1+1e-9) if h.get('kind')=='broken' and short>.9*torn else min(short,.999*torn))
            o['wheel_pos']+=w;bend=a.harm.get('upright.'+c,{});o['wheel_camber'].append(math.radians(bend.get('camber',0.)));o['wheel_toe'].append(math.radians(bend.get('toe',0.)));o['wheel_offset'].append(v['spacer.'+c]*1e-3)
            o['coil_top']+=top;o['coil_bottom']+=bottom;o['coil_bottom_link'].append(f)
            sp=lambda n:self.data('spring.'+c,n,0.)
            rate=coil_rate(sp('wire'),sp('coil'),sp('active')) if a.on['spring.'+c] else 0.
            length=math.dist(top,bottom);o['spring_rate'].append(rate);o['spring_rise'].append(sp('rise'))
            o['spring_free'].append(SPRING_FREE[k//2]-a.sagged(c))
            # Perch plate to damper top, with the fixed height of the lower spring seat added. The ring has a 1.5 mm pitch.
            o['spring_seat'].append(length-SPRING_FREE[k//2]+PERCH[k//2]+v['perch.'+c]*1.5e-3)
            solid=(sp('active')+1.5)*sp('wire') if rate else 0.
            o['coil_min'].append(max(length-.078,length-o['spring_seat'][-1]-.14+solid));o['coil_max'].append(length+.060-v['droop.'+c]*1e-3)
            stop=lambda n:self.data('bump_stop.'+c,n,0.)
            o['spring_rise'][-1]*=rate                      # N/m^2: force = k x + rise x^2
            o['stop_rate'].append(stop('rate'));o['stop_gap'].append(.081-stop('height')-v['packer.'+c]*1e-3 if stop('rate') else .08)
            # Shim stack: low-speed bleed up to the knee, then the blow-off slope. 24 clicks close the needle.
            for field,kind,slow,fast in (('damper_bump','bump',(9500,12500)[k//2],(3600,4700)[k//2]),('damper_rebound','rebound',(14500,18500)[k//2],(6200,8000)[k//2])):
                d=lambda n:self.data('damper.'+c,n,0.)*(self.whole('damper.'+c) if n in('bump','rebound') else 1.)      # a bent damper leaks
                cs=slow*d(kind)*(.55+.45*v[f'{kind}_slow.{c}']/12);cf=fast*d(kind)*(.60+.40*v[f'{kind}_fast.{c}']/12);knee=d('knee')
                o[field]+=[cs*min(x,knee)+cf*max(0.,x-knee) for x in DAMPER_V]
            o['damper_gas'].append(v['damper_gas.'+c]*1e5*math.pi*.009**2*(1-.6*a.worn['damper.'+c]) if a.on['damper.'+c] else 0.)
        o['arb_rate'],o['arb_preload']=[],[]
        for j,n in enumerate(('front','rear')):
            l,r=CORNERS[2*j:2*j+2]
            if not a.on['arb_'+n]:o['arb_rate'].append(0.);o['arb_preload'].append(0.);continue
            q=lambda x:self.data('arb_'+n,x);twist=torsion_rate(q('outer'),q('inner'),q('length'));soft=0.;arms=[]
            for c in (l,r):
                if not a.on['arb_blade.'+c]:soft=math.inf;arms.append(.18);continue
                d=lambda x:self.data('arb_blade.'+c,x);arm=d('arm')-.018*(v['arb_hole.'+c]-2);arms.append(arm)
                soft+=1/blade_rate(d('thick'),d('wide'),arm,v['arb_blade.'+c]/8*math.pi/2)
            rate=0. if soft==math.inf else 1/(arms[0]*arms[1]/twist+soft)
            # Bar stiffness acts at the drop links on the lower arms. The spec wants the equal-work rate at the coilovers.
            inner,outer,_,top,bottom,f=geo.corner(2*j);ratio=(geo.ARB_LINK-inner[0][0])/(outer[0][0]-inner[0][0])/(f*(top[1]-bottom[1])/math.dist(top,bottom))
            # Each turn moves a left and a right handed M8 thread.
            o['arb_rate'].append(rate*ratio**2);o['arb_preload'].append((v['arb_link.'+l]-v['arb_link.'+r])*2*1.25e-3/ratio)
        pinion=self.data('rack','travel',.0085)/.0085
        o['rack_per_rad']=[-.1185*pinion]  # rack travel to the left per radian of right steer; the arms point forward, so it is negative
        o['rack_max']=[.080+(self.data('rack','reach') if 'reach' in VARIANT['rack',a.variant['rack']]['data'] else 0.)-v['rack_stop']*1e-3];o['rack_offset']=[v['rack_centre']*1e-3+.012*a.hurt('rack')]
        o['rack_rate']=[.1185*pinion*(mix(.35,self.data('power_steering','rate',.35),a.firm('assist')))]
        o['steer_ratio']=[12.];o['steer_assist']=[self.data('power_steering','assist',0.)*a.firm('assist')]
        o['steer_stiffness']=[1.6e6*(.3+.7*a.firm('column'))]
    def tyres(self):
        a,v,o=self.a,self.v,self.out
        names=['radius','width','mu','load_sens','cornering','long','pressure','carcass_rate','temp_best','temp_width','temp','wear_rate','tread','gas_mass','balance','burst','used','rib','void','seal']
        o['tyre_flat_marks']=[]
        for n in names:o['tyre_'+n]=[]
        for k,c in enumerate(CORNERS):
            t='tyre.'+c;on=a.on[t];front=k<2;size=self.size(c);wide=size*(.265 if front else .305);d=lambda n:self.data(t,n)
            rim=self.data('rim.'+c,'width',.2);support=1+.9*(rim-(.241 if front else .292)*size)/.292;support*=self.data('rim.'+c,'stiff',.9)
            hub=self.data('upright.'+c,'stiff',.5)
            h=a.harm.get('rim.'+c,{});bad=0. if h.get('dent',0.)<=.004 and h.get('amount',0.)<=h.get('dent',0.)/FLANGE+.001 else a.hurt('rim.'+c);flat=a.harm.get(t,{}).get('kind')=='burst';p=v['pressure.'+c]*1e5*a.firm('valve.%d'%k,HELD)*max(0.,1-1.2*bad);      # a bent rim does not seal, but a dent up to 4 mm does, as in the engine
            T=v['blanket.'+c]
            row=(.3560 if front else .3570,wide,d('mu')*a.supple(t),LOAD_SENS,(19. if front else 23.5)*d('stiff')*support*(.9+.1*hub),(25. if front else 28.)*d('stiff'),p,(88e3 if front else 104e3)+3.*p*wide,
                 d('best'),d('width'),T,1.9e-11*d('wear'),d('tread')*(1-a.worn[t]),
                 (p+P0)*math.pi*(.343**2-.254**2)*wide*.8/(287*293),abs(v['balance.'+c]-40)*1e-3*.245+20*.004*bad,float(flat),a.worn[t],d('rib'),d('void'),d('seal')) if on else \
                (.3560 if front else .3570,rim,1.2,0.,20.,20.,0.,4e5,20.,60.,20.,0.,.005,.02,.02,1.,0.,0.,0.,0.)      # nothing on the rim: the same as a burst tyre
            for n,x in zip(names,row):o['tyre_'+n].append(x)
            o['tyre_flat_marks'].extend(a.tread_marks[t] if on and t in a.tread_marks else [0.]*48)
    def aero(self):
        """What the wind can take away, and the shape it meets. The forces are the engine's (physics/panel.hpp)."""
        a=self.a;pos,mass=[],[]
        for p in air.PARTS:
            ids=[i for i in ((p,) if isinstance(p,str) else p or ()) if a.on[i]];m=[self.mass(i) for i in ids];w=sum(m);mass.append(w)
            places=[self.place(i) for i in ids] or [BOOK.box[p if isinstance(p,str) else p[0]][1] if p else [0.,.5,0.]];weigh=m if w>0 else [1.]*len(places)
            pos+=[sum(x*c[j] for x,c in zip(weigh,places))/sum(weigh) for j in range(3)]
        rows=air.pieces(a,[self.out['tyre_width'][k] if a.on['tyre.'+c] else 0. for k,c in enumerate(CORNERS)])
        self.out.update(aero_n=[16.],aero_pos=pos,aero_joint=[float(i) for i in range(16)],aero_mass=mass,air_n=[float(len(rows))],air_hull=[air.shape(a.variant.get('rear_clam')=='longtail')],air=sum(rows,[])+[0.]*(1920-24*len(rows)))
    def place(self,i):
        """Mass centre of a part with what its adjusters did."""
        c=BOOK.box[i][1];v=self.v
        return [c[0],c[1]+v['wing_height']*(1e-3 if i in WING else 5e-4),c[2]+v['wing_setback']*1e-3] if i in WING or i.startswith('wing_post') else c
    def cylinder(self,n,pipes,heat):
        """What the laws say of cylinder n between these pressures, and which share of it a loose head or plug leaves: nothing if it cannot fire."""
        a=self.a
        if not a.on[f'piston.{n}'] or not a.on['head_gasket.'+('l' if n%2 else 'r')]:return None,0.
        made=a.cylinder(n,heat,list(pipes['inlet_pressure']),pipes['inlet_temperature'][0],list(pipes['outlet_pressure']),OCTANE,math.radians(self.v['map_ignition']))
        return made,a.firm(f'cylinder.{n}',GAS)*all(a.on[f'{p}.{n}'] for p in ('con_rod','rod_cap','wrist_pin','plug','coil','injector'))
    def wheels(self):
        """Mean radius of the compressor wheels, and the air at which both choke: .33 kg/s for one of 58 mm (makers' maps of such wheels), with the square of its size."""
        r=[self.data('turbo.'+s,'wheel',0.) for s in 'lr'];return [max(sum(r)/2,.01),sum(.33*(x/.029)**2 for x in r)]
    def rotors(self):
        """kg m^2 of both rotors, 3e-5 for one of 58 mm (estimate) with the fifth power of its size, and the m^3 of pipes, coolers and plenum that they fill."""
        return [max(1e-6,sum(3e-5*(self.data('turbo.'+s,'wheel',0.)/.029)**5 for s in 'lr')),.012+self.data('plenum','volume',0.)+sum(self.data('intercooler.'+s,'volume',0.) for s in 'lr')]
    def pipes(self,boost):
        """What the air and the exhaust meet on their way through these parts: loss in ram pressures and bore."""
        a=self.a;pipe=lambda p:list(self.data(p,'pipe',(0.,1.))) if a.on[p] else [0.,1.];both=lambda p:[sum(x)/2 for x in zip(pipe(p+'.l'),pipe(p+'.r'))]
        silencer=pipe('exhaust');silencer[1]*=1-.35*a.hurt('exhaust')                       # a crushed pipe is narrower
        return engine.breath(rpm=BASE_RPM,swept=SWEPT,boost=boost,filter=both('air_filter'),throttle=pipe('throttle_body'),runner=pipe('plenum'),primary=both('header'),downpipe=both('downpipe'),silencer=silencer,
            turbo=self.wheels(),turbine_area=sum(self.data('turbo.'+s,'nozzle',0.) for s in 'lr'),air=[293.15,P0],cooler=.62)
    def motor(self,runs,pipes,bearings,play,extra):
        a,v=self.a,self.v;made=[m for m,_ in runs if m];none=[0.]*16
        return engine.motor(rpm=BASE_RPM,work=[x for m,_ in runs for x in (m['work'] if m else none)],fresh=[x for m,_ in runs for x in (m['fresh'] if m else none)],wall=[x for m,_ in runs for x in (m['wall'] if m else none)],port=PORT,sound=[k for _,k in runs],
            plug_gap=[a.spark_reach(n)*1e-3 for n in range(1,9)],coil=[COIL*(1-.4*a.worn[f'coil.{n}']) for n in range(1,9)],mixture=1/self.mixture,bore=internals.BORE,stroke=2*internals.THROW,compression=max([a.compression(n) for n in range(1,9) if runs[n-1][0]],default=9.8),
            inlet_pressure=P0+self.boost*1e5*(pipes is self.full),inlet_temperature=pipes['inlet_temperature'][0],outside=P0,lift=sum(a.now(f'cam_{c}.{s}')['lift'] for c in ('intake','exhaust') for s in 'lr')/4,
            main=internals.JOURNAL['main'][:2],springs=[sum(m['cam_force'][j] for m in made)/8 for j in range(3)],bearing_rpm=internals.BEARING_RPM,bearing_torque=bearings,end_play=play,extra=extra)
    def health(self):
        """Whether the engine runs with the parts that are in it, 0 to 1, before any gas is worked out."""
        a=self.a;on=a.on
        health=all(on[f'main_cap.{i}'] for i in range(1,6))*a.firm('chain',HELD)*math.prod(a.cam_share(s) for s in 'lr')
        health*=not a.flat();health*=self.whole('head_gasket.l')*self.whole('head_gasket.r')*self.whole('crankshaft');missing=[p for p in FIRING if not on[p]]
        if missing:health=0.
        return clip(health,0.,1.)*(.6+.4*a.firm('ecu',HELD))
    def engine(self):
        a,v,o=self.a,self.v,self.out;on=a.on
        q=lambda p,n,off=0.:self.data(p,n,off)
        gate=sum((1+.04*v['wastegate.'+s])*(.5+.5*a.firm('wastegate.'+s))*(1-.10*a.worn['wastegate.'+s]) if on['wastegate.'+s] else .45 for s in 'lr')/2
        turbo=[q('turbo.'+s,'max',0.) for s in 'lr'];self.boost=(min(v['map_boost']*gate,sum(turbo)/2))*a.charged()
        # Without its gasket a manifold flange leaks: boost behind the turbochargers, or the gas that should drive them (estimates).
        self.boost*=math.prod(.88 for i in ('intake_gasket.l','intake_gasket.r') if not on[i])*math.prod(.92 for i in ('header_gasket.l','header_gasket.r') if not on[i])*a.airtight()
        self.boost=max(0.,self.boost)
        # An opening passes fuel with the root of the pressure behind it: 3 bar, and 5 % more for each turn of the regulator.
        pressure=math.sqrt(max(.1,(1+.05*v['fuel_pressure'])*(1-.2*a.worn['fuel_regulator'])));injector=sum(q(f'injector.{n}','flow') for n in range(1,9))/8
        self.mixture=v['map_mixture']/pressure
        o['fuel_rate']=[max(1e-6,min(8*INJECTOR*injector*pressure,PUMP_FUEL*q('fuel_pump','flow')*q('fuel_filter','flow')*pressure)*a.tight('fuel'))]
        self.full=self.pipes(self.boost*1e5);low=self.pipes(0.);heat=(P0+self.boost*1e5)/(P0+.8e5)
        runs=[self.cylinder(n,self.full,heat) for n in range(1,9)];calm=[self.cylinder(n,low,P0/(P0+.8e5)) for n in range(1,9)];parts=[m for m,_ in runs]
        o['compression_ratio']=[a.compression(n) if m else 0. for n,m in enumerate(parts,1)];o['spark_trim_deg']=[v['map_ignition']]
        o.update(a.starting())
        belt=a.firm('belt')*a.belt_grip() if on['drive_belt'] else 0.
        extra=[1.2*(q('alternator','drag')-1)+.8*(q('water_pump','drag')-1)+.35*max(0.,v['belt_tension']),1.6e-4*max(0.,v['oil_level']-9)]
        first=self.motor(runs,self.full,[0.]*5,1.,extra);fires=max(first['torque'])>0
        # The bearings carry what the turbos can hold at each speed.
        charge=[x+(y-x)*k if fires else .5e5 for x,y,k in zip(low['inlet_pressure'],self.full['inlet_pressure'],self.full['reach'])]
        rub=self.bearings(charge,next((m['late'] for m in parts if m),[0.]*16))
        play=a.end_float()*1e-3;a.seat_speed={n:tuple(m['seat_speed']) for n,m in enumerate(parts,1) if m}
        made=self.motor(runs,self.full,rub,play,extra);calm=self.motor(calm,low,rub,play,extra)
        o['torque_rpm']=[float(r) for r in BASE_RPM]
        o.update(torque_nm=list(made['torque']),fill=list(made['fill']),torque_low=list(calm['torque']),fill_low=list(calm['fill']),cooled=list(made['cooled']),cooled_low=list(calm['cooled']),boost_reach=list(self.full['reach']),charge_ref=[self.full['inlet_temperature'][0]],engine_friction=list(made['friction']))
        # A tip of heat range 8 stands 700 K over the coolant when its cylinder gives 20 kW to the walls, and 90 K hotter or colder for each step (maker's figures).
        o['plug_rise']=[700.+90.*(8-q(f'plug.{n}','heat',8)) for n in range(1,9)]
        o['turbo']=self.wheels()+self.rotors();o['turbine_area']=[sum(q('turbo.'+s,'nozzle',0.) for s in 'lr')]
        o.update(boost_ref=[self.boost*1e5],boost_max=[self.boost*1e5],boost_time=[0.],boost_rpm=[0.])
        spin=q('crankshaft','inertia')+q('crank_pulley','inertia')+q('flywheel','inertia')+q('clutch','inertia')+sum(.5*slide+pin+self.mass(f'rod_cap.{n}') for n in range(1,9) for slide,pin in [a.moving(n)])*.043**2
        o['crank_inertia']=[max(spin,.02)];o['idle']=[v['map_idle']+60*abs(injector-1)];o['limiter']=[v['map_limiter']]
        o['valve_hit_rpm']=[min([x for x in m['hit_rpm'] if x>0],default=0.) if m else 0. for m in parts];o['ring_scuff']=[(m['scuff_rate'][0]+.01*sum(on[f'ring_top.{n}'] and not on[f'pin_clip.{n}{e}'] for e in 'fr')) if m else 0. for n,m in enumerate(parts,1)]      # a wrist pin without its clip walks into the bore (estimate)
        o['rod_open_rpm'],o['rod_break_rpm']=[[m[k][0]*a.rod_left(n) if m and on[f'con_rod.{n}'] else 0. for n,m in enumerate(parts,1)] for k in ('rod_open_rpm','rod_break_rpm')]
        o['valve_burn']=[m['burn_rate'][0] if m else 0. for m in parts]
        o['throttle_map']=[0.,v['map_pedal25']/100,v['map_pedal50']/100,v['map_pedal75']/100,1.];o['throttle_time']=[q('throttle_body','time',.2)]
        o['bsfc']=[0.];o['mixture']=[1/self.mixture]        # fuel supplied over the chemically correct amount
        flow=(a.tight('water')*a.sealed('water')*(1-.03*max(0.,-v['belt_tension'])),a.tight('water')*a.sealed('water')) if on['water_pump'] else (0.,0.);pump=[x*(1-.25*a.worn['water_pump']) for x in WATER[a.variant['water_pump']]]
        o['water_flow']=[pump[0]*flow[0]*belt,pump[1]*flow[1]];o['water_opens']=[273.15+q('thermostat','opens',0.)];o['fan_flow']=[FAN*a.firm('water_fan')*on['radiator_fan']*(1-.3*a.worn['radiator_fan'])]
        face=q('radiator','area')*self.whole('radiator')*(1-v['radiator_tape']/100);oil=q('oil_cooler','area')*self.whole('oil_cooler')*v['oil_thermostat']/100*on['oil_cooler_lines']
        cold=sum(q('intercooler.'+s,'cool')*self.whole('intercooler.'+s) for s in 'lr')/2*(.6+.4*a.firm('intercooler'));side=sum(self.whole('side_radiator.'+s) for s in 'lr' if on['side_radiator.'+s])/2;part=lambda k,x,y:[max(1e-6,CORES[k][0]*x),max(1e-6,CORES[k][1]*y),max(1e-6,CORES[k][2]*x)]
        o['core']=[x+max(0.,side)*y for x,y in zip(part('radiator',face,1-v['radiator_tape']/100),CORES['side'])]+part('oil',oil,oil)+part('charge',cold,1.);o['core_heat']=[CORE_HEAT*sum(self.mass('intercooler.'+s) for s in 'lr')/10.4]
        o['coolant_mass']=[self.water];o['oil_mass']=[self.oil*q('oil_filter','flow')];o['cool_area']=o['oil_area']=o['intercooler']=[0.]
        o['engine_health']=[self.health()]
        rates=[self.data(f'engine_mount.{i}','rate',0.)*(.3 if a.harm.get(f'engine_mount.{i}',{}).get('kind')=='broken' else 1.) for i in range(1,5)];o['mount_rate']=rates if COUNT['mount_rate']==4 else [sum(rates)/4]      # front left, front right, rear left, rear right
        o['mount_pos']=sum((list(PARTS[f'engine_mount.{i}']['pos']) for i in range(1,5)),[]);o['intercooler_effectiveness']=[0.]
    def bearings(self,charge,late):
        """N m that the crankshaft bearings take at BEARING_RPM with this pressure at the inlet valves and this wait of the spark at BASE_RPM; their wear and oil supply go into the spec."""
        a,o=self.a,self.out;at,wait=[[float(np.interp(r,BASE_RPM,x)) for r in internals.BEARING_RPM] for x in (charge,late)];o['bearing_dry']=[0.]*5
        if not a.on['crankshaft']:o['bearing_wear']=[0.]*130;a.gallery=None;return [0.]*5
        a.film_args=self.oil/.87,at,wait
        if not a.same_film or a.film is None:a.film,a.film_dry=[a.bearings(self.oil/.87,at,T,late=wait) for T in internals.OIL_HOT],[max(b['wear'][j] for b in a.bearings(self.oil/.87,at,dry=True,late=wait)[0].values()) for j in range(5)]
        o['bearing_dry']=list(a.film_dry);both=a.film;runs=[x for x,_ in both];a.gallery=both[0][1];o['bearing_wear']=[x for run in runs for b in internals.BEARINGS for x in run[b]['wear']]
        play=a.end_float()
        # A crank that can walk is pushed by the clutch and rubs its webs on the middle bearing: gone in fifty hours with .1 mm too much, in under an hour without a washer (estimate).
        if play>.20:
            for T in (0,65):
                for j in range(5):o['bearing_wear'][T+10+j]+=(play-.20)/.1/180000*(20. if play>1 else 1.)
        return [sum(b['torque'][j] for b in runs[0].values()) for j in range(5)]
    def drivetrain(self):
        a,v,o=self.a,self.v,self.out;q=lambda p,n,off=0.:self.data(p,n,off)
        have=[g for g in range(1,8) if a.on[f'gear.{g}']];o['gears']=[7.];last=[q(f'gear.{g}','ratio') for g in range(1,8)]
        o['ratio']=[0.]+last;o['final']=[q('crown_wheel','ratio')]      # index 0 is neutral
        level=v['gear_oil'];starve=max(0.,1.6-self.gear_oil/.88)
        o['drive_efficiency']=[clip(.90+.030*(1-q('gear_oil_type','drag',1.6))-.012*max(0.,level-3)-.05*starve-.01*(7-sum(a.firm(f'gear.{g}') for g in range(1,8)))-.05*(1-a.firm('gears'))-.0125*max(0.,sum(a.worn[g] for g in GEARS)/7-.2)-.015*a.worn['crown_wheel']-.01*a.worn['diff_carrier'],.4,.97)]        # pitted teeth lose about 1 % more
        o['gear_inertia']=[.012+.0012*len(have)]
        o['clutch_torque']=[q('clutch','torque')*a.gripped()*a.drives()];slow=1/(.25+.75*a.firm('shift'))*(1+.4*a.worn['shift_forks']+.4*sum(a.worn[g] for g in GEARS)/7)
        o['shift_up_time']=[q('shifter','up',.5)*slow];o['shift_down_time']=[q('shifter','down',.6)*slow]
        o['shift_up_rpm']=[99999.]+[v[f'map_up.{g}'] for g in range(1,7)]+[99999.];o['shift_down_rpm']=[0.,0.]+[v[f'map_down.{g}'] for g in range(2,8)];o['blip']=[v['map_blip']/100]
        o['shaft_rate'],o['shaft_strength']=[],[]
        for s in 'lr':
            d=lambda n:self.data('drive_shaft.'+s,n);r=d('r');J=math.pi/2*r**4;m=d('material')
            tau={'chromoly':760e6,'titanium':550e6}[m]          # hardened shear strength: published breaking torques of hardened CV joint shafts made from 24 mm bar, about 2100 N m (US 7438771), give 770 MPa
            o['shaft_rate'].append(shear(m)*J/d('length')*(a.on['drive_shaft.'+s]));o['shaft_strength'].append(tau*J/r*(a.on['drive_shaft.'+s])*a.left('drive_shaft.'+s))
        faces=q('diff_plates','plates');oil=q('gear_oil_type','viscous',1.)
        # Preload: a disc spring of 5.2 kN/mm on the plate stack, friction .10, mean radius 38 mm.
        o['diff_preload']=[v['diff_preload']*5200*.10*.038*faces/2*2];o['diff_power']=[q('diff','power')*faces/8];o['diff_coast']=[q('diff','coast')*faces/8];o['diff_viscous']=[35*oil*faces/8]   # slope of the plates' breakaway, N m s/rad
        if a.on['diff'] and not q('diff','power') and not q('diff','coast'):o['diff_preload'],o['diff_viscous']=[0.],[0.]        # open: no plates to press together
        if 'spool' in VARIANT['diff',a.variant['diff']]['data'] and a.on['diff']:o['diff_preload'],o['diff_power'],o['diff_coast'],o['diff_viscous']=[4000.],[1.],[1.],[900.]      # one solid piece
    def brakes(self):
        a,v,o=self.a,self.v,self.out;q=lambda p,n,off=0.:self.data(p,n,off)
        pedal=a.on['pedal_box']*a.on['balance_bar'];o['pedal_force']=[900.*v['brake_booster']/100*a.firm('pedals')*pedal];o['pedal_ratio']=[5.2+.35*(v['pedal_hole']-2)]
        o['balance_bar']=[clip(.492+.022*v['balance_bar'],.1,.9)]
        o['master_area']=[math.pi/4*q('master_'+n,'bore',.0206)**2 for n in ('front','rear')]
        # A rubber hose may grow by .66 ml per foot at 6.9 MPa (FMVSS 106, table I, 3 mm bore); each has 40 cm of it. `swell` compares with that.
        swell=[sum(q('brake_hose.'+c,'swell',1.) for c in p)/2+.8*a.worn[m] for m,p in (('master_front',CORNERS[:2]),('master_rear',CORNERS[2:]))];o['hose_give']=[x*.66e-6*(.40/.3048)/6.895e6 for x in swell]
        o['line_volume']=[5.5e-5,8.5e-5];o['line_length']=[1.2,3.6];o['brake_time']=[.048]       # the last: nerves switch a muscle on at 20.8 Hz
        # A trained driver's leg: 1.9 kN standing, 2 m/s against nothing (estimates). The pump of the anti-lock unit helps both the wanted and the greatest force alike.
        o['leg_force']=[1900.*v['brake_booster']/100*a.firm('pedals')*pedal];o['leg_speed']=[2.]
        # A stroke of 28 mm, and no more than .15 m of way under the foot. The car is filled with a racing fluid that boils at 312 C when it is fresh (data sheet of Motul RBF 600; the law asks 230 C of DOT 4, FMVSS 116).
        o['master_stroke']=[min(.028,.15/o['pedal_ratio'][0])];o['fluid_boil'],o['fluid_wet']=([273.15+PARTS['reservoir_front']['variants'][0]['data'][k]] for k in ('boil','wet'))
        o['fluid_water']=[a.fluid_water(n) for n in ('front','rear')];o['brake_reserve']=[v['brake_fluid_'+n]*1e-6 for n in ('front','rear')]
        o['pad_back']=[4*a.bearing_play(c) for c in CORNERS]        # a wheel that tilts on its worn bearing pushes the pads back: four times its play, by the lengths of the levers (estimate)
        for n in ('piston_area','pad_radius','pad_mu','disc_mass','disc_area','duct_flow','pad_depth','brake_air','pad_wear_factor','disc_specific_heat','disc_density','disc_conductivity','disc_vent','disc_radius','pad_face','pad_mass','caliper_mass','piston_rim'):o[n]=[]
        o['pad_temp']=list(PAD_TEMP)
        for k,c in enumerate(CORNERS):
            pads=[p for p in (f'pad_inner.{c}',f'pad_outer.{c}') if a.on[p]];cal='caliper.'+c;disc=a.on['disc.'+c]
            circuit='front' if k<2 else 'rear'
            # Piston area of one bank: line pressure times this area presses each of the two pads, so the torque is 2 mu p A r. Without one of its pads the caliper cannot clamp.
            bores=q(cal,'bores',());o['piston_area'].append(math.pi/4*sum(b*b for b in bores)*(len(pads)==2)*disc*(1-.5*a.hurt('disc.'+c))*a.firm(f'caliper.{k}')*(.7+.3*a.firm(f'bell.{k}',HELD))*(.5+.5*a.firm(f'pad.{k}'))*(1-.12*a.worn[cal]))
            r=q('disc.'+c,'radius',.18);o['pad_radius'].append(r-.028)
            mus=[self.data(p,'mu') for p in pads] or [(0.,)*5];o['pad_mu']+=[sum(x)/len(mus) for x in zip(*mus)]
            o['pad_wear_factor'].append(sum(q(p,'wear',1.) for p in pads)/len(pads) if pads else 1.)
            kind='carbon ceramic' if a.variant['disc.'+c]=='ceramic' else 'iron';material=MATERIALS[kind];o['disc_conductivity'].append(CONDUCTIVITY[kind])
            o['pad_face'].append(PAD_FACE[c]);o['pad_mass'].append(sum(map(self.mass,pads)));o['caliper_mass'].append(self.mass(cal));o['piston_rim'].append(math.tau*sum(bores))
            density=material[0];o['disc_density'].append(density);o['disc_specific_heat'].append(material[4])
            # Two swept faces lose thickness; the remaining mass sets inertia and heat capacity.
            gone=2*math.tau*(r-.028)*.052*a.worn['disc.'+c]*q('disc.'+c,'spare',0.)
            o['disc_mass'].append(max(.5,self.mass('disc.'+c)-density*gone));o['disc_radius'].append(r);o['disc_area'].append(math.tau*(r*r-.112**2));o['disc_vent'].append(q('disc.'+c,'area',.1))   # both faces
            duct=(q('brake_duct.'+c,'flow')*self.whole('brake_duct.'+c) if a.on['brake_duct.'+c] else .5)*(.4+.6*a.firm(f'duct.{k}'));o['duct_flow'].append(duct*(.1+.9*v['duct_shutter.'+c]/4))
            depth=min([PAD_DEPTH*(1-a.worn[p]) for p in pads] or [0.]);o['pad_depth'].append(depth)
            sealed=min(a.firm(f'fluid.{k}',HELD),a.firm('fluid.'+circuit,HELD)) if a.on[f'brake_hose.{c}'] and a.on['brake_line_'+circuit] and a.on['master_'+circuit] else 0.
            o['brake_air'].append(clip(1-sealed,0.,1.))
    def electronics(self):
        a,v,o=self.a,self.v,self.out
        brain=a.on['chassis_computer'] and a.firm('chassis')>.2 and a.on['loom'] and a.on['battery'];wheels=all(a.on[f'wheel_sensor.{c}'] and a.firm(f'sensor.{k}')>.2 for k,c in enumerate(CORNERS))
        unit=a.on['abs_unit'] and a.firm('abs')>.2;yaw=a.on['yaw_sensor'] and a.firm('yaw')>.2
        o['abs_on']=[float(bool(v['map_abs'] and brain and wheels and unit))];o['abs_slip']=[v['map_abs_slip_front']/100,v['map_abs_slip_rear']/100]
        o['abs_release']=[v['map_abs_release']];o['abs_apply']=[v['map_abs_apply']]
        o['tc_on']=[float(bool(v['map_tc'] and brain and wheels))];o['tc_slip']=[v[f'map_tc_slip.{max(g,1)}']/100 for g in range(8)]
        o['tc_cut']=[v['map_tc_cut']];o['tc_return']=[v['map_tc_return']]
        o['esc_gain']=[v['map_esc']/100*bool(brain and wheels and unit and yaw)];o['esc_threshold']=[math.radians(v['map_esc_limit'])];o['esc_max']=[v['map_esc_max']/100]
SPRING_FREE=(.200,.205)                  # free length, m
PERCH=(.026890,.026763)                        # spring compression at design height with the perch at zero; set by calibrate()

def spec(self):
    out=Spec(self).build()
    return {n:[float(x) for x in out[n]] for n,_ in FIELDS}
FIELDS=table('spec.def');COUNT=dict(FIELDS)
Assembly.spec=spec
def engine_health(self):
    """The same number as in spec(), without solving the engine."""
    with self.without_dead():return Spec(self).health()
Assembly.engine_health=engine_health

# ---------- inspection ----------
CROOKED=6.                                # degrees of toe
BORE=.086;COMPRESSION,FIRING_PRESSURE=12e5,100e5       # m; Pa over the piston when the starter turns the engine, and at full power (estimates)
def unsupported(self,s,joints):
    """Joints between the wheels, the engine, the steering and the tub that give way as soon as the car stands on its wheels. What holds until then may drive:
    whether it lasts is for the road to say."""
    out=[];total=G*(s['mass'][0]+s['fuel'][0]+s['driver_mass'][0]+sum(s['upright_mass'])+sum(s['wheel_mass'])+sum(s['link_mass']))
    load=[total*x for x in (.21,.21,.29,.29)];patch=[[s['wheel_pos'][3*k],0.,s['wheel_pos'][3*k+2]] for k in range(4)]
    push=lambda n,p:[([0.,n,0.],p)]                                    # from the floor
    hang=lambda m,p:[([0.,-m*G,0.],p)]
    both=lambda *c:[list(x) for x in zip(*c)]
    centre=lambda i:BOOK.box[i][1];mass=lambda *ids:sum(VARIANT[i,self.variant[i]]['mass'] for i in ids if self.on[i])
    def refuse(part,text):out.append(dict(level='stop',part=part,text=text))
    def hold(ids,cases,what):
        """Can these screws carry the cases?"""
        first=SCREWS[ids[0]];part=first['part']
        if not self.on[part] or not self.on[first['onto']]:return
        held=[SCREWS[i] for i in ids if self.holds(i)]
        if statics.support([q['pos'] for q in held],[.6*q['yield']*min(1.,self.screws[q['id']][0]/(.6*q['turns'])) for q in held],[.65e-3*q['diameter'] for q in held],cases)>1:
            refuse(part,f"{PARTS[part]['name']} gives way under {what} when the car is let down")
    def through(name,cases,what):
        for ids,nut in CLUSTERS[name]:
            if not nut:hold(ids,cases,what)
    for k,c in enumerate(CORNERS):
        road=both(push(load[k],patch[k]))
        through(f'wheel.{k}',road,'the wheel');through(f'hub.{k}',road,'the wheel')
        for i,l in enumerate(geo.LINK):
            for e in('in','out'):
                if self.on[f'{l}.{c}'] and joints[f'link_{e}.{5*k+i}'][3]<load[k]*(i<4):refuse(f'{l}.{c}',PARTS[f'{l}.{c}']['name']+(' is not attached' if joints[f'link_{e}.{5*k+i}'][3]<=0 else ' gives way when the car is let down'))
                elif self.on[f'{l}.{c}'] and joints[f'link_{e}.{5*k+i}'][3]<=0:refuse(f'{l}.{c}',PARTS[f'{l}.{c}']['name']+' is not attached')
            if self.on[f'{l}.{c}'] and self.harm.get(f'{l}.{c}',{}).get('kind')!='broken' and self.tube(f'{l}.{c}')[0]<load[k]:refuse(f'{l}.{c}',PARTS[f'{l}.{c}']['name']+' is bent too far to carry the wheel')
        if self.on['damper.'+c] and min(joints[f'coil_{e}.{k}'][3] for e in('top','bottom'))<load[k]:refuse('damper.'+c,PARTS['damper.'+c]['name']+' gives way when the car is let down')
        if k>1 and self.on['drive_shaft.'+'lr'[k-2]] and min(joints[f'shaft.{k-2}'][3],joints[f'shaft.{k}'][3])<=0:refuse('drive_shaft.'+'lr'[k-2],PARTS['drive_shaft.'+'lr'[k-2]]['name']+' is not fastened')
    motor=s['engine_mass'][0];at=s['engine_pos']
    through('subframe.0',both(push(load[0],patch[0]),push(load[1],patch[1])),'the front of the car')
    through('subframe.1',both(push(load[2],patch[2]),push(load[3],patch[3]),hang(motor/2,[0,.29,-1.24])),'the rear of the car')
    mounts=[i for i in range(4) if self.on[f'engine_mount.{i+1}'] and joints[f'engine_mount.{i}'][3]>0]
    # Rubber mounts hold no moment, so at least three have to stand around the centre of the engine.
    if statics.support([PARTS[f'engine_mount.{i+1}']['pos'] for i in mounts],[.6*joints[f'engine_mount.{i}'][2] for i in mounts],[0.]*len(mounts),both(hang(motor,at)))>1:
        refuse('block','The engine tips out of its mounts when the car is let down')
    box=('gear_case','diff','input_shaft','output_shaft','shifter','diff_carrier','crown_wheel',*GEARS)
    through('gearbox.0',both(hang(mass(*box),centre('gear_case'))),'the gearbox');through('diff.0',both(hang(mass('diff','diff_carrier','crown_wheel','diff_plates'),centre('diff'))),'the differential')
    through('rack.0',[hang(mass('rack'),centre('rack'))],'its own weight');hold(SYSTEM['column'],[hang(mass('steering_column','steering_wheel'),centre('steering_wheel'))],'its own weight')
    for k,side in enumerate('lr'):
        if self.on['head.'+side] and self.seal(k)<COMPRESSION*math.pi/4*BORE**2:refuse('head.'+side,'The engine turns but does not fire: no compression on the '+('left','right')[k])
    return out
def seal(self,k):
    """Clamp in N of the four head bolts around the worst sealed cylinder of bank k."""
    ids=CLUSTERS[f'head.{k}'][0][0];out=[]
    for n in range(k+1,9,2):
        z=PARTS[f'piston.{n}']['pos'][2];near=sorted(ids,key=lambda i:abs(SCREWS[i]['pos'][2]-z))[:4];out.append(sum(self.screws[i][1] for i in near if self.holds(i)))
    return min(out)
def leaks(self):
    need=FIRING_PRESSURE*math.pi/4*BORE**2
    return [dict(level='warn',part='head.'+x,text=PARTS['head.'+x]['name']+' will leak at full power') for k,x in enumerate('lr') if self.on['head.'+x] and COMPRESSION/FIRING_PRESSURE*need<=self.seal(k)<need]
def effect(self,kind,ids):
    """What faulty screws do on track, as measured over one dry lap (loop_benchmark/screws.py), or None."""
    many=len(ids)>1;s=SCREWS[ids[0]]
    if kind=='tight':return f"{'They hold' if many else 'It holds'} more than needed and nothing gets worse. {'They have' if many else 'It has'} less reserve before {'they stretch' if many else 'it stretches'}."
    if kind=='stretched':return f"{'They still clamp' if many else 'It still clamps'}, but {'are' if many else 'is'} closer to breaking. Fit {'new ones' if many else 'a new one'}."
    if kind!='loose':return None
    name=s['joint'] or '';stem=name.split('.')[0];group=[i for c in CLUSTERS.get(name,()) if ids[0] in c[0] for i in c[0]] or ids
    share=sum(self.screws[i][1] for i in group if self.holds(i))/sum(CLAMP[i] for i in group)
    if s['part'].startswith('head.') and stem=='head':
        need=FIRING_PRESSURE*math.pi/4*BORE**2
        return 'It leaks gas at full power. A fifth of the torque costs about 6 s a lap, a tenth about 17 s.' if self.seal('lr'.index(s['part'][5]))<need else 'It still seals at full power.'
    if share>=.8:return 'The other screws of this joint still hold it.'
    if stem=='wheel':return 'The wheel comes off within a lap.' if share<.5 else 'The nuts turn back on every lap, and the wheel comes off in the end.'
    if stem=='hub':return 'The wheel comes off within a lap.' if share<.2 else 'The bolts lose all their clamp within a lap.' if share<.35 else 'The bolts turn back a little on every lap.'
    if stem=='rack':return 'The bolts lose their clamp within a lap, and the rack slides in its mounts.' if share<.35 else 'The bolts turn back on every lap, and the rack can slide in the end.'
    if stem in('link_in','link_out','coil_top','coil_bottom'):return 'The bolt loses its clamp within a lap.' if share<.2 else 'It holds for a lap. Tighten it before a longer run.'
    if stem=='engine_mount' and share<.1:return 'The engine moves on this mount.'
    # Other joints have not been measured, so nothing is claimed about them.
    return 'No effect within a lap. A longer run can still shake it loose.' if kind_of(s['part']) in('caliper','disc','arb_link','turbo','wing','battery') and 'bridge' not in s['name'] else None
CABLE=1.72e-8*5.2/50e-6      # ohm: copper, 5.2 m from the battery to the starter motor and back, 50 mm^2
def starting(self):
    """What turns the engine (engine/starter.cpp): volts at rest, ohm inside and ohm of the cables of the battery; how hard its two nuts and the one on the starter press the lugs on, N; and
    of the starter motor N m per A, ohm, N m of drag and turns of the pinion for one of the crank. A lug under a loose nut lies there with the weight of its cable, 3 N.
    An empty battery stands 1.2 V lower, and what is left of its plates and its acid carries the current: 1.4 times the resistance at half charge (estimate)."""
    on=self.on;v=self.now('battery');m=self.now('starter');left=1-self.aged.get('flat',0.);live=on['battery'] and on['loom'] and left>0
    lugs=[max(3.,self.screws[i][1]) if self.holds(i) else 0. for i in [*TERMINALS,STARTS]]
    bolts=[i for i in SYSTEM['starter'] if i!=STARTS];held=sum(min(1.,self.screws[i][1]/(.3*CLAMP[i])) if self.holds(i) else 0. for i in bolts)/len(bolts)
    # A pinion that is not held springs out of the teeth.
    turns=PARTS['flywheel']['mesh']['teeth']/m['teeth']*(on['starter'] and on['flywheel'] and held>.2 and not self.failed('starter'))
    return dict(battery=[(v['volts']-1.2*(1-left))*live,v['ohm']/math.sqrt(max(1e-4,left))/(1-.5*self.worn['battery']),CABLE],lug_n=[len(lugs)],lugs=lugs+[0.]*(6-len(lugs)),starter=[m['constant'],m['ohm'],m['drag'],turns])
def current(self):
    """Electric current the car uses, what the alternator gives (A), and how many minutes the battery lasts alone. Consumer currents are estimates."""
    on=self.on;use,give,minutes=self.supply()
    give=give*self.firm('belt')*self.holds(CHARGES)*(not self.free('drive_belt.tensioner'))*self.belt_grip()*(1-.25*self.worn['alternator'])*(not any(self.failed(i) for i in ('alternator','drive_belt','crank_pulley')))        # hot, at medium speed
    return use,give,minutes*(1-.5*self.worn['battery'])
def supply(self):
    """The same three as long as nothing wears or works loose."""
    on=self.on;use=18.+12.*on['headlight.l']+16.*on['radiator_fan']+(14. if self.variant['fuel_pump']=='twin' else 9.)+(25. if self.variant['water_pump']=='electric' else 0.)
    return use,dict(standard=150.,small=90.)[self.variant['alternator']]*.7*on['alternator']*on['drive_belt'],60*self.now('battery')['hours']/use*on['battery']
Assembly.unsupported,Assembly.seal,Assembly.leaks,Assembly.effect,Assembly.current,Assembly.supply,Assembly.starting=unsupported,seal,leaks,effect,current,supply,starting
AIR={}
SETS_AIR=('air_n','air','com','mass','fuel','hull','wheel_pos','link_len','spring_rate','spring_rise','spring_free','spring_seat','tyre_radius','tyre_pressure','bump_rate')
def in_the_wind(s,stands=True):
    """Drag and downforce at 250 km/h on the springs, measured in the engine and kept for the same shape and stance.
    A car that cannot stand on its wheels is held at its design height."""
    key=tuple(tuple(np.ravel(s[k])) for k in SETS_AIR if k in s)+(stands,)
    out=AIR.get(key)                          # several look at once, so what is kept may go at any moment
    if out is None:
        out=engine.air_areas(s,250/3.6,springs=stands)
        if len(AIR)>60:AIR.clear()
        AIR[key]=out
    return out
def inspect(self,*,spec=None,joints=None,brief=False):
    """What a mechanic would find: faults, and the measured set-up sheet. `ready` is false when the car cannot roll, steer or run.
    `brief`: only what keeps it from racing, without the sheet."""
    stop,warn=[],[];name=lambda i:PARTS[i]['name']
    for i in VITAL+[p for p in FIRING if p not in VITAL]:
        if not self.on[i]:stop.append(dict(level='stop',part=i,text=self.fault(i) if i in self.harm else name(i)+' is missing'))
    for i in PARTS:
        if not self.on[i] and i not in VITAL and i not in FIRING:warn.append(dict(level='warn',part=i,text=self.fault(i) if i in self.harm else name(i)+' is not fitted'))
    for i,h in self.harm.items():
        if self.on[i]:bad=h['kind'] in('burst','broken') and kind_of(i) not in GLASS and kind_of(i) not in LIMPS;(stop if bad else warn).append(dict(level='stop' if bad else 'warn',part=i,text=self.fault(i)))
    for i,p in () if brief else PARTS.items():
        if not self.on[i]:continue
        n=dict(lost=[],broken=[],out=[],loose=[],stretched=[],tired=[],tight=[])
        for f in p['fasteners']:
            v=self.screws[f];q=v[1]/CLAMP[f]
            if v[3]<0:n['lost'].append(f)
            elif v[3]==0:n['broken'].append(f)
            elif v[0]<=0:n['out'].append(f)
            elif v[3]<.999:n['stretched'].append(f)
            elif q<.8:n['loose'].append(f)
            elif q>1.2:n['tight'].append(f)
            if v[3]>0 and self.tired.get(f,0.)>=TIRED:n['tired'].append(f)
        for k,text in (('lost','lost'),('broken','broken'),('out','not fitted'),('loose','below the specified torque'),('stretched','permanently stretched'),('tired','showing fatigue damage'),('tight','above the specified torque')):
            groups={}
            for screw in n[k]:
                groups.setdefault(SCREWS[screw]['name'].lower(),[]).append(screw)
            for label,ids in groups.items():
                c=len(ids);label+=('s' if c>1 else '')
                said=self.effect(k,ids);warn.append(dict(level='warn',part=i,screws=ids,text=f"{p['name']}: {c} {label} {text}",**(dict(effect=said) if said else {})))
        if self.worn[i]>.7 and not self.booked(i):warn.append(dict(level='warn',part=i,text=f"{p['name']} is {self.worn[i]:.0%} worn"))
    if not brief:warn+=self.wear_found()
    if self.flat():stop.append(dict(level='stop',part='battery',text='The battery is flat'))
    s=self.spec() if spec is None else spec
    j=self.installed_joints() if joints is None else joints
    sheet={}
    for i in ('steering_column','rack'):
        if j[{'steering_column':'column.0','rack':'rack.0'}[i]][3]<=0 and self.on[i]:stop.append(dict(level='stop',part=i,text='The steering is not connected'))
    weak=self.unsupported(s,j);stop+=weak;stands=not stop
    try:sheet=statics.measure(s,j)
    except (ValueError,np.linalg.LinAlgError) as e:
        if not weak:stop.append(dict(level='stop',part=None,text=str(e)))
    need,give,minutes=(0,0,0) if brief else self.current()
    if not brief:warn+=self.leaks()
    if give<need:warn.append(dict(level='warn',part='alternator',text=f'The alternator gives {give:.0f} A and the car uses {need:.0f} A. The battery lasts {minutes:.0f} minutes'))
    for k,c in enumerate(CORNERS):
        # The outer face of the tyre against the edge of the arch, both measured from the middle of the car.
        front=k<2;clam='front_clam' if front else 'rear_clam';over=geo.HALF_TRACK[k//2]+self.set['spacer.'+c]*1e-3+s['tyre_width'][k]/2-shells.LIMIT['front' if front else 'rear']
        if self.on['arch.'+c]:over-=self.now('arch.'+c)['wide']
        if self.on[clam] and self.on['tyre.'+c] and self.on['rim.'+c] and over>1e-6:
            stop.append(dict(level='stop',part='arch.'+c,text=f"The {geo_place(c)} tyre stands {over*1000:.0f} mm too far out and cuts into its arch. Fit the wide arch, a thinner spacer or a narrower rim"))
        # Past this slip angle a tyre has lost its peak grip, so a wheel this crooked drags all the time.
        if sheet and abs(sheet['toe'][k])>CROOKED:stop.append(dict(level='stop',part='rim.'+c,text=f"The {geo_place(c)} wheel points {abs(sheet['toe'][k]):.0f} degrees {'in' if sheet['toe'][k]>0 else 'out'}"))
    for n,x in enumerate(s['valve_hit_rpm'],1):
        if x!=1:continue
        q=next((f'{n}{v}' for v in VALVES if self.on[f'valve.{n}{v}'] and self.held(f'{n}{v}')<0),None)
        warn.append(dict(level='warn',part=f'valve.{q}' if q else f'piston.{n}',text=f"{PARTS['valve.'+q]['name']} hangs loose in its guide. It will drop on the piston" if q else f'Cylinder {n}: the engine binds when it is turned by hand, because a valve touches the piston'))
    if self.gallery and not brief:
        oil=self.gallery;sheet['oil_pressure']=[x*1e-5 for x in oil['pressure']]
        if min(oil['supply_main']+oil['supply_rod'])<.8:warn.append(dict(level='warn',part='oil_pump',text='The crankshaft bearings do not get enough oil and will seize'))
    if s['fuel'][0]<=0:stop.append(dict(level='stop',part='fuel_tank',text='There is no fuel'))
    if not stop and (s['engine_health'][0]<.05 or max(s['torque_nm'])<=0):stop.append(dict(level='stop',part='block',text='The engine will not run'))
    if self.on['block']:
        turn=engine.starting(s)
        if not turn['starts']:
            part=next((i for i in ('battery','starter') if not self.on[i]),'starter' if s['starter'][3]==0 else 'battery')
            stop.append(dict(level='stop',part=part,text=f"The starter turns the engine at {turn['rpm']:.0f} rpm with {turn['volts']:.1f} V. That is too weak to start it" if turn['rpm']>5 else 'The starter does not turn the engine'))
    if brief:return dict(ready=not stop,problems=stop)
    for k,c in enumerate(CORNERS):
        if s['brake_air'][k]>.05:warn.append(dict(level='warn',part='caliper.'+c,text=f"Air in the {geo_place(c)} brake"))
    made=engine.rated(s);q=.5*1.1989*(250/3.6)**2
    air=in_the_wind(s,stands)
    sheet.update(battery_minutes=minutes,brake_front=made['front'],power_kw=made['power']/1e3,torque_nm=made['torque'],downforce_250=[q*air['down']*air['front'],q*air['down']*(1-air['front'])],drag_area=air['drag'],
                 gear_speed=[s['limiter'][0]*math.pi/30/(r*s['final'][0])*.343*3.6 if r and s['final'][0] else 0. for r in s['ratio'][1:8]],fuel_litres=s['fuel'][0]/.745,wing_area=float(air['panels'][7:9,1].sum()))
    sheet={k:[round(x,4) for x in v] if isinstance(v,list) else round(float(v),4) for k,v in sheet.items()}
    # Force limits shown for the selected screw's entire joint, in newtons.
    sheet['joint_forces']={name:row[4:] for name,row in j.items() if len(row)==6}
    return dict(ready=not stop,problems=stop+warn,sheet=sheet)
from builds import BUILDS,do_build,listed
Assembly.do_build=do_build
from parts.book import PLACE
def geo_place(c):return PLACE[c]
Assembly.inspect=inspect
@functools.lru_cache(1)
def drawn():
    """The book as the page draws it: its screws put on the drawn metal (parts/placing.py), about a second. A copy, so that the car weighs the same whether or not somebody has looked at it."""
    from parts.placing import place
    book=copy.deepcopy(BOOK);book.solids=place(book);return book
def catalogue():
    """All records, as drawn."""
    return dict(drawn().json(),builds=listed(),paint=paint.options(),intervals=INTERVAL)
def joint_array(joints):
    """Joint states in the order of engine/joints.def, ready for the engine."""
    rows=[joints[j] for j in JOINTS]
    if any(len(row)==6 for row in rows):
        rows=[[*row,-1.,-1.] if len(row)==4 else row for row in rows]
    return np.asarray(rows,float)
