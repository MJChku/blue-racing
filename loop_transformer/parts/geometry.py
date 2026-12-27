"""Hard points in car space (+X left, +Y up, +Z forward, origin on the ground midway between the axles).

Measured in race/assets/car.glb: wheel centres at x +-.98, y .384, z 1.487 and -1.314. Car space therefore equals model space
minus MODEL_OFFSET. The body needs a 1.96 m track and a 2.80 m wheelbase; the pick-up points are our own design.
"""
MODEL_OFFSET=(0.,.041,.0865)     # model position = car position + this
HALF_TRACK,AXLE=.98,1.40
WHEEL_Y=.343
LINK=('lower_front','lower_rear','upper_front','upper_rear','tie')
RODS=(.014,.014,.011,.011,.010)                     # outer radius of each link tube, m
WALL={'steel':.002,'titanium':.0025}                # its wall
LINK_NAMES=('Lower front link','Lower rear link','Upper front link','Upper rear link','Tie rod')
# Left side, per axle: (inner, outer) for each link. The right side is mirrored.
FRONT=[((.420,.180,1.560),(.900,.186,1.422)),((.420,.174,1.220),(.900,.186,1.392)),
       ((.470,.455,1.500),(.862,.500,1.383)),((.470,.441,1.200),(.862,.500,1.353)),
       ((.430,.1965,1.525),(.915,.210,1.525))]
REAR=[((.360,.172,-1.130),(.900,.176,-1.375)),((.360,.158,-1.520),(.900,.176,-1.405)),
      ((.420,.425,-1.170),(.865,.500,-1.390)),((.420,.415,-1.500),(.865,.500,-1.420)),
      ((.385,.2135,-1.535),(.915,.240,-1.535))]
COIL=(((.600,.625,1.400),.75),((.560,.645,-1.395),.75))   # top, and fraction along the lower arm
def mirror(p,s):return [p[0]*s,p[1],p[2]]
def corner(k):
    """Inner points, outer points, wheel centre, coil top, coil bottom and coil fraction of corner k."""
    s=1 if k%2==0 else -1;ends=FRONT if k<2 else REAR
    inner=[mirror(a,s) for a,_ in ends];outer=[mirror(b,s) for _,b in ends]
    top,f=COIL[k//2];top=mirror(top,s)
    lo=[(inner[0][i]+inner[1][i])/2 for i in range(3)];hi=[(outer[0][i]+outer[1][i])/2 for i in range(3)]
    return inner,outer,[HALF_TRACK*s,WHEEL_Y,AXLE if k<2 else -AXLE],top,[lo[i]+(hi[i]-lo[i])*f for i in range(3)],f
