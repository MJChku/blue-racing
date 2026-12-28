"""Builds the car of the game: python3 tools/body/game.py raw.glb [cell in mm]; then node tools/body/pack.mjs makes race/assets/car.glb and car-far.glb.

One node per part and set of versions. extras.part is the part of the catalogue, extras.only the versions of the part that show the node;
without it every version does. Model space is car space + SHIFT.
"""
import sys,time,os
import numpy as np
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../loop_transformer'))
from parts.chassis import HATCH
from surface import *
from pieces import plate,bar,lathe,tube,along,smooth,foil,loft,turn
import through as t,panels as p,cabin,glb
from panels import march,side_x,top_y,cut_out,edge,inner,shift,true,panel
from cabin import box,any_,smoothed
O=np.ones_like;SHIFT=(0,.041,.0865)
rgb=lambda h:[((int(h[i:i+2],16)/255+.055)/1.055)**2.4 for i in (0,2,4)]+[1]
def stuff(c,metal=0.,rough=.6,**k):return dict(pbrMetallicRoughness=dict(baseColorFactor=rgb(c),metallicFactor=metal,roughnessFactor=rough),**k)
# The game puts its own paint, glass, lamps and trim on some of these by name, see car.js.
STUFF={'Paint 1':stuff('1f5fe0',.5,.3),'Paint 2':stuff('101215',0,.45),'Paint 3':stuff('0c0d0f',0,.3),'Glass':stuff('0a0e12',0,.02),'Frit':stuff('050607',0,.12),'Cover':stuff('dfe8ee',0,.02),
  'Lamp':stuff('ffffff'),'Brakelight':stuff('ff1408'),'Signal':stuff('701008',0,.25),'Bezel':stuff('08090a',.2,.35),'Lens':stuff('d5dde2',.9,.08),'Pipe':stuff('8d8984',1,.28),'Hardware':stuff('a4a9ae',1,.32),
  'Duct':stuff('060708',0,.85),'Liner':stuff('0b0c0d',0,.95),'Grille':stuff('0a0b0c',.4,.5,doubleSided=True),'Core':stuff('3a3d40',.7,.55),'Interior 1':stuff('101113',0,.7),'Interior 2':stuff('17181b',0,.9),'Interior 3':stuff('2b2d31',0,.94),
  'Cage':stuff('3c4147',.3,.42),'Belt':stuff('8d1016',0,.62),'Floormat':stuff('0c0d0e',0,1),'Dashboard':stuff('020304',0,.2),'Alloy':stuff('8f949a',.9,.42),'Badge':stuff('c9ced3',1,.18),'Button':stuff('c9d0d6',0,.4),'Mirror':stuff('c8d2da',1,.03),
  'Tire':stuff('0c0c0d',0,.85),'Lining':stuff('4a4d54',0,.97,doubleSided=True)}
f=t.body;LO,HI=(0,.03,-2.42),(1.05,1.20,2.40)
AXLES=dict(f=t.AXLE,r=-t.AXLE)
def loop(w,n=64):
    """The edge of a wheel opening: angles from the front round over the top, radius, and the x of the skin there."""
    a=np.linspace(np.radians(-34 if w>0 else -14),np.radians(214 if w>0 else 212),721);r=np.full(a.shape,t.ARCH)
    for _ in range(8):y,z=t.RW+r*np.sin(a),w+r*np.cos(a);r=t.opening(w)(1.,y,z)+np.hypot(z-w,y-t.RW)
    y,z=t.RW+r*np.sin(a),w+r*np.cos(a);k=y>t.FLOOR(z)+.010;a,r=a[k],r[k];q=np.linspace(a[0],a[-1],n);r=np.interp(q,a,r);y,z=t.RW+(r+.004)*np.sin(q),w+(r+.004)*np.cos(q);return q,r,side_x(y,z)
def ring(w,a,r,x):return np.stack([np.broadcast_to(x,r.shape),t.RW+r*np.sin(a),w+r*np.cos(a)],-1)
def arch_lip(w):
    a,r,x=loop(w);s=[(.0012,.0085),(.0030,.0065),(.0030,-.0010),(.0010,-.0032),(-.026,-.0032),(-.026,-.0010),(-.003,-.0008),(-.0035,.0085)];return loft(np.stack([ring(w,a,r+dr,x+dx) for dx,dr in s],1),angle=30)
