"""What a race or a crash does to the parts.

`damage(report)` spends the crash energy on the parts that stand in its way, bends or breaks what carried more than it could,
and records heat and wear. Suspension links bend in the engine, which says by how much. A damaged part keeps a record {kind, amount 0 to 1, ...}; `spec` and `joints` read it.
"""
import math
from functools import lru_cache
import numpy as np
from parts import internals
from internals import BEARINGS
from parts import threads
from parts.tables import *
from parts.materials import MATERIALS,ULTIMATE,tube_area,tube_second
ZONE_ENERGY=85e3                         # J for damage 1 in one hull zone, as in engine/world.cpp
BREAK_ANGLE=.5                           # rad of kink at which a cold steel or titanium tube tears (estimate)
KINDS=('bent','cracked','broken','burst','blown','scored','burnt','lost','repaired')
# Energy that each kind of part takes up before it is destroyed, J per kg, and how it fails. Estimates: crash boxes and castings of
# alloy take 8 to 20 kJ/kg when they fold well; thin panels, glass and lamps break with far less.
EXPOSED={**{k:(e,'panel') for k,e in dict(front_clam=600,rear_clam=600,splitter=800,canard_lower=800,canard_upper=800,vents=600,diffuser=800,floor=800,floor_hatch=800,skirt=1000,wing=800,endplate=800,gurney=800,
                                         mirror=500,arch=800,fin=800,wheel_arch=400,headlight=400,rear_lights=300,brake_duct=500).items()},
         **{k:(e,'glass') for k,e in dict(window=150,windscreen=150,rear_window=150).items()},
         **{k:(e,'core') for k,e in dict(radiator=2000,intercooler=1500,oil_cooler=1500).items()},
         **{k:(e,'frame') for k,e in dict(crash_front=8000,crash_rear=8000,wing_post=4000,door=2000,roof=1000,exhaust=2000,subframe_front=6000,subframe_rear=6000,rack=3000,damper=2000,tub=8000,gear_case=6000).items()},
         'rim':(2500,'rim'),'upright':(3000,'upright')}      # the engine itself bends the links
for _l in geo.LINK:EXPOSED['pickup_'+_l]=(3000,'bracket')
FLANGE=.02                              # depth of a dent that has flattened the whole rim flange, m
ELASTIC=.02                              # share of the destroying energy that a part springs back from
FELT=300.                                # J, below this a touch only marks the paint
CARBON={k for k,(e,m) in EXPOSED.items() if m=='panel' and k not in('mirror','headlight','rear_lights')}|{'tub','roof','door'}
UNDER={'floor','floor_hatch','splitter','skirt','diffuser','crash_front','crash_rear','subframe_front','subframe_rear','tub'}      # what the road can reach from below
MOST_DENTS=40
def kind_of(i):return i.split('.')[0]
LINKS={f'{l}.{c}' for l in geo.LINK for c in CORNERS}
EXPOSED_IDS=[i for i in PARTS if PARTS[i]['mesh'].get('glb') or kind_of(i) in EXPOSED or i in LINKS]   # what a dent can show on
def corner_of(i):return CORNERS.index(i.rsplit('.',1)[1])
def link_of(i):return geo.LINK.index(kind_of(i))
def unit(v):n=math.sqrt(sum(x*x for x in v)) or 1.;return [x/n for x in v]
def number(x,low=-1e12,high=1e12):
    x=float(x);return clip(x,low,high) if math.isfinite(x) else 0.

