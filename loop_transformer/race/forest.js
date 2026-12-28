// The forest: beeches, spruces, hazel and what grows under them, where the orthophotos show trees (tools/build_forest.py).
//
// In the shadow maps cameraPosition is the lamp, so cards turn to it there; levels are judged from GROW.eyeAt.
// Interface: await loadForest(load) gives pictures and the map of woodland; wood.cover(x,z) and wood.pine(x,z) read it.
// growForest(renderer,track,soil,tex,group) plants everything and returns {update(camera,range),density(share),detail({near,mid,floor}),crowns}.
// Three levels: near the camera every spray of leaves is a surface of its own with wood behind it; further on clumps; far away one card per tree,
// photographed at start from the near model, so that all three have the same shape and colour. Levels change over a few metres by dither.
import * as T from './assets/three.js'
import {smooth,hash,noise} from './track.js'
import {hazy,air} from './world.js'

const V=(x=0,y=0,z=0)=>new T.Vector3(x,y,z),mix=(a,b,t)=>a+(b-a)*t,TAU=Math.PI*2
export const GROW={breeze:{value:0},eyeAt:{value:new T.Vector3()},leaf:{value:new T.Color()},band:{value:new T.Vector4(44,52,150,172)},wake:{value:Array.from({length:4},()=>new T.Vector4())}}

export async function loadForest(load){
 const [leaves,leavesN,map]=await Promise.all([load('leaves.webp',1),load('leaves-n.webp',0),load('wood.webp',0)]),i=map.image,c=document.createElement('canvas');c.width=i.width;c.height=i.height
 const x=c.getContext('2d',{willReadFrequently:true});x.drawImage(i,0,0);const P=x.getImageData(0,0,c.width,c.height).data,cover=new Uint8Array(c.width*c.height),pine=new Uint8Array(cover.length);for(let k=0;k<cover.length;k++){cover[k]=P[k*4];pine[k]=P[k*4+1]}
 map.dispose();leaves.anisotropy=8;return {leaves,leavesN,wood:{w:c.width,h:c.height,cover,pine}}
}
// Reads the map at a place, between its points. cell: metres a point.
export function reader(track,{w,h,cover,pine},cell=5){
 const at=(a,x,z)=>{const u=Math.min(w-1.01,Math.max(0,(x-track.ox)/cell-.5)),v=Math.min(h-1.01,Math.max(0,(z-track.oz)/cell-.5)),i=Math.floor(u),j=Math.floor(v),s=u-i,t=v-j,k=j*w+i;return mix(mix(a[k],a[k+1],s),mix(a[k+w],a[k+w+1],s),t)/255}
 return {cover:(x,z)=>at(cover,x,z),pine:(x,z)=>at(pine,x,z)}
}

/* ---------- shapes ---------- */
// Every vertex: position, normal of its own leaf surface, place in the picture, lump: direction out of the crown and how open it lies there,
// kind: how far wind moves it, and 0 for leaves or 1 (smooth) and 2 (scaly) for bark.
class Shape{
 constructor(){this.p=[];this.n=[];this.u=[];this.l=[];this.k=[];this.i=[]}
 // A card on `foot` that points along d, with its surface facing n. cell: number in the picture. bend: how far the tip sinks. fold: roof shape across.
 card(foot,d,n,long,wide,cell,out,open,bend=.12,rows=2,fold=0,sub=null){
  const a=this.p.length/3,side=V().crossVectors(d,n).normalize(),up=V().crossVectors(side,d).normalize(),u0=cell%4/4,v0=1-Math.floor(cell/4)/4,[s0,s1]=sub||[0,1],cols=fold?2:1,q=V(),m=V()
  for(let r=0;r<=rows;r++){const t=r/rows;for(let c=0;c<=cols;c++){const e=c/cols-.5;q.copy(foot).addScaledVector(d,t*long*(1-bend*.3*t)).addScaledVector(side,e*wide).addScaledVector(up,-Math.abs(e)*2*fold*wide);q.y-=bend*long*t*t
    m.copy(up).addScaledVector(d,bend*t).addScaledVector(side,fold?Math.sign(e)*fold*1.2:0).normalize();this.p.push(q.x,q.y,q.z);this.n.push(m.x,m.y,m.z);this.u.push(u0+mix(s0,s1,mix(.004,.996,e+.5))/4,v0-.25+mix(.002,.998,t)/4);this.l.push(out.x,out.y,out.z,open);this.k.push(.25+.75*t,0)}
   if(r)for(let c=0;c<cols;c++){const b=a+(r-1)*(cols+1)+c,e=b+cols+1;this.i.push(b,b+1,e+1,b,e+1,e)}}
 }
 // A round limb along points, from radius r0 to r1.
 limb(path,r0,r1,bark,sides=6,open=.7){
  const a=this.p.length/3,d=V(),x=V(),y=V(),L=path.length
  for(let j=0;j<L;j++){d.subVectors(path[Math.min(L-1,j+1)],path[Math.max(0,j-1)]).normalize();x.set(d.y,-d.x,.13).cross(d).normalize();y.crossVectors(d,x);const t=j/(L-1),r=mix(r0,r1,t)*(j===0&&r0>.12?1.45:1)
   for(let s=0;s<=sides;s++){const g=s/sides*TAU,c=Math.cos(g),n=Math.sin(g),nx=x.x*c+y.x*n,ny=x.y*c+y.y*n,nz=x.z*c+y.z*n;this.p.push(path[j].x+nx*r,path[j].y+ny*r,path[j].z+nz*r);this.n.push(nx,ny,nz);this.u.push(s/sides,path[j].y);this.l.push(nx,ny,nz,open);this.k.push(.10*t,bark)
    if(j&&s<sides){const b=a+(j-1)*(sides+1)+s,e=b+sides+1;this.i.push(b,b+1,e+1,b,e+1,e)}}}
 }
 // A single blade of grass that narrows to its tip and leans over. sort 3: grass, 4: what lies on the ground; `hue` picks its colour.
 blade(foot,lean,high,wide,sort,hue){
  const a=this.p.length/3,side=V(-lean.z,0,lean.x).normalize(),n=V().crossVectors(side,V(lean.x,1,lean.z)).normalize();if(n.y<0)n.negate()
  for(const [t,w] of [[0,1],[.55,.72],[1,0]])for(const e of w?[-1,1]:[0]){this.p.push(foot.x+lean.x*high*t*t+side.x*e*w*wide*.5,foot.y+high*t*(1-.25*t),foot.z+lean.z*high*t*t+side.z*e*w*wide*.5);this.n.push(n.x,n.y,n.z);this.u.push(hue,t);this.l.push(lean.x*.4,1,lean.z*.4,.62+.38*t);this.k.push(.5*t,sort)}
  this.i.push(a,a+1,a+3,a,a+3,a+2,a+2,a+3,a+4)
 }
 // A fallen leaf: two halves, folded along the middle.
 fallen(at,way,long,wide,tilt,hue){
  const a=this.p.length/3,d=V(Math.cos(way),tilt,Math.sin(way)),q=V(-Math.sin(way),.45,Math.cos(way)),r=V(Math.sin(way),.45,-Math.cos(way)),add=(p,n)=>{this.p.push(p.x,p.y,p.z);this.n.push(n.x,n.y,n.z);this.u.push(hue,.5);this.l.push(0,1,0,.8);this.k.push(0,4)}
  const up=V(0,1,0);add(at,up);add(at.clone().addScaledVector(d,long*.45).addScaledVector(q,wide*.5),V(d.z*.4,1,-d.x*.4).normalize());add(at.clone().addScaledVector(d,long),up);add(at.clone().addScaledVector(d,long*.45).addScaledVector(r,wide*.5),V(-d.z*.4,1,d.x*.4).normalize())
  this.i.push(a,a+1,a+2,a,a+2,a+3)
 }
 done(){const g=new T.BufferGeometry(),f=(a,n)=>new T.Float32BufferAttribute(a,n);g.setAttribute('position',f(this.p,3));g.setAttribute('normal',f(this.n,3));g.setAttribute('uv',f(this.u,2));g.setAttribute('lump',f(this.l,4));g.setAttribute('kind',f(this.k,2));g.setIndex(this.i);g.computeBoundingSphere();return g}
}
const dice=seed=>{let s=seed*16807%2147483647||1;const f=(a=0,b=1)=>{s=s*16807%2147483647;return a+(b-a)*(s/2147483647)};f.ball=(o=V())=>{const z=f(-1,1),a=f(0,TAU),r=Math.sqrt(1-z*z);return o.set(r*Math.cos(a),z,r*Math.sin(a))};return f}

