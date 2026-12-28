"""Local road widths: tarmac, kerbs, banked lane and rails where the measurements put them.

Run python3 loop_transformer/engine/test_road.py. Offline, one core."""
import math
import sys
from pathlib import Path
import numpy as np
if __package__:
    from . import World
    from .reference import reference
else:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from engine import World
    from engine.reference import reference
import circuit

N=600
EDGE=[(-.045,.0287),(.18,.060),(.62,.072),(.975,.045)]      # behind the kerb the earth falls away from .045 by 12 %

def straight(half=6.,left=10.,right=10.):
    """A level straight of 2.4 km that runs along x; right is +z."""
    row=np.zeros((N,5));row[:,0]=np.arange(N)*4.
    return World(row,width=np.column_stack([np.broadcast_to(x,N) for x in (half,left,right)]))

def ground(world,station,y):
    """Height above the smoothed centre line at y metres right of a station of the Nordschleife."""
    c,d=circuit.center[station],circuit.center[(station+1)%len(circuit.s)]-circuit.center[station-1]
    n=np.array([-d[1],d[0]])/np.linalg.norm(d)
    return world.world_ground(*(c+y*n))

def first_hit(world,speed,steer=0.,station=100.,y=0.,seconds=4.):
    """(state, event) at the first contact with a rail."""
    car=world.car_add(reference(),station,y,speed)
    for _ in range(int(seconds/.0025)):
        world.car_input(car,(steer,0,0,0,0,0,0,0))
        world.world_step(.0025)
        hit=[e for e in world.world_events() if e[1]==-1]
        if hit:return world.car_state(car),hit[0]
    return world.car_state(car),None

def world_velocity(state):
    """Horizontal velocity in world axes; the state gives left, up, forward of the car."""
    w,a,b,c=state['quaternion'];l,u,f=state['velocity']
    left=np.array([1-2*(b*b+c*c),2*(a*c-w*b)]);up=np.array([2*(a*b-w*c),2*(b*c+w*a)]);ahead=np.array([2*(a*c+w*b),1-2*(a*a+b*b)])
    return left*l+up*u+ahead*f

