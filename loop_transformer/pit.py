"""Pit stops: what the team was asked to do, how long it takes and the garage work itself."""
import math,re
from circuit import LENGTH,bend,index,line

BOX,SIDE=92.,3.5        # host bay, metres along T13 and right of its centreline: the car stands on the tarmac, .3 m from its narrowest edge there
CREW=8                  # people who can work at the same time
SCREW,LIFT=5.,4.        # seconds for a single screw, and to lift and lower the car
LONGEST=60.             # a repair that takes longer waits for the garage
FLOW=2.2                # litres of fuel per second
DENSITY=.745            # kg per litre of petrol

def parse(text):
    """Read a radio message. Returns a work order, 'cancel' or None. This runs beside the model, not inside it."""
    t=text.lower()
    if re.search(r'\b(stay out|do not (box|pit)|don.?t (box|pit)|cancel the (stop|box|pit))',t):return 'cancel'
    if not re.search(r'\b(box|pit|pits)\b',t) or re.search(r'\b(when|should|why|did|was|need)\b.*\b(box|pit|pits)\b',t):return None
    order=dict(tyres=not re.search(r'(no|same|keep the) tyres|fuel only',t),repair=not re.search(r'no repairs?|fuel only|tyres only',t))
    m=re.search(r'\b(hard|medium|soft)s?\b',t)
    if m:order['compound']=m.group(1).capitalize()
    elif re.search(r'\b(wets|(wet|rain) (tyres?|tires?)|(tyres?|tires?) for (the )?(wet|rain))\b',t):order['compound']='Wet'
    elif re.search(r'\b(slicks?|dries|dry (tyres?|tires?))\b',t):order['compound']='Medium'
    m=re.search(r'(\d+(?:\.\d+)?)\s*(?:l\b|lit)',t)
    order['fuel']=float(m.group(1)) if m else 0. if re.search(r'(no|without) fuel|tyres only',t) else None
    return order

def check(order):
    """Validate an order from an agent."""
    if order is True:order={}
    if not isinstance(order,dict) or set(order)-{'tyres','compound','fuel','repair','work'}:raise ValueError('Unknown pit order')
    if any(type(order.get(k,True)) is not bool for k in ('tyres','repair')):raise ValueError('Set tyres and repair to true or false')
    out=dict(tyres=order.get('tyres',True),repair=order.get('repair',True),fuel=order.get('fuel'))
    if out['fuel'] is not None:
        out['fuel']=float(out['fuel'])
        if not 0<=out['fuel']<=100:raise ValueError('Pit fuel must be 0 to 100 litres')
    if order.get('compound'):
        if order['compound'] not in ('Hard','Medium','Soft','Wet'):raise ValueError('Tyres must be Hard, Medium, Soft or Wet')
        out['compound']=order['compound']
    work=order.get('work',[])
    if not isinstance(work,list) or len(work)>40 or not all(isinstance(x,dict) for x in work):raise ValueError('Pit work is a list of up to 40 garage operations')
    if work:out['work']=work
    return out

def plain(x):
    from assembly import PARTS
    return PARTS[x]['name'] if x in PARTS else x

# T13 is 9.4 to 10.6 m wide. Box centres run from 64 to
# 232 m before the next turn, with 14 m between cars and a passing aisle.
LANE=0.
def station(slot):return BOX+14.*(slot-2)
def distance(s,box=BOX):return (box-s)%LENGTH

def dock(room,a):
    """Follow a low-speed bay entry or exit with a bicycle lookahead, in track coordinates."""
    leaving=a.exit_station is not None
    box=a.exit_station if leaving else a.stop['station']
    offset=a.s-box
    def path(x):
        t=max(0.,min(1.,(x+13)/12 if not leaving else 1-x/10))
        return LANE+(SIDE-LANE)*t*t*(3-2*t)
    sight=max(3.,min(6.,3.+a.v*.32))
    target=path(offset+sight)
    # Change lanes in front of a parked car only when our swept path clears it.
    speed=7. if offset < -23 else 5.
    if not leaving:speed=min(speed,max(0.,(-offset-.1)*.95))
    for b in room.cars:
        if b is a or b.gone:continue
        gap=(b.s-a.s+LENGTH/2)%LENGTH-LENGTH/2
        if 0<gap<30 and min(abs(b.y-path(offset+gap)),abs(b.y-a.y) if gap<6 else 99)<2.5:
            speed=min(speed,max(0.,b.v+(gap-7.)*.65))
            if gap<5.5:speed=0.
        if leaving and offset<6 and -max(7.,2*b.v)<gap<=0 and b.v>a.v+.8 and abs(b.y-LANE)<2.6:
            speed=0.
        # A car that still stands in its box lets everyone beside it in the lane go first.
        if leaving and offset<1.5 and (-5.<gap<6.5 or -9.<gap<=0 and b.v>.3) and abs(b.y-LANE)<2.:speed=0.
    heading=a.yaw+a.beta
    curvature=bend[index(a.s+sight)]+2*((target-a.y)*math.cos(heading)-sight*math.sin(heading))/(sight*sight)
    wheel=max(-.65,min(.65,math.atan(2.8*curvature)))
    gas,brake=a.driver.pedals(a,speed,index(a.s))
    # Nobody races past the others while they come in, are worked on or pull out of their boxes.
    if leaving and offset>15 and not any(b is not a and not b.gone and (b.stop and
            b.stop['state']!='called' or b.exit_station is not None) and -5<(b.s-a.s+LENGTH/2)%LENGTH-LENGTH/2<55 for b in room.cars):
        a.exit_station=None;a.swing=a.y-line[index(a.s)]
    a.driver.gear=0
    return wheel,gas,brake

