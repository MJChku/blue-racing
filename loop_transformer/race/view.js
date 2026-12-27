// The spectator view. It draws the same race state as the driver's camera but never feeds the model.
import * as T from './assets/three.js'
import {Track,STEP,ROAD,RAIL,smooth,hash,noise} from './track.js'

const SUN=new T.Vector3(.553,.743,.377).normalize()   // the bright spot in sky.hdr
const HAZE=new T.Color('#a9bccb')
const CHUNK=64
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),mix=(a,b,t)=>a+(b-a)*t
export const CAMERAS=['Chase','Bonnet','Cockpit','Trackside']
export const QUALITY={
 Low:{scale:.7,shadow:0,range:700,post:false,trees:.45},
 Medium:{scale:1,shadow:1536,range:1100,post:false,trees:.8},
 High:{scale:1.5,shadow:2048,range:1700,post:true,trees:1}}

async function images(renderer){
 const loader=new T.TextureLoader(),max=renderer.capabilities.getMaxAnisotropy()
 const load=async(file,color,repeat)=>{
  const t=await loader.loadAsync('assets/'+file)
  if(color)t.colorSpace=T.SRGBColorSpace
  if(repeat){t.wrapS=t.wrapT=T.RepeatWrapping;t.anisotropy=Math.min(8,max)}
  return t
 }
 const [road,roadN,grass,forest,trees,sky,hdr]=await Promise.all([load('road.jpg',1,1),load('road-n.jpg',0,1),
  load('grass.jpg',1,1),load('forest.jpg',1,1),load('trees.webp',1),load('sky.jpg',1),new T.HDRLoader().loadAsync('assets/sky.hdr')])
 trees.anisotropy=4;hdr.mapping=T.EquirectangularReflectionMapping
 return {road,roadN,grass,forest,trees,sky,hdr}
}

function geometry(position,index,extra={}){
 const g=new T.BufferGeometry()
 g.setAttribute('position',new T.Float32BufferAttribute(position,3))
 for(const [k,[v,n]] of Object.entries(extra))g.setAttribute(k,new T.Float32BufferAttribute(v,n))
 g.setIndex(index);g.computeVertexNormals()
 return g
}

/* ---------- circuit ---------- */
function roadMaterial(tex){
 const m=new T.MeshStandardMaterial({map:tex.road,normalMap:tex.roadN,normalScale:new T.Vector2(.55,.55),roughness:.86,envMapIntensity:.55})
 m.onBeforeCompile=s=>{
  s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nattribute vec3 lane;varying vec3 vLane;')
   .replace('#include <begin_vertex>','#include <begin_vertex>\nvLane=lane;')
  s.fragmentShader=s.fragmentShader.replace('#include <common>',`#include <common>
varying vec3 vLane;
float h1(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float n1(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+vec2(1,1)),f.x),f.y);}
float rubber,paint;`)
  .replace('#include <map_fragment>',`#include <map_fragment>
float y=vLane.x,along=vLane.y;
diffuseColor.rgb=vec3(dot(diffuseColor.rgb,vec3(.33)))*vec3(.62,.63,.66);
// Resurfaced sections, cracks along the seam and broad staining.
float section=h1(vec2(floor(along/173.),3.));
diffuseColor.rgb*=mix(.74,1.16,section)*(.84+.32*n1(vec2(y*.35,along*.045)));
diffuseColor.rgb*=1.-.35*smoothstep(.05,.0,abs(y+.15*n1(vec2(along*.3,1.))))*step(.45,section);
float off=y-vLane.z;
rubber=(exp(-pow((off-.78)/.34,2.))+exp(-pow((off+.78)/.34,2.)))*(.55+.45*n1(vec2(y*5.,along*.06)));
rubber+=.35*exp(-pow(off/1.9,2.));
diffuseColor.rgb*=1.-.46*clamp(rubber,0.,1.);
paint=smoothstep(.09,.07,abs(abs(y)-5.72))*(.72+.28*n1(vec2(y*9.,along*2.)));
diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.72),paint);`)
  .replace('#include <roughnessmap_fragment>','#include <roughnessmap_fragment>\nroughnessFactor=clamp(roughnessFactor-.2*clamp(rubber,0.,1.)-.2*paint,.3,1.);')
 }
 return m
}
function groundMaterial(tex){
 const m=new T.MeshStandardMaterial({map:tex.grass,roughness:1,envMapIntensity:.35})
 m.onBeforeCompile=s=>{
  s.uniforms.forest={value:tex.forest}
  s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nattribute float wood;varying float vWood;varying vec3 vAt;')
   .replace('#include <begin_vertex>','#include <begin_vertex>\nvWood=wood;vAt=position;')
  s.fragmentShader=s.fragmentShader.replace('#include <common>',`#include <common>
uniform sampler2D forest;varying float vWood;varying vec3 vAt;
float h1(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float n1(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+vec2(1,1)),f.x),f.y);}`)
  .replace('#include <map_fragment>',`
vec3 lawn=texture2D(map,vAt.xz*.31).rgb*.6+texture2D(map,vAt.zx*.043).rgb*.4;
lawn=mix(lawn*vec3(.36,.62,.24),lawn*vec3(.60,.70,.33),n1(vAt.xz*.021)*.75);
lawn*=.72+.5*n1(vAt.xz*.13);
vec3 floorc=texture2D(forest,vAt.xz*.17).rgb*vec3(.5,.55,.38);
diffuseColor.rgb=mix(lawn,floorc,vWood);`)
 }
 return m
}
// Television camera posts, one every 240 m, just inside the guard rail.
const GAP=240,postAt=(track,k,out)=>track.at(k*GAP+GAP/2-30,(hash(k,5)>.5?1:-1)*7.5,out)
const wooded=(x,z)=>smooth(.40,.56,.65*noise(x/230,z/230)+.35*noise(x/61+9,z/61))

