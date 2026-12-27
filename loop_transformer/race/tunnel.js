// The wind tunnel of the garage. The numbers come from the balance, which is the engine that drives the races. The smoke and the pressure
// colours come from a coarse flow around the shape that is drawn here: this file cuts it into cells and the server works out the air.
import * as T from './assets/three.js'
const V=(x=0,y=0,z=0)=>new T.Vector3(x,y,z),clamp=(x,a,b)=>Math.max(a,Math.min(b,x))
export const CELL=.06,SIZE=[88,46,168],AHEAD=3.9          // cells in m and their number along x, y, z; the air enters AHEAD m before the middle of the car
const [X,Y,Z]=SIZE,ORIGIN=V(-X*CELL/2,0,AHEAD-Z*CELL),DRAWN=[.0574,.0567]    // ride height at which the car is drawn, front and rear
const CROSSING=2.6                                          // seconds that the drawn smoke takes along the car
const TURNS=/^(rim|tyre|disc|bell|hub)\./,STAYS=/^(caliper|pad_inner|pad_outer|upright|bearing|wheel_sensor)\./
const cellAt=(x,y,z)=>(y*X+x)*Z+z
const zip=async b=>new Uint8Array(await new Response(new Blob([b]).stream().pipeThrough(new CompressionStream('gzip'))).arrayBuffer())
const unzip=async b=>new Uint8Array(await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer())
const toText=b=>{let s='';for(let i=0;i<b.length;i+=8192)s+=String.fromCharCode(...b.subarray(i,i+8192));return btoa(s)},fromText=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0))

/* ---------- the shape in cells ---------- */
// shapes: [geometry, matrix] in the world; wheels: {c, r, w}. Returns 0 for air, 1 for the body, 2 to 5 for the wheels.
export function cells(shapes,wheels){
 const g=new Uint8Array(X*Y*Z),a=V(),b=V(),c=V(),put=(x,y,z)=>{
  const i=Math.floor((x-ORIGIN.x)/CELL),k=Math.floor((z-ORIGIN.z)/CELL);let j=Math.floor(y/CELL)
  if(j<1)j=1                                               // the gap under the floor stays open: it is about one cell high
  if(i>=0&&i<X&&k>=0&&k<Z&&j<Y)g[cellAt(i,j,k)]=1}
 for(const [geo,m] of shapes){
  const P=geo.attributes.position,I=geo.index,n=I?I.count:P.count,at=new Float32Array(P.count*3)
  for(let i=0;i<P.count;i++){a.fromBufferAttribute(P,i).applyMatrix4(m).toArray(at,i*3)}
  for(let i=0;i<n;i+=3){
   const p=3*(I?I.getX(i):i),q=3*(I?I.getX(i+1):i+1),r=3*(I?I.getX(i+2):i+2);a.fromArray(at,p);b.fromArray(at,q);c.fromArray(at,r)
   const l=Math.max(a.distanceToSquared(b),b.distanceToSquared(c),c.distanceToSquared(a)),s=Math.min(200,Math.ceil(Math.sqrt(l)/(CELL*.45)))
   if(s<2){put((a.x+b.x+c.x)/3,(a.y+b.y+c.y)/3,(a.z+b.z+c.z)/3);continue}
   for(let u=0;u<=s;u++)for(let v=0;v<=s-u;v++){const f=u/s,h=v/s,e=1-f-h;put(a.x*e+b.x*f+c.x*h,a.y*e+b.y*f+c.y*h,a.z*e+b.z*f+c.z*h)}
  }
 }
 // What the air cannot reach from outside belongs to the body.
 const seen=new Uint8Array(g.length),todo=new Int32Array(g.length);let head=0,tail=0;const go=i=>{if(!seen[i]&&!g[i]){seen[i]=1;todo[tail++]=i}}
 for(let y=0;y<Y;y++)for(let x=0;x<X;x++){go(cellAt(x,y,0));go(cellAt(x,y,Z-1))}
 while(head<tail){const i=todo[head++],z=i%Z,x=(i/Z|0)%X,y=i/(X*Z)|0;if(z)go(i-1);if(z<Z-1)go(i+1);if(x)go(i-Z);if(x<X-1)go(i+Z);if(y)go(i-X*Z);if(y<Y-1)go(i+X*Z)}
 for(let i=0;i<g.length;i++)if(!seen[i])g[i]=1
 wheels.forEach((w,n)=>{for(let y=0;y<Y&&y*CELL<2*w.r;y++)for(let x=0;x<X;x++)for(let z=0;z<Z;z++){
  const dx=ORIGIN.x+(x+.5)*CELL-w.c.x,dy=(y+.5)*CELL-w.c.y,dz=ORIGIN.z+(z+.5)*CELL-w.c.z;if(Math.abs(dx)<w.w/2&&dy*dy+dz*dz<w.r*w.r)g[cellAt(x,y,z)]=n+2}})
 return g
}

