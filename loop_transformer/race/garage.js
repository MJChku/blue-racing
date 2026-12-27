// The garage: take the car apart, turn its screws and put it back. The server owns the car's state; this draws it.
import * as T from './assets/three.js'
import {Livery,crush,press} from './car.js'
import {version,shapes as shapesOf,learnWings,dentsOf,shoved,glaze,glassHarm,OUTSIDE} from './look.js'
import {partMesh,finishes,headKind,headMesh,shankMesh} from './partmesh.js'
import {buildRoom,handTool,TRAY,MATS} from './workshop.js'
const V=(x=0,y=0,z=0)=>new T.Vector3(x,y,z),TAU=Math.PI*2,clamp=(x,a,b)=>Math.max(a,Math.min(b,x))
const el=(tag,o={},...kids)=>{const e=document.createElement(tag);for(const [k,v] of Object.entries(o))k==='class'?e.className=v:k==='text'?e.textContent=v:k.startsWith('on')?e[k]=v:k.startsWith('aria-')?v!=null&&e.setAttribute(k,String(v)):v===true?e.setAttribute(k,''):v!==false&&v!=null&&e.setAttribute(k,v);e.append(...kids.filter(x=>x!=null&&x!==false));return e}
const metre=x=>x>.2?x/1000:x                      // thread data is in millimetres
const num=(x,n=1)=>typeof x!=='number'?String(x):(Math.abs(x)>=1000?Math.round(x).toLocaleString('en'):String(+x.toFixed(Math.abs(x)>=100?0:n)))
const say=k=>String(k).replace(/_/g,' ').replace(/^./,c=>c.toUpperCase())
const HIGH=1.02,LOW=0
const UP=V(0,1,0)
const span=s=>s<90?Math.round(s)+' seconds':s<5400?Math.round(s/60)+' minutes':Math.floor(s/3600)+' h '+Math.round(s%3600/60)+' min'
// What the workshop did and how long it took, longest jobs first.
export const workList=({work,seconds})=>el('details',{class:'g-more'},el('summary',{text:'Work done: '+work.length+' part'+(work.length===1?'':'s')+', '+span(seconds)}),
 el('dl',{class:'g-facts'},...work.slice().sort((a,b)=>b.seconds-a.seconds).flatMap(w=>[el('dt',{text:w.text}),el('dd',{text:span(w.seconds)})])))

