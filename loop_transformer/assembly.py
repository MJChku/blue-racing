"""The car as an assembly of parts and screws, and what that assembly has become physically. See engine/DESIGN.md.

Nothing here stores a performance number. `spec` works the car out from the parts that are fitted, their data, and how the adjusters and screws stand.
"""
import math
import numpy as np
from parts import BOOK,threads
from parts.tables import *
from parts import geometry as geo
from parts.materials import MATERIALS,coil_rate,torsion_rate,blade_rate,shear
from damage import Damage,FLANGE,MOST_DENTS,BREAK_ANGLE,kind_of,section
import engine, statics, paint
from parts import shells
from workshop import Workshop
from internals import Internals,RIDES,rider,BASE_RPM
import internals
from slack import HALF,PULL,Slack
from parts.internals import VALVES

def planes(name):
    """Shear planes of a joint: links, dampers and drop links turn on a pin between two lugs."""
    return 2 if name.startswith(('link','coil','arb_link')) else 1
def cluster(ids):
    """A set of screws side by side: ids, whether they are lock nuts, stress area m^2 and fatigue limit Pa."""
    s=SCREWS[ids[0]];return ids,s['part']==s['onto'] and s['head']=='nut',threads.stress_area(s['diameter'],s['pitch']),threads.endurance(s['diameter'],s['grade'])
CLUSTERS={j:[cluster(ids) for ids in c.values()] for j,c in JOINED.items()}
SHAFTS=[f'shaft.{i}' for i in range(4)];GEARS=[f'gear.{g}' for g in range(1,8)]
GEAR_LIFE=60*3600.                       # s of driving until the teeth are pitted, the usual overhaul interval of a race gearbox (estimate)
HELD=.02                                 # share of its clamp with which a seal holds the weight of the fluid over it
GAS=.09                                  # share of its clamp below which the firing pressure lifts a plug or an injector off its seat, see slack.py
def short(v):return [round(v[0],4),round(v[1],1),round(v[2],2),round(v[3],4)]

# Kinds of parts that came after the first saves. Add a new kind here, or a car in pieces from an older save gets it hanging in the air.
LATER=set('''arch cam_cap_exhaust cam_cap_intake cam_cover_gasket chain_guide chain_tensioner core_plug crank_seal drain_washer engine_oil_type fin head_bolts
    head_dowel header_gasket intake_gasket keeper main_shell oil_jet oil_pickup oil_plug pin_clip retainer ring_oil ring_second ring_top rod_cap rod_shell
    shim spring_seat sump_gasket tappet thrust_washer timing_cover_gasket valve valve_seal valve_seat valve_spring water_pump_gasket wrist_pin'''.split())
