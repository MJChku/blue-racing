"""The screws and parts of an assembly, given to the engine and taken back from it.

What shakes, pulls, loosens, breaks and falls off is worked out in C++ (physics/fastening.hpp, physics/holding.hpp, engine/holding.cpp) in the same step as
the car. `tables` hands over the parts and screws as they stand, `take` reads how the drive has left them. What a weak seal, a cam that has risen
off its bearings or an open pipe mean for the running engine is still told to it from here.
"""
import math
import numpy as np
import engine
from parts import geometry as geo
from parts.materials import MATERIALS
from parts.holding import *
from parts import holding as H,air
HALF=.5                                    # share of the clamp below which a cluster is watched
MASS={(i,v['id']):v['mass'] for i,p in PARTS.items() for v in p['variants']}
N_PARTS=len(PARTS)
WAY_OFF={i:np.array(PARTS[i]['explode'])/max(1e-9,np.linalg.norm(PARTS[i]['explode'])) for i in PARTS}
PIECE_ROWS=rows('hold_piece',[dict(leaves=WAY_OFF[i],centre=BOOK.box[i][1],base=BASE[i],lies=ROW.get(under(i),-1),fixed=float(i in FIXED or i in ROOT),fits=float(kind_of(i) in FITS),panel=air.LEADS.get(i,0),within=1+next((ROW[h] for h,l in INSIDE.items() if h!=i and belongs(i,l)),-1)) for i in PARTS]+[dict(leaves=WAY_OFF[q.door],centre=np.mean([SCREWS[f]['pos'] for f in ids],0),mass=kg,inertia=(2e-4,2e-4,2e-4),base=0,lies=ROW['tub']) for q in FITTINGS for _,ids,kg,_ in q.pieces])
SIDES=np.array([BOOK.box[i][0] for i in PARTS])**2/12;SIDES=SIDES.sum(1)[:,None]-SIDES      # of a box, per kg
PA,SA=(H.AT['hold_piece'],H.AT['hold_screw']);WITH=np.array([ROW[i] for i in OWNER]);ON,MASS_AT=PA['there'].start,PA['mass'].start
MOVED,LEADS=H.AT['hold_state']['moved'],H.AT['hold_state']['mass'].start;STRIKES=slice(H.AT['hold_state']['beaten'].start,LEADS+1)
RATE=SA['rate'].start
KNOBS=[a['id'] for a in ADJUST.values() if a['lock'] and a['kind']=='thread']
def of_knob(a):return f"coil_top.{CORNERS.index(a[6:])}" if a.startswith('perch.') else SCREWS[ADJUST[a]['lock']]['joint']
TIMING=[a for a in ADJUST if a.startswith('cam_timing_')]
CAPS={(c,s):[p for p in PARTS if p.startswith(f'cam_cap_{c}.') and s in p.partition('.')[2]] for c in ('intake','exhaust') for s in 'lr'}
SPREAD_OF={};RUB_OF={}
LEAD,RUB=(np.array(x) for x in zip(*((s['pitch']/math.tau,threads.torque_constants(s['diameter'],s['pitch'],1.)[0]*1e3-s['pitch']/math.tau) for s in SCREWS.values())))      # mm of torque per N of clamp: lead, and friction 1
def spread_of(seed):
    """Own clamp factor of every screw of this car."""
    if seed not in SPREAD_OF:SPREAD_OF[seed]=np.array([scatter(seed,i) for i in IDS])
    return SPREAD_OF[seed]
def rub_of(seed):
    """Friction of every screw of this car: with it the usual torque gives just the clamp of spread_of()."""
    if seed not in RUB_OF:RUB_OF[seed]=((LEAD+threads.FRICTION*RUB)/spread_of(seed)-LEAD)/RUB
    return RUB_OF[seed]

