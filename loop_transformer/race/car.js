// The car: model, materials, damage, driver and instruments.
import * as T from './assets/three.js'
import {smooth,noise} from './track.js'
import {geometry,hazy,air,AROUND} from './world.js'
import {corner} from './effects.js'
import {RATIO,Driver} from './driver.js'
import {signs} from './shell.js'
import {PARTS,hotMaterial,cut,STANDARD,CORNERS,dentsOf,shoved,glaze,glassHarm} from './look.js'
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x))

const WHEELS=['WheelFrontL','WheelFrontR','WheelRearL','WheelRearR']
// The simplified model kept the normals of its rounded panel edges on triangles far larger than those edges, which smears light and
// dark wedges into the panels. Where a normal does not agree with the faces around it that lie in one smooth surface, take theirs.
export function mend(root,crease=Math.cos(.52),agree=Math.cos(.2)){
 root.traverse(o=>{
  if(!o.isMesh||!o.geometry.index||!/^(Paint|Interior)/.test(o.material.name))return
  const g=o.geometry,I=g.index,P=g.attributes.position,N=g.attributes.normal,n=I.count,F=new Float32Array(n),at=new Map(),near=[]
  const p=new Float32Array(P.count*3),v=new T.Vector3();for(let i=0;i<P.count;i++){v.fromBufferAttribute(P,i).toArray(p,i*3)}
  const key=new Int32Array(P.count);for(let i=0;i<P.count;i++){const k=Math.round(p[i*3]*1e4)+','+Math.round(p[i*3+1]*1e4)+','+Math.round(p[i*3+2]*1e4);let q=at.get(k);if(q===undefined){at.set(k,q=near.length);near.push([])}key[i]=q}
  const len=new Float32Array(n/3)
  for(let k=0;k<n;k+=3){
   const a=I.getX(k)*3,b=I.getX(k+1)*3,c=I.getX(k+2)*3,ux=p[b]-p[a],uy=p[b+1]-p[a+1],uz=p[b+2]-p[a+2],wx=p[c]-p[a],wy=p[c+1]-p[a+1],wz=p[c+2]-p[a+2]
   F[k]=uy*wz-uz*wy;F[k+1]=uz*wx-ux*wz;F[k+2]=ux*wy-uy*wx;len[k/3]=Math.hypot(F[k],F[k+1],F[k+2]);for(let j=0;j<3;j++)near[key[I.getX(k+j)]].push(k)
  }
  const J=new Uint32Array(n),from=[],normal=[],made=new Map(),old=new T.Vector3()
  for(let k=0;k<n;k+=3)for(let j=0;j<3;j++){
   const i=I.getX(k+j),l=len[k/3];let x=0,y=0,z=0;old.fromBufferAttribute(N,i)
   if(l>1e-12)for(const f of near[key[i]])if((F[k]*F[f]+F[k+1]*F[f+1]+F[k+2]*F[f+2])>crease*l*len[f/3]){x+=F[f];y+=F[f+1];z+=F[f+2]}
   const m=Math.hypot(x,y,z);let id=i+',';if(m>0&&(x*old.x+y*old.y+z*old.z)<agree*m*old.length()){old.set(x/m,y/m,z/m);id+=Math.round(old.x*50)+','+Math.round(old.y*50)+','+Math.round(old.z*50)}
   let q=made.get(id);if(q===undefined){made.set(id,q=from.length);from.push(i);normal.push(old.x,old.y,old.z)}J[k+j]=q
  }
  const out=new T.BufferGeometry();for(const name in g.attributes){if(name==='normal')continue;const A=g.attributes[name],s=A.itemSize,a=new Float32Array(from.length*s);from.forEach((i,q)=>{for(let c=0;c<s;c++)a[q*s+c]=A.getComponent(i,c)});out.setAttribute(name,new T.BufferAttribute(a,s))}
  out.setAttribute('normal',new T.Float32BufferAttribute(normal,3));out.setIndex(new T.BufferAttribute(J,1));o.geometry=out
 })
}
// Panels on hinges, and the lamps and pipes drawn here by the part they belong to.
const FLAP={hood:'front_clam',left:'door.l',right:'door.r'}
const lampOf=(name,x,z)=>name==='Lining'?'headliner':z>0?'headlight.'+(x>0?'l':'r'):name==='Brakelight'?'rear_lights':'exhaust'
// The model draws the dark lower trim of nose, sills and tail as one node. Each piece belongs to the part it is bolted to. y and z in model space.
export const TRIM='BodyPanelsColor2',trimOf=(y,z)=>z>1.4?'front_clam':z<-1.3||y>.21?'rear_clam':'tub'
// owner: node name -> part. The index of every mesh is sorted by part, and userData.ranges tells where each one is.
export function readCar(gltf,owner){
 // Collapse the static parts to one mesh per material; keep wheels and the steering wheel movable.
 const root=gltf.scene;root.updateMatrixWorld(true)
 const collect=(node,skip,frame)=>{
  const by=new Map(),v=new T.Vector3(),nm=new T.Matrix3(),m=new T.Matrix4()
  const visit=(o,id)=>{
   if(skip?.(o))return
   id=owner.get(o.name)||id
   if(o.isMesh){
    const g=o.geometry,key=o.material.name||o.material.uuid;if(!by.has(key))by.set(key,{m:o.material,p:[],n:[],u:[],i:new Map()})
    const b=by.get(key),start=b.p.length/3,P=g.attributes.position,N=g.attributes.normal,U=g.attributes.uv
    m.multiplyMatrices(frame,o.matrixWorld);nm.getNormalMatrix(m)
    for(let i=0;i<P.count;i++){
     v.fromBufferAttribute(P,i).applyMatrix4(m);b.p.push(v.x,v.y,v.z)
     v.fromBufferAttribute(N,i).applyMatrix3(nm).normalize();b.n.push(v.x,v.y,v.z)
     b.u.push(U?U.getX(i):0,U?U.getY(i):0)
    }
    const list=k=>{if(!b.i.has(k))b.i.set(k,[]);return b.i.get(k)},I=g.index,split=id&&o.name===TRIM
    for(let i=0;i<I.count;i+=3){const k=start+I.getX(i),l=list(split?trimOf(b.p[k*3+1],b.p[k*3+2]):id);l.push(k,start+I.getX(i+1),start+I.getX(i+2))}
   }
   for(const c of o.children)visit(c,id)
  }
  visit(node,'')
  return [...by.values()].map(b=>{
   const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(b.p,3))
   g.setAttribute('normal',new T.Float32BufferAttribute(b.n,3));g.setAttribute('uv',new T.Float32BufferAttribute(b.u,2));return {g:sorted(g,b.i),m:b.m}
  })
 }
 const wheels=WHEELS.map(name=>{
  const o=root.getObjectByName(name),rim=root.getObjectByName(name+'Rim')||o,c=new T.Box3().setFromObject(o).getCenter(new T.Vector3())
  const tyre=new T.Box3();o.traverse(x=>{if(x.isMesh&&/^Tire/.test(x.material.name))tyre.expandByObject(x)});if(!tyre.isEmpty())tyre.getCenter(c)
  const frame=new T.Matrix4().makeTranslation(-c.x,-c.y,-c.z),pad=x=>/BrakePad/.test(x.name)
  return {c,spin:collect(o,pad,frame),still:o.children.filter(pad).flatMap(x=>collect(x,null,frame))}
 })
 const column=root.getObjectByName('InteriorSteeringCylinder');let steer=null
 if(column){const inverse=column.matrixWorld.clone().invert();steer={parts:collect(column,null,inverse),matrix:column.matrixWorld.clone()}}
 // The source plate carries a trademark, and its slit headlights give way to round lamps.
 const same=new T.Matrix4(),out=o=>WHEELS.includes(o.name)||o===column||/^License|^BodyHeadlights/.test(o.name)
 const body=collect(root,out,same),extra=lamps(body),lining=roof(body)
 for(const p of [...extra,...lining]){
  const by=new Map(),P=p.g.attributes.position,I=p.g.index;for(let i=0;i<I.count;i+=3){const k=I.getX(i),id=lampOf(p.m.name,P.getX(k),P.getZ(k));if(!by.has(id))by.set(id,[]);by.get(id).push(k,I.getX(i+1),I.getX(i+2))}
  body.push({g:sorted(p.g,by),m:p.m})
 }
 const low=Math.min(...wheels.map(w=>w.c.y))-.343
 const mid=wheels.reduce((a,w)=>a+w.c.z,0)/4
 return {body,wheels,steer,low,mid}
}
// Sets the index of g from the triangles of each part.
function sorted(g,by){const all=[],at=new Map();for(const [id,l] of by){at.set(id,[[all.length,l.length]]);for(const k of l)all.push(k)}g.setIndex(all);g.userData.ranges=at;return g}
const named=(name,o)=>Object.assign(new T.MeshStandardMaterial(o),{name})
const LENS=named('Lens',{color:'#14171b',metalness:.2,roughness:.08}),BEZEL=named('Bezel',{color:'#050607',roughness:.5}),PIPE=named('Pipe',{color:'#8d8984',metalness:1,roughness:.28})
const LINING=named('Lining',{color:'#4a4d54',roughness:.97,side:T.DoubleSide,emissive:'#4a4d54',emissiveIntensity:.05}),LAMP=named('Lamp'),BAR=named('Brakelight')
// Alcantara under the roof, a hand's width of padding inside the shell, read from the lowest painted surface.
function roof(body){
 const nx=18,nz=20,x0=-.62,z0=-1.05,sx=1.24/nx,sz=1.75/nz,low=new Float32Array((nx+1)*(nz+1)).fill(9),pos=[],uv=[],idx=[]
 for(const part of body){
  if(!/^Paint/.test(part.m.name))continue
  const P=part.g.attributes.position,I=part.g.index,n=I?I.count:P.count,v=k=>I?I.getX(k):k
  for(let k=0;k<n;k+=3){
   const a=v(k),b=v(k+1),c=v(k+2);if(P.getY(a)<.95||P.getY(b)<.95||P.getY(c)<.95)continue
   const ax=P.getX(a),az=P.getZ(a),bx=P.getX(b),bz=P.getZ(b),cx=P.getX(c),cz=P.getZ(c),d=(bz-cz)*(ax-cx)+(cx-bx)*(az-cz);if(Math.abs(d)<1e-9)continue
   for(let j=Math.max(0,Math.ceil((Math.min(az,bz,cz)-z0)/sz));j<=Math.min(nz,Math.floor((Math.max(az,bz,cz)-z0)/sz));j++)for(let i=Math.max(0,Math.ceil((Math.min(ax,bx,cx)-x0)/sx));i<=Math.min(nx,Math.floor((Math.max(ax,bx,cx)-x0)/sx));i++){
    const x=x0+i*sx,z=z0+j*sz,p=((bz-cz)*(x-cx)+(cx-bx)*(z-cz))/d,q=((cz-az)*(x-cx)+(ax-cx)*(z-cz))/d;if(p<-1e-4||q<-1e-4||p+q>1.0001)continue
    const o=j*(nx+1)+i;low[o]=Math.min(low[o],p*P.getY(a)+q*P.getY(b)+(1-p-q)*P.getY(c))
   }
  }
 }
 for(let j=0;j<=nz;j++)for(let i=0;i<=nx;i++){pos.push(x0+i*sx,low[j*(nx+1)+i]-.016,z0+j*sz);uv.push(i/nx,j/nz)}
 for(let j=0;j<nz;j++)for(let i=0;i<nx;i++){const a=j*(nx+1)+i,b=a+nx+1,h=[low[a],low[a+1],low[b],low[b+1]];if(Math.max(...h)<2&&Math.max(...h)-Math.min(...h)<.09)idx.push(a,a+1,b,a+1,b+1,b)}
 return idx.length?[{g:geometry(pos,idx,{uv:[uv,2]}),m:LINING}]:[]
}
function lamps(body){
 // Round four-point headlights, a full-width rear light and four exhausts, set onto the bodywork by ray casting.
 const shell=new T.Group(),ray=new T.Raycaster(),out=new Map()
 for(const p of body)if(/^Paint/.test(p.m.name))shell.add(new T.Mesh(p.g,new T.MeshBasicMaterial({side:T.DoubleSide})))
 shell.updateMatrixWorld(true)
 const touch=(x,y,z)=>{ray.set(new T.Vector3(x,y,z*4),new T.Vector3(0,0,-z));return ray.intersectObject(shell,true)[0]?.point}
 const drop=(x,z)=>{ray.set(new T.Vector3(x,3,z),new T.Vector3(0,-1,0));const h=ray.intersectObject(shell,true)[0];return h&&{p:h.point,n:h.face.normal.y<0?h.face.normal.clone().negate():h.face.normal.clone()}}
 const add=(m,g,at)=>{if(at)g.applyMatrix4(at);if(!out.has(m))out.set(m,[]);out.get(m).push(g)}
 const frame=(p,n)=>new T.Matrix4().compose(p,new T.Quaternion().setFromUnitVectors(new T.Vector3(0,0,1),n),new T.Vector3(1,1,1))
 for(const x of [-.77,.77]){
  const h=drop(x,1.98);if(!h)continue
  // Tilt the lamp forward from the fender.
  const n=h.n.clone().add(new T.Vector3(0,0,.55)).normalize(),at=()=>frame(h.p.clone().addScaledVector(n,-.012),n)
  add(BEZEL,new T.TorusGeometry(.115,.014,10,40),at());add(LENS,new T.SphereGeometry(.112,32,12,0,Math.PI*2,0,Math.PI/2).rotateX(Math.PI/2).scale(1,1,.22),at())
  for(const [a,b] of [[-1,-1],[1,-1],[-1,1],[1,1]])add(LAMP,new T.CapsuleGeometry(.014,.030,4,10).rotateZ(Math.PI/2).translate(a*.044,b*.034,.024),at())
 }
 // Rear light: follow the tail from side to side.
 const pos=[],idx=[],bar=[];for(let i=0;i<=40;i++){const x=-.80+i*.04,h=touch(x,.80,-1);if(h)bar.push([x,h.z])}
 bar.forEach(([x,z],i)=>{for(const [y,o] of [[.785,.004],[.788,.016],[.806,.016],[.809,.004]])pos.push(x,y,z-o);if(i)for(let j=0;j<3;j++){const a=(i-1)*4+j,b=i*4+j;idx.push(a,a+1,b,a+1,b+1,b)}})
 if(bar.length>2){const g=geometry(pos,idx);g.setAttribute('uv',new T.Float32BufferAttribute(new Float32Array(pos.length/3*2),2));add(BAR,g)}
 for(const x of [-.255,-.13,.13,.255]){const h=touch(x,.40,-1);if(!h)continue
  add(PIPE,new T.TorusGeometry(.047,.008,10,28).translate(x,.40,h.z-.03));add(PIPE,new T.CylinderGeometry(.047,.047,.09,28,1,true).rotateX(Math.PI/2).translate(x,.40,h.z+.01));add(BEZEL,new T.CircleGeometry(.045,28).rotateY(Math.PI).translate(x,.40,h.z-.008))}
 return [...out].map(([m,list])=>{
  const P=[],N=[],U=[],I=[]
  for(const g of list){const o=P.length/3;P.push(...g.attributes.position.array);N.push(...g.attributes.normal.array);U.push(...g.attributes.uv.array);for(const i of g.index.array)I.push(o+i)}
  const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(P,3));g.setAttribute('normal',new T.Float32BufferAttribute(N,3));g.setAttribute('uv',new T.Float32BufferAttribute(U,2));g.setIndex(I)
  if(m===BAR)m.side=T.DoubleSide
  return {g,m}
 })
}
// What the clear coat and the flakes do to the light.
const FINISH={
 metallic:{metalness:.55,roughness:.31,clearcoat:1,clearcoatRoughness:.03,envMapIntensity:1.15},gloss:{metalness:.05,roughness:.42,clearcoat:1,clearcoatRoughness:.02,envMapIntensity:1.1},
 pearl:{metalness:.42,roughness:.30,clearcoat:1,clearcoatRoughness:.03,envMapIntensity:1.2},satin:{metalness:.35,roughness:.46,clearcoat:.35,clearcoatRoughness:.38,envMapIntensity:1},
 matt:{metalness:.05,roughness:.78,clearcoat:.001,clearcoatRoughness:.9,envMapIntensity:.85},vinyl:{metalness:.05,roughness:.45,clearcoat:.45,clearcoatRoughness:.16,envMapIntensity:1},
 carbon:{metalness:.1,roughness:.40,clearcoat:1,clearcoatRoughness:.03,envMapIntensity:1.1}}