@lru_cache(4096)
def rod(axle,i,variant,short,weak):
    """Compression a link tube carries N, tension that tears it N, and its length m.

    The same law as Column in physics/solid.hpp, which bends the links while driving: a straight tube buckles at the Johnson or Euler load
    of a strut that is L/1000 out of true, and one that a crash has shortened by d gives way when its bow reaches the plastic moment.
    """
    a,o=(geo.FRONT if axle==0 else geo.REAR)[i];L=math.dist(a,o);r,wall,E,limit=section(i,variant,weak)
    A,I=tube_area(r,r-wall),tube_second(r,r-wall);euler=math.pi**2*E*I/(L*L);squash=A*limit
    onset=euler if euler<=squash/2 else squash*(1-squash/(4*euler));s=squash+euler*(1+L/1000*A*r/I);onset=min(onset,2*squash*euler/(s+math.sqrt(s*s-4*squash*euler)))
    if short>0:onset=min(onset,limit*4/3*(r**3-(r-wall)**3)/math.sqrt(short*(2*L-short)/4))
    return onset,ULTIMATE[METAL[variant]]*weak*A,L
METAL={'steel':'chromoly','titanium':'titanium'}
def section(i,variant,weak=1.):
    """Outer radius m, wall m, Young's modulus Pa and yield stress Pa of link i, as in link_tube of engine/spec.def."""
    m=MATERIALS[METAL[variant]];return geo.RODS[i],geo.WALL[variant],m[1],m[3]*weak

@lru_cache(256)
def nearest(point):
    """Exposed parts by their distance from a point, closest first."""
    def far(i):
        size,c=BOOK.box[i];return math.sqrt(sum(max(abs(point[j]-c[j])-size[j]/2,0.)**2 for j in range(3)))
    return sorted((i for i in PARTS if kind_of(i) in EXPOSED),key=lambda i:(round(far(i),3),i))
def zone_point(z):
    """The corner of the body where the engine's hull zone z lies: bit 0 right, bit 1 rear, bit 2 high."""
    return (-geo.HALF_BODY if z&1 else geo.HALF_BODY,.95 if z&4 else .35,geo.TAIL if z&2 else geo.NOSE)

