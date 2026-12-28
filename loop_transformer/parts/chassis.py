"""Tub, subframes, bodywork, aerodynamic parts, cabin, fuel and electrics. Panels are drawn by race/assets/car.glb, where every node names its part."""
import math
from .book import extra,PLACE,unit
from .geometry import FRONT,HALF_TRACK,HINGES,REAR
from .materials import plate_mass,density
from . import shells
from .skin import SPOTS,OUTLINES
def ramp(z):
    """Height of the diffuser's middle there."""
    d=OUTLINES['diffuser'];return next(a[0]+(b[0]-a[0])*(z-a[1])/(b[1]-a[1]) for a,b in zip(d,d[1:]) if b[1]<=z<=a[1])
RAILS=tuple((round(ramp(-1.92+z)+.015-.32,4),z) for z in (.095,-.150))        # they carry the diffuser, under the crash box: y and z from its middle
HATCH=(-.325,-.04,-.78,-.51)               # x and z of the hatch in the floor below the oil filter; tools/body/game.py cuts it out
DRAWN=dict(glb=True)                       # the model has this part
def spots(name,*sides):
    """Places on the skin with their directions, for the left half, the right one or both."""
    return [(x*g,y,z,a*g,b,c) for g in sides or (1,-1) for x,y,z,a,b,c in SPOTS[name]]
def sheet(name,thickness,plane,g=1,finish='carbon',**k):
    """A plate with an outline from the skin: (where it is in that plane, its mesh). `plane` names the car's axes of the outline."""
    c,o,(u,v)=OUTLINES[name];size=dict(xz=[u,thickness,v],zy=[thickness,v,u])[plane]
    return c,dict(shape='sheet',plane=plane,outline=[[a*g if plane=='xz' else a,b] for a,b in o],thickness=thickness,size=size,finish=finish,**k)
SIDES=(('l',1,'left'),('r',-1,'right'))

