// The spectator view. It draws the same race state as the driver's camera but never feeds the model.
import * as T from './assets/three.js'
import {Track,hash,noise,smooth} from './track.js'
import {images,buildWorld,buildSky,setAir,surround,air,hazy,AROUND,LIGHTS,GAP,postAt,woods} from './world.js'
import {createWake} from './air.js'
import {readCar,RaceCar,Dash,Loose,heads} from './car.js'
import {GROW} from './forest.js'
import {plainShadows,shadowOf,bare,reach,few} from './slim.js'
import {createSight} from './sight.js'
import {Showroom,full,STANDARD,shapes,version} from './look.js'
import {Occupant} from './occupant.js'
import {Head} from './head.js'
import {createEffects} from './effects.js'
import {createRain} from './rain.js'
import {buildPits} from './pits.js'
import {LIGHT,createSun,createCover,Iris} from './light.js'
import {Film} from './film.js'

const SUN=new T.Vector3()
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),mix=(a,b,t)=>a+(b-a)*t
export const CAMERAS=['Chase','Passenger','Cockpit','Bonnet','Trackside']
// post: what film.js does. ao, shafts and taps are samples per pixel; time steadies the picture with the ones before it. soft: shadow edges that widen with distance.
// cars: metres to which other cars are drawn in full. samples: of each point, for the edges.
export const QUALITY={
 Low:{scale:.7,most:1,shadow:0,soft:0,range:900,cars:10,fine:2,post:null,trees:.45,rear:0,detail:{near:0,mid:60,floor:0}},
 Medium:{scale:1,most:1.5,shadow:1536,soft:0,range:1500,cars:12,fine:2,post:{ao:0,shafts:0,time:false,taps:8,glow:false,samples:4},trees:.8,rear:4,detail:{near:24,mid:75,floor:.6}},
 High:{scale:1.25,most:2.2,shadow:2048,soft:1,range:2400,cars:16,fine:2,post:{ao:8,shafts:8,time:true,taps:12,glow:true,samples:2},trees:1,rear:3,detail:{near:40,mid:120,floor:1}},
 Ultra:{scale:2,most:5.2,shadow:4096,soft:1,range:3200,cars:34,fine:9,post:{ao:14,shafts:14,time:true,taps:20,glow:true,samples:4},trees:1,rear:1,detail:{near:75,mid:220,floor:1}}}

