// The person in the car: race suit with folds and seams, helmet, neck restraint, belts and gloves.
// The hands hold the wheel, and the body gives way to the same accelerations the car feels.
import * as T from './assets/three.js'
import {geometry} from './world.js'
import {body,strap as laid,SHOULDER} from './figure.js'
import {createArms,elbow} from './shop/arms.js'
import {closeRound,PALM,WRIST} from './shop/hand.js'
const near=(p,a,b)=>{const x=b.map((k,j)=>k-a[j]),y=p.map((k,j)=>k-a[j]),t=clamp((x[0]*y[0]+x[1]*y[1]+x[2]*y[2])/(x[0]**2+x[1]**2+x[2]**2),0,1);return Math.hypot(...y.map((k,j)=>k-x[j]*t))}
let weave=null,grips=null
// The bends of a hand on the rim for some ways to lie on it. In the frame of the wheel u goes outwards from the rim, v along it and w towards the driver; the spoke is in the way of the fingers.
const ROLLS=[-.35,-.15,.05,.25,.45,.65,.85,1.05]
function holding(roll){
 const c=Math.cos(roll),q=Math.sin(roll),rim=[];for(let i=-14;i<=14;i++){const a=i*.075,x=.157*Math.cos(a)**(2/3.2);rim.push([.118*Math.sign(a)*Math.abs(Math.sin(a))**(2/3.2)-HOLD,x-.157,0])}
 return closeRound(p=>{const F=p[1]-GRIP,L=p[2]-PALM-ROUND,at=[p[0],-q*F-c*L,-c*F+q*L];let b=9;for(let i=0;i+1<rim.length;i++)b=Math.min(b,near(at,rim[i],rim[i+1]))
  const x=Math.abs(at[1]+.062)-.049,y=Math.abs(at[0]+.006)-.0165,z=Math.abs(at[2]+.004)-.001                     // half the size less the rounding of 6 mm
  return Math.min(b-ROUND,Math.hypot(Math.max(x,0),Math.max(y,0),Math.max(z,0))+Math.min(Math.max(x,y,z),0)-.006)})}
const shut=(roll,i)=>{const t=clamp((roll-ROLLS[0])/.2,0,ROLLS.length-1.001),k=Math.floor(t);return grips[k][i]+(grips[k+1][i]-grips[k][i])*(t-k)}

const clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),V=(x,y,z)=>new T.Vector3(x,y,z)

// A mass on a spring: how a strapped-in body follows the car. Accelerations in m/s², result in metres.
const LIMITS=[['x',-.075,.075],['y',-.04,.035],['z',-.03,.10]]
export const RATIO=12      // as in human.py
export class Sway{
 constructor(hertz=2.1,damping=.42){this.k=(hertz*6.283)**2;this.c=2*damping*hertz*6.283;this.x=V(0,0,0);this.v=V(0,0,0)}
 // right, up and forward acceleration of the car; the body lags behind.
 step(dt,right,up,forward,share=.32){
  const n=Math.max(1,Math.ceil(dt/.008)),h=Math.min(dt,.1)/n
  for(let i=0;i<n;i++){
   this.v.x+=(-share*right-this.k*this.x.x-this.c*this.v.x)*h;this.v.y+=(-share*up-this.k*2*this.x.y-this.c*this.v.y)*h;this.v.z+=(-share*forward-this.k*this.x.z-this.c*this.v.z)*h
   this.x.addScaledVector(this.v,h)
  }
  // Belts, seat and neck restraint end the travel.
  this.v.clampLength(0,2.2)
  for(const [k,a,b] of LIMITS){const x=this.x[k];if(x<a||x>b){this.x[k]=clamp(x,a,b);this.v[k]*=-.15}}
  return this.x
 }
 rest(){this.x.set(0,0,0);this.v.set(0,0,0)}
}