// low: where the crown begins, wide and tall: its half axes, all in shares of the height H. clumps of sprays sit near its surface, each on a limb.
function beech(seed,level,{H=22,low=.30,wide=.24,trunk=.24,clumps=78,sprays=5,long=1.30,cells=[0,1,2,3],lean=.03}){
 const r=dice(seed),g=new Shape(),mid=V(0,H*(low+1)*.5,0),half=V(H*wide,H*(1-low)*.52,H*wide),bend=[r(-1,1)*lean,r(-1,1)*lean],stem=y=>V(bend[0]*H*Math.sin(y/H*2.1)+.10*Math.sin(y*.9+seed),y,bend[1]*H*Math.sin(y/H*1.7)),top=H*mix(low,1,.72)
 g.limb([0,.03,.12,.25,.4,.55,.7,.85,1].map(t=>stem(t*top)),trunk,trunk*.22,1,level?5:9)
 const C=[];for(let k=0;k<4000&&C.length<clumps;k++){const d=r.ball(),q=Math.pow(r(.12,1),.42),c=V(d.x*half.x*q,d.y*half.y*q,d.z*half.z*q).multiplyScalar(1+.16*Math.sin(d.x*4+seed)*Math.sin(d.z*5+d.y*3)).add(mid);if(c.y<H*low*.92)continue;if(C.every(o=>o.c.distanceToSquared(c)>(level?1.05:1.15)*H/22))C.push({c,q,d:d.clone()})}
 C.forEach(({c,q,d},k)=>{
  const y=Math.min(top*.97,Math.max(H*low*.62,c.y-.55*Math.hypot(c.x,c.z)-.6)),s=stem(y);if(!level||k%6===0){const m=s.clone().lerp(c,.5);m.y+=.35;g.limb(level?[s,c]:[s,m,c],trunk*(level?.22:.20),.018,1,3,.35)}
  const open=mix(.16,1,smooth(.42,1,q))*mix(.55,1,smooth(H*low,H*.72,c.y)),out=d.clone().multiply(V(1,.85,1)).normalize()
  if(level){const n=out.clone().lerp(r.ball(),.35).normalize(),v=r.ball().cross(n).normalize(),w=H*.118*r(.8,1.3);g.card(c.clone().addScaledVector(v,-w*.5).addScaledVector(out,.35),v,n,w,w,12+(k&1),out,open,.05,1);return}
  for(let i=0;i<3;i++){const n=V(0,.75,0).addScaledVector(out,.5).addScaledVector(r.ball(),.75).normalize(),v=r.ball().cross(n).normalize(),w=long*r(1.0,1.45);g.card(c.clone().addScaledVector(v,-w*.5).addScaledVector(r.ball(),.35),v,n,w,w,12+(i&1),out,open*r(.75,1),r(.05,.2),1)}
  for(let i=0;i<sprays;i++){const a=r.ball().multiplyScalar(.95).addScaledVector(out,.8);a.y=a.y*.55+.05;a.normalize();const n=V(0,1,0).addScaledVector(r.ball(),.85).normalize(),l=long*r(.75,1.2);g.card(c.clone().addScaledVector(a,.30),a,n,l,l*.98,cells[Math.floor(r(0,cells.length-.001))],out,open*r(.85,1),r(.06,.26),2)}
 })
 return g.done()
}
function spruce(seed,level,{H=26,wide=.125,low=.10,trunk=.21,full=1}){
 const r=dice(seed),g=new Shape();g.limb([0,.03,.3,.6,.85,1].map(t=>V(.05*Math.sin(t*5+seed),t*H*.985,0)),trunk,.02,2,level?5:8);let y=H*low
 while(y<H*.985){
  const f=1-y/H,R=H*wide*Math.min(1,f*1.22+.03)*mix(.72,1,smooth(low,low+.16,y/H))*full,n=level?5:Math.round(mix(4,7,smooth(0,.25,f))),a0=r(0,TAU)
  for(let k=0;k<n;k++){const a=a0+k*TAU/n+r(-.25,.25),l=R*r(.80,1.15)*(level?1.05:1),d=V(Math.cos(a),mix(.45,-.16,smooth(0,.55,f))+r(-.06,.06),Math.sin(a)).normalize(),nrm=V(-d.x*d.y,1,-d.z*d.y).addScaledVector(r.ball(),.22).normalize(),out=V(d.x,.35,d.z).normalize()
   if(level){d.y-=.42;d.normalize();nrm.set(d.x*.75,.7,d.z*.75).addScaledVector(r.ball(),.3).normalize()}
   g.card(V(0,y+r(-.12,.12)+(level?.25*l:0),0).addScaledVector(d,.04),d,nrm,l,l*(level?1.38:.94),level?14:6+(k&1),out,mix(.38,1,smooth(.1,.9,1-f*.5))*r(.8,1),level?.06:r(.02,.14),level||f<.5?1:2,level?0:.24)}
  y+=(level?1.25:.52)*mix(.55,1,smooth(0,.35,f))*r(.85,1.15)*H/26
 }
 return g.done()
}
// Shoots from the ground, each with sprays along it.
function bush(seed,level,{H=3.4,wide=.62,shoots=17,cells=[4,5,4,15],long=.95}){
 const r=dice(seed),g=new Shape()
 for(let i=0;i<shoots;i++){const a=i*2.4+r(-.4,.4),q=Math.sqrt((i+.5)/shoots),tip=V(Math.cos(a)*q*H*wide*.8,H*mix(1,.42,q*q)*r(.8,1.05),Math.sin(a)*q*H*wide*.8),foot=V(tip.x*.22,0,tip.z*.22),m=foot.clone().lerp(tip,.5);m.y+=H*.10;if(!level)g.limb([foot,m,tip],.022,.006,1,4,.3)
  const n=level?2:9;for(let k=0;k<n;k++){const t=level?.45+.5*k:mix(.14,1,(k+r(0,.8))/n),p=V().copy(foot).multiplyScalar((1-t)*(1-t)).addScaledVector(m,2*t*(1-t)).addScaledVector(tip,t*t),out=V(p.x,p.y*.7-.2,p.z).normalize(),d=r.ball().multiplyScalar(.8).addScaledVector(out,.8);d.y=Math.abs(d.y)*.6;d.normalize()
   const l=level?H*.72:long*r(.7,1.15),open=mix(.25,1,smooth(.15,.8,p.y/H))*mix(.55,1,q);if(level)g.card(p.clone().addScaledVector(d,-l*.5),d,out.clone().lerp(r.ball(),.3).normalize(),l,l,13,out,open,.05,1);else g.card(p,d,V(0,1,0).addScaledVector(r.ball(),.9).normalize(),l,l,cells[Math.floor(r(0,cells.length-.001))],out,open,r(.08,.3),2)}}
 return g.done()
}
const upright=(seed,cell,n,H,W,tilt=.12)=>{const r=dice(seed),g=new Shape();for(let i=0;i<n;i++){const a=i*Math.PI/n+r(-.2,.2),d=V(r(-tilt,tilt),1,r(-tilt,tilt)).normalize(),o=V(Math.cos(a),0,Math.sin(a));g.card(V(r(-.1,.1)*W,-.03,r(-.1,.1)*W),d,o,H*r(.85,1.1),W,Array.isArray(cell)?cell[i%cell.length]:cell,V(o.x*.3,1,o.z*.3).normalize(),1,.05,2)}return g.done()}
function fern(seed){const r=dice(seed),g=new Shape();for(let i=0;i<9;i++){const a=i*2.4+r(-.3,.3),d=V(Math.cos(a)*.75,r(.55,1.0),Math.sin(a)*.75).normalize(),q=Math.floor(r(0,3.99));g.card(V(0,-.02,0),d,V(-d.x*d.y,1-d.y*d.y,-d.z*d.y).normalize(),r(.75,1.05),.24,8,V(d.x*.5,1,d.z*.5).normalize(),r(.7,1),.55,4,0,[q/4,(q+1)/4])}return g.done()}
const bramble=seed=>{const r=dice(seed),g=new Shape();for(let i=0;i<8;i++){const a=i*2.4,d=V(Math.cos(a),r(.5,1.1),Math.sin(a)).normalize();g.card(V(d.x*.1,0,d.z*.1),d,V(-d.x*d.y,1,-d.z*d.y).normalize(),r(.9,1.3),r(.8,1.05),i%3?15:4,V(d.x*.6,1,d.z*.6).normalize(),r(.6,1),.42,3)}return g.done()}

