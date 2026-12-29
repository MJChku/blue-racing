// The garage. All work on the car is done by hands: a person's through mouse, touch, keys or gamepad, or those of an agent. The engine moves them
// (engine/hands_work.cpp), the server owns the car, and this file draws both and passes on what the person does.
import * as T from './assets/three.js'
import {Livery,crush,press} from './car.js'
import {version,shapes as shapesOf,learnWings,dentsOf,shoved,glaze,glassHarm,OUTSIDE} from './look.js'
import {FITTED,pieces as shaped,stretch,stretched} from './shell.js'
import {partMesh,finishes,headKind,headMesh,shankMesh} from './partmesh.js'
import {buildRoom,EXPOSURE} from './workshop.js'
import {createMechanic,TOOL,PART,SCREW,CONTROL} from './mechanic.js'
import {chest,hips} from './pose.js'
import {createTunnel} from './tunnel.js'
import {createThrift} from './shop/thrift.js'
import {seatHead} from './shop/seat.js'
const V=(x=0,y=0,z=0)=>new T.Vector3(x,y,z),TAU=Math.PI*2,clamp=(x,a,b)=>Math.max(a,Math.min(b,x))
const el=(tag,o={},...kids)=>{const e=document.createElement(tag);for(const [k,v] of Object.entries(o))k==='class'?e.className=v:k==='text'?e.textContent=v:k.startsWith('on')?e[k]=v:k.startsWith('aria-')?v!=null&&e.setAttribute(k,String(v)):v===true?e.setAttribute(k,''):v!==false&&v!=null&&e.setAttribute(k,v);e.append(...kids.filter(x=>x!=null&&x!==false));return e}
const metre=x=>x>.2?x/1000:x                      // thread data is in millimetres
const num=(x,n=1)=>typeof x!=='number'?String(x):(Math.abs(x)>=1000?Math.round(x).toLocaleString('en'):String(+x.toFixed(Math.abs(x)>=100?0:n)))
const say=k=>String(k).replace(/_/g,' ').replace(/^./,c=>c.toUpperCase())
const weigh=m=>m<.1?num(m*1000,1)+' g':num(m,2)+' kg'
const UP=V(0,1,0)

