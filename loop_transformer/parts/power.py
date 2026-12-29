"""Engine, turbochargers, cooling, gearbox and final drive. A 4.0 litre 90 degree twin-turbo V8 ahead of the rear axle."""
import math
from .book import turned,extra
from .materials import plate_mass,rod_mass,density
from . import internals
CRANK=.235;FRONT,REAR=-.55,-1.03       # crank height, block ends
BORES=[-.62,-.735,-.85,-.965]          # cylinder centres along Z
BANKS=(('l',1,'left'),('r',-1,'right'))
def cover(wells):
    """A cam cover: a box over each camshaft, joined between the four wells through which the spark plugs come out."""
    ends=[-.235,*(x for z in sorted(wells) for x in (z-.018,z+.018)),.235]
    return dict(shape='group',parts=[dict(shape='housing',size=[.066,.05,.47],ribs=5,finish='red',at=[d,0,0]) for d in (-.052,.052)]+[dict(shape='box',size=[.040,.036,round(b-a,4)],at=[0,-.004,round((a+b)/2,4)],finish='red') for a,b in zip(ends[::2],ends[1::2]) if b-a>.004],
        shell=dict(shape='housing',size=[.17,.05,.47],ribs=5,finish='red'))      # for what it meets on the road it is one closed cover
# From the cooler to the block, below the rail of the subframe and into the side of the block between the plugs of its oil gallery: with the floor off they come out straight down, before the cooler.
OIL_LINES=(((-.584,.112,-.968),(-.582,.108,-.925),(-.56,.108,-.885),(-.42,.115,-.84),(-.29,.115,-.765),(-.253,.150,-.745),(-.249,.205,-.745)),
           ((-.584,.228,-.752),(-.582,.200,-.762),(-.583,.140,-.775),(-.50,.128,-.78),(-.31,.128,-.82),(-.253,.155,-.835),(-.249,.205,-.835)))
def bank(s,h,out=0.):
    """A point on a cylinder bank axis, h from the crank centre."""
    c=math.sqrt(.5);return [s*(h*c+out*c),CRANK+h*c-out*c]
def add(a,b):return [a[i]+b[i] for i in range(3)]
UPRIGHT=[0,1,0];BACK=[0,0,-1];AHEAD=[0,0,1]

def power(b):
    b.group('engine','Engine');first=set(b.parts);b.group('air','Turbochargers and air');b.group('cooling','Cooling');b.group('gearbox','Gearbox and final drive')
    engine(b);internals.sections(b,[i for i in b.parts if i not in first]);air(b);cooling(b);gearbox(b)