const PATTERNS=['plain','stripes','offset','split','fade','flash'],BLANK=new T.DataTexture(new Uint8Array(4),1,1);BLANK.needsUpdate=true
// Colours look lighter under a clear coat in the sun than on a screen, so they are mixed darker.
function tone(color){const c=new T.Color(color),h=c.getHSL({});return c.setHSL(h.h,Math.min(1,h.s*1.05),h.s<.15?h.l*.82:Math.min(h.l*.68,.42))}
export class Livery{
 // Materials for one car. Paint, lamps and glass differ from the source file.
 constructor(color,paint=null){this.team=color;this.grime={value:0};this.color=tone(color);this.cache=new Map();this.uniforms={second:{value:new T.Color('#e9ebee')},style:{value:new T.Vector4()},signs:{value:BLANK},ink:{value:new T.Vector3()},span:{value:new T.Vector2()}};this.coat(paint)}
 // Puts on the paint of a look: {base, second, finish, pattern, number, name}. Changes show at once, without a new shader.
 coat(paint){
  const p=paint||{},key=JSON.stringify(p);if(key===this.worn)return
  this.worn=key;this.color.copy(tone(p.base||this.team));const u=this.uniforms,light=c=>c.r*.3+c.g*.59+c.b*.11,bare=p.finish==='carbon',ground=bare?0:light(new T.Color(p.base||this.team))
  u.second.value.copy(tone(p.second||(ground>.35?'#17191c':'#f2f3f4')))
  // Signs are cut from white or black film, whichever stands out from the colour they lie on, with an edge in the other: on the doors, behind them and on the tail.
  const over=light(new T.Color(p.second||(ground>.35?'#17191c':'#f2f3f4'))),on=k=>ground+(over-ground)*k>.35?1:0,share={split:[1,1,1],fade:[.55,.93,1]}[p.pattern]||[0,0,0]
  u.ink.value.set(...share.map(on))
  if(u.signs.value!==BLANK)u.signs.value.dispose();const s=signs(p);u.signs.value=s||BLANK;if(s)u.span.value.set(...s.span)
  u.style.value.set(PATTERNS.indexOf(p.pattern||'plain'),bare?1:p.finish==='pearl'?2:0,p.number!=null?1:0,p.name?1:0);if(this.paint){this.paint.color.copy(this.color);this.polish(p.finish)}
  this.finish=p.finish
 }
 polish(finish){Object.assign(this.paint,FINISH[finish]||FINISH.metallic)}
 get(m){
  if(this.cache.has(m))return this.cache.get(m)
  const n=m.name;let out=m
  if(/^Paint 1/.test(n)){
   out=this.paint=battered(new T.MeshPhysicalMaterial({color:this.color,metalness:.55,roughness:.31,clearcoat:1,clearcoatRoughness:.03,envMapIntensity:1.15}),'paint',this.grime,this.uniforms);this.polish(this.finish)
  }else if(/^Paint 2/.test(n))out=battered(new T.MeshPhysicalMaterial({color:'#08090a',metalness:0,roughness:.45,clearcoat:.35,clearcoatRoughness:.2}),'carbon',this.grime)
  else if(/^Glass/.test(n))out=this.glass=cracked(new T.MeshPhysicalMaterial({color:'#0a0e12',metalness:0,roughness:.02,transparent:true,opacity:.42,envMapIntensity:1.5,side:T.DoubleSide,depthWrite:false}))
  else if(/^Brakelight/.test(n)){out=this.brake=new T.MeshStandardMaterial({color:'#200',emissive:'#ff1408',emissiveIntensity:1.4,side:T.DoubleSide})}
  else if(/^Headlight/.test(n))out=new T.MeshStandardMaterial({color:'#111',emissive:'#e8f2ff',emissiveIntensity:5})
  else if(/^Signal/.test(n))out=new T.MeshStandardMaterial({color:'#210',emissive:'#ff1a08',emissiveIntensity:.9})
  else if(/^Interior 3/.test(n))out=trimmed(new T.MeshStandardMaterial({color:'#2b2d31',roughness:.94}),this.color)
  else if(/^Interior 2/.test(n))out=trimmed(new T.MeshStandardMaterial({color:'#17181b',roughness:.9}),this.color)
  else if(!n){out=m.clone();out.color.set('#101114');out.roughness=.97}   // cage, frames and seals
  else if(m===LINING)out=trimmed(m.clone(),this.color)
  else if(/^Dashboard/.test(n))out=this.dash=m.clone()
  else if(/^Tireside/.test(n))out=new T.MeshStandardMaterial({color:'#0d0d0e',roughness:.75})
  else if(/^Lamp$/.test(n))out=new T.MeshStandardMaterial({color:'#fff',emissive:'#eef5ff',emissiveIntensity:7})
  else if(/^Rim2/.test(n))out=new T.MeshStandardMaterial({color:'#b9bec4',metalness:.95,roughness:.22})
  else if(/^Rim1/.test(n))out=new T.MeshStandardMaterial({color:'#1a1c1f',metalness:.8,roughness:.38})
  else if(/^Brake$/.test(n))out=new T.MeshStandardMaterial({color:'#d8b400',metalness:.2,roughness:.4})
  this.cache.set(m,out);return out
 }
}
/* ---------- cabin ---------- */
// Trim of a racing car: brushed microfibre above, bare carbon below on the doors, a stitched edge in the team colour between them.
// Little of the sky reaches the footwells, so they are darker than the top of the dashboard.
const CABIN=`
float weave(vec2 p){vec2 c=floor(p),f=fract(p)-.5;float over=step(2.,mod(c.x+c.y,4.));return mix(.62+.38*cos(f.x*2.6),.24+.30*cos(f.y*2.6),over);}`
function trimmed(m,accent){
 m.onBeforeCompile=s=>{
  s.uniforms.thread={value:accent}
  s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nvarying vec3 vSpot;').replace('#include <begin_vertex>','#include <begin_vertex>\nvSpot=position;')
  s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\nvarying vec3 vSpot;uniform vec3 thread;uniform vec4 nearRoad,nearAt;'+NOISE+CABIN)
   .replace('#include <color_fragment>',`#include <color_fragment>
vec3 p=vSpot;bool fine=nearRoad.w>.5;   // plain on Low
float size=length(fwidth(p)),near_=smoothstep(.004,.0008,size),wall=smoothstep(.50,.56,abs(p.x));
// The pile lies this way and that where hands have brushed it.
float cloth=.95,twill=.62;
if(fine)cloth=(.74+.21*n1(p.xz*9.+p.y*7.)+.21*n1(p.zy*23.+p.x*5.))*mix(1.,.72+.56*n1(p.zy*vec2(700.,1100.)+p.x*500.),near_);
float seamAt=.655+.10*smoothstep(1.0,1.7,p.z),low=wall*smoothstep(.0015,-.0015,p.y-seamAt)*step(.85,p.z)*step(p.y,1.);
if(fine)twill=mix(.62,weave(p.zy*230.),smoothstep(.0030,.0010,size));
diffuseColor.rgb=mix(diffuseColor.rgb*cloth,vec3(.030,.031,.034)*(.45+.95*twill),low);
if(fine){float d=p.y-seamAt,stitch=wall*step(.85,p.z)*(smoothstep(.0016,.0008,abs(d-.010))*step(.35,fract(p.z*95.)));
diffuseColor.rgb=mix(diffuseColor.rgb,thread*.8,stitch*near_);diffuseColor.rgb*=1.-.6*wall*step(.85,p.z)*smoothstep(.0045,.0,abs(d));}
float open=mix(.22,1.,smoothstep(.10,.84,p.y))*mix(1.,.62,smoothstep(.95,1.10,p.y));`)
   .replace('#include <roughnessmap_fragment>','#include <roughnessmap_fragment>\nroughnessFactor=mix(roughnessFactor,.30,low);')
   // Microfibre is brightest where it is seen along the surface.
   .replace('#include <lights_fragment_end>',`#include <lights_fragment_end>
reflectedLight.indirectDiffuse*=open;reflectedLight.indirectSpecular*=open*mix(.35,1.,low);reflectedLight.directSpecular*=mix(.15,.35,low);
if(nearAt.w>.5)reflectedLight.indirectDiffuse+=diffuseColor.rgb*(.22+.55*max(0.,normal.z));   // the light through the windows, without a lamp
if(nearRoad.w>.5){float rim=1.-abs(dot(normalize(vViewPosition),normal));reflectedLight.indirectDiffuse*=1.+(1.-low)*1.1*rim*rim*rim;}`)
 }
 m.customProgramCacheKey=()=>'cabin';return hazy(m)
}
/* ---------- damage ---------- */
const NOISE=`
float h1(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
float n1(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+vec2(1,1)),f.x),f.y);}`
const marked=(m,key,edit)=>{
 m.onBeforeCompile=s=>{
  s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nattribute float harm;varying float vHarm;varying vec3 vSpot;').replace('#include <begin_vertex>','#include <begin_vertex>\nvHarm=harm;vSpot=position;')
  s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\nvarying float vHarm;varying vec3 vSpot;\n'+NOISE);edit(s)
 }
 hazy(m);m.customProgramCacheKey=()=>'marked '+key;return m
}
// Pattern and signs, placed on the car in metres: vPaint is the point on the undamaged car where the garage draws parts one by one.
const LIVERY=`
uniform vec3 second,ink;uniform vec2 span;uniform vec4 style;float film_=0.;uniform sampler2D signs;varying vec3 vPaint,vSide;
float weft(vec3 p,vec3 n){vec3 a=abs(n);vec2 q=(a.x>=a.y&&a.x>=a.z?p.zy:a.y>=a.z?p.xz:p.xy)*200.,c=floor(q),f=fract(q)-.5;float w=max(length(fwidth(q)),0.),over=step(2.,mod(c.x+c.y,4.));
 return mix(.62,mix(.55+.45*cos(f.x*2.6),.22+.30*cos(f.y*2.6),over),smoothstep(1.1,.35,w));}
float within(float d){return smoothstep(-.5,.5,d/max(fwidth(d),1e-5));}
// d: metres right and up from the middle of the sign. The canvas is 'tall' metres high, and the sign sits at height v0 between low and high.
vec4 sign_(vec3 at,vec2 d,float tall,float v0,float low,float high){vec2 uv=vec2(.5+d.x/tall*.75,v0+d.y/tall),e=step(vec2(0.,low),uv)*step(uv,vec2(1.,high));return texture2D(signs,uv)*e.x*e.y;}
// Narrow stripes stop around a sign: 1 inside its frame.
float frame(vec2 d,float tall,float w,float h){vec2 q=vec2(w*tall/.75*1.,h*tall)-abs(d);return within(min(q.x,q.y));}
vec3 livery(vec3 base,vec3 at,vec3 n,float facing){
 float k=style.x,s=0.;vec3 c=base;
 if(style.y>.5&&style.y<1.5)c=vec3(.017,.018,.020)*(.35+1.5*weft(at,n));
 if(style.y>1.5){float g=1.-clamp(facing,0.,1.);c=mix(c,mix(c.brg*1.15+.03,second,.45),.75*g*g)+c*.10*(1.-g);}
 float side=smoothstep(.62,.80,abs(at.x));
 if(k>.5&&k<1.5)s=within(.092-abs(abs(at.x)-.155));
 else if(k>1.5&&k<2.5)s=within(.12-abs(at.x-.34));
 else if(k>2.5&&k<3.5)s=within(.10-(at.z-(at.y-.5)*.75));
 else if(k>3.5&&k<4.5)s=smoothstep(1.7,-1.6,at.z+.10*sin(at.y*4.));
 else if(k>4.5)s=side*step(.35,abs(n.x))*within(.012+.052*clamp((1.75-at.z)/3.4,0.,1.)-abs(at.y-.665-.035*at.z));
 // Signs: the number on the doors, the name behind them and on the tail. They run to the right for whoever stands in front of the panel.
 vec4 m=vec4(0.);float dark=0.,gap=0.;bool band=k>.5&&k<2.5||k>4.5;
 if(style.z+style.w>.5){
  float l=sign(at.x);vec2 d;
  if(abs(n.x)>.4&&abs(at.x)>.8){
   if(style.z>.5&&at.z>-.62){d=vec2(-l*(at.z+.06),at.y-.705);m=sign_(at,d,.50,.651,.34,1.);dark=ink.x;gap=frame(d,.50,span.x,.22);}
   if(style.w>.5&&at.z<-.62){d=vec2(-l*(at.z+1.30),at.y-.885);m=sign_(at,d,.36,.161,0.,.33);dark=ink.y;gap=frame(d,.36,span.y,.125);}
  }
  if(n.z<-.35&&style.w>.5){d=vec2(-at.x,at.y-.660);m=sign_(at,d,.62,.161,0.,.33);dark=ink.z;gap=frame(d,.62,span.y,.125);}
 }
 c=mix(c,second,band?s*(1.-gap):s);
 vec3 black=vec3(.003),white=vec3(.80,.82,.84);
 c=mix(c,mix(black,white,dark),m.g);c=mix(c,mix(white,black,dark),m.r);film_=max(m.r,m.g);
 return c;
}`
// Scraped paint: long scratches first, then primer, then bare torn material. Earth thrown up by the wheels dries on the lower body.
function battered(m,kind,grime,look=null){return marked(m,kind,s=>{
 s.uniforms.grime=grime
 if(look){
  Object.assign(s.uniforms,look)
  s.vertexShader=s.vertexShader.replace('varying vec3 vSpot;','varying vec3 vSpot,vPaint,vSide;\n#ifdef USE_BATCHING\nattribute vec3 spot;\n#endif').replace('vSpot=position;','vSpot=position;vSide=normal;\n#ifdef USE_BATCHING\nvPaint=spot;\n#else\nvPaint=position;\n#endif')
 }
 s.fragmentShader=s.fragmentShader.replace('void main() {','uniform float grime;float soil=0.;'+AROUND+'\nvoid main() {').replace('#include <color_fragment>',`#include <color_fragment>
float scrape=0.;if(vHarm>.01){vec3 p=vSpot;float grain=.55*n1(p.zy*vec2(2.,95.))+.30*n1(p.zy*vec2(5.,260.)+p.x*3.)+.15*n1(p.xz*40.),flake=n1(p.zy*26.+p.x*17.)*.6+n1(p.zy*70.)*.4;
scrape=smoothstep(.0,.10,vHarm-grain*.62-.03);float bare=smoothstep(.0,.08,vHarm-flake*.85-.42);
diffuseColor.rgb=mix(diffuseColor.rgb,${kind==='paint'?'vec3(.24,.24,.235)':'vec3(.10,.10,.105)'},scrape*.8);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.028,.029,.031)*(1.+1.5*n1(p.zy*vec2(180.,180.))),bare);diffuseColor.rgb*=1.-.35*smoothstep(.1,.7,vHarm);}
if(grime>.01){vec3 p=vSpot;float low=smoothstep(1.02,.22,p.y),thrown=exp(-pow((abs(p.z+.05)-.95)/.42,2.))*smoothstep(.55,.95,abs(p.x)),flecks=n1(p.zy*vec2(70.,95.)+p.x*41.)*.5+n1(p.zy*vec2(190.,260.)+p.x*90.)*.5,film=low*(.35+.65*n1(p.zy*vec2(3.,7.)+p.x*2.));
soil=clamp(grime*(.80*film+.40*thrown)+.85*smoothstep(.60,.36,flecks+.62-grime*(.22*low+.55*thrown+.16*low*low)),0.,.94);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.185,.150,.105)*(.72+.5*flecks),soil);}`)
  .replace('#include <roughnessmap_fragment>','#include <roughnessmap_fragment>\nroughnessFactor=mix(roughnessFactor,.78,max(scrape,soil));')
  .replace('#include <metalnessmap_fragment>','#include <metalnessmap_fragment>\nmetalnessFactor*=1.-soil;')
  .replace('#include <lights_physical_fragment>','#include <lights_physical_fragment>\nmaterial.clearcoat*=1.-max(scrape,soil);')
  .replace('#include <lights_fragment_maps>',`#include <lights_fragment_maps>
#if defined(USE_CLEARCOAT)&&defined(USE_FOG)
if(nearRoad.w>.5)clearcoatRadiance=around(clearcoatRadiance,cameraPosition+vHaze,inverseTransformDirection(reflect(-geometryViewDir,geometryClearcoatNormal),viewMatrix),material.clearcoatRoughness);
#endif`)
 // Last, so that it stands before the scrapes and the dirt: those go through the pattern and the signs.
 if(look)s.fragmentShader=s.fragmentShader.replace('void main() {',LIVERY+'\nvoid main() {').replace('#include <color_fragment>','#include <color_fragment>\ndiffuseColor.rgb=livery(diffuseColor.rgb,vPaint,normalize(vSide),abs(dot(normalize(vNormal),normalize(vViewPosition))));')
   .replace('#include <roughnessmap_fragment>','#include <roughnessmap_fragment>\nroughnessFactor=mix(roughnessFactor,.62,film_);').replace('#include <metalnessmap_fragment>','#include <metalnessmap_fragment>\nmetalnessFactor*=1.-film_;')
   .replace('#include <lights_physical_fragment>','#include <lights_physical_fragment>\nmaterial.clearcoat*=1.-.94*film_;')
})}
// Laminated glass stays in place and clear: cracks run out from the blow, broken rings join them, and only the centre is crushed white.
// `web` is the place on the pane as seen from the blow, in metres. Above 1.5 the pane was tempered glass, which is gone at once.
const RAYS=(count,reach,seed)=>`{float n=${count}.,k0=floor(a/6.28318*n);for(int j=-1;j<=1;j++){float k=mod(k0+float(j)+n,n),h=h1(vec2(k,${seed}.)),g=h1(vec2(k,${seed+7}.)),t=(k+.5+.75*(h-.5))/n*6.28318+.018*sin(r*(9.+14.*g)+h*40.)/(1.+5.*r)+.05*(g-.5)*r,d=abs(sin(a-t))*r;
  if(cos(a-t)>0.)line=max(line,(1.-smoothstep(w*.35,w,d))*step(r,${reach}*(.35+1.1*g)));}}`