// What the eye finds in the first metres beside the road: single blades, and last year's leaves with a twig or two.
const turf=seed=>{const r=dice(seed),g=new Shape();for(let i=0;i<14;i++){const a=r(0,TAU),q=.24*Math.sqrt(r()),b=r(0,TAU),l=r(.15,.75);g.blade(V(Math.cos(a)*q,-.01,Math.sin(a)*q),V(Math.cos(b)*l,0,Math.sin(b)*l),r(.07,.21)*(i%5?1:1.45),r(.007,.012),3,r())}return g.done()}
const scatter=seed=>{const r=dice(seed),g=new Shape();for(let i=0;i<11;i++){const a=r(0,TAU),q=.42*Math.sqrt(r());g.fallen(V(Math.cos(a)*q,.036+r(0,.012),Math.sin(a)*q),r(0,TAU),r(.035,.075),r(.022,.042),r(-.12,.30),r())}
 for(let i=0;i<2;i++){const a=r(0,TAU),b=r(0,TAU),l=r(.08,.22),o=V(Math.cos(a)*.2,.04,Math.sin(a)*.2);g.limb([o,V(o.x+Math.cos(b)*l,.05,o.z+Math.sin(b)*l)],.0045,.0025,4,3,.8)}return g.done()}

/* ---------- light on leaves ---------- */
// Both sides of a leaf: what falls on the seen side comes back green, what falls on the other shines through, warmer and more yellow.
const GLSL=`
uniform vec3 leafSky;
vec3 leafLight(float pine,vec3 hue,vec3 n,vec3 lump,float open,vec3 ray,vec3 sunE,vec3 sun,float lit,float sky){
 float side=dot(n,sun),back=side*dot(n,ray);float face=mix(abs(side),max(0.,dot(lump,sun))*.8+.2*abs(side),.45),glow=max(0.,dot(ray,sun));
 float gold=glow*glow*glow;vec3 through=mix(pow(hue,vec3(.80))*mix(vec3(.74,1.10,.46),vec3(1.12,1.10,.36),gold)*(.62+1.1*gold),hue*.45,pine);
 vec3 direct=sunE*lit*.3183*face*(back>0.?through:hue*vec3(.86,1.09,.98));
 // Light that has bounced among sunlit leaves fills the crown with green.
 vec3 inner=sunE*.3183*hue*vec3(.78,1.1,.52)*(.22*lit+.17*sunNear+.040)*(.16+.84*open);
 vec3 shade=hue*(leafSky*sky*(.55+.45*lump.y)*open+under*.3183*(.18+.82*open)*(1.-.6*sky)+bounce*.3183*sunNear*(.45-.45*lump.y)*open);
 // Waxy skin: a whitish gleam of sun and sky on top of the green.
 vec3 half_=normalize(sun-ray);float gleam=pow(max(0.,abs(dot(n,half_))),18.)*(1.-.6*pine);
 return direct+inner+shade+sunE*lit*gleam*.050+leafSky*sky*open*.030*max(0.,lump.y+.3);
}`
function leafMaterial(tex,level,still=false){
 const m=new T.MeshLambertMaterial({map:tex.leaves,alphaTest:.42,alphaToCoverage:true,side:T.DoubleSide})
 const vertex=s=>{
  Object.assign(s.uniforms,{breeze:GROW.breeze,band:GROW.band,wake:GROW.wake,eyeAt:GROW.eyeAt,hand:HAND})
  s.vertexShader=s.vertexShader.replace('#include <common>',`#include <common>
attribute vec4 lump;attribute vec2 kind;uniform float breeze,hand;uniform vec3 eyeAt;uniform vec4 band,wake[4];varying vec4 vLump;varying vec2 vKind;varying vec3 vLeaf;varying float vShow,vHue;`)
   .replace('#include <begin_vertex>',`#include <begin_vertex>
#ifdef USE_INSTANCING
{vec3 root=instanceMatrix[3].xyz;float size=length(instanceMatrix[1].xyz),d=distance(root.xz,eyeAt.xz),q=root.x*.37+root.z*.61;
 vShow=${still?`kind.y>2.5?1.-smoothstep(hand*.7,hand,d):1.-smoothstep(band.x*.86,band.x,d)`:level?'smoothstep(band.x,band.y,d)*(1.-smoothstep(band.z,band.w,d))':'1.-smoothstep(band.x,band.y,d)'};
 vec3 move=vec3(sin(breeze*1.25+q),0.,sin(breeze*1.05+q*1.7))*.030*position.y*kind.x;
 move+=vec3(sin(breeze*5.3+position.x*3.1+q),sin(breeze*6.1+position.z*3.7),cos(breeze*4.7+position.y*2.9))*.022*kind.x*kind.x;
 // The air a car drags along: xy place, z strength, w direction.
 vec3 there=(instanceMatrix*vec4(transformed,1.)).xyz;for(int i=0;i<4;i++){vec2 e=there.xz-wake[i].xy;float k=wake[i].z*exp(-dot(e,e)*.022)*smoothstep(5.,0.,position.y*size-1.);move+=vec3(cos(wake[i].w),.18*sin(breeze*17.+q),sin(wake[i].w))*k*(.7+.5*sin(breeze*21.+q*9.+position.x*4.))*kind.x*.30;}
 transformed+=(vec4(move,0.)*instanceMatrix).xyz/(size*size);
 vHue=fract(q*3.17);if(vShow<=0.)transformed=vec3(0.);}
#else
vShow=1.;vHue=.5;
#endif
vLump=lump;vKind=kind;`)
  s.vertexShader=s.vertexShader.replace('#include <beginnormal_vertex>',`#include <beginnormal_vertex>
{mat3 M=mat3(1.);
#ifdef USE_INSTANCING
M=mat3(instanceMatrix);
#endif
vLeaf=M*normal;}`).replace('#include <fog_vertex>',`#include <fog_vertex>
{mat3 M=mat3(1.);
#ifdef USE_INSTANCING
M=mat3(instanceMatrix);
#endif
vLump.xyz=M*lump.xyz;}`)
 }
 m.onBeforeCompile=s=>{
  vertex(s);s.uniforms.leafSky=GROW.leaf;s.uniforms.facing={value:tex.leavesN}
  s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\nvarying vec4 vLump;varying vec2 vKind;varying vec3 vLeaf;varying float vShow,vHue;uniform sampler2D facing;\nfloat h1(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}\nfloat n1(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+vec2(1,1)),f.x),f.y);}')
   .replace('#include <fog_pars_fragment>',T.ShaderChunk.fog_pars_fragment+GLSL)
   .replace('#include <map_fragment>',`
{float g=grainAt(gl_FragCoord.xy);if(${level?'vShow<1.&&g>vShow':'vShow<1.&&g>vShow'})discard;}
vec4 face=vec4(0.,0.,1.,0.);
if(vKind.y<.5){diffuseColor=texture2D(map,vMapUv);vec2 a=dFdx(vMapUv)*2048.,b=dFdy(vMapUv)*2048.;float small=max(0.,.5*log2(max(dot(a,a),dot(b,b))));diffuseColor.a=min(1.,diffuseColor.a*(1.+.22*small));face=texture2D(facing,vMapUv);
 ${level||still?'':`// From a few metres on the picture of a spray blurs into one big leaf. Light and gaps from leaf to leaf come back here: each of the three hundred leans its own way.
 {float f=smoothstep(.2,1.5,small);vec2 q=vMapUv*66.+vLump.xy*9.;float la=n1(q)*.62+n1(q*2.3+7.)*.38;face.b*=mix(1.,.22+1.75*smoothstep(.26,.74,la),f*.85);face.xy+=(vec2(n1(q+31.),n1(q+57.))-.5)*1.7*f;diffuseColor.a*=mix(1.,smoothstep(.20,.40,la),f);diffuseColor.rgb*=mix(vec3(1.),mix(vec3(.74,.80,.9),vec3(1.08,1.13,.90),n1(q*.9+91.)),f);}`}
 // A surface seen from its edge would stick out as a splinter.
 ${still?'':`diffuseColor.a*=smoothstep(.06,${level?'.30':'.20'},abs(dot(normalize(vLeaf),normalize(vHaze))));`}
 diffuseColor.rgb*=mix(vec3(.78,.87,.86),vec3(1.12,1.12,.96),vHue);
 ${still?'diffuseColor.rgb=mix(diffuseColor.rgb,diffuseColor.rgb*vec3(1.20,1.42,1.05)*mix(.75,1.25,smoothstep(.26,.45,vMapUv.y)),step(.5,vMapUv.x)*step(.25,vMapUv.y)*step(vMapUv.y,.5));':''}
 ${level?`// A clump is hundreds of leaves: depth between them in lumps of half a metre, and a torn edge.
 float lumps=n1(vMapUv*80.+vLump.xy*7.),fine_=n1(vMapUv*205.);face.b*=.16+1.6*smoothstep(.26,.74,lumps*.6+fine_*.4);face.xy+=vec2(n1(vMapUv*80.+31.)-.5,lumps-.5)*1.3;diffuseColor.a*=smoothstep(.10,.36,lumps*.6+fine_*.4);`:''}
}${still?`else if(vKind.y>2.5){
 // Blades: dark and moist at the foot, a few of them straw. Fallen leaves: beech brown, some bleached; a twig has its colour from its place.
 face=vec4(.5,.5,1.,1.);float pick=fract(vMapUv.x*7.31+vHue);
 diffuseColor=vec4(vKind.y<3.5?mix(vec3(.060,.080,.026),mix(vec3(.150,.215,.066),vec3(.40,.34,.18),step(.84,pick)),vMapUv.y):mix(vec3(.095,.056,.028),mix(vec3(.25,.14,.062),vec3(.38,.29,.18),step(.72,pick)),pick),1.);
}`:''}else{
 // Beech: smooth grey with lichen and moss at the foot. Spruce: brown scales.
 vec2 q=vec2(vMapUv.x*6.,vMapUv.y);float rough=n1(q*vec2(3.,1.1))*.6+n1(q*vec2(9.,7.))*.4,scale=n1(q*vec2(5.,9.))*n1(q*vec2(11.,3.)+3.);
 diffuseColor=vec4(vKind.y<1.5?mix(vec3(.085,.080,.068),vec3(.21,.205,.18),smoothstep(.3,.75,rough)):mix(vec3(.050,.034,.024),vec3(.15,.11,.085),smoothstep(.12,.5,scale)),1.);
 diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.045,.062,.018),smoothstep(3.2,.2,vMapUv.y+2.*rough)*.75);
}`)
   .replace('#include <lights_fragment_end>',`#include <lights_fragment_end>
{vec3 ray=normalize(vHaze),n=normalize(vLeaf),l=normalize(vLump.xyz),sunE=vec3(0.);
#if NUM_DIR_LIGHTS>0
sunE=directionalLights[0].color;
#endif
 float open=vLump.w*(vKind.y<.5?mix(.55,1.,face.b):1.);
 // Flecks of sun find their way deep into a crown.
 {vec3 at=cameraPosition+vHaze;float fleck=smoothstep(.60,.70,.6*n1(at.xz*1.1+at.y*.55)+.4*n1(at.zx*2.9-at.y*1.3));sunLit=max(sunLit,fleck*min(1.,.22+1.6*sunNear)*open);}
 if(vKind.y<.5${still?'||vKind.y>2.5':''}){${level?'n=normalize(mix(n*sign(dot(n,l)+1e-4),l,.62));':still?'':'n=normalize(mix(n*sign(dot(n,l)+1e-4),l,.40));'}n=normalize(n+(vec3(face.xy*2.-1.,0.)*.85).xzy);reflectedLight.directDiffuse=leafLight(${still?'vKind.y>2.5?step(3.5,vKind.y):':''}step(.5,vMapUv.x)*(step(.5,vMapUv.y)*step(vMapUv.y,.75)+step(vMapUv.x,.75)*step(vMapUv.y,.25)),diffuseColor.rgb,n,l,open,ray,sunE,hazeSun,sunLit,skySeen);}
 else reflectedLight.directDiffuse=diffuseColor.rgb*(sunE*.3183*sunLit*max(0.,dot(n,hazeSun))+leafSky*skySeen*(.6+.4*n.y)*open+under*.3183*(1.-.5*skySeen)+bounce*.3183*sunNear*(.5-.5*n.y));
 reflectedLight.indirectDiffuse=vec3(0.);}`)
 }
 m.defines={CROWN:'smoothstep(.0,1.,vLump.w)*'+(still?'.0':'.55'),LEAFY:still?'1.8':'.15'}
 hazy(m);m.customProgramCacheKey=()=>'leaf'+level+still;return {m}
}

