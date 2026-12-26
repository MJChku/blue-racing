"""A reusable articulated human figure in local coordinates, measured from the feet."""
from math import pi, sin, cos, sqrt, hypot
from implicit import mix

INK='242034'
HAIR='371f32'
SKIN='d97d57'
SUN='ffbe86'
SHADE='9c4943'


class Rig:
    """Keep one body plan for different costumes, scales, locations and directions."""
    def __init__(self, field, x, y, scale, sign):
        self.field, self.x, self.y, self.s, self.sign = field, x, y, scale, sign

    def pt(self, point):
        return self.x+self.sign*self.s*point[0], self.y+self.s*point[1]

    def oval(self, x,y,w,h,c,a=0,opacity=1):
        self.field.oval(*self.pt((x,y)),self.s*w,self.s*h,c,a*self.sign,opacity)

    def line(self, a,b,w,c,tip=None):
        self.field.stroke(self.pt(a),self.pt(b),self.s*w,c,None if tip is None else self.s*tip)

    def strip(self, y, rows, c, end=None):
        self.field.vertical(*self.pt((0,y)),
            [(u*self.s,min(l*self.sign,r*self.sign)*self.s,max(l*self.sign,r*self.sign)*self.s)
             for u,l,r in rows],c,end=end)


def joint(a, b, length, side):
    dx,dy=b[0]-a[0],b[1]-a[1]
    d=hypot(dx,dy)
    bend=side*sqrt(max(0.,length**2-(.5*d)**2))/max(d,.01)
    return a[0]+dx*.5+dy*bend, a[1]+dy*.5-dx*bend


def travel(t, action, scale):
    if action not in ('walk', 'run'):
        return 0.
    hz,stride=(1.54,69) if action=='run' else (.88,55)
    return 4*stride*hz*t*scale


def footprints(field, x, foot, scale, sign, t, action):
    if action not in ('walk','run'):
        return
    hz,stride=(1.54,69) if action=='run' else (.88,55)
    phase=t*hz+.04
    for i in range(1,8):
        cycles=(phase*2)%1*.5+i*.5
        offset=(stride*(1-4*cycles)+9)*scale
        field.oval(x+sign*offset, foot+1, 14*scale, 3.2*scale,'914134',0,.24-.027*i)