def arch_wide(w,W):
    a,r,x0=loop(w,72);band=.115;m=9;q=np.linspace(0,1,24)*band;X=np.stack([side_x(t.RW+(r+d+.004)*np.sin(a),w+(r+d+.004)*np.cos(a)) for d in q],1);X=np.where(np.isnan(X),0,X)
    ok=X>x0[:,None]-.040;reach=np.where(ok.all(1),band,q[np.argmin(ok,1)]);reach=np.minimum(reach,np.convolve(np.pad(reach,3,'edge'),np.ones(7)/7,'valid')+.004)
    for _ in range(6):reach=np.convolve(np.pad(reach,1,'edge'),[.25,.5,.25],'valid')
    k=(a-a[0])/(a[-1]-a[0]);fade=.10+.90*ease(0,.24,k)*ease(1,.76,k);rows=[]
    for j in range(m+1):
        u=j/m;d=reach*(1-u);x=side_x(t.RW+(r+d+.004)*np.sin(a),w+(r+d+.004)*np.cos(a));rows.append(ring(w,a,r+d-.004*u,x+W*fade*ease(0,1.15,u)/ease(0,1.15,1.)*1.-(.003 if j==0 else -.001)))
    outer=loft(np.stack(rows,1),closed=False,angle=70);xe=rows[-1][:,0];ret=loft(np.stack([ring(w,a,r-.004,xe),ring(w,a,r-.0025,xe-.006),ring(w,a,r-.0025,x0-.030)],1),closed=False,angle=40)
    fix=lambda m,c:m if np.einsum('ij,ij->i',m.N,m.P-c).mean()>0 else m.turned();return fix(outer,np.array([.6,t.RW,w])),Mesh(ret.P,ret.N,ret.F) if np.einsum('ij,ij->i',ret.N,np.array([0,t.RW,w])-ret.P*[0,1,1]).mean()>0 else ret.turned()
def liner(w):
    g=t.room(w);m=skin(g,(.45,.05,w-.45),(1.05,.86,w+.45),.018,False).turned();return split(m,lambda x,y,z:np.minimum.reduce([t.side(y,z,False)-.016-x,y-.150,x-.60]))[0]
def grille(region,d,e=.004):
    """A net that stands d behind an opening."""
    m=split(refine(near(region),region,.008,.01,f),lambda x,y,z:region(x,y,z)+e,f)[0];return shift(m,d)
def near(region):
    v=region(*S.P.T);k=(v[S.F]>-.04).any(1);return Mesh(S.P,S.N,S.F[k]).tidy()
def walls(cut,cell=.008,start=.010,grow=.0015,lo=LO,hi=HI):
    """What one sees inside a hollow, from `start` behind the skin."""
    c=lambda x,y,z:cut(x,y,z)+grow;w=skin(lambda x,y,z:np.minimum(c(x,y,z),f(x,y,z)),lo,hi,cell);return split(w,lambda x,y,z:f(x,y,z)-start)[0].turned()
def on_top(m,x,z,d=0.):
    """Puts a mesh made about the y axis onto the skin."""
    q,n,_=march([[x,1.2,z]],(0,-1,0),reach=.9);return put(m,q[0]+n[0]*d,n[0])
def put(m,q,n):
    y=n;z=np.array([0,0,1.])-y*y[2];z/=np.linalg.norm(z);M=np.stack([np.cross(y,z),y,z],1);return Mesh(m.P@M.T+q,m.N@M.T,m.F)
def strip(points,n,h,w):
    """A flat bar on edge points."""
    return plate(points-w,points+w,h,n)
def slat(z,half,rise,back,thick=.003,d=.004,k=21):
    """One louvre over the rear screen: it lies on the glass at its front edge and stands off at the rear."""
    x=np.linspace(-half,half,k);a=np.stack([x,top_y(x,z)+d,z*O(x)],1);b=np.stack([x,top_y(x,z-back)+d+rise,(z-back)*O(x)],1);return plate(a,b,thick,(0,1,.2),3)