def test_profile():
    """Crown, kerbs and verge belong to the local edge, on the narrowest and on the widest section."""
    from engine import _nord_surface
    world=World(np.column_stack((circuit.center,circuit.height,circuit.bend,np.zeros(len(circuit.s)))))
    fall=_nord_surface(circuit)[0][:,1]
    level=np.flatnonzero((np.roll(fall,1)==0)&(np.roll(fall,-1)==0)&(fall==0))
    kerb=level[np.abs(circuit.bend[level])>=.0075]
    plain=level[np.abs(circuit.bend[level])<.0075]
    picks=lambda list_:[list_[np.argmin(circuit.half[list_])],list_[np.argmax(circuit.half[list_])],*list_[::len(list_)//9]]
    worst=0.
    for i in picks(kerb):
        h=circuit.half[i];middle=ground(world,i,0.)-.035
        for side in (-1,1):
            for out,rise in EDGE[:4]:worst=max(worst,abs(ground(world,i,side*(h+out))-middle-rise))
            for out in (1.02,1.3,1.6,1.9):worst=max(worst,abs(ground(world,i,side*(h+out))-middle-max(-.04,.045-.12*(out-.98))))
    for i in picks(plain):
        h=circuit.half[i];middle=ground(world,i,0.)-.035
        for side in (-1,1):
            for part in (.3,.7,.97):worst=max(worst,abs(ground(world,i,side*h*part)-middle-.035*(1-part*part)))
            for out in (.05,.2,.5):worst=max(worst,abs(ground(world,i,side*(h+out))-middle+min(.04,.12*out)))
    assert worst<.012,worst            # roughness of tarmac .0014, verge .006, kerb joints .003
    return f'profile within {1000*worst:.1f} mm of the local edge, half {circuit.half.min():.2f} to {circuit.half.max():.2f} m'

def test_lane():
    """The concrete lane of both Karussells has the measured width and its lip; the road above it is level."""
    from engine import _nord_surface
    world=World(np.column_stack((circuit.center,circuit.height,circuit.bend,np.zeros(len(circuit.s)))))
    fall=_nord_surface(circuit)[0][:,1];out=[]
    for i in (12148//4,17076//4):
        h,w,b=circuit.half[i],circuit.lane[i],abs(fall[i]);side=-np.sign(fall[i]);top=h-circuit.LIP-w
        crown=lambda y:.035*(1-(y/h)**2)
        z=lambda y:ground(world,i,side*y)-crown(y)
        level=z(0.);foot=z(h-circuit.LIP/2)
        assert abs(level-foot-b*w)<.03 and abs(z(top-.2)-level)<.03,(level-foot,b*w)
        assert abs(z(top+w/2)-level+b*w/2)<.03
        out.append(f'{w:g} m lane drops {level-foot:.2f} m')
    return ', '.join(out)

def test_rail_distance():
    """A sliding car meets the rail at its local distance on either side; elsewhere nothing touches."""
    half_car=reference()['hull'][3];out=[]
    for d in (5.5,7.,10.):
        for side in (-1,1):
            world=straight(4.,*((d,14.) if side<0 else (14.,d)))
            state,hit=first_hit(world,25.,steer=.02*side)
            assert hit and np.sign(state['y'])==side,(d,side)
            nose=abs(state['y'])+half_car*math.cos(state['yaw'])+2.33*abs(math.sin(state['yaw']))
            assert abs(nose-d)<.25,(d,side,nose)           # rounded corners of the shell lie inside its box
        out.append(f'{d:g}->{nose:.2f}')
    return 'outer corner at contact (m): '+', '.join(out)

def test_converging_rail():
    """A rail that closes in on a straight road and a road that turns away with its rail are the same obstacle."""
    x=np.arange(N)*4.;angle=.1;turn=160.;d=7.;y=2.;pushes=[]
    closing=straight(2.,12.,np.clip(d/math.cos(angle)-(x-turn)*math.tan(angle),2.5,d/math.cos(angle)))
    row=np.zeros((N,5));far=np.maximum(0.,x-turn)
    row[:,0]=np.minimum(x,turn)+far*math.cos(angle);row[:,1]=-far*math.sin(angle)
    bent=World(row,width=np.tile((2.,12.,d),(N,1)))
    for world in (closing,bent):
        world.car_add(reference(),100.,y,30.);old=None;first=None
        for n in range(2400):
            world.car_input(0,(0,)*8);world.world_step(.0025);state=world.car_state(0)
            if first is None and any(e[1]==-1 for e in world.world_events()):
                first=n;at=state['position'][0];old=state
            if first is not None and n==first+80:break
        assert first is not None
        pushes.append((at,*(world_velocity(state)-world_velocity(old))))
    (at,ahead,side),(at2,ahead2,side2)=pushes
    rail=np.interp(at+2.1,x,np.clip(d/math.cos(angle)-(x-turn)*math.tan(angle),2.5,d/math.cos(angle)))
    assert abs(rail-y-1.)<.35,(rail,at)
    assert abs(at-at2)<1.5,(at,at2)     # the bent road rounds its corner over one station, .1 m sideways
    assert side<-.5 and abs(side/side2-1)<.15 and abs(ahead-ahead2)<.15*abs(side),pushes
    # The opening rail of the same slope is left behind by a car that starts beside it.
    world=straight(3.6,12.,np.clip(4.9+.1*(x-120.),4.9,12.))
    state,hit=first_hit(world,30.,station=130.,y=3.2,seconds=2.)
    assert hit is None
    return f'push {side:.2f} m/s inwards, {ahead:.2f} along; beside a road that turns away {side2:.2f} and {ahead2:.2f}'

def test_changing_width():
    """Wheels at a fixed offset leave the tarmac where the road narrows below them, and find it again where it widens."""
    s=np.arange(N)*4.;half=4.5-.02*np.clip(s-140,0,60)+.02*np.clip(s-240,0,60)
    world=straight(half,9.,9.);car=world.car_add(reference(),100.,2.9,30.);dirt=[]
    outer=2.9+reference()['link_hub'][0] if 'link_hub' in reference() else 3.88
    for _ in range(1500):
        state=world.car_state(car)
        yaw=state['yaw'];world.car_input(car,(-.12*(state['y']-2.9)-.8*yaw,.15,0,0,0,0,0,0));world.world_step(.0075)
        dirt.append((state['s'],state['y'],int(max(state['surface'])) if 'surface' in state else None))
        if state['s']>330:break
    assert dirt[-1][0]>330
    off=[a for a,_,k in dirt if k==2]
    assert off and 150<min(off)<210 and 230<max(off)<290,(min(off),max(off)) if off else dirt[::60]
    assert max(abs(y-2.9) for _,y,_ in dirt)<.5
    return f'right wheels on grass from {min(off):.0f} to {max(off):.0f} m'

def test_guards():
    row=np.zeros((N,5));row[:,0]=np.arange(N)*4.
    for bad in ((6.,6.1,10.),(1.,8.,8.),(6.,np.nan,10.)):
        try:World(row,width=np.tile(bad,(N,1)))
        except ValueError:continue
        raise AssertionError(bad)
    a,b=World(row),straight()          # the default road is 12 m wide with rails at 10 m
    for w in (a,b):
        w.car_add(reference(),100.,5.5,40.)
        for _ in range(100):w.car_input(0,(.05,.5,0,0,0,0,0,0));w.world_step(.005)
    assert a.car_state(0)['position']==b.car_state(0)['position'] if isinstance(a.car_state(0)['position'],list) else np.array_equal(a.car_state(0)['position'],b.car_state(0)['position'])
    return 'impossible widths refused, default unchanged'

TESTS=(test_profile,test_lane,test_rail_distance,test_converging_rail,test_changing_width,test_guards)

if __name__=='__main__':
    failed=0
    for test in TESTS:
        try:print('PASS',test.__name__[5:],'|',test(),flush=True)
        except AssertionError as error:
            failed+=1;print('FAIL',test.__name__[5:],'|',error,flush=True)
    sys.exit(bool(failed))