def chassis(b):
    b.group('chassis','Tub and subframes');b.group('aero','Aerodynamics');b.group('body','Bodywork');b.group('cabin','Cabin');b.group('fuel','Fuel');b.group('electrics','Electrics')
    b.part('tub','Carbon tub','chassis',0,[0,.35,.45],DRAWN,explode=[0,0,0],size=[1.5,.75,2.3],com=[0,.435,-.10],
           variants=[('carbon','Carbon tub with alloy inserts',178,'',dict(torsion=2.6e6)),('alloy','Alloy tub',232,'Heavier and more flexible',dict(torsion=1.3e6))])
    tube=lambda r,*path:dict(shape='tube',path=[list(p) for p in path],radius=r,finish='black') if len(path)>2 else dict(shape='tube',**{'from':list(path[0]),'to':list(path[1])},radius=r,finish='black')
    plate=lambda size,at:dict(shape='plate',size=size,at=at,finish='black')
    b.part('subframe_front','Front subframe','chassis',22.,[0,.30,1.40],dict(shape='group',parts=[dict(shape='tube',path=[[.318*s,-.10,-.24],[.318*s,-.12,.26],[.385*s,.18,.16],[.392*s,.225,.115],[.43*s,.265,.04],[.46*s,.32,-.015],[.392*s,.17,-.22],[.318*s,-.10,-.24]],radius=.016,finish='black') for s in (1,-1)]+[dict(shape='tube',**{'from':[-.318,y,z],'to':[.318,y,z]},radius=.016,finish='black') for y,z in ((-.10,-.24),(-.12,.26))]
      # The lower rail runs inboard of the brackets of the links, each on a pad that is welded to it: a socket gets on the bolts of the links from the wheel arch.
      +extra(*[plate([.010,.056,.060],[(a[0]-.035)*s,a[1]-.30,a[2]-1.40]) for s in (1,-1) for a in (FRONT[0][0],FRONT[1][0])])
      # The steering rack is clamped to two saddles on the cross tube ahead of it, a foot above and one below the rack.
      +extra(*[m for x in (.22,-.22) for m in (plate([.040,.018,.036],[x,-.070,.142]),plate([.040,.018,.036],[x,-.136,.142]),plate([.040,.084,.008],[x,-.103,.163]),tube(.010,(x,-.105,.165),(x,-.119,.255)))])
      # Uprights for the crash box, and rails under it to the radiator.
      +extra(*[tube(.012,*[(x*s,y-.30,z-1.40) for x,y,z in q]) for s in (1,-1) for q in (((.318,.18,1.66),(.322,.19,1.75),(.392,.21,1.80)),((.385,.47,1.56),(.392,.43,1.80)),((.392,.20,1.80),(.392,.44,1.80)),((.318,.18,1.66),(.33,.215,1.76),(.35,.215,2.0),(.40,.19,2.062),(.40,.405,2.062)))]
      +[plate([.22,.34,.010],[.37*s,.03,-.262]) for s in (1,-1)])),['tub'],explode=[0,0,.7],size=[.9,.5,.6])
    b.spots('subframe_front','tub',[[s*x,y,1.144] for s in (1,-1) for x,y in ((.425,.19),(.46,.47),(.29,.235),(.36,.47))],[0,0,1],'M12x1.75',55,name='Front subframe bolt',lock='patch',load=.7,joint='subframe.0')
    b.part('subframe_rear','Rear subframe','chassis',41.,[0,.32,-1.36],dict(shape='group',parts=[dict(shape='tube',path=[[.278*s,-.14,.28],[.278*s,-.15,-.20],[.37*s,.10,-.18],[.41*s,.32,.03],[.345*s,.10,.22],[.278*s,-.14,.28]],radius=.018,finish='black') for s in (1,-1)]+[dict(shape='tube',path=[[-.278,-.14,.28],[-.17,-.225,.27],[.17,-.225,.27],[.278,-.14,.28]],radius=.018,finish='black'),dict(shape='tube',**{'from':[-.278,-.15,-.20],'to':[.278,-.15,-.20]},radius=.018,finish='black')]
      # The front cross tube passes below the clutch. Pads for the brackets of the links as in front, the one of the toe link stands on a stay.
      +extra(*[plate([.010,h,.060],[(a[0]-.035)*s,a[1]-.32+up,a[2]+1.36]) for s in (1,-1) for a,h,up in ((REAR[0][0],.056,0),(REAR[1][0],.052,0),(REAR[3][0],.076,.007),(REAR[4][0],.050,0))],*[tube(.008,(.284*s,-.15,-.212),(.318*s,-.10,-.198)) for s in (1,-1)])
      # Rails to the tub either side of the engine, uprights for the crash box, arms for the wing, the silencer and the intercoolers.
      +extra(*[tube(.014,*[(x*s,y-.32,z+1.36) for x,y,z in q]) for s in (1,-1) for q in (((.41,.64,-1.33),(.47,.54,-1.05),(.47,.54,-.565)),((.278,.18,-1.08),(.44,.18,-.90),(.44,.18,-.565)),
        ((.278,.17,-1.56),(.392,.21,-1.69)),((.37,.42,-1.54),(.392,.42,-1.69)),((.392,.20,-1.69),(.392,.44,-1.69)),((.41,.64,-1.33),(.41,.582,-1.56),(.40,.582,-1.72),(.401,.60,-1.79),(.401,.70,-1.81)))]
      +[tube(.009,*[(x*s,y-.32,z+1.36) for x,y,z in q]) for s in (1,-1) for y1,y2 in ((.54,.55),(.18,.29)) for q in (((.46,y1,-.83),(.647,y2,-.83)),((.647,y2,-.72),(.647,y2,-.94)))]
      # The side radiator of the coolant stands above the intercooler, the oil cooler hangs below the right one.
      +[tube(.009,*[(x*s,y-.32,z+1.36) for x,y in ((.46,.54),(.684,.60),(.684,.735))]) for s in (1,-1) for z in (-.83,-.93)]+[tube(.010,(-.640,.29-.32,z+1.36),(-.643,.262-.32,z+1.36),(-.643,.09-.32,z+1.36)) for z in (-.80,-.92)]
      +[plate([.21,.46,.010],[.442*s,.03,.80]) for s in (1,-1)]+[plate([.010,.08,.10],[.403*s,.35,-.447]) for s in (1,-1)])),['tub'],explode=[0,0,-.8],size=[.9,.55,.7])
    b.spots('subframe_rear','tub',[[s*x,y,-.566] for s in (1,-1) for x,y in ((.36,.15),(.52,.15),(.44,.42),(.52,.56),(.36,.56),(.52,.30))],[0,0,-1],'M12x1.75',60,name='Rear subframe bolt',lock='patch',load=.7,joint='subframe.1')
    for n,z,d,frame,j in (('front',1.98,1,'subframe_front',0),('rear',-1.92,-1,'subframe_rear',1)):
        b.part('crash_'+n,f'{n.capitalize()} crash structure','chassis',9.5 if d>0 else 13.5,[0,.32,z],dict(shape='group',parts=[dict(shape='housing',size=[.72,.14,.20 if d>0 else .34],ribs=4,at=[0,0,-.05] if d>0 else [0,.045,.04],finish='alloy' if d>0 else 'black'),
          dict(shape='plate',size=[.83,.24,.012],at=[0,0,-.156 if d>0 else .216],finish='alloy' if d>0 else 'black')]+(
          # A bar under the nose carries the splitter, two under the tail carry the diffuser.
          [tube(.010,(-.76,-.243,-.10),(0,-.243,.16),(.76,-.243,-.10)),tube(.010,(-.28,-.243,.0),(.28,-.243,.0))]+[tube(.010,(.28*s,-.06,.0),(.28*s,-.243,.0),(.28*s,-.243,.125)) for s in (1,-1)] if d>0 else
          [tube(.011,(-.62,y,zz),(.62,y,zz)) for y,zz in RAILS]+[tube(.010,(.30*s,.0,zz),(.30*s,y,zz)) for s in (1,-1) for y,zz in RAILS])),[frame],explode=[0,0,.95*d],size=[.72,.14,.30 if d>0 else .42],com=[0,.32,z],variants=[('alloy','Alloy crash box',9.5 if d>0 else 13.5,'Can be straightened after a light hit',{}),('carbon','Carbon crash box',5.6 if d>0 else 7.9,'Light, takes twice the energy per kilogram, but any hit means a new one',dict(tough=2.))])
        b.spots('crash_'+n,frame,[[s*.392,y,z-(.1495 if d>0 else -.2095)] for s in (1,-1) for y in (.23,.285,.355,.41)],[0,0,d],'M10x1.5',35,name='Crash structure bolt',grade='8.8',system='crash_'+n)
    aero(b);body(b);equipment(b);cabin(b);fuel(b);electrics(b)
    for id,(at,axis,most) in HINGES.items():b.parts[id]['hinge']=dict(at=list(at),axis=unit(axis),open=most)

def panel(b,id,title,mass,mesh,pos,needs,joint,places,axis,thread='M6x1',length=18,group='body',explode=(0,.5,0),size=(.8,.2,.6),variants=None,com=None,data=None,onto='tub',**k):
    b.part(id,title,group,mass,list(pos),mesh,needs,explode=explode,size=list(size),variants=variants,com=com,data=data)
    k.setdefault('head','torx');k.setdefault('grade','A4-70');k.setdefault('load',.5);k.setdefault('name','Panel screw')
    return b.spots(id,onto,places,axis,thread,length,joint=joint,**k)