class Assembly(Damage,Workshop,Internals,Slack):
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
        self.serial,self.seed,self.ran={},seed,0.   # part -> how many have been fitted since delivery; draws their sizes, see internals.py; s of hard driving since the last damage()
        self.loads={}                            # joint -> what wear() has seen since the last damage()
        self.strayed={}                          # adjuster that a drive has moved, or a fluid that ran out -> what it was set to
        self.fell=[]                             # parts that wear() let go, until the race has told so
        self.told=set()                          # rows of screws whose loss has been reported
        if saved:self.load(saved)
        self.cache=self.watched=None
    # ---------- saving ----------
    def save(self):
        out={'parts':{},'screws':{},'adjusters':{}}
        for i,p in PARTS.items():
            d={}
            if not self.on[i]:d['on']=False
            elif not all(self.on[n] for n in p['needs']):d['on']=True     # held on after what it stands on was torn off: said openly, or `load` could take it for a part that the save does not know
            if i in self.kit:d['kit']=True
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
        if self.dents:out['dents']=self.shape()
        if self.serial:out['seed']=self.seed
        if self.paint:out['paint']=dict(self.paint)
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
            if v.get('kit') and rider(i):self.kit[i]=rider(i)
            if isinstance(v.get('serial'),int) and v['serial']>0:self.serial[i]=v['serial']
        # A save from before a part existed says nothing about it. It is there when all it stands on is there.
        for i in BOOK.order:
            if self.on[i] and i not in old and i.split('.')[0] in LATER and not all(self.on[n] for n in PARTS[i]['needs']):
                self.on[i]=False
                if rider(i) and not self.on[rider(i)]:self.kit[i]=rider(i)
        for i,v in d.get('screws',{}).items():
            if i in SCREWS and len(v)==4 and all(math.isfinite(float(x)) for x in v):self.screws[i]=[float(x) for x in v]
        self.paint=paint.clean(d.get('paint'))
        shape=d.get('dents') or {}
        self.dents=[[float(x) for x in v] for v in shape.get('list',[])[:MOST_DENTS] if len(v)==8 and all(math.isfinite(float(x)) and abs(float(x))<3 for x in v)]
        self.mended={i:int(clip(int(n),0,len(self.dents))) for i,n in shape.get('mended',{}).items() if i in PARTS}
        self.tired={i:clip(float(v),0.,1.) for i,v in d.get('fatigue',{}).items() if i in SCREWS and math.isfinite(float(v))}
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
        return dict(parts={i:self.part(i) for i in PARTS},screws={i:short(v) for i,v in self.screws.items()},adjusters=dict(self.set),fatigue={i:round(v,4) for i,v in self.tired.items() if v>1e-3},dents=self.shape(),paint=self.coat())
    def coat(self):return {k:self.paint.get(k) for k in paint.KEYS}
    # ---------- workshop ----------
    def act(self,op):
        kind=op.get('op');f=getattr(self,'do_'+str(kind),None)
        if not f:raise ValueError('Unknown workshop operation')
        self.cache=self.watched=self.env=None
        return f(op)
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
        n,clamp,good=threads.turn((v[0],v[1],v[3]),turns,s['turns'],s['clampPerTurn'],s['yield'],s['ultimate'],s['breakTurns'])
        v[:]=[n,clamp,s['nut']*s['diameter']*1e-3*clamp,good]
        return v
    def settle(self,s,was):
        """The other bolts of a cylinder head give way when screw s gains clamp. Returns those that did."""
        if kind_of(s['part'])!='head_bolts':return []
        out=[];gain=self.screws[s['id']][1]-was
        for i in PARTS[s['part']]['fasteners']:
            v=self.screws[i]
            if i==s['id'] or v[1]<=0:continue
            lost=min(v[1],threads.shared(gain,CLAMP[i],math.dist(s['pos'],SCREWS[i]['pos'])))
            if lost>0:v[:]=[v[0]-lost/s['clampPerTurn'],v[1]-lost,s['nut']*s['diameter']*1e-3*(v[1]-lost),v[3]];out.append(i)
        return out
    def do_turn(self,op):
        s,t,v=self.screw(op);turns=float(op.get('turns',0));was=v[1]
        if not math.isfinite(turns) or abs(turns)>200:raise ValueError('Invalid number of turns')
        k=s['nut']*s['diameter']*1e-3;message=None
        if turns>0:
            # The tool stalls at its own limit.
            most=t['maxTorque']/k;stop=threads.turns_for(most,s['turns'],s['clampPerTurn'],v[3],s['breakTurns'])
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
        s,t,v=self.screw(op);target=float(op.get('target',s['torque']));was=v[1]
        if not t['reads']:raise ValueError('Use a torque wrench')
        if not 0<target<=t['maxTorque']:raise ValueError(f"This wrench measures up to {t['maxTorque']} N·m")
        if v[2]>=target:return self.changed(screws=[s['id']],torque=round(v[2],1),click=True)
        want=clamp_at(s,target)
        # Run the screw down, then pull until the wrench clicks or the screw gives up. An elastic screw gets there in one go; one that
        # yields needs more turns than that, in small steps.
        while v[3]>0 and v[1]<want:
            left=threads.turns_for(want,s['turns'],s['clampPerTurn'],v[3],s['breakTurns'])-v[0]
            if want<=threads.flow(s['yield'],s['ultimate'],1-v[3]):self.run(s,v,left);break
            self.run(s,v,max(.004,left))
        if target==s['torque'] and v[3]==1:v[:]=RIGHT[s['id']]
        broke=v[3]==0;out=self.changed(screws=[s['id'],*self.settle(s,was)],torque=round(v[2],1),click=not broke and v[1]>=want*(1-1e-6))
        if broke:out['message']=f"The screw broke at about {s['ultimate']*s['nut']*s['diameter']*1e-3:.0f} N·m, before the wrench clicked"
        elif v[3]<1:out['message']='The screw has stretched'
        return out
    def do_remove(self,op):
        i=op.get('id')
        if i in SCREWS:
            v=self.screws[i]
            if v[0]>0 and v[3]>0:raise ValueError('Unscrew it first')
            v[:]=[0.,0.,0.,v[3]];return self.changed(screws=[i])
        if i not in PARTS:raise ValueError('No such part')
        if not self.on[i]:raise ValueError('It is already off')
        riders=[n for n in RIDES.get(i,()) if self.on[n]]            # they stay mounted on it and come off with it
        for p in [i,*riders]:
            for n in USERS.get(p,[]):
                if self.on[n] and rider(n)!=i:raise ValueError(f"Remove {PARTS[n]['name'].lower()} first")
        tight=[f for f in PARTS[i]['fasteners'] if self.screws[f][0]>0 and self.screws[f][3]>0]
        if tight:raise ValueError(f"{len(tight)} screw{'s' if len(tight)>1 else ''} still in: {SCREWS[tight[0]]['name'].lower()}")
        for n in [i,*riders]:self.on[n]=False
        self.kit.update(dict.fromkeys(riders,i));return self.changed(parts=[i,*riders])
    def do_fit(self,op):
        i=op.get('id');new=op.get('variant');bare=[]
        if i in SCREWS:
            if not self.on[SCREWS[i]['part']]:raise ValueError(PARTS[SCREWS[i]['part']]['name']+' is not fitted')
            if self.screws[i][0]>0 and self.screws[i][3]>0:raise ValueError('Unscrew the old one first')
            self.screws[i]=[0.,0.,0.,1.];self.tired.pop(i,None);return self.changed(screws=[i],message='New screw')
        if i not in PARTS:raise ValueError('No such part')
        if self.on[i]:raise ValueError('It is already fitted')
        if new is not None and (i,new) not in VARIANT:raise ValueError('No such version of this part')
        for n in PARTS[i]['needs']:
            if not self.on[n]:raise ValueError(f"Fit {PARTS[n]['name'].lower()} first")
        for n in USERS.get(i,[]):
            if self.on[n]:raise ValueError(f"Remove {PARTS[n]['name'].lower()} first")
        # The same part goes back on, worn and damaged as it is, unless a new one is asked for, another version is chosen, or the old one is lost.
        if op.get('new') or new not in(None,self.variant[i]) or self.harm.get(i,{}).get('kind')=='lost':
            self.variant[i]=new or self.variant[i];self.worn[i]=0.;self.harm.pop(i,None);self.smooth([i])
            self.tread_marks.pop(i,None);self.renew(i)
            bare=[n for n in RIDES.get(i,()) if self.kit.pop(n,None)]           # a new one comes without them
        riders=[n for n in RIDES.get(i,()) if self.kit.get(n)==i];self.on.update(dict.fromkeys([i,*riders],True))
        for n in [i,*riders]:self.kit.pop(n,None)
        for f in PARTS[i]['fasteners']:self.screws[f]=[0.,0.,0.,self.screws[f][3] if self.screws[f][3]>0 else 1.]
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
        if self.env:return 1.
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
    def members(self,name):
        """What carries the load of a joint, one after the other: clusters of screws, and for a link its tube and bracket.
        Each has a stiffness factor, free play (m), and the loads (N) at which it bends for good and at which it parts. None when the joint is open."""
        out=[];pins=planes(name)
        for (part,onto),ids in JOINED[name].items():
            if not self.on[part] or not self.on[onto]:
                if name.startswith('aero.'):continue            # nothing there to hold, but its neighbours on this joint stay put
                return None
            if part==onto and SCREWS[ids[0]]['head']=='nut':          # a lock nut on a thread that carries the load itself
                loose=sum(1-clip(self.screws[i][1]/(.3*CLAMP[i]),0.,1.) if self.holds(i) else 1. for i in ids)/len(ids)
                out.append(dict(kind='thread',part=part,ids=ids,stiff=1-.4*loose,play=BACKLASH*loose,bend=SCREWS[ids[0]]['yield'],strength=SCREWS[ids[0]]['ultimate']));continue
            clamp=want=hold=pull=push=0.;gap=0.
            for i in ids:
                s,v=SCREWS[i],self.screws[i];want+=CLAMP[i]
                if not self.holds(i):continue
                clamp+=v[1]
                grip=min(1.,v[0]/(.6*s['turns']))                 # threads in engagement
                shear_=.6*grip*(1. if v[3]>.5 else .5+v[3]);pull+=shear_*s['ultimate'];push+=shear_*s['yield']      # shear strength is about .6 of tensile strength
                hold+=grip;gap+=max(0.,s['turns']-v[0])*s['pitch']*1e-3
            if not hold:return None
            reach=self.reach(name,part,ids);r=clamp/want/reach;gap/=len(ids);whole=(1-.6*max(self.hurt(part),self.hurt(onto)))      # cracked or bent lugs hold less
            # Contact stiffness of rough faces rises with about the square root of pressure (Greenwood-Williamson gives a similar curve).
            # A bolt has .2 to .5 mm of room in its hole, taken up once friction no longer holds the joint.
            # Past friction the faces slide by the hole clearance and the bolts bear; they bend for good at their shear yield.
            out.append(dict(kind='bolts',part=part,ids=ids,stiff=clip(math.sqrt(r/.8),.04,1.),play=(.0004*reach*(1-r/.12) if r<.12 else 0.)+min(gap,.004),
                            bend=max(push*pins,STATIC_FRICTION*pins*clamp)*whole/reach,strength=pull*pins*whole/reach))
        if name.startswith('link'):
            n=int(name.split('.')[1]);k,i=divmod(n,5);p=f'{geo.LINK[i]}.{CORNERS[k]}'
            if self.harm.get(p,{}).get('kind')=='broken':return None
            # The engine stretches and buckles the tube (link_tube, link_set). It knows no tearing load in tension, so that limit stays with the joint.
            out.append(dict(kind='tube',part=p,ids=(),stiff=1.,play=0.,bend=math.inf,strength=self.tube(p)[1]))
            if name[5]=='i':
                p='pickup_'+p
                if self.harm.get(p,{}).get('kind')=='broken':return None
                # Two steel lugs bear on the bolt over their thickness.
                bear=2*MATERIALS['steel'][3]*LUG*(.014 if i<2 else .012)*(1-.6*self.hurt(p));out.append(dict(kind='bracket',part=p,ids=(),stiff=1.,play=0.,bend=bear,strength=1.7*bear))
        return out or None
    def reach(self,name,part,ids):
        """How much harder the air and the weight of a panel pull at the worst bolt that is left, against all of them. 1 while none is missing."""
        held=[i for i in ids if self.holds(i)]
        if len(held)==len(ids) or not held or not name.startswith('aero.'):return 1.
        lever=lambda l:engine.lever([x for i in l for x in SCREWS[i]['pos']],BOOK.box[part][1],.65e-3*SCREWS[l[0]]['diameter'])
        return max(1.,lever(held)/lever(ids))
    def joint(self,name):
        """Stiffness factor, free play (m), and the loads (N) at which the joint bends and parts: its members in series, so the weakest one decides."""
        if name=='aero.0':return [1.,0.,1e6,1e6]        # the shell is part of the tub
        e=self.members(name)
        if not e:return [0.,0.,0.,0.]
        strength=min(x['strength'] for x in e)
        return [round(min(x['stiff'] for x in e),5),round(sum(x['play'] for x in e),7),round(min(min(x['bend'] for x in e),strength),1),round(strength,1)]
    def friction(self,name):
        """Load in N that the clamped faces of a joint carry before they slide."""
        return min((STATIC_FRICTION*planes(name)*sum(self.screws[i][1] for i in ids if self.holds(i))/self.reach(name,part,ids) for (part,onto),ids in JOINED[name].items() if self.on[part] and self.on[onto] and (part!=onto or SCREWS[ids[0]]['head']!='nut')),default=math.inf)
    def installed_joint(self,name,state=None):
        state=self.joint(name) if state is None else state
        if name not in JOINED or not state[0]:
            return state
        friction=self.friction(name)
        if not math.isfinite(friction):return state
        preload=friction/(STATIC_FRICTION*planes(name))
        return [*state,preload,friction]
    def installed_joints(self):
        """Named joint states with the clamp and sliding force of the fitted screws, in N."""
        return {j:self.installed_joint(j) for j in JOINTS}
    def joints(self):return {j:self.joint(j) for j in JOINTS}
    def by_joint(self,loads):
        if isinstance(loads,dict):return loads
        flat=np.asarray(loads,float).ravel().tolist();n=len(flat)//len(JOINTS);return {j:flat[n*k:n*k+n] for k,j in enumerate(JOINTS)}
    def wear(self,loads,seconds):
        """Work the screws loose and tire them. `loads` maps a joint to a row, or is the flat array the engine returns.

        A row is (peak load N, summed slip m, separated) or, once the engine tells directions apart, those three and
        (lowest axial load, highest axial load, highest shear) in N, axial positive where it pulls the faces apart.
        A lone peak has no direction. It is read as an axial load and as a shear in turn, and as shear only up to what the joint holds at
        its proper torque: more would have made it slide, and the engine counts slides. A pin in double shear takes no axial load that way.
        Returns the joints that changed."""
        loads=self.by_joint(loads);touched=set()
        for name,row in loads.items():
            if name not in JOINED:continue
            peak,slip,gone=row[:3]
            if peak>0 or slip>0 or gone:a=self.loads.get(name,(0.,0.,0));self.loads[name]=(max(a[0],peak),a[1]+slip,a[2] or gone)
            if gone:
                if self.members(name):self.part_ways(name,peak);touched.add(name)
                continue
            if not(peak>0 or slip>0):continue
            told=len(row)>5;pins=planes(name);grip=STATIC_FRICTION*pins;most=slip
            low,high,shear=row[3:6] if told else (0.,0. if pins>1 else peak,peak);shear=abs(shear)
            for ids,nut,area,limit in sorted(CLUSTERS[name],key=lambda c:c[1]):
                held=[i for i in ids if self.holds(i)];n=len(held)
                if not n:continue
                move=most;reach=self.reach(name,SCREWS[ids[0]]['part'],ids)
                if not nut:
                    clamp=sum(self.screws[i][1] for i in held)/reach;faces=clamp-(1-threads.SHARE)*max(0.,high)
                    side=shear if told or slip>0 else min(shear,grip*sum(CLAMP[i] for i in ids))
                    slides=side>grip*max(0.,faces if told else clamp)*(1+1e-6) or high>0>=faces
                    # Faces that slide move by the hole clearance with each shake of the car.
                    move=slip if slip>0 else CLEARANCE*SHAKE*seconds*slides
                    if self.env and slides and clamp<LOOSE*sum(CLAMP[i] for i in ids):move=max(move,self.jolt(SCREWS[ids[0]]['onto'])*seconds)      # nothing holds it still between the peaks
                    most=max(most,move)
                    # Swing of the bolt load, and shear once the bolts bear on their holes. A tenth of the limit does nothing.
                    bear=reach*side/(pins*n*area) if slides else 0.
                    if ((high-low)*reach/(2*n*area)+2*bear)>.1*limit:
                        for i in held:
                            f=self.screws[i][1];swing=(threads.carried(f,high*reach/n)[0]-threads.carried(f,low*reach/n)[0])/(2*area)
                            self.tired[i]=d=self.tired.get(i,0.)+threads.used(math.sqrt(swing*swing+3*bear*bear),limit,SHAKE*seconds)
                            if d>=1:self.tired[i]=1.;self.screws[i][:]=[0.,0.,0.,0.];touched.add(name)
                if move<=0:continue
                for i in held:
                    s,v=SCREWS[i],self.screws[i]
                    if v[3]<=0:continue
                    back=threads.loosen(move,s['diameter'],s['lock'])*(1. if v[1]<.5*CLAMP[i] else .35)
                    if back<1e-7:continue
                    self.run(s,v,-min(back,v[0]))
                    if v[0]<=1e-9:v[:]=[0.,0.,0.,-1.]
                    touched.add(name)
        if any(loads[j][0]>100 for j in SHAFTS if j in loads):
            self.ran+=seconds
            # Gear teeth pit. The case bends under the tooth load, which crowds it onto one end of the teeth: KHb = 1 + c Fby/(2 Fm/b)
            # (ISO 6336-1) with c = 20 N/mm/um, 540 N/mm of face and 8 um of bending for the alloy case (estimate). Life falls with contact
            # stress to the power 13.2, so with KHb to the 6.6. Oil film thickness goes with viscosity to the power .7 (Dowson-Higginson).
            crowd=lambda stiff:1+20*8/stiff/(2*540)
            rate=seconds/GEAR_LIFE*(crowd(self.now('gear_case')['stiff'])/crowd(1.))**6.6/self.now('gear_oil_type')['viscous']**.7
            for g in GEARS:self.worn[g]=min(1.,self.worn[g]+rate)
        for a in ADJUST.values():
            # An unlocked thread creeps as its part shakes.
            if a['lock'] and a['kind']=='thread' and self.on[a['part']] and self.free(a['lock']):
                j=f"coil_top.{CORNERS.index(a['id'][6:])}" if a['id'].startswith('perch.') else SCREWS[a['lock']]['joint'];slip=loads[j][1] if j in loads else .0002*seconds
                # The tube of a link turns towards the end of its threads, and falls out there.
                link=a['id'].startswith('length_');way=1 if link else -1
                if slip>0:
                    self.stray(a['id'],clip(self.set[a['id']]+way*threads.loosen(slip,12.,'none')*(1 if link else 4),a['min'],a['max']));touched|={j} if j else set();self.crept=True
                    if link and self.set[a['id']]>=a['max']:self.tear(a['part']);self.fell.append(a['part']);touched.add('link_out.'+j.partition('.')[2])
        if self.env:
            for j in [j for j in touched if j.startswith('aero.')]:
                for p in {k[0] for k in JOINED[j]}:
                    if self.on[p] and not any(map(self.holds,MOUNTS[p])):self.tear(p);self.crept=True;self.fell.append(p)       # the wind has it
        if touched:self.cache=self.watched=None
        return {j:self.joint(j) for j in touched}