function buildTrack(track,tex,group){
 const chunks=[],n=track.n,p={}
 const road=roadMaterial(tex),land=groundMaterial(tex)
 const kerb=new T.MeshStandardMaterial({vertexColors:true,roughness:.62,envMapIntensity:.5})
 const steel=new T.MeshStandardMaterial({color:'#c3c8c9',metalness:.35,roughness:.5,side:T.DoubleSide})
 const post=new T.MeshStandardMaterial({color:'#8a9093',metalness:.2,roughness:.6})
 const lanes=[-ROAD-.35,-5,-3,-1,1,3,5,ROAD+.35],sides=[ROAD+.3,7.2,8.6,10.5,14,20,28,40,56,75,92]
 const postShape=new T.BoxGeometry(.1,.95,.13),place=new T.Matrix4(),turn=new T.Quaternion(),up=new T.Vector3(0,1,0)
 for(let first=0;first<n;first+=CHUNK){
  const count=Math.min(CHUNK,n-first),g=new T.Group()
  const ribbon=(offsets,height,extra)=>{
   const pos=[],idx=[],w=offsets.length
   for(let k=0;k<=count;k++){
    const s=(first+k)*STEP
    for(const y of offsets){track.at(s,y,p);pos.push(p.x,height(p,y,s),p.z);extra?.(p,y,s,(first+k)%n)}
    if(k<count)for(let j=0;j<w-1;j++){const a=k*w+j,b=a+w;idx.push(a,a+1,b,a+1,b+1,b)}
   }
   return [pos,idx]
  }
  {const lane=[],uv=[],[pos,idx]=ribbon(lanes,(q,y)=>q.y+.035*(1-(y/ROAD)**2),(q,y,s,i)=>{
    lane.push(y,s,-2.6*Math.tanh(90*track.bend[i]));uv.push(y/3.2,s/3.2)})
   const m=new T.Mesh(geometry(pos,idx,{lane:[lane,3],uv:[uv,2]}),road);m.receiveShadow=true;g.add(m)}
  for(const side of [-1,1]){
   const offsets=sides.map(y=>y*side);if(side<0)offsets.reverse()
   const wood=[],uv=[],[pos,idx]=ribbon(offsets,(q,y)=>track.ground(q.x,q.z)+(Math.abs(y)<7?.02:0),(q,y)=>{
     uv.push(q.x*.3,q.z*.3);wood.push(wooded(q.x,q.z)*smooth(10,17,Math.abs(y)))})
   const m=new T.Mesh(geometry(pos,idx,{wood:[wood,1],uv:[uv,2]}),land);m.receiveShadow=true;g.add(m)
   // Guard rail with a W-shaped profile.
   const shape=[[0,.36],[.07,.43],[.07,.5],[0,.56],[.07,.62],[.07,.69],[0,.76]],rp=[],ri=[]
   for(let k=0;k<=count;k++){
    track.at((first+k)*STEP,side*(RAIL+.08),p)
    for(const [o,h] of shape)rp.push(p.x+p.tz*side*o,p.y+h,p.z-p.tx*side*o)
    if(k<count)for(let j=0;j<6;j++){const a=k*7+j,b=a+7;ri.push(a,b,a+1,a+1,b,b+1)}
   }
   const rail=new T.Mesh(geometry(rp,ri),steel);rail.castShadow=true;g.add(rail)
   const posts=new T.InstancedMesh(postShape,post,count)
   for(let k=0;k<count;k++){
    track.at((first+k)*STEP,side*(RAIL+.2),p);turn.setFromAxisAngle(up,Math.atan2(p.tx,p.tz))
    posts.setMatrixAt(k,place.compose(new T.Vector3(p.x,p.y+.36,p.z),turn,new T.Vector3(1,1,1)))
   }
   posts.computeBoundingSphere();g.add(posts)
   // Kerbs on bends.
   const kp=[],kc=[],ki=[]
   for(let k=0;k<count*2;k++){
    const s=(first+k/2)*STEP,b=track.bend[Math.floor(first+k/2)%n]
    if(Math.abs(b)<.0075)continue
    const red=(first*2+k)%2,a=kp.length/3
    for(const e of [0,1])for(const [y,h] of [[ROAD-.02,.035],[ROAD+.35,.075],[ROAD+.95,.05]]){
     track.at(s+e*STEP/2,side*y,p);kp.push(p.x,p.y+h,p.z);kc.push(...(red?[.52,.035,.03]:[.72,.72,.7]))}
    for(const j of [0,1])side>0?ki.push(a+j,a+j+1,a+j+3,a+j+1,a+j+4,a+j+3):ki.push(a+j,a+j+3,a+j+1,a+j+1,a+j+3,a+j+4)
   }
   if(ki.length){const m=new T.Mesh(geometry(kp,ki,{color:[kc,3]}),kerb);m.receiveShadow=true;g.add(m)}
  }
  track.at((first+count/2)*STEP,0,p)
  chunks.push({g,x:p.x,z:p.z});group.add(g)
 }
 return {chunks,land}
}