function cracked(m){m=marked(m,'glass',s=>{
 s.vertexShader=s.vertexShader.replace('attribute float harm;','attribute float harm;attribute vec2 web;varying vec2 vWeb;').replace('vHarm=harm;','vHarm=harm;vWeb=web;')
 s.fragmentShader=s.fragmentShader.replace('varying float vHarm;','varying float vHarm;varying vec2 vWeb;').replace('#include <color_fragment>',`#include <color_fragment>
if(vHarm>1.5)discard;
if(vHarm>.01){float r=length(vWeb),a=atan(vWeb.y,vWeb.x)+3.14159,px=max(length(fwidth(vWeb))*.8,.0004),w=max(px,.0012),line=0.,reach=.12+vHarm*1.9;
 ${RAYS(19,'reach',3)}${RAYS(47,'reach*.28',11)}
 float s=floor(a/6.28318*19.),m=floor(log(max(r,.012)/.03)/.42);
 for(int j=0;j<=1;j++){float q=m+float(j),h=h1(vec2(s,q+5.)),ring=.03*exp(.42*(q+.55*(h1(vec2(q,9.))-.5)+.16*(h-.5)));line=max(line,(1.-smoothstep(w*.35,w,abs(r-ring)))*step(.42,h)*step(r,reach*.62)*.85);}
 float centre=1.-smoothstep(.015,.055+.05*vHarm,r),show=line*min(1.,.0012/px+.25)*(1.-.45*smoothstep(0.,reach,r));
 show=max(show,centre*(.35+.35*h1(floor(vWeb*260.))));diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.78,.84,.84),show);diffuseColor.a=max(diffuseColor.a+.03*vHarm,show*.8);}`)
});return m}
// A car's own copy of a shared shape.
export function own(from){const g=from.clone();g.userData.ranges=from.userData.ranges;if(!g.attributes.harm)g.setAttribute('harm',new T.BufferAttribute(new Float32Array(g.attributes.position.count),1));return g}
const wrinkle=(x,y,z)=>noise(x*7+31,y*9+z*5)+.5*noise(x*19,z*17+y*13+4)-.75
// One blow: p contact point, n inward direction, depth in metres, all in model space.
// Material ahead of the contact plane is flattened; behind it the crush fades over the crumple length.
// The cell around the seats is far stiffer than the nose and tail. Each blow adds to the ones before.
// Parts that were renewed after a blow do not show it: b.spare holds their ids.
const spared=new WeakMap()
function mask(from,ids){
 const has=from.userData.ranges;if(!ids?.size||!has||![...ids].some(i=>has.has(i)))return null
 let by=spared.get(from);if(!by)spared.set(from,by=new Map());let m=by.get(ids);if(m)return m
 m=new Uint8Array(from.attributes.position.count);const I=from.index.array;for(const i of ids)for(const [s,c] of has.get(i)||[])for(let k=s;k<s+c;k++)m[I[k]]=1
 by.set(ids,m);return m
}
// How far a blow moves the point x,y,z: o gets the shift, and in w the share of the scraping.
export function press(b,x,y,z,o){
 const {p,n,depth,radius:R}=b,L=.55+depth*2.2,dx=x-p.x,dy=y-p.y,dz=z-p.z,t=dx*n.x+dy*n.y+dz*n.z;if(t>L)return false
 // Rails and other cars are long: a blow from the side or the front reaches further along the car than up and down.
 const along=dx*n.z-dz*n.x,side=dx*dx+dy*dy+dz*dz-t*t-(n.y*n.y<.25?along*along*.68:0);if(side>R*R*3.9)return false
 const f=Math.exp(-side/(R*R)),near=t<0?1:(1-t/L)**1.6;o.x=o.y=o.z=0;o.w=f*near
 if(depth>.004){
  const cell=1-.78*smooth(1.25,.75,Math.abs(z+.1))*smooth(.25,.45,y),w=wrinkle(x,y,z),push=cell*f*(depth*near*(1+.55*w)+Math.max(0,-t)*Math.min(1,depth*5)*.75),fold=cell*f*near*depth*.16*Math.sin(t*23+w*5)
  o.x=n.x*push+fold*n.z;o.y=n.y*push-cell*f*near*depth*.18+fold*.8;o.z=n.z*push-fold*n.x
 }
 return true
}
const step=new T.Vector4()
export function crush(g,from,b,glass=false){
 const box=from.boundingBox||(from.computeBoundingBox(),from.boundingBox);if(box.distanceToPoint(b.p)>b.radius*(b.n.y*b.n.y<.25?3.5:2)+.3||glass&&b.depth<=.004)return g
 if(g===from)g=own(from)
 const P=g.attributes.position,X=P.array,O=from.attributes.position.array,H=g.attributes.harm.array,hit=new Uint8Array(H.length),spare=mask(from,b.spare);let any=false
 for(let i=0,k=0;i<H.length;i++,k+=3){
  // Judged from where earlier blows have left the metal, so that a second hit in one place flattens and does not add up. Nothing moves further than 0.8 m.
  if(spare?.[i]||!press(b,X[k],X[k+1],X[k+2],step))continue
  const x=X[k]+step.x-O[k],y=X[k+1]+step.y-O[k+1],z=X[k+2]+step.z-O[k+2],most=Math.min(1,.8/Math.hypot(x,y,z));X[k]=O[k]+x*most;X[k+1]=O[k+1]+y*most;X[k+2]=O[k+2]+z*most;if(!glass)H[i]=Math.min(1,H[i]+step.w*(b.scrape+b.depth*2.1));hit[i]=1;any=true
 }
 if(!any)return g
 g.attributes.harm.needsUpdate=true
 if(b.depth>.004){
  // New normals for the crushed part only.
  P.needsUpdate=true;const N=g.attributes.normal.array,I=g.index?.array,n=I?I.length:H.length
  for(let i=0;i<H.length;i++)if(hit[i])N[i*3]=N[i*3+1]=N[i*3+2]=0
  for(let k=0;k<n;k+=3){
   const a=I?I[k]:k,b=I?I[k+1]:k+1,c=I?I[k+2]:k+2;if(!hit[a]&&!hit[b]&&!hit[c])continue
   const ux=X[b*3]-X[a*3],uy=X[b*3+1]-X[a*3+1],uz=X[b*3+2]-X[a*3+2],vx=X[c*3]-X[a*3],vy=X[c*3+1]-X[a*3+1],vz=X[c*3+2]-X[a*3+2],nx=uy*vz-uz*vy,ny=uz*vx-ux*vz,nz=ux*vy-uy*vx
   if(hit[a]){N[a*3]+=nx;N[a*3+1]+=ny;N[a*3+2]+=nz}if(hit[b]){N[b*3]+=nx;N[b*3+1]+=ny;N[b*3+2]+=nz}if(hit[c]){N[c*3]+=nx;N[c*3+1]+=ny;N[c*3+2]+=nz}
  }
  for(let i=0;i<H.length;i++)if(hit[i]){const k=i*3,l=Math.hypot(N[k],N[k+1],N[k+2])||1;N[k]/=l;N[k+1]/=l;N[k+2]/=l}
  g.attributes.normal.needsUpdate=true
 }
 return g
}

