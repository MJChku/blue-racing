"""Tub, subframes, bodywork, aerodynamic parts, cabin, fuel and electrics. Panels use the car model's own nodes."""
import math
from .book import extra,PLACE
from .geometry import MODEL_OFFSET
from .materials import plate_mass,density
from . import shells
def at(x,y,z):return [x,y-MODEL_OFFSET[1],z-MODEL_OFFSET[2]]     # model coordinates to car space
SIDES=(('l',1,'left'),('r',-1,'right'))

def chassis(b):
    b.group('chassis','Tub and subframes');b.group('aero','Aerodynamics');b.group('body','Bodywork');b.group('cabin','Cabin');b.group('fuel','Fuel');b.group('electrics','Electrics')
    b.part('tub','Carbon tub','chassis',0,[0,.35,.45],dict(glb=['InteriorFloor','InteriorCage','InteriorMid','InteriorPillar','BodyPillars','InteriorDashSides','BodyWindshieldWipersBase','InteriorSteeringBase']),explode=[0,0,0],size=[1.5,.75,2.3],com=[0,.43,-.10],
           variants=[('carbon','Carbon tub with alloy inserts',178,'',dict(torsion=2.6e6)),('alloy','Alloy tub',232,'Heavier and more flexible',dict(torsion=1.3e6))])
    tube=lambda r,*path:dict(shape='tube',path=[list(p) for p in path],radius=r,finish='black') if len(path)>2 else dict(shape='tube',**{'from':list(path[0]),'to':list(path[1])},radius=r,finish='black')
    plate=lambda size,at:dict(shape='plate',size=size,at=at,finish='black')
    b.part('subframe_front','Front subframe','chassis',22.,[0,.30,1.40],dict(shape='group',parts=[dict(shape='tube',path=[[.40*s,-.10,-.24],[.42*s,-.11,.24],[.46*s,.18,.16],[.57*s,.32,0],[.442*s,.17,-.22],[.40*s,-.10,-.24]],radius=.016,finish='black') for s in (1,-1)]+[dict(shape='tube',**{'from':[-.42,-.11,z],'to':[.42,-.11,z]},radius=.016,finish='black') for z in (-.24,.24)]
      # Uprights for the crash box, and rails under it to the radiator.
      +extra(*[tube(.012,*[(x*s,y-.30,z-1.40) for x,y,z in q]) for s in (1,-1) for q in (((.42,.19,1.64),(.392,.21,1.80)),((.46,.47,1.56),(.392,.43,1.80)),((.392,.20,1.80),(.392,.44,1.80)),((.40,.20,1.64),(.35,.215,1.74),(.35,.215,2.0),(.40,.19,2.062),(.40,.46,2.062)))]
      +[plate([.20,.34,.010],[.38*s,.03,-.262]) for s in (1,-1)])),['tub'],explode=[0,0,.7],size=[.9,.5,.6])
    b.spots('subframe_front','tub',[[s*x,y,1.144] for s in (1,-1) for x,y in ((.425,.19),(.46,.47),(.30,.19),(.36,.47))],[0,0,1],'M12x1.75',55,name='Front subframe bolt',lock='patch',load=.7,joint='subframe.0')
    b.part('subframe_rear','Rear subframe','chassis',41.,[0,.32,-1.36],dict(shape='group',parts=[dict(shape='tube',path=[[.34*s,-.14,.28],[.35*s,-.15,-.20],[.40*s,.10,-.18],[.53*s,.32,-.03],[.375*s,.10,.22],[.34*s,-.14,.28]],radius=.018,finish='black') for s in (1,-1)]+[dict(shape='tube',**{'from':[-.35,-.15,z],'to':[.35,-.15,z]},radius=.018,finish='black') for z in (.28,-.20)]
      # Rails to the tub either side of the engine, uprights for the crash box, arms for the wing, the silencer and the intercoolers.
      +extra(*[tube(.014,*[(x*s,y-.32,z+1.36) for x,y,z in q]) for s in (1,-1) for q in (((.53,.64,-1.39),(.47,.54,-1.05),(.47,.54,-.565)),((.34,.18,-1.08),(.44,.18,-.90),(.44,.18,-.565)),
        ((.35,.17,-1.56),(.392,.21,-1.69)),((.40,.42,-1.54),(.392,.42,-1.69)),((.392,.20,-1.69),(.392,.44,-1.69)),((.53,.64,-1.39),(.42,.582,-1.56),(.40,.582,-1.72),(.40,.582,-1.86),(.396,.95,-1.886)))]
      +[tube(.009,*[(x*s,y-.32,z+1.36) for x,y,z in q]) for s in (1,-1) for y1,y2 in ((.54,.55),(.18,.29)) for q in (((.46,y1,-.82),(.741,y2,-.82)),((.741,y2,-.71),(.741,y2,-.93)))]
      +[plate([.21,.46,.010],[.442*s,.03,.80]) for s in (1,-1)]+[plate([.010,.07,.18],[.403*s,.64,-.5265]) for s in (1,-1)])),['tub'],explode=[0,0,-.8],size=[.9,.55,.7])
    b.spots('subframe_rear','tub',[[s*x,y,-.566] for s in (1,-1) for x,y in ((.36,.15),(.52,.15),(.44,.42),(.52,.56),(.36,.56),(.52,.30))],[0,0,-1],'M12x1.75',60,name='Rear subframe bolt',lock='patch',load=.7,joint='subframe.1')
    for n,z,d,frame,j in (('front',1.98,1,'subframe_front',0),('rear',-1.86,-1,'subframe_rear',1)):
        b.part('crash_'+n,f'{n.capitalize()} crash structure','chassis',9.5 if d>0 else 12.,[0,.32,z],dict(shape='group',parts=[dict(shape='housing',size=[.72,.14,.20 if d>0 else .30],ribs=4,at=[0,0,-.05 if d>0 else 0],finish='alloy'),
          dict(shape='plate',size=[.83,.24,.012],at=[0,0,-.156*d],finish='alloy')]+(
          # A bar under the nose carries the splitter, two under the tail carry the diffuser.
          [tube(.010,(-.82,-.235,.19),(0,-.235,.275),(.82,-.235,.19))]+[tube(.010,(.28*s,-.06,.04),(.28*s,-.235,.25)) for s in (1,-1)] if d>0 else
          [tube(.011,(-.65,-.171,zz),(.65,-.171,zz)) for zz in (.1535,-.0865)]+[tube(.010,(.30*s,-.06,zz),(.30*s,-.171,zz)) for s in (1,-1) for zz in (.10,-.0865)])),[frame],explode=[0,0,.95*d],size=[.72,.14,.30],com=[0,.32,z],variants=[('alloy','Alloy crash box',9.5 if d>0 else 12.,'Can be straightened after a light hit',{}),('carbon','Carbon crash box',5.6 if d>0 else 7.,'Light, takes twice the energy per kilogram, but any hit means a new one',dict(tough=2.))])
        b.spots('crash_'+n,frame,[[s*.392,y,z-.1495*d] for s in (1,-1) for y in (.23,.285,.355,.41)],[0,0,d],'M10x1.5',35,name='Crash structure bolt',grade='8.8',system='crash_'+n)
    aero(b);body(b);equipment(b);cabin(b);fuel(b);electrics(b)