function buildTerrain(track,land,group){
 // Distant hills. The strip beside the road covers everything near the circuit.
 const pos=[],idx=[],wood=[],uv=[],w=track.nx
 for(let j=0;j<track.nz;j++)for(let i=0;i<w;i++){
  const x=track.ox+i*track.cell,z=track.oz+j*track.cell,d=track.nearest(x,z,84).d
  pos.push(x,track.dem(x,z)-(d<84?mix(7,.4,smooth(40,84,d)):.1),z);wood.push(wooded(x,z));uv.push(x*.3,z*.3)
  if(i<w-1&&j<track.nz-1){const a=j*w+i;idx.push(a,a+w,a+1,a+1,a+w,a+w+1)}
 }
 const m=new T.Mesh(geometry(pos,idx,{wood:[wood,1],uv:[uv,2]}),land)
 group.add(m)
}

function buildTrees(track,tex,group){
 // Crossed sprites baked from scanned trees.
 const quad=[],uv=[],idx=[]
 for(const a of [0,Math.PI/2]){
  const c=Math.cos(a)/2,s=Math.sin(a)/2,o=quad.length/3
  quad.push(-c,0,-s, c,0,s, c,1,s, -c,1,-s);uv.push(0,0,1,0,1,1,0,1);idx.push(o,o+1,o+2,o,o+2,o+3)
 }
 const base=geometry(quad,idx,{uv:[uv,2]})
 base.setAttribute('normal',new T.Float32BufferAttribute(Array.from({length:8},()=>[0,1,0]).flat(),3))
 const mat=new T.MeshLambertMaterial({map:tex.trees,alphaTest:.3,alphaToCoverage:true,side:T.DoubleSide,color:'#ffffff',emissive:'#26331a',emissiveIntensity:.55})
 const atlas=s=>{
  s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nattribute float kind;')
   .replace('#include <uv_vertex>','#include <uv_vertex>\nvMapUv=vec2((uv.x*.97+.015+kind)*.25,uv.y*.995);')
 }
 mat.onBeforeCompile=s=>{atlas(s)
  // Both faces of a sprite are lit from above.
  s.fragmentShader=s.fragmentShader.replace('#include <normal_fragment_begin>','vec3 normal=normalize(vNormal);vec3 nonPerturbedNormal=normal;')
 }
 const depth=new T.MeshDepthMaterial({depthPacking:T.RGBADepthPacking,map:tex.trees,alphaTest:.38,side:T.DoubleSide});depth.onBeforeCompile=atlas
 const cells=new Map(),size=256,posts=Array.from({length:Math.floor(track.length/GAP)},(_,k)=>postAt(track,k,{}))
 const add=(x,z,near)=>{
  const q=track.nearest(x,z,90);if(near?q.d<11.5||q.d>72:q.d<=72)return
  const w=wooded(x,z),edge=near?.16*smooth(40,12,q.d):0
  if(hash(x*.37,z*.71)>w+edge)return
  if(near&&posts.some(c=>(c.x-x)**2+(c.z-z)**2<150))return
  const k=Math.floor(x/size)*4096+Math.floor(z/size);if(!cells.has(k))cells.set(k,[])
  const r=hash(x,z),kind=r<.34?0:r<.6?1:r<.8?2:3,h=(kind===3?8:12)+hash(z,x)*(near?9:11)
  cells.get(k).push({x,z,y:track.ground(x,z)-.4,h,w:h*(kind===3?.85:.58)*(near?1:1.35),kind,a:hash(x+3,z)*6.28,r:hash(x,z+7)})
 }
 const x1=track.ox+(track.nx-1)*track.cell,z1=track.oz+(track.nz-1)*track.cell
 for(let i=0;i<track.n;i+=2)for(const side of [-1,1])for(let k=0;k<9;k++){
  const y=side*(12+k*6.6+hash(i,k+side)*5),p=track.at(i*STEP+hash(k,i)*8,y,{});add(p.x,p.z,true)
 }
 for(let x=track.ox;x<x1;x+=21)for(let z=track.oz;z<z1;z+=21)add(x+hash(x,z)*19,z+hash(z,x)*19,false)
 const m=new T.Matrix4(),q=new T.Quaternion(),up=new T.Vector3(0,1,0),col=new T.Color(),list=[]
 for(const trees of cells.values()){
  trees.sort((a,b)=>a.r-b.r)
  const g=base.clone(),mesh=new T.InstancedMesh(g,mat,trees.length)
  g.setAttribute('kind',new T.InstancedBufferAttribute(Float32Array.from(trees,t=>t.kind),1))
  let sx=0,sz=0
  trees.forEach((t,i)=>{
   mesh.setMatrixAt(i,m.compose(new T.Vector3(t.x,t.y,t.z),q.setFromAxisAngle(up,t.a),new T.Vector3(t.w,t.h,t.w)))
   const v=1.0+.65*hash(t.x,1);mesh.setColorAt(i,col.setRGB(v*(.72+.2*hash(t.z,2)),v,v*.82));sx+=t.x;sz+=t.z
  })
  mesh.castShadow=true;mesh.customDepthMaterial=depth;mesh.computeBoundingSphere()
  list.push({g:mesh,x:sx/trees.length,z:sz/trees.length,count:trees.length});group.add(mesh)
 }
 return list
}

