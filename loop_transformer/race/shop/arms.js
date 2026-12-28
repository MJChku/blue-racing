// The mechanic's hands and sleeves in the scene, from the pose the engine gives: a place for the middle of each palm, fifteen bends, and the two shoulders.
import * as T from '../assets/three.js'
import {skins,Cloth,pose,closeRound,pinch,MADE,FINGERS,COUNT,PALM,WRIST,UPPER,FORE} from './hand.js'
import {gloves,twill,glove_sheet} from './skin.js'
import {ask} from './thrift.js'
const V=(x=0,y=0,z=0)=>new T.Vector3(x,y,z),wxyz=q=>[q.w,q.x,q.y,q.z],NAVY=[0x20,0x2e,0x42,255]
const solid=l=>{const g=new T.BufferGeometry();for(const [name,a,size,unit] of l)g.setAttribute(name,new T.BufferAttribute(a,size,unit));return g}
const glove=d=>{const n=d.p.length/3,g=solid([['position',d.p,3],['normal',d.n,4,true],['tint',new Uint8Array(n*4).fill(255),4,true],['look',d.l,4,true],['skinIndex',d.b,4],['skinWeight',d.w,4,true]]);g.setIndex(new T.BufferAttribute(d.i,1));return g}
export const tube=(c,colour=NAVY)=>{const g=solid([['position',c.p,3],['normal',c.N,3],['tint',new Uint8Array(c.n*4).map((_,i)=>colour[i%4]),4,true],['look',new Uint8Array(c.n*4),4,true],['place',c.place,2],['skinIndex',c.b,4],['skinWeight',c.w,4,true]]);g.setIndex(new T.BufferAttribute(c.i,1));for(const a of [g.index,g.attributes.position,g.attributes.normal])a.setUsage(T.DynamicDrawUsage);return g}
// A mesh whose bones are written as numbers; there is no tree of objects behind them.
export function skinned(g,material,count){const m=new T.SkinnedMesh(g,material),s=new T.Skeleton(Array.from({length:count},()=>new T.Bone()));s.computeBoneTexture();s.update=()=>{};m.bindMode=T.DetachedBindMode;m.bind(s,new T.Matrix4());m.frustumCulled=false;m.castShadow=m.receiveShadow=true;m.matrixAutoUpdate=false;return m}
// The same skin with fewer corners when the eye is more than 3 m away from `spot`; it is changed for the next picture. `spot` is in the frame of the parent, which may drive.
function further(m,far,spot){const near=m.geometry,at=V(),here=V();if(far)m.onBeforeRender=(r,s,camera)=>{if(!camera.isPerspectiveCamera)return;const d=here.copy(spot).applyMatrix4(m.parent.matrixWorld).distanceTo(at.setFromMatrixPosition(camera.matrixWorld)),g=d<(m.geometry===near?3.2:3)?near:far;if(g!==m.geometry)m.geometry=g};return m}
// ---------- the mechanic, no finer than the screen shows ----------
// Everything he wears keeps its corners, and its index holds several lists of triangles one after the other, the fine one first: l [{at, n, tol}] with the distance in metres
// by which a list is off. Drawn is the coarsest that is off by less than a point of the picture; on Low the points are counted in those of the page. `spot` is the middle of
// the thing in the frame of the parent, `size` its radius. The shadow is thrown by a plain list, `shade`, on the same bones; that mesh is in no picture.
const dark=new T.MeshBasicMaterial({colorWrite:false,depthWrite:false})
function sparing(m,l,spot,size,low){const at=V(),here=V();let was=0
 m.onBeforeRender=(r,s,camera)=>{let k=0;if(camera.isPerspectiveCamera){const c=r.domElement,d=Math.max(.05,here.copy(spot).applyMatrix4(m.parent.matrixWorld).distanceTo(at.setFromMatrixPosition(camera.matrixWorld))-size),px=d*2*Math.tan(camera.fov*Math.PI/360)/(low?(c.clientHeight||c.height)/1.6:c.height);while(k+1<l.length&&px>l[k+1].tol*(k+1>was?1.08:1))k++;was=k}m.geometry.setDrawRange(l[k].at,l[k].n)}
 if(!l.shade)return;const c=new T.SkinnedMesh(m.geometry,dark);c.bindMode=T.DetachedBindMode;c.bind(m.skeleton,m.bindMatrix);c.frustumCulled=c.matrixAutoUpdate=false;c.castShadow=true;m.castShadow=false
 c.onBeforeShadow=()=>c.geometry.setDrawRange(l.shade.at,l.shade.n);c.onBeforeRender=()=>c.geometry.setDrawRange(0,0);m.add(c)}
