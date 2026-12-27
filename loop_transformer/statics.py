"""Static solve of the standing car: suspension kinematics from the link geometry, then balance of forces on a flat plate.

`measure(spec, joints)` is the only entry point; the engine's car_measure can take its place.
"""
import math
from functools import lru_cache
import numpy as np
G=9.81
LEVELS=np.array([-.06,-.04,-.02,-.01,0.,.01,.02,.04,.06])       # wheel travel relative to the chassis, bump positive
def rotation(r):
    a=math.sqrt(r@r)
    if a<1e-12:return np.eye(3)
    x,y,z=r/a;c,s=math.cos(a),math.sin(a);d=1-c
    return np.array([[c+x*x*d,x*y*d-z*s,x*z*d+y*s],[y*x*d+z*s,c+y*y*d,y*z*d-x*s],[z*x*d-y*s,z*y*d+x*s,c+z*z*d]])
def upright(inner,outer,length,wheel,travel,guess):
    """Pose of an upright held by five links with its wheel centre at a given travel. Newton's method on six equations.
    Returns shift and rotation vector about the design wheel centre."""
    q=np.array(guess,float);arm=outer-wheel
    for _ in range(25):
        R=rotation(q[3:]);turned=arm@R.T;p=wheel+q[:3]+turned;d=p-inner;l=np.sqrt((d*d).sum(1))
        f=np.append(l-length,q[1]-travel)
        if abs(f).max()<1e-11:break
        u=d/l[:,None];J=np.zeros((6,6));J[:5,:3]=u;J[:5,3:]=np.cross(turned,u);J[5,1]=1
        step=np.linalg.solve(J,f)
        # The rotation is stepped on the left, so compose it.
        q[:3]-=step[:3];S=rotation(-step[3:])@R;t=math.acos(max(-1.,min(1.,(np.trace(S)-1)/2)))
        w=np.array([S[2,1]-S[1,2],S[0,2]-S[2,0],S[1,0]-S[0,1]]);q[3:]=w/2 if t<1e-6 else w*t/(2*math.sin(t))
    else:raise ValueError('The links cannot close')
    if not np.isfinite(q).all() or abs(q[3:]).max()>.6:raise ValueError('The links cannot close')
    return q
def support(points,strength,arm,loads):
    """How hard fasteners work to hold a load: the highest share of its strength that any of them needs, or infinity when they cannot hold it at all.

    `points` are the fasteners, `strength` their force limits in N, `arm` the radius in m over which each also resists a moment (0 for a
    rubber mount), `loads` is a list of cases, each a list of (force, point). Forces share out by least squares, as in a stiff flange."""
    n=len(points)
    if not n:return math.inf
    A,o,size=support_matrix(tuple(map(tuple,points)),tuple(strength),tuple(arm))
    w=np.zeros((6,len(loads)))
    for col,case in enumerate(loads):
        for (fx,fy,fz),p in case:
            x,y,z=p[0]-o[0],p[1]-o[1],p[2]-o[2]
            w[:,col]+=(fx,fy,fz,(y*fz-z*fy)/size,(z*fx-x*fz)/size,(x*fy-y*fx)/size)
    q=np.linalg.lstsq(A,w,rcond=1e-9)[0]
    if abs(A@q-w).max()>1e-3*abs(w).max():return math.inf
    return float(np.sqrt((q.reshape(2,n,3,-1)**2).sum(2)).sum(0).max())
@lru_cache(maxsize=512)
def support_matrix(points,strength,arm):
    n=len(points);o=np.mean(points,axis=0);size=.1
    A=np.zeros((6,6*n))
    for i,(p,s,a) in enumerate(zip(points,strength,arm)):
        x,y,z=p-o
        A[:3,3*i:3*i+3]=np.eye(3)*s
        A[3:,3*i:3*i+3]=np.array([[0,-z,y],[z,0,-x],[-y,x,0]])*s/size
        A[3:,3*(n+i):3*(n+i)+3]=np.eye(3)*s*a/size
    return A,o,size