function decal(track,group,material,s,y0,y1,length){
 // A painted patch that follows the road surface.
 const pos=[],uv=[],idx=[],p={},rows=Math.ceil(length/2)
 for(let k=0;k<=rows;k++)for(const e of [0,1]){
  track.at(s+length*k/rows,mix(y0,y1,e),p);pos.push(p.x,p.y+.045,p.z);uv.push(e,k/rows)
  if(k<rows&&!e){const a=k*2;idx.push(a,a+1,a+2,a+1,a+3,a+2)}
 }
 const m=new T.Mesh(geometry(pos,idx,{uv:[uv,2]}),material);m.receiveShadow=true;group.add(m)
}
function lettering(draw,w=512,h=512){
 const c=document.createElement('canvas');c.width=w;c.height=h;draw(c.getContext('2d'),w,h)
 const t=new T.CanvasTexture(c);t.colorSpace=T.SRGBColorSpace;t.anisotropy=8;return t
}
function dress(track,group){
 // Start line, grid boxes, road graffiti, distance boards and gantries.
 const paint=map=>new T.MeshStandardMaterial({map,transparent:true,roughness:.7,polygonOffset:true,polygonOffsetFactor:-2,depthWrite:false})
 decal(track,group,paint(lettering((c,w,h)=>{for(let i=0;i<24;i++)for(let j=0;j<4;j++){c.fillStyle=(i+j)%2?'#e9e9e6':'#17181a';c.fillRect(i*w/24,j*h/4,w/24,h/4)}},768,64)),0,-5.6,5.6,1.8)
 const words=['VOLLGAS','NOVA','♥ RING','GRÜNE HÖLLE','07','BLUE','EIFEL','GO ATLAS','SORA','20.832','VEGA','ION !!']
 words.forEach((word,i)=>{for(const at of [0,1]){
  const s=700+((i+at*12)*863.7)%19500,y=(hash(i,at)-.5)*4
  decal(track,group,paint(lettering((c,w,h)=>{c.translate(w/2,h/2);c.rotate((hash(i,3+at)-.5)*.3);c.textAlign='center';c.textBaseline='middle'
   c.globalAlpha=.62;c.fillStyle=['#e8e8e4','#dfe6ee','#e9d9a8'][i%3];c.font='700 '+Math.min(230,900/word.length)+'px "Comic Sans MS","Marker Felt",cursive';c.fillText(word,0,0)})),s,y-2,y+2,9)
 }})
 const dark=new T.MeshStandardMaterial({color:'#23272b',metalness:.6,roughness:.5}),q={}
 const banner=text=>new T.MeshStandardMaterial({roughness:.6,map:lettering((c,w,h)=>{c.fillStyle='#0b3fd1';c.fillRect(0,0,w,h);c.fillStyle='#fff'
  c.font='italic 800 84px Saira,Arial';c.textAlign='center';c.textBaseline='middle';c.fillText(text,w/2,h/2+5)},1024,128)})
 for(const [s,text] of [[3,'SLIPSTREAM  /  NORDSCHLEIFE'],[9000,'BERGWERK'],[18700,'DÖTTINGER HÖHE']]){
  track.at(s,0,q);const g=new T.Group();g.position.set(q.x,q.y,q.z);g.rotation.y=Math.atan2(q.tx,q.tz)
  for(const x of [-9.4,9.4]){const leg=new T.Mesh(new T.BoxGeometry(.4,7.4,.4),dark);leg.position.set(x,3.7,0);leg.castShadow=true;g.add(leg)}
  const beam=new T.Mesh(new T.BoxGeometry(19.2,1.5,.5),[dark,dark,dark,dark,banner(text),banner(text)]);beam.position.y=6.7;beam.castShadow=true;g.add(beam)
  group.add(g)
 }
}

