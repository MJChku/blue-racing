// What of the car is drawn, and how finely. The garage keeps its full truth: every part, every screw, every shape, for picking and for sight. This file
// only puts together the lists of what goes to the graphics chip:
//  - nothing that lies behind closed panels, by the table hidden.json, which tools/shop/hidden.mjs measured with rays. A part counts as a cover only while it
//    is on the car, whole, opaque and in the shape in which it was measured, so after a change of the car more is drawn and never less;
//  - shapes with fewer corners where the difference is smaller than about a pixel, see thin.js;
//  - shadows from one drawing of such shapes, and only from parts that the lamp can reach; the table has them for the lamp where it hangs, at every height of the car. A screw throws one while it lies about.
import * as T from '../assets/three.js'
import {print,alike} from './thin.js'
const V=(x,y,z)=>new T.Vector3(x,y,z),TOL=[.0015,.004,.009]
const corners=g=>g.index?g.index.count:g.attributes.position.count,listed=g=>g.index?Uint32Array.from(g.index.array):Uint32Array.from({length:corners(g)},(_,i)=>i)
// The shape g with the corners I only: everything of them, or just their places.
export function cut(g,I,only=false){const open=!g.index&&!only,at=new Map(),x=new Uint32Array(I.length);for(let i=0;i<I.length;i++){let k=at.get(I[i]);if(k===undefined)at.set(I[i],k=at.size);x[i]=k}const o=new T.BufferGeometry(),from=open?I:[...at.keys()]
 for(const [name,a] of Object.entries(g.attributes)){if(only&&name!=='position')continue;const s=a.itemSize,A=new a.array.constructor(from.length*s);for(let i=0;i<from.length;i++)for(let k=0;k<s;k++)A[i*s+k]=a.array[from[i]*s+k];o.setAttribute(name,new T.BufferAttribute(A,s,a.normalized))}
 if(!open)o.setIndex(new T.BufferAttribute(x,1));return o}
// Coarser shapes from a worker beside the page: ask(shape, [metres of deviation, ...]) gives lists of corners, or none if there is no worker.
let worker=null,number=0;const waits=new Map(),fail=()=>{worker=0;for(const w of waits.values())w([]);waits.clear()}
export function ask(g,tol,turn=.94,shade=0){
 if(worker===null)try{worker=new Worker(new URL('./thin.js',import.meta.url),{type:'module'});worker.onerror=fail;worker.onmessage=({data:{id,out}})=>{waits.get(id)?.(out||[]);waits.delete(id)}}catch{worker=0}
 if(!worker)return Promise.resolve([]);const P=Float32Array.from(g.attributes.position.array),n=g.attributes.normal,N=new Float32Array(n.count*3).map((_,i)=>n.getComponent(i/3|0,i%3)),I=listed(g),C=g.attributes.tint?.array.slice(),id=++number
 return new Promise(ok=>{waits.set(id,ok);worker.postMessage({id,P,N,I,tol,turn,shade,C},[P.buffer,N.buffer,I.buffer])})}