def louvres():
    """Slats over the front wheels, on a dark opening."""
    bed=[];out=[];x=np.linspace(.715,.880,12);Z=np.linspace(1.255,1.560,18);G=np.stack([np.stack([x,top_y(x,z)+.0015,z*O(x)],1) for z in Z]);bed.append(up(loft(G,closed=False,angle=70)))
    for i in range(5):
        z=1.268+i*.056;r=[np.stack([x,top_y(x,z+q)+h,(z+q)*O(x)],1) for q,h in ((.048,.0015),(.036,.0075),(.020,.0125),(.0,.0150))];out.append(up(loft(np.stack(r),closed=False,angle=70)))
        u=[np.stack([x,top_y(x,z+q)+h,(z+q)*O(x)],1) for q,h in ((.0,.0150),(.0005,.0115),(.020,.0090),(.036,.0040))];m=loft(np.stack(u),closed=False,angle=40);bed.append(m if m.N[:,1].mean()<0 else m.turned())
        for e in (0,-1):s=np.stack([[v[e] for v in r],[(v[e][0],top_y(v[e][0],v[e][2])+.001,v[e][2]) for v in r]]);m=loft(s,closed=False,angle=40);out.append(m if (m.N[:,0].mean()>0)==(e==-1) else m.turned())
    return join(bed),join(out)
up=lambda m:m if m.N[:,1].mean()>0 else m.turned()
def scoop():
    n=30
    def arc(z,w,h,sink):a=np.linspace(0,np.pi,n+1);c,s=np.cos(a),np.sin(a);x=w*np.sign(c)*np.abs(c)**.55;return np.stack([x,top_y(x,np.clip(z,-.44,.24))-sink+h*np.abs(s)**.62,z*O(x)],1)
    u=np.linspace(0,1,17);q=.150-.60*u;shell=up(loft(np.stack([arc(z,.10+.105*(1-k*k),.004+.080*(1-ease(.18,1,k)),.004) for z,k in zip(q,u)]),closed=False,angle=60))
    lip=up(loft(np.stack([arc(.150,.205,.084,.004),arc(.155,.200,.080,.004),arc(.146,.192,.072,.004)]),closed=False,angle=60));duct=loft(np.stack([arc(.146,.192,.072,.004),arc(-.02,.150,.040,.004),arc(-.03,.010,.002,.004)]),closed=False,angle=30);duct=duct if duct.N[:,1].mean()<0 else duct.turned();return join([shell,lip]),duct
def fin(tall):
    a,b=(-.44,-1.78) if tall else (-.80,-1.72);n=34;u=np.linspace(0,1,n);z=a+(b-a)*u;y=top_y(0*z,z);top=y[0]+.010
    h=np.maximum(.010,top+.150*ease(-.06,.62,u)-.02*u-.012*ease(.9,1,u)-y) if tall else np.maximum(.008,.012+.115*ease(-.05,.7,u)-.012*ease(.9,1,u));w=.0065*np.minimum(1,.25+6*u*(1-u));lean=-(.030 if tall else .015)*u;R=[]
    half=lambda s:[(s*.026+0*u,y-.004,z),(s*.026+0*u,y+.0015,z),(s*.012+0*u,y+.004,z),(s*w,y+np.minimum(.020,h*.5),z),(s*w,y+h*.6,z+lean*.5),(s*w*.8,y+h*.94,z+lean),(s*w*.35,y+h*.99,z+lean)]
    s=half(1)+[(0*u,y+h,z+lean)]+half(-1)[::-1];return loft(np.stack([np.stack(q,1) for q in s],1),angle=50)
def mirrors():
    m=skin(t.mirror,(.84,.80,.58),(1.10,.94,.80),.0045,False);face=lambda x,y,z:np.minimum(t.MIRROR[2]-.0525-z,1.)
    glass,body=split(m,face);glass=shift(glass,.0);rim_=np.array(t.MIRROR);inside,ringed=split(glass,lambda x,y,z:.93-(np.abs((x-rim_[0])/.090)**3.2+np.abs((y-rim_[1]-.012*(x-.975)/.09)/.036)**2.4)**(1/2.8));low,hi=split(body,lambda x,y,z:rim_[1]-.012-y+.10*(x-.98))
    arm=skin(t.stalk,(.70,.70,.56),(1.0,.92,.80),.0045,False);return dict(glass=inside,bezel=ringed,cap=hi,low=join([low,arm]))