# ---------- the physical car ----------
GLASS={'window','windscreen','rear_window'}
ROUGH=[i for i in PARTS if kind_of(i) in('mirror','wheel_arch','headlight','rear_lights','roof','front_clam','rear_clam','door','arch','fin')]      # their damage only roughens the flow
# Brake torque of the standard engine at .8 bar (a design curve, peak 390 kW).
CURVE=((1000,300),(2000,380),(3250,440),(4500,490),(6000,540),(7500,496),(9000,410),(9800,300))
FRICTION_=(16.,.0024,1.5e-7)             # constant, per rpm, per rpm^2 (estimate for a 4 litre V8)
PAD_TEMP=(20.,200.,400.,600.,800.)
DAMPER_V=(0.,.025,.05,.10,.20,.40,.80,1.60)
def standard():
    """The cylinder of the delivered engine, which the design curve belongs to."""
    global STANDARD
    if not STANDARD:STANDARD=Assembly().cylinder(1)
    return STANDARD
def standard_bearings():
    """Friction in N m of the delivered crankshaft bearings at BEARING_RPM, which FRICTION_ belongs to, and the wear of a dry bearing."""
    global STANDARD_BEARINGS
    if not STANDARD_BEARINGS:
        car=Assembly();torque=[curve(r) for r in internals.BEARING_RPM];film,_=car.bearings(6.96,torque);dry,_=car.bearings(6.96,torque,dry=True)
        STANDARD_BEARINGS=[sum(b['torque'][j] for b in film.values()) for j in range(5)],[max(b['wear'][j] for b in dry.values()) for j in range(5)]
    return STANDARD_BEARINGS
STANDARD=STANDARD_BEARINGS=None
def curve(r):
    for (a,x),(b,y) in zip(CURVE,CURVE[1:]):
        if r<=b:return x+(y-x)*(r-a)/(b-a)
    return CURVE[-1][1]
def box_inertia(m,size):
    a,b,c=(x*x for x in size);return m/12*(b+c),m/12*(a+c),m/12*(a+b)
def balance(items):
    """Mass, centre and inertia about the centre of (mass, centre, size) boxes."""
    m=sum(i[0] for i in items) or 1e-6
    c=[sum(i[0]*i[1][k] for i in items)/m for k in range(3)];I=[0.]*6
    for q,p,s in items:
        x,y,z=(p[k]-c[k] for k in range(3));a=box_inertia(q,s)
        I[0]+=a[0]+q*(y*y+z*z);I[1]+=a[1]+q*(x*x+z*z);I[2]+=a[2]+q*(x*x+y*y);I[3]-=q*x*y;I[4]-=q*y*z;I[5]-=q*z*x
    return m,c,I