// The coarser lists of a skin come from the worker of thrift.js. Until it has answered there is only the fine one.
const TOL=[.0005,.001,.002,.004],made=new WeakMap()
function lighter(from){if(!made.has(from)){const g=new T.BufferGeometry(),n=from.index.count,l=[{at:0,n,tol:0}];for(const k in from.attributes)g.setAttribute(k,from.attributes[k]);g.setIndex(from.index);made.set(from,{g,l,ready:ask(from,TOL,.9,.006).then(out=>{if(!out.length)return
  const all=[from.index.array];let at=n,last=n;const put=(I,o)=>{all.push(I);o.at=at;o.n=I.length;at+=I.length;return o};out.forEach((I,i)=>{if(I.length&&i<TOL.length&&I.length<last*.8){last=I.length;l.push(put(I,{tol:TOL[i]}))}});if(out.at(-1).length)l.shade=put(out.at(-1),{})
  const I=new from.index.array.constructor(at);let o=0;for(const a of all){I.set(a,o);o+=a.length}g.setIndex(new T.BufferAttribute(I,1))})})}return made.get(from)}
export function worn(from,material,count,spot,{size=.1,low=false,shade=true}={}){const {g,l,ready}=lighter(from),m=skinned(g,material,count);m.castShadow=shade;m.ready=ready.then(()=>sparing(m,shade?l:Object.assign([...l],{shade:null}),spot,size,low));return m}
// A sleeve or a trouser leg. The coarser lists take every second, third or fourth thread of the cloth, and every square is cut along the fold as in Cloth.
export function limb(buffer,joint,wide,material,colour,spot,{fine=true,size=.3}={}){
 const cloth=new Cloth(buffer,joint,wide,fine?1:2),g=tube(cloth,colour),w=cloth.across,h=cloth.n/w,l=[],own=cloth.i.length;let at=own;const some=(n,k)=>{const o=[];for(let i=0;i<n-1;i+=k)o.push(i);o.push(n-1);return o}
 for(const [k,tol] of fine?[[2,.0015],[3,.003],[4]]:[[2,.005]]){const r=[0,1,...some(h-2,k).map(x=>x+2)],c=some(w,k),q=[];for(let i=0;i+1<r.length;i++)for(let j=0;j+1<c.length;j++)q.push(r[i]*w+c[j],r[i+1]*w+c[j],r[i]*w+c[j+1],r[i+1]*w+c[j+1]);l.push({at,n:q.length/4*6,tol,q});at+=q.length/4*6}
 const I=new Uint16Array(at),N=cloth.N,like=(a,b)=>N[a*3]*N[b*3]+N[a*3+1]*N[b*3+1]+N[a*3+2]*N[b*3+2],lists=[{at:0,n:own,tol:0},...l.filter(x=>x.tol)];lists.shade=l.at(-1);g.setIndex(new T.BufferAttribute(I,1));g.index.setUsage(T.DynamicDrawUsage)
 const bend=a=>{if(!cloth.bend(a))return;I.set(cloth.i);for(const {at,q} of l)for(let i=0,k=at;i<q.length;i+=4){const a=q[i],b=q[i+1],c=q[i+2],e=q[i+3],on=like(a,e)>like(b,c);I[k++]=a;I[k++]=on?e:c;I[k++]=b;I[k++]=on?a:c;I[k++]=on?c:e;I[k++]=on?e:b}
  for(const x of [g.attributes.position,g.attributes.normal,g.index])x.needsUpdate=true}
 bend(.5);const m=skinned(g,material,3);sparing(m,lists,spot,size,!fine);return {m,cloth,bend}}
// Two bones from the wrist w to the shoulder s: the elbow hangs down and a little to the outside.
// `turn`: swung about the line between them, outward and up, in radians.
export function elbow(w,s,left,UP=UPPER,FO=FORE,turn=0){
 const d=s.clone().sub(w),far=Math.min(d.length(),UP+FO-.002);d.normalize();const out=V(0,1,0).cross(d).multiplyScalar(left?-1:1);if(out.lengthSq()>1e-6)out.normalize();
 const side=V(0,-1,0).addScaledVector(out,.35);side.addScaledVector(d,-side.dot(d)).normalize();if(turn)side.applyAxisAngle(d,left?-turn:turn);const x=(far*far+FO*FO-UP*UP)/(2*far);return w.clone().addScaledVector(d,x).addScaledVector(side,Math.sqrt(Math.max(0,FO*FO-x*x)))}