/* ---------- a car on the track ---------- */
const ZONE=[[.80,.55,1.75],[-.80,.55,1.75],[.85,.55,-1.65],[-.85,.55,-1.65]]
const m4=new T.Matrix4(),v3=new T.Vector3(),q4=new T.Quaternion(),turnBack=new T.Quaternion()
const wheelJoint=j=>j>=48&&j<56?(j-48)%4:-1   // wheel and hub joints of joints.def
export class RaceCar{
 constructor(rooms,color,look=STANDARD){
  this.root=new T.Group();this.tilt=new T.Group();this.root.add(this.tilt);this.root.rotation.order=this.tilt.rotation.order='YXZ'
  this.rooms=rooms;this.look=look;this.livery=new Livery(color,look.paint);this.spin=[0,0,0,0];this.off=[false,false,false,false];this.loose=[false,false,false,false]
  this.fresh();this.models=rooms.kits.map((k,i)=>this.assemble(k,!i))
  this.felt={right:0,ahead:0,vx:0,vz:0};this.free=[];this.adrift=new Map()
  const shade=this.shade=new T.Mesh(RaceCar.shadowShape,RaceCar.shadowPaint);shade.position.set(0,.05,.09);shade.rotation.x=-Math.PI/2;shade.renderOrder=1;this.root.add(shade)
 }
 fresh(){
  this.blows=dentsOf(this.look,this.rooms.kits[0]);this.motorless=false;this.known=[0,0,0,0];this.flap={};this.deep=new Map()
  for(const b of this.blows)this.knew(b)
 }
 knew({p,depth}){const zone=(p.z<0?2:0)+(p.x<0?1:0);this.known[zone]=Math.max(this.known[zone],Math.min(1,depth*2.6))}
 mesh(part,parent,detail){
  const m=new T.Mesh(part.g,this.livery.get(part.m));m.castShadow=!/^Glass|^Interior|^Floor|^Dash|^Lining/.test(part.m.name);m.receiveShadow=detail;parent.add(m);m.userData.source=part.g;m.userData.rigid=part.rigid;m.userData.kind=part.m.name;return m
 }
 assemble(kit,detail){
  const g=new T.Group(),body=new T.Group();g.add(body);g.position.y=-kit.low
  const panels=this.rooms.body(this.look,detail).map(p=>this.mesh(p,body,detail))
  const wheels=kit.wheels.map((w,i)=>{
   const steer=new T.Group(),spin=new T.Group(),stay=new T.Group();steer.position.copy(w.c);steer.add(spin);stay.visible=false;g.add(steer,stay)
   const made={steer,spin,stay,home:w.c,kit:w};this.corner(made,i,detail);return made
  })
  let column
  if(kit.steer){const base=new T.Group();base.applyMatrix4(kit.steer.matrix);column=new T.Group();base.add(column);kit.steer.parts.forEach(p=>this.mesh(p,column,detail));body.add(base)}
  const driver=detail&&column?new Driver(this.livery.color,column,g):null
  this.tilt.add(g);return {g,body,panels,wheels,column,driver,kit,detail,done:0}
 }
 // The wheel, tyre, disc and caliper of one corner: one mesh that turns and one that does not.
 corner(w,i,detail){
  for(const o of [w.spin,w.stay,w.steer])for(const m of o.children.slice())if(m.isMesh)o.remove(m)
  const gone=this.loose[i],c='.'+CORNERS[i],look=gone?{...this.look,off:this.look.off.filter(x=>!x.endsWith(c))}:this.look,made=this.rooms.corner(look,i,detail,gone==='wheel')
  if(!made){for(const p of w.kit.spin)this.mesh(p,w.spin,detail);for(const p of w.kit.still)this.mesh(p,w.steer,detail);return}
  const spin=made.spin&&this.mesh({g:made.spin,m:PARTS},w.spin,detail),still=made.still&&this.mesh({g:made.still,m:PARTS},gone?w.stay:w.steer,detail)
  w.disc=gone==='wheel'?still:spin;w.hot=null
 }
 // Put on another look. A race takes parts off the car as it is; anything else builds the car anew.
 dress(look,at,state,racing){
  const old=this.look;if(look===old)return
  this.look=look;this.livery.coat(look.paint)
  const plain=l=>JSON.stringify([l.variant,l.set,l.paint?.rims,l.paint?.calipers]),worse=(i,h)=>look.off.includes(i)||look.harm[i]&&look.harm[i][1]>=h[1]
  if(!racing||plain(old)!==plain(look)||!old.off.every(i=>look.off.includes(i))||!Object.entries(old.harm).every(([i,h])=>worse(i,h))){this.rebuild();return}
  const gone=look.off.filter(i=>!old.off.includes(i));if(gone.length)this.tear(gone,at,state)
  for(const id in look.harm)if(glassHarm(id,look.harm[id])!==glassHarm(id,old.harm[id]))for(const m of this.models)for(const p of m.panels)if(/^Glass/.test(p.userData.kind)&&p.geometry.userData.ranges.has(id)){if(p.geometry===p.userData.source)p.geometry=own(p.geometry);glaze(p.geometry,id,glassHarm(id,look.harm[id]),this.blows)}
  for(let i=0;i<4;i++){const c='.'+CORNERS[i],seen=l=>JSON.stringify([l.harm['rim'+c],l.harm['tyre'+c],l.off.filter(x=>x.endsWith(c))]);if(seen(old)!==seen(look))for(const m of this.models)this.corner(m.wheels[i],i,m.detail)}
 }
 rebuild(){
  this.fresh();this.loose.fill(false)
  for(const m of this.models){
   for(const p of m.panels){if(p.geometry!==p.userData.source)p.geometry.dispose();p.removeFromParent()}
   for(const o of m.body.children.slice())if(o.userData.flap)m.body.remove(o)
   m.panels=this.rooms.body(this.look,m.detail).map(p=>this.mesh(p,m.body,m.detail));m.done=0;m.wheels.forEach((w,i)=>{w.stay.visible=false;this.corner(w,i,m.detail)})
  }
 }
 // Cuts parts out of a model as they are now. Returns their meshes.
 take(m,ids){
  const out=[]
  for(const p of m.panels.slice()){
   const has=p.geometry.userData.ranges;if(!has||!ids.some(i=>has.has(i)))continue
   if(p.geometry===p.userData.source)p.geometry=own(p.geometry)
   const c=cut(p,ids),mesh=new T.Mesh(c.geometry,c.material);mesh.castShadow=p.castShadow;mesh.receiveShadow=true;mesh.userData.source=c.source;mesh.userData.rigid=p.userData.rigid;mesh.userData.kind=p.userData.kind;out.push(mesh)
   if(!p.geometry.index.count){p.removeFromParent();p.geometry.dispose();m.panels.splice(m.panels.indexOf(p),1)}
  }
  return out
 }
 // Parts leave the car. What one joint held flies as one piece, with everything that hung on it.
 tear(gone,at,state){
  const left=new Set(gone.filter(i=>!/^(rim|tyre|disc|bell|hub|caliper|pad_)/.test(i))),broken=(state.lost||[]).filter(j=>this.rooms.joined[j]?.some(i=>left.has(i))),near=this.models[0],groups=[]
  for(const j of broken){
   const seeds=this.rooms.joined[j].filter(i=>left.has(i)),others=new Set(broken.filter(k=>k!==j).flatMap(k=>this.rooms.joined[k])),free=new Set([...left].filter(i=>!others.has(i)||seeds.includes(i)))
   const ids=[...new Set(seeds.flatMap(s=>this.rooms.hanging(s,free)))];if(ids.length){groups.push([j,ids]);for(const i of ids)left.delete(i)}
  }
  for(const i of [...left].filter(i=>!this.rooms.parts.get(i)?.needs?.some(n=>left.has(n)))){const ids=this.rooms.hanging(i,left).filter(x=>left.has(x));if(ids.length){groups.push([null,ids]);for(const x of ids)left.delete(x)}}
  const opened=['front_clam','rear_clam'].some(i=>gone.includes(i))
  for(const [j,ids] of groups){
   const key=Object.keys(FLAP).find(k=>ids.includes(FLAP[k])&&this.flap[k]),meshes=this.take(near,ids);this.take(this.models[1],ids)
   if(!meshes.length)continue
   const box=new T.Box3(),outer=new T.Group(),inner=new T.Group();for(const m of meshes){m.geometry.computeBoundingBox();box.union(m.geometry.boundingBox);inner.add(m)}
   const c=box.getCenter(new T.Vector3());inner.position.copy(c).negate();outer.add(inner);near.body.add(outer)
   if(key){const f=this.flap[key];f.pivot.add(outer);outer.position.copy(c).sub(f.pivot.position);f.pivot.updateWorldMatrix(true,false)}else outer.position.copy(c)
   outer.updateWorldMatrix(true,true);const piece=this.release(outer,at,state);if(j!==null&&piece)this.adrift.set(j,{outer,inner,piece})
  }
  for(const [k,f] of Object.entries(this.flap))if(gone.includes(FLAP[k])){f.pivot.removeFromParent();delete this.flap[k]}
  if(opened){
   // The parts underneath took the same blows.
   for(const p of this.rooms.beneath(this.look,true,gone.filter(i=>/_clam$/.test(i)))){const m=this.mesh(p,near.body,true);for(const b of this.blows.slice(0,near.done))this.shove(m,near.kit,b);near.panels.push(m)}
   if(this.motorless)this.take(near,this.rooms.motor)
   this.take(near,['#dummy'])
  }
 }
 // World position of a wheel hub, or null once the wheel has left the car.
 hub(i,out){const w=this.models[this.near?0:1].wheels[i];return this.off[i]&&!this.rel?null:out.setFromMatrixPosition(w.steer.matrixWorld)}
 // What the people inside feel, m/s² to the right and forward. A hard knock can fall between two states,
 // so a sudden change of velocity counts as well.
 feel(state,at,dt){
  const h=Math.atan2(at.tz,at.tx)+state.yaw,vx=state.vx,vz=state.vz,f=this.felt
  f.right=state.ay??state.roll??0;f.ahead=state.ax??state.pitch??0
  const gx=vx-f.vx,gz=vz-f.vz,jump=Math.sqrt(gx*gx+gz*gz);f.vx=vx;f.vz=vz
  if(jump>Math.max(.9,45*dt)&&jump<45&&dt>0){const k=Math.min(1/dt,400/jump);f.ahead=(gx*Math.cos(h)+gz*Math.sin(h))*k;f.right=(gz*Math.cos(h)-gx*Math.sin(h))*k}
 }
 set(state,at,dt,distance){
  this.feel(state,at,dt)
  const r=this.root,near=this.near=distance<34,m=this.models[near?0:1],pose=state.pose?.length>=7?state.pose:null,rel=pose&&state.wheels?.length>=28?state.wheels:null
  this.rel=rel;this.models[0].g.visible=near;this.models[1].g.visible=!near;this.v=state.v
  if(pose){
   // The chassis origin is on the ground plane midway between the axles.
   r.rotation.order='XYZ';r.quaternion.set(pose[4],pose[5],pose[6],pose[3]).normalize();r.position.set(pose[0],pose[1]+(state.lift||0),pose[2])   // lift: on the jacks of the crew
   this.tilt.rotation.set(0,0,0)
  }else{
   r.rotation.order='YXZ';r.position.set(at.x,at.y+.03,at.z);r.rotation.set(-Math.atan(at.slope),Math.atan2(at.tx,at.tz)-state.yaw,0)
   this.tilt.rotation.set(clamp(-(state.pitch||0)*.0028,-.035,.045),0,clamp(-(state.roll||0)*.0032,-.05,.05))
  }
  for(const k of this.models)k.g.position.z=pose?-k.kit.mid:0
  const rest=pose?null:state.stance;this.tilt.position.y=rest?((rest.ride_front??.0548)+(rest.ride_rear??.0537)-.1085)/2:0;if(rest)this.tilt.rotation.x+=((rest.ride_rear??.0537)-(rest.ride_front??.0548)+.0011)/2.8
  if(rel&&state.lost)for(const j of state.lost){const i=wheelJoint(j);if(i>=0&&!this.loose[i])this.unhook(i,j<52?'wheel':'hub')}
  this.shade.visible=!pose||!state.on_roof&&Math.abs(r.position.y-at.y)<.35
  const bent=k=>corner(state,k)
  for(let i=0;i<4;i++){
   const w=m.wheels[i],speed=state.spin?.length===4?state.spin[i]:state.v/.343*(state.locked>i&&i<2?0:1);this.spin[i]=(this.spin[i]+speed*dt)%(Math.PI*2)
   w.spin.rotation.x=this.spin[i];w.steer.visible=!!rel||!this.off[i]
   if(rel){
    const k=i*3,q=12+i*4,mid=m.kit.mid,low=m.kit.low
    w.steer.position.set(rel[k],rel[k+1]+low,rel[k+2]+mid);w.steer.quaternion.set(rel[q+1],rel[q+2],rel[q+3],rel[q]).normalize()
   }else{const b=bent(i),f=b>.35?b:0;w.steer.position.copy(w.home);const s=i%2?1:-1,stand=state.stance,tilt=(stand?.camber?.[i]||0)/57.3,toe=(stand?.toe?.[i]||0)/57.3;w.steer.rotation.set(0,(i<2?-clamp(state.steering,-.6,.6):0)-s*.35*f+s*toe,s*.25*f+s*tilt,'YXZ')}
   const T_=state.discs?.[i],e=T_>480?clamp((T_-480)/420,0,1):0,earth=state.soil_cover?.[i]||0
   if(near&&w.disc&&(e||earth>.02||w.hot)){if(!w.hot)w.disc.material=w.hot=hotMaterial();w.hot.heat.setRGB(1.5*e*Math.sqrt(e),.24*e*e*e,.012*e*e*e);w.hot.soil.value=earth}   // dull red at 550 °C, orange near 850
  }
  if(m.column)m.column.rotation.y=(m.driver?m.driver.level:.26)-state.steering*RATIO
  if(m.driver&&distance<22)m.driver.pose(state,dt,RaceCar.calm,this.felt)
  if(this.livery.brake)this.livery.brake.emissiveIntensity=state.brake>.04?9:1.4
  r.updateMatrixWorld(true)
  if(rel)for(let i=0;i<4;i++)if(!this.loose[i]){const s=m.wheels[i].steer,l=m.wheels[i].last||={position:new T.Vector3(),quaternion:new T.Quaternion()};l.position.copy(s.position);l.quaternion.copy(s.quaternion)}
  this.wear(state,dt);this.swing(state,dt,at)
  // Wheels beside the road throw earth and grass on the body; rain washes it off slowly.
  const soil=this.livery.grime,wide=state.surface?state.surface.reduce((n,x)=>n+(x>=1.5?1:0),0):state.offroad||0
  if(wide)soil.value=Math.min(1,soil.value+dt*wide*Math.min(1,state.go/20)*.16);else if(soil.value)soil.value=Math.max(0,soil.value-dt*air.wet.value.z*.012)
 }
 // A contact reported by the engine: keep it as a blow in model space.
 strike(point,closing,impulse,other,at,hit){
  if(closing<.5)return
  const k=this.models[0].kit,g=this.models[0].g,n=new T.Vector3();let p
  if(hit?.on){p=new T.Vector3(...hit.on);p.y+=k.low;p.z+=k.mid;n.set(...hit.way)}
  else{
   p=g.worldToLocal(new T.Vector3(...point));const flank=Math.abs(p.x)>.80&&Math.abs(p.z)<1.7
   if(other===-2)n.set(0,1,0)
   else if(other===-1){const side=Math.sign((point[2]-at.z)*at.tx-(point[0]-at.x)*at.tz)||1;n.set(at.tz*side,0,-at.tx*side).transformDirection(m4.copy(g.matrixWorld).invert())}
   else n.set(flank?-Math.sign(p.x):0,0,flank?0:-Math.sign(p.z))
  }
  // Contacts are sampled at discrete times; bring the point back onto the body.
  p.set(clamp(p.x,-1.0,1.0),clamp(p.y,.18,1.12),clamp(p.z,-2.25,2.3))
  // Crumple zones stop a car at about 25 g, which gives the depth for a closing speed. damage.py keeps the same dents for the garage.
  // A hit grows over several states; each adds what the whole hit has gained in depth.
  const v=Math.min(closing,(hit?.impulse??impulse)/1100),whole=(v<2?0:Math.min(.55,v*v/490))*(other===-2?.35:1),had=hit&&this.deep.get(hit.id)||0,depth=Math.max(0,whole-had),scrape=clamp(.10+closing*.045,.1,.6)
  if(hit)this.deep.set(hit.id,Math.max(had,whole))
  this.knew({p,depth})
  // Many small touches in one place are one mark.
  if(depth<.02&&this.blows.some(b=>b.p.distanceToSquared(p)<.09&&b.scrape>=scrape*.6))return
  if(this.blows.length<40)this.blows.push({p,n,depth,radius:.34+depth*.9,scrape})
 }
 wear(state,dt){
  // Damage without a contact in view, for instance after joining a race late: crush that corner.
  this.quiet=state.hits?.length?0:(this.quiet||0)+dt
  if(!state.hits||this.quiet>.6)for(let k=0;k<4;k++){
   const d=corner(state,k);if(d<this.known[k]+.08)continue
   const depth=.36*(d-this.known[k]*.6),[x,y,z]=ZONE[k];this.blows.push({p:new T.Vector3(x,y,z+(k<2?.45:-.45)),n:new T.Vector3(-Math.sign(x)*.45,0,k<2?-.9:.9).normalize(),depth,radius:.42+depth*.8,scrape:.2+.4*d});this.known[k]=d
  }
  // A few milliseconds per frame at most, so a long scrape does not stall the picture.
  const t=performance.now();while(this.bend()&&performance.now()-t<6);
 }
 // Applies the next blow to the model in view, or else to the other one.
 bend(){
  const seen=this.models[this.near?0:1],m=seen.done<this.blows.length?seen:this.models[this.near?1:0];if(m.done>=this.blows.length)return false
  const b=this.blows[m.done++];for(const p of m.panels){if(p.userData.rigid){this.shove(p,m.kit,b);continue}const g=crush(p.geometry,p.userData.source,b,/^Glass/.test(p.userData.kind));if(g!==p.geometry)p.geometry=g}
  return true
 }
 // Castings and tanks do not fold: a blow pushes each of them back as a whole.
 shove(mesh,kit,b){
  let g=mesh.geometry;const {n}=b
  for(const [id,ranges] of g.userData.ranges){
   const push=shoved(b,this.rooms.parts.get(id),kit);if(!push)continue
   if(g===mesh.userData.source)g=mesh.geometry=own(g)
   const X=g.attributes.position.array,I=g.index.array;for(const [s,k] of ranges)for(let i=s;i<s+k;i++){const v=I[i]*3;X[v]+=n.x*push;X[v+1]+=n.y*push;X[v+2]+=n.z*push}
   g.attributes.position.needsUpdate=true
  }
 }
 // A wheel that has left keeps its place in the engine's report; what does not turn stays behind on the car.
 unhook(i,how){
  this.loose[i]=how;for(const m of this.models){const w=m.wheels[i];w.stay.position.copy(w.last?.position||w.home);if(w.last)w.stay.quaternion.copy(w.last.quaternion);w.stay.visible=true;this.corner(w,i,m.detail)}
 }
 // The bonnet and doors break their latches when they are cracked or their corner is crushed, then hang on their hinges in the wind.
 // They leave the car only when the assembly says that they were torn off.
 swing(state,dt,at){
  const hurt=k=>this.look.harm[FLAP[k]]?.[1]||0,front=Math.max(corner(state,0),corner(state,1)),left=Math.max(corner(state,0)*.8,corner(state,2)*.8),right=Math.max(corner(state,1)*.8,corner(state,3)*.8)
  for(const k in FLAP){
   let f=this.flap[k];const hood=k==='hood',s=k==='left'?1:-1
   if(!f){if(!this.near||!((hood?front>.45:(k==='left'?left:right)>.55)||hurt(k)>(hood?.3:.35))||this.look.off.includes(FLAP[k])||!(f=this.hang(k)))continue}
   const v=state.v
   // Wind lifts a bonnet and shuts a door; cornering throws a door out.
   const push=hood?.018*v*v*Math.cos(f.angle)*(f.angle<.9?1:.3)-7:-.010*v*v*Math.sin(f.angle)+s*-(state.ay??state.roll??0)*.9+(f.angle<.10?2.5:0)
   f.rate+=(push-f.rate*3.2)*dt;f.angle+=f.rate*dt
   const top=hood?1.12:1.05;if(f.angle<.03){f.angle=.03;f.rate=Math.abs(f.rate)*.25}if(f.angle>top){f.angle=top;f.rate*=-.3}
   if(hood)f.pivot.rotation.x=-f.angle;else f.pivot.rotation.y=-s*f.angle
  }
 }
 // Puts a panel and what is bolted to it on a hinge.
 hang(k){
  const m=this.models[0],id=FLAP[k],ids=this.rooms.hanging(id,new Set([...this.rooms.parts.keys()].filter(i=>/^(vents|canard|headlight|window|mirror|arch)/.test(i)))),meshes=this.take(m,ids);if(!meshes.length)return null
  const box=new T.Box3(),pivot=new T.Group(),inner=new T.Group();for(const p of meshes){p.geometry.computeBoundingBox();box.union(p.geometry.boundingBox);inner.add(p)}
  const hinge=k==='hood'?new T.Vector3(0,box.max.y,box.min.z):new T.Vector3(k==='left'?box.max.x-.12:box.min.x+.12,box.min.y,box.max.z-.05)
  pivot.position.copy(hinge);inner.position.copy(hinge).negate();pivot.add(inner);pivot.userData.flap=true;m.body.add(pivot);m.panels.push(...meshes);return this.flap[k]={pivot,angle:.03,rate:0}
 }
 // A part that has come away keeps the speed it had and falls under gravity. The server's own free bodies replace it when it sends them.
 release(object,at,state){
  const scene=this.root.parent;if(!scene)return
  scene.attach(object)
  this.free.push({object,v:new T.Vector3((state.vx||0)*.82,2.2,(state.vz||0)*.82),w:new T.Vector3(1.6,.9,2.1),floor:at.y,slope:[at.slope*at.tx-(at.cross||0)*at.tz,at.slope*at.tz+(at.cross||0)*at.tx],from:[at.x,at.z],rest:false});return this.free.at(-1)
 }
 shed(joint){
  // With wheel positions from the engine a loose wheel already moves on its own.
  const i=wheelJoint(joint);if(i<0||this.off[i]||this.rel)return
  this.off[i]=true
  const w=this.models[0].wheels[i],copy=new T.Group();w.steer.updateWorldMatrix(true,false);copy.applyMatrix4(w.steer.matrixWorld)
  for(const p of w.spin.children){const m=new T.Mesh(p.geometry,p.material);m.castShadow=true;copy.add(m)}
  if(!this.root.parent)return
  this.root.parent.add(copy);const f=this.last;if(!f)return
  this.free.push({object:copy,v:new T.Vector3(f.vx,1.8,f.vz),w:new T.Vector3(f.go/.343*.6,0,0),floor:f.y+.30,slope:[0,0],from:[0,0],rest:false,round:true})
 }
 // Parts lying around, moved by gravity and friction until they rest.
 drift(dt,at,state){
  const l=this.last||={};l.go=state.go;l.y=at.y;l.vx=state.vx;l.vz=state.vz
  for(const b of this.free){
   if(b.rest)continue
   const o=b.object,p=o.position;b.v.y-=9.81*dt;p.addScaledVector(b.v,dt)
   const spin=b.w.length();if(spin>.01){v3.copy(b.w).divideScalar(spin);q4.setFromAxisAngle(v3,spin*dt);b.round?o.quaternion.multiply(q4):o.quaternion.premultiply(q4)}
   const y=b.floor+b.slope[0]*(p.x-b.from[0])+b.slope[1]*(p.z-b.from[1])+(b.round?0:.06)
   if(p.y<y){p.y=y;b.v.y=b.v.y<-1?-b.v.y*.32:0;const speed=Math.hypot(b.v.x,b.v.z),f=Math.max(0,1-(b.round?1.2:6)*dt/Math.max(.3,speed));b.v.x*=f;b.v.z*=f;b.w.multiplyScalar(b.round?.995:.9);if(speed<.3&&b.v.y===0)b.rest=true}
  }
 }
 dispose(scene){for(const b of this.free)scene.remove(b.object);scene.remove(this.root);for(const m of this.models)for(const p of m.panels)if(p.geometry!==p.userData.source)p.geometry.dispose()}
}
RaceCar.shadowShape=new T.PlaneGeometry(3.4,6.2)
RaceCar.calm=false