def aero(b):
    P=lambda *a,**k:panel(b,*a,group='aero',**k)
    (_,z),mesh=sheet('splitter',.009,'xz')
    P('splitter','Front splitter',5.2,mesh,(0,.0625,z),['crash_front'],'aero.1',[(x,.058,1.88+.26*(1-(x/.76)**2)-.005) for x in (-.68,-.51,-.34,-.17,0,.17,.34,.51,.68)]+[(0,.058,1.98)],[0,-1,0],onto='crash_front',explode=(0,-.2,.8),size=(1.8,.01,.40),
      variants=[('standard','Standard splitter',5.2,'',dict(reach=0.)),('long','Long splitter',6.4,'More front downforce, scrapes sooner',dict(reach=.045)),('short','Road lip',3.1,'A little less downforce',dict(reach=-.022))])
    b.adjust('splitter_reach','Splitter reach','splitter',[0,.058,1.98],[0,-1,0],'hole','',0,5,1,4,'splitter.s10')
    for i,s in enumerate(('l','r')):
        g=1 if s=='l' else -1
        for j,(n,word,y) in enumerate((('lower','Lower',.300),('upper','Upper',.420))):
            id=f'canard_{n}.{s}';(x,z),mesh=sheet('canard_'+n,.005,'xz',g);sc=P(id,f'{word} dive plane, {"left" if g>0 else "right"}',.32,mesh,(x*g,y,z),['front_clam'],f'aero.{2+i}',spots('canard_'+n,g),None,'M5x0.8',14,onto='front_clam',explode=(.4*g,.1,.3),size=(.05,.005,.20),
              variants=[('standard','Standard dive plane',.32,'',dict(size=1.)),('large','Large dive plane',.47,'Half as large again: more front downforce for more drag',dict(size=1.5))])
            b.adjust(f'canard_angle_{n}.{s}',f'{word} dive plane angle, {"left" if g>0 else "right"}',id,[(x+.02)*g,y,z],[g,0,0],'hole','deg',0,20,2,10,sc[2])
    P('vents','Front wing vents',1.1,DRAWN,(0,.64,1.58),['front_clam'],'aero.4',spots('vents'),None,'M5x0.8',14,onto='front_clam',explode=(0,.7,.4),size=(.93,.10,.17),
      variants=[('open','Open louvres',1.1,'Lets the air of the radiator out upwards',dict(outlet=.075)),('closed','Closed panel',1.3,'Less drag, less front grip',dict(outlet=.012))])
    P('floor','Flat floor',17.05,DRAWN,(0,.075,.10),['tub'],'aero.5',[(x*g,.058,z) for g in (1,-1) for x,l in ((.35,(-1.1,-.65,-.2,.25,.70)),(.80,(-.95,-.60,-.2,.25,.70))) for z in l],[0,-1,0],explode=(0,-.5,0),size=(1.90,.03,3.2))
    x0,x1,z0,z1=HATCH
    P('floor_hatch','Oil service hatch',.45,dict(shape='plate',size=[x1-x0-.004,.004,z1-z0-.004],finish='carbon'),((x0+x1)/2,.057,(z0+z1)/2),['floor'],'aero.5',[(x,.054,z) for x in (x0+.012,x1-.012) for z in (z0+.012,(z0+z1)/2,z1-.012)],[0,-1,0],'M6x1',12,onto='floor',turns=3,name='Hatch screw',explode=(-.1,-.7,0),size=(x1-x0,.004,z1-z0))
    d=OUTLINES['diffuser'];y=sum(q[0] for q in d)/len(d);z=(d[0][1]+d[-1][1])/2
    P('diffuser','Diffuser',6.1,dict(shape='ramp',profile=[[round(q[0]-y,4),round(q[1]-z,4)] for q in d],width=1.32,thickness=.008,ribs=5,size=[1.32,.10,.60],finish='carbon'),(0,y,z),['crash_rear'],'aero.6',[(x,.32+h-.021,-1.92+zz) for h,zz in RAILS for x in (-.60,-.36,-.12,.12,.36,.60)],[0,-1,0],onto='crash_rear',explode=(0,-.3,-.7),size=(1.32,.10,.60),
      variants=[('five','Five strakes',6.1,'',dict(fins=5)),('three','Three strakes',5.2,'Lighter, less to rub on the air',dict(fins=3)),('seven','Seven strakes',7.1,'Two more to rub on the air',dict(fins=7))])
    b.adjust('diffuser_angle','Diffuser angle','diffuser',[0,d[-1][0],d[-1][1]],[0,0,-1],'shim','deg',4,16,.5,9,'diffuser.s9')
    wing=[0,.955,-2.150];(z,y),mesh=sheet('wing_post',.012,'zy');mesh=dict(shape='post',outline=mesh['outline'],thickness=.012,holes=[[round(a-z,4),round(c-y,4),r] for a,c,r in ((-1.858,.812,.021),(-1.915,.880,.015))])
    for i,g in enumerate((1,-1)):
        s='l' if g>0 else 'r'
        P(f'wing_post.{s}',f'Wing post, {"left" if g>0 else "right"}',1.8,mesh,(.42*g,y,z),['rear_clam','subframe_rear'],'aero.7',[(.426*g,a,c) for a,c in ((.652,-1.775),(.652,-1.830),(.690,-1.785),(.690,-1.832))],[g,0,0],'M10x1.5',30,onto='subframe_rear',explode=(0,.6,-.5),size=(.012,.37,.39),grade='10.9',load=.75,head='hex',lock='nyloc',name='Wing post bolt')
    wings=[('standard','Standard wing',6.2,'',dict(chord=.26,span=1.60,camber=.024)),('high','High-downforce wing',7.6,'More grip, more drag',dict(chord=.33,span=1.66,camber=.050)),('low','Low-drag wing',4.8,'For speed',dict(chord=.205,span=1.54,camber=.012))]
    b.part('wing','Rear wing','aero',0,wing,dict(shape='wing',span=1.60,chord=.26,thickness=.022,camber=.0062,pitch=.16,finish='carbon'),['wing_post.l','wing_post.r'],explode=[0,1.0,-.5],variants=wings)
    for g in (1,-1):
        s='l' if g>0 else 'r'
        for j,d in enumerate((-.012,.045)):b.screw('wing',f'wing_post.{s}',[.426*g,wing[1]+.027+.05*(d-.045),wing[2]+d],[g,0,0],'M8x1.25',35,name='Wing bolt',lock='nyloc',joint='aero.7',id=f'wing.{s}{j+1}')
        b.part(f'endplate.{s}',f'Wing endplate, {"left" if g>0 else "right"}','aero',.75,[.802*g,wing[1]-.030,wing[2]-.004],dict(shape='sheet',plane='zy',outline=[[a,c] for a,c in ENDPLATE],thickness=.006,size=[.006,.13,.29],finish='carbon'),['wing'],explode=[.3*g,1.0,-.5],variants=[('tall','Tall endplate',.75,'',dict(height=.13)),('small','Small endplate',.35,'Less drag, less effective span',dict(height=.065))])
        b.spots(f'endplate.{s}','wing',[[.805*g,wing[1]-.022+.12*d,wing[2]+d] for d in (-.06,0,.06)],[g,0,0],'M5x0.8',16,name='Endplate screw',grade='A4-70',head='torx',load=.5,system=f'endplate.{s}')
    b.adjust('wing_angle','Wing angle','wing',[.43,wing[1]+.02,wing[2]-.02],[1,0,0],'hole','deg',0,18,1,4,'wing.l1')
    b.adjust('wing_height','Wing height','wing_post.l',[.43,wing[1]+.02,wing[2]+.05],[1,0,0],'hole','mm',-60,60,20,0,'wing.l2')
    b.adjust('wing_setback','Wing position','wing_post.r',[-.43,.69,-1.81],[-1,0,0],'hole','mm',-60,60,20,0,'wing_post.r.s1')
    b.part('gurney','Gurney flap','aero',.22,[0,wing[1]+.033,wing[2]-.126],dict(shape='plate',size=[1.52,.010,.003],finish='alloy'),['wing'],explode=[0,1.15,-.7],variants=[('mm10','10 mm flap',.22,'',dict(height=.010)),('mm5','5 mm flap',.14,'',dict(height=.005)),('mm20','20 mm flap',.38,'More downforce and drag',dict(height=.020))])
    b.spots('gurney','wing',[[x,wing[1]+.033,wing[2]-.129] for x in (-.66,-.33,0,.33,.66)],[0,0,-1],'M4x0.7',10,name='Flap screw',grade='A4-70',head='torx',load=.5,joint='aero.8')
    for i,(s,g,n) in enumerate(SIDES):
        (x,z),mesh=sheet('skirt',.046,'xz',g)
        sc=P(f'skirt.{s}',f'Side skirt, {n}',2.4,mesh,(x*g,.067,z),['floor'],f'aero.{9+i}',spots('skirt',g),None,explode=(.5*g,-.2,0),size=(.012,.046,2.04),onto='floor',
             variants=[('standard','Flat skirt',2.4,'',dict(ledge=0.)),('footplate','Skirt with foot plate',3.6,'A ledge outside the skirt keeps more air from leaking under the car',dict(ledge=.05))])
        b.adjust(f'skirt_gap.{s}',f'Skirt height, {n}',f'skirt.{s}',[(SPOTS['skirt'][2][0]+.002)*g,.076,0],[g,0,0],'shim','mm',10,60,2,34,sc[2])