let shared=null
const read=async n=>(await fetch(new URL('../assets/'+n,import.meta.url))).arrayBuffer()
// Gives the two hands at once; they are seen as soon as their numbers are here (`ready`). The driver has the same hands: look 'race' with the colours of his suit
// (`cloth` and `palm` of the glove, `sleeve`), and `lengths` of upper arm and forearm if they are not the mechanic's. `short`: the sleeve ends so far before the joint of
// the shoulder; without it the cloth ends where it does on the mechanic.
export function createArms(scene,wear,{fine=true,look='work',cloth,palm,sleeve=null,lengths:[UP,FO]=[UPPER,FORE],short=null}={}){
 shared??=Promise.all([read('shop-hands.bin'),read('shop-sleeve.bin')]).then(([a,b])=>({hand:glove(skins(a)[fine?0:1]),far:fine?glove(skins(a)[1]):null,sleeve:b,sheet:glove_sheet(MADE,FINGERS,fine)}))
 const ready=shared.then(o=>({...o,skin:gloves(wear,o.sheet,{look,...(cloth&&{cloth}),...(palm&&{palm})}),cloth:twill(wear)})),colour=sleeve?[1,3,5].map(i=>parseInt(sleeve.slice(i,i+2),16)).concat(255):NAVY
 // The driver's hands sit in a car and have two shapes; the mechanic's are seen from everywhere.
 const plain=look!=='work',e=V(),s=V(),w=V(),u=V(),q=new T.Quaternion(),hm=new T.Matrix4(),back=new T.Matrix4(),one=V(1,1,1),bend=new Float32Array(17),X=V(),Y=V(),Z=V(),rot=new T.Matrix4()
 let long=UP/UPPER                                    // the cloth of the upper arm, stretched to its length
 const sides=[0,1].map(left=>{
  const root=new T.Group();scene.add(root);const spot=V();let sleeve,hand,arm,last={at:[left?.3:-.3,1,0,1,0,0,0]}
  // at: middle of the palm, x y z w x y z. bend: the numbers of closeRound. shoulder: x y z in the room; without one the forearm goes straight on.
  const set=o=>{last=o;if(!hand)return;const {at,bend:b=bend,shoulder=null,turn=0}=o;spot.set(at[0],at[1],at[2])
   hm.compose(e.set(at[0],at[1],at[2]),q.set(at[4],at[5],at[6],at[3]).normalize(),one);if(left)hm.multiply(back.makeScale(-1,1,1));back.copy(hm).invert()
   for(const m of [hand,arm]){m.matrix.copy(hm);m.matrixWorldNeedsUpdate=true}
   w.set(0,-WRIST,0);if(shoulder){e.copy(elbow(w.clone().applyMatrix4(hm),s.set(...shoulder),left,UP,FO,turn)).applyMatrix4(back);s.applyMatrix4(back)}else{e.set(0,-WRIST-FO,0);s.set(0,-WRIST-FO-UP*.9,-UP*.436)}
   // The hand sees its forearm; the turn about the forearm itself is shared between wrist and elbow.
   Y.copy(e).sub(w).normalize();q.setFromUnitVectors(u.set(0,-1,0),Y);pose(b,wxyz(q),hand.skeleton.boneMatrices);hand.skeleton.boneTexture.needsUpdate=true
   // The sleeve: y from the wrist to the elbow, z where the upper arm goes when it bends.
   u.copy(s).sub(e).normalize();const angle=Math.acos(Math.max(-1,Math.min(1,u.dot(Y))));Z.copy(u).addScaledVector(Y,-u.dot(Y));if(Z.lengthSq()<1e-8)Z.set(0,0,1).addScaledVector(Y,-Y.z);Z.normalize();X.crossVectors(Y,Z)
   const a=arm.skeleton.boneMatrices;for(let i=0;i<3;i++){const t=angle*i/2;rot.makeRotationX(t);const m=new T.Matrix4().makeBasis(X,Y,Z).multiply(rot).multiply(rot.makeScale(1,FO/FORE+(long-FO/FORE)*i/2,1)),p=u.set(0,FORE,0);m.setPosition(0,0,0);const c=V(0,FORE,0).applyMatrix4(m);m.setPosition(e.x-c.x,e.y-c.y,e.z-c.z);m.toArray(a,i*16)}
   arm.skeleton.boneTexture.needsUpdate=true;if(sleeve.bend(angle)&&plain)for(const x of [arm.geometry.attributes.position,arm.geometry.attributes.normal,arm.geometry.index])x.needsUpdate=true}
  root.visible=false
  return {root,set,put(own){
   if(plain){sleeve=new Cloth(own.sleeve,FORE,.055,fine?1:2);sleeve.bend(.5);arm=skinned(tube(sleeve,colour),own.cloth,3);hand=further(skinned(own.hand,own.skin,COUNT),own.far,spot)}
   else{sleeve=limb(own.sleeve,FORE,.055,own.cloth,colour,spot,{fine});arm=sleeve.m;hand=worn(own.hand,own.skin,COUNT,spot,{low:!fine})}
   if(short!==null)long=(UP-short)/((sleeve.cloth||sleeve).at[0][0].at(-2)-FORE);root.add(hand,arm);set(last)}}})
 return {right:sides[0],left:sides[1],ready:ready.then(own=>{for(const x of sides)x.put(own)}),
  // Straight from a frame of the engine, see pose.js: hands [right,left] and the shoulders.
  show(hands,shoulders){hands.forEach((h,i)=>{sides[i].root.visible=!!h;if(h)sides[i].set({at:h.at,bend:h.bend,turn:h.turn,shoulder:shoulders?.[i]})})},
  hide(){for(const x of sides)x.root.visible=false}}}