def panel(b,id,title,mass,nodes,pos,needs,joint,places,axis,thread='M6x1',length=18,group='body',explode=(0,.5,0),size=(.8,.2,.6),variants=None,com=None,data=None,onto='tub',**k):
    b.part(id,title,group,mass,at(*pos),dict(glb=nodes) if nodes else k.pop('mesh'),needs,explode=explode,size=list(size),variants=variants,com=com,data=data)
    k.setdefault('head','torx');k.setdefault('grade','A4-70');k.setdefault('load',.5);k.setdefault('name','Panel screw')
    return b.spots(id,onto,[at(*p) for p in places],axis,thread,length,joint=joint,**k)

def aero(b):
    P=lambda *a,**k:panel(b,*a,group='aero',**k)
    P('splitter','Front splitter',5.2,None,(0,.115,2.36),['crash_front'],'aero.1',[(x,.10,2.24+.10*(1-abs(x))) for x in (-.8,-.6,-.4,-.2,0,.2,.4,.6,.8)]+[(0,.10,2.24)],[0,-1,0],mesh=dict(shape='plate',size=[1.7,.012,.30],finish='carbon'),onto='crash_front',explode=(0,-.2,.8),size=(1.7,.02,.3),
      variants=[('standard','Standard splitter',5.2,'',dict(lift=1.,drag=1.)),('long','Long splitter',6.4,'More front downforce, scrapes sooner',dict(lift=1.35,drag=1.4)),('short','Road lip',3.1,'Little downforce',dict(lift=.45,drag=.5))])
    b.adjust('splitter_reach','Splitter reach','splitter',at(0,.10,2.24),[0,-1,0],'hole','',0,5,1,2,'splitter.s10')
    for i,s in enumerate(('l','r')):
        g=1 if s=='l' else -1
        for j,(y,z) in enumerate(((.30,2.05),(.42,1.97))):
            id=f'canard_{"lower" if j==0 else "upper"}.{s}';sc=P(id,f'{"Lower" if j==0 else "Upper"} dive plane, {"left" if g>0 else "right"}',.32,None,(1.09*g,y,z),['front_clam'],f'aero.{2+i}',[(1.062*g,y+.014,z+d) for d in (-.08,0,.08)],[g,0,0],'M5x0.8',14,mesh=dict(shape='plate',size=[.09,.006,.24],finish='carbon'),onto='front_clam',explode=(.4*g,.1,.3),size=(.09,.01,.24),
              variants=[('standard','Standard dive plane',.32,'',dict(size=1.)),('large','Large dive plane',.47,'Half as large again: more front downforce for more drag',dict(size=1.5))])
            b.adjust(f'canard_angle_{"lower" if j==0 else "upper"}.{s}',f'{"Lower" if j==0 else "Upper"} dive plane angle, {"left" if g>0 else "right"}',id,at(1.08*g,y,z+.08),[g,0,0],'hole','deg',0,20,2,10,sc[2])
    P('vents','Front wing vents',1.1,['BodyHoodTopgrill'],(0,.782,1.809),['front_clam'],'aero.4',[(x,.80,z) for x in (-.45,.45) for z in (1.65,1.95)],[0,1,0],'M5x0.8',14,onto='front_clam',explode=(0,.7,.4),size=(1.,.05,.45),
      variants=[('open','Open louvres',1.1,'Lets air out of the arches',dict(lift=1.,drag=1.)),('closed','Closed panel',1.3,'Less drag, less front grip',dict(lift=.2,drag=.4))])
    P('floor','Flat floor',19.5,['BodyUnderside','BodyHoodUnder'],(0,.10,.1),['tub'],'aero.5',[(x*g,.092,z) for g in (1,-1) for x in (.35,.95) for z in (-1.0,-.55,-.1,.35,.8)],[0,-1,0],explode=(0,-.5,0),size=(1.9,.02,2.6),com=at(0,.10,-.1))
    P('diffuser','Diffuser',6.3,None,(0,.17,-1.78),['crash_rear'],'aero.6',[(x,.16,-1.62) for x in (-.62,-.36,-.12,.12,.36,.62)]+[(x,.16,-1.86) for x in (-.62,-.36,-.12,.12,.36,.62)],[0,-1,0],mesh=dict(shape='plate',size=[1.35,.02,.42],ribs=5,finish='carbon'),onto='crash_rear',explode=(0,-.3,-.7),size=(1.35,.1,.42),
      variants=[('five','Five strakes',6.3,'',dict(lift=1.,drag=1.)),('three','Three strakes',5.4,'Simpler',dict(lift=.8,drag=.85)),('seven','Seven strakes',7.4,'More downforce, sensitive to height',dict(lift=1.18,drag=1.2))])
    b.adjust('diffuser_angle','Diffuser angle','diffuser',at(0,.17,-1.99),[0,0,-1],'shim','deg',4,16,.5,9,'diffuser.s9')
    wing=at(0,1.24,-1.86)
    for i,g in enumerate((1,-1)):
        s='l' if g>0 else 'r'
        P(f'wing_post.{s}',f'Wing post, {"left" if g>0 else "right"}',1.5,None,(.42*g,1.10,-1.80),['rear_clam','subframe_rear'],'aero.7',[(.427*g,1.0,-1.80+d) for d in (-.07,-.025,.025,.07)],[g,0,0],'M8x1.25',30,mesh=dict(shape='plate',size=[.012,.26,.18],holes=3,finish='carbon'),onto='subframe_rear',explode=(0,.6,-.5),size=(.012,.26,.18),grade='8.8',head='hex',lock='nyloc',name='Wing post bolt')
    wings=[('standard','Standard wing',6.2,'',dict(chord=.28,span=1.66,lift=1.,drag=1.)),('high','High-downforce wing',7.6,'More grip, more drag',dict(chord=.36,span=1.72,lift=1.35,drag=1.55)),('low','Low-drag wing',4.8,'For speed',dict(chord=.22,span=1.60,lift=.62,drag=.55))]
    b.part('wing','Rear wing','aero',0,wing,dict(shape='wing',span=1.66,chord=.28,thickness=.035,camber=.06,finish='carbon'),['wing_post.l','wing_post.r'],explode=[0,1.0,-.5],variants=wings)
    for g in (1,-1):
        s='l' if g>0 else 'r'
        for j,d in enumerate((-.06,.06)):b.screw('wing',f'wing_post.{s}',[wing[0]+.45*g,wing[1]-.04,wing[2]+d],[g,0,0],'M8x1.25',35,name='Wing bolt',lock='nyloc',joint='aero.7',id=f'wing.{s}{j+1}')
        b.part(f'endplate.{s}',f'Wing endplate, {"left" if g>0 else "right"}','aero',.75,[.84*g,wing[1]-.02,wing[2]],dict(shape='plate',size=[.006,.20,.34],finish='carbon'),['wing'],explode=[.3*g,1.0,-.5],variants=[('tall','Tall endplate',.75,'',dict(gain=1.)),('small','Small endplate',.35,'Less drag, less effective span',dict(gain=.5))])
        b.spots(f'endplate.{s}','wing',[[.845*g,wing[1]-.01,wing[2]+d] for d in (-.09,0,.09)],[g,0,0],'M5x0.8',16,name='Endplate screw',grade='A4-70',head='torx',load=.5,system=f'endplate.{s}')
    b.adjust('wing_angle','Wing angle','wing',[.45,wing[1]-.04,wing[2]-.06],[1,0,0],'hole','deg',0,18,1,8,'wing.l1')
    b.adjust('wing_height','Wing height','wing_post.l',[.42,wing[1]-.06,wing[2]],[1,0,0],'hole','mm',-60,60,20,0,'wing.l2')
    b.adjust('wing_setback','Wing position','wing_post.r',[-.42,.96,wing[2]],[-1,0,0],'hole','mm',-60,60,20,0,'wing_post.r.s1')
    b.part('gurney','Gurney flap','aero',.22,[0,wing[1]+.03,wing[2]-.14],dict(shape='plate',size=[1.62,.010,.003],finish='alloy'),['wing'],explode=[0,1.15,-.7],variants=[('mm10','10 mm flap',.22,'',dict(height=.010)),('mm5','5 mm flap',.14,'',dict(height=.005)),('mm20','20 mm flap',.38,'More downforce and drag',dict(height=.020))])
    b.spots('gurney','wing',[[x,wing[1]+.03,wing[2]-.143] for x in (-.7,-.35,0,.35,.7)],[0,0,-1],'M4x0.7',10,name='Flap screw',grade='A4-70',head='torx',load=.5,joint='aero.8')
    for i,(s,g,n) in enumerate(SIDES):
        sc=P(f'skirt.{s}',f'Side skirt, {n}',2.4,None,(1.05*g,.12,.1),['floor'],f'aero.{9+i}',[(1.057*g,.13,z) for z in (-.55,-.25,.1,.4,.7,.9)],[g,0,0],mesh=dict(shape='plate',size=[.012,.07,1.6],finish='carbon'),explode=(.5*g,-.2,0),size=(.012,.07,1.6),onto='floor',
             variants=[('standard','Flat skirt',2.4,'',dict(seal=1.,drag=.002)),('footplate','Skirt with foot plate',3.6,'A ledge outside the skirt keeps more air from leaking under the car',dict(seal=.7,drag=.0026))])
        b.adjust(f'skirt_gap.{s}',f'Skirt height, {n}',f'skirt.{s}',at(1.05*g,.13,.1),[g,0,0],'shim','mm',10,60,2,34,sc[2])

