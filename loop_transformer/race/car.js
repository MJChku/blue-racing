// The car: model, materials, damage, driver and instruments.
import * as T from './assets/three.js'
import {smooth,noise} from './track.js'
import {geometry,hazy,air,AROUND} from './world.js'
import {corner} from './effects.js'
import {RATIO,Driver} from './driver.js'
import {ANGLE} from './paddles.js'
import {signs} from './shell.js'
import {PARTS,hotMaterial,cut,STANDARD,CORNERS,dentsOf,shoved,glaze,glassHarm} from './look.js'
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x))

const WHEELS=['WheelFrontL','WheelFrontR','WheelRearL','WheelRearR']
// Panels on hinges.
const FLAP={hood:'front_clam',left:'door.l',right:'door.r'},HELD=new T.Vector3(0,.041,.0865)      // the model stands this far from the space of the part list, where the hinges are
// Every node of the model names its part in userData.part. Nodes that only some versions of the part show (userData.only) go to `shells`: part -> [{only, name, g}].
// The index of every mesh is sorted by part, and userData.ranges tells where each one is.
const SHARED=new Map()   // the near and the far model have one material of each name, so that a livery paints and lights both
export function readCar(gltf){
 // Collapse the static parts to one mesh per material; keep wheels and the steering wheel movable.
 const root=gltf.scene;root.updateMatrixWorld(true)
 const collect=(node,skip,frame)=>{
  const by=new Map(),v=new T.Vector3(),nm=new T.Matrix3(),m=new T.Matrix4()
  const visit=(o,id)=>{
   if(skip?.(o))return
   id=o.userData.part||id
   if(o.isMesh){
    const g=o.geometry,key=o.material.name||o.material.uuid;if(!SHARED.has(key))SHARED.set(key,o.material);if(!by.has(key))by.set(key,{m:SHARED.get(key),p:[],n:[],u:[],i:new Map()})
    const b=by.get(key),start=b.p.length/3,P=g.attributes.position,N=g.attributes.normal,U=g.attributes.uv
    m.multiplyMatrices(frame,o.matrixWorld);nm.getNormalMatrix(m)
    for(let i=0;i<P.count;i++){
     v.fromBufferAttribute(P,i).applyMatrix4(m);b.p.push(v.x,v.y,v.z)
     v.fromBufferAttribute(N,i).applyMatrix3(nm).normalize();b.n.push(v.x,v.y,v.z)
     b.u.push(U?U.getX(i):0,U?U.getY(i):0)
    }
    if(!b.i.has(id))b.i.set(id,[]);const l=b.i.get(id),I=g.index;for(let i=0;i<I.count;i++)l.push(start+I.getX(i))
   }
   for(const c of o.children)visit(c,id)
  }
  visit(node,node.userData.part||'')
  return [...by.values()].map(b=>{
   const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(b.p,3))
   g.setAttribute('normal',new T.Float32BufferAttribute(b.n,3));g.setAttribute('uv',new T.Float32BufferAttribute(b.u,2));return {g:sorted(g,b.i),m:b.m}
  })
 }
 const wheels=WHEELS.map(name=>{
  const o=root.getObjectByName(name),c=new T.Box3().setFromObject(o).getCenter(new T.Vector3())
  return {c,spin:collect(o,null,new T.Matrix4().makeTranslation(-c.x,-c.y,-c.z)),still:[]}
 })
 const column=root.getObjectByName('column'),paddles=['paddle_l','paddle_r'].map(n=>root.getObjectByName(n)).filter(Boolean),same=new T.Matrix4(),shells=new Map();let steer=null
 if(column){const inverse=column.matrixWorld.clone().invert();steer={parts:collect(column,null,inverse),matrix:column.matrixWorld.clone(),paddles:paddles.map(o=>({parts:collect(o,null,o.matrixWorld.clone().invert()),matrix:inverse.clone().multiply(o.matrixWorld)}))}}
 root.traverse(o=>{const {part,only}=o.userData;if(!only)return;if(!shells.has(part))shells.set(part,[]);for(const {g,m} of collect(o,null,same))shells.get(part).push({only,name:m.name,m,g})})
 const body=collect(root,o=>WHEELS.includes(o.name)||o===column||paddles.includes(o)||o.userData.only,same)
 const low=Math.min(...wheels.map(w=>w.c.y))-.343,mid=wheels.reduce((a,w)=>a+w.c.z,0)/4
 return {body,wheels,steer,low,mid,shells}
}
// Sets the index of g from the triangles of each part.
function sorted(g,by){const all=[],at=new Map();for(const [id,l] of by){at.set(id,[[all.length,l.length]]);for(const k of l)all.push(k)}g.setIndex(all);g.userData.ranges=at;return g}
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
  }else if(/^Paint 3/.test(n))out=battered(woven(new T.MeshPhysicalMaterial({color:'#15171a',metalness:0,roughness:.38,clearcoat:1,clearcoatRoughness:.03,envMapIntensity:1.1})),'weave',this.grime)
  else if(/^Paint 2/.test(n))out=battered(new T.MeshPhysicalMaterial({color:'#08090a',metalness:0,roughness:.45,clearcoat:.35,clearcoatRoughness:.2}),'carbon',this.grime)
  else if(/^Glass/.test(n))out=this.glass=cracked(new T.MeshPhysicalMaterial({color:'#0a0e12',metalness:0,roughness:.02,transparent:true,opacity:.34,envMapIntensity:1.5,side:T.DoubleSide,depthWrite:false}))
  else if(/^Brakelight/.test(n)){out=this.brake=new T.MeshStandardMaterial({color:'#200',emissive:'#ff1408',emissiveIntensity:1.4,side:T.DoubleSide})}
  else if(/^Signal/.test(n))out=new T.MeshStandardMaterial({color:'#5a0a06',roughness:.18,emissive:'#ff1a08',emissiveIntensity:.12})
  else if(/^Cover/.test(n))out=new T.MeshPhysicalMaterial({color:'#e8eef2',roughness:.02,transparent:true,opacity:.10,envMapIntensity:1.5,depthWrite:false})
  else if(/^Grille/.test(n))out=net(m.clone())
  else if(/^Interior 3/.test(n))out=trimmed(new T.MeshStandardMaterial({color:'#2b2d31',roughness:.94}),this.color)
  else if(/^Interior 2/.test(n))out=trimmed(new T.MeshStandardMaterial({color:'#17181b',roughness:.9}),this.color)
  else if(/^Lining/.test(n))out=trimmed(m.clone(),this.color)
  else if(/^Dashboard/.test(n))out=this.dash=m.clone()
  else if(/^Lamp$/.test(n))out=new T.MeshStandardMaterial({color:'#fff',emissive:'#eef5ff',emissiveIntensity:7})
  this.cache.set(m,out);return out
 }
}
// The net in front of the radiators: a honeycomb of 9 mm, which turns into an even grey from afar.
function net(m){
 m.alphaTest=.5;m.onBeforeCompile=s=>{
  s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nvarying vec3 vSpot;').replace('#include <begin_vertex>','#include <begin_vertex>\nvSpot=position;')
  s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\nvarying vec3 vSpot;').replace('#include <color_fragment>',`#include <color_fragment>
vec3 face=abs(cross(dFdx(vSpot),dFdy(vSpot)));vec2 q=(face.x>face.z?vSpot.zy:vSpot.xy)/.009,s_=vec2(1.,1.732),a=mod(q,s_)-s_*.5,b=mod(q-s_*.5,s_)-s_*.5,h=abs(dot(a,a)<dot(b,b)?a:b);float px=length(fwidth(q)),wire=max(h.x,dot(h,s_*.5));
diffuseColor.a=px>.8?1.:smoothstep(.40-px*.4,.40+px*.4,wire)>.5?1.:0.;diffuseColor.rgb*=px>.8?.35:1.;`)}
 m.customProgramCacheKey=()=>'net';return hazy(m)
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
float size=length(fwidth(p)),near_=smoothstep(.004,.0008,size),wall=smoothstep(.62,.64,abs(p.x));
// The pile lies this way and that where hands have brushed it.
float cloth=.95,twill=.62;
vec3 lies=abs(cross(dFdx(p),dFdy(p)));   // the grain is laid on each face from its own side
if(fine)cloth=(.74+.21*n1(p.xz*9.+p.y*7.)+.21*n1(p.zy*23.+p.x*5.))*mix(1.,.72+.56*n1((lies.x>lies.y&&lies.x>lies.z?p.zy:lies.y>lies.z?p.zx:p.xy)*vec2(700.,1100.)),near_);
float door=step(-.52,p.z)*step(p.z,1.05),seamAt=.497,low=wall*smoothstep(.0015,-.0015,p.y-seamAt)*door;
if(fine)twill=mix(.62,weave(p.zy*230.),smoothstep(.0030,.0010,size));
diffuseColor.rgb=mix(diffuseColor.rgb*cloth,vec3(.030,.031,.034)*(.45+.95*twill),low);
if(fine){float d=p.y-seamAt,stitch=wall*door*(smoothstep(.0016,.0008,abs(d-.010))*step(.35,fract(p.z*95.)));
diffuseColor.rgb=mix(diffuseColor.rgb,thread*.8,stitch*near_);diffuseColor.rgb*=1.-.6*wall*door*smoothstep(.0045,.0,abs(d));}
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
const WEFT=`
float weft(vec3 p,vec3 n){vec3 a=abs(n);vec2 q=(a.x>=a.y&&a.x>=a.z?p.zy:a.y>=a.z?p.xz:p.xy)*200.,c=floor(q),f=fract(q)-.5;float w=max(length(fwidth(q)),0.),over=step(2.,mod(c.x+c.y,4.));
 return mix(.62,mix(.55+.45*cos(f.x*2.6),.22+.30*cos(f.y*2.6),over),smoothstep(1.1,.35,w));}`
// Bare carbon under clear coat.
function woven(m){m.userData.weave=true;return m}
const LIVERY=WEFT+`
uniform vec3 second,ink;uniform vec2 span;uniform vec4 style;float film_=0.;uniform sampler2D signs;varying vec3 vPaint,vSide;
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
   if(style.z>.5&&at.z>-.62){d=vec2(-l*(at.z-.20),at.y-.490);m=sign_(at,d,.50,.651,.34,1.);dark=ink.x;gap=frame(d,.50,span.x,.22);}
   if(style.w>.5&&at.z<-.62){d=vec2(-l*(at.z+1.31),at.y-.818);m=sign_(at,d,.30,.161,0.,.33);dark=ink.y;gap=frame(d,.30,span.y,.125);}
  }
  if(n.z<-.35&&style.w>.5){d=vec2(-at.x,at.y-.816);m=sign_(at,d,.36,.161,0.,.33);dark=ink.z;gap=frame(d,.36,span.y,.125);}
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
// At the outline of a round panel the whole road shrinks into a pixel or two: the mirror picture gets as soft as the pixel is wide, or it breaks into dots.
vec3 mirrored=inverseTransformDirection(reflect(-geometryViewDir,geometryClearcoatNormal),viewMatrix);float spread=length(fwidth(mirrored));
if(nearRoad.w>.5)clearcoatRadiance=mix(around(clearcoatRadiance,cameraPosition+vHaze,mirrored,material.clearcoatRoughness+spread),clearcoatRadiance,smoothstep(.02,.12,spread));
#endif`)
 if(m.userData.weave)s.fragmentShader=s.fragmentShader.replace('void main() {','varying vec3 vSide;'+WEFT+'\nvoid main() {').replace('#include <color_fragment>','#include <color_fragment>\ndiffuseColor.rgb*=.35+1.5*weft(vSpot,normalize(vSide));'),s.vertexShader=s.vertexShader.replace('varying vec3 vSpot;','varying vec3 vSpot,vSide;').replace('vSpot=position;','vSpot=position;vSide=normal;')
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
// clone() shares userData. A car that loses a part writes its own list there, and must not change the list of the others.
export function own(from){const g=from.clone();g.userData={...from.userData};if(!g.attributes.harm)g.setAttribute('harm',new T.BufferAttribute(new Float32Array(g.attributes.position.count),1));return g}
// Box and sphere around a shape, as three.js works them out, but without a vector for every point: a new shape must not stop the picture in which it is first drawn.
function measure(g){
 if(g.boundingSphere&&g.boundingBox)return g
 const P=g.attributes.position.array,a=[Infinity,Infinity,Infinity],b=[-Infinity,-Infinity,-Infinity],n=P.length;for(let i=0;i<n;i+=3)for(let k=0;k<3;k++){const x=P[i+k];if(x<a[k])a[k]=x;if(x>b[k])b[k]=x}
 const x=(a[0]+b[0])*.5,y=(a[1]+b[1])*.5,z=(a[2]+b[2])*.5;let r=0;for(let i=0;i<n;i+=3){const u=P[i]-x,v=P[i+1]-y,w=P[i+2]-z,d=u*u+v*v+w*w;if(d>r)r=d}
 g.boundingBox=new T.Box3(new T.Vector3(...a),new T.Vector3(...b));g.boundingSphere=new T.Sphere(new T.Vector3(x,y,z),Math.sqrt(r));return g
}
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
const step=new T.Vector4(),AT_ONCE=4096
// The three passes of crushing(), each over a part of its points or triangles.
function dent(b,X,O,H,hit,spare,glass,from,to){
 let any=false
 for(let i=from,k=i*3;i<to;i++,k+=3){
  // Judged from where earlier blows have left the metal, so that a second hit in one place flattens and does not add up. Nothing moves further than 0.8 m.
  if(spare?.[i]||!press(b,X[k],X[k+1],X[k+2],step))continue
  const x=X[k]+step.x-O[k],y=X[k+1]+step.y-O[k+1],z=X[k+2]+step.z-O[k+2],most=Math.min(1,.8/Math.hypot(x,y,z));X[k]=O[k]+x*most;X[k+1]=O[k+1]+y*most;X[k+2]=O[k+2]+z*most;if(!glass)H[i]=Math.min(1,H[i]+step.w*(b.scrape+b.depth*2.1));hit[i]=1;any=true
 }
 return any
}
function tears(I,X,O,hit,from,to){
 const longer=(a,b)=>{a*=3;b*=3;const now=(X[a]-X[b])**2+(X[a+1]-X[b+1])**2+(X[a+2]-X[b+2])**2;return now>.0004&&now>2.25*((O[a]-O[b])**2+(O[a+1]-O[b+1])**2+(O[a+2]-O[b+2])**2)};let torn=false
 for(let k=from;k<to;k+=3){const a=I[k],b=I[k+1],c=I[k+2];if((hit[a]||hit[b]||hit[c])&&a!==b&&(longer(a,b)||longer(b,c)||longer(c,a))){I[k+1]=I[k+2]=a;torn=true}}
 return torn
}
function sides(I,X,N,hit,from,to){
 for(let k=from;k<to;k+=3){
  const a=I?I[k]:k,b=I?I[k+1]:k+1,c=I?I[k+2]:k+2;if(!hit[a]&&!hit[b]&&!hit[c])continue
  const ux=X[b*3]-X[a*3],uy=X[b*3+1]-X[a*3+1],uz=X[b*3+2]-X[a*3+2],vx=X[c*3]-X[a*3],vy=X[c*3+1]-X[a*3+1],vz=X[c*3+2]-X[a*3+2],nx=uy*vz-uz*vy,ny=uz*vx-ux*vz,nz=ux*vy-uy*vx
  if(hit[a]){N[a*3]+=nx;N[a*3+1]+=ny;N[a*3+2]+=nz}if(hit[b]){N[b*3]+=nx;N[b*3+1]+=ny;N[b*3+2]+=nz}if(hit[c]){N[c*3]+=nx;N[c*3+1]+=ny;N[c*3+2]+=nz}
 }
}
const reached=(from,b)=>(from.boundingBox||(from.computeBoundingBox(),from.boundingBox)).distanceToPoint(b.p)<=b.radius*(b.n.y*b.n.y<.25?3.5:2)+.3
// One blow on one panel, in pieces of about half a millisecond. All is worked out on copies and shown only at the end, so nobody sees half a dent.
export function* crushing(g,from,b,glass=false){
 if(!reached(from,b)||glass&&b.depth<=.004)return g
 const mine=g===from?null:g,A=(mine||from).attributes,O=from.attributes.position.array,X=A.position.array.slice(),n=X.length/3,H=A.harm?A.harm.array.slice():new Float32Array(n),hit=new Uint8Array(n),spare=mask(from,b.spare);let any=false,torn=false,N=null,I=null
 for(let i=0;i<n;i+=AT_ONCE){if(dent(b,X,O,H,hit,spare,glass,i,Math.min(n,i+AT_ONCE)))any=true;yield}
 if(any&&b.depth>.004){
  // A body of carbon laminate does not stretch: it breaks at 1 to 2 % strain. The dent is rougher than that, so a triangle parts once a side is
  // half as long again as it was made, and the panel shows a tear there.
  I=(mine||from).index?.array
  if(I&&!glass){I=I.slice();for(let k=0;k<I.length;k+=AT_ONCE*3){if(tears(I,X,O,hit,k,Math.min(I.length,k+AT_ONCE*3)))torn=true;yield}}
  // New normals for the crushed part only.
  N=A.normal.array.slice();for(let i=0;i<n;i++)if(hit[i])N[i*3]=N[i*3+1]=N[i*3+2]=0
  const m=I?I.length:n;for(let k=0;k<m;k+=AT_ONCE*3){sides(I,X,N,hit,k,Math.min(m,k+AT_ONCE*3));yield}
  for(let i=0;i<n;i++)if(hit[i]){const k=i*3,l=Math.hypot(N[k],N[k+1],N[k+2])||1;N[k]/=l;N[k+1]/=l;N[k+2]/=l}
 }
 if(g===from){g=own(from);if(!any)return g;yield}
 if(!any)return g
 const put=(a,x)=>{a.array.set(x);a.needsUpdate=true};put(g.attributes.harm,H);if(N){put(g.attributes.position,X);put(g.attributes.normal,N);if(torn)put(g.index,I)}
 return g
}
export function crush(...a){const w=crushing(...a);for(;;){const s=w.next();if(s.done)return s.value}}

/* ---------- a car on the track ---------- */
const SKIN=/^Paint|^Glass|^Signal|^Grille|^Badge/       // what is seen of a car from outside; the rest can wait
const ZONE=[[.80,.55,1.75],[-.80,.55,1.75],[.85,.55,-1.65],[-.85,.55,-1.65]]
const m4=new T.Matrix4(),v3=new T.Vector3(),q4=new T.Quaternion(),turnBack=new T.Quaternion()
const q3=new T.Vector3()
// Moves a group as the engine moves the space of the car, seen from o: x is shift and the last three of the quaternion.
function put(g,x,o,s){
 if(!x){g.position.set(0,0,0);g.quaternion.identity();return}
 g.quaternion.set(x[3],x[4],x[5],Math.sqrt(Math.max(0,1-x[3]*x[3]-x[4]*x[4]-x[5]*x[5])));g.position.copy(o).applyQuaternion(g.quaternion).sub(o).multiplyScalar(-s);g.position.x+=x[0];g.position.y+=x[1];g.position.z+=x[2]
}
// {'door.l|window.l':[…]} as a map from each part to its motion.
const spread=l=>{const m=new Map();for(const k in l||{})for(const i of k.split('|'))m.set(i,l[k]);return m}
const wheelJoint=j=>j>=48&&j<56?(j-48)%4:-1   // wheel and hub joints of joints.def
export class RaceCar{
 constructor(rooms,color,look=STANDARD){
  this.root=new T.Group();this.tilt=new T.Group();this.root.add(this.tilt);this.root.rotation.order=this.tilt.rotation.order='YXZ'
  this.rooms=rooms;this.look=look;this.livery=new Livery(color,look.paint);this.spin=[0,0,0,0];this.off=[false,false,false,false];this.loose=[false,false,false,false]
  this.wanted=new Set();this.fresh();this.models=rooms.kits.map((k,i)=>this.assemble(k,!i))
  this.felt={right:0,ahead:0,vx:0,vz:0};this.free=[];this.adrift=new Map()
  const shade=this.shade=new T.Mesh(RaceCar.shadowShape,RaceCar.shadowPaint);shade.position.set(0,.05,.09);shade.rotation.x=-Math.PI/2;shade.renderOrder=1;this.root.add(shade)
 }
 fresh(){
  this.blows=dentsOf(this.look,this.rooms.kits[0]);this.motorless=false;this.open=['front_clam','rear_clam'].some(i=>this.look.off.includes(i));this.known=[0,0,0,0];this.flap={};this.deep=new Map()
  for(const b of this.blows)this.knew(b)
 }
 knew({p,depth}){const zone=(p.z<0?2:0)+(p.x<0?1:0);this.known[zone]=Math.max(this.known[zone],Math.min(1,depth*2.6))}
 mesh(part,parent,detail){
  measure(part.g);const m=new T.Mesh(part.g,this.livery.get(part.m));m.castShadow=!/^Glass|^Cover|^Interior|^Floor|^Dash|^Lining|^Belt/.test(part.m.name);m.receiveShadow=detail;parent.add(m);m.userData.source=part.g;m.userData.rigid=part.rigid;m.userData.kind=part.m.name;m.userData.done=0;return m   // done: how many of the blows it shows
 }
 parts(detail){return [...this.rooms.body(this.look,detail),...(detail?this.rooms.fitted(this.look):[])]}
 assemble(kit,detail){
  const g=new T.Group(),body=new T.Group();g.add(body);g.position.y=-kit.low
  const panels=this.parts(detail).map(p=>this.mesh(p,body,detail))
  const wheels=kit.wheels.map((w,i)=>{
   const steer=new T.Group(),play=new T.Group(),spin=new T.Group(),stay=new T.Group();steer.position.copy(w.c);steer.add(play);play.add(spin);stay.visible=false;g.add(steer,stay)
   const made={steer,play,spin,stay,home:w.c,kit:w};this.corner(made,i,detail);return made
  })
  let column,paddles=[]
  if(kit.steer){const base=new T.Group();base.applyMatrix4(kit.steer.matrix);column=new T.Group();base.add(column);kit.steer.parts.forEach(p=>this.mesh(p,column,detail));body.add(base)
   // The shift paddles turn on their pins and go round with the wheel.
   paddles=kit.steer.paddles.map(q=>{const at=new T.Group(),blade=new T.Group();at.applyMatrix4(q.matrix);at.add(blade);q.parts.forEach(p=>this.mesh(p,blade,detail));column.add(at);return blade})}
  const driver=detail&&column?new Driver(this.livery.color,column,g):null
  this.tilt.add(g);return {g,body,panels,wheels,column,paddles,driver,kit,detail,apart:new Map()}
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
  for(const id in look.harm)if(glassHarm(id,look.harm[id])!==glassHarm(id,old.harm[id]))for(const m of this.models)for(const p of m.panels)if(/^Glass/.test(p.userData.kind)&&p.geometry.userData.ranges.has(id)){this.finish(m,p);if(p.geometry===p.userData.source)p.geometry=own(p.geometry);glaze(p.geometry,id,glassHarm(id,look.harm[id]),this.blows)}
  for(let i=0;i<4;i++){const c='.'+CORNERS[i],seen=l=>JSON.stringify([l.harm['rim'+c],l.harm['tyre'+c],l.off.filter(x=>x.endsWith(c))]);if(seen(old)!==seen(look))for(const m of this.models)this.corner(m.wheels[i],i,m.detail)}
 }
 rebuild(){
  this.task=null;this.fresh();this.loose.fill(false)
  for(const m of this.models){
   for(const p of m.panels){if(p.geometry!==p.userData.source)p.geometry.dispose();p.removeFromParent()}
   for(const o of m.body.children.slice())if(o.userData.flap)m.body.remove(o)
   m.panels=this.parts(m.detail).map(p=>this.mesh(p,m.body,m.detail));m.apart.clear();m.wheels.forEach((w,i)=>{w.stay.visible=false;this.corner(w,i,m.detail)})
  }
 }
 // Cuts parts out of a model as they are now, with every blow they have had. Returns their meshes.
 take(m,ids){
  const out=[]
  for(const p of m.panels.slice()){
   const has=p.geometry.userData.ranges;if(!has||!ids.some(i=>has.has(i)))continue
   this.finish(m,p)
   if(p.geometry===p.userData.source)p.geometry=own(p.geometry)
   const c=cut(p,ids),mesh=new T.Mesh(measure(c.geometry),c.material);mesh.castShadow=p.castShadow;mesh.receiveShadow=true;mesh.userData.source=c.source;mesh.userData.rigid=p.userData.rigid;mesh.userData.kind=p.userData.kind;mesh.userData.done=p.userData.done;out.push(mesh)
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
   const key=Object.keys(FLAP).find(k=>ids.includes(FLAP[k])&&this.flap[k]),holder=near.apart.get(ids.find(i=>near.apart.has(i))),meshes=this.take(near,ids);this.take(this.models[1],ids)
   if(!meshes.length)continue
   const box=new T.Box3(),outer=new T.Group(),inner=new T.Group();for(const m of meshes){box.union(m.geometry.boundingBox);inner.add(m)}
   const c=box.getCenter(new T.Vector3());inner.position.copy(c).negate();outer.add(inner);near.body.add(outer)
   if(key){const f=this.flap[key];f.pivot.add(outer);outer.position.copy(c).sub(f.pivot.position);f.pivot.updateWorldMatrix(true,false)}else{outer.position.copy(c);if(holder)holder.add(outer)}
   outer.updateWorldMatrix(true,true);const piece=this.release(outer,at,state);if(j!==null&&piece)this.adrift.set(j,{outer,inner,piece})
  }
  for(const [k,f] of Object.entries(this.flap))if(gone.includes(FLAP[k])){f.pivot.removeFromParent();delete this.flap[k]}
  if(opened){
   this.open=true
   // The parts underneath took the same blows.
   for(const p of this.rooms.beneath(this.look,true,gone.filter(i=>/_clam$/.test(i)))){const m=this.mesh(p,near.body,true);this.finish(near,m);near.panels.push(m)}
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
  if(state.felt){[f.right,f.ahead]=state.felt;f.vx=vx;f.vz=vz;return}                  // the mean between two states, blows included
  f.right=state.ay??state.roll??0;f.ahead=state.ax??state.pitch??0
  const gx=vx-f.vx,gz=vz-f.vz,jump=Math.sqrt(gx*gx+gz*gz);f.vx=vx;f.vz=vz
  if(jump>Math.max(.9,45*dt)&&jump<45&&dt>0){const k=Math.min(1/dt,400/jump);f.ahead=(gx*Math.cos(h)+gz*Math.sin(h))*k;f.right=(gz*Math.cos(h)-gx*Math.sin(h))*k}
 }
 set(state,at,dt,distance){
  this.feel(state,at,dt)
  const r=this.root,near=this.near=distance<(this.open?400:34),      // only the fine model has what stands behind lost bodywork
   m=this.models[near?0:1],pose=state.pose?.length>=7?state.pose:null,rel=pose&&state.wheels?.length>=28?state.wheels:null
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
  if(m.driver&&distance<22){m.driver.pose(state,dt,RaceCar.calm,this.felt);const [up,down]=m.driver.shift.sides;state.clicks=m.driver.shift.clicks;if(m.paddles.length===2){m.paddles[0].rotation.z=down.pull*ANGLE;m.paddles[1].rotation.z=-up.pull*ANGLE}}
  if(this.livery.brake)this.livery.brake.emissiveIntensity=state.brake>.04?9:1.4
  r.updateMatrixWorld(true)
  if(rel)for(let i=0;i<4;i++)if(!this.loose[i]){const s=m.wheels[i].steer,l=m.wheels[i].last||={position:new T.Vector3(),quaternion:new T.Quaternion()};l.position.copy(s.position);l.quaternion.copy(s.quaternion)}
  this.held=false;this.stir(state,m,at);this.wear(state,dt);this.wanted.clear();this.swing(state,dt,at);this.waited=this.held?(this.waited||0)+dt:0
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
  // A few milliseconds in a picture for all cars together, but each car gets on a little.
  const from=performance.now(),until=from+RaceCar.left;while(this.bend()&&performance.now()<until);
  RaceCar.left=Math.max(0,until-performance.now())
 }
 // Goes on with a panel for about half a millisecond. False when every panel shows every blow.
 // First comes the model in view, and of its panels the one that is next to a blow it does not show yet: the dent is there at once where the car was hit.
 bend(){
  if(!this.task){
   const all=this.blows.length;let best=null,near=1e9,at=null
   for(const m of this.near?this.models:[this.models[1],this.models[0]]){
    for(const p of m.panels){const u=p.userData,b=this.blows[u.done];if(!b)continue;const s=u.source,d=(s.boundingBox||(s.computeBoundingBox(),s.boundingBox)).distanceToPoint(b.p)+(this.wanted.has(p)?-9:u.rigid||!SKIN.test(u.kind)?1:0);if(d<near){near=d;best=p;at=m}}
    if(best)break
   }
   if(!best)return false
   if(best.userData.rigid){this.shove(best,at.kit,this.blows[best.userData.done++]);return true}
   this.task={p:best,work:this.dent(best)}
  }
  if(this.task.work.next().done)this.task=null
  return true
 }
 // A panel that comes off its latches waits for the dents that are on their way to it, a second at most, so that not all are due in one picture. They come first now.
 waits(m,ids){
  const l=m.panels.filter(p=>p.userData.done<this.blows.length&&ids.some(i=>p.geometry.userData.ranges?.has(i)));if(!l.length||(this.waited||0)>1)return false
  for(const p of l)this.wanted.add(p);return this.held=true
 }
 // The next blow of a panel; done counts it when it shows.
 *dent(p){const u=p.userData,g=yield* crushing(p.geometry,u.source,this.blows[u.done],/^Glass/.test(u.kind));if(g!==p.geometry)p.geometry=g;u.done++}
 // All that a panel still lacks, at once: before it is cut or its glass breaks.
 finish(m,p){
  if(this.task?.p===p){while(!this.task.work.next().done);this.task=null}
  for(const u=p.userData;u.done<this.blows.length;)if(u.rigid)this.shove(p,m.kit,this.blows[u.done++]);else for(const w=this.dent(p);!w.next().done;);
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
 // Doors, panels, wings and all else that is not in its place: the engine says where each part is, and the page only draws it there.
 // The motion is that of the whole space about the car's origin, so whatever moves as one has the same numbers.
 stir(state,m,at){
  const all=state.moved instanceof Map?state.moved:spread(state.moved),o=v3.set(0,m.kit.low,m.kit.mid),until=performance.now()+6
  for(const [id,x] of all){
   if(m.apart.has(id)||performance.now()>until||!m.panels.some(p=>p.geometry.userData.ranges?.has(id))||this.waits(m,[id]))continue
   const meshes=this.take(m,[id]),g=new T.Group();g.userData.flap=true;g.add(...meshes);m.body.add(g);m.panels.push(...meshes);m.apart.set(id,g)
   for(const k in FLAP)if(FLAP[k]===id&&this.flap[k]){this.flap[k].pivot.removeFromParent();delete this.flap[k]}
   if(!x&&m.detail&&this.seen){for(const p of meshes)m.panels.splice(m.panels.indexOf(p),1);this.release(g,at,state)}
  }
  for(const [id,g] of m.apart){const x=all.get(id);if(x===0){if(g.parent===m.body)g.visible=false;continue}put(g,x,o,1)}
  for(let i=0;i<4;i++){const w=m.wheels[i],c=CORNERS[i];put(w.play,this.loose[i]?null:all.get('rim.'+c)||all.get('tyre.'+c),q3.copy(w.home).sub(o),-1)}
  this.seen=true
 }
 // The bonnet and doors break their latches when they are cracked or their corner is crushed, then hang on their hinges in the wind.
 // They leave the car only when the assembly says that they were torn off.
 swing(state,dt,at){
  const hurt=k=>this.look.harm[FLAP[k]]?.[1]||0,front=Math.max(corner(state,0),corner(state,1)),left=Math.max(corner(state,0)*.8,corner(state,2)*.8),right=Math.max(corner(state,1)*.8,corner(state,3)*.8)
  for(const k in FLAP){
   if(this.models[0].apart.has(FLAP[k]))continue
   let f=this.flap[k];const hood=k==='hood',s=k==='left'?1:-1
   if(!f){if(!this.near||!((hood?front>.45:(k==='left'?left:right)>.55)||hurt(k)>(hood?.3:.35))||this.look.off.includes(FLAP[k])||!(f=this.hang(k)))continue}
   const v=state.v
   // Wind lifts a bonnet and shuts a door; cornering throws a door out.
   // The bonnet hangs at the nose: the low pressure above it lifts its rear edge, until the wind gets hold of it from ahead and presses it down again.
   const push=hood?.11*v*v*(.10-f.angle)-7:-.010*v*v*Math.sin(f.angle)+s*-(state.ay??state.roll??0)*.9+(f.angle<.10?2.5:0)
   f.rate+=(push-f.rate*3.2)*dt;f.angle+=f.rate*dt
   const top=Math.abs(f.most);if(f.angle<.03){f.angle=.03;f.rate=Math.abs(f.rate)*.25}if(f.angle>top){f.angle=top;f.rate*=-.3}
   f.pivot.quaternion.setFromAxisAngle(f.axis,Math.sign(f.most)*f.angle)
  }
 }
 // Puts a panel and what is bolted to it on a hinge.
 hang(k){
  const m=this.models[0],id=FLAP[k],ids=this.rooms.hanging(id,new Set([...this.rooms.parts.keys()].filter(i=>/^(vents|canard|headlight|window|mirror|arch)/.test(i))));if(this.waits(m,ids))return null
  const meshes=this.take(m,ids);if(!meshes.length)return null
  const pivot=new T.Group(),inner=new T.Group();for(const p of meshes)inner.add(p)
  const h=this.rooms.parts.get(id).hinge,hinge=new T.Vector3(...h.at).add(HELD)
  pivot.position.copy(hinge);inner.position.copy(hinge).negate();pivot.add(inner);pivot.userData.flap=true;m.body.add(pivot);m.panels.push(...meshes);return this.flap[k]={pivot,axis:new T.Vector3(...h.axis),most:h.open,angle:.03,rate:0}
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
RaceCar.left=6          // ms that the cars may still spend on new dents in this picture; view.js sets it anew for each

// Free bodies sent by the server: {car, joint, parts, at, pos, quat (w x y z)}. The pieces were cut from the car that lost them and move
// here from the moment the engine reports a body for them; `at` is that body's origin on the car. Wheels move with their car.
export class Loose{
 constructor(scene,rooms,track){this.scene=scene;this.rooms=rooms;this.track=track;this.items=new Map()}
 find(b,model){
  const k=this.rooms.kits[0],p=model.adrift.get(b.joint)
  if(p){model.adrift.delete(b.joint);model.free.splice(model.free.indexOf(p.piece),1);p.inner.position.set(-b.at[0],-b.at[1]-k.low,-b.at[2]-k.mid);return p.outer}
  if(/engine mount/.test(b.part)){
   const c=this.rooms.parts.get('block')?.pos,out=c?model.take(model.models[0],this.rooms.motor):[],e=c&&!out.length&&this.rooms.engine(model.look);model.motorless=true
   if(e){const m=new T.Mesh(measure(e.g),e.m);m.castShadow=true;out.push(m)}if(!out.length)return null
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
 constructor(){this.c=Object.assign(document.createElement('canvas'),{width:512,height:384});this.map=new T.CanvasTexture(this.c);this.map.colorSpace=T.SRGBColorSpace;this.map.flipY=false;this.last=''}
 show(livery,state){
  const m=livery.dash;if(!m)return
  if(m.emissiveMap!==this.map){m.emissiveMap=this.map;m.emissive.set('#fff');m.emissiveIntensity=1.5;m.needsUpdate=true}
  const kmh=Math.round(Math.abs(state.along??state.v)*3.6),rpm=Math.round((state.rpm||0)/200),laps=state.laps_done||[],out=state.lapStart===undefined?'':state.s<LAP?'OUT':clockOf(Math.max(0,state.time-state.lapStart)),last=laps.length?clockOf(laps.at(-1)):'',warn=warnings(state).slice(0,3).join('   '),fuel=state.fuel===undefined?'':state.fuel.toFixed(1),hot=(state.temps||[]).map(Math.round),engine=Math.round((state.rpm||0)/100)*100
  const key=[kmh,state.gear,rpm,out,last,warn,fuel,hot,state.rpm===undefined?'':engine].join('/');if(key===this.last)return;this.last=key
  const x=this.c.getContext('2d');x.fillStyle='#020304';x.fillRect(0,0,512,128)
  const known=Number.isFinite(state.rpm)&&hot.length===4          // a car whose sensors nobody sent, such as the one behind the menu: no numbers instead of zeros
  if(known)for(let i=0;i<46;i++){x.fillStyle=i<rpm?(i>40?'#ff3a24':'#f2f6fa'):'#26303a';x.fillRect(74+i*8,12,5,20)}
  const put=(text,at,y,size,color='#fff',weight=600)=>{x.fillStyle=color;x.font=weight+' '+size+'px Saira,Arial';x.fillText(text,at,y)},dim='#9fb0bf'
  x.textAlign='center';put(state.gear<0?'R':state.gear||'N',256,warn?92:104,66,'#fff',700);put(kmh,136,76,44);put('km/h',136,warn?94:100,15,dim,500)
  if(out){put(out,362,64,29);put(last?'last '+last:'',362,warn?88:92,20,dim)}put(fuel?fuel+' L':'',466,64,22);put(fuel?'fuel':'',466,warn?82:86,15,dim,500)
  if(warn){x.fillStyle='#e8a200';x.fillRect(0,100,512,28);put(warn,256,122,23,'#120c00',700)}
  // The display in the middle, 512 x 256 below the instruments: the four tyres, the laps the fuel lasts for and the limits of the engine.
  x.fillStyle='#05080b';x.fillRect(0,128,512,256);if(!known){this.map.needsUpdate=true;return}
  x.fillStyle='#1b242c';x.fillRect(20,176,472,2);x.fillRect(255,196,2,168)
  x.textAlign='left';x.fillStyle='#9fb0bf';x.font='600 22px Saira,Arial';x.fillText('Tyres °C',24,162);x.fillText('Car',280,162)
  for(let i=0;i<4;i++){const left=24+(i%2)*112,top=200+(i>1)*86,h=hot[i];x.fillStyle=h===undefined?'#26303a':h<70?'#2f7bff':h<105?'#38b26b':h<120?'#ffb02e':'#ff4231';x.fillRect(left,top,12,68);x.fillStyle='#f2f6fa';x.font='600 40px Saira,Arial';x.fillText(h??'–',left+24,top+48)}
  const rows=[['Fuel',state.fuel===undefined?'–':state.fuel.toFixed(1)+' L'],['Range',state.usage?(state.fuel/state.usage).toFixed(1)+' laps':'–'],['Revs',engine]]
  rows.forEach(([a,b],i)=>{x.textAlign='left';x.fillStyle='#9fb0bf';x.font='500 24px Saira,Arial';x.fillText(a,280,222+i*56);x.textAlign='right';x.fillStyle='#f2f6fa';x.font='600 30px Saira,Arial';x.fillText(b,490,222+i*56)})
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
 if(b.moved){const A=a.apart||=spread(a.moved),B=b.apart||=spread(b.moved);o.moved=new Map();for(const [k,y] of B){const x=A.get(k);o.moved.set(k,y&&x?y.map((v,i)=>x[i]+(v-x[i])*t):y)}for(const [k,x] of A)if(!B.has(k)&&x&&t<1)o.moved.set(k,x.map(v=>v*(1-t)))}
 motion(o,a,b,t,dt)
 // What the seat did to the people between the two states: the engine adds it up, so a cut of the drive that is shorter than the time between them is still in it.
 if(a.push&&b.push&&dt>.001&&!b.felt){const f=b.push.map((x,i)=>(x-a.push[i])/dt);b.felt=Math.hypot(...f)<600?f:null}
 o.felt=b.felt||null
 // The new gear is in when the old one is unloaded, 12 ms after it was asked for (engine/power.cpp), and not from the state before.
 const g=b.shift;if(g&&b.gear!==a.gear&&o.clock<g[2]+Math.min(.012,.15*g[3]))o.gear=a.gear
}