// ---------- where a hand goes ----------
// All give {at,bend} in the room for `show`. `from` is the place of the shoulder: of all ways to hold a thing they take the one with the straightest wrist; `clear`, the
// distance of a place in the room to what is in the way, keeps the back of the hand and the forearm out of it.
const BACK=[[0,-WRIST,0,.030],[0,-WRIST-.09,0,.040],[.036,.035,-.004,.014],[-.036,.035,-.004,.014],[.036,-.035,-.004,.014],[-.036,-.035,-.004,.014]]
const place=(o,x,y,z)=>{const m=new T.Matrix4().makeBasis(x,y,z).setPosition(o),p=V(),q=new T.Quaternion();m.decompose(p,q,V());return {m,at:[p.x,p.y,p.z,q.w,q.x,q.y,q.z]}}
// A wrist bends well up and down, but little to the sides; a palm that looks up is less strong.
const price=(o,x,y,z,left,from,clear)=>{let c=.2*Math.max(0,z.y);if(from){const w=o.clone().addScaledVector(y,-WRIST),d=w.clone().sub(elbow(w,V(...from),left)).normalize(),a=Math.atan2(d.dot(z),d.dot(y)),b=Math.asin(Math.max(-1,Math.min(1,d.dot(x))));c+=(a/.9)**2+(b/.4)**2+Math.max(0,w.distanceTo(V(...from))-.55)*8}
 if(clear)for(const [a,b,d,r] of BACK){const p=o.clone().addScaledVector(x,left?-a:a).addScaledVector(y,b).addScaledVector(z,d);c+=30*Math.max(0,r-clear(p.toArray()))}return c}
// What the hand feels: `gap` is a distance in the room, asked from the hand's own frame (that of a right hand).
const felt=(m,left,gap)=>{const p=V();return v=>gap(p.set(left?-v[0]:v[0],v[1],v[2]).applyMatrix4(m).toArray())}
export const rod=(c,a,r,half)=>p=>{const x=p[0]-c.x,y=p[1]-c.y,z=p[2]-c.z,t=x*a.x+y*a.y+z*a.z,u=Math.hypot(x-a.x*t,y-a.y*t,z-a.z*t)-r,v=Math.abs(t)-half;return Math.hypot(Math.max(u,0),Math.max(v,0))+Math.min(Math.max(u,v),0)}
// The fist round a bar with middle c and direction a. The thumb lies towards a, or away from it with `flip`.
export function fist(c,a,r,{half=.05,left=false,flip=null,from=null,clear=null,turn=null,thumb=null,push=null,out:far=[0,0]}={}){
 const u=V(Math.abs(a.y)<.9?0:1,Math.abs(a.y)<.9?1:0,0);u.addScaledVector(a,-u.dot(a)).normalize();let best=1e9,out=null
 // The bar may lie a little aslant in the hand, from the root of the first finger to the heel, as it does in a real one. A place that the thumb shall
 // work must lie before it, where it can bend to.
 for(const f of flip===null?[false,true]:[flip])for(let k=0;k<(turn===null?48:1);k++)for(const s of [-.36,-.18,0,.18,.36]){const X=a.clone().multiplyScalar(f!==left?-1:1),z=u.clone().applyAxisAngle(a,turn??k/24*Math.PI),x=X.applyAxisAngle(z,s),y=z.clone().cross(x),o=c.clone().addScaledVector(y,-.032-far[0]).addScaledVector(z,-PALM-r-far[1]),w=price(o,x,y,z,left,from,clear)+s*s*(turn===null?1:9)+(push?60*Math.max(0,push.clone().sub(o).distanceTo(V().addScaledVector(x,left?-.050:.050).addScaledVector(y,.030).addScaledVector(z,.057))-.015):0);if(w<best){best=w;out=place(o,x,y,z)}}
 if(!push)return {at:out.at,bend:closeRound(felt(out.m,left,rod(c,a,r,half+.03)),1,{thumb})}
 // The thumb works a wheel or a slide at the place `push` while the fingers hold.
 const bar=rod(c,a,r,half+.03),p=push.clone().applyMatrix4(out.m.clone().invert());return {at:out.at,bend:closeRound(felt(out.m,left,v=>Math.min(bar(v),Math.hypot(v[0]-push.x,v[1]-push.y,v[2]-push.z)-.005)),1,{push:[left?-p.x:p.x,p.y,p.z]})}}