def figure(field, x, foot, scale, sign, time, activity, dress, hair, hat, trousers=False, *, target=None, blend=0.):
    r=Rig(field,x,foot,scale,sign)
    target=target or activity
    def blend_point(fn):
        return tuple(u+(v-u)*blend for u,v in zip(fn(activity), fn(target)))
    def gait(action):
        return time*(1.54 if action=='run' else .88)+.04
    def sway(action):
        return 4*cos(4*pi*gait(action)) if action in ('walk','run') else 1.2*sin(2.5*time)
    bob=sway(activity)*(1-blend)+sway(target)*blend
    hip=-214+bob
    shoulder=hip-113
    crown=hip-210
    wind=sin(3*time)+.46*sin(5.2*time)
    cloth=mix(dress,INK,.35)
    lit=mix(dress,'fff1cd',.49)
    dark=mix(dress,INK,.64)
    shadow= '642d42'
    r.oval(-67,0,155,9,shadow,-2,.27)
    r.oval(-18,0,88,4,shadow,-2,.19)
    def leg(i):
        a=(-4+8*i, hip)
        def ankle(action):
            if action not in ('walk','run'):
                return -23+46*i,-14
            f=(gait(action)+i*.5)%1
            z=(f-.5)*2
            stride=69 if action=='run' else 55
            step=(1-4*f) if f<.5 else (-cos(pi*z)-.26*sin(2*pi*z))
            lift=(64 if action=='run' else 28)*sin(z*pi) if f>=.5 else 0
            return stride*step,-14-lift
        b=blend_point(ankle)
        k=joint(a,b,106,1)
        legcolor = SKIN if i else SHADE
        tone = cloth if i else dark
        r.line(a,k,22,tone if trousers else legcolor,13)
        r.line(k,b,14,tone if trousers else legcolor,7)
        calf=(k[0]*.74+b[0]*.26,k[1]*.74+b[1]*.26)
        r.line(calf,b,15 if not trousers else 13,tone if trousers else legcolor,7)
        if i and not trousers:
            r.line((calf[0]+12,calf[1]),(b[0]+5,b[1]+1),1.9,SUN,0)
        bx,by=b
        r.line((bx,by-1),(bx+4,by+8),7,legcolor,6)
        r.line((bx-3,by+8),(bx+23,by+11),6,legcolor,3)
        r.line((bx-6,by+12),(bx+25,by+12),2,INK,1.3)
        r.line((bx+4,by+2),(bx+15,by+10),2.6,INK)
    leg(0)
    leg(1)
    def arm(i):
        a=(3 if i else 12,shoulder+3)
        def elbow_hand(action):
            if action=='wave' and i:
                return 67,shoulder+14,89+17*sin(time*6),shoulder-48
            theta=(-(1 if i else -1)*.50*cos(2*pi*gait(action)) if action in ('walk','run') else -.13+.17*i)
            k=(a[0]+69*sin(theta-.16),a[1]+69*cos(theta-.16))
            bend=.85 if action=='run' else .32
            return *k,k[0]+65*sin(theta+bend),k[1]+65*cos(theta+bend)
        pose=blend_point(elbow_hand)
        k,hand=pose[:2],pose[2:]
        c=SKIN if i else SHADE
        r.line(a,k,12,c,8)
        r.line(k,hand,9,c,5)
        r.oval(*hand,6,12,c,-22)
        if i:
            r.line((k[0]+7,k[1]),(hand[0]+4,hand[1]),1.65,SUN,.4)
            r.line((hand[0]-6,hand[1]-5),(hand[0]+5,hand[1]-8),1.75,'ffce69')
    arm(0)
    # Hair is anchored at the crown. All free tips share the same wind signal.
    if not trousers:
        r.strip(crown,[(7,-11,9),(22,-28,15),(49,-34,12),(76,-45,10),
            (105,-70+6*wind,2),(115,-92+6*wind,-12),(124,-69+6*wind,-22),
            (130,-58+6*wind,-41),(139,-70+6*wind,-69+6*wind)],hair,mix(hair,'8c3245',.43))
        r.strip(crown,[(56,-35,-32),(79,-54,-39),(91,-84, -62),
             (92,-98,-64),(97,-83,-69),(99,-76,-75)],hair)
    # Neck and tailored bodice.
    r.strip(crown,[(53,-8,13),(78,-12,13),(93,-24,23),(108,-23,24)],SHADE,SKIN)
    r.strip(shoulder-4,[(0,-13,0),(4,-22,21),(20,-28,31),(35,-28,37),
              (48,-26,33),(73,-24,26),(91,-30,30),(121,-38,34)],dress,cloth)
    r.strip(shoulder,[(0,8,19),(27,18,34),(41,17,33),(70,3,26),(78,8,26)],lit,dress)
    if not trousers:
        b=hip-38
        drift=wind*7-12
        r.strip(b,[(0,-24,26),(30,-43,39),(76,-67,48),(118,-97+drift,61),
            (143,-131+drift,68),(156,-148+drift,71),(162,-120+drift,72),
            (176,-84+drift,65),(185,-51,36),(189,-5,14)],cloth,dress)
        r.strip(b,[(0,5,25),(67,-4,46),(142,-27,65),(181,-50,44),(185,-42,30)],
                dress,lit)
        r.strip(b,[(24,-24,-20),(71,-50,-39),(143,-98+drift,-66+drift),
                   (165,-117+drift,-79+drift)],cloth,dark)
        r.strip(b,[(40,-11,-9),(102,-37,-19),(172,-81,-48),(178,-64,-52)],dress,cloth)
        r.strip(b,[(48,12,14),(120,6,24),(179,0,31),(186,11,15)],lit,dress)
        r.strip(b,[(0,-27,27),(8,-31,30)],dark)
    arm(1)
    r.oval(1,shoulder+9,17,16,dress)
    # Face in profile, with eyelid, brow and earring.
    r.strip(crown,[(4,-5,10),(13,-21,23),(32,-24,32),(40,-20,31),(49,-15,37),
            (51,-14,31),(63,-1,28),(69,14,24),(70,19,21)],SUN,SKIN)
    r.oval(2,crown+32,31,32,hair)
    r.strip(crown,[(17,1,22),(27,9,31),(35,8,31),(40,5,31),(49,3,36),
            (52,2,29),(63,5,27),(69,14,23)],SUN,SKIN)
    r.oval(11,crown+48,7,5,'de705b',0,.6)
    r.line((18,crown+35),(26,crown+34),1.3,INK,.65)
    r.line((20,crown+40),(27,crown+39),1.2,INK,.4)
    if (time+1.5)%3.7 > .12:
        r.oval(24,crown+41,1.65,2.65,INK)
        r.oval(24.6,crown+40,0.6,0.7,SUN)
    r.line((24,crown+57),(30,crown+56),1.2,'903449',.65)
    r.oval(3,crown+45,5,7,SKIN)
    r.oval(3,crown+53,2.5,3.5,'ffdf78')
    r.strip(crown,[(0,-10,8),(5,-20,24),(15,-24,32),(26,-19,36),(30,-16,38),
             (31,-12,20),(43,-11,0),(62,-8,-5)],hair)
    r.line((-13,crown+15),(-25,crown+54),2,mix(hair,'e37951',.35),.2)
    if hat:
        r.oval(-3,crown+14,36,26,'dab06a',-8)
        r.oval(-3,crown+19,39,9,dark,-8)
        r.oval(-6,crown+23,71,9,'b57944',-8)
        r.oval(-6,crown+20,72,8,'f8ce79',-8)
        r.oval(23,crown+14,38,2,'ffe9a2',-8)
        r.line((-38,crown+18),(-68,crown+23+wind*4),4,dark,2)
        r.line((-68,crown+23+wind*4),(-90,crown+16+wind*7),2.5,dark,.3)