// The list of a drawing of many shapes: [instance, number of its shape, ...].
export function fill(mesh,list){const S=mesh._multiDrawStarts,C=mesh._multiDrawCounts,X=mesh._indirectTexture.image.data,G=mesh._geometryInfo,k=mesh.geometry.index?.array.BYTES_PER_ELEMENT||1;let n=0;for(let i=0;i<list.length;i+=2){const g=G[list[i+1]];S[n]=g.start*k;C[n]=g.count;X[n++]=list[i]}mesh._indirectTexture.needsUpdate=true;mesh._multiDrawCount=n;mesh._visibilityChanged=true}
// Heads and shanks for further away: eight sides, six on Low, and a dark spot for the socket; five sides and no spot (`dot`) for a few points of the picture, and then no shank while the screw is in. Same units as HEADS and shankMesh in partmesh.js.
function plain(kind,low,dot=false){const N=low?6:8,D=low?4:6;const p=[],n=[],u=[],c=[],put=(a,m,k)=>{p.push(...a);n.push(...m);u.push(0,0);c.push(k,k,k)},ring=(r,y,s,i,o=0)=>{const a=(i+o)/s*Math.PI*2;return [Math.cos(a)*r,y,Math.sin(a)*r]}
 const wall=(r,q,y,z,s)=>{for(let i=0;i<s;i++){const A=ring(r,y,s,i),B=ring(r,y,s,i+1),C=ring(q,z,s,i),D=ring(q,z,s,i+1),h=Math.hypot(z-y,r-q),m=(v)=>{const l=Math.hypot(v[0],v[2])||1;return [v[0]/l*(z-y)/h,(r-q)/h,v[2]/l*(z-y)/h]};for(const v of [A,C,B,B,C,D])put(v,m(v),1)}},disc=(r,y,s,k)=>{for(let i=0;i<s;i++)for(const v of [[0,y,0],ring(r,y,s,i+1),ring(r,y,s,i)])put(v,[0,1,0],k)}
 if(kind==='shank'){const n=dot?3:low?4:6;for(let i=0;i<n;i++){const A=ring(.5,-1,n,i),B=ring(.5,-1,n,i+1),C=ring(.5,0,n,i),E=ring(.5,0,n,i+1);for(const v of [A,C,B,B,C,E]){put(v,[v[0]*2,0,v[2]*2],1);u.splice(-2,2,(v===B||v===E?i+1:i)/n,v[1]+1)}}}
 else if(dot){const [r,q,h]={nut:[.6,.6,.78],socket:[.9,.86,1.08],button:[1,.62,.46],torx:[.88,.74,.56],flush:[.88,.85,.035],cross:[.98,.62,.42],slot:[.98,.8,.36],grub:[.9,.86,.1],clip:[1.05,1,.2]}[kind]||[.59,.59,.67];wall(r,q,0,h,5);disc(q,h,5,.8)}
 else if(/hex|nut|bleed/.test(kind)){if(!low)wall(.62,.62,0,.1,8);disc(.62,.1,N,1);wall(.565,.565,.1,kind==='nut'?.78:kind==='bleed'?.5:.67,6);disc(.565,kind==='nut'?.78:kind==='bleed'?.5:.67,6,1);if(kind==='nut')disc(.27,.785,D,.09);if(kind==='bleed')wall(.24,.2,.5,1.3,D)}
 else{const [r,q,h,d]={socket:[.9,.86,1.08,.52],button:[1,.62,.46,.52],torx:[.88,.74,.56,.44],flush:[.88,.85,.035,.42],cross:[.98,.62,.42,.36],slot:[.98,.8,.36,.4],grub:[.9,.86,.1,.52],clip:[1.05,1,.2,.2]}[kind]||[.9,.86,.8,.5];wall(r,q,0,h,N);disc(q,h,N,1);disc(d,h+(kind==='flush'?.004:.01),D,.09)}
 const g=new T.BufferGeometry();for(const [k,a,s] of [['position',p,3],['normal',n,3],['uv',u,2],['color',c,3]])g.setAttribute(k,new T.Float32BufferAttribute(a,s));return g}
