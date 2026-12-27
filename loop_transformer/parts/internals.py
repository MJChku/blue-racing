"""The inside of the engine: what turns, slides, seals and measures a few hundredths of a millimetre.

Masses are those of parts of this size in steel, alloy or titanium; where a figure is an estimate the comment says so. `carrier` names the
part that something travels on when that comes off the car: valves stay in their head, a piston stays on its rod.
"""
import math
import numpy as np
from .materials import coil_mass
from .solids import rotation

VALVES=('i1','i2','e1','e2')                      # inlet front and rear, exhaust front and rear
SPRING_HEIGHT=.036                                 # m from the washer to the retainer with the valve shut
SHIM=2.5;LASH=dict(i=.20,e=.30)                    # mm, middle shim and cold lash
HEAD=22.1                                          # kg of a bare head with its valves, springs and caps
VALVE=dict(i=dict(size=.033,name='Intake'),e=dict(size=.028,name='Exhaust'))
def r5(v):return [round(float(x),5) for x in v]
def tilt(a,b):
    """Turn about Z that brings a shape's own Y onto the line from a to b, both in one plane across the car."""
    return [0,0,round(math.atan2(a[0]-b[0],b[1]-a[1]),5)]

def valvetrain(b,E,bank,g,s,n,firsts,z_of):
    """Everything of one bank between the combustion chamber and the camshafts."""
    head=f'head.{s}';masses=[];ax=[g*.7071,.7071,0]
    def P(id,name,mass,pos,mesh,needs,**k):
        E(id,name,mass,r5(pos),mesh,needs,explode=k.pop('explode',[.58*g,.72,0]),**k);b.parts[id]['carrier']=head;masses.append(b.parts[id]['mass']);return id
    last=[]
    for cyl in firsts:
        for v in VALVES:
            k=v[0];side=-1 if k=='i' else 1;z=z_of(cyl)+(.0185 if v[1]=='1' else -.0185);foot,top=bank(g,.2545,side*.018),bank(g,.375,side*.045)
            L=math.dist(foot,top);at=lambda t:[*(foot[j]+(top[j]-foot[j])*t/L for j in(0,1)),z];rot=tilt(foot,top);size=VALVE[k]['size'];q=f'{cyl}{v}'
            who=f"cylinder {cyl}, {VALVE[k]['name'].lower()} {'front' if v[1]=='1' else 'rear'}";steel=.050 if k=='i' else .044
            seat=P('valve_seat.'+q,f'Valve seat, {who}',.018,at(-.003),dict(shape='ring',radius=size/2+.002,inner=size/2-.003,width=.006,finish='iron'),[head],rot=rot)
            valve=P('valve.'+q,f'Valve, {who}',0,at(.047),dict(shape='group',parts=[dict(shape='rod',radius=.003,length=.094,finish='steel'),dict(shape='rod',radius=size/2,length=.003,at=[0,-.0465,0],finish='steel')]),[head,seat],rot=rot,
                variants=[('steel','Steel valve',steel,'',dict(growth=12e-6 if k=='i' else 17e-6)),('titanium','Titanium valve',round(steel*.58,4),'Lighter, so it follows the cam to higher revs',dict(growth=9e-6))])
            seal=P('valve_seal.'+q,f'Valve stem seal, {who}',.003,at(.045),dict(shape='ring',radius=.006,inner=.003,width=.010,finish='rubber'),[valve],rot=rot)
            washer=P('spring_seat.'+q,f'Valve spring washer, {who}',.006,at(.0525),dict(shape='ring',radius=.0145,inner=.007,width=.0015,finish='steel'),[head],rot=rot)
            springs=[(i,nm,round(coil_mass(w,.0225,a+2),4),note,dict(wire=w,coil=.0225,active=a,free=free)) for i,nm,w,a,free,note in (
                ('standard','Standard spring',.0038,5.67,.04413,''),('race','Stiff race spring',.0040,5.86,.04468,'Follows the cam to about 10,000 rpm, more friction'),('light','Light spring',.0036,5.41,.04396,'Less friction, the valves float early'))]
            spring=P('valve_spring.'+q,f'Valve spring, {who}',0,at(.0713),dict(shape='spring',radius=.01125,wire=.0038,length=.036,coils=6,finish='steel'),[washer,seal],rot=rot,variants=springs)
            retainer=P('retainer.'+q,f'Spring retainer, {who}',.009,at(.0905),dict(shape='ring',radius=.0125,inner=.0045,width=.003,finish='steel'),[spring,valve],rot=rot)
            keepers=[]
            for half,e in (('a',1),('b',-1)):
                c=at(.0915);keepers.append(P(f'keeper.{q}{half}',f'Keeper {half.upper()}, {who}',.0012,[c[0],c[1],c[2]+.0032*e],dict(shape='box',size=[.007,.006,.003],finish='steel'),[retainer,valve],rot=rot))
            shim=P('shim.'+q,f'Lash shim, {who}',.004,at(.0955),dict(shape='rod',radius=.0045,length=.0025,finish='steel'),keepers,rot=rot)
            b.adjust(shim,f'Shim thickness, {who}',shim,at(.0975),ax,'shim','mm',2.0,3.0,.025,SHIM);b.adjusters[shim]['bare']=True
            last.append((k,P('tappet.'+q,f'Bucket tappet, {who}',.026,at(.0985),dict(shape='tube',radius=.0155,inner=.0135,length=.022,finish='steel'),[shim,head],rot=rot)))
    return masses,last

