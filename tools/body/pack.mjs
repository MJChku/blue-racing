// node tools/body/pack.mjs raw.glb output-directory   : the raw model of game.py -> car.glb and car-far.glb
// npm install --no-save @gltf-transform/core @gltf-transform/extensions @gltf-transform/functions meshoptimizer
import {NodeIO} from '@gltf-transform/core'
import {ALL_EXTENSIONS} from '@gltf-transform/extensions'
import {dedup,prune,joinPrimitives,quantize} from '@gltf-transform/functions'
import {MeshoptSimplifier as S,MeshoptEncoder as E} from 'meshoptimizer'
import fs from 'node:fs'
const io=new NodeIO().registerExtensions(ALL_EXTENSIONS);await S.ready;await E.ready
// How far a surface may move, in metres, and how much its normal may turn, in sines: near and far. No far value: the far car does without it.
const FINE=[[/\|print$/,1e-6,1,0],[/\|in$/,.0022,.25,0],[/^Paint 1/,.0004,.032,.0035],[/^(Paint 3|Glass|Cover|Frit)/,.0005,.045,.004],[/^(Mirror|Lamp|Brakelight|Signal|Pipe|Badge)/,.0002,.06,.003],[/^(Tire|Dashboard)/,.0005,.1,.001],[/^Bezel/,.0004,.04,.004],[/^(Paint 2|Duct|Grille|Liner)/,.0010,.12,.006],[/^(Lens|Hardware|Button|Interior 1|Cage|Alloy)/,.0005,.12,0],[/^(Interior|Lining|Belt)/,.0007,.08,0],[/./,.0012,.12,0]]
const FARLESS=/^((seats|driver_seat)(-.*)?|dashboard|mats|pedal_box|headliner|harness|insulation|firewall|extinguisher|fuel_tank|wipers|dummy|paddle_[lr])$/
const tris=d=>d.getRoot().listMeshes().flatMap(m=>m.listPrimitives()).reduce((n,p)=>n+p.getIndices().getCount()/3,0)
for(const far of [0,1]){
 const d=await io.read(process.argv[2]),buffer=d.getRoot().listBuffers()[0],mats=new Map(d.getRoot().listMaterials().map(m=>[m.getName(),m])),count={}
 for(const node of d.getRoot().listNodes()){
  const mesh=node.getMesh();if(!mesh)continue
  if(far&&FARLESS.test(node.getName())){node.setMesh(null);continue}
  const by=new Map()
  for(const p of mesh.listPrimitives()){
   const name=p.getMaterial().getName(),f=FINE.find(x=>x[0].test(name)),error=far?f[3]:f[1],turn=far?.12:f[2];if(!error){p.dispose();continue}
   const pos=new Float32Array(p.getAttribute('POSITION').getArray()),nor=new Float32Array(p.getAttribute('NORMAL').getArray()),uv=p.getAttribute('TEXCOORD_0')?.getArray();let I=new Uint32Array(p.getIndices().getArray())
   let size=0;for(let k=0;k<3;k++){let a=1e9,b=-1e9;for(let i=k;i<pos.length;i+=3){a=Math.min(a,pos[i]);b=Math.max(b,pos[i])}size=Math.max(size,b-a)}
   const w=error/size/turn;if(I.length>60)I=S.simplifyWithAttributes(I,pos,3,nor,3,[w,w,w],null,0,error,far?['ErrorAbsolute','Prune']:['ErrorAbsolute'])[0]
   if(!I.length){p.dispose();continue}
   const base=name.replace(/\|.*/,'');if(!by.has(base))by.set(base,{p:[],n:[],u:[],i:[]});const o=by.get(base),at=new Map()
   for(const i of I){let k=at.get(i);if(k===undefined){at.set(i,k=o.p.length/3);o.p.push(pos[i*3],pos[i*3+1],pos[i*3+2]);const l=Math.hypot(nor[i*3],nor[i*3+1],nor[i*3+2])||1;o.n.push(nor[i*3]/l,nor[i*3+1]/l,nor[i*3+2]/l);uv&&o.u.push(uv[i*2],uv[i*2+1])}o.i.push(k)}
   count[name]=(count[name]||0)+I.length/3;p.dispose()
  }
  if(!by.size){node.setMesh(null);continue}
  const fresh=d.createMesh();if(mesh.getExtras())fresh.setExtras(mesh.getExtras());node.setMesh(fresh)
  for(const [name,o] of by){
   const n=o.p.length/3,[remap,used]=E.reorderMesh(new Uint32Array(o.i),true,true),I=new Uint32Array(o.i),move=(a,s)=>{const out=new Float32Array(used*s);for(let i=0;i<n;i++)if(remap[i]!==0xffffffff)for(let c=0;c<s;c++)out[remap[i]*s+c]=a[i*s+c];return out}
   const J=new Uint32Array(o.i);E.reorderMesh(J,true,true);const P=move(o.p,3),N=move(o.n,3),A=(type,a)=>d.createAccessor().setType(type).setArray(a).setBuffer(buffer)
   const q=d.createPrimitive().setMaterial(mats.get(name)).setIndices(A('SCALAR',used<65535?new Uint16Array(J):J)).setAttribute('POSITION',A('VEC3',P)).setAttribute('NORMAL',A('VEC3',N));if(o.u.length)q.setAttribute('TEXCOORD_0',A('VEC2',move(o.u,2)));fresh.addPrimitive(q)
  }
 }
 // Quantizing moves and scales the node of a mesh. The frames of the steering wheel and its paddles are needed as they are.
 for(const wheel of d.getRoot().listNodes().filter(n=>/^(column|paddle_[lr])$/.test(n.getName())))if(wheel.getMesh()){wheel.addChild(d.createNode(wheel.getName()+'_mesh').setMesh(wheel.getMesh()));wheel.setMesh(null)}
 await d.transform(prune({keepLeaves:true,keepExtras:true,keepAttributes:true}),dedup({keepUniqueNames:true}),quantize({quantizePosition:14,quantizeNormal:10,quantizeTexcoord:12}))
 const out=process.argv[3]+'/'+(far?'car-far.glb':'car.glb');await io.write(out,d);console.log(out,tris(d),'triangles',fs.statSync(out).size,'bytes',JSON.stringify(count))
}
