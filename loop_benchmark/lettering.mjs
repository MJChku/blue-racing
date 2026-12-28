// Builds the scenery of race/world.js without a screen and looks at every triangle that carries writing. Argument: a folder with the page's modules; the circuit comes on stdin.
// Writing is mirrored when a triangle runs one way round in space and the other way round in its picture. No pixels are needed for that.
import fs from 'node:fs'
import {pathToFileURL} from 'node:url'
const at=name=>import(pathToFileURL(process.argv[2]+'/'+name)),still=new Proxy({},{get:()=>()=>still,set:()=>true})
globalThis.document={createElement:()=>({width:0,height:0,lettered:true,getContext:()=>still})}
const T=await at('assets/three.js'),{Track}=await at('track.js'),{buildWorld}=await at('world.js')
const b=fs.readFileSync(process.argv[2]+'/assets/terrain.bin'),track=new Track(JSON.parse(fs.readFileSync(0,'utf8')),b.buffer.slice(b.byteOffset,b.byteOffset+b.length)),world=new T.Group()
const tex={plants:{leaves:new T.Texture(),leavesN:new T.Texture(),wood:{w:2,h:2,cover:new Uint8Array(4),pine:new Uint8Array(4)}}}   // no trees: only what carries writing counts
buildWorld(still,track,new Proxy(tex,{get:(o,k)=>o[k]??=new T.Texture()}),world);world.updateMatrixWorld(true)
const P=[0,1,2].map(()=>new T.Vector3()),n=new T.Vector3(),e=new T.Vector3(),mid=new T.Vector3(),here={},seen={road:0,signs:0,gantries:0,chevrons:0},wrong={}
const fault=(what,s)=>{(wrong[what]??=[]).push(Math.round(s))}
world.traverse(o=>{
 if(!o.isMesh)return
 const g=o.geometry,U=g.attributes.uv,I=g.index,all=[].concat(o.material)
 all.forEach((m,k)=>{
  if(!m.map?.image?.lettered)return
  const part=all.length>1?g.groups.filter(x=>x.materialIndex===k):[{start:0,count:I.count}],kind=all.length>1?'gantries':m.side===T.DoubleSide?'signs':'road'
  for(const {start,count} of part)for(let i=start;i<start+count;i+=3){
   const v=[0,1,2].map(j=>I.getX(i+j)),[a,b,c]=v.map(j=>[U.getX(j),U.getY(j)]);v.forEach((j,x)=>P[x].fromBufferAttribute(g.attributes.position,j).applyMatrix4(o.matrixWorld))
   const turn=(b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1]);if(Math.abs(turn)<1e-12)continue
   seen[kind]++;n.crossVectors(e.subVectors(P[1],P[0]),mid.subVectors(P[2],P[0])).normalize();mid.copy(P[0]).add(P[1]).add(P[2]).divideScalar(3)
   const q=track.nearest(mid.x,mid.z,60),s=q.along;track.at(s,0,here);if(kind!=='gantries'&&turn<0)fault(kind+' mirrored',s)
   if(kind==='road'){if(n.y<.7)fault('road not facing up',s);continue}
   const ahead=n.x*here.tx+n.z*here.tz,right=-n.x*here.tz+n.z*here.tx
   if(kind==='gantries'){if(turn<0)fault('gantry mirrored',s);if(Math.abs(ahead)<.9)fault('gantry not across the road',s);continue}
   // The front looks at the road beside it or at the driver coming up to it.
   if(!(right*q.side<-.7||ahead<-.7))fault('sign turned away from its reader',s)
   if(Math.max(a[0],b[0],c[0])<=.5&&Math.min(a[1],b[1],c[1])>=.5){   // chevrons point the way the road goes
    seen.chevrons++
    // u grows along this direction in space; the left cell of the picture points against u, the right one along it.
    const du1=b[0]-a[0],dv1=b[1]-a[1],du2=c[0]-a[0],dv2=c[1]-a[1];e.subVectors(P[1],P[0]).multiplyScalar(dv2/turn).addScaledVector(mid.subVectors(P[2],P[0]),-dv1/turn)
    const arrow=(Math.min(a[0],b[0],c[0])>=.25?1:-1)*(e.x*here.tx+e.z*here.tz);if(arrow<0)fault('chevron points against the road',s)
   }
  }
  if(m.side===T.DoubleSide){const s={uniforms:{},vertexShader:'',fragmentShader:'#include <map_fragment>'};m.onBeforeCompile(s);if(!s.fragmentShader.includes('gl_FrontFacing'))fault('writing shows through the back of a sign',0)}
 })
})
console.log('lettered triangles',JSON.stringify(seen))
for(const k in wrong)console.log('FAIL',k,wrong[k].length,'at',[...new Set(wrong[k])].slice(0,8).join(', '),'m')
process.exit(Object.keys(wrong).length||Object.values(seen).some(x=>!x)?1:0)