def body(b):
    P=lambda *a,**k:panel(b,*a,**k)
    P('front_clam','Front clamshell',0,['BodyHood','BodyHoodInterior01','BodyHoodInterior02','BodyPanelsColor2','BodyHeadlights'],(0,.503,1.793),['crash_front'],'aero.11',[(x*g,y,z) for g in (1,-1) for x,y,z in ((.95,.80,1.20),(.60,.86,1.18),(1.05,.45,1.20),(1.05,.20,1.20),(.5,.20,2.38))],[0,1,0],explode=(0,.6,.9),size=(2.,.5,1.2),
      variants=shells.materials(17.76,3.4,3.2,2.5)+[('louvred','Carbon with louvres',18.46,'Slots over the front wheels let the pressure out of the arches: more front grip, a little drag',shells.LOUVRE)])
    P('rear_clam','Rear clamshell',0,['BodyRearPanelsColor1','InteriorRearPanels','BodyTaillightsPanels','InteriorRearHatch'],(0,.742,-1.2),['crash_rear'],'aero.12',[(x*g,y,z) for g in (1,-1) for x,y,z in ((.95,.90,-.52),(.60,1.10,-.50),(1.05,.50,-.52),(.5,.40,-1.90),(.9,.45,-1.80),(.8,.93,-1.60))],[0,1,0],explode=(0,.6,-.9),size=(2.,.6,1.4),
      variants=shells.materials(21.16,3.6,3.4,3.0)+[('longtail','Carbon long tail',24.36,'24 cm longer. Less drag, and side wind pushes further back, which steadies the car',dict(drag=shells.tail_drag(),side=round(shells.TAIL['side']*shells.SIDE,4)))])
    for i,(s,g,n) in enumerate(SIDES):
        S=s.upper();nodes=[f'BodyDoor{S}{x}' for x in ('Color1','Color2','Handle01','Handle02','WindowGasket')]+[f'InteriorDoor{S}0{j}' for j in range(1,7)]
        P(f'door.{s}',f'Door, {n}',0,nodes,(1.02*g,.56,.16),['tub'],f'aero.{13+i}',[(.95*g,y,.97) for y in (.30,.38,.66,.74)],[0,0,1],'M8x1.25',30,explode=(.9*g,.1,0),size=(.2,.8,1.6),grade='8.8',head='hex',name='Hinge bolt',lock='patch',variants=shells.materials(19.5,1.29,1.3,1.4))
        b.spots(f'door.{s}','tub',[at(.95*g,.55,-.66),at(.95*g,.60,-.66)],[g,0,0],'M8x1.25',25,name='Striker bolt',grade='8.8',head='torx',joint=f'aero.{13+i}')
        P(f'window.{s}',f'Side window, {n}',0,[f'BodyDoor{S}Window'],(.835*g,1.009,.144),[f'door.{s}'],None,[(.92*g,.92,z) for z in (-.3,.1,.5)],[g,0,0],'M5x0.8',14,onto=f'door.{s}',explode=(1.1*g,.4,0),size=(.2,.2,1.2),system='shell',variants=[('glass','Glass',3.9,'',{}),('polycarbonate','Polycarbonate',1.9,'Light and hard to break, but it scratches',dict(tough=10.))])
        P(f'mirror.{s}',f'Mirror, {n}',.95,[f'BodyDoor{S}Mirror',f'BodyDoor{S}MirrorColor1',f'BodyDoor{S}MirrorColor2'],(1.05*g,.96,.40),[f'door.{s}'],'aero.15',[(.93*g,.94,z) for z in (.32,.40,.48)],[g,0,0],'M5x0.8',18,onto=f'door.{s}',explode=(1.2*g,.3,.1),size=(.2,.1,.3),variants=[('standard','Mirror',.95,'',dict(drag=.0055)),('camera','Mirror camera',.42,'A pod with a third of the frontal area of the mirror, and a screen inside',dict(drag=.0014))])
    P('roof','Roof panel',0,['BodyRoofPanel'],(0,1.132,-.082),['tub'],None,[(x*g,1.14,z) for g in (1,-1) for x in (.6,) for z in (-.4,-.1,.2)],[0,1,0],explode=(0,.8,0),size=(1.3,.03,.75),system='shell',variants=[('carbon','Carbon',4.6,'',{}),('glass','Glass',11.5,'Raises the centre of gravity',{}),('aluminium','Aluminium',round(4.6-shells.skins('carbon',.89,.4)+shells.skins('aluminium',.89,.4),2),'A little heavier than carbon',{}),
      ('scoop','Carbon with air scoop',5.8,'Brings cooling air to the intercoolers, for a little drag',dict(drag=shells.scoop_drag(),cool=shells.scoop_cooling()))])
    P('windscreen','Windscreen',0,['BodyWindshield','BodyWindshieldGasket','BodyWindshieldWipers'],(0,.97,.874),['tub'],None,[(x*g,y,z) for g in (1,-1) for x,y,z in ((.6,1.10,.10),(.85,.90,.8),(.75,.82,1.4))],[0,1,0],explode=(0,.7,.3),size=(1.7,.3,1.6),system='shell',variants=[('glass','Laminated glass',15.5,'',{}),('light','Thin laminated glass',11.5,'Lighter, breaks sooner in a crash',{})])
    P('rear_window','Rear windows',0,['BodyRearwindow','BodyWindowsRearSides'],(0,1.063,-1.03),['rear_clam'],None,[(x*g,1.10,z) for g in (1,-1) for x,z in ((.5,-.55),(.5,-1.5))],[0,1,0],onto='rear_clam',explode=(0,1.,-.6),size=(1.4,.15,1.2),system='shell',variants=[('glass','Glass',7.8,'',{}),('polycarbonate','Polycarbonate',3.9,'Light and hard to break, but it scratches',dict(tough=10.))])
    P('rear_lights','Rear light bar',1.6,['BodyTaillights','BodyTurnsignalsRear'],(0,.964,-1.575),['rear_clam'],None,[(x,.96,-1.60) for x in (-.6,-.2,.2,.6)],[0,0,-1],'M5x0.8',14,onto='rear_clam',explode=(0,.7,-1.2),size=(1.3,.04,.1),system='lights')

    # Arch trims screw onto the clamshells. Tyres that stand further out need the wide ones.
    for k,(c,g,z) in enumerate((('fl',1,1.40),('fr',-1,1.40),('rl',1,-1.40),('rr',-1,-1.40))):
        clam,axle=('front_clam','front') if k<2 else ('rear_clam','rear');a=shells.ARCH[axle]
        b.part(f'arch.{c}',f'Wheel arch trim, {PLACE[c]}','body',0,[1.10*g,.343,z],dict(shape='arch',radius=.43,width=.030,angle=170,axis='x',finish='carbon'),[clam],rot=(math.pi/2,0,0),explode=[.55*g,.1,0],size=[.06,.45,.88],com=[1.10*g,.62,z],
               variants=[('lip','Standard lip',.12,'',dict(wide=0.,area=0.)),('wide','Wide arch',.80 if k<2 else .92,f"Covers tyres that stand up to {a['wide']*1000:.0f} mm further out, for more frontal area",dict(a))])
        b.spots(f'arch.{c}',clam,[[1.112*g,.343+.432*math.sin(t),z+.432*math.cos(t)] for t in (math.radians(q) for q in (22,56,90,124,158))],[g,0,0],'M5x0.8',14,name='Arch screw',grade='A4-70',head='torx',load=.5,system='trim')
    b.part('fin','Dorsal fin','body',0,at(0,1.20,-1.05),dict(shape='plate',size=[.05,.004,1.18],at=[0,-.15,0],finish='carbon'),['rear_clam'],explode=[0,1.1,-.2],size=[.02,.2,1.1],com=at(0,1.17,-1.1),
           variants=[('blank','Cover strip',.10,'',dict(side=0.,drag=0.)),('short','Short fin',.90,'Steadies the tail a little in side wind and slides',shells.fin_data('short')),('tall','Tall fin',1.70,'From the roof to the wing. Steadies the tail in fast slides',shells.fin_data('tall'))])
    b.spots('fin','rear_clam',[at(x,y,z) for y,z in ((1.055,-.50),(1.055,-1.60)) for x in (.018,-.018)],[0,1,0],'M5x0.8',14,name='Fin screw',grade='A4-70',head='torx',load=.5,system='trim')

