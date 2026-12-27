// The person in the car: race suit with folds and seams, helmet, neck restraint, belts and gloves.
// The hands hold the wheel, and the body gives way to the same accelerations the car feels.
import * as T from './assets/three.js'
import {geometry} from './world.js'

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
// Creases run round a limb, crowd together at its ends and slacken in the middle.
float cloth(vec2 u){float ends=.30+.70*pow(abs(u.y-.5)*2.,1.5),w=u.y*FOLDS_N+2.4*ring(vec2(u.x,u.y*3.),1.1);
 float crease=pow(.5+.5*sin(w*6.283),2.2)*(.35+.65*ring(vec2(u.x,u.y*5.+9.),1.6));return crease*ends*.0042+.0016*ring(vec2(u.x,u.y*9.),2.6);}
float seam(vec2 u){float d=min(abs(fract(u.x+.02)-.27),abs(fract(u.x+.02)-.77));return smoothstep(.013,.005,d);}`
function fabric(color,folds,o={}){
 const m=new T.MeshStandardMaterial({color,roughness:.93,envMapIntensity:.85,...o})
 m.defines={...m.defines,USE_UV:''}
 m.onBeforeCompile=s=>{
  s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\n'+FOLDS.replace('FOLDS_N',folds.toFixed(1)))
   .replace('#include <color_fragment>',`#include <color_fragment>
