"""The inside of the engine as it is built: sizes of the fitted parts, what gauges read on them, and what that does. The laws are in physics/.

Factory parts have their drawing sizes. A part that is fitted new later has its own: `off_size` draws it from the garage's seed, the part and its
serial number, so it stays the same through every restart and has to be measured. SI units, except where a name says mm.
"""
import hashlib, math
from functools import lru_cache
from parts.tables import *
from parts.materials import coil_rate
from parts.internals import VALVES,SPRING_HEIGHT,SHIM,LASH,VALVE,RING_GAP,RAW,BEARING,FLOAT
BORE,THROW,ROD=.086,.043,.143
CHAMBER,SEALED=52.0e-6,.0870               # m^3 in the head of one cylinder; bore of the gasket's fire ring, m
RECESSION=.4                               # mm that a valve has sunk into its seat when it is worn out
# Greatest error of a new part, triangular about the drawing size (machining tolerances of engine parts, Heywood and workshop manuals; estimates).
SPREAD=dict(deck=.04,chamber=.5,journal=6.,rod_bore=6.,main_bore=8.,shell=2.,ring=.03,piston=6.,rod=8.,tip=.06,rate=.03,load=.04,key=3.)     # mm of deck height, cm^3 of a chamber, um of journals, bores and shells, mm of ring gap, g that a new piston or rod weighs over the drawing at most, mm at the valve tip, shares of the spring's rate and preload, crank degrees at a cam sprocket
TRAIN=('valve','keeper','retainer','valve_spring','shim','tappet','spring_seat','valve_seat')
HOT=dict(i=110.,e=230.);HEAD_HOT=100.      # C, mean of a valve stem and of the head around it (estimates)
CENTRE=dict(i=470.,e=250.)                 # crank degrees after firing dead centre where the cam is at full lift
def rider(i):return PARTS[i].get('carrier')
RIDES={}
for _i in BOOK.order:
    if rider(_i):RIDES.setdefault(rider(_i),[]).append(_i)
FITTED={}                                  # part -> settings that are the part itself: a graded shim or shell
for _a in ADJUST.values():
    if _a.get('bare'):FITTED.setdefault(_a['part'],[]).append(_a['id'])
def cylinder_of(i):
    """Cylinder number of a part such as valve.3i1, or None."""
    m=re.match(r'\d',i.partition('.')[2]);return int(m[0]) if m and i.split('.')[0] in TRAIN else None
def bank_of(n):return 'l' if n%2 else 'r'
@lru_cache(8192)
def draw(seed,i,serial,what):
    h=hashlib.blake2b(f'{seed}:{i}:{serial}:{what}'.encode(),digest_size=8).digest();return (int.from_bytes(h[:4],'big')+int.from_bytes(h[4:],'big'))/2**32-1

BEARINGS=[f'main{i}' for i in range(1,6)]+[f'rod{n}' for n in range(1,9)]
JOURNAL=dict(main=(.060,.022,2.95),rod=(.050,.017,.34))       # m of diameter and width; oil conductance, flow = k c^3 p/mu: half a groove, Poiseuille, and a drilled hole (Martin and Lee 1983)
BEARING_RPM=[1000,3000,5000,7000,9000];OIL_HOT=(383.15,423.15)                    # K, where wear is worked out
CAP_RATE=dict(down=1.0e9,side=.5e9)        # N/m of the bolts of a main cap once it lifts or slides (two M12, estimate)
PUMP,RELIEF=8e-6*.80,5.5e5                 # m^3 a turn, Pa
HEAD_OIL,JET=4.0e-6,.79e-6                 # m^2 of the holes to heads and turbochargers, and of one piston jet of 1 mm (estimates)
def shells_of(b):
    k,q=b.rstrip('0123456789'),b.lstrip('abcdefghijklmnopqrstuvwxyz');return [f'{k}_shell.{q}{h}' for h in 'ul']