/* ---------- species ---------- */
// name: near and middle model, height it was drawn at, half its width.
const KINDS=[
 {near:()=>spruce(3,0,{}),mid:()=>spruce(3,1,{}),H:26,W:3.7,pine:1},
 {near:()=>spruce(9,0,{H:28,wide:.105,low:.24}),mid:()=>spruce(9,1,{H:28,wide:.105,low:.24}),H:28,W:3.5,pine:1},
 {near:()=>spruce(5,0,{H:9,wide:.21,low:.03,trunk:.09}),mid:()=>spruce(5,1,{H:9,wide:.21,low:.03,trunk:.09}),H:9,W:2.2,pine:1},
 {near:()=>beech(7,0,{H:25,low:.46,wide:.15,trunk:.21,clumps:56,lean:.05}),mid:()=>beech(7,1,{H:25,low:.46,wide:.15,trunk:.21,clumps:92,lean:.05}),H:25,W:5.0},
 {near:()=>beech(11,0,{}),mid:()=>beech(11,1,{clumps:150}),H:22,W:6.6},
 {near:()=>beech(17,0,{H:20,low:.24,wide:.27,clumps:84,trunk:.26,cells:[0,1,4,2]}),mid:()=>beech(17,1,{H:20,low:.24,wide:.27,clumps:150,trunk:.26}),H:20,W:6.8},
 {near:()=>bush(4,0,{}),mid:()=>bush(4,1,{}),H:3.4,W:2.5}]
const FLOOR=[
 {make:()=>fern(2)},{make:()=>upright(3,9,3,1.05,1.05)},{make:()=>upright(5,[10,11,10],4,.80,.72,.2)},{make:()=>upright(6,[11,10,11],4,1.0,.85,.22)},{make:()=>bramble(8)},{make:()=>upright(12,[10],3,.22,.62,.3)},{make:()=>turf(4)},{make:()=>scatter(9)}]