def torn(car):
    """Fitted or lost parts that need work: damaged, or with a lost, broken or loose screw."""
    from assembly import SCREWS,PARTS
    now=car.state();v=now['screws'];out=[]
    for i,p in PARTS.items():
        s=now['parts'][i];hurt=(s.get('damage') or {}).get('kind','repaired')!='repaired'
        if hurt or s['on'] and any(v[f][3]<.9 or v[f][2]<.4*SCREWS[f]['torque'] for f in p['fasteners']):out.append(i)
    return out

def work(assembly,order,fuel,need):
    """Carry out an order on a copy of the car. Returns the finished car, job names, litres to add, the seconds the stop takes and what was not done.
    `fuel` is what the tank holds and `need` what the rest of the race takes."""
    car=type(assembly)(assembly.save());jobs=[];left=[];scope=[];variants={};settings={};extra=0.
    parts=car.state()['parts']
    if order.get('tyres'):
        tyres=[i for i in parts if i.startswith('tyre.')];scope+=tyres;kind=(order.get('compound') or '').lower()
        if kind:variants.update({i:kind for i in tyres})
        jobs.append((order.get('compound') or 'new')+' tyres')
    if order.get('repair'):
        # Only work that fits a stop. The rest waits for the garage.
        good=0
        for i in torn(car):
            if i in scope:continue
            whole=[i,'tyre.'+i[4:]] if i.startswith('rim.') else [i]        # a new rim comes as a complete wheel
            try:quick=type(car)(car.save()).act(dict(op='service',scope=whole,limit=0.,wheels=True,crew=CREW))['seconds']<=LONGEST
            except ValueError:quick=False
            if quick:scope+=[x for x in whole if x not in scope];good+=1
            else:left.append(i)
        if good:jobs.append(f"{good} repair{'s' if good>1 else ''}")
    for x in order.get('work',[]):
        try:
            kind,id=x.get('op'),x.get('id')
            if kind=='adjust':settings[id]=float(x['value'])
            elif kind=='swap':scope.append(id);variants.update({id:x['variant']} if x.get('variant') else {})
            elif kind in ('turn','torque','remove','fit'):car.act(x);extra+=SCREW
            else:raise ValueError('This job needs the garage. Choose a different pit order.')
        except (ValueError,KeyError,TypeError) as e:left.append(str(e))
    if order.get('work'):jobs.append(f"{len(order['work'])} garage job{'s' if len(order['work'])>1 else ''}")
    seconds=0.
    if scope or settings:
        plan=dict(op='service',scope=scope,limit=0.,variants=variants,adjusters=settings,wheels=True,crew=CREW)
        try:
            prepared=type(car)(car.save());seconds=prepared.act(plan)['seconds'];car=prepared
        except (ValueError,KeyError,TypeError) as e:left.append(str(e));jobs=[]
    add=order.get('fuel');add=max(0.,need-fuel) if add is None else add
    # The pump meters litres continuously. The workshop selector has 1 L clicks.
    from assembly import ADJUST
    tank=ADJUST['fuel']
    add=min(add,max(0.,tank['max']-fuel))
    if add and not car.on[tank['part']]:
        left.append(tank['part']);add=0.
    car.set['fuel']=fuel+add
    car.cache=None
    if add>.5:jobs.append(f'{add:.0f} L fuel')
    return car,jobs,add,LIFT+max(seconds+extra/CREW,add/FLOW),left