import {createTalk} from './talk.js'
export async function createGarage(host,view,post,noise=null){
 const book=view.book?.parts?view.book:await (await fetch('/parts')).json();learnWings(book)
 if(!book.parts)throw Error(book.error?.message||'The parts catalogue is unavailable')
 const canvas=view.renderer.domElement,renderer=view.renderer,scene=new T.Scene(),camera=new T.PerspectiveCamera(38,1.6,.02,40)
 scene.background=new T.Color('#14171a');const quality=localStorage.getItem('quality')||undefined,room=await buildRoom(renderer,scene,quality)
 const names=new Map(book.groups.map(g=>[g.id,g.name])),parts=new Map(),screws=new Map(),knobs=new Map(),tools=book.handtools

 /* ---------- geometry ---------- */
 const car=new T.Group();scene.add(car)
 const kit=view.kit,axle=(kit.wheels[0].c.z+kit.wheels[2].c.z)/2,shift=new T.Matrix4().makeTranslation(0,-kit.low,-axle)
 const livery=new Livery('#1f5fe0');livery.get({name:'Paint 1'})
 const batches=new Map(),pieces=[]                 // material -> waiting geometry
 const queue=(material,geometry,owner,transparent)=>{if(!batches.has(material))batches.set(material,{material,geos:new Set(),n:0,panel:!!transparent});const b=batches.get(material);b.geos.add(geometry);b.n++;pieces.push({b,geometry,owner})}
 const shell={id:'',on:true,fixed:true,mesh:[],plain:[],rest:V(),turn:new T.Quaternion()}
 const skip=o=>/^Wheel(Front|Rear)[LR]$/.test(o.name)||o.userData.only||o.userData.part==='#dummy'
 function fromModel(){
  // Panels come from the car model, each node naming its part.
  const got=new Map(),v=V(),nm=new T.Matrix3(),m=new T.Matrix4();view.model.updateMatrixWorld(true)
  const put=(owner,material,P,N,U,I,matrix)=>{
   if(!got.has(owner))got.set(owner,new Map());const by=got.get(owner);if(!by.has(material))by.set(material,{p:[],n:[],u:[],i:[]})
   const b=by.get(material),start=b.p.length/3;nm.getNormalMatrix(matrix)
   for(let i=0;i<P.count;i++){v.fromBufferAttribute(P,i).applyMatrix4(matrix);b.p.push(v.x,v.y,v.z);v.fromBufferAttribute(N,i).applyMatrix3(nm).normalize();b.n.push(v.x,v.y,v.z);b.u.push(U?U.getX(i):0,U?U.getY(i):0)}
   for(let i=0;i<I.count;i++)b.i.push(start+I.getX(i))
  }
  const visit=(o,owner)=>{if(skip(o))return;owner=o.userData.part?.replace('#wipers','windscreen')||owner
   if(o.isMesh){
    const a=o.geometry.attributes;m.multiplyMatrices(shift,o.matrixWorld);put(owner,o.material,a.position,a.normal,a.uv,o.geometry.index,m)}
   for(const c of o.children)visit(c,owner)}
  visit(view.model,'')
  return got
 }
 const model=fromModel(),F=finishes(),box=new T.Box3(),mat4=new T.Matrix4(),unit=V(1,1,1)
 const spots=(P,c)=>{const s=new Float32Array(P.length);for(let i=0;i<s.length;i+=3){s[i]=P[i]+c.x;s[i+1]=P[i+1]+c.y+kit.low;s[i+2]=P[i+2]+c.z+axle}return new T.BufferAttribute(s,3)}   // places on the whole car, for the pattern of the paint
 const indexed=(d,c)=>{const g=new T.BufferGeometry();g.setAttribute('spot',spots(d.p,V()));g.setAttribute('position',new T.Float32BufferAttribute(d.p,3));g.setAttribute('normal',new T.Float32BufferAttribute(d.n,3));g.setAttribute('uv',new T.Float32BufferAttribute(d.u,2));g.setAttribute('harm',new T.BufferAttribute(new Float32Array(d.p.length/3),1));g.setAttribute('web',new T.BufferAttribute(new Float32Array(d.p.length/3*2),2));g.setIndex(d.i);if(c)g.translate(-c.x,-c.y,-c.z);return g}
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
 // Panels in shapes of our own, see shell.js, and what the long tail does to the others.
 const cloth=n=>{for(const by of model.values())for(const m of by.keys())if(m.name===n)return m;for(const l of kit.shells.values())for(const x of l)if(x.name===n)return x.m},cutOut=new Map(),drawnOut=new Map()
 const fitted=(p,v)=>{
  const key=p.id+' '+v,at=p.home?.[0]||p.rest;if(!cutOut.has(key))cutOut.set(key,shaped(kit,p.id,v).map(([n,g])=>{const d={p:[...g.attributes.position.array],n:[...g.attributes.normal.array],u:[...g.attributes.uv.array],i:[...g.index.array]};for(let i=0;i<d.p.length;i+=3){d.p[i+1]-=kit.low;d.p[i+2]-=axle}return {material:cloth(n),geometry:indexed(d,at)}}))
  return cutOut.get(key)
 }
 const lengthen=(g,c)=>{if(!drawnOut.has(g)){const s=stretched(g,[c.x,c.y+kit.low,c.z+axle]);if(s!==g)s.setAttribute('spot',spots(s.attributes.position.array,c));drawnOut.set(g,s)}return drawnOut.get(g)}
 const panelOf=(p,v,long)=>{const l=[...p.plain,...(p.id?fitted(p,v):[])];return long?l.map(({material,geometry})=>({material,geometry:lengthen(geometry,p.home?.[0]||p.rest)})):l}
 adopt(shell,'')
 for(const d of book.parts){
  const p={def:d,id:d.id,on:true,mesh:[],plain:[],rest:V(...d.pos),turn:new T.Quaternion().setFromEuler(new T.Euler(...(d.rot||[0,0,0]))),screws:[],knobs:[],panel:false}
  if(d.mesh?.glb||model.has(d.id))p.panel=adopt(p,d.id)
  if(kit.shells.has(d.id)){if(!p.panel){p.panel=true;p.turn.identity()}for(const {material,geometry} of fitted(p,d.default)){p.mesh.push(geometry);queue(livery.get(material),geometry,p,true)}}
  if(!p.mesh.length)for(const {finish,geometry} of partMesh(d.mesh?.glb?{shape:'plate',size:[.3,.01,.2]}:d.mesh||{shape:'box'})){p.mesh.push(geometry);queue(F[finish]||F.steel,geometry,p)}
  parts.set(d.id,p)
 }
 const sized=p=>{p.box=new T.Box3();for(const g of p.mesh){g.computeBoundingBox();p.box.union(g.boundingBox)}p.radius=p.box.getBoundingSphere(new T.Sphere()).radius}
 for(const p of [shell,...parts.values()]){
  sized(p)
  p.at=p.rest.clone();p.q=p.turn.clone();p.inst=[]
  // The frame in which the engine holds it: a panel of the car model in its middle, everything else where the catalogue has it.
  p.frame=p.def&&!p.def.mesh?.glb?[V(...p.def.pos),new T.Quaternion().setFromEuler(new T.Euler(...(p.def.rot||[0,0,0])))]:[p.rest.clone(),new T.Quaternion()]
 }
 const ghostly=(b,on)=>{const m=b.material;m.transparent=on||b.look.transparent;m.opacity=on?.07:b.look.opacity;m.depthWrite=on?false:b.look.depthWrite;m.needsUpdate=true;b.mesh.castShadow=!on&&!b.look.transparent}
 const build=b=>{
  let nv=0,ni=0;for(const g of b.geos){nv+=g.attributes.position.count;ni+=g.index?.count||0}
  b.mesh=new T.BatchedMesh(b.n,nv,ni||1,b.material);b.mesh.sortObjects=!!b.material.transparent;b.mesh.castShadow=!b.material.transparent;b.mesh.receiveShadow=true;b.mesh.frustumCulled=false   // parts move, so only the test per part is right
  b.ids=new Map();for(const g of b.geos)b.ids.set(g,b.mesh.addGeometry(g));b.owner=b.mesh.owners=[];car.add(b.mesh);b.look={opacity:b.material.opacity,transparent:b.material.transparent,depthWrite:b.material.depthWrite};b.count=b.n;b.size=[nv,ni||1]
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
 const shank=shankMesh(),count={}
 // The screws of the outer panels are countersunk and take the colour of what they lie in.
 const OUTER=/^(front_clam|rear_clam|roof|vents|fin|arch|canard_lower|canard_upper|mirror|windscreen|rear_window|window|rear_lights|headlight)$/,PAINTED=/^(front_clam|rear_clam|vents|arch)$/,outer=d=>d.head==='torx'&&OUTER.test(d.part.split('.')[0]),shape=d=>outer(d)?'flush':headKind(d.head)
 for(const f of book.fasteners){const k=shape(f);count[k]=(count[k]||0)+1}
 const headMat=new T.MeshStandardMaterial({color:'#c4c9ce',metalness:1,roughness:.3,vertexColors:true}),paintMat=new T.MeshStandardMaterial({metalness:.1,roughness:.6,vertexColors:true}),inst={}
 for(const k in count){const m=inst[k]=new T.InstancedMesh(headMesh(k),k==='flush'?paintMat:headMat,count[k]);m.used=0;m.frustumCulled=false;m.castShadow=true;car.add(m)}
 const shanks=new T.InstancedMesh(shank.geometry,shank.material,book.fasteners.length);shanks.frustumCulled=false;shanks.castShadow=true;car.add(shanks)
 const DARK=new T.Color('#15171a'),WHITE=new T.Color('#ffffff');let log=null      // log: kilometres and service book, see wear.py
 book.fasteners.forEach((d,i)=>{
  const kind=headKind(d.head),m=inst[shape(d)],p=parts.get(d.part)
  const s={def:d,id:d.id,coat:!outer(d)?null:PAINTED.test(d.part.split('.')[0])?livery.color:DARK,i,k:m.used++,kind,mesh:m,part:p,pos:V(...d.pos),axis:V(...d.axis).normalize(),q:new T.Quaternion(),turns:d.turns,clamp:0,torque:0,good:1,shown:d.turns,
   flats:/torx|cross|slot/.test(kind)?.96*metre(d.diameter):metre(d.size||10),dia:metre(d.diameter||8),len:metre(d.length||25),pitch:(d.pitch||1.25)/1000,at:V(),out:false,twist:(i*2.4)%TAU}
  s.q.setFromUnitVectors(UP,s.axis);s.home=[s.pos.clone(),s.axis.clone()];screws.set(d.id,s);p?.screws.push(s)
 })
 for(const d of book.adjusters){const a={def:d,id:d.id,value:d.default,part:parts.get(d.part),pos:V(...d.pos),axis:V(...(d.axis||[0,1,0])).normalize(),lock:d.lock};a.home=[a.pos.clone(),a.axis.clone()];knobs.set(d.id,a);a.part?.knobs.push(a)}

 /* ---------- state ---------- */
 let active=false,exit=null,dirty=true,moving=true,shadow=true,xray=false,height=0,selected=null,screw=null,knob=null,hover=null,hoverScrew=null,tab='talk',query='',clock=0,ready=null
 let tunnel=null,windy=false      // the wind tunnel, and whether the car stands in it
 // What stands on what, both ways.
 const USERS=new Map([...parts.values()].map(p=>[p,[]]));for(const p of parts.values())for(const n of p.def.needs||[])USERS.get(parts.get(n))?.push(p)
 // What a closed engine hides, and what is hidden once the tail of the car is over it: [parts, what covers them], with %s for the bank.
 // Cams and tappets are in neither, as they show through gaps of the drawn engine and the vents of the tail. Measured, see engine/DESIGN.md.
 const bankOf=id=>{const q=id.split('.')[1]||'';return q[0]==='l'||q[0]==='r'?q[0]:'13579'.includes(q[0])?'l':'r'}
 const UNDER=[/^(valve|valve_seat|valve_seal|spring_seat|valve_spring|retainer|keeper|shim)\./,['cam_cover.%s','cam_intake.%s','cam_exhaust.%s','head.%s','block','timing_cover']],SHUT=[/^(piston|con_rod|main_cap|crankshaft|head_gasket|oil_pump|wrist_pin|pin_clip|ring_top|ring_second|ring_oil|rod_shell|rod_cap|main_shell|thrust_washer|oil_jet|oil_pickup)(\.|$)/,['rear_clam','block','head.%s','cam_cover.%s']]
 for(const p of parts.values())if(p.def.group==='engine')for(const [k,[r,l]] of [['under',UNDER],['shut',SHUT]])if(r.test(p.id)){const c=l.map(x=>parts.get(x.replace('%s',bankOf(p.id))));if(c.every(Boolean))p[k]=c}
 const HUB=(parts.get('block')?.rest||V(0,.33,-.79)).clone();let away=true             // from close by everything is drawn
 const ghosts=new T.Group(),hoverGhost=new T.Group();car.add(ghosts,hoverGhost)
 const rim=(color,strength)=>new T.ShaderMaterial({transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-2,polygonOffsetUnits:-2,uniforms:{c:{value:new T.Color(color)},k:{value:strength}},
  vertexShader:'varying vec3 n,v;void main(){vec4 q=vec4(position,1.);vec3 m=normal;\n#ifdef USE_INSTANCING\nq=instanceMatrix*q;m=mat3(instanceMatrix)*m;\n#endif\nvec4 p=modelViewMatrix*q;n=normalMatrix*m;v=-p.xyz;gl_Position=projectionMatrix*p;}',
  fragmentShader:'uniform vec3 c;uniform float k;varying vec3 n,v;void main(){float f=1.-abs(dot(normalize(n),normalize(v)));gl_FragColor=vec4(c,k*(.16+.84*f*f));\n#include <colorspace_fragment>\n}'})
 const GLOW=rim('#4c93ff',.95),SOFT=rim('#ffffff',.42),PLACE=rim('#45e08a',.6);GLOW.depthTest=PLACE.depthTest=false
 const collar=new T.Mesh(new T.TorusGeometry(1,.07,10,48).rotateX(Math.PI/2),new T.MeshBasicMaterial({color:'#4c93ff',transparent:true,opacity:.9,depthTest:false}));collar.renderOrder=5;collar.visible=false;car.add(collar)
 // The version, the settings, the damage and the dents of every part, as the car on the track shows them too.
 const scratch=new T.Quaternion(),onCar=new T.Matrix4(),undone=new T.Matrix4(),low=kit.low,bend=new T.Vector4(),spot=V()
 let dents={list:[],mended:{}},coat={}
 // The paint of the car, or one that is being tried on. Rims and calipers have a material of their own, so a new colour needs no new shapes.
 const own={},stuffOf=f=>F[f]||(f[0]==='#'?own[f]??=new T.MeshStandardMaterial({metalness:.35,roughness:.36}):F.steel)
 let dipped={}
 function repaint(c=coat){
  const {rims,calipers,...body}=c,was=dipped;dipped={...(rims?{rims:'#rims'}:{}),...(calipers?{calipers:'#calipers'}:{})}
  livery.coat(body);if(rims)stuffOf('#rims').color.set(rims);if(calipers)stuffOf('#calipers').color.set(calipers)
  dirty=true;return !was.rims!==!rims||!was.calipers!==!calipers
 }
 // Geometry of one part with its dents, worked out in the frame of the whole car, so it bends exactly as on the track.
 function dented(geometry,p,blows,glass){
  onCar.compose(p.rest,p.turn,unit);onCar.elements[13]+=low;onCar.elements[14]+=axle;undone.copy(onCar).invert()
  const from=geometry.clone().applyMatrix4(onCar);let g=from;for(const b of blows)g=crush(g,from,b,glass);return g===from?geometry:g.applyMatrix4(undone)
 }
 function restyle(){
  const look={variant:{},set:{},harm:{},dents:dents.list,mended:dents.mended,paint:dipped},all=dentsOf(look,{low,mid:axle})
  for(const p of parts.values()){if(p.variant)look.variant[p.id]=p.variant;const d=p.damage;if(d&&/^(bent|cracked|broken|burst)$/.test(d.kind)&&d.amount>=.05)look.harm[p.id]=[d.kind,Math.round(d.amount*10)/10]}
  for(const k of knobs.values())look.set[k.id]=k.value
  const tail=look.variant.rear_clam==='longtail',tailOn=tail&&parts.get('rear_clam').on
  if(tailOn!==!!shell.long){shell.long=tailOn;redraw(shell,panelOf(shell,'',tailOn).map(x=>({...x,material:livery.get(x.material)})));shadow=true}
  for(const p of parts.values()){
   const v=version(p.def,look),h=look.harm[p.id],skin=p.panel||OUTSIDE.test(p.id.split('.')[0]),kind=p.variant||p.def.default,long=p.panel&&(p.id==='rear_clam'?tail:tailOn);p.home??=[p.rest.clone(),p.turn.clone(),p.box.clone()]
   const middle=p.home[0],near=all.filter(b=>!b.spare.has(p.id)&&spot.copy(b.p).setY(b.p.y-low).setZ(b.p.z-axle).sub(middle)&&(skin?p.home[2].distanceToPoint(spot)<b.radius*2+.3:shoved(b,p.def,{low,mid:axle})>0)),marks=near.length?JSON.stringify(near.map(b=>[...b.p.toArray(),b.depth])):''
   // Where the part stands: its settings turn and shift it, and a blow pushes a casting as a whole.
   const place=[v.turn,...v.move.toArray()].join()+(skin?'':marks),moved=place!==(p.place??'0,0,0,0'),shape=(v.mesh===p.def.mesh?'':JSON.stringify(v.mesh))+(v.coat||'')+(p.panel||v.harm?h||'':'')+(skin?marks:'')+(p.panel?(kit.shells.has(p.id)&&kind!==p.def.default?kind:'')+(long?'L':''):''),reshaped=shape!==(p.shape??'')
   if(!moved&&!reshaped)continue
   const pivot=v.pivot||middle,push=V();if(!skin)for(const b of near)push.addScaledVector(b.n,shoved(b,p.def,{low,mid:axle}))
   scratch.setFromAxisAngle(a0.set(1,0,0),v.turn);const shift=(from,to)=>to.copy(from).sub(pivot).applyQuaternion(scratch).add(pivot).add(v.move).add(push)
   shift(middle,p.rest);p.turn.copy(scratch).multiply(p.home[1]);p.q.copy(p.turn);p.place=place
   if(reshaped){
    p.shape=shape
    if(!p.panel)redraw(p,shapesOf(p.def,v).map(({finish,geometry})=>({material:stuffOf(finish),geometry:skin&&near.length?dented(geometry,p,near,false):geometry})))
    else redraw(p,panelOf(p,kind,long).map(({material,geometry})=>{
     const other=v.coat&&/^Paint|^Interior/.test(material.name)&&[...livery.cache.keys()].find(m=>m.name.startsWith(v.coat)&&batches.has(livery.get(m))),glass=/^Glass/.test((other||material).name)
     if(near.length)geometry=dented(geometry,p,near,glass)
     if(h&&glass){
      geometry=geometry.clone();geometry.userData.ranges=new Map([[p.id,[[0,geometry.index.count]]]])
      glaze(geometry,p.id,glassHarm(p.id,h),all.map(b=>({...b,p:b.p.clone().setY(b.p.y-low).setZ(b.p.z-axle).sub(p.rest)})))
     }else if(h&&!all.length){geometry=geometry.clone();geometry.attributes.harm.array.fill(.55*h[1])}
     return {material:livery.get(other||material),geometry}
    }))
    // A wide arch stands further out, and its screws with it.
    if(FITTED.test(p.id)){const at=p.at.clone(),was=p.q.clone();p.at.copy(p.rest);p.q.copy(p.turn);for(const s of p.screws){s.pos.set(...s.def.pos);s.axis.copy(s.home[1]);seatHead(s,[p],.07);s.home[0].copy(s.pos)}p.at.copy(at);p.q.copy(was)}
   }
   for(const s of [...p.screws,...p.knobs]){
    shift(s.home[0],s.pos);s.axis.copy(s.home[1]).applyQuaternion(scratch);s.q?.setFromUnitVectors(UP,s.axis);s.dirty=true
    if(long){const at=stretch([s.pos.x,s.pos.y+low,s.pos.z+axle]);s.pos.set(at[0],at[1]-low,at[2]-axle)}
    if(skin){const x=s.pos.x,y=s.pos.y+low,z=s.pos.z+axle;for(const b of near)if(press(b,x,y,z,bend)){s.pos.x+=bend.x;s.pos.y+=bend.y;s.pos.z+=bend.z}}
   }
   shadow=true
  }
 }
 function apply(changed){
  for(const [id,s] of Object.entries(changed.parts||{})){const p=parts.get(id);if(!p||Array.isArray(s))continue;p.variant=s.variant??p.variant;p.damage=s.damage||null}
  for(const [id,v] of Object.entries(changed.adjusters||{})){const a=knobs.get(id);if(a)a.value=v}
  if(changed.log)log=changed.log
  if(changed.dents)dents={list:changed.dents.list||dents.list,mended:changed.dents.mended||{}}
  if(changed.paint){coat=Object.fromEntries(Object.entries(changed.paint).filter(([,v])=>v!=null));repaint()}
  restyle();if(tunnel?.stale())draw();moving=dirty=true
 }

 /* ---------- drawing ---------- */
 const a=V(),b=V(),q=new T.Quaternion(),spin=new T.Quaternion(),scale=V(),ZERO=new T.Matrix4().makeScale(0,0,0)
 // Where everything is comes from the pictures of the work: on the car, on the mat, in a hand. See mechanic.js.
 const PARTS=[...book.order.map(id=>parts.get(id)),shell],SCREWS=[...screws.values()],late=new Set(),WHEELS=['fl','fr','rl','rr'].map(c=>parts.get('hub.'+c)?.def.pos||[0,.34,0]),spun=[0,0,0,0]
 for(const p of parts.values()){const w=/^wheel\.(\d)/.exec(p.def.body||'');p.wheel=w?+w[1]:-1}
 const visible=p=>(p.fixed||p.where!==3)&&(!windy||p===shell||p.on&&!tunnel.blown.has(p.id)),closed=l=>!!l&&l.every(c=>c.on&&visible(c)&&!/^(broken|burst|cracked)$/.test(c.damage?.kind))
 // With the nuts turned while it hangs, a wheel turns too.
 const rolled=(k,at,turn)=>{if(k<0||!spun[k])return;const c=WHEELS[k];spin.setFromAxisAngle(a0.set(1,0,0),spun[k]);at.sub(b.set(...c)).applyQuaternion(spin).add(b);turn?.premultiply(spin)}
 function setPart(p){
  if(p.on||p.fixed||!p.thing){p.at.copy(p.rest);p.q.copy(p.turn);rolled(p.wheel??-1,p.at,p.q)}
  else{const [f,g]=p.frame,t=p.thing;scratch.copy(g).invert();p.at.copy(p.rest).sub(f).applyQuaternion(scratch).applyQuaternion(t.q).add(t.p);p.q.copy(t.q).multiply(scratch).multiply(p.turn);p.at.y-=height
   if(p.shaking)p.at.y+=0}
  mat4.compose(p.at,p.q,unit);if(windy)tunnel.place(p,mat4);p.hid=away&&p.on&&p!==selected&&(closed(p.under)||!xray&&closed(p.shut));const show=visible(p)&&!p.hid;if(show!==p.show){p.show=show;shadow=true}for(const [b,id] of p.inst){b.mesh.setMatrixAt(id,mat4);b.mesh.setVisibleAt(id,show)}
 }
 const out=v=>v.setY(v.y+height),into=v=>v.setY(v.y-height)
 // Its place on the car, and how far it is out of it.
 const hole=(f,o)=>{o.copy(f.pos);rolled(f.part?.wheel??-1,o);return o},turnOf=(f,o)=>{o.copy(f.q);const k=f.part?.wheel??-1;if(k>=0&&spun[k])o.premultiply(spin.setFromAxisAngle(a0.set(1,0,0),spun[k]));return o}
 function setScrew(f){
  const t=f.thing,on=!t||t.where===0&&(!f.part||f.part.on);f.out=!!t&&t.where!==0;f.shown=t?t.a:f.def.turns
  if(on){turnOf(f,q);hole(f,a).addScaledVector(b.set(0,1,0).applyQuaternion(q),Math.max(0,f.def.turns-Math.min(f.shown,f.def.turns))*f.pitch);q.multiply(spin.setFromAxisAngle(UP,-f.shown*TAU+(f.out?0:f.twist)))}
  else{a.copy(t.p);a.y-=height;q.copy(t.q);if(!f.out)q.multiply(spin.setFromAxisAngle(UP,-f.shown*TAU+f.twist))}
  f.at.copy(a);const bag=t&&t.where===5,gone=t&&t.c<=0,show=!bag&&!gone&&(f.out?!windy:(!f.part||visible(f.part)&&!f.part.hid)&&!(xray&&f.part?.panel));f.seen=show
  if(!show){f.mesh.setMatrixAt(f.k,ZERO);shanks.setMatrixAt(f.i,ZERO);return}
  // Heads are drawn on their key size; socket keys are smaller than the head around them.
  const w=f.flats,at=m=>windy&&f.part?tunnel.place(f.part,m):m;f.mesh.setMatrixAt(f.k,at(mat4.compose(a,q,scale.set(w,w,w))))
  if(f.kind==='nut')shanks.setMatrixAt(f.i,ZERO);else shanks.setMatrixAt(f.i,at(mat4.compose(a,q,scale.set(f.dia,f.len,f.dia))))
 }
 const flush=()=>{for(const k in inst){inst[k].instanceMatrix.needsUpdate=true;if(inst[k].instanceColor)inst[k].instanceColor.needsUpdate=true}shanks.instanceMatrix.needsUpdate=true}
 // What is drawn of all this, see shop/thrift.js.
 const hiddenBy=await fetch('/shop/hidden.json').then(r=>r.ok?r.json():null).catch(()=>null),thrift=createThrift({car,parts,shell,batches,screws,inst,shanks,camera,renderer,low:localStorage.getItem('quality')==='Low',table:hiddenBy,state:()=>({explode:0,xray,windy,selected,screw,bare:null,visible}),changed(){shadow=dirty=true}});Promise.all([room.shop.lit,room.shop.ready]).then(()=>{shadow=dirty=true})
 // Something is at another place: called by the film for every part and screw that moved.
 function moved(t){
  dirty=true
  if(t.kind===SCREW){const f=SCREWS[t.i];if(f){f.thing=t;late.add(f)}return}
  if(t.i>=PARTS.length){const c=crates.get(t.i);if(c){c.thing=t;late.add(c)}else strays.set(t.i,t);return}
  const p=PARTS[t.i];if(!p||p.fixed)return;const on=t.where===0;if(on!==p.on||t.where!==p.where)shadow=moving=true;p.on=on;p.where=t.where;p.thing=t;late.add(p);for(const f of p.screws)late.add(f)
 }
 function layout(){
  const p=mech.pose,h=windy?0:p?.lift??0;if(h!==height||moving){height=h;moving=shadow=true}
  if(p)for(let i=0;i<4;i++)if(p.spin[i]!==spun[i]){spun[i]=p.spin[i];for(const x of parts.values())if(x.wheel===i){late.add(x);for(const f of x.screws)late.add(f)}}
  car.position.set(0,height,0);car.updateMatrixWorld();room.arms.position.y=windy?0:Math.max(.10,height+.145)
  if(moving){moving=false;for(const x of parts.values())setPart(x);setPart(shell);for(const f of SCREWS)setScrew(f);for(const c of crates.values())c.set();flush();late.clear()}
  else if(late.size){for(const x of late)if(x.set)x.set();else if(x.def?.thread!==undefined)setScrew(x);else setPart(x);flush();late.clear();shadow=true}
 }
 // ---------- parts that came from the store, in their boxes ----------
 const crates=new Map(),strays=new Map(),card=new T.MeshStandardMaterial({color:'#b48a5b',roughness:.9,side:T.DoubleSide})
 let van=[],vanAt=0,vanPassed=0
 const boxesOf=h=>{if(!h.boxes)return;boxed=h.boxed;van=h.van||[];vanAt=h.clock||0;vanPassed=h.passed||0;unpack(h.boxes);if(active&&tab==='car')draw()}
 function unpack(list){
  for(const [i,c] of crates)if(!list.some(x=>x.at===i&&x.part===c.id&&x.variant===c.variant&&x.new===c.new)){scene.remove(c.g);crates.delete(i);if(c.thing)strays.set(i,c.thing)}
  for(const x of list){if(crates.has(x.at))continue;const p=parts.get(x.part);if(!p)continue
   const g=new T.Group(),v=x.variant||p.def.default,look={variant:{[p.id]:v},set:{},harm:{},dents:[],mended:{},paint:{}},home=p.home?p.home[0]:p.rest
   const list_=p.panel?panelOf(p,v,false).map(({material,geometry})=>({material:livery.get(material),geometry})):shapesOf(p.def,version(p.def,look)).map(({finish,geometry})=>({material:stuffOf(finish),geometry}))
   const inner=new T.Group(),box=new T.Box3();for(const {material,geometry} of list_){const o=new T.Mesh(geometry,material);o.castShadow=o.receiveShadow=true;inner.add(o);geometry.computeBoundingBox();box.union(geometry.boundingBox)}
   g.add(inner);scene.add(g);let carton=null
   const c={id:x.part,variant:v,new:x.new,g,box,part:p,thing:null,set(){const t=this.thing;if(!t)return;g.visible=t.where!==3&&!windy;inner.position.copy(t.p);inner.quaternion.copy(t.q)
     if(this.new&&!carton&&t.where===1){const s=box.clone().applyMatrix4(inner.matrix.compose(t.p,t.q,unit)),w=s.max.x-s.min.x+.05,d=s.max.z-s.min.z+.05,h=Math.min(.30,(s.max.y-s.min.y)*.7+.02),P=[];for(const [bx,by,bz,x,y,z] of [[w,.004,d,0,.002,0],[w,h,.004,0,h/2,d/2],[w,h,.004,0,h/2,-d/2],[.004,h,d,w/2,h/2,0],[.004,h,d,-w/2,h/2,0]]){const m=new T.Mesh(new T.BoxGeometry(bx,by,bz).translate(x,y,z),card);m.castShadow=m.receiveShadow=true;P.push(m)}
      carton=new T.Group();carton.add(...P);carton.position.set((s.min.x+s.max.x)/2,Math.max(0,s.min.y-.008),(s.min.z+s.max.z)/2);g.add(carton)}}}
   crates.set(x.at,c);const t=strays.get(x.at)||mech.thing(PART,x.at);if(t){c.thing=t;strays.delete(x.at);late.add(c)}}
  dirty=shadow=true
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
 // Four ways to look: at the whole mechanic from the room, beside the hands, through the mechanic's eyes, or free.
 let mode_='watch';const eye={yaw:.75,pitch:.28,dist:5.6,fov:36,at:V(0,1.45,0)},want={...eye,at:V(0,1.45,0)},free={r:0,t:0,b:0};let home=true,measure=true
 const gaze={yaw:0,pitch:-.2,fov:58,x:0,y:0,f:58},head=V(),work=V(),aim=V();let touched=-1e9,settled=false
 // A phone held sideways has room beside the panel but not above it: garage.css uses the same limits.
 const flat=()=>canvas.clientHeight<=520&&canvas.clientWidth>=1.3*canvas.clientHeight,wide=()=>flat()||canvas.clientWidth>760
 // Where an orbit puts the camera, kept inside the room.
 const stand=(e,o)=>{const c=Math.cos(e.pitch)*e.dist;return o.set(clamp(e.at.x+Math.sin(e.yaw)*c,-7.1,7.1),clamp(e.at.y+Math.sin(e.pitch)*e.dist,.12,4.3),clamp(e.at.z+Math.cos(e.yaw)*c,-5.7,5.7))}
 const ANGLES=['yaw','pitch','dist','fov'],round_=(x,to)=>x+((to-x+Math.PI*5)%TAU)-Math.PI
 let worked=-9                    // when the hands last did something: the eyes stay with them for a moment
 // Through his own eyes one sees what he sees. When the car hides hand and work from them for more than a moment, the picture goes beside the hands until he sees them again.
 let aside=0,blind=0,sees_=0,turned_=0,atWork=false;const own_=()=>mode_==='eyes'&&!aside
 function look(dt){
  const p=mech.pose;let d=0
  if(windy||mode_==='free'||!p){aside=0}
  else if(mode_==='watch'){aside=0;watch(p,dt)}
  else{
   if(mode_==='eyes'){const dark=p.dim>.55&&(p.job.on||busy||agentBusy);blind=dark?blind+dt:0;sees_=p.dim<.3?sees_+dt:0
    if(!aside&&blind>.9&&clock-touched>1.2){aside=1;eye.at.copy(head).lerp(work,.9);eye.dist=Math.max(.5,head.distanceTo(work));eye.yaw=Math.atan2(head.x-work.x,head.z-work.z);eye.pitch=Math.asin(clamp((head.y-work.y)/eye.dist,-1,1));eye.fov=gaze.f;Object.assign(want,{yaw:eye.yaw,pitch:eye.pitch,dist:eye.dist});want.at.copy(eye.at);mech.work(want.at);measure=true}
    else if(aside&&(sees_>1.6||!p.job.on&&!busy&&!agentBusy&&!p.hands.some(h=>h.kind)&&p.dim<.55)){aside=0;turned_=clock;measure=true}}
   if(own_()){
    mech.eyes(aim);d+=head.distanceTo(aim);settled?head.lerp(aim,1-Math.exp(-dt*9*Math.max(1,mech.film.speed||1))):head.copy(aim)
    // A hand that has come to a screw takes the eyes with it at once.
    if(p.job.on!==atWork){atWork=p.job.on;if(atWork)touched=-1e9}
    mech.work(work);const own=clock-touched>1.6
    // The head turns to the work by itself, until the person looks somewhere else.
    if(busy)worked=clock;if(own&&(p.job.on||clock-worked<.9||agentBusy&&clock-touched>4)){const x=work.x-head.x,y=work.y-head.y,z=work.z-head.z;gaze.yaw=round_(gaze.yaw,Math.atan2(x,z));gaze.pitch=clamp(Math.atan2(y,Math.hypot(x,z)),-1.35,.9)}
    // A big thing in his arms: he looks past it with wide open eyes.
    const wide_=mech.big()?74:0,k=settled?1-Math.exp(-dt*(own?4.5:14)):1;gaze.y+=(round_(gaze.y,gaze.yaw)-gaze.y)*k;gaze.x+=(gaze.pitch-gaze.x)*k;const fov=Math.max(gaze.fov,wide_);gaze.f+=(fov-gaze.f)*k;d+=Math.abs(gaze.yaw-gaze.y)+Math.abs(gaze.pitch-gaze.x)+Math.abs(fov-gaze.f);settled=true
    camera.position.copy(head);aim.set(Math.sin(gaze.y)*Math.cos(gaze.x),Math.sin(gaze.x),Math.cos(gaze.y)*Math.cos(gaze.x)).add(head);camera.lookAt(aim);return seen(d)}
   // beside the hands
   const c=[p.body[0],p.body[3]-.35,p.body[1]];mech.work(work);const walks=mech.figure.going>.25;want.at.lerp(walks?aim.set(...c):work,1-Math.exp(-dt*3.5));want.fov=wide()?38:46
   // Where one sees the hands well: the engine finds it by rays (look_on in hands_work.cpp).
   const [yaw,pitch,dist]=p.view||[want.yaw,want.pitch,want.dist];want.fov+=24*clamp((.75-dist)/.35,0,1);if(!settled){want.at.copy(walks?aim.set(...c):work);eye.at.copy(want.at);Object.assign(want,{yaw,pitch,dist});Object.assign(eye,{yaw,pitch,dist,fov:want.fov});settled=true}
   else if(clock-touched>(aside?2.5:9)){const e=1-Math.exp(-dt*1.6);want.yaw+=(round_(want.yaw,yaw)-want.yaw)*e;want.pitch+=(pitch-want.pitch)*e;want.dist+=(dist-want.dist)*e}
  }
  const k=1-Math.exp(-dt*8);for(const n of ANGLES){const g=want[n]-eye[n];d+=Math.abs(g);eye[n]+=g*k}
  d+=eye.at.distanceTo(want.at);eye.at.lerp(want.at,k);stand(eye,camera.position);camera.lookAt(eye.at);return seen(d)
 }
 // The whole person from head to feet with the work of his hands, and the whole car as long as nobody works. The place is one from which the car does not hide them; it changes only when another shows clearly more.
 let nextLook=0,looks=null,rests=0;const way_=V()
 function people(p){
  const [x,z,yaw]=p.body,f=[Math.sin(yaw),Math.cos(yaw)],o=[],at=(w,x,y,z)=>o.push([w,V(x,y,z)]),c=chest(p.body),h=hips(p.body)
  if(p.lie>.5){at(3,x-f[0]*.3,.34,z-f[1]*.3);at(1,x+f[0]*1.35,.1,z+f[1]*1.35);at(1,x+f[0]*.6,.4,z+f[1]*.6)}
  else{at(3,...(p.eye?.length===3?[p.eye[0],p.eye[1]+.21,p.eye[2]]:[c[0],c[1]+.44,c[2]]));at(2,c[0]-f[1]*.27,c[1],c[2]+f[0]*.27);at(2,c[0]+f[1]*.27,c[1],c[2]-f[0]*.27);at(1,c[0]-f[0]*h.back,h.y,c[2]-f[1]*h.back)
   at(1,x-f[1]*.16,.02,z+f[0]*.16);at(1,x+f[1]*.16,.02,z-f[0]*.16);if(h.knees>.4)at(1,x-f[0]*.45,.05,z-f[1]*.45)}
  for(const k of p.hands)at(2,...k.at.slice(0,3));mech.work(work);if(p.job.on)at(2,work.x,work.y,work.z)
  const big=mech.big()&&mech.thing(PART,p.hands[0].i),r=big&&(PARTS[p.hands[0].i]||crates.get(p.hands[0].i)?.part)?.radius;if(big&&r)for(const y of [-r,r])at(1,big.p.x,Math.max(0,big.p.y+y),big.p.z)
  return o}
 // Does the car, seen as a few blocks, stand between two points?
 const BLOCKS=[[-1,.12,-2.3,1,.80,2.3],[-.72,.80,-1.6,.72,1.2,.9],...[1,-1].flatMap(x=>[1.4,-1.4].map(z=>[x>0?.68:-.98,0,z-.35,x>0?.98:-.68,.68,z+.35]))],[X0,Z0,X1,Z1,YT]=book.places.cart,CART=[X0,.2,Z0,X1,YT+.16,Z1],POSTS=[-1.62,1.62].map(x=>[x-.24,0,-.4,x+.24,4,.2])      // a post is made of glass when it is in the way, but a free view is better; and the cart with what lies on it
 function covered(from,to,blocks=[CART,...BLOCKS]){
  const d=way_.copy(to).sub(from),far=d.length(),end=Math.max(0,1-.14/far)
  return blocks.some(b=>{let lo=0,hi=end;for(const [k,n] of [['x',0],['y',1],['z',2]]){const up=n===1&&b!==CART&&blocks!==POSTS?height:0,u=(b[n]+up-from[k])/(d[k]||1e-9),w=(b[n+3]+up-from[k])/(d[k]||1e-9);lo=Math.max(lo,Math.min(u,w));hi=Math.min(hi,Math.max(u,w))}return lo<hi})}
 const inside=(e,o)=>{stand(e,o);o.x=clamp(o.x,-6.2,6.2);o.z=clamp(o.z,-4.9,5.3);return o}
 // The nearest stand and the longest lens from which all points lie in the part of the picture that the panels leave free.
 function frame_(points,yaw,pitch,near=2.2,widest=76){
  const box=new T.Box3().setFromPoints(points),e={yaw,pitch,dist:2.2,fov:34,at:box.getCenter(V())},w=(vw-free.r)*.45,h=(vh-free.t-free.b)*.43,q=V(),x=V(),y=V(),z=V()
  const fits=()=>{inside(e,q);z.copy(q).sub(e.at).normalize();x.set(z.z,0,-z.x).normalize();y.copy(z).cross(x);const lens=vh/2/Math.tan(e.fov*Math.PI/360);e.sees=o=>{const d=a.copy(o).sub(q),n=-d.dot(z);return n>.35&&Math.abs(d.dot(x))*lens/n<w&&Math.abs(d.dot(y))*lens/n<h};return points.every(e.sees)}
  for(;e.fov<=widest;e.fov+=4)for(e.dist=near;e.dist<7.6;e.dist+=.2)if(fits())return e
  e.fov=widest;e.dist=7.4;e.whole=fits();return e}
 // From 4x on the camera follows nobody. It stands on a tripod further back and has all the places in view where the mechanic was in the last seconds, and the corner of the car between them; only when the work moves on it goes slowly after it.
 // The film runs a second behind the work, so it is known where he will be next.
 let trail=[],tri=null,noted=0,pan={},lost_=0
 // No camera flies: what is wanted for this picture is at most `most` m/s away from the last one. Returns how much of the step was left.
 const slow_=(old,dt,most=2.8)=>{const l=inside(want,b).distanceTo(old.from),f=Math.min(1,most*dt/Math.max(1e-9,l),20*dt/Math.max(1e-9,Math.abs(want.fov-old.fov)));if(f<1){for(const n of ANGLES)want[n]=old[n]+(want[n]-old[n])*f;want.at.lerpVectors(old.at,want.at,f)}return f}
 const far_=e=>(Math.abs(round_(want.yaw,e.yaw)-want.yaw)>.8||lost_>.5)&&inside(e,a).distanceTo(inside(want,b))>1.2
 const now_=()=>({yaw:want.yaw,pitch:want.pitch,dist:want.dist,fov:want.fov,at:want.at.clone(),from:inside(want,V())})
 function tripod(p,dt,l){
  if(!settled||!tri){trail=[];tri=null;settled=false}      // the first picture from the tripod is a cut
  if(!trail.length){noted=0;for(const [x,z] of [[-1.7,-2.6],[1.7,-2.6],[1.7,2.6],[-1.7,2.6]])trail.push({t:clock,x,z,top:1.8})}      // at first: anywhere round the car
  for(const q of [p,...mech.film.queue.map(x=>x.pose)]){const o=trail.at(-1);if(q.time<=noted)continue;noted=q.time;if(o&&Math.hypot(q.body[0]-o.x,q.body[1]-o.z)<.3&&clock+1-o.t<.3){o.top=Math.max(o.top,q.lie>.5?.6:Math.min(2.02,q.body[3]+.47));continue}
   trail.push({t:clock+1,x:q.body[0],z:q.body[1],top:q.lie>.5?.6:Math.min(2.02,q.body[3]+.47)})}
  while(trail.length>4&&(clock-trail[0].t>4||trail.length>400))trail.shift()
  if(!tri||clock>=tri.next||measure){
   const lens_=vw-free.r<vh-free.t-free.b?100:76,mid=V();for(const q of trail)mid.add(a.set(q.x,q.top*.5,q.z));mid.divideScalar(trail.length);const from=V(),every=n=>trail.filter((q,i)=>i%Math.ceil(trail.length/n)===0||i===trail.length-1),some=every(12)
   const room_for=(l_,yaw)=>{const o=[V(Math.sign(mid.x||1)*.95,height+.75,clamp(mid.z,-2,2))];for(const q of l_)for(const y of [.02,q.top])for(const s of [-1,1])o.push(V(q.x+s*.5*Math.cos(yaw),y>1?y+.12:y-.06,q.z-s*.5*Math.sin(yaw)));return o}      // with some air round them
   // How much of the mechanic the car leaves free from there, and how tall one is in the picture.
   const score=(yaw,pitch)=>{const e=frame_(room_for(some,yaw),yaw,pitch,speed<16?3:4.2,lens_),far=inside(e,from).distanceTo(mid);let v=0;for(const q of some)if(!e.sees(b.set(q.x,q.top,q.z))||!e.sees(b.set(q.x,.02,q.z)))v-=1.5;else for(const [w,y] of [[.5,q.top-.12],[.3,q.top*.55],[.2,.1]])v+=covered(from,b.set(q.x,y,q.z))?0:covered(from,b,POSTS)?.7*w:w;return v/some.length+1.6*Math.min(.4,.9/far/Math.tan(e.fov*Math.PI/360))-.4*Math.abs(pitch-.3)}
   if(!tri||clock>tri.since+7){let best=null;for(let k=0;k<16;k++)for(const pitch of [.22,.38,.55]){const yaw=k*TAU/16,v=score(yaw,pitch)-(tri?.14*Math.abs(round_(tri.yaw,yaw)-tri.yaw)/Math.PI:0);if(!best||v>best.v)best={yaw,pitch,v}}
    tri=!tri||best.v>score(tri.yaw,tri.pitch)+(lens_>76?1:.4)?{...best,since:clock}:{...tri,since:clock-6}}
   // On a narrow screen not all of it fits: then what comes is worth more than what was.
   for(let l_=every(40);;l_=l_.slice(Math.ceil(l_.length/4))){tri.e=frame_([...l.map(x=>x[1]),...room_for(l_,tri.yaw)],tri.yaw,tri.pitch,speed<16?3:4.2,lens_);if(tri.e.whole!==false||l_.length<5)break}
   tri.next=clock+.4;looks=null}
  const out_=l.some(([,q])=>{a.copy(q).project(camera);return a.x<-1||a.x>1-2*free.r/vw||a.y>1-2*free.t/vh||a.y<-1}),w=out_||vw-free.r<vh-free.t-free.b?6:3.2,e=tri.e,fade=Math.exp(-w*dt)
  // Like a heavy head on a tripod: it sets off softly and comes to rest softly, and has no jerk when the aim changes.
  const go=(o,n,to)=>{const key=o===want?n:'at_'+n,d=o[n]-to,v=pan[key]||0,t=(v+w*d)*dt;o[n]=to+(d+t)*fade;pan[key]=(v-w*t)*fade}
  // A far place, or a mechanic who has been outside for a moment: a cut, as in a film.
  lost_=out_?lost_+dt:0;if(settled&&far_(e)){settled=false;lost_=0;tri.since=clock}
  if(settled){const old=now_(),yaw=want.yaw;go(want,'yaw',round_(want.yaw,e.yaw));const most=.4*dt;if(Math.abs(want.yaw-yaw)>most){want.yaw=yaw+Math.sign(want.yaw-yaw)*most;pan.yaw=clamp(pan.yaw,-.4,.4)}for(const n of ['pitch','dist','fov'])go(want,n,e[n]);for(const n of ['x','y','z'])go(want.at,n,e.at[n]);const f=slow_(old,dt);if(f<1)for(const n in pan)pan[n]*=f}
  else{pan={};for(const n of ANGLES)want[n]=e[n];want.at.copy(e.at);for(const n of ANGLES)eye[n]=want[n];eye.at.copy(want.at);settled=true}
 }
 function watch(p,dt){
  if(speed>=4&&(busy||agentBusy)&&!paused)return tripod(p,dt,people(p));if(tri){tri=null;trail=[];looks=null;settled=false}
  const works=busy||agentBusy||p.job.on||p.hands.some(h=>h.kind);rests=works?0:rests+dt;const l=people(p),still=rests>4||!settled&&!works
  if(clock>=nextLook||!settled||measure){
   nextLook=clock+(speed>2?.2:.4);const mid=l.reduce((o,[w,q])=>o.addScaledVector(q,1/l.length),V()),face=p.body[2],from=V()
   const score=(yaw,pitch)=>{const e={yaw,pitch,dist:still?6:4,at:mid};inside(e,from);let v=0;for(const [w,q] of l)v+=covered(from,q)?0:covered(from,q,POSTS)?.6*w:w
    const turn=Math.cos(yaw-face);return v-1.6*Math.max(0,-.2-turn)-.8*Math.max(0,turn-.75)-1.2*Math.max(0,3-from.distanceTo(mid))-Math.abs(pitch-.24)}
   let best=null;for(let k=0;k<24;k++)for(const pitch of [.10,.24,.42]){const yaw=k*TAU/24,v=score(yaw,pitch)-(still?.45*(4.6*Math.abs(Math.sin(yaw))+2*Math.abs(Math.cos(yaw))):0)-.5*(looks?Math.abs(round_(looks.yaw,yaw)-looks.yaw)/Math.PI:0);if(!best||v>best.v)best={yaw,pitch,v}}
   if(!looks||!settled||still!==looks.still||clock>looks.since+5&&best.v>score(looks.yaw,looks.pitch)+(speed>2?3:1.5))looks={...best,since:clock};looks.still=still
   const points=l.map(x=>x[1]);if(!still&&speed>2)for(const {pose:q} of mech.film.queue.filter((x,i,o)=>i===o.length-1||i===o.length>>1))points.push(V(q.body[0],Math.min(2.02,q.body[3]+.5),q.body[1]),V(q.body[0],.02,q.body[1]))      // and where he will be in a moment
   if(still)for(const q of BODY){const s=p.body[1]<0?-1:1;points.push(V(q.x,q.y+height,s*Math.max(-.4,s*q.z)))};Object.assign(looks,{e:frame_(points,looks.yaw,looks.pitch)})}
  // Whoever has walked out of the picture is fetched back quickly.
  const lost=!still&&l.some(([,q])=>{a.copy(q).project(camera);return a.x<-.97||a.x>.97-2*free.r/vw||a.y>.97-2*free.t/vh||a.y<-.97}),pace=(still?1.8:lost?7:3)*Math.sqrt(speed)
  const e=looks.e;lost_=lost?lost_+dt:0;if(settled&&far_(e)){settled=false;lost_=0}
  const old=settled&&now_(),k=settled?1-Math.exp(-dt*pace):1;want.yaw=settled?want.yaw+(round_(want.yaw,e.yaw)-want.yaw)*k:e.yaw;for(const n of ['pitch','dist','fov'])want[n]+=(e[n]-want[n])*k;want.at.lerp(e.at,settled?1-Math.exp(-dt*pace*1.3):1)
  if(settled)slow_(old,dt);else{for(const n of ANGLES)eye[n]=want[n];eye.at.copy(want.at);settled=true}
 }
 function seen(d){
  for(const p of room.posts){// A post that stands before the subject is left out.
   let on=!windy;if(on&&!own_()){const c=camera.position,x=p.userData.side*1.62,to=eye.at,l=Math.max(1e-6,(to.x-c.x)**2+(to.z-c.z)**2),t=clamp(((x-c.x)*(to.x-c.x)+(-.1-c.z)*(to.z-c.z))/l,0,1);on=home?p.userData.side*c.x<.9:Math.hypot(c.x+(to.x-c.x)*t-x,c.z+(to.z-c.z)*t+.1)>.5}
   if(p.visible!==on){p.visible=on;shadow=true}}
  room.work.position.copy(camera.position);room.work.position.y+=.25;const f=camera.position.distanceTo(out(b.copy(HUB)))>1;if(f!==away){away=f;moving=true}return d>.0006
 }
 const setMode=m=>{aside=0;blind=0;if(m===mode_)return;if(m==='follow'){settled=false}if(m!=='eyes'&&mode_==='eyes'){eye.at.copy(work);eye.dist=want.dist=Math.max(.6,camera.position.distanceTo(work));eye.yaw=want.yaw=Math.atan2(camera.position.x-work.x,camera.position.z-work.z);eye.pitch=want.pitch=Math.asin(clamp((camera.position.y-work.y)/eye.dist,-1,1));eye.fov=gaze.f;want.at.copy(work)}mode_=m;settled=false;touched=-1e9;home=false;for(const [k,b] of Object.entries(ui.modes))b.setAttribute('aria-pressed',String(k===m));dirty=true}
 // Look from outside the car at a part or a screw, wherever it is.
 function focus(point,distance){setMode('free');want.at.copy(point);want.dist=clamp(distance,.25,7);want.fov=wide()?36:44;want.yaw=round_(eye.yaw,Math.atan2(point.x*1.6+.15,point.z*.8+.05));want.pitch=clamp(.18+(point.y-height-.5)*.5,.05,.7);home=false;dirty=true}
 const focusPart=p=>{const c=V();if(p.on){c.copy(p.box.getCenter(a)).applyQuaternion(p.turn).add(p.rest)}else c.copy(p.box.getCenter(a)).applyQuaternion(p.q).add(p.at);focus(out(c),Math.max(.5,p.radius*3.6*Math.max(1,.8/room_())))}
 const focusScrew=f=>focus(out(V().copy(f.out&&f.thing?.where===5?hole(f,a):f.at)),Math.max(.42,f.flats*20))
 // The share of the picture's height that the panels leave free.
 const room_=()=>clamp(Math.min(vw-free.r,vh-free.t-free.b)/vh,.35,1)
 // Stand just far enough away for the whole car to fit in the free area; widen the lens when the room is too small for that.
 const BODY=[];for(const x of [-1.02,1.02])for(const y of [.05,1.28])for(const z of [-2.3,2.3])BODY.push(V(x,y,z))
 function frameCar(){
  want.at.set(0,height+.55,0);want.yaw=wide()?.75:.42;want.pitch=.28;home=true
  const far=Math.min(8.1,5.6/(Math.cos(want.yaw)*Math.cos(want.pitch))),w=(vw-free.r)*.47,h=(vh-free.t-free.b)*.47,cy=Math.cos(want.yaw),sy=Math.sin(want.yaw),cp=Math.cos(want.pitch),sp=Math.sin(want.pitch)
  const fits=(d,lens)=>BODY.every(c=>{const x=c.x,y=c.y-.55,z=c.z,k=lens/(d-(x*sy*cp+y*sp+z*cy*cp));return Math.abs((x*cy-z*sy)*k)<w&&Math.abs((y*cp-(x*sy+z*cy)*sp)*k)<h})
  for(want.fov=wide()?36:44;;want.fov+=2){const lens=vh/2/Math.tan(want.fov*Math.PI/360);for(want.dist=4.6;want.dist<far&&!fits(want.dist,lens);)want.dist+=.1;if(want.dist<far||want.fov>=70)break}
  dirty=true
 }
 function whole(){setMode('free');frameCar()}
 let vw=0,vh=0
 function fit(){
  const w=canvas.clientWidth||1280,h=canvas.clientHeight||720;if(w===vw&&h===vh)return
  vw=w;vh=h;measure=true;renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,w*h>9e5?1.5:2));renderer.setSize(w,h,false);dirty=true
 }
 function frameView(){
  // Keep the subject centred in the space the panels leave.
  if(measure){
   measure=false;const p=ui.panel.getBoundingClientRect(),bar=ui.tools.getBoundingClientRect(),top=ui.root.querySelector('.g-top').getBoundingClientRect(),shut=!panelUp()
   free.r=wide()&&!shut?vw-p.left:0;free.t=top.bottom;free.b=vh-Math.min(bar.top||vh,wide()?vh:p.top);ui.note.style.bottom=wide()&&!flat()?innerHeight-bar.top+10+'px':'';if(home&&(windy||mode_==='free'))frameCar()
  }
  const own=own_()&&!windy;camera.aspect=vw/vh;camera.fov=own?gaze.f:eye.fov;camera.setViewOffset(vw,vh,free.r/2,own?0:(free.b-free.t)/2,vw,vh);camera.updateProjectionMatrix()
 }

 /* ---------- the hands ---------- */
 const hear=(kind,...a)=>{try{noise?.tool?.[kind]?.(...a)}catch{}}
 const stuff=p=>{const t=JSON.stringify(p.def.mesh);return p.panel||/carbon/.test(t)?'carbon':/tyre|hose|rubber|belt/.test(t)?'rubber':/alloy|cast/.test(t)?'alloy':'steel'}
 moved.mass=i=>(PARTS[i]||crates.get(i)?.part)?.def?.mass;moved.stuff=i=>{const p=PARTS[i]||crates.get(i)?.part;return p?.def?stuff(p):'steel'};moved.event=what=>{if(what==='all')moving=true}
 // A weak device draws the shadows of the body and of what the hands move, not those of everything inside.
 if(quality==='Low')for(const b of batches.values())if(!b.panel)b.mesh.castShadow=false
 const mech=createMechanic({scene,room,tools,places:book.places,quality,on:moved})
 let takes={},see=null,boxed=-1,busy=false,agentBusy=false,paused=false,unheard=0,wantPause=null,stage='',saidN=0,asking=false,nextAsk=0,asked=0,speed=1,real=0,lead={move:[0,0,0],twist:0,way:0},pending=null,halt=false,wantSpeed=null,mark=null,agents=0,said='',touchedNews=0
 function note(t,kind=''){ui.note.textContent=t;ui.note.className='g-note '+kind;ui.note.hidden=!t;clearTimeout(note.t);if(t)note.t=setTimeout(()=>{ui.note.hidden=true},2600+t.length*45)}
 // One movement of the hands. A new one takes the place of the last.
 const act=(step,quiet=false)=>{talk.forget();if(!quiet&&!ui.body.contains(document.activeElement?.closest?.('input,textarea,select')))shrink();pending={step,quiet};halt=false;nextAsk=0;busy=true},stopHands=()=>{pending=null;halt=true;nextAsk=0}
 const push=(m,twist=0,way=0)=>{if(m)for(let i=0;i<3;i++)lead.move[i]+=m[i];lead.twist+=twist;if(way)lead.way=way}
 // The page asks for the pictures that it has not seen yet, and says in the same breath what the person does.
 async function ask_(){
  const now=performance.now(),drawn=Math.abs(lead.twist)>1e-4||lead.way||lead.move.some(x=>Math.abs(x)>1e-4);if(asking||!active||now<nextAsk&&!(drawn&&now-asked>26))return;asking=true;asked=now;const d={op:'hands',see,boxed},own=lead,step=pending,stop=halt;pending=null;halt=false
  if(step){d.step=step.step;if(step.quiet)d.quiet=true}if(stop)d.stop=true;if(wantSpeed){d.speed=wantSpeed;wantSpeed=null}if(wantPause!==null){d.pause=wantPause;wantPause=null}
  if(!step&&(Math.abs(own.twist)>1e-4||own.way||own.move.some(x=>Math.abs(x)>1e-4))){d.lead={move:own.move,twist:own.twist,way:own.way};lead={move:[0,0,0],twist:0,way:0}}
  const live=!!(step||d.lead||stop)
  try{
   const h=(await post(d)).hands;if(!active)return
   unheard=0;see=h.now;speed=h.speed;real=h.real||0;mech.film.hurry=speed>=16;mech.film.speed=real?Math.max(real,speed/4):speed;busy=h.busy&&!h.agent||!!pending;const was=agentBusy;agentBusy=h.agent||was&&mech.film.queue.length>6;paused=!!h.paused;stage=h.stage||'';if(was!==agentBusy)talk.fetchNew()
   boxesOf(h);if(h.takes)takes=h.takes;if(h.all)mech.film.whole(h.all,h.pose);else mech.film.add(h.film)
   if(h.said&&h.said.n!==saidN){const first=!saidN;saidN=h.said.n;if(!first&&h.said.text){note(h.said.text,BAD.has(h.said.note)?'bad':h.said.note==='clicks'?'click':'');if(h.said.note==='clicks')navigator.vibrate?.(18);if(/ends|stalls|stretched/.test(h.said.note))navigator.vibrate?.([8,30,8])}}
   if(was!==agentBusy)drawBar();nextAsk=now+(live||h.busy||h.agent||grab?45:320)
  }catch(e){const deaf=/TimeoutError|AbortError|TypeError/.test(e.name);if(!deaf)note(e.message,'bad');else if(++unheard===4)note('The game does not answer at the moment. I keep trying.','bad');busy=false;nextAsk=now+(step||deaf?250:1500)}finally{asking=false}
 }
 const BAD=new Set('far blocked held sits heavy full empty nothing wrong stalls spins broke fell lost under off'.split(' '))
 // What else happens to this garage: words of the mechanic, other versions of parts, paint.
 let asking2=false
 async function listen_(){
  const now=performance.now();if(asking2||now<touchedNews)return;asking2=true
  try{
   const r=await post({op:'since',mark}),was=agents;if(!active)return
   mark=r.mark;agents=r.agents;talk.news(r.mechanic);if(r.state){apply(r.state);if(!r.news)see=null}
   for(const n of r.news||[]){if(n.talk||n.drive)talk.fetchNew();if(n.say){said=n.say;drawAgent()}if(n.changed){apply(n.changed);touchedReady()}}
   if(was!==agents){drawAgent();draw()}
  }catch{}finally{asking2=false;touchedNews=performance.now()+(agents||busy?700:1600)}
 }
 let readyLater=0;const touchedReady=()=>{clearTimeout(readyLater);readyLater=setTimeout(async()=>{try{ready=(await post({op:'inspect'})).inspect}catch{}},400)}
 function drawAgent(){ui.agent.hidden=!agents||!said;ui.said.textContent=said}

 /* ---------- selection ---------- */
 // Only what the panel shows. Nothing on the car changes by it.
 function select(p,{go=false}={}){if(p?.fixed)p=null;selected=p;screw=knob=null;if(p)tab='part';if(go&&p)focusPart(p);moving=dirty=true;draw()}
 function selectScrew(f,go=false){selected=f.part;screw=f;knob=null;tab='part';if(go)focusScrew(f);moving=dirty=true;draw()}
 // Into the wind tunnel and back. The work on the car waits outside.
 function toTunnel(on){
  if(windy===on||agentBusy)return;if(on){stopHands();if(xray)ui.xray.click();selected=screw=knob=hover=hoverScrew=null;ui.tip.hidden=true}
  tunnel??=createTunnel({scene,car,parts,shell,batches,kit,axle,post,el,button,num,note,room,paint:()=>{if(windy){draw();drawBar()}},state:{
   moved(){moving=dirty=shadow=true},glass(on){if(xray!==on)setXray(on)},screw:id=>screws.get(id)?.def.name.replace(/^./,c=>c.toLowerCase())||id,
   place(list){for(const p of list||PARTS){setPart(p);if(list)for(const f of p.screws)setScrew(f)}if(!list)for(const f of SCREWS)setScrew(f);flush();dirty=true}}})
  windy=on;tunnel.enter(on);ui.wind.textContent=on?'Back to the lift':'Wind tunnel';ui.wind.setAttribute('aria-pressed',on);ui.root.classList.toggle('windy',on);for(const c of crates.values())c.set()
  height=on?0:mech.pose?.lift??0;frameCar();if(on)want.yaw=wide()?1.05:.7;eye.at.copy(want.at);settled=false;open_();drawBar();draw();moving=dirty=shadow=measure=true
 }

 /* ---------- picking ---------- */
 const ray=new T.Raycaster(),ndc=new T.Vector2(),hits=[],proj=V();let px=0,py=0,ask=false
 const onScreen=(p,o={})=>{proj.copy(p);const d=proj.distanceTo(camera.position);proj.project(camera);o.x=(proj.x+1)/2*vw;o.y=(1-proj.y)/2*vh;o.z=proj.z;o.d=d;return o},spot2={}
 // What is under a point of the picture: {tool} | {screw} | {part} | {crate} | {control} | {floor:[x,z],y}, with the distance.
 const cartBox=new T.Box3(),scratch3=V()
 function pick(x,y,touch,past){
  ndc.set(x/vw*2-1,1-y/vh*2);ray.setFromCamera(ndc,camera);let best=null,far=Infinity,at=null
  for(const b of batches.values()){if(b.panel&&xray)continue;hits.length=0;b.mesh.raycast(ray,hits);for(const h of hits)if(h.distance<far){const o=b.owner[h.batchId];if(o&&visible(o)&&!(past&&inHand({part:o}))){far=h.distance;best=o.fixed?{shell:true}:{part:o}}}}
  for(const [i,c] of crates){if(!c.g.visible||past&&inHand({crate:i}))continue;const l=ray.intersectObject(c.g,true)[0];if(l&&l.distance<far){far=l.distance;best={crate:i,part:c.part,box:c}}}
  // Tools and screws are small, so compare on screen and only accept those in front.
  const near=touch?30:18;let score=near
  for(const f of SCREWS){if(!f.seen)continue;proj.copy(f.at);out(proj);if(proj.distanceTo(camera.position)>Math.min(3.6,far+.05+f.flats))continue
   if(!f.out&&f.part?.on&&b.copy(camera.position).sub(proj).dot(f.axis)<-.3*proj.distanceTo(camera.position))continue
   const s=onScreen(proj,spot2);if(s.z>1)continue;const r=f.flats/s.d*vh/(2*Math.tan(camera.fov*Math.PI/360)),e=Math.hypot(s.x-x,s.y-y)-r*.8;if(e<score*.8&&r>2){score=e;best={screw:f};at=s.d}}
  for(let i=0;i<tools.length;i++){const t=mech.thing(TOOL,i);if(!t||t.where<0)continue;const d=tools[i],[,,,neck]=d.row,lever=d.row[6]?0:d.row[0];let e=Infinity,dist=0
   const A={...onScreen(a.set(0,neck,0).applyQuaternion(t.q).add(t.p),{})},B=onScreen(a.set(0,lever?neck:0,lever).applyQuaternion(t.q).add(t.p),{});if(A.z>1||B.z>1)continue
   const ux=B.x-A.x,uy=B.y-A.y,k=clamp(((x-A.x)*ux+(y-A.y)*uy)/(ux*ux+uy*uy||1),0,1);e=Math.hypot(x-A.x-ux*k,y-A.y-uy*k)-Math.min(16,.016/A.d*vh);dist=mix(A.d,B.d,k);if(e<Math.min(score,near*.6)&&dist<far+.12&&dist<6){score=e;best={tool:i,held:!!t.where};at=dist}}
  {const s=onScreen(a.set(1.86,1.25,.06),spot2);if(s.z<1&&s.d<far+.3&&Math.hypot(s.x-x,s.y-y)<Math.max(near,.11/s.d*vh))return {control:true,d:s.d}}
  if(best)return {...best,d:at??far}
  const o=ray.ray.origin,d=ray.ray.direction,[x0,z0,x1,z1,y1]=book.places.cart;
  // The whole cart stands for its top: from far away one sees that only from the side.
  const l=ray.ray.intersectBox(cartBox.set(a.set(x0,.12,z0),b.set(x1,y1,z1)),scratch3);if(l&&l.distanceTo(o)<far)return {floor:[clamp(l.x,x0+.05,x1-.05),clamp(l.z,z0+.05,z1-.05)],y:y1,d:l.distanceTo(o)}
  if(d.y<0){for(const [h,test] of [[y1,(x,z)=>x>x0&&x<x1&&z>z0&&z<z1],[.95,(x,z)=>z<-5.3&&x<0],[0,()=>true]]){const t=(h-o.y)/d.y,x=o.x+d.x*t,z=o.z+d.z*t;if(t>0&&t<far&&test(x,z))return {floor:[x,z],y:h,d:t}}}
  return {}
 }
 const mix=(a,b,t)=>a+(b-a)*t
 // What he carries, with what is fixed to it: a wheel with its tyre.
 const inHand=o=>{const i=mech.pose?.hands.find(h=>h.kind===PART)?.i,x=i===undefined?null:PARTS[i];return i!==undefined&&(o.crate===i||!!o.part&&(o.part===x||!!x&&(!!o.part.def.needs?.includes(x.id)||!!x.def.needs?.includes(o.part.id)&&x.def.group===o.part.def.group)))}
 // A click means what lies behind the thing in the hands: he puts nothing down on itself.
 const beyond=(x,y,touch)=>{const h=pick(x,y,touch);return inHand(h)?pick(x,y,touch,true):h}

 /* ---------- interface ---------- */
 let placeOn=localStorage.getItem('garage-place')!=='off'
 const touch=matchMedia('(pointer:coarse)').matches,ui=buildUI(),SPEEDS=[1,2,4,8,16,32,64,128]
 function buildUI(){
  const u={modes:{}};host.replaceChildren(u.root=el('div',{class:'g-root'},
   el('header',{class:'g-top'},u.back=el('button',{class:'g-back',text:'Done',onclick:close}),el('h2',{text:'Garage'}),
    el('div',{class:'g-view'},el('span',{class:'g-modes',role:'group','aria-label':'View'},...[['watch','Watch'],['follow','Beside the hands'],['eyes','Own eyes'],['free','Free']].map(([k,t])=>u.modes[k]=el('button',{text:t,'aria-pressed':String(k==='watch'),onclick:()=>k==='free'?whole():setMode(k)}))),
     u.place=el('button',{text:'Show where it goes','aria-pressed':String(placeOn),title:'A green outline at the place of the part in the hands',onclick:()=>{placeOn=!placeOn;localStorage.setItem('garage-place',placeOn?'on':'off');u.place.setAttribute('aria-pressed',placeOn);dirty=true}}),
     u.xray=el('button',{text:'See through body','aria-pressed':'false',onclick:()=>{setXray(!xray);u.xray.setAttribute('aria-pressed',xray)}}),
     u.wind=el('button',{class:'g-go',text:'Wind tunnel','aria-pressed':'false',onclick:()=>toTunnel(!windy)}))),
   u.panel=el('aside',{class:'g-panel','aria-label':'Manual and mechanic'},u.handle=el('button',{class:'g-handle','aria-label':'Show or hide the panel',onclick:()=>{u.panel.classList.toggle('down');u.root.classList.toggle('wide',u.panel.classList.contains('down'));measure=dirty=true}}),
    el('div',{class:'g-tabs',role:'tablist'},...[['talk','Mechanic'],['part','Manual'],['body','Paint'],['car','Car and builds']].map(([id,t])=>u['tab_'+id]=el('button',{role:'tab',text:t,onclick:()=>{if(tab===id&&panelUp())return shrink();tab=id;open_();draw()}}))),u.body=el('div',{tabindex:-1,class:'g-body',role:'tabpanel'})),
   u.tools=el('div',{class:'g-tools g-hands',role:'toolbar','aria-label':'What the hands hold'}),u.ring=el('div',{class:'g-ring',hidden:true,'aria-hidden':'true'}),
   u.agent=el('div',{class:'g-agent',role:'status','aria-live':'polite',hidden:true},el('span',{class:'g-chip',text:'Mechanic'}),u.said=el('p',{})),
   u.cross=el('div',{class:'g-cross',hidden:true}),u.tip=el('div',{class:'g-tip',hidden:true}),u.note=el('div',{class:'g-note',role:'status','aria-live':'polite',hidden:true})))
  u.ring.innerHTML='<svg viewBox="-60 -60 120 120"><circle r="46"/><path/></svg>';u.effort=u.ring.querySelector('path');return u
 }
 const panelUp=()=>!ui.panel.classList.contains('down'),open_=()=>{ui.panel.classList.remove('down');ui.root.classList.remove('wide');measure=dirty=true}
 // While the hands work only its line of names stays; a click on a name brings it back.
 const shrink=()=>{if(windy||!panelUp())return;ui.panel.classList.add('down');ui.root.classList.add('wide');measure=dirty=true}
 ui.panel.addEventListener('transitionend',()=>{measure=dirty=true})
 const button=(t,f,o={})=>el('button',{text:t,onclick:f,...o})
 const plural=(n,one,many=one+'s')=>num(n)+' '+(n===1?one:many)
 const sure=(text,ask,f)=>button(text,e=>{const b=e.target;if(b.dataset.sure)f();else{b.dataset.sure=1;b.textContent=ask;setTimeout(()=>{delete b.dataset.sure;b.textContent=text},3500)}})
 const units=(d,v)=>d.unit&&d.unit!=='-'?' '+({deg:'°',C:'°C',l:'L',ml:'mL',turn:Math.abs(v)===1?'turn':'turns',click:v===1?'click':'clicks'}[d.unit]||d.unit):''
 const bit=f=>({hex:'',nut:'',socket:'hex ',torx:'T',cross:'PH'}[f.def.head]??'')+f.def.size,bitName=f=>/^(torx|cross)$/.test(f.def.head)?bit(f):bit(f)+' mm'

 // ---------- what the hands hold, and the few things that the eye does not show ----------
 let way=-1                        // the lever of a ratchet, and the way in which a bar is pulled: -1 opens, 1 closes
 const NAMES=['','hex ','hex ','T','PH'],sizes=d=>[...new Map(d.fits.map(([h,x])=>{const k=/hex|nut/.test(h)?0:{socket:2,torx:3,cross:4}[h];return [k+'|'+x,{k,x,text:NAMES[k?k:0]+num(x)+(k<3?' mm':'')}]})).values()].sort((p,q)=>p.k-q.k||p.x-q.x)
 let barKey=''
 function drawBar(){
  if(windy){barKey='';ui.tools.replaceChildren(...tunnel.tools((yaw,pitch)=>{frameCar();want.yaw=yaw;want.pitch=pitch;home=false}));measure=dirty=true;return}
  const p=mech.pose;if(!p)return;if(agentBusy&&ui.clock)ui.clock.textContent=hours(clockNow());if(ui.real){ui.real.hidden=!real||paused;ui.real.textContent=real?`really ${Math.round(real)}×`:''}const things=p.hands.map(h=>h.kind?mech.thing(h.kind,h.i):null),closing=agentBusy?[]:talk.closing(),key=JSON.stringify([mode_,closing,SCREWS.reduce((n,f)=>n+(f.thing?.where===5),0),p.hands.map(h=>[h.kind,h.i]),things.map(t=>t&&t.kind===TOOL?[t.a,t.b,t.c]:t?.where),p.job.on,p.job.tool,p.job.screw,way,agentBusy,paused,stage,speed,agentBusy?0:Math.floor(clockNow()/60),knob?.id,knob?.value,screw?.id]);if(key===barKey||ui.tools.contains(document.activeElement)&&/INPUT|SELECT/.test(document.activeElement.tagName))return;barKey=key
  const l=[],row=(name,...kids)=>l.push(el('div',{class:'g-hold'},el('b',{text:name}),...kids))
  const pace=()=>el('span',{class:'g-modes',role:'group','aria-label':'Speed of the picture'},...SPEEDS.map(s=>button(s+'×',()=>{wantSpeed=s;nextAsk=0},{'aria-pressed':String(s===speed),'aria-label':s===1?'Real time':s+' times faster'})),speed>4?ui.real=el('span',{class:'g-soft',hidden:true,title:'As fast as this computer can work it out'}):(ui.real=null))
  if(agentBusy)l.push(el('div',{class:'g-hold'},el('b',{text:stage||'The mechanic is at work'}),ui.clock=el('span',{class:'g-soft',text:hours(clockNow()),title:'Workshop clock'}),pace(),button(paused?'Go on':'Pause',()=>{wantPause=!paused;nextAsk=0}),button('Stop',stopHands)))
  else{
   const seen_=new Set();things.forEach((t,h)=>{
    if(!t)return;const hand=['right','left'][h],key=t.kind*1e5+t.i;if(seen_.has(key))return;seen_.add(key);const both=things[0]===things[1]?'':(h?'Left: ':'Right: ')
    if(t.kind===TOOL){const d=tools[t.i],c=Math.round(t.a/1000),x=t.a-1000*c,all=sizes(d),on=p.job.on&&p.job.tool===t.i,fits=screw&&d.fits.some(([k,s])=>k===screw.def.head&&s===screw.def.size)?bit(screw).replace(/^(\d)/,'$1'):null
     const kids=[];if(all.length>1&&!on)kids.push(el('select',{'aria-label':'Socket or bit',onchange:e=>act({do:'socket',size:e.target.value,...(t.b?{extension:Math.round(t.b*1000)}:{})})},el('option',{value:'',disabled:true,...(x?{}:{selected:true}),text:'Socket'}),...all.map(s=>el('option',{value:(NAMES[s.k]||'')+s.x,...(s.k===c&&s.x===x?{selected:true}:{}),text:s.text}))))
     if(d.extensions.length&&x&&!on)kids.push(el('select',{'aria-label':'Extension',onchange:e=>act({do:'socket',size:(NAMES[c]||'')+x,...(+e.target.value?{extension:+e.target.value}:{})})},...[0,...d.extensions].map(s=>el('option',{value:s,...(Math.abs(s-t.b*1000)<1?{selected:true}:{}),text:s?'+ '+s+' mm':'No extension'}))))
     if(d.reads)kids.push(el('label',{class:'g-set'},el('span',{text:'Clicks at'}),el('input',{type:'number',min:d.least,max:d.most,step:.5,value:t.c?num(t.c):'','aria-label':'Torque setting in newton metres',onchange:e=>{act({do:'set',torque:clamp(+e.target.value||d.least,d.least,d.most)});e.target.blur()}}),el('span',{text:'N·m'})))
     if(!d.gauge)kids.push(button(way<0?'↺ opens':'↻ closes',()=>{way=-way;push(null,0,way);barKey='';drawBar()},{title:'The lever of the tool','aria-label':way<0?'The tool opens. Turn the lever over':'The tool closes. Turn the lever over'}))
     if(on)kids.push(button('Take it off',()=>act({do:'off'})));row(both+d.name,...kids)}
    else if(t.kind===SCREW){const f=SCREWS[t.i];if(p.job.on&&p.job.screw===t.i)return;row(both+f.def.name)}
    else if(t.kind===PART){const x=PARTS[t.i]||crates.get(t.i)?.part;row(both+(x?.def.name||'Part')+(crates.get(t.i)?.new?', new':''),x?.on?button('Shake it',()=>act({do:'shake',part:x.id})):null,button('Let go',()=>act({do:'drop',hand})))}
    else if(t.kind===CONTROL)l.push(liftKeys(hand))})
   const c=p.hands.findIndex(h=>h.kind===CONTROL);if(c>=0&&!l.length)l.push(liftKeys(['right','left'][c]))
   if(p.job.on&&p.job.tool<0)row('Fingers on '+SCREWS[p.job.screw].def.name.toLowerCase(),button(way<0?'↺ opens':'↻ closes',()=>{way=-way;barKey='';drawBar()}))
   if(knob)row(knob.def.name+': '+num(knob.value,3)+units(knob.def,knob.value),el('span',{class:'g-soft',text:'Turn it with the wheel or the arrow keys'}))
   if(!l.length)l.push(el('div',{class:'g-hold'},...(mode_==='watch'&&closing.length?closing.map(text=>el('span',{text})):[el('span',{text:mode_==='watch'?'Ask for a job, or write to the mechanic':touch?'Tap what the hands should take or hold. Tap the floor to walk there. Drag to look around.':'Click what the hands should take or hold. Click the floor to walk there. Drag to look around.'})])))
   // The bag at the belt: the hand goes in and takes out one screw.
   const bag=p.job.on?[]:SCREWS.filter((f,i)=>mech.thing(SCREW,i)?.where===5);if(bag.length)l.push(el('div',{class:'g-hold'},el('select',{'aria-label':'Take a screw out of the bag',onchange:e=>act({do:'take',what:e.target.value})},el('option',{value:'',selected:true,disabled:true,text:'Bag: '+plural(bag.length,'screw')}),...bag.map(f=>el('option',{value:f.id,text:f.def.name+', '+(f.part?.def.name||'')+' '+f.id.split('.').at(-1)})))))
   if(mode_==='eyes'&&!p.job.on)l.push(el('div',{class:'g-hold'},button('▼ Crouch',()=>crouch(1),{title:'C'}),button('▲ Get up',()=>crouch(-1),{title:'V'})))
   if(p.job.on)l.push(el('div',{class:'g-hold'},el('span',{class:'g-soft',text:touch?'Drag in a circle, or hold a finger on the tool, to turn.':'Drag in a circle, or hold the button on the tool, to turn. Q opens, E closes.'})))
   // The hands take their real time, and the picture may run faster than that.
   l.push(el('div',{class:'g-hold'},el('span',{class:'g-soft',text:'Workshop clock '+hours(clockNow())}),pace()))}
  ui.tools.replaceChildren(...l);measure=dirty=true
 }
 function liftKeys(hand){
  const key=(text,h,name)=>{const b=el('button',{text,'aria-label':name});b.onpointerdown=e=>{b.setPointerCapture(e.pointerId);act({do:'lift',height:h})};b.onpointerup=b.onpointercancel=()=>stopHands();b.onkeydown=e=>{if((e.key===' '||e.key==='Enter')&&!e.repeat){e.preventDefault();act({do:'lift',height:h})}};b.onkeyup=()=>stopHands();return b}
  return el('div',{class:'g-hold'},el('b',{text:'Switch of the lift'}),key('▲ Up',1.7,'Hold to raise the car'),key('▼ Down',0,'Hold to lower the car'),button('Let go',()=>act({do:'drop',hand})))
 }
 // How hard the arm pulls: felt in the hand, so it is shown at the screw. The number on the scale stays with the torque wrench.
 function placeRing(){
  const p=mech.pose,on=p?.job.on&&!windy&&!agentBusy;ui.ring.hidden=!on;if(!on)return;const f=SCREWS[p.job.screw],s=onScreen(out(b.copy(f.at)),spot2),t=p.job.tool>=0?tools[p.job.tool]:null,most=t?t.row[6]?8:Math.min(t.most||1e9,560*Math.max(.03,t.row[0])):1.2,x=clamp(p.job.torque/most,0,1)
  ui.ring.style.transform=`translate(${s.x.toFixed(1)}px,${s.y.toFixed(1)}px)`;ui.effort.setAttribute('d',arc(46,0,TAU*x));ui.ring.style.opacity=x>.02||grab?.kind==='turn'?1:.35
 }
 const arc=(r,from,to)=>{const p=t=>[Math.sin(t)*r,-Math.cos(t)*r].map(x=>x.toFixed(2)).join(' ');to=Math.min(to,from+TAU-.001);return to-from<.002?'':`M${p(from)}A${r} ${r} 0 ${to-from>Math.PI?1:0} 1 ${p(to)}`}

 // ---------- the manual ----------
 const partLink=p=>el('button',{class:'g-link',text:p.def.name,onclick:()=>select(p,{go:true})})
 const ordered=m=>note(m>0?'Ordered. The van brings it in about '+span_(m*60)+' of the clock here, see Car and builds':'Ordered')
 async function order(id,variant){try{const d=await post({op:'order',id,...(variant?{variant}:{})});nextAsk=0;ordered(d.minutes)}catch(e){note(e.message,'bad')}}
 function partPanel(){
  const p=selected;if(!p)return partsPanel()
  const d=p.def,vs=d.variants||[],on=USERS.get(p),under=(d.needs||[]).map(id=>parts.get(id)).filter(Boolean),links=(t,l)=>l.length?el('p',{class:'g-block'},t+' ',...l.slice(0,6).flatMap((x,i)=>[i?', ':'',partLink(x)]),l.length>6?' and '+(l.length-6)+' more':''):null
  const out_=[button('All parts',()=>{selected=screw=null;dirty=moving=true;draw()}),el('div',{class:'g-head'},el('p',{class:'g-soft',text:names.get(d.group)||d.group}),el('h3',{text:d.name}),el('p',{class:'g-soft',text:weigh(vs.find(v=>v.id===(p.variant||d.default))?.mass??d.mass)})),
   el('div',{class:'g-row'},button('Show me',()=>focusPart(p)),button('Go and look at it',()=>{setMode('eyes');act({do:'look',at:p.id})}),button('What is this?',()=>dispatchEvent(new CustomEvent('learn',{detail:{part:p.id}}))),
    // For what the eyes cannot see from anywhere: the hand feels its way, with what it holds. The work itself stays to be done.
    button(screw?.part===p?'Feel for this screw':'Feel for it',()=>{setMode('eyes');click(screw?.part===p?{screw}:{part:p})}))]
  if(takes[p.id])out_.push(el('p',{class:'g-soft',text:'By the workshop clock about '+plural(takes[p.id][0],'minute')+' to take it off and '+plural(takes[p.id][1],'minute')+' to put it on. What is in the way comes on top.'}))
  out_.push(el('p',{class:'g-soft',text:'This is how the car is meant to be. How it is, eyes, hands and gauges tell.'}),links('It sits on',under),links('On it sits',on))
  if(p.screws.length)out_.push(el('h4',{text:'Screws'}),el('div',{class:'g-list'},...p.screws.map(f=>el('button',{class:'g-item'+(f===screw?' on':''),'data-screw':f.id,onclick:()=>selectScrew(f,true)},el('div',{},el('b',{text:f.def.name}),el('small',{text:f.def.thread+' · '+bitName(f)+' '+(f.kind==='socket'?'key':f.kind)+' · '+num(f.def.turns)+' turns'+(f.def.lock&&f.def.lock!=='none'?' · '+say(f.def.lock).toLowerCase():'')})),el('strong',{text:num(f.def.torque)+' N·m'})))))
  if(p.knobs.length)out_.push(el('h4',{text:'Adjusters'}),...p.knobs.map(k=>{const lock=k.lock&&screws.get(k.lock);return el('div',{class:'g-knob'},el('div',{class:'g-item'},el('div',{},el('b',{text:k.def.name}),el('small',{text:'From '+num(k.def.min,3)+' to '+num(k.def.max,3)+units(k.def,k.def.max)+(lock?' · held by '+lock.def.name.toLowerCase():'')})),button('Hand on it',()=>{knob=k;act({do:'adjust',id:k.id,value:k.value});barKey=''})))}))
  if(vs.length)out_.push(el('h4',{text:'In the store'}),el('div',{class:'g-list'},...vs.map(v=>el('div',{class:'g-item'},el('div',{},el('b',{text:v.name}),el('small',{text:weigh(v.mass)+(v.note?' · '+v.note:'')})),button('Order',()=>order(p.id,v.id),{'aria-label':'Order '+v.name})))),el('p',{class:'g-soft',text:'The van brings it in a box, and it has to be fitted.'}))
  return out_
 }
 // Kilometres, what the manual wants renewed, and what was done so far.
 function logPanel(){
  if(!log)return []
  const who={you:'you',agent:'agent',crew:'crew'}
  const lines=e=>[['new','New'],['fluids','New fluid'],['refitted','Refitted'],['repaired','Repaired'],['set','Set']].filter(([k])=>e[k]?.length).map(([k,t])=>t+': '+[...new Set(e[k].map(i=>log.fluids[i]?.name||parts.get(i)?.def.name.split(',')[0].replace(/ grade$/,'')||knobs.get(i)?.def.name||i))].slice(0,6).join(', ')+(e[k].length>6?' and more':'')).concat(e.screws?[plural(e.screws,'screw')+' tightened']:[],e.measured?[plural(Object.keys(e.measured).length,'measurement')]:[]).join('. ')||plural(e.jobs||0,'job')
  return [el('h4',{text:'Kilometres and service'}),el('p',{class:'g-soft',text:log.km?num(log.km,0)+' km in '+num(log.hours,1)+' hours of running. '+(log.due.length?'What the manual wants renewed now or soon is listed below.':'Nothing is due by the manual.'):'New. It has not been driven yet.'}),
   log.pace!==1?el('p',{class:'g-soft',text:'Parts age '+num(log.pace,0)+' times as fast as on a real race car. Only tyres and brake pads wear at their real pace.'}):null,
   log.due.length?el('div',{class:'g-list'},...log.due.slice(0,12).map(d=>el('div',{class:'g-item'},el('div',{},el('b',{text:d.name+(d.count>1?' × '+d.count:'')}),el('small',{text:num(d.ran,0)+' of '+num(d.every,0)+' km'})),parts.get(d.part)?button('Manual',()=>select(parts.get(d.part),{go:true}),{'aria-label':'Manual of '+d.name}):null))):null,
   log.km&&el('dl',{class:'g-facts'},...Object.values(log.fluids).flatMap(f=>[el('dt',{text:f.name}),el('dd',{text:num(f.ran,0)+' of '+num(f.every,0)+' km'})])),
   log.book.length?el('details',{class:'g-more'},el('summary',{text:'Service book'}),el('div',{class:'g-list'},...log.book.slice(-20).reverse().map(e=>el('div',{class:'g-item'},el('div',{},el('b',{text:num(e.km,0)+' km · '+(who[e.who]||e.who)}),el('small',{text:e.date+'. '+lines(e)})))))):null]
 }
 // What is on its way, by the clock of the bay. Nobody has to sit and wait: the clock may run on while no work is done.
 const span_=t=>t>=5400?plural(Math.round(t/3600),'hour'):plural(Math.max(1,Math.round(t/60)),'minute'),leftOf=x=>Math.max(0,x.left-(clockNow()-vanAt)),clockNow=()=>(mech.pose?.time??0)+vanPassed,hours=t=>Math.floor(t/3600)+':'+String(Math.floor(t/60)%60).padStart(2,'0')+' h'
 function vanPanel(){
  if(!van.length)return []
  const l=[...new Map([...van].sort((a,b)=>a.left-b.left).map(x=>[(x.part==='car'?'Another car':parts.get(x.part).def.name)+'|'+Math.round(x.left/60),x])).entries()]
  return [el('h4',{text:'On its way'}),el('dl',{class:'g-facts'},...l.slice(0,12).flatMap(([n,x])=>[el('dt',{text:n.split('|')[0]}),el('dd',{text:'in about '+span_(leftOf(x))})]),...l.length>12?[el('dt',{text:'And more'}),el('dd',{text:String(l.length-12)})]:[]),
   el('div',{class:'g-row'},button('Let the time pass until the van comes',()=>act({do:'wait',for:'delivery'}))),
   el('p',{class:'g-soft',text:'The time is that of the workshop, estimated for each kind of part. It counts in the work done on this car.'})]
 }
 const clockPanel=()=>[el('h4',{text:'Workshop clock'}),el('p',{class:'g-soft',text:'Every movement takes as long as in a real garage: a wheel about ten minutes, a bent front corner a few hours. You need not wait that long. With 2× to 128× below the picture the mechanic walks and works that much faster, and the clock counts the full time. What you turn yourself follows your hand.'})]
 function carPanel(){return [...vanPanel(),...clockPanel(),...logPanel(),...buildsPanel(),el('h4',{text:'Another car'}),
  el('p',{class:'g-soft',text:'The tub is one piece of carbon, and everything else is bolted to it. A broken tub is made new at the works, not mended in a garage. Then, or if this car is beyond repair for you, order another one. It comes as it is delivered, and the van takes this one away with all that you fitted and set on it. Your saved builds stay as lists of work.'}),
  van.some(x=>x.part==='car')?null:el('div',{class:'g-row'},sure('Order another car','This one is taken away then. Sure?',()=>order('car')))].filter(Boolean)}
 /* ---------- an agent as mechanic ---------- */
 let invited=null
 function agentPanel(){
  if(document.body.classList.contains('guest'))return [el('p',{class:'g-soft',text:'A mechanic can be connected only on the computer that runs the game.'})]
  const copy=(t,name)=>button('Copy '+name,async e=>{const b=e.target;try{await navigator.clipboard.writeText(t);b.textContent='Copied'}catch{b.textContent='Select the text to copy it'}setTimeout(()=>{b.textContent='Copy '+name},2200)})
  const line=(name,text,what)=>[el('b',{text:name}),el('code',{class:'g-code',tabindex:0,text}),el('div',{class:'g-row'},copy(text,what))],quote=x=>/[^\w./-]/.test(x)?"'"+x.replaceAll("'","'\\''")+"'":x
  const run=invited&&quote(invited.python)+' '+quote(invited.program),ask='Be my mechanic in Slipstream. Wait for my messages, answer them, and work on the car.'
  const send=agents?sure(agents>1?'Send '+agents+' mechanics away':'Send the mechanic away','The key stops working. Sure?',async()=>{try{await post({op:'revoke'});agents=0;invited=null;said='';drawAgent();draw()}catch(e){note(e.message,'bad')}}):null
  const grant=button(invited||agents?'New key':'Let a mechanic in',async()=>{try{invited=await post({op:'grant'});agents=invited.agents;touchedNews=0;draw()}catch(e){note(e.message,'bad')}},invited||agents?{}:{class:'g-main'})
  if(agents&&!invited)return [el('div',{class:'g-row'},grant,send)]
  if(!invited)return [el('details',{class:'g-more'},el('summary',{text:'Connect an AI as mechanic'}),el('p',{class:'g-soft',text:'The mechanic is an AI that thinks for itself, for example Claude Code on this computer. You say what you want, and you see the mechanic walk round the car, fetch the tools and do every step.'}),el('div',{class:'g-row'},grant))]
  return [el('h4',{text:'Connect a mechanic'}),
   el('ol',{class:'g-steps'},el('li',{text:'Open the Terminal on this computer. On a Mac: press Command and Space, type Terminal, press Return.'}),el('li',{text:'Copy this line, paste it there and press Return.'}),el('li',{text:'Leave that window open, and write to the mechanic here.'})),
   ...line('For Claude Code',`claude mcp remove slipstream; claude mcp add slipstream -e SLIPSTREAM_KEY=${invited.key} -- ${run} && claude "${ask}" --allowedTools mcp__slipstream`,'line'),
   el('p',{class:'g-soft',text:'It gives Claude Code the key of this garage, and lets it use the hands here without asking you each time. The key opens nothing else. It is shown once.'}),
   el('details',{class:'g-more'},el('summary',{text:'Another agent or a local model'}),...line('Key',invited.key,'key'),...line('A local model with tool calls',`SLIPSTREAM_KEY=${invited.key} ${run} chat http://127.0.0.1:8080/v1 MODEL`,'command'),el('p',{class:'g-soft',text:'Tell a coding agent: “'+ask+'”'})),
   el('div',{class:'g-row'},grant,send)]
 }
 const talk=createTalk({el,button,post,note,invite:agentPanel,draw:()=>{if(tab==='talk')draw()}})
 /* ---------- body and paint ---------- */
 let unfolded=''
 function paintPart(){
  return [el('p',{text:'The car wears '+(coat.base?'its own paint':'the paint of delivery')+(coat.number!=null?', number '+coat.number:'')+(coat.name?', “'+coat.name+'”':'')+'.'}),
   el('p',{class:'g-soft',text:'Paint is sanded, masked, sprayed and dried in a booth. That cannot be done by hand in this garage yet, so the car keeps the paint it has.'})]
 }

 /* ---------- builds: lists of parts and settings to work through ---------- */
 let mine=[],shown=null
 const every=(name,n)=>n>1?name.replace(/, (front|rear)? ?(left|right)$|,? (cylinder|gear|from gear) \d+$| \d+$/,'')+' × '+n:name
 async function look_(b){const key=b.id||b.own;if(shown?.key===key){shown=null;return draw()}try{const {plan}=await post({op:'plan',...(b.own?{own:b.own}:{id:b.id})});shown={...b,key,plan};draw()}catch(e){note(e.message,'bad')}}
 function buildRow(b){
  const open=shown?.key===(b.id||b.own),plan=open?shown.plan:null,line=(name,text,why,go)=>el('li',{},el('button',{class:'g-link',text:name,onclick:go}),el('span',{text}),why?el('small',{text:why}):null)
  return el('div',{},el('div',{class:'g-item'},el('div',{},el('b',{text:b.name}),b.note?el('small',{text:b.note}):null),button(open?'Close':'See the work',()=>look_(b),{'aria-expanded':String(open),'aria-label':(open?'Close: ':'See the work: ')+b.name})),
   open?el('div',{class:'g-order'},b.cost?.length?el('div',{class:'g-block'},el('b',{text:'What it costs you'}),el('ul',{class:'g-problems'},...b.cost.map(x=>el('li',{text:x})))):null,
    plan.parts.length||plan.adjusters.length?null:el('p',{class:'g-soft',text:'This car already matches.'}),
    plan.parts.length?el('h4',{text:'Parts to fit'}):null,plan.parts.length?el('ul',{class:'g-changes'},...plan.parts.map(x=>line(every(x.name,x.ids.length),x.new,x.why,()=>select(parts.get(x.ids[0]),{go:true})))):null,
    plan.parts.length?button('Order these parts',async()=>{const l=plan.parts.flatMap(x=>x.ids.map(id=>[id,x.variant]));try{let m=0;for(const [id,variant] of l.slice(0,40))m=Math.max(m,(await post({op:'order',id,variant})).minutes);ordered(m);nextAsk=0}catch(e){note(e.message,'bad')}}):null,
    plan.adjusters.length?el('h4',{text:'Settings'}):null,plan.adjusters.length?el('ul',{class:'g-changes'},...plan.adjusters.map(x=>line(every(x.name,x.ids.length),num(x.new,3)+units({unit:x.unit},x.new),x.why,()=>select(knobs.get(x.ids[0]).part,{go:true})))):null,
    b.own?el('div',{class:'g-row'},sure('Delete this build','Delete it?',async()=>{try{mine=(await post({op:'drop',name:b.own})).mine;shown=null;draw()}catch(e){note(e.message,'bad')}})):null):null)
 }
 function buildsPanel(){
  const name=el('input',{type:'text',maxlength:40,placeholder:'Name','aria-label':'Name for this build','data-keep':'name'}),keep=async()=>{if(!name.value.trim()){note('Give the build a name','bad');return name.focus()}try{const n=name.value.trim(),had=mine.some(x=>x.toLowerCase()===n.toLowerCase());mine=(await post({op:'keep',name:n})).mine;name.value='';note((had?'Updated ':'Saved ')+n);draw()}catch(e){note(e.message,'bad')}}
  name.addEventListener('keydown',e=>{if(e.key==='Enter')keep()})
  return [el('h4',{text:'Your builds'}),el('p',{class:'g-soft',text:'A build is a list of parts and settings. You or the mechanic work through it by hand.'}),
   el('div',{class:'g-row g-keep'},name,button('Note this car down',keep)),mine.length?el('div',{class:'g-list'},...mine.map(n=>buildRow({own:n,name:n}))):null,
   ...(book.builds?.length?[el('h4',{text:'Builds of the workshop'}),el('div',{class:'g-list'},...book.builds.map(buildRow))]:[])].filter(Boolean)
 }
 // ---------- long lists ----------
 // Only the rows in view are in the page. A row that has the focus stays until it loses it.
 const ROW=54
 function long(rows){const box=el('div',{class:'g-long',role:'group'});box.live=new Map();box.set=l=>{box.rows=l;box.style.height=l.length*ROW+'px';for(const e of box.live.values())e.remove();box.live.clear();fill(box)};box.rows=rows;box.style.height=rows.length*ROW+'px';return box}
 function fill(box){
  if(!box.isConnected||!box.rows)return;const y=ui.body.getBoundingClientRect().top-box.getBoundingClientRect().top,from=clamp(Math.floor(y/ROW)-5,0,box.rows.length),to=clamp(Math.ceil((y+ui.body.clientHeight)/ROW)+5,0,box.rows.length)
  for(const [i,e] of box.live)if((i<from||i>=to)&&!e.contains(document.activeElement)){e.remove();box.live.delete(i)}
  let ref=box.firstChild;for(let i=from;i<to;i++){let e=box.live.get(i);if(!e){e=box.rows[i]();e.style.top=i*ROW+'px';e.dataset.row=i;box.live.set(i,e);while(ref&&+ref.dataset.row<i)ref=ref.nextSibling;box.insertBefore(e,ref)}else ref=e.nextSibling}
 }
 const fillAll=()=>{for(const b of ui.body.querySelectorAll('.g-long'))fill(b)}
 ui.body.addEventListener('scroll',fillAll,{passive:true})
 const partRow=p=>el('button',{class:'g-item',onclick:()=>select(p,{go:true})},el('div',{},el('b',{text:p.def.name}),el('small',{text:(p.def.sub||names.get(p.def.group)||'')+(p.screws.length?' · '+plural(p.screws.length,'screw'):'')})))
 let shownGroup=null
 function partsPanel(){
  const find=el('input',{type:'search',placeholder:'Search parts and screws','aria-label':'Search parts and screws',value:query,oninput:e=>{query=e.target.value;list.replaceChildren(...rows());fillAll()}}),list=el('div',{class:'g-list'})
  const rows=()=>{
   const w=query.trim().toLowerCase().split(/\s+/).filter(Boolean),has=(...l)=>{const t=[...l,...l.map(x=>window.words?.say(x))].join(' ').toLowerCase();return w.every(x=>t.includes(x))}
   if(w.length){const ps=[...parts.values()].filter(p=>has(p.def.name,p.def.sub||'',names.get(p.def.group)||'')),fs=SCREWS.filter(f=>has(f.def.name,f.def.thread,f.part?.def.name||''))
    return ps.length+fs.length?[el('p',{class:'g-soft',text:[ps.length&&plural(ps.length,'part'),fs.length&&plural(fs.length,'screw')].filter(Boolean).join(' and ')}),long([...ps.map(p=>()=>partRow(p)),...fs.map(f=>()=>el('button',{class:'g-item',onclick:()=>selectScrew(f,true)},el('div',{},el('b',{text:f.def.name}),el('small',{text:f.def.thread+' · '+(f.part?.def.name||'')}))))])]:[el('p',{class:'g-soft',text:'Nothing matches “'+query+'”.'})]}
   if(shownGroup)return [button('All groups',()=>{shownGroup=null;draw()}),el('h4',{text:names.get(shownGroup)}),long([...parts.values()].filter(p=>p.def.group===shownGroup).map(p=>()=>partRow(p)))]
   return book.groups.map(g=>{const n=[...parts.values()].filter(p=>p.def.group===g.id).length;return el('div',{class:'g-item'},el('button',{class:'g-link',text:g.name,onclick:()=>{query='';shownGroup=g.id;draw()}}),el('small',{text:n+' parts'}))})}
  list.append(...rows());return [el('h3',{text:'The manual'}),el('p',{class:'g-soft',text:'Every part and every screw of this car, how they belong together, and the torque of each screw.'}),find,list]
 }
 let waiting=false
 function draw(){if(waiting)return;waiting=true;requestAnimationFrame(()=>{waiting=false;if(active)drawNow()})}
 function drawNow(){
  const y=ui.body.scrollTop,was=ui.body.dataset.at,at=windy?'wind':tab+(selected?.id||''),f=document.activeElement,mark=ui.body.contains(f)?[...ui.body.querySelectorAll('button,input')].indexOf(f):-1
  if(mark>=0&&/^(search|text)$/.test(f.type)&&(f.type==='search'||f.value))return
  ui.body.replaceChildren(...(windy?tunnel.panel():tab==='part'?partPanel():tab==='talk'?talk.panel():tab==='car'?carPanel():paintPart()).filter(Boolean));ui.body.dataset.at=at;ui.body.scrollTop=was===at?y:0;fillAll()
  if(f===talk.box&&tab==='talk')f.focus({preventScroll:true});else if(mark>=0&&was===at)[...ui.body.querySelectorAll('button,input')][mark]?.focus({preventScroll:true});else if(mark>=0)ui.body.focus({preventScroll:true})
  for(const t of ['part','talk','body','car'])ui['tab_'+t].setAttribute('aria-selected',tab===t)
 }

 /* ---------- a person's hands ---------- */
 // A click sends the hand somewhere; what it holds is moved and turned by dragging.
 // A screw that came out and still sits in the socket or on the key.
 const BIT=3,onBit=()=>{const h=holds(TOOL),t=h&&mech.thing(TOOL,h.i);return t&&SCREWS.find((f,i)=>{const s=mech.thing(SCREW,i);return s?.where===BIT&&s.p.distanceTo(t.p)<.08})},letGo=()=>act(mech.pose.job.on?{do:'off'}:onBit()?{do:'put',what:onBit().id,where:'bag'}:{do:'drop'})
 const fingers=new Map();let travelled=0,mode='',pinch=0,grab=null
 const holds=kind=>mech.pose?.hands.find(h=>h.kind===kind),mineNow=()=>{if(agentBusy){note('The mechanic is at work. Stop the work first, or tell the mechanic','bad');return false}return true}
 function click(h){
  if(windy||!mech.pose||!mineNow())return
  const p=mech.pose,tool=holds(TOOL),part=holds(PART),nut=holds(SCREW),held=part&&(PARTS[part.i]||crates.get(part.i)?.part);knob=null
  if(h.control)return act(holds(CONTROL)?{do:'drop'}:{do:'take',what:'control'})
  if(h.tool!==undefined){const t=tools[h.tool];if(p.hands.some(x=>x.kind===TOOL&&x.i===h.tool)){if(nut&&!p.job.on)return act({do:'put',what:SCREWS[nut.i].id,where:'tool'});if(p.job.on&&p.job.tool===h.tool)act({do:'off'});return}
   return act({do:'take',what:t.id,...(!t.bits&&t.fits.length&&screw&&t.fits.some(([k,s])=>k===screw.def.head&&s===screw.def.size)?{size:bit(screw)}:t.bits||!t.fits.length?{}:{size:sizes(t)[0].text.replace(' mm','')})})}
  if(nut&&!p.job.on&&(h.screw||h.part||h.shell)&&(!h.screw||!h.screw.out||h.screw===SCREWS[nut.i]))return act({do:'on',screw:SCREWS[nut.i].id})
  if(h.screw){const f=h.screw;if(tab==='part')selectScrew(f);screw=f;barKey=''
   if(f.out)return act({do:'take',what:f.id})
   if(tool&&tools[tool.i].gauge)return act({do:'look',at:f.id})
   return act({do:'on',screw:f.id,...(tool?{}:{fingers:true})})}
  if(h.part){const x=h.part;if(tab==='part'&&!h.box)select(x)
   if(held)return h.box||!x.on?null:act({do:'fit',part:held.id})
   if(tool&&tools[tool.i].gauge){const g=(book.gauges||[]).find(g=>g.part===x.id&&g.tool===tools[tool.i].name);return act({do:'measure',part:x.id,...(g?{gauge:g.id}:{})})}
   return act({do:'take',what:x.id,...(h.box?.new?{new:true}:{})})}
  if(h.shell&&held)return act({do:'fit',part:held.id})
  if(h.floor){
   if(held&&!held.on)return act({do:'put',where:h.floor})
   if(onBit()&&!p.job.on)return act({do:'put',what:onBit().id,where:h.y>.5?'tray':'bag'})
   if(tool&&h.y>.5&&!p.job.on)return act({do:'put',what:tools[tool.i].id})
   if(nut&&!p.job.on)return act({do:'put',where:h.y>.5?'tray':'bag'})
   return act({do:'go',to:h.y>.5&&h.floor[1]>0?'cart':h.floor})}
 }
 const closer=h=>{if(!mineNow())return;const id=h.screw?.id||h.part?.id;if(id){h.screw?selectScrew(h.screw):select(h.part);act({do:'look',at:id})}}
 // What a drag that starts here moves: the tool or screw at work, the part in the hands, or the view.
 function grabbed(x,y,touch){
  const p=mech.pose;if(!p||windy||agentBusy)return null
  if(p.job.on){const f=SCREWS[p.job.screw],c=onScreen(out(b.copy(f.at)),{}),t=p.job.tool>=0?tools[p.job.tool]:null,th=t&&mech.thing(TOOL,p.job.tool);let r=touch?96:84;if(t&&!t.row[6]){const g=onScreen(a.set(0,t.row[3],t.row[0]).applyQuaternion(th.q).add(th.p),{});r=Math.max(r,Math.hypot(g.x-c.x,g.y-c.y)+34)}
   if(Math.hypot(x-c.x,y-c.y)<r)return {kind:'turn',angle:Math.atan2(y-c.y,x-c.x),at:c,since:performance.now(),steady:false,sum:0}}
  const h=p.hands.find(h=>h.kind===PART);if(h){const o=pick(x,y,touch),t=mech.thing(PART,h.i),x_=PARTS[h.i];if(inHand(o)||p.hands.some(k=>k.kind===PART&&(q=>Math.hypot(q.x-x,q.y-y)<70)(onScreen(a.fromArray(k.at),{}))))return {kind:'move',t,on:!!x_?.on}}
  if(p.hands.some(h=>h.kind===CONTROL)&&pick(x,y,touch).control)return {kind:'lift',y,way:0}
  return null
 }
 // Clockwise on screen tightens when the head faces us; from behind it is mirrored.
 const facing=()=>{const f=SCREWS[mech.pose.job.screw];turnOf(f,q);b.set(0,1,0).applyQuaternion(q);return out(a.copy(f.at)).sub(camera.position).dot(b)>0?-1:1}
 function drag(x,y,dx,dy,e){
  const g=grab;touched=clock
  if(g.kind==='turn'){
   const f=SCREWS[mech.pose.job.screw];onScreen(out(b.copy(f.at)),g.at);const n=Math.atan2(y-g.at.y,x-g.at.x);let d=((n-g.angle+Math.PI*3)%TAU)-Math.PI;g.angle=n;if(Math.hypot(x-g.at.x,y-g.at.y)<12)return
   if(g.steady){stopHands();g.steady=false}d*=facing();g.sum+=Math.abs(d);const t=mech.pose.job.tool>=0?tools[mech.pose.job.tool]:null;push(null,d,t?.row[4]?way:0);if(!t?.row[4]&&Math.abs(d)>.02)way=Math.sign(d)
  }else if(g.kind==='move'){
   const d=g.t.p.distanceTo(camera.position),k=d*2*Math.tan(camera.fov*Math.PI/360)/vh,p=mech.pose;a.set(1,0,0).applyQuaternion(camera.quaternion).multiplyScalar(dx*k);b.set(0,1,0).applyQuaternion(camera.quaternion).multiplyScalar(-dy*k);a.add(b)
   // Drawing the mouse to oneself pulls a part that still sits on the car to oneself.
   if(g.on||e?.shiftKey){b.set(p.body[0]-g.t.p.x,0,p.body[1]-g.t.p.z).normalize();a.addScaledVector(b,dy*k)}push([a.x,a.y,a.z])
  }else if(g.kind==='lift'){const w=y<g.y-10?1:y>g.y+10?-1:0;if(w!==g.way){g.way=w;w?act({do:'lift',height:w>0?1.7:0}):stopHands()}}
 }
 const steady=on=>{if(on){if(mech.pose?.job.on)act(way>0&&!tools[mech.pose.job.tool]?.reads?{do:'turn',until:'snug'}:{do:'turn',turns:99*way},true)}else stopHands()}
 function drop(){if(!grab)return;if(grab.kind==='turn'&&grab.steady||grab.kind==='lift'&&grab.way)stopHands();grab=null}

 /* ---------- input ---------- */
 const listen=(t,n,f,o)=>{const g=e=>{if(active)f(e)};t.addEventListener(n,g,o)}
 listen(canvas,'pointerdown',e=>{touched=clock;canvas.setPointerCapture(e.pointerId);if(document.activeElement!==document.body)document.activeElement?.blur?.();fingers.set(e.pointerId,{x:e.clientX,y:e.clientY});if(fingers.size===1){travelled=0;grab=e.button===0?grabbed(e.clientX,e.clientY,e.pointerType==='touch'):null;mode=grab?'hand':e.button===2||e.button===1||e.shiftKey?'pan':'orbit';mode_ho=performance.now()}else{drop();mode='pinch';const [a,b]=fingers.values();pinch=Math.hypot(a.x-b.x,a.y-b.y)}})
 let mode_ho=0
 const slide=(dx,dy)=>{const k=eye.dist*2*Math.tan(camera.fov*Math.PI/360)/vh;a.set(1,0,0).applyQuaternion(camera.quaternion);b.set(0,1,0).applyQuaternion(camera.quaternion);want.at.addScaledVector(a,-dx*k).addScaledVector(b,dy*k);want.at.set(clamp(want.at.x,-5.5,5.5),clamp(want.at.y,0,3),clamp(want.at.z,-4.5,4.5))}
 // Whoever moves the camera keeps that view.
 const takeOver=()=>{if(mode_==='watch'&&!windy){setMode('free');touched=clock}}
 const zoom=k=>{takeOver();if(own_()&&!windy)gaze.fov=clamp(gaze.fov*k,22,78);else want.dist=clamp(want.dist*k,.25,8.2);home=false}
 listen(canvas,'pointermove',e=>{
  const f=fingers.get(e.pointerId);if(!f){if(e.pointerType!=='touch'){px=e.clientX;py=e.clientY;ask=true}return}
  const dx=e.clientX-f.x,dy=e.clientY-f.y;f.x=e.clientX;f.y=e.clientY;travelled+=Math.abs(dx)+Math.abs(dy);touched=clock
  if(mode==='hand'){if(travelled>5)drag(e.clientX,e.clientY,dx,dy,e)}
  else if(mode==='pinch'&&fingers.size>1){const [a,b]=fingers.values(),d=Math.hypot(a.x-b.x,a.y-b.y);zoom(pinch/Math.max(20,d));pinch=d;if(!own_())slide(dx/2,dy/2)}
  else if(travelled>4){takeOver();home=false
   if(own_()&&!windy){const k=camera.fov*Math.PI/180/vh;gaze.yaw+=dx*k;gaze.pitch=clamp(gaze.pitch+dy*k,-1.45,1.2)}
   else if(mode==='pan')slide(dx,dy);else{want.yaw-=dx*.0062;want.pitch=clamp(want.pitch+dy*.0052,-1.25,1.45)}}
  dirty=true
 })
 for(const n of ['pointerup','pointercancel'])listen(canvas,n,e=>{
  const had=fingers.delete(e.pointerId);if(!had||fingers.size){if(fingers.size===1)mode='orbit';return}
  const long_=performance.now()-mode_ho>550,g=grab;drop();if(n==='pointerup'&&travelled<6&&!windy&&!(g?.kind==='turn'&&g.steady)){const h=beyond(e.clientX,e.clientY,e.pointerType==='touch');if(e.button===2||e.pointerType==='touch'&&long_)closer(h);else click(h)}
  mode=''
 })
 // A button that the mouse has pressed gives the keys back to the hands.
 listen(ui.root,'pointerup',e=>{const b=e.target.closest?.('button');if(b&&e.pointerType!=='')setTimeout(()=>{if(document.activeElement===b)b.blur()},0)})
 listen(canvas,'pointerleave',()=>{hover=hoverScrew=null;ui.tip.hidden=true;dirty=true})
 listen(canvas,'contextmenu',e=>e.preventDefault())
 const twist=n=>{const t=mech.pose?.job.tool>=0?tools[mech.pose.job.tool]:null;push(null,n,t?.row[4]?way:0)},click_=n=>{const k=knob,d=k.def,v=+clamp(d.min+Math.round((k.value-d.min)/(d.step||1)+n)*(d.step||1),d.min,d.max).toFixed(6);if(v===k.value)return;k.value=v;barKey='';clearTimeout(click_.t);click_.t=setTimeout(()=>act({do:'adjust',id:k.id,value:k.value}),260)}
 listen(canvas,'wheel',e=>{e.preventDefault();touched=clock;const n=clamp(e.deltaY,-120,120);if(knob)click_(-Math.sign(n));else if(mech.pose?.job.on&&!windy&&!agentBusy&&!e.ctrlKey)twist(-n/120*.45);else zoom(Math.exp(n*.0014));dirty=true},{passive:false})
 // Walking with the keys: a step ahead of where the eyes look.
 const keys=new Set();let nextStep=0
  let bent=0                        // how far down in the knees, 0 to 1
 const crouch=d=>{if(!mech.pose||agentBusy)return;bent=clamp(Math.round(hips(mech.pose.body).knees*2+d)/2,0,1);act({do:'go',crouch:bent},true);touched=clock}
 function walk(f,r){if(!mech.pose||agentBusy||clock<nextStep)return;nextStep=clock+.28;const y=own_()?gaze.yaw:Math.atan2(want.at.x-camera.position.x,want.at.z-camera.position.z),b=mech.pose.body;act({do:'go',crouch:Math.round(hips(b).knees*2)/2,to:[b[0]+(Math.sin(y)*f-Math.cos(y)*r)*.7,b[1]+(Math.cos(y)*f+Math.sin(y)*r)*.7]},true);touched=clock}
 listen(window,'keydown',e=>{
  if(/INPUT|SELECT|TEXTAREA/.test(e.target.tagName)&&e.target.type!=='range'||e.metaKey||e.ctrlKey||e.altKey)return;const k=e.key.toLowerCase()
  if(windy){if(k==='escape')toTunnel(false);return}
  if(k==='escape'){if(knob){knob=null;barKey=''}else if(busy)stopHands();else if(selected){selected=screw=null;moving=dirty=true;draw()}else close()}
  else if((k==='e'||k==='q')&&!e.repeat){if(!agentBusy&&mech.pose?.job.on){way=k==='e'?1:-1;steady(true);keys.add(k)}}
  else if(/^arrow/.test(k)&&knob){e.preventDefault();click_(/right|up/.test(k)?1:-1)}
  else if('wasd'.includes(k)&&k.length===1)keys.add(k)
  else if(k==='c'||k==='v')crouch(k==='c'?1:-1)
  else if(k==='r'){way=-way;push(null,0,way);barKey=''}
  else if(k===' '&&e.target===document.body){e.preventDefault();if(!agentBusy)letGo()}
  else if(k==='/'){e.preventDefault();tab='part';selected=null;open_();draw();setTimeout(()=>ui.body.querySelector('[type=search]')?.focus(),40)}
  else if(k==='x')ui.xray.click();else if('1234'.includes(k))Object.values(ui.modes)[+k-1].click()
 })
 listen(window,'keyup',e=>{const k=e.key.toLowerCase();if(keys.delete(k)&&(k==='e'||k==='q'))steady(false)})
 // Gamepad: left stick walks, right stick looks, the triggers turn, A takes or puts what is in the middle of the picture, B lets go, the cross raises and lowers the car.
 let was_=[],pull=0
 function pad(dt){
  const g=[...navigator.getGamepads?.()||[]].find(Boolean);ui.cross.hidden=!g||windy;if(!g||windy||!mech.pose)return;const dead=x=>Math.abs(x)<.16?0:x,[lx,ly,rx,ry]=g.axes.map(dead),on=g.buttons.map(b=>b.pressed),hit=i=>on[i]&&!was_[i],gone=i=>!on[i]&&was_[i]
  if(rx||ry){takeOver();touched=clock;if(own_()){gaze.yaw-=rx*dt*2.4;gaze.pitch=clamp(gaze.pitch-ry*dt*1.8,-1.45,1.2)}else{want.yaw-=rx*dt*2;want.pitch=clamp(want.pitch+ry*dt*1.4,-1.2,1.4)}dirty=true}
  if((lx||ly)&&mech.pose.job.on===false){const p=holds(PART);if(p&&on[4]){const k=.5*dt;a.set(lx*k,0,ly*k).applyQuaternion(camera.quaternion);push([a.x,a.y,a.z])}else walk(-ly,lx)}
  const w=(g.buttons[7]?.value>.2?1:0)-(g.buttons[6]?.value>.2?1:0);if(w!==pull){pull=w;if(w&&mech.pose.job.on){way=w;steady(true)}else if(!w)stopHands()}
  if(hit(0))click(beyond((vw-free.r)/2,vh/2,true));if(hit(2))closer(pick((vw-free.r)/2,vh/2,true));if(hit(1))letGo();if(hit(3)){way=-way;push(null,0,way);barKey=''}
  if(holds(CONTROL)){if(hit(12))act({do:'lift',height:1.7});if(hit(13))act({do:'lift',height:0});if(gone(12)||gone(13))stopHands()}was_=on
 }
 function hoverNow(){
  ask=false;if(fingers.size||windy)return;const h=beyond(px,py),same=h.part===hover&&(h.screw||null)===hoverScrew;hover=h.box?null:h.part||null;hoverScrew=h.screw||null
  const t=h.control?'Switch of the lift':h.tool!==undefined?tools[h.tool].name:h.screw?h.screw.def.name+', '+bitName(h.screw):h.part?.def.name;ui.tip.hidden=!t;if(t){ui.tip.textContent=t;ui.tip.style.transform=`translate(${Math.min(px+16,vw-220)}px,${py+18}px)`}
  canvas.style.cursor=t?'pointer':'grab';if(!same)dirty=true
 }

 /* ---------- lifecycle ---------- */
 let nextShadow=0
 function frame(dt){
  if(!active)return;clock+=dt;ask_();listen_();fit();pad(dt);if(ask&&!mode&&clock>nextHover){nextHover=clock+.09;hoverNow()}mech.sound(noise)
  if(grab?.kind==='turn'&&!grab.steady&&travelled<6&&performance.now()-grab.since>330){grab.steady=true;steady(true)}
  if(keys.size){const f=(keys.has('w')?1:0)-(keys.has('s')?1:0),r=(keys.has('d')?1:0)-(keys.has('a')?1:0);if(f||r)walk(f,r)}
  if(mech.frame(Math.min(dt,.5),own_(),!windy,!!grab||!!keys.size,busy||agentBusy||clock-touched<2&&mode_!=='watch',mode_==='watch'&&!settled?null:camera.position)){dirty=true;shadow=true}
  layout();if(look(dt))dirty=true;if(windy&&tunnel.frame(Math.min(dt,.05)))dirty=true
  if(!windy)drawBar();if(!dirty)return
  dirty=false;frameView()
  const h=mech.pose?.hands.find(h=>h.kind===PART),held=h&&(PARTS[h.i]||crates.get(h.i)?.part),at_=held&&!held.on&&!agentBusy?mech.thing(PART,h.i):null,seat=placeOn&&at_&&at_.p.distanceTo(out(b.copy(held.rest)))>.16?held:null;if(seat){outlinePart(ghosts,seat,PLACE);ghosts.position.copy(seat.rest);ghosts.quaternion.copy(seat.turn)}else outlinePart(ghosts,tab==='part'&&mode_==='free'?selected:null,GLOW)
  outlinePart(hoverGhost,hover&&hover!==selected&&!hoverScrew&&visible(hover)?hover:null,SOFT)
  const n=mech.pose?.hands.find(h=>h.kind===SCREW),s=n&&!mech.pose.job.on?SCREWS[n.i]:hoverScrew||(tab==='part'&&mode_==='free'?screw:null);collar.visible=!!s;if(s){if(n&&s===SCREWS[n.i]||s.out&&!s.seen)hole(s,collar.position);else collar.position.copy(s.at);turnOf(s,collar.quaternion);collar.scale.setScalar(s.flats*1.05)}
  const due=clock>=nextShadow;if(shadow&&due)nextShadow=clock+(quality==='Low'?.16:.03);thrift.update(shadow&&due);renderer.shadowMap.autoUpdate=false;renderer.shadowMap.needsUpdate=shadow&&due;if(due)shadow=false;else if(shadow)dirty=true
  const sky=renderer.toneMappingExposure;renderer.toneMappingExposure=EXPOSURE;renderer.render(scene,camera);renderer.toneMappingExposure=sky;noise?.shop?.ear(camera);placeRing()
 }
 let nextHover=0
 async function open(done,{part=null,at=null}={}){
  exit=done;mark=(await post({op:'since'})).mark;const s=await post({op:'state'});touchedNews=0;ready=s.inspect;mine=s.mine||[];see=null;boxed=-1;saidN=0;pending=null;halt=false;apply(s.state)
  const h=(await post({op:'hands',see:null,boxed:-1})).hands;see=h.now;boxed=h.boxed??-1;saidN=h.said?.n||0;boxesOf(h);takes=h.takes||{};mech.film.speed=speed=h.speed;mech.film.hurry=speed>=16;agentBusy=h.agent;mech.film.whole(h.all,h.pose)
  renderer.shadowMap.autoUpdate=false;active=true;vw=0;host.hidden=false;document.body.classList.add('in-garage');canvas.style.touchAction='none';ui.panel.classList.toggle('down',!wide());moving=dirty=true;settled=false;measure=true;barKey='';const b=mech.pose.body;gaze.yaw=gaze.y=Math.atan2(-b[0],-b[1]);gaze.pitch=gaze.x=-.22
  drawBar();drawNow();fit();for(const n of ANGLES)eye[n]=want[n];eye.at.copy(want.at)
  if(part&&parts.has(part)){select(parts.get(part),{go:true})}ui.back.focus({preventScroll:true});await talk.fetchNew();talk.forget();if(at){tab=at==='parts'||at==='order'?'part':at;open_();draw()}
 }
 async function close(){
  if(windy)toTunnel(false);if(agentBusy)note('The mechanic goes on working while you are away');else{stopHands();for(let i=0;i<40&&asking;i++)await new Promise(r=>setTimeout(r,25))}
  active=false;host.hidden=true;document.body.classList.remove('in-garage');canvas.style.cursor=canvas.style.touchAction='';renderer.shadowMap.autoUpdate=true;view.setQuality(view.info().quality)
  try{if(!agentBusy)await post({op:'leave'});ready=(await post({op:'inspect'})).inspect}catch{}
  exit?.(ready?.ready===false?'The car cannot move':'The car can move',{ready:ready?.ready!==false,damaged:[...parts.values()].some(p=>p.damage&&p.damage.kind!=='repaired')})
 }
 return {open,close,frame,wind:toTunnel,get tunnel(){return tunnel},get active(){return active},parts,screws,knobs,book,mech,look,unpack,
  // Handles for tests and for the console.
  go:{thrift,select:id=>select(parts.get(id),{go:true}),screw:id=>selectScrew(screws.get(id),true),mode:setMode,xray:setXray,eye:o=>{setMode('free');Object.assign(want,o);dirty=true},gaze,camera,V:T.Vector3,orbit:{eye,want},dirty:()=>{dirty=shadow=true;nextShadow=0},pick,beyond,act,stop:stopHands,click,screen:p=>onScreen(p,{}),get pose(){return mech.pose},get ready(){return ready},
   // Where a thing is in the room.
   where:id=>{const i=tools.findIndex(t=>t.id===id),t=i>=0&&mech.thing(TOOL,i),f=screws.get(id),p=parts.get(id);if(id==='control')return V(1.86,1.25,.06);if(t)return V(0,tools[i].row[3],tools[i].row[6]?0:tools[i].row[0]*.6).applyQuaternion(t.q).add(t.p);if(f)return out(V().copy(f.at));if(!p)return null;const c=p.box.getCenter(V());return out(p.on?c.applyQuaternion(p.turn).add(p.rest):c.applyQuaternion(p.q).add(p.at))},crate:id=>[...crates.values()].find(c=>c.id===id&&c.new)?.thing?.p.clone(),get busy(){return busy||!!pending},get agent(){return agentBusy},info:()=>renderer.info.render}}
}