/* ---------- rear view ---------- */
// A wall and the engine stand behind the seats, so the mirror on the windscreen is a small screen that shows the road behind, drawn every few frames.
function createRear(renderer,scene,track,sky){
 const target=new T.WebGLRenderTarget(288,88,{type:T.HalfFloatType}),eye=new T.PerspectiveCamera(17,288/88,.4,420),root=new T.Group(),q={},near=new T.Vector3()
 const glass=new T.PlaneGeometry(.196,.060).rotateY(Math.PI);{const u=glass.attributes.uv;for(let i=0;i<u.count;i++)u.setX(i,1-u.getX(i))}   // left stays left, as in a mirror
 const screen=new T.Mesh(glass,new T.MeshBasicMaterial({map:target.texture,color:'#c4c8cc'}));screen.position.z=-.0075
 root.add(new T.Mesh(new T.BoxGeometry(.212,.074,.014),new T.MeshStandardMaterial({color:'#0c0d0f',roughness:.7})),screen,new T.Mesh(new T.CylinderGeometry(.005,.007,.052,12).rotateX(.35).translate(0,.054,.010),new T.MeshStandardMaterial({color:'#17181a',roughness:.5,metalness:.6})))
 root.position.set(0,.984,.780);root.rotation.set(-.05,0,0,'YXZ');let turn=0
 return {
  frame(model,hero,every){
   const on=!!every&&!hero.on_roof&&!model?.look.off.some(i=>i==='windscreen'||i==='roof');       // it hangs on the windscreen
   root.visible=on;REAR.rearOn.value=0;if(model)REAR.flank.value.copy(model.livery.color);if(!on||!model)return
   REAR.rearOn.value=1;REAR.rearMap.value=target.texture
   const g=model.models[0].g;if(root.parent!==g)g.add(root)
   if(turn++%every)return
   near.set(0,1.02+model.models[0].kit.low,-1.9).applyMatrix4(g.matrixWorld);eye.position.copy(near);track.at(hero.s-34,hero.y*.6,q);eye.up.set(0,1,0);eye.lookAt(q.x,q.y+.9,q.z)
   const seen=model.root.visible,shadows=renderer.shadowMap.autoUpdate,sx=sky.mesh.position.x,sy=sky.mesh.position.y,sz=sky.mesh.position.z
   REAR.rearOn.value=0;REAR.rearMap.value=null      // nothing may read the picture while it is drawn: the driver would leave those parts out
   model.root.visible=false;renderer.shadowMap.autoUpdate=false;sky.mesh.position.copy(near);{const b=GROW.band.value,x=b.x,y=b.y;b.x=-3;b.y=-2;renderer.setRenderTarget(target);renderer.render(scene,eye);renderer.setRenderTarget(null);b.x=x;b.y=y}
   REAR.rearOn.value=1;REAR.rearMap.value=target.texture
   sky.mesh.position.set(sx,sy,sz);renderer.shadowMap.autoUpdate=shadows;model.root.visible=seen
  }}
}
/* ---------- daylight in the cabin ---------- */
// Sky and road light the cabin through four panes. Each is [centre, outward normal, area in m²] in the frame of the car: x to its left, y up, z forward.
// What a pane gives falls with its distance and with both angles, as from a bright surface of its size; from above comes the sky, from below the road.
// Black trim reflects some 4 % of the light, more than the darkest colours of the model.
// The eye opens inside a car, but only so far: `gain` keeps the trim at about half the brightness of the road outside, at any time of day.
const PANES=[[0,.95,.94, 0,.86,.51, 1.1],[.61,.91,.13, .82,.57,0, .30],[-.61,.91,.13, -.82,.57,0, .30],[0,1.05,-.66, 0,.93,-.36, .45]]
const DAY={dayFrom:{value:new T.Matrix4()},daySky:{value:new T.Vector4()},dayRoad:{value:new T.Vector3()},daySide:{value:new T.Vector2(1,1)}}
const v3=(a,i)=>`vec3(${a.slice(i,i+3).map(x=>x.toFixed(3))})`,DAYLIGHT=`
uniform mat4 dayFrom;uniform vec4 daySky;uniform vec3 dayRoad;uniform vec2 daySide;
vec3 pane(vec3 p,vec3 n,vec3 c,vec3 out_,float area){
 vec3 d=c-p;float r2=dot(d,d);d*=inversesqrt(r2);
 return mix(dayRoad,daySky.rgb,smoothstep(-.35,.25,d.y))*max(0.,(dot(n,d)+.25)/1.25)*max(.12,dot(out_,d))*area/(3.14*r2+area);
}`
const lit=new WeakSet()
function daylight(m){
 if(lit.has(m)||!m.isMeshStandardMaterial||m.transparent)return
 lit.add(m)
 const before=m.onBeforeCompile,key=Object.hasOwn(m,'customProgramCacheKey')?m.customProgramCacheKey:()=>before.toString()
 m.onBeforeCompile=function(s,r){
  before.call(this,s,r);Object.assign(s.uniforms,DAY)
  s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>'+DAYLIGHT).replace('#include <aomap_fragment>',`#include <aomap_fragment>
if(daySky.w>0.){
 vec3 at=(dayFrom*vec4(-vViewPosition,1.)).xyz;
 if(abs(at.x)<.80&&at.y>.08&&at.y<1.16&&at.z>-.90&&at.z<1.46){
  vec3 n=mat3(dayFrom)*normal;
  vec3 day=${PANES.map((a,i)=>`pane(at,n,${v3(a,0)},${v3(a,3)},${a[6].toFixed(2)})${['','*daySide.x','*daySide.y',''][i]}`).join('+')};
  reflectedLight.indirectSpecular*=mix(1.,.4,smoothstep(.4,.7,roughnessFactor));   // little of the sky is seen from in here
  reflectedLight.indirectDiffuse=(reflectedLight.indirectDiffuse*.05+(diffuseColor.rgb+.032)*(1.-metalnessFactor)*(day+.05*daySky.rgb))*daySky.w;
 }
}`)
 }
 m.customProgramCacheKey=function(){return key.call(this)+' daylight'};m.needsUpdate=true
}
// The outer mirrors, seen from a seat. The model has flat glass set for the driver; here each is slightly convex and set for whoever looks into it.
// It shows the picture of the road behind that the small screen uses anyway, the own flank at its inner edge, and beyond the picture what polished paint mirrors.
const REAR={rearMap:{value:null},rearOn:{value:0},flank:{value:new T.Color()}}
function outerMirror(m){
 if(lit.has(m))return
 lit.add(m);m.onBeforeCompile=s=>{
  Object.assign(s.uniforms,DAY,REAR)
  s.fragmentShader=s.fragmentShader.replace('#include <common>',`#include <common>
uniform mat4 dayFrom;uniform vec4 daySky;uniform sampler2D rearMap;uniform float rearOn;uniform vec3 flank;
float h1(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
float n1(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+vec2(1,1)),f.x),f.y);}
`).replace('void main() {',AROUND+'\nvoid main() {').replace('#include <normal_fragment_maps>',`#include <normal_fragment_maps>
vec3 at=(dayFrom*vec4(-vViewPosition,1.)).xyz;float hand=at.x<0.?-1.:1.;bool mine=daySky.w>0.&&abs(at.x)<1.4&&abs(at.z-.69)<.3&&abs(at.y-.92)<.2;
if(mine){vec3 mid=vec3(hand*.98,.917,.69);normal=normalize(normalize((dayFrom*vec4(0.,0.,0.,1.)).xyz-mid)+normalize(vec3(hand*.13,-.035,-1.))+(at-mid)*.32)*mat3(dayFrom);}`)
   .replace('#include <lights_fragment_maps>',`#include <lights_fragment_maps>
