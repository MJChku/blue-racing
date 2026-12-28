"""Where parts and screws sit on the new body: python3 tools/body/positions.py

Reads the shape in through.py and writes
  loop_transformer/parts/skin.py   places and outlines on the skin, used by the catalogue (parts/chassis.py, power.py)
  tools/body/positions.json        the same for the physics: every part that moved with its place, mass centre and screws, the outline of the
                                   hull, wing, splitter, roof, seats, and which tyre and spacer needs the wide arches
Run it again after a change of shape. Car space: x left, y up, z forward, metres.
"""
import json,sys,pathlib,pprint
import numpy as np
from surface import *
import through as t,panels as p
from panels import march,side_x,top_y
O=np.ones_like;r=lambda a,n=4:[round(float(v),n)+0. for v in a]
def on(P,d,f=t.body):q,n,ok=march([P],d,f,.9);assert ok[0],(P,d);return r([*q[0],*n[0]])
top=lambda x,z,f=t.body:on((x,1.2,z),(0,-1,0),f)
side=lambda y,z,f=t.body:on((1.12,y,z),(-1,0,0),f)
nose=lambda x,y:on((x,y,2.45),(0,0,-1))
back=lambda x,y:on((x,y,-2.55),(0,0,1))
def inset(region,d,x=None,z=None,span=(0,.9)):
    """The place on the roof side of the skin where a panel's region is d metres deep, along x at a fixed z or along z at a fixed x."""
    if z is not None:u=np.linspace(span[1],span[0],1200);X,Z=u,z+0*u
    else:u=np.linspace(span[1],span[0],1200);X,Z=x+0*u,u
    Y=np.nan_to_num(top_y(X,Z),nan=.5);v=region(X,Y,Z);k=np.argmax(v>=d);assert v[k]>=d,(x,z);return top(X[k],Z[k])
def sill(region,d,z):
    """The same on the flank, d metres above the lower edge of a side window at z."""
    Y=np.linspace(.70,.90,400);X=np.nan_to_num(side_x(Y,z+0*Y),nan=.5);v=region(X,Y,z+0*Y);k=np.argmax(v>=d);assert v[k]>=d,z;return side(Y[k],z)
SPOTS=dict(
  front_clam=[side(.62,.918),side(.42,.944),side(.235,.968),top(.42,1.450),top(.50,1.93)],
  rear_clam=[top(.73,-.655),top(.60,-1.08),side(.300,-1.845),back(.80,.633),top(.62,-2.02),side(.52,-1.845)],
  roof=[top(.40,z) for z in (.16,-.08,-.35)],
  windscreen=[inset(p.windscreen,.018,z=.42),inset(p.windscreen,.018,z=.90),inset(p.windscreen,.020,x=.22,span=(1.2,1.62))],
  rear_window=[inset(p.back,.016,z=-.62),inset(p.back,.016,z=-1.45)],
  window=[sill(p.window,.011,z) for z in (-.32,.08,.48)],
  mirror=[top(x,.688,t.stalk) for x in (.815,.850,.885)],
  vents=[top(.128,1.660),top(.490,1.425)],
  fin=[top(.018,-.86),top(.018,-1.62)],
)
def lights():
    out=[]
    for x in (.18,.54):y=t.LIGHT(x)-.017;q=back(x,.80);out.append(r([x,y,march([[x,.70,-2.5]],(0,0,1),t.lower,.9)[0][0][2]+.075,0,0,-1]))
    return out
SPOTS['rear_lights']=lights()
def arch(w):
    """Under the edge of a wheel opening, heads towards the wheel."""
    out=[]
    for a in np.radians((14,52,90,128,166)):
        q=t.ARCH
        for _ in range(8):y,z=t.RW+q*np.sin(a),w+q*np.cos(a);q=float(t.opening(w)(1.,y,z)+np.hypot(z-w,y-t.RW))
        x=float(side_x(t.RW+(q+.004)*np.sin(a),w+(q+.004)*np.cos(a)));q-=.0032;out.append(r([x-.016,t.RW+q*np.sin(a),w+q*np.cos(a),0,-np.sin(a),-np.cos(a)]))
    return out
SPOTS['arch_f'],SPOTS['arch_r']=arch(t.AXLE),arch(-t.AXLE)
z=np.linspace(-1.02,1.02,8);SPOTS['skirt']=[r([t.SILL(q)+.002,.076,q,1,0,0]) for q in np.linspace(-.92,.92,6)]
OUTLINES={}
def centred(P):P=np.array(P,float);lo,hi=P.min(0),P.max(0);c=(lo+hi)/2;return r(c),[r(q) for q in P-c],r(hi-lo)
x=np.linspace(0,.90,13);edge=np.stack([x,t.lip_edge(x)],1);half=[*edge,(.90,1.74)];OUTLINES['splitter']=centred([*half,*[(-a,b) for a,b in half[::-1]][:-1]])
z=np.linspace(-1.02,1.02,15);s=t.SILL(z);OUTLINES['skirt']=centred([*zip(s+.001,z),*zip(s[::-1]-.011,z[::-1])])
for n,y,zc in (('canard_lower',.300,1.945),('canard_upper',.420,1.885)):
    z=np.linspace(zc-.10,zc+.10,9);s=side_x(y+0*z,z);u=np.linspace(0,1,9);OUTLINES[n]=centred([*zip(s-.003,z),*zip((s+.048*np.sin(np.pi*np.minimum(1,(1-u)*.78+.0))**.7)[::-1],z[::-1])]);SPOTS[n]=[r([float(side_x(y,q))+.001,y+.012,q,1,0,0]) for q in (zc-.06,zc,zc+.06)]