def camera():
    c=(1.010,.850,.68);pod=skin(lambda x,y,z:(1-np.sqrt(((x-c[0])/.024)**2+((y-c[1])/.021)**2+((z-c[2])/.070)**2+1e-9))*.021,(.97,.81,.58),(1.05,.89,.78),.004,False);x=np.linspace(.80,1.0,8);arm=plate(np.stack([x,.765+.42*(x-.80),.70+0*x],1),np.stack([x,.765+.42*(x-.80),.66+0*x],1),.008,(-.42,1,0),3,.003)
    lens=along(lathe([(.003,0),(.0,.012),(.0,.015),(-.01,.017)],24),(0,0,-1)).moved((c[0],c[1],c[2]-.066));return pod,join([arm,lens])
def wipers():
    out=[]
    for ax,az,a in ARMS:
        r=np.linspace(.0,.52,30);x,z=ax-r*np.cos(a),az-r*np.sin(a);y=top_y(x,z);out.append(plate(np.stack([x[4:],y[4:]+.002,z[4:]],1),np.stack([x[4:],y[4:]+.012,z[4:]],1),.004,(0,0,1)));q=np.stack([x,y+.016,z+.012*(1-r/.52)],1)[:20];out.append(tube(q,.005,.004));out.append(along(lathe([(.02,0),(.02,.011),(.012,.014),(-.01,.014)],20),(0,1,.3)).moved((ax,y[0],az+.012)))
    return join(out)
ARMS=[(.40,1.292,.13),(.08,1.409,.34)]      # pivots of the wipers, through the foot of the screen so that the bonnet opens, and how they park, car space; race/rain.js has them in model space
def tail():
    """The line of light in its slot, two reflectors, the pipes."""
    d=t.lamps();return d
def wheel(k):
    x,w=t.WHEEL[k];h=w/2;R=t.RIM;return lathe([(h*.90,.05),(h*.90,R),(h,R+.029),(h*.955,.338),(h*.7,t.RW),(-h*.88,.342),(-h,R+.03),(-h*.9,R),(-h*.9,.05)],32),(x,t.RW,AXLES[k])