ENDPLATE=((.135,.022),(.128,-.020),(.100,-.052),(.050,-.065),(-.090,-.065),(-.125,-.055),(-.142,-.030),(-.145,.040),(-.138,.060),(-.100,.065),(.020,.052),(.100,.036))      # z and y about its middle

def body(b):
    P=lambda *a,**k:panel(b,*a,**k)
    P('front_clam','Front clamshell',0,DRAWN,(0,.492,1.736),['crash_front'],'aero.11',spots('front_clam'),None,explode=(0,.6,.9),size=(2.0,.72,1.38),
      variants=shells.materials(17.76,3.4,3.2,2.5)+[('louvred','Carbon with louvres',18.46,'Slots over the front wheels let the pressure out of the arches: more front grip, a little drag',dict(slots=.07))])
    P('rear_clam','Rear clamshell',0,DRAWN,(0,.678,-1.577),['crash_rear'],'aero.12',spots('rear_clam'),None,explode=(0,.6,-.9),size=(2.0,.60,1.83),
      variants=shells.materials(21.16,3.6,3.4,3.0)+[('longtail','Carbon long tail',24.36,'24 cm longer. Side wind pushes further back, which steadies the car',{})])
    for i,(s,g,n) in enumerate(SIDES):
        P(f'door.{s}',f'Door, {n}',0,DRAWN,(.804*g,.50,.115),['tub'],f'aero.{13+i}',[(x*g,y,.945-.13*(y-.20)-.006) for x,y in ((.875,.28),(.890,.36),(.888,.56),(.870,.64))],[0,0,1],'M8x1.25',30,explode=(.9*g,.1,0),size=(.25,.63,1.60),grade='8.8',head='hex',name='Hinge bolt',lock='patch',variants=shells.materials(18.0,1.29,1.3,1.4))
        b.spots(f'door.{s}','tub',[[.718*g,.51,-.545],[.718*g,.56,-.545]],[g,0,0],'M8x1.25',25,name='Striker bolt',grade='8.8',head='torx',joint=f'aero.{13+i}')
        P(f'window.{s}',f'Side window, {n}',0,DRAWN,(.608*g,.866,.045),[f'door.{s}'],None,spots('window',g),None,'M5x0.8',14,onto=f'door.{s}',explode=(1.1*g,.4,0),size=(.25,.30,1.20),system='shell',variants=[('glass','Glass',3.9,'',{}),('polycarbonate','Polycarbonate',1.9,'Light and hard to break, but it scratches',dict(tough=10.))])
        P(f'mirror.{s}',f'Mirror, {n}',.95,DRAWN,(.915*g,.84,.68),[f'door.{s}'],'aero.15',spots('mirror',g),None,'M5x0.8',18,onto=f'door.{s}',explode=(1.2*g,.3,.1),size=(.30,.12,.17),variants=[('standard','Mirror',.95,'',dict(frontal=.014)),('camera','Mirror camera',.42,'A pod with a third of the frontal area of the mirror, and a screen inside',dict(frontal=.0045))])
    P('roof','Roof panel',0,DRAWN,(0,1.10,-.07),['tub'],None,spots('roof'),None,explode=(0,.8,0),size=(.95,.05,.75),system='shell',variants=[('carbon','Carbon',4.6,'',{}),('glass','Glass',11.5,'Raises the centre of gravity',{}),('aluminium','Aluminium',round(4.6-shells.skins('carbon',.89,.4)+shells.skins('aluminium',.89,.4),2),'A little heavier than carbon',{}),
      ('scoop','Carbon with air scoop',5.8,'Brings cooling air to the intercoolers, for a little drag',dict(scoop=1))])
    P('windscreen','Windscreen',0,DRAWN,(0,.90,.85),['tub'],None,spots('windscreen'),None,explode=(0,.7,.3),size=(1.12,.42,1.14),system='shell',variants=[('glass','Laminated glass',15.5,'',{}),('light','Thin laminated glass',11.5,'Lighter, breaks sooner in a crash',{})])
    P('rear_window','Rear windows',0,DRAWN,(0,.959,-1.075),['rear_clam'],None,spots('rear_window'),None,onto='rear_clam',explode=(0,1.,-.6),size=(1.10,.35,1.45),system='shell',variants=[('glass','Glass',7.8,'',{}),('polycarbonate','Polycarbonate',3.9,'Light and hard to break, but it scratches',dict(tough=10.))])
    P('rear_lights','Rear light bar',1.6,DRAWN,(0,.719,-2.151),['rear_clam'],None,spots('rear_lights'),[0,0,-1],'M5x0.8',14,onto='rear_clam',explode=(0,.7,-1.2),size=(1.80,.06,.10),system='lights')

    # Arch trims screw onto the clamshells from inside the wheel opening. Tyres that stand further out need the wide ones.
    for k,(c,g,z) in enumerate((('fl',1,1.40),('fr',-1,1.40),('rl',1,-1.40),('rr',-1,-1.40))):
        clam,axle=('front_clam','front') if k<2 else ('rear_clam','rear');a=shells.ARCH[axle]
        b.part(f'arch.{c}',f'Wheel arch trim, {PLACE[c]}','body',0,[.98*g,.54,z],DRAWN,[clam],explode=[.55*g,.1,0],size=[.04,.50,.78],
               variants=[('lip','Standard lip',.12,'',dict(wide=0.,area=0.)),('wide','Wide arch',.80 if k<2 else .92,f"Covers tyres that stand up to {a['wide']*1000:.0f} mm further out, for more frontal area",dict(a))])
        b.spots(f'arch.{c}',clam,spots('arch_'+c[0],g),None,'M5x0.8',14,name='Arch screw',grade='A4-70',head='torx',load=.5,system='trim')
    b.part('fin','Dorsal fin','body',0,[0,.98,-1.24],DRAWN,['rear_clam'],explode=[0,1.1,-.2],size=[.02,.15,.85],
           variants=[('blank','Cover strip',.10,'',dict(area=0.)),('short','Short fin',.90,'Steadies the tail a little in side wind and slides',dict(area=shells.FIN['short']['area'])),('tall','Tall fin',1.70,'From the roof to the wing. Steadies the tail in fast slides',dict(area=shells.FIN['tall']['area']))])
    b.spots('fin','rear_clam',spots('fin'),None,'M5x0.8',14,name='Fin screw',grade='A4-70',head='torx',load=.5,system='trim')