def cabin(b):
    b.part('seats','Passenger seats','cabin',0,at(0,.55,-.4),dict(glb=['InteriorSeatsColor1','InteriorSeatsColor2','InteriorSeatsFrame1','InteriorSeatsFrame2']),['tub'],explode=[0,.8,0],size=[1.4,.8,1.4],com=at(0,.46,-.42),variants=[('leather','Trimmed seats',30.,'',{}),('shells','Bare carbon shells',16.,'Lighter, with no padding for passengers. The car itself loses nothing',{})])
    b.spots('seats','tub',[at(x,.12,z) for x in (-.62,-.32,.32,.62) for z in (-.35,.25)],[0,1,0],'M8x1.25',30,name='Seat bolt',system='cabin')
    b.part('driver_seat','Driver seat','cabin',0,[0,.30,.36],dict(shape='group',parts=[dict(shape='box',size=[.46,.18,.5],finish='carbon')]+[dict(shape='box',size=q,at=[x*g,yy,zz],finish='steel') for g in (1,-1) for q,x,yy,zz in (([.05,.012,.54],.205,-.216,.015),([.012,.14,.30],.175,-.15,0))]),['tub'],explode=[0,.9,.2],size=[.5,.8,.6],com=[0,.38,.35],variants=[('carbon','Carbon seat',9.5,'',{}),('sport','Sport seat',17.,'',{})])
    b.spots('driver_seat','tub',[[x,.0905,z] for x in (-.21,.21) for z in (.13,.62)],[0,1,0],'M10x1.5',30,name='Driver seat bolt',joint='seat.0')
    b.adjust('seat_slide','Driver seat position','driver_seat',[.2,.10,.6],[1,0,0],'hole','mm',-60,60,20,0,'driver_seat.s4')
    b.part('harness','Driver harness','cabin',2.6,[0,.55,.10],dict(shape='group',parts=[dict(shape='belt',path=[[-.12,.3,.05],[.12,.3,.05],[.16,-.25,.28],[-.16,-.25,.28]],width=.05,thickness=.003,finish='red')]+[dict(shape='tube',**{'from':q[0],'to':q[1]},radius=.005,finish='red') for q in (([-.16,-.25,.28],[-.2,-.465,.02]),([.16,-.25,.28],[.2,-.465,.02]),([-.12,.3,.05],[-.1,.045,-.17]),([.12,.3,.05],[.1,.045,-.17]),([0,-.25,.28],[0,-.465,.52]),([.04,-.25,.28],[.04,-.465,.52]))]),['driver_seat'],explode=[0,1.,0],size=[.4,.6,.4],com=[0,.575,.265])
    b.spots('harness','tub',[[-.2,.10,.12],[.2,.10,.12],[-.1,.62,-.05],[.1,.62,-.05],[0,.10,.62],[.04,.10,.62]],[0,1,0],'M10x1',28,name='Harness bolt',lock='patch',system='cabin')
    b.part('dashboard','Dashboard','cabin',8.5,at(0,.60,1.45),dict(glb=['InteriorDashMid','InteriorSteeringDash','InteriorSteeringDashColumn']),['steering_column'],explode=[0,.7,.2],size=[1.4,.5,.4])
    b.spots('dashboard','tub',[at(x,.80,1.45) for x in (-.65,-.35,.35,.65)],[0,1,0],'M6x1',20,name='Dashboard screw',grade='8.8',head='torx',system='cabin')
    b.part('mats','Floor mats','cabin',2.8,at(0,.11,.26),dict(glb=['InteriorFloormats']),['tub'],explode=[0,.3,0],size=[1.5,.01,2.])
    b.spots('mats','tub',[at(x,.12,z) for x in (-.5,.5) for z in (-.5,.9)],[0,1,0],'M6x1',10,name='Mat fixing',grade='A4-70',head='cross',load=.1,system='cabin')
    b.part('extinguisher','Fire extinguisher','cabin',4.4,[.35,.14,.85],dict(shape='group',parts=[dict(shape='tank',radius=.055,length=.36,axis='x',finish='red'),*extra(dict(shape='plate',size=[.28,.006,.12],at=[0,-.042,-.03],finish='steel'))]),['tub'],explode=[.3,.4,0])
    b.spots('extinguisher','tub',[[.25,.105,.778],[.45,.105,.778]],[0,1,0],'M6x1',20,name='Extinguisher strap bolt',grade='8.8',system='cabin')

