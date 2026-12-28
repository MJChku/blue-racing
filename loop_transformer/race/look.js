// What a car looks like, from its assembly: the shape of every version of a part, its settings and its damage.
// The garage draws single parts with version(); the track draws whole cars with a Showroom, which shares shapes between cars.
import * as T from './assets/three.js'
import {partMesh,finishes} from './partmesh.js'
import {hazy} from './world.js'
import {FITTED,assemble,longTail,stretched} from './shell.js'
const V=(x=0,y=0,z=0)=>new T.Vector3(x,y,z),TAU=Math.PI*2,clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),kind=id=>id.split('.')[0]
export const STANDARD={off:[],lost:[],variant:{},set:{},harm:{},dents:[],mended:{},paint:{}}
export const full=l=>({...STANDARD,...l})
const wide=new Map(),tread=new Map()   // width and depth of the wing versions, and the tyre width of rims that take another size

/* ---------- versions and settings ---------- */
const first=(m,edit)=>m.shape==='group'?{...m,parts:m.parts.map((p,i)=>i?p:edit(p))}:edit(m)   // bosses for the screws follow the main shape
const RIMS={magnesium:{spokes:7,finish:'gold'},wide:{spokes:12,finish:'alloy',width:.267},cast:{spokes:5,finish:'cast'},broad:{spokes:9,finish:'alloy'}}
const WING=V(0,.955,-2.150),SPAN=1.60/1.66,CHORD=.26/.28          // where the wing turns, and the drawn size over the size in the data of its versions
// {mesh, move, turn, pivot, coat} of a part: its shape, a shift in metres, a pitch in radians about the pivot, and for parts of
// the car model the material that takes the place of the usual one.
export function version(def,look){
 const id=def.id,k=kind(id),v=look.variant[id]||def.default,d=def.variants?.find(x=>x.id===v)?.data||{},base=def.variants?.find(x=>x.id===def.default)?.data||{},set=(n,usual)=>look.set[n]??usual
 const out={mesh:def.mesh,move:V(),turn:0,pivot:null,coat:null},same=v===def.default
 if(k==='wing'||k==='endplate'||k==='gurney'){
  const w=wide.get(look.variant.wing)||{},span=(w.span??1.66)/1.66
  out.turn=(set('wing_angle',4)-8)*Math.PI/180;out.pivot=WING;out.move.y=set('wing_height',0)/1000
  if(k==='wing'&&!same)out.mesh=first(def.mesh,m=>({...m,span:d.span*SPAN,chord:d.chord*CHORD}))
  if(k==='endplate'){out.move.x=def.pos[0]*(span-1);if(d.gain<1)out.mesh=first(def.mesh,m=>({...m,outline:m.outline.map(([z,y])=>[z*.86,y*.62])}))}
  if(k==='gurney'){out.move.z=-((w.chord??.28)-.28)*.75*CHORD;if(!same||span!==1)out.mesh=first(def.mesh,m=>({...m,size:[m.size[0]*span,d.height,m.size[2]]}))}
 }else if(k==='splitter'){
  const more={long:.045,short:-.022}[v]||0;out.move.z=(set('splitter_reach',4)-2)*.010;if(more)out.mesh=first(def.mesh,m=>({...m,outline:m.outline.map(([x,z])=>[x,z>-.2?z+more:z])}))
 }else if(k==='diffuser'){
  const [y,z]=def.mesh.shape==='group'?def.mesh.parts[0].profile[0]:def.mesh.profile[0];out.turn=(set('diffuser_angle',9)-9)*Math.PI/180;out.pivot=V(0,def.pos[1]+y,def.pos[2]+z);if(!same)out.mesh=first(def.mesh,m=>({...m,ribs:{three:3,seven:7}[v]}))
 }else if(k==='rim'){
  const colour=look.paint?.rims;if(!same||colour)out.mesh=first(def.mesh,m=>({...m,...(same?{}:RIMS[v]),...(d.tyre?{width:d.width}:{}),...(colour?{finish:colour}:{})}))
 }else if(k==='tyre'){const w=tread.get('rim.'+id.slice(5)+look.variant['rim.'+id.slice(5)]);out.mesh=first(def.mesh,m=>({...m,mark:v,...(w?{width:w}:{}),...(v==='wet'?{wet:true}:{})}))}
 else if(k==='skirt'&&!same)out.mesh={shape:'group',parts:[...(def.mesh.parts||[def.mesh]),first(def.mesh,m=>({...m,thickness:.005,outline:m.outline.map(([x,z],i)=>[x+Math.sign(def.pos[0])*(i<m.outline.length/2?.050:0),z]),at:[0,-.022,0]}))]}
 else if(/^canard/.test(k)&&!same){const g=Math.sign(def.pos[0]);out.mesh=first(def.mesh,m=>({...m,outline:m.outline.map(([x,z],i)=>[x+(i>8?g*.022:0),z])}))}
 else if(k==='disc')out.mesh=first(def.mesh,m=>({...m,drilled:v!=='steel',...(v==='ceramic'?{radius:.198,finish:'ceramic'}:{})}))
 if(k==='rim'||k==='tyre')out.move.x=Math.sign(def.pos[0])*set('spacer.'+id.split('.')[1],0)/1000
 if(k==='caliper'&&same&&look.paint?.calipers)out.mesh=first(def.mesh,m=>({...m,finish:look.paint.calipers}))
 else if(k==='caliper'&&!same){const n=d.handed||{two:2,four:4,six:6,ten:10}[v];out.mesh=first(def.mesh,m=>({...m,pistons:n,size:[m.size[0],m.size[1],m.size[2]*clamp(1+(n-(base.handed||6))*.05,.8,1.25)],finish:look.paint?.calipers||(n>6?'blue':n<4?'steel':n<6?'red':'gold')}))}
 else if(k==='exhaust'&&!same)out.mesh={...def.mesh,parts:def.mesh.parts.map(m=>({...m,finish:v==='steel'?'steel':'black'}))}
 if(k==='roof'&&v==='glass')out.coat='Glass'
 const h=look.harm[id];if(h&&(k==='rim'||k==='tyre'))out.harm=h
 return out
}
// The wing carries its end plates and flap, so those need to know its size.
export function learnWings(book){for(const v of book?.parts?.find(p=>p.id==='wing')?.variants||[])wide.set(v.id,v.data);for(const p of book?.parts||[])if(kind(p.id)==='rim')for(const v of p.variants)if(v.data.tyre)tread.set(p.id+v.id,v.data.tyre)}
// Geometry of a version, one per finish. Bent and broken wheels are worked over here.
const worn=new Map()
export function shapes(def,v,draw=partMesh){
 if(!v.harm)return draw(v.mesh)
 const key=draw.name+JSON.stringify([v.mesh,v.harm]);if(!worn.has(key))worn.set(key,draw(v.mesh).map(({finish,geometry})=>({finish,geometry:batter(geometry.clone(),kind(def.id),...v.harm,v.mesh)})))
 return worn.get(key)
}
// Damage of round parts. Their axle is X in the part's own frame.
function batter(g,what,how,amount,mesh){
 const m=mesh.shape==='group'?mesh.parts[0]:mesh,R=m.radius,q=m.inner||R*.3,P=g.attributes.position,a=P.array,rand=u=>{const s=Math.sin(u*127.1)*43758.5;return s-Math.floor(s)}
 const wave=u=>.5+.5*Math.sin(u*3+1)*Math.sin(u*7+2)
 if(what==='rim'&&how==='broken'||what==='tyre'&&how==='burst'){
  // Pieces are missing: a sector of the rim, strips of the tread.
  const out=what==='rim'?(t,r)=>r>R*.42&&Math.abs(Math.atan2(Math.sin(t-1),Math.cos(t-1)))<.55+.12*Math.sin(r*90):(t,r)=>r>q+(R-q)*.55&&rand(Math.floor((t+Math.PI)*4.2))<.34
  for(let i=0;i<a.length;i+=9){const y=(a[i+1]+a[i+4]+a[i+7])/3,z=(a[i+2]+a[i+5]+a[i+8])/3;if(out(Math.atan2(y,z),Math.hypot(y,z)))for(let k=3;k<9;k++)a[i+k]=a[i+k%3]}
 }
 for(let i=0;i<a.length;i+=3){
  const y=a[i+1],z=a[i+2],r=Math.hypot(y,z);if(r<R*.35)continue
  const t=Math.atan2(y,z);let k=1,x=0
  if(what==='rim'){const hit=Math.max(0,Math.cos(t-1))**6+.6*Math.max(0,Math.cos(t+2.1))**8;k=1-.16*amount*hit*(r/R);x=.05*amount*hit*(r/R)}
  else if(how==='burst'){const s=clamp((r-q)/(R-q),0,1);k=1-s*(.30+.22*wave(t))*(R-q)/R;x=(a[i]>0?1:-1)*.03*s*wave(t+a[i]*8)}
  a[i]+=x;a[i+1]*=k;a[i+2]*=k
 }
 P.needsUpdate=true;g.computeVertexNormals();return g
}