SOUND=(1.,1.,0.,1.,0.)                       # a screw as it comes out of the bag
class Slack:
    crept=False                              # an adjuster without its lock has turned
    watched=None                             # clusters with too little clamp; found again after each change in the workshop
    shed=leaving=False                       # something has come off on the road; it did so in this very step
    running_=False                           # the engine works on this car's screws at the moment
    # ---------- to the engine ----------
    def screw_marks(self,i,marks,f):
        """Keep what else the engine says of screw i: share of its lock left, friction, lean in the thread, share of the thread left, and N that its gasket has borne."""
        m=(*marks[:4],marks[4]/f)
        if m[:4]!=SOUND[:4] or m[4]>(1+1e-9)*self.screws[i][1]:self.marks[i]=m
        else:self.marks.pop(i,None)
    def screw_rows(self,ids=None,a=None):
        """The screws as the engine wants them (hold_screw.def). Each has its own friction, so what its torque promises is not quite its clamp."""
        names=IDS if ids is None else ids;a=(SCREW_ROWS if a is None else a).copy();f=spread_of(self.seed);f=f if ids is None else f[[SPOT[i] for i in ids]]
        v=np.array([self.screws[i] for i in names]);bed=np.array([self.bedded.get(i,(0.,1.))+self.marks.get(i,SOUND) for i in names]);bed[:,-1]*=f;a[:,SA['rate'].start]*=f
        a[:,H.STATE_AT]=np.column_stack((np.where(v[:,3]>0,v[:,0],0),v[:,1]*f,v[:,3],[self.tired.get(i,0.) for i in names],bed));a[:,-1]=np.maximum(a[:,-1],(a[:,SA['gives'].start]>0)*a[:,SA['clamp'].start]);a[:,SA['want'].start]*=f;mu=rub_of(self.seed);a[:,SA['friction'].start]=mu if ids is None else mu[[SPOT[i] for i in ids]]
        return a
    def screw_row(self,i):
        """screw_rows() of one screw alone, quickly: the garage turns thousands."""
        n=SPOT[i];a=SCREW_ROWS[n].copy();f=float(spread_of(self.seed)[n]);v=self.screws[i];a[SA['rate'].start]*=f;a[SA['want'].start]*=f;a[SA['friction'].start]=rub_of(self.seed)[n]
        a[H.STATE_AT]=(v[0] if v[3]>0 else 0.,v[1]*f,v[3],self.tired.get(i,0.),*self.bedded.get(i,(0.,1.)),*self.marks.get(i,SOUND));a[-1]*=f
        return a
    def position(self,i,clamp):
        """Turns at which screw i as it is has this clamp by its torque, while it only stretches elastically."""
        return engine.screw_turns_for(self.screw_row(i),clamp*float(spread_of(self.seed)[SPOT[i]]))
    def lugs(self,part,onto):return 1-.6*max(self.hurt(part),self.hurt(onto))      # cracked or bent lugs hold less
    def seat(self,name):
        """What a joint has besides its screws: play of worn balls, and the loads that the tube and bracket of a link stand (hold_seat.def)."""
        bend=strength=1e30
        if name.startswith('link'):
            for w in self.metal(name):bend,strength=min(bend,w['bend']),min(strength,w['strength'])
        return [self.slop(name),bend,strength,float(name.split('.')[0] in IDLE)]
    def metal(self,name):
        """Tube and bracket of a link joint. The engine stretches and buckles the tube itself (link_tube, link_set)."""
        if not name.startswith('link'):return []
        k,i=divmod(int(name.split('.')[1]),5);p=f'{geo.LINK[i]}.{CORNERS[k]}';b='pickup_'+p;open_=lambda p:self.harm.get(p,{}).get('kind')=='broken'
        out=[dict(kind='tube',part=p,ids=(),stiff=1.,play=0.,bend=math.inf if not open_(p) else 0.,strength=0. if open_(p) else self.tube(p)[1])]
        if name[5]=='i':                      # two steel lugs bear on the bolt over their thickness
            bear=0. if open_(b) else 2*MATERIALS['steel'][3]*LUG*(.014 if i<2 else .012)*(1-.6*self.hurt(b));out.append(dict(kind='bracket',part=b,ids=(),stiff=1.,play=0.,bend=bear,strength=1.7*bear))
        return out
    def row_of(self,name,part,onto,ids):
        nut=part==onto and SCREWS[ids[0]]['head']=='nut';return [SPOTS[name],2 if name.startswith(('link','coil','arb_link')) else 1,float(nut),self.lugs(part,onto),BACKLASH]      # links, dampers and drop links turn on a pin between two lugs
    def tables(self):
        """The ten tables of World.car_hold()."""
        p=PIECE_ROWS.copy();m=np.array([MASS[i,self.variant[i]]*BEARS.get(kind_of(i),1.)+CARGO.get(i,0.) for i in PARTS]);on=np.array([self.on[i] for i in PARTS],float)
        for q in FITTINGS:
            for n,_,kg,_ in q.pieces:m[ROW[n.split(':')[0]]]-=kg
        p[:N_PARTS,MASS_AT]=m;p[:N_PARTS,PA['inertia']]=SIDES*m[:,None];p[:,ON]=on[WITH]
        ties=[t for q in FITTINGS for t in q.ties(ROW) if self.on[OWNER[int(t['b'])]] and self.on[OWNER[int(t['a'])]]]+[dict(t,b=ROW[t['b']],a=ROW[t['a']]) for t in RAILS+cords() if self.on[t['b']] and self.on[t['a']]]
        seats=np.array([[0.,1e30,1e30,1.] if j.startswith('aero') or j not in JOINED else self.seat(j) for j in SPOTS])
        knobs=[dict(lock=SPOT[ADJUST[a]['lock']],joint=SPOTS[j] if (j:=of_knob(a)) else -1,diameter=.012,pitch=.00125,share=1.,room=ADJUST[a]['max']-self.set[a] if a.startswith('length_') else 1e6) for a in KNOBS];q=self.moving_parts()
        self.given=self.screw_rows();return [p,self.given,rows('hold_tie',ties),SHAPES,PUSHES,np.array([self.row_of(j,part,onto,ids) for j,c in JOINED.items() for (part,onto),ids in c.items()],float),seats,rows('hold_knob',knobs),[[q['slide'],q['throw'],q['rod'],q['clutch'],*LID_WATER,*LID_OIL]],[(ROW[i],ROW[n]) for i,n in STACK if self.on[i] and self.on[n]]]
    def board(self,world,i):
        """Hand the parts and screws over to car i of a world, which works on them from now on."""
        world.car_hold(i,self.tables());self.drifted=[0.]*len(KNOBS);self.crept=False
    # ---------- back from the engine ----------
    def turned(self,world,i):
        """Read how hands have left the screws of car i on the bench: what is out is out, not lost. Returns the ids that changed."""
        screws=world.car_held(i)[0];return self.read_screws(screws)[0]
    def read_screws(self,screws,driven=False):
        """The rows of the engine into this car. Returns the ids that changed, and of those the ones that were in and are not any more."""
        old=self.given[:,H.STATE_AT];new=np.flatnonzero((np.abs(screws-old)>1e-12).any(1)&(np.abs(screws-old)>1e-6*np.abs(old)).any(1));f=spread_of(self.seed);fell=set();out=[]
        # Most of the time some have only used up a little more of their life: nothing sits otherwise than before.
        sits=(screws[new]!=old[new])[:,np.arange(screws.shape[1])!=3].any(1) if driven and len(new) else np.ones(len(new),bool)
        for n,used in zip(new[~sits].tolist(),screws[new[~sits],3].tolist()):
            if self.screws[IDS[n]][3]>0:self.tired[IDS[n]]=min(1.,used);out.append(IDS[n])
        if len(new) and not sits.any():self.given[:,H.STATE_AT]=screws;self.cache=None;return out,fell
        new=new[sits]
        for n in new.tolist():
            q=IDS[n];v=self.screws[q];turns,_,good=screws[n,:3].tolist()
            if v[3]>0 and (turns<=0 or good<=0):fell.add(q)
            if v[3]<=0 and driven:continue
            self.adopt(q,screws[n].tolist(),f[n],driven);out.append(q)
        if len(new):self.given[:,H.STATE_AT]=screws;self.cache=self.watched=None
        return out,fell
    def adopt(self,q,row,f,driven):
        """Screw q is now as the engine has it."""
        turns,clamp,good,used,bed,done,*marks=row;s=SCREWS[q]
        if driven and turns<=0 and good>0:good=-1.
        self.screws[q][:]=[turns,clamp/f,s['nut']*s['diameter']*1e-3*clamp/f,good]
        if used>0:self.tired[q]=min(1.,used)
        else:self.tired.pop(q,None)
        if bed or done<1:self.bedded[q]=(bed,done)
        self.screw_marks(q,marks,f)
    # ---------- to C++ and back in the middle of a race ----------
    def whole(self):
        """A save, and what it leaves out or rounds. Read by Assembly::relive() in game/car/assembly.cpp."""
        rows=lambda d:{n:[list(map(float,x[0])),*map(float,x[1:])] for n,x in d.items()}
        return dict(save=self.save(),live=dict(seed=self.seed,pace=self.pace,who=getattr(self,'who','crew'),km=self.km,hours=self.hours,ran=self.ran,tired=self.tired,marks=self.marks,bedded=self.bedded,harm=list(self.harm),loads=[[j,*map(float,x)] for j,x in self.loads.items()],told=[row[0] for row in self.told],
            late=self.late,drifted=list(self.drifted),poses=self.poses,struck=rows(self.struck),struck_before=self.struck_before,knocks=rows(self.knocks),crept=self.crept,shed=self.shed,running=self.running_,seats={n:list(map(float,x)) for n,x in self.seat_speed.items()}))
    def become(self,d):
        """This car is now the one that Assembly::live() describes."""
        l=d['live'];kept={k:v for k,v in vars(self).items() if k in ('given','film','film_args','film_dry')};self.__init__(d['save'],l['seed']);vars(self).update(kept);take=lambda *names:[setattr(self,n,l[n]) for n in names]
        take('pace','who','km','hours','ran','tired','late','drifted','poses','crept','shed');self.running_=l['running'];pairs=lambda k:{n:tuple(x) for n,x in l[k].items()};self.marks,self.bedded,self.struck_before=pairs('marks'),pairs('bedded'),pairs('struck_before');self.struck,self.knocks=pairs('struck'),pairs('knocks')
        self.harm={i:self.harm[i] for i in l['harm']};self.loads={j:tuple(x) for j,*x in l['loads']};self.told={ROWS_OF[i] for i in l['told']};self.seat_speed={int(n):x for n,x in l['seats'].items()}
    def picture(self,parts):
        self.poses={NAMES[n]:parts[n,2:9].tolist() for n in np.flatnonzero(parts[:,1]>.5).tolist()}
        self.struck={NAMES[n]:([*(PIECE_ROWS[n,PA['centre']]+parts[n,MOVED])],*parts[n,STRIKES].tolist()) for n in np.flatnonzero(parts[:,LEADS]>0).tolist()}
    def take(self,world,i):
        """Read what the drive has done to the screws since the last time. Returns the parts that came off, then the ids of screws whose row fell out of a part that stays."""
        now=world.car_held(i)
        if now is None:return []
        screws,parts,knobs=now;self.running_=True;off=[];_,fell=self.read_screws(screws,True)
        for n in np.flatnonzero(parts[:N_PARTS,0]<.5).tolist():
            p=NAMES[n]
            if self.on[p]:self.tear(p);off.append(p)
        if off:self.shed=True
        self.picture(parts)
        for q in fell:
            s=SCREWS[q];row=ROWS_OF[q]
            if self.on[s['part']] and not any(map(self.holds,row)) and row not in self.told:self.told.add(row);off.append(row[0])
        for a,x,was in zip(KNOBS,knobs.tolist(),self.drifted):
            if x-was>1e-9:                       # the tube of a link turns towards the end of its threads, and falls out there
                link=a.startswith('length_');self.stray(a,min(max(self.set[a]+(x-was)*(1 if link else -4),ADJUST[a]['min']),ADJUST[a]['max']));self.crept=True
        self.drifted=knobs.tolist()
        for a in TIMING:                         # a sprocket that slips on its cam makes it run later, two crank degrees for each of its own
            n=ROW['cam_sprocket_'+a[11:]];late=abs(math.degrees(parts[n,H.AT['hold_state']['turned'].stop-1]))*2
            if late>self.late.get(a,0.)+.05:self.stray(a,min(ADJUST[a]['max'],self.set[a]+late-self.late.get(a,0.)));self.late[a]=late
        return off
    def out_of_place(self,world,i):
        """For the picture: what is out of its place on car i, {'door.l|window.l|...': [shift of all space in m, last three of the quaternion]}. Hinge leaves, strikers and straps that are gone have a 0."""
        out,groups={},{};self.leaving=False
        for r in world.car_moving(i).tolist():
            if r[1]<0 and r[0]<N_PARTS and self.on[NAMES[int(r[0])]]:self.leaving=True      # it has just come off, and take() has yet to hear of it
            if r[1]>=0:groups.setdefault((r[1],*(round(x,4) for x in r[2:5]),*(round(x,5) for x in r[5:])),[]).append(NAMES[int(r[0])])
            elif r[0]>=N_PARTS:out[NAMES[int(r[0])]]=0
        out.update(('|'.join(l),list(k[1:])) for k,l in groups.items());return out
    def heard(self,loads,seconds):
        """What the joints of the engine have seen, for the report after the drive. Tubes and brackets that tore are marked; the engine has broken the screws itself."""
        old,self.struck_before=self.struck_before,{n:x[1:3] for n,x in self.struck.items()}
        if seconds>0:self.knocks={n:(at,(j-old[n][0])/seconds,(k-old[n][1])/seconds,kg) for n,(at,j,k,kg) in self.struck.items() if n in old and k>old[n][1]}      # W and Hz of what strikes
        for name,row in self.by_joint(loads).items():
            peak,slip,gone=row[:3]
            if name in JOINED and (peak>0 or slip>0 or gone):
                a=self.loads.get(name,(0.,0.,0));self.loads[name]=(max(a[0],peak),a[1]+slip,a[2] or gone)
                if gone and not a[2]:self.part_ways(name,peak)
                if name.startswith('shaft') and row[0]>100:self.ran+=seconds/4
    # ---------- joints ----------
    def members(self,name):
        """What carries the load of a joint, one after the other: rows of screws, and for a link its tube and bracket. Each with a stiffness factor, free
        play (m), and the loads (N) at which it bends for good and at which it parts, as the engine works them out. None when the joint is open."""
        each=self.links_of(name)[0]
        return None if each is None else each+self.metal(name)
    def links_of(self,name):
        c=JOINED[name]
        if name.startswith('aero'):on=any(self.on[p] and self.on[o] for p,o in c);return ([] if on else None),[1.,0.,1e6,1e6,0.,1e30] if on else [0.]*6
        if not all(self.on[p] and self.on[o] for p,o in c) or any(w['strength']<=0 for w in self.metal(name)):return None,[0.]*6
        ids,a=JOINT_ROWS[name];each,out=engine.joint_state([self.row_of(name,p,o,l) for (p,o),l in c.items()],self.screw_rows(ids,a),self.seat(name))
        if out[0]<=0:return None,[0.]*6
        return [dict(kind='thread' if p==o and SCREWS[l[0]]['head']=='nut' else 'bolts',part=p,ids=l,stiff=e[1],play=e[2],bend=e[3],strength=e[4]) for ((p,o),l),e in zip(c.items(),each)],out
    def joint(self,name):
        """Stiffness factor, free play (m), and the loads (N) at which the joint bends and parts."""
        return self.installed_joint(name)[:4]
    def friction(self,name):
        """Load in N that the clamped faces of a joint carry before they slide."""
        return self.links_of(name)[1][5]
    def installed_joint(self,name):
        """The same with its clamp and the load at which friction gives way, N, where screws clamp it."""
        if name=='aero.0':return [1.,0.,1e6,1e6]        # the shell is part of the tub
        if self.parted(name):return [0.,0.,0.,0.]
        o=self.links_of(name)[1];a=[round(o[0],5),round(o[1],7),round(o[2],1),round(o[3],1)];return a if not o[0] or o[5]>=1e29 else [*a,o[4],o[5]]
    def installed_joints(self):return {j:self.installed_joint(j) for j in SPOTS}
    def joints(self):return {j:self.joint(j) for j in SPOTS}
    # ---------- what slack screws mean for the running engine ----------
    def slack(self):
        """Every row of screws with less than half its clamp."""
        if self.watched is None:
            self.watched=[]
            for k,ids in TIGHTNESS.items():
                if self.on[k[0]] and self.on[k[1]] and sum(self.screws[i][1] for i in ids if self.holds(i))<HALF*sum(CLAMP[i] for i in ids):self.watched.append(k)
        return self.watched
    def cam_share(self,s):
        """Share of its work that a bank still does with its camshafts as they lie. A cap that has backed off its screws lets the shaft rise, and
        the valves open by that much less; without a cap it rises by the whole lift. A sprocket without its bolt no longer turns the shaft."""
        out=1.
        for cam in ('intake','exhaust'):
            bolt,*vernier=PARTS[f'cam_sprocket_{cam}.{s}']['fasteners']
            if not self.holds(bolt) or not any(map(self.holds,vernier)):return 0.
            lift=self.now(f'cam_{cam}.{s}')['lift']*1e3 if self.on[f'cam_{cam}.{s}'] else 9.;rise=0.
            for p in CAPS[cam,s]:
                ids=PARTS[p]['fasteners'];rise+=min(lift,sum(max(0.,SCREWS[i]['turns']-self.screws[i][0])*SCREWS[i]['pitch'] if self.holds(i) else lift for i in ids)/len(ids))
            out*=max(0.,1-rise/len(CAPS[cam,s])/lift)
        return out
    def charged(self):
        """Whether the turbos can press air into the plenum: one open pipe or a missing blow-off valve lets it all out, and the engine breathes by itself."""
        pipes=[f'boost_pipe_{e}.{s}' for e in ('hot','cold') for s in 'lr']
        return all(self.on[p] and all(map(self.holds,PARTS[p]['fasteners'])) for p in pipes) and self.on['blow_off'] and any(map(self.holds,PARTS['blow_off']['fasteners']))
    def seals(self):
        """The seals with too little clamp, for engine/spec.def: rows of fluid, clamp, area, contact, perimeter, factor, unevenness."""
        rows=[]
        for k,q in SEALED.items():
            ids=TIGHTNESS[k]
            if k[0]!=k[1] and not self.on[k[0]]:
                if self.harm.get(k[0],{}).get('kind')=='lost' and self.on[k[1]]:rows.append((q['bore'],[q['fluid'],0.,1.,0.,1.,0.,q['bore']]))      # an open hole
                continue
            if not self.on[k[1]]:continue
            held=[self.screws[i][1] for i in ids if self.holds(i)];clamp=sum(held)*(math.tau if k[0] in HOSE else 1.)
            if not held:rows.append((q['bore'],[q['fluid'],0.,1.,0.,1.,0.,q['bore']]))
            elif clamp<HALF*sum(CLAMP[i] for i in ids)*(math.tau if k[0] in HOSE else 1.):
                # Clamp is spread evenly; a row with screws missing leaks where they are.
                rows.append((q['gap']*q['perimeter'],[q['fluid'],clamp*len(held)/len(ids),q['area'],q['contact'],q['perimeter'],q['factor'],q['gap']]))
        rows+=self.weeping();rows.sort(key=lambda r:-r[0]);rows=[r[1] for r in rows[:24]];return rows
    def state_of_slack(self):
        """Changes whenever a slack cluster has moved enough for the car to notice."""
        out=[len(self.slack()),sum(self.on.values())]
        for k in self.slack():
            for i in TIGHTNESS[k]:v=self.screws[i];r=v[1]/CLAMP[i];out.append((v[3]>0 and v[0]>0)*(1+(round(40*r) if r<.1 else round(10*r))))
        out+=[round(8*self.set[a]) for a in KNOBS if self.set[a]!=ADJUST[a]['default']];return tuple(out+[round(self.set[a]) for a in TIMING])
    def moving_parts(self):
        slide,_=self.moving(1);return dict(slide=slide or .5,throw=.043,rod=.143,clutch=self.now('clutch')['torque']/.054 if self.on['clutch'] else 0.)
ROWS_OF={i:tuple(ids) for ids in {**TIGHTNESS,**{(j,k):v for j,c in JOINED.items() for k,v in c.items()}}.values() for i in ids}