if(mine){
 vec3 ray=inverseTransformDirection(reflect(-geometryViewDir,normal),viewMatrix),from=cameraPosition-(vec4(vViewPosition,0.)*viewMatrix).xyz,r=mat3(dayFrom)*reflect(-geometryViewDir,normal);
 radiance=around(radiance,from,ray,0.);
 if(rearOn>.5&&r.z<0.){vec2 e=r.xy/-r.z/vec2(.489,.1495),d=abs(e);radiance=mix(radiance,texture2D(rearMap,e*.5+.5).rgb,smoothstep(1.,.92,max(d.x,d.y)));}   // the picture is 52 by 17 degrees
 // The side of the car, painted below and glass above.
 float back=(abs(at.x)-.975)/max(1e-4,-r.x*hand),up=at.y+r.y*back;if(r.x*hand<0.&&back<2.2)radiance=mix(flank*nearHue*(.10+.26*up),nearHue*(.012+.04*smoothstep(.85,1.,up)),smoothstep(.86,.88,up));
 radiance*=.8;
}`)
 };hazy(m);m.customProgramCacheKey=()=>'outer mirror';m.needsUpdate=true
}
/* ---------- view ---------- */
export async function createView(canvas,course,progress=()=>{}){
 const renderer=new T.WebGLRenderer({canvas,antialias:true,powerPreference:'high-performance'})
 renderer.toneMapping=T.CustomToneMapping
 renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap
 progress('Loading circuit')
 const gltf=new T.GLTFLoader()
 const [book,tex,terrain,near,far]=await Promise.all([fetch('/parts').then(r=>r.json()).catch(()=>null),images(renderer),fetch('assets/terrain.bin').then(r=>r.arrayBuffer()),gltf.loadAsync('assets/car.glb'),gltf.loadAsync('assets/car-far.glb')])
 const track=new Track(course,terrain),kits=[near,far].map(readCar),rooms=new Showroom(book,kits),looks=new Map()
 const scene=new T.Scene();scene.fog=new T.FogExp2('#a4b8c8',.0004)
 const pm=new T.PMREMGenerator(renderer),noonLight=pm.fromEquirectangular(tex.hdr).texture;tex.hdr.dispose()
 const glow=document.createElement('canvas');glow.width=128;glow.height=256
 // 3.4 x 6.2 m: the light missing under the floor, deepest under the tyres, thinner around the car.
 // Worked out point by point: Safari knows no blur in a canvas.
 {const c=glow.getContext('2d'),d=c.createImageData(128,256),far=(x,z,w,l)=>Math.hypot(Math.max(0,Math.abs(x)-w),Math.max(0,Math.abs(z)-l))
  for(let j=0,o=3;j<256;j++)for(let i=0;i<128;i++,o+=4){const x=(i-63.5)/128*3.4,z=(j-127.5)/256*6.2,f=far(x,z,.70,1.95),t=far(Math.abs(x)-.86,Math.abs(z)-1.32,.11,.16),rim=Math.min(1,(1.7-Math.abs(x))/.4,(3.1-Math.abs(z))/.4);d.data[o]=255*Math.max(.80*Math.exp(-f*f*14)+.24*Math.exp(-f*1.6)*Math.min(1,rim)*(1-Math.exp(-f*f*14)),.9*Math.exp(-t*t*160))}
  c.putImageData(d,0,0)}
 RaceCar.shadowPaint=new T.MeshBasicMaterial({map:new T.CanvasTexture(glow),transparent:true,opacity:.86,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-4})

 const sky=buildSky(tex,scene)
 const wake=createWake(scene,track,woods),sun=createSun(scene),iris=new Iris(),film=new Film(renderer,scene,null)

 progress('Building the Nordschleife');await new Promise(r=>setTimeout(r))
 const world=new T.Group();scene.add(world)
 const circuit=buildWorld(renderer,track,tex,world),pits=buildPits(track,world),cover=createCover(renderer,track,circuit.crowns),sight=createSight(track,cover.relief)
 const rear=createRear(renderer,scene,track,sky)
 const dash=new Dash(),effects=createEffects(scene,track,circuit),loose=new Loose(scene,rooms,track),sway=new Occupant(),rain=createRain(scene,track,near.scene)
 const camera=new T.PerspectiveCamera(55,16/9,.08,7000)
 const cars=new Map(),p={},q={},eye=new T.Vector3(),look=new T.Vector3(),tmp=new T.Vector3()
 const hazeHue=new T.Color(),pan=new T.Vector3()
 let haul=0,tip=0,built='',shown=0
 let fresh=true,reset=false,frames=0,mode='Chase',quality='Medium',set=QUALITY.Medium,swing=0,snap=true,clock=0,shake=0,stopped=0,slow=0,scale=1,hero_=0,gaze=0,gazeAt=null,gain=0,still=matchMedia('(prefers-reduced-motion: reduce)').matches
 const key=new T.Color(),fill=new T.Color(),dimKey=new T.Color(),dimFill=new T.Color(),zero=new T.Vector3(),upward=new T.Vector3(),across=new T.Vector3(),along=new T.Vector3()
 RaceCar.calm=still;plainShadows();film.camera=camera;film.blur=!still
 const head=new Head(canvas)

 function size(){
  const w=canvas.clientWidth||1280,h=canvas.clientHeight||720
  // most: megapixels that a setting draws at best. A fine screen gets a picture of this size, enlarged.
  const ratio=Math.min(Math.min(window.devicePixelRatio||1,2)*set.scale,Math.sqrt(set.most*1e6/(w*h)))*scale
  renderer.setPixelRatio(clamp(ratio,.45,2));renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix()
  effects.unit(h*renderer.getPixelRatio()*.9)
  if(set.post)film.size(w,h,renderer.getPixelRatio())
 }
 function setQuality(name){
  quality=name;set=QUALITY[name];scale=1
  sun.quality(set.shadow);LIGHT.reach.value.w=set.soft
  if(set.post)film.quality(set.post);else film.free()
  circuit.density(set.trees);circuit.detail(set.detail);effects.limit(name==='Low'?.45:name==='Medium'?.75:1);rain.quality(name)
  size()
 }
 new ResizeObserver(size).observe(canvas)
 // Time of day: sun, haze, sky picture and the light it throws on everything.
 // Rain cloud covers it in steps, because the light of the sky is computed anew at each one.
 let light='',skyLight=null,gloom=0,thick=0
 const base=track.h.reduce((a,b)=>Math.min(a,b),1e9)
 const bright=c=>.2126*c.r+.7152*c.g+.0722*c.b,daylight_=[1,1];let openly=1,baked=new T.Vector3()
 function shine(){
  const p=setAir(light,base,gloom,rain.now.rain);sky.set(p);thick=rain.now.rain
  SUN.set(...p.sun).normalize();sun.set(p.key,p.power);scene.fog.color.copy(p.haze);scene.fog.density=p.density;hazeHue.copy(p.glow).multiplyScalar(p.density*(gloom?0:130)*.55)
  openly=p.exposure;daylight_[0]=bright(p.key)*p.power*Math.max(.05,SUN.y);daylight_[1]=Math.PI*bright(p.haze)*p.fill;LIGHT.bounce.value.set(p.key.r,p.key.g*.98,p.key.b*.80).multiplyScalar(p.power*SUN.y*.12);{const k=.034*p.power*SUN.y,f=.24*p.fill;LIGHT.under.value.set(p.key.r*.62*k+p.haze.r*.80*f,p.key.g*.90*k+p.haze.g*.98*f,p.key.b*.72*k+p.haze.b*1.10*f)};scene.environmentIntensity=p.fill;renderer.setClearColor(p.haze)
  // Light through the panes, of which the glass keeps a quarter: the sky with the sunlit clouds and trees in front of it, and what road and grass throw back.
  const up=p.power*p.sun[1]/Math.hypot(...p.sun)/Math.PI,day=DAY.daySky.value
  for(const [to,sun,sky] of [[day,.35,1],[DAY.dayRoad.value,.18,.18]]){to.x=.75*(p.key.r*up*sun+p.haze.r*p.fill*sky);to.y=.75*(p.key.g*up*sun+p.haze.g*p.fill*sky);to.z=.75*(p.key.b*up*sun+p.haze.b*p.fill*sky)}
  // The road outside: a low sun reaches little of it between the trees, and a wet one shines with the sky.
  const direct=bright(p.key)*up,open=bright(p.haze)*p.fill
  gain=5.5*(direct*smooth(.1,.7,p.sun[1])+open*(.4+.5*gloom))/(.75*(.35*direct+open))
  if(baked.distanceTo(SUN)>.05){baked.copy(SUN);cover.bake(SUN)}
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
   const s=new T.Scene(),dome=sky.mesh.clone();dome.position.set(0,0,0);s.add(dome);s.background=new T.Color('#2c3126');sky.mesh.material.toneMapped=false
   skyLight=pm.fromScene(s,.02,1,9000);sky.mesh.material.toneMapped=true;scene.environment=skyLight.texture
  }
 }

 function cloud(){const now=rain.now,goal=Math.round(Math.min(1,Math.max(now.rain*5,Math.min(.5,now.film)))*4)/4;if(goal===gloom)return false;gloom=goal;return true}

 // A point in the followed car: metres to the right, up from the road and forward.
 const inside=(out,right,up,f)=>{const m=cars.get(hero_).models[0];return out.set(-right,up-.03+m.kit.low,f).applyMatrix4(m.g.matrixWorld)}
 // The camera beside the road: the next post, or another place when the forest inside a bend or a crest hides the car from it.
 const post={k:-1,next:0,x:0,y:0,z:0},clear=(p,at)=>{for(let i=1;i<8;i++){const g=track.nearest(mix(p.x,at.x,i/8),mix(p.z,at.z,i/8),30);if(g.i<0||g.past>1||g.h>mix(p.y+1.6,at.y+.7,i/8))return false}return true}
 function stand(k,at,s){
  if(k===post.k&&clock<post.next)return
  const same=k===post.k;post.k=k;post.next=clock+.25;if(same&&clear(post,at))return
  for(let i=0;i<6;i++){if(i<2)postAt(track,k-i,q);else{const side=i%2?1:-1,at=s+(i<4?34:16);track.at(at,side*(track.rail(at,side)-1.4),q)};if(i===5||clear(q,at))break}
  post.x=q.x;post.y=q.y;post.z=q.z
 }
 // What kerbs, flat spots and torn air do to the camera between two states of the server. A bump stop gives one blow.
 function jolt(c){
  const top=a=>a?.length?Math.max(a[0],a[1],a[2],a[3]):0,go=Math.min(1,c.go/20),stop=top(c.stop_load);let kerb=top(c.kerb_load)/9000
  if(!c.kerb_load&&c.surface)for(let i=0;i<4;i++)if(c.surface[i]===1)kerb=Math.max(kerb,(c.loads?.[i]||0)/9000)
  if(stop>stopped+300&&stop>1500)shake=Math.min(1,shake+stop/14000);stopped=stop
  return go*(Math.min(1.5,kerb)+.45*Math.min(1.4,Math.sqrt(top(c.flat_depth)/.00025))+.22*Math.min(1.5,Math.abs(c.wake_buffet||0)/3))*(mode==='Trackside'?0:1)
 }
 const shift=new T.Vector3(),seat_=c=>(mode==='Cockpit'||mode==='Passenger')&&c.feel
 function aim(hero,dt,menu){
  hero_=hero.id
  const at=track.at(hero.s,hero.y,p),heading=Math.atan2(at.tz,at.tx)+hero.yaw,aside=Math.abs(hero.drift),travel=heading+(hero.go>4?hero.drift*mix(.8,1,smooth(.5,1.3,aside)):0),fx=Math.cos(heading),fz=Math.sin(heading)
  const felt=cars.get(hero.id).felt;let fov=55
  const seat=mode==='Passenger'&&!menu,cockpit=(mode==='Cockpit'||seat)&&!menu
  head.sit(cockpit?mode:null);head.step(dt)
  // In a slide the eyes go where the car goes, as far as belt and helmet allow. Going backwards they look ahead again.
  gaze+=((cockpit&&hero.go>4?clamp(hero.drift*.9,-.5,.5)*smooth(.10,.40,aside)*(1-smooth(1.7,2.5,aside)):0)-gaze)*(1-Math.exp(-dt*4))
  const eyes=to=>{const a=gaze*Math.max(0,1-Math.abs(head.now.yaw)/.35),x=to[0]-gazeAt[0],z=to[2]-gazeAt[2],c=Math.cos(a),n=Math.sin(a);to[0]=gazeAt[0]+x*c+z*n;to[2]=gazeAt[2]+z*c-x*n;return to}
  if(menu){
   const a=heading+2.5+Math.sin(clock*.07)*1.1,r=6.3
   eye.set(at.x+Math.cos(a+Math.PI)*r,at.y+1.15+.35*Math.sin(clock*.11),at.z+Math.sin(a+Math.PI)*r)
   look.set(at.x,at.y+.62,at.z);fov=33;snap=true
   // Leave room for the menu on the left.
   const off=canvas.clientWidth>900?1.15:0;look.x+=Math.sin(a)*off;look.z-=Math.cos(a)*off
  }else if(mode==='Chase'){
   // The camera follows where the car is going, so a slide shows its angle. Behind a car that has come to rest after a spin it walks round slowly.
   const d=((travel-swing+Math.PI*3)%(Math.PI*2))-Math.PI,spun=smooth(.5,1.1,Math.abs(d));swing=snap?travel:swing+d*(1-Math.exp(-dt*mix(5,hero.go>4?2.6:hero.go>.7?1.1:0,spun)))
   // A camera of some weight on a long arm: it hangs back when the car leaps ahead, and leans a little in a bend.
   haul=snap?0:haul+((hero.ax||0)*(1-spun)-haul)*(1-Math.exp(-dt*3));tip=snap?0:tip+(clamp((hero.ay??hero.roll??0)*.0021,-.035,.035)-tip)*(1-Math.exp(-dt*3.5))
   const back=5.1+hero.go*.010+haul*.035,ahead=smooth(1.,.35,aside),sx=mix(Math.cos(swing),fx,ahead),sz=mix(Math.sin(swing),fz,ahead)
   eye.set(at.x-Math.cos(swing)*back,at.y+1.95+Math.max(0,-at.slope)*back,at.z-Math.sin(swing)*back)
   eye.y=Math.max(eye.y,track.at(hero.s-back,hero.y,q).y+1.65)
   track.at(hero.s+9,hero.y*.7,q);look.set(mix(at.x+sx*9,q.x,.45*ahead),mix(at.y,q.y,.7)+.62,mix(at.z+sz*9,q.z,.45*ahead));fov=54+hero.go*.14;snap=false
  }else if(mode==='Trackside'){
   const k=Math.floor((hero.s+60)/GAP)%Math.floor(track.length/GAP)
   stand(k,at,hero.s);eye.set(post.x,post.y+1.5+hash(k,8)*2.4,post.z);look.set(at.x+fx*1.5,at.y+.6,at.z+fz*1.5)
   // A long lens. The operator follows with a hand that is a tenth of a second behind and never quite steady.
   if(snap||fresh||post.at!==post.k){pan.copy(look);post.at=post.k;reset=true}else{const f=1-Math.exp(-dt*9);tmp.set(fx,0,fz).multiplyScalar(hero.go*.10);pan.x+=(look.x+tmp.x-pan.x)*f;pan.y+=(look.y-pan.y)*f;pan.z+=(look.z+tmp.z-pan.z)*f}
   const far_=eye.distanceTo(look);look.copy(pan);look.y+=(noise(clock*1.7,3)-.5)*far_*.004;look.x+=(noise(clock*1.3,5)-.5)*far_*.004
   fov=clamp(2*Math.atan(3.6/Math.max(5,far_))*57.3,4.5,58);snap=false
  }else if(mode==='Replay'){
   // First from beside the road, then close to the damage while the car comes to rest.
   const cut=shot.off<shot.cut?shot.first:shot.second,h=Math.atan2(at.tz,at.tx)+hero.yaw,c=Math.cos(h),n=Math.sin(h),[l,f]=shot.corner
   if(cut===shot.first){track.at(cut.s,cut.y,q);eye.set(q.x,q.y+cut.up+.12*Math.sin(clock*.6),q.z)}
   else{const x=at.x+cut.x,z=at.z+cut.z,g=track.nearest(x,z,40);eye.set(x,(g.i<0?at.y:g.h)+cut.up,z)}
   look.set(at.x+(c*f*1.5+n*l*.5)*cut.lead,at.y+.55,at.z+(n*f*1.5-c*l*.5)*cut.lead)
   fov=clamp(2*Math.atan((cut===shot.first?3.1:2.0)/Math.max(3,eye.distanceTo(look)))*57.3/Math.min(1,camera.aspect*.8),9,64);snap=true
  }else if(seat){
   // The passenger sits on the right and a little further back, turned toward the driver with the road still in view.
   // The head is a mass on a neck: braking throws it forward, a corner to the outside, and the eyes stay on the scene.
   const h=sway.look(dt,felt.right,felt.ahead,still?.03:.35)
   const [e,to]=head.aim([.375+h.x,.880+h.y,.125+clamp(h.z,-.03,.09)],[-.20+h.x*.4,.785-h.z*.5,.96])
   gazeAt=e;inside(eye,...e);inside(look,...eyes(to));fov=68*head.now.zoom;snap=true
  }else{
   const fwd=cockpit?.262:.75,up=cockpit?.945:1.12,own=cockpit?-.35:0
   const h=cockpit?sway.look(dt,felt.right,felt.ahead,still?.03:.30):zero
   if(cockpit){const [e,to]=head.aim([own+h.x,up+h.y,fwd+clamp(h.z,-.03,.07)],[own,up-1.5,fwd+20]);gazeAt=e;inside(eye,...e);inside(look,...eyes(to))}
   else{inside(eye,h.x,up+h.y,fwd+clamp(h.z,-.03,.07));inside(look,0,up-1.2,fwd+20)}
   // Look into the corner while the car points down the road, when the built-in driver has the car.
   track.at(hero.s+22,hero.y*.6,q);const lead=(cockpit?.35*Math.max(0,1-Math.abs(head.now.yaw)/.35):.35)*(1-smooth(.3,.9,Math.abs(hero.yaw)))*(hero.pilot?0:1)   // the eyes of a person are their own
   if(!hero.on_roof&&lead){look.x=mix(look.x,q.x,lead);look.z=mix(look.z,q.z,lead)}
   fov=cockpit?66*head.now.zoom:62+hero.go*.08;snap=true
  }
  camera.position.copy(eye)
  // In the seats the eyes shake as the engine shakes the seat: half of its travel gets past neck and spine (estimate).
  if(seat_(hero)&&!menu){const f=hero.feel,k=still?.15:.5;for(let i=0;i<3;i++){const w=6.283*clamp(f.seat_rate[i]||20,4,30),a=Math.min(.02,1.4*f.seat[i]/(w*w))*k;shift.setComponent(i,(noise(clock*w/3.14,3+i*5)-.5)*2*a)}shift.applyQuaternion(cars.get(hero.id).models[0].g.quaternion);camera.position.add(shift)}
  else if(!menu){
   const rough=(hero.offroad?.045:.0035)*Math.min(1,hero.go/40)*(still?.3:1)+(shake*.04+jolt(hero)*.011)*(still?.25:1);shake*=Math.exp(-dt*4.2)
   camera.position.x+=(noise(clock*21,1)-.5)*rough*2;camera.position.y+=(noise(clock*23,7)-.5)*rough*2
  }
  camera.up.set(0,1,0)
  if(cockpit||mode==='Bonnet'&&!menu){upward.setFromMatrixColumn(cars.get(hero.id).models[0].g.matrixWorld,1);camera.up.lerp(upward,still&&!hero.on_roof?.4:1).normalize()}
  camera.lookAt(look)
  if(!menu&&mode==='Chase')camera.rotateZ(tip)
  if(camera.aspect<1&&mode==='Chase'&&!menu)fov=Math.min(84,mode==='Chase'?fov*1.2:fov*1.24)   // an upright phone
  if(Math.abs(camera.fov-fov)>.02){camera.fov=fov;camera.updateProjectionMatrix()}
 }

 // list: cars to draw; hero: the followed car.
 function frame(dt,list,hero,menu=false,parts=null){
  clock+=dt;renderer.info.autoReset=false;renderer.info.reset();RaceCar.left=menu?12:6
  for(const [id,c] of cars){let kept=false;for(const x of list)if(x.id===id)kept=true;if(!kept){c.dispose(scene);cars.delete(id);effects.forget(id)}}
  pits.step(dt,menu?[]:list,api.box)
  const far_=menu?1:reach(camera,set.cars),fine=menu?()=>true:few(list,cars,hero,camera,track,mode==='Trackside',set.fine)
  for(const c of list){
   let model=cars.get(c.id)
   const at=track.at(c.s,c.y,q);if(!c.way)heads(c,at)
   const look=looks.get(c.look)||model?.look||STANDARD
   if(!model){model=new RaceCar(rooms,c.color,look);cars.set(c.id,model);scene.add(model.root)}
   if(model.look!==look)model.dress(look,at,c,!menu)
   // The camera still stands where it was a frame ago; it follows its own car, which is therefore always near.
   model.set(c,at,dt,c.id===hero.id&&(menu||mode!=='Trackside')?0:Math.max(Math.hypot(at.x-camera.position.x,at.z-camera.position.z)*far_,fine(c.id)?0:34));shadowOf(model)
  }
  aim(hero,dt,menu);const cab=!menu&&(mode==='Cockpit'||mode==='Passenger')
  surround(track,hero.s,hero.y,light,quality!=='Low',cab||quality==='High')
  for(const c of list){
   const model=cars.get(c.id),at=track.at(c.s,c.y,q),mine=c.id===hero.id
   // Hide the car the camera sits on, and any rival overlapping the chase camera.
   const close=Math.hypot(at.x-camera.position.x,at.z-camera.position.z)<3.6
   model.root.visible=menu||(mine?mode!=='Bonnet':!(close&&mode==='Chase'))
   if(mine){
    dash.show(model.livery,c)
    const dressed=model.models[0].driver?.dressed;if(cab&&(model.daylit!==model.look||model.dressed!==dressed||frames++%30===0)){model.daylit=model.look;model.dressed=dressed;model.models[0].g.traverse(o=>{if(o.isMesh)Array.isArray(o.material)?o.material.forEach(daylight):o.material.name==='Mirror'?outerMirror(o.material):daylight(o.material)})}
    if(cab){const g=model.models[0].g,wood=air.nearWood.value;g.updateWorldMatrix(true,false);camera.updateMatrixWorld();DAY.dayFrom.value.copy(g.matrixWorld).invert().multiply(camera.matrixWorld);DAY.daySide.value.set(1-.6*wood.x,1-.6*wood.y)}
   }
   bare(model,camera,menu||mine&&cab||mode==='Replay')
   // The simple model has no cabin to look into: from afar tinted glass is dark.
   if(model.livery.glass)model.livery.glass.opacity=mine&&cab?.025:model.near?.34:.86
   const driver=model.models[0].driver;if(driver)driver.torso.visible=driver.head.visible=!(mine&&mode==='Cockpit'&&!menu)   // from the driver's own eyes only arms and legs remain
   if(!menu){const blow=effects.car(c,at,model,dt,camera.position);if(mine&&blow)shake=Math.min(1,shake+blow/14);model.drift(dt,at,c)}
  }
  effects.seat(cab?cars.get(hero.id).models[0].g:null)
  loose.show(menu?null:parts,cars);rain.frame(dt,list,cars,hero,camera,mode,menu,2*Math.tan(camera.fov*Math.PI/360)/(canvas.clientHeight||720)/renderer.getPixelRatio(),scene.fog.density)
  if(gloom||rain.now.film||rain.now.rain){if(cloud())relight();else if(Math.abs(thick-rain.now.rain)>.03)shine()}
  effects.film=rain.now.film
  // Spray, smoke and what the wet road mirrors get no more light than the place has.
  const under_=mix(.24,1,smooth(.1,.8,iris.sky));air.wetHaze.value.copy(scene.fog.color).multiplyScalar(under_);effects.frame(dt,SUN,dimKey.copy(key).multiplyScalar(mix(.3,1,under_)),dimFill.copy(fill).multiplyScalar(under_));sky.mesh.position.copy(camera.position)
  // The sharp shadows lie around the followed car and a little ahead of the camera, the wide ones along the road.
  {const a=track.at(hero.s+(menu?0:cab?12:8),0,q);tmp.set(a.x,a.y,a.z);if(mode==='Trackside'&&!menu)tmp.set(p.x,p.y,p.z);const b=track.at(hero.s+(menu?0:70),0,q);look.set(b.x,b.y,b.z);sun.place(SUN,tmp,look)}
  if(dt>0&&!menu)wake.frame(dt,list);sight.on=!menu;sight.look(camera.position.x,camera.position.y,camera.position.z);circuit.update(camera,set.range*(1-.25*gloom),clock,sight,sun.near.target.position);pits.show(camera,set.range*(1-.25*gloom))   // rain hides the distance
  rear.frame(cars.get(hero.id),hero,!menu&&(mode==='Cockpit'||mode==='Passenger')?set.rear:0)
  const eyes_=iris.step(dt,cover,track,hero.s,daylight_[0],daylight_[1],reset||snap&&fresh,mode==='Trackside');fresh=reset=false;renderer.toneMappingExposure=openly*eyes_;DAY.daySky.value.w=cab?gain*Math.pow(iris.local,.75):0
  // Sparks, rain and all else that is hidden so far: its shaders are built behind the menu, not in the picture in which a car hits the rail.
  if(menu&&built!==quality&&++shown>2){built=quality;renderer.setRenderTarget(set.post?film.t.scene:null);renderer.compile(scene,camera);renderer.setRenderTarget(null)}
  if(set.post)film.render(dt,{cars:list.map(c=>{const r=cars.get(c.id);return {id:c.id,now:r.models[0].g.matrixWorld,hubs:[0,1,2,3].map(i=>r.hub(i,new T.Vector3())),turn:[0,1,2,3].map(i=>c.spin?.length===4?c.spin[i]:c.v/.343)}}),sun:SUN,glowHue:hazeHue,far:sun.far,exposure:renderer.toneMappingExposure,still:menu});else renderer.render(scene,camera)
  DAY.daySky.value.w=0   // the garage draws the same parts
 }
 // A replay draws the followed car anew, so that its dents appear when they happened, and gives the old one back afterwards.
 let shot=null,kept=null
 // Where to look from, so that the struck corner of the car is in view. path: the car at times `off` from the hit; hit.on: the place on the car.
 function direct(path,hit){
  const on=hit.on&&Math.abs(hit.on[0])<2&&Math.abs(hit.on[2])<3.5?hit.on:[0,.5,2],l=clamp(on[0],-1,1),f=Math.sign(on[2]||1)*Math.max(.55,Math.min(1,Math.abs(on[2])/2.2))
  const at=path.map(b=>{const g=track.at(b.s,b.y,{}),h=Math.atan2(g.tz,g.tx)+b.yaw,c=Math.cos(h),n=Math.sin(h),k=Math.hypot(l*.8,f);return {off:b.off,s:b.s,y:b.y,x:g.x,h:g.y,z:g.z,tx:g.tx,tz:g.tz,dx:(c*f+n*l*.8)/k,dz:(n*f-c*l*.8)/k}})
  const early=at.filter(p=>p.off<=.75),end=at.at(-1),mid=at.find(p=>p.off>=0)||end,g={};let first=null,second=null,best=-1e9
  // What stands around the place, from the planted forest: bushes and young firs hide a car from the ground up, of a tree the trunk counts.
  const wood=[],from=new T.Vector3(),to=new T.Vector3()
  scene.traverse(o=>{
   const k=o.isInstancedMesh&&o.geometry.attributes.kind,b=o.boundingSphere;if(!k?.isInstancedBufferAttribute||!b||Math.hypot(b.center.x-mid.x,b.center.z-mid.z)>b.radius+45)return
   for(let i=0,m=o.instanceMatrix.array;i<k.count;i++){const j=i*16,x=m[j+12],z=m[j+14];if(Math.hypot(x-mid.x,z-mid.z)<45)wood.push({x,z,top:m[j+13]+m[j+5],r:k.array[i]===6?m[j]*.34:k.array[i]===2?m[j]*.42:.45})}
  })
  // Leaves between the eye and the car? The last metre before the car does not count.
  const hidden=(e,c)=>{const x=c.x-e.x,z=c.z-e.z,d=x*x+z*z,l=1-1.2/Math.sqrt(d);return wood.some(w=>{const t=clamp(((w.x-e.x)*x+(w.z-e.z)*z)/d,0,l);return e.y+(c.y-e.y)*t<w.top&&Math.hypot(e.x+x*t-w.x,e.z+z*t-w.z)<w.r})}
  const seen=(e,list)=>list.reduce((n,p)=>n+!hidden(e,to.set(p.x,p.h+.55,p.z)),0)/list.length
  // On the road's side of the rail, with free sight at the hit and as long as possible after it.
  for(let ds=-21;ds<=30;ds+=3)for(let y=-8;y<=8;y+=2){
   const s=mid.s+ds;if(Math.abs(y)>track.rail(s,y<0?-1:1)-.6)continue;track.at(s,y,g);let worth=0,n=0,close=99
   for(const p of early){const x=g.x-p.x,z=g.z-p.z,d=Math.hypot(x,z);close=Math.min(close,d);if(p.off<-.1)continue;worth+=(x*p.dx+z*p.dz)/d-.045*Math.abs(d-8);n++}
   if(close<=4.2||!n||worth/n<=best)continue;from.set(g.x,g.y+1.25,g.z);worth=worth/n-(1-seen(from,early))*2-(1-seen(from,[mid]))*9
   if(worth>best){best=worth;first={s,y,up:1.25,lead:.4}}
  }
  const late=at.filter(p=>p.off>.8);best=-1e9
  for(let k=0;k<24;k++){
   const a=k*Math.PI/12,x=Math.cos(a),z=Math.sin(a),y=end.y+4.9*(z*end.tx-x*end.tz),up=Math.abs(end.y)>10?2.3:Math.abs(y)>8.8?2:1.6
   let worth=x*end.dx+z*end.dz-Math.max(0,Math.abs(y)-9.6)*6;if(worth<=best)continue
   worth-=3*late.reduce((n,p)=>n+hidden(from.set(p.x+x*4.9,p.h+up,p.z+z*4.9),to.set(p.x,p.h+.55,p.z)),0)/Math.max(1,late.length)
   if(worth>best){best=worth;second={x:x*4.9,z:z*4.9,up,lead:.7}}
  }
  return {first:first||{s:mid.s+9,y:mid.y>0?-3:3,up:1.35,lead:.2},second,cut:.8,off:-9,corner:[l,f]}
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
 function restart(){for(const [id,m] of cars){m.dispose(scene);cars.delete(id);effects.forget(id)}effects.mend(0,1e9);pits.reset();snap=true}
 // Lower the resolution when frames are late: the local model shares this GPU.
 function pace(ms){
  slow=mix(slow,ms,.04)
  if(slow>30&&scale>.6){scale-=.1;slow=20;size()}else if(slow<13&&scale<1){scale+=.1;slow=20;size()}
 }
 setTimeout(async()=>{await rooms.warm();await brakes(STANDARD);rooms.engine(STANDARD);await rest();for(let i=0;i<4;i++){rooms.corner(STANDARD,i,true,true);await rest()}},2500)
 async function learn(name,look){look=full(look);await rooms.prepare(look);looks.set(name,look);brakes(look)}
 // A wheel that is torn off leaves its brake open to view, with all its holes. These shapes are made between pictures, before somebody needs them.
 const rest=()=>new Promise(r=>setTimeout(r,30))
 async function brakes(look){for(const p of rooms.parts.values())if(/^(disc|bell|hub|upright|brake_duct)\./.test(p.id)){const t=performance.now();shapes(p,version(p,look));if(performance.now()-t>1)await rest()}}
 setQuality('Medium');setLight('Noon');scene.updateMatrixWorld()
 // box: where the followed car's own box is, as the server says.
 const api={box:null,head,scene,frame,pace,restart,beginReplay,endReplay,setQuality,setLight,setWeather:rain.set,weather:rain.now,track,renderer,model:near.scene,kit:kits[0],rooms,book,looks,learn,eye:camera,effects,pits,cars,
  set calm(on){still=RaceCar.calm=on;if(on)film.blur=false;sway.rest()},get calm(){return still},film,sight,info:()=>({...renderer.info.render,textures:renderer.info.memory.textures,filmMB:Math.round((set.post?film.bytes:0)/1e6),passes:film.passes,scale,quality}),
  set camera(name){mode=name;snap=fresh=true;film.cut()},get camera(){return mode}}
 if(new URLSearchParams(location.search).has('gauge'))import('./gauge.js').then(m=>m.createGauge(api))
 return api
}