/* ---------- dents and glass ---------- */
// The dents of a look as blows in model space, for crush() in car.js.
export function dentsOf(look,kit){
 const groups=new Map();return (look.dents||[]).map(([x,y,z,a,b,c,depth,scrape],k)=>{
  const ids=Object.keys(look.mended||{}).filter(i=>look.mended[i]>k).sort(),key=ids.join();if(!groups.has(key))groups.set(key,new Set(ids))
  return {p:V(x,y+kit.low,z+kit.mid),n:V(a,b,c).normalize(),depth,scrape,radius:.34+depth*.9,spare:groups.get(key)}
 })
}
// How far a blow pushes a casting or a tank as a whole, along its direction. The wheels and their links stand where the physics puts them.
// Engine and gearbox are bolted together and move as one, from their common middle.
const TRAIN=[0,.30,-1.08]
export function shoved({p,n,depth,radius,spare},def,kit){
 if(depth<.02||!def||spare?.has(def.id)||/^(front|rear|brakes|wheels|steering)$/.test(def.group))return 0
 const L=.55+depth*2.2,c=/^(engine|gearbox)$/.test(def.group)?TRAIN:def.pos,dx=c[0]-p.x,dy=c[1]+kit.low-p.y,dz=c[2]+kit.mid-p.z,t=dx*n.x+dy*n.y+dz*n.z;if(t>L)return 0
 const push=Math.exp(-(dx*dx+dy*dy+dz*dz-t*t)/(radius*radius))*(depth*(t<0?1:(1-t/L)**1.6)+Math.max(0,-t)*.5);return push<.004?0:push
}
// The windscreen and a glass roof are laminated and crack; the other panes are tempered and burst.
export const glassHarm=(id,h)=>!h?0:h[0]==='broken'?/^(windscreen|roof)/.test(id)?1:2:clamp(.08+h[1]*2,0,.7)
// Cracks in one pane of g, seen from the point nearest to the hardest close blow.
export function glaze(g,id,amount,blows=[]){
 const ranges=g.userData.ranges.get(id),P=g.attributes.position,X=P.array,I=g.index.array,n=P.count;if(!ranges)return
 for(const [k,size] of [['harm',1],['web',2]])if(!g.attributes[k])g.setAttribute(k,new T.BufferAttribute(new Float32Array(n*size),size))
 const box=new T.Box3(),v=V(),H=g.attributes.harm.array,W=g.attributes.web.array,each=f=>{for(const [s,c] of ranges)for(let i=s;i<s+c;i++)f(I[i])}
 each(i=>box.expandByPoint(v.fromArray(X,i*3)))
 const mid=box.getCenter(V()),flank=box.max.x-box.min.x<.5;let from=null,best=9;for(const b of blows)if(!b.spare?.has(id)){const d=box.distanceToPoint(b.p)-2*b.depth;if(d<best){best=d;from=b.p}}
 const c=(from||V(mid.x+.25,box.min.y,box.max.z)).clone(),at=mid.clone();let near=1e9;each(i=>{const d=v.fromArray(X,i*3).distanceToSquared(c);if(d<near){near=d;at.copy(v)}})
 at.lerp(mid,.22)
 each(i=>{const x=X[i*3]-at.x,y=X[i*3+1]-at.y,z=X[i*3+2]-at.z;H[i]=amount;W[i*2]=flank?z:x;W[i*2+1]=flank?y:Math.sign(z||1)*Math.hypot(y,z)})
 g.attributes.harm.needsUpdate=g.attributes.web.needsUpdate=true
}