/* ---------- the air ---------- */
class Air{
 constructor(data,scales){this.n=X*Y*Z;this.d=new Int8Array(data.buffer,data.byteOffset,data.length);this.scales=scales}
 // Velocity over the speed of the wind and its swing at a place, between the middles of eight cells. False outside.
 at(p,out){
  const x=(p.x-ORIGIN.x)/CELL-.5,y=Math.max(0,p.y/CELL-.5),z=(p.z-ORIGIN.z)/CELL-.5,i=Math.floor(x),j=Math.floor(y),k=Math.floor(z)
  if(i<0||k<0||i>=X-1||j>=Y-1||k>=Z-1)return false
  const fx=x-i,fy=y-j,fz=z-k,n=this.n,d=this.d;let u=0,v=0,w=0,s=0
  for(let c=0;c<8;c++){const f=(c&1?fx:1-fx)*(c&2?fy:1-fy)*(c&4?fz:1-fz),m=cellAt(i+(c&1),j+(c>>1&1),k+(c>>2));u+=f*d[m];v+=f*d[n+m];w+=f*d[2*n+m];s+=f*d[4*n+m]}
  out.v.set(u,v,w).divideScalar(this.scales[0]);out.s=s/this.scales[2];return true}
 // Follow the air from a place, with it (1) or against it (-1): places, time and how far the smoke has spread.
 follow(from,way,reach=460){
  const p=from.clone(),h={v:V(),s:0},m=V(),l=[];let t=0,wide=0
  for(let i=0;i<reach;i++){
   if(!this.at(p,h))break;let q=h.v.length();if(q<.03)break
   const ds=CELL*.55,dt=ds/q;l.push([p.x,p.y,p.z,t,wide])
   m.copy(p).addScaledVector(h.v,way*dt/2);if(!this.at(m,h))break;q=Math.max(.03,h.v.length());p.addScaledVector(h.v,way*ds/q);t+=way*ds/q;wide=Math.min(.13,wide+Math.min(h.s,.6)*ds/q*.3);if(wide>=.13&&t>3.4)break;if(p.y<.012)p.y=.012
  }return l}
}
const line=(n,a,b)=>Array.from({length:n},(_,i)=>n<2?(a+b)/2:a+(b-a)*i/(n-1))
// Where the smoke is let in. Lines that start at the car are followed both ways.
export const RAKES={car:()=>line(10,-1.02,1.02).flatMap(x=>line(9,.09,1.34).map(y=>V(x,y,AHEAD-.7))),middle:()=>line(26,.05,1.5).map(y=>V(.02,y,AHEAD-.7)),floor:()=>line(24,-.92,.92).map(x=>V(x,.035,.2)),wing:()=>line(12,-.86,.86).flatMap(x=>[.98,1.1,1.22].map(y=>V(x,y,-1.55)))}