def cabin(b):
    b.part('seats','Passenger seat','cabin',0,[-.35,.30,.15],DRAWN,['tub'],explode=[0,.8,0],size=[.51,.85,.98],com=[-.35,.40,.12],variants=[('leather','Trimmed seat',30.,'',{}),('shells','Bare carbon shell',16.,'Lighter, with no padding for the passenger. The car itself loses nothing',{})])
    b.spots('seats','tub',[[-.35+x*g,.116,z] for g in (-1,1) for x,z in ((.177,.08),(.203,.08),(.177,.58),(.203,.58))],[0,1,0],'M8x1.25',30,name='Seat bolt',system='cabin')
    b.part('driver_seat','Driver seat','cabin',0,[.35,.30,.27],DRAWN,['tub'],explode=[0,.9,.2],size=[.51,.90,.92],com=[.35,.38,.29],variants=[('carbon','Carbon seat',9.5,'',{}),('sport','Sport seat',17.,'',{})])
    b.spots('driver_seat','tub',[[.35+x,.116,z] for x in (-.19,.19) for z in (.18,.68)],[0,1,0],'M10x1.5',30,name='Driver seat bolt',joint='seat.0')
    b.adjust('seat_slide','Driver seat position','driver_seat',[.56,.112,.45],[1,0,0],'hole','mm',-60,60,20,0,'driver_seat.s4')
    b.part('harness','Driver harness','cabin',2.6,[.35,.55,.10],DRAWN,['driver_seat'],explode=[0,1.,0],size=[.46,.68,1.1],com=[.35,.48,.12])
    b.spots('harness','tub',[[x,.126,.24,0,1,0] for x in (.135,.565)]+[[x,.675,-.340,0,1,0] for x in (.262,.438)]+[[x,.106,.55,0,1,0] for x in (.33,.37)],None,'M10x1',28,name='Harness bolt',lock='patch',system='cabin')
    b.part('dashboard','Dashboard','cabin',8.5,[0,.62,1.05],DRAWN,['steering_column'],explode=[0,.7,.2],size=[1.45,.26,.40])
    b.spots('dashboard','tub',[[x,y,z] for x,y,z in ((-.62,.671,1.10),(-.33,.683,1.135),(.33,.694,1.135),(.62,.672,1.10))],[0,1,0],'M6x1',20,name='Dashboard screw',grade='8.8',head='torx',system='cabin')
    b.part('mats','Floor mats','cabin',2.8,[0,.106,.82],DRAWN,['tub'],explode=[0,.3,0],size=[1.09,.01,.41])
    b.spots('mats','tub',[[x,.112,z] for x in (-.35,.35) for z in (.645,.90)],[0,1,0],'M6x1',10,name='Mat fixing',grade='A4-70',head='cross',load=.1,system='cabin')
    b.part('extinguisher','Fire extinguisher','cabin',4.4,[-.158,.172,.800],DRAWN,['tub'],explode=[-.1,.4,0],size=[.12,.12,.29])
    b.spots('extinguisher','tub',[[-.203,.130,z] for z in (.740,.860)],[0,1,0],'M6x1',20,name='Extinguisher strap bolt',grade='8.8',system='cabin')