class Corner:
    """Kinematic curves of one corner over its travel."""
    def __init__(self,s,k,rack=0.):
        g=lambda n,w:np.array(s[n][k*w:k*w+w]);self.side=1-2*(k%2)
        inner=g('link_in',15).reshape(5,3).copy();outer=g('link_out',15).reshape(5,3);length=g('link_len',5)-g('link_set',5);wheel=g('wheel_pos',3)
        if k<2:inner[4,0]+=rack
        top=g('coil_top',3);bottom=g('coil_bottom',3);lo=(inner[0]+inner[1])/2;f=s['coil_bottom_link'][k];design=(np.array(s['link_out'][k*15:k*15+3])+np.array(s['link_out'][k*15+3:k*15+6]))/2
        # The eye sits a fixed offset from the point on the arm.
        off=bottom-(lo+(design-lo)*f);rows=[];q=np.zeros(6);poses={}
        for z in sorted(LEVELS,key=abs):
            near=min(poses,key=lambda x:abs(x-z)) if poses else None
            poses[z]=q=upright(inner,outer,length,wheel,z,poses[near] if poses else np.r_[0,z,0,0,0,0])
        lean,turn=(s[n][k] for n in('wheel_camber','wheel_toe'));axle0=np.array([self.side*math.cos(lean)*math.cos(turn),-math.sin(lean),math.sin(turn)*math.cos(lean)])
        R0=s['tyre_radius'][k];points=[]
        for z in LEVELS:
            q=poses[z];R=rotation(q[3:]);a=R@axle0;out=self.side*(s['wheel_offset'][k])
            centre=wheel+q[:3]+R@np.array([out,0,0]);p=wheel+q[:3]+(outer-wheel)@R.T
            # Camber negative with the top inward, toe positive with the front inward.
            camber=math.degrees(math.asin(max(-1,min(1,-a[1]))));toe=math.degrees(math.atan2(a[2],a[0]*self.side))
            # The contact point lies down the wheel plane from the centre.
            down=np.array([0,-1.,0])-a*(-a[1]);down/=np.linalg.norm(down)
            eye=lo+((p[0]+p[1])/2-lo)*f+off;patch=centre+down*wheel[1]
            # Steering axis: the screw axis of the upright when only the tie rod changes length. Two links that meet in a
            # point outside the upright steer about that point, so the ball joints alone do not give it.
            hub=wheel+q[:3];u=p-inner;u/=np.linalg.norm(u,axis=1)[:,None];J=np.zeros((6,6));J[:5,:3]=u;J[:5,3:]=np.cross(p-hub,u);J[5,1]=1
            m=np.linalg.solve(J,[0,0,0,0,1,0]);v,w=m[:3],m[3:];on=hub+np.cross(w,v)/(w@w);hit=on+w*((patch[1]-on[1])/w[1])
            rows.append((camber,toe,np.linalg.norm(top-eye),*patch[[0,2]],centre[1],w[0]/w[1],w[2]/w[1],hit[0],hit[2]))
        self.t=np.array(rows);self.wheel=wheel;self.R0=R0
        self.fit=np.linalg.solve(np.vander(LEVELS,len(LEVELS)),self.t)          # polynomial through all levels
        self.slope_fit=self.fit[:-1]*np.arange(len(LEVELS)-1,0,-1)[:,None]
    def at(self,z):
        z=max(-.07,min(.07,z));return np.vander([z],len(LEVELS))[0]@self.fit
    def slope(self,z):
        z=max(-.07,min(.07,z));return np.vander([z],len(LEVELS)-1)[0]@self.slope_fit
# Each entry describes one corner independently of its spring, mass or other corners.
# The solved curves are read only during the plate solve.
GEOMETRY=(('link_in',15),('link_out',15),('link_len',5),('link_set',5),('wheel_pos',3),
          ('coil_top',3),('coil_bottom',3),('coil_bottom_link',1),('wheel_camber',1),
          ('wheel_toe',1),('tyre_radius',1),('wheel_offset',1))

@lru_cache(maxsize=256)
def corner_curve(corner,rack,fields):
    # Corner indexes the flat spec by corner for handedness and front steering.
    local={name:values*(corner+1) for (name,_),values in zip(GEOMETRY,fields)}
    return Corner(local,corner,rack)

