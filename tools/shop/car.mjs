// The whole car as the garage draws it, built without a browser: the panels from car.glb, everything else from the catalogue. For hidden.mjs and for the test that says
// when hidden.json is out of date. `book` is assembly.catalogue(), `use` gives a module of the game by its name. Gives [{id,panel,at,q,mesh:[{P,clear}],print}] and the screws.
import {readFileSync} from 'node:fs'
const mm=x=>Math.round(x*1e4)/10
export async function carOf(book,use,glb){
 const T=await use('assets/three.js'),{partMesh,headKind}=await use('partmesh.js'),{learnWings,version,shapes}=await use('look.js'),{print}=await use('shop/thin.js'),{seatHead}=await use('shop/seat.js');learnWings(book)
 const V=(...a)=>new T.Vector3(...a),file=readFileSync(glb),root=(await new T.GLTFLoader().parseAsync(file.buffer.slice(file.byteOffset,file.byteOffset+file.length),'')).scene;root.updateMatrixWorld(true)
 const wheels=['WheelFrontL','WheelFrontR','WheelRearL','WheelRearR'].map(n=>new T.Box3().setFromObject(root.getObjectByName(n)).getCenter(V())),low=Math.min(...wheels.map(w=>w.y))-.343,axle=(wheels[0].z+wheels[2].z)/2
 // As fromModel and fitted in garage.js: every node names its part; `only` lists the versions that show it, and does not count for the middle. Clear is what one can look
 // through; `both` is seen from both sides, as Livery in car.js has it: the materials that it makes anew have one side, except the brake lights.
 const nodes=new Map(),v=V(),shift=new T.Matrix4().makeTranslation(0,-low,-axle),m=new T.Matrix4(),usual=new Map(book.parts.map(p=>[p.id,p.default]))
 const visit=(o,id,of)=>{const {part,only=of}=o.userData;if(/^Wheel(Front|Rear)[LR]$/.test(o.name)||part==='#dummy')return;id=part?.replace('#wipers','windscreen')||id;if(only&&!only.includes(usual.get(id)))return
  if(o.isMesh){const A=o.geometry.attributes.position,I=o.geometry.index,P=[];m.multiplyMatrices(shift,o.matrixWorld);for(let i=0;i<I.count;i++)P.push(...v.fromBufferAttribute(A,I.getX(i)).applyMatrix4(m));if(!nodes.has(id))nodes.set(id,[]);nodes.get(id).push({P,only,clear:/^(Glass|Cover|Grille)/.test(o.material.name),both:/^(Glass|Brakelight)/.test(o.material.name)||o.material.side===T.DoubleSide&&!/^(Paint|Signal|Cover|Interior [23]|Lamp$)/.test(o.material.name)})}
  for(const c of o.children)visit(c,id,only)}
 visit(root,'')
 const panel=(id,pos)=>{const l=nodes.get(id),b=new T.Box3();for(const {P,only} of l)if(!only)for(let i=0;i<P.length;i+=3)b.expandByPoint(v.fromArray(P,i));const c=b.isEmpty()?V(...pos):b.getCenter(V())
  return {id,panel:true,at:c,q:new T.Quaternion(),home:c,mesh:l.map(x=>({P:Float32Array.from(x.P,(y,i)=>y-c.getComponent(i%3)),clear:x.clear,both:x.both}))}}
 const look={variant:Object.fromEntries(usual),set:Object.fromEntries(book.adjusters.map(a=>[a.id,a.default])),harm:{}},parts=nodes.has('')?[panel('',[0,0,0])]:[]
 for(const d of book.parts){if(nodes.has(d.id)){parts.push(panel(d.id,d.pos));continue}
  const w=version(d,look),tilt=new T.Quaternion().setFromAxisAngle(V(1,0,0),w.turn),home=V(...d.pos),pivot=w.pivot||home,put=x=>x.sub(pivot).applyQuaternion(tilt).add(pivot).add(w.move),q=new T.Quaternion().setFromEuler(new T.Euler(...(d.rot||[0,0,0])))
  parts.push({id:d.id,panel:false,home,put,tilt,at:put(home.clone()),q:q.premultiply(tilt),mesh:shapes(d,w,partMesh).map(({finish,geometry:g})=>({P:(g.index?g.toNonIndexed():g).attributes.position.array,clear:finish==='glass',both:false}))})}
 for(const p of parts)p.print=[...print(p.mesh),...p.at.toArray().map(mm),...p.q.toArray().map(mm),...p.home.toArray().map(mm)]
 const at=new Map(parts.map(p=>[p.id,{...p,mesh:p.mesh.map(({P})=>({attributes:{position:{array:P}}}))}])),metre=x=>x>.2?x/1000:x
 const screws=book.fasteners.map(d=>{const s={id:d.id,part:d.part,pos:V(...d.pos),axis:V(...d.axis).normalize(),flats:/torx|cross|slot/.test(headKind(d.head))?.96*metre(d.diameter):metre(d.size||10),dia:metre(d.diameter||8),len:metre(d.length||25)};seatHead(s,[at.get(d.part),at.get(d.onto)].filter(p=>p?.panel));s.print=[...s.pos.toArray(),s.flats,s.len].map(mm);const p=at.get(d.part);if(p?.put){p.put(s.pos);s.axis.applyQuaternion(p.tilt)}return s})
 return {parts,screws}}