/* ---------- one material for all shaped parts ---------- */
// Colour, metalness, roughness and carbon weave are stored in the vertices, so a car needs a single draw call for them.
const WEAVE=`
float twill(vec3 p,vec3 n){vec3 a=abs(n);vec2 q=(a.x>=a.y&&a.x>=a.z?p.zy:a.y>=a.z?p.xz:p.xy)*240.;vec2 c=floor(q);
 float up=step(2.,mod(c.x+c.y,4.)),soft=clamp(1.4-1.1*max(length(fwidth(q)),0.),0.,1.);return mix(.5,up,soft);}`
const cold={value:new T.Color(0)},clean={value:0}
// heat: glow of the disc. soil: how much of the tyre is covered with earth, 0 to 1.
function dressMaterial(heat=cold,soil=clean){
 const m=new T.MeshStandardMaterial({vertexColors:true,metalness:1,roughness:1,name:'Parts'})
 m.onBeforeCompile=s=>{
  s.uniforms.heat=heat;s.uniforms.soil=soil
  s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nattribute vec4 make;varying vec4 vMake;varying vec3 vAt,vFace;').replace('#include <begin_vertex>','#include <begin_vertex>\nvMake=make;vAt=position;vFace=normal;')
  s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\nuniform vec3 heat;uniform float soil;varying vec4 vMake;varying vec3 vAt,vFace;'+WEAVE)
   .replace('#include <color_fragment>',`#include <color_fragment>
if(vMake.w>.5)diffuseColor.rgb*=.55+.9*twill(vAt,vFace);
if(soil>.02&&vMake.x<.1){ // only wheels have soil: their axle runs along x. Earth packs on the tread and dusts the sidewall.
 float r=length(vAt.yz),turn=atan(vAt.y,vAt.z),clod=.5+.25*sin(turn*31.+vAt.x*40.)*sin(turn*13.-vAt.x*67.)+.25*sin(turn*57.+vAt.x*121.);
 diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.105,.078,.044)*(.6+.7*clod),smoothstep(.225,.25,r)*mix(.55,.95,smoothstep(.325,.338,r))*smoothstep(clod-.3,clod+.3,soil*1.5));
}`)
   .replace('#include <roughnessmap_fragment>','float roughnessFactor=vMake.y;').replace('#include <metalnessmap_fragment>','float metalnessFactor=vMake.x;')
   .replace('#include <emissivemap_fragment>','#include <emissivemap_fragment>\ntotalEmissiveRadiance+=heat*vMake.z;')
 }
 return hazy(m)
}
export const PARTS=dressMaterial()
export const hotMaterial=()=>{const heat={value:new T.Color(0)},soil={value:0},m=dressMaterial(heat,soil);m.heat=heat.value;m.soil=soil;return m}
const DARK=new T.Color('#2b2e32'),tone=new T.Color(),tint=new T.Color()
// list: [{id, finish, geometry, at: Matrix4, glow}] -> one geometry with the index range of each part
function weld(list){const w=welding(list);for(;;){const s=w.next();if(s.done)return s.value}}
function* welding(list){
 let n=0;for(const x of list)n+=x.geometry.attributes.position.count
 const P=new Float32Array(n*3),N=new Float32Array(n*3),C=new Float32Array(n*3),M=new Uint8Array(n*4),I=new Uint32Array(n),F=finishes(),ranges=new Map();let o=0
 for(const {id,finish,geometry,at,glow} of list){
  const p=geometry.attributes.position.array,q=geometry.attributes.normal.array,f=F[finish]||(finish[0]==='#'?{color:tint.set(finish),metalness:.35,roughness:.36}:F.steel),carbon=finish==='carbon',e=at.elements,start=o,count=p.length/3;tone.copy(carbon?DARK:f.color)
  for(let i=0,k=o*3;i<p.length;i+=3,k+=3){   // `at` only turns and shifts
   const x=p[i],y=p[i+1],z=p[i+2],u=q[i],v=q[i+1],w=q[i+2]
   P[k]=e[0]*x+e[4]*y+e[8]*z+e[12];P[k+1]=e[1]*x+e[5]*y+e[9]*z+e[13];P[k+2]=e[2]*x+e[6]*y+e[10]*z+e[14]
   N[k]=e[0]*u+e[4]*v+e[8]*w;N[k+1]=e[1]*u+e[5]*v+e[9]*w;N[k+2]=e[2]*u+e[6]*v+e[10]*w;C[k]=tone.r;C[k+1]=tone.g;C[k+2]=tone.b
  }
  const make=[f.metalness*255,(carbon?.32:f.roughness)*255,glow?255:0,carbon?255:0];for(let i=0;i<count;i++,o++){M.set(make,o*4);I[o]=o}
  if(!ranges.has(id))ranges.set(id,[]);ranges.get(id).push([start,o-start]);yield
 }
 const g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(P,3));g.setAttribute('normal',new T.BufferAttribute(N,3));g.setAttribute('color',new T.BufferAttribute(C,3));g.setAttribute('make',new T.BufferAttribute(M,4,true));g.setIndex(new T.BufferAttribute(I,1))
 g.userData.ranges=ranges;return g
}
// The same vertices with only some of the triangles. Both geometries live as long as the page.
export function subset(g,ranges,keep){
 const I=g.index.array,list=[...ranges].filter(([id])=>keep(id)),n=list.reduce((a,[,l])=>a+l.reduce((b,r)=>b+r[1],0),0),J=new Uint32Array(n),at=new Map();let o=0
 for(const [id,l] of list){const start=o;for(const [s,c] of l){J.set(I.subarray(s,s+c),o);o+=c}at.set(id,[[start,o-start]])}
 const out=new T.BufferGeometry();for(const k in g.attributes)out.setAttribute(k,g.attributes[k]);out.setIndex(new T.BufferAttribute(J,1));out.userData.ranges=at;return out
}
// Cuts parts out of a mesh that has its own vertices. Returns their geometry as it is now, with its undamaged form.
export function cut(mesh,ids){
 const g=mesh.geometry,all=g.userData.ranges;if(!all||!ids.some(i=>all.has(i)))return null
 const I=g.index.array,from=mesh.userData.source.attributes.position.array,to=new Int32Array(from.length/3).fill(-1),used=[],ranges=new Map(),mine=ids.filter(i=>all.has(i))
 const J=new Uint32Array(mine.reduce((a,id)=>a+all.get(id).reduce((b,r)=>b+r[1],0),0));let o=0
 for(const id of mine){const start=o;for(const [s,c] of all.get(id))for(let i=s;i<s+c;i++){const v=I[i];if(to[v]<0){to[v]=used.length;used.push(v)}J[o++]=to[v]}ranges.set(id,[[start,o-start]])}
 const take=(array,size)=>{const out=new array.constructor(used.length*size);for(let i=0,b=0;i<used.length;i++)for(let k=0,a=used[i]*size;k<size;k++)out[b++]=array[a+k];return out},piece=new T.BufferGeometry(),source=new T.BufferGeometry()
 for(const k in g.attributes){const a=g.attributes[k];piece.setAttribute(k,new T.BufferAttribute(take(a.array,a.itemSize),a.itemSize,a.normalized))}
 source.setAttribute('position',new T.BufferAttribute(take(from,3),3));piece.setIndex(new T.BufferAttribute(J,1));source.setIndex(piece.index);piece.userData.ranges=source.userData.ranges=ranges
 const rest=subset(g,all,id=>!ids.includes(id));g.setIndex(rest.index);g.userData.ranges=rest.userData.ranges
 return {geometry:piece,source,material:mesh.material}
}

