"""Wheels, tyres, brakes, hubs, suspension and steering."""
import math
from .geometry import *
from .book import CORNERS,PLACE,turned,extra
from .materials import rod_mass,coil_mass,coil_rate,density,plate_mass
# Rod end turns of the standard alignment: about -2.1 and -1.6 degrees of camber, .05 toe out in front, .15 toe in behind (each wheel).
LINK_TURNS=((0,0,-4.5,-4.5,-.3333),(0,0,-3.5833,-3.5833,-.5833))
def sub(a,b):return [round(a[i]-b[i],4) for i in range(3)]
def add(a,b):return [a[i]+b[i] for i in range(3)]
def mid(a,b,t=.5):return [a[i]+(b[i]-a[i])*t for i in range(3)]

# Compounds: peak friction at reference load, best temperature C, wear, cornering and braking stiffness factors. Typical figures, estimates.
COMPOUNDS=[('hard','Hard',0.,'Lasts longest, needs less heat',dict(mu=1.20,best=82.,width=52.,wear=.62,stiff=1.04)),
           ('medium','Medium',0.,'All-round compound',dict(mu=1.29,best=90.,width=44.,wear=1.,stiff=1.)),
           ('soft','Soft',-.2,'Most grip, wears quickly',dict(mu=1.37,best=98.,width=38.,wear=1.65,stiff=.95)),
           ('wet','Wet',.3,'Deep tread for standing water',dict(mu=1.08,best=60.,width=34.,wear=2.3,stiff=.72,tread=.008))]
def disc_mass(m,r,inner,w,void):return density(m)*math.pi*(r*r-inner*inner)*w*(1-void)
def springs(front):
    # (wire, mean coil diameter, active coils)
    kinds=[('soft','Soft',(.0134 if front else .0149),.075,6.5),('standard','Standard',(.0142 if front else .0157),.075,6.5),
           ('stiff','Stiff',(.0150 if front else .0165),.075,6.5),('progressive','Progressive',(.0140 if front else .0155),.075,6.7),('race','Race',(.0160 if front else .0174),.075,6.2)]
    return [(i,n,coil_mass(w,D,c+1.5),f'{coil_rate(w,D,c)/1000:.0f} N/mm from {w*1000:.1f} mm wire',dict(wire=w,coil=D,active=c,rise=2.6 if i=='progressive' else 0.)) for i,n,w,D,c in kinds]

def running(b):
    b.group('wheels','Wheels and tyres');b.group('brakes','Brakes');b.group('front','Front suspension');b.group('rear','Rear suspension');b.group('steering','Steering')
    for k,c in enumerate(CORNERS):corner_parts(b,k,c)
    for a in (0,1):axle_parts(b,a)
    steering(b);hydraulics(b)

