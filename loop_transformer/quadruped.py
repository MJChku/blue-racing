"""One joint hierarchy for the continuous and categorical traits in inheritance.py.
No species name reaches this renderer.
"""
from math import cos, sin, pi, sqrt
from figure import Rig, joint
from implicit import mix

INK='30223b'
LIGHT='fff4d6'


def quadruped(field, x, floor, zoom, sign, t, phase, verb, a):
    r=Rig(field,x,floor,zoom,sign)
    base=a['coat']
    shade=mix(base,INK,.42)
    dark=mix(base,INK,.76)
    bright=mix(base,LIGHT,.39)
    bib=a['bib']
    leg=a['legs']
    L=86*a['length']
    H=50*a['bulk']
    stride=leg*.52
    moving=verb!='stand'
    hop=verb=='jump' or (moving and a['gait']=='hop')
    p=phase%1
    # Ballistic arc between two grounded poses, with 20% of the cycle in stance.
    u=max(0,(p-.2)/.8)
    lift=4*u*(1-u)*(98 if verb=='jump' else 43) if hop else 0
    bob=(3.7*cos(4*pi*p) if moving else 1.5*sin(3*t))-lift
    hip=-leg-25+bob
    head_x=L+24+.15*a['neck']
    head_y=hip-H*.47-a['neck']+3*sin(t*2.8)
    r.oval(0,1,L+55-lift*.32,10,INK,0,.22-lift*.0015)
    r.oval(0,1,L+13-lift*.18,5,INK,0,.19-lift*.0014)

    def limb(front,near):
        root=((1 if front else -1)*L*.70,hip+5)
        freq=0 if (front==near) else .5
        step=(phase+freq)%1
        z=(step-.5)*2
        if hop:
            dx=(-.15 if front else .22)*leg+(.16 if front else -.16)*lift
            dy=-lift
        elif moving:
            dx=stride*(1-4*step if step<.5 else -cos(pi*z)-.2*sin(2*pi*z))
            dy=-.35*leg*sin(pi*z) if step>.5 else 0.
        else:
            dx=(1 if front else -1)*(7 if near else -16)
            dy=0
        paw=root[0]+dx,-9+dy
        knee=joint(root,paw,(leg+29)*.525,-1 if front else 1)
        radius=11*a['bulk']
        limbcoat=base if near else shade
        if a['pattern']=='masked': limbcoat=INK
        r.line(root,knee,radius+6,limbcoat,radius)
        r.line(knee,paw,radius,limbcoat,radius*.67)
        r.oval(paw[0]+5,paw[1]+2,radius+4,7.6,dark if leg>=100 else bib if near else shade)
        if a['pattern']=='striped':
            for d in (.27,.52):
                lx=knee[0]+(paw[0]-knee[0])*d
                ly=knee[1]+(paw[1]-knee[1])*d
                r.line((lx-6,ly),(lx+6,ly+2),2.7,dark,1.)

    limb(False,False)
    limb(True,False)
    if a['tail']=='puff':
        r.oval(-L+1,hip-16,20,20,bib)
    else:
        last=(-L*.80,hip-14)
        brush=a['tail']=='brush'
        for n in range(1,15):
            v=n/14
            if a['tail']=='curl':
                pt=(-L-74*sin(v*2.4), hip-16-105*v+9*sin(6*v+3*t))
            elif brush:
                pt=(-L-118*v,hip-13+25*sin(4.1*v)-12*v*sin(4*t+3*v))
            else:
                pt=(-L-37*v-14*sin(2.6*t)*v,hip-18+v*leg)
            radius=9+18*sin(pi*v) if brush else (9 if a['tail']=='curl' else 6+7*v)
            paint=bib if brush and v>.75 else base if (brush or a['tail']=='curl') else dark
            r.line(last,pt,radius,paint,2 if v==1 and brush else radius)
            last=pt

    # Body, chest and neck overlap to retain a continuous silhouette throughout gait.
    r.oval(0,hip,L+12,H,base)
    r.oval(7,hip+H*.55,L*.85,H*.42,bib)
    r.line((L*.64,hip),(head_x-12,head_y+5),H*.75,base,29)
    r.line((L*.81,hip+10),(head_x+6,head_y+14),H*.51,bib,17)
    if a['mane']:
        r.line((L*.38,hip-H*.48),(head_x-20,head_y-12),13,dark,21)
    for i in range(5):
        px=(i-2)*L*.30
        py=hip-H*sqrt(max(.01,1-(px/(L+12))**2))
        if a['pattern']=='striped':
            r.line((px,py+8),(px+10,hip+4+9*cos(i*4)),8,dark,0)
        if a['pattern'] in ('freckles','spotted','patches'):
            k={'freckles':4,'spotted':7,'patches':15}[a['pattern']]
            r.oval(px,py+17+(i%2)*12,k,k*1.16,bib if k==4 else dark,i*17)
            if k<10: r.oval(px-9,hip+6,k*.74,k*.74,bib if k==4 else dark)
    if a['pattern']=='masked':
        r.oval(L*.48,hip,L*.29,.96*H,INK,-15)
    limb(False,True)
    limb(True,True)
    # Head, ears, markings, muzzle and eyelids.
    hx,hy=head_x,head_y
    def ear(side):
        xx=hx+side*23-6
        yy=hy-27
        s=a['ear_size']
        angle=side*20+sin(t*3+side)*6
        if a['ear']=='round':
            r.oval(xx,yy-5,17*s,17*s,INK if a['pattern']=='masked' else dark)
            r.oval(xx,yy-5,10*s,10*s,'d88276')
        elif a['ear']=='tall':
            r.oval(xx-12,yy-38,16,55,base,-18+angle*.52)
            r.oval(xx-12,yy-36,9,45,'ec9884',-18+angle*.52)
        elif a['ear']=='floppy':
            r.oval(xx-4,yy+21,18,32,shade,angle)
        else:
            r.line((xx,yy),(xx+side*16*s,yy-39*s),19*s**.5,base,2.4)
            r.line((xx,yy-4),(xx+side*12*s,yy-30*s),10,dark,0)
        if a['antlers']:
            r.line((xx,yy),(xx+25*side,yy-67),4,'713c30',1)
            r.line((xx+side*14,yy-39),(xx+side*39,yy-51),3,'713c30',1)
    ear(1)
    if a['mane'] and a['neck']<30:
        r.oval(hx-5,hy+4,64,67,dark)
    ear(-1)
    r.oval(hx,hy,46,42,base)
    r.oval(hx+7,hy+21,36,21,bib)
    nose=hx+32+a['snout']
    r.line((hx+19,hy+15),(nose-7,hy+10),18,bib,10)
    r.oval(nose,hy+7,8,6,INK,-12)
    if a['ear']=='floppy': r.oval(hx-37,hy-3,18,32,dark,12+sin(t*5)*7)
    if a['pattern'] in ('masked','patches'):
        r.oval(hx+8,hy-5,17,19,dark,21)
    if a['pattern']=='striped':
        for i in (-1,0,1): r.line((hx+12*i,hy-36),(hx+12*i+3,hy-23),4,dark,0)
    if (t+.65)%3.3<.14:
        r.line((hx+2,hy-4),(hx+15,hy-5),1.6,INK)
    else:
        r.oval(hx+9,hy-5,8,9,INK)
        r.oval(hx+12,hy-8,3,3,'ffffff')
    r.oval(hx-5,hy+10,8,4,'ee8673',0,.69)
    r.line((hx+17,hy+22),(hx+22,hy+25),1.3,INK)
    r.line((hx+22,hy+25),(hx+31,hy+21),1.3,INK,0)


def draw_animals(field,items,t,duration):
    packed=[it for it in items if it.get('animal')]
    for index,it in enumerate(packed):
        a=it['traits']
        sign=it['direction']
        verb=it['motion']
        n=len(packed)
        scale=min(1.52,2.3/n,1.04 if a['neck']>90 else 2.)*a['scale']
        x=1280*(index+1)/(n+1)
        floor=603+14*(index%2)
        if 'center' in it:
            scale*=it['scale']
            x=1280*it['center'][0]
            floor=720*it['center'][1]+scale*(a['legs']+a['neck']+110)*.5
        speed=1.6 if verb in ('run','jump') else .85
        amplitude=min(252./n,duration*speed*a['legs']*scale)
        distance=0 if verb=='stand' else (2*t/duration-1)*amplitude
        # Match stance speed to distance on screen, even when travel is limited.
        phase=(distance+amplitude)/(4*.52*a['legs']*scale)+.08+.18*index
        if verb=='jump' or a['gait']=='hop':
            phase=t*speed+.08+.18*index
        quadruped(field,x+sign*distance,floor,scale,sign,t,phase,verb,a)