class Damage:
    # ---------- records ----------
    def hurt(self,i):
        h=self.harm.get(i);return h['amount'] if h and h['kind']!='lost' else 0.
    # ---------- dents ----------
    def press(self,hits):
        """Keep the dents that hits left: [x,y,z, inward direction, depth m, scraping]. race/car.js bends the panels by them.
        A hit is {on, way, closing m/s, impulse N s, other}: a car stops at about 25 g in its crumple zones, which gives the depth."""
        for h in hits:
            v=min(h['closing'],h['impulse']/1100);depth=(min(.55,v*v/490) if v>=2 else 0.)*(.35 if h['other']==-2 else 1.);scrape=clip(.10+h['closing']*.045,.1,.6)
            on=[clip(h['on'][0],-1.,1.),clip(h['on'][1],.14,1.08),clip(h['on'][2],-2.3,2.25)]
            if depth<.02 and any(sum((a-b)**2 for a,b in zip(on,d))<.09 and d[7]>=.6*scrape for d in self.dents):continue
            self.dents.append([round(x,3) for x in (*on,*h['way'],depth,scrape)])
        if len(self.dents)>MOST_DENTS:
            keep=sorted(sorted(range(len(self.dents)),key=lambda k:-self.dents[k][6]-.1*self.dents[k][7])[:MOST_DENTS])
            self.mended={i:sum(k<n for k in keep) for i,n in self.mended.items()};self.dents=[self.dents[k] for k in keep]
    def smooth(self,ids):
        """These parts are new or straight again, so the dents so far do not show on them."""
        n=len(self.dents)
        if not n:return
        self.reshaped=True;self.mended.update({i:n for i in ids})
        if all(self.mended.get(i,0)>=n for i in EXPOSED_IDS if self.on[i]):self.dents,self.mended=[],{}
    def shape(self):return dict(list=[list(d) for d in self.dents],mended=dict(self.mended))
    def now(self,i):
        """Data of the version of part i that is fitted."""
        return VARIANT[i,self.variant[i]]['data']
    def mark(self,i,kind,amount,**more):
        h=self.harm.setdefault(i,{});weak=h.get('weak',1.)
        h.update(kind=kind,amount=round(clip(amount,0.,1.),4),**more)
        if weak<1:h['weak']=weak
    def clean(self,i,d):
        """A damage record from a save, or None."""
        if not isinstance(d,dict) or d.get('kind') not in KINDS:return None
        h=dict(kind=d['kind'],amount=number(d.get('amount',0),0.,1.))
        if 'length' in d:h['length']=number(d['length'],-.1,0.)
        if 'dent' in d:h['dent']=number(d['dent'],0.,.3)
        for k in('camber','toe'):
            if k in d:h[k]=number(d[k],-10.,10.)
        if 'weak' in d:h['weak']=number(d['weak'],.2,1.)
        if isinstance(d.get('shift'),dict):h['shift']={str(k):[number(x,-.1,.1) for x in v[:3]] for k,v in d['shift'].items() if str(k) in '0123' and len(v)==3}
        return h
    def moved(self,i,k):
        """How far damage has moved the joints of corner k that part i carries."""
        h=self.harm.get(i);return h.get('shift',{}).get(str(k),(0.,0.,0.)) if h else (0.,0.,0.)
    def tube(self,i):
        """The link tube as it is now: buckling load, tearing load, length."""
        h=self.harm.get(i,{});return rod(corner_of(i)//2,link_of(i),self.variant[i],-h.get('length',0.),h.get('weak',1.))
    # ---------- mechanisms ----------
    def fold(self,i,short,torn=False):
        """Link i is `short` metres shorter than when it was straight, as the engine found it. A kink of BREAK_ANGLE tears it."""
        h=self.harm.get(i,{});old=-h.get('length',0.);short=max(short,old);part=math.acos(clip(1-short/self.tube(i)[2],-1.,1.))/BREAK_ANGLE
        if h.get('kind')=='broken' and short<=old+1e-6:return
        if torn or part>=1 or h.get('kind')=='broken':self.mark(i,'broken',1.,**(dict(length=-round(short,6)) if short>1e-5 else {}))
        elif short>max(old+2e-6,1e-5):self.mark(i,'bent',part,length=-round(short,6))
    def flatten(self,i,depth):
        """The flange of rim i has a lasting dent of `depth` metres, as the engine found it. The deepest one counts."""
        h=self.harm.get(i,{})
        if depth<=h.get('dent',0.)+2e-6 or depth<1e-4:return
        amount=max(self.hurt(i),depth/FLANGE);self.mark(i,'broken' if amount>=1 or h.get('kind')=='broken' else 'bent',amount,dent=round(depth,6))
    def shift(self,i,k,v):
        old=self.moved(i,k);h=self.harm.setdefault(i,dict(kind='bent',amount=0.));h['shift']={**h.get('shift',{}),str(k):[round(clip(a+b,-.1,.1),5) for a,b in zip(old,v)]}
    def stretch(self,ids,by):
        """Bolts bent by `by` metres lose that much of what they can still give, and the clamp that goes with it."""
        for f in ids:
            s,v=SCREWS[f],self.screws[f]
            if v[3]<=0 or v[0]<=0:continue
            room=s['breakTurns']*s['pitch']*1e-3;q=min(by/room,1.);good=v[3]-q
            if good<=0:v[:]=[0.,0.,0.,0.];continue
            clamp=max(0.,v[1]-s['clampPerTurn']*q*s['breakTurns']);v[:]=[v[0],clamp,s['nut']*s['diameter']*1e-3*clamp,good]
    def overload(self,name,peak,slip):
        """The joint gave way by `slip` under more than its weakest member could carry."""
        e=self.members(name)
        if not e:return
        w=min(e,key=lambda x:x['bend'])
        if peak<.95*w['bend']:return
        if w['kind']=='bracket':
            k,i=divmod(int(name.split('.')[1]),5);inner,outer=geo.corner(k)[:2]
            self.shift(w['part'],k,[x*min(slip,.05) for x in unit([a-b for a,b in zip(inner[i],outer[i])])]);self.mark(w['part'],'bent',self.hurt(w['part'])+slip/.05)
        else:self.stretch(w['ids'],slip)
    def part_ways(self,name,peak=math.inf):
        """The joint separated: its weakest member breaks. Nothing happens when it is already open.
        The engine also opens the joint of a link whose tube tore at its kink. The load was then below what the joint holds."""
        e=self.members(name)
        if not e:return
        w=min(e,key=lambda x:x['strength'])
        if peak<.99*w['strength']:w=next((x for x in e if x['kind']=='tube'),w)
        if w['kind']=='bolts':
            for f in w['ids']:
                if self.screws[f][3]>0:self.screws[f]=[0.,0.,0.,0.]
        else:self.mark(w['part'],'broken',1.)
    def tear(self,i):
        """Part i leaves the car and takes along everything that only it held."""
        if not self.on[i]:return
        gone={i}
        for p in BOOK.order:
            if p in gone or not self.on[p] or not any(n in gone for n in PARTS[p]['needs']):continue
            if all(SCREWS[f]['onto'] in gone or SCREWS[f]['onto']==p or not self.holds(f) for f in PARTS[p]['fasteners']):gone.add(p)
        for f,s in SCREWS.items():
            if s['part'] in gone or s['onto'] in gone:
                stub=self.on[s['onto']] and s['onto'] not in gone or s['part'] not in gone
                self.screws[f]=[0.,0.,0.,min(self.screws[f][3],0.) or (0. if stub else -1.)]
        for p in gone:self.on[p]=False;self.harm[p]=dict(kind='lost',amount=1.)
    def crush(self,point,energy,under=False):
        """Spend crash energy on the parts behind `point`, the nearest first. The road below only reaches what lies there. Returns what is left over."""
        point=tuple(round(number(x),3) for x in point);way=unit([a-b for a,b in zip((0.,.39,-.22),point)]);left=energy
        # The first pass spreads the load over several layers, the second goes on until the energy is used up.
        for share in (.5,1.):
            for i in nearest(point):
                if left<20.:return left
                if not self.on[i] or under and kind_of(i) not in UNDER:continue
                rate,mode=EXPOSED[kind_of(i)];h=self.hurt(i)
                if self.harm.get(i,{}).get('kind') in('broken','burst') or h>=1:continue
                full=rate*VARIANT[i,self.variant[i]]['mass'];full*=self.now(i).get('tough',1.);full=max(1.,full*self.firm(i)) if i in SYSTEM else full;take=min(share*left,full*(1-h));left-=take
                if h+take/full>ELASTIC:self.dent(i,mode,h+take/full,take/full,way,point)
        return left
    def dent(self,i,mode,amount,more,way,point):
        front=point[2]>0
        if mode=='panel':
            if amount>.999:self.tear(i)
            else:self.mark(i,'cracked',amount)
        elif mode=='glass':self.mark(i,'broken' if amount>.3 else 'cracked',1. if amount>.3 else amount)
        elif mode=='rim':
            self.mark(i,'broken' if amount>.999 else 'bent',amount);t='tyre.'+i[4:]
            if amount>.6 and self.on[t]:self.mark(t,'burst',1.)
        elif mode=='upright':
            h=self.harm.get(i,{});self.mark(i,'bent',amount,camber=round(h.get('camber',0.)-2.5*more,4),toe=round(h.get('toe',0.)+(-3. if front==(corner_of(i)<2) else 3.)*more,4))
        elif mode=='bracket':k=corner_of(i);self.mark(i,'bent',amount);self.shift(i,k,[.02*more*x for x in way])
        elif mode=='core':self.mark(i,'cracked',amount)
        else:
            self.mark(i,'cracked' if kind_of(i) in CARBON else 'bent',amount)
            if i in('subframe_front','subframe_rear'):
                # The hit side of the frame folds towards the middle of the car by up to 30 mm.
                self.shift(i,(0 if point[0]>0 else 1)+(0 if i.endswith('front') else 2),[.03*more*x for x in way])
    # ---------- the report ----------
    def damage(self,report):
        """Take in what a race did. Call it once with totals, before the next race. Every key is optional:

        joints       {name: (peak N, sum of slip m, separated)} or the engine's flat array; without it, all that wear() has seen
        dents        hits as press() takes them
        link_shortening, link_fractured  per link in the order of link_len: metres lost in all since it was straight, and whether it tore, as in state.def
        rim_crush    lasting dent per rim in m, as rim_crush_m in state.def
        damage       hull zones 0 to 1 as in state.def, or impacts=[{point:[x,y,z] in car space, energy: J, under: true for the road under the car}]
        wear, burst  per tyre;  disc_temp  highest, per corner
        pad_wear, disc_wear  depth lost per face in m, per corner, as in state.def
        coolant_temp, oil_temp  highest;  engine_health, fuel (kg)  as at the end
        Returns {changed, damage:[{part, text}]}."""
        old=self.snapshot();r=report;per=lambda n:[number(x) for x in (r.get(n) or [0.]*4)];health=self.engine_health()
        loads=self.by_joint(r['joints']) if r.get('joints') is not None else self.loads
        for name,row in loads.items():
            if name not in JOINED:continue
            peak,slip,gone=row[:3]
            if gone:
                self.part_ways(name,peak);kind,_,n=name.partition('.')
                for i in ([{'wheel':'rim.','hub':'hub.','caliper':'caliper.'}[kind]+CORNERS[int(n)]] if kind in('wheel','hub','caliper') else [p for p,_ in JOINED[name]] if kind=='aero' else []):self.tear(i)
            elif slip>0:self.overload(name,peak,slip)
        for n,(short,torn) in enumerate(zip(r.get('link_shortening') or [0.]*20,r.get('link_fractured') or [0.]*20)):
            i=f'{geo.LINK[n%5]}.{CORNERS[n//5]}'
            if self.on[i]:self.fold(i,number(short,0.,.1),number(torn)>.5)
        hits=[(h['point'],number(h['energy'],0.),bool(h.get('under'))) for h in r.get('impacts') or []] or [(zone_point(z),ZONE_ENERGY*number(d,0.,1.),False) for z,d in enumerate(r.get('damage') or [])]
        self.press(r.get('dents') or [])
        for point,energy,under in hits:
            if energy>FELT:self.crush(point,energy,under)
        for k,c in enumerate(CORNERS):
            t,d='tyre.'+c,'disc.'+c;worn=lambda i,x:self.worn.__setitem__(i,1-(1-self.worn[i])*(1-clip(x,0.,1.))) if self.on[i] else None
            worn(t,per('wear')[k]);self.worn[d]=clip(self.worn[d]+max(0.,per('disc_wear')[k])/self.now(d)['spare'],0.,1.)
            for p in('pad_inner.'+c,'pad_outer.'+c):self.worn[p]=clip(self.worn[p]+max(0.,per('pad_wear')[k])/PAD_DEPTH,0.,1.) if self.on[p] else self.worn[p]
            if per('burst')[k]>0 and self.on[t]:self.mark(t,'burst',1.)
            if self.on['rim.'+c]:self.flatten('rim.'+c,number(per('rim_crush')[k],0.,.3))
            # Iron discs craze above about 650 C, carbon ceramic ones oxidise above about 1000 C.
            hot=(per('disc_temp')[k]-(1000. if self.variant[d]=='ceramic' else 650.))/300
            if hot>.02 and self.on[d]:self.mark(d,'cracked',max(self.hurt(d),hot))
        bent,burnt,scored,thrown=[[number(x,0.,1.) for x in (r.get(k) or [0.]*8)] for k in ('valve_bent','valve_burnt','ring_scored','rod_failed')];known=r.get('valve_bent') is not None
        lost=number(r['engine_health']) /health if r.get('engine_health') is not None and health>0 else 1.
        if not known and lost<.999 and number(r.get('coolant_temp') or 0)<=120 and number(r.get('oil_temp') or 0)<=155:
            # A report without the valves: they are what an engine of normal temperature loses. The ones with the least room go first.
            hit=self.spec();weak=[(x,n) for n,x in enumerate(hit['rod_break_rpm']) if x>0]
            if lost<.01 and weak and min(weak)[0]<min((x for x in hit['valve_hit_rpm'] if x>0),default=1e9):thrown[min(weak)[1]]=1.;lost=1.
            order=sorted((x,n) for n,x in enumerate(hit['valve_hit_rpm']) if x>0);
            for _,n in order[:math.ceil((1-lost)*8-1e-6)]:bent[n]=1.
        for n in range(8):
            if scored[n]>.01:self.mark(f'piston.{n+1}','scored',max(self.hurt(f'piston.{n+1}'),scored[n]))
            if thrown[n]>=1:
                for i in (f'con_rod.{n+1}',f'rod_cap.{n+1}',f'piston.{n+1}'):
                    if self.on[i]:self.mark(i,'broken',1.)
            met=self.meeting(n+1) if bent[n] else ()
            for v in internals.VALVES if bent[n] or burnt[n]>.01 else ():
                i=f'valve.{n+1}{v}'
                if not self.on[i]:continue
                if v in met:self.mark(i,'bent',1.)
                elif burnt[n]>.01 and v[0]=='e' and self.warm_lash(i[6:])<0:self.mark(i,'burnt',max(self.hurt(i),burnt[n]))
        self.running(self.ran,r.get('bearing_worn') is None);self.ran=0.
        for b,x in zip(BEARINGS,r.get('bearing_worn') or ()):self.overlay(b,number(x,0.,1.))
        seized=max([number(x) for x in r.get('bearing_worn') or ()],default=0.)>=1
        if r.get('engine_health') is not None and health>0:
            # What the engine lost: boiled coolant blows the head gaskets, hot or missing oil scores the bearings.
            kept=clip(number(r['engine_health'])/health,0.,1.)
            valves=.125*sum(max(a,b,.5*c) for a,b,c in zip(bent,burnt,scored))/health+(max(thrown)>=1)+seized;kept=min(1.,kept+valves)
            if kept<.999:
                water,oil=number(r.get('coolant_temp') or 0)-120,number(r.get('oil_temp') or 0)-155
                if water>0 and water>=oil:
                    for s in 'lr':g='head_gasket.'+s;self.mark(g,'blown',1-(1-self.hurt(g))*math.sqrt(kept))
                else:self.mark('crankshaft','scored',1-(1-self.hurt('crankshaft'))*kept)
        if r.get('fuel') is not None:self.set['fuel']=round(clip(number(r['fuel'],0.)/.745,0.,ADJUST['fuel']['max']),3)
        self.loads={};self.cache=self.watched=None;out=self.since(old)
        out['damage']=[dict(part=i,text=self.fault(i)) for i in PARTS if self.harm.get(i)!=old['harm'].get(i) and i in self.harm]
        return out
    def fault(self,i):
        """The damage of part i in words, or None."""
        h=self.harm.get(i)
        if not h:return None
        n,k,a=PARTS[i]['name'],h['kind'],f"{h['amount']:.0%}"
        if k=='broken' and i in LINKS:return n+': torn apart'
        if k=='bent' and 'dent' in h:return f"{n}: {'bent ('+a+') and ' if h['amount']>h['dent']/FLANGE+.001 else ''}dented, {h['dent']*1e3:.1f} mm"
        if k=='bent' and 'length' in h:return f"{n}: bent, {-h['length']*1e3:.1f} mm too short"
        return n+': '+dict(bent=f'bent ({a})',cracked=f'cracked ({a})',broken='broken',burst='burst',blown=f'blown ({a})',scored=(f'scored ({a})' if kind_of(i)!='crankshaft' else f'bearings scored ({a})'),burnt=f'burnt ({a})',lost='torn off',repaired='repaired, weaker than new')[k]
