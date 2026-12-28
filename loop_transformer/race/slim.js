// What a car on the track costs, and how little of it a picture needs.
//
// Interface: plainShadows() once, before the first car is made: the drawn parts of a car throw no shadows any more. shadowOf(model) every picture: one simple body does,
// built from the model for far away, for the sharp shadow map alone. bare(model,camera,cab) leaves out the cabin of a car that is seen from behind: the engine
// and its cover stand between. reach(camera,near) turns metres into what RaceCar.set() takes, so that the fine model is drawn to `near` metres, further with a long lens.
// few(...) tells which cars may have the fine model at all: the nearest `most`; a car that has it keeps it until another is clearly nearer.
import * as T from './assets/three.js'
import {RaceCar} from './car.js'

const CLEAR=/^Glass|^Cover|^Interior|^Floor|^Dash|^Lining|^Belt/,CABIN=/^Interior|^Dash|^Lining|^Belt|^Cage|^Seat/,v=new T.Vector3()
export function plainShadows(){const make=RaceCar.prototype.mesh;RaceCar.prototype.mesh=function(...a){const m=make.apply(this,a);m.castShadow=false;return m}}
const shapes=new Map(),black=new T.MeshBasicMaterial()
function shape(model){
 const kit=model.models[1].kit,bodies=model.rooms.body(model.look,false).filter(p=>!CLEAR.test(p.m.name)).map(p=>p.g),key=bodies.map(g=>g.uuid).join()+model.loose+model.look.off;if(shapes.has(key))return shapes.get(key)
 const pos=[],index=[],add=(g,by=null)=>{const P=g.attributes.position,o=pos.length/3;for(let i=0;i<P.count;i++){v.fromBufferAttribute(P,i);if(by)v.add(by);pos.push(v.x,v.y,v.z)}if(g.index)for(const i of g.index.array)index.push(o+i);else for(let i=0;i<P.count;i++)index.push(o+i)}
 for(const g of bodies)add(g)
 kit.wheels.forEach((w,i)=>{if(model.loose[i])return;const made=model.rooms.corner(model.look,i,false);if(made){if(made.spin)add(made.spin,w.c)}else for(const p of w.spin)add(p.g,w.c)})
 const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(pos,3));g.setIndex(index);g.computeBoundingSphere();if(shapes.size>40)shapes.delete(shapes.keys().next().value);shapes.set(key,g);return g
}
const one=new T.Matrix4()
export function shadowOf(model){
 let m=model.caster;const key=model.look
 if(!m){
  m=model.caster=new T.InstancedMesh(new T.BufferGeometry(),black,1);m.setMatrixAt(0,one);m.frustumCulled=false;m.castShadow=true;m.count=0;model.tilt.add(m)
  // Drawn into the sharp map only; the wide one holds what never moves.
  m.onBeforeShadow=(a,b,c,lamp)=>{m.count=lamp.right<60&&v.setFromMatrixPosition(m.matrixWorld).applyMatrix4(lamp.matrixWorldInverse)&&Math.max(Math.abs(v.x),Math.abs(v.y))<lamp.right+4?1:0};m.onAfterShadow=()=>{m.count=0}
 }
 if(m.made!==key||m.off!==''+model.loose){m.made=key;m.off=''+model.loose;m.geometry=shape(model)}
 m.position.copy(model.models[1].g.position)
}
export function bare(model,camera,cab){
 const near=model.models[0];if(!model.near)return
 v.copy(camera.position);near.g.worldToLocal(v);const hide=!cab&&v.z<-2.2&&Math.abs(v.x)<-v.z*.62&&v.y<-v.z*.55,far=v.length()>14
 if(near.driver)near.driver.root.visible=!(hide||far&&!cab);if(near.column)near.column.visible=!hide
 if(near.bare!==hide||near.count!==near.panels.length){near.bare=hide;near.count=near.panels.length;for(const p of near.panels)if(CABIN.test(p.userData.kind))p.visible=!hide}
}
export const reach=(camera,near)=>34/near*Math.min(1,Math.tan(camera.fov*Math.PI/360)/.58)
const row=[],spot={}
export function few(list,cars,hero,camera,track,aside,most){
 // A car behind the camera shows in the small mirror at most.
 const e=camera.matrixWorld.elements,far=(x,z)=>x*e[8]+z*e[10]>7?1e6:Math.hypot(x,z);
 row.length=0;for(const c of list){track.at(c.s,c.y,spot);row.push([c.id===hero.id&&!aside?0:far(spot.x-camera.position.x,spot.z-camera.position.z)*(cars.get(c.id)?.near?.85:1),c.id])}
 const chosen=new Set(row.sort((a,b)=>a[0]-b[0]).slice(0,most).filter(r=>r[0]<8e5).map(r=>r[1]));return id=>chosen.has(id)
}