/* ---------- car ---------- */
const WHEELS=['WheelFrontL','WheelFrontR','WheelRearL','WheelRearR']
function readCar(gltf){
 // Collapse the static parts to one mesh per material; keep wheels and the steering wheel movable.
 const root=gltf.scene;root.updateMatrixWorld(true)
 const collect=(node,skip,frame)=>{
  const by=new Map(),v=new T.Vector3(),nm=new T.Matrix3(),m=new T.Matrix4()
  const visit=o=>{
   if(skip?.(o))return
   if(o.isMesh){
    const g=o.geometry,key=o.material.name||o.material.uuid;if(!by.has(key))by.set(key,{m:o.material,p:[],n:[],u:[],i:[]})
    const b=by.get(key),start=b.p.length/3,P=g.attributes.position,N=g.attributes.normal,U=g.attributes.uv
    m.multiplyMatrices(frame,o.matrixWorld);nm.getNormalMatrix(m)
    for(let i=0;i<P.count;i++){
     v.fromBufferAttribute(P,i).applyMatrix4(m);b.p.push(v.x,v.y,v.z)
     v.fromBufferAttribute(N,i).applyMatrix3(nm).normalize();b.n.push(v.x,v.y,v.z)
     b.u.push(U?U.getX(i):0,U?U.getY(i):0)
    }
    for(let i=0;i<g.index.count;i++)b.i.push(start+g.index.getX(i))
   }
   o.children.forEach(visit)
  }
  visit(node)
  return [...by.values()].map(b=>{
   const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(b.p,3))
   g.setAttribute('normal',new T.Float32BufferAttribute(b.n,3));g.setAttribute('uv',new T.Float32BufferAttribute(b.u,2));g.setIndex(b.i)
   return {g,m:b.m}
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
 const body=collect(root,o=>WHEELS.includes(o.name)||o===column||/^License|^BodyHeadlights/.test(o.name),new T.Matrix4())
 body.push(...lamps(body))
 const low=Math.min(...wheels.map(w=>w.c.y))-.343
 return {body,wheels,steer,low}
}
const named=(name,o)=>Object.assign(new T.MeshStandardMaterial(o),{name})
const LENS=named('Lens',{color:'#14171b',metalness:.2,roughness:.08}),BEZEL=named('Bezel',{color:'#050607',roughness:.5}),PIPE=named('Pipe',{color:'#8d8984',metalness:1,roughness:.28})
const LAMP=named('Lamp'),BAR=named('Brakelight')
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
class Livery{
 // Materials for one car. Paint, lamps and glass differ from the source file.
 constructor(color){this.color=new T.Color(color);const h=this.color.getHSL({});this.color.setHSL(h.h,Math.min(1,h.s*1.05),h.s<.15?h.l*.82:Math.min(h.l*.68,.42));this.cache=new Map()}
 get(m){
  if(this.cache.has(m))return this.cache.get(m)
  const n=m.name;let out=m
  if(/^Paint 1/.test(n)){
   out=this.paint=new T.MeshPhysicalMaterial({color:this.color,metalness:.4,roughness:.38,clearcoat:1,clearcoatRoughness:.035,envMapIntensity:1.25})
  }else if(/^Paint 2/.test(n))out=new T.MeshPhysicalMaterial({color:'#08090a',metalness:0,roughness:.45,clearcoat:.35,clearcoatRoughness:.2})
  else if(/^Glass/.test(n))out=this.glass=new T.MeshPhysicalMaterial({color:'#0a0e12',metalness:0,roughness:.02,transparent:true,opacity:.42,envMapIntensity:1.5,side:T.DoubleSide,depthWrite:false})
  else if(/^Brakelight/.test(n)){out=this.brake=new T.MeshStandardMaterial({color:'#200',emissive:'#ff1408',emissiveIntensity:1.4,side:T.DoubleSide})}
  else if(/^Headlight/.test(n))out=new T.MeshStandardMaterial({color:'#111',emissive:'#e8f2ff',emissiveIntensity:5})
  else if(/^Signal/.test(n))out=new T.MeshStandardMaterial({color:'#210',emissive:'#ff1a08',emissiveIntensity:.9})
  else if(/^Interior 3|^Interior 2/.test(n))out=new T.MeshStandardMaterial({color:'#24262a',roughness:.75})
  else if(/^Tireside/.test(n))out=new T.MeshStandardMaterial({color:'#0d0d0e',roughness:.75})
  else if(/^Lamp$/.test(n))out=new T.MeshStandardMaterial({color:'#fff',emissive:'#eef5ff',emissiveIntensity:7})
  else if(/^Rim2/.test(n))out=new T.MeshStandardMaterial({color:'#b9bec4',metalness:.95,roughness:.22})
  else if(/^Rim1/.test(n))out=new T.MeshStandardMaterial({color:'#1a1c1f',metalness:.8,roughness:.38})
  else if(/^Brake$/.test(n))out=new T.MeshStandardMaterial({color:'#d8b400',metalness:.2,roughness:.4})
  this.cache.set(m,out);return out
 }
}
const crumple=(x,y,z)=>noise(x*7+31,y*9+z*5)+.5*noise(x*19,z*17+y*13+4)-.75
function dent(source,crush){
 // Push struck corners inward and wrinkle the panels.
 const g=source.clone(),p=g.attributes.position
 for(let i=0;i<p.count;i++){
  const x=p.getX(i),y=p.getY(i),z=p.getZ(i)
  for(let k=0;k<4;k++){
   if(crush[k]<.02)continue
   const left=k%2===0,front=k<2,near=smooth(front?.75:-.55,front?2.35:-1.95,z),side=smooth(-.75,.95,left?x:-x)
   const f=near*side*Math.pow(crush[k],.7);if(f<=.001)continue
   const w=crumple(x,y,z)
   p.setX(i,p.getX(i)+(left?-1:1)*f*(.17+.22*w));p.setY(i,p.getY(i)+f*(.10*w-.03))
   p.setZ(i,p.getZ(i)+(front?-1:1)*f*(.42+.28*w))
  }
 }
 g.computeVertexNormals();return g
}
class RaceCar{
 constructor(near,far,color){
  this.root=new T.Group();this.tilt=new T.Group();this.root.add(this.tilt);this.root.rotation.order=this.tilt.rotation.order='YXZ'
  this.livery=new Livery(color);this.models=[this.assemble(near,true),this.assemble(far,false)];this.spin=0;this.crushed=''
  const shade=new T.Mesh(RaceCar.shadowShape,RaceCar.shadowPaint);shade.position.set(0,.05,.09);shade.rotation.x=-Math.PI/2;shade.renderOrder=1;this.root.add(shade)
 }
 assemble(kit,detail){
  const g=new T.Group(),body=new T.Group();g.add(body);g.position.y=-kit.low
  const mesh=(part,parent)=>{const m=new T.Mesh(part.g,this.livery.get(part.m));m.castShadow=!/^Glass|^Interior|^Floor|^Dash/.test(part.m.name);m.receiveShadow=detail;parent.add(m);m.userData.source=part.g;return m}
  const panels=kit.body.map(p=>mesh(p,body))
  const wheels=kit.wheels.map(w=>{
   const steer=new T.Group(),spin=new T.Group();steer.position.copy(w.c);steer.add(spin);g.add(steer)
   w.spin.forEach(p=>mesh(p,spin));w.still.forEach(p=>mesh(p,steer));return {steer,spin}
  })
  let column
  if(kit.steer){const base=new T.Group();base.applyMatrix4(kit.steer.matrix);column=new T.Group();base.add(column);kit.steer.parts.forEach(p=>mesh(p,column));body.add(base)}
  this.tilt.add(g);return {g,body,panels,wheels,column}
 }
 set(state,at,dt,distance){
  const r=this.root
  r.position.set(at.x,at.y+.03,at.z)
  r.rotation.y=Math.atan2(at.tx,at.tz)-state.yaw;r.rotation.x=-Math.atan(at.slope)
  this.tilt.rotation.set(clamp(-(state.pitch||0)*.0028,-.035,.045),0,clamp(-(state.roll||0)*.0032,-.05,.05))
  const near=distance<34;this.models[0].g.visible=near;this.models[1].g.visible=!near
  this.spin=(this.spin+state.v/.343*dt)%(Math.PI*2)
  const m=this.models[near?0:1],bent=state.body||[0,0,0,0]
  m.wheels.forEach((w,i)=>{
   w.spin.rotation.x=this.spin;w.steer.rotation.set(0,(i<2?-state.steering:0)+(i%2?-1:1)*.35*(bent[i]>.35?bent[i]:0),(i%2?1:-1)*.25*(bent[i]>.35?bent[i]:0),'YXZ')
  })
  if(m.column)m.column.rotation.y=state.steering*5.5
  if(this.livery.brake)this.livery.brake.emissiveIntensity=state.brake>.04?9:1.4
  const key=bent.map(x=>Math.round(x*12)).join()
  if(key!==this.crushed){
   this.crushed=key
   for(const model of this.models)for(const p of model.panels){
    if(p.geometry!==p.userData.source)p.geometry.dispose()
    p.geometry=bent.some(x=>x>.02)?dent(p.userData.source,bent):p.userData.source
   }
   if(this.livery.paint){const worst=Math.max(...bent);this.livery.paint.roughness=.36+.35*worst;this.livery.paint.clearcoat=1-.7*worst}
  }
 }
}
RaceCar.shadowShape=new T.PlaneGeometry(3.1,5.6)

/* ---------- smoke, dust and sparks ---------- */
class Particles{
 constructor(max=420){
  this.max=max;this.next=0;this.life=new Float32Array(max);this.span=new Float32Array(max).fill(1);this.vel=new Float32Array(max*3);this.grow=new Float32Array(max);this.fall=new Float32Array(max)
  const g=new T.BufferGeometry();for(const [k,n] of [['position',3],['tint',4],['size',1]])g.setAttribute(k,new T.BufferAttribute(new Float32Array(max*n),n))
  this.a=g.attributes
  this.mesh=new T.Points(g,new T.ShaderMaterial({transparent:true,depthWrite:false,uniforms:{unit:{value:600}},
   vertexShader:'attribute vec4 tint;attribute float size;uniform float unit;varying vec4 c;void main(){c=tint;vec4 p=modelViewMatrix*vec4(position,1.);gl_PointSize=min(size*unit/max(.1,-p.z),420.);gl_Position=projectionMatrix*p;}',
   fragmentShader:'varying vec4 c;void main(){float d=length(gl_PointCoord-.5)*2.;gl_FragColor=vec4(c.rgb,c.a*smoothstep(1.,.1,d));\n#include <colorspace_fragment>\n}'}))
  this.mesh.frustumCulled=false
 }
 emit(x,y,z,vx,vy,vz,color,alpha,size,grow,span,fall=0){
  const i=this.next;this.next=(i+1)%this.max
  this.a.position.setXYZ(i,x,y,z);this.a.tint.setXYZW(i,...color,alpha);this.a.size.setX(i,size);this.vel.set([vx,vy,vz],i*3)
  this.life[i]=this.span[i]=span;this.grow[i]=grow;this.fall[i]=fall
 }
 step(dt){
  const {position:p,tint:t,size:s}=this.a
  for(let i=0;i<this.max;i++){
   if(this.life[i]<=0){if(s.array[i])s.array[i]=0;continue}
   this.life[i]-=dt
   for(let k=0;k<3;k++)p.array[i*3+k]+=this.vel[i*3+k]*dt
   this.vel[i*3+1]-=this.fall[i]*dt;s.array[i]+=this.grow[i]*dt
   t.array[i*4+3]*=Math.exp(-dt*2.2/this.span[i]);if(this.life[i]<=0)s.array[i]=0
  }
  p.needsUpdate=t.needsUpdate=s.needsUpdate=true
 }
}

/* ---------- view ---------- */
export async function createView(canvas,course,progress=()=>{}){
 const renderer=new T.WebGLRenderer({canvas,antialias:true,powerPreference:'high-performance'})
 renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=1.0
 renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap
 progress('Loading circuit')
 const gltf=new T.GLTFLoader()
 const [tex,terrain,near,far]=await Promise.all([images(renderer),fetch('assets/terrain.bin').then(r=>r.arrayBuffer()),gltf.loadAsync('assets/car.glb'),gltf.loadAsync('assets/car-far.glb')])
 const track=new Track(course,terrain),kits=[readCar(near),readCar(far)]
 const scene=new T.Scene();scene.fog=new T.FogExp2(HAZE,.00042)
 const pm=new T.PMREMGenerator(renderer);scene.environment=pm.fromEquirectangular(tex.hdr).texture;scene.environmentIntensity=.8;pm.dispose();tex.hdr.dispose()
 const glow=document.createElement('canvas');glow.width=64;glow.height=128
 {const c=glow.getContext('2d');c.filter='blur(7px)';c.fillStyle='#000';c.beginPath();c.roundRect(13,16,38,96,9);c.fill()}
 RaceCar.shadowPaint=new T.MeshBasicMaterial({map:new T.CanvasTexture(glow),transparent:true,opacity:.78,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-4})

 const dome=new T.SphereGeometry(6000,48,24,0,Math.PI*2,0,Math.PI*1100/2048);{const u=dome.attributes.uv;for(let i=0;i<u.count;i++)u.setX(i,1-u.getX(i))}
 const sky=new T.Mesh(dome,new T.MeshBasicMaterial({map:tex.sky,side:T.BackSide,fog:false,depthWrite:false,color:new T.Color(1.5,1.5,1.55)}));sky.renderOrder=-1;sky.frustumCulled=false;scene.add(sky)
 const sun=new T.DirectionalLight('#fff0d8',3.6);sun.castShadow=true;scene.add(sun,sun.target)
 Object.assign(sun.shadow.camera,{left:-62,right:62,top:62,bottom:-62,near:10,far:420});sun.shadow.bias=-.0004;sun.shadow.normalBias=.04

 progress('Building the Nordschleife');await new Promise(r=>setTimeout(r))
 const world=new T.Group();scene.add(world)
 const {chunks,land}=buildTrack(track,tex,world);buildTerrain(track,land,world)
 progress('Planting the forest');await new Promise(r=>setTimeout(r))
 const trees=buildTrees(track,tex,world);dress(track,world)
 const dust=new Particles();scene.add(dust.mesh)
 const camera=new T.PerspectiveCamera(55,16/9,.08,7000)
 const cars=new Map(),p={},q={},eye=new T.Vector3(),look=new T.Vector3(),tmp=new T.Vector3()
 let mode='Chase',quality='Medium',set=QUALITY.Medium,composer=null,swing=0,snap=true,clock=0,shake=0,slow=0,scale=1,lastImpact=0

 function size(){
  const w=canvas.clientWidth||1280,h=canvas.clientHeight||720
  const ratio=Math.min(window.devicePixelRatio||1,2)*set.scale*scale
  renderer.setPixelRatio(clamp(ratio,.45,2));renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix()
  dust.mesh.material.uniforms.unit.value=h*renderer.getPixelRatio()*.9
  composer?.setPixelRatio(renderer.getPixelRatio());composer?.setSize(w,h)
 }
 function setQuality(name){
  quality=name;set=QUALITY[name];scale=1
  sun.castShadow=set.shadow>0
  if(set.shadow){sun.shadow.mapSize.set(set.shadow,set.shadow);sun.shadow.map?.dispose();sun.shadow.map=null}
  composer?.dispose();composer=null
  if(set.post){
   composer=new T.EffectComposer(renderer,new T.WebGLRenderTarget(4,4,{type:T.HalfFloatType,samples:4}))
   composer.addPass(new T.RenderPass(scene,camera));composer.addPass(new T.UnrealBloomPass(new T.Vector2(256,256),.22,.5,1.1));composer.addPass(new T.OutputPass())
  }
  for(const t of trees)t.g.count=Math.max(1,Math.round(t.count*set.trees))
  size()
 }
 new ResizeObserver(size).observe(canvas)

 function effects(car,at,dt){
  const c=[at.tx,at.tz]
  if((car.offroad>0&&car.v>6)||Math.abs(car.slip||0)>.12&&car.v>8)for(const side of [-1,1])if(Math.random()<dt*34){
   const grass=car.offroad>0,x=at.x-c[0]*1.3-c[1]*side*.85,z=at.z-c[1]*1.3+c[0]*side*.85
   dust.emit(x,at.y+.2,z,c[0]*car.v*.35+Math.random()-.5,.9,c[1]*car.v*.35+Math.random()-.5,grass?[.42,.35,.22]:[.82,.84,.86],grass?.5:.34,.7,3.2,1.3)
  }
  const hurt=Math.max(car.engine||0,...(car.body||[0]))
  if(hurt>.35&&Math.random()<dt*22*hurt)dust.emit(at.x-c[0]*1.2,at.y+.95,at.z-c[1]*1.2,c[0]*car.v*.6,1.4,c[1]*car.v*.6,car.wrecked?[.12,.12,.13]:[.6,.62,.64],.4,.6,2.6,1.8)
 }
 function crash(at,force){
  shake=Math.min(1,shake+force/9)
  for(let i=0;i<24+force*4;i++)dust.emit(at.x+(Math.random()-.5)*2,at.y+.5,at.z+(Math.random()-.5)*2,(Math.random()-.5)*14+at.tx*9,Math.random()*6,(Math.random()-.5)*14+at.tz*9,[1,.72,.28],1,.09,0,.4+Math.random()*.6,9.8)
 }

 function aim(hero,dt,menu){
  const at=track.at(hero.s,hero.y,p),heading=Math.atan2(at.tz,at.tx)+hero.yaw,fx=Math.cos(heading),fz=Math.sin(heading)
  let fov=55
  const cockpit=mode==='Cockpit'&&!menu
  if(menu){
   const a=heading+2.5+Math.sin(clock*.07)*1.1,r=6.3
   eye.set(at.x+Math.cos(a+Math.PI)*r,at.y+1.15+.35*Math.sin(clock*.11),at.z+Math.sin(a+Math.PI)*r)
   look.set(at.x,at.y+.62,at.z);fov=33;snap=true
   // Leave room for the menu on the left.
   const off=canvas.clientWidth>900?1.15:0;look.x+=Math.sin(a)*off;look.z-=Math.cos(a)*off
  }else if(mode==='Chase'){
   const d=((heading-swing+Math.PI*3)%(Math.PI*2))-Math.PI;swing=snap?heading:swing+d*(1-Math.exp(-dt*7))
   const back=5.4+hero.v*.012-(hero.ax||0)*.018
   eye.set(at.x-Math.cos(swing)*back,at.y+1.72+Math.max(0,-at.slope)*back,at.z-Math.sin(swing)*back)
   eye.y=Math.max(eye.y,track.at(hero.s-back,hero.y,q).y+1.45)
   track.at(hero.s+9,hero.y*.7,q);look.set(mix(at.x+fx*9,q.x,.45),mix(at.y,q.y,.7)+.35,mix(at.z+fz*9,q.z,.45));fov=52+hero.v*.16;snap=false
  }else if(mode==='Trackside'){
   const lap=track.length/GAP,k=Math.floor((hero.s+90)/GAP)%Math.floor(lap)
   postAt(track,k,q);eye.set(q.x,q.y+1.5+hash(k,8)*2.4,q.z);look.set(at.x+fx*1.5,at.y+.6,at.z+fz*1.5)
   fov=clamp(2*Math.atan(6.5/Math.max(7,eye.distanceTo(look)))*57.3,7,62);snap=true
  }else{
   const fwd=cockpit?.42:.62,up=cockpit?1.02:1.18
   const slope=at.slope;eye.set(at.x+fx*fwd,at.y+up+slope*fwd,at.z+fz*fwd)
   track.at(hero.s+22,hero.y*.6,q);look.set(eye.x+fx*20,eye.y+slope*20-(cockpit?.9:1.2),eye.z+fz*20)
   look.x=mix(look.x,q.x,.35);look.z=mix(look.z,q.z,.35);fov=cockpit?66:62+hero.v*.08;snap=true
  }
  camera.position.copy(eye)
  if(!menu){
   const rough=(hero.offroad?.045:.0035)*Math.min(1,hero.v/40)+shake*.16;shake*=Math.exp(-dt*3.2)
   camera.position.x+=(noise(clock*21,1)-.5)*rough*2;camera.position.y+=(noise(clock*23,7)-.5)*rough*2
  }
  camera.up.set(0,1,0);camera.lookAt(look)
  if(!menu&&mode!=='Trackside')camera.rotateZ(clamp((hero.roll||0)*(cockpit?.0016:.0011),-.03,.03))
  if(Math.abs(camera.fov-fov)>.02){camera.fov=fov;camera.updateProjectionMatrix()}
 }

 // list: cars to draw; hero: the followed car.
 function frame(dt,list,hero,menu=false){
  clock+=dt
  const seen=new Set(list.map(c=>c.id))
  for(const [id,c] of cars)if(!seen.has(id)){scene.remove(c.root);cars.delete(id)}
  aim(hero,dt,menu)
  for(const c of list){
   let model=cars.get(c.id)
   if(!model){model=new RaceCar(...kits,c.color);cars.set(c.id,model);scene.add(model.root)}
   const at=track.at(c.s,c.y,q);model.set(c,at,dt,Math.hypot(at.x-camera.position.x,at.z-camera.position.z))
   // Hide the car the camera sits on, and any rival overlapping the chase camera.
   const close=Math.hypot(at.x-camera.position.x,at.z-camera.position.z)<3.6
   model.root.visible=menu||(c.id===hero.id?mode!=='Bonnet':!(close&&mode==='Chase'))
   if(c.id===hero.id&&model.livery.glass)model.livery.glass.opacity=mode==='Cockpit'&&!menu?.07:.42
   if(!menu)effects(c,at,dt)
  }
  if((hero.impact||0)>lastImpact+.3)crash(track.at(hero.s,hero.y,q),hero.impact);lastImpact=hero.impact||0
  dust.step(dt);sky.position.copy(camera.position)
  const at=track.at(hero.s+(menu?0:22),0,q);sun.target.position.set(at.x,at.y,at.z);sun.position.copy(sun.target.position).addScaledVector(SUN,210)
  for(const c of chunks)c.g.visible=Math.hypot(c.x-camera.position.x,c.z-camera.position.z)<set.range+200
  for(const t of trees){const d=Math.hypot(t.x-camera.position.x,t.z-camera.position.z);t.g.visible=d<set.range*1.9;t.g.castShadow=d<330}
  composer?composer.render():renderer.render(scene,camera)
 }
 // Lower the resolution when frames are late: the local model shares this GPU.
 function pace(ms){
  slow=mix(slow,ms,.04)
  if(slow>30&&scale>.6){scale-=.1;slow=20;size()}else if(slow<13&&scale<1){scale+=.1;slow=20;size()}
 }
 setQuality('Medium');scene.updateMatrixWorld()
 return {frame,pace,setQuality,track,renderer,info:()=>({...renderer.info.render,scale,quality}),
  set camera(name){mode=name;snap=true},get camera(){return mode}}
}