/* ---------- the drawing ---------- */
function hall(){
 const g=new T.Group(),std=(color,metalness,roughness,o={})=>new T.MeshStandardMaterial({color,metalness,roughness,...o}),add=(geo,m,x=0,y=0,z=0)=>{const e=new T.Mesh(geo,m);e.position.set(x,y,z);e.receiveShadow=true;g.add(e);return e},B=(w,h,d)=>new T.BoxGeometry(w,h,d)
 const paint=(w,h,f)=>{const c=document.createElement('canvas');c.width=w;c.height=h;f(c.getContext('2d'));const t=new T.CanvasTexture(c);t.colorSpace=T.SRGBColorSpace;t.wrapS=t.wrapT=T.RepeatWrapping;t.anisotropy=8;return t}
 const wall=std('#6d777f',0,.8),dark=std('#39424a',0,.8),pale=std('#8b949c',.25,.5),lamp=new T.MeshBasicMaterial({color:new T.Color(3.2,3.3,3.4)})
 add(new T.PlaneGeometry(14.4,18).rotateX(-Math.PI/2),std('#2a2f34',.15,.5),0,-.004,0)
 const rubber=paint(256,256,c=>{c.fillStyle='#17191b';c.fillRect(0,0,256,256);for(let i=0;i<700;i++){c.fillStyle=`rgba(255,255,255,${Math.random()*.05})`;c.fillRect(Math.random()*256,Math.random()*256,1+Math.random()*2,4+Math.random()*26)}c.fillStyle='#3b4147';c.fillRect(0,0,256,5);c.fillRect(6,0,5,256);c.fillRect(245,0,5,256)})
 rubber.repeat.set(1,4);const belt=add(new T.PlaneGeometry(2.7,9.2).rotateX(-Math.PI/2),std('#fff',.05,.62,{map:rubber}),0,.0005,0)
 for(const s of [-1,1]){add(B(.1,.012,9.3),pale,s*1.42,.004,0);const drum=add(new T.CylinderGeometry(.05,.05,2.72,20).rotateZ(Math.PI/2),pale,0,-.035,s*4.63);drum.castShadow=false}
 for(const [w,x,z,r] of [[14.4,0,-9,0],[14.4,0,9,Math.PI],[18,-7.2,0,Math.PI/2],[18,7.2,0,-Math.PI/2]]){const m=add(new T.PlaneGeometry(w,4.8),wall,x,2.4,z);m.rotation.y=r;const k=add(new T.PlaneGeometry(w,.9),dark,x*.999,.45,z*.999);k.rotation.y=r}
 for(const m of [wall,dark]){m.emissive.set('#5b6a78');m.emissiveIntensity=m===wall?.16:.08};add(new T.PlaneGeometry(14.4,18).rotateX(Math.PI/2),std('#30363c',0,.95),0,4.8,0);for(const x of [-3.6,3.6])for(const z of [-4,0,4])add(B(.5,.05,3.2),lamp,x,4.74,z)
 // The nozzle with its honeycomb blows, the collector behind the car takes the air away.
 const comb=paint(128,128,c=>{c.fillStyle='#07090b';c.fillRect(0,0,128,128);c.strokeStyle='#59636c';c.lineWidth=5;c.strokeRect(0,0,64,64);c.strokeRect(64,0,64,64);c.strokeRect(-32,64,64,64);c.strokeRect(32,64,64,64);c.strokeRect(96,64,64,64)});comb.repeat.set(26,14)
 for(const [z,s,m] of [[7.2,-1,new T.MeshStandardMaterial({map:comb,roughness:.8})],[-8.2,1,new T.MeshStandardMaterial({map:comb,color:'#8d979f',roughness:.8})]]){const w=6.4,h=3.3;add(new T.PlaneGeometry(w,h),m,0,h/2+.02,z).rotation.y=s<0?Math.PI:0
  for(const q of [-1,1]){const e=add(B(.5,h+.5,1.1),pale,q*(w/2+.2),h/2+.1,z+s*.3);e.rotation.y=-q*s*.2;e.castShadow=true}const top=add(B(w+.9,.5,1.1),pale,0,h+.25,z+s*.3);top.castShadow=true}
 g.visible=false;return {g,rubber}
}
const smokeStuff=()=>new T.ShaderMaterial({transparent:true,depthWrite:false,side:T.DoubleSide,uniforms:{clock:{value:0},wide:{value:1}},
 vertexShader:`attribute vec3 along;attribute vec4 info;varying vec4 i;varying float s;uniform float clock,wide;
 void main(){i=info;s=info.w;float seed=fract(info.z);float loose=info.y;vec3 q=position+loose*.55*vec3(sin(info.x*9.+seed*40.-clock*2.6),.7*sin(info.x*11.+seed*70.-clock*3.1),.3*sin(info.x*7.+seed*20.-clock*2.));q.y=max(q.y,.01);
 vec4 p=modelViewMatrix*vec4(q,1.);vec3 d=mat3(modelViewMatrix)*along;vec3 n=normalize(cross(d,p.xyz)+vec3(1e-5));float w=.0085*wide+loose*.6;p.xyz+=n*s*w;gl_Position=projectionMatrix*p;}`,
 fragmentShader:`varying vec4 i;varying float s;uniform float clock,wide;
 void main(){float seed=fract(i.z),line=floor(i.z);float x=(i.x-clock*${(4.6/CROSSING).toFixed(3)})*1.7+seed*9.;float puff=.62+.24*sin(x*6.283)+.14*sin(x*17.1+seed*30.);float w=.0085*wide+i.y*.6;float thin=.0085*wide/w;
 float a=(1.-s*s)*puff*(.75*thin+.012)*line/100.;gl_FragColor=vec4(vec3(.87,.92,.96),a);\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\n}`})