def build(cell):
    global S
    T=time.time();say=lambda *a:print(round(time.time()-T),*a,flush=True);out=[];add=lambda part,mat,m,only=None,both=True:out.append((part,mat,m.both_sides() if both and m is not None and len(m.F) else m,tuple(only) if only else None))
    S=skin(f,LO,HI,cell);lipline=lambda x,y,z:np.where((y>.70)&(z<-2.1),t.aft(x,y,z),1.);S=refine(S,lipline,.0045,.022,f);say('skin',len(S.F))
    def side(part,mat,m,only=None):          # one mesh for the left part, its mirror image for the right one
        if m is None or not len(m.F):return
        out.append((part,mat,m,only));out.append((part.replace('.l','.r'),mat,m.mirrored(),only))
    def cutter(i):
        part,region,mat,back,frit=p.SKINS[i];return panel(S,region,f,frit,.005 if part=='door.l' else .005 if mat=='Glass' else .008 if part=='front_clam' else p.FLANGE)
    for (part,_,mat,back,frit),d in zip(p.SKINS,share(cutter,range(len(p.SKINS)))):
        give=side if part.endswith('.l') else add;edge_='Frit' if mat=='Glass' else mat;skin_=join([d['outer'],d['roll'],d['flange']] if mat!='Glass' else [d['outer']])
        give(part,mat,skin_)
        if mat=='Glass':give(part,'Frit',join([d['band'],d['roll'],d['flange']]))
        if back and part!='door.l':whole=d['outer'];give(part,back+'|in',join([inner(whole),d['back']]))
    say('panels')
    # ---------- openings: walls, nets and radiators ----------
    reg={k:true(v) for k,v in p.HOLES.items() if k!='arches'}
    jobs=dict(mouth=lambda:split(walls(t.mouth,lo=(0,.08,1.88),hi=(.62,.30,2.30)),lambda x,y,z:z-2.180)[0],corner=lambda:walls(t.corner_duct,lo=(.5,.08,1.78),hi=(1.,.34,2.25)),duct=lambda:walls(t.duct,lo=(.6,.15,-1.05),hi=(1.05,.75,-.4)),void=lambda:walls(t.rear_void,.011,lo=(0,.02,-2.36),hi=(.95,.72,-1.88)),
      recess=lambda:walls(t.recess,.006,lo=(0,.62,-2.38),hi=(1.0,.80,-1.95)),gill=lambda:walls(t.gill,.005,lo=(.64,.44,-2.36),hi=(.92,.62,-1.95)),ggill=lambda:grille(reg['gill'],.022),foot=lambda:skin(t.foot,(.55,.15,-2.35),(1.0,.46,-1.75),.0055,False),lamp=lambda:walls(t.channel,.006,lo=(.55,.34,1.55),hi=(.90,.75,2.30)),outlet=lambda:walls(t.outlet,.006,start=.008,lo=(0,.50,1.45),hi=(.55,.76,1.75)),
      gmouth=lambda:grille(reg['mouth'],.012),gcorner=lambda:grille(reg['corner'],.026),gduct=lambda:grille(reg['duct'],.020),cover=lambda:cut_out(S,lambda x,y,z:reg['lamp'](x,y,z)+.0008,f),red=lambda:shift(cut_out(S,lambda x,y,z:reg['recess'](x,y,z)+.0008,f),.0015),
      shut=lambda:panel(S,lambda x,y,z:np.where(y>.45,reg['outlet'](x,y,z),-1.),f),liner_f=lambda:liner(t.AXLE),liner_r=lambda:liner(-t.AXLE),lip_f=lambda:arch_lip(t.AXLE),lip_r=lambda:arch_lip(-t.AXLE),wide_f=lambda:arch_wide(t.AXLE,.045),wide_r=lambda:arch_wide(-t.AXLE,.050),
      under=lambda:under(cell),mirror=mirrors,camera=camera,scoop=scoop,louvre=louvres,fin=lambda:(fin(False),fin(True)),wiper=wipers,blade=lambda:skin(t.lamp_blade,(.58,.37,1.70),(.88,.72,2.30),.0045,False),light=t.lamps,box=lambda:skin(t.blade,(0,.20,-2.26),(.80,.62,-1.9),.0055),cabin=cabin.nodes,wheels=cabin.column)
    names=list(jobs);g=dict(zip(names,share(lambda i:jobs[names[i]](),range(len(names)))));say('pieces')
    add('front_clam','Duct',g['mouth']);side('front_clam#.l','Duct',g['corner']);add('front_clam','Grille',g['gmouth']);side('front_clam#.l','Grille',g['gcorner']);open_=lambda x,y,z:np.minimum.reduce([y-.545,z+.985,-.690-z,t.side(y,z,False)-.045-x]);net,solid=split(g['duct'],open_);side('rear_clam#.l','Duct',solid);side('rear_clam#.l','Grille',net)       # its roof lets the air on to the radiator behind it
    side('rear_clam#.l','Grille',g['gduct']);add('rear_clam','Duct',g['void']);net_,frame=cabin.outlet();add('rear_clam','Grille',net_);add('rear_clam','Interior 1',frame)
    core=lambda x0,x1,y0,y1,z:plate(np.array([[x0,y0,z],[x1,y0,z]]),np.array([[x0,y1,z],[x1,y1,z]]),.012,(0,0,1));add('#dummy','Core',core(-.44,.44,.125,.215,2.085),both=False);add('#dummy','Core',core(.62,.84,.13,.27,1.90))
    side('headlight.l','Bezel',g['lamp']);side('headlight.l','Paint 3',g['blade']);side('headlight.l','Cover',g['cover']);side('headlight.l','Lamp',g['light']['lamp']);side('headlight.l','Lens',g['light']['chrome'])
    add('rear_lights','Bezel',g['recess']);add('rear_lights','Lens',g['light']['gloss']);side('rear_clam#.l','Duct',g['gill']);side('rear_clam#.l','Grille',g['ggill']);side('rear_clam#.l','Paint 3',g['foot']);add('rear_lights','Brakelight',g['light']['tail']);add('rear_lights','Cover',g['red'])
    add('vents','Duct',g['outlet'],['open']);d=g['shut'];add('vents','Paint 1',join([d['outer'],d['roll'],d['flange']]),['closed'])
    x=np.linspace(.150,.460,16);zz=1.640-.95*(x-.10)**2-.025;a=np.stack([x,top_y(x,zz)-.004,zz-.004],1);add('vents','Paint 3',plate(a,a+np.array([0,-.020,.018]),.003,(0,.7,.7)),['open'])
    r=lambda x,y,z:np.where(z<-1.85,both(.0065-np.abs(y-.428),.042-np.abs(np.abs(x)-.835),.004),-1.);add('rear_clam','Signal',shift(cut_out(S,true(r),f),-.0012))
    add('rear_clam','Paint 3',g['box']);y=np.linspace(.262,.372,8);add('rear_clam','Signal',tube(np.stack([0*y,y,-2.1535-.05*(y-.32)],1),.0085,.0022),both=False);add('#dummy','Pipe',t.pipes())
    for k,s in (('f','f'),('r','r')):
        side(f'wheel_arch.l{k}','Liner',g['liner_'+k])
        for sd,m in (('l',lambda q:q),('r',lambda q:q.mirrored())):
            c=f'arch.{k}{sd}';out.append((c,'Paint 2',m(g['lip_'+k]),('lip',)));out.append((c,'Paint 1',m(g['wide_'+k][0]),('wide',)));out.append((c,'Paint 2',m(g['wide_'+k][1]),('wide',)))
    m=g['mirror'];side('mirror.l','Paint 1',m['cap'],('standard',));side('mirror.l','Paint 3',join([m['low'],m['bezel']]),('standard',));side('mirror.l','Mirror',m['glass'],('standard',));side('mirror.l','Paint 1',g['camera'][0],('camera',));side('mirror.l','Paint 2',g['camera'][1],('camera',))
    bed,s=g['louvre'];add('front_clam','Duct',bed,['louvred']);add('front_clam','Paint 1',s,['louvred']);hood,duct=g['scoop'];add('roof','Paint 3',hood,['scoop'],False);add('roof','Duct',duct,['scoop'],False)
    add('fin','Paint 1',g['fin'][0],['short'],False);add('fin','Paint 1',g['fin'][1],['tall'],False)
    pad=[on_top(skin(box((0,0,0),(.034,.003,.035),.0025),(-.05,-.01,-.05),(.05,.01,.05),.0035,False),0.,z) for z in (-.86,-1.62)];add('fin','Paint 2',join(pad),['blank'],False)
    add('floor','Paint 2',g['under'],both=False);add('#wipers','Interior 1',g['wiper'],both=False)
    add('rear_window','Paint 3',join([slat(z,w,.016,.105) for z,w in ((-.62,.36),(-.80,.33),(-.98,.29),(-1.16,.25),(-1.34,.21),(-1.52,.17))]),both=False)
    # ---------- small things ----------
    pin=lambda:join([along(lathe([(.0025,.0),(.0025,.011),(.001,.0125),(.001,.0175),(-.002,.0185)],40),(0,1,0)),along(lathe([(.007,0),(.0065,.003),(.002,.0042)],20),(0,1,0))]);add('front_clam','Hardware',join([on_top(pin(),.50,1.93)]));add('rear_clam','Hardware',join([on_top(pin(),.62,-2.02)]))
    q,n,_=march([[0,.385,2.6]],(0,0,-1),reach=.8);a=np.linspace(0,2*np.pi,49)[:-1];badge=along(lathe([(.002,0),(.002,.022),(.0032,.0235),(.0032,.0265),(0,.0285)],48),(0,1,0));add('front_clam','Badge',put(badge,q[0],n[0]),both=False)
    s=np.linspace(0,2*np.pi,61);mark=tube(np.stack([.0145*np.sin(s),.0030+0*s,.0085*np.sin(2*s)],1)[:-1],.0016,.0008);add('front_clam','Paint 2',put(mark,q[0],n[0]),both=False)
    for part,mat,m in g['cabin']:part,_,v=part.partition('?');add(part,mat,m,[v] if v else None,both=False)
    say('done');return out,g['wheels']