/* ---------- whole cars ---------- */
// Shaped parts that show on a closed car. Everything else appears only once a panel is gone.
export const OUTSIDE=/^(splitter|canard_lower|canard_upper|diffuser|wing_post|wing|endplate|gurney|skirt)$/
const MOTOR=/^(block|head|cam_cover|sump|intake_manifold|plenum|header|turbo)$/   // leaves in one piece when its mounts break
// What is bolted to the engine and leaves with it when the bay is open to view.
const BOLTED=/^(cam_sprocket|coil|injector|fuel_rail|timing|alternator|starter|oil_filter|turbo_oil|wastegate|throttle_body|blow_off)/
const ROUND=/^(rim|tyre|disc|bell)$/,HELD=/^(caliper|pad_outer|pad_inner)$/,HUB=/^(upright|hub|bearing|brake_hose|wheel_sensor|brake_duct)$/
const INNER=/^(piston|con_rod|crankshaft|main_cap|gear|input_shaft|output_shaft|shift_forks|diff|diff_plates|diff_carrier|crown_wheel|clutch|flywheel|valve|valve_seat|valve_seal|spring_seat|valve_spring|retainer|keeper|shim|tappet|cam_cap_intake|cam_cap_exhaust|head_bolts|cam_intake|cam_exhaust|head_gasket|plug|oil_pump|speaker|insulation|headliner|gear_oil_type|driver_seat|harness|infotainment|airbags|door_beam|door_strap|door_latch|window_lift|cam_cover_gasket|chain_guide|chain_tensioner|core_plug|crank_seal|drain_washer|engine_oil_type|head_dowel|header_gasket|intake_gasket|main_shell|oil_jet|oil_pickup|oil_plug|pin_clip|ring_oil|ring_second|ring_top|rod_cap|rod_shell|sump_gasket|thrust_washer|timing_cover_gasket|water_pump_gasket|wrist_pin)$/
export const CORNERS=['fl','fr','rl','rr']
export class Showroom{
 constructor(book,kits){
  // The node #dummy only pretends to be machinery and makes way for the real parts.
  this.kits=kits;this.drawn=new Set(kits[0]?[...kits[0].body.flatMap(p=>[...p.g.userData.ranges.keys()]),...kits[0].shells.keys()]:[]);this.parts=new Map((book?.parts||[]).map(p=>[p.id,p]));this.joined=book?.joined||{};this.fittings=book?.fittings||[];this.cache=new Map();learnWings(book)
  this.users=new Map();for(const p of this.parts.values())for(const n of p.needs||[]){if(!this.users.has(n))this.users.set(n,[]);this.users.get(n).push(p.id)}
 }
 // Builds the shapes under the panels a little at a time while nothing else is going on, so that a panel can come off without a pause.
 async warm(){for(const side of ['front_clam','rear_clam'])await this.stock(side,STANDARD);this.warmed=true}
 async stock(side,look){
  const l=this.inside(side,look);if(this.cache.has(l.key))return
  for(const [p,v] of l.all){shapes(p,v);await pause()}
  const w=welding(this.placed(l.all,true));let t=performance.now();for(;;){const s=w.next();if(s.done){this.keep(l.key,()=>s.value);return}if(performance.now()-t>4){await pause();t=performance.now()}}
 }
 // Has everything that a look needs ready, between frames.
 async prepare(look){
  const off=new Set(look.off);for(const s of ['front_clam','rear_clam'])if(off.has(s))await this.stock(s,look)
  for(const p of this.parts.values()){const k=kind(p.id);if(off.has(p.id)||this.drawn.has(p.id)||!(OUTSIDE.test(k)||ROUND.test(k)||k==='caliper'))continue;const v=version(p,look);if(v.mesh!==p.mesh||v.harm){shapes(p,v);await pause()}}
  for(const near of [true,false]){this.body(look,near);await pause();for(let i=0;i<4;i++){this.corner(look,i,near);await pause()}}
 }
 stuff(kit,name){return (kit.body.find(p=>p.m.name===name)||[...kit.shells.values()].flat().find(p=>p.name===name))?.m}
 keep(key,make){let v=this.cache.get(key);if(!v)this.cache.set(key,v=make());return v}
 // All of `ids` that hang on `root`, itself included.
 hanging(root,ids){const out=new Set([root]),todo=[root];while(todo.length)for(const u of this.users.get(todo.pop())||[])if(ids.has(u)&&!out.has(u)){out.add(u);todo.push(u)}return [...out]}
 place(def,v,kit,o=new T.Matrix4()){
  const q=new T.Quaternion().setFromEuler(new T.Euler(...(def.rot||[0,0,0]))),p=V(...def.pos)
  if(v.turn){const t=new T.Quaternion().setFromAxisAngle(V(1,0,0),v.turn);p.sub(v.pivot).applyQuaternion(t).add(v.pivot);q.premultiply(t)}
  p.add(v.move);p.y+=kit.low;p.z+=kit.mid;return o.compose(p,q,V(1,1,1))
 }
 // [{g, m}] for the body of a car with this look: the panels of the model, then the shaped parts in one piece.
 body(look,near){
  const kit=this.kits[near?0:1],off=new Set(look.off);if(!this.parts.size)return kit.body
  const long=longTail(look)&&!off.has('rear_clam'),made=[...kit.shells.keys()].filter(i=>!off.has(i)&&this.parts.has(i)).map(i=>[i,look.variant[i]||this.parts.get(i).default])
  const plain=long?this.keep('tail'+near,()=>kit.body.map(p=>({m:p.m,g:stretched(p.g)}))):kit.body
  if(off.has('rear_clam')||off.has('front_clam'))off.add('#dummy')
  if(look.variant.roof==='glass')off.add('headliner')   // a glass roof has no lining
  const coats=[...this.parts.values()].filter(p=>p.mesh.glb&&!off.has(p.id)).map(p=>[p.id,version(p,look).coat]).filter(x=>x[1]),marks=Object.entries(look.harm).filter(([i])=>this.parts.get(i)?.mesh.glb||FITTED.test(i))
  const gone=[...off].filter(i=>i[0]==='#'||this.drawn.has(i)).sort()
  const panels=!gone.length&&!coats.length&&!marks.length?plain:this.keep('body'+near+JSON.stringify([long,gone,coats,marks,marks.some(([i,h])=>/^(window|windscreen|rear_window|roof)/.test(i))?look.dents:0]),()=>{
   const blows=dentsOf(look,kit),out=[],other=new Map(coats),by=n=>this.stuff(kit,n)
   for(const {g,m} of plain){
    const r=g.userData.ranges,stay=subset(g,r,id=>!off.has(id)&&!(other.has(id)&&/^Paint|^Interior/.test(m.name)));if(stay.index.count)out.push({g:this.hurt(stay,marks,/^Glass/.test(m.name),look,blows),m})
    for(const [id,name] of other)if(r.has(id)&&/^Paint|^Interior/.test(m.name)&&by(name)){const piece=subset(g,r,x=>x===id);out.push({g:name==='Glass'?this.hurt(piece,marks,true,look,blows):piece,m:by(name)})}
   }
   return out
  })
  // Panels in other shapes. A look that differs only in what the server left out as standard uses the same ones.
  const extra=this.keep('shell'+near+JSON.stringify([long,made,marks.filter(([i])=>made.some(x=>x[0]===i)),marks.length?look.dents:0]),()=>{
   const blows=dentsOf(look,kit);return assemble(kit,made).map(({name,g})=>({m:this.stuff(kit,name),g:this.hurt(long?stretched(g):g,marks,false,look,blows)})).filter(x=>x.m)
  })
  return [...panels,...extra,this.outside(look,near),...this.beneath(look,near)].filter(Boolean)
 }
 // Panels that come to the start already damaged show it: cracked glass, and scraped paint where no dent tells the place.
 hurt(g,marks,glass,look,blows){
  const list=marks.filter(([i])=>g.userData.ranges.has(i));if(!list.length||!glass&&look.dents.length)return g
  const own=g.clone();own.userData={...g.userData};if(glass){for(const [i,h] of list)glaze(own,i,glassHarm(i,h),blows);return own}
  const h=new Float32Array(g.attributes.position.count),I=g.index.array
  for(const [i,[,amount]] of list)for(const [s,c] of g.userData.ranges.get(i))for(let k=s;k<s+c;k++)h[I[k]]=.55*amount
  own.setAttribute('harm',new T.BufferAttribute(h,1));return own
 }
 // Hinge leaves and strikers, bolted to the shell and seen once a door stands open.
 fitted(look){const all=this.fittings.filter(f=>!look.off.includes(f.id.split(':')[0]));return all.length?[{m:PARTS,rigid:true,g:this.keep('fitted'+all.length+all[0].id,()=>weld(this.placed(all.map(f=>[f,{mesh:f.mesh,move:V(),turn:0}]),true)))}]:[]}
 outside(look,near){return this.shaped(look,near,k=>OUTSIDE.test(k))}
 // What an open car shows: everything in the nose once the front clamshell is off, and the engine bay without the rear one.
 inside(side,look){
  const front=side==='front_clam',all=[...this.parts.values()].filter(p=>{const k=kind(p.id),z=p.pos[2];return !this.drawn.has(p.id)&&!OUTSIDE.test(k)&&!INNER.test(k)&&!HUB.test(k)&&!ROUND.test(k)&&!HELD.test(k)&&(front?z>1.15&&p.group!=='cabin'&&k!=='steering_column':z<-.5)}).map(p=>[p,version(p,look)])
  return {all,key:'inside'+side+JSON.stringify(all.filter(([p,v])=>v.mesh!==p.mesh).map(([p,v])=>[p.id,v.mesh]))}
 }
 beneath(look,near,sides=['front_clam','rear_clam']){
  return near?sides.filter(s=>look.off.includes(s)).map(s=>{const l=this.inside(s,look),g=this.keep(l.key,()=>weld(this.placed(l.all,true))),off=look.off.filter(i=>g.userData.ranges.has(i)).sort();return {m:PARTS,rigid:true,g:off.length?this.keep(l.key+off,()=>subset(g,g.userData.ranges,i=>!off.includes(i))):g}}):[]
 }
 placed(all,near){return all.flatMap(([p,v])=>{const at=this.place(p,v,this.kits[near?0:1]);return (near?shapes(p,v):plain(v.mesh)).map(s=>({...s,id:p.id,at}))})}
 engine(look){return this.shaped(look,true,k=>MOTOR.test(k))}
 get motor(){return this.motors??=[...this.parts.keys()].filter(i=>MOTOR.test(kind(i))||BOLTED.test(kind(i)))}
 shaped(look,near,want){
  const off=new Set(look.off),all=[...this.parts.values()].filter(p=>{const k=kind(p.id);return !off.has(p.id)&&!this.drawn.has(p.id)&&!ROUND.test(k)&&!HELD.test(k)&&want(k,p)}).map(p=>[p,version(p,look)])
  if(!all.length)return null
  return {m:PARTS,g:this.keep('shaped'+near+JSON.stringify(all.map(([p,v])=>[p.id,v.mesh===p.mesh?0:v.mesh,v.move.toArray(),v.turn])),()=>weld(this.placed(all,near)))}
 }
 // One corner, about its hub: {spin, still} geometries. With `split` the wheel has left the hub, and the disc stays on it.
 corner(look,i,near,split=false){
  if(!this.parts.size)return null
  const c=CORNERS[i],off=new Set(look.off),names=n=>n.map(k=>this.parts.get(k+'.'+c)).filter(p=>p&&!off.has(p.id)),hub=this.parts.get('tyre.'+c).pos
  const bare=off.has('front_clam')&&i<2||off.has('rear_clam')&&i>1||off.has('rim.'+c)||split
  const spin=names(split?['rim','tyre']:near?['rim','tyre','disc',...(bare?['bell','hub']:[])]:['rim','tyre']),still=names(near?['caliper','pad_outer','pad_inner',...(bare?['upright','brake_duct']:[]),...(split?['disc','bell','hub']:[])]:[])
  const make=list=>{
   if(!list.length)return null
   const all=list.map(p=>{const v=version(p,look);if(near&&kind(p.id)==='disc'&&!bare)v.mesh={...v.mesh,vents:false,drilled:false};return [p,v]})
   return this.keep('wheel'+near+JSON.stringify(all.map(([p,v])=>[p.pos.map((x,k)=>+(x-hub[k]).toFixed(4)),p.rot,v.mesh,v.harm])),()=>weld(all.flatMap(([p,v])=>{
    const at=new T.Matrix4().compose(V(p.pos[0]-hub[0],p.pos[1]-hub[1],p.pos[2]-hub[2]),new T.Quaternion().setFromEuler(new T.Euler(...(p.rot||[0,0,0]))),V(1,1,1))
    return shapes(p,v,near?partMesh:plain).map(s=>({...s,id:p.id,at,glow:kind(p.id)==='disc'}))})))
  }
  return {spin:make(spin),still:make(still)}
 }
}
/* ---------- simple shapes for cars far away ---------- */
const pause=()=>new Promise(r=>setTimeout(r,8)),bare=new Map(),MARK={hard:'white',medium:'yellow',soft:'red',wet:'blue'}
function plain(mesh){
 const key=JSON.stringify(mesh);if(bare.has(key))return bare.get(key)
 const m=mesh.shape==='group'?mesh.parts[0]:mesh,put=(finish,g)=>({finish,geometry:g.index?g.toNonIndexed():g}),turn=g=>m.axis==='x'?g.rotateZ(-Math.PI/2):g
 let out
 if(m.shape==='rim'){
  const R=m.radius,h=m.width/2,hoop=turn(new T.LatheGeometry([[R*.9,-h],[R*1.04,-h],[R*1.04,h],[R*.9,h],[R*.88,h*.3]].map(p=>new T.Vector2(...p)),24));out=[put(m.finish||'alloy',hoop)]
  for(let i=0;i<m.spokes;i++)out.push(put(m.finish||'black',turn(new T.BoxGeometry(R*.8,.02,R*.13).translate(R*.5,h*.5,0).rotateY(i/m.spokes*TAU))))
 }else if(m.shape==='tyre'){
  const R=m.radius,q=m.inner,h=m.width/2;out=[put('rubber',turn(new T.LatheGeometry([[q,-h*.85],[q+(R-q)*.5,-h],[R-.012,-h*.88],[R,-h*.7],[R,h*.7],[R-.012,h*.88],[q+(R-q)*.5,h],[q,h*.85]].map(p=>new T.Vector2(...p)),28)))]
  if(m.mark)for(const s of [-1,1])out.push(put(MARK[m.mark],turn(new T.RingGeometry(q+(R-q)*.48,q+(R-q)*.62,28,1).rotateX(-s*Math.PI/2).translate(0,s*h*1.02,0))))
 }else if(m.shape==='wing'){
  const g=new T.BoxGeometry(m.span,m.thickness*.8,m.chord);out=[put(m.finish,g)]
 }else if(m.shape==='plate')out=[put(m.finish||'carbon',new T.BoxGeometry(...m.size))]
 else out=partMesh(m)
 bare.set(key,out);return out
}