# What is left of the oil or water when this seal is missing (estimates): a drain hole empties the sump, a cover only weeps.
SEALS=dict(oil={'crank_seal.f':.5,'crank_seal.r':.5,'sump_gasket':.3,'timing_cover_gasket':.6,'cam_cover_gasket.l':.7,'cam_cover_gasket.r':.7,'drain_washer.1':.8,'drain_washer.2':.8},
    water={'water_pump_gasket':.4,**{f'core_plug.{n}':0. for n in range(1,9)}})
class Internals:
    gallery=None                             # oil supply of the last spec(), engine/oil_out.def at 110 C
    def off_size(self,i,what):
        """Error of part i, from -1 to 1 of the tolerance. The parts of delivery were chosen to fit, so theirs is zero."""
        n=self.serial.get(i,0);return draw(self.seed,i,n,what) if n else 0.
    def renew(self,i):
        """Part i is a new one: it has a size of its own, and its settings start in the middle."""
        self.serial[i]=self.serial.get(i,0)+1
        for a in FITTED.get(i,()):self.set[a]=ADJUST[a]['default']
    # ---------- valvetrain ----------
    def lash(self,q):
        """Cold clearance in mm between the cam's base circle and the tappet of valve q ('3i1'), negative when the shim holds the valve open."""
        v='valve.'+q;gap=LASH[q[1]]-SPREAD['tip']*self.off_size(v,'tip')-RECESSION*max(self.worn[v],self.worn['valve_seat.'+q])+.10*self.worn['shim.'+q]+.08*self.worn['tappet.'+q]-(self.set['shim.'+q]-SHIM)
        return gap+(0. if self.on['shim.'+q] else self.set['shim.'+q])
    def held(self,q):
        """1 when spring and keepers hold valve q, 0 without a valve or its seat, -1 when nothing holds it up."""
        if not self.on['valve.'+q] or not self.on['valve_seat.'+q] or self.hurt('valve.'+q)>.5:return 0          # a bent or burnt valve no longer shuts
        return 1 if all(self.on[p] for p in ('retainer.'+q,'valve_spring.'+q,f'keeper.{q}a',f'keeper.{q}b')) else -1
    def spring(self,q):
        """Rate N/m and load N on the seat of the spring on valve q."""
        i='valve_spring.'+q;d=self.now(i);rate=coil_rate(d['wire'],d['coil'],d['active'])*(1+SPREAD['rate']*self.off_size(i,'rate'))
        sunk=0. if self.on['spring_seat.'+q] else .0015              # without its washer the spring stands lower in the head
        return rate,rate*max(0.,d['free']-SPRING_HEIGHT-sunk)*(1+SPREAD['load']*self.off_size(i,'load'))*(1-.12*self.worn[i])
    def warm_lash(self,q):
        """Lash in m at working temperature: the stem outgrows the head around it, or the other way round."""
        return self.lash(q)*1e-3-VALVE_LENGTH*(self.now('valve.'+q)['growth']*(HOT[q[1]]-20)-23e-6*(HEAD_HOT-20))
    def cam_angle(self,s,cam):
        """Crank degrees by which a camshaft opens its valves late."""
        # A chain without its tensioner or guide hangs slack: the cams run late by 6 and 3 degrees (estimates). A worn one is 3 degrees longer.
        slack=6.*(not self.on['chain_tensioner'])+3.*(not self.on['chain_guide'])+3.*self.worn['timing_chain']+3.*self.worn['chain_tensioner']*self.on['chain_tensioner']+2.*self.worn['chain_guide']*self.on['chain_guide']+.5*self.worn[f'cam_sprocket_{cam}.{s}']
        return slack+self.set[f'cam_timing_{cam}.{s}']+SPREAD['key']*self.off_size(f'cam_sprocket_{cam}.{s}','key')
    def volume(self,n):
        """Space over the piston of cylinder n at dead centre, m^3."""
        s=bank_of(n);return CHAMBER+SPREAD['chamber']*1e-6*self.off_size('head.'+s,f'chamber{n}')+math.pi/4*(SEALED**2*self.now('head_gasket.'+s)['thick']-BORE**2*self.deck(n))*1e-3-self.now(f'piston.{n}')['dome']*1e-6
    def deck(self,n):
        """mm by which piston n stands over the deck of its bank at dead centre."""
        return SPREAD['deck']*self.off_size('block','deck'+bank_of(n))
    def sealed(self,fluid):
        """Share of the oil or water that the seals keep in."""
        return math.prod(x for i,x in SEALS[fluid].items() if not self.on[i])
    def compression(self,n):
        v=self.volume(n);return 1+math.pi/4*BORE**2*2*THROW/v
    def cylinder(self,n,heat=None,inlet=None,hot=310.,outlet=None,octane=0.,spark=0.):
        """Cylinder n worked out by the laws, see engine/cylinder_out.def. `heat` is the boosted charge over the standard one.
        `inlet` and `outlet` are pressures at its valves in Pa at each speed, `hot` the K of its charge, `spark` rad earlier than the computer wants it."""
        import engine
        s=bank_of(n);mass=lambda i:VARIANT[i,self.variant[i]]['mass'];rows=dict(valve_state=[],valve_driven=[],valve_mass=[],valve_rate=[],valve_load=[],valve_play=[])
        for v in VALVES:
            q=f'{n}{v}';rate,load=self.spring(q)
            rows['valve_state'].append(self.held(q));rows['valve_driven'].append(float(self.on['tappet.'+q] and self.on[f"cam_{'intake' if v[0]=='i' else 'exhaust'}.{s}"]))
            rows['valve_mass'].append(sum(mass(f'{p}.{q}') for p in ('valve','retainer','shim','tappet'))+2*mass(f'keeper.{q}a')+mass('valve_spring.'+q)/3)      # a third of a spring moves with its end (Rayleigh)
            rows['valve_rate'].append(rate);rows['valve_load'].append(load);rows['valve_play'].append(self.warm_lash(q))
        slide,pin=self.moving(n);clamp,strong=self.rod_bolts(n)
        cams=[self.now(f'cam_{c}.{s}') for c in ('intake','exhaust')];crown=self.now(f'piston.{n}')['pocket']+self.now('head_gasket.'+s)['thick']-1-self.deck(n)
        return engine.cylinder(rpm=BASE_RPM,bore=BORE,crank_radius=THROW,rod_length=ROD,clearance=self.volume(n),ring_gap=[self.ring_gap(k,n)*1e-3 if self.on[f'ring_{k}.{n}'] else -1. for k in ('top','second')],ring_heat=(1. if heat is None else heat)+(0. if self.firm(f'oil_jet.{n}') else .5),bore_growth=self.now('block')['growth'],
            inlet_pressure=inlet or [0.]*16,inlet_temperature=hot,outlet_pressure=outlet or [0.]*16,octane=octane,spark=spark,scored=self.hurt(f'piston.{n}'),slide_mass=slide,pin_mass=pin,rod_clamp=clamp,rod_yield=strong,**rows,
            valve_diameter=[VALVE[k]['size'] for k in 'ie'],cam_half=[math.radians(c['half']) for c in cams],cam_lift=[c['lift']*(1-.05*self.worn[f'cam_{k}.{s}']) for k,c in zip(('intake','exhaust'),cams)],
            cam_centre=[math.radians(CENTRE[c[0]]+self.cam_angle(s,c)) for c in ('intake','exhaust')],pocket=[crown*1e-3]*2)
    def meeting(self,n):
        """The valves of cylinder n that reach the piston first."""
        hit=self.cylinder(n)['hit_rpm'];first=min((x for x in hit if x>0),default=0)+100;return [v for v,x in zip(VALVES,hit) if 0<x<=first]
    # ---------- pistons and rods ----------
    def ring_gap(self,k,n):
        """Cold end gap in mm of ring k ('top', 'second') of cylinder n in its bore. A new ring comes too tight and is filed."""
        i=f'ring_{k}.{n}';return RING_GAP[k=='second']-(RAW if self.serial.get(i) else 0.)+SPREAD['ring']*self.off_size(i,'gap')+self.set[i]+self.worn[i]+.5*self.worn['block']
    def ring_want(self,k):
        """An iron block grows less than an alloy one, so its rings need as much more gap."""
        return RING_GAP[k=='second']+math.pi*BORE*1e3*(14e-6-self.now('block')['growth'])*110
    def grams(self,k,n):
        """Mass in g of the bare piston or rod of cylinder n."""
        i={'piston':'piston','rod':'con_rod'}[k]+f'.{n}';return VARIANT[i,self.variant[i]]['mass']*1e3+(SPREAD[k]*(1+self.off_size(i,'mass'))/2 if self.serial.get(i) else 0.)-self.set[f'{k}_trim.{n}']
    def moving(self,n):
        """kg that go up and down with piston n, and kg of its rod that turn with the crank pin, without the cap. A third of a rod counts with the piston."""
        rest=sum(VARIANT[i,self.variant[i]]['mass'] for i in (f'{p}.{n}' for p in ('wrist_pin','ring_top','ring_second','ring_oil')) if self.on[i])+.0005*sum(self.on[f'pin_clip.{n}{e}'] for e in 'fr')
        piston=self.grams('piston',n)*1e-3*self.on[f'piston.{n}'];rod=self.grams('rod',n)*1e-3*self.on[f'con_rod.{n}'];return piston+rest+rod/3,rod*2/3+.018*self.on[f'rod_shell.{n}u']
    def rod_bolts(self,n):
        """Clamp and yield load in N of the two bolts of rod n, zero when its cap or wrist pin is missing."""
        if not self.on[f'rod_cap.{n}'] or not self.on[f'wrist_pin.{n}']:return 0.,0.
        ids=[i for i in PARTS[f'rod_cap.{n}']['fasteners'] if self.holds(i)];return sum(self.screws[i][1] for i in ids),sum(SCREWS[i]['yield']*min(1.,self.screws[i][0]/(.6*SCREWS[i]['turns'])) for i in ids)
    def leak_down(self,n):
        """Share in % of the test air that cylinder n loses, against the .040 in master orifice of a leak-down tester (FAA AC 43.13-1B)."""
        gaps=[.86*.0005*max(.01,self.ring_gap(k,n))*1e-3 if self.on[f'ring_{k}.{n}'] else 13.5e-6 for k in ('top','second')]
        hole=1/math.sqrt(sum(1/a**2 for a in gaps))+4e-6*self.hurt(f'piston.{n}')
        for v in VALVES:
            q=f'{n}{v}';open_=.01 if not self.held(q) else max(0.,-self.lash(q))*1e-3 if self.on['tappet.'+q] else 0.;hole+=math.pi*VALVE[v[0]]['size']*open_*.7
        hole+=2e-6*max(0.,2*self.worn['head_gasket.'+bank_of(n)]-1)
        if self.hurt('head_gasket.'+bank_of(n)):hole+=5e-6*self.hurt('head_gasket.'+bank_of(n))
        return 100*(1-1/(1+(hole/(.86*math.pi/4*.001016**2))**2))
    # ---------- crank, bearings and oil ----------
    def clearance(self,b):
        """Cold oil clearance in mm of bearing b ('main1', 'rod3') across the journal, with its cap bolted down."""
        k,q=b.rstrip('0123456789'),b.lstrip('mainrod');e=self.off_size;host,what=('block','bore'+q) if k=='main' else ('con_rod.'+q,'bore')
        journal=e('crankshaft','main'+q if k=='main' else f'pin{(int(q)+1)//2}')
        um=SPREAD[k+'_bore']*e(host,what)-SPREAD['journal']*journal+15*self.worn['crankshaft']
        for i in shells_of(b):um+=30*self.worn[i]-self.set[i]-SPREAD['shell']*e(i,'wall') if self.on[i] else 1500      # 1.5 mm of steel is missing
        return BEARING[k]+um*1e-3
    def end_float(self):
        """Play along the crank in mm, cold."""
        return FLOAT+sum(-self.set[i]-.015*self.off_size(i,'wall')+.1*self.worn[i] if self.on[i] else 2.3 for i in ('thrust_washer.f','thrust_washer.r'))+.04*self.off_size('crankshaft','cheeks')
    def oil_type(self):d=self.now('engine_oil_type') if self.on['engine_oil_type'] else dict(at40=77.,at100=13.5);return self.used_oil(dict(viscosity40=d['at40']*1e-6,viscosity100=d['at100']*1e-6))
    def oil_supply(self,temperature,litres,gaps,dry=False):
        """Pressure in the gallery and what reaches the bearings, engine/oil_out.def."""
        import engine
        on=self.on;pump=PUMP*self.firm('oilpump')*(on['oil_pickup'] and not dry)*(.5+.5*on['oil_filter']*self.oil_filter_flow())*(1-.25*self.worn['oil_pump']);k=[JOURNAL[b.rstrip('0123456789')][2] for b in BEARINGS]
        # Below two litres the pickup draws air. A leaking crank, jet or line empties the sump, which `litres` tells.
        jets=sum(JET if self.firm(f'oil_jet.{n}') else 12e-6 for n in range(1,9))
        return engine.oil(rpm=BEARING_RPM,pump=pump,relief=RELIEF,feed=k,clearance=[min(g,1e-3) for g in gaps],holes=HEAD_OIL*(1+.5*self.cap_wear())+60e-6*sum(not on[f'oil_plug.{n}'] for n in (1,2,3)),jets=jets,radius=.030,air=clip(litres/2,0.,1.),oil_temperature=temperature,**self.oil_type())
    def bearings(self,litres,charge,temperature=OIL_HOT[0],dry=False,late=(0.,)*5):
        """All 13 crankshaft bearings worked out by the laws, {name: engine/bearing_out.def}, and the oil supply. `charge` in Pa at the inlet valves and the wait of the spark in rad, at BEARING_RPM."""
        work=self.bearing_steps(litres,charge,temperature,dry,late)
        while True:
            try:next(work)
            except StopIteration as done:return done.value
    def bearing_steps(self,litres,charge,temperature=OIL_HOT[0],dry=False,late=(0.,)*5):
        """The same, one bearing at a time, so that a race can go on in between."""
        import engine
        warm=.5*JOURNAL['main'][0]*(self.now('block')['growth']-11e-6)*80                      # the block outgrows a steel journal
        gaps=[max(2e-6,self.clearance(b)*.5e-3+(warm if b[0]=='m' else 0.)) for b in BEARINGS];fires=self.now('crankshaft')['fires'] if self.on['crankshaft'] else [0]*8
        charge=[max(.5e5,4e3*round(p/4e3)) for p in charge];late=[round(x,2) for x in late];rods=[[round(x,5) for x in self.moving(n)] if self.on[f'con_rod.{n}'] and self.on[f'piston.{n}'] else (-1.,-1.) for n in range(1,9)]
        ratio=max((self.compression(n) for n in range(1,9)),default=9.8);supply=self.oil_supply(temperature,litres,gaps,dry);out={}
        def solve(b,gap):
            k=b.rstrip('0123456789');q=int(b[len(k):]);d,l,feed=JOURNAL[k];ns=[q] if k=='rod' else [n for n in range(2*q-3,2*q+1) if 1<=n<=8]
            row=[rods[n-1] for n in ns]+[(-1.,-1.)]*(4-len(ns));cap=.124+.036
            at=[(fires[n-1]*math.pi/2,-math.pi/4 if n%2 else math.pi/4) for n in ns]+[(0.,0.)]*(4-len(ns))
            if k=='rod':at[0]=(0.,0.)                                    # its load does not depend on where the cylinder stands
            return engine.bearing(rpm=BEARING_RPM,charge=charge,late=late,bore=BORE,crank_radius=THROW,rod_length=ROD,compression=ratio,main=float(k=='main'),slide_mass=[s for s,_ in row],pin_mass=[p+cap if s>=0 else -1. for s,p in row],
                fires=[a for a,_ in at],bank=[l_ for _,l_ in at],balance=BOBWEIGHT+cap,radius=d/2,length=l,clearance=gap,feed=feed,oil_temperature=temperature,pressure=supply['pressure'],supply=supply['supply_main' if k=='main' else 'supply_rod'],additives=float(not dry)*(1-.6*self.worn['engine_oil_type']),**self.oil_type())
        def opened(b,gap):
            # A cap is pressed on by two bolts from below and held by two from the sides. What the load has over them opens the bearing.
            # Below three tenths of its preload the cap can leave its seat, by up to .3 mm under the bolt heads (estimate). Oily faces hold .12.
            r=solve(b,gap);ids=PARTS['main_cap.'+b[4:]]['fasteners'];clamp=[self.screws[i][1] if self.holds(i) else 0. for i in ids];down=sum(clamp[:2])
            wide=3e-4*max(0.,1-down/(.3*sum(CLAMP[i] for i in ids[:2])))+max(0.,r['peak_down'][0]-down/.8)/CAP_RATE['down']+max(0.,r['peak_side'][0]-.12*down-sum(clamp[2:])/.8)/CAP_RATE['side']
            return gap+round(wide/2,7) if wide>5e-7 else gap
        # The loads do not depend on the gaps. An open bearing lets the oil out that the others need.
        wider=[]
        for b,g in zip(BEARINGS,gaps):
            wider.append(opened(b,g) if b[0]=='m' else g)
            if b[0]=='m':yield
        if wider!=gaps:gaps=wider;supply=self.oil_supply(temperature,litres,gaps,dry)
        for b,g in zip(BEARINGS,gaps):out[b]=solve(b,g);yield
        return out,supply
    def oil_litres(self):
        """Oil that stays in: a loose joint, a missing crank seal or an open jet lets it out."""
        return self.set['oil_level']*self.tight('oil')*self.sealed('oil')*max(0.,1-3*self.hurt('oil_cooler')) if self.on['sump'] and self.on['engine_oil_type'] else 0.
    # ---------- measuring ----------
    def reading(self,g):
        """True value of gauge `g`, and where it belongs on the parts that are there."""
        d=GAUGES[g];k,_,q=g.partition('.');low,high=d['low'],d['high']
        if k=='lash':return self.lash(q),low,high
        if k=='spring_load':
            v=self.now('valve_spring.'+q);load=self.spring(q)[1];want=coil_rate(v['wire'],v['coil'],v['active'])*(v['free']-SPRING_HEIGHT)
            if not self.on['spring_seat.'+q]:load+=.0015*self.spring(q)[0]           # the tester has its own seat
            return load,round(.96*want),round(1.04*want)
        if k.startswith('lobe_centre_'):late=self.cam_angle(q,k[12:]);return 110+(late if k.endswith('intake') else -late),low,high       # inlet after, exhaust before the dead centre between them
        if k.startswith('ring_gap_'):w=self.ring_want(k[9:])-RING_GAP[k.endswith('second')];return self.ring_gap(k[9:],q),round(low+w,2),round(high+w,2)
        if k.endswith('_mass'):
            i=d['part'];want=VARIANT[i,self.variant[i]]['mass']*1e3;return self.grams(k[:-5],q),round(want-.6,1),round(want+.6,1)
        if k=='bearing_clearance':return self.clearance(q),low,high
        if k=='crank_end_float':return self.end_float(),low,high
        if k=='chamber_volume':return CHAMBER*1e6+SPREAD['chamber']*self.off_size(d['part'],'chamber'+q),low,high
        if k=='deck_height':return self.deck(int(q)),low,high
        if k.startswith('valve_gap_'):
            a=0 if k.endswith('intake') else 2;return 1e3*min(min(self.cylinder(n)['valve_gap'][a:a+2]) for n in range(1 if q=='l' else 2,9,2) if self.on[f'piston.{n}']),low,high
        if k=='leak_down':return self.leak_down(int(q)),low,high
        raise ValueError('Nothing to measure')
    def do_measure(self,op):
        """Put a gauge on something. The answer is `measured`: {id, value, unit, low, high, ok}; the sizes themselves are never told otherwise."""
        d=GAUGES.get(op.get('id'))
        if not d:raise ValueError('Nothing to measure')
        for n in d['on']:
            if not self.on[n]:raise ValueError(f"Fit {PARTS[n]['name'].lower()} first")
        for n in d['off']:
            if self.on[n]:raise ValueError(f"Remove {PARTS[n]['name'].lower()} first")
        if d['part'] not in d['off'] and not self.on[d['part']]:raise ValueError(PARTS[d['part']]['name']+' is not fitted')
        x,low,high=self.reading(d['id']);x=round(round(x/d['step'])*d['step'],4)
        return self.changed(measured=dict(id=d['id'],value=x,unit=d['unit'],low=low,high=high,ok=low-1e-9<=x<=high+1e-9))
    # ---------- the crew ----------
    def best_shim(self,q):
        """The graded shim that brings valve q nearest to its lash."""
        a=ADJUST['shim.'+q];x=self.set['shim.'+q]+self.lash(q)-LASH[q[1]];return round(clip(a['min']+round((x-a['min'])/a['step'])*a['step'],a['min'],a['max']),4)
    def matched(self,i):
        """Settings that suit the parts next to part i, as {adjuster: value}, for the crew to make while it is still in reach."""
        k,_,q=i.partition('.');out={}
        if k=='shim' and abs(self.lash(q)-LASH[q[1]])>.026:out[i]=self.best_shim(q)
        if k in ('ring_top','ring_second') and self.on['block']:
            short=self.ring_want(k[5:])-self.ring_gap(k[5:],q)
            if short>.02:out[i]=round(min(ADJUST[i]['max'],self.set[i]+round(short,2)),4)
        if k in ('main_shell','rod_shell') and q[-1]=='l':
            b=k[:-6]+q[:-1];over=(self.clearance(b)-BEARING[b.rstrip('0123456789')])*1e3
            if abs(over)>4 and all(self.on[x] for x in shells_of(b)):out[i]=round(clip(self.set[i]+3*round(over/3),-12,12),4)
        if i=='thrust_washer.r' and not .10<=self.end_float()<=.20 and self.on['thrust_washer.f']:out[i]=round(clip(self.set[i]+.025*round((self.end_float()-FLOAT)/.025),-.10,.15),4)
        if k in ('piston','con_rod') and self.serial.get(i):
            w='rod' if k=='con_rod' else k;over=self.grams(w,q)-VARIANT[i,self.variant[i]]['mass']*1e3
            if over>.3:out[f'{w}_trim.{q}']=self.set[f'{w}_trim.{q}']+round(over*2)/2
        return out
    # ---------- running ----------
    def overlay(self,b,share):
        """Bearing b has lost `share` of its overlay. Without any it has seized on the journal."""
        for i in shells_of(b):
            if self.on[i]:
                self.worn[i]=min(1.,self.worn[i]+share)
                if self.worn[i]>=1:self.mark(i,'scored',1.)
        if share>=1 and self.on['crankshaft']:self.mark('crankshaft','scored',1.)
BOBWEIGHT=.588                            # kg at the crank radius that the counterweights take off for each rod: what turns and half of what goes up and down, as delivered
VALVE_LENGTH=.102
BASE_RPM=[1000,1600,2000,2600,3250,4000,4500,5200,6000,6800,7500,8000,8500,9000,9400,9800]