export async function createGarage(host,view,post,noise=null){
 const book=view.book?.parts?view.book:await (await fetch('/parts')).json();learnWings(book)
 if(!book.parts)throw Error(book.error?.message||'The parts catalogue is unavailable')
 const canvas=view.renderer.domElement,renderer=view.renderer,scene=new T.Scene(),camera=new T.PerspectiveCamera(38,1.6,.02,40)
 scene.background=new T.Color('#14171a');const room=buildRoom(renderer,scene)
 const names=new Map(book.groups.map(g=>[g.id,g.name])),parts=new Map(),screws=new Map(),knobs=new Map(),tools=book.tools

 /* ---------- geometry ---------- */
 const car=new T.Group();scene.add(car)
 const kit=view.kit,axle=(kit.wheels[0].c.z+kit.wheels[2].c.z)/2,shift=new T.Matrix4().makeTranslation(0,-kit.low,-axle)
 const livery=new Livery('#1f5fe0');livery.get({name:'Paint 1'})
 const batches=new Map(),pieces=[]                 // material -> waiting geometry
 const queue=(material,geometry,owner,transparent)=>{if(!batches.has(material))batches.set(material,{material,geos:new Set(),n:0,panel:!!transparent});const b=batches.get(material);b.geos.add(geometry);b.n++;pieces.push({b,geometry,owner})}
 const shell={id:'',on:true,fixed:true,mesh:[],plain:[],explode:V(),rest:V(),turn:new T.Quaternion()}
 const claimed=new Map();for(const p of book.parts)for(const n of p.mesh?.glb||[])claimed.set(T.PropertyBinding.sanitizeNodeName(n),p.id)
 const shapes=JSON.stringify(book.parts.map(p=>p.mesh))
 const skip=o=>/^License|^BodyHeadlights/.test(o.name)||/"tyre"/.test(shapes)&&/^Wheel(Front|Rear)[LR]/.test(o.name)||/"block"/.test(shapes)&&/^Engine/.test(o.name)
 function fromModel(){
  // Panels come from the car model. Nodes no part claims form a fixed shell.
  const got=new Map(),v=V(),nm=new T.Matrix3(),m=new T.Matrix4();view.model.updateMatrixWorld(true)
  const put=(owner,material,P,N,U,I,matrix)=>{
   if(!got.has(owner))got.set(owner,new Map());const by=got.get(owner);if(!by.has(material))by.set(material,{p:[],n:[],u:[],i:[]})
   const b=by.get(material),start=b.p.length/3;nm.getNormalMatrix(matrix)
   for(let i=0;i<P.count;i++){v.fromBufferAttribute(P,i).applyMatrix4(matrix);b.p.push(v.x,v.y,v.z);v.fromBufferAttribute(N,i).applyMatrix3(nm).normalize();b.n.push(v.x,v.y,v.z);b.u.push(U?U.getX(i):0,U?U.getY(i):0)}
   for(let i=0;i<I.count;i++)b.i.push(start+I.getX(i))
  }
  const visit=(o,owner)=>{if(skip(o))return;owner=claimed.get(o.name)||owner
   if(o.isMesh){const a=o.geometry.attributes;put(owner,o.material,a.position,a.normal,a.uv,o.geometry.index,m.multiplyMatrices(shift,o.matrixWorld))}
   for(const c of o.children)visit(c,owner)}
  visit(view.model,'')
  // Lamps drawn by the view belong to the lamp parts when the catalogue has them; split each by side.
  const lampOf=(name,x,z)=>{const id=z<0?name==='Brakelight'?'rear_lights':name==='Pipe'||name==='Bezel'?'exhaust':'':'headlight.'+(x>0?'l':'r');return book.parts.some(p=>p.id===id)?id:''}
  const sort=(mat,a,index)=>{const by=new Map();for(let i=0;i<index.count;i+=3){const k=index.getX(i),id=lampOf(mat.name,a.position.getX(k),a.position.getZ(k));if(!by.has(id))by.set(id,[]);by.get(id).push(k,index.getX(i+1),index.getX(i+2))}for(const [id,l] of by)put(id,mat,a.position,a.normal,a.uv,new T.Uint32BufferAttribute(l,1),shift)}
  for(const {g,m:mat} of kit.body)if(/^(Lens|Bezel|Lamp|Brakelight|Pipe)$/.test(mat.name)&&mat.isMeshStandardMaterial&&!view.model.getObjectByProperty('material',mat))sort(mat,g.attributes,g.index)
  return got
 }
 const model=fromModel(),F=finishes(),box=new T.Box3(),mat4=new T.Matrix4(),unit=V(1,1,1)
 const indexed=(d,c)=>{const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(d.p,3));g.setAttribute('normal',new T.Float32BufferAttribute(d.n,3));g.setAttribute('uv',new T.Float32BufferAttribute(d.u,2));g.setAttribute('harm',new T.BufferAttribute(new Float32Array(d.p.length/3),1));g.setAttribute('web',new T.BufferAttribute(new Float32Array(d.p.length/3*2),2));g.setIndex(d.i);if(c)g.translate(-c.x,-c.y,-c.z);return g}
 const compact=d=>{const at=new Map(),o={p:[],n:[],u:[],i:[]};for(const i of d.i){let k=at.get(i);if(k===undefined){at.set(i,k=o.p.length/3);o.p.push(d.p[i*3],d.p[i*3+1],d.p[i*3+2]);o.n.push(d.n[i*3],d.n[i*3+1],d.n[i*3+2]);o.u.push(d.u[i*2],d.u[i*2+1])}o.i.push(k)}return o}
 const a0=V()
 function adopt(p,owner){
  // Centre a model panel on itself so it can be carried like any other part.
  const by=model.get(owner);if(!by)return false
  // Leave out vertices no triangle uses, or the bounds would span both sides.
  box.makeEmpty();for(const d of by.values())for(const i of d.i)box.expandByPoint(a0.set(d.p[i*3],d.p[i*3+1],d.p[i*3+2]))
  const c=box.getCenter(V());for(const [material,d] of by){const g=indexed(compact(d),c);p.mesh.push(g);p.plain.push({material,geometry:g});queue(livery.get(material),g,p,true)}
  p.rest.copy(c);p.turn.identity();return true
 }
 adopt(shell,'')
 for(const d of book.parts){
  const p={def:d,id:d.id,on:true,mesh:[],plain:[],explode:V(...(d.explode||[0,.2,0])),rest:V(...d.pos),turn:new T.Quaternion().setFromEuler(new T.Euler(...(d.rot||[0,0,0]))),screws:[],knobs:[],panel:false}
  if(d.mesh?.glb||model.has(d.id))p.panel=adopt(p,d.id)
  if(!p.mesh.length)for(const {finish,geometry} of partMesh(d.mesh?.glb?{shape:'plate',size:[.3,.01,.2]}:d.mesh||{shape:'box'})){p.mesh.push(geometry);queue(F[finish]||F.steel,geometry,p)}
  parts.set(d.id,p)
 }
 const sized=p=>{p.box=new T.Box3();for(const g of p.mesh){g.computeBoundingBox();p.box.union(g.boundingBox)}p.radius=p.box.getBoundingSphere(new T.Sphere()).radius}
 for(const p of [shell,...parts.values()]){
  sized(p)
  p.at=p.rest.clone();p.q=p.turn.clone();p.goal=V();p.inst=[]
 }
 const ghostly=(b,on)=>{const m=b.material;m.transparent=on||b.look.transparent;m.opacity=on?.07:b.look.opacity;m.depthWrite=on?false:b.look.depthWrite;m.needsUpdate=true;b.mesh.castShadow=!on&&!b.look.transparent}
 const build=b=>{
  let nv=0,ni=0;for(const g of b.geos){nv+=g.attributes.position.count;ni+=g.index?.count||0}
  b.mesh=new T.BatchedMesh(b.n,nv,ni||1,b.material);b.mesh.sortObjects=!!b.material.transparent;b.mesh.castShadow=!b.material.transparent;b.mesh.receiveShadow=true;b.mesh.frustumCulled=false   // parts move, so only the test per part is right
  b.ids=new Map();for(const g of b.geos)b.ids.set(g,b.mesh.addGeometry(g));b.owner=[];car.add(b.mesh);b.look={opacity:b.material.opacity,transparent:b.material.transparent,depthWrite:b.material.depthWrite};b.count=b.n;b.size=[nv,ni||1]
 }
 const instance=(b,geometry,owner)=>{const id=b.mesh.addInstance(b.ids.get(geometry));b.owner[id]=owner;owner.inst.push([b,id])}
 for(const b of batches.values())build(b)
 for(const {b,geometry,owner} of pieces)instance(b,geometry,owner)
 // Draws a part with other geometry: another version, or a bent, burst or scraped one.
 function redraw(p,list){
  for(const [b,id] of p.inst){b.mesh.deleteInstance(id);b.owner[id]=null;b.n--}
  p.inst=[];p.mesh=list.map(x=>x.geometry)
  for(const {material,geometry} of list){
   let b=batches.get(material);if(!b){batches.set(material,b={material,geos:new Set([geometry]),n:1,panel:p.panel});build(b);b.n=0;if(p.panel&&xray)ghostly(b,true)}
   if(!b.ids.has(geometry)){
    const nv=geometry.attributes.position.count,ni=geometry.index?.count||0
    if(b.mesh.unusedVertexCount<nv||b.mesh.unusedIndexCount<ni){b.size[0]+=nv*4;b.size[1]+=ni*4;b.mesh.setGeometrySize(...b.size)}
    b.ids.set(geometry,b.mesh.addGeometry(geometry))
   }
   if(++b.n>b.count)b.mesh.setInstanceCount(b.count=b.n+8)
   instance(b,geometry,p)
  }
  sized(p);p.show=undefined
 }

 // Screws: one instanced mesh per head, one for the shanks.
 const shank=shankMesh(),count={};for(const f of book.fasteners){const k=headKind(f.head);count[k]=(count[k]||0)+1}
 const headMat=new T.MeshStandardMaterial({color:'#c4c9ce',metalness:1,roughness:.3,vertexColors:true}),inst={}
 for(const k in count){const m=inst[k]=new T.InstancedMesh(headMesh(k),headMat,count[k]);m.used=0;m.frustumCulled=false;m.castShadow=true;car.add(m)}
 const shanks=new T.InstancedMesh(shank.geometry,shank.material,book.fasteners.length);shanks.frustumCulled=false;shanks.castShadow=true;car.add(shanks)
 // The catalogue seats every head on the drawn parts. Only the modelled body panels are unknown to it, so there put the head where its
 // axis leaves the panel, if that is within a few millimetres: count the faces the axis
 // crosses, out as +1 and in as -1. A positive sum means the head is buried; a face just behind it means that it floats.
 const o0=V(),d0=V(),q0=new T.Quaternion(),cross=[]
 function crossings(p,origin,along,least){
   q0.copy(p.q).invert();o0.copy(origin).sub(p.at).applyQuaternion(q0);d0.copy(along).applyQuaternion(q0)
   for(const g of p.mesh){
    const a=g.attributes.position.array,x=g.index?.array,n=x?x.length:a.length/3
    for(let i=0;i<n;i+=3){
     const A=(x?x[i]:i)*3,B=(x?x[i+1]:i+1)*3,C=(x?x[i+2]:i+2)*3,ax=a[A],ay=a[A+1],az=a[A+2],ux=a[B]-ax,uy=a[B+1]-ay,uz=a[B+2]-az,vx=a[C]-ax,vy=a[C+1]-ay,vz=a[C+2]-az
     const hx=d0.y*vz-d0.z*vy,hy=d0.z*vx-d0.x*vz,hz=d0.x*vy-d0.y*vx,det=ux*hx+uy*hy+uz*hz;if(det>-1e-13&&det<1e-13)continue
     const wx=o0.x-ax,wy=o0.y-ay,wz=o0.z-az,u=(wx*hx+wy*hy+wz*hz)/det;if(u<0||u>1)continue
     const kx=wy*uz-wz*uy,ky=wz*ux-wx*uz,kz=wx*uy-wy*ux,v=(d0.x*kx+d0.y*ky+d0.z*kz)/det;if(v<0||u+v>1)continue
     const t=(vx*kx+vy*ky+vz*kz)/det;if(t>least)cross.push([t,det<0?1:-1])   // det<0: the ray leaves through this face
    }
   }
 }
 function seatHead(s,...near){
  cross.length=0;for(const p of near)if(p)crossings(p,s.pos,s.axis,-.03)
  if(!cross.length)return
  cross.sort((a,b)=>a[0]-b[0]);let inside=0,behind=-1;for(const [t,w] of cross)if(t>1e-4)inside+=w;else if(w>0)behind=t
  if(inside>0){for(const [t,w] of cross)if(t>1e-4&&(inside-=w)<=0){if(t<.012)s.pos.addScaledVector(s.axis,t);return}}
  else if(behind>-.012&&behind<-.0008)s.pos.addScaledVector(s.axis,behind)
 }
 book.fasteners.forEach((d,i)=>{
  const kind=headKind(d.head),m=inst[kind],p=parts.get(d.part)
  const s={def:d,id:d.id,i,k:m.used++,kind,mesh:m,part:p,pos:V(...d.pos),axis:V(...d.axis).normalize(),q:new T.Quaternion(),turns:d.turns,clamp:0,torque:0,good:1,shown:d.turns,
   flats:/torx|cross|slot/.test(kind)?.96*metre(d.diameter):metre(d.size||10),dia:metre(d.diameter||8),len:metre(d.length||25),pitch:(d.pitch||1.25)/1000,at:V(),out:false,move:1,from:V(),mark:'ok',twist:(i*2.4)%TAU}
  seatHead(s,...[p,parts.get(d.onto)].filter(q=>q?.def.mesh?.glb));s.q.setFromUnitVectors(UP,s.axis);s.home=[s.pos.clone(),s.axis.clone()];screws.set(d.id,s);p?.screws.push(s)
 })
 for(const d of book.adjusters){const a={def:d,id:d.id,value:d.default,part:parts.get(d.part),pos:V(...d.pos),axis:V(...(d.axis||[0,1,0])).normalize(),lock:d.lock};a.home=[a.pos.clone(),a.axis.clone()];knobs.set(d.id,a);a.part?.knobs.push(a)}
 const drivers={};for(const t of tools)drivers[t.id]=[[/torque/,'torque'],[/finger|by hand|^hand /,'hand'],[/ratchet/,'ratchet'],[/gun|impact/,'gun'],[/bar$/,'bar'],[/spanner|wrench/,'spanner'],[/driver|key/,'driver']].find(([r])=>r.test((t.id+' '+t.name).toLowerCase()))?.[1]||((t.heads||[]).length?'ratchet':'gauge')

 /* ---------- state ---------- */
 let active=false,exit=null,dirty=true,moving=true,shadow=true,explode=0,explodeTo=0,xray=false,isolate=null,height=HIGH,heightTo=HIGH,inspect=null
 let selected=null,screw=null,knob=null,hover=null,hoverScrew=null,tool=tools.find(t=>drivers[t.id]==='ratchet')||tools[0],setting=100,tab='part',query='',message='',clock=0,swing=0
 let many=false
 const undo=[],ghosts=new T.Group(),hoverGhost=new T.Group();car.add(ghosts,hoverGhost)
 const rim=(color,strength)=>new T.ShaderMaterial({transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-2,polygonOffsetUnits:-2,uniforms:{c:{value:new T.Color(color)},k:{value:strength}},
  vertexShader:'varying vec3 n,v;void main(){vec4 p=modelViewMatrix*vec4(position,1.);n=normalMatrix*normal;v=-p.xyz;gl_Position=projectionMatrix*p;}',
  fragmentShader:'uniform vec3 c;uniform float k;varying vec3 n,v;void main(){float f=1.-abs(dot(normalize(n),normalize(v)));gl_FragColor=vec4(c,k*(.16+.84*f*f));\n#include <colorspace_fragment>\n}'})
 const GLOW=rim('#4c93ff',.95),SOFT=rim('#ffffff',.42),FAINT=rim('#4c93ff',.2)
 const held={};let grip=null;const holder=new T.Group();car.add(holder)
 const collar=new T.Mesh(new T.TorusGeometry(1,.07,10,48).rotateX(Math.PI/2),new T.MeshBasicMaterial({color:'#4c93ff',transparent:true,opacity:.9,depthTest:false}));collar.renderOrder=5;collar.visible=false;car.add(collar)

 // Removed parts lie on the mats, first free place first.
 const lots=MATS.map(m=>({...m,rows:[],z:0}))
 const slots=new Map()
 function lay(p){
  if(slots.has(p))return slots.get(p)
  const b=p.box.clone().applyMatrix4(mat4.makeRotationFromQuaternion(p.turn)),w=Math.min(2.6,b.max.x-b.min.x+.06),d=b.max.z-b.min.z+.06;let s=null
  for(const m of lots){
   for(const r of m.rows){if(r.d<d)continue;let x=0;const taken=r.items.slice().sort((a,b)=>a.x-b.x);for(const t of taken){if(t.x-x>=w)break;x=Math.max(x,t.x+t.w)}if(x+w<=m.w){s={x,w,r,m};break}}
   if(!s&&m.z+d<=m.d){const r={z:m.z,d,items:[]};m.z+=d;m.rows.push(r);s={x:0,w,r,m}}
   if(s)break
  }
  if(!s){const m=lots.at(-1),r=m.rows[Math.floor(Math.random()*m.rows.length)];s={x:Math.random()*Math.max(0,m.w-w),w,r,m}}   // full: stack loosely
  s.r.items.push(s);s.at=V(s.m.x+s.x+w/2-(b.min.x+b.max.x)/2,.014-b.min.y,s.m.z+s.r.z+s.r.d/2-(b.min.z+b.max.z)/2);slots.set(p,s);return s
 }
 function lift(p){const s=slots.get(p);if(s){s.r.items.splice(s.r.items.indexOf(s),1);slots.delete(p)}}
 const trayAt=(i,o)=>o.set(TRAY.x+(i%TRAY.across+.5)*TRAY.cell,TRAY.y+.001,TRAY.z+(Math.floor(i/TRAY.across)+.5)*TRAY.cell)
 // The version, the settings, the damage and the dents of every part, as the car on the track shows them too.
 const scratch=new T.Quaternion(),onCar=new T.Matrix4(),undone=new T.Matrix4(),low=kit.low,bend=new T.Vector4(),spot=V()
 let dents={list:[],mended:{}}
 // Geometry of one part with its dents, worked out in the frame of the whole car, so it bends exactly as on the track.
 function dented(geometry,p,blows,glass){
  onCar.compose(p.rest,p.turn,unit);onCar.elements[13]+=low;onCar.elements[14]+=axle;undone.copy(onCar).invert()
  const from=geometry.clone().applyMatrix4(onCar);let g=from;for(const b of blows)g=crush(g,from,b,glass);return g===from?geometry:g.applyMatrix4(undone)
 }
 function restyle(){
  const look={variant:{},set:{},harm:{},dents:dents.list,mended:dents.mended},all=dentsOf(look,{low,mid:axle})
  for(const p of parts.values()){if(p.variant)look.variant[p.id]=p.variant;const d=p.damage;if(d&&/^(bent|cracked|broken|burst)$/.test(d.kind)&&d.amount>=.05)look.harm[p.id]=[d.kind,Math.round(d.amount*10)/10]}
  for(const k of knobs.values())look.set[k.id]=k.value
  for(const p of parts.values()){
   const v=version(p.def,look),h=look.harm[p.id],skin=p.panel||OUTSIDE.test(p.id.split('.')[0]);p.home??=[p.rest.clone(),p.turn.clone(),p.box.clone()]
   const middle=p.home[0],near=all.filter(b=>!b.spare.has(p.id)&&spot.copy(b.p).setY(b.p.y-low).setZ(b.p.z-axle).sub(middle)&&(skin?p.home[2].distanceToPoint(spot)<b.radius*2+.3:shoved(b,p.def,{low,mid:axle})>0)),marks=near.length?JSON.stringify(near.map(b=>[...b.p.toArray(),b.depth])):''
   // Where the part stands: its settings turn and shift it, and a blow pushes a casting as a whole.
   const place=[v.turn,...v.move.toArray()].join()+(skin?'':marks),moved=place!==(p.place??'0,0,0,0'),shape=(v.mesh===p.def.mesh?'':JSON.stringify(v.mesh))+(v.coat||'')+(p.panel||v.harm?h||'':'')+(skin?marks:''),shaped=shape!==(p.shape??'')
   if(!moved&&!shaped)continue
   const pivot=v.pivot||middle,push=V();if(!skin)for(const b of near)push.addScaledVector(b.n,shoved(b,p.def,{low,mid:axle}))
   scratch.setFromAxisAngle(a0.set(1,0,0),v.turn);const shift=(from,to)=>to.copy(from).sub(pivot).applyQuaternion(scratch).add(pivot).add(v.move).add(push)
   shift(middle,p.rest);p.turn.copy(scratch).multiply(p.home[1]);p.q.copy(p.turn);p.place=place
   if(shaped){
    p.shape=shape
    if(!p.panel)redraw(p,shapesOf(p.def,v).map(({finish,geometry})=>({material:F[finish]||F.steel,geometry:skin&&near.length?dented(geometry,p,near,false):geometry})))
    else redraw(p,p.plain.map(({material,geometry})=>{
     const coat=v.coat&&/^Paint|^Interior/.test(material.name)&&[...livery.cache.keys()].find(m=>m.name.startsWith(v.coat)&&batches.has(livery.get(m))),glass=/^Glass/.test((coat||material).name)
     if(near.length)geometry=dented(geometry,p,near,glass)
     if(h&&glass){
      geometry=geometry.clone();geometry.userData.ranges=new Map([[p.id,[[0,geometry.index.count]]]])
      glaze(geometry,p.id,glassHarm(p.id,h),all.map(b=>({...b,p:b.p.clone().setY(b.p.y-low).setZ(b.p.z-axle).sub(p.rest)})))
     }else if(h&&!all.length){geometry=geometry.clone();geometry.attributes.harm.array.fill(.55*h[1])}
     return {material:livery.get(coat||material),geometry}
    }))
   }
   for(const s of [...p.screws,...p.knobs]){
    shift(s.home[0],s.pos);s.axis.copy(s.home[1]).applyQuaternion(scratch);s.q?.setFromUnitVectors(UP,s.axis);s.dirty=true
    if(skin){const x=s.pos.x,y=s.pos.y+low,z=s.pos.z+axle;for(const b of near)if(press(b,x,y,z,bend)){s.pos.x+=bend.x;s.pos.y+=bend.y;s.pos.z+=bend.z}}
   }
   shadow=true
  }
 }
 function apply(changed,quick=false){
  for(const [id,s] of Object.entries(changed.parts||{})){const p=parts.get(id);if(!p)continue;const on=Array.isArray(s)?s[0]:s.on;if(on!==p.on){p.on=on;if(!quick)setTimeout(hear,on?420:620,'down',p.def.mass,stuff(p));if(on)lift(p);p.move=quick?1:0;p.from=p.at.clone();p.fromQ=p.q.clone();shadow=true}p.variant=s.variant??p.variant;p.wear=s.wear??p.wear;p.damage=s.damage||null}
  for(const [id,s] of Object.entries(changed.screws||{})){const f=screws.get(id);if(!f)continue;const [turns,force,torque,good]=s,out=turns<=0||f.part&&!f.part.on
   if(out!==f.out){f.out=out;f.move=quick?1:0;f.from.copy(f.at);f.twist=0}
   if(!quick&&!many){if(good<=0&&f.good>0)hear('snap',f.def.diameter);else if(turns>=f.def.turns!==f.turns>=f.def.turns)hear('seat',f.def.diameter)}
   f.turns=turns;f.clamp=force;f.torque=torque;f.good=good;if(quick||Math.abs(f.shown-turns)>30)f.shown=turns;f.dirty=true}
  for(const [id,v] of Object.entries(changed.adjusters||{})){const a=knobs.get(id);if(a)a.value=v}
  if(changed.dents)dents={list:changed.dents.list||dents.list,mended:changed.dents.mended||{}}
  restyle()
  for(const f of screws.values()){const out=f.turns<=0||f.part&&!f.part.on;if(out!==f.out){f.out=out;f.move=quick?1:0;f.from.copy(f.at)}f.mark=mood(f)[0]}
  moving=dirty=true
 }
 const broken=f=>f.good<=0,locked=f=>!!f&&!broken(f)&&f.torque>=f.def.torque*.04   // a lock holds above a twenty-fifth of its torque
 function mood(f){
  if(f.good<0)return ['bad','Lost'];if(broken(f))return ['bad','Broken'];if(f.out)return ['out','Out']
  if(f.clamp<=0)return ['warn',f.turns<f.def.turns?num(Math.max(0,f.def.turns-f.turns))+' turns to seat':'Loose']
  if(f.good<.999)return ['bad','Stretched'];const r=f.torque/f.def.torque
  return r<.8?['warn','Below target torque']:r>1.2?['warn','Above target torque']:['ok','Tight']
 }

 /* ---------- drawing ---------- */
 const a=V(),b=V(),q=new T.Quaternion(),spin=new T.Quaternion(),scale=V(),ZERO=new T.Matrix4().makeScale(0,0,0),tint=new T.Color()
 let bare=null   // a part drawn as an outline only, because it covers its own selected screw
 const peek=new Set(),visible=p=>!peek.has(p)&&(p.on||p.damage?.kind!=='lost')&&(!isolate||isolate.has(p)),bared=()=>{const o=bare;bare=null;if(o)setPart(o)},unhide=()=>{for(const o of peek){peek.delete(o);setPart(o)}bared();moving=dirty=true}   // at once, as the sight test skips hidden parts
 function setPart(p){
  mat4.compose(p.at,p.q,unit);const show=visible(p)&&p!==bare;if(show!==p.show){p.show=show;shadow=true}for(const [b,id] of p.inst){b.mesh.setMatrixAt(id,mat4);b.mesh.setVisibleAt(id,show)}
 }
 const ease=t=>t*t*(3-2*t)
 function seat(p,o){return o.copy(p.rest).addScaledVector(p.explode,explode*(p.fixed?0:1))}
 function layout(dt){
  // Move whatever is not yet where it belongs. Returns false once everything rests.
  let busy=false;const step=dt*2.2,ex=explodeTo-explode
  if(Math.abs(ex)>.0005){explode+=ex*Math.min(1,dt*9);busy=shadow=true}else explode=explodeTo
  const h=heightTo-height;if(Math.abs(h)>.0005){height+=clamp(h*Math.min(1,dt*3),-.02,.02);busy=shadow=true}else height=heightTo
  car.position.y=height;room.arms.position.y=height+.145;car.updateMatrixWorld()
  for(const p of parts.values()){
   if(p.on||p.damage?.kind==='lost')seat(p,p.goal);else{p.goal.copy(lay(p).at);p.goal.y-=height}
   if(p.move<1){p.move=Math.min(1,p.move+step*.75);const t=ease(p.move);p.at.lerpVectors(p.from,p.goal,t);p.at.y+=Math.sin(t*Math.PI)*.35;busy=shadow=true}else p.at.copy(p.goal)
   setPart(p)
  }
  setPart(shell);for(const f of screws.values())busy=setScrew(f,dt)||busy
  for(const k in inst){inst[k].instanceMatrix.needsUpdate=true;if(inst[k].instanceColor)inst[k].instanceColor.needsUpdate=true}shanks.instanceMatrix.needsUpdate=true
  return busy
 }
 function screwAt(f,o){
  if(f.out){trayAt(f.i,o);o.y-=height;return o}
  o.copy(f.pos).addScaledVector(f.axis,Math.max(0,f.def.turns-Math.min(f.shown,f.def.turns))*f.pitch)
  if(f.part&&explode)o.addScaledVector(f.part.explode,explode).addScaledVector(f.axis,explode*.10)
  return o
 }
 function setScrew(f,dt){
  let busy=false;const gap=f.turns-f.shown
  if(Math.abs(gap)>.002){f.shown+=Math.abs(gap)<.02?gap:gap*Math.min(1,dt*10);busy=true}else f.shown=f.turns
  screwAt(f,a)
  if(f.move<1){f.move=Math.min(1,f.move+dt*2.4);const t=ease(f.move);b.lerpVectors(f.from,a,t);b.y+=Math.sin(t*Math.PI)*.22;a.copy(b);busy=true}
  f.at.copy(a)
  const show=f.out?!isolate:(!f.part||visible(f.part))&&!(xray&&f.part?.panel)
  if(!show||broken(f)&&!f.out&&f.turns<=0){f.mesh.setMatrixAt(f.k,ZERO);shanks.setMatrixAt(f.i,ZERO);return busy}
  q.copy(f.out?q.identity():f.q).multiply(spin.setFromAxisAngle(UP,-f.shown*TAU+f.twist))
  // Heads are drawn on their key size; socket keys are smaller than the head around them.
  const w=f.flats;f.mesh.setMatrixAt(f.k,mat4.compose(a,q,scale.set(w,w,w)))
  const m=f.mark;f.mesh.setColorAt(f.k,tint.set(f.out||m==='ok'||m==='out'?'#ffffff':m==='bad'?'#ff5a48':'#ffb64a'))
  if(f.kind==='nut')shanks.setMatrixAt(f.i,ZERO);else shanks.setMatrixAt(f.i,mat4.compose(a,q,scale.set(f.dia,f.out?Math.min(f.len,TRAY.y*.5):f.len,f.dia)))
  return busy
 }
 function outlinePart(group,p,material){
  let i=0;if(p)for(const g of p.mesh){let m=group.children[i++];if(!m){m=new T.Mesh(g,material);group.add(m)}m.geometry=g;m.material=material;m.visible=true}
  for(;i<group.children.length;i++)group.children[i].visible=false
  if(p){group.position.copy(p.at);group.quaternion.copy(p.q)}group.visible=!!p
 }
 function setXray(on){
  xray=on
  for(const b of batches.values())if(b.panel)ghostly(b,on)
  moving=dirty=true
 }

 /* ---------- camera ---------- */
 const eye={yaw:.75,pitch:.28,dist:5.6,fov:36,at:V(0,1.45,0)},want={...eye,at:V(0,1.45,0)},free={r:0,t:0,b:0};let home=true,measure=true
 // A phone held sideways has room beside the panel but not above it: garage.css uses the same limits.
 const flat=()=>canvas.clientHeight<=520&&canvas.clientWidth>=1.3*canvas.clientHeight,wide=()=>flat()||canvas.clientWidth>760
 // Where an orbit puts the camera, kept inside the room.
 const stand=(e,o)=>{const c=Math.cos(e.pitch)*e.dist;return o.set(clamp(e.at.x+Math.sin(e.yaw)*c,-7.1,7.1),clamp(e.at.y+Math.sin(e.pitch)*e.dist,.12,4.3),clamp(e.at.z+Math.cos(e.yaw)*c,-5.7,5.7))}
 const ANGLES=['yaw','pitch','dist','fov']
 function look(dt){
  const k=1-Math.exp(-dt*11);let d=0
  for(const n of ANGLES){const g=want[n]-eye[n];d+=Math.abs(g);eye[n]+=g*k}
  d+=eye.at.distanceTo(want.at);eye.at.lerp(want.at,k)
  stand(eye,camera.position)
  camera.lookAt(eye.at);for(const p of room.posts){const on=p.userData.side*camera.position.x<.9;if(p.visible!==on){p.visible=on;shadow=true}}room.work.position.copy(camera.position);room.work.position.y+=.25;return d>.0006
 }
 function focus(point,distance,axis){
  want.at.copy(point);want.dist=clamp(distance,.16,7);want.fov=wide()?36:44;home=false
  if(axis&&axis!==UP||axis===UP&&want.pitch<.5){ // look down on the head, slightly off its axis
   want.yaw=Math.atan2(axis.x,axis.z||1e-4)+.45;if(Math.abs(axis.y)>.85)want.yaw=eye.yaw;want.pitch=clamp(Math.asin(clamp(axis.y,-1,1))*.8+(axis.y>-.3?.25:0),-1.2,1.35)
   want.yaw=eye.yaw+((want.yaw-eye.yaw+Math.PI*5)%TAU)-Math.PI
  }dirty=true
 }
 // Look from outside the car, and hide whatever stands between the eye and the subject.
 const focusPart=p=>{const c=p.at.clone().add(p.box.getCenter(V()).applyQuaternion(p.q));focus(c.clone().add(car.position),Math.max(.35,p.radius*3.3*Math.max(1,.8/room_())),p.on?V(c.x*1.4,Math.max(.36,(c.y-.75)*1.7),c.z*.6+.05).normalize():UP);reveal(p,c,p.radius*.6)}
 // A screw that is out is worked on at its hole. Without its part it has none, and stays in the tray.
 const lying=f=>f.out&&!f.part?.on,hole=(f,o)=>f.out&&!lying(f)?o.copy(f.pos).addScaledVector(f.part.explode,explode):o.copy(f.at),up=f=>lying(f)?UP:f.axis
 const focusScrew=f=>{const at=hole(f,V());focus(at.clone().add(car.position),Math.max(.34,f.flats*17),up(f));const open=lying(f)||!f.part||clearest(f);reveal(f.part,at.addScaledVector(up(f),f.flats*.7),f.flats);if(!open){bare=f.part;setPart(bare)}}
 // Of a few places round the axis, stand at the first from which the screw's own part does not cover its head.
 const TRY=[[0,0],[-.9,0],[.6,0],[-.45,.45],[-.45,-.45],[1.2,.3],[-1.9,.3],[1.2,-.4],[-1.9,-.4]]
 function clearest(f){
  const y=want.yaw,p=want.pitch;hole(f,to).addScaledVector(f.axis,f.flats*.7)
  for(const [dy,dp] of TRY){
   want.yaw=y+dy;want.pitch=clamp(p+dp,-1.2,1.35);side.copy(stand(want,from)).sub(car.position).sub(to);const d=side.length();side.divideScalar(d);if(side.dot(f.axis)<.3)continue
   cross.length=0;crossings(f.part,to,side,.0005);if(!cross.some(c=>c[0]<d))return true
  }
  want.yaw=y;want.pitch=p;return false
 }
 // The share of the picture's height that the panels leave free.
 const room_=()=>clamp(Math.min(vw-free.r,vh-free.t-free.b)/vh,.35,1)
 // Stand just far enough away for the whole car to fit in the free area; widen the lens when the room is too small for that.
 const BODY=[];for(const x of [-1.02,1.02])for(const y of [.05,1.28])for(const z of [-2.3,2.3])BODY.push(V(x,y,z))
 function frameCar(){
  want.at.set(0,heightTo+.55,0);want.yaw=wide()?.75:.42;want.pitch=.28;home=true
  const far=Math.min(8.1,5.6/(Math.cos(want.yaw)*Math.cos(want.pitch))),w=(vw-free.r)*.47,h=(vh-free.t-free.b)*.47,cy=Math.cos(want.yaw),sy=Math.sin(want.yaw),cp=Math.cos(want.pitch),sp=Math.sin(want.pitch)
  const fits=(d,lens)=>BODY.every(c=>{const x=c.x,y=c.y-.55,z=c.z,k=lens/(d-(x*sy*cp+y*sp+z*cy*cp));return Math.abs((x*cy-z*sy)*k)<w&&Math.abs((y*cp-(x*sy+z*cy)*sp)*k)<h})
  for(want.fov=wide()?36:44;;want.fov+=2){const lens=vh/2/Math.tan(want.fov*Math.PI/360);for(want.dist=4.6;want.dist<far&&!fits(want.dist,lens);)want.dist+=.1;if(want.dist<far||want.fov>=70)break}
  moving=dirty=true
 }
 function whole(){isolate=null;unhide();explodeTo=0;frameCar()}
 const sight=new T.Raycaster(),from=V(),to=V(),side=V(),rise=V(),found=[]
 function reveal(p,point,size){
  unhide();if(!p||explode>.3)return
  stand(want,from).sub(car.position)
  side.set(Math.cos(want.yaw),0,-Math.sin(want.yaw)).multiplyScalar(size);rise.set(0,size,0);car.updateMatrixWorld()
  for(const [i,j] of [[0,0],[1,0],[-1,0],[0,1],[0,-1]]){
   to.copy(point).addScaledVector(side,i).addScaledVector(rise,j);const d=to.distanceTo(from);sight.set(b.copy(from).add(car.position),to.sub(from).normalize());sight.far=d-(i||j?size*.4:0)-.0005
   for(const m of batches.values()){if(m.panel&&xray)continue;found.length=0;m.mesh.raycast(sight,found);for(const h of found){const o=m.owner[h.batchId];if(o&&o!==p)peek.add(o)}}
  }
  // Large nuts beside the line of sight and small parts at the lens cover the view as well.
  to.copy(point).sub(from);const d=to.length();to.divideScalar(d)
  for(const f of screws.values()){if(!f.part||f.part===p||f.out)continue;b.copy(f.at).sub(from);const t=clamp(b.dot(to),0,d);if(t<d-.02&&b.addScaledVector(to,-t).length()<f.flats*.75+size*t/d)peek.add(f.part)}
  for(const o of parts.values())if(o!==p&&!o.panel&&o.on&&o.radius<.3&&from.distanceTo(b.copy(o.box.min).add(o.box.max).multiplyScalar(.5).applyQuaternion(o.q).add(o.at))<o.radius*.8+.05)peek.add(o)
 }
 let vw=0,vh=0
 function fit(){
  const w=canvas.clientWidth||1280,h=canvas.clientHeight||720;if(w===vw&&h===vh)return
  vw=w;vh=h;measure=true;renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,w*h>9e5?1.5:2));renderer.setSize(w,h,false);dirty=true
 }
 function frameView(){
  // Keep the subject centred in the space the panels leave.
  if(measure){
   measure=false;const p=ui.panel.getBoundingClientRect(),bar=ui.tools.getBoundingClientRect(),top=ui.root.querySelector('.g-top').getBoundingClientRect()
   free.r=wide()?vw-p.left:0;free.t=top.bottom;free.b=vh-Math.min(bar.top,wide()?vh:p.top);free.l=flat()&&!ui.coach.hidden?ui.coach.getBoundingClientRect().right:0;ui.note.style.bottom=wide()&&!flat()?innerHeight-bar.top+10+'px':'';if(flat())free.b+=52;if(home)frameCar()   // the reading stands below the dial
  }
  camera.aspect=vw/vh;camera.fov=eye.fov;camera.setViewOffset(vw,vh,(free.r-(free.l||0))/2,(free.b-free.t)/2,vw,vh);camera.updateProjectionMatrix()
 }

 /* ---------- work ---------- */
 const jobs=[];let running=false,checkLater=0
 function note(t,kind=''){message=t;ui.note.textContent=t;ui.note.className='g-note '+kind;ui.note.hidden=!t;clearTimeout(note.t);if(t)note.t=setTimeout(()=>{ui.note.hidden=true},kind==='bad'?6500:3600)}
 function send(ops,{quiet=false,back=null}={}){return new Promise(done=>{jobs.push({ops,quiet,back,done});run()})}
 async function run(){
  if(running)return;running=true
  while(jobs.length){
   const j=jobs.shift();ui.root.classList.toggle('working',!j.quiet)
   try{
    many=j.ops.length>2;const r=await post(j.ops.length===1?{...j.ops[0]}:{ops:j.ops});apply(r.changed||{})
    if(j.back&&(r.done??1)>0){undo.push(j.back.slice(0,r.done??j.back.length));if(undo.length>200)undo.shift()}
    if(r.error)note(r.error,'bad');else if(r.message&&(!many||/broke|stretch|further/.test(r.message)))note(r.message,r.click?'click':'')
    if(r.click&&j.ops.length<3)click(r.torque||setting);j.done(r)
   }catch(e){note(e.message,'bad');j.done(null)}
   clearTimeout(checkLater);checkLater=setTimeout(check,280)
  }
  running=false;ui.root.classList.remove('working');draw()
 }
 async function check(){try{const old=inspect?.sheet;inspect=(await post({op:'inspect'})).inspect;if(JSON.stringify(old)!==JSON.stringify(inspect.sheet))before=old;draw()}catch(e){note(e.message,'bad')}}
 const hear=(kind,...a)=>{try{noise?.tool?.[kind]?.(...a)}catch{}}
 const stuff=p=>{const t=JSON.stringify(p.def.mesh);return p.panel||/carbon/.test(t)?'carbon':/tyre|hose|rubber|belt/.test(t)?'rubber':/alloy|cast/.test(t)?'alloy':'steel'}
 function click(torque){ // the torque wrench's click
  ui.dial.classList.remove('click');void ui.dial.offsetWidth;ui.dial.classList.add('click');navigator.vibrate?.(18);hear('click',torque)
 }
 const suits=(t,f)=>(t.heads||[]).some(h=>h===f.def.head||headKind(h)===f.kind)&&(!t.sizes?.length||t.sizes.some(s=>Math.abs(s-f.def.size)<.01))
 const strong=(t,n)=>!t.maxTorque||t.maxTorque>=n
 function pickTool(f,force=0){
  // Reach for a tool that fits this head and can hold the torque.
  if(suits(tool,f)&&strong(tool,force)&&drivers[tool.id]!=='hand')return tool
  const fits=tools.filter(t=>suits(t,f)&&drivers[t.id]!=='hand'),good=fits.filter(t=>strong(t,force)),order=['ratchet','driver','spanner','bar','gun','torque'];good.sort((x,y)=>order.indexOf(drivers[x.id])-order.indexOf(drivers[y.id]))
  return good[0]||fits.sort((x,y)=>(y.maxTorque||0)-(x.maxTorque||0))[0]||tool
 }
 const wrench=f=>tools.filter(t=>drivers[t.id]==='torque'&&suits(t,f)&&strong(t,f.def.torque)).sort((x,y)=>x.maxTorque-y.maxTorque)[0]||pickTool(f,f.def.torque)
 const outOps=f=>f.out||broken(f)?[]:[{op:'turn',id:f.id,tool:pickTool(f,f.torque).id,turns:-(f.turns+.5)}]
 // An over-tight screw is slackened first, as a wrench only adds torque.
 const tighten=f=>f.torque>f.def.torque*1.05?[{op:'turn',id:f.id,tool:pickTool(f,f.torque).id,turns:-.3},...inOps(f)]:inOps(f)
 const inOps=f=>[{op:'torque',id:f.id,tool:wrench(f).id,target:f.def.torque}]
 const undoScrew=f=>f.out?{op:'turn',id:f.id,tool:pickTool(f,f.def.torque).id,turns:-(f.def.turns+3)}:f.clamp>0?{op:'torque',id:f.id,tool:wrench(f).id,target:+f.torque.toFixed(2)}:{op:'turn',id:f.id,tool:pickTool(f).id,turns:0,to:f.turns}
 const slacken=f=>({op:'turn',id:f.id,tool:pickTool(f,f.torque).id,turns:-Math.max(.4,f.turns-f.def.turns+.3)})
 // Set an adjuster, with its lock opened before and closed again after when it is tight.
 const unlocked=(a,value)=>{const f=a.lock&&screws.get(a.lock),set={op:'adjust',id:a.id,value};return locked(f)?[slacken(f),set,{op:'torque',id:f.id,tool:wrench(f).id,target:+f.torque.toFixed(2)}]:[set]}
 async function goBack(){
  const ops=undo.pop();if(!ops)return note('Nothing to undo')
  const r=await send(ops.slice().reverse().flatMap(o=>{
   if(o.to!==undefined)return [{op:'turn',id:o.id,tool:o.tool,turns:o.to-screws.get(o.id).turns}]
   if(o.op==='torque'){const f=screws.get(o.id);return f.torque>o.target*1.01?[slacken(f),o]:[o]}
   return o.op==='adjust'?unlocked(knobs.get(o.id),o.value):[o]}));if(r&&!r.error)note('Undone')
 }
 // Everything that holds this part, outermost first.
 function above(p,seen=new Set()){for(const x of parts.values())if(x.on&&!seen.has(x)&&x.def.needs?.includes(p.id)){seen.add(x);above(x,seen)}return seen}
 const loosenAll=p=>p.screws.filter(f=>!f.out&&!broken(f))
 async function bulk(p,out){
  const list=out?loosenAll(p):p.screws.filter(f=>mood(f)[0]!=='ok'&&!broken(f));if(!list.length)return note(out?'No screws are left in this part':'Every screw is at its torque')
  await send(list.flatMap(out?outOps:tighten),{back:list.map(undoScrew)})
 }
 const order=(set,next)=>{const out=[],seen=new Set(),go=p=>{if(seen.has(p)||!set.has(p))return;seen.add(p);next(p).forEach(go);out.push(p)};set.forEach(go);return out}
 const kids=p=>[...parts.values()].filter(x=>x.on&&x.def.needs?.includes(p.id)),needs=p=>(p.def.needs||[]).map(id=>parts.get(id)).filter(Boolean)
 async function takeOff(p){
  // Leaves first: whatever sits on this part comes off before it.
  const list=order(new Set([p,...above(p)]),kids),ops=[],back=[]
  for(const x of list){for(const f of loosenAll(x)){ops.push(...outOps(f));back.push(undoScrew(f))}ops.push({op:'remove',id:x.id});back.push({op:'fit',id:x.id,...(x.variant?{variant:x.variant}:{})})}
  unhide();const r=await send(ops,{back});if(r&&!r.error)note(list.length>1?list.length+' parts are off. Undo puts them back as they were':p.def.name+' is off')
  if(!p.on)focusPart({...p,at:lay(p).at.clone().setY(lay(p).at.y-height)})
 }
 function under(p,seen=new Set()){for(const x of needs(p))if(!x.on&&!seen.has(x)){seen.add(x);under(x,seen)}return seen}
 async function putOn(p,variant){
  const list=order(new Set([p,...under(p)]),needs)
  const r=await send(list.map(x=>({op:'fit',id:x.id,...(x===p&&variant?{variant}:{})})),{back:list.map(x=>({op:'remove',id:x.id}))});if(r&&!r.error&&p.on)focusPart({...p,at:p.rest})
 }
 // What is still to do on the whole car, in one step each.
 const ruined=p=>!!p.damage&&p.damage.kind!=='repaired'
 const slackOnes=()=>[...screws.values()].filter(f=>f.part?.on&&!broken(f)&&mood(f)[0]!=='ok'&&mood(f)[1]!=='Stretched')
 async function fitAll(){
  // After a crash a part can be missing while one that sits on it is still there. That one comes off first and goes back on.
  const gone=[...parts.values()].filter(p=>!p.on),over=order(new Set(gone.flatMap(p=>[...above(p)])),kids),list=order(new Set([...gone,...over]),needs),ops=[],again=[]
  for(const x of over){for(const f of loosenAll(x)){again.push([f,f.torque]);ops.push(...outOps(f))}ops.push({op:'remove',id:x.id})}
  for(const x of list)ops.push({op:'fit',id:x.id,...(ruined(x)?{variant:x.variant||x.def.default,new:true}:{})})
  for(const [f,torque] of again)if(torque>0)ops.push({op:'torque',id:f.id,tool:wrench(f).id,target:+torque.toFixed(2)})
  const r=await send(ops,{back:over.length||gone.some(ruined)?null:gone.length?list.map(x=>({op:'remove',id:x.id})):null})
  if(r&&!r.error){const n=slackOnes().length;note(plural(gone.length,'part')+' fitted.'+(n?' '+plural(n,'screw')+' to torque':''))}
 }
 async function torqueAll(){const list=slackOnes();const r=await send(list.flatMap(tighten),{back:list.map(undoScrew)});if(r&&!r.error)note(plural(list.length,'screw')+' tightened to the specified torque')}
 function todo(){
  const off=[...parts.values()].filter(p=>!p.on).length,n=slackOnes().length,hurt=[...parts.values()].some(ruined)||[...screws.values()].some(broken)
  return off||n||hurt?el('div',{class:'g-row'},hurt?button('Have the crew repair the car',()=>job({op:'service',scope:'all'}),{class:'g-main'}):null,off?button(off>1?'Fit all '+off+' missing parts':'Fit the missing part',fitAll):null,n?button('Torque '+plural(n,'screw'),torqueAll):null):null
 }
 // Another version on the car: off with everything in the way, in with the new one, and all back as it was.
 async function swap(p,variant){
  const list=order(new Set([p,...above(p)]),kids),ops=[],old=p.variant
  for(const x of list){for(const f of loosenAll(x))ops.push(...outOps(f));ops.push({op:'remove',id:x.id})}
  const refit=v=>list.slice().reverse().flatMap(x=>[{op:'fit',id:x.id,...(x===p?{variant:v}:{})},...x.screws.filter(f=>f.clamp>0).map(f=>({op:'torque',id:f.id,tool:wrench(f).id,target:+f.torque.toFixed(2)}))])
  const back=[...ops,...refit(old)].reverse(),r=await send([...ops,...refit(variant)]);if(!r||r.error)return false;undo.push(back);note(p.def.name+': '+nameOf(p,variant)+' fitted');return true
 }
 const SIDES=[[/(^|[_.\-])fl(?=$|[_.\-])/,'fr'],[/(^|[_.\-])fr(?=$|[_.\-])/,'fl'],[/(^|[_.\-])rl(?=$|[_.\-])/,'rr'],[/(^|[_.\-])rr(?=$|[_.\-])/,'rl'],[/(^|[_.\-])l(?=$|[_.\-])/,'r'],[/(^|[_.\-])r(?=$|[_.\-])/,'l'],[/(^|[_.\-])left(?=$|[_.\-])/,'right'],[/(^|[_.\-])right(?=$|[_.\-])/,'left']]
 const twin=(id,map)=>{for(const [r,to] of SIDES)if(r.test(id)){const k=id.replace(r,(m,x)=>x+to);if(map.has(k))return map.get(k)}return null}
 async function mirror(p){
  const first=twin(p.id,parts);if(first?.on&&first.variant!==p.variant&&!await swap(first,p.variant))return
  const t=twin(p.id,parts);if(!t)return note('This part has no twin on the other side')
  if(!t.on)return note('Fit '+t.def.name.toLowerCase()+' first','bad')
  const ops=[],back=[]
  for(const a of p.knobs){const o=twin(a.id,knobs);if(!o||o.value===a.value)continue
   ops.push(...unlocked(o,a.value))
   back.push({op:'adjust',id:o.id,value:o.value})}
  for(const f of p.screws){const o=twin(f.id,screws);if(o&&f.clamp>0&&Math.abs(o.torque-f.torque)>f.def.torque*.03){if(o.torque>f.torque)ops.push(slacken(o));ops.push({op:'torque',id:o.id,tool:wrench(o).id,target:+f.torque.toFixed(2)});back.push(undoScrew(o))}}
  if(!ops.length)return note(first.def.name+' matches')
  const r=await send(ops);if(r&&!r.error){undo.push(back);note(t.def.name+' now matches')}
 }
 async function setKnob(a,value){
  const d=a.def;value=clamp(d.min+Math.round((value-d.min)/(d.step||1))*(d.step||1),d.min,d.max);value=+value.toFixed(6);if(value===a.value)return
  await send([{op:'adjust',id:a.id,value}],{quiet:true,back:[{op:'adjust',id:a.id,value:a.value}]})
 }
 // Turning by hand: movement collects here and goes to the server a few times a second.
 let inHand=-1;const using=()=>mode==='turn'||clock<inHand   // the tool shows only while it turns, so the head stays in view
 let owed=0,sending=false,stop=0,turnedFrom=null
 async function turnBy(n){
  const f=screw;if(!f)return
  if(broken(f))return note('This screw is '+(f.good<0?'lost':'broken')+'. Fit a new one','bad')
  if(!suits(tool,f)&&drivers[tool.id]!=='hand'){tool=pickTool(f);drawTools();note(tool.name+' fits this head')}
  if(stop&&Math.sign(n)===stop)return
  turnedFrom??={f,back:undoScrew(f)};owed+=n;chatter(n);swing+=n*TAU;inHand=clock+.9;dirty=true;if(sending)return;sending=true
  while(Math.abs(owed)>.004&&screw===f){
   const n=owed;owed=0;const wrenching=drivers[tool.id]==='torque'&&n>0&&f.turns+n>f.def.turns
   const r=await send([wrenching&&f.torque+n*f.def.clampPerTurn*f.def.nut*metre(f.def.diameter)>=setting?{op:'torque',id:f.id,tool:tool.id,target:setting}:{op:'turn',id:f.id,tool:tool.id,turns:n}],{quiet:true})
   if(!r||r.click||r.error){stop=Math.sign(n);owed=0;break}
  }
  sending=false
 }
 let notch=0,heard=0
 function chatter(n){ // the ratchet's pawl on the way, the thread under load
  notch+=Math.abs(n);const now=performance.now();if(notch<1/36||now-heard<28)return;const rate=notch*1000/clamp(now-heard,28,300);notch=0;heard=now
  const load=clamp(screw.torque/screw.def.torque,0,1),k=drivers[tool.id];if(k==='ratchet'||k==='torque')hear('ratchet',.25+.5*load);hear('thread',rate,load)
 }
 function endTurn(){stop=0;if(turnedFrom&&turnedFrom.f.turns!==turnedFrom.back.to)undo.push([turnedFrom.back]);turnedFrom=null;ui.dial.classList.remove('grab')}

 /* ---------- selection ---------- */
 function select(p,{keep=false,go=false}={}){
  if(p?.fixed)p=null
  if(selected!==p)knob=null;if(p!==bare)bared();if(!p)unhide();selected=p;if(!keep)screw=null;if(p){tab='part';if(p.screws.length===0&&!p.knobs.length)knob=null}
  if(go&&p)focusPart(p);moving=dirty=true;draw()
 }
 function selectScrew(f,go=true){
  screw=f;knob=null;owed=0;endTurn();if(f){if(f.part)select(f.part,{keep:true});tool=pickTool(f,f.torque);setting=f.def.torque;if(go)focusScrew(f);drawTools()}
  moving=dirty=true;draw()
 }
 function selectKnob(a,go=true){screw=null;knob=a;if(a){if(go)focus((a.part?.on?a.pos.clone():a.part.at.clone()).add(car.position),.7,a.part?.on?V(a.pos.x*1.2,.4,a.pos.z*.5+.05).normalize():UP);if(a.part)reveal(a.part,a.part.on?a.pos:a.part.at,.02)}dirty=true;draw()}
 const isolateTo=set=>{isolate=set&&set.size?set:null;moving=dirty=true;draw()}

 /* ---------- picking ---------- */
 const ray=new T.Raycaster(),ndc=new T.Vector2(),hits=[],proj=V();let px=0,py=0,ask=false
 function pick(x,y,touch){
  ndc.set(x/vw*2-1,1-y/vh*2);ray.setFromCamera(ndc,camera);let best=null,far=Infinity
  for(const b of batches.values()){if(b.panel&&xray)continue;hits.length=0;b.mesh.raycast(ray,hits);for(const h of hits)if(h.distance<far){const o=b.owner[h.batchId];if(o&&visible(o)){far=h.distance;best=o}}}
  // Screws are small, so compare on screen and only accept those in front.
  let f=null,score=touch?26:15
  for(const s of screws.values()){
   if(s.out?isolate:s.part&&!visible(s.part)||xray&&s.part?.panel)continue
   proj.copy(s.at).add(car.position);const d=proj.distanceTo(camera.position);if(d>far+.05+s.flats||d>3.4)continue
   if(!s.out&&b.copy(camera.position).sub(proj).dot(s.axis)<-.3*d)continue
   proj.project(camera);const r=s.flats/d*vh/(2*Math.tan(camera.fov*Math.PI/360)),e=Math.hypot((proj.x+1)/2*vw-x,(1-proj.y)/2*vh-y)-r*.8;if(e<score&&(r>2.2)){score=e;f=s}
  }
  return {part:best?.fixed?null:best,screw:f}
 }

 /* ---------- interface ---------- */
 const touch=matchMedia('(pointer:coarse)').matches,ui=buildUI()
 function buildUI(){
  const u={};host.replaceChildren(u.root=el('div',{class:'g-root'},
   el('header',{class:'g-top'},u.back=el('button',{class:'g-back',text:'Done',onclick:close}),el('h2',{text:'Garage'}),u.ready=el('button',{class:'g-ready',onclick:()=>{tab='car';open_();draw()}}),u.undo=el('button',{text:'Undo',onclick:goBack}),
    el('div',{class:'g-view'},el('label',{class:'g-explode'},el('span',{text:'Explode'}),u.explode=el('input',{type:'range',min:0,max:1,step:.01,value:0,'aria-label':'Explode the car',oninput:e=>{explodeTo=+e.target.value;moving=dirty=true}})),
     u.xray=el('button',{text:'See through body','aria-pressed':'false',onclick:()=>{setXray(!xray);u.xray.setAttribute('aria-pressed',xray)}}),
     u.lift=el('button',{text:'Lower car',onclick:()=>{heightTo=heightTo?LOW:HIGH;want.at.y+=heightTo?HIGH:-HIGH;u.lift.textContent=heightTo?'Lower car':'Raise car';moving=dirty=true}}),
     el('button',{text:'Whole car',onclick:()=>{u.explode.value=0;whole();select(null)}}))),
   u.panel=el('aside',{class:'g-panel','aria-label':'Workbench'},u.handle=el('button',{class:'g-handle','aria-label':'Show or hide the panel',onclick:()=>{u.panel.classList.toggle('down');measure=dirty=true}}),
    el('div',{class:'g-tabs',role:'tablist'},...[['part','Part'],['parts','All parts'],['car','Car and builds'],['order','Order']].map(([id,t])=>u['tab_'+id]=el('button',{role:'tab',text:t,onclick:()=>{tab=id;draw()}}))),u.body=el('div',{tabindex:-1,class:'g-body',role:'tabpanel'})),
   u.tools=el('div',{class:'g-tools',role:'toolbar','aria-label':'Tools'}),
   u.dial=el('div',{class:'g-dial',role:'slider',tabindex:0,'aria-label':'Turn the screw','aria-valuemin':0,hidden:true}),
   u.coach=el('section',{class:'g-coach','aria-label':'Short start','aria-live':'polite',hidden:true}),u.tip=el('div',{class:'g-tip',hidden:true}),u.note=el('div',{class:'g-note',role:'status','aria-live':'polite',hidden:true})))
  u.dial.innerHTML='<svg viewBox="-80 -80 160 160" aria-hidden="true"><circle r="78" class="hit"/><circle r="64" class="t"/><path class="s"/><path class="v"/><path class="m"/><g class="h"><circle r="11" cy="-64"/><path d="M-4 -67l4 -4 4 4M-4 -61l4 4 4 -4" transform="rotate(90 0 -64)"/></g></svg><p><strong></strong><span></span></p>'
  u.arc=u.dial.querySelector('.v');u.spec=u.dial.querySelector('.s');u.mark=u.dial.querySelector('.m');u.knob=u.dial.querySelector('.h');u.big=u.dial.querySelector('strong');u.small=u.dial.querySelector('span')
  return u
 }
 const panelUp=()=>!ui.panel.classList.contains('down'),open_=()=>{ui.panel.classList.remove('down');measure=dirty=true}
 ui.panel.addEventListener('transitionend',()=>{measure=dirty=true})
 function drawTools(){
  ui.tools.replaceChildren(...tools.flatMap(t=>{const on=t===tool,k=drivers[t.id];return [el('button',{'aria-pressed':on,class:screw&&!suits(t,screw)?'g-idle':'',title:t.maxTorque?'Up to '+num(t.maxTorque)+' N·m':t.name,onclick:()=>{tool=t;dirty=true;drawTools();if(k==='gauge'){tab='car';open_();draw()}}},el('b',{text:t.name.replace(' N m',' N·m')}),t.maxTorque&&!/N[ ·]m/.test(t.name)?el('small',{text:'to '+num(t.maxTorque)+' N·m'}):null),on&&k==='torque'?el('label',{class:'g-set'},el('span',{text:'Clicks at'}),el('input',{type:'number',min:1,max:tool.maxTorque||900,step:1,value:num(setting),'aria-label':'Torque setting in newton metres',onchange:e=>{setting=clamp(+e.target.value||1,1,tool.maxTorque||900);e.target.value=setting;dirty=true;drawDial()}}),el('span',{text:'N·m'})):null].filter(Boolean)}))
  const on=ui.tools.querySelector('[aria-pressed=true]');if(on)ui.tools.scrollLeft=on.offsetLeft-40
  measure=dirty=true
 }
 const button=(t,f,o={})=>el('button',{text:t,onclick:f,...o})
 const chip=([k,t])=>el('span',{class:'g-chip '+k,text:t})
 const partLink=p=>el('button',{class:'g-link',text:p.def.name,onclick:()=>select(p,{go:true})})
 function partPanel(){
  const p=selected
  if(!p)return [el('h3',{text:'Pick a part'}),el('p',{class:'g-soft',text:touch?'Tap a part or a screw on the car. Drag to look around, pinch to zoom, and use two fingers to move sideways.':'Click a part or a screw on the car. Drag to look around, scroll to zoom, and hold Shift to move sideways.'}),
   el('p',{class:'g-soft',text:'To reach the mechanical parts, take a panel off or see through the body.'}),el('div',{class:'g-list'},...book.groups.map(groupRow)),...problems(6),coach?null:button('Show the short start',startCoach)]
  const d=p.def,over=[...above(p)].filter(x=>x!==p),missing=(d.needs||[]).map(id=>parts.get(id)).filter(x=>x&&!x.on),left=loosenAll(p).length,vs=d.variants||[]
  const out=[el('div',{class:'g-head'},el('p',{class:'g-soft',text:names.get(d.group)||d.group}),el('h3',{text:d.name}),el('p',{class:'g-soft',text:num(vs.find(v=>v.id===(p.variant||d.default))?.mass??d.mass,2)+' kg'+(p.on?'':p.damage?.kind==='lost'?' · lost':' · on the floor')+(wearText(p))})),
   el('div',{class:'g-row'},button('Look closer',()=>focusPart(p)),button(isolate||peek.size||bare?'Show all':'Isolate',()=>{if(peek.size||bare){unhide();moving=dirty=true;draw()}else isolateTo(isolate?null:new Set([p]))}),twin(p.id,parts)?button('Copy to other side',()=>mirror(p)):null)]
  out.push(harmRow(p))
  if(p.on){
   const all=left+over.reduce((n,x)=>n+loosenAll(x).length,0),s=all===1?'':'s'
   if(over.length)out.push(el('p',{class:'g-block'},'Held by ',...over.slice(0,4).flatMap((x,i)=>[i?', ':'',partLink(x)]),over.length>4?' and '+(over.length-4)+' more':''))
   out.push(button(over.length?`Take off with ${over.length} part${over.length>1?'s':''} and ${all} screw${s}`:left?`Undo ${left} screw${s} and take off`:'Take off',()=>takeOff(p),{class:over.length?'':'g-main'}))
  }else{
   if(missing.length)out.push(el('p',{class:'g-block'},'Sits on ',...missing.slice(0,4).flatMap((x,i)=>[i?', ':'',partLink(x)]),', which '+(missing.length>1?'are':'is')+' off'))
   const n=under(p).size;out.push(button(n?`Fit with ${n} part${n>1?'s':''} under it`:'Fit',()=>putOn(p),{class:n?'':'g-main'}))
  }
  if(vs.length>1)out.push(el('h4',{text:'Versions'}),el('div',{class:'g-list'},...vs.map(v=>{const on=(p.variant||d.default)===v.id;return el('div',{class:'g-item'},el('div',{},el('b',{text:v.name}),el('small',{text:num(v.mass,2)+' kg'+(v.note?' · '+v.note:'')})),p.on?on?chip(['ok','Fitted']):button('Change',()=>swap(p,v.id),{'aria-label':'Change to '+v.name}):button(missing.length?'Blocked':'Fit',()=>putOn(p,v.id),{disabled:missing.length>0}))})),
   p.on&&over.length?el('p',{class:'g-soft',text:'A change takes off '+(over.length>1?'the '+over.length+' parts':'the part')+' in the way and puts '+(over.length>1?'them':'it')+' back at the same torque.'}):null,wanted(p)?el('p',{class:'g-block',text:'The order asks for '+nameOf(p,wanted(p))+'.'}):null)
  if(p.knobs.length)out.push(el('h4',{text:'Adjust'}),...p.knobs.map(knobRow),measured(p))
  if(screw?.part===p){const f=screw,m=mood(f),joint=inspect?.sheet?.joint_forces?.[f.def.joint];out.push(el('div',{class:'g-screw'},el('div',{class:'g-item'},el('b',{text:f.def.name}),chip(m)),el('p',{class:'g-soft',text:`${f.def.thread}, grade ${f.def.grade}, ${f.def.length} mm. Specified torque ${num(f.def.torque)} N·m.`+(f.def.lock&&f.def.lock!=='none'?' Lock: '+say(f.def.lock).toLowerCase()+'.':' No thread lock.')+(joint?' Joint clamp '+num(joint[0]/1000,1)+' kN. The faces start to slide at '+num(joint[1]/1000,1)+' kN of sideways force.':'')}),effect(f)?el('p',{class:'g-block',text:effect(f)}):null,
   el('div',{class:'g-row'},broken(f)?button('Fit a new one',()=>send([{op:'fit',id:f.id}])):null,!broken(f)&&!f.out?button('Take out',()=>send(outOps(f),{back:[undoScrew(f)]})):null,!broken(f)&&p.on?button('Torque to spec',()=>send(tighten(f),{back:[undoScrew(f)]}),{disabled:m[0]==='ok'}):null)))}
  if(p.screws.length){
   const dead=p.screws.filter(broken);if(dead.length&&p.on)out.push(button(`Replace ${dead.length} broken or lost screw${dead.length>1?'s':''}`,()=>send(dead.map(f=>({op:'fit',id:f.id})))))
   out.push(el('h4',{text:'Screws'}),el('div',{class:'g-row'},button('Take all out',()=>bulk(p,true),{disabled:!left}),button('Torque all to spec',()=>bulk(p,false),{disabled:!p.on})),
    el('div',{class:'g-list'},...p.screws.map(f=>el('button',{class:'g-item'+(f===screw?' on':''),'data-screw':f.id,onclick:()=>selectScrew(f)},el('div',{},el('b',{text:f.def.name}),el('small',{text:f.def.thread+' · '+bit(f)+' · '+(f.clamp>0?num(f.torque)+' of ':'')+num(f.def.torque)+' N·m'})),chip(mood(f))))))
  }
  return out
 }
 // What this screw does to the car as it is now, in the words of the last inspection.
 const effect=f=>inspect?.problems.find(x=>x.effect&&x.screws?.includes(f.id))?.effect
 const bit=f=>f.kind==='torx'?'T'+f.def.size:f.kind==='cross'?'PH'+f.def.size:f.def.size+' mm '+(f.kind==='socket'?'hex key':f.kind)
 const harm=p=>{const d=p.damage;return !d?null:d.kind==='repaired'?['warn','Repaired']:['bad',say(d.kind)]}
 // Damage from the last race, and what can be done about it.
 function harmRow(p){
  const h=harm(p),worn=p.wear>.05,limp=p.damage&&p.damage.kind!=='repaired';if(!h&&!worn)return null
  return el('div',{class:'g-harm'+(limp?' bad':'')},h?el('p',{},chip([h[0],p.damage.text||h[1]])):el('p',{text:'This part is '+Math.round(p.wear*100)+'% worn.'}),
   el('div',{class:'g-row'},limp&&/bent|cracked/.test(p.damage.kind)?p.on&&!/^(tub|subframe_front|subframe_rear)$/.test(p.id)?el('span',{class:'g-soft',text:'It can be repaired once it is off the car.'}):button('Repair',()=>send([{op:'repair',id:p.id}])):null,p.on?button('Have a new one fitted',()=>job({op:'service',scope:p.id,limit:.01})):button('Fit a new one',()=>send([{op:'fit',id:p.id,variant:p.variant||p.def.default,new:true}],{back:[{op:'remove',id:p.id}]}))))
 }
 // The workshop does a whole job. Its steps cannot be undone one by one, so the undo list starts again.
 let done=null
 async function job(op){
  unhide();if(op.op==='build')note('The crew is at work');const r=await send([op]);if(!r||r.error)return false
  if(op.scope==='all'||op.op==='build')whole();undo.length=0;if(op.op==='build'){screw=knob=null;endTurn();if(coach)endCoach()}done=r.work?{work:r.work,seconds:r.seconds}:null;if(done){note(r.work.length?'The workshop finished in '+span(r.seconds):'Nothing needed doing');if(r.work.length>3)tab='car'}draw();return true
 }
 const sure=(text,ask,f)=>button(text,e=>{const b=e.target;if(b.dataset.sure)f();else{b.dataset.sure=1;b.textContent=ask;setTimeout(()=>{delete b.dataset.sure;b.textContent=text},3500)}})
 const wearText=p=>typeof p.wear==='number'&&p.wear>.005?' · '+Math.round(p.wear*100)+'% worn':''
 function knobRow(a){
  const d=a.def,lock=a.lock&&screws.get(a.lock),tight=locked(lock),off=!a.part?.on,frozen=tight,digits=Math.min(2,(String(d.step||1).split('.')[1]||'').length)
  const step=n=>setKnob(a,a.value+n*(d.step||1)),range=el('input',{type:'range',min:d.min,max:d.max,step:d.step||1,value:a.value,disabled:frozen,'aria-label':d.name,'data-knob':a.id,oninput:e=>{val.textContent=show(+e.target.value)},onchange:e=>setKnob(a,+e.target.value)})
  const show=v=>num(v,Math.max(digits,0)).replace('-','−')+units(d,v),val=el('strong',{text:show(a.value)})
  return el('div',{class:'g-knob'+(a===knob?' on':'')},el('div',{class:'g-item'},el('button',{class:'g-link',text:d.name,onclick:()=>selectKnob(a)}),val),
   el('div',{class:'g-turn'},button('–',()=>step(-1),{disabled:frozen||a.value<=d.min,'aria-label':'Less: '+d.name}),range,button('+',()=>step(1),{disabled:frozen||a.value>=d.max,'aria-label':'More: '+d.name})),
   lock&&!off?el('p',{class:tight?'g-lock':'g-lock free'},el('button',{class:'g-link',text:lock.def.name,onclick:()=>selectScrew(lock)}),tight?' is tight. ':a.def.kind==='thread'?' is loose. This setting creeps while you drive. ':' is loose. ',button(tight?'Loosen it':'Tighten it',()=>send(tight?[{op:'turn',id:lock.id,tool:pickTool(lock,lock.torque).id,turns:-Math.max(.5,lock.turns-lock.def.turns+.35)}]:inOps(lock),{back:[undoScrew(lock)]}))):null,off&&!frozen?el('p',{class:'g-soft',text:'Off the car'}):null,task?.set.has(a.id)&&Math.abs(task.set.get(a.id)-a.value)>1e-6?el('p',{class:'g-lock'},'The order asks for '+show(task.set.get(a.id))+'. ',button('Set it',()=>send(unlocked(a,task.set.get(a.id)),{back:unlocked(a,a.value)}))):null)
 }
 function problems(max=99){
  const list=inspect?.problems||[];if(!inspect)return []
  return [el('h4',{text:list.length?'Problems':'No problems found'}),todo(),el('ul',{class:'g-problems'},...list.filter((x,i)=>list.findIndex(y=>y.text===x.text&&y.part===x.part)===i).slice(0,max).map(x=>{const t=typeof x==='string'?x:x.text||x.message||JSON.stringify(x),id=x.part||x.screw||x.id,p=parts.get(id),f=screws.get(id);return el('li',{},p||f?el('button',{class:'g-link',text:t,onclick:()=>f?selectScrew(f):select(p,{go:true})}):t,x.effect?el('small',{text:x.effect}):null)})),
   list.length>max?button('All '+list.length+' problems',()=>{tab='car';draw()}):null]
 }
 const CORNERS=[['corner_weight','Weight','kg'],['camber','Camber','°',1,2],['toe','Toe-in','°',1,2],['caster','Caster','°',1,1]]
 const FINE=[['camber_gain','Camber gain','°/mm',1,3],['bump_steer','Bump steer','°/mm',1,4],['motion_ratio','Motion ratio','',1,2],['wheel_rate','Wheel rate','N/mm',1e-3],['spring_load','Spring load','N'],['frequency','Ride frequency','Hz',1,2],['kingpin','Kingpin angle','°',1,1],['scrub','Scrub radius','mm',1e3],['trail','Trail','mm',1e3],['tyre_rate','Tyre rate','N/mm',1e-3]]
 // What an adjuster changes on the car, as measured, with the reading before the last change.
 const units=(d,v)=>d.unit&&d.unit!=='-'?' '+({deg:'°',C:'°C',l:'L',ml:'mL',turn:Math.abs(v)===1?'turn':'turns',click:v===1?'click':'clicks'}[d.unit]||d.unit):''
 const EFFECT=[[/^(length_|shim_|spacer_tie)/,['camber','toe','caster','bump_steer','corner_weight']],[/^(perch|arb_link|droop|packer)/,['corner_weight','ride','cross_share','camber']],[/^arb_/,['roll_share']],[/^(balance_bar|pedal|brake_)/,['brake_front']],[/^(wing|splitter|canard|diffuser|skirt|gurney)/,['downforce','drag_area']],[/^spacer\./,['track','scrub']],[/^(battery|ballast|seat|fuel$)/,['total_mass','corner_weight','front_share','cross_share']],[/^(map_boost|map_mix|map_ign|cam_|wastegate|plug)/,['power_kw','torque_nm']]]
 const READ={camber:['Camber','°',1,2],toe:['Toe-in','°',1,3],caster:['Caster','°',1,2],bump_steer:['Bump steer','°/mm',1,4],corner_weight:['Weight on this wheel','kg',1,1],cross_share:['Cross weight','%',100,2],roll_share:['Roll stiffness at front','%',100,1],brake_front:['Brake force at front','%',100,1],drag_area:['Drag area','m²',1,3],scrub:['Scrub radius','mm',1e3,1],total_mass:['Mass','kg',1,1],front_share:['Weight on front','%',100,2],power_kw:['Power','kW',1,1],torque_nm:['Torque','N·m',1,1],ride_front:['Front ride height','mm',1e3,1],ride_rear:['Rear ride height','mm',1e3,1]}
 let before=null
 function measured(p){
  const s=inspect?.sheet,keys=new Set();if(!s||!p.knobs.length||!p.on)return null
  for(const k of p.knobs)for(const [r,l] of EFFECT)if(r.test(k.id))l.forEach(x=>keys.add(x))
  const c=['fl','fr','rl','rr'].indexOf(p.id.split('.')[1]),rows=[],add=(name,k,i,u,m,d)=>{const x=Array.isArray(s[k])?s[k][i]:s[k];if(typeof x!=='number')return;const o=before&&(Array.isArray(before[k])?before[k][i]:before[k]),now=num(x*m,d),was=typeof o==='number'?num(o*m,d):now;rows.push(el('dt',{text:name}),el('dd',{},now+' '+u,was!==now?el('small',{text:' was '+was}):null))}
  for(const k of keys){
   if(k==='ride')for(const x of c<0?['ride_front','ride_rear']:[c<2?'ride_front':'ride_rear'])add(READ[x][0],x,0,...READ[x].slice(1))
   else if(k==='downforce'||k==='track')['Front','Rear'].forEach((n,i)=>{if(c<0||c>>1===i)k==='track'?add(n+' track','track',i,'mm',1e3,0):add(n+' downforce at 250 km/h','downforce_250',i,'N',1,0)})
   else if(Array.isArray(s[k])&&c<0)['front left','front right','rear left','rear right'].forEach((n,i)=>add(READ[k][0].replace('this wheel',n),k,i,...READ[k].slice(1)))
   else add(READ[k][0],k,c,...READ[k].slice(1))
  }
  return rows.length?el('div',{},el('h4',{text:'Measured'}),el('dl',{class:'g-facts'},...rows)):null
 }
 function carPanel(){
  if(!inspect)return [el('p',{class:'g-soft',text:'Measuring'})]
  const out=problems(),used=new Set(),sheet=inspect.sheet||{},value=(k,i,m,d)=>{const v=sheet[k];used.add(k);const x=Array.isArray(v)?v[i]:v;return typeof x==='number'&&isFinite(x)?num(x*m,d):'–'}
  const table=(head,rows)=>el('div',{class:'g-table'},el('table',{},el('thead',{},el('tr',{},el('th',{}),...head.map(h=>el('th',{scope:'col',text:h})))),el('tbody',{},...rows.map(([n,...v])=>el('tr',{},el('th',{scope:'row',text:n}),...v.map(x=>el('td',{text:x})))))))
  const corner=l=>l.filter(([k])=>k in sheet).map(([k,n,u,m=1,d=0])=>[n+(u?' ('+u+')':''),...[0,1,2,3].map(i=>value(k,i,m,d))])
  const facts=l=>{const o=el('dl',{class:'g-facts'});for(const [n,v] of l)o.append(el('dt',{text:n}),el('dd',{text:v}));return o}
  const whole=l=>facts(l.filter(([k])=>k in sheet).map(([k,n,u,m=1,d=0,i=0])=>[n,value(k,i,m,d)+(u?' '+u:'')]))
  const axle=l=>l.filter(([,k])=>k in sheet).map(([n,k,k2,m=1,d=0])=>[n,value(k,0,m,d),k2?value(k2,0,m,d):value(k,1,m,d)])
  if(Object.keys(sheet).length)out.push(el('h4',{text:'Each corner'}),table(['FL','FR','RL','RR'],corner(CORNERS)),el('h4',{text:'Each axle'}),
   table(['Front','Rear'],axle([['Ride height (mm)','ride_front','ride_rear',1e3,1],['Downforce at 250 km/h (N)','downforce_250'],['Roll stiffness (N·m/°)','roll_stiffness'],['Roll centre height (mm)','roll_centre',0,1e3],['Track (mm)','track',0,1e3]])),
   el('h4',{text:'Whole car'}),whole([['total_mass','Mass','kg'],['front_share','Weight on front','%',100,1],['cross_share','Cross weight','%',100,1],['left_share','Weight on left','%',100,1],['brake_front','Brake force at front','%',100,1],['roll_share','Roll stiffness at front','%',100,1],['cg','Centre of mass height','mm',1e3,0,1],['power_kw','Power at the crank','kW'],['torque_nm','Torque at the crank','N·m'],['drag_area','Drag area','m²',1,2],['fuel_litres','Fuel','L',1,1]]))
  if(sheet.gear_speed)out.push(el('h4',{text:'Top speed in each gear (km/h)'}),table(sheet.gear_speed.map((_,i)=>i+1),[['',...sheet.gear_speed.map((_,i)=>value('gear_speed',i,1,0))]]))
  const fine=corner(FINE);if(fine.length)out.push(el('details',{class:'g-more'},el('summary',{text:'Suspension geometry and rates'}),table(['FL','FR','RL','RR'],fine)))
  out.push(el('h4',{text:'Service'}),el('p',{class:'g-soft',text:'Replaces worn and damaged parts, refits what is missing, and tightens every screw to its torque. Adjustments stay as they are.'}),el('div',{class:'g-row'},button('Service the car',()=>job({op:'service',scope:'all'})),
   sure('Back to factory build','Discard all my work?',()=>{undo.length=0;done=null;send([{op:'reset'}])})),
   done?.work.length?workList(done):null)
  out.push(...buildsPanel());return out
 }
 /* ---------- builds and workshop orders ---------- */
 // An order lists what a build changes on this car. The crew can do it, or the owner ticks it off part by part.
 let mine=[],shown=null,task=null
 const nameOf=(p,v)=>p.def.variants.find(x=>x.id===v)?.name.toLowerCase()||v,wanted=p=>{const v=task?.fit.get(p.id);return v&&v!==(p.variant||p.def.default)?v:null}
 const plural=(n,one,many=one+'s')=>num(n)+' '+(n===1?one:many)
 // 'Tyre, front left' stands for all four when the order changes all four.
 const every=(name,n)=>n>1?name.replace(/, (front|rear)? ?(left|right)$|,? (cylinder|gear|from gear) \d+$| \d+$/,'')+' × '+n:name
 const reading=(x,u)=>num(x,3).replace('-','−')+units({unit:u},x)
 async function planOf(what){try{return (await post({op:'plan',...what})).plan}catch(e){note(e.message,'bad');return null}}
 async function look_(b){const key=b.id||b.own;if(shown?.key===key){shown=null;return draw()}const plan=await planOf(b.own?{own:b.own}:{id:b.id});if(plan){shown={...b,key,plan};draw();requestAnimationFrame(()=>requestAnimationFrame(()=>ui.body.querySelector('.g-order')?.scrollIntoView({block:'nearest'})))}}
 async function byHand(b){
  const plan=b.plan||await planOf(b.own?{own:b.own}:{id:b.id});if(!plan)return
  task={id:b.id,own:b.own,name:b.name,plan,fit:new Map(plan.parts.flatMap(x=>x.ids.map(i=>[i,x.variant]))),set:new Map(plan.adjusters.flatMap(x=>x.ids.map(i=>[i,x.new])))}
  shown=null;try{localStorage.setItem('garageOrder',JSON.stringify({id:b.id,own:b.own,name:b.name}))}catch{}tab='order';draw()
 }
 function endOrder(){task=null;try{localStorage.removeItem('garageOrder')}catch{}if(tab==='order')tab='car';draw()}
 const crew=b=>job({op:'build',...(b.own?{own:b.own}:{id:b.id})}).then(ok=>{if(ok){shown=null;if(task)endOrder();draw()}})
 function changes(plan){
  const n=plan.parts.reduce((n,x)=>n+x.ids.length,0),k=plan.adjusters.reduce((n,x)=>n+x.ids.length,0),t=plan.torques.reduce((n,x)=>n+x.count,0),s=plan.sheet,row=(name,key,u,m=1,d=0,f=x=>x)=>{const [a,b]=s[key]||[];if(a==null||b==null)return null;const x=num(f(a)*m,d),y=num(f(b)*m,d);return x===y?null:[el('dt',{text:name}),el('dd',{},y+' '+u,el('small',{text:' now '+x}))]}
  if(!n&&!k&&!t)return [el('p',{class:'g-soft',text:'This car already matches.'})]
  const list=(title,rows,open)=>rows.length?el('details',{class:'g-more',...(open?{open:true}:{})},el('summary',{text:title}),el('ul',{class:'g-changes'},...rows)):null
  return [el('dl',{class:'g-facts'},...[row('Mass','total_mass','kg'),row('Power','power_kw','kW'),row('Torque','torque_nm','N·m'),row('Downforce at 250 km/h','downforce_250','N',1,0,x=>x[0]+x[1]),row('Brake force at front','brake_front','%',100,1),row('Fuel','fuel_litres','L',1,1)].filter(Boolean).flat()),
   list(plural(n,'part')+' to change',plan.parts.map(x=>el('li',{},el('b',{text:every(x.name,x.ids.length)}),el('span',{text:x.old+' → '+x.new}),x.why?el('small',{text:x.why}):null)),true),
   list(plural(k,'adjuster')+' to set',plan.adjusters.map(x=>el('li',{},el('b',{text:every(x.name,x.ids.length)}),el('span',{text:reading(x.old,x.unit)+' → '+reading(x.new,x.unit)}),x.why?el('small',{text:x.why}):null))),
   list(plural(t,'screw')+' to torque',[true,false].flatMap(own=>{const l=plan.torques.filter(x=>x.own===own);return l.length?[el('li',{class:'g-soft',text:own?'On the changed parts':'On parts that come off to reach them, back to the same torque'}),...l.map(x=>el('li',{},el('b',{text:x.name+(x.count>1?' × '+x.count:'')}),el('span',{text:num(x.torque)+' N·m'})))]:[]}))].filter(Boolean)
 }
 function buildRow(b){
  const open=shown?.key===(b.id||b.own);return el('div',{},el('div',{class:'g-item'},el('div',{},el('b',{text:b.name}),b.note?el('small',{text:b.note}):null),button(open?'Close':'See the order',()=>look_(b),{'aria-expanded':String(open),'aria-label':(open?'Close: ':'See the order: ')+b.name})),
   open?el('div',{class:'g-order'},b.cost?.length?el('div',{class:'g-block'},el('b',{text:'What it costs you'}),el('ul',{class:'g-problems'},...b.cost.map(x=>el('li',{text:x})))):null,...changes(shown.plan),
    shown.plan.parts.length+shown.plan.adjusters.length+shown.plan.torques.length?el('div',{class:'g-row'},sure('The crew does it'+(shown.plan.seconds?' in '+span(shown.plan.seconds):''),'Change the car?',()=>crew(b)),button('I do it by hand',()=>byHand({...b,plan:shown.plan}))):null,
    b.own?el('div',{class:'g-row'},sure('Delete this build','Delete it?',async()=>{try{mine=(await post({op:'drop',name:b.own})).mine;shown=null;draw()}catch(e){note(e.message,'bad')}})):null):null)
 }
 function buildsPanel(){
  const name=el('input',{type:'text',maxlength:40,placeholder:'Name','aria-label':'Name for this build','data-keep':'name'}),keep=async()=>{if(!name.value.trim()){note('Give the build a name','bad');return name.focus()}try{const n=name.value.trim(),had=mine.some(x=>x.toLowerCase()===n.toLowerCase());mine=(await post({op:'keep',name:n})).mine;name.value='';note((had?'Updated ':'Saved ')+n);draw()}catch(e){note(e.message,'bad')}}
  name.addEventListener('keydown',e=>{if(e.key==='Enter')keep()})
  return [el('h4',{text:'Your builds'}),el('p',{class:'g-soft',text:'The car keeps every change by itself. Save a build to come back to these parts and settings later.'}),
   el('div',{class:'g-row g-keep'},name,button('Save this car',keep)),mine.length?el('div',{class:'g-list'},...mine.map(n=>buildRow({own:n,name:n}))):null,
   ...(book.builds?.length?[el('h4',{text:'Workshop orders'}),el('p',{class:'g-soft',text:'Each order rebuilds this car with real parts and torques. Standard brings back the car as delivered.'}),el('div',{class:'g-list'},...book.builds.map(buildRow))]:[])].filter(Boolean)
 }
 function orderPanel(){
  const o=task,line=(ok,name,text,why,go)=>el('li',{class:ok?'done':''},el('button',{class:'g-link',text:(ok?'✓ ':'')+name,onclick:go}),el('span',{text}),!ok&&why?el('small',{text:why}):null)
  const ps=o.plan.parts.map(x=>{const left=x.ids.filter(i=>{const p=parts.get(i);return !p.on||(p.variant||p.def.default)!==x.variant});return {left:left.length,n:x.ids.length,el:line(!left.length,every(x.name,x.ids.length),x.new+(left.length&&left.length<x.ids.length?' · '+left.length+' to go':''),x.why,()=>select(parts.get(left[0]||x.ids[0]),{go:true}))}})
  const ks=o.plan.adjusters.map(x=>{const left=x.ids.filter(i=>Math.abs(knobs.get(i).value-x.new)>1e-6);return {left:left.length,n:x.ids.length,el:line(!left.length,every(x.name,x.ids.length),reading(x.new,x.unit)+(left.length&&left.length<x.ids.length?' · '+left.length+' to go':''),x.why,()=>{const k=knobs.get(left[0]||x.ids[0]);select(k.part,{go:true});selectKnob(k)})}})
  const sum=l=>l.reduce((a,x)=>[a[0]+x.n-x.left,a[1]+x.n],[0,0]),[a,A]=sum(ps),[b_,B]=sum(ks),slack=[...screws.values()].filter(f=>f.part?.on&&mood(f)[0]!=='ok'),off=[...parts.values()].filter(p=>!p.on),all=a===A&&b_===B&&!slack.length&&!off.length
  return [el('h3',{text:'Order: '+o.name}),el('p',{class:'g-soft',text:all?'Finished. Every part, setting and torque matches the order.':`${a} of ${A} parts, ${b_} of ${B} settings. ${slack.length?plural(slack.length,'screw')+' not at the specified torque.':'Every fitted screw is at its torque.'}`}),
   all?button('Close the order',endOrder,{class:'g-main'}):el('div',{class:'g-row'},sure('The crew finishes it','Change the car?',()=>crew(o)),sure('Drop the order','Drop it? The car stays as it is',endOrder)),all?null:todo(),
   ps.length?el('h4',{text:'Parts'}):null,ps.length?el('ul',{class:'g-changes'},...ps.sort((x,y)=>!x.left-!y.left).map(x=>x.el)):null,ks.length?el('h4',{text:'Settings'}):null,ks.length?el('ul',{class:'g-changes'},...ks.sort((x,y)=>!x.left-!y.left).map(x=>x.el)):null,
   off.length||slack.length?el('h4',{text:'To finish'}):null,el('ul',{class:'g-changes'},...off.slice(0,12).map(p=>line(false,p.def.name,'Off the car','',()=>select(p,{go:true}))),...[...new Set(slack.map(f=>f.part))].slice(0,12).map(p=>line(false,p.def.name,plural(p.screws.filter(f=>mood(f)[0]!=='ok').length,'screw')+' to torque','',()=>select(p,{go:true}))))].filter(Boolean)
 }
 function groupRow(g){
  const list=[...parts.values()].filter(p=>p.def.group===g.id),bad=list.reduce((n,p)=>n+p.screws.filter(f=>p.on&&mood(f)[0]!=='ok').length,0),off=list.filter(p=>!p.on).length
  return el('div',{class:'g-item'},el('button',{class:'g-link',text:g.name,onclick:()=>{query='';shownGroup=g.id;tab='parts';open_();draw()}}),el('small',{text:off?off+' off':bad?bad+' loose':list.length+' parts'}),button('Isolate',()=>{isolateTo(new Set(list));const b=new T.Box3();for(const p of list)if(p.on)b.expandByPoint(p.at);if(!b.isEmpty())focus(b.getCenter(V()).add(car.position),Math.max(.9,b.getSize(V()).length()*1.7))}))
 }
 let shownGroup=null
 function partsPanel(){
  const find=el('input',{type:'search',placeholder:'Search parts and screws','aria-label':'Search parts and screws',value:query,oninput:e=>{query=e.target.value;list.replaceChildren(...rows())}}),list=el('div',{class:'g-list'})
  const row=p=>el('button',{class:'g-item'+(p===selected?' on':''),onclick:()=>select(p,{go:true})},el('div',{},el('b',{text:p.def.name}),el('small',{text:(names.get(p.def.group)||'')+(p.screws.length?' · '+p.screws.length+' screws':'')})),harm(p)&&p.damage.kind!=='repaired'?chip(harm(p)):!p.on?chip(['out','Off']):p.screws.some(f=>mood(f)[0]!=='ok')?chip(['warn','Check screws']):null)
  const rows=()=>{
   const w=query.trim().toLowerCase().split(/\s+/).filter(Boolean),has=t=>w.every(x=>t.toLowerCase().includes(x))
   if(w.length){const ps=[...parts.values()].filter(p=>has(p.def.name+' '+(names.get(p.def.group)||''))).slice(0,60),fs=[...screws.values()].filter(f=>has(f.def.name+' '+f.def.thread+' '+(f.part?.def.name||''))).slice(0,40)
    return ps.length+fs.length?[...ps.map(row),...fs.map(f=>el('button',{class:'g-item',onclick:()=>selectScrew(f)},el('div',{},el('b',{text:f.def.name}),el('small',{text:f.def.thread+' · '+(f.part?.def.name||'')})),chip(mood(f))))]:[el('p',{class:'g-soft',text:'Nothing matches “'+query+'”.'})]}
   if(shownGroup)return [button('All groups',()=>{shownGroup=null;draw()}),el('h4',{text:names.get(shownGroup)}),...[...parts.values()].filter(p=>p.def.group===shownGroup).map(row)]
   return book.groups.map(groupRow)}
  list.append(...rows());return [find,list]
 }
 /* ---------- the short start ---------- */
 // Four steps on the player's own car. Each is finished by doing it, in whatever way.
 let coach=null
 const rimOf=()=>parts.get('rim.'+coach.c),rodOf=()=>knobs.get('length_tie.'+coach.c),toe=()=>inspect?.sheet?.toe?.[coach.c==='fl'?0:1],deg=x=>num(x,2).replace('-','−')+'°'
 const canCoach=()=>['fl','fr'].every(c=>parts.get('rim.'+c)?.on&&parts.get('tie.'+c)?.on&&parts.get('rim.'+c).screws.every(f=>!broken(f)))&&knobs.has('length_tie.fl')&&!!inspect?.sheet?.toe
 const COACH=[
  {title:'Pick a front wheel',text:()=>(touch?'Tap':'Click')+' a front wheel on the car, or press Show me.',show:()=>select(parts.get('rim.fl'),{go:true}),
   ok:()=>{const m=/\.(fl|fr)$/.exec(selected?.id||"");if(m)coach.c=m[1];return !!m}},
  {title:'Undo one wheel nut',begin:()=>{coach.nut=rimOf().screws[0];selectScrew(coach.nut)},text:()=>'Drag round the nut anticlockwise until it comes loose.'+(touch?'':' The left arrow key does the same.'),show:()=>selectScrew(coach.nut),
   ok:()=>{const f=rimOf().screws.find(f=>f.clamp<=0);if(f)coach.nut=f;return !!f}},
  {title:'Tighten it to its torque',begin:()=>{selectScrew(coach.nut,false);tool=wrench(coach.nut);setting=coach.nut.def.torque;drawTools();measure=true},text:()=>'You now hold a torque wrench set to '+num(coach.nut.def.torque)+' N·m. Drag clockwise until it clicks.',show:()=>{selectScrew(coach.nut);tool=wrench(coach.nut);setting=coach.nut.def.torque;drawTools()},
   ok:()=>coach.nut.torque>=coach.nut.def.torque*.98},
  {title:'Change the toe',begin:()=>{const k=rodOf();coach.from=k.value;coach.toe=toe();select(k.part);selectKnob(k)},
   text:()=>locked(screws.get(rodOf().lock))?'The tie rod steers the wheel, and a lock nut holds it. Press Loosen it in the panel.':'Now turn the tie rod: drag the ring, or use the slider. Toe-in is '+deg(toe())+'.',show:()=>{const k=rodOf();select(k.part);selectKnob(k)},
   ok:()=>rodOf().value!==coach.from&&Math.abs(toe()-coach.toe)>5e-4}]
 function startCoach(){if(!canCoach())return note('The short start needs both front wheels and tie rods on the car','bad');coach={step:0,c:'fl',mark:undo.length};select(null);whole();draw()}
 function endCoach(){coach=null;ui.coach.hidden=true;measure=dirty=true;try{localStorage.setItem('garageStart','done')}catch{}draw()}
 function drawCoach(){
  if(mode==='turn')return   // the hand is still on the screw
  while(COACH[coach.step]?.ok()){coach.step++;COACH[coach.step]?.begin?.()}
  const s=COACH[coach.step],sig=coach.step+(s?s.text():deg(toe()));ui.coach.hidden=false;if(coach.sig===sig)return;coach.sig=sig;measure=dirty=true
  const had=ui.coach.contains(document.activeElement)
  ui.coach.replaceChildren(...(s?[el('small',{text:'Step '+(coach.step+1)+' of '+COACH.length}),el('h3',{text:s.title}),el('p',{text:s.text()}),el('div',{class:'g-row'},button('Show me',s.show),button('Skip',endCoach))]
   :[el('small',{text:'Done'}),el('h3',{text:'Toe-in moved from '+deg(coach.toe)+' to '+deg(toe())}),el('p',{text:'Every part and screw works like this, and you race the car as you leave it.'}),
    el('div',{class:'g-row'},button('Put it back',async()=>{const m=coach.mark;endCoach();while(undo.length>m)await goBack()}),button('Keep it',async()=>{const f=screws.get(rodOf().lock);endCoach();await send(tighten(f),{back:[undoScrew(f)]})}))]))
  if(had)ui.coach.querySelector('button')?.focus({preventScroll:true})
 }
 let pending=false
 function draw(){if(pending)return;pending=true;requestAnimationFrame(()=>{pending=false;if(active)drawNow()})}
 function drawNow(){
  const y=ui.body.scrollTop,was=ui.body.dataset.at,at=tab+(selected?.id||''),f=document.activeElement,mark=ui.body.contains(f)?[...ui.body.querySelectorAll('button,input')].indexOf(f):-1
  if(mark>=0&&/^(search|text)$/.test(f.type)&&(f.type==='search'||f.value))return
  ui.body.replaceChildren(...(tab==='part'?partPanel():tab==='car'?carPanel():tab==='order'&&task?orderPanel():partsPanel()).filter(Boolean));ui.body.dataset.at=at;ui.body.scrollTop=was===at?y:0
  if(mark>=0&&was===at)[...ui.body.querySelectorAll('button,input')][mark]?.focus({preventScroll:true})
  else if(mark>=0)ui.body.focus({preventScroll:true})
  ui.tab_order.hidden=!task;for(const t of ['part','parts','car','order'])ui['tab_'+t].setAttribute('aria-selected',tab===t)
  const n=inspect?.problems?.length||0;ui.ready.textContent=!inspect?'Checking':inspect.ready===false?'Repairs needed to start':n?n+(n>1?' warnings':' warning'):'Ready to race';ui.ready.dataset.k=!inspect?'':inspect.ready===false?'bad':n?'warn':'ok'
  ui.undo.disabled=!undo.length;drawDial();if(coach)drawCoach()
 }
 const arc=(r,from,to)=>{const p=t=>[Math.sin(t)*r,-Math.cos(t)*r].map(x=>x.toFixed(2)).join(' ');to=Math.min(to,from+TAU-.001);return to-from<.002?'':`M${p(from)}A${r} ${r} 0 ${to-from>Math.PI?1:0} 1 ${p(to)}`}
 const FULL=TAU*.75,BASE=-TAU*.375
 function drawDial(){
  const f=screw,a=knob;ui.dial.hidden=!f&&!a;if(ui.dial.hidden)return
  if(f){
   const top=Math.max(f.def.torque*1.6,setting*1.1,f.torque*1.05),at=x=>BASE+FULL*clamp(x/top,0,1),m=mood(f)
   ui.arc.setAttribute('d',arc(64,BASE,at(f.torque)));ui.spec.setAttribute('d',arc(64,at(f.def.torque*.92),at(f.def.torque*1.08)));ui.mark.setAttribute('d',drivers[tool.id]==='torque'?arc(64,at(setting)-.02,at(setting)+.02):'')
   ui.big.textContent=broken(f)?m[1]:f.out?'Out':f.clamp>0?num(f.torque)+' N·m':num(Math.max(0,f.def.turns-f.turns))+' turns';ui.small.textContent=f.clamp>0?m[1]:broken(f)?'fit a new one':f.out?lying(f)?'fit the part first':'turn it in':'to seat';ui.dial.dataset.k=m[0]
   ui.dial.setAttribute('aria-valuemax',Math.round(top));ui.dial.setAttribute('aria-valuenow',Math.round(f.torque));ui.dial.setAttribute('aria-valuetext',f.def.name+', '+ui.big.textContent+', '+ui.small.textContent);ui.dial.setAttribute('aria-label','Turn the screw. Arrow keys turn it an eighth, Shift a full turn, Enter tightens to the specified torque.')
  }else{
   const d=a.def,t=(a.value-d.min)/((d.max-d.min)||1);ui.arc.setAttribute('d',arc(64,BASE,BASE+FULL*t));ui.spec.setAttribute('d','');ui.mark.setAttribute('d','');ui.big.textContent=num(a.value,2).replace('-','−')+units(d,a.value);ui.small.textContent=locked(screws.get(a.lock))?'Locked':d.name;ui.dial.dataset.k='ok'
   ui.dial.setAttribute('aria-valuemin',d.min);ui.dial.setAttribute('aria-valuemax',d.max);ui.dial.setAttribute('aria-valuenow',a.value);ui.dial.setAttribute('aria-valuetext',ui.big.textContent);ui.dial.setAttribute('aria-label',d.name)
  }
  placeDial()
 }
 let dialX=0,dialY=0
 function placeDial(){
  if(ui.dial.hidden||!screw&&!knob)return;const s=screw||knob;proj.copy(screw?hole(s,a):s.part?.on?a.copy(s.pos).addScaledVector(s.part.explode,explode):s.part.at).add(car.position).project(camera)
  dialX=(proj.x+1)/2*vw;dialY=(1-proj.y)/2*vh;ui.dial.style.transform=`translate(${dialX.toFixed(1)}px,${dialY.toFixed(1)}px)`;ui.dial.style.opacity=proj.z<1?'':0   // hiding it would drop the keyboard focus
  ui.knob.setAttribute('transform','rotate('+(swing*57.2958%360).toFixed(1)+')')
 }

 /* ---------- input ---------- */
 const fingers=new Map();let moved=0,mode='',angle=0,pinch=0,share=0
 const bearing=e=>Math.atan2(e.clientY-dialY,e.clientX-dialX)
 // Clockwise on screen tightens when the head faces us; from behind it is mirrored.
 const facing=()=>{const s=screw||knob;return b.copy(camera.position).sub(car.position).sub(screw?hole(s,a):s.pos).dot(screw?up(s):s.axis)<0?-1:1}
 function wind(d){ // d: radians, clockwise positive
  if(screw)turnBy(d/TAU*(Math.abs(screw.def.turns-screw.turns)>1.5?2.5:1))
  else if(knob){const s=knob.def;share+=d/TAU*(s.kind==='thread'?1:8);swing+=d;const n=Math.trunc(share/(s.kind==='thread'?Math.min(.25,1):1));if(n){share-=n*(s.kind==='thread'?.25:1);setKnob(knob,knob.value+n*(s.step||1))}dirty=true}
 }
 ui.dial.addEventListener('pointerdown',e=>{e.preventDefault();ui.dial.focus({preventScroll:true});ui.dial.setPointerCapture(e.pointerId);mode='turn';angle=bearing(e);ui.dial.classList.add('grab');stop=0;share=0})
 ui.dial.addEventListener('pointermove',e=>{if(mode!=='turn')return;const n=bearing(e);let d=((n-angle+Math.PI*3)%TAU)-Math.PI;angle=n;if(Math.hypot(e.clientX-dialX,e.clientY-dialY)>14)wind(d*facing())})
 for(const n of ['pointerup','pointercancel'])ui.dial.addEventListener(n,()=>{if(mode==='turn'){mode='';endTurn();draw()}})
 ui.dial.addEventListener('wheel',e=>{e.preventDefault();stop=0;wind(-Math.sign(e.deltaY)*TAU/16);clearTimeout(wind.t);wind.t=setTimeout(endTurn,400)},{passive:false})
 ui.dial.addEventListener('keydown',e=>{
  const n={ArrowRight:1,ArrowUp:1,ArrowLeft:-1,ArrowDown:-1}[e.key]
  if(n){e.preventDefault();e.stopPropagation();stop=0;if(screw)turnBy(n*(e.shiftKey?1:.125)).then(()=>{endTurn();draw()});else setKnob(knob,knob.value+n*(knob.def.step||1)*(e.shiftKey?5:1))}
  if(e.key==='Enter'&&screw){e.preventDefault();send(inOps(screw),{back:[undoScrew(screw)]})}
  if((e.key==='Backspace'||e.key==='Delete')&&screw){e.preventDefault();send(outOps(screw),{back:[undoScrew(screw)]})}
 })
 const listen=(t,n,f,o)=>{const g=e=>{if(active)f(e)};t.addEventListener(n,g,o)}
 listen(canvas,'pointerdown',e=>{canvas.setPointerCapture(e.pointerId);fingers.set(e.pointerId,{x:e.clientX,y:e.clientY});if(fingers.size===1){moved=0;mode=e.button===2||e.button===1||e.shiftKey?'pan':'orbit'}else{mode='pinch';const [a,b]=fingers.values();pinch=Math.hypot(a.x-b.x,a.y-b.y)}})
 const slide=(dx,dy)=>{const k=eye.dist*2*Math.tan(camera.fov*Math.PI/360)/vh;a.set(1,0,0).applyQuaternion(camera.quaternion);b.set(0,1,0).applyQuaternion(camera.quaternion);want.at.addScaledVector(a,-dx*k).addScaledVector(b,dy*k);want.at.set(clamp(want.at.x,-5.5,5.5),clamp(want.at.y,0,3),clamp(want.at.z,-4.5,4.5))}
 listen(canvas,'pointermove',e=>{
  const f=fingers.get(e.pointerId);if(!f){if(e.pointerType!=='touch'){px=e.clientX;py=e.clientY;ask=true}return}
  const dx=e.clientX-f.x,dy=e.clientY-f.y;f.x=e.clientX;f.y=e.clientY;moved+=Math.abs(dx)+Math.abs(dy)
  if(mode==='pinch'&&fingers.size>1){const [a,b]=fingers.values(),d=Math.hypot(a.x-b.x,a.y-b.y);want.dist=clamp(want.dist*pinch/Math.max(20,d),.16,8.2);home=false;pinch=d;slide(dx/2,dy/2)}
  else if(mode==='pan')slide(dx,dy);else if(mode==='orbit'&&moved>4){home=false;want.yaw-=dx*.0062;want.pitch=clamp(want.pitch+dy*.0052,-1.25,1.45)}
  dirty=true
 })
 for(const n of ['pointerup','pointercancel'])listen(canvas,n,e=>{
  const had=fingers.delete(e.pointerId);if(!had||fingers.size){if(fingers.size===1)mode='orbit';return}
  if(n==='pointerup'&&moved<6&&mode==='orbit'){const h=pick(e.clientX,e.clientY,e.pointerType==='touch');if(h.screw)selectScrew(h.screw);else{open_();select(h.part)}}
  mode=''
 })
 listen(canvas,'dblclick',e=>{const h=pick(e.clientX,e.clientY);if(h.part)focusPart(h.part)})
 listen(canvas,'pointerleave',()=>{hover=hoverScrew=null;ui.tip.hidden=true;dirty=true})
 listen(canvas,'contextmenu',e=>e.preventDefault())
 listen(canvas,'wheel',e=>{e.preventDefault();want.dist=clamp(want.dist*Math.exp(clamp(e.deltaY,-120,120)*.0014),.16,8.2);home=false;dirty=true},{passive:false})
 listen(window,'keydown',e=>{
  if(/INPUT|SELECT|TEXTAREA/.test(e.target.tagName)&&e.target.type!=='range')return
  if((e.metaKey||e.ctrlKey)&&e.key==='z'){e.preventDefault();return goBack()}
  if(e.metaKey||e.ctrlKey||e.altKey)return
  if(e.key==='Escape'){if(screw||knob){screw=knob=null;dirty=true;draw()}else if(isolate)isolateTo(null);else if(selected){select(null);if(want.dist<2)frameCar()}else close()}
  else if(e.key==='/'){e.preventDefault();tab='parts';open_();draw();setTimeout(()=>ui.body.querySelector('[type=search]')?.focus(),40)}
  else if(e.key==='x')ui.xray.click();else if(e.key==='f'&&(screw||selected))screw?focusScrew(screw):focusPart(selected)
  else if(e.key>='1'&&e.key<='9'&&tools[e.key-1])ui.tools.querySelectorAll('button')[e.key-1].click()
 })
 function hoverNow(){
  ask=false;if(fingers.size)return;const h=pick(px,py),same=h.part===hover&&h.screw===hoverScrew;hover=h.part;hoverScrew=h.screw
  const t=hoverScrew?hoverScrew.def.name+' '+hoverScrew.def.thread:hover?.def.name;ui.tip.hidden=!t;if(t){ui.tip.textContent=t;ui.tip.style.transform=`translate(${Math.min(px+16,vw-220)}px,${py+18}px)`}
  canvas.style.cursor=t?'pointer':'grab';if(!same)dirty=true
 }

 /* ---------- lifecycle ---------- */
 function toolInHand(){
  const kind=screw&&drivers[tool.id];holder.visible=!!screw&&!broken(screw)&&using();if(!holder.visible)return
  if(!held[kind]){held[kind]=handTool(kind);held[kind].traverse(o=>{if(o.isMesh){o.material.transparent=true;o.material.opacity=.62}});holder.add(held[kind])}for(const k in held)held[k].visible=k===kind
  const top={socket:1.08,button:.46,torx:.56,hex:.62,nut:.75}[screw.kind]||.4
  hole(screw,holder.position).addScaledVector(up(screw),screw.flats*top*.6);holder.quaternion.copy(lying(screw)?q.identity():screw.q).multiply(spin.setFromAxisAngle(UP,-swing+.6));const s=clamp(screw.flats/.017,.8,2);holder.scale.setScalar(s)
 }
 function frame(dt){
  if(!active)return;clock+=dt;fit();if(ask&&!mode)hoverNow()
  const cam=look(dt);if(cam)dirty=true
  if(moving){moving=layout(Math.min(dt,.05));dirty=true}
  if(holder.visible&&!using())dirty=true
  if(!dirty)return
  dirty=false;frameView();outlinePart(ghosts,selected,selected===bare?FAINT:GLOW);outlinePart(hoverGhost,hover!==selected&&!hoverScrew&&visible(hover||shell)?hover:null,SOFT)
  const s=hoverScrew||screw;collar.visible=!!s||!!knob;if(s){const there=s===screw&&!lying(s);if(there)hole(s,collar.position);else collar.position.copy(s.at);collar.quaternion.copy(s.out&&!there?q.identity():s.q);collar.scale.setScalar(s.flats*1.05)}else if(knob){collar.position.copy(knob.part?.on?a.copy(knob.pos).addScaledVector(knob.part.explode,explode):knob.part.at);collar.quaternion.setFromUnitVectors(UP,knob.axis);collar.scale.setScalar(.03)}
  toolInHand();renderer.shadowMap.autoUpdate=false;renderer.shadowMap.needsUpdate=shadow;shadow=false
  renderer.render(scene,camera);placeDial()
 }
 async function open(done,{part=null}={}){
  exit=done;const s=await post({op:'state'});apply(s.state,true);inspect=s.inspect;mine=s.mine||[];renderer.shadowMap.autoUpdate=false
  active=true;vw=0;host.hidden=false;document.body.classList.add('in-garage');canvas.style.touchAction='none';ui.panel.classList.toggle('down',!wide());moving=dirty=true;home=true;measure=true;drawTools();drawNow();fit();frameView();for(const n of ANGLES)eye[n]=want[n];eye.at.copy(want.at)
  if(part&&parts.has(part))select(parts.get(part),{go:true});else{let seen=null;try{seen=localStorage.getItem('garageStart')}catch{}if(!seen&&!coach&&canCoach()&&inspect?.ready)startCoach()}
  ui.back.focus({preventScroll:true})
  // An order that was being done by hand stays open between visits.
  if(!task){let o=null;try{o=JSON.parse(localStorage.getItem('garageOrder'))}catch{}if(o&&(o.own?mine.includes(o.own):book.builds.some(b=>b.id===o.id)))await byHand(o),part&&(tab='part',draw())}
 }
 function close(){
  active=false;host.hidden=true;document.body.classList.remove('in-garage');canvas.style.cursor=canvas.style.touchAction='';renderer.shadowMap.autoUpdate=true;view.setQuality(view.info().quality)
  const n=inspect?.problems?.length||0;exit?.(inspect?.ready===false?'Repairs needed to start':n?n+(n>1?' warnings':' warning')+' to look at':'Ready to race',{ready:inspect?.ready!==false,damaged:[...parts.values()].some(p=>p.damage&&p.damage.kind!=='repaired')})
 }
 return {open,close,frame,get active(){return active},parts,screws,knobs,book,
  // Handles for tests and for the console.
  go:{peek:()=>[...peek].map(p=>p.id),select:id=>select(parts.get(id),{go:true}),screw:id=>selectScrew(screws.get(id)),knob:id=>{const a=knobs.get(id);select(a.part);selectKnob(a)},explode:x=>{explodeTo=x;moving=dirty=true},xray:setXray,eye:o=>{Object.assign(want,o);dirty=true},turn:turnBy,end:endTurn,pick,dial:()=>[dialX,dialY],info:()=>renderer.info.render}}
}