def engine(b):
    E=lambda id,name,mass,pos,mesh,needs,**k:b.part(id,name,'engine',mass,pos,mesh,needs,**k)
    E('block','Engine block',0,[0,.33,-.79],dict(shape='block',size=[.44,.35,.48],cylinders=8,bank=90,finish='cast'),['subframe_rear'],explode=[0,.9,0],size=[.44,.30,.48],variants=[('alloy','Aluminium block',69.25,'',dict(growth=14e-6)),('iron','Iron block',111.25,'Strong and heavy. Its bores grow less, so the piston rings need more gap',dict(growth=10.5e-6))])
    for i,(x,z,n) in enumerate(((.30,-.62,'front left'),(-.30,-.62,'front right'),(.28,-1.24,'rear left'),(-.28,-1.24,'rear right'))):
        id=f'engine_mount.{i+1}';on='block' if i<2 else 'gear_case'
        b.part(id,f'{"Engine" if i<2 else "Gearbox"} mount, {n}','engine',0,[x,.27,z],dict(shape='bracket',size=[.09,.08,.07],bend='l',finish='alloy'),['subframe_rear'],rot=[0,0 if x>0 else math.pi,0],explode=[.4*(1 if x>0 else -1),.3,0],
               variants=[('race','Hard polymer mount',1.1,'',dict(rate=6e6)),('road','Rubber mount',1.5,'Comfortable, lets the engine move',dict(rate=1.4e6)),('solid','Solid mount',.9,'Passes every vibration on',dict(rate=4e7))])
        b.parts[id]['on']=on
        for d in (-1,1):b.screw(id,'subframe_rear' if i>1 else 'tub',[x+(.018+.018*d)*(1 if x>0 else -1),.242,z],[0,1,0],'M10x1.5',35,name='Mount bolt',joint=f'engine_mount.{i}',lock='patch')
    internals.block(b,E)
    MAINS=(-.56,-.675,-.79,-.905,-1.02);internals.bottom(b,E,MAINS,CRANK)
    b.part('crankshaft','Crankshaft','engine',0,[0,CRANK,-.79],dict(shape='shaft',radius=.030,length=.50,axis='z',finish='steel'),['block','thrust_washer.f','thrust_washer.r']+[f'main_shell.{i}u' for i in range(1,6)],explode=[0,.2,0],variants=[('flat','Flat-plane crank',19.7,'Light, revs freely',dict(inertia=.0475,fires=[0,1,6,3,2,5,4,7])),('cross','Cross-plane crank',23.2,'Heavy counterweights',dict(inertia=.0805,fires=[0,7,3,2,5,4,6,1]))])
    for i,z in enumerate(MAINS):
        b.part(f'main_cap.{i+1}',f'Main bearing cap {i+1}','engine',.62,[0,CRANK-.045,z],dict(shape='box',size=[.15,.05,.028],finish='iron'),['crankshaft',internals.lower_shell(b,E,i+1,z,CRANK)],explode=[0,-.25,0])
        b.spots(f'main_cap.{i+1}','block',[[x,CRANK-.075,z] for x in (-.055,.055)],[0,-1,0],'M12x1.75',90,name='Main cap bolt',load=.7,system='mains')
        b.spots(f'main_cap.{i+1}','block',[[x,CRANK-.045,z] for x in (-.150,.150)],None,'M8x1.25',75,name='Main cap side bolt',load=.6,system='mains')
    pistons=[('standard','Forged piston, 9.8:1',.322,'',dict(dome=1.177,pocket=5.5)),('high','Domed piston, 10.8:1',.352,'More torque, knocks sooner',dict(dome=6.969,pocket=5.6)),('low','Dished piston, 8.8:1',.302,'Accepts more boost',dict(dome=-6.101,pocket=6.5))]
    for n in range(8):
        s=1 if n%2==0 else -1;z=BORES[n//2]-(.010 if s<0 else 0);x,y=bank(s,.19);ax=[-s*.7071,-.7071,0]
        rad=math.pi/4*(1 if s>0 else -1)
        b.part(f'piston.{n+1}',f'Piston, cylinder {n+1}','engine',0,[x,y,z],dict(shape='rod',radius=.043,length=.052,finish='alloy'),[f'con_rod.{n+1}'],rot=[0,0,-rad],explode=[.35*s,.45,0],variants=pistons)
        x2,y2=bank(s,.10);big=bank(s,.025)
        b.part(f'con_rod.{n+1}',f'Connecting rod, cylinder {n+1}','engine',0,[x2,y2,z],dict(shape='rod',radius=.010,length=.15,ends='eye',finish='steel'),['crankshaft'],rot=[0,0,-rad],explode=[.28*s,.35,0],
               variants=[('steel','Forged steel rod',.42,'',{}),('titanium','Titanium rod',.24,'Lighter, so the rod bolts have less to hold at high revs',{})])
        b.parts[f'piston.{n+1}']['needs'].append('block');internals.piston(b,E,n+1,s,[x,y,z],big,ax,z,rad)
    E('oil_pump','Oil pump',1.95,[0,.17,-.60],dict(shape='housing',size=[.16,.07,.07],finish='alloy'),['main_cap.1','main_cap.2'],explode=[0,-.35,.2])
    b.spots('oil_pump','block',[[x,.133,z] for x in (-.06,.06) for z in (-.575,-.625)]+[[0,.133,-.60]],[0,-1,0],'M8x1.25',40,name='Oil pump bolt',grade='8.8',system='oilpump')
    internals.pickup(b,E)
    E('sump_gasket','Sump gasket',.09,[0,.1685,-.79],dict(shape='group',parts=[dict(shape='box',size=[.018,.0015,.49],at=[x,0,0],finish='rubber') for x in (-.155,.155)]+[dict(shape='box',size=[.292,.0015,.018],at=[0,0,z],finish='rubber') for z in (-.236,.236)]),['oil_pickup'],explode=[0,-.46,0])
    for i,x in enumerate((-.06,.06)):E(f'drain_washer.{i+1}',f'Copper washer, drain plug {i+1}',.003,[x,.1012,-.90],dict(shape='ring',radius=.011,inner=.0072,width=.0015,finish='gold'),['oil_pump'],explode=[0,-.56,0])
    b.part('sump','Oil sump','engine',0,[0,.135,-.79],dict(shape='housing',size=[.30,.065,.48],ribs=6,flange=True,finish='cast'),['oil_pump','oil_pickup','sump_gasket','drain_washer.1','drain_washer.2']+[f'main_cap.{i}' for i in range(1,6)]+[f'rod_cap.{i}' for i in range(1,9)],explode=[0,-.5,0],variants=[('baffled','Baffled dry sump',5.4,'',dict(oil=8.2)),('large','Large sump',7.0,'Carries more oil',dict(oil=10.5))])
    b.spots('sump','block',[[x,.150,-.79+z] for x in (-.158,.158) for z in (-.22,-.147,-.073,0,.073,.147,.22)]+[[x,.150,-.79+z] for x in (-.05,.05) for z in (-.249,.249)],[0,-1,0],'M6x1',25,name='Sump bolt',grade='8.8',load=.55,joint='sump.0')
    for i,x in enumerate((-.06,.06)):b.screw('sump','sump',[x,.101,-.90],[0,-1,0],'M14x1.5',14,name='Drain plug',grade='8.8',head='socket',load=.25,system='oil',id=f'sump.drain{i+1}')
    b.adjust('oil_level','Engine oil','sump',[.12,.50,-.58],UPRIGHT,'fill','l',0,10,.1,8)
    E('oil_filter','Oil filter',0,[-.214,.190,-.62],dict(shape='ring',radius=.038,inner=.0225,width=.09,axis='x',finish='gold'),['block'],explode=[-.4,-.1,0],variants=[('race','Steel mesh filter',.75,'',dict(flow=1.)),('paper','Paper filter',.65,'Restricts cold oil',dict(flow=.9))])
    E('engine_oil_type','Engine oil grade',.05,[.12,.17,-.58],dict(shape='tank',radius=.03,length=.08,finish='plastic'),['block'],explode=[.5,-.1,.2],variants=[('w40','0W-40',.05,'',dict(at40=77.,at100=13.5)),('w30','5W-30',.05,'Less drag, a thinner film in the bearings',dict(at40=61.7,at100=11.)),('w60','10W-60',.05,'A thicker film for wide clearances and hot oil, more drag',dict(at40=160.,at100=22.7))])
    b.screw('oil_filter','block',[-.264,.190,-.62],[-1,0,0],'M22x1.5',110,name='Filter bolt',grade='8.8',load=.15,system='oil')
    for s,g,n in BANKS:
        x,y=bank(g,.30);rot=[0,0,-g*math.pi/4]
        ax=[g*.7071,.7071,0]
        E(f'head_gasket.{s}',f'Head gasket, {n}',0,[*bank(g,.245),-.79],dict(shape='plate',size=[.15,.0015,.46],holes=4,finish='steel'),['block',f'head_dowel.{s}1',f'head_dowel.{s}2']+[f'{k}.{i}' for i in range(1 if g>0 else 2,9,2) for k in ('piston','rod_cap')],rot=rot,explode=[.45*g,.55,0],
          variants=[('mm10','1.0 mm',.30,'',dict(thick=1.)),('mm13','1.3 mm',.36,'Lowers compression a little',dict(thick=1.3)),('mm08','0.8 mm',.26,'Raises compression a little',dict(thick=.8))])
        firsts=range(1 if g>0 else 2,9,2);zs=(-.56,-.675,-.79,-.905,-1.02)
        E(f'head.{s}',f'Cylinder head, {n}',0,[x,y,-.79],dict(shape='head',size=[.17,.1365,.47],cylinders=4,at=[0,.0128,0],finish='cast'),[f'head_gasket.{s}'],rot=rot,explode=[.55*g,.65,0],size=[.17,.11,.47],com=[x,y,-.79])
        inside,tappets=internals.valvetrain(b,E,bank,g,s,n,firsts,lambda c:BORES[(c-1)//2]-(.010 if g<0 else 0));bare=round(internals.HEAD-sum(inside)-.55-.10,3)
        b.parts[f'head.{s}']['mass']=b.parts[f'head.{s}']['variants'][0]['mass']=bare
        internals.head_bolts(b,E,bank,g,s,n,zs)
        for ci,(cam,d) in enumerate((('intake',-.045),('exhaust',.045))):
            p=bank(g,.375,d)
            profiles=[('standard','Standard cam',2.4,'10.0 mm lift, 227 degrees at 1 mm',dict(lift=.0100,half=72.)),('long','Long-duration cam',2.4,'11.5 mm lift, 252 degrees at 1 mm. Better at high revs, weak low down',dict(lift=.0115,half=80.)),('torque','Short-duration cam',2.4,'8.8 mm lift, 205 degrees at 1 mm. Gives up power at high revs',dict(lift=.0088,half=65.))]
            E(f'cam_{cam}.{s}',f'{cam.capitalize()} camshaft, {n}',0,[*p,-.79],dict(shape='shaft',radius=.013,length=.46,axis='z',finish='steel'),[f'head.{s}',f'head_bolts.{s}',*(t for k,t in tappets if k==cam[0])],explode=[.6*g+.05*d,.8,0],variants=profiles)
            caps=internals.cam_caps(b,E,bank,g,s,n,cam,d,(-.575,-.6775,-.7925,-.9075,-1.005))
            E(f'cam_sprocket_{cam}.{s}',f'{cam.capitalize()} cam sprocket, {n}',.7,[*p,-.535],dict(shape='gear',radius=.045,inner=.007,width=.012,teeth=36,axis='z',finish='steel'),[f'cam_{cam}.{s}',caps[0]],explode=[.6*g,.8,.4])
            b.screw(f'cam_sprocket_{cam}.{s}',f'cam_{cam}.{s}',[*p,-.525],AHEAD,'M12x1.5',40,name='Sprocket bolt',load=.6,system=f'cam.{s}')
            lk=b.ring(f'cam_sprocket_{cam}.{s}',f'cam_{cam}.{s}',[*p,-.525],AHEAD,.026,3,'M6x1',16,name='Vernier screw',grade='8.8',head='socket',load=.55,system=f'cam.{s}')
            b.adjust(f'cam_timing_{cam}.{s}',f'{cam.capitalize()} cam timing, {n}',f'cam_sprocket_{cam}.{s}',[p[0],p[1]+.03,-.52],AHEAD,'hole','deg',-10,10,1,0,lk[0])
        cs=[f'cam_cap_{c}.{s}{i}' for c in ('intake','exhaust') for i in range(1,6)]
        E(f'cam_cover_gasket.{s}',f'Cam cover gasket, {n}',.05,[*bank(g,.4005),-.79],dict(shape='group',parts=[dict(shape='box',size=[.012,.0015,.46],at=[x,0,0],finish='rubber') for x in (-.079,.079)]),list(cs),rot=rot,explode=[.65*g,.9,0])
        E(f'cam_cover.{s}',f'Cam cover, {n}',1.85,[*bank(g,.425),-.79],cover([BORES[i]-(.010 if g<0 else 0)+.79 for i in range(4)]),[*cs,f'cam_cover_gasket.{s}'],rot=rot,explode=[.65*g,.95,0])
        for z in (-.585,-.70,-.82,-.93,-1.0):
            for d in (-.094,.094):b.screw(f'cam_cover.{s}',f'head.{s}',[*bank(g,.412,d),z],ax,'M6x1',28,name='Cam cover bolt',grade='8.8',load=.4,system='oil')
        internals.gauges(b,firsts,s)
        for i,cyl in enumerate(firsts):
            z=BORES[i]-(.010 if g<0 else 0);p=bank(g,.33)
            E(f'plug.{cyl}',f'Spark plug, cylinder {cyl}',0,[*p,z],dict(shape='rod',radius=.007,length=.07,finish='ceramic'),[f'head.{s}'],rot=rot,explode=[.75*g,1.0,0],
              variants=[('heat8','Heat range 8',.05,'',dict(heat=8)),('heat7','Heat range 7',.05,'Runs hotter, cleans itself',dict(heat=7)),('heat9','Heat range 9',.05,'Runs colder, resists knock',dict(heat=9))])
            b.screw(f'plug.{cyl}',f'head.{s}',[*bank(g,.366),z],ax,'M12x1.25',19,name='Spark plug thread',grade='8.8',load=.22,system=f'cylinder.{cyl}',id=f'plug.{cyl}.thread',size=16)
            b.adjust(f'plug_gap.{cyl}',f'Spark plug gap, cylinder {cyl}',f'plug.{cyl}',[*bank(g,.30),z],ax,'shim','mm',.3,1.2,.05,.7)
            E(f'coil.{cyl}',f'Ignition coil, cylinder {cyl}',.28,[*bank(g,.43),z],dict(shape='box',size=[.035,.05,.05],finish='black'),[f'plug.{cyl}',f'cam_cover.{s}'],rot=rot,explode=[.8*g,1.15,0])
            b.screw(f'coil.{cyl}',f'cam_cover.{s}',[*bank(g,.46,.02),z],ax,'M6x1',20,name='Coil screw',grade='8.8',head='socket',load=.4,system=f'cylinder.{cyl}')
            q=bank(g,.32,-.095)
            E(f'injector.{cyl}',f'Fuel injector, cylinder {cyl}',0,[*q,z],dict(shape='rod',radius=.010,length=.07,finish='black'),[f'head.{s}'],rot=[0,0,g*.5],explode=[.35*g,1.0,0],variants=[('standard','Standard injector',.12,'',dict(flow=1.)),('large','Large injector',.13,'Feeds more power, coarse at idle',dict(flow=1.25)),('small','Small injector',.11,'Runs lean at full power',dict(flow=.88))])
            b.screw(f'injector.{cyl}',f'head.{s}',[q[0],q[1]+.03,z+.02],UPRIGHT,'M6x1',22,name='Injector clamp bolt',grade='8.8',load=.45,system=f'cylinder.{cyl}')
        q=bank(g,.36,-.10)
        E(f'fuel_rail.{s}',f'Fuel rail, {n}',.8,[*q,-.79],dict(shape='tube',radius=.011,inner=.008,length=.44,axis='z',finish='alloy'),[f'injector.{i}' for i in firsts],explode=[.35*g,1.15,0])
        b.spots(f'fuel_rail.{s}',f'head.{s}',[[q[0],q[1]+.012,z] for z in (-.65,-.77,-.88)],UPRIGHT,'M6x1',30,name='Fuel rail bolt',grade='8.8',system='fuel')
    E('timing_chain','Timing chain',1.2,[0,.40,-.535],dict(shape='belt',path=[[0,-.14,0],[.25,.10,0],[.12,.13,0],[-.12,.13,0],[-.25,.10,0]],width=.012,thickness=.008,finish='steel'),[f'cam_sprocket_{c}.{s}' for c in ('intake','exhaust') for s in 'lr']+['crankshaft','head_bolts.l','head_bolts.r'],explode=[0,.6,.6])
    for id,nm,x,screw in (('chain_tensioner','Chain tensioner',.052,'Chain tensioner bolt'),('chain_guide','Chain guide rail',-.052,'Chain guide bolt')):
        E(id,nm,.34 if x>0 else .16,[x,.375,-.535],dict(shape='box',size=[.030,.09,.014],finish='steel' if x>0 else 'plastic'),['timing_chain'],explode=[0,.6,.7]);k=1 if x>0 else 2
        b.screw(id,'block',[x,.355,-.527],AHEAD,'M8x1.25',30,name=screw,grade='8.8',system='chain',id=f'timing_chain.s{k}')
        b.screw(id,'block',[x,.395,-.527],AHEAD,'M8x1.25',30,name=screw,grade='8.8',system='chain')
    E('timing_cover_gasket','Timing cover gasket',.06,[0,.36,-.531],dict(shape='group',parts=[dict(shape='box',size=[.012,.34,.0015],at=[x,0,0],finish='rubber') for x in (-.236,.236)]+[dict(shape='box',size=[.46,.012,.0015],at=[0,y,0],finish='rubber') for y in (-.176,.176)]),['chain_tensioner','chain_guide'],explode=[0,.6,.75])
    E('timing_cover','Timing cover',3.04,[0,.36,-.515],dict(shape='housing',size=[.50,.38,.03],flange=True,finish='cast'),['timing_chain','timing_cover_gasket'],explode=[0,.6,.8])
    b.spots('timing_cover','block',[[x*s,y,-.498] for s in (1,-1) for x,y in ((.05,.185),(.12,.22),(.17,.30),(.22,.38),(.23,.46),(.12,.50))],AHEAD,'M6x1',30,name='Timing cover bolt',grade='8.8',load=.5,system='oil')
    E('crank_seal.f','Crank oil seal, front',.035,[0,CRANK,-.500],dict(shape='ring',radius=.032,inner=.022,width=.008,axis='z',finish='rubber'),['timing_cover','crankshaft'],explode=[0,0,.95])
    E('crank_pulley','Crank damper',0,[0,CRANK,-.485],dict(shape='gear',radius=.075,inner=.009,width=.03,teeth=60,axis='z',finish='black'),['timing_cover','crank_seal.f'],explode=[0,0,1.],variants=[('damped','Damped pulley',2.6,'',dict(inertia=.008,harsh=0.)),('light','Light pulley',1.1,'Revs freely, hard on the crank',dict(inertia=.002,harsh=.04))])
    b.screw('crank_pulley','crankshaft',[0,CRANK,-.465],AHEAD,'M16x1.5',50,name='Crank bolt',load=.6,system='belt')
    fw=[('light','Light steel flywheel',5.2,'',dict(inertia=.030)),('standard','Dual-mass flywheel',10.5,'Smooth, slow to rev',dict(inertia=.085)),('alloy','Alloy flywheel',3.6,'Very quick to rev',dict(inertia=.019))]
    E('crank_seal.r','Crank oil seal, rear',.090,[0,CRANK,-1.040],dict(shape='ring',radius=.055,inner=.042,width=.009,axis='z',finish='rubber'),['block','crankshaft'],explode=[0,0,-.2])
    E('flywheel','Flywheel',0,[0,CRANK,-1.055],dict(shape='gear',radius=.13,inner=.02,width=.018,teeth=110,axis='z',finish='steel'),['crankshaft','block','crank_seal.r'],explode=[0,0,-.25],variants=fw)
    b.ring('flywheel','crankshaft',[0,CRANK,-1.066],BACK,.038,8,'M10x1',28,name='Flywheel bolt',grade='12.9',lock='patch',load=.7,system='clutch')
    E('alternator','Alternator',0,[.23,.30,-.52],dict(shape='rod',radius=.055,length=.12,axis='z',finish='alloy'),['block'],explode=[.6,.1,.4],variants=[('standard','150 A alternator',5.1,'',dict(drag=1.)),('small','90 A alternator',3.4,'Less drag',dict(drag=.6))])
    b.spots('alternator','block',[[.18,.26,-.50],[.28,.26,-.50],[.23,.366,-.50]],AHEAD,'M8x1.25',60,name='Alternator bolt',grade='8.8',system='belt')
    b.screw('alternator','alternator',[.292,.30,-.55],[1,0,0],'M8x1.25',10,name='Charge cable nut',grade='8.8',head='nut',load=.35,system='charge')
    E('drive_belt','Accessory belt',.18,[0,.28,-.485],dict(shape='group',parts=[dict(shape='belt',path=[[.0,-.12,0],[.27,.0,0],[.23,.07,0],[-.13,.09,0],[-.17,0,0]],width=.022,thickness=.004,finish='rubber'),*extra(dict(shape='gear',radius=.027,inner=.006,width=.022,axis='z',at=[.12,.05,0],finish='steel'))]),['crank_pulley','alternator','water_pump'],explode=[0,.2,1.2])
    b.screw('drive_belt','block',[.12,.33,-.470],AHEAD,'M10x1.5',45,name='Belt tensioner bolt',grade='8.8',system='belt',id='drive_belt.tensioner')
    b.adjust('belt_tension','Accessory belt tension','drive_belt',[.12,.35,-.485],AHEAD,'thread','turn',-4,4,.25,0,'drive_belt.tensioner')
    E('starter','Starter motor',3.3,[-.20,.24,-.98],dict(shape='rod',radius=.038,length=.17,axis='z',finish='black'),['block','flywheel'],explode=[-.6,-.1,0],data=dict(constant=.034,ohm=.0055,drag=.4,teeth=9))      # as a 1.4 kW starter with a reduction gear is tested in workshops
    b.spots('starter','block',[[-.24,.24,-1.03],[-.16,.24,-1.03]],BACK,'M10x1.5',40,name='Starter bolt',grade='8.8',system='starter')
    b.screw('starter','starter',[-.245,.24,-.93],[-1,0,0],'M8x1.25',10,name='Starter cable nut',grade='8.8',head='nut',load=.35,system='starter')
    # Engine computer maps.
    for id,n,u,lo,hi,st,d in (('boost','Boost target','bar',.4,1.3,.02,.8),('mixture','Mixture (lambda)','',.76,1.02,.01,.86),('ignition','Ignition advance','deg',-10,8,.5,0),('limiter','Rev limit','rpm',7000,9400,50,9000),('idle','Idle speed','rpm',800,1600,25,1050),
                              ('pedal25','Throttle at quarter pedal','%',5,60,1,25),('pedal50','Throttle at half pedal','%',20,85,1,50),('pedal75','Throttle at three-quarter pedal','%',45,98,1,75),('blip','Downshift blip','%',0,100,5,80)):
        b.adjust('map_'+id,n,'ecu',[-.32,.465,1.08],UPRIGHT,'map',u,lo,hi,st,d)
    for g in range(1,7):
        b.adjust(f'map_up.{g}',f'Upshift from gear {g}','ecu',[-.32,.465,1.08],UPRIGHT,'map','rpm',5500,9300,50,8700)
        b.adjust(f'map_down.{g+1}',f'Downshift from gear {g+1}','ecu',[-.32,.465,1.08],UPRIGHT,'map','rpm',2500,7000,50,4800)
    # Delivered like a race car: ABS and traction control on, stability control off. The gain above 0 turns it on.
    for id,n,u,lo,hi,st,d in (('abs','ABS','',0,1,1,1),('abs_slip_front','ABS slip, front','%',4,30,1,12),('abs_slip_rear','ABS slip, rear','%',4,30,1,10),('abs_release','ABS release rate','/s',2,30,1,14),('abs_apply','ABS reapply rate','/s',1,15,.5,6),
                              ('tc','Traction control','',0,1,1,1),('tc_cut','Traction control cut rate','/s',2,30,1,12),('tc_return','Traction control return rate','/s',1,15,.5,4),('esc','Stability control gain','%',0,100,5,0),('esc_limit','Stability control threshold','deg',2,30,1,10),('esc_max','Stability control maximum brake','%',5,60,5,25)):
        b.adjust('map_'+id,n,'chassis_computer',[.32,.36,.98],UPRIGHT,'map',u,lo,hi,st,d)
    for g in range(1,8):b.adjust(f'map_tc_slip.{g}',f'Traction control slip, gear {g}','chassis_computer',[.32,.36,.98],UPRIGHT,'map','%',2,35,1,(12,12,11,11,10,10,10)[g-1])

def air(b):
    A=lambda id,name,mass,pos,mesh,needs,**k:b.part(id,name,'air',mass,pos,mesh,needs,**k)
    for s,g,n in BANKS:
        firsts=list(range(1 if g>0 else 2,9,2));p=bank(g,.32,.10);j=0 if g>0 else 1
        t=[.40*g,.36,-1.10];inlet=[.329*g,t[1]+.0855*g,-1.038]
        A(f'header_gasket.{s}',f'Exhaust manifold gasket, {n}',.045,[p[0]+.002*g,p[1]-.002,-.79],dict(shape='group',parts=[dict(shape='ring',radius=.026,inner=.018,width=.0015,at=[0,0,z+.79],finish='steel') for z in BORES]),[f'head.{s}',f'head_bolts.{s}'],rot=[0,0,g*math.pi/4],explode=[.65*g,.1,0])
        A(f'header.{s}',f'Exhaust manifold, {n}',0,[p[0],p[1],-.79],dict(shape='group',parts=[dict(shape='pipe',path=[[0,0,z+.79],[.05*g,-.03,z+.79],[inlet[0]-p[0],inlet[1]-p[1],-.248]],radius=.018,flange=True,finish='titanium') for z in BORES]),[f'head.{s}',f'head_bolts.{s}',f'header_gasket.{s}'],explode=[.75*g,.1,0],size=[.086,.086,.466],com=[p[0]+.025*g,p[1]-.025,-.835],
          variants=[('equal','Equal-length tubes',6.2,'',dict(pipe=(1.6,.040))),('log','Cast log manifold',8.5,'Robust, holds the gas back at high revs',dict(pipe=(4.5,.038))),('long','Long tubes',7.1,'Best at high revs',dict(pipe=(1.9,.044)))])
        for i,z in enumerate(BORES):
            for d in (-.03,.03):b.screw(f'header.{s}',f'head.{s}',[p[0]+.02*g,p[1]-.015,z+d],[g*.7071,-.7071,0],'M8x1.25',22,name='Manifold nut',grade='A4-70',head='nut',load=.5,joint='exhaust.0',size=12)
        A(f'turbo.{s}',f'Turbocharger, {n}',0,t,dict(shape='turbo',radius=.075,axis='x'),[f'header.{s}'],rot=[math.pi,0,0] if g>0 else [0,math.pi,0],explode=[.85*g,.2,-.2],size=[.18,.18,.18],
          variants=[('mid','58 mm turbo',8.4,'',dict(wheel=.029,nozzle=6.2e-4,max=1.25)),('small','50 mm turbo',7.2,'Quick response, runs out of flow',dict(wheel=.025,nozzle=4.6e-4,max=1.0)),('big','67 mm turbo',10.2,'Slow to spool, strong at the top',dict(wheel=.0335,nozzle=8.3e-4,max=1.6))])
        b.ring(f'turbo.{s}',f'header.{s}',[inlet[0],inlet[1],-1.028],AHEAD,.037,4,'M8x1.25',28,start=.785,name='Turbo flange nut',grade='A4-70',head='nut',lock='tab',load=.55,joint=f'turbo.{j}')
        A(f'turbo_oil.{s}',f'Turbo oil line, {n}',.35,[t[0],t[1]+.05,t[2]],dict(shape='hose',path=[[0,.03,0],[-.03*g,.06,.05],[-.205*g,-.12,.24]],radius=.005,finish='steel'),[f'turbo.{s}'],explode=[.8*g,.45,-.2],size=[.23,.09,.13],com=[t[0]-.11*g,t[1]+.09,t[2]+.06])
        b.screw(f'turbo_oil.{s}',f'turbo.{s}',[t[0],t[1]+.085,t[2]],UPRIGHT,'M10x1',18,name='Oil banjo bolt',grade='8.8',load=.4,system='oil');b.screw(f'turbo_oil.{s}','block',[.20*g,.285,-.86],[g,-1,0],'M10x1',18,name='Oil banjo bolt',grade='8.8',load=.4,system='oil')
        A(f'wastegate.{s}',f'Wastegate actuator, {n}',.9,[.49*g,.40,-1.0],dict(shape='rod',radius=.028,length=.05,axis='z',finish='blue'),[f'turbo.{s}'],explode=[1.*g,.3,0])
        b.spots(f'wastegate.{s}',f'turbo.{s}',[[.49*g,.436,-.99],[.49*g,.364,-.99]],AHEAD,'M6x1',18,name='Actuator bolt',grade='8.8',system=f'wastegate.{s}')
        b.screw(f'wastegate.{s}',f'wastegate.{s}',[.49*g,.40,-.965],AHEAD,'M6x1',7,name='Actuator rod lock nut',grade='8.8',head='nut',load=.4,system=f'wastegate.{s}',id=f'wastegate.{s}.lock')
        b.adjust(f'wastegate.{s}',f'Wastegate rod, {n}',f'wastegate.{s}',[.49*g,.40,-.960],AHEAD,'thread','turn',-5,5,.25,0,f'wastegate.{s}.lock')
        A(f'intercooler.{s}',f'Intercooler, {n}',0,[.691*g,.42,-.83],dict(shape='radiator',size=[.10,.30,.26],tanks='ends',finish='alloy'),['subframe_rear'],explode=[1.2*g,.1,0],variants=[('standard','Standard core',5.2,'',dict(cool=1.,volume=.0030)),('large','Thick core',7.4,'Cooler air, slower response',dict(cool=1.25,volume=.0042)),('small','Slim core',3.6,'Heats up on long climbs',dict(cool=.72,volume=.0021))])
        b.spots(f'intercooler.{s}','subframe_rear',[[.6225*g,y,z] for y in (.29,.55) for z in (-.73,-.93)],[-g,0,0],'M6x1',22,name='Intercooler bolt',grade='8.8',system='intercooler')
        for k2,(nm,path,c) in enumerate((('hot',[[0,0,0],[.12*g,.05,.05],[.206*g,-.02,.15]],[t[0]+.03*g,t[1]+.02,t[2]+.06]),('cold',[[0,0,0],[-.23*g,.27,0],[-.536*g,.09,-.04]],[.686*g,.55,-.73]))):
            id=f'boost_pipe_{nm}.{s}';A(id,f'{"Turbo to intercooler" if nm=="hot" else "Intercooler to throttle"} pipe, {n}',.8,c,dict(shape='pipe',path=path,radius=.026,finish='alloy'),[f'turbo.{s}' if nm=='hot' else 'plenum',f'intercooler.{s}'],explode=[1.*g,.5,0],**({} if nm=='hot' else dict(size=[.602,.352,.102],com=[.435*g,.70,-.745])))
            for e,pt in enumerate((path[0],path[-1])):b.screw(id,f'intercooler.{s}' if (e==1)==(nm=='hot') else (f'turbo.{s}' if nm=='hot' else 'plenum'),[c[0]+pt[0],c[1]+pt[1]+.012,c[2]+pt[2]+.042],UPRIGHT,'M6x1',30,name='Hose clamp screw',grade='A4-70',head='hex',load=.35,system='boost',size=7)
        A(f'air_filter.{s}',f'Air filter, {n}',0,[.54*g,.62,-1.20],dict(shape='group',parts=[dict(shape='rod',radius=.06,length=.16,axis='x',finish='red'),*extra(dict(shape='pipe',path=[[-.08*g,0,0],[-.065*g,-.10,.05],[-.01*g,-.26,.10]],radius=.036,flange=False,finish='black'))]),[f'turbo.{s}'],explode=[1.1*g,.6,-.2],variants=[('cotton','Cotton filter',.8,'',dict(pipe=(2.0,.070))),('foam','Foam race filter',.5,'Breathes freely, lets dust in',dict(pipe=(1.4,.070))),('paper','Paper filter',.9,'Clean air, less flow',dict(pipe=(3.5,.070)))])
        b.screw(f'air_filter.{s}',f'turbo.{s}',[.525*g,.36-.055,-1.112],BACK,'M6x1',25,name='Filter clamp screw',grade='A4-70',load=.35,system='filter',size=7)
        A(f'downpipe.{s}',f'Downpipe, {n}',0,[.40*g,.34,-1.20],dict(shape='pipe',path=[[0,0,0],[-.05*g,-.04,-.20],[-.12*g,.10,-.45]],radius=.034,flange=True,finish='titanium'),[f'turbo.{s}'],explode=[.8*g,.1,-.7],variants=[('open','Open downpipe',2.4,'',dict(pipe=(1.0,.068))),('catalyst','With catalyst',4.6,'Cleaner, restricts flow',dict(pipe=(7.0,.068)))])
        b.screw(f'downpipe.{s}',f'turbo.{s}',[.40*g,.395,-1.195],UPRIGHT,'M8x1.25',35,name='V-band clamp nut',grade='A4-70',head='nut',load=.45,joint='exhaust.0')
    for s,g,n in BANKS:A(f'intake_gasket.{s}',f'Intake manifold gasket, {n}',.04,[.128*g,.535,-.79],dict(shape='group',parts=[dict(shape='box',size=[.050,.0015,.44],at=[0,0,0],finish='rubber')]),[f'head.{s}',f'head_bolts.{s}'],rot=[0,0,-g*math.pi/4],explode=[.05*g,1.0,0])
    A('intake_manifold','Intake manifold',5.6,[0,.53,-.79],dict(shape='group',parts=[dict(shape='housing',size=[.22,.07,.46],ribs=8,finish='cast'),*extra(dict(shape='plate',size=[.29,.008,.46],at=[0,.014,0],finish='cast'))]),['head.l','head.r','head_bolts.l','head_bolts.r','intake_gasket.l','intake_gasket.r'],explode=[0,1.1,0])
    b.spots('intake_manifold','head.l',[[.134,.553,z] for z in (-.575,-.6775,-.7925,-.9075,-1.005)],[-1,1,0],'M8x1.25',35,name='Intake manifold bolt',grade='8.8',joint='intake.0')
    b.spots('intake_manifold','head.r',[[-.134,.553,z] for z in (-.575,-.6775,-.7925,-.9075,-1.005)],[1,1,0],'M8x1.25',35,name='Intake manifold bolt',grade='8.8',joint='intake.0')
    A('plenum','Plenum',0,[0,.63,-.79],dict(shape='housing',size=[.26,.11,.46],finish='carbon'),['intake_manifold'],explode=[0,1.35,0],variants=[('standard','Standard plenum',3.1,'',dict(pipe=(1.0,.042),volume=.013)),('large','Large plenum',3.9,'Better at high revs, slower',dict(pipe=(.8,.042),volume=.017)),('small','Small plenum',2.5,'Quick response',dict(pipe=(1.3,.042),volume=.009))])
    b.spots('plenum','intake_manifold',[[x,.590,z] for x in (-.142,.142) for z in (-.59,-.72,-.86,-.99)],UPRIGHT,'M6x1',22,name='Plenum bolt',grade='8.8',joint='intake.0')
    A('throttle_body','Throttle body',0,[0,.66,-.545],dict(shape='tube',radius=.044,inner=.040,length=.06,axis='z',finish='alloy'),['plenum'],explode=[0,1.3,.35],variants=[('mm80','80 mm',1.6,'',dict(pipe=(.4,.080),time=.07)),('mm90','90 mm',1.9,'Touchier, breathes better',dict(pipe=(.4,.090),time=.055)),('mm70','70 mm',1.3,'Gentle, chokes at the top',dict(pipe=(.4,.070),time=.08))])
    b.ring('throttle_body','plenum',[0,.66,-.515],AHEAD,.055,4,'M6x1',40,name='Throttle body bolt',grade='8.8',joint='intake.0',start=.785)
    A('blow_off','Blow-off valve',.45,[.10,.70,-.60],dict(shape='rod',radius=.025,length=.05,finish='red'),['plenum'],explode=[.2,1.5,.2])
    b.spots('blow_off','plenum',[[.07,.69,-.60],[.13,.69,-.60]],UPRIGHT,'M6x1',16,name='Blow-off valve screw',grade='8.8',head='socket',system='boost')
    A('exhaust','Silencer and tailpipes',0,[0,.50,-1.72],dict(shape='group',parts=[dict(shape='rod',radius=.075,length=.62,axis='x',finish='titanium')]+[dict(shape='tube',**{'from':[x,0,-.05],'to':[x,-.003,-.50]},radius=.052,inner=.049,finish='titanium') for x in (-.125,.125)]),['downpipe.l','downpipe.r'],explode=[0,.2,-1.2],
      variants=[('titanium','Titanium silencer',13.5,'',dict(pipe=(3.0,.068))),('steel','Steel road silencer',24.,'Quiet, restricts flow',dict(pipe=(6.0,.068))),('straight','Straight pipes',4.1,'Loud, breathes best',dict(pipe=(1.2,.068)))])
    for s,g,_ in BANKS:b.ring('exhaust',f'downpipe.{s}',[.28*g,.44,-1.638],AHEAD,.044,3,'M8x1.25',30,start=0 if g>0 else math.pi,name='Exhaust flange nut',grade='A4-70',head='nut',load=.5,joint='exhaust.0')
    b.spots('exhaust','subframe_rear',[[.33,.56,-1.70],[-.33,.56,-1.70]],UPRIGHT,'M8x1.25',30,name='Exhaust hanger bolt',grade='8.8',joint='exhaust.0')

def cooling(b):
    C=lambda id,name,mass,pos,mesh,needs,**k:b.part(id,name,'cooling',mass,pos,mesh,needs,**k)
    C('radiator','Radiator',0,[0,.262,2.118],dict(shape='radiator',size=[.74,.235,.055],tanks='sides',finish='black'),['subframe_front'],explode=[0,.5,.8],variants=[('standard','Aluminium radiator',7.8,'',dict(area=1.)),('large','Thick radiator',10.6,'Cooler, more drag',dict(area=1.3)),('small','Slim radiator',5.4,'Light, less margin',dict(area=.75))])
    b.spots('radiator','subframe_front',[[x,y,2.049] for x in (-.37,.37) for y in (.168,.356)],BACK,'M8x1.25',28,name='Radiator bolt',grade='8.8',joint='cooler.0')
    b.adjust('radiator_tape','Radiator blanking tape','radiator',[0,.365,2.148],AHEAD,'hole','%',0,75,5,0)
    b.part('radiator_fan','Radiator fan','cooling',2.2,[0,.262,2.07],dict(shape='disc',radius=.108,inner=.04,width=.03,axis='z',finish='black'),['radiator'],explode=[0,.5,.6])
    b.ring('radiator_fan','radiator',[0,.262,2.055],BACK,.113,4,'M6x1',18,name='Fan screw',grade='8.8',head='torx',load=.4,system='water_fan')
    C('oil_cooler','Oil cooler',0,[-.690,.170,-.86],dict(shape='radiator',size=[.24,.16,.06],tanks='ends',finish='black'),['subframe_rear'],rot=[0,-math.pi/2,0],explode=[-.5,-.4,0],variants=[('standard','19-row cooler',3.1,'',dict(area=1.)),('large','28-row cooler',4.4,'Cooler oil, more drag',dict(area=1.45)),('small','13-row cooler',2.2,'Light',dict(area=.7))])
    b.spots('oil_cooler','subframe_rear',[[-.690,y,z] for y in (.103,.237) for z in (-.80,-.92)],[-1,0,0],'M6x1',75,name='Oil cooler bolt',grade='8.8',joint='cooler.1')
    b.part('oil_cooler_lines','Oil cooler lines','cooling',1.1,[-.41,.15,-.86],dict(shape='group',parts=[dict(shape='hose',path=[[round(a-b,4) for a,b in zip(p,(-.41,.15,-.86))] for p in q],radius=.010,finish='black') for q in OIL_LINES]),['oil_cooler'],explode=[0,-.6,0],size=[.42,.12,.10],com=[-.41,.15,-.84])
    for i,(p,on) in enumerate(((OIL_LINES[0][0],'oil_cooler'),(OIL_LINES[1][0],'oil_cooler'),(OIL_LINES[0][-1],'block'),(OIL_LINES[1][-1],'block'))):b.screw('oil_cooler_lines',on,p,[1 if i<2 else -1,0,0],'M18x1.5',40,name='Oil line union',grade='7075',load=.3,system='oil')
    b.adjust('oil_thermostat','Oil thermostat plate','oil_cooler',[-.665,.17,-.735],AHEAD,'hole','%',20,100,10,100)
    C('water_pump_gasket','Water pump gasket',.015,[-.13,.33,-.4985],dict(shape='ring',radius=.068,inner=.045,width=.0015,axis='z',finish='rubber'),['timing_cover'],explode=[-.3,.2,.8])
    C('water_pump','Water pump',0,[-.13,.33,-.495],dict(shape='rod',radius=.055,length=.06,axis='z',finish='cast'),['timing_cover','water_pump_gasket'],explode=[-.3,.2,.9],variants=[('standard','Belt pump',2.3,'',dict(flow=1.,drag=1.)),('high','High-flow pump',2.6,'Cools better at low revs, takes power',dict(flow=1.18,drag=1.5)),('electric','Electric pump',1.7,'No belt drag, less flow',dict(flow=.88,drag=.2))])
    b.ring('water_pump','block',[-.13,.33,-.475],AHEAD,.063,6,'M6x1',45,name='Water pump bolt',grade='8.8',system='water')
    b.part('thermostat','Thermostat housing','cooling',0,[-.05,.50,-.52],dict(shape='rod',radius=.03,length=.05,axis='z',finish='alloy'),['block','timing_cover'],explode=[-.1,.8,.7],variants=[('c82','82 C thermostat',.4,'',dict(opens=82.)),('c71','71 C thermostat',.4,'Opens early, slow to warm',dict(opens=71.)),('c92','92 C thermostat',.4,'Runs hot',dict(opens=92.))])
    b.spots('thermostat','block',[[-.088,.50,-.50],[-.012,.50,-.50]],AHEAD,'M6x1',35,name='Thermostat bolt',grade='8.8',system='water')
    b.part('coolant_pipes','Coolant pipes','cooling',4.2,[0,.13,.7],dict(shape='group',parts=[dict(shape='pipe',path=q,radius=.018,finish='alloy') for q in ([[.26,.07,1.38],[.16,-.035,1.0],[.16,-.04,.6],[.16,-.04,-.6],[.16,-.04,-.95],[.16,-.02,-1.10],[-.05,.37,-1.19]],[[-.26,.07,1.38],[-.16,-.035,1.0],[-.16,-.04,.6],[-.16,-.04,-.6],[-.16,-.04,-.92],[-.16,-.02,-1.05],[-.13,.20,-1.16]])]+extra(dict(shape='hose',path=[[-.35,.450,-1.25],[-.35,.17,-1.20],[-.17,-.03,-1.10]],radius=.010,finish='black'))),['radiator','water_pump','thermostat'],explode=[0,-.6,0],size=[.4,.1,2.6],com=[0,.21,.79])
    for i,(p,on) in enumerate((([.26,.215,2.074],'radiator'),([-.26,.215,2.074],'radiator'),([-.09,.345,-.452],'water_pump'),([-.01,.515,-.482],'thermostat'))):b.screw('coolant_pipes',on,p,UPRIGHT,'M6x1',30,name='Coolant hose clamp',grade='A4-70',load=.35,system='water',size=7)
    b.spots('coolant_pipes','tub',[[x,.075,z] for x in (-.16,.16) for z in (1.2,.3)],[0,-1,0],'M6x1',16,name='Coolant pipe clip bolt',grade='8.8',system='water')
    b.part('header_tank','Coolant header tank','cooling',.9,[-.35,.66,-.55],dict(shape='tank',radius=.05,length=.16,finish='alloy'),['tub'],explode=[-.4,.8,.2])
    b.spots('header_tank','tub',[[-.412,.62,-.55],[-.288,.62,-.55]],BACK,'M6x1',18,name='Header tank screw',grade='8.8',system='water')
    b.screw('coolant_pipes','header_tank',[-.35,.565,-.534],[1,0,0],'M6x1',30,name='Coolant hose clamp',grade='A4-70',load=.35,system='water',size=7)
    b.adjust('coolant','Coolant level','header_tank',[-.35,.75,-.55],UPRIGHT,'fill','l',0,13,.2,12)

RATIOS=(3.08,2.19,1.63,1.29,1.03,.84,.69)
def gearbox(b):
    G=lambda id,name,mass,pos,mesh,needs,**k:b.part(id,name,'gearbox',mass,pos,mesh,needs,**k)
    y=.245
    clutch=[('twin','Twin-plate clutch',6.4,'',dict(torque=980.,inertia=.018)),('triple','Triple-plate race clutch',5.6,'Holds more torque',dict(torque=1350.,inertia=.012)),('single','Single-plate clutch',7.8,'Slips when the boost is high',dict(torque=690.,inertia=.030))]
    G('clutch','Clutch',0,[0,CRANK,-1.085],dict(shape='disc',radius=.10,inner=.015,width=.04,axis='z',finish='steel'),['flywheel'],explode=[0,.1,-.45],variants=clutch)
    b.ring('clutch','flywheel',[0,CRANK,-1.088],BACK,.109,9,'M8x1.25',25,name='Clutch cover bolt',lock='patch',load=.62,system='clutch')
    G('gear_case','Gearbox case',0,[0,.27,-1.36],dict(shape='housing',size=[.34,.30,.48],ribs=6,flange=True,finish='cast'),['clutch','block'],explode=[0,.1,-.9],variants=[('alloy','Aluminium case',47.,'',dict(stiff=1.,tough=1.)),('magnesium','Magnesium case',34.,'Light. Flexes more, so the gears wear about half as fast again, and cracks sooner in a crash',dict(stiff=34/47*(45/1800)/(72/2680),tough=.65))])
    b.spots('gear_case','block',[[x*s,yy,-1.136] for s in (1,-1) for x,yy in ((.186,.17),(.186,.27),(.186,.37),(.08,.435),(.08,.105))],BACK,'M10x1.5',45,name='Bell housing bolt',grade='8.8',load=.62,joint='gearbox.0')
    for m in ('engine_mount.3','engine_mount.4'):
        x=.249 if m.endswith('3') else -.249;b.screw(m,'gear_case',[x,.29,-1.24],[1 if x>0 else -1,0,0],'M12x1.75',40,name='Mount to gearbox bolt',joint=f'engine_mount.{int(m[-1])-1}',lock='patch',id=m+'.case')
    for m in ('engine_mount.1','engine_mount.2'):
        x=.269 if m.endswith('1') else -.269;b.screw(m,'block',[x,.29,-.62],[1 if x>0 else -1,0,0],'M12x1.75',40,name='Mount to block bolt',joint=f'engine_mount.{int(m[-1])-1}',lock='patch',id=m+'.case')
    b.screw('gear_case','gear_case',[.05,.115,-1.40],[0,-1,0],'M14x1.5',14,name='Gearbox drain plug',grade='8.8',head='socket',load=.25,system='gear_oil',id='gear_case.drain')
    b.adjust('gear_oil','Gearbox oil','gear_case',[.18,.30,-1.30],[1,0,0],'fill','l',0,4,.1,2.8)
    for i,(n,z) in enumerate((('input',-1.18),('output',-1.21))):
        G(f'{n}_shaft',f'{n.capitalize()} shaft',7.4 if i==0 else 8.6,[0,y+(.055 if i==0 else -.045),-1.36],dict(shape='shaft',radius=.018,length=.40,axis='z',joints='spline',finish='steel'),['gear_case'],explode=[.2*(1-2*i),.35,-.9])
        b.screw(f'{n}_shaft',f'{n}_shaft',[0,y+(.055 if i==0 else -.045),-1.600],BACK,'M22x1.5',16,name=f'{n.capitalize()} shaft nut',grade='8.8',head='nut',lock='tab',load=.5,system='gears')
    for g,r in enumerate(RATIOS):
        z=-1.20-.045*g;total=.10;a=total/(1+r);teeth=round(17+3*g)
        kinds=[('standard',f'{r:.2f}',3.1,'',dict(ratio=r))]+[(i,f'{r*f:.2f}',3.1,note,dict(ratio=round(r*f,3))) for i,f,note in (('short',1.07,'Shorter: accelerates harder'),('shorter',1.14,'Much shorter'),('long',.94,'Longer: lower revs'),('longer',.88,'Much longer'))]
        G(f'gear.{g+1}',f'Gear pair {g+1}',0,[0,y,z],dict(shape='group',parts=[dict(shape='gear',radius=round(a+.004,4),inner=.018,width=.018,teeth=teeth,axis='z',helix=.3,at=[0,.055,0],finish='steel'),dict(shape='gear',radius=round(total-a+.004,4),inner=.018,width=.018,teeth=round(teeth*r),axis='z',helix=-.3,at=[0,-.045,0],finish='steel'),*extra(dict(shape='ring',radius=.029,inner=.018,width=.016,axis='z',at=[0,-.045,-.017],finish='steel'))]),['input_shaft','output_shaft'],explode=[.45,.25,-.9-.06*g],variants=kinds)
        b.screw(f'gear.{g+1}','output_shaft',[.0295,y-.045,z-.017],[1,0,0],'M6x1',10,name='Gear hub grub screw',grade='12.9',head='socket',lock='patch',load=.4,system=f'gear.{g+1}')
    b.part('shift_forks','Shift forks and drum','gearbox',6.2,[.09,y+.06,-1.34],dict(shape='shaft',radius=.022,length=.30,axis='z',joints='none',finish='alloy'),[f'gear.{i}' for i in range(1,8)],explode=[.5,.5,-.9])
    for e in (1,-1):b.screw('shift_forks','gear_case',[.09,y+.06,-1.34+.151*e],[0,0,e],'M8x1.25',25,name='Shift drum bolt',grade='8.8',lock='patch',system='shift')
    diffs=[('d4560','45/60 ramps',10.4,'',dict(power=.32,coast=.22)),('d3060','30/60 ramps',10.4,'Locks harder under power',dict(power=.50,coast=.22)),('d6060','60/60 ramps',10.4,'Gentle both ways',dict(power=.22,coast=.22)),('d4530','45/30 ramps',10.4,'Stable on the overrun',dict(power=.32,coast=.42)),('open','Open differential',8.2,'No locking',dict(power=0.,coast=0.)),('locked','Locked spool',6.9,'Both wheels turn together',dict(power=1.,coast=1.,spool=1))]
    G('diff','Limited-slip differential',0,[0,y,-1.40],dict(shape='housing',size=[.068,.15,.15],finish='steel'),['gear_case'],explode=[0,-.4,-.9],size=[.15,.15,.15],variants=diffs,default='d4530')
    finals=[('f514','5.14',4.6,'',dict(ratio=5.14)),('f486','4.86',4.6,'Higher top speed',dict(ratio=4.86)),('f457','4.57',4.6,'Tall',dict(ratio=4.57)),('f543','5.43',4.6,'Quicker off corners',dict(ratio=5.43)),('f571','5.71',4.6,'Very short',dict(ratio=5.71))]
    G('crown_wheel','Final drive gears',0,[.045,y,-1.40],dict(shape='gear',radius=.105,inner=.05,width=.022,teeth=41,axis='x',finish='steel'),['diff','output_shaft'],explode=[.4,-.4,-.9],variants=finals)
    b.ring('crown_wheel','diff',[.057,y,-1.40],[1,0,0],.062,10,'M10x1',25,name='Crown wheel bolt',grade='12.9',lock='patch',load=.7,joint='diff.0')
    b.part('diff_plates','Differential clutch plates','gearbox',0,[0,y,-1.40],dict(shape='disc',radius=.055,inner=.02,width=.04,axis='x',finish='steel'),['diff'],explode=[-.35,-.4,-.9],variants=[('p8','8 faces',1.4,'',dict(plates=8)),('p12','12 faces',1.9,'Locks harder',dict(plates=12)),('p4','4 faces',.9,'Locks less',dict(plates=4))],default='p12')
    b.adjust('diff_preload','Differential preload shims','diff_plates',[-.06,y,-1.40],[-1,0,0],'shim','mm',0,1.2,.05,.4)
    b.part('diff_carrier','Differential bearing covers','gearbox',3.4,[0,y,-1.40],dict(shape='group',parts=[dict(shape='ring',radius=.085,inner=.04,width=.02,axis='x',at=[.165*g,0,0],finish='cast') for g in (1,-1)]),['crown_wheel','diff_plates'],explode=[0,-.2,-1.0])
    b.ring('diff_carrier','gear_case',[.176,y,-1.40],[1,0,0],.075,6,'M8x1.25',30,name='Side cover bolt',grade='8.8',joint='diff.0');b.ring('diff_carrier','gear_case',[-.176,y,-1.40],[-1,0,0],.075,6,'M8x1.25',30,name='Side cover bolt',grade='8.8',joint='diff.0')
    b.part('gear_cover','Gearbox rear cover','gearbox',2.6,[0,.27,-1.615],dict(shape='housing',size=[.30,.26,.04],flange=True,finish='cast'),['shift_forks','crown_wheel'],explode=[0,.1,-1.5])
    b.spots('gear_cover','gear_case',[[x,yy,-1.64] for x in (-.14,-.05,.05,.14) for yy in (.16,.385)]+[[x,.27,-1.64] for x in (-.145,.145)],BACK,'M8x1.25',30,name='Rear cover bolt',grade='8.8',load=.5,system='gear_oil')
    b.part('gear_oil_cooler','Gearbox oil cooler','gearbox',1.7,[.24,.42,-1.30],dict(shape='radiator',size=[.05,.12,.16],finish='alloy'),['gear_case'],explode=[.7,.3,-.7])
    b.spots('gear_oil_cooler','gear_case',[[.235,.38,-1.208],[.235,.38,-1.392]],[1,0,0],'M6x1',20,name='Gearbox cooler bolt',grade='8.8',system='gear_oil')
    b.part('gear_oil_type','Gearbox oil grade','gearbox',0.,[.12,.17,-1.30],dict(shape='tank',radius=.03,length=.08,finish='plastic'),['gear_case'],explode=[.7,-.1,-.7],variants=[('w75','75W-90',.05,'',dict(drag=1.,viscous=1.)),('w140','75W-140',.05,'Protects the gears, more drag',dict(drag=1.12,viscous=1.6)),('thin','Low-drag race oil',.05,'Less drag, less protection',dict(drag=.88,viscous=.7))])
    b.part('shifter','Shift actuator','gearbox',9.5,[-.14,.46,-1.36],dict(shape='housing',size=[.10,.08,.18],finish='blue'),['shift_forks'],explode=[-.5,.6,-.7],variants=[('hydraulic','Hydraulic mechatronic unit',9.5,'',dict(up=.080,down=.110)),('electric','Electric actuator',6.8,'Lighter, slower',dict(up=.120,down=.160)),('race','High-pressure unit',10.4,'Very fast, harsh',dict(up=.050,down=.080))])
    b.spots('shifter','gear_case',[[-.17,.435,-1.258],[-.11,.435,-1.258],[-.17,.435,-1.462],[-.11,.435,-1.462]],UPRIGHT,'M8x1.25',30,name='Shift actuator bolt',grade='8.8',system='shift')
    for s,g,n in BANKS:
        k=2 if g>0 else 3;c='rl' if g>0 else 'rr'
        # A 33 mm bar, as owners report for a Corvette ZR1 with about the same torque at the axle. It twists off at 1.4 times what the engine puts through it in first gear.
        shafts=[('steel','Steel shaft',0,'',dict(r=.0165,material='chromoly')),('thick','Thick steel shaft',0,'Stronger, heavier',dict(r=.0190,material='chromoly')),('titanium','Titanium shaft',0,'Light, winds up more',dict(r=.0175,material='titanium'))]
        L=.41;shafts=[(i,nm,rod_mass(d['material'],d['r'],L)+3.6,note,{**d,'length':L}) for i,nm,_,note,d in shafts]
        G(f'drive_shaft.{s}',f'Drive shaft, {n}',0,[.445*g,y+.049,-1.40],dict(shape='group',parts=[dict(shape='shaft',radius=.0165,length=.520,joints='cv',finish='steel'),dict(shape='rod',**{'from':[0,.250,0],'to':[0,.4067,-.0285*g]},radius=.011,finish='steel')]),['diff_carrier',f'hub.{c}',f'upright.{c}'],rot=turned([.51*g,.098,0],[0,0,1]),size=[.54,.128,.03],com=[.445*g,y+.049,-1.40],explode=[.5*g,-.3,-.4],variants=shafts)
        b.ring(f'drive_shaft.{s}','diff_carrier',[.226*g,y+.004,-1.40],[g,0,0],.053,6,'M10x1.5',45,name='Drive shaft bolt',grade='12.9',head='socket',lock='patch',load=.66,joint=f'shaft.{0 if g>0 else 1}')
        b.screw(f'drive_shaft.{s}',f'hub.{c}',[.85*g,.343,-1.40],[g,0,0],'M22x1.5',26,name='Outer shaft nut',head='nut',lock='pin',load=.45,joint=f'shaft.{2 if g>0 else 3}',id=f'drive_shaft.{s}.outer')
