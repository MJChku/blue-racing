// The room around the car: floor, walls, lights, lift, parts mat, screw tray and hand tools.
import * as T from './assets/three.js'
const std=(color,metalness,roughness,o={})=>new T.MeshStandardMaterial({color,metalness,roughness,...o})
export const TRAY={x:3.35,y:.92,z:-2.55,cell:.032,across:34}      // screw organiser, open side up
export const BENCH={x:0,y:1.14,z:.2}                                 // middle of an engine on its stand
export const MATS=[{x:1.95,z:-1.75,w:2.7,d:4.9},{x:-4.65,z:-2.9,w:2.7,d:6}]  // where removed parts lie
export function buildRoom(renderer,scene){
 const add=(g,m,x=0,y=0,z=0,o=scene)=>{const e=new T.Mesh(g,m);e.position.set(x,y,z);e.receiveShadow=true;o.add(e);return e},B=(w,h,d)=>new T.BoxGeometry(w,h,d)
 const c=document.createElement('canvas');c.width=c.height=512;{const g=c.getContext('2d');g.fillStyle='#4a4e53';g.fillRect(0,0,512,512);for(let i=0;i<2600;i++){const v=Math.random();g.fillStyle=`rgba(${v>.5?255:0},${v>.5?255:0},${v>.5?255:0},${Math.random()*.035})`;g.beginPath();g.arc(Math.random()*512,Math.random()*512,Math.random()*26,0,7);g.fill()}g.strokeStyle='#3f4347';g.lineWidth=2;g.strokeRect(0,0,512,512)}
 const concrete=new T.CanvasTexture(c);concrete.colorSpace=T.SRGBColorSpace;concrete.wrapS=concrete.wrapT=T.RepeatWrapping;concrete.repeat.set(5,4);concrete.anisotropy=8
 add(new T.PlaneGeometry(15,12).rotateX(-Math.PI/2),std('#fff',.05,.42,{map:concrete}))
 const wall=std('#a3a9af',0,.9),dark=std('#23282e',.3,.6),steel=std('#30363d',.7,.45),accent=std('#2f7bff',.2,.45),lamp=new T.MeshBasicMaterial({color:new T.Color(2.6,2.7,2.8)})
 for(const [w,x,z,r] of [[15,0,-6,0],[15,0,6,Math.PI],[12,-7.5,0,Math.PI/2],[12,7.5,0,-Math.PI/2]]){const m=add(new T.PlaneGeometry(w,4.6),wall,x,2.3,z);m.rotation.y=r;const s=add(new T.PlaneGeometry(w,1.05),dark,x*.999,.525,z*.999);s.rotation.y=r;const k=add(new T.PlaneGeometry(w,.03),accent,x*.998,1.065,z*.998);k.rotation.y=r}
 add(new T.PlaneGeometry(15,12).rotateX(Math.PI/2),std('#565b61',0,.95),0,4.6,0)
 for(const x of [-3.4,0,3.4])for(const z of [-2.7,2.7])add(B(1.5,.05,3.1),lamp,x,4.5,z)
 // Cabinets, bench and tool board.
 for(let i=0;i<6;i++){const x=-5.6+i*1.02;add(B(1,.9,.6),dark,x,.45,-5.65).castShadow=true;for(let k=0;k<4;k++)add(B(.92,.19,.02),steel,x,.14+k*.21,-5.34);}
 add(B(6.2,.05,.66),steel,-3.05,.925,-5.64)
 add(new T.PlaneGeometry(6.1,1.3),std('#3a4148',.1,.8),-3.05,1.9,-5.985)
 for(let i=0;i<22;i++){const l=.16+.32*Math.abs(Math.sin(i*1.7)),x=-5.8+i*.26;add(new T.CylinderGeometry(.011,.011,l,10),steel,x,2.35-l/2,-5.95);add(new T.TorusGeometry(.024,.009,8,18),steel,x,2.36,-5.95)}
 for(const m of MATS){add(B(m.w,.012,m.d),std('#15181c',0,.95),m.x+m.w/2,.006,m.z+m.d/2);}
 // Screw organiser on a trolley.
 const rows=24,w=TRAY.cell*TRAY.across,d=TRAY.cell*rows
 const trolley=new T.Group();trolley.position.set(TRAY.x+w/2,0,TRAY.z+d/2);scene.add(trolley)
 add(B(w+.1,.05,d+.1),steel,0,TRAY.y-.045,0,trolley).castShadow=true;add(B(w,.03,d),std('#101317',0,.98),0,TRAY.y-.016,0,trolley)
 for(const s of [-1,1]){add(B(w+.1,.05,.02),steel,0,TRAY.y,s*(d/2+.04),trolley);add(B(.02,.05,d+.1),steel,s*(w/2+.04),TRAY.y,0,trolley);for(const q of [-1,1])add(B(.04,TRAY.y-.06,.04),steel,s*w*.47,(TRAY.y-.06)/2,q*d*.46,trolley)}
 add(B(w+.06,.03,d+.06),dark,0,.24,0,trolley)
 // Two-post lift. The arms travel with the car.
 const posts=[],carriages=[],arms=new T.Group();scene.add(arms)
 for(const s of [-1,1]){const lift=new T.Group();lift.userData.side=s;posts.push(lift);scene.add(lift);add(B(.30,3.3,.36),steel,s*1.62,1.65,-.1,lift).castShadow=true;add(B(.5,.03,.6),dark,s*1.62,.015,-.1,lift);add(B(.31,.05,.37),accent,s*1.62,3.1,-.1,lift)
  for(const q of [-1,1]){const l=Math.hypot(.86,.62),a=add(B(l,.07,.10),dark,s*1.13,-.075,-.1+q*.31,arms);a.rotation.y=-s*q*Math.atan2(.62,.86)*-1;a.castShadow=true;add(new T.CylinderGeometry(.06,.06,.07,24),accent,s*.72,-.02,-.1+q*.62,arms)}
  const c=add(B(.16,.34,.30),dark,s*1.44,-.05,-.1,arms);c.castShadow=true;c.userData.side=s;carriages.push(c)}
 // Engine stand: a foot on wheels, a post behind the engine, and a head that turns with it.
 const stand=new T.Group(),hub=new T.Group();stand.visible=false;stand.position.set(BENCH.x,0,BENCH.z);scene.add(stand);hub.position.y=BENCH.y;stand.add(hub);const red=std('#b3261e',.35,.42)
 {const back=-.47;add(B(.09,BENCH.y+.02,.09),red,0,(BENCH.y+.02)/2+.06,back-.1,stand);add(B(.86,.07,.09),red,0,.1,back-.1,stand);for(const s of [-1,1]){add(B(.07,.06,1.02),red,s*.34,.1,back+.36,stand);const g=add(B(.05,.62,.05),red,s*.17,.36,back-.1,stand);g.rotation.z=s*.56;for(const z of [back-.1,back+.84]){const w=add(new T.CylinderGeometry(.045,.045,.035,20),dark,s*.34,.045,z,stand);w.rotation.z=Math.PI/2}}
  const j=add(new T.CylinderGeometry(.055,.055,.2,28),steel,0,0,back-.06,hub);j.rotation.x=Math.PI/2;const k=add(new T.CylinderGeometry(.12,.12,.02,32),steel,0,0,back+.05,hub);k.rotation.x=Math.PI/2
  for(const [x,y] of [[-.17,.1],[.17,.1],[-.17,-.13],[.17,-.13]]){const l=Math.hypot(x,y),m=add(B(l+.03,.03,.022),steel,x/2,y/2,back+.06,hub);m.rotation.z=Math.atan2(y,x);const f=add(new T.CylinderGeometry(.014,.014,.17,16),steel,x,y,back+.14,hub);f.rotation.x=Math.PI/2}
  stand.traverse(o=>{o.castShadow=true})}
 // Light: soft room reflections, one key light with a shadow and a work light that follows the eye.
 const pm=new T.PMREMGenerator(renderer);scene.environment=pm.fromScene(scene,.02,.1,40,{position:new T.Vector3(0,1.5,0)}).texture;pm.dispose();scene.environmentIntensity=1.15
 wall.emissive.set('#8fa3b8');wall.emissiveIntensity=.13   // lamps on the walls, so that black parts stand out before them
 const key=new T.SpotLight('#fff4e6',110,0,.72,.7,1.7);key.position.set(2.6,4.4,3.0);key.target.position.set(0,.8,0);key.castShadow=true;key.shadow.mapSize.set(2048,2048);key.shadow.bias=-.0002;key.shadow.normalBias=.012;key.shadow.camera.near=1;key.shadow.camera.far=9
 const work=new T.PointLight('#f2f6ff',5,7,1.4);const back=new T.SpotLight('#dbe7ff',70,0,.62,.8,1.7);back.position.set(-2.6,4.3,-4.9);back.target.position.set(0,1.0,-1.5)   // from behind, for the edges of wing and tail
 scene.add(key,key.target,back,back.target,work,new T.HemisphereLight('#dfe8f2','#30343a',.55))
 return {arms,work,key,stand,hub,posts:[...posts,...carriages]}
}
// Hand tools, pointing down local -Y onto a screw head. They swing about Y.
export function handTool(kind){
 const g=new T.Group(),chrome=std('#cdd2d7',1,.18),grip=std('#14171a',.1,.7),blue=std('#2f7bff',.2,.5)
 const cyl=(r,l,m,x,y,z,axis)=>{const o=new T.Mesh(new T.CylinderGeometry(r,r,l,24),m);o.position.set(x,y,z);if(axis==='x')o.rotation.z=Math.PI/2;g.add(o);return o}
 if(kind==='driver'){cyl(.0035,.11,chrome,0,.055,0);cyl(.014,.085,blue,0,.15,0);cyl(.0145,.02,grip,0,.118,0)}
 else if(kind==='spanner'){const s=new T.Mesh(new T.TorusGeometry(.0135,.0042,10,30).rotateX(Math.PI/2),chrome);s.scale.y=1.4;s.position.y=.005;g.add(s);const h=new T.Mesh(new T.BoxGeometry(.15,.005,.011),chrome);h.position.set(.088,.007,0);g.add(h)}
 else if(kind==='gun'){cyl(.0125,.05,chrome,0,.025,0);cyl(.032,.13,grip,0,.115,0);const h=new T.Mesh(new T.BoxGeometry(.10,.034,.036),blue);h.position.set(.068,.13,0);g.add(h);const c=new T.Mesh(new T.BoxGeometry(.045,.075,.07),grip);c.position.set(.135,.13,0);g.add(c)}
 else if(kind!=='hand'){const l=kind==='torque'?.36:kind==='bar'?.5:.2;cyl(.0125,.04,chrome,0,.02,0);cyl(.018,.018,chrome,0,.048,0);cyl(.0068,l,chrome,l/2,.05,0,'x');cyl(.0125,l*.36,kind==='torque'?blue:grip,l*.86,.05,0,'x')}
 return g
}
