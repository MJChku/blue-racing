// The workshop in the scene: room, tools in their places, and the way to pick them up. Hands work with the pieces that `tool`, `socket` and `extension` give.
import * as T from '../assets/three.js'
import {build,stand} from './room.js'
import {coarse} from './kit.js'
import {model,socket,bit,extension} from './tools.js'
import {skin,geometry,plane,sheet,touch,PAPERS} from './skin.js'
import {ask,cut,fill} from './thrift.js'
const TAU=Math.PI*2,RAD=Math.PI/180,V=(x=0,y=0,z=0)=>new T.Vector3(x,y,z),ONE=V(1,1,1),m4=()=>new T.Matrix4()
const pose=(at,turn,o=m4())=>o.compose(V(...at),new T.Quaternion(turn[1],turn[2],turn[3],turn[0]),ONE)
// One thing that can be taken: its metal, its moving parts and whatever is plugged into it.
class Piece{
 constructor(shop,id,data,size){this.shop=shop;this.id=id;this.data=data;this.size=size;this.parts=[];this.values={};this.matrix=m4();this.with=[];this.on=null;this.shown=true;this.ext=0}
 // At a place in the room, turned by w x y z. `on` names what it lies in, such as a drawer, and moves with that.
 place(at,turn,on=null){return this.put(pose(at,turn),on)}
 put(m,on=null){this.down=on==='floor';this.on=on&&on!=='wall'&&on!=='bench'&&on!=='trolley'&&on!=='floor'?on:null;this.matrix.copy(m);this.draw();return this}
 rest(){for(const w of this.with)w.piece.home?w.piece.rest():w.piece.show(false);this.with=[];this.ext=0;const h=this.home;return h?this.place(h.at,h.turn,h.on):this}
 // A moving part by its name in tools.json: degrees, metres, or the value on its scale.
 move(name,value){this.values[name]=value;this.draw();return this}
 // Puts another piece on this one; it goes along until it is taken off.
 plug(piece,offset){this.with.push({piece,offset});this.draw();return this}
 unplug(piece){this.with=this.with.filter(w=>w.piece!==piece);return this}
 show(x){this.shown=x;const m=this.shop.moves[this.on],seen=x&&!(m?.range&&m.value-m.range[0]<.004);for(const p of this.parts)this.shop.batch.setVisibleAt(p.i,seen);return this}
 draw(){
  const b=this.shop.batch,base=this.shop.drawn(this.on,tmp).multiply(this.matrix);if(this.ext)base.multiply(mat.makeTranslation(0,this.ext,0))
  for(const p of this.parts){const k=p.move;if(!k){b.setMatrixAt(p.i,base);continue}
   const x=this.values[p.name]??p.start,at=V(...k.at),ax=V(...k.axis),turns=k.kind==='screw'?(x-(k.range?.[0]||0))/(k.per_turn??k.pitch):0,angle=k.kind==='turn'?x*RAD:turns*TAU,slide=k.kind==='slide'?x:k.kind==='screw'?turns*k.pitch:0
   mat.makeRotationAxis(ax,angle);at.addScaledVector(ax,slide);const q=V(...k.at).negate().applyMatrix4(mat);mat.setPosition(at.add(q));b.setMatrixAt(p.i,mat.premultiply(base))}
  if(this.dark)this.dark.visible=this.down;this.show(this.shown);for(const w of this.with)w.piece.put(m4().multiplyMatrices(this.matrix,w.offset),this.on);this.shop.dirty=true}
}
const tmp=m4(),mat=m4()
export const DATA=new URL('tools.json',import.meta.url).href
// A mesh as large as the room in pieces of 5 m, so that what is behind the eye is not drawn; what is large itself stays one piece. All share their corners.
function split(mesh){const g=mesh.geometry,I=g.index.array,P=g.attributes.position.array,by=new Map(),lo=[0,0,0],hi=[0,0,0]
 for(let i=0;i<I.length;i+=3){for(let k=0;k<3;k++){const a=P[I[i]*3+k],b=P[I[i+1]*3+k],c=P[I[i+2]*3+k];lo[k]=Math.min(a,b,c);hi[k]=Math.max(a,b,c)}const key=Math.max(hi[0]-lo[0],hi[1]-lo[1],hi[2]-lo[2])>1.6?'':Math.floor((lo[0]+hi[0])/11+.5)+' '+Math.floor((lo[2]+hi[2])/9+.5);if(!by.has(key))by.set(key,[]);by.get(key).push(I[i],I[i+1],I[i+2])}
 const group=new T.Group();group.pieces=[];for(const l of by.values()){const q=new T.BufferGeometry();for(const [n,a] of Object.entries(g.attributes))q.setAttribute(n,a);q.setIndex(new T.BufferAttribute(new I.constructor(l),1));const b=new T.Box3(),v=V();for(const i of l)b.expandByPoint(v.fromArray(P,i*3));q.boundingBox=b;q.boundingSphere=b.getBoundingSphere(new T.Sphere());const m=new T.Mesh(q,mesh.material);m.castShadow=m.receiveShadow=true;group.add(m);group.pieces.push(m)}
 group.geometry=g;mesh.parent.add(group);mesh.removeFromParent();return group}