float hem=seam(vUv),fold=cloth(vUv)/.0055;diffuseColor.rgb*=(.80+.32*fold)*(1.-.45*hem)*(.93+.14*h1(floor(vUv*vec2(420.,520.))));
diffuseColor.rgb+=.10*hem*step(.5,fract(vUv.y*70.));`)
   .replace('#include <normal_fragment_maps>',`#include <normal_fragment_maps>
{vec3 px=dFdx(-vViewPosition),py=dFdy(-vViewPosition);float hx=cloth(vUv+dFdx(vUv))-cloth(vUv),hy=cloth(vUv+dFdy(vUv))-cloth(vUv);
 vec3 r1=cross(py,normal),r2=cross(normal,px);float det=dot(px,r1);normal=normalize(abs(det)*normal-sign(det)*(hx*r1+hy*r2)*step(length(fwidth(vUv)),.2));}`)
 }
 m.customProgramCacheKey=()=>'fabric'+folds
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
let patch
export class Driver{
 constructor(color,column,parent){
  this.column=column;this.parent=parent
  const suit=fabric('#242b36',9),limbs=fabric('#242b36',6.5),sleeve=fabric('#2a323e',4.2),trim=fabric(color,1),strap=new T.MeshStandardMaterial({color:'#8d1016',roughness:.62}),glove=fabric('#15171b',3,{roughness:.8}),palm=new T.MeshStandardMaterial({color:'#7b1a18',roughness:.85}),carbon=new T.MeshPhysicalMaterial({color:'#0b0c0e',roughness:.42,clearcoat:.6}),steel=new T.MeshStandardMaterial({color:'#9aa0a5',metalness:.9,roughness:.32})
  const shell=new T.MeshPhysicalMaterial({color:'#8f979f',roughness:.34,clearcoat:.8,clearcoatRoughness:.08,envMapIntensity:.7}),accent=new T.MeshPhysicalMaterial({color,roughness:.28,clearcoat:.8,envMapIntensity:.8})
  const visor=new T.MeshPhysicalMaterial({color:'#090b0f',roughness:.05,metalness:.75,clearcoat:1,envMapIntensity:1.5})
  const add=(g,m,to)=>{const o=new T.Mesh(g,m);o.receiveShadow=true;to.add(o);return o}
  this.root=new T.Group();parent.add(this.root);this.torso=new T.Group();this.root.add(this.torso)
  add(limb([[V(0,.255,.45),.09,.05],[V(0,.30,.42),.165,.105],[V(0,.39,.385),.158,.108],[V(0,.50,.35),.160,.108],[V(0,.61,.318),.182,.114],[V(0,.70,.292),.186,.098],[V(0,.752,.283),.142,.078],[V(0,.79,.281),.080,.064],[V(0,.84,.29),.058,.058]],28),suit,this.torso)
  add(bundle([-1,1].map(s=>limb([[V(s*.09,.31,.42),.082,.080],[V(s*.115,.345,.58),.083,.079],[V(s*.135,.392,.74),.070,.067],[V(s*.137,.402,.84),.060,.063],[V(s*.132,.365,.93),.057,.060],[V(s*.120,.27,1.06),.050,.052],[V(s*.11,.21,1.15),.040,.042]]))),limbs,this.root)
  add(bundle([-1,1].map(s=>limb([[V(s*.11,.235,1.12),.043,.045],[V(s*.11,.185,1.165),.042,.050],[V(s*.11,.190,1.21),.040,.036],[V(s*.11,.205,1.27),.034,.022]],16,3))),glove,this.root)
  // Knee and shoulder panels, chest crest, collar.
  add(bundle([-1,1].flatMap(s=>[limb([[V(s*.150,.735,.262),.050,.034],[V(s*.186,.728,.290),.050,.044],[V(s*.196,.70,.318),.038,.036]],18,4)])),trim,this.torso)
  const badge=new T.PlaneGeometry(.13,.062,8,4);{const p=badge.attributes.position;for(let i=0;i<p.count;i++)p.setZ(i,-2.2*p.getX(i)*p.getX(i))}
  add(badge,new T.MeshStandardMaterial({map:patch||=crest(),transparent:true,roughness:.8,polygonOffset:true,polygonOffsetFactor:-2}),this.torso).position.set(0,.615,.4385);this.torso.children.at(-1).rotation.x=-.26
  add(new T.TorusGeometry(.066,.019,10,28).rotateX(Math.PI/2-.2),trim,this.torso).position.set(0,.792,.285)
  // Six-point belts with a buckle; the neck restraint sits under the shoulder straps.
  const belts=[];for(const s of [-1,1]){
   belts.push(limb([[V(s*.082,.80,.225),.025,.004],[V(s*.088,.785,.300),.025,.004],[V(s*.086,.735,.383),.025,.004],[V(s*.076,.64,.431),.025,.004],[V(s*.048,.50,.464),.024,.004],[V(s*.016,.405,.497),.02,.004]],8,4))
   belts.push(limb([[V(s*.165,.315,.42),.004,.024],[V(s*.125,.355,.482),.006,.024],[V(s*.05,.385,.502),.012,.022],[V(s*.012,.392,.505),.012,.02]],8,4))}
  add(bundle(belts),strap,this.torso);add(new T.CylinderGeometry(.031,.031,.016,24).rotateX(Math.PI/2),steel,this.torso).position.set(0,.396,.512)
  add(bundle([-1,1].map(s=>limb([[V(s*.075,.835,.205),.030,.010],[V(s*.092,.812,.27),.033,.009],[V(s*.092,.765,.355),.030,.008],[V(s*.086,.70,.405),.024,.006]],10,4)).concat(new T.TorusGeometry(.105,.018,8,24,Math.PI).rotateX(-Math.PI/2).translate(0,.862,.225).scale(1,1,1))),carbon,this.torso)
  // Helmet: shell, visor with a tear strip, chin vents, spoiler and a painted band.
  const head=this.head=new T.Group();this.root.add(head)
  const dome=(r,a,b,c,d)=>new T.SphereGeometry(r,44,30,a,b,c,d).scale(1,1.06,1.17),half=Math.PI/2
  const chin=new T.SphereGeometry(.113,38,24).scale(1.02,.70,1.13).translate(0,-.064,.034)
  add(bundle([dome(.125),chin]),shell,head)
  add(dome(.1282,half-1.36,2.72,1.14,.56),visor,head)
  const stripe=bundle([dome(.1264,half-.20,.40,0,1.04),dome(.1264,half*3-.20,.40,0,1.95),dome(.1286,half-1.30,2.60,1.14,.085)]);add(stripe,accent,head)
  add(bundle([-.036,-.012,.012,.036].map(x=>new T.CapsuleGeometry(.0045,.012,4,8).rotateZ(half).translate(x,-.078,.160-Math.abs(x)*.12)).concat([-1,1].map(s=>new T.CylinderGeometry(.014,.016,.010,20).rotateZ(half).translate(s*.127,.008,.010)),[-1,1].map(s=>new T.CapsuleGeometry(.006,.03,4,8).rotateX(half).translate(s*.045,.118,.045)),[new T.BoxGeometry(.13,.008,.035).translate(0,.062,-.140)])),carbon,head)
  // Arms: unit-length sleeves that are stretched and turned each frame.
  const tube=(a,b,c)=>new T.LatheGeometry([[0,-.05],[a*.6,-.045],[a*.93,-.01],[a,.07],[a*.98,.25],[c,.52],[b*1.05,.82],[b,.95],[b*.8,1.02],[0,1.035]].map(p=>new T.Vector2(...p)),20)
  // A glove closed around the rim, in the frame of the rim where it holds: x away from the hub, y along the rim, z toward the driver.
  const turnOf=235/57.3,ringOf=(R,r_,y,tilt)=>new T.TorusGeometry(R,r_,9,18,turnOf).rotateZ(-200/57.3).rotateX(half).rotateX(tilt).translate(0,y,0)
  const fingers=bundle([0,1,2,3].map(i=>ringOf(.0285-.0012*Math.abs(i-1.2),.0098-.0006*Math.abs(i-1.2),.033-i*.0205,(i-1.5)*.05)))
  const back=bundle([new T.SphereGeometry(1,20,14).scale(.017,.046,.034).rotateY(-.55).translate(.036,-.001,.020),new T.SphereGeometry(1,16,12).scale(.020,.036,.028).translate(.036,-.012,.050),new T.CapsuleGeometry(.0112,.036,5,12).rotateX(-.35).rotateZ(.30).translate(.006,.016,.031)])
  const inlay=new T.SphereGeometry(1,16,10).scale(.007,.030,.020).rotateY(-.55).translate(.050,.000,.026)
  this.arms=[-1,1].map(s=>{
   const upper=add(tube(.052,.041,.048),sleeve,this.root),fore=add(tube(.044,.031,.040),sleeve,this.root),elbow=add(new T.SphereGeometry(.0425,20,16),sleeve,this.root)
   const cuff=add(new T.CylinderGeometry(.034,.036,.030,20),trim,this.root),hand=new T.Group();this.root.add(hand)
   hand.matrixAutoUpdate=false;add(back,glove,hand);add(inlay,palm,hand);const grip=add(fingers,glove,hand)
   return {s,upper,fore,elbow,cuff,hand,grip,pull:0,shoulder:V(s*.186,.708,.300),wrist:V(),line:V(),pole:V(),at:V()}
  })
  // The rim in the frame of the column: its axis is y and points at the driver, z is up. The source model stands slightly turned.
  const e=column.parent.matrix.elements;this.level=Math.atan2(e[1],e[9]);this.gear=null
  this.grip=V();this.across=V();this.along=V();this.toward=V();this.spinning=new T.Matrix4();this.up=V(0,1,0);this.d=V();this.body=new Sway(2.4,.5);this.skull=new Sway(1.9,.40);this.time=0
 }
 span(mesh,a,b){const d=this.d;d.subVectors(b,a);const l=d.length();mesh.position.copy(a);mesh.quaternion.setFromUnitVectors(this.up,d.divideScalar(l));mesh.scale.set(1,l,1)}
 pose(state,dt,calm,felt){
  // The rim turns twelve times as far as the road wheels. The hands stay on it as far as arms reach; beyond that it slides through them.
  const rim=state.steering*RATIO,turn=clamp(rim,-2.3,2.3),right=felt.right,ahead=felt.ahead;this.time+=dt
  const b=this.body.step(dt,right,0,ahead,.10),h=this.skull.step(dt,right,0,ahead,.17)
  this.torso.rotation.set(b.z*1.1,0,b.x*1.2);this.torso.position.set(-b.x*.4,0,b.z*.4)
  // Car space has +X on the left, so a sway to the right is negative X. The eyes lead into the corner, or into the slide.
  const buzz=calm?0:Math.min(1,state.v/50)*.0012,look=clamp(-state.steering*2.4+clamp(state.slip||0,-.5,.5)*1.1,-.6,.6)
  this.head.position.set(-h.x*.8,.915+buzz*Math.sin(this.time*31)-Math.abs(h.z)*.12,.312+clamp(h.z,-.03,.075))
  this.head.rotation.set(-.02+h.z*2.6,look,h.x*2.4,'YXZ')
  const base=this.column.parent,wheel=this.spinning;base.updateMatrix();wheel.makeRotationY(this.level-turn).premultiply(base.matrix)   // of the hands
  this.toward.setFromMatrixColumn(wheel,1);this.along.setFromMatrixColumn(wheel,2)
  // Paddles behind the rim: the right one shifts up, the left one down.
  if(this.gear!==null&&state.gear!==this.gear&&state.gear>0)this.arms[state.gear>this.gear?0:1].pull=1
  this.gear=state.gear??null
  for(const a of this.arms){
   this.across.setFromMatrixColumn(wheel,0).multiplyScalar(a.s);const p=this.grip.set(a.s*.155,.25,.004).applyMatrix4(wheel)
   a.hand.matrix.makeBasis(this.across,this.along,this.toward).setPosition(p);a.hand.matrixWorldNeedsUpdate=true
   a.pull=Math.max(0,a.pull-dt/.22);a.grip.position.z=.010*Math.sin(Math.PI*a.pull)
   a.at.copy(a.shoulder);a.at.x-=b.x;a.at.z+=b.z
   // The wrist bends toward the shoulder, so the forearm never cuts through the rim.
   a.wrist.copy(p).addScaledVector(this.across,.030).addScaledVector(this.along,-.012).addScaledVector(this.toward,.034)
   a.wrist.addScaledVector(a.line.subVectors(a.at,a.wrist).normalize(),.040)
   // Two-bone solution with the elbow held low and outward.
   const line=a.line.subVectors(a.wrist,a.at),l=Math.min(line.length(),.555),u=.285,f=.275;line.normalize()
   const along=(u*u-f*f+l*l)/(2*l),out=Math.sqrt(Math.max(0,u*u-along*along)),pole=a.pole.set(a.s*.55,-.83,-.05)
   pole.addScaledVector(line,-pole.dot(line)).normalize()
   const elbow=a.elbow.position.copy(a.at).addScaledVector(line,along).addScaledVector(pole,out)
   this.span(a.upper,a.at,elbow);this.span(a.fore,elbow,a.wrist)
   a.cuff.position.lerpVectors(elbow,a.wrist,.94);a.cuff.quaternion.copy(a.fore.quaternion)
  }
 }
}
