// The body of the person in the car, made here: a solid of rounded parts that flow into each other, turned into one skin. The arms and hands
// are those of the mechanic, see shop/arms.js. Metres, in the frame of driver.js: x left, y up, z forward.
import * as T from './assets/three.js'
const {hypot,min,max,abs,exp,sin,cos,atan2}=Math,clamp=(x,a,b)=>max(a,min(b,x)),ease=x=>{x=clamp(x,0,1);return x*x*(3-2*x)},V=(x=0,y=0,z=0)=>new T.Vector3(x,y,z)
const blend=(a,b,k)=>{const h=max(k-abs(a-b),0)/k;return min(a,b)-h*h*h*k/6}

/* ---------- the solid ---------- */
// Rings up the trunk: height, z, half width and half depth. Shoulders and the start of the sleeves are parts of their own.
const TRUNK=[[.255,.450,.090,.050],[.300,.420,.165,.105],[.390,.385,.156,.106],[.500,.350,.158,.106],[.600,.320,.170,.112],[.680,.298,.160,.100],[.745,.284,.105,.078],[.790,.281,.066,.060],[.840,.290,.056,.056]]
function trunk(x,y,z){
 let i=0;while(i<TRUNK.length-2&&y>TRUNK[i+1][0])i++
 const a=TRUNK[i],b=TRUNK[i+1],t=clamp((y-a[0])/(b[0]-a[0]),0,1),s=t*t*(3-2*t),m=k=>a[k]+(b[k]-a[k])*s,rx=m(2),rz=m(3),u=abs(x)/rx,v=abs(z-(a[1]+(b[1]-a[1])*t))/rz,d=((u**2.35+v**2.35)**(1/2.35)-1)*min(rx,rz)
 return max(d,TRUNK[0][0]-y,y-TRUNK.at(-1)[0])}
const bone=(x,y,z,a,b,r,q)=>{const ux=b[0]-a[0],uy=b[1]-a[1],uz=b[2]-a[2],t=clamp(((x-a[0])*ux+(y-a[1])*uy+(z-a[2])*uz)/(ux*ux+uy*uy+uz*uz),0,1);return hypot(x-a[0]-ux*t,y-a[1]-uy*t,z-a[2]-uz*t)-r-(q-r)*t}
export const SHOULDER=[.184,.700,.300]
function suit(x,y,z){
 x=abs(x);let g=trunk(x,y,z)
 g=blend(g,bone(x,y,z,[.050,.785,.280],[.172,.712,.297],.047,.041),.060)          // from the neck to the joint of the shoulder
 g=blend(g,hypot(x-SHOULDER[0],y-SHOULDER[1],z-SHOULDER[2])-.0475,.050)             // the round of the shoulder: it stays inside the end of the sleeve wherever the arm points
 return blend(g,bone(x,y,z,[.085,.640,.385],[.110,.600,.375],.055,.050),.050)}    // chest
// Cloth is pulled from the armpit across the chest, hangs loose over the belt.
function cloth(x,y,z){
 const a=abs(x),s=Math.sign(x)||1,px=a-.168,py=y-.628,r=hypot(px,py),t=atan2(py,-px),pull=exp(-(((r-.055)/.040)**2))*(.5+.5*sin(t*6.5+s*.8+r*28))**1.6
 const waist=exp(-(((y-.415)/.055)**2))*(.5+.5*sin(y*175+a*26+s*1.3+1.6*sin(a*31+s)))**1.8
 return .0050*pull+.0055*waist}
const skin=(x,y,z)=>suit(x,y,z)-cloth(x,y,z)
// A strap over the body: places [middle, half width, half thickness] along it, laid `gap` above the cloth where the straight way would run through it.
export function strap(points,gap){
 const line=new T.CatmullRomCurve3(points.map(p=>p[0])),n=(points.length-1)*4,out=[],e=.002
 for(let i=0;i<=n;i++){const q=i/4,k=min(points.length-2,Math.floor(q)),t=q-k,p=line.getPoint(i/n),mix=j=>points[k][j]+(points[k+1][j]-points[k][j])*t
  for(let c=0;c<6;c++){const f=skin(p.x,p.y,p.z);if(f>=gap)break;const g=V(skin(p.x+e,p.y,p.z)-f,skin(p.x,p.y+e,p.z)-f,skin(p.x,p.y,p.z+e)-f).normalize();p.addScaledVector(g,gap-f)}
  out.push([p,mix(1),mix(2)])}
 return out}
/* ---------- its skin ---------- */
function net(f,lo,hi,s){
 const n=lo.map((x,k)=>Math.ceil((hi[k]-x)/s)+1),v=new Float32Array(n[0]*n[1]*n[2]),step=[1,n[0],n[0]*n[1]],id=new Int32Array(v.length).fill(-1),p=[],t=[]
 for(let k=0,o=0;k<n[2];k++)for(let j=0;j<n[1];j++)for(let i=0;i<n[0];i++)v[o++]=f(lo[0]+i*s,lo[1]+j*s,lo[2]+k*s)
 for(let k=0;k+1<n[2];k++)for(let j=0;j+1<n[1];j++)for(let i=0;i+1<n[0];i++){
  const o=i+step[1]*j+step[2]*k,at=c=>v[o+(c&1)*step[0]+(c>>1&1)*step[1]+(c>>2)*step[2]],q=[0,0,0];let m=0
  for(let c=0;c<8;c++)for(let a=0;a<3;a++)if(!(c>>a&1)){const e=c|1<<a,u=at(c),w=at(e);if(u<0===w<0)continue;const r=u/(u-w);for(let b=0;b<3;b++)q[b]+=(c>>b&1)+(b===a?r:0);m++}
  if(m){id[o]=p.length/3;p.push(lo[0]+(i+q[0]/m)*s,lo[1]+(j+q[1]/m)*s,lo[2]+(k+q[2]/m)*s)}}
 for(let k=1;k+1<n[2];k++)for(let j=1;j+1<n[1];j++)for(let i=1;i+1<n[0];i++){const o=i+step[1]*j+step[2]*k;for(let a=0;a<3;a++){const u=v[o]<0;if(u===v[o+step[a]]<0)continue;const b=step[(a+1)%3],c=step[(a+2)%3],q=[id[o-b-c],id[o-c],id[o],id[o-b]];u?t.push(q[0],q[1],q[2],q[0],q[2],q[3]):t.push(q[0],q[2],q[1],q[0],q[3],q[2])}}
 return {p,t}}
export function torso(){
 const f=skin,{p,t}=net(f,[-.345,.235,.150],[.345,.855,.530],.0135),N=[],uv=[],e=.0012
 for(let i=0;i<p.length;i+=3){const [x,y,z]=[p[i],p[i+1],p[i+2]],a=f(x+e,y,z)-f(x-e,y,z),b=f(x,y+e,z)-f(x,y-e,z),c=f(x,y,z+e)-f(x,y,z-e),l=hypot(a,b,c)||1;N.push(a/l,b/l,c/l);uv.push(.5+atan2(x,z-.30)/(2*Math.PI),(y-.255)/.585)}
 const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(p,3));g.setAttribute('normal',new T.Float32BufferAttribute(N,3));g.setAttribute('uv',new T.Float32BufferAttribute(uv,2));g.setIndex(t);return g}

let made=null
export const body=()=>made??=torso()