BEARING=dict(main=.050,rod=.045)                   # mm of oil clearance across the journal, cold: .0008 to .0009 of the diameter (Mahle and Clevite: .0007 to .001)
FLOAT=.15                                          # mm of play along the crank (.10 to .20: .004 to .008 in, usual for V8 engines)
def shell(b,id,name,mass,pos,radius,length,needs,up,explode,E):
    y=[-up[1],up[0],0];path=[r5([up[0]*radius*c+y[0]*radius*k,up[1]*radius*c+y[1]*radius*k,0]) for c,k in ((.02,-1),(.71,-.71),(1,0),(.71,.71),(.02,1))]
    E(id,name,mass,r5(pos),dict(shape='belt',path=path,width=length,thickness=.0018,finish='steel'),needs,explode=explode,size=[2*radius,radius,length],com=r5(pos))
    b.adjust(id,'Thickness grade, '+name[0].lower()+name[1:],id,pos,up,'shim','um',-12,12,3,0);b.adjusters[id]['bare']=True;return id
def block(b,E):
    """What is pressed or screwed into the bare block for good."""
    for k in range(8):
        g=1 if k%2==0 else -1;z=(-.62,-.735,-.85,-.965)[k//2]
        E(f'core_plug.{k+1}',f'Core plug {k+1}, water jacket',.028,[.2215*g,.27,z],dict(shape='rod',radius=.017,length=.005,axis='x',finish='steel'),['block'],explode=[.35*g,.9,0])
    for k,z in enumerate((-.70,-.79,-.88),1):E(f'oil_plug.{k}',f'Oil gallery plug {k}',.020,[-.2215,.215,z],dict(shape='rod',radius=.009,length=.008,axis='x',finish='steel'),['block'],explode=[-.35,.9,0])
    for s,g,n in (('l',1,'left'),('r',-1,'right')):
        for k,z in enumerate((-.575,-1.005),1):
            c=math.sqrt(.5);h=.247;d=.060;E(f'head_dowel.{s}{k}',f"Head dowel, {n} {'front' if k==1 else 'rear'}",.018,r5([g*(h*c+d*c),.235+h*c-d*c,z]),dict(shape='tube',radius=.0075,inner=.0062,length=.014,finish='steel'),['block'],rot=[0,0,-g*math.pi/4],explode=[.4*g,.95,0])
def bottom(b,E,mains,y):
    """What goes into the bare block before the crankshaft."""
    for n in range(8):
        s=1 if n%2==0 else -1;z=(-.62,-.735,-.85,-.965)[n//2]-(.010 if s<0 else 0);id=f'oil_jet.{n+1}'
        E(id,f'Piston oil jet, cylinder {n+1}',.022,r5([s*.052,y+.068,z+.018]),dict(shape='group',parts=[dict(shape='box',size=[.018,.008,.012],finish='steel'),dict(shape='rod',radius=.002,length=.020,at=[0,.012,0],finish='steel')]),['block'],explode=[.12*s,-.45,0])
        b.screw(id,'block',[s*.052,y+.062,z+.018],[0,-1,0],'M6x1',16,name='Oil jet bolt',grade='8.8',load=.5,system=id)
    for i,z in enumerate(mains,1):shell(b,f'main_shell.{i}u',f'Main bearing shell {i}, upper',.030,[0,y,z],.0310,.022,['block'],[0,1],[0,-.15,0],E)
    for e,w,d in (('f','front',1),('r','rear',-1)):
        id=f'thrust_washer.{e}';E(id,f'Crank thrust washer, {w}',.014,[0,y,mains[2]+.0125*d],dict(shape='ring',radius=.043,inner=.032,width=.0023,axis='z',finish='steel'),['block','main_shell.3u'],explode=[0,-.15,.05*d])
        b.adjust(id,f'Thickness grade, crank thrust washer, {w}',id,[0,y+.04,mains[2]+.0125*d],[0,0,d],'shim','mm',-.10,.15,.025,0);b.adjusters[id]['bare']=True
    for i in range(1,6):b.gauge(f'bearing_clearance.main{i}',f'Main bearing {i} oil clearance',f'main_shell.{i}l','Plastigauge','mm',.042,.058,.001,on=['crankshaft',f'main_cap.{i}'],off=['sump'],change=f'main_shell.{i}l',gain=-.001,effect='Too little: the film runs hot and the bearing seizes. Too much: oil pressure falls and the film breaks under load.')
    b.gauge('crank_end_float','Crank end float','crankshaft','Dial gauge','mm',.10,.20,.01,on=['thrust_washer.f','thrust_washer.r','main_cap.3'],off=['sump'],change='thrust_washer.r',gain=-1,effect='Too little: the thrust washers bind when the crank is hot. Too much: the clutch pushes the crank against its bearings.')
def lower_shell(b,E,i,z,y):return shell(b,f'main_shell.{i}l',f'Main bearing shell {i}, lower',.030,[0,y,z],.0310,.022,['crankshaft'],[0,-1],[0,-.2,0],E)
def pickup(b,E):
    E('oil_pickup','Oil pickup and strainer',.33,[0,.146,-.70],dict(shape='group',parts=[dict(shape='rod',radius=.008,length=.09,axis='z',finish='steel'),dict(shape='ring',radius=.032,inner=.010,width=.012,at=[0,-.020,-.055],finish='steel')]),['oil_pump'],explode=[0,-.42,.1])
    b.spots('oil_pickup','oil_pump',[[x,.146,-.650] for x in (-.018,.018)],[0,0,-1],'M6x1',25,name='Pickup bolt',grade='8.8',load=.5)

RING_GAP=(.47,.58)                                 # mm, cold: .0055 of the bore for a turbo engine, the second .1 mm more (CP-Carrillo ring chart)
RAW=.15                                            # mm that a new ring is delivered too tight, to be filed off
def piston(b,E,n,s,pos,big,ax,z,rad):
    """What a rod carries besides its piston, and the cap that holds it on the crank."""
    rod=f'con_rod.{n}';q=f'cylinder {n}';up=[-ax[0],-ax[1],0];rot=[0,0,round(-rad,5)];at=lambda h,dz=0.:r5([pos[0]+up[0]*h,pos[1]+up[1]*h,z+dz])
    def P(id,name,mass,p,mesh,needs,**k):E(id,name,mass,p,mesh,needs,explode=[.35*s,.45,0],**k);b.parts[id]['carrier']=rod;return id
    b.parts[f'piston.{n}']['carrier']=rod;put=f'piston.{n}'
    pin=P(f'wrist_pin.{n}',f'Wrist pin, {q}',0,at(-.004),dict(shape='tube',radius=.011,inner=.0065,length=.060,axis='z',finish='steel'),[put,rod],variants=[('steel','Steel pin',.092,'',{}),('light','Tapered pin',.070,'Lighter',{})])
    clips=[P(f'pin_clip.{n}{e}',f'Wrist pin clip, {q}, {w}',.0005,at(-.004,.031*d),dict(shape='ring',radius=.0115,inner=.010,width=.0015,axis='z',finish='steel'),[pin]) for e,w,d in (('f','front',1),('r','rear',-1))]
    rings=[P(f'ring_{k}.{n}',f'{nm}, {q}',m,at(h),dict(shape='ring',radius=.0432,inner=.040,width=w,finish='steel'),[put],rot=rot) for k,nm,m,h,w in (('oil','Oil control ring',.008,.008,.002),('second','Second piston ring',.0085,.013,.0012),('top','Top piston ring',.0085,.018,.0012))]
    for k,gap,nm in (('top',RING_GAP[0],'Top ring'),('second',RING_GAP[1],'Second ring')):
        id=f'ring_{k}.{n}';b.adjust(id,f'{nm} end gap filed, {q}',id,at(.02),[0,0,1],'shim','mm',0,1.0,.01,0);b.adjusters[id].update(bare=True,oneway=True)
        b.gauge(f'ring_gap_{k}.{n}',f'{nm} end gap, {q}',id,'Feeler gauge','mm',gap-.03,gap+.05,.01,on=['block'],off=[f'rod_cap.{n}','head_gasket.'+('l' if s>0 else 'r')],change=id,gain=1,effect='Too little: the ends meet when the ring is hot, and it scores the bore. Too much: gas blows past.')
    for k,nm,most,part,off in (('piston','Piston',6,put,[pin,*rings]),('rod','Rod',8,rod,[put,f'rod_cap.{n}'])):
        b.adjust(f'{k}_trim.{n}',f'{nm} weight taken off, {q}',part,at(-.02),[0,0,1],'shim','g',0,most,.5,0);b.adjusters[f'{k}_trim.{n}'].update(bare=True,oneway=True)
        b.gauge(f'{k}_mass.{n}',f'{nm} mass, {q}',part,'Scale','g',b.parts[part]['mass']*1e3-.6,b.parts[part]['mass']*1e3+.6,.1,off=off,change=f'{k}_trim.{n}',gain=-1,effect='A heavier piston or rod pulls harder on its bolts and on the crankshaft bearings.')
    b.gauge(f'leak_down.{n}',f'Leak-down, {q}',put,'Leak-down tester','%',0,10,1,on=['head.'+('l' if s>0 else 'r')],off=[f'plug.{n}'],effect='Gas gets past the rings or a valve, and the cylinder loses power, most of all at low revs.')
    shell(b,f'rod_shell.{n}u',f'Rod bearing shell, {q}, upper',.018,[*big,z],.0260,.017,[rod],[up[0],up[1]],[.28*s,.25,0],E);b.parts[f'rod_shell.{n}u']['carrier']=rod
    low=shell(b,f'rod_shell.{n}l',f'Rod bearing shell, {q}, lower',.018,[*big,z],.0260,.017,['crankshaft',f'rod_shell.{n}u'],[ax[0],ax[1]],[.05*s,-.22,0],E)
    b.gauge(f'bearing_clearance.rod{n}',f'Rod bearing oil clearance, {q}',low,'Plastigauge','mm',.037,.053,.001,on=['crankshaft',f'rod_cap.{n}'],off=['sump'],change=low,gain=-.001,effect='Too little: the film runs hot and the bearing seizes. Too much: oil pressure falls and the film breaks under load.')
    E(f'rod_cap.{n}',f'Rod bearing cap, {q}',.14,r5([big[0]+ax[0]*.012,big[1]+ax[1]*.012,z]),dict(shape='box',size=[.062,.022,.018],finish='steel'),['crankshaft',rod,low,put,*clips,*rings],rot=rot,explode=[.05*s,-.3,0])
    for k,d in enumerate((-1,1)):b.screw(f'rod_cap.{n}',rod,[big[0]+ax[0]*.022+d*.0156,big[1]+ax[1]*.022-d*s*.0156,z],ax,'M8x1.25',45,name='Rod bolt',grade='12.9',load=.72,system=f'rod.{n}',id=f'{rod}.s{k+1}')

def head_bolts(b,E,bank,g,s,n,zs):
    """The bolts run down between the valves. Once they are out a head only lies on its gasket, and its valves can be reached from below."""
    head=f'head.{s}';ax=[g*.7071,.7071,0];id=f'head_bolts.{s}';c=bank(g,.36);turn=rotation((0,0,-g*math.pi/4))
    valves=[i for i in b.parts if i.startswith(('valve.','valve_seat.')) and b.parts[i].get('carrier')==head]
    E(id,f'Head bolt washers, {n}',.10,[*c,-.79],dict(shape='group',parts=[dict(shape='ring',radius=.012,inner=.0065,width=.003,at=r5((np.array([*bank(g,.360,d),z])-[*c,-.79])@turn),finish='steel') for z in zs for d in (-.072,.072)]),
      [head,*valves],rot=[0,0,-g*math.pi/4],explode=[.62*g,.8,0])
    k=0
    for z in zs:
        for d in (-.072,.072):
            k+=1;b.screw(id,'block',[*bank(g,.364,d),z],ax,'M12x1.5',120,name='Head bolt',load=.7,joint=f'head.{0 if g>0 else 1}',id=f'{head}.s{k}')

def cam_caps(b,E,bank,g,s,n,cam,d,zs):
    ax=[g*.7071,.7071,0];out=[];k=0
    for i,z in enumerate(zs):
        id=f'cam_cap_{cam}.{s}{i+1}';out.append(id)
        E(id,f'{cam.capitalize()} cam bearing cap {i+1}, {n}',.055,[*bank(g,.392,d),z],dict(shape='box',size=[.052,.020,.022],finish='alloy'),[f'cam_{cam}.{s}'],rot=[0,0,-g*math.pi/4],explode=[.62*g+.05*d,.86,0])
        for e in (-1,1):k+=1;b.screw(id,f'head.{s}',[*bank(g,.402,d+.018*e),z],ax,'M6x1',35,name='Cam cap bolt',load=.55,system=f'cam.{s}',id=f'cam_{cam}.{s}.s{k}')
    return out

SECTIONS=dict(**{k:'Engine block' for k in ('block','core_plug','oil_plug','head_dowel')},engine_mount='Engine block',crankshaft='Crankshaft and bearings',**{k:'Crankshaft and bearings' for k in ('main_cap','main_shell','thrust_washer','crank_seal')},flywheel='Crankshaft and bearings',crank_pulley='Crankshaft and bearings',
    **{k:'Pistons and rods' for k in ('piston','con_rod','rod_cap','rod_shell','wrist_pin','pin_clip','ring_top','ring_second','ring_oil')},**{k:'Oil system' for k in ('sump_gasket','drain_washer','oil_pump','oil_pickup','oil_jet','engine_oil_type')},sump='Oil system',oil_filter='Oil system',**{k:'Timing drive' for k in ('timing_chain','chain_tensioner','chain_guide','timing_cover_gasket')},timing_cover='Timing drive',alternator='Belt drive and starter',drive_belt='Belt drive and starter',starter='Belt drive and starter',
    plug='Ignition and injection',coil='Ignition and injection',injector='Ignition and injection',fuel_rail='Ignition and injection',
    **{k:'Cylinder head' for k in ('head_gasket','head','head_bolts','cam_cover','cam_cover_gasket')},**{k:'Camshafts' for k in ('cam_intake','cam_exhaust','cam_cap_intake','cam_cap_exhaust','cam_sprocket_intake','cam_sprocket_exhaust')},
    **{k:'Valve train' for k in ('valve_seat','valve','valve_seal','spring_seat','valve_spring','retainer','keeper','shim','tappet')})
SIDED={'Cylinder head','Camshafts','Valve train','Ignition and injection'}
def sections(b,ids):
    """The stage of the work each engine part belongs to, `sub` in its record."""
    for i in ids:
        k,_,q=i.partition('.');name=SECTIONS[k]
        if name in SIDED:name+=', left' if q[0]=='l' or q[0] in '1357' else ', right'
        b.parts[i]['sub']=name
def gauges(b,firsts,s):
    """What can be measured on the valve gear of one bank."""
    cover=[f'cam_cover.{s}']
    for cyl in firsts:
        for v in VALVES:
            q=f'{cyl}{v}';cam=f"cam_{VALVE[v[0]]['name'].lower()}.{s}";who=b.parts['valve.'+q]['name'][7:]
            b.gauge('lash.'+q,f'Valve lash, {who}','valve.'+q,'Feeler gauge','mm',LASH[v[0]]-.03,LASH[v[0]]+.03,.01,on=[cam,*(f'{cam}'.replace('cam_','cam_cap_')+str(i) for i in range(1,6))],off=cover,change='shim.'+q,gain=-1,effect='Too little: the valve stays open when it is hot, leaks and burns. Too much: it lands hard, wears its seat and opens less.')
            b.gauge('spring_load.'+q,f'Valve spring load, {who}','valve_spring.'+q,'Spring tester','N',250,270,1,off=['valve_spring.'+q],effect='Too little: the valve leaves its cam at lower revs. Too much: more friction.')
    side='left' if s=='l' else 'right'
    for cyl in firsts:
        b.gauge(f'chamber_volume.{cyl}',f'Combustion chamber volume, cylinder {cyl}',f'head.{s}','Burette and glass plate','cm3',51.5,52.5,.1,off=[f'head.{s}'],effect='A smaller chamber raises the compression ratio, for more torque and more heat.')
        b.gauge(f'deck_height.{cyl}',f'Piston to deck, cylinder {cyl}',f'piston.{cyl}','Depth gauge','mm',-.05,.05,.01,on=[f'rod_cap.{cyl}'],off=[f'head_gasket.{s}'],effect='Below the deck the compression ratio falls. Above it the piston comes nearer to the head and the valves.')
    for cam in ('intake','exhaust'):
        b.gauge(f'valve_gap_{cam}.{s}',f'Least gap between piston and {cam} valves, {side}',f'cam_{cam}.{s}','Modelling clay','mm',1.5 if cam=='intake' else 2.,9,.1,on=[f'cam_sprocket_{cam}.{s}','timing_chain',*(f'cam_cap_{cam}.{s}{i}' for i in range(1,6))],off=cover,change=f'cam_timing_{cam}.{s}',effect='A valve that floats at high revs uses this gap up and then meets the piston.')
        centre=110 if cam=='intake' else 110;b.gauge(f'lobe_centre_{cam}.{s}',f"{cam.capitalize()} lobe centre, {'left' if s=='l' else 'right'}",f'cam_{cam}.{s}','Degree wheel and dial gauge','deg',centre-1,centre+1,.5,on=[f'cam_sprocket_{cam}.{s}','timing_chain'],off=cover,change=f'cam_timing_{cam}.{s}',gain=1 if cam=='intake' else -1,effect='Early or late valves change the filling, and a valve can come close to the piston.')