n=t._K;d=np.gradient(n,axis=0);d/=np.linalg.norm(d,axis=1)[:,None];w=np.stack([-d[:,1],d[:,0]],1)*t._KW[:,None];k=slice(0,40,3);foot=[(-1.745,.640),(-1.855,.640)];OUTLINES['wing_post']=centred([foot[0],*(n+w)[k][::1],*(n-w)[k][::-1],foot[1]]) if (n+w)[0,0]>(n-w)[0,0] else centred([foot[0],*(n-w)[k],*(n+w)[k][::-1],foot[1]])
z=np.linspace(-1.60,-2.200,9);OUTLINES['diffuser']=[r(q) for q in zip(t.RAMP(z),z)]
ROOF=float(top_y(0.,-.08));HULL=dict(length=[t.NOSE,t.TAIL],width=2*float(np.nanmax(side_x(*np.meshgrid(np.linspace(.3,.7,40),np.linspace(-1.9,1.9,200))))),roof=ROOF)
if __name__=='__main__':
    root=pathlib.Path(__file__).resolve().parents[2];say=lambda d:pprint.pformat(d,width=230,compact=True,sort_dicts=False)
    (root/'loop_transformer/parts/skin.py').write_text(f'''"""Written by tools/body/positions.py from the shape of the body. Do not edit.

SPOTS: places on the left half of the skin with the direction out of it, [x,y,z,ax,ay,az]. OUTLINES: (centre, corners about it, size).
"""
SPOTS={say(SPOTS)}
OUTLINES={say(OUTLINES)}
''')
    print('skin.py written',{k:len(v) for k,v in SPOTS.items()});print(HULL)
    sys.path.insert(0,str(root/'loop_transformer'));from parts import BOOK as B,shells
    out=root/'tools/body/positions.json';known=json.loads(out.read_text())['parts']          # the parts that the body places
    vec=lambda a:[round(float(x),4) for x in a];parts={}
    for i in known:
        q=B.parts[i];size,c=B.box[i];parts[i]=dict(pos=vec(q['pos']),com=vec(c),size=vec(size),screws={n:vec(B.screws[n]['pos'])+vec(B.screws[n]['axis']) for n in q['fasteners']})
    tyres=[]
    for axle,c,h,usual in (('front','fl',t.WHEEL['f'][0],shells.STANDARD_TYRE['f']),('rear','rl',t.WHEEL['r'][0],shells.STANDARD_TYRE['r'])):
        limit=shells.LIMIT[axle];wide=shells.ARCH[axle]['wide']
        for w in sorted({usual,*(v['data']['tyre'] for v in B.parts['rim.'+c]['variants'] if v['data'].get('tyre'))}):
            room=limit-h-w/2;tyres.append(dict(axle=axle,tyre=w,standard_arch=bool(room>=0),most_spacer_standard_mm=max(0,int(room*1000+1e-6)),most_spacer_wide_mm=max(0,int((room+wide)*1000+1e-6))))
    z=np.linspace(-2.3,2.2,46);Y=np.linspace(.14,.84,71);half=[float(np.nanmax(np.nan_to_num(side_x(Y,0*Y+q)))) for q in z];roof=[float(np.nan_to_num(top_y(np.zeros(1),np.full(1,q)))[0]) for q in z]
    w=t.WING;import cabin
    hip=lambda q:dict(hip=vec(q[0]),lean_deg=round(float(np.degrees(q[1])),1));d0=hip(cabin.DRIVER)
    # The driver sits as before, so his mass centre keeps its place against the hip: .206 above it and .057 in front.
    d0.update(mass_centre=vec([d0['hip'][0],d0['hip'][1]+.206,d0['hip'][2]+.057]))
    seat=dict(driver=d0,passenger=hip(cabin.PASSENGER),steering_wheel=vec(B.parts['steering_wheel']['pos']),note='Two seats side by side, the driver on the left. The hip is the joint, not the cushion. The physics has mass_centre as DRIVER in parts/geometry.py; the passenger seat is empty in a race.')
    d=dict(about='Written by tools/body/positions.py. Car space: x left, y up, z forward, metres, origin on the ground midway between the axles. Screws: x,y,z of the head, then the direction out of it.',
      hull=dict(nose=t.NOSE,tail=t.TAIL,half_width=round(HULL['width']/2,3),roof=round(ROOF,3),floor=.058,ground_line_note='the painted skin ends at y .10 in front, .23 over the engine and .44 at the tail; the flat floor closes it at y .058',
        outline=dict(z=vec(z),half_width=[round(x,3) for x in half],top_middle=[round(x,3) for x in roof])),
      splitter=dict(y=t.LIP,half_width=.90,edge=[vec(q) for q in np.stack([x,t.lip_edge(x)],1)],rear_z=1.74,long_adds=.045,short_takes=.022),
      wing=dict(y=w['y'],z=w['z'],span=w['span'],chord=w['chord'],angle_deg=round(np.degrees(.16),1),mounts=dict(x=.42,y=.98,z=[-2.162,-2.105],feet=[.42,.67,-1.805])),
      seats=seat,arches=dict(rule='A tyre whose outer face stands further than `limit` from the middle of the car needs the wide arch: track/2 + spacer + width/2 <= limit, plus `wide` with it. This is the rule in assembly.py; checked on the new shape at full lock with 30 mm of bump, at 12 degrees with full bump, and at full bump behind.',
        limit=shells.LIMIT,wide={k:v['wide'] for k,v in shells.ARCH.items()},tyres=tyres),parts=parts)
    out.write_text(json.dumps(d,indent=1).replace('\n    ','').replace('\n     ',''))
