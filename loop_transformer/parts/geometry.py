"""Hard points in car space (+X left, +Y up, +Z forward, origin on the ground midway between the axles).

Car space equals the space of race/assets/car.glb minus MODEL_OFFSET. The main dimensions are those of a real car of this class:
tracks 1.70 m in front and 1.66 m behind, wheelbase 2.80 m, body 2.00 m wide over the rear arches, 4.60 m long and 1.13 m high.
The pick-up points are our own design.
"""
MODEL_OFFSET=(0.,.041,.0865)     # model position = car position + this
HALF_TRACK,AXLE=(.85,.83),1.40                      # front and rear wheel centres from the centre line; half the wheelbase
HALF_BODY,NOSE,TAIL,ROOF,FLOOR=1.00,2.255,-2.345,1.132,.058        # widest point of the body, its ends, its roof and its flat floor
# Left half of the body seen from above at the height of a guard rail, x and z from nose to tail (tools/body/positions.json).
OUTLINE=((0,2.255),(.35,2.19),(.629,2.10),(.816,2.00),(.918,1.90),(.985,1.70),(1.00,1.40),(.960,1.00),(.887,.20),(.927,-.50),(1.00,-1.55),(.953,-1.90),(.886,-2.10),(.806,-2.20),(0,-2.345))
WHEEL_Y=.343
# What opens turns about these: a point on the hinge, its axis, and how far it opens, rad. The door stands on two hinges in its front edge, the upper one further out, so its
# rear edge rises. The clamshell tips forward about two hinges on the front crash structure. race/car.js and tools/shop/moving.mjs read them from the catalogue.
HINGES={'door.l':((.885,.40,.86),(0,1,0),-1.22),'door.r':((-.885,.40,.86),(0,1,0),1.22),'front_clam':((0,.085,2.200),(1,0,0),.60)}
DRIVER=(.35,.42,.357)                              # mass centre of the driver, on the left of two seats (tools/body/positions.json)
LINK=('lower_front','lower_rear','upper_front','upper_rear','tie')
RODS=(.014,.014,.011,.011,.010)                     # outer radius of each link tube, m
WALL={'steel':.002,'titanium':.0025}                # its wall
LINK_NAMES=('Lower front link','Lower rear link','Upper front link','Upper rear link','Tie rod')
# Left side, per axle: (inner, outer) for each link. The right side is mirrored.
FRONT=[((.370,.180,1.560),(.770,.186,1.422)),((.370,.174,1.220),(.770,.186,1.392)),
       ((.420,.459,1.500),(.732,.500,1.383)),((.420,.445,1.200),(.732,.500,1.353)),
       ((.380,.197,1.525),(.785,.210,1.525))]
REAR=[((.330,.173,-1.130),(.750,.176,-1.375)),((.330,.159,-1.520),(.750,.176,-1.405)),
      ((.390,.4355,-1.170),(.715,.500,-1.390)),((.390,.4255,-1.500),(.715,.500,-1.420)),
      ((.355,.2153,-1.535),(.765,.240,-1.535))]
# Top, fraction along the lower arm, and how far the foot stands from the middle of the arm along the car. In front the spring passes behind the upper front link, behind it stands
# ahead of the drive shaft. The engine takes only the way from foot to top and the fraction: both ends moved together change nothing.
COIL=(((.490,.625,1.385),.75,-.015),((.440,.645,-1.335),.75,.060))
ARB_LINK=.535                                       # where the drop links of the anti-roll bars stand on the lower arms, from the centre line
def mirror(p,s):return [p[0]*s,p[1],p[2]]
def corner(k):
    """Inner points, outer points, wheel centre, coil top, coil bottom and coil fraction of corner k."""
    s=1 if k%2==0 else -1;ends=FRONT if k<2 else REAR
    inner=[mirror(a,s) for a,_ in ends];outer=[mirror(b,s) for _,b in ends]
    top,f,along=COIL[k//2];top=mirror(top,s)
    lo=[(inner[0][i]+inner[1][i])/2 for i in range(3)];hi=[(outer[0][i]+outer[1][i])/2 for i in range(3)]
    return inner,outer,[HALF_TRACK[k//2]*s,WHEEL_Y,AXLE if k<2 else -AXLE],top,[lo[i]+(hi[i]-lo[i])*f+along*(i==2) for i in range(3)],f