def fuel(b):
    b.part('fuel_tank','Fuel cell','fuel',0,[0,.25,-.36],DRAWN,['tub'],size=[.86,.30,.24],com=[0,.25,-.36],explode=[0,-.5,-.1],variants=[('standard','65 l cell',11.5,'',dict(size=65.)),('long','90 l cell',15.,'More range',dict(size=90.)),('sprint','40 l cell',8.5,'Light',dict(size=40.))])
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
    b.part('battery','Battery','electrics',0,[-.513,.203,.806],dict(shape='battery',size=[.24,.17,.16]),['tub'],rot=[0,math.pi/2,0],explode=[-.2,.5,0],variants=[('lead','Lead-acid',17.5,'',dict(hours=35.,volts=12.7,ohm=.0045)),('lithium','Lithium',4.6,'Light. Ten times the price, a third of the reserve if the alternator stops, and not for frost',dict(hours=12.6,volts=13.3,ohm=.0035))])
    b.spots('battery','tub',[[-.4205,.128,z] for z in (.736,.876)],[0,1,0],'M8x1.25',30,name='Battery clamp bolt',grade='8.8',joint='battery.0')
    for i,(n,x) in enumerate((('Positive',.7196),('Negative',.8924))):b.screw('battery','battery',[-.468,.290,x],[0,1,0],'M8x1.25',14,name=n+' terminal nut',grade='brass',head='nut',load=.3,system='battery')
    b.adjust('battery_place','Battery position','battery',[-.513,.11,.806],[0,-1,0],'hole','mm',-5,5,5,0,'battery.s1')
    # It stands on the floor beside the legs of the passenger, where one reaches it through the open door, and nothing lies above it.
    b.part('battery_cover','Battery cover','electrics',.6,[-.511,.225,.806],dict(shape='group',parts=[dict(shape='plate',size=q,at=a,finish='plastic') for q,a in (([.212,.003,.256],[0,.1085,0]),([.003,.215,.256],[.1045,0,0]),([.003,.215,.256],[-.1045,0,0]),([.206,.215,.003],[0,0,.1265]),([.206,.215,.003],[0,0,-.1265]),([.026,.003,.250],[.119,-.107,0]),([.110,.003,.024],[.04,-.107,.1395]))]),['battery'],explode=[-.2,.8,0],com=[-.511,.26,.806])
    b.spots('battery_cover','tub',[[-.390,.1195,z] for z in (.695,.805,.915)]+[[-.480,.1195,.946]],[0,1,0],'M6x1',12,turns=3,name='Cover screw',grade='8.8',head='torx',system='trim')
    b.part('ecu','Engine computer','electrics',.9,[-.32,.445,1.08],dict(shape='box',size=[.17,.035,.13],finish='black'),['tub'],explode=[.2,.4,0])
    b.spots('ecu','tub',[[x,.440,z] for z in (1.03,1.13) for x in (-.415,-.225)],[0,1,0],'M5x0.8',16,name='Computer screw',grade='8.8',head='torx',system='ecu')
    b.part('chassis_computer','Chassis computer','electrics',.8,[-.32,.385,1.08],dict(shape='box',size=[.15,.03,.12],finish='blue'),['tub'],explode=[.3,.3,0])
    b.spots('chassis_computer','tub',[[-.204,.390,1.08],[-.436,.390,1.05],[-.436,.390,1.11]],[0,1,0],'M5x0.8',16,name='Computer screw',grade='8.8',head='torx',system='chassis')
    b.part('yaw_sensor','Yaw and acceleration sensor','electrics',.12,[0,.12,-.10],dict(shape='box',size=[.05,.03,.05],finish='black'),['tub'],explode=[0,.4,0])
    b.spots('yaw_sensor','tub',[[-.034,.115,-.10],[.034,.115,-.10]],[0,1,0],'M5x0.8',12,name='Sensor screw',grade='8.8',head='torx',system='yaw')
    b.part('loom','Wiring loom','electrics',27.,[0,.30,.2],dict(shape='hose',path=[[.42,.16,.88],[.60,-.10,.74],[.628,-.165,.45],[.628,-.165,-.35],[.60,-.13,-.60],[.38,-.11,-1.0]],radius=.012,finish='black'),['tub'],explode=[.3,.2,0],size=[1.2,.3,2.6],com=[0,.32,-.20])
    b.spots('loom','tub',[[.628,.150,.60],[.628,.150,.20],[.628,.150,-.12]]+[[.52,.195,-.62]],[0,1,0],'M6x1',14,name='Loom clip screw',grade='8.8',head='torx',load=.3,system='ecu')
    plates=[('kg0','No plate',.3,'',{}),('kg5','5 kg',5.3,'',{}),('kg10','10 kg',10.3,'',{}),('kg20','20 kg',20.3,'',{})]
    for id,n,p in (('nose','nose',[0,.18,1.75]),('left','left sill',[.62,.10,.1]),('right','right sill',[-.62,.10,.1]),('tail','tail',[0,.20,-1.74])):
        b.part('ballast_'+id,f'Ballast plate, {n}','chassis',0,p,dict(shape='plate',size=[.22,.03,.15],holes=2,finish='steel'),['tub'],explode=[0,-.3,0],variants=plates)
        b.spots('ballast_'+id,'tub',[[p[0]-.07,p[1]+.02,p[2]],[p[0]+.07,p[1]+.02,p[2]]],[0,1,0],'M10x1.5',45,name='Ballast bolt',lock='patch',system='ballast.'+id)

