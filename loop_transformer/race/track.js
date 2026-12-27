// Circuit geometry shared by the 3D view: centre line, elevation and the terrain around it.
export const STEP=4,ROAD=6,RAIL=10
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
  this.tx=new Float64Array(n);this.tz=new Float64Array(n)
  for(let i=0;i<n;i++){
   const a=(i+n-1)%n,b=(i+1)%n,dx=this.x[b]-this.x[a],dz=this.z[b]-this.z[a],l=Math.hypot(dx,dz)
   this.tx[i]=dx/l;this.tz[i]=dz/l
  }
  const head=new Int32Array(terrain,0,4),origin=new Float32Array(terrain,16,2)
  this.nx=head[0];this.nz=head[1];this.cell=head[2];this.base=head[3];this.ox=origin[0];this.oz=origin[1]
  this.grid=new Uint16Array(terrain,24)
  this.cells=new Map()
  for(let i=0;i<n;i++){
   const k=this.key(Math.floor(this.x[i]/32),Math.floor(this.z[i]/32))
   if(!this.cells.has(k))this.cells.set(k,[]);this.cells.get(k).push(i)
  }
 }
 key(a,b){return a*4096+b}
 // Height beside the centre line for a signed crossfall: the lower half falls over 5.5 m, the rest is level.
 camber(b,y){return b?Math.abs(b)*Math.min(0,Math.max(-5.5,b>0?y:-y)):0}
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
  if(f||g){const b=mix(f,g,t),arm=this.camber(Math.sign(b),y);out.y+=Math.abs(b)*arm;out.slope+=arm*(Math.abs(g)-Math.abs(f))/STEP;if(arm<0&&arm>-5.5)out.cross=b}
  return out
 }
 dem(x,z){
  const u=Math.min(this.nx-1.001,Math.max(0,(x-this.ox)/this.cell)),v=Math.min(this.nz-1.001,Math.max(0,(z-this.oz)/this.cell))
  const i=Math.floor(u),j=Math.floor(v),a=u-i,b=v-j,g=this.grid,w=this.nx
  return this.base+mix(mix(g[j*w+i],g[j*w+i+1],a),mix(g[(j+1)*w+i],g[(j+1)*w+i+1],a),b)/50
 }
 // Distance to the nearest centre line point within reach, and its height.
 nearest(x,z,reach=90){
  const r=Math.ceil(reach/32),a=Math.floor(x/32),b=Math.floor(z/32);let best=reach*reach,at=-1
  for(let i=-r;i<=r;i++)for(let j=-r;j<=r;j++){
   const list=this.cells.get(this.key(a+i,b+j));if(!list)continue
   for(const k of list){const d=(this.x[k]-x)**2+(this.z[k]-z)**2;if(d<best){best=d;at=k}}
  }
  if(at<0)return {d:Infinity,h:0,i:-1}
  // Refine along the tangent so height does not step between stations.
  const u=(x-this.x[at])*this.tx[at]+(z-this.z[at])*this.tz[at],j=(at+(u>0?1:this.n-1))%this.n
  const t=Math.min(1,Math.abs(u)/STEP)
  const right=(z-this.z[at])*this.tx[at]-(x-this.x[at])*this.tz[at]
  return {d:Math.sqrt(Math.max(0,best-u*u)),h:mix(this.h[at],this.h[j],t)+this.camber(mix(this.fall[at],this.fall[j],t),right),i:at,side:right<0?-1:1,along:at*STEP+u}
 }
 // Cuttings and embankments behind the rail.
 bank(q){
  if(q.d<10.8||q.d>58)return 0
  const v=noise(q.along/95+q.side*13+40,q.side*3+8)-.42
  return v*5.2*smooth(10.8,17.5,q.d)*smooth(58,26,q.d)
 }
 ground(x,z){
  const q=this.nearest(x,z)
  if(q.i<0)return this.dem(x,z)
  return mix(q.h-.04,this.dem(x,z),smooth(11.2,60,q.d))+this.bank(q)
 }
}