def tyre_rate(s,k):
    """Vertical rate: 55 % of the cold rate follows the air pressure, as in the engine."""
    p=s['tyre_pressure'][k]
    if p<=0:return .45*s['tyre_carcass_rate'][k]
    warm=(p+101325)*(s['tyre_temp'][k]+273.15)/293.15-101325
    return s['tyre_carcass_rate'][k]*(.45+.55*warm/p)
def coil_force(s,k,length,play=0.):
    seat=s['spring_free'][k]-(length+play-s['spring_seat'][k])
    force=(s['spring_rate'][k]+s['spring_rise'][k]*max(0.,seat))*max(0.,seat)
    design=math.dist(s['coil_top'][3*k:3*k+3],s['coil_bottom'][3*k:3*k+3]);hit=design-length-s['stop_gap'][k]
    if hit>0:force+=s['stop_rate'][k]*hit*(1+25*hit)
    if length+play<s['coil_min'][k]:force+=5e6*(s['coil_min'][k]-length-play)
    if length+play>s['coil_max'][k]:force-=5e6*(length+play-s['coil_max'][k])
    return force+s['damper_gas'][k]
def measure(s,joints=None):
    """Settle the car on a flat plate. Returns a dict of measurements, or raises ValueError when it cannot stand."""
    if joints:
        for k in range(4):
            if any(joints[f'link_{e}.{k*5+i}'][3]<=0 for e in ('in','out') for i in range(5)) or joints[f'wheel.{k}'][3]<=0 or joints[f'hub.{k}'][3]<=0:raise ValueError('A wheel is not attached')
            if s['spring_rate'][k]<=0 or joints[f'coil_top.{k}'][3]<=0 or joints[f'coil_bottom.{k}'][3]<=0:raise ValueError('A corner has no spring')
    C=[corner_curve(k,s['rack_offset'][0],tuple(tuple(s[n][k*w:(k+1)*w]) for n,w in GEOMETRY)) for k in range(4)]
    m=s['mass'][0]+s['fuel'][0]+s['driver_mass'][0]
    com=(np.array(s['com'])*s['mass'][0]+np.array(s['tank_pos'])*s['fuel'][0]+np.array(s['driver_pos'])*s['driver_mass'][0])/m
    hung=np.array([s['upright_mass'][k]+s['wheel_mass'][k]+sum(s['link_mass'][5*k:5*k+5])/2 for k in range(4)]);m+=sum(s['link_mass'])/2
    kt=np.array([tyre_rate(s,k) for k in range(4)])
    linked=[joints is None or all(joints[f'arb_link.{j}'][3]>0 for j in (2*a,2*a+1)) and joints[f'arb_mount.{a}'][3]>0 for a in (0,1)]
    supports=[(min(joints[f'coil_top.{k}'][0],joints[f'coil_bottom.{k}'][0]),
               joints[f'coil_top.{k}'][1]+joints[f'coil_bottom.{k}'][1]) if joints else (1.,0.) for k in range(4)]
    def fitted_coil(k,length):
        factor,play=supports[k]
        return factor*coil_force(s,k,length,play)
    def forces(q):
        """Wheel loads and upward forces on the chassis for travel q of each corner."""
        F=np.empty(4);l=[C[k].at(q[k])[2] for k in range(4)]
        for k in range(4):
            bar=s['arb_rate'][k//2]*(l[k^1]-l[k]+(-1 if k%2 else 1)*s['arb_preload'][k//2]) if linked[k//2] else 0.
            F[k]=-(fitted_coil(k,l[k])+bar)*C[k].slope(q[k])[2]
        return F
    def residual(x):
        q=x[3:];F=forces(q);P=np.array([[*C[k].at(q[k])[3:6]] for k in range(4)])
        # Chassis height h, pitch p (nose up), roll r (left up): the plate rises toward each wheel.
        height=x[0]+x[1]*P[:,1]+x[2]*P[:,0]+P[:,2]
        load=kt*(np.array(s['tyre_radius'])-height)
        lx,lz=P[:,0]-com[0]+x[2]*0,P[:,1]-com[2]
        return np.r_[(load-hung*G-F)/1e3,(F.sum()-m*G)/1e3,(F@lz)/1e3,(F@lx)/1e3],load,P
    x=np.zeros(7)
    for _ in range(40):
        f,load,P=residual(x)
        if abs(f).max()<1e-7:break
        J=np.empty((7,7))
        for i in range(7):
            y=x.copy();y[i]+=1e-6;J[:,i]=(residual(y)[0]-f)/1e-6
        try:step=np.linalg.solve(J,f)
        except np.linalg.LinAlgError:raise ValueError('The car cannot stand')
        x-=step*min(1.,.03/max(1e-9,abs(step).max()))
    else:raise ValueError('The car cannot stand')
    if (load<=0).any():raise ValueError('A wheel is off the ground')
    q=x[3:];out=dict(corner_weight=(load/G).tolist(),total_mass=float(load.sum()/G),front_share=float(load[:2].sum()/load.sum()),left_share=float((load[0]+load[2])/load.sum()),cross_share=float((load[0]+load[3])/load.sum()))
    base=s['hull'][1];ride=lambda z:float(base+x[0]+x[1]*z)
    all_mass=m+hung.sum();cg=(com*m+sum(np.array(s['wheel_pos'][3*k:3*k+3])*hung[k] for k in range(4)))/all_mass
    out.update(ride_front=ride(1.40),ride_rear=ride(-1.40),pitch=math.degrees(x[1]),roll=math.degrees(x[2]),cg=[float(v) for v in cg+np.array([0,x[0],0])],travel=q.tolist())
    rows=[C[k].at(q[k]) for k in range(4)];slopes=[C[k].slope(q[k]) for k in range(4)]
    out['camber']=[float(rows[k][0]-math.degrees(x[2])*C[k].side) for k in range(4)];out['toe']=[float(r[1]) for r in rows]
    out['camber_gain']=[float(v[0]*1e-3) for v in slopes];out['bump_steer']=[float(v[1]*1e-3) for v in slopes]           # degrees per mm
    out['motion_ratio']=[float(-v[2]) for v in slopes];caster=[];kpi=[];scrub=[];trail=[];centre=[];coil=[]
    for k in range(4):
        r=rows[k];caster.append(math.degrees(math.atan(-r[7])-x[1]));kpi.append(math.degrees(math.atan(-r[6]*C[k].side)));scrub.append(float((r[3]-r[8])*C[k].side));trail.append(float(r[9]-r[4]))
        # Roll centre: the contact point moves at right angles to its line to the instant centre.
        centre.append(float(slopes[k][3]*C[k].side*abs(rows[k][3])))
        y=C[k].at(q[k])[2];coil.append((fitted_coil(k,y-5e-4)-fitted_coil(k,y+5e-4))/1e-3)
    wheel=[coil[k]*out['motion_ratio'][k]**2 for k in range(4)]
    out.update(caster=caster,kingpin=kpi,scrub=scrub,trail=trail,roll_centre=[(centre[0]+centre[1])/2,(centre[2]+centre[3])/2],wheel_rate=[float(w) for w in wheel],
               spring_load=[float(fitted_coil(k,rows[k][2])) for k in range(4)])
    F=forces(q);out['frequency']=[math.sqrt(wheel[k]/max(1.,F[k]/G))/math.tau for k in range(4)]
    half=[(rows[2*a][3]-rows[2*a+1][3])/2 for a in (0,1)];stiff=[]
    for a in (0,1):
        bar=2*s['arb_rate'][a]*out['motion_ratio'][2*a]**2 if linked[a] else 0.
        # Springs and bar share the load, in series with the tyres.
        w=[(wheel[k]+bar)*kt[k]/(wheel[k]+bar+kt[k]) for k in (2*a,2*a+1)]
        stiff.append(half[a]**2*(w[0]+w[1]))
    out['roll_stiffness']=[float(v*math.pi/180) for v in stiff];out['roll_share']=float(stiff[0]/max(1e-9,sum(stiff)))      # N m per degree
    out['track']=[2*float(h) for h in half];out['tyre_rate']=kt.tolist()
    return out
