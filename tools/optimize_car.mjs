// node tools/optimize_car.mjs model.glb output-directory
// npm install --no-save @gltf-transform/core @gltf-transform/extensions @gltf-transform/functions meshoptimizer
import {NodeIO} from '@gltf-transform/core'
import {ALL_EXTENSIONS} from '@gltf-transform/extensions'
import {dedup,prune,weld,simplify,quantize} from '@gltf-transform/functions'
import {MeshoptSimplifier} from 'meshoptimizer'
const io=new NodeIO().registerExtensions(ALL_EXTENSIONS)
await MeshoptSimplifier.ready
const tris=d=>d.getRoot().listMeshes().flatMap(m=>m.listPrimitives()).reduce((n,p)=>n+p.getIndices().getCount()/3,0)
for(const [out,ratio,error,drop] of [['car.glb',.62,.0004,null],['car-far.glb',.3,.003,/Interior|Wiper|Gasket|Engine|Pad|Underside|HoodUnder|HoodInterior|License/]]){
 const d=await io.read(process.argv[2])
 for(const e of d.getRoot().listExtensionsUsed())if(/variants|iridescence/.test(e.extensionName))e.dispose()
 if(drop)for(const n of d.getRoot().listNodes())if(drop.test(n.getName()))n.setMesh(null)
 if(drop)for(const m of d.getRoot().listMaterials())for(const s of ['NormalTexture','MetallicRoughnessTexture','OcclusionTexture'])m['set'+s](null)
 await d.transform(prune(),dedup(),weld(),simplify({simplifier:MeshoptSimplifier,ratio,error}),prune({keepLeaves:true}),quantize())
 await io.write(process.argv[3]+'/'+out,d);console.log(out,tris(d))
}