// Pads of thumb and fingers on the side of a round thing with middle c; `into` is where the fingers point, along the axis of the thing.
export const spot=r=>{const d=r-.0105;return [.022-.5*d,.050-.9*d,.082-1.9*d]}
export function tips(c,into,r,{half=.006,left=false,from=null,clear=null,only=[1,2],spread=0,tilt=.5,gap=null}={}){
 const s=spot(r),f=V(0,.548,.837),u=V(Math.abs(into.y)<.9?0:1,Math.abs(into.y)<.9?1:0,0);u.addScaledVector(into,-u.dot(into)).normalize();const v=into.clone().cross(u);let best=1e9,out=null
 for(const t of [0,tilt/2,tilt])for(let i=0;i<(t?12:1);i++){const d=into.clone().multiplyScalar(Math.cos(t)).addScaledVector(u,Math.sin(t)*Math.cos(i*Math.PI/6)).addScaledVector(v,Math.sin(t)*Math.sin(i*Math.PI/6)),p1=V(Math.abs(d.y)<.9?0:1,Math.abs(d.y)<.9?1:0,0);p1.addScaledVector(d,-p1.dot(d)).normalize();const p2=d.clone().cross(p1)
  for(let j=0;j<24;j++){const x=p1.clone().multiplyScalar(Math.cos(j*Math.PI/12)).addScaledVector(p2,Math.sin(j*Math.PI/12)),g=d.clone().cross(x),y=d.clone().multiplyScalar(f.y).addScaledVector(g,f.z),z=d.clone().multiplyScalar(f.z).addScaledVector(g,-f.y),o=c.clone().addScaledVector(x,left?s[0]:-s[0]).addScaledVector(y,-s[1]).addScaledVector(z,-s[2]),w=price(o,x,y,z,left,from,clear)+.12*t;if(w<best){best=w;out=place(o,x,y,z)}}}
 return {at:out.at,bend:pinch(felt(out.m,left,gap||rod(c,into,r,half)),s,{only,spread})}}
// The flat hand on a surface: p a place on it, `into` where the palm presses, `along` where the fingers point, `gap` the shape.
export function flat(p,into,along,gap,{left=false,thumb=-1.15,spread=.1}={}){const z=into.clone().normalize(),y=along.clone().addScaledVector(z,-along.dot(z)).normalize(),x=y.clone().cross(z),o=p.clone().addScaledVector(z,-PALM),{m,at}=place(o,x,y,z);return {at,bend:closeRound(felt(m,left,gap),1,{way:'flat',thumb,spread,open:[0,0,0]})}}
// A hand on a grip of tools.json, `m` being the place of the tool: a fist, or for the head of a ratchet and for small things the pads of the fingers. A grip with
// `push` has something for the thumb that has moved by `slide`; the hand goes along. `out`: so far from the palm, along the fingers and away from it, lies the bar.
export function hold(grip,m,{along=0,slide=0,...o}={}){
 if(grip.push){along+=slide;o.out??=grip.out;o.flip??=grip.flip;o.push=V(...grip.push).addScaledVector(V(...grip.axis),slide).applyMatrix4(m)}
 const a=V(...grip.axis).transformDirection(m),c=V(...grip.at).applyMatrix4(m).addScaledVector(a,along);if(grip.hold==='palm'&&grip.hand==='second')return tips(c.addScaledVector(a,-.012),a.negate(),grip.radius,{half:.012,only:[1,2,3],spread:.4,...o})
 if(grip.hold==='pinch')return tips(c,a.negate(),grip.radius,{half:grip.length/2,...o});return fist(c,a,grip.radius,{half:grip.length/2,...o})}
export {closeRound,pinch}
