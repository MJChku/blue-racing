// Help for the eyes of a person at the wheel: the racing line with the places to brake, and the best lap as a pale car. The race knows neither.
import * as T from './assets/three.js'
const N=70,STEP=4,AHEAD=6,clamp=(x,a,b)=>Math.max(a,Math.min(b,x))
export function createHints(view){
 const pos=new Float32Array(N*6),col=new Float32Array(N*8),index=[];for(let i=0;i<N-1;i++)index.push(2*i,2*i+2,2*i+1,2*i+1,2*i+2,2*i+3)
 const g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(pos,3));g.setAttribute('color',new T.BufferAttribute(col,4));g.setIndex(index)
 const ribbon=new T.Mesh(g,new T.MeshBasicMaterial({vertexColors:true,transparent:true,depthWrite:false,toneMapped:false,side:T.DoubleSide,polygonOffset:true,polygonOffsetFactor:-6,polygonOffsetUnits:-6}));ribbon.frustumCulled=false;ribbon.renderOrder=2;ribbon.visible=false;view.scene.add(ribbon)
 let line=null,limit=null,best=null,car=null,loading=false;const q={},out={}
 const at=(l,s)=>{const n=l.length,p=((s/STEP)%n+n)%n,i=Math.floor(p),t=p-i;return l[i]*(1-t)+l[(i+1)%n]*t}
 function road(me){
  const v=Math.max(0,me.go??me.v),l=view.track.length;let need=0
  for(let i=0;i<N;i++){
   const d=AHEAD+i*STEP,s=me.s+d,y=at(line,s),w=.16
   for(const k of [0,1]){view.track.at(s,y+(k?w:-w),q);const j=(2*i+k)*3;pos[j]=q.x;pos[j+1]=q.y+.035;pos[j+2]=q.z}
   // The braking that the slowest place up to here asks for, from the speed of now.
   const goal=at(limit,s);if(v>goal)need=Math.max(need,(v*v-goal*goal)/(2*Math.max(8,d)))
   const hot=clamp((need-2.2)/3.5,0,1),fade=Math.min(1,i/3)*(1-(i/(N-1))**2)*.62,c=[.16+.84*hot,.62*(1-hot)+.12*hot,1-.88*hot]
   for(const k of [0,1]){const j=(2*i+k)*4;col[j]=c[0];col[j+1]=c[1];col[j+2]=c[2];col[j+3]=fade}
  }
  g.attributes.position.needsUpdate=g.attributes.color.needsUpdate=true
 }
 async function build(){
  if(car||loading)return;loading=true
  try{
   const m=(await new T.GLTFLoader().loadAsync('assets/car-far.glb')).scene,skin=new T.MeshBasicMaterial({color:'#9cc4ff',transparent:true,opacity:.22,depthWrite:false,toneMapped:false})
   m.traverse(o=>{if(o.isMesh){o.material=skin;o.castShadow=o.receiveShadow=false}});car=new T.Group();car.add(m);car.visible=false;view.scene.add(car)
  }catch{}finally{loading=false}
 }
 // Where the best lap was at time t; and when it was at place s.
 function when(s){const p=best.path;let a=0,b=p.length-1;if(s<p[0][1]||s>p[b][1])return null;while(b-a>1){const m=(a+b)>>1;if(p[m][1]<=s)a=m;else b=m}const f=(s-p[a][1])/Math.max(.01,p[b][1]-p[a][1]);return p[a][0]+f*(p[b][0]-p[a][0])}
 function ghost(t){
  const p=best.path;let a=0,b=p.length-1;if(t<p[0][0]||t>p[b][0])return false;while(b-a>1){const m=(a+b)>>1;if(p[m][0]<=t)a=m;else b=m}
  const f=(t-p[a][0])/Math.max(.001,p[b][0]-p[a][0]),mix=k=>p[a][k]+f*(p[b][k]-p[a][k]),o=view.track.at(mix(1),mix(2),out);car.position.set(o.x,o.y,o.z)
  car.rotation.set(0,Math.PI/2-(Math.atan2(o.tz,o.tx)+mix(3)),0);return true
 }
 return {
  guide(d){line=d?.line||null;limit=d?.speed||null},best(d){best=d?.path?.length>50?d:null;if(best)build()},get ready(){return !!line},
  // me: the car as drawn; lap: seconds since it crossed the line, or null on the way to it. Returns how far it is behind the best lap, in seconds.
  frame(me,aids,lap,plain){
   ribbon.visible=!!(line&&aids.line&&plain);if(ribbon.visible)road(me)
   const timed=best&&lap!==null&&lap>=0;if(car)car.visible=!!(timed&&aids.ghost&&plain&&ghost(lap))&&Math.abs(when(((me.s%view.track.length)+view.track.length)%view.track.length)-lap)>.12
   if(!timed)return null
   const w=when(((me.s%view.track.length)+view.track.length)%view.track.length);return w===null?null:lap-w
  },
  hide(){ribbon.visible=false;if(car)car.visible=false}
 }
}
