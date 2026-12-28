// Circuit geometry shared by the 3D view: centre line, elevation and the terrain around it.
export const STEP=4
// The cross-section, as the physics has it: crown of the tarmac, drop to the verge, and the kerb as [metres past the edge, height].
// Earth fills the verge up to the tarmac and to the back of the kerb and falls away by SLOPE to the level ground.
export const CROWN=.035,VERGE=-.04,SLOPE=.12,KERB=[[-.05,.028],[.18,.060],[.62,.072],[.98,.045],[1.06,-.05]]
const mix=(a,b,t)=>a+(b-a)*t
export const smooth=(a,b,x)=>{const t=Math.min(1,Math.max(0,(x-a)/(b-a)));return t*t*(3-2*t)}
export const hash=(x,y=0)=>{const v=Math.sin(x*127.1+y*311.7)*43758.5453;return v-Math.floor(v)}
export function noise(x,y){
 const i=Math.floor(x),j=Math.floor(y),a=smooth(0,1,x-i),b=smooth(0,1,y-j)
 return mix(mix(hash(i,j),hash(i+1,j),a),mix(hash(i,j+1),hash(i+1,j+1),a),b)
}
export class Track{
 constructor(course,terrain){
  this.length=course.length;this.bend=course.curve;this.line=course.line;this.n=course.center.length
  const c=course.center,n=this.n
  this.x=Float64Array.from(c,p=>p[0]);this.z=Float64Array.from(c,p=>p[1]);this.h=Float64Array.from(course.height)
  // The surface of the physics: exact heights with crests and dips, and the banked inner lane of both Karussells.
  const rise=course.rise;if(rise)for(let i=0;i<n;i++)this.h[i]+=rise[i]
  this.fall=Float64Array.from(course.crossfall||{length:n},v=>v||0)
  // Half the width of the tarmac, and the distance of the rails on the left and the right.
  this.wide=Float64Array.from(course.half);this.concrete=Float64Array.from(course.lane);this.lip=course.lip;this.rails=course.rail.map(r=>Float64Array.from(r))
  this.tx=new Float64Array(n);this.tz=new Float64Array(n)
  for(let i=0;i<n;i++){
   const a=(i+n-1)%n,b=(i+1)%n,dx=this.x[b]-this.x[a],dz=this.z[b]-this.z[a],l=Math.hypot(dx,dz)
   this.tx[i]=dx/l;this.tz[i]=dz/l
  }
  // The pit boxes, all on the right: places along the road, distance from the centre line and team colours. The ground beside them is level.
  const b=course.boxes;this.pits=b?.length?{s:b.map(x=>x.s),y:b[0].y,color:b.map(x=>x.color),from:Math.min(...b.map(x=>x.s))-9,to:Math.max(...b.map(x=>x.s))+11}:null
  this.wear()
  const head=new Int32Array(terrain,0,4),origin=new Float32Array(terrain,16,2)
  this.nx=head[0];this.nz=head[1];this.cell=head[2];this.base=head[3];this.ox=origin[0];this.oz=origin[1]
  this.grid=new Uint16Array(terrain,24)
  this.cells=new Map()
  for(let i=0;i<n;i++){
   const k=this.key(Math.floor(this.x[i]/32),Math.floor(this.z[i]/32))
   if(!this.cells.has(k))this.cells.set(k,[]);this.cells.get(k).push(i)
  }
 }
 // Where the cars leave rubber, from 0 to 1: how hard they must brake and corner on the racing line, from its curvature alone.
 // 14 m/s² sideways and 11 m/s² under braking are about what the car holds; the shader needs only the pattern.
 wear(){
  const n=this.n,y=this.line,at=i=>(i+n)%n,bend=i=>this.bend[at(i)]+(y[at(i+2)]-2*y[at(i)]+y[at(i-2)])/(4*STEP*STEP),v=new Float64Array(n),raw=[new Float64Array(n),new Float64Array(n)]
  for(let i=0;i<n;i++){let k=0;for(let j=-3;j<4;j++)k+=bend(i+j)/7;v[i]=Math.min(5200,14/Math.max(1e-4,Math.abs(k)));raw[1][i]=Math.abs(k)}   // speed squared
  for(let i=2*n;i--;){const a=v[at(i+1)]+2*11*STEP;if(a<v[i%n])v[i%n]=a}
  const top=new Float64Array(n);let u=v[0];for(let i=0;i<2*n;i++){u=Math.min(v[i%n],u+2*5*STEP);top[i%n]=u}
  for(let i=0;i<n;i++){raw[0][i]=Math.min(1,Math.max(0,(top[i]-top[at(i+1)])/(2*STEP*11)));raw[1][i]=Math.min(1,raw[1][i]*top[i]/14)}
  ;[this.braked,this.cornered]=raw.map(a=>a.map((_,i)=>{let x=0;for(let j=-4;j<5;j++)x+=a[at(i+j)]/9;return x}))
 }
 key(a,b){return a*4096+b}
 local(a,s){const p=((s%this.length)+this.length)%this.length/STEP,i=Math.floor(p)%this.n;return mix(a[i],a[(i+1)%this.n],p-Math.floor(p))}
 half(s){return this.local(this.wide,s)}
 rail(s,side){return this.local(this.rails[side>0?1:0],s)}
 // The banked lane of a Karussell is so wide and begins lip metres inside the edge on the low side.
 lane(s){return this.local(this.concrete,s)}
 // Height for a signed crossfall: level above the lane, falling across it, level again below it.
 camber(b,y,half,lane){return b?Math.abs(b)*Math.min(0,Math.max(-lane,(b>0?y:-y)+half-this.lip-lane)):0}
 // Position at distance s and lateral offset y (right positive).
 at(s,y,out){
  const p=((s%this.length)+this.length)%this.length/STEP,i=Math.floor(p)%this.n,j=(i+1)%this.n,t=p-Math.floor(p)
  let tx=mix(this.tx[i],this.tx[j],t),tz=mix(this.tz[i],this.tz[j],t);const l=Math.hypot(tx,tz);tx/=l;tz/=l
  // Cubic Hermite keeps the path smooth between stations.
  const d=Math.hypot(this.x[j]-this.x[i],this.z[j]-this.z[i]),t2=t*t,t3=t2*t
  const a=2*t3-3*t2+1,b=(t3-2*t2+t)*d,c=3*t2-2*t3,e=(t3-t2)*d
  out.x=a*this.x[i]+b*this.tx[i]+c*this.x[j]+e*this.tx[j]-tz*y
  out.z=a*this.z[i]+b*this.tz[i]+c*this.z[j]+e*this.tz[j]+tx*y
  out.y=mix(this.h[i],this.h[j],t);out.tx=tx;out.tz=tz
  out.slope=(this.h[j]-this.h[i])/STEP;out.cross=0
  const f=this.fall[i],g=this.fall[j]
  if(f||g){const b=mix(f,g,t),w=mix(this.wide[i],this.wide[j],t),v=mix(this.concrete[i],this.concrete[j],t),arm=this.camber(Math.sign(b),y,w,v);out.y+=Math.abs(b)*arm;out.slope+=arm*(Math.abs(g)-Math.abs(f))/STEP;if(arm<0&&arm>-v)out.cross=b}
  return out
 }
 dem(x,z){
  const u=Math.min(this.nx-1.001,Math.max(0,(x-this.ox)/this.cell)),v=Math.min(this.nz-1.001,Math.max(0,(z-this.oz)/this.cell))
  const i=Math.floor(u),j=Math.floor(v),a=u-i,b=v-j,g=this.grid,w=this.nx
  return this.base+mix(mix(g[j*w+i],g[j*w+i+1],a),mix(g[(j+1)*w+i],g[(j+1)*w+i+1],a),b)/50
 }
 // Distance to the nearest centre line point within reach, and its height.
 // near: a station close by, if the caller knows one; then only its neighbours are looked at.
 nearest(x,z,reach=90,near=-1){
  const r=Math.ceil(reach/32),a=Math.floor(x/32),b=Math.floor(z/32);let best=reach*reach,at=-1
  if(near>=0){for(let o=-5;o<=5;o++){const k=(near+o+this.n)%this.n,d=(this.x[k]-x)**2+(this.z[k]-z)**2;if(d<best){best=d;at=k}}}else{
  // Squares with road in one of the 49 around them; most of the hills have none, and need no search.
  if(!this.close){this.close=new Set();for(const k of this.cells.keys())for(let i=-3;i<=3;i++)for(let j=-3;j<=3;j++)this.close.add(k+this.key(i,j))}
  if(r<=3&&!this.close.has(this.key(a,b)))return {d:Infinity,past:Infinity,half:0,h:0,i:-1}
  for(let i=-r;i<=r;i++)for(let j=-r;j<=r;j++){
   const list=this.cells.get(this.key(a+i,b+j));if(!list)continue
   for(const k of list){const d=(this.x[k]-x)**2+(this.z[k]-z)**2;if(d<best){best=d;at=k}}
  }}
  if(at<0)return {d:Infinity,past:Infinity,half:0,h:0,i:-1}
  // Refine along the tangent so height does not step between stations.
  const u=(x-this.x[at])*this.tx[at]+(z-this.z[at])*this.tz[at],j=(at+(u>0?1:this.n-1))%this.n
  const t=Math.min(1,Math.abs(u)/STEP)
  const right=(z-this.z[at])*this.tx[at]-(x-this.x[at])*this.tz[at]
  const half=mix(this.wide[at],this.wide[j],t),rails=this.rails[right<0?0:1],d=Math.sqrt(Math.max(0,best-u*u))
  // past: distance behind the rail, negative in front of it.
  return {d,half,past:d-mix(rails[at],rails[j],t),h:mix(this.h[at],this.h[j],t)+this.camber(mix(this.fall[at],this.fall[j],t),right,half,mix(this.concrete[at],this.concrete[j],t)),i:at,side:right<0?-1:1,along:at*STEP+u}
 }
 pitAt(s,side,more=0){const p=this.pits;return !!p&&side>0&&s>p.from-more&&s<p.to+more}
 // Cuttings and embankments behind the rail.
 bank(q){
  if(q.past<1.2||q.past>48)return 0
  const p=this.pits,level=p&&q.side>0?smooth(p.from-22,p.from-2,q.along)*smooth(p.to+22,p.to+2,q.along):0
  const v=noise(q.along/95+q.side*13+40,q.side*3+8)-.42
  return v*5.2*(1-level)*smooth(1.2,7.5,q.past)*smooth(48,16,q.past)
 }
 verge(i,past){const kerb=Math.abs(this.bend[i])>=.0075,[from,top]=kerb?KERB[3]:[0,0];return past<from?VERGE:Math.max(VERGE,top-SLOPE*(past-from))}
 ground(x,z,q=this.nearest(x,z)){
  if(q.i<0)return this.dem(x,z)
  return mix(q.h+this.verge(q.i,q.d-q.half),this.dem(x,z),smooth(1.2,50,q.past))+this.bank(q)
 }
}