// Free bodies sent by the server: {car, joint, parts, at, pos, quat (w x y z)}. The pieces were cut from the car that lost them and move
// here from the moment the engine reports a body for them; `at` is that body's origin on the car. Wheels move with their car.
export class Loose{
 constructor(scene,rooms,track){this.scene=scene;this.rooms=rooms;this.track=track;this.items=new Map()}
 find(b,model){
  const k=this.rooms.kits[0],p=model.adrift.get(b.joint)
  if(p){model.adrift.delete(b.joint);model.free.splice(model.free.indexOf(p.piece),1);p.inner.position.set(-b.at[0],-b.at[1]-k.low,-b.at[2]-k.mid);return p.outer}
  if(/engine mount/.test(b.part)){
   const c=this.rooms.parts.get('block')?.pos,out=c?model.take(model.models[0],this.rooms.motor):[],e=c&&!out.length&&this.rooms.engine(model.look);model.motorless=true
   if(e){const m=new T.Mesh(e.g,e.m);m.castShadow=true;out.push(m)}if(!out.length)return null
   const g=new T.Group();for(const m of out){m.position.set(-c[0],-c[1]-k.low,-c[2]-k.mid);g.add(m)}this.scene.add(g);return g
  }
  return null
 }
 show(list,cars){
  const seen=new Set()
  for(const b of Array.isArray(list)?list:[]){
   const model=cars.get(b.car);if(!model||!Array.isArray(b.pos)||b.pos.length<3||!b.pos.every(Number.isFinite))continue
   const key=b.car+':'+b.joint;let g=this.items.get(key);if(!g){g=this.find(b,model);if(!g)continue;this.items.set(key,g)}
   seen.add(key);// Beyond the rail the hillside is drawn higher than the plain ground of the physics.
   g.position.set(b.pos[0],Math.max(b.pos[1],this.track.ground(b.pos[0],b.pos[2])+.12),b.pos[2]);if(b.quat?.length===4)g.quaternion.set(b.quat[1],b.quat[2],b.quat[3],b.quat[0]).normalize()
  }
  for(const [key,g] of this.items)if(!seen.has(key)){this.scene.remove(g);this.items.delete(key)}
 }
}
// The instrument screen of the followed car: speed, gear, revs, lap times and fuel, and what its sensors warn of. A sensor has one number to
// watch. It knows nothing of screws, cracks or what is about to come off.
const LAP=20832
const clockOf=t=>Math.floor(t/60)+':'+(t%60).toFixed(1).padStart(4,'0')
export function warnings(c){
 const out=[],psi=c.pressures||[]
 if(c.coolant>112)out.push('WATER '+Math.round(c.coolant)+'°')
 if(c.oil>140)out.push('OIL '+Math.round(c.oil)+'°')
 if(c.oil_pressure<1.0e5&&c.rpm>1500)out.push('OIL PRESSURE')
 if(c.fuel<5)out.push('FUEL')
 psi.forEach((p,i)=>{if(p<1.5e5)out.push('TYRE '+['FL','FR','RL','RR'][i]+' '+(p/1e5).toFixed(1))})
 if(c.pilot&&!c.pilot.tc)out.push('TC OFF');if(c.pilot&&!c.pilot.abs)out.push('ABS OFF')
 return out
}
export class Dash{
 constructor(){this.c=Object.assign(document.createElement('canvas'),{width:512,height:128});this.map=new T.CanvasTexture(this.c);this.map.colorSpace=T.SRGBColorSpace;this.map.flipY=false;this.last=''}
 show(livery,state){
  const m=livery.dash;if(!m)return
  if(m.emissiveMap!==this.map){m.emissiveMap=this.map;m.emissive.set('#fff');m.emissiveIntensity=1.5;m.needsUpdate=true}
  const kmh=Math.round(state.v*3.6),rpm=Math.round((state.rpm||0)/200),laps=state.laps_done||[],out=state.lapStart===undefined?'':state.s<LAP?'OUT':clockOf(Math.max(0,state.time-state.lapStart)),last=laps.length?clockOf(laps.at(-1)):'',warn=warnings(state).slice(0,3).join('   '),fuel=state.fuel===undefined?'':state.fuel.toFixed(1)
  const key=[kmh,state.gear,rpm,out,last,warn,fuel].join('/');if(key===this.last)return;this.last=key
  const x=this.c.getContext('2d');x.fillStyle='#020304';x.fillRect(0,0,512,128)
  for(let i=0;i<46;i++){x.fillStyle=i<rpm?(i>40?'#ff3a24':'#f2f6fa'):'#26303a';x.fillRect(74+i*8,12,5,20)}
  const put=(text,at,y,size,color='#fff',weight=600)=>{x.fillStyle=color;x.font=weight+' '+size+'px Saira,Arial';x.fillText(text,at,y)},dim='#9fb0bf'
  x.textAlign='center';put(state.gear<0?'R':state.gear||'N',256,warn?92:104,66,'#fff',700);put(kmh,136,76,44);put('km/h',136,warn?94:100,15,dim,500)
  if(out){put(out,362,64,29);put(last?'last '+last:'',362,warn?88:92,20,dim)}put(fuel?fuel+' L':'',466,64,22);put(fuel?'fuel':'',466,warn?82:86,15,dim,500)
  if(warn){x.fillStyle='#e8a200';x.fillRect(0,100,512,28);put(warn,256,122,23,'#120c00',700)}
  this.map.needsUpdate=true
 }
}