def equipment(b):
    tube=lambda r,*path:dict(shape='tube',path=[list(p) for p in path],radius=r,finish='steel') if len(path)>2 else dict(shape='tube',**{'from':list(path[0]),'to':list(path[1])},radius=r,finish='steel')
    plate=lambda size,at:dict(shape='plate',size=size,at=at,finish='black')
    """Road equipment. Masses are typical of a two-seat supercar (estimates)."""
    B=lambda id,name,group,mass,pos,mesh,needs,places,axis,thread='M6x1',length=20,screw='Mounting bolt',onto='tub',explode=(0,.5,0),system='trim',lock='none',**k:(
        b.part(id,name,group,mass,pos,mesh,needs,explode=explode,**k),b.spots(id,onto,places,axis,thread,length,name=screw,grade='8.8',system=system,lock=lock))
    box=lambda *s,finish='black':dict(shape='box',size=list(s),finish=finish)
    for s,g,n in SIDES:
        S=s.upper()
        B(f'headlight.{s}',f'Headlight, {n}','body',4.6,[.72*g,.54,1.93],DRAWN,['front_clam'],[[.70*g,.42,1.880],[.76*g,.60,1.835],[.69*g,.655,1.825]],[0,0,-1],onto='front_clam',explode=(.3*g,.7,1.1),system='lights',size=[.14,.32,.30])
        B(f'door_beam.{s}',f'Door impact beam, {n}','body',5.8,[.755*g,.385,.10],dict(shape='tube',radius=.02,inner=.016,length=1.2,axis='z',finish='steel'),[f'door.{s}'],[[.733*g,.385,z] for z in (-.45,-.35,.55,.65)],[-g,0,0],'M8x1.25',25,'Impact beam bolt',f'door.{s}',(1.3*g,.1,0))
        B(f'window_lift.{s}',f'Window lift, {n}','body',3.4,[.765*g,.575,.10],box(.04,.28,.45),[f'door.{s}'],[[.744*g,y,z] for y in (.47,.68) for z in (-.08,.28)],[-g,0,0],'M6x1',18,'Window lift screw',f'door.{s}',(1.5*g,.2,0))
        # The strap that stops the door slides through a box in it and turns on a bracket at the pillar. The latch grips the striker.
        B(f'door_strap.{s}',f'Door check strap, {n}','body',.55,[.855*g,.62,.585],dict(shape='group',parts=[box(.034,.09,.04)]+[dict(m,arm=True) for m in extra(tube(.005,(-.050*g,0,.210),(-.010*g,0,.06),(0,0,.02)),tube(.005,(0,0,-.02),(0,0,-.075)),plate([.024,.03,.012],[-.062*g,0,.210]),plate([.005,.05,.045],[-.0765*g,0,.210]))]),[f'door.{s}'],[[.855*g,.62+d,.605] for d in (-.034,.034)],[0,0,1],'M6x1',16,'Strap box screw',f'door.{s}',(1.2*g,.1,.1),'shell')
        b.screw(f'door_strap.{s}','tub',[.781*g,.62,.795],[g,0,0],'M8x1.25',20,name='Strap bolt',grade='8.8',head='torx',lock='patch',system='shell')
        B(f'door_latch.{s}',f'Door latch, {n}','body',.95,[.780*g,.485,-.518],dict(shape='group',parts=[box(.055,.12,.06),dict(shape='plate',size=[.075,.13,.003],at=[0,0,-.0315],finish='steel')]),[f'door.{s}'],[[.812*g,.450,-.551],[.812*g,.520,-.551],[.752*g,.535,-.551]],[0,0,-1],'M6x1',16,'Latch screw',f'door.{s}',(1.2*g,.1,-.1),'shell',lock='patch')
        B(f'speaker.{s}',f'Loudspeaker, {n}','cabin',1.6,[.775*g,.50,.72],dict(shape='disc',radius=.085,inner=.02,width=.07,axis='x',finish='black'),[f'door.{s}'],[[.739*g,.50+d,.72] for d in (-.08,.08)],[-g,0,0],'M5x0.8',16,'Speaker screw',f'door.{s}',(1.6*g,0,.2))
        B(f'side_radiator.{s}',f'Side coolant radiator, {n}','cooling',6.2,[.73*g,.665,-.88],dict(shape='radiator',size=[.25,.155,.07],finish='black'),['subframe_rear'],[[.6595*g,.62,-.83],[.6595*g,.72,-.83],[.6595*g,.72,-.93]],[-g,0,0],'M8x1.25',25,'Radiator bolt','subframe_rear',(.5*g,.4,0),'water',rot=[0,g*math.pi/2,0])
        for e,word,x,z in (('f','Front',HALF_TRACK[0],1.40),('r','Rear',HALF_TRACK[1],-1.40)):
            B(f'wheel_arch.{s}{e}',f'{word} arch liner, {n}','body',2.3 if e=='f' else 2.6,[x*g,.50,z],DRAWN,[('front' if e=='f' else 'rear')+'_clam'],[[(x+.085*d)*g,.343+.291,z+c] for d in (-1,1) for c in (-.25,.25)],[0,-1,0],'M6x1',14,'Arch liner screw',('front' if e=='f' else 'rear')+'_clam',(.8*g,.3,.6 if e=='f' else -.6),size=[.26 if e=='f' else .30,.45,.78])
    B('climate_unit','Climate unit','cabin',11.5,[-.205,.46,1.32],box(.32,.24,.26),['tub'],[[x,.581,1.32] for x in (-.325,-.085)]+[[x,.36,1.42] for x in (-.378,-.032)],[0,1,0],'M6x1',22,'Climate unit bolt',explode=(0,.7,.4),size=[.40,.24,.26],com=[0,.46,1.32])
    B('climate_compressor','Climate compressor','cooling',5.9,[.24,.20,-.58],dict(shape='rod',radius=.055,length=.18,axis='z',finish='alloy'),['block'],[[.175,.20,-.50],[.305,.20,-.50],[.24,.135,-.50]],[0,0,1],'M8x1.25',60,'Compressor bolt','block',(.7,-.2,.4),'belt')
    B('condenser','Climate condenser','cooling',3.6,[0,.277,2.158],dict(shape='radiator',size=[.69,.185,.022],finish='alloy'),['radiator'],[[x,y,2.172] for x in (-.360,.360) for y in (.196,.358)],[0,0,1],'M6x1',20,'Condenser bolt','radiator',(0,.5,1.1),'water_fan')
    B('insulation','Sound insulation, carpet and console','cabin',34.,[0,.25,.45],DRAWN,['tub'],[[x,.107,z] for x in (-.605,.605) for z in (-.08,.45,.95)],[0,1,0],'M6x1',14,'Insulation fixing',explode=(0,.35,0),size=[1.44,.46,1.73],com=[0,.18,-.25])
    B('headliner','Headliner and pillar trim','cabin',7.5,[0,1.082,-.08],DRAWN,['tub'],[[x,y,z] for x in (-.30,.30) for z,y in ((-.28,1.0945),(.06,1.0945))],[0,-1,0],'M5x0.8',14,'Trim screw',explode=(0,.6,0),size=[.90,.03,.68])
    B('airbags','Airbags and belt computer','cabin',7.,[0,.62,1.10],box(.5,.10,.14),['dashboard'],[[x,.60,1.029] for x in (-.2,-.07,.07,.2)],[0,0,-1],'M6x1',18,'Airbag bolt',explode=(0,.9,.2))
    B('infotainment','Screen and audio amplifier','cabin',6.2,[-.30,.55,1.12],box(.24,.12,.10),['dashboard'],[[-.40,.55,1.07],[-.20,.55,1.07]],[0,0,-1],'M5x0.8',16,'Screen screw',explode=(-.3,.8,0))
    B('luggage_box','Front luggage box','body',4.6,[0,.455,1.78],dict(shape='tank',size=[.62,.105,.22],finish='plastic'),['subframe_front'],[[x,.420,z] for x in (-.325,.325) for z in (1.72,1.84)],[0,1,0],'M6x1',16,'Luggage box bolt','subframe_front',(0,.8,.5))
    B('lift_system','Nose lift pump','front',6.6,[-.48,.22,1.78],dict(shape='tank',radius=.05,length=.22,finish='black'),['subframe_front'],[[-.48,.12,1.72],[-.48,.12,1.84]],[0,-1,0],'M8x1.25',25,'Lift pump bolt','subframe_front',(-.4,.4,.5),com=[-.42,.22,1.78])
    B('firewall','Engine bulkhead panel','chassis',8.8,[0,.64,-.44],DRAWN,['tub'],[[x,y,-.446] for x in (-.5,0,.5) for y in (.44,.85)],[0,0,-1],'M6x1',18,'Bulkhead screw',explode=(0,.6,-.2),size=[1.1,.55,.012],com=[0,.60,-.50])
    B('heat_shield','Exhaust heat shield','air',4.2,[0,.60,-1.72],dict(shape='plate',size=[.90,.006,.36],finish='gold'),['subframe_rear','exhaust'],[[x,.605,z] for x in (-.4,.4) for z in (-1.60,-1.735)],[0,1,0],'M6x1',16,'Heat shield bolt','subframe_rear',(0,.6,-1.2))
    B('alarm','Alarm, horns and washer tank','electrics',6.4,[.505,.28,1.80],dict(shape='tank',size=[.165,.16,.18],finish='plastic'),['subframe_front'],[[.46,.199,1.80],[.56,.199,1.80]],[0,-1,0],'M6x1',18,'Washer tank bolt','subframe_front',(.4,.4,.5),com=[.45,.28,1.80])