def under(cell):
    U=skin(t.under,(0,.05,-1.75),(1.02,.45,2.30),.010)
    for w in AXLES.values():U=split(U,lambda x,y,z:np.minimum(.400-np.hypot(z-w,y-t.RW),x-.60))[1]
    U=split(U,lambda x,y,z:np.minimum.reduce([.80-x,z+.86,1.32-z,y-.070,np.maximum(.664-x,y-.300)]))[1]       # inside the tub
    U=split(U,lambda x,y,z:np.minimum(np.minimum(.585-x,y-.075),np.maximum(z-1.30,-.86-z)))[1]            # and between the wheel houses, where engine, rack and pedals are
    for w in AXLES.values():U=split(U,lambda x,y,z:np.minimum(t.room(w)(np.abs(x),y,z)+.006,y-.040))[1]      # the tyre at full lock and full travel
    U=split(U,lambda x,y,z:np.minimum(y-.100,z-1.64))[1]                    # the nose ends below the clamshell
    x0,x1,z0,z1=HATCH;h=lambda x,y,z:np.minimum.reduce([x-x0,x1-x,z-z0,z1-z,.075-y])
    U=split(refine(U.both_sides(),h,.02,.03,t.under),h)[1];return U
def write(path,out,wheels):
    by={}
    for part,mat,m,only in out:
        if m is None or not len(m.F):continue
        by.setdefault((part.replace('#.l','').replace('#.r','')+('!' if part=='windscreen' and mat=='Glass' else ''),only),{}).setdefault(mat,[]).append(m)
    nodes=[]
    for (part,only),mats in by.items():
        glass=part.endswith('!');part=part.strip('!');name='BodyWindshield' if glass else part.strip('#').replace('.','_')+(''.join('-'+v for v in only) if only else '');x=dict(part=part);x.update(only=list(only)) if only else None
        prims=[]
        for k,v in mats.items():
            m=join(v)
            if any(getattr(q,'U',None) is not None for q in v):m.U=np.concatenate([q.U for q in v])
            far=np.abs(m.P).max(0);assert (far<[1.1,1.6,2.7]).all(),(name,k,far)      # a piece that was cut wrongly
            prims.append((k,m))
        nodes.append((name,prims,x))
    c,s=.3694,.9293;A=np.eye(4);A[:3,:3]=[[1,0,0],[0,c,s],[0,-s,c]];A[:3,3]=cabin.COLUMN;w={}
    for k,m in wheels:w.setdefault(k,[]).append(m)
    nodes.append(('column',[(k,join(v)) for k,v in w.items()],dict(part='steering_wheel'),A))
    for k,sd in ((1,'l'),(-1,'r')):M=np.eye(4);M[:3,3]=np.array(cabin.PIVOT)*[k,1,1];nodes.append((f'paddle_{sd}',cabin.paddle(k),dict(part='paddle.'+sd),A@M))
    for k,n in (('f','Front'),('r','Rear')):
        m,at=wheel(k)
        for sd,q in (('L',m),('R',m.mirrored())):M=np.eye(4);M[:3,3]=[at[0]*(1 if sd=='L' else -1),at[1],at[2]];nodes.append((f'Wheel{n}{sd}',[('Tire',q)],None,M))
    mats=dict(STUFF)
    for k in {m for _,ms,*_ in nodes for m,_ in ms}:
        if k not in mats:mats[k]=STUFF[k.split('|')[0]]
    glb.write(path,nodes,mats,SHIFT);print(len(nodes),'nodes',sum(len(m.F) for _,ms,*_ in nodes for _,m in ms),'triangles')
if __name__=='__main__':write(sys.argv[1],*build(float(sys.argv[2])/1000 if len(sys.argv)>2 else .009))