const CLOSE=[6,7],HAND={value:13}   // these two stand only within so many metres of a slow camera; farther for the long lens of a camera on its post

/* ---------- far cards ---------- */
// Each near model photographed from the side: colour and cover, and the way its leaves face.
function photograph(renderer,tex,models){
 const w=4096,h=1024,make=o=>new T.WebGLRenderTarget(w,h,{generateMipmaps:true,minFilter:T.LinearMipmapLinearFilter,magFilter:T.LinearFilter,anisotropy:4,...o}),color=make({type:T.UnsignedByteType,colorSpace:T.SRGBColorSpace}),face=make({type:T.UnsignedByteType}),scene=new T.Scene(),eye=new T.OrthographicCamera(-1,1,1,0,1,80),was=renderer.getRenderTarget(),auto=renderer.autoClear,old=renderer.getClearColor(new T.Color()),oldA=renderer.getClearAlpha()
 const shoot=part=>new T.ShaderMaterial({side:T.DoubleSide,toneMapped:false,uniforms:{map:{value:tex.leaves},facing:{value:tex.leavesN}},vertexShader:'attribute vec4 lump;attribute vec2 kind;varying vec2 v,k;varying vec3 n;varying vec4 l;void main(){v=uv;k=kind;n=normal;l=lump;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader:`uniform sampler2D map,facing;varying vec2 v,k;varying vec3 n;varying vec4 l;void main(){vec4 c=k.y<.5?texture2D(map,v):vec4(k.y<1.5?vec3(.14,.135,.115):vec3(.09,.065,.05),1.);if(c.a<.4)discard;
 ${part?'vec3 m=normalize(normalize(l.xyz)+.35*n*(gl_FrontFacing?1.:-1.));float o=l.w*(k.y<.5?mix(.5,1.,texture2D(facing,v).b):1.);gl_FragColor=vec4(m.x*.5+.5,m.y*.5+.5,o,1.);':'gl_FragColor=vec4(c.rgb,1.);'}}`})
 const mats=[shoot(0),shoot(1)],mesh=new T.Mesh(models[0].near,mats[0]);scene.add(mesh);mesh.frustumCulled=false;renderer.setClearColor(0,0);renderer.autoClear=false
 ;[color,face].forEach((t,i)=>{renderer.setRenderTarget(t);if(i)renderer.setClearColor(new T.Color(.5,.8,.5),1);else renderer.setClearColor(new T.Color(.05,.09,.03).convertLinearToSRGB(),0);renderer.clear();mesh.material=mats[i]
  models.forEach((m,k)=>{Object.assign(eye,{left:-m.W,right:m.W,top:m.H*1.005,bottom:0});eye.position.set(0,0,40);eye.updateProjectionMatrix();mesh.geometry=m.near;t.viewport.set(k*w/8,0,w/8,h);t.scissor.set(k*w/8,0,w/8,h);t.scissorTest=true;renderer.setRenderTarget(t);renderer.render(scene,eye)});t.viewport.set(0,0,w,h);t.scissorTest=false})
 renderer.setRenderTarget(was);renderer.autoClear=auto;renderer.setClearColor(old,oldA);for(const m of mats)m.dispose()
 return [color.texture,face.texture]
}
// The outline of a model at four heights, in shares of its half width: cards cover little empty air.
const outline=m=>{const P=m.near.attributes.position,at=[0,.33,.68,1],w=[.04,.04,.04,.04];for(let i=0;i<P.count;i++){const y=P.getY(i)/m.H,x=Math.min(1,Math.abs(P.getX(i))/m.W);for(let k=0;k<3;k++)if(y>=at[k]-.02&&y<=at[k+1]+.02){w[k]=Math.max(w[k],x);w[k+1]=Math.max(w[k+1],x)}}return w}
function cardMaterial(color,face,models){
 const atlas=(toward,shadow)=>s=>{
  Object.assign(s.uniforms,{breeze:GROW.breeze,band:GROW.band,eyeAt:GROW.eyeAt})
  s.vertexShader=s.vertexShader.replace('#include <common>',`#include <common>
attribute float kind;uniform float breeze;uniform vec3 eyeAt;uniform vec4 band;const vec4 hull[8]=vec4[8](${[...models,{}].map(m=>m.near?`vec4(${outline(m).map(x=>x.toFixed(2))})`:'vec4(1.)').join()});varying float vUp,vShow;varying vec3 vAcross;`)
   .replace('#include <uv_vertex>','#include <uv_vertex>\nvec3 root=instanceMatrix[3].xyz;float flip=fract(root.x*.37+root.z*.61)<.5?-1.:1.;vec4 cut=hull[int(kind+.5)];float slim=uv.y<.2?cut.x:uv.y<.5?cut.y:uv.y<.8?cut.z:cut.w;vMapUv=vec2(((uv.x-.5)*slim*flip*.97+.5+kind)*.125,uv.y*.995);vUp=uv.y;')
   .replace('#include <begin_vertex>',`vec3 to=${toward};to=normalize(vec3(to.x,0.,to.z)+1e-5);vec3 across=vec3(to.z,0.,-to.x);vAcross=across*flip;
vec3 transformed=vec3(across.x*position.x*slim,position.y,across.z*position.x*slim);
{float g=sin(breeze*1.3+root.x*.07+root.z*.05)*.6+sin(breeze*2.9+root.x*.31)*.4;transformed.x+=g*.010*uv.y*uv.y;}
${shadow?`vShow=1.;
if(kind>2.5&&kind<5.5){float H=length(instanceMatrix[1].xyz),W=length(instanceMatrix[0].xyz);vec3 sun=${toward};float up=length(sun.xz),t=(uv.y-.665)/.335,L=length(vec2(.335*H*up,.46*W*sun.y));if(uv.y>.2){transformed.y=.665+t*L*up/H;transformed.xz-=normalize(sun.xz+1e-5)*t*L*sun.y/W;}}`:'vShow=smoothstep(band.z,band.w,distance(root.xz,eyeAt.xz));if(vShow<=0.)transformed=vec3(0.);'}`)
 }
 const m=new T.MeshLambertMaterial({map:color,alphaTest:.33,alphaToCoverage:true,side:T.DoubleSide}),turned=atlas('cameraPosition-root');
 m.defines={CROWN:'smoothstep(.12,.55,vUp)',LEAFY:'.14'}
 m.onBeforeCompile=s=>{turned(s);s.uniforms.leafSky=GROW.leaf;s.uniforms.facing={value:face}
  s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\nvarying float vUp,vShow;varying vec3 vAcross;uniform sampler2D facing;').replace('#include <fog_pars_fragment>',T.ShaderChunk.fog_pars_fragment+GLSL)
   .replace('#include <map_fragment>',`if(vShow<1.&&grainAt(gl_FragCoord.xy)>vShow)discard;
#include <map_fragment>
{vec2 a=dFdx(vMapUv)*vec2(4096.,1024.),b=dFdy(vMapUv)*vec2(4096.,1024.);diffuseColor.a=min(1.,diffuseColor.a*(1.+.18*max(0.,.5*log2(max(dot(a,a),dot(b,b))))));}`)
   .replace('#include <lights_fragment_end>',`#include <lights_fragment_end>
{vec3 f=texture2D(facing,vMapUv).xyz,ray=normalize(vHaze),out_=normalize(vec3(ray.x,0.,ray.z));vec2 e=f.xy*2.-1.;vec3 n=normalize(normalize(vAcross)*e.x+vec3(0.,e.y,0.)-out_*sqrt(max(0.04,1.-dot(e,e)))),sunE=vec3(0.);
#if NUM_DIR_LIGHTS>0
sunE=directionalLights[0].color;
#endif
 float open=f.z*mix(.55,1.,smoothstep(0.,.5,vUp));reflectedLight.directDiffuse=leafLight(step(vMapUv.x,.375),diffuseColor.rgb,n,n,open,ray,sunE,hazeSun,sunLit*smoothstep(.10,.55,open),skySeen);reflectedLight.indirectDiffuse=vec3(0.);}`)}
 const depth=new T.MeshDepthMaterial({depthPacking:T.RGBADepthPacking,map:color,alphaTest:.4,side:T.DoubleSide});depth.onBeforeCompile=s=>{atlas('vec3(viewMatrix[0][2],viewMatrix[1][2],viewMatrix[2][2])',true)(s)
  // A flat picture has no gaps between the boughs that a crown has in depth: clumps of half a metre to a metre let the sun through, so that pools of light lie on the road.
  s.fragmentShader=s.fragmentShader.replace('#include <common>',`#include <common>
varying float vUp;float bit(vec2 i){return fract(sin(dot(i,vec2(12.9898,78.233)))*43758.5453);}
float clump(vec2 p){vec2 i=floor(p),f=fract(p);f*=f*(3.-2.*f);return mix(mix(bit(i),bit(i+vec2(1.,0.)),f.x),mix(bit(i+vec2(0.,1.)),bit(i+vec2(1.)),f.x),f.y);}`)
   .replace('#include <alphatest_fragment>',`#include <alphatest_fragment>
if(vUp>.34&&clump(vMapUv*vec2(118.,34.))*.65+clump(vMapUv*vec2(290.,84.)+9.)*.35>.50)discard;`)}
 hazy(m);m.customProgramCacheKey=()=>'tree card';return {m,depth}
}

/* ---------- planting ---------- */
export function growForest(renderer,track,soil,tex,wood,group,{card,keep}){
 const models=KINDS.map(k=>({...k,near:k.near(),mid:k.mid()})),[color,face]=photograph(renderer,tex,models),far=cardMaterial(color,face,models),near=leafMaterial(tex,0),mid=leafMaterial(tex,1),low=leafMaterial(tex,0,true)
 const trees=[],p={},near_={},put=(x,z,kind,size,lean=0,way=0,wide=1)=>trees.push({x,z,y:soil.ground(x,z)-.12,kind,size,turn:hash(x,z)*TAU,lean,way,wide})
 const species=(x,z,edge)=>{const r=hash(x*1.3,z),fir=wood.pine(x,z)*.75+.55*(noise(x/70+5,z/70)-.5);return fir>.36?(r<.42?0:r<.78?1:r<.88&&edge?2:3):edge?(r<.44?4:r<.84?5:r<.93?3:0):(r<.62?3:r<.80?4:r<.9?1:5)}
 // Rows beside the road, from the rail: hedge, forest edge, then deeper trees.
 const ROWS=[[1.5,1.6,2.7,'bush'],[2.6,1.7,4.6,'edge'],[5.4,2.6,4.8,'edge'],[8.2,3.0,5.2,'bush'],[9.2,3.4,5.6,''],[14,4,7,'bush'],[21,6,9,'bush'],[13.8,4.2,6.4,''],[19.5,5.5,7,''],[26,6,7.5,''],[33,7,8,''],[41,8,9,''],[50,8,10,''],[58,8,11,'']]
 ROWS.forEach(([from,deep,gap,sort],row)=>{for(let s=0;s<track.length;s+=gap)for(const side of [-1,1]){
  const at=s+hash(s,row)*gap,past=from+hash(row,s+side)*deep,r=hash(s*1.7,side+row);track.at(at,side*(past+track.rail(at,side)),p);const x=p.x,z=p.z,c=wood.cover(x,z)
  if(r>smooth(.22,.62,c)*(sort==='bush'?.80:.95)+(sort==='bush'?.05:.004))continue
  const q=track.nearest(x,z,90);if(q.past<from-.8||keep(at,side,past,x,z))continue                       // another part of the circuit, a hut, the pits or a camera
  const tall=hash(z,x);track.at(at,side*(track.half(at)-.5),near_);const over=smooth(.12,.55,wood.cover(near_.x,near_.z))   // how far the wood closes over the road here
  if(sort==='bush'){put(x,z,6,.45+.75*tall*tall+.25*hash(x,3));continue}
  const rim=sort==='edge'||Math.min(wood.cover(x+14,z),wood.cover(x-14,z),wood.cover(x,z+14),wood.cover(x,z-14))<.4,kind=species(x,z,rim);if(rim&&sort!=='edge')put(x+6*hash(x,1)-3,z+6*hash(z,1)-3,6,.8+.7*tall,0,0,1.2);put(x,z,kind,(kind===2?.55+.7*tall:mix(.76,.90,over)+.42*tall),sort==='edge'&&kind>2?.03+(.07+.17*over)*hash(x,8):.02*hash(z,4),Math.atan2(side*p.tz,-side*p.tx),kind>2?1+.38*over:1)
 }})
 const x1=track.ox+(track.nx-1)*track.cell,z1=track.oz+(track.nz-1)*track.cell
 // Squares of 40 m within sight of the road.
 const sight=new Set(),square=(x,z)=>Math.floor(x/40)*4096+Math.floor(z/40);for(let i=0;i<track.n;i+=6)for(let a=-4;a<=4;a++)for(let b=-4;b<=4;b++)if(a*a+b*b<18)sight.add(square(track.x[i]+a*40,track.z[i]+b*40))
 // Woods away from the road: close stand within sight of it, wider crowns and fewer trees on the far hills.
 for(const [cell,to,wide0] of [[11.5,190,1.25],[25,1e9,2.2]])for(let gx=track.ox;gx<x1;gx+=cell)for(let gz=track.oz;gz<z1;gz+=cell){const x=gx+hash(gx,gz)*cell*.94,z=gz+hash(gz,gx)*cell*.94;if(hash(x*.37,z*.71)>smooth(.25,.7,wood.cover(x,z))*.97||sight.has(square(x,z))!==(to<200)||to<200&&track.nearest(x,z,90).d<=66)continue;
  const rim=Math.min(wood.cover(x+15,z),wood.cover(x-15,z),wood.cover(x,z+15),wood.cover(x,z-15))<.42,kind=species(x,z,rim);put(x,z,kind===2&&!rim?0:kind,(kind===2?1.1:.72)+.40*hash(z,x),0,0,rim?1.15:wide0);if(rim&&to<200)for(let k=0;k<3;k++)put(x+(hash(x,k)-.5)*15,z+(hash(z,k+4)-.5)*15,6,.8+.8*hash(x,z+k),0,0,1.3)}
 // Cards: one mesh for every square of 256 m.
 const cells=new Map(),size=256,m4=new T.Matrix4(),q4=new T.Quaternion(),e=new T.Euler(),up=V(0,1,0),at3=V(),big=V(),tint=new T.Color(),blocks=new Map(),crowns=[],hue=t=>{const v=.80+.40*hash(t.x,1),warm=hash(t.z,2);return tint.setRGB(v*(.85+.22*warm),v,v*(1.02-.14*warm))}
 for(const t of trees){const k=Math.floor(t.x/size)*4096+Math.floor(t.z/size);if(!cells.has(k))cells.set(k,[]);cells.get(k).push(t);const M=models[t.kind];if(t.kind!==6)crowns.push(t.x,t.z,M.W*t.size*t.wide*.86,t.y+M.H*t.size,t.y+M.H*t.size*(M.pine?.12:.34))
  if(track.nearest(t.x,t.z,72).i<0)continue;const b=Math.floor(t.x/32)*4096+Math.floor(t.z/32);if(!blocks.has(b))blocks.set(b,[]);blocks.get(b).push(t)}
 // A tree that leans over the road leans in its picture and its shadow too.
 const upright=(t,w,h)=>{m4.compose(at3.set(t.x,t.y,t.z),q4.identity(),big.set(w,h,w));if(t.lean){m4.elements[4]=h*Math.sin(t.lean)*Math.sin(t.way);m4.elements[6]=h*Math.sin(t.lean)*Math.cos(t.way)}return m4}
 const list=[]
 for(const l of cells.values()){
  l.sort((a,b)=>hash(a.x,a.z+7)-hash(b.x,b.z+7));const g=card.clone(),mesh=new T.InstancedMesh(g,far.m,l.length);g.setAttribute('kind',new T.InstancedBufferAttribute(Float32Array.from(l,t=>t.kind),1));let sx=0,sz=0
  l.forEach((t,i)=>{const M=models[t.kind];mesh.setMatrixAt(i,upright(t,M.W*2*t.size*t.wide,M.H*t.size));mesh.setColorAt(i,hue(t));sx+=t.x;sz+=t.z})
  mesh.castShadow=true;mesh.receiveShadow=true;mesh.customDepthMaterial=far.depth;mesh.onBeforeShadow=(a,b,c,lamp)=>{mesh.full=mesh.count;if(lamp.right<60)mesh.count=0};mesh.onAfterShadow=()=>{mesh.count=mesh.full};mesh.computeBoundingSphere()
  // Tops of some of its trees, to judge whether any of it can be seen.
  const tops=[];for(let i=0;i<l.length;i+=Math.max(1,Math.floor(l.length/48)))tops.push(l[i].x,l[i].z,l[i].y+models[l[i].kind].H*l[i].size)
  list.push({g:mesh,x:sx/l.length,z:sz/l.length,count:l.length,tops,seen:true});group.add(mesh)
 }
 // Near and middle trees: filled anew whenever the camera has moved a few metres. The camera draws what stands before it (the first `seen` of a list).
 // The mirror is a hand wide: it draws the middle trees alone, those before the camera and those behind it (`all`), and createRear in view.js lets them stand close too.
 let eye=null;const CAP=[260,900],stock=(geo,mat,cap)=>{const m=new T.InstancedMesh(geo,mat.m,cap);m.receiveShadow=true;m.frustumCulled=false;m.count=0;m.instanceMatrix.setUsage(T.DynamicDrawUsage);m.setColorAt(0,tint.set('#fff'));m.instanceColor.setUsage(T.DynamicDrawUsage);group.add(m);m.seen=m.all=0;m.onBeforeRender=(a,b,c)=>{m.count=c===eye?m.seen:mat===mid?m.all:0};return m}
 const live=models.map(m=>[stock(m.near,near,CAP[0]),stock(m.mid,mid,CAP[1])]),plants=FLOOR.map((f,i)=>stock(f.make(),low,i===5?9000:CLOSE.includes(i)?1100:4500))
 // Shadows come from the pictures of the trees, turned to the sun: six triangles each, and the light falls through the same gaps between the sprays.
 // The sharp map gets the trees whose shadows reach into it, the wide one whole squares.
 const cast=new T.InstancedMesh(card.clone(),far.m,1200),castKind=new T.InstancedBufferAttribute(new Float32Array(1200),1);cast.geometry.setAttribute('kind',castKind);cast.customDepthMaterial=far.depth;cast.castShadow=true;cast.frustumCulled=false;cast.held=cast.count=0;cast.setColorAt(0,tint.set('#fff'));group.add(cast)
 cast.onBeforeRender=()=>{cast.count=0};cast.onBeforeShadow=(a,b,c,lamp)=>{cast.count=lamp.right<60?cast.held:0};cast.onAfterShadow=()=>{cast.count=0}
 const shadows=()=>{   // sun: toward it. The map lies around the followed car; ten metres more, so that the list holds while it moves.
  const sun=air.hazeSun.value,l=Math.hypot(sun.x,sun.z)||1,ux=sun.x/l,uz=sun.z/l,tilt=l/Math.max(.12,sun.y),R=36,far_=Math.min(150,R*1.6+28*tilt),a=Math.floor(lamp.x/32),b=Math.floor(lamp.z/32),r=Math.ceil(far_/32);let k=0
  for(let i=-r;i<=r;i++)for(let j=-r;j<=r;j++)for(const t of blocks.get((a+i)*4096+b+j)||[]){
   const M=models[t.kind],dx=t.x-lamp.x,dz=t.z-lamp.z,w=M.W*t.size*t.wide,along=dx*ux+dz*uz,side=Math.abs(dz*ux-dx*uz);if(side>R+w||along<-R*1.5-w||along>R*1.5+w+Math.min(M.H*t.size*tilt,34)||k>=1200)continue
   castKind.array[k]=t.kind;cast.setMatrixAt(k++,upright(t,2*w,M.H*t.size))}
  cast.held=k;castKind.needsUpdate=cast.instanceMatrix.needsUpdate=true}
 let lens=0,looked=-1;const lamp=V(1e9,0,0),lit=V(),set={floor:1,near:48,mid:165},
  // A long lens brings far trees close, so it gets the fine ones farther out.
  reachOut=()=>{const zoom=lens?Math.min(1.6,Math.max(1,Math.tan(Math.PI/6)/Math.tan(lens*Math.PI/360))):1,n=set.near*zoom,m=Math.max(set.mid,n+30);GROW.band.value.set(n-4,n+4,m-11,m+11)},
  where=V(1e9,0,0),matrix=t=>{q4.setFromEuler(e.set(0,t.turn,0));if(t.lean){const tip=new T.Quaternion().setFromAxisAngle(at3.set(Math.cos(t.way),0,-Math.sin(t.way)),t.lean);q4.premultiply(tip)}return m4.compose(at3.set(t.x,t.y,t.z),q4,big.set(t.size*(t.wide||1),t.size,t.size*(t.wide||1)))}
 // Undergrowth along 32 m of one side of the road, made when it is first needed.
 const strips=new Map(),STRIP=32,strip=k=>{
  let l=strips.get(k);if(l)return l;l=[];const side=k%2?1:-1,s0=Math.floor(k/2)*STRIP,o={}
  for(let i=0;i<420;i++){const a=hash(k*3.1,i),b=hash(i*1.7,k+.5),s=s0+a*STRIP,past=b<.42?-.55+1.5*hash(i,k+2):.4+13*Math.pow(hash(i,k+3),1.5);if(track.pitAt(s,side,3)&&past>-1)continue;track.at(s,side*(track.rail(s,side)+past),o);const w=smooth(.2,.6,wood.cover(o.x,o.z)),r=hash(o.x*7,o.z*3),patch=noise(o.x*.22,o.z*.22);if(past<1&&patch<.30)continue
   const kind=past<.9?(r<.86?2:3):w>.5?(patch>.62?1:patch>.36?0:r<.4?4:2):r<.2?3:2;if(w>.5&&past>1&&r>.80)continue
   l.push({x:o.x,z:o.z,y:soil.ground(o.x,o.z,Math.round(s/4)%track.n)-.04,kind,size:(w<.3&&past>1?.5:kind===4?.8:kind<2?.9:past<.9?.55:.85)*(.6+.75*hash(i,k+9)),turn:a*TAU*7,lean:0,dice:hash(o.x,o.z)})}
  // Short grass between tarmac and rail, thick only close to the camera.
  for(let i=0;i<900;i++){const s=s0+hash(k,i+.3)*STRIP,h=track.half(s),room=track.rail(s,side)-h-.35;if(room<.3)continue;track.at(s,side*(h+.22+room*hash(i+.7,k)),o);if(noise(o.x*.6,o.z*.6)<.34)continue;l.push({x:o.x,z:o.z,y:soil.ground(o.x,o.z,Math.round(s/4)%track.n)-.03,kind:5,size:.40+.95*hash(i,k+4)*noise(o.x*.3,o.z*.3),turn:i,lean:0,dice:hash(o.x,o.z)})}
  strips.set(k,l);return l}
 // Blades and litter on the same strips, from the edge of the tarmac to just behind the rail: grass in patches, leaves gathered under the rail.
 const beds=new Map(),bed=k=>{
  let l=beds.get(k);if(l)return l;if(beds.size>40)beds.clear();l=[];const side=k%2?1:-1,s0=Math.floor(k/2)*STRIP,o={}
  for(let i=0;i<840;i++){const s=s0+hash(k*1.9,i+.6)*STRIP,h=track.half(s),room=track.rail(s,side)-h+.5;if(room<.45||room>7&&i%2)continue;const u=hash(i*1.3,k+.2),out=.06+(room-.06)*u;if(track.pitAt(s,side,3))continue;track.at(s,side*(h+out),o)
   const grown=noise(o.x*.6,o.z*.6),w=smooth(.2,.6,wood.cover(o.x,o.z)),leaf=hash(o.x*5,o.z*9)<.10+.34*w*smooth(.35,.95,u)
   if(!leaf&&grown<.30)continue;l.push({x:o.x,z:o.z,y:soil.ground(o.x,o.z,Math.round(s/4)%track.n)-(leaf?.028:.02),kind:leaf?7:6,size:leaf?.8+.5*hash(i,k):.55+.95*grown,turn:i*2.4,lean:0,dice:hash(o.x,o.z)})}
  beds.set(k,l);return l}
 const ahead=V(),fill=(m,l)=>{let k=0;for(const pass of [1,0])for(const t of l){if(t.seen!==pass||!pass&&!t.back)continue;if(k>=m.instanceMatrix.count)break;m.setMatrixAt(k,t.m||(t.m=matrix(t).clone()));m.setColorAt(k++,t.hue||(t.hue=hue(t).clone()));if(pass)m.seen=k}m.all=m.count=k;m.visible=k>0
  for(const a of [m.instanceMatrix,m.instanceColor]){a.clearUpdateRanges();a.addUpdateRange(0,k*a.itemSize);a.needsUpdate=true}}
 const refill=(x,z,sight)=>{
  where.set(x,0,z);const near=live.map(()=>[]),mid=live.map(()=>[]),c=GROW.band.value,R=c.w+12,a=Math.floor(x/32),b=Math.floor(z/32),r=Math.ceil(R/32),half=Math.atan(Math.tan(eye.fov*Math.PI/360)*Math.max(1,eye.aspect))+.22,cs=Math.cos(Math.min(3.1,half)),level=Math.hypot(ahead.x,ahead.z)
  const front=(t,d,wide)=>+(d<wide+6||level<.5||((t.x-x)*ahead.x+(t.z-z)*ahead.z)/level>d*cs-wide)
  for(let i=-r;i<=r;i++)for(let j=-r;j<=r;j++)for(const t of blocks.get((a+i)*4096+b+j)||[]){
   const d=Math.hypot(t.x-x,t.z-z);if(d>R)continue;t.seen=front(t,d,9)&&+sight.sees(t.x,t.z,t.y+models[t.kind].H*t.size);t.back=level>.5&&((t.x-x)*ahead.x+(t.z-z)*ahead.z)/level<9-d*.82
   if(d<c.y+10)near[t.kind].push(t);mid[t.kind].push(t)}
  live.forEach((l,k)=>{fill(l[0],near[k]);for(const t of mid[k])if(t.seen&&Math.hypot(t.x-x,t.z-z)<c.x-10)t.seen=0;fill(l[1],mid[k])})
  const f=plants.map(()=>[]),home=track.nearest(x,z,90);if(home.i>=0&&set.floor){const s=home.along,reach=Math.min(60,Math.max(c.x,24));for(let d=-Math.ceil(reach/STRIP);d<=Math.ceil(reach/STRIP);d++){const u=Math.floor((((s+d*STRIP)%track.length)+track.length)%track.length/STRIP);for(const side of [0,1])for(const t of strip(u*2+side)){const away=Math.hypot(t.x-x,t.z-z);if(away>(t.kind===5?Math.min(26,reach):reach)+6||t.dice>set.floor)continue;t.seen=front(t,away,2);f[t.kind].push(t)}}}
  plants.forEach((m,k)=>{if(!CLOSE.includes(k))fill(m,f[k])})
 }
 // The first metres are filled more often, and not at all at speed, where they would be a blur.
 const spot=V(1e9,0,0);let pace=0,last=null,slow=1
 const kneel=(x,z)=>{
  spot.set(x,0,z);HAND.value=eye.fov<38&&pace<2?24:13;const f=[[],[]],home=set.floor>=.5&&slow>0?track.nearest(x,z,40):{i:-1},level=Math.hypot(ahead.x,ahead.z),cs=Math.cos(Math.min(3.1,Math.atan(Math.tan(eye.fov*Math.PI/360)*Math.max(1,eye.aspect))+.2))
  if(home.i>=0){const u0=Math.floor(home.along/STRIP),n=Math.floor(track.length/STRIP);for(const d of [-1,0,1])for(const side of [0,1])for(const t of bed(((u0+d+n)%n)*2+side)){const dx=t.x-x,dz=t.z-z,away=Math.hypot(dx,dz);if(away>HAND.value+2||t.dice>slow*set.floor||level>.5&&away>2&&(dx*ahead.x+dz*ahead.z)/level<away*cs-1.5)continue;t.seen=1;f[t.kind-6].push(t)}}
  CLOSE.forEach((k,i)=>fill(plants[k],f[i]))
 }
 return {crowns:Float32Array.from(crowns),trees:trees.length,models,
  // lamp_: middle of the sharp shadow map; sight: what can be seen from the camera (sight.js).
  update(camera,range,time,sight,lamp_){
   GROW.breeze.value=time;GROW.eyeAt.value.copy(camera.position);
   if(looked!==sight.turn){looked=sight.turn;for(const t of list){t.seen=false;for(let i=0;i<t.tops.length&&!t.seen;i+=3)t.seen=sight.sees(t.tops[i],t.tops[i+1],t.tops[i+2])}}
   for(const t of list){const d=Math.hypot(t.x-camera.position.x,t.z-camera.position.z);t.g.castShadow=d<330;t.g.visible=d<330||t.seen&&d<range*1.9}
   if(lamp_&&(Math.hypot(lamp.x-lamp_.x,lamp.z-lamp_.z)>9||lit.distanceToSquared(air.hazeSun.value)>1e-4)){lamp.copy(lamp_);lit.copy(air.hazeSun.value);shadows()}
   // New lists after six metres, or when the camera has turned by some ten degrees. Looking straight up or down everything counts as seen.
   eye=camera;camera.updateMatrixWorld();const e=camera.matrixWorld.elements,l=Math.hypot(e[8],e[10]),hx=l>.3?-e[8]/l:0,hz=l>.3?-e[10]/l:0
   if(Math.hypot(camera.position.x-where.x,camera.position.z-where.z)>6||hx*ahead.x+hz*ahead.z<(l>.3?.985:-1)||Math.abs(camera.fov-lens)>6){ahead.set(hx,0,hz);lens=camera.fov;reachOut();refill(camera.position.x,camera.position.z,sight);spot.x=1e9}
   if(last&&time>last.w){const v=Math.hypot(camera.position.x-last.x,camera.position.z-last.z)/(time-last.w);if(v<120)pace+=(v-pace)*.2;else pace=0}
   (last??=new T.Vector4()).set(camera.position.x,0,camera.position.z,time);const was=slow;slow=1-smooth(14,26,pace)
   if(Math.hypot(camera.position.x-spot.x,camera.position.z-spot.z)>2||(was>0)!==(slow>0))kneel(camera.position.x,camera.position.z)
  },
  // Shadows are not thinned out.
  density(share){for(const t of list)t.g.count=Math.max(1,Math.round(t.count*share))},
  // near and mid: metres to which each level is drawn; floor: share of the undergrowth.
  detail({near=48,mid=165,floor=1}){set.near=near;set.mid=mid;set.floor=floor;reachOut();where.x=spot.x=1e9}
 }
}