export async function createShop(renderer,scene,{fine=true,data=null,light=true}={}){
 const d=data||await (await fetch(DATA)).json(),K=await skin(undefined,{fine}),made=f=>fine?f():coarse(f),room=made(()=>build(d)),root=new T.Group();scene.add(root)
 let lit=null;if(light&&K.solid.customProgramCacheKey().includes('true'))try{const r=await fetch(new URL('../assets/shop-light'+(fine?'':'-low')+'.bin',import.meta.url));if(r.ok)lit=new Uint8Array(await r.arrayBuffer())}catch{}
 // First the light of what stands still, then of posts and carriages: the order of tools/light_shop.py.
 let at=0;const share=f=>{const n=f.p.length/3,a=lit?.subarray(at,at+n);at+=n;return a&&a.length===n?a:null}
 const solid=(form,parent=root,l=null)=>{const m=new T.Mesh(geometry(form,l),l?K.solid:K.free);m.castShadow=m.receiveShadow=true;parent.add(m);return m}
 const still=split(solid(room.still,root,share(room.still))),faces=K.faces.map(f=>{const m=new T.Mesh(plane(f),f.material);m.receiveShadow=true;root.add(m);return m})
 const shop={data:d,root,still,faces,moves:{},dirty:true,pieces:[],skin:K,
  drawn(on,o){const m=on&&shop.moves[on];o.identity();return m?o.setPosition(m.offset):o}}
 for(const [id,m] of Object.entries(room.moves)){const g=new T.Group();g.name=id;g.position.set(...m.at);const mesh=solid(m.form,g,m.side&&!m.lift?share(m.form):null);root.add(g);shop.moves[id]={group:g,mesh,...m,offset:V(),value:0}}
 {const m=new T.Mesh(new T.PlaneGeometry(2.6,.65),K.sign);m.position.set(3.05,3.25,-5.996);m.receiveShadow=true;root.add(m)}
 for(const p of PAPERS){const g=sheet(p.sheet),m=new T.Mesh(g,K.paper);m.scale.set(...p.size,1);m.position.set(...p.at);m.rotation.y=p.turn;m.translateZ(.0015);m.receiveShadow=true;root.add(m)}
 // Drawers and other things that slide, by their name and metres.
 shop.slide=(id,x)=>{const m=shop.moves[id];m.value=Math.max(m.range[0],Math.min(m.range[1],x));m.offset.set(...m.axis).multiplyScalar(m.value);m.group.position.set(...m.at).add(m.offset);for(const p of shop.pieces)if(p.on===id)p.draw();shop.dirty=true}

 // ---------- tools: every shape once, all in one drawing
 // and with the better pictures once more in a coarse shape for whoever stands further away
 const shapes=new Map(),rough=new Map(),shape=(key,make,far=make)=>{if(!shapes.has(key)){const g=geometry(made(make));shapes.set(key,g);if(fine)rough.set(g,geometry(coarse(far)))}return shapes.get(key)},wanted=[]
 const add=(id,data,home,size,list)=>{const p=new Piece(shop,id,data,size);p.home=home;shop.pieces.push(p);for(const [name,g] of list){const move=data.moves?.find(m=>m.name===name),part={name,move,start:move?.rest??(move?.kind==='screw'?move.range[0]:0),g,thin:/tray|bowl|pan$|funnel/.test(id)};p.parts.push(part);wanted.push(part)}return p}
 for(const t of d.tools){const sizes=t.model.places?Object.keys(t.model.places):[t.model.nominal];for(const s of sizes){const key=t.id+' '+(s??''),form=()=>model(t,s===undefined?undefined:+s),q=shapes.has(key)?null:made(form),c=q&&fine?coarse(form):q;add(t.id,t,t.model.places?.[s]||t.home,s===undefined?undefined:+s,[['',shape(key,()=>q.still,()=>c.still)],...Object.entries(q.move).filter(([,f])=>f).map(([n,f])=>[n,shape(key+n,()=>f,()=>c.move[n])])])}}
 for(const [k,s] of Object.entries(d.sets)){for(const [size,o] of Object.entries(s.places||{}))add('socket',{set:k,...s},o,+size,[['',shape(`socket ${k} ${size}`,()=>socket(+size,s.sockets[size],s.length,s.drive))]]);s.extensions.forEach((l,i)=>{const o=s.extension_places?.[i];if(o)add('extension',{set:k,...s},o,l,[['',shape(`extension ${k} ${l}`,()=>extension(l,s.drive))]])})
  for(const kind of ['hex','torx','cross'])for(const size of s.bits[kind]||[]){const p=add('bit',{set:k,kind,...s},null,size,[['',shape(`bit ${k} ${kind} ${size}`,()=>bit(kind,size,s.length,s.drive))]]);p.shown=false}}
 let nv=0,ni=0;for(const g of [...shapes.values(),...rough.values()]){nv+=g.attributes.position.count;ni+=g.index.count}
 const b=shop.batch=new T.BatchedMesh(wanted.length,nv,ni,K.free);b.castShadow=b.receiveShadow=true;b.sortObjects=false;b.frustumCulled=false;root.add(b);const ids=new Map();for(const g of [...shapes.values(),...rough.values()])ids.set(g,b.addGeometry(g))
 for(const p of wanted){p.i=b.addInstance(ids.get(p.g));p.near=true}
 for(const p of shop.pieces){if(p.home?.on==='floor'&&p.parts.length){const g=p.parts[0].g;g.computeBoundingBox();const {min,max}=g.boundingBox,c=min.clone().add(max).multiplyScalar(.5).applyMatrix4(pose(p.home.at,p.home.turn)),q=p.dark=touch();q.material.opacity=.75;q.position.set(c.x,.003,c.z);q.rotation.y=2*Math.atan2(p.home.turn[2],p.home.turn[0]);q.scale.set((max.x-min.x)*1.35,1,(max.z-min.z)*1.35);root.add(q)}
  if(p.home)p.rest();if(!p.shown)p.show(false)}
 // Who comes nearer than 1.6 m sees every number on a tool; from 2.6, 4 and 5.5 m it needs still fewer corners, and as a shadow the fewest. Bowls and pans of thin sheet stay as they are. Only what the lamp reaches throws a shadow.
 const plainer=new Map(),sheets=new Set(wanted.filter(p=>p.thin).map(p=>p.g));let lamp=null
 shop.ready=Promise.all([...new Set(wanted.map(p=>p.g))].map(g=>{const q=rough.get(g)||g;return ask(q,[.001,.0025,.005],.94,.006).then(l=>[q,sheets.has(g)?[null,null,null,l[3]]:l])})).then(l=>{
  const made=l.map(([g,l])=>{let n=g.index.count;return [g,l.map(I=>I?.length&&I.length<n*.8?(n=I.length,cut(g,I)):null)]}).filter(([,l])=>l.some(Boolean)),all=made.flatMap(([,l])=>l.filter(Boolean));if(!all.length)return
  b.setGeometrySize(nv+all.reduce((n,q)=>n+q.attributes.position.count,0),ni+all.reduce((n,q)=>n+q.index.count,0));for(const [g,l] of made){let last=ids.get(g);plainer.set(g,l.map(q=>last=q?b.addGeometry(q):last))}shop.dirty=true})
 {const at=V(),eye=V(),m=m4(),frustum=new T.Frustum(),ball=new T.Sphere(),list=[],mid=new Map();for(const g of ids.keys()){g.computeBoundingSphere();mid.set(g,g.boundingSphere)}
  b.onBeforeRender=(r,sc,camera)=>{const shade=!sc;list.length=0;eye.setFromMatrixPosition(camera.matrixWorld);frustum.setFromProjectionMatrix(m.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse))
   for(const p of wanted){if(!b.getVisibleAt(p.i))continue;ball.copy(mid.get(p.g)).applyMatrix4(b.getMatrixAt(p.i,m));if(!frustum.intersectsSphere(ball)||shade&&lamp&&!lamp(ball))continue
    const g=rough.get(p.g)||p.g,d=ball.center.distanceTo(eye);if(!shade)p.near=d<(p.near?1.75:1.6);const far=plainer.get(g);list.push(p.i,far&&(shade||d>2.6)?far[shade?3:d>5.5?2:d>4?1:0]:ids.get(shade||!p.near?g:p.g))}
   fill(b,list)}}
 // The lamp that throws shadows: what stands still throws one in a plain shape, and only with the faces that light meets from behind; the rest of the room throws none.
 shop.shade=async light=>{const from=light.position.clone(),axis=light.target.position.clone().sub(from).normalize(),wide=Math.cos(light.angle),v=V();lamp=s=>{v.copy(s.center).sub(from);const h=v.length(),a=Math.asin(Math.min(1,s.radius/h));return Math.acos(Math.min(1,v.dot(axis)/h))-a<light.angle}
  for(const m of Object.values(shop.moves)){const g=m.mesh.geometry;g.computeBoundingSphere();const s=g.boundingSphere.clone();s.center.add(m.group.position);s.radius+=m.lift?1.2:.5;if(!lamp(s))m.mesh.castShadow=false}
  const g=still.geometry,P=g.attributes.position.array,[thin]=await ask(g,[fine?.006:.012],-1),I=thin?.length?thin:g.index.array,l=[],a=V(),p=V(),q=V()
  for(let i=0;i<I.length;i+=3){let hit=false;for(let k=0;k<3;k++){v.fromArray(P,I[i+k]*3).sub(from);if(v.dot(axis)>wide*v.length())hit=true}p.fromArray(P,I[i+1]*3).sub(a.fromArray(P,I[i]*3));q.fromArray(P,I[i+2]*3).sub(a);if(p.length()>1.6||q.length()>1.6)hit=true;if(hit&&p.cross(q).dot(a.sub(from))>0)l.push(I[i],I[i+1],I[i+2])}
  const c=new T.Mesh(cut(g,l,true),new T.MeshBasicMaterial({colorWrite:false,depthWrite:false}));c.castShadow=true;c.frustumCulled=false;c.geometry.setDrawRange(0,0);const all=l.length;c.onBeforeShadow=()=>c.geometry.setDrawRange(0,all);c.onAfterShadow=()=>c.geometry.setDrawRange(0,0);root.add(c);for(const m of still.pieces)m.castShadow=false;shop.dirty=true;return all/3}
 const find=(id,size)=>shop.pieces.find(p=>p.id===id&&(size===undefined||p.size===size))
 shop.tool=(id,size)=>find(id,size)
 shop.socket=(set,size,kind='hex')=>kind==='hex'||kind==='nut'?shop.pieces.find(p=>p.id==='socket'&&p.data.set===set&&p.size===size):shop.pieces.find(p=>p.id==='bit'&&p.data.set===set&&p.size===size&&p.data.kind===({socket:'hex'}[kind]||kind))
 shop.extension=(set,length)=>shop.pieces.find(p=>p.id==='extension'&&p.data.set===set&&p.size===length)
 // A socket, and an extension if it is needed, goes onto a tool. Its place stays the head of the screw; with an extension it stands higher by itself.
 const SET={6.35:'14',9.525:'38',12.7:'12',19.05:'34'}
 // The nearest socket or bit there is for the head of a screw: hex and nut from outside, socket and torx from inside.
 shop.suited=(tool,size,head='hex')=>{const s=d.sets[SET[tool.data.fits.drive]],kind={socket:'hex',torx:'torx',cross:'cross'}[head],l=kind&&s.bits[kind]?.length?s.bits[kind]:Object.keys(s.sockets).map(Number);return [l.reduce((a,b)=>Math.abs(b-size)<Math.abs(a-size)?b:a),{kind:l===s.bits[kind]?head:'hex'}]}
 shop.fit=(tool,size,{kind='hex',ext=0}={})=>{for(const w of tool.with){w.piece.home?w.piece.rest():w.piece.show(false)}tool.with=[];tool.ext=0;const set=SET[tool.data.fits.drive],s=d.sets[set],piece=size&&shop.socket(set,size,kind);if(!piece)return null
  const up=tool.data.model.head?tool.data.turn.neck-tool.data.model.head[1]/2-.0012:tool.data.model.kind==='gun'?.012:tool.data.turn.neck-s.drive*.42e-3-.001,e=ext&&shop.extension(set,ext);tool.ext=e?ext:0;if(e)tool.plug(e,m4().makeTranslation(0,up+ext,0));piece.show(true);tool.plug(piece,m4().makeTranslation(0,up,0));return piece}
 // ---------- the engine stand
 {const s=made(()=>stand(d.room.bench.at[1])),g=new T.Group(),h=new T.Group();g.position.set(d.room.bench.at[0],0,d.room.bench.at[2]);h.position.y=d.room.bench.at[1];solid(s.foot,g);solid(s.hub,h);g.add(h);root.add(g);g.visible=false;shop.stand=g;shop.hub=h}
 shop.count=()=>{let n=0;root.traverseVisible(o=>{if(o.isBatchedMesh){for(const p of wanted)if(b.getVisibleAt(p.i))n+=(p.near?p.g:rough.get(p.g)||p.g).index.count/3}else if(o.isMesh)n+=o.geometry.index.count/3});return n}
 return shop
}