export function createThrift({car,parts,shell,batches,screws,inst,shanks,camera,renderer,low,table,state,changed=()=>{}}){
 // Paint shows every facet in its reflections: at full quality only corners go that lie in the plane of their neighbours by a third of a millimetre, or by twice that.
 const SKIN=low?[.0015,.003]:[.0003,.0006],GLOSS=low?.985:.998,all=[shell,...parts.values()],t={},cover=table?.names.map(i=>parts.get(i)),ways=(what,id)=>table?[table.closed,table.open].map(l=>l[what][id]?.map(k=>cover[k])).filter(l=>l&&l.every(Boolean)):[]
 for(const p of all){p.behind=ways('parts',p.id);p.peep=table?.peep[p.id]??1;p.dark=table?.dark?.[p.id]?.map(k=>cover[k]);if(!p.dark?.every(Boolean))p.dark=null}
 const lamps=[],spot=V();car.parent.traverse(o=>{if(o.isLight&&o.castShadow)lamps.push(o)})
 for(const f of screws.values())f.behind=ways('screws',f.id)
 // ---------- is a part still what was measured? The mark of its shape and place, see thin.js, against that of the table: for a part as it is now, and for a screw as the
 // catalogue has it. Where they differ, the part neither covers nor is left out, and test_shop.py says that the table has to be made again.
 const clear=m=>m.look.transparent||m.material.alphaTest>0,mm=x=>Math.round(x*1e4)/10,mark=p=>{if(p.printed!==p.mesh){p.printed=p.mesh;p.stamp=print(p.mesh.map((g,i)=>({P:g.attributes.position.array,I:g.index?.array,clear:clear(p.inst[i][0]),both:p.inst[i][0].material.side===T.DoubleSide})))}return [...p.stamp,...[...p.rest.toArray(),...p.turn.toArray(),...(p.home?.[0]||p.rest).toArray()].map(mm)]}
 const same=p=>{const w=table?.prints[p.id||''];if(!w)return false;const a=p.rest,q=p.turn,k=p.checked;if(p.printed!==p.mesh||!k||k[0]!==a.x||k[1]!==a.y||k[2]!==a.z||k[3]!==q.x||k[4]!==q.y||k[5]!==q.z||k[6]!==q.w){p.fits=alike(w,mark(p),true);p.checked=[a.x,a.y,a.z,q.x,q.y,q.z,q.w]}return p.fits}
 for(const f of screws.values()){const w=table?.heads[f.id],n=[...f.home[0].toArray(),f.flats,f.len].map(mm);if(!w||w.some((x,i)=>Math.abs(x-n[i])>1))f.behind=[]}
 // ---------- coarser shapes, made by a worker
 const made=new WeakMap(),plainest=new WeakMap(),asked=new Set();let waiting=0,tell;t.ready=new Promise(r=>tell=r)
 const seated=b=>b.seats??=new Map()                      // geometry -> its numbers in the drawing, fine first
 // Outer panels throw their shadow on themselves, at the lamps and the ducts, so theirs is finer.
 const OUTER=/^(front_clam|rear_clam|door|headlight|rear_lights|mirror|arch|vents|fin|roof|splitter|diffuser)/
 const want=(g,panel,p)=>{asked.add(g);if(corners(g)<120){made.set(g,[]);return}waiting++;ask(g,panel?SKIN:TOL,panel?GLOSS:.94,panel&&OUTER.test(p?.id)?low?.008:.0025:low?.020:.010).then(out=>{if(out.length)plainest.set(g,out.findLast(I=>I.length)||listed(g));out.pop();made.set(g,out);if(!--waiting)seat()})}
 // The coloured mark of a tyre lies on the rubber by half a millimetre. Where the rubber may be further off than that, the mark stands off more.
 const stand=(g,I,far)=>{const q=cut(g,I),P=q.attributes.position.array,N=q.attributes.normal.array;for(let i=0;i<P.length;i++)P[i]+=N[i]*far;return q}
 function seat(){const marks=new Set([...parts.values()].filter(p=>/^tyre\./.test(p.id)).flatMap(p=>p.mesh.slice(2)))
  for(const b of batches.values()){const s=seated(b),l=[];for(const [g,id] of b.ids){if(s.has(g)||!made.has(g))continue;let last=corners(g);l.push([g,id,marks.has(g)?TOL.map(x=>stand(g,listed(g),x*1.3)):made.get(g).map(I=>I.length&&I.length<last*.8?(last=I.length,cut(g,I)):null)])}
   if(!l.length)continue;let nv=0,ni=0;for(const [,,c] of l)for(const g of c)if(g){nv+=g.attributes.position.count;ni+=g.index?.count||0}
   const more=[Math.max(0,nv-b.mesh.unusedVertexCount),ni?Math.max(0,ni-b.mesh.unusedIndexCount):0];if(more[0]||more[1]){b.size[0]+=more[0];b.size[1]+=more[1];b.mesh.setGeometrySize(...b.size)}
   for(const [g,id,c] of l){const ids=[id];for(const q of c)ids.push(q?b.mesh.addGeometry(q):ids.at(-1));s.set(g,ids);b.byId??=new Map();b.byId.set(id,ids)}}
  darken();t.done=true;tell();changed()}
 // ---------- one drawing for all shadows: one for closed shapes, one for sheets that are seen from both sides
 const DARK=[T.FrontSide,T.DoubleSide].map(side=>({side,mat:new T.MeshBasicMaterial({side,colorWrite:false,depthWrite:false}),mesh:null,ids:new Map(),size:[0,0]}))
 function darken(){for(const d of DARK){const l=[];let nv=0,ni=0,n=0
   for(const b of batches.values()){if((b.material.side===T.DoubleSide?1:0)!==DARK.indexOf(d))continue;n+=b.count;for(const g of b.ids.keys())if(made.has(g)&&!d.ids.has(g)){const I=plainest.get(g)||listed(g);const q=cut(g,I,true);l.push([g,q]);nv+=q.attributes.position.count;ni+=q.index.count}}
   if(!l.length&&(!d.mesh||n<=d.n))continue
   if(!d.mesh){d.n=n+40;d.size=[nv,ni];d.mesh=new T.BatchedMesh(d.n,nv,ni,d.mat);d.mesh.frustumCulled=false;d.mesh.castShadow=true;d.mesh.raycast=()=>{};d.mesh.onBeforeRender=()=>{d.mesh._multiDrawCount=0};d.mesh.onBeforeShadow=()=>fill(d.mesh,d.list);car.add(d.mesh)}
   else{if(n>d.n)d.mesh.setInstanceCount(d.n=n+40);const a=Math.max(0,nv-d.mesh.unusedVertexCount),c=Math.max(0,ni-d.mesh.unusedIndexCount);if(a||c){d.size[0]+=a;d.size[1]+=c;d.mesh.setGeometrySize(...d.size)}}
   for(const [g,q] of l)d.ids.set(g,d.mesh.addGeometry(q));while(d.mesh.instanceCount<d.n)d.mesh.addInstance(0)}}
 // ---------- screws: the garage's own instances stay as the store, drawn are the ones that count
 const heads={},headOf=new Map(),unit=(m,n,material)=>{const o=new T.InstancedMesh(m,material,n);o.count=0;o.frustumCulled=false;o.raycast=()=>{};car.add(o);return o}
 for(const k in inst){const m=inst[k];m.visible=false;heads[k]={from:m,near:unit(m.geometry,m.count,m.material),far:unit(plain(k,low),m.count,m.material),dot:unit(plain(k,low,true),m.count,m.material)};for(const o of [heads[k].near,heads[k].far,heads[k].dot])o.setColorAt(0,new T.Color(1,1,1));headOf.set(m,heads[k])}
 shanks.visible=false;const bar=plain('shank',low),bars=[shanks.geometry,bar,plain('shank',low,true)].map(g=>unit(g,screws.size,shanks.material)),none=new T.MeshBasicMaterial({colorWrite:false,depthWrite:false}),lying=[unit((heads.hex||Object.values(heads)[0]).far.geometry,screws.size,none),unit(bar,screws.size,none)]
 for(const o of lying){o.castShadow=true;o.receiveShadow=false;o.loose=0;o.onBeforeRender=()=>{o.count=0};o.onBeforeShadow=()=>{o.count=o.loose}}
 const put=(o,from,i,colour)=>{const A=o.instanceMatrix.array,B=from.instanceMatrix.array,n=o.count++*16;for(let k=0;k<16;k++)A[n+k]=B[i*16+k];if(colour&&from.instanceColor){const a=o.instanceColor.array,b=from.instanceColor.array;for(let k=0;k<3;k++)a[(o.count-1)*3+k]=b[i*3+k]}}
 // ---------- before each picture. Low counts in the points of the page, so a sharp screen costs no more there.
 const eye=V(),c=V(),box=new T.Box3(),m4=new T.Matrix4(),frustum=new T.Frustum(),ball=new T.Sphere();let bounds=null,covers=0      // covers: counts how often a part began or ceased to be a cover
 t.on=t.coarse=t.hide=t.dim=true                                // for comparison: draw everything, everything finely, or also what is hidden
 t.update=shadow=>{
  const {explode,xray,windy,selected,screw,bare,visible}=state();car.updateMatrixWorld();camera.updateMatrixWorld()
  if(!bounds){bounds=new T.Box3();for(const p of all)bounds.union(box.copy(p.box).translate(p.rest))}
  frustum.setFromProjectionMatrix(m4.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse).multiply(car.matrixWorld));eye.setFromMatrixPosition(camera.matrixWorld);car.worldToLocal(eye)
  const inside=bounds.containsPoint(eye)||!t.on,pixel=2*Math.tan(camera.fov*Math.PI/360)/(low?(renderer.domElement.clientHeight||renderer.domElement.height)/2.6:renderer.domElement.height),still=explode===0
  for(const p of all){const was=p.solid;p.solid=still&&p.on&&!p.kit&&!(p.move<1)&&p!==bare&&!(xray&&p.panel)&&visible(p)&&!/^(broken|burst|cracked)$/.test(p.damage?.kind)&&same(p);if(p.solid!==was)covers++}
  const closed=l=>{for(const c of l)if(!c.solid)return false;return true},shut=o=>{if(o.lidAt!==covers){o.lidAt=covers;o.lid=o.behind.some(closed)}return o.lid}
  for(const p of all){p.veiled=t.hide&&p.behind.length>0&&p.solid&&shut(p);p.box.getCenter(c).applyQuaternion(p.q).add(p.at);ball.center.copy(c);ball.radius=p.radius*1.02+(windy?.2:.002);p.seen=!(p.veiled&&!inside&&p!==selected)&&frustum.intersectsSphere(ball)
   const px=Math.max(.02,c.distanceTo(eye)-p.radius)*pixel*(p.peep<.004&&p.solid&&!inside?2.5:1)*(p.panel?low?.8:.2:1);const l=p.panel?SKIN:TOL;p.level=0;if(t.on&&t.coarse)while(p.level<l.length&&px>l[p.level])p.level++}
  for(const b of batches.values()){const m=b.mesh;if(!m.thrifty){m.thrifty=true;const old=m.onBeforeRender;m.onBeforeRender=function(r,scene,cam,g,mat){if(m.sortObjects||(!scene&&!t.on))return old.call(this,r,scene,cam,g,mat);const I=m._instanceInfo,l=b.list??=[];l.length=0
     for(let i=0;i<I.length;i++){const q=I[i],p=b.owner[i];if(!q.visible||!q.active||!p||(scene?!p.seen:p.dull))continue;l.push(i,b.byId?.get(q.geometryIndex)?.[scene?p.level:2]??q.geometryIndex)}fill(m,l)}}
   for(const g of b.ids.keys())if(!asked.has(g)&&!m.material.transparent)want(g,b.panel,b.panel&&b.owner.find(p=>p?.mesh.includes(g)))}
  // screws
  const drawn=[...Object.values(heads).flatMap(h=>[h.near,h.far,h.dot]),...bars];for(const o of drawn)o.count=0;for(const o of lying)o.count=0
  for(const f of screws.values()){const S=f.mesh.instanceMatrix.array,o=f.k*16;if(S[o]===0&&S[o+1]===0&&S[o+2]===0)continue;const hid=t.hide&&!f.out&&f.part?.solid&&f.shown>=f.def.turns-.02&&f.behind.length>0&&shut(f)
   if(f.out){put(lying[0],f.mesh,f.k);put(lying[1],shanks,f.i)}if(hid&&!inside&&f!==screw)continue
   c.set(S[o+12],S[o+13],S[o+14]);ball.center.copy(c);ball.radius=f.flats*2+f.len;if(!frustum.intersectsSphere(ball))continue
   const wide=!t.on||!t.coarse?99:f.flats/(c.distanceTo(eye)*pixel),k=wide>13?0:wide>4.5?1:2;put(headOf.get(f.mesh)[['near','far','dot'][k]],f.mesh,f.k,true);if(f.kind!=='nut'&&(k<2||f.out||f.shown<f.def.turns-.02))put(bars[k],shanks,f.i)}
  for(const o of drawn){o.visible=o.count>0;o.instanceMatrix.needsUpdate=true;if(o.instanceColor)o.instanceColor.needsUpdate=true}
  for(const o of lying){o.loose=o.count;o.visible=o.loose>0;o.instanceMatrix.needsUpdate=true}
  if(!shadow)return
  let dim=t.dim&&t.hide&&!windy&&lamps.length===1&&!!table?.lamp;if(dim){const [x,lo,hi,z]=table.lamp;car.worldToLocal(spot.setFromMatrixPosition(lamps[0].matrixWorld));dim=Math.abs(spot.x-x)<.02&&Math.abs(spot.z-z)<.02&&spot.y>lo-.02&&spot.y<hi+.02}
  for(const p of all)p.dull=p.veiled||dim&&p.solid&&!!p.dark&&closed(p.dark)
  // shadows: from the common drawing where it knows all shapes of a material, else from the material's own
  for(const b of batches.values())b.mesh.castShadow=!b.material.transparent
  for(const d of DARK){if(!d.mesh)continue;d.list=[];const M=d.mesh._matricesTexture;let n=0;d.mesh.visible=t.on;if(!t.on)continue
   for(const b of batches.values()){if((b.material.side===T.DoubleSide?1:0)!==DARK.indexOf(d)||b.material.transparent)continue;let whole=true;for(const g of b.ids.keys())if(!d.ids.has(g)){whole=false;break}if(!whole||n+b.owner.length>d.n)continue
    b.mesh.castShadow=false;b.back??=new Map();if(b.back.size!==b.ids.size)b.back=new Map([...b.ids].map(([g,i])=>[i,d.ids.get(g)]));const A=M.image.data,B=b.mesh._matricesTexture.image.data,I=b.mesh._instanceInfo
    for(let i=0;i<I.length;i++){const q=I[i],p=b.owner[i];if(!q.visible||!q.active||!p||p.dull)continue;for(let k=0;k<16;k++)A[n*16+k]=B[i*16+k];d.list.push(n++,b.back.get(q.geometryIndex))}}
   M.needsUpdate=true}
 }
 t.mark=mark;t.changed=()=>all.filter(p=>table?.prints[p.id||'']&&!same(p)).map(p=>p.id);t.low=low;return t}