const FOLDS=`
float h1(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
float n1(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+vec2(1,1)),f.x),f.y);}
float ring(vec2 p,float n){float a=fract(p.x)*6.2832;return n1(vec2(cos(a)*n+7.,sin(a)*n+p.y));}
// The top of a sleeve closes in a dome above 1, where everything would run into one point.
float round_(vec2 u){return 1.-smoothstep(.985,1.05,u.y);}
// Creases run round a limb, crowd together at its ends and slacken in the middle.
float cloth(vec2 u){float ends=.30+.70*pow(abs(u.y-.5)*2.,1.5),w=u.y*FOLDS_N+2.4*ring(vec2(u.x,u.y*3.),1.1);
 float crease=pow(max(0.,.5+.5*sin(w*6.283)),2.2)*(.35+.65*ring(vec2(u.x,u.y*5.+9.),1.6));return (crease*ends*.0042+.0016*ring(vec2(u.x,u.y*9.),2.6))*round_(u);}
float seam(vec2 u){if(SEAM<1)return 0.;float d=min(abs(fract(u.x+.02)-.27),abs(fract(u.x+.02)-.77));return smoothstep(.013,.005,d)*round_(u);}`
function fabric(color,folds,o={},stitched=1){
 const m=new T.MeshStandardMaterial({color,roughness:.93,envMapIntensity:.85,...o})
 m.defines={...m.defines,USE_UV:'',SEAM:stitched}
 m.onBeforeCompile=s=>{
  s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\n'+FOLDS.replace('FOLDS_N',folds.toFixed(1)))
   .replace('#include <color_fragment>',`#include <color_fragment>
float hem=seam(vUv),fold=cloth(vUv)/.0055;diffuseColor.rgb*=(.80+.32*fold)*(1.-.45*hem)*(.93+.14*h1(floor(vUv*vec2(420.,520.))));
diffuseColor.rgb+=.10*hem*step(.5,fract(vUv.y*70.));`)
   .replace('#include <normal_fragment_maps>',`#include <normal_fragment_maps>
{vec3 px=dFdx(-vViewPosition),py=dFdy(-vViewPosition);float hx=cloth(vUv+dFdx(vUv))-cloth(vUv),hy=cloth(vUv+dFdy(vUv))-cloth(vUv);
 vec3 r1=cross(py,normal),r2=cross(normal,px);float det=dot(px,r1);vec3 bent=abs(det)*normal-sign(det)*(hx*r1+hy*r2)*step(length(fwidth(vUv)),.2);
 if(dot(bent,bent)>1e-24)normal=normalize(bent);}   // a triangle seen exactly from its edge has no slope: one such point would turn into a black block in the glow`)
 }
 m.customProgramCacheKey=()=>'fabric'+folds+stitched
 return m
}
function limb(points,segments=22,cuts=5){
 // A tube through [centre, half width, half depth] rings, smoothed between them.
 const c=points.length,line=new T.CatmullRomCurve3(points.map(p=>p[0]),false,'centripetal'),rings=(c-1)*cuts+1,pos=[],idx=[],uv=[],side=V(1,0,0),dir=V(),front=V(),at=V()
 const grow=(k,j)=>{const i=Math.min(c-2,Math.floor(k)),t=k-i,s=t*t*(3-2*t);return points[i][j]*(1-s)+points[i+1][j]*s}
 for(let r=0;r<rings;r++){
  const k=r/cuts,t=k/(c-1);line.getPoint(t,at);line.getTangent(t,dir);front.crossVectors(side,dir).normalize()
  for(let i=0;i<=segments;i++){const a=i/segments*Math.PI*2,x=Math.cos(a)*grow(k,1),z=Math.sin(a)*grow(k,2)
   pos.push(at.x+side.x*x+front.x*z,at.y+front.y*z,at.z+front.z*z);uv.push(i/segments,t)
   if(r<rings-1&&i<segments){const q=r*(segments+1)+i,e=q+segments+1;idx.push(q,e,q+1,q+1,e,e+1)}}
 }
 const g=geometry(pos,idx,{uv:[uv,2]}),n=g.attributes.normal
 // Join the normals where the tube closes.
 for(let r=0;r<rings;r++){const a=r*(segments+1),b=a+segments,x=n.getX(a)+n.getX(b),y=n.getY(a)+n.getY(b),z=n.getZ(a)+n.getZ(b),l=Math.hypot(x,y,z)||1;n.setXYZ(a,x/l,y/l,z/l);n.setXYZ(b,x/l,y/l,z/l)}
 return g
}
function bundle(list){
 // One mesh from several shapes of the same material.
 const P=[],N=[],U=[],I=[]
 for(const g of list){const o=P.length/3;for(const v of g.attributes.position.array)P.push(v);for(const v of g.attributes.normal.array)N.push(v);for(const v of g.attributes.uv.array)U.push(v);if(g.index)for(const i of g.index.array)I.push(o+i);else for(let i=0;i<g.attributes.position.count;i++)I.push(o+i)}
 const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(P,3));g.setAttribute('normal',new T.Float32BufferAttribute(N,3));g.setAttribute('uv',new T.Float32BufferAttribute(U,2));g.setIndex(I);return g
}
function crest(){
 const c=document.createElement('canvas');c.width=256;c.height=128;const x=c.getContext('2d');x.fillStyle='#e9ecef';x.font='italic 800 46px Saira,Arial';x.textAlign='center';x.textBaseline='middle';x.fillText('SLIPSTREAM',128,40,240)
 x.font='700 30px Saira,Arial';x.fillText('LOOP RACING',128,92,220);const t=new T.CanvasTexture(c);t.colorSpace=T.SRGBColorSpace;return t
}
const OPEN=[.75,.55,.25,.80,.60,.30],GRIP=.034,HOLD=.012,ROUND=.0155     // the rim crosses the palm below the fingers, a little above the spoke; its radius
let patch
export class Driver{
 constructor(color,column,parent){
  this.column=column;this.parent=parent
  const suit=fabric('#2a323e',.6,{},0),limbs=fabric('#242b36',6.5),trim=fabric(color,1),strap=new T.MeshStandardMaterial({color:'#8d1016',roughness:.62}),shoe=fabric('#15171b',3,{roughness:.8}),carbon=new T.MeshPhysicalMaterial({color:'#0b0c0e',roughness:.42,clearcoat:.6}),steel=new T.MeshStandardMaterial({color:'#9aa0a5',metalness:.9,roughness:.32})
  const shell=new T.MeshPhysicalMaterial({color:'#8f979f',roughness:.34,clearcoat:.8,clearcoatRoughness:.08,envMapIntensity:.7}),accent=new T.MeshPhysicalMaterial({color,roughness:.28,clearcoat:.8,envMapIntensity:.8})
  const visor=new T.MeshPhysicalMaterial({color:'#090b0f',roughness:.05,metalness:.75,clearcoat:1,envMapIntensity:1.5})
  const add=(g,m,to)=>{const o=new T.Mesh(g,m);o.receiveShadow=true;to.add(o);return o}
  this.root=new T.Group();parent.add(this.root);
  // The figure is made for a seat in the middle of the car and moves with the steering column.
  this.root.position.copy(column.parent.position).sub(V(0,.5513,1.1425)).setY(0)
  this.torso=new T.Group();this.root.add(this.torso)
  add(body(),suit,this.torso)
  add(bundle([-1,1].map(s=>limb([[V(s*.09,.31,.42),.082,.080],[V(s*.115,.345,.58),.083,.079],[V(s*.135,.392,.74),.070,.067],[V(s*.137,.402,.84),.060,.063],[V(s*.132,.365,.93),.057,.060],[V(s*.120,.27,1.06),.050,.052],[V(s*.11,.21,1.15),.040,.042]]))),limbs,this.root)
  add(bundle([-1,1].map(s=>limb([[V(s*.11,.235,1.12),.043,.045],[V(s*.11,.185,1.165),.042,.050],[V(s*.11,.190,1.21),.040,.036],[V(s*.11,.205,1.27),.034,.022]],16,3))),shoe,this.root)
  // Chest crest, collar.
  const badge=new T.PlaneGeometry(.092,.044,8,4);{const p=badge.attributes.position;for(let i=0;i<p.count;i++)p.setZ(i,-2.2*p.getX(i)*p.getX(i))}
  add(badge,new T.MeshStandardMaterial({map:patch||=crest(),transparent:true,roughness:.8,polygonOffset:true,polygonOffsetFactor:-2}),this.torso).position.set(0,.615,.4385);this.torso.children.at(-1).rotation.x=-.26
  add(new T.TorusGeometry(.066,.019,10,28).rotateX(Math.PI/2-.2),trim,this.torso).position.set(0,.792,.285)
  // Six-point belts with a buckle; the neck restraint sits under the shoulder straps.
  const belts=[];for(const s of [-1,1]){
   belts.push(limb(laid([[V(s*.082,.80,.225),.025,.004],[V(s*.088,.785,.300),.025,.004],[V(s*.086,.735,.383),.025,.004],[V(s*.076,.64,.431),.025,.004],[V(s*.048,.50,.464),.024,.004],[V(s*.016,.405,.497),.02,.004]],.006),8,1))
   belts.push(limb([[V(s*.165,.315,.42),.004,.024],[V(s*.125,.355,.482),.006,.024],[V(s*.05,.385,.502),.012,.022],[V(s*.012,.392,.505),.012,.02]],8,4))}
  add(bundle(belts),strap,this.torso);add(new T.CylinderGeometry(.031,.031,.016,24).rotateX(Math.PI/2),steel,this.torso).position.set(0,.396,.512)
  add(bundle([-1,1].map(s=>limb(laid([[V(s*.075,.835,.205),.030,.010],[V(s*.092,.812,.27),.033,.009],[V(s*.092,.765,.355),.030,.008],[V(s*.086,.70,.405),.024,.006]],.017),10,1)).concat(new T.TorusGeometry(.105,.018,8,24,Math.PI).rotateX(-Math.PI/2).translate(0,.862,.225).scale(1,1,1))),carbon,this.torso)
  // Helmet: shell, visor with a tear strip, chin vents, spoiler and a painted band.
  const head=this.head=new T.Group();this.root.add(head)
  // One surface for all of it: a from the face to the sides, e up from the ears, `off` metres above it.
  const ease=(a,b,x)=>{x=clamp((x-a)/(b-a),0,1);return x*x*(3-2*x)},half=Math.PI/2
  const skull=(a,e,off=0)=>{const c=Math.cos(e),x=Math.sin(a)*c,y=Math.sin(e),z=Math.cos(a)*c,low=ease(-.02,-.60,y),front=Math.max(0,z),k=1+off/.135
   return V(x*(.127-.012*low)*k,Math.max(-.122-off,(y*.139+.004*(z>0?0:1-c))*k),(z*(z>0?.143:.151)+.040*low*front**1.5-.012*ease(.3,.9,y)*front)*k)}
  const cover=(a0,a1,e0,e1,off,corner=.25,n=26,m=12)=>{const pos=[],uv=[],idx=[]
   for(let i=0;i<=n;i++)for(let j=0;j<=m;j++){const u=i/n*2-1,v=j/m*2-1,e=v*(1-corner*Math.abs(u)**8),p=skull((a0+a1)/2+(a1-a0)/2*u,(e0+e1)/2+(e1-e0)/2*e,off);pos.push(p.x,p.y,p.z);uv.push(i/n,j/m);if(i<n&&j<m){const q=i*(m+1)+j,w=q+m+1;idx.push(q,w,q+1,q+1,w,w+1)}}
   return geometry(pos,idx,{uv:[uv,2]})}
  const sides=f=>[-1,1].map(s=>f(s)),both=(a0,a1,...o)=>[cover(a0,a1,...o),cover(-a1,-a0,...o)]
  add(cover(-Math.PI,Math.PI,-half,half,0,0,72,48),shell,head)
  add(cover(-1.36,1.36,-.235,.475,.0012,.22,48,12),carbon,head)                                                                        // seal round the visor
  add(cover(-1.29,1.29,-.185,.425,.0028,.22,48,12),visor,head)
  add(bundle([cover(-1.27,1.27,.300,.415,.0036,.10,48,4),...both(1.62,2.95,-.10,.30,.0010,.75,30,10),cover(-.30,.30,.62,1.45,.0010,.0,14,20),cover(-.42,.42,-.93,-.80,.0010,.3,20,4)]),accent,head)
  add(bundle([...both(.10,.36,-.72,-.56,.0014,.3,8,4),...both(-.06,.06,-.72,-.56,.0014,.3,8,4).slice(0,1),...both(.20,.42,.70,.80,.0022,.3,8,4),
   ...sides(s=>new T.CylinderGeometry(.013,.016,.008,28).rotateZ(half).translate(s*.128,.012,.018)),...sides(s=>new T.CylinderGeometry(.006,.006,.004,16).rotateZ(half).translate(s*.133,.012,.018)),
   cover(2.45,3.83,.30,.36,.010,.6,24,3)]),carbon,head)
  // Arms. A hand lies on the rim beside the spoke: thumb up along it, the fingers away from the driver and round it.
  weave??=new T.TextureLoader().load(new URL('assets/shop-floor.jpg',import.meta.url).href);weave.wrapS=weave.wrapT=T.RepeatWrapping
  this.hands=createArms(this.root,weave,{look:'race',cloth:'#15171b',palm:'#7b1a18',sleeve:'#2a323e',lengths:[.330,.280],short:.012});this.hands.right.root.visible=this.hands.left.root.visible=true;this.dressed=false;this.hands.ready.then(()=>this.dressed=true)      // they come a moment after him
  this.arms=[-1,1].map(s=>{
   grips??=ROLLS.map(holding)
   return {s,hand:s>0?this.hands.left:this.hands.right,bend:[...grips[4]],pull:0,roll:.45,tilt:0,shoulder:V(s*SHOULDER[0],SHOULDER[1],SHOULDER[2]),at:V(),elbow:V(),known:false}
  })
  // The rim in the frame of the column: its axis is y and points at the driver, z is up. The source model stands slightly turned.
  const e=column.parent.matrix.elements;this.level=Math.atan2(e[1],e[9]);this.gear=null
  this.grip=V();this.across=V();this.thumb=V();this.fingers=V();this.palm=V();this.fore=V();this.frame=new T.Matrix4();this.back=new T.Matrix4();this.along=V();this.toward=V();this.spinning=new T.Matrix4();this.turn=new T.Quaternion();this.up=V(0,1,0);this.d=V();this.body=new Sway(2.4,.5);this.skull=new Sway(1.9,.40);this.time=0
 }
 pose(state,dt,calm,felt){
  // The rim turns twelve times as far as the road wheels. The hands stay on it as far as arms reach; beyond that it slides through them.
  const rim=state.steering*RATIO,turn=clamp(rim,-2.3,2.3),right=felt.right,ahead=felt.ahead;this.time+=dt
  const b=this.body.step(dt,right,0,ahead,.10),h=this.skull.step(dt,right,0,ahead,.17)
  this.torso.rotation.set(b.z*1.1,0,b.x*1.2);this.torso.position.set(-b.x*.4,0,b.z*.4)
  // Car space has +X on the left, so a sway to the right is negative X. The eyes lead into the corner, or into the slide.
  const buzz=calm?0:Math.min(1,state.v/50)*.0012,look=clamp(-state.steering*2.4+clamp(state.slip||0,-.5,.5)*1.1,-.6,.6)
  this.head.position.set(-h.x*.8,.915+buzz*Math.sin(this.time*31)-Math.abs(h.z)*.12,.312+clamp(h.z,-.03,.075))
  this.head.rotation.set(-.02+h.z*2.6,look,h.x*2.4,'YXZ')
  const base=this.column.parent,wheel=this.spinning;base.updateMatrix();wheel.makeRotationY(this.level-turn).premultiply(base.matrix);wheel.elements[12]-=this.root.position.x;wheel.elements[14]-=this.root.position.z   // of the hands
  this.toward.setFromMatrixColumn(wheel,1);this.along.setFromMatrixColumn(wheel,2)
  // Paddles behind the rim: the right one shifts up, the left one down.
  if(this.gear!==null&&state.gear!==this.gear&&state.gear>0)this.arms[state.gear>this.gear?0:1].pull=1
  this.gear=state.gear??null
  for(const a of this.arms){
   this.across.setFromMatrixColumn(wheel,0).multiplyScalar(a.s);const p=this.grip.set(a.s*.157,.25,.004+HOLD).applyMatrix4(wheel)
   a.pull=Math.max(0,a.pull-dt/.22);a.at.copy(a.shoulder);a.at.x-=b.x;a.at.z+=b.z
   if(!Number.isFinite(a.roll+a.tilt)){a.roll=.45;a.tilt=0;a.known=false}       // one frame without good numbers must not stay
   // The hand rolls on the rim and leans along it until the wrist is nearly straight; it follows the forearm of the frame before.
   const f=this.fore.copy(a.known?a.elbow:a.at).sub(p).normalize(),k=a.known?1-Math.exp(-dt*14):1
   a.roll+=(clamp(Math.atan2(f.dot(this.across),Math.max(.05,f.dot(this.toward))),-.35,1.05)-a.roll)*k;a.tilt+=(clamp(-.55*Math.asin(clamp(f.dot(this.along),-1,1)),-.30,.30)-a.tilt)*k;a.known=true
   const c=Math.cos(a.roll),q=Math.sin(a.roll);this.fingers.copy(this.toward).multiplyScalar(-c).addScaledVector(this.across,-q);this.palm.copy(this.across).multiplyScalar(-c).addScaledVector(this.toward,q)
   this.thumb.copy(this.along);const v=Math.sin(a.tilt),u=Math.cos(a.tilt);this.d.copy(this.fingers).multiplyScalar(u).addScaledVector(this.along,v);this.thumb.multiplyScalar(u).addScaledVector(this.fingers,-v);this.fingers.copy(this.d)
   p.addScaledVector(this.palm,-PALM-ROUND).addScaledVector(this.fingers,-GRIP);if(a.s>0)this.thumb.negate();this.turn.setFromRotationMatrix(this.frame.makeBasis(this.thumb,this.fingers,this.palm))
   // Two fingers leave the rim for the paddle.
   const pull=Math.sin(Math.PI*a.pull);for(let i=0;i<17;i++){const b=shut(a.roll,i);a.bend[i]=i>2&&i<9?b+(OPEN[i-3]-b)*pull:b}
   a.elbow.copy(elbow(this.d.copy(p).addScaledVector(this.fingers,-WRIST),a.at,a.s>0,.330,.280));a.hand.set({at:[p.x,p.y,p.z,this.turn.w,this.turn.x,this.turn.y,this.turn.z],bend:a.bend,shoulder:a.at.toArray()})
  }
 }
}