def corner_parts(b,k,c):
    front=k<2;s=1 if k%2==0 else -1;place=PLACE[c];group='front' if front else 'rear';frame='subframe_front' if front else 'subframe_rear'
    inner,outer,w,top,bottom,f=corner(k);out=[s,0,0]
    away=lambda d,y=0:[s*d,y,0]
    up,wh=f'upright.{k}',f'wheel.{k}'
    # Pick-up brackets are bolted to the subframe; shims behind them move the inner joint.
    for i,l in enumerate(LINK):
        q=inner[i];br=f'pickup_{l}.{c}'
        b.part(br,f'{LINK_NAMES[i]} pick-up, {place}',group,plate_mass('steel',.05,.06,.05,.25),q,dict(shape='bracket',size=[.05,.06,.05],bend='u',finish='black'),[frame],rot=turned(out,[0,0,1]),explode=away(.25))
        for j,(dy,dz) in enumerate(((.0165,0),(-.0165,0))):
            b.screw(br,frame,[q[0]-s*.022,q[1]+dy,q[2]+dz-(.008 if l=='upper_front' and not front else 0)],out,'M12x1.25',35,name='Pick-up bolt',grade='12.9',lock='patch',load=.7,joint=f'link_in.{k*5+i}',id=f'{br}.bolt{j+1}')
    # Bearing carrier, hub, wheel
    size=[.07,.36,.12]
    b.part(f'upright.{c}',f'Upright, {place}',group,plate_mass('alloy 7075',*size,.60 if front else .66),[.90*s,.343,w[2]],dict(shape='upright',size=size,bore=.047,finish='alloy'),explode=away(.55),body=up,
           needs=[],variants=[('forged','Forged 7075',plate_mass('alloy 7075',*size,.60 if front else .66),'Stiff and light',dict(stiff=1.)),
                              ('cast','Cast alloy',plate_mass('cast alloy',*size,.86),'Heavier and more flexible',dict(stiff=.8))])
    b.part(f'bearing.{c}',f'Wheel bearing, {place}',group,rod_mass('steel',.047,.052,.026)*.75,[.915*s,.343,w[2]],dict(shape='bearing',radius=.047,inner=.026,width=.052,axis='x',finish='steel'),[f'upright.{c}'],explode=away(.62),body=up,
           variants=[('steel','Steel balls',rod_mass('steel',.047,.052,.026)*.75,'',dict(drag=1.)),('ceramic','Ceramic balls',rod_mass('steel',.047,.052,.026)*.62,'Less rolling drag, dearer',dict(drag=.45))])
    b.ring(f'bearing.{c}',f'upright.{c}',[.855*s,.343,w[2]],[-s,0,0],.056,4,'M10x1.5',35,name='Bearing flange bolt',lock='patch',load=.65,joint=f'hub.{k}',start=.78)
    b.part(f'hub.{c}',f'Hub, {place}',group,rod_mass('chromoly',.028,.11,.016)+rod_mass('chromoly',.074,.011,.03),[.945*s,.343,w[2]],
           dict(shape='group',parts=[dict(shape='shaft',radius=.027,length=.11,axis='x',joints='none',at=[-.03*s,0,0],finish='steel'),dict(shape='disc',radius=.074,inner=.028,width=.011,axis='x',finish='steel')]),[f'bearing.{c}'],explode=away(.70),body=wh)
    b.screw(f'hub.{c}',f'bearing.{c}',[.859*s,.343,w[2]],[-s,0,0],'M30x1.5',24,name='Hub nut',grade='8.8',head='nut',lock='pin',load=.45,joint=f'hub.{k}',id=f'hub.{c}.nut')
    ro=.19 if front else .18;width=.034 if front else .030
    discs=[('steel','Vented iron',disc_mass('iron',ro,.112,width,.42),'Heavy, holds heat',dict(area=1.,heat=460.,radius=ro,spare=.001)),
           ('drilled','Drilled iron',disc_mass('iron',ro,.112,width,.46),'Cools better, cracks sooner',dict(area=1.16,heat=460.,radius=ro,spare=.001)),
           ('ceramic','Carbon ceramic',disc_mass('carbon ceramic',ro+.008,.112,width+.002,.36),'Very light and dear. Half the wear depth',dict(area=1.05,heat=1100.,radius=ro+.008,spare=.0005))]
    b.part(f'disc.{c}',f'Brake disc, {place}','brakes',0,[.922*s,.343,w[2]],dict(shape='disc',radius=ro,inner=.112,width=width,axis='x',vents=True,drilled=True,finish='iron'),explode=away(.80),body=wh,variants=discs,default='steel')
    b.part(f'bell.{c}',f'Disc bell, {place}','brakes',plate_mass('alloy 7075',.21,.21,.045,.17),[.940*s,.343,w[2]],dict(shape='ring',radius=.108,inner=.036,width=.02,axis='x',finish='black'),[f'hub.{c}'],explode=away(.76),body=wh)
    b.ring(f'bell.{c}',f'hub.{c}',[.953*s,.343,w[2]],out,.048,2,'M6x1',14,name='Bell screw',grade='8.8',head='torx',system=f'bell.{k}',load=.5)
    b.ring(f'disc.{c}',f'bell.{c}',[.945*s,.343,w[2]],out,.113,10,'M8x1.25',26,name='Disc bobbin bolt',grade='12.9',head='torx',lock='nyloc',joint=f'disc.{k}',load=.55)
    # Caliper: leading at the rear, trailing at the front.
    ang=2.55 if front else .60;rp=ro-.028;cy,cz=math.sin(ang)*rp,math.cos(ang)*rp;pos=[.922*s,.343+cy,w[2]+cz]
    pistons=[('six','Six pistons',3.4,'',dict(bores=(.030,.034,.038),handed=6)),('four','Four pistons',2.8,'Lighter, less pad area',dict(bores=(.038,.044),handed=4)),('ten','Ten pistons',4.4,'Even pad pressure, heavy',dict(bores=(.026,.028,.030,.030,.032),handed=10))]
    if not front:pistons=[('four','Four pistons',2.5,'',dict(bores=(.028,.032),handed=4)),('two','Two pistons',1.9,'Light',dict(bores=(.038,),handed=2)),('six','Six pistons',3.1,'More force at the rear',dict(bores=(.024,.028,.030),handed=6))]
    b.part(f'caliper.{c}',f'Brake caliper, {place}','brakes',0,pos,dict(shape='caliper',size=[.13,.09,.24 if front else .19],pistons=6 if front else 4,radius=round(rp,4),finish='gold'),[f'upright.{c}',f'disc.{c}'],rot=[-ang+math.pi/2,0,0],explode=away(.66,.28),body=up,variants=pistons)
    t=[0,cz/rp,-cy/rp]
    rim_side=lambda turn,x,r:([x*s,.343+math.sin(ang+turn)*r,w[2]+math.cos(ang+turn)*r],[0,math.sin(ang+turn),math.cos(ang+turn)])     # a place on the caliper's back and the way out from the wheel centre
    for j,e in enumerate((-1,1)):
        b.screw(f'caliper.{c}',f'upright.{c}',*rim_side(e*.40,.878,rp+.051),'M12x1.5',60,name='Caliper bolt',lock='wire',load=.62,joint=f'caliper.{k}',id=f'caliper.{c}.mount{j+1}')
        b.screw(f'caliper.{c}',f'caliper.{c}',[.9865*s,pos[1]+t[1]*e*.055,pos[2]+t[2]*e*.055],out,'M10x1.5',80,name='Caliper bridge bolt',grade='12.9',head='socket',lock='patch',system=f'caliper.{k}',id=f'caliper.{c}.bridge{j+1}')
        b.screw(f'caliper.{c}',f'caliper.{c}',*rim_side(.15,.922+.045*e,rp+.051),'M10x1',16,name='Bleed screw',grade='A4-70',load=.28,system=f'fluid.{k}',id=f'caliper.{c}.bleed{j+1}',size=11)
    pads=[('race','Race',.34,'Bites from 250 to 700 C',dict(temp=(20,200,400,600,800),mu=(.34,.44,.50,.49,.38),wear=1.)),
          ('street','Street',.36,'Good when cold, fades early',dict(temp=(20,200,400,600,800),mu=(.42,.45,.41,.29,.18),wear=.8)),
          ('endurance','Endurance',.38,'Lower bite, lasts',dict(temp=(20,200,400,600,800),mu=(.30,.39,.43,.43,.36),wear=.55))]
    # Ferodo Racing DS3.12: published mean mu .54 over 200–850 C on iron.
    # Cold bite and wear use the race lining estimate; the carrier is the same.
    pads.append(('track54','High-temperature track',.34,'Iron discs; mean friction 0.54 from 200 to 850 C',
                 dict(temp=(20,200,400,600,800),mu=(.34,.54,.54,.54,.54),wear=1.)))
    for j,e in enumerate((1,-1)):
        pd=f'pad_{"outer" if e>0 else "inner"}.{c}'
        b.part(pd,f'{"Outer" if e>0 else "Inner"} brake pad, {place}','brakes',0,[(.922+e*.030)*s,pos[1],pos[2]],dict(shape='pad',size=[.018,.062,.15 if front else .11],finish='iron'),[f'caliper.{c}'],rot=[-ang+math.pi/2,0,0],explode=away(.66+e*.05,.38),body=up,variants=pads)
        b.screw(pd,f'caliper.{c}',rim_side(-.1,.922+e*.0650,rp+.042)[0],[e*s,0,0],'M5x0.8',60,name='Pad pin',grade='A4-70',head='socket',lock='tab',load=.4,system=f'pad.{k}',id=f'{pd}.pin')
    b.part(f'brake_hose.{c}',f'Brake hose, {place}','brakes',.16,[.70*s,.40,w[2]-.10],dict(shape='hose',path=[[-.20*s,.02,.02] if front else [-.28*s,.08,0],[-.05*s,.05,0],[.07*s,.06,.10+cz/2],[.146*s,pos[1]-.40,cz+.10]],radius=.005,finish='black'),[f'caliper.{c}',frame],explode=away(.4,.1),size=[.4,.06,.05],com=[.695*s,.425,w[2]-.08],
           variants=[('braided','Steel braided',.16,'Swells very little',dict(swell=.35)),('rubber','Rubber',.20,'Softer pedal',dict(swell=1.))])
    b.screw(f'brake_hose.{c}',f'caliper.{c}',[.848*s,pos[1],pos[2]],[-s,0,0],'M10x1',22,name='Banjo bolt',grade='A4-70',load=.45,system=f'fluid.{k}',id=f'brake_hose.{c}.banjo')
    b.screw(f'brake_hose.{c}',frame,[.50*s,.42,w[2]-.08] if front else [.424*s,.48,w[2]-.10],[-s,0,0],'M10x1',14,name='Hose union',grade='brass',load=.45,system=f'fluid.{k}',id=f'brake_hose.{c}.union')
    b.part(f'wheel_sensor.{c}',f'Wheel speed sensor, {place}','brakes',.06,[.855*s,.31,w[2]+.05],dict(shape='rod',radius=.008,length=.04,axis='x',finish='plastic'),[f'upright.{c}'],com=[.89*s,.31,w[2]+.05],explode=away(.5,-.1),body=up)
    b.screw(f'wheel_sensor.{c}',f'upright.{c}',[.864*s,.328,w[2]+.05],[-s,0,0],'M6x1',16,name='Sensor screw',grade='8.8',head='socket',load=.4,system=f'sensor.{k}')
    b.part(f'brake_duct.{c}',f'Brake duct, {place}','brakes',.55,[.80*s,.36,w[2]+.02],dict(shape='group',parts=[dict(shape='tube',**{'from':[-.22*s,-.02,.16],'to':[.04*s,0,.02]},radius=.038,inner=.036,finish='carbon'),*extra(dict(shape='ring',radius=.066,inner=.050,width=.006,axis='x',at=[.062*s,-.017,-.02],finish='carbon'))]),[f'upright.{c}'],explode=away(.35,-.15),body=up,
           variants=[('standard','Standard duct',.55,'',dict(flow=1.)),('large','Large duct',.75,'Cools more, adds drag',dict(flow=1.6)),('blank','Blanking plate',.2,'Keeps heat in',dict(flow=.15))])
    b.spots(f'brake_duct.{c}',f'upright.{c}',[[.858*s,.343+y,w[2]+z] for y,z in ((.0585,0),(0,.0585),(0,-.0585))],[-s,0,0],'M5x0.8',14,name='Duct screw',grade='8.8',head='torx',load=.4,system=f'duct.{k}')
    b.adjust(f'duct_shutter.{c}',f'Duct shutter, {place}',f'brake_duct.{c}',[.60*s,.34,w[2]+.17],[0,0,1],'hole','',0,4,1,4)
    # Links with left and right handed rod ends: a turn moves both threads.
    for i,l in enumerate(LINK):
        p=f'{l}.{c}';a,o=inner[i],outer[i];n=math.dist(a,o);r=RODS[i];name='Toe link' if i==4 and not front else LINK_NAMES[i];ends=.22 if i<2 else .15
        b.part(p,f'{name}, {place}',group,0,a,dict(shape='group',parts=[dict(shape='tube',**{'from':sub(mid(a,o,.12),a),'to':sub(mid(a,o,.88),a)},radius=r,inner=r-.002,finish='black'),
               dict(shape='rod',**{'from':[0,0,0],'to':sub(mid(a,o,.13),a)},radius=.007,ends='ball',finish='steel'),dict(shape='rod',**{'from':sub(mid(a,o,.87),a),'to':sub(o,a)},radius=.007,ends='ball',finish='steel')]),
               [f'pickup_{l}.{c}',f'upright.{c}'],explode=away(.4),body=f'link.{k}.{i}',
               variants=[('steel','Chromoly tube',rod_mass('chromoly',r,n,r-WALL['steel'])+ends,'',dict(stiff=1.)),('titanium','Titanium tube',rod_mass('titanium',r,n,r-WALL['titanium'])+ends*.8,'Lighter, a little more flexible',dict(stiff=.68))])
        th='M14x1.5' if i<2 else 'M12x1.25'
        g=1 if i in (1,3) else -1      # the heads face each other in the open bay between the two arms
        b.screw(p,f'pickup_{l}.{c}',add(a,[0,0,.026*g]),[0,0,g],th,62,name='Inner link bolt',grade='12.9',lock='nyloc',load=.68,joint=f'link_in.{k*5+i}',id=f'{p}.inner')
        e=-1 if o[2]<w[2] else 1
        b.screw(p,f'upright.{c}',add(o,[0,.024 if i in (2,3) else -.024,0]),[0,1 if i in (2,3) else -1,0],th,55,name='Outer link bolt',grade='12.9',lock='nyloc',load=.68,joint=f'link_out.{k*5+i}',id=f'{p}.outer')
        for j,t2 in enumerate((.12-.008/n,.88+.008/n)):
            b.screw(p,p,mid(a,o,t2),sub(a,o) if j==0 else sub(o,a),'M14x1.25',8,name='Rod end lock nut',grade='8.8',head='nut',load=.4,joint=f'link_{"out" if j else "in"}.{k*5+i}',id=f'{p}.lock{j+1}',size=19)
        b.adjust(f'length_{l}.{c}',f'{name} length, {place}',p,mid(a,o,.5),sub(o,a),'thread','turn',-9,6,1/24,LINK_TURNS[k//2][i],f'{p}.lock1')
    # Shims at the joints. Millimetres.
    b.adjust(f'shim_upper_in.{c}',f'Upper pick-up shims, {place}',f'pickup_upper_front.{c}',add(inner[2],[-s*.03,0,0]),out,'shim','mm',0,8,.5,4,f'pickup_upper_front.{c}.bolt1')
    b.adjust(f'shim_upper_front_height.{c}',f'Upper front pick-up height, {place}',f'pickup_upper_front.{c}',add(inner[2],[0,-.035,0]),[0,1,0],'shim','mm',-9,9,1,0,f'pickup_upper_front.{c}.bolt2')
    b.adjust(f'shim_upper_rear_height.{c}',f'Upper rear pick-up height, {place}',f'pickup_upper_rear.{c}',add(inner[3],[0,-.035,0]),[0,1,0],'shim','mm',-9,9,1,0,f'pickup_upper_rear.{c}.bolt2')
    b.adjust(f'shim_lower_height.{c}',f'Lower pick-up height, {place}',f'pickup_lower_front.{c}',add(inner[0],[0,-.035,0]),[0,1,0],'shim','mm',-9,9,1,0,f'pickup_lower_front.{c}.bolt2')
    b.adjust(f'shim_tie_height.{c}',f'{"Rack end" if front else "Toe link"} height, {place}',f'pickup_tie.{c}',add(inner[4],[0,-.035,0]),[0,1,0],'shim','mm',-9,9,.5,0,f'pickup_tie.{c}.bolt2')
    b.adjust(f'spacer_tie_outer.{c}',f'Bump steer spacer, {place}',f'tie.{c}',add(outer[4],[0,.012,0]),[0,1,0],'shim','mm',-8,8,.5,0,f'tie.{c}.outer')
    # Coilover
    axis=sub(top,bottom);n=math.dist(top,bottom);u=[x/n for x in axis]
    valving=[('standard','Standard shim stack',2.6,'',dict(bump=1.,rebound=1.,knee=.10)),('digressive','Digressive piston',2.6,'Firm at low speed, soft over bumps',dict(bump=1.25,rebound=1.2,knee=.06)),('linear','Linear piston',2.6,'Force follows speed',dict(bump=.85,rebound=.9,knee=.30))]
    # Upside-down monotube: the body and the perch are at the top, the rod points down.
    lean=turned(u,[0,0,1])
    b.part(f'damper.{c}',f'Damper, {place}',group,0,mid(bottom,top),dict(shape='damper',radius=.024,rod=.009,length=round(n+.0192,3),reservoir=True,finish='gold'),[f'lower_front.{c}',f'lower_rear.{c}',frame],rot=turned([-x for x in u],[0,0,1]),explode=away(.3,.35),body=f'coil.{k}',variants=valving,size=[.05,n,.05],com=mid(bottom,top))
    b.screw(f'damper.{c}',f'lower_front.{c}',add(bottom,[0,0,.032 if front else -.032]),[0,0,1 if front else -1],'M12x1.75',70,name='Lower damper bolt',lock='nyloc',load=.66,joint=f'coil_bottom.{k}',id=f'damper.{c}.lower')
    b.screw(f'damper.{c}',frame,add(top,[0,0,.032]),[0,0,1],'M12x1.75',70,name='Upper damper bolt',lock='nyloc',load=.66,joint=f'coil_top.{k}',id=f'damper.{c}.upper')
    kinds=springs(front);seat=mid(bottom,top,.445)
    b.part(f'perch.{c}',f'Spring perch, {place}',group,.22,mid(bottom,top,.80),dict(shape='ring',radius=.044,inner=.025,width=.014,finish='blue'),[f'damper.{c}'],rot=lean,explode=away(.3,.55),body=f'coil.{k}')
    b.screw(f'perch.{c}',f'damper.{c}',mid(bottom,top,.817),u,'M60x1.5',9,name='Perch lock ring',grade='7075',head='nut',load=.02,system=f'perch.{k}',id=f'perch.{c}.ring')
    b.part(f'spring.{c}',f'Spring, {place}',group,0,seat,dict(shape='spring',radius=.0375,wire=kinds[1][4]['wire'],length=round(.68*n,3),coils=8,finish='red'),[f'damper.{c}'],rot=lean,size=[.075,.17,.075],com=mid(bottom,top,.42),explode=away(.3,.45),body=f'coil.{k}',variants=kinds,default='standard')
    b.parts[f'perch.{c}']['needs'].append(f'spring.{c}')
    b.part(f'bump_stop.{c}',f'Bump stop, {place}',group,.05,mid(bottom,top,.42),dict(shape='tube',radius=.018,inner=.009,length=.045,finish='rubber'),[f'damper.{c}'],rot=lean,com=mid(bottom,top,.70),explode=away(.3,.6),body=f'coil.{k}',
           variants=[('medium','Medium foam',.05,'',dict(rate=1.8e5,height=.045)),('soft','Soft foam',.045,'Progressive catch',dict(rate=9e4,height=.045)),('hard','Hard rubber',.07,'Abrupt',dict(rate=4.5e5,height=.040))])
    b.parts[f'spring.{c}']['needs'].append(f'bump_stop.{c}')
    pt=lambda t:mid(bottom,top,t)
    b.adjust(f'perch.{c}',f'Spring perch, {place}',f'perch.{c}',pt(.80),u,'thread','turn',-14,14,.125,0,f'perch.{c}.ring')
    b.adjust(f'droop.{c}',f'Droop limiter, {place}',f'damper.{c}',pt(.58),u,'shim','mm',0,40,2,8,f'damper.{c}.lower')
    b.adjust(f'packer.{c}',f'Bump stop packers, {place}',f'bump_stop.{c}',pt(.39),u,'shim','mm',0,24,1,6,f'damper.{c}.upper')
    for j,(i,nm) in enumerate((('bump_slow','Low-speed bump'),('bump_fast','High-speed bump'),('rebound_slow','Low-speed rebound'),('rebound_fast','High-speed rebound'))):
        b.adjust(f'{i}.{c}',f'{nm} clicker, {place}',f'damper.{c}',add(pt(.05 if j>1 else .93),[s*.03,0,.012*(1 if j%2 else -1)]),out,'click','click',0,24,1,12)
    b.adjust(f'damper_gas.{c}',f'Damper gas pressure, {place}',f'damper.{c}',add(pt(.9),[0,0,-.05]),[0,1,0],'pressure','bar',4,24,.5,12)
    # Wheel and tyre
    wide=.265 if front else .305;rr=.254
    rims=[('forged','Forged',9.6 if front else 10.8,'',dict(width=.241 if front else .292,stiff=1.)),('magnesium','Magnesium',7.7 if front else 8.6,'Light, flexes more',dict(width=.241 if front else .292,stiff=.93)),
          ('wide','Wide forged',10.5 if front else 11.7,'Supports the sidewall',dict(width=.267 if front else .318,stiff=1.05)),('cast','Cast',12.4 if front else 13.8,'Heavy and tough',dict(width=.241 if front else .292,stiff=.97)),
          ('broad','Extra-wide forged',11.4 if front else 13.1,'Takes tyres 5 cm wider. They need the wide arches',dict(width=.286 if front else .340,stiff=1.03,tyre=.315 if front else .355))]
    b.part(f'rim.{c}',f'Rim, {place}','wheels',0,w,dict(shape='rim',radius=rr,width=rims[0][4]['width'],spokes=10,axis='x',finish='black'),[f'disc.{c}'],rot=[0,0 if s>0 else math.pi,0],explode=away(1.05),body=wh,variants=rims)
    b.part(f'tyre.{c}',f'Tyre, {place}','wheels',0,w,dict(shape='tyre',radius=.343,inner=rr,width=wide,axis='x',finish='rubber'),[],explode=away(1.25),body=wh,default='medium',
           variants=[(i,n,(10.4 if front else 12.2)+dm,note,d) for i,n,dm,note,d in COMPOUNDS])
    b.parts[f'tyre.{c}']['needs'].append(f'rim.{c}')
    b.ring(f'rim.{c}',f'hub.{c}',[(.981+.31*rims[0][4]['width'])*s,.343,w[2]],out,.056,5,'M14x1.5',45,name='Wheel nut',head='nut',load=.52,joint=f'wheel.{k}')
    b.screw(f'tyre.{c}',f'rim.{c}',[1.06*s,.343+.205,w[2]],out,'M8x1.25',10,name='Valve stem nut',grade='brass',head='nut',load=.35,system=f'valve.{k}')
    b.adjust(f'pressure.{c}',f'Tyre pressure, {place}',f'tyre.{c}',[1.07*s,.343+.205,w[2]],out,'pressure','bar',.9,2.6,.02,1.45 if front else 1.5)
    b.adjust(f'balance.{c}',f'Balance weight, {place}',f'rim.{c}',[1.08*s,.343-.245,w[2]],out,'shim','g',0,80,5,40)
    b.adjust(f'spacer.{c}',f'Wheel spacer, {place}',f'rim.{c}',[.972*s,.343,w[2]],out,'shim','mm',0,40,1,0,f'rim.{c}.s1')
    b.adjust(f'blanket.{c}',f'Tyre warmer, {place}',f'tyre.{c}',[1.0*s,.68,w[2]],[0,1,0],'pressure','C',15,100,1,80)

def axle_parts(b,a):
    n='front' if a==0 else 'rear';frame='subframe_'+n;y,z=(.30,1.12) if a==0 else (.30,-1.66);cs=CORNERS[a*2:a*2+2]
    bars=[('standard','Standard bar',.0210,.0150),('soft','Thin bar',.0185,.0135),('stiff','Thick bar',.0230,.0160),('solid','Solid bar',.0210,0.)] if a==0 else [('standard','Standard bar',.0135,.0105),('soft','Thin bar',.0120,.0095),('stiff','Thick bar',.0150,.0110),('solid','Solid bar',.0135,0.)]
    L=.84;b.part('arb_'+n,f'Anti-roll bar, {n}',n,0,[0,y,z],dict(shape='tube',radius=bars[0][2],inner=bars[0][3],length=L,axis='x',finish='black'),[frame],explode=[0,-.2,.4 if a==0 else -.4],
           variants=[(i,nm,rod_mass('chromoly',r,L,q)+.5,'',dict(outer=r,inner=q,length=L)) for i,nm,r,q in bars])
    for j,(cn,s) in enumerate(zip(cs,(1,-1))):
        k=a*2+j;x=.45*s
        d=1 if a==0 else -1;at=.36 if a==0 else .388;lk=[.62*s,.180 if a==0 else .168,1.33 if a==0 else -1.50]
        arm=[x,y,z+(.18 if a==0 else .18)]
        b.part(f'arb_clamp.{cn}',f'Anti-roll bar clamp, {PLACE[cn]}',n,.18,[at*s,y,z],dict(shape='bracket',size=[.03,.05,.05],bend='u',finish='alloy'),['arb_'+n],rot=turned([0,0,-1],[1,0,0]),com=[.36*s,y,z],explode=[0,-.3,.3 if a==0 else -.3])
        for e in (-1,1):b.screw(f'arb_clamp.{cn}',frame,[at*s,y+.0165*e,z+.026],[0,0,1],'M8x1.25',45,name='Bar clamp bolt',lock='patch',joint=f'arb_mount.{a}')
        b.part(f'arb_blade.{cn}',f'Anti-roll bar blade, {PLACE[cn]}',n,plate_mass('spring steel',.008,.030,.18),[x,y,z+.09],dict(shape='plate',size=[.008,.030,.18],holes=5,finish='steel'),['arb_'+n],explode=[.25*s,-.1,.3 if a==0 else -.3],size=[.008,.030,.18],data=dict(thick=.008,wide=.030,arm=.18))
        b.screw(f'arb_blade.{cn}','arb_'+n,[x+.014*s,y,z],[s,0,0],'M10x1.5',24,name='Blade bolt',lock='nyloc',joint=f'arb_mount.{a}',id=f'arb_blade.{cn}.bolt')
        b.part(f'arb_link.{cn}',f'Drop link, {PLACE[cn]}',n,.19,arm,dict(shape='rod',**{'from':[0,0,0],'to':sub(lk,arm)},radius=.006,ends='ball',finish='steel'),[f'arb_blade.{cn}',f'lower_rear.{cn}'],explode=[.3*s,.1,0],size=[.182,.13 if a==0 else .142,.012],com=[.535*s,.241 if a==0 else .235,1.30 if a==0 else -1.48])
        b.screw(f'arb_link.{cn}',f'arb_blade.{cn}',add(arm,[.014*s,0,0]),[s,0,0],'M8x1.25',32,name='Upper drop link bolt',lock='nyloc',joint=f'arb_link.{k}',id=f'arb_link.{cn}.upper')
        b.screw(f'arb_link.{cn}',f'lower_rear.{cn}',add(lk,[0,0,.011*d]),[0,0,d],'M8x1.25',32,name='Lower drop link bolt',lock='nyloc',joint=f'arb_link.{k}',id=f'arb_link.{cn}.lower')
        b.screw(f'arb_link.{cn}',f'arb_link.{cn}',mid(arm,lk,.2),sub(arm,lk),'M8x1.25',7,name='Drop link lock nut',grade='8.8',head='nut',load=.4,joint=f'arb_link.{k}',id=f'arb_link.{cn}.lock')
        b.adjust(f'arb_blade.{cn}',f'Anti-roll blade angle, {PLACE[cn]}',f'arb_blade.{cn}',[x+.02*s,y,z],[s,0,0],'hole','',0,8,1,4,f'arb_blade.{cn}.bolt')
        b.adjust(f'arb_hole.{cn}',f'Drop link hole, {PLACE[cn]}',f'arb_blade.{cn}',add(arm,[.02*s,0,0]),[s,0,0],'hole','',0,4,1,2,f'arb_link.{cn}.upper')
        b.adjust(f'arb_link.{cn}',f'Drop link length, {PLACE[cn]}',f'arb_link.{cn}',mid(arm,lk,.5),sub(lk,arm),'thread','turn',-8,8,.25,0,f'arb_link.{cn}.lock')

def steering(b):
    z=1.525;y=.1965
    ratios=[('standard','Standard pinion',5.2,'',dict(travel=.0085)),('quick','Quick pinion',5.2,'Faster, heavier steering',dict(travel=.0102)),('slow','Slow pinion',5.2,'Calmer',dict(travel=.0070)),('drift','Long rack',5.6,'12 mm more travel each way, for large steering angles',dict(travel=.0102,reach=.012))]
    b.part('rack','Steering rack','steering',0,[0,y,z],dict(shape='group',parts=[dict(shape='tube',radius=.026,inner=.014,length=.60,axis='x',finish='alloy'),dict(shape='rod',radius=.012,length=.84,axis='x',finish='steel')]),['subframe_front'],explode=[0,-.25,.35],variants=ratios)
    b.spots('rack','subframe_front',[[x,y+dy,z-.032] for x in (-.22,.22) for dy in (-.033,.033)],[0,0,-1],'M10x1.5',45,name='Rack clamp bolt',lock='patch',joint='rack.0')
    for s,c in ((1,'fl'),(-1,'fr')):b.parts[f'pickup_tie.{c}'].update(name=f'Rack end, {PLACE[c]}');b.parts[f'pickup_tie.{c}']['needs'].append('rack')
    b.adjust('rack_centre','Rack centre','rack',[0,y,z+.035],[0,0,1],'shim','mm',-6,6,.25,0,'rack.s1')
    b.adjust('rack_stop','Rack stop collars','rack',[.40,y,z],[1,0,0],'shim','mm',0,20,1,4)
    b.part('power_steering','Power steering motor','steering',3.4,[.10,y+.07,z-.02],dict(shape='rod',radius=.042,length=.14,axis='x',finish='black'),['rack'],explode=[.1,.1,.5],
           variants=[('standard','Standard motor',3.4,'',dict(rate=.90,assist=2.3)),('strong','High-power motor',4.3,'Faster steering',dict(rate=1.25,assist=3.2)),('none_fitted','Light motor',2.2,'Slower steering',dict(rate=.62,assist=1.2))])
    b.spots('power_steering','rack',[[.022,y+.035,z-.02],[.178,y+.035,z-.02],[.10,y+.035,z-.07]],[0,1,0],'M6x1',25,name='Motor screw',grade='8.8',head='socket',system='assist')
    b.part('steering_column','Steering column','steering',2.8,[0,.415,1.215],dict(shape='group',parts=[dict(shape='shaft',radius=.013,length=.669,joints='spline',finish='steel'),*extra(dict(shape='plate',size=[.14,.17,.008],at=[0,.1215,.064],finish='steel'),dict(shape='box',size=[.03,.05,.056],at=[0,.1215,.036],finish='steel'))]),['rack'],rot=turned([0,.35,-.57],[1,0,0]),explode=[0,.4,.2],size=[.026,.376,.596],com=[0,.415,1.215])
    b.screw('steering_column','rack',[.018,.245,1.49],[1,0,0],'M8x1.25',30,name='Pinion clamp bolt',lock='patch',joint='column.0')
    b.screw('steering_column','steering_column',[.018,.40,1.27],[1,0,0],'M8x1.25',30,name='Universal joint bolt',lock='patch',joint='column.0')
    b.spots('steering_column','tub',[[x,.55,1.10] for x in (-.05,.05)]+[[x,.50,1.18] for x in (-.05,.05)],[0,-1,0],'M8x1.25',28,name='Column bracket bolt',grade='8.8',system='column')
    b.part('steering_wheel','Steering wheel','steering',1.6,[0,.612,.86],dict(glb=['InteriorSteeringWheel01','InteriorSteeringWheel02','InteriorSteeringWheel03','InteriorSteeringWheel04','InteriorSteeringEmblem','InteriorSteeringCylinder','InteriorSteeringHandleL','InteriorSteeringHandleR']),['steering_column'],explode=[0,.2,-.45],size=[.35,.3,.05])
    b.screw('steering_wheel','steering_column',[0,.612,.855],[0,.4,-.9],'M16x1.5',20,name='Steering wheel nut',grade='8.8',head='nut',lock='nyloc',load=.4,joint='column.0')

def hydraulics(b):
    b.part('pedal_box','Pedal box','brakes',4.6,[.02,.29,1.46],dict(glb=['InteriorPedalAccel','InteriorPedalAccelArm','InteriorPedalBrake','InteriorPedalBrakeArm']),['tub'],explode=[0,.3,-.3],size=[.3,.3,.2])
    b.spots('pedal_box','tub',[[x,.10,zz] for x in (-.12,.16) for zz in (1.40,1.52)],[0,1,0],'M8x1.25',30,name='Pedal box bolt',system='pedals')
    b.part('balance_bar','Balance bar','brakes',.42,[.08,.33,1.55],dict(shape='rod',radius=.010,length=.12,axis='x',ends='ball',finish='steel'),['pedal_box'],explode=[0,.35,-.1])
    b.screw('balance_bar','pedal_box',[.15,.33,1.55],[1,0,0],'M10x1.5',12,name='Balance bar lock nut',grade='8.8',head='nut',load=.35,system='balance',id='balance_bar.lock')
    b.screw('balance_bar','pedal_box',[.08,.35,1.55],[0,1,0],'M8x1.25',20,name='Trunnion screw',head='socket',lock='patch',system='pedals')
    b.adjust('balance_bar','Brake balance bar','balance_bar',[.02,.33,1.55],[-1,0,0],'thread','turn',-6,6,.25,0,'balance_bar.lock')
    b.adjust('pedal_hole','Brake pedal push rod hole','pedal_box',[.08,.34,1.53],[1,0,0],'hole','',0,4,1,2,'balance_bar.s2')
    b.adjust('brake_booster','Brake force limit','pedal_box',[.08,.40,1.50],[0,0,-1],'map','%',60,120,1,100)
    for n,x,bore in (('front',.115,.0206),('rear',.045,.0206)):
        bores=[(f'mm{round(d*1e4)}',f'{d*1000:.1f} mm bore',.62,note,dict(bore=d)) for d,note in ((bore,''),(bore-.0016,'More pressure, longer pedal'),(bore+.0016,'Less pressure, shorter pedal'))]
        b.part('master_'+n,f'Master cylinder, {n} circuit','brakes',0,[x,.33,1.64],dict(shape='rod',radius=.017,length=.15,axis='z',finish='alloy'),['balance_bar'],explode=[0,.4,.35],variants=bores)
        b.spots('master_'+n,'tub',[[x,.30,1.585],[x,.36,1.585]],[0,0,1],'M8x1.25',25,name='Master cylinder nut',grade='8.8',head='nut',lock='nyloc',system='pedals')
        ax=0 if n=='front' else 2
        b.part('brake_line_'+n,f'Brake line, {n}','brakes',.5,[x,.20,.6 if n=='rear' else 1.5],dict(shape='pipe',path=[[0,.13,.21 if n=='front' else 1.11],[.2,-.04,0],[.36,.10,-.10 if n=='front' else -1.95]],radius=.003,finish='copper'),['master_'+n],explode=[0,-.3,0],size=[.6,.05,1.6],com=[x+.18,.245,1.54 if n=='front' else .165])
        b.screw('brake_line_'+n,'master_'+n,[x,.33,1.72],[0,0,1],'M10x1',14,name='Pipe union',grade='brass',load=.45,system='fluid.'+n)
        b.part('reservoir_'+n,f'Brake fluid reservoir, {n}','brakes',.45,[x,.48,1.66],dict(shape='tank',radius=.028,length=.08,finish='plastic'),['master_'+n],explode=[0,.6,.3])
        b.screw('reservoir_'+n,'tub',[x,.47,1.63],[0,0,-1],'M6x1',14,name='Reservoir screw',grade='8.8',head='torx',load=.4,system='fluid.'+n)
        b.adjust('brake_fluid_'+n,f'Brake fluid level, {n}','reservoir_'+n,[x,.53,1.66],[0,1,0],'fill','ml',0,120,5,100)
    b.part('abs_unit','ABS hydraulic unit','brakes',2.3,[-.25,.36,1.66],dict(shape='box',size=[.12,.09,.10],finish='alloy'),['brake_line_front','brake_line_rear'],explode=[-.1,.4,.3])
    b.spots('abs_unit','tub',[[-.29,.31,1.66],[-.21,.31,1.66],[-.25,.31,1.62]],[0,-1,0],'M6x1',20,name='ABS bracket bolt',grade='8.8',system='abs')