def fuel(b):
    b.part('fuel_tank','Fuel cell','fuel',0,[0,.25,-.36],dict(shape='tank',size=[.86,.30,.20],at=[0,0,.02],finish='black'),['tub'],size=[.86,.30,.24],com=[0,.25,-.36],explode=[0,-.5,-.1],variants=[('standard','65 l cell',11.5,'',dict(size=65.)),('long','90 l cell',15.,'More range',dict(size=90.)),('sprint','40 l cell',8.5,'Light',dict(size=40.))])
    b.spots('fuel_tank','tub',[[x,.10,z] for x in (-.38,0,.38) for z in (-.42,-.26)],[0,-1,0],'M8x1.25',30,name='Fuel cell bolt',grade='8.8',joint='tank.0')
    b.adjust('fuel','Fuel','fuel_tank',[.42,.42,-.36],[1,0,0],'fill','l',0,90,1,39)
    b.part('fuel_pump','Fuel pump','fuel',0,[-.25,.42,-.36],dict(shape='rod',radius=.028,length=.16,finish='alloy'),['fuel_tank'],explode=[-.1,.4,0],variants=[('twin','Twin pump',1.5,'',dict(flow=1.)),('single','Single pump',.9,'Limits full power',dict(flow=.80))])
    b.ring('fuel_pump','fuel_tank',[-.25,.41,-.36],[0,1,0],.05,6,'M5x0.8',16,name='Pump flange screw',grade='8.8',head='socket',system='fuel')
    b.part('fuel_regulator','Fuel pressure regulator','fuel',.35,[.20,.62,-.55],dict(shape='rod',radius=.022,length=.06,finish='blue'),['fuel_pump'],explode=[.1,.5,0])
    b.spots('fuel_regulator','tub',[[.165,.60,-.55],[.235,.60,-.55]],[0,0,-1],'M6x1',18,name='Regulator screw',grade='8.8',head='socket',system='fuel')
    b.screw('fuel_regulator','fuel_regulator',[.20,.66,-.55],[0,1,0],'M6x1',8,name='Regulator lock nut',grade='8.8',head='nut',load=.4,system='fuel',id='fuel_regulator.lock')
    b.adjust('fuel_pressure','Fuel pressure','fuel_regulator',[.20,.67,-.55],[0,1,0],'thread','turn',-3,3,.25,0,'fuel_regulator.lock')
    b.part('fuel_filter','Fuel filter','fuel',.4,[.05,.58,-.52],dict(shape='rod',radius=.025,length=.12,axis='x',finish='alloy'),['fuel_pump'],com=[.05,.60,-.52],explode=[0,.6,0],variants=[('race','Race filter',.4,'',dict(flow=1.)),('fine','Fine paper filter',.45,'Safer, less flow',dict(flow=.93))])
    for e in (-1,1):b.screw('fuel_filter','fuel_filter',[.05+.062*e,.58,-.52],[e,0,0],'M14x1.5',12,name='Fuel union',grade='7075',load=.3,system='fuel')

