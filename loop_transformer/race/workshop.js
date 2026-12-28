// The room around the car: the workshop of shop/, its light, and what the garage needs to know of it.
import * as T from './assets/three.js'
import {createShop} from './shop/shop.js'
import {geometry} from './shop/skin.js'
export const TRAY={x:3.35,y:.92,z:-2.55,cell:.032,across:34}      // screw organiser, open side up
export const BENCH={x:0,y:1.14,z:.2}                                 // middle of an engine on its stand
export const MATS=[{x:1.95,z:-1.75,w:2.7,d:4.9},{x:-4.65,z:-2.9,w:2.7,d:6}]  // where removed parts lie
export const EXPOSURE=1.0                                             // the workshop has its own light, whatever the weather outside
let shop=null
export async function buildRoom(renderer,scene,quality='Medium'){
 shop=await createShop(renderer,scene,{fine:quality!=='Low'});shop.slide('drawer.1',.30)
 // Soft reflections of the lamps and the gate on everything, one lamp that throws a shadow, one that follows the eye.
 const pm=new T.PMREMGenerator(renderer);scene.environment=pm.fromScene(scene,.008,.1,40,{position:new T.Vector3(0,1.5,0)}).texture;pm.dispose();scene.environmentIntensity=1
 const key=new T.SpotLight('#fff6ea',46,0,.80,.8,1.7);key.position.set(2.75,3.95,2.9);key.target.position.set(0,.6,-.2);key.castShadow=true;key.shadow.mapSize.set(2048,2048);key.shadow.bias=-.0002;key.shadow.normalBias=.012;key.shadow.radius=4;key.shadow.camera.near=1;key.shadow.camera.far=9
 const work=new T.PointLight('#f2f6ff',1.2,7,1.4);const back=new T.SpotLight('#dbe7ff',26,0,.62,.8,1.7);back.position.set(-2.6,4.3,-4.4);back.target.position.set(0,1.0,-1.5)
 scene.add(key,key.target,back,back.target,work);shop.lit=shop.shade(key)
 const move=id=>shop.moves[id].group,K=shop.skin
 // A post that stands before the eye turns to glass: arms and shadow keep their support. `visible` is what the garage asks for.
 const posts=['post.l','post.r','carriage.l','carriage.r'].map(id=>{const m=shop.moves[id],mesh=m.mesh,solid=mesh.material,glass=solid===K.solid?K.ghost.lit:K.ghost.free;let on=true;return {userData:{side:m.side},get visible(){return on},set visible(x){on=x;mesh.material=x?solid:glass;mesh.renderOrder=x?0:5}}})
 // Arms and carriages travel with the car.
 const arms=new T.Group();scene.add(arms);for(const id of ['arms','carriage.l','carriage.r'])arms.add(move(id))
 return {arms,work,key,stand:shop.stand,hub:shop.hub,posts,shop}
}
// A tool over a screw, pointing down local -Y; its handle runs along +X. It swings about Y. `size` is the width of the head of the screw in mm.
const MODELS={driver:'screwdriver_ph2',spanner:'spanners',gun:'impact_gun',torque:'torque_mid',bar:'breaker_12',ratchet:'ratchet_38'}
export function handTool(kind,size=13,head='hex'){
 const g=new T.Group(),o=new T.Group();o.add(g);if(kind==='hand'||!shop)return o
 const nearest=(l,x)=>l.reduce((a,b)=>Math.abs(b-x)<Math.abs(a-x)?b:a),tool=shop.tool(MODELS[kind]||'ratchet_38',kind==='spanner'?nearest(shop.data.tools.find(t=>t.id==='spanners').fits.sizes,size):undefined)
 const put=(piece,y=0)=>{for(const p of piece.parts){const m=new T.Mesh(p.g,shop.skin.free);m.position.y=y;m.castShadow=true;g.add(m)}};put(tool)
 if(kind!=='driver'&&kind!=='spanner'){const s=shop.fit(tool,...shop.suited(tool,size,head));if(s)put(s,tool.with.at(-1).offset.elements[13]);tool.rest()}
 g.rotation.y=Math.PI/2;return o
}