// Pressure on the skin: grey where it is as far away, red where the air pushes, blue where it pulls.
export const PULL='#2f6fe4',STILL='#c9cdd1',PUSH='#d8452e',FULL=[-1.5,1]
function skin(texture){
 const m=new T.MeshStandardMaterial({roughness:.62,metalness:.05,side:T.DoubleSide});const c=x=>{const k=new T.Color(x);return `vec3(${k.r.toFixed(4)},${k.g.toFixed(4)},${k.b.toFixed(4)})`}
 m.onBeforeCompile=s=>{s.uniforms.air={value:texture};
  s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nvarying vec3 here;').replace('#include <project_vertex>','#include <project_vertex>\nvec4 h_=vec4(transformed,1.);vec3 n_=objectNormal;\n#ifdef USE_BATCHING\nh_=batchingMatrix*h_;n_=mat3(batchingMatrix)*n_;\n#endif\nhere=(modelMatrix*h_).xyz+normalize(mat3(modelMatrix)*n_)*'+(CELL*.8).toFixed(4)+';')
  s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\nprecision highp sampler3D;uniform sampler3D air;varying vec3 here;').replace('#include <color_fragment>',`#include <color_fragment>
  {vec3 q=(here-vec3(${ORIGIN.x.toFixed(3)},0.,${ORIGIN.z.toFixed(3)}))/${CELL.toFixed(3)}/vec3(${X}.,${Y}.,${Z}.);float cp=texture(air,q.zxy).r*4.-3.;
   diffuseColor.rgb=mix(${c(STILL)},cp>0.?${c(PUSH)}:${c(PULL)},clamp(cp>0.?cp/${FULL[1].toFixed(2)}:cp/(${FULL[0].toFixed(2)}),0.,1.));}`)}
 return m
}

export function createTunnel({scene,car,parts,shell,batches,kit,axle,post,el,button,num,note,paint,room,state}){
 const {g:walls,rubber}=hall();scene.add(walls);const furniture=scene.children.filter(o=>o!==car&&o!==walls&&!o.isLight&&(o.isMesh||o.isGroup))
 const smoke=new T.Mesh(new T.BufferGeometry(),smokeStuff());smoke.frustumCulled=false;smoke.visible=false;smoke.renderOrder=5;scene.add(smoke)
 const want={speed:250,yaw:0,height:null},pic={rake:'car',skin:false},calm=matchMedia('(prefers-reduced-motion:reduce)').matches
 let on=false,last=null,before=null,air=null,shape='',busy='',clock=0,pace=0,texture=null,coat=null,turn=0,fresh=true,sample=null,round=0
 try{last=JSON.parse(localStorage.getItem('tunnelRun'))||null}catch{}
 const wheels=kit.wheels.map(w=>({c:V(w.c.x,w.c.y-kit.low,w.c.z-axle),r:.343,w:.27}))
 // The body on its springs: what is sprung moves, the wheels stay on the belt.
 const sink=new T.Matrix4(),blown=new Set(),goal=[0,0],now=[0,0],m4=new T.Matrix4(),spin=new T.Matrix4(),mid=V();let sunk=false
 const settle=()=>{const [f,r]=now,zf=wheels[0].c.z,zr=wheels[2].c.z,p=Math.atan2(r-f,zf-zr);sunk=on&&(f!==0||r!==0);sink.makeRotationX(p).setPosition(0,f+Math.sin(p)*zf,0)}
 function place(p,m){
  if(!on)return m
  const id=p.id||'';if(TURNS.test(id)){const w=wheels[['fl','fr','rl','rr'].indexOf(id.split('.')[1])];if(w&&turn)m.premultiply(spin.makeTranslation(-w.c.x,-w.c.y,-w.c.z)).premultiply(spin.makeRotationX(turn)).premultiply(spin.makeTranslation(w.c.x,w.c.y,w.c.z))}
  else if(sunk&&!STAYS.test(id))m.premultiply(sink)
  return m}
 const turning=[...parts.values()].filter(p=>TURNS.test(p.id))

 /* ---------- a run ---------- */
 const said=x=>x.lost?.length?'Came off: '+x.lost.map(l=>l.name.toLowerCase()+(l.kmh?' at '+l.kmh+' km/h':' at once')).join(', '):''
 async function run(){
  if(busy)return;busy='Blowing';paint();const mine=++round
  try{
   const r=(await post({op:'tunnel',...want,sweep:'all'})).tunnel;before=last;last=r;fresh=true;try{localStorage.setItem('tunnelRun',JSON.stringify(r))}catch{}
   if(mine!==round||!on)return
   blown.clear();for(const l of r.lost)for(const id of l.parts)blown.add(id)
   for(let n=-1;n<blown.size;){n=blown.size;for(const p of parts.values())if(p.on&&p.def.needs?.some(id=>blown.has(id)))blown.add(p.id)}      // and what is fixed to it
   goal[0]=r.ride[0]/1e3-DRAWN[0];goal[1]=r.ride[1]/1e3-DRAWN[1];pace=want.speed/250;state.moved();if(r.lost.length)note(said(r),'bad')
   busy='Working out the smoke, about 10 seconds';paint();await flow(mine)
  }catch(e){note(e.message,'bad')}finally{if(mine===round)busy='';paint()}
 }
 function outline(){
  // The shape as it stands on the belt now, without what the wind took.
  const was=[...now],old=turn;now[0]=goal[0];now[1]=goal[1];turn=0;settle();const list=[]
  for(const p of [shell,...parts.values()])if((p===shell||p.on)&&!blown.has(p.id)&&!/^(tyre|rim)\./.test(p.id||''))for(const g of p.mesh)list.push([g,place(p,new T.Matrix4().compose(p.at,p.q,V(1,1,1)))])
  now[0]=was[0];now[1]=was[1];turn=old;settle();return cells(list,wheels.filter((_,i)=>parts.get('tyre.'+['fl','fr','rl','rr'][i])?.on))
 }
 async function flow(mine){
  if(typeof CompressionStream==='undefined')throw Error('This browser is too old to draw the smoke')
  const solid=toText(await zip(outline())),key=want.yaw+solid;if(key===shape&&air)return
  const standing=wheels.filter((_,i)=>parts.get('tyre.'+['fl','fr','rl','rr'][i])?.on)
  const r=(await post({op:'flow',size:SIZE,cell:CELL,yaw:want.yaw,solid,wheels:standing.map(w=>[(w.c.x-ORIGIN.x)/CELL,w.c.y/CELL,(w.c.z-ORIGIN.z)/CELL,w.r/CELL].map(x=>+x.toFixed(3)))})).flow
  if(mine!==round)return
  shape=key;air=new Air(await unzip(fromText(r.data)),r.scales);sample={cda:r.cda,cla:r.cla}
  const b=new Uint8Array(X*Y*Z),d=air.d,n=air.n;for(let i=0;i<n;i++)b[i]=clamp((d[3*n+i]/r.scales[1]+3)/4*255,0,255)
  texture?.dispose();texture=new T.Data3DTexture(b,Z,X,Y);texture.format=T.RedFormat;texture.minFilter=texture.magFilter=T.LinearFilter;texture.unpackAlignment=1;texture.needsUpdate=true;coat?.dispose();coat=skin(texture)
  lines();dress()
 }
 function lines(){
  state.glass(on&&pic.rake==='floor'&&!pic.skin);smoke.visible=on&&!!air&&pic.rake!=='off';if(!smoke.visible)return state.moved()
  const pos=[],dir=[],info=[],index=[];let k=0
  for(const s of RAKES[pic.rake]()){
   const down=air.follow(s,1),up=pic.rake==='floor'||pic.rake==='wing'?air.follow(s,-1).reverse():[],l=[...up.slice(0,-1).map(x=>[...x.slice(0,4),0]),...down],seed=(Math.sin(++k*78.233)*43758.5453%1+1)%1*.98+.01;if(l.length<12)continue
   const first=pos.length/3;l.forEach((p,i)=>{const a=l[Math.max(0,i-1)],b=l[Math.min(l.length-1,i+1)],fade=Math.min(1,i/14,(l.length-1-i)/14);for(const side of [-1,1]){pos.push(p[0],p[1],p[2]);dir.push(b[0]-a[0],b[1]-a[1],b[2]-a[2]);info.push(p[3],p[4],Math.round(fade*100)+seed,side)}if(i){const q=first+2*i;index.push(q-2,q-1,q,q-1,q+1,q)}})
  }
  smoke.geometry.dispose();const g=smoke.geometry=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(pos,3));g.setAttribute('along',new T.Float32BufferAttribute(dir,3));g.setAttribute('info',new T.Float32BufferAttribute(info,4));g.setIndex(index)
  smoke.material.uniforms.wide.value=pic.rake==='car'?1:.8;state.moved()
 }
 // The pressure colours take the place of the paint.
 function dress(){const show=on&&pic.skin&&coat;for(const b of batches.values()){const m=show?coat:b.material;if(b.mesh.material!==m)b.mesh.material=m}state.moved()}

 /* ---------- the panel ---------- */
 const N=x=>num(x,0),signed=(x,d=0)=>{const v=+x.toFixed(d);return v===0?'0':(v>0?'+':'-')+num(Math.abs(v),d)}
 const slide=(name,key,min,max,step,text,o={})=>{const value=el('b',{text:text(want[key]??o.none)});return el('label',{class:'g-knob g-wind'},el('span',{class:'g-item'},el('span',{text:name}),value),el('input',{type:'range',min,max,step,value:want[key]??o.none,disabled:!!o.off,'aria-label':name,oninput:e=>{want[key]=+e.target.value;value.textContent=text(want[key])}}))}
 const conditions=r=>`${N(r.speed_kmh)} km/h${r.yaw_deg?', yaw '+num(r.yaw_deg,1)+'°':''}${r.height_mm!=null?', on blocks at '+N(r.height_mm)+' mm':''}`
 function facts(r,old){
  const rows=[['Drag (N)','drag',0],['Downforce (N)','downforce',0],['Front (N)','front',0],['Rear (N)','rear',0],['Share in front (%)','balance',1,100],['Side force (N)','side',0],['Yaw moment (N·m)','yaw_moment',0],['Drag area, Cd·A (m²)','cda',3],['Downforce area, Cl·A (m²)','cla',3],['Downforce / drag','ratio',2],['Ride height, front (mm)',x=>x.ride[0],1],['Ride height, rear (mm)',x=>x.ride[1],1]]
  const read=(x,k,m=1)=>{const v=typeof k==='function'?k(x):x[k];return v==null?null:v*m}
  return el('div',{class:'g-table g-runs'},el('table',{},el('thead',{},el('tr',{},el('th',{}),...['Now',...(old?['Before','Change']:[])].map(h=>el('th',{scope:'col',text:h})))),el('tbody',{},...rows.map(([n,k,d,m])=>{const a=read(r,k,m),b=old?read(old,k,m):null;return el('tr',{},el('th',{scope:'row',text:n}),el('td',{text:a==null?'–':num(a,d)}),...(old?[el('td',{class:'g-soft',text:b==null?'–':num(b,d)}),el('td',{text:a==null||b==null?'–':signed(a-b,d)})]:[]))}))))}
 function shares(r,old){
  const was=new Map((old?.parts||[]).map(p=>[p.name,p])),names=[...new Set([...r.parts.map(p=>p.name),...was.keys()])],by=new Map(r.parts.map(p=>[p.name,p]))
  const cell=(p,q,k)=>{const a=p?p[k]:null,b=q?q[k]:null,d=a!=null&&b!=null?a-b:0;return el('td',{},a==null?'gone':N(a),old&&Math.abs(d)>=1?el('small',{text:signed(d)}):null)}
  return el('div',{class:'g-table'},el('table',{},el('thead',{},el('tr',{},el('th',{}),...['Front','Rear','Drag'].map(h=>el('th',{scope:'col',text:h})))),el('tbody',{},...names.map(n=>el('tr',{},el('th',{scope:'row',text:n}),...['front','rear','drag'].map(k=>cell(by.get(n),was.get(n),k)))))))}
 const FRONT='#3987e5',REAR='#d95926',THIRD='#98a4ae',S=(tag,o={},...kids)=>{const e=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const k in o)e.setAttribute(k,o[k]);e.append(...kids);return e}
 function chart(title,unit,r,old,name,third){
  const l=r.sweeps?.[name];if(!l?.length)return null
  const series=[['Front','front',FRONT],['Rear','rear',REAR],...(third?[third]:[])],W=320,H=132,L=40,R=12,T_=8,B=20,p=old?.sweeps?.[name],same=p&&(name==='speed'||old.speed_kmh===r.speed_kmh)&&(name==='yaw'||old.yaw_deg===r.yaw_deg)?p:null
  const all=[l,same||[]].flatMap(x=>x.flatMap(q=>series.map(s=>s[3]?Math.abs(q[s[1]]):q[s[1]]))),top=Math.max(100,...all),low=Math.min(0,...all),step=[50,100,200,500,1000,2000,5000].find(s=>(top-low)/s<=4)||1e4,max=Math.ceil(top/step)*step,min=Math.floor(low/step)*step
  const x=v=>L+(v-l[0].at)/(l.at(-1).at-l[0].at)*(W-L-R),y=v=>H-B-(v-min)/(max-min)*(H-T_-B),path=(d,s)=>d.map((q,i)=>(i?'L':'M')+x(q.at).toFixed(1)+' '+y(s[3]?Math.abs(q[s[1]]):q[s[1]]).toFixed(1)).join('')
  const svg=S('svg',{viewBox:`0 0 ${W} ${H}`,role:'img','aria-label':title}),grid=[];for(let v=min;v<=max+1;v+=step)grid.push(v)
  for(const v of grid){svg.append(S('line',{x1:L,x2:W-R,y1:y(v),y2:y(v),class:v?'grid':'zero'}),Object.assign(S('text',{x:L-6,y:y(v)+3.5,'text-anchor':'end'}),{textContent:N(v)}))}
  for(const q of l)if(l.indexOf(q)%2===0)svg.append(Object.assign(S('text',{x:x(q.at),y:H-5,'text-anchor':'middle'}),{textContent:q.at}))
  if(same)for(const s of series)svg.append(S('path',{d:path(same,s),stroke:s[2],class:'old'}))
  for(const s of series)svg.append(S('path',{d:path(l,s),stroke:s[2],class:'new'}))
  const rule=S('line',{y1:T_,y2:H-B,class:'rule',visibility:'hidden'}),dots=series.map(s=>S('circle',{r:4,fill:s[2],visibility:'hidden'})),text=el('p',{class:'g-soft g-read','aria-live':'off'});svg.append(rule,...dots)
  const rest=()=>{text.textContent='Force in N over '+unit;rule.setAttribute('visibility','hidden');for(const d of dots)d.setAttribute('visibility','hidden')},at=e=>{const b=svg.getBoundingClientRect(),u=(e.clientX-b.left)/b.width*W,q=l.reduce((a,c)=>Math.abs(x(c.at)-u)<Math.abs(x(a.at)-u)?c:a);rule.setAttribute('x1',x(q.at));rule.setAttribute('x2',x(q.at));rule.setAttribute('visibility','visible');series.forEach((s,i)=>{const v=s[3]?Math.abs(q[s[1]]):q[s[1]];dots[i].setAttribute('cx',x(q.at));dots[i].setAttribute('cy',y(v));dots[i].setAttribute('visibility','visible')});text.textContent=`${q.at} ${unit.split(' ')[0]}: `+series.map(s=>s[0].toLowerCase()+' '+N(s[3]?Math.abs(q[s[1]]):q[s[1]])).join(', ')+' N'}
  svg.addEventListener('pointermove',at);svg.addEventListener('pointerdown',at);svg.addEventListener('pointerleave',rest);rest()
  return el('figure',{class:'g-chart'},el('figcaption',{},el('b',{text:title}),el('span',{},...series.map(s=>{const k=el('i',{});k.style.background=s[2];return el('span',{},k,s[0])}))),svg,text)
 }
 const table=(r,name,head)=>el('div',{class:'g-table'},el('table',{},el('thead',{},el('tr',{},...[head,'Front','Rear','Drag','Side'].map(h=>el('th',{scope:'col',text:h})))),el('tbody',{},...r.sweeps[name].map(q=>el('tr',{},el('th',{scope:'row',text:q.at}),...['front','rear','drag','side'].map(k=>el('td',{text:N(q[k])})))))))
 function panel(){
  const out=[el('div',{class:'g-head'},el('h3',{text:'Wind tunnel'}),el('p',{class:'g-soft',text:'The car stands on a moving belt and sinks on its springs, as on the road. Loose panels can fly off, but this is a copy: your car stays as it is.'}))]
  out.push(slide('Speed','speed',50,350,10,x=>N(x)+' km/h'),slide('Yaw','yaw',-15,15,1,x=>x?`${Math.abs(x)}° from the ${x>0?'left':'right'}`:'0°'),
   el('div',{class:'g-row',role:'group','aria-label':'Ride height'},button('On its springs',()=>{want.height=null;paint()},{'aria-pressed':String(want.height==null)}),button('On blocks',()=>{want.height??=Math.round(last?.standing?.[0]||57);paint()},{'aria-pressed':String(want.height!=null)})),
   want.height!=null?slide('Ride height in front','height',20,100,1,x=>N(x)+' mm'):null,
   button(busy||'Start the wind',run,{class:'g-main',disabled:!!busy}))
  const r=last;if(!r){out.push(el('p',{class:'g-soft',text:'The first run takes a few seconds. The numbers come first, then the smoke.'}));return out}
  if(!fresh)out.push(el('p',{class:'g-block',text:'The car has changed since this run. Start the wind to see what it did.'}))
  out.push(el('h4',{text:conditions(r)}));if(said(r))out.push(el('p',{class:'g-block',text:said(r)}))
  if(r.touches)out.push(el('p',{class:'g-block',text:'The floor touches the belt. Raise the car or fit stiffer springs.'}))
  if(r.loosened?.length)out.push(el('p',{class:'g-block',text:'Screws that worked loose: '+r.loosened.slice(0,4).map(x=>state.screw(x.id)+' ('+N(100*x.clamp_left)+' % of its clamp left)').join(', ')+(r.loosened.length>4?' and '+(r.loosened.length-4)+' more':'')}))
  out.push(facts(r,before));if(before&&conditions(before)!==conditions(r))out.push(el('p',{class:'g-soft',text:'Before: '+conditions(before)}))
  out.push(el('h4',{text:'What each part does (N)'}),el('p',{class:'g-soft',text:'Downforce over the front and rear axle, and drag. Below zero is lift.'+(before?' Small numbers: change against the run before.':'')}),shares(r,before))
  out.push(chart('Speed','km/h',r,before,'speed',['Drag','drag',THIRD]),chart('Yaw','degrees of yaw',r,before,'yaw',['Side force','side',THIRD,true]),chart('Ride height, on blocks','mm at the front axle',r,before,'height'))
  if(before)out.push(el('p',{class:'g-soft',text:'Broken lines: the run before.'}))
  if(r.sweeps?.speed)out.push(el('details',{class:'g-more'},el('summary',{text:'The curves as tables (N)'}),table(r,'speed','km/h'),table(r,'yaw','Yaw °'),table(r,'height','mm')))
  out.push(el('details',{class:'g-more'},el('summary',{text:'About the numbers and the smoke'}),el('p',{class:'g-soft',text:'The numbers come from the same physics that drives the race, over a flat belt. On the road the drag is the same, and slopes shift downforce between the axles. The smoke and the pressure colours come from a separate, coarse calculation of the air around the car as you see it, with cells of 6 cm and thicker air than the real one. They show where the air goes, not how strong the forces are.'+(sample?` For comparison: the coarse air alone gives a drag area of ${num(sample.cda,2)} m², the balance ${num(r.cda,2)} m²${sample.cla<0&&r.cla>0?', and it lifts the car where the balance presses it down':''}. Trust the balance.`:'')}),el('p',{class:'g-soft',text:'The smoke is drawn slower than the air moves.'})))
  return out.filter(Boolean)
 }
 // Below the picture: smoke, colours and where to look from.
 function tools(eye){
  const pick=(id,t)=>button(t,()=>{pic.rake=id;lines();paint()},{'aria-pressed':String(pic.rake===id)})
  const bar=el('span',{class:'g-scale-cp',hidden:!pic.skin||!coat},el('span',{text:'Suction'}),el('i',{}),el('span',{text:'Pressure'}));bar.querySelector('i').style.background=`linear-gradient(90deg,${PULL},${STILL} 60%,${PUSH})`
  return [el('span',{class:'g-smoke',role:'group','aria-label':'Smoke'},el('span',{text:'Smoke'}),pick('car','Whole car'),pick('middle','Middle'),pick('wing','Wing'),pick('floor','Under the car'),pick('off','Off')),
   button('Pressure colours',()=>{pic.skin=!pic.skin;state.glass(on&&pic.rake==='floor'&&!pic.skin);dress();paint()},{'aria-pressed':String(pic.skin)}),bar,
   el('span',{class:'g-smoke',role:'group','aria-label':'View'},...[['Side',1.5,.12],['Front',.42,.2],['Rear',2.6,.3],['Above',1.25,.72]].map(([t,yaw,pitch])=>button(t,()=>eye(yaw,pitch))))]
 }
 function enter(x){
  if(on===x)return;on=x;walls.visible=x;for(const o of furniture)o.visible=x?false:o!==room.stand;round++;busy='';pace=x&&air?want.speed/250:0;if(!x){now[0]=now[1]=goal[0]=goal[1]=0;blown.clear();turn=0}
  else if(last&&air){goal[0]=last.ride[0]/1e3-DRAWN[0];goal[1]=last.ride[1]/1e3-DRAWN[1]}
  settle();state.glass(x&&pic.rake==='floor'&&!pic.skin);smoke.visible=x&&!!air&&pic.rake!=='off';dress()
 }
 // Returns true while the picture moves.
 function frame(dt){
  if(!on)return false;let all=false
  for(let i=0;i<2;i++){const d=goal[i]-now[i];if(Math.abs(d)>1e-5){now[i]=Math.abs(d)<2e-4?goal[i]:now[i]+d*Math.min(1,dt*2.5);all=true}}
  if(all)settle()
  if(pace&&!calm){clock+=dt;smoke.material.uniforms.clock.value=clock;rubber.offset.y=(rubber.offset.y+dt*pace*1.1)%1;turn=(turn+dt*pace*9)%(Math.PI*2);state.place(all?null:turning);return true}
  if(all)state.place(null);return all
 }
 return {enter,frame,panel,tools,run,place,get still(){return !on||!sunk&&!turn},blown,want,pic,lines,dress,outline,get on(){return on},get last(){return last},get before(){return before},get air(){return air},get busy(){return busy},get coarse(){return sample},stale(){if(fresh&&last){fresh=false;return on}}}
}