def electrics(b):
    b.part('battery','Battery','electrics',0,[-.28,.16,.95],dict(shape='battery',size=[.24,.17,.16]),['tub'],explode=[-.2,.4,.2],variants=[('lead','Lead-acid',17.5,'',dict(hours=35.)),('lithium','Lithium',4.6,'Light. Ten times the price, a third of the reserve if the alternator stops, and not for frost',dict(hours=12.6))])
    b.spots('battery','tub',[[-.42,.12,.95],[-.14,.12,.95]],[0,1,0],'M8x1.25',30,name='Battery clamp bolt',grade='8.8',joint='battery.0')
    for i,(n,x) in enumerate((('Positive',-.35),('Negative',-.21))):b.screw('battery','battery',[x,.255,.95],[0,1,0],'M8x1.25',14,name=n+' terminal nut',grade='brass',head='nut',load=.3,system='battery')
    b.adjust('battery_place','Battery position','battery',[-.28,.08,.95],[0,-1,0],'hole','mm',-450,150,150,0,'battery.s1')
    b.part('ecu','Engine computer','electrics',.9,[.32,.40,.98],dict(shape='box',size=[.17,.035,.13],finish='black'),['tub'],explode=[.2,.4,0])
    b.spots('ecu','tub',[[.225,.395,.93],[.415,.395,.93],[.225,.395,1.03],[.415,.395,1.03]],[0,1,0],'M5x0.8',16,name='Computer screw',grade='8.8',head='torx',system='ecu')
    b.part('chassis_computer','Chassis computer','electrics',.8,[.32,.34,.98],dict(shape='box',size=[.15,.03,.12],finish='blue'),['tub'],explode=[.3,.3,0])
    b.spots('chassis_computer','tub',[[.204,.345,.98],[.436,.345,.95],[.436,.345,1.01]],[0,1,0],'M5x0.8',16,name='Computer screw',grade='8.8',head='torx',system='chassis')
    b.part('yaw_sensor','Yaw and acceleration sensor','electrics',.12,[0,.12,-.10],dict(shape='box',size=[.05,.03,.05],finish='black'),['tub'],explode=[0,.4,0])
    b.spots('yaw_sensor','tub',[[-.034,.115,-.10],[.034,.115,-.10]],[0,1,0],'M5x0.8',12,name='Sensor screw',grade='8.8',head='torx',system='yaw')
    b.part('loom','Wiring loom','electrics',27.,[0,.30,.2],dict(shape='hose',path=[[.3,.1,.8],[.42,-.12,.4],[.46,-.14,-.5],[.38,-.11,-1.0]],radius=.012,finish='black'),['tub'],explode=[.3,.2,0],size=[1.2,.3,2.6],com=[0,.32,-.20])
    b.spots('loom','tub',[[.42,.17,.6],[.44,.17,.2],[.46,.17,-.2]]+[[.40,.20,-.60]],[0,1,0],'M6x1',14,name='Loom clip screw',grade='8.8',head='torx',load=.3,system='ecu')
    plates=[('kg0','No plate',.3,'',{}),('kg5','5 kg',5.3,'',{}),('kg10','10 kg',10.3,'',{}),('kg20','20 kg',20.3,'',{})]
    for id,n,p in (('nose','nose',[0,.18,1.75]),('left','left sill',[.62,.10,.1]),('right','right sill',[-.62,.10,.1]),('tail','tail',[0,.20,-1.74])):
        b.part('ballast_'+id,f'Ballast plate, {n}','chassis',0,p,dict(shape='plate',size=[.22,.03,.15],holes=2,finish='steel'),['tub'],explode=[0,-.3,0],variants=plates)
        b.spots('ballast_'+id,'tub',[[p[0]-.07,p[1]+.02,p[2]],[p[0]+.07,p[1]+.02,p[2]]],[0,1,0],'M10x1.5',45,name='Ballast bolt',lock='patch',system='ballast.'+id)