// Pose, wheels and spin between two states of the same car.
const pool=new Map(),TURNS=[['pose',[3]],['wheels',[12,16,20,24]]],turned=x=>Math.atan2(Math.sin(x),Math.cos(x))
const nose=p=>Math.atan2(1-2*(p[4]*p[4]+p[5]*p[5]),2*(p[4]*p[6]+p[3]*p[5]))
// How the car really moves. `v` is only its speed along the nose and is 0 for a car that slides backwards, so this comes from the engine's poses.
// Adds vx and vz in m/s, their size `go`, the turning speed `turn` in rad/s and `drift`, the angle from the nose to the path. Both are positive to the right.
function motion(o,a,b,t,dt){
 if(!b.way&&dt>.001&&a.pose?.length>6&&b.pose?.length>6){
  const x=(b.pose[0]-a.pose[0])/dt,z=(b.pose[2]-a.pose[2])/dt;b.way=Math.hypot(x,z)<140?[x,z,turned(nose(b.pose)-nose(a.pose))/dt]:null   // a car that was put elsewhere did not drive there
 }
 const A=a.way||b.way,B=b.way;o.way=B||null;if(!B)return
 o.vx=A[0]+(B[0]-A[0])*t;o.vz=A[1]+(B[1]-A[1])*t;o.turn=A[2]+(B[2]-A[2])*t;o.go=Math.hypot(o.vx,o.vz);o.drift=o.go>1?turned(Math.atan2(o.vz,o.vx)-nose(o.pose)):0
}
// The same from speed and slip angle, for a state without a pose.
export function heads(c,at){
 const h=Math.atan2(at.tz,at.tx)+(c.yaw||0),v=c.v||0,side=Math.tan(clamp(c.slip||0,-1.5,1.5))*Math.max(v,3)
 c.vx=Math.cos(h)*v-Math.sin(h)*side;c.vz=Math.sin(h)*v+Math.cos(h)*side;c.turn=0;c.go=Math.hypot(v,side);c.drift=c.go>1?Math.atan2(side,v):0
}
export function between(o,a,b,t,dt=0){
 let mine=pool.get(o.id);if(!mine)pool.set(o.id,mine={pose:[],wheels:[]})
 for(const [k,at] of TURNS){
  const A=a[k],B=b[k];if(!A||!B||A.length!==B.length)continue
  const out=o[k]=mine[k],flat=at[0];for(let i=0;i<flat;i++)out[i]=A[i]+(B[i]-A[i])*t
  for(const q of at){let d=0;for(let i=q;i<q+4;i++)d+=A[i]*B[i];const s=d<0?-1:1;for(let i=q;i<q+4;i++)out[i]=A[i]*s*(1-t)+B[i]*t}
 }
 motion(o,a,b,t,dt)
}