SMALL=tuple(i for i in PARTS if kind_of(i) in ('main_shell','rod_shell','thrust_washer','crank_seal','oil_jet','core_plug','oil_plug','head_dowel','cam_cover_gasket','timing_cover_gasket'))      # they used to be part of block, crank and covers
WEIGHED={f'{p}.{n}':(k,n) for n in range(1,9) for p,k in (('piston','piston'),('con_rod','rod'))}      # parts whose own mass counts
class Spec:
    """Works out every field of engine/spec.def from an assembly."""
    def __init__(self,car):
        self.a=car;self.v=car.set;self.out={};self.whole=lambda i:1-car.hurt(i)       # share of a part that damage has left
    def fitted(self,i):return self.a.on[i]
    def data(self,i,k,off=None):
        """Property k of the version of part i that is fitted, or `off` when the part is missing or this version has no such property."""
        if off is not None and not self.a.on[i]:return off
        d=VARIANT[i,self.a.variant[i]]['data'];return d[k] if off is None else d.get(k,off)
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
        for f in (self.suspension,self.tyres,self.aero,self.engine,self.drivetrain,self.brakes,self.electronics):f()
        rows=self.a.seals();self.out.update(seal_n=[float(len(rows))],seals=sum(rows,[])+[0.]*(168-7*len(rows)),panel_pull=[PULL.get(i,0.) for i in range(16)])
        return self.out
    def masses(self):
        a,v,o=self.a,self.v,self.out;groups={}
        for i,p in PARTS.items():
            if not a.on[i]:continue
            size,c=BOOK.box[i];b=p['body'].split('.');key='chassis' if b[0] in ('chassis','coil') else p['body']
            if i=='battery':c=[c[0],c[1],c[2]+v['battery_place']*1e-3]
            if i.startswith('wing') or i in ('gurney','endplate.l','endplate.r'):c=[c[0],c[1]+v['wing_height']*5e-4,c[2]+v['wing_setback']*1e-3]
            if i=='driver_seat':c=[c[0],c[1],c[2]+v['seat_slide']*1e-3]
            # With all its screws out a part lies loose, and has slid back and down a little (the distance is an estimate).
            if key=='chassis' and MOUNTS[i] and not any(map(a.holds,MOUNTS[i])):c=[c[0],c[1]-.02,c[2]-.04]
            groups.setdefault(key,[]).append((self.mass(i),c,size))
        ch=groups.setdefault('chassis',[])
        self.oil=.87*a.oil_litres();self.water=v['coolant']*1.05*a.tight('water')*a.sealed('water')*max(0.,1-3*a.hurt('radiator')) if a.on['radiator'] else 0.
        self.gear_oil=v['gear_oil']*.88*a.tight('gear_oil')*max(0.,1-3*a.hurt('gear_case')) if a.on['gear_case'] else 0.       # a cracked case leaks
        ch+=[(self.oil,[0,.17,-.79],[.3,.05,.45]),(self.water,[0,.22,.7],[.4,.2,2.6]),(self.gear_oil,[0,.17,-1.38],[.25,.05,.4]),((v['brake_fluid_front']+v['brake_fluid_rear'])*1.05e-3,[.08,.45,1.6],[.1,.1,.1])]
        m,c,I=balance(ch);o.update(mass=[m],com=c,inertia=I)
        litres=min(v['fuel'],self.data('fuel_tank','size',0.));o['fuel']=[litres*.745];o['tank_pos']=[0,.14+.0021*litres,-.36]
        o['driver_mass']=[80.];o['driver_pos']=[0,.42,.42+v['seat_slide']*1e-3]
        o['hull']=[-1.10,.055,-2.02+.30*a.hurt('crash_rear'),1.10,1.10,2.33-.30*a.hurt('crash_front')]      # a folded crash box leaves the car shorter
        o['torsion']=[self.data('tub','torsion',1e5)*(1-.7*a.hurt('tub'))*(1-.25*a.hurt('subframe_front')-.25*a.hurt('subframe_rear')-.15*a.hurt('roof'))*(.5+.25*a.joint('subframe.0')[0]+.25*a.joint('subframe.1')[0])]
        for n in ('upright_mass','wheel_mass','wheel_spin_inertia','wheel_diam_inertia','upright_com','upright_inertia','link_mass'):o[n]=[]
        for i,(x,s) in enumerate(((0,'r'),(3,'l'))):o['hull'][x]+=(2*i-1)*max(self.data('arch.'+a+s,'wide',0.) for a in 'fr')
        for k in range(4):
            g=groups.get(f'upright.{k}') or [(1.,[.9*(1-2*(k%2)),.343,1.4 if k<2 else -1.4],[.1,.3,.1])]
            m,c,I=balance(g);o['upright_mass'].append(m);o['upright_com']+=c;o['upright_inertia']+=I[:3]
            c=CORNERS[k];o['link_mass']+=[max(.05,self.mass(f'{l}.{c}')) for l in geo.LINK]
            # Rotating masses: thin rings and discs at their own radii, k^2 = (r1^2 + r2^2) / 2.
            m=spin=0.
            for i,r1,r2 in ((f'tyre.{c}',.343,.254),(f'rim.{c}',.254,.10),(f'disc.{c}',.19,.112),(f'bell.{c}',.108,.036),(f'hub.{c}',.074,.0)):
                q=self.mass(i);m+=q;spin+=q*(r1*r1+r2*r2)/2
            m+=v['balance.'+c]*1e-3 if a.on['rim.'+c] else 0.;m=max(m,.5);spin=max(spin,.005)
            o['wheel_mass'].append(m);o['wheel_spin_inertia'].append(spin);o['wheel_diam_inertia'].append(spin/2+m*.26**2/12)
        on=[i for i in (*(p for s in 'lr' for p in [*RIDES['head.'+s],'head_bolts.'+s] if kind_of(p) not in ('valve_spring','retainer','keeper','shim','tappet')),'block','crankshaft','head.l','head.r','cam_cover.l','cam_cover.r','sump','flywheel','clutch','gear_case','diff','intake_manifold','plenum','turbo.l','turbo.r','header.l','header.r','timing_cover','input_shaft','output_shaft','shifter','alternator','diff_carrier','crown_wheel')+tuple(f'gear.{g}' for g in range(1,8))+SMALL if a.on[i]]
        m,c,_=balance([(self.mass(i),BOOK.box[i][1],BOOK.box[i][0]) for i in on] or [(1.,[0,.3,-1],[.1]*3)]);o['engine_mass']=[m];o['engine_pos']=c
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
            o['spring_free'].append(SPRING_FREE[k//2])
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
            o['damper_gas'].append(v['damper_gas.'+c]*1e5*math.pi*.009**2 if a.on['damper.'+c] else 0.)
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
            # Bar stiffness acts at the drop links, .62 m from the centre line on the lower arms. The spec wants the equal-work rate at the coilovers.
            inner,outer,_,top,bottom,f=geo.corner(2*j);ratio=(.62-inner[0][0])/(outer[0][0]-inner[0][0])/(f*(top[1]-bottom[1])/math.dist(top,bottom))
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
        names=['radius','width','mu','load_sens','cornering','long','pressure','carcass_rate','temp_best','temp_width','temp','wear_rate','tread','gas_mass','balance','burst']
        o['tyre_flat_marks']=[]
        for n in names:o['tyre_'+n]=[]
        for k,c in enumerate(CORNERS):
            t='tyre.'+c;on=a.on[t];front=k<2;size=self.size(c);wide=size*(.265 if front else .305);d=lambda n:self.data(t,n)
            rim=self.data('rim.'+c,'width',.2);support=1+.9*(rim-(.241 if front else .292)*size)/.292;support*=self.data('rim.'+c,'stiff',.9)
            hub=self.data('upright.'+c,'stiff',.5)
            h=a.harm.get('rim.'+c,{});bad=0. if h.get('dent',0.)<=.004 and h.get('amount',0.)<=h.get('dent',0.)/FLANGE+.001 else a.hurt('rim.'+c);flat=a.harm.get(t,{}).get('kind')=='burst';p=v['pressure.'+c]*1e5*a.firm('valve.%d'%k,HELD)*max(0.,1-1.2*bad);      # a bent rim does not seal, but a dent up to 4 mm does, as in the engine
            T=v['blanket.'+c]
            row=(.3560 if front else .3570,wide,d('mu')*size**.09,.09,(19. if front else 23.5)*d('stiff')*support*(.9+.1*hub),(25. if front else 28.)*d('stiff'),p,(88e3 if front else 104e3)+3.*p*wide,
                 d('best'),d('width'),T,1.9e-11*d('wear'),(d('tread') if 'tread' in VARIANT[t,a.variant[t]]['data'] else .005)*(1-a.worn[t]),
                 (p+P0)*math.pi*(.343**2-.254**2)*wide*.8/(287*293),abs(v['balance.'+c]-40)*1e-3*.245+20*.004*bad,float(flat)) if on else \
                (.3560 if front else .3570,rim,1.2,0.,20.,20.,0.,4e5,20.,60.,20.,0.,.005,.02,.02,1.)      # nothing on the rim: the same as a burst tyre
            for n,x in zip(names,row):o['tyre_'+n].append(x)
            o['tyre_flat_marks'].extend(a.tread_marks[t] if on and t in a.tread_marks else [0.]*48)
    def aero(self):
        a,v,o=self.a,self.v,self.out;on=a.on;L,D,S,Gd=[0.]*16,[0.]*16,[0.]*16,[0.]*16;pos=[[0,.5,0] for _ in range(16)];m=[0.]*16
        # Downforce area is positive, m^2, stated at design height; close to the ground a surface gains (McCormick's image-vortex factor,
        # span 1.5 m), so the free-air value in the spec is smaller. Values are design estimates for this body.
        near=lambda h,g:1+g*(1-(16*h/1.5)**2/(1+(16*h/1.5)**2))
        def put(i,part,p,down,drag,side=0.,ground=0.):
            pos[i]=p;ok=part is None or on[part]
            h=a.hurt(part) if part else 0.;down*=1-h;drag=drag*(1+.8*h)+.006*h                    # torn edges stall and drag
            L[i],D[i],S[i],Gd[i]=(down/near(p[1],ground),drag,side,ground) if ok else (0.,0.,0.,0.);m[i]=self.mass(part) if part else 0.
        q=lambda p,n:self.data(p,n,0.)
        arch=lambda c:self.data('arch.'+c,'area',0.)*self.whole('arch.'+c)*shells.LOCAL      # wide arches meet the wind like the body they grow out of
        holes=sum(.035 for p in ('front_clam','rear_clam','door.l','door.r') if not on[p])+sum(.02 for p in ('windscreen','window.l','window.r','rear_window','roof') if not on[p])
        holes+=.06*(not on['floor'])+.03*(not on['diffuser'])+.02*(not on['splitter'])           # bare tubes and brackets under the car; a flat floor saves about that much (Hucho, estimates)
        holes+=.02*(a.hurt('windscreen')+a.hurt('rear_window')+a.hurt('window.l')+a.hurt('window.r'))+.004*sum(a.hurt(p) for p in ROUGH);tape=v['radiator_tape']/100
        duct=sum((q('brake_duct.'+c,'flow') if on['brake_duct.'+c] else 1.)*v['duct_shutter.'+c]/4-1 for c in CORNERS)*.0022
        cool=(q('radiator','area')-1)*.018+(q('oil_cooler','area')-1)*.006+sum(q(f'intercooler.{s}','cool')-1 for s in 'lr')*.004-.022*tape
        gap=.015*(1-a.firm('shell'))+.006*(1-a.firm('trim'))+.004*(1-a.firm('lights'))
        put(0,None,[0,.48,.05],-.10,.515+holes+duct+cool+gap+q('roof','drag'),1.75)
        reach=1+.09*(v['splitter_reach']-2);put(1,'splitter',[0,.075,2.27+.01*(v['splitter_reach']-2)],.17*q('splitter','lift')*reach,.022*q('splitter','drag')*reach,ground=1.)
        for i,(s,g) in enumerate((('l',1),('r',-1))):
            down=drag=0.;n=0
            for e in ('lower','upper'):
                id=f'canard_{e}.{s}'
                if on[id]:t,size=v[f'canard_angle_{e}.{s}'],q(id,'size');down+=.0014*t*size*self.whole(id);drag+=.00004*t*t*size;n+=self.mass(id)
            put(2+i,None,[1.0*g,.32,1.92],down,drag);m[2+i]=n
        put(4,'vents',[0,.74,1.72],.05*q('vents','lift'),.008*q('vents','drag'))
        put(5,'floor',[0,.06,-.10],.17,.024,ground=1.)
        ang=v['diffuser_angle'];stall=max(0.,ang-11)      # flow separates past about 11 degrees
        put(6,'diffuser',[0,.13,-1.86],.19*q('diffuser','lift')*(1+.07*(ang-9)-.05*stall**1.5),.024*q('diffuser','drag')*(1+.06*(ang-9)+.02*stall**2),ground=1.)
        wing=on['wing'] and (on['wing_post.l'] or on['wing_post.r']);t=v['wing_angle'];h=v['wing_height']*1e-3;z=[0,1.20+h,-1.95+v['wing_setback']*1e-3]
        # Finite wing: endplates raise the effective aspect ratio (Prandtl lifting line).
        area=q('wing','span')*q('wing','chord') if wing else 0.;plates=sum(q('endplate.'+s,'gain')*self.whole('endplate.'+s)*a.firm('endplate.'+s) for s in 'lr')/2
        aspect=(q('wing','span')/q('wing','chord')*(1+.35*plates)) if wing else 1.
        t-=6*(a.hurt('wing_post.l')+a.hurt('wing_post.r'))/2       # bent posts let the wing lean back
        cl=(.35+.052*t)*aspect/(aspect+2)*1.42*(1+1.2*h);cl=min(cl,1.55)
        put(7,'wing',z,area*cl,area*(.030+cl*cl/(math.pi*aspect*.85))+.004*plates,.06)
        m[7]+=sum(self.mass(p) for p in ('wing_post.l','wing_post.r','endplate.l','endplate.r'))
        flap=q('gurney','height') if wing else 0.;put(8,'gurney',[0,z[1]+.02,z[2]-.14],4.2*flap,1.1*flap)
        for i,(s,g) in enumerate((('l',1),('r',-1))):put(9+i,'skirt.'+s,[1.05*g,.07,0.],.034*clip((60-q('skirt.'+s,'seal')*v['skirt_gap.'+s])/26,0.,1.6),q('skirt.'+s,'drag'),ground=1.)
        # A wider tyre shows more of itself below the nose: 13 cm of it, at the drag coefficient .6 of a wheel in the open (Katz).
        tread=sum((self.size(c)-1)*shells.STANDARD_TYRE['f']*.13*.6 for c in ('fl','fr') if on['tyre.'+c])
        put(11,'front_clam',[0,.60,1.65],.03+q('front_clam','lift'),.012+q('front_clam','drag')+q('front_clam','edge')+arch('fl')+arch('fr')+tread)
        # What stands on the tail pushes it sideways where it stands. The middle of these forces lies further back with a long tail.
        behind=sum(max(0.,arch(b)-(1-shells.SHADOW)*min(arch(b),arch(f))) for f,b in (('fl','rl'),('fr','rr')));side=[(.02,.85,-1.30),(q('rear_clam','side'),.60,-2.05),(q('fin','side')*self.whole('fin'),1.20,-1.15)];whole=sum(x[0] for x in side)
        put(12,'rear_clam',[0,sum(x[0]*x[1] for x in side)/whole,sum(x[0]*x[2] for x in side)/whole],.02,.014+q('rear_clam','drag')+q('rear_clam','edge')+q('fin','drag')+behind,whole-.02)
        for n,i in ((11,('arch.fl','arch.fr')),(12,('arch.rl','arch.rr','fin'))):m[n]+=sum(map(self.mass,i))
        for i,(s,g) in enumerate((('l',1),('r',-1))):put(13+i,'door.'+s,[1.05*g,.55,.07],0.,.006+q('door.'+s,'edge'),.12)
        n=sum(on['mirror.'+s] for s in 'lr');put(15,None,[.99*(on['mirror.l']-on['mirror.r'])/max(n,1),.92,.33],0.,q('mirror.l','drag')+q('mirror.r','drag'));m[15]=self.mass('mirror.l')+self.mass('mirror.r')
        o.update(aero_n=[16.],aero_pos=sum(pos,[]),aero_lift=L,aero_drag=D,aero_side=S,aero_ground=Gd,aero_joint=[float(i) for i in range(16)],aero_mass=m)
    def cylinder(self,n):
        """What cylinder n makes at each speed of BASE_RPM as a share of the standard one, its compression ratio, and the laws' answer in full."""
        a,v=self.a,self.v;s='l' if n%2 else 'r'
        if not a.on[f'piston.{n}'] or not a.on['head_gasket.'+s]:return [0.]*16,0.,None
        gap=v[f'plug_gap.{n}'];spark=1-1.1*max(0.,gap-.75)**2*4-.8*max(0.,.6-gap)**2;made=a.cylinder(n,(P0+self.boost*1e5)/(P0+.8e5))
        if not all(a.on[f'{p}.{n}'] for p in ('con_rod','rod_cap','wrist_pin','plug','coil','injector')):return [0.]*16,0.,made
        k=clip(spark,0,1)*(1+.004*(8-self.data(f'plug.{n}','heat')))*a.firm(f'cylinder.{n}',GAS)
        return [k*max(0.,x/y) for x,y in zip(made['work'],standard()['work'])],a.compression(n),made
    def engine(self):
        a,v,o=self.a,self.v,self.out;on=a.on
        q=lambda p,n,off=0.:self.data(p,n,off)
        gate=sum((1+.04*v['wastegate.'+s])*(.5+.5*a.firm('wastegate.'+s)) if on['wastegate.'+s] else .45 for s in 'lr')/2
        turbo=[q('turbo.'+s,'max',0.) for s in 'lr'];self.boost=(min(v['map_boost']*gate,sum(turbo)/2))*a.charged()
        # Without its gasket a manifold flange leaks: boost behind the turbochargers, or the gas that should drive them (estimates).
        self.boost*=math.prod(.88 for i in ('intake_gasket.l','intake_gasket.r') if not on[i])*math.prod(.92 for i in ('header_gasket.l','header_gasket.r') if not on[i])
        pressure=1+.05*v['fuel_pressure'];flow=q('fuel_pump','flow')*q('fuel_filter','flow')*math.sqrt(max(.1,pressure))*a.tight('fuel')
        injector=sum(q(f'injector.{n}','flow') for n in range(1,9))/8
        self.mixture=v['map_mixture']/(1+.02*v['fuel_pressure'])
        parts=[self.cylinder(n) for n in range(1,9)];firing=[sum(p[0][j] for p in parts)/8 for j in range(16)];ratios=[p[1] for p in parts]
        o['compression_ratio']=ratios;o['spark_trim_deg']=[v['map_ignition']]
        low=high=0.
        for p,w in [('air_filter.l',.5),('air_filter.r',.5),('header.l',.5),('header.r',.5),('downpipe.l',.5),('downpipe.r',.5),('turbo.l',.5),('turbo.r',.5),('plenum',1),('throttle_body',1),('exhaust',1)]:
            if on[p]:low+=w*q(p,'low');high+=w*q(p,'high')
        peak=1-.12*a.hurt('exhaust')                       # a crushed pipe holds the gas back
        spark=1-.0010*(v['map_ignition']-1)**2+.001;lam=1-2.6*(self.mixture-.86)**2
        # Without its turbochargers the engine breathes at atmospheric pressure: about half the torque.
        health=all(on[f'main_cap.{i}'] for i in range(1,6))*a.firm('chain',HELD)*math.prod(a.cam_share(s) for s in 'lr')
        health*=self.whole('head_gasket.l')*self.whole('head_gasket.r')*self.whole('crankshaft');missing=[p for p in FIRING if not on[p]]
        if missing or not a.firm('battery')>.2 or not a.firm('starter')>.2:health=0.      # it cannot be started
        capacity=1.14*injector*flow
        # A tappet slides under the mean force of its cam: its share of the friction, against that of the standard springs.
        made=[p[2] for p in parts if p[2]];base=standard()['cam_force'];rub=[sum(m['cam_force'][j] for m in made)/8/base[j] if made else 1. for j in range(3)]
        springs=rub[1]
        slack=abs(v['belt_tension']);belt=a.firm('belt') if on['drive_belt'] else 0.
        fr=[FRICTION_[0]+1.2*(q('alternator','drag')-1)+.8*(q('water_pump','drag')-1)+.35*max(0.,v['belt_tension']),FRICTION_[1]*(springs*.3+.7)+1.6e-4*max(0.,v['oil_level']-9),FRICTION_[2]]
        o['torque_rpm']=[float(r) for r in BASE_RPM];o['torque_nm']=[];made_nm=[]
        power=max(curve(r)*r for r in BASE_RPM)
        for j,r in enumerate(BASE_RPM):
            x=clip((r-1500)/6500,0.,1.15);t=curve(r)*(1+low*(1-x)+high*x)*peak*firing[j]*spark*lam
            need=t*r/power*(P0+self.boost*1e5)/(P0+.8e5)
            if need>capacity:t*=capacity/need                 # fuel runs short at high power
            made_nm.append(t)
        self.bearings(made_nm,fr)
        for r,t in zip(BASE_RPM,made_nm):
            # Brake torque: extra drag from springs, belt, pumps and bearings comes off.
            o['torque_nm'].append(max(0.,t-(fr[0]-FRICTION_[0])-(fr[1]-FRICTION_[1])*r) if t>0 else 0.)
        time=sum(q('turbo.'+s,'time',.3)+q('header.'+s,'time') for s in 'lr')/2+q('plenum','time')+sum(q('intercooler.'+s,'drop') for s in 'lr')/2+.12*sum(not on['header_gasket.'+s] for s in 'lr')
        o.update(boost_ref=[.8e5],boost_max=[max(0.,self.boost)*1e5],boost_time=[time],boost_rpm=[sum(q('turbo.'+s,'rpm',9000) for s in 'lr')/2])
        spin=q('crankshaft','inertia')+q('crank_pulley','inertia')+q('flywheel','inertia')+q('clutch','inertia')+sum(.5*slide+pin+self.mass(f'rod_cap.{n}') for n in range(1,9) for slide,pin in [a.moving(n)])*.043**2
        o['crank_inertia']=[max(spin,.02)];o['engine_friction']=fr;o['idle']=[v['map_idle']+60*abs(injector-1)];o['limiter']=[v['map_limiter']]
        o['valve_hit_rpm']=[min([x for x in m['hit_rpm'] if x>0],default=0.) if m else 0. for *_,m in parts];o['ring_scuff']=[(m['scuff_rate'][0]+.01*sum(on[f'ring_top.{n}'] and not on[f'pin_clip.{n}{e}'] for e in 'fr')) if m else 0. for n,(*_,m) in enumerate(parts,1)]      # a wrist pin without its clip walks into the bore (estimate)
        o['rod_open_rpm'],o['rod_break_rpm']=[[m[k][0] if m and on[f'con_rod.{n}'] else 0. for n,(*_,m) in enumerate(parts,1)] for k in ('rod_open_rpm','rod_break_rpm')]
        o['valve_burn']=[m['burn_rate'][0] if m else 0. for *_,m in parts]
        o['throttle_map']=[0.,v['map_pedal25']/100,v['map_pedal50']/100,v['map_pedal75']/100,1.];o['throttle_time']=[q('throttle_body','time',.2)]
        # Fuel per joule at the crank: 270 g/kWh at lambda .86, less when leaner.
        o['bsfc']=[7.5e-8*(.86/self.mixture)/max(.3,lam*spark)];o['mixture']=[1/self.mixture]        # fuel supplied over the chemically correct amount
        pump=q('water_pump','flow')*(belt if a.variant['water_pump']!='electric' else 1.)*a.tight('water')*a.sealed('water')*(1-.03*max(0.,-v['belt_tension']))
        o['coolant_mass']=[self.water]
        o['cool_area']=[.24*q('radiator','area')*self.whole('radiator')*(1-v['radiator_tape']/100)*2.6*pump*q('thermostat','open',.4)*(.85+.15*a.firm('water_fan'))]
        o['oil_mass']=[self.oil*q('oil_filter','flow')];o['oil_area']=[.23*q('oil_cooler','area')*self.whole('oil_cooler')*v['oil_thermostat']/100*(on['oil_cooler_lines'])]
        o['intercooler']=[clip(.70*sum(q('intercooler.'+s,'cool')*self.whole('intercooler.'+s) for s in 'lr')/2*(.6+.4*a.firm('intercooler'))*max(1.,self.data('roof','cool',1.)),0.,.92)]
        o['engine_health']=[clip(health,0.,1.)*(.6+.4*a.firm('ecu',HELD))]
        rates=[self.data(f'engine_mount.{i}','rate',0.) for i in range(1,5)];o['mount_rate']=rates if COUNT['mount_rate']==4 else [sum(rates)/4]      # front left, front right, rear left, rear right
        o['mount_pos']=sum((list(PARTS[f'engine_mount.{i}']['pos']) for i in range(1,5)),[]);o['intercooler_effectiveness']=o['intercooler']
    def bearings(self,torque,fr):
        """Friction, wear and oil supply of the crankshaft bearings under these torques at BASE_RPM."""
        a,o=self.a,self.out;at=[float(np.interp(r,BASE_RPM,torque)) for r in internals.BEARING_RPM];base,dry=standard_bearings();o['bearing_dry']=dry
        if not a.on['crankshaft']:o['bearing_wear']=[0.]*130;a.gallery=None;return
        both=[a.bearings(self.oil/.87,at,T) for T in internals.OIL_HOT];runs=[x for x,_ in both];a.gallery=both[0][1];o['bearing_wear']=[x for run in runs for b in internals.BEARINGS for x in run[b]['wear']]
        more=[sum(b['torque'][j] for b in runs[0].values())-base[j] for j in range(5)]
        if max(map(abs,more))>1e-9:
            slope,rest=np.polyfit(internals.BEARING_RPM,more,1);fr[0]=max(1.,fr[0]+float(rest));fr[1]=max(0.,fr[1]+float(slope))
        # Thrust washers without .03 mm of play when warm are pressed on by the block and crank, 1e8 N/m (estimate), and rub at .1 on 37 mm.
        play=a.end_float();fr[0]+=.1*.0375*1e8*max(0.,.03-play)*1e-3
        # A crank that can walk is pushed by the clutch and rubs its webs on the middle bearing: gone in fifty hours with .1 mm too much, in under an hour without a washer (estimate).
        if play>.20:
            for T in (0,65):
                for j in range(5):o['bearing_wear'][T+10+j]+=(play-.20)/.1/180000*(20. if play>1 else 1.)
    def drivetrain(self):
        a,v,o=self.a,self.v,self.out;q=lambda p,n,off=0.:self.data(p,n,off)
        have=[g for g in range(1,8) if a.on[f'gear.{g}']];o['gears']=[7.];last=[q(f'gear.{g}','ratio') for g in range(1,8)]
        o['ratio']=[0.]+last;o['final']=[q('crown_wheel','ratio')]      # index 0 is neutral
        level=v['gear_oil'];starve=max(0.,1.6-self.gear_oil/.88)
        o['drive_efficiency']=[clip(.90+.030*(1-q('gear_oil_type','drag',1.6))-.012*max(0.,level-3)-.05*starve-.01*(7-sum(a.firm(f'gear.{g}') for g in range(1,8)))-.05*(1-a.firm('gears'))-.0125*max(0.,sum(a.worn[g] for g in GEARS)/7-.2),.4,.97)]        # pitted teeth lose about 1 % more
        o['gear_inertia']=[.012+.0012*len(have)]
        o['clutch_torque']=[q('clutch','torque')*a.gripped()];slow=1/(.25+.75*a.firm('shift'))
        o['shift_up_time']=[q('shifter','up',.5)*slow];o['shift_down_time']=[q('shifter','down',.6)*slow]
        o['shift_up_rpm']=[99999.]+[v[f'map_up.{g}'] for g in range(1,7)]+[99999.];o['shift_down_rpm']=[0.,0.]+[v[f'map_down.{g}'] for g in range(2,8)];o['blip']=[v['map_blip']/100]
        o['shaft_rate'],o['shaft_strength']=[],[]
        for s in 'lr':
            d=lambda n:self.data('drive_shaft.'+s,n);r=d('r');J=math.pi/2*r**4;m=d('material')
            tau={'chromoly':760e6,'titanium':550e6}[m]          # hardened shear strength
            o['shaft_rate'].append(shear(m)*J/d('length')*(a.on['drive_shaft.'+s]));o['shaft_strength'].append(tau*J/r*(a.on['drive_shaft.'+s]))
        faces=q('diff_plates','plates');oil=q('gear_oil_type','viscous',1.)
        # Preload: a disc spring of 5.2 kN/mm on the plate stack, friction .10, mean radius 38 mm.
        o['diff_preload']=[v['diff_preload']*5200*.10*.038*faces/2*2];o['diff_power']=[q('diff','power')*faces/8];o['diff_coast']=[q('diff','coast')*faces/8];o['diff_viscous']=[35*oil*faces/8]   # slope of the plates' breakaway, N m s/rad
        if a.on['diff'] and not q('diff','power') and not q('diff','coast'):o['diff_preload'],o['diff_viscous']=[0.],[0.]        # open: no plates to press together
        if 'spool' in VARIANT['diff',a.variant['diff']]['data'] and a.on['diff']:o['diff_preload'],o['diff_power'],o['diff_coast'],o['diff_viscous']=[4000.],[1.],[1.],[900.]      # one solid piece
    def brakes(self):
        a,v,o=self.a,self.v,self.out;q=lambda p,n,off=0.:self.data(p,n,off)
        pedal=a.on['pedal_box']*a.on['balance_bar'];o['pedal_force']=[900.*v['brake_booster']/100*a.firm('pedals')*pedal];o['pedal_ratio']=[5.2+.35*(v['pedal_hole']-2)]
        o['balance_bar']=[clip(.47+.022*v['balance_bar'],.1,.9)]
        o['master_area']=[math.pi/4*q('master_'+n,'bore',.0206)**2 for n in ('front','rear')]
        swell=[sum(q('brake_hose.'+c,'swell',1.) for c in p)/2 for p in (CORNERS[:2],CORNERS[2:])];o['line_volume']=[(5.5e-5,8.5e-5)[i]*(1+.25*swell[i]) for i in (0,1)]
        o['brake_time']=[.055+.035*sum(swell)/2]
        for n in ('piston_area','pad_radius','pad_mu','disc_mass','disc_area','duct_flow','pad_depth','brake_air','pad_wear_factor','disc_specific_heat','disc_density'):o[n]=[]
        o['pad_temp']=list(PAD_TEMP)
        for k,c in enumerate(CORNERS):
            pads=[p for p in (f'pad_inner.{c}',f'pad_outer.{c}') if a.on[p]];cal='caliper.'+c;disc=a.on['disc.'+c]
            circuit='front' if k<2 else 'rear'
            # Piston area of one bank: line pressure times this area presses each of the two pads, so the torque is 2 mu p A r. Without one of its pads the caliper cannot clamp.
            bores=q(cal,'bores',());o['piston_area'].append(math.pi/4*sum(b*b for b in bores)*(len(pads)==2)*disc*(1-.5*a.hurt('disc.'+c))*a.firm(f'caliper.{k}')*(.7+.3*a.firm(f'bell.{k}',HELD))*(.5+.5*a.firm(f'pad.{k}')))
            r=q('disc.'+c,'radius',.18);o['pad_radius'].append(r-.028)
            mus=[self.data(p,'mu') for p in pads] or [(0.,)*5];o['pad_mu']+=[sum(x)/len(mus) for x in zip(*mus)]
            o['pad_wear_factor'].append(sum(q(p,'wear',1.) for p in pads)/len(pads) if pads else 1.)
            material=MATERIALS['carbon ceramic' if a.variant['disc.'+c]=='ceramic' else 'iron']
            density=material[0];o['disc_density'].append(density);o['disc_specific_heat'].append(material[4])
            # Two swept faces lose thickness; the remaining mass sets inertia and heat capacity.
            gone=2*math.tau*(r-.028)*.052*a.worn['disc.'+c]*q('disc.'+c,'spare',0.)
            o['disc_mass'].append(max(.5,self.mass('disc.'+c)-density*gone));o['disc_area'].append(2*math.pi*(r*r-.112**2)*q('disc.'+c,'area',.1)*2.2)   # both faces and the vanes
            duct=(q('brake_duct.'+c,'flow')*self.whole('brake_duct.'+c) if a.on['brake_duct.'+c] else .5)*(.4+.6*a.firm(f'duct.{k}'));o['duct_flow'].append(duct*(.1+.9*v['duct_shutter.'+c]/4))
            depth=min([PAD_DEPTH*(1-a.worn[p]) for p in pads] or [0.]);o['pad_depth'].append(depth)
            low=clip(1-v['brake_fluid_'+circuit]/45,0.,1.)
            sealed=min(a.firm(f'fluid.{k}',HELD),a.firm('fluid.'+circuit,HELD)) if a.on[f'brake_hose.{c}'] and a.on['brake_line_'+circuit] and a.on['master_'+circuit] else 0.
            o['brake_air'].append(clip(max(low,1-sealed),0.,1.))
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

# ---------- inspection ----------
CROOKED=6.                                # degrees of toe
BORE=.086;COMPRESSION,FIRING_PRESSURE=12e5,100e5       # m; Pa over the piston when the starter turns the engine, and at full power (estimates)
WAYS=((0,0),(1,0),(-1,0),(0,1),(0,-1))           # standing still, and 1 g to each side, forwards and backwards
def unsupported(self,s,joints):
    """Joints between the wheels, the engine, the steering and the tub that cannot carry their weight and 1 g."""
    out=[];total=G*(s['mass'][0]+s['fuel'][0]+s['driver_mass'][0]+sum(s['upright_mass'])+sum(s['wheel_mass'])+sum(s['link_mass']))
    load=[total*x for x in (.21,.21,.29,.29)];patch=[[s['wheel_pos'][3*k],0.,s['wheel_pos'][3*k+2]] for k in range(4)]
    push=lambda n,p:[([n*x,n,n*z],p) for x,z in WAYS]                   # from the road
    hang=lambda m,p:[([m*G*x,-m*G,m*G*z],p) for x,z in WAYS]
    both=lambda *c:[list(x) for x in zip(*c)]
    centre=lambda i:BOOK.box[i][1];mass=lambda *ids:sum(VARIANT[i,self.variant[i]]['mass'] for i in ids if self.on[i])
    def refuse(part,text):out.append(dict(level='stop',part=part,text=text))
    def hold(ids,cases,what):
        """Can these screws carry the cases?"""
        first=SCREWS[ids[0]];part=first['part']
        if not self.on[part] or not self.on[first['onto']]:return
        held=[SCREWS[i] for i in ids if self.holds(i)]
        if statics.support([q['pos'] for q in held],[.6*q['yield']*min(1.,self.screws[q['id']][0]/(.6*q['turns'])) for q in held],[.65e-3*q['diameter'] for q in held],cases)>1:
            refuse(part,f"{PARTS[part]['name']}: {len(held)} of {len(ids)} {first['name'].lower()}s hold, too few to carry {what}")
    def through(name,cases,what):
        for ids,nut,_,_ in CLUSTERS[name]:
            if not nut:hold(ids,cases,what)
    for k,c in enumerate(CORNERS):
        road=both(push(load[k],patch[k]))
        through(f'wheel.{k}',road,'the wheel');through(f'hub.{k}',road,'the wheel')
        grip=load[k]*s['tyre_radius'][k]/s['pad_radius'][k]
        through(f'caliper.{k}',[[([0.,y*grip-mass('caliper.'+c)*G,0.],centre('caliper.'+c))] for y in (1,-1)],'the braking force')
        for i,l in enumerate(geo.LINK):
            for e in('in','out'):
                # A lower link sees up to about twice the wheel load in braking.
                if self.on[f'{l}.{c}'] and joints[f'link_{e}.{5*k+i}'][3]<2*load[k]:refuse(f'{l}.{c}',PARTS[f'{l}.{c}']['name']+(' is not attached' if joints[f'link_{e}.{5*k+i}'][3]<=0 else ' is held too weakly to carry the wheel'))
            # The tie rod only steers; it carries about as much as the wheel's own load at the most.
            if self.on[f'{l}.{c}'] and self.harm.get(f'{l}.{c}',{}).get('kind')!='broken' and self.tube(f'{l}.{c}')[0]<(1 if i==4 else 2)*load[k]:refuse(f'{l}.{c}',PARTS[f'{l}.{c}']['name']+' is bent too far to carry the wheel')
        if self.on['damper.'+c] and min(joints[f'coil_{e}.{k}'][3] for e in('top','bottom'))<2*load[k]:refuse('damper.'+c,PARTS['damper.'+c]['name']+' is held too weakly to carry the car')
        if k>1 and self.on['drive_shaft.'+'lr'[k-2]] and min(joints[f'shaft.{k-2}'][3],joints[f'shaft.{k}'][3])<=0:refuse('drive_shaft.'+'lr'[k-2],PARTS['drive_shaft.'+'lr'[k-2]]['name']+' is not fastened')
    motor=s['engine_mass'][0];at=s['engine_pos']
    through('subframe.0',both(push(load[0],patch[0]),push(load[1],patch[1])),'the front of the car')
    through('subframe.1',both(push(load[2],patch[2]),push(load[3],patch[3]),hang(motor/2,[0,.29,-1.24])),'the rear of the car')
    mounts=[i for i in range(4) if self.on[f'engine_mount.{i+1}'] and joints[f'engine_mount.{i}'][3]>0]
    # Rubber mounts hold no moment, so at least three have to stand around the centre of the engine.
    if statics.support([PARTS[f'engine_mount.{i+1}']['pos'] for i in mounts],[.6*joints[f'engine_mount.{i}'][2] for i in mounts],[0.]*len(mounts),both(hang(motor,at)))>1:
        refuse('block',f'The engine hangs on {len(mounts)} of 4 mounts, too few to carry it')
    box=('gear_case','diff','input_shaft','output_shaft','shifter','diff_carrier','crown_wheel',*GEARS)
    through('gearbox.0',both(hang(mass(*box),centre('gear_case'))),'the gearbox');through('diff.0',both(hang(mass('diff','diff_carrier','crown_wheel','diff_plates'),centre('diff'))),'the differential')
    # In a 1 g corner the tie rods pull with about a quarter of the front axle's load: trail over steering arm.
    pull=.25*(load[0]+load[1]);through('rack.0',[[([x*pull,-mass('rack')*G,0.],centre('rack'))] for x in (1,-1)],'the steering force')
    hold(SYSTEM['column'],[[([x*300.,y*300.-mass('steering_column','steering_wheel')*G,0.],centre('steering_wheel'))] for x,y in WAYS],"the driver's pull")
    for k,side in enumerate('lr'):
        if self.on['head.'+side] and self.seal(k)<COMPRESSION*math.pi/4*BORE**2:refuse('head.'+side,PARTS['head.'+side]['name']+' is loose. The engine has no compression')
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
def current(self):
    """Electric current the car uses, what the alternator gives (A), and how many minutes the battery lasts alone. Consumer currents are estimates."""
    on=self.on;use=18.+12.*on['headlight.l']+16.*on['radiator_fan']+(14. if self.variant['fuel_pump']=='twin' else 9.)+(25. if self.variant['water_pump']=='electric' else 0.)
    give=dict(standard=150.,small=90.)[self.variant['alternator']]*.7*on['alternator']*on['drive_belt']*self.firm('belt')*(not self.free('drive_belt.tensioner'))        # hot, at medium speed
    return use,give,60*self.now('battery')['hours']/use*on['battery']
Assembly.unsupported,Assembly.seal,Assembly.leaks,Assembly.effect,Assembly.current=unsupported,seal,leaks,effect,current
def brake_share(s):
    """Front share of brake torque with pads at 300 C and no wheel locked."""
    t=[]
    for k in range(4):
        a=k//2;rod=s['pedal_force'][0]*s['pedal_ratio'][0]*(s['balance_bar'][0] if a==0 else 1-s['balance_bar'][0])
        mu=np.interp(300.,s['pad_temp'],s['pad_mu'][5*k:5*k+5]);t.append(2*mu*rod/s['master_area'][a]*s['piston_area'][k]*s['pad_radius'][k]*(1-s['brake_air'][k]))
    return sum(t[:2])/max(1e-9,sum(t)),[float(x) for x in t]
def rated_output(s):
    """Peak kW and N m at the reference inlet temperature and commanded boost."""
    rpm=np.asarray(s['torque_rpm'])
    charge=(P0+s['boost_max'][0])/(P0+s['boost_ref'][0])*s['engine_health'][0]*min(1.,s['mixture'][0])
    a,b,c=s['engine_friction'];drag=a+rpm*(b+rpm*c)
    curve=(np.asarray(s['torque_nm'])+drag)*charge-drag
    limit=min(s['limiter'][0],rpm[-1])
    if limit<rpm[0]:return 0.,0.
    knots=np.r_[rpm[rpm<limit],limit]
    torque=np.interp(knots,rpm,curve)
    power=max(knots*torque)
    # On a descending linear torque segment, speed times torque peaks inside it.
    for r,q,t,u in zip(knots,knots[1:],torque,torque[1:]):
        if u<t:
            slope=(u-t)/(q-r);peak=.5*(r-t/slope)
            if r<peak<q:power=max(power,peak*(t+slope*(peak-r)))
    return max(0.,power*math.pi/30e3),max(0.,max(torque))

def inspect(self,*,spec=None,joints=None):
    """What a mechanic would find: faults, and the measured set-up sheet. `ready` is false when the car cannot roll, steer or run."""
    stop,warn=[],[];name=lambda i:PARTS[i]['name']
    for i in VITAL+[p for p in FIRING if p not in VITAL]:
        if not self.on[i]:stop.append(dict(level='stop',part=i,text=self.fault(i) if i in self.harm else name(i)+' is missing'))
    for i in PARTS:
        if not self.on[i] and i not in VITAL and i not in FIRING:warn.append(dict(level='warn',part=i,text=self.fault(i) if i in self.harm else name(i)+' is not fitted'))
    for i,h in self.harm.items():
        if self.on[i]:bad=h['kind'] in('burst','broken') and kind_of(i) not in GLASS;(stop if bad else warn).append(dict(level='stop' if bad else 'warn',part=i,text=self.fault(i)))
    for i,p in PARTS.items():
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
        if self.worn[i]>.7:warn.append(dict(level='warn',part=i,text=f"{p['name']} is {self.worn[i]:.0%} worn"))
    s=self.spec() if spec is None else spec
    j=self.installed_joints() if joints is None else joints
    sheet={}
    for i in ('steering_column','rack'):
        if j[{'steering_column':'column.0','rack':'rack.0'}[i]][3]<=0 and self.on[i]:stop.append(dict(level='stop',part=i,text='The steering is not connected'))
    weak=self.unsupported(s,j);stop+=weak
    try:sheet=statics.measure(s,j)
    except (ValueError,np.linalg.LinAlgError) as e:
        if not weak:stop.append(dict(level='stop',part=None,text=str(e)))
    warn+=self.leaks()
    need,give,minutes=self.current()
    if give<need:warn.append(dict(level='warn',part='alternator',text=f'The alternator gives {give:.0f} A and the car uses {need:.0f} A. The battery lasts {minutes:.0f} minutes'))
    for k,c in enumerate(CORNERS):
        # The outer face of the tyre against the edge of the arch, both measured from the middle of the car.
        front=k<2;clam='front_clam' if front else 'rear_clam';over=geo.HALF_TRACK+self.set['spacer.'+c]*1e-3+s['tyre_width'][k]/2-shells.LIMIT['front' if front else 'rear']
        if self.on['arch.'+c]:over-=self.now('arch.'+c)['wide']
        if self.on[clam] and self.on['tyre.'+c] and self.on['rim.'+c] and over>1e-6:
            stop.append(dict(level='stop',part='arch.'+c,text=f"The {geo_place(c)} tyre stands {over*1000:.0f} mm too far out and cuts into its arch. Fit the wide arch, a thinner spacer or a narrower rim"))
        # Past this slip angle a tyre has lost its peak grip, so a wheel this crooked drags all the time.
        if sheet and abs(sheet['toe'][k])>CROOKED:stop.append(dict(level='stop',part='rim.'+c,text=f"The {geo_place(c)} wheel points {abs(sheet['toe'][k]):.0f} degrees {'in' if sheet['toe'][k]>0 else 'out'}"))
    for n,x in enumerate(s['valve_hit_rpm'],1):
        if x!=1:continue
        q=next((f'{n}{v}' for v in VALVES if self.on[f'valve.{n}{v}'] and self.held(f'{n}{v}')<0),None)
        warn.append(dict(level='warn',part=f'valve.{q}' if q else f'piston.{n}',text=f"{PARTS['valve.'+q]['name']} hangs loose in its guide. It will drop on the piston" if q else f'Cylinder {n}: the engine binds when it is turned by hand, because a valve touches the piston'))
    if self.gallery:
        oil=self.gallery;sheet['oil_pressure']=[x*1e-5 for x in oil['pressure']]
        if min(oil['supply_main']+oil['supply_rod'])<.8:warn.append(dict(level='warn',part='oil_pump',text='The crankshaft bearings do not get enough oil and will seize'))
    if s['fuel'][0]<=0:stop.append(dict(level='stop',part='fuel_tank',text='There is no fuel'))
    if not stop and (s['engine_health'][0]<.05 or max(s['torque_nm'])<=0):stop.append(dict(level='stop',part='block',text='The engine will not run'))
    for k,c in enumerate(CORNERS):
        if s['brake_air'][k]>.05:warn.append(dict(level='warn',part='caliper.'+c,text=f"Air in the {geo_place(c)} brake"))
    share,_=brake_share(s);kw,torque=rated_output(s);q=.5*1.2*(250/3.6)**2
    h=s['aero_pos'][1::3];down=[l*(1+g*(1-(16*y/1.5)**2/(1+(16*y/1.5)**2))) for l,g,y in zip(s['aero_lift'],s['aero_ground'],h)];z=s['aero_pos'][2::3];front=sum(d*(1.4+p)/2.8 for d,p in zip(down,z))
    sheet.update(battery_minutes=minutes,brake_front=share,power_kw=kw,torque_nm=torque,downforce_250=[q*front,q*(sum(down)-front)],drag_area=sum(s['aero_drag']),
                 gear_speed=[s['limiter'][0]*math.pi/30/(r*s['final'][0])*.343*3.6 if r and s['final'][0] else 0. for r in s['ratio'][1:8]],fuel_litres=s['fuel'][0]/.745)
    sheet={k:[round(x,4) for x in v] if isinstance(v,list) else round(float(v),4) for k,v in sheet.items()}
    # Force limits shown for the selected screw's entire joint, in newtons.
    sheet['joint_forces']={name:row[4:] for name,row in j.items() if len(row)==6}
    return dict(ready=not stop,problems=stop+warn,sheet=sheet)
from builds import BUILDS,do_build,listed
Assembly.do_build=do_build
from parts.book import PLACE
def geo_place(c):return PLACE[c]
Assembly.inspect=inspect
def catalogue():
    """All records. The first call puts the screws on the drawn metal (parts/placing.py), about a second."""
    if not hasattr(BOOK,'solids'):
        from parts.placing import place
        BOOK.solids=place(BOOK)
    return dict(BOOK.json(),builds=listed(),paint=paint.options())
def joint_array(joints):
    """Joint states in the order of engine/joints.def, ready for the engine."""
    rows=[joints[j] for j in JOINTS]
    if any(len(row)==6 for row in rows):
        rows=[[*row,-1.,-1.] if len(row)==4 else row for row in rows]
    return np.asarray(rows,float)