def equipment(b):
    """Road equipment. Masses are typical of a two-seat supercar (estimates)."""
    B=lambda id,name,group,mass,pos,mesh,needs,places,axis,thread='M6x1',length=20,screw='Mounting bolt',onto='tub',explode=(0,.5,0),system='trim',**k:(
        b.part(id,name,group,mass,pos,mesh,needs,explode=explode,**k),b.spots(id,onto,places,axis,thread,length,name=screw,grade='8.8',system=system))
    box=lambda *s,finish='black':dict(shape='box',size=list(s),finish=finish)
    for s,g,n in SIDES:
        S=s.upper()
        B(f'headlight.{s}',f'Headlight, {n}','body',4.6,[.72*g,.60,2.02],dict(shape='housing',size=[.24,.14,.24],finish='glass'),['front_clam'],[[.62*g,.55,1.897],[.80*g,.55,1.897],[.72*g,.66,1.897]],[0,0,-1],onto='front_clam',explode=(.3*g,.7,1.1),system='lights')
        B(f'door_beam.{s}',f'Door impact beam, {n}','body',5.8,[.96*g,.42,.10],dict(shape='tube',radius=.02,inner=.016,length=1.2,axis='z',finish='steel'),[f'door.{s}'],[[.938*g,.42,z] for z in (-.45,-.35,.55,.65)],[-g,0,0],'M8x1.25',25,'Impact beam bolt',f'door.{s}',(1.3*g,.1,0))
        B(f'window_lift.{s}',f'Window lift, {n}','body',3.4,[.90*g,.60,.10],box(.04,.30,.45),[f'door.{s}'],[[.879*g,y,z] for y in (.48,.72) for z in (-.08,.28)],[-g,0,0],'M6x1',18,'Window lift screw',f'door.{s}',(1.5*g,.2,0))
        B(f'speaker.{s}',f'Loudspeaker, {n}','cabin',1.6,[.88*g,.34,.62],dict(shape='disc',radius=.085,inner=.02,width=.07,axis='x',finish='black'),[f'door.{s}'],[[.844*g,.34+d,.62] for d in (-.08,.08)],[-g,0,0],'M5x0.8',16,'Speaker screw',f'door.{s}',(1.6*g,0,.2))
        B(f'side_radiator.{s}',f'Charge coolant radiator, {n}','cooling',6.2,[.94*g,.50,-.50],dict(shape='radiator',size=[.05,.26,.24],finish='black'),['tub'],[[.91*g,y,-.52] for y in (.39,.61)]+[[.91*g,.61,-.44]],[-g,0,0],'M8x1.25',25,'Radiator bolt','tub',(.7*g,.2,0),'intercooler')
        B(f'wheel_arch.{s}f',f'Front arch liner, {n}','body',2.3,[.98*g,.343,1.40],dict(shape='arch',radius=.39,width=.26,angle=200,axis='x',finish='plastic'),['front_clam'],[[.98*g+.12*d,.343+.291,1.40+z] for d in (-1,1) for z in (-.25,.25)],[0,-1,0],'M6x1',14,'Arch liner screw','front_clam',(.8*g,.3,.6),rot=(math.pi/2,0,0))
        B(f'wheel_arch.{s}r',f'Rear arch liner, {n}','body',2.6,[.98*g,.343,-1.40],dict(shape='arch',radius=.39,width=.30,angle=200,axis='x',finish='plastic'),['rear_clam'],[[.98*g+.13*d,.343+.291,-1.40+z] for d in (-1,1) for z in (-.25,.25)],[0,-1,0],'M6x1',14,'Arch liner screw','rear_clam',(.8*g,.3,-.6),rot=(math.pi/2,0,0))
    B('climate_unit','Climate unit','cabin',11.5,[-.235,.46,1.32],box(.38,.24,.26),['tub'],[[x,.581,1.32] for x in (-.385,-.085)]+[[x,.36,1.42] for x in (-.438,-.032)],[0,1,0],'M6x1',22,'Climate unit bolt',explode=(0,.7,.4),size=[.46,.24,.26],com=[0,.46,1.32])
    B('climate_compressor','Climate compressor','cooling',5.9,[.24,.20,-.58],dict(shape='rod',radius=.055,length=.18,axis='z',finish='alloy'),['block'],[[.175,.20,-.50],[.305,.20,-.50],[.24,.135,-.50]],[0,0,1],'M8x1.25',60,'Compressor bolt','block',(.7,-.2,.4),'belt')
    B('condenser','Climate condenser','cooling',3.6,[0,.32,2.18],dict(shape='radiator',size=[.74,.28,.025],finish='alloy'),['radiator'],[[x,y,2.195] for x in (-.386,.386) for y in (.20,.44)],[0,0,1],'M6x1',20,'Condenser bolt','radiator',(0,.5,1.1),'water_fan')
    B('insulation','Sound insulation and carpet','cabin',34.,[0,.16,.49],dict(shape='plate',size=[1.5,.02,1.42],finish='rubber'),['tub'],[[x,.171,z] for x in (-.6,.6) for z in (-.15,.4,.95)],[0,1,0],'M6x1',14,'Insulation fixing',explode=(0,.35,0),size=[1.5,.02,1.9],com=[0,.18,-.25])
    B('headliner','Headliner and pillar trim','cabin',7.5,[0,1.02,-.05],dict(shape='plate',size=[1.2,.02,.8],finish='plastic'),['tub'],[[x,1.009,z] for x in (-.5,.5) for z in (-.3,.2)],[0,-1,0],'M5x0.8',14,'Trim screw',explode=(0,.6,0))
    B('airbags','Airbags and belt computer','cabin',7.,[0,.62,1.10],box(.5,.10,.14),['dashboard'],[[x,.60,1.029] for x in (-.2,-.07,.07,.2)],[0,0,-1],'M6x1',18,'Airbag bolt',explode=(0,.9,.2))
    B('infotainment','Screen and audio amplifier','cabin',6.2,[-.30,.55,1.12],box(.24,.12,.10),['dashboard'],[[-.40,.55,1.07],[-.20,.55,1.07]],[0,0,-1],'M5x0.8',16,'Screen screw',explode=(-.3,.8,0))
    B('luggage_box','Front luggage box','body',4.6,[0,.55,1.86],dict(shape='tank',size=[.62,.24,.24],finish='plastic'),['subframe_front'],[[x,.445,z] for x in (-.325,.325) for z in (1.78,1.94)],[0,1,0],'M6x1',16,'Luggage box bolt','subframe_front',(0,.8,.5))
    B('lift_system','Nose lift pump','front',6.6,[-.48,.22,1.78],dict(shape='tank',radius=.05,length=.22,finish='black'),['subframe_front'],[[-.48,.12,1.72],[-.48,.12,1.84]],[0,-1,0],'M8x1.25',25,'Lift pump bolt','subframe_front',(-.4,.4,.5),com=[-.42,.22,1.78])
    B('firewall','Engine bulkhead panel','chassis',8.8,[0,.64,-.44],dict(shape='plate',size=[1.1,.47,.012],finish='alloy'),['tub'],[[x,y,-.447] for x in (-.5,0,.5) for y in (.43,.82)],[0,0,-1],'M6x1',18,'Bulkhead screw',explode=(0,.6,-.2),size=[1.1,.55,.012],com=[0,.60,-.50])
    B('heat_shield','Exhaust heat shield','air',4.2,[0,.60,-1.72],dict(shape='plate',size=[.90,.006,.36],finish='gold'),['subframe_rear','exhaust'],[[x,.605,z] for x in (-.4,.4) for z in (-1.60,-1.84)],[0,1,0],'M6x1',16,'Heat shield bolt','subframe_rear',(0,.6,-1.2))
    B('alarm','Alarm, horns and washer tank','electrics',6.4,[.51,.28,1.80],dict(shape='tank',size=[.18,.16,.18],finish='plastic'),['subframe_front'],[[.46,.199,1.80],[.56,.199,1.80]],[0,-1,0],'M6x1',18,'Washer tank bolt','subframe_front',(.4,.4,.5),com=[.45,.28,1.80])
