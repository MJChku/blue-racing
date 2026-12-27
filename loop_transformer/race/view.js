// The spectator view. It draws the same race state as the driver's camera but never feeds the model.
import * as T from './assets/three.js'
import {Track,hash,noise} from './track.js'
import {images,buildWorld,buildSky,setAir,surround,LIGHTS,GAP,postAt} from './world.js'
import {mend,readCar,RaceCar,Dash,Loose} from './car.js'
import {Showroom,owners,full,STANDARD} from './look.js'
import {Sway} from './driver.js'
import {createEffects} from './effects.js'
import {createRain} from './rain.js'

const SUN=new T.Vector3()
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),mix=(a,b,t)=>a+(b-a)*t
export const CAMERAS=['Chase','Passenger','Cockpit','Bonnet','Trackside']
export const QUALITY={
 Low:{scale:.7,shadow:0,range:700,post:false,trees:.45,rear:0},
 Medium:{scale:1,shadow:1536,range:1100,post:false,trees:.8,rear:4},
 High:{scale:1.5,shadow:2048,range:1700,post:true,trees:1,rear:2}}

/* ---------- rear view ---------- */
// The driver sits in the middle, without a mirror on the glass: a small screen on the dashboard shows the road behind, drawn every few frames.
function createRear(renderer,scene,track,sky){
 const target=new T.WebGLRenderTarget(288,88,{type:T.HalfFloatType}),eye=new T.PerspectiveCamera(17,288/88,.4,420),root=new T.Group(),q={},near=new T.Vector3()
 const glass=new T.PlaneGeometry(.196,.060).rotateY(Math.PI);{const u=glass.attributes.uv;for(let i=0;i<u.count;i++)u.setX(i,1-u.getX(i))}   // left stays left, as in a mirror
 const screen=new T.Mesh(glass,new T.MeshBasicMaterial({map:target.texture,color:'#c4c8cc'}));screen.position.z=-.0075
 root.add(new T.Mesh(new T.BoxGeometry(.212,.074,.014),new T.MeshStandardMaterial({color:'#0c0d0f',roughness:.7})),screen,new T.Mesh(new T.CylinderGeometry(.006,.006,.10,10).translate(0,-.08,.006),new T.MeshStandardMaterial({color:'#17181a',roughness:.5,metalness:.6})))
 root.position.set(-.315,.862,1.20);root.rotation.set(.16,-.34,0,'YXZ');let turn=0
 return {
  frame(model,hero,every){
   const on=!!every&&!hero.on_roof;root.visible=on;if(!on||!model)return
   const g=model.models[0].g;if(root.parent!==g)g.add(root)
   if(turn++%every)return
   near.set(0,1.16+model.models[0].kit.low,-1.9).applyMatrix4(g.matrixWorld);eye.position.copy(near);track.at(hero.s-34,hero.y*.6,q);eye.up.set(0,1,0);eye.lookAt(q.x,q.y+.9,q.z)
   const seen=model.root.visible,shadows=renderer.shadowMap.autoUpdate,sx=sky.mesh.position.x,sy=sky.mesh.position.y,sz=sky.mesh.position.z
   model.root.visible=false;renderer.shadowMap.autoUpdate=false;sky.mesh.position.copy(near);renderer.setRenderTarget(target);renderer.render(scene,eye);renderer.setRenderTarget(null)
   sky.mesh.position.set(sx,sy,sz);renderer.shadowMap.autoUpdate=shadows;model.root.visible=seen
  }}
}
/* ---------- view ---------- */
export async function createView(canvas,course,progress=()=>{}){
 const renderer=new T.WebGLRenderer({canvas,antialias:true,powerPreference:'high-performance'})
 renderer.toneMapping=T.CustomToneMapping
 renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap
 progress('Loading circuit')
 const gltf=new T.GLTFLoader()
 const [book,tex,terrain,near,far]=await Promise.all([fetch('/parts').then(r=>r.json()).catch(()=>null),images(renderer),fetch('assets/terrain.bin').then(r=>r.arrayBuffer()),gltf.loadAsync('assets/car.glb'),gltf.loadAsync('assets/car-far.glb')])
 const track=new Track(course,terrain),own=owners(book),kits=[near,far].map(m=>{mend(m.scene);return readCar(m,own)}),rooms=new Showroom(book,kits),looks=new Map()
 const scene=new T.Scene();scene.fog=new T.FogExp2('#a4b8c8',.0004)
 const pm=new T.PMREMGenerator(renderer),noonLight=pm.fromEquirectangular(tex.hdr).texture;tex.hdr.dispose()
 const glow=document.createElement('canvas');glow.width=128;glow.height=256
 // 3.4 x 6.2 m: the light missing under the floor, deepest under the tyres.
 {const c=glow.getContext('2d');c.fillStyle='#000';c.filter='blur(10px)';c.beginPath();c.roundRect(26,30,76,196,14);c.fill();c.filter='blur(3px)';for(const x of [28,86])for(const y of [58,172])c.fillRect(x,y,14,22)}
 RaceCar.shadowPaint=new T.MeshBasicMaterial({map:new T.CanvasTexture(glow),transparent:true,opacity:.86,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-4})

 const sky=buildSky(tex,scene)
 const sun=new T.DirectionalLight('#fff',4);sun.castShadow=true;scene.add(sun,sun.target)
 Object.assign(sun.shadow.camera,{left:-62,right:62,top:62,bottom:-62,near:10,far:420});sun.shadow.bias=-.0004;sun.shadow.normalBias=.04

 progress('Building the Nordschleife');await new Promise(r=>setTimeout(r))
 const world=new T.Group();scene.add(world)
 const circuit=buildWorld(track,tex,world)
 const cabin=new T.PointLight('#eaf1ff',0,2.6,1.4);scene.add(cabin)   // light through the windows
 const rear=createRear(renderer,scene,track,sky)
 const dash=new Dash(),effects=createEffects(scene,track,circuit),loose=new Loose(scene,rooms,track),sway=new Sway(),rain=createRain(scene,track,near.scene)
 const camera=new T.PerspectiveCamera(55,16/9,.08,7000)
 const cars=new Map(),p={},q={},eye=new T.Vector3(),look=new T.Vector3(),tmp=new T.Vector3()
 let mode='Chase',quality='Medium',set=QUALITY.Medium,composer=null,swing=0,snap=true,clock=0,shake=0,stopped=0,slow=0,scale=1,hero_=0,still=matchMedia('(prefers-reduced-motion: reduce)').matches
 const key=new T.Color(),fill=new T.Color(),zero=new T.Vector3(),upward=new T.Vector3(),across=new T.Vector3(),along=new T.Vector3()
 RaceCar.calm=still

 function size(){
  const w=canvas.clientWidth||1280,h=canvas.clientHeight||720
  const ratio=Math.min(window.devicePixelRatio||1,2)*set.scale*scale
  renderer.setPixelRatio(clamp(ratio,.45,2));renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix()
  effects.unit(h*renderer.getPixelRatio()*.9)
  composer?.setPixelRatio(renderer.getPixelRatio());composer?.setSize(w,h)
 }
 function setQuality(name){
  quality=name;set=QUALITY[name];scale=1
  sun.castShadow=set.shadow>0;cabin.visible=name==='High'   // a lamp costs time in every pixel
  if(set.shadow){sun.shadow.mapSize.set(set.shadow,set.shadow);sun.shadow.map?.dispose();sun.shadow.map=null}
  composer?.dispose();composer=null
  if(set.post){
   composer=new T.EffectComposer(renderer,new T.WebGLRenderTarget(4,4,{type:T.HalfFloatType,samples:4}))
   composer.addPass(new T.RenderPass(scene,camera));composer.addPass(new T.UnrealBloomPass(new T.Vector2(256,256),.22,.5,1.1));composer.addPass(new T.OutputPass())
  }
  circuit.density(set.trees);effects.limit(name==='Low'?.45:name==='Medium'?.75:1);rain.quality(name)
  size()
 }
 new ResizeObserver(size).observe(canvas)
 // Time of day: sun, haze, sky picture and the light it throws on everything.
 // Rain cloud covers it in steps, because the light of the sky is computed anew at each one.
 let light='',skyLight=null,gloom=0,thick=0
 const base=track.h.reduce((a,b)=>Math.min(a,b),1e9)
 function shine(){
  const p=setAir(light,base,gloom,rain.now.rain);sky.set(p);thick=rain.now.rain
  SUN.set(...p.sun).normalize();sun.color.copy(p.key);sun.intensity=p.power;scene.fog.color.copy(p.haze);scene.fog.density=p.density
  renderer.toneMappingExposure=p.exposure;scene.environmentIntensity=p.fill;renderer.setClearColor(p.haze)
  key.copy(p.key).multiplyScalar(p.power*.30);fill.copy(p.haze).multiplyScalar(.55*p.fill)
 }
 function setLight(name){
  if(!LIGHTS[name])return
  if(name===light)return
  light=name;relight()
 }
 function relight(){
  shine();skyLight?.dispose();skyLight=null
  if(light==='Noon'&&!gloom)scene.environment=noonLight
  else{
   // Light the scene from the sky as drawn, over dark ground.
   const s=new T.Scene();s.add(sky.mesh.clone());s.background=new T.Color('#2c3126');sky.mesh.material.toneMapped=false
   skyLight=pm.fromScene(s,.02,1,9000);sky.mesh.material.toneMapped=true;scene.environment=skyLight.texture
  }
 }

 function cloud(){const now=rain.now,goal=Math.round(Math.min(1,Math.max(now.rain*5,Math.min(.5,now.film)))*4)/4;if(goal===gloom)return false;gloom=goal;return true}

 // A point in the followed car: metres to the right, up from the road and forward.
 const inside=(out,right,up,f)=>{const m=cars.get(hero_).models[0];return out.set(-right,up-.03+m.kit.low,f).applyMatrix4(m.g.matrixWorld)}
 // The camera beside the road: the next post, or another place when the forest inside a bend or a crest hides the car from it.
 const post={k:-1,next:0,x:0,y:0,z:0},clear=(p,at)=>{for(let i=1;i<8;i++){const g=track.nearest(mix(p.x,at.x,i/8),mix(p.z,at.z,i/8),30);if(g.i<0||g.d>11||g.h>mix(p.y+1.6,at.y+.7,i/8))return false}return true}
 function stand(k,at,s){
  if(k===post.k&&clock<post.next)return
  const same=k===post.k;post.k=k;post.next=clock+.25;if(same&&clear(post,at))return
  for(let i=0;i<6;i++){if(i<2)postAt(track,k-i,q);else track.at(s+(i<4?34:16),i%2?8.6:-8.6,q);if(i===5||clear(q,at))break}
  post.x=q.x;post.y=q.y;post.z=q.z
 }
 // What kerbs, flat spots and torn air do to the camera between two states of the server. A bump stop gives one blow.
 function jolt(c){
  const top=a=>a?.length?Math.max(a[0],a[1],a[2],a[3]):0,go=Math.min(1,c.v/20),stop=top(c.stop_load);let kerb=top(c.kerb_load)/9000
  if(!c.kerb_load&&c.surface)for(let i=0;i<4;i++)if(c.surface[i]===1)kerb=Math.max(kerb,(c.loads?.[i]||0)/9000)
  if(stop>stopped+300&&stop>1500)shake=Math.min(1,shake+stop/14000);stopped=stop
  return go*(Math.min(1.5,kerb)+.45*Math.min(1.4,Math.sqrt(top(c.flat_depth)/.00025))+.22*Math.min(1.5,Math.abs(c.wake_buffet||0)/3))*(mode==='Trackside'?0:1)
 }
 function aim(hero,dt,menu){
  hero_=hero.id
  const at=track.at(hero.s,hero.y,p),heading=Math.atan2(at.tz,at.tx)+hero.yaw,travel=heading+(hero.v>4?clamp(hero.slip||0,-1.2,1.2)*.8:0),fx=Math.cos(heading),fz=Math.sin(heading)
  const felt=cars.get(hero.id).felt;let fov=55
  const seat=mode==='Passenger'&&!menu,cockpit=(mode==='Cockpit'||seat)&&!menu
  if(menu){
   const a=heading+2.5+Math.sin(clock*.07)*1.1,r=6.3
   eye.set(at.x+Math.cos(a+Math.PI)*r,at.y+1.15+.35*Math.sin(clock*.11),at.z+Math.sin(a+Math.PI)*r)
   look.set(at.x,at.y+.62,at.z);fov=33;snap=true
   // Leave room for the menu on the left.
   const off=canvas.clientWidth>900?1.15:0;look.x+=Math.sin(a)*off;look.z-=Math.cos(a)*off
  }else if(mode==='Chase'){
   // The camera follows where the car is going, so a slide shows its angle.
   const d=((travel-swing+Math.PI*3)%(Math.PI*2))-Math.PI;swing=snap?travel:swing+d*(1-Math.exp(-dt*7))
   const back=5.4+hero.v*.012-(hero.ax||0)*.018
   eye.set(at.x-Math.cos(swing)*back,at.y+1.72+Math.max(0,-at.slope)*back,at.z-Math.sin(swing)*back)
   eye.y=Math.max(eye.y,track.at(hero.s-back,hero.y,q).y+1.45)
   track.at(hero.s+9,hero.y*.7,q);look.set(mix(at.x+fx*9,q.x,.45),mix(at.y,q.y,.7)+.35,mix(at.z+fz*9,q.z,.45));fov=52+hero.v*.16;snap=false
  }else if(mode==='Trackside'){
   const k=Math.floor((hero.s+60)/GAP)%Math.floor(track.length/GAP)
   stand(k,at,hero.s);eye.set(post.x,post.y+1.5+hash(k,8)*2.4,post.z);look.set(at.x+fx*1.5,at.y+.6,at.z+fz*1.5)
   fov=clamp(2*Math.atan(6.5/Math.max(7,eye.distanceTo(look)))*57.3,7,62);snap=true
  }else if(mode==='Replay'){
   // First from beside the road, then close to the damage while the car comes to rest.
   const cut=shot.off<shot.cut?shot.first:shot.second,h=Math.atan2(at.tz,at.tx)+hero.yaw,c=Math.cos(h),n=Math.sin(h),[l,f]=shot.corner
   if(cut===shot.first){track.at(cut.s,cut.y,q);eye.set(q.x,q.y+cut.up+.12*Math.sin(clock*.6),q.z)}
   else{const x=at.x+cut.x,z=at.z+cut.z,g=track.nearest(x,z,40);eye.set(x,(g.i<0?at.y:g.h)+cut.up,z)}
   look.set(at.x+(c*f*1.5+n*l*.5)*cut.lead,at.y+.55,at.z+(n*f*1.5-c*l*.5)*cut.lead)
   fov=clamp(2*Math.atan((cut===shot.first?3.1:2.0)/Math.max(3,eye.distanceTo(look)))*57.3/Math.min(1,camera.aspect*.8),9,64);snap=true
  }else if(seat){
   // Right-hand passenger seat, turned toward the driver with the road still in view.
   // The head is a mass on a neck: braking throws it forward, a corner to the outside, and the eyes stay on the scene.
   const h=sway.step(dt,felt.right,0,felt.ahead,still?.02:.16)
   inside(eye,.585+h.x,.965+h.y,.06+clamp(h.z,-.03,.09));inside(look,-.03+h.x*.4,.80-h.z*.5,1.0);fov=68;snap=true
  }else{
   const fwd=cockpit?.42:.62,up=cockpit?1.02:1.18
   const h=cockpit?sway.step(dt,felt.right,0,felt.ahead,still?.02:.12):zero
   inside(eye,h.x,up+h.y,fwd+clamp(h.z,-.03,.07));inside(look,0,up-(cockpit?.9:1.2),fwd+20)
   // Look into the corner while the car points down the road.
   track.at(hero.s+22,hero.y*.6,q);if(!hero.on_roof&&Math.abs(hero.yaw)<.9){look.x=mix(look.x,q.x,.35);look.z=mix(look.z,q.z,.35)}
   fov=cockpit?66:62+hero.v*.08;snap=true
  }
  camera.position.copy(eye)
  if(!menu){
   const rough=(hero.offroad?.045:.0035)*Math.min(1,hero.v/40)*(still?.3:1)+(shake*.04+jolt(hero)*.011)*(still?.25:1);shake*=Math.exp(-dt*4.2)
   camera.position.x+=(noise(clock*21,1)-.5)*rough*2;camera.position.y+=(noise(clock*23,7)-.5)*rough*2
  }
  camera.up.set(0,1,0)
  if(cockpit||mode==='Bonnet'&&!menu){upward.setFromMatrixColumn(cars.get(hero.id).models[0].g.matrixWorld,1);camera.up.lerp(upward,still&&!hero.on_roof?.4:1).normalize()}
  camera.lookAt(look)
  if(!menu&&mode==='Chase')camera.rotateZ(clamp((hero.roll||0)*.0011,-.02,.02))
  if(camera.aspect<1&&mode==='Chase'&&!menu)fov=Math.min(84,fov*1.32)   // an upright phone
  if(Math.abs(camera.fov-fov)>.02){camera.fov=fov;camera.updateProjectionMatrix()}
 }

 // list: cars to draw; hero: the followed car.
 function frame(dt,list,hero,menu=false,parts=null){
  clock+=dt
  for(const [id,c] of cars){let kept=false;for(const x of list)if(x.id===id)kept=true;if(!kept){c.dispose(scene);cars.delete(id);effects.forget(id)}}
  for(const c of list){
   let model=cars.get(c.id)
   const at=track.at(c.s,c.y,q),look=looks.get(c.look)||model?.look||STANDARD
   if(!model){model=new RaceCar(rooms,c.color,look);cars.set(c.id,model);scene.add(model.root)}
   if(model.look!==look)model.dress(look,at,c,!menu)
   // The camera still stands where it was a frame ago; it follows its own car, which is therefore always near.
   model.set(c,at,dt,c.id===hero.id&&(menu||mode!=='Trackside')?0:Math.hypot(at.x-camera.position.x,at.z-camera.position.z))
  }
  aim(hero,dt,menu);surround(track,hero.s,hero.y,light,quality!=='Low',cabin.visible)
  for(const c of list){
   const model=cars.get(c.id),at=track.at(c.s,c.y,q),mine=c.id===hero.id
   // Hide the car the camera sits on, and any rival overlapping the chase camera.
   const close=Math.hypot(at.x-camera.position.x,at.z-camera.position.z)<3.6
   model.root.visible=menu||(mine?mode!=='Bonnet':!(close&&mode==='Chase'))
   if(mine){
    const cab=!menu&&(mode==='Cockpit'||mode==='Passenger');if(model.livery.glass)model.livery.glass.opacity=cab?.025:.42
    dash.show(model.livery,c);cabin.intensity=cab?1.1:0;if(cab)inside(cabin.position,.12,.78,.75)
   }
   const driver=model.models[0].driver;if(driver)driver.torso.visible=driver.head.visible=!(mine&&mode==='Cockpit'&&!menu)   // from the driver's own eyes only arms and legs remain
   if(!menu){const blow=effects.car(c,at,model,dt,camera.position);if(mine&&blow)shake=Math.min(1,shake+blow/14);model.drift(dt,at,c)}
  }
  loose.show(menu?null:parts,cars);rain.frame(dt,list,cars,hero,camera,mode,menu,2*Math.tan(camera.fov*Math.PI/360)/(canvas.clientHeight||720)/renderer.getPixelRatio(),scene.fog.density)
  if(gloom||rain.now.film||rain.now.rain){if(cloud())relight();else if(Math.abs(thick-rain.now.rain)>.03)shine()}
  effects.film=rain.now.film;effects.frame(dt,SUN,key,fill);sky.mesh.position.copy(camera.position)
  // Keep the shadow map on whole texels, so its edges stay put while the car moves.
  const at=track.at(hero.s+(menu?0:22),0,q),texel=124/(set.shadow||1024);across.set(-SUN.z,0,SUN.x).normalize();along.crossVectors(SUN,across)
  tmp.set(at.x,at.y,at.z);const u=tmp.dot(across),w=tmp.dot(along);tmp.addScaledVector(across,Math.round(u/texel)*texel-u).addScaledVector(along,Math.round(w/texel)*texel-w)
  sun.target.position.copy(tmp);sun.position.copy(tmp).addScaledVector(SUN,210)
  circuit.update(camera,set.range*(1-.25*gloom),clock)   // rain hides the distance
  rear.frame(cars.get(hero.id),hero,!menu&&(mode==='Cockpit'||mode==='Passenger')?set.rear:0)
  composer?composer.render():renderer.render(scene,camera)
 }
 // A replay draws the followed car anew, so that its dents appear when they happened, and gives the old one back afterwards.
 let shot=null,kept=null
 // Where to look from, so that the struck corner of the car is in view. path: the car at times `off` from the hit; hit.on: the place on the car.
 function direct(path,hit){
  const on=hit.on&&Math.abs(hit.on[0])<2&&Math.abs(hit.on[2])<3.5?hit.on:[0,.5,2],l=clamp(on[0],-1,1),f=Math.sign(on[2]||1)*Math.max(.55,Math.min(1,Math.abs(on[2])/2.2))
  const at=path.map(b=>{const g=track.at(b.s,b.y,{}),h=Math.atan2(g.tz,g.tx)+b.yaw,c=Math.cos(h),n=Math.sin(h),k=Math.hypot(l*.8,f);return {off:b.off,s:b.s,y:b.y,x:g.x,z:g.z,tx:g.tx,tz:g.tz,dx:(c*f+n*l*.8)/k,dz:(n*f-c*l*.8)/k}})
  const early=at.filter(p=>p.off<=.75),end=at.at(-1),mid=at.find(p=>p.off>=0)||end,g={};let first=null,second=null,best=-1e9
  for(let ds=-21;ds<=30;ds+=3)for(let y=-8;y<=8;y+=2){
   const s=mid.s+ds;track.at(s,y,g);let worth=0,n=0,close=99
   for(const p of early){const x=g.x-p.x,z=g.z-p.z,d=Math.hypot(x,z);close=Math.min(close,d);if(p.off<-.1)continue;worth+=(x*p.dx+z*p.dz)/d-.045*Math.abs(d-8);n++}
   if(close>4.2&&n&&worth/n>best){best=worth/n;first={s,y,up:1.25,lead:.4}}
  }
  best=-1e9
  for(let k=0;k<24;k++){
   const a=k*Math.PI/12,x=Math.cos(a),z=Math.sin(a),y=end.y+4.9*(z*end.tx-x*end.tz),worth=x*end.dx+z*end.dz-Math.max(0,Math.abs(y)-9.6)*6
   if(worth>best){best=worth;second={x:x*4.9,z:z*4.9,up:Math.abs(end.y)>10?2.3:Math.abs(y)>8.8?2:1.6,lead:.7}}
  }
  return {first:first||{s:mid.s+9,y:mid.y>0?-6:6,up:1.35,lead:.2},second,cut:.8,off:-9,corner:[l,f]}
 }
 // The caller moves `off` of the returned shot along, in seconds from the hit.
 function beginReplay(id,path,hit){
  const m=cars.get(id);kept=m?[id,m]:null;if(m){m.root.visible=false;cars.delete(id)}
  effects.forget(id);shot=direct(path,hit);shot.path=path;effects.mend(path[0].s);mode='Replay';return shot
 }
 function endReplay(name){
  if(kept){const [id,m]=kept;cars.get(id)?.dispose(scene);cars.set(id,m);effects.forget(id);kept=null}
  for(const b of shot?.path||[])if(Math.abs(b.y)>7.4)effects.lean(b)   // the rail as the crash left it, also after a replay cut short
  shot=null;mode=name;snap=true
 }
 // The next race: whole cars and straight rails again.
 function restart(){for(const [id,m] of cars){m.dispose(scene);cars.delete(id);effects.forget(id)}effects.mend(0,1e9);snap=true}
 // Lower the resolution when frames are late: the local model shares this GPU.
 function pace(ms){
  slow=mix(slow,ms,.04)
  if(slow>30&&scale>.6){scale-=.1;slow=20;size()}else if(slow<13&&scale<1){scale+=.1;slow=20;size()}
 }
 setTimeout(()=>rooms.warm(),2500)
 async function learn(name,look){look=full(look);await rooms.prepare(look);looks.set(name,look)}
 setQuality('Medium');setLight('Noon');scene.updateMatrixWorld()
 return {frame,pace,restart,beginReplay,endReplay,setQuality,setLight,setWeather:rain.set,weather:rain.now,track,renderer,model:near.scene,kit:kits[0],rooms,book,looks,learn,eye:camera,effects,cars,
  set calm(on){still=RaceCar.calm=on;sway.rest()},get calm(){return still},info:()=>({...renderer.info.render,scale,quality}),
  set camera(name){mode=name;snap=true},get camera(){return mode}}
}
