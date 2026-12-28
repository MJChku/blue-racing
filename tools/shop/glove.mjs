// The solid of the mechanic's glove and its skin with bones, worked out once: node tools/shop/glove.mjs OUT [corners of the fine one] [of the plain one]
// writes the numbers that race/shop/hand.js reads (Node 22). A solid is described by its distance function: bones with an oval section that changes on the way
// (pads below, knuckles above), flowing into each other. Nets of it are thinned out to the wanted number of corners, and every corner is put back on the solid.
import {writeFileSync} from 'node:fs'
import {pathToFileURL} from 'node:url'
import {FINGERS,WRIST,MADE,B,J} from '../../loop_transformer/race/shop/hand.js'
import {hypot,min,max,abs,exp,clamp,ease,dot,mix,bump,blend,bone,egg,net,thin,slope,settle,pack} from './solid.mjs'
// Shares of the radius at knuckle, two joints and tip: to the sides, over the back, and on the side of the palm; and how much the middle of a bone is slimmer.
const SIDE=[1.12,1.11,1.03,.87],BACK=[1.05,1.07,.93,.70],PAD=[1.00,.97,.96,.90],WAIST=[[.05,.07,-.05],[.05,.08,-.05],[-.02,.02,-.08]]
const THUMB={SIDE:[1.13,1.11,1.08,.87],BACK:[1.08,1.05,.92,.64],PAD:[1.05,.98,.97,.88],WAIST:[[.06,.08,-.02],[.07,.09,-.04],[-.06,.0,-.10]]}
export function finger(k,x,y,z){
 const {p,d}=MADE[k],r=FINGERS[k][2],l=FINGERS[k][1],S=k?{SIDE,BACK,PAD,WAIST}:THUMB;let g=1
 for(let j=0;j<3;j++){const [u,a,v]=d[j],qx=x-p[j][0],qy=y-p[j][1],qz=z-p[j][2],s=qx*u[0]+qy*u[1]+qz*u[2],t=clamp(s/l[j],0,1),e=s-t*l[j],A=qx*a[0]+qy*a[1]+qz*a[2],H=qx*v[0]+qy*v[1]+qz*v[2],n=hypot(A,H,e)||1e-9,c=H/n,up=c<0?c*c:0,low=c>0?c*c:0,flat=1-c*c,m=4*t*(1-t)
  const R=r*((mix(S.SIDE[j],S.SIDE[j+1],t)-S.WAIST[j][0]*m)*flat+(mix(S.BACK[j],S.BACK[j+1],t)-S.WAIST[j][1]*m)*up+(mix(S.PAD[j],S.PAD[j+1],t)-S.WAIST[j][2]*m)*low),q=(n-R)*.95
  g=j?blend(g,q,.003):q}
 return g}
const KNUCKLE=[1,2,3,4].map(k=>FINGERS[k][0]),FOOT=[[.0165,-.052,-.002],[.0055,-.054,-.003],[-.0060,-.054,-.003],[-.0165,-.052,-.002]]
export function palm(x,y,z){
 let g=1;for(let i=0;i<4;i++){const q=KNUCKLE[i];g=blend(g,bone(x,y,z,FOOT[i],[q[0],q[1]-.002,-.0005],.0135,[.0122,.0126,.0122,.0112][i]),.010)
  g=blend(g,bone(x,y,z,[q[0],q[1]-.004,.0022],[q[0]*1.03,q[1]+.0135,.0030],.0105,[.0088,.0092,.0088,.0078][i]),.008)}      // the cloth between the fingers
 g=blend(g,bone(x,y,z,[.0180,-.050,.001],MADE[0].p[0],.0120,.0118),.010)                        // the thumb's own bone
 g=blend(g,egg(x,y,z,[.0205,-.026,.0045],[.0160,.029,.0130]),.010)                              // ball of the thumb
 g=blend(g,egg(x,y,z,[-.0225,-.020,.0032],[.0130,.035,.0125]),.010)                             // and the edge opposite
 g=max(g,z-.0158);if(z>0)g+=.0026*bump((x+.003)/.012)*bump((y+.010)/.020)                       // hollow of the hand
 for(const q of KNUCKLE)if(z<0)g-=.0016*bump((x-q[0])/.0072)*bump((y-q[1]+.001)/.0095)          // knuckles
 return blend(g,egg(x,y,z,[0,-.060,-.0015],[.0300,.030,.0205]),.010)}                           // wrist
const CUFF=-.119,STRAP=[-.094,-.068]
const cuff=(x,y,z)=>{const t=clamp((-.062-y)/.055,0,1),on=ease((y-STRAP[0])/.0015+.5)*ease((STRAP[1]-y)/.0015+.5),hem=ease((-.110-y)/.0012+.5),a=.0312+.0040*t+.0010*on+.0007*hem,b=.0226+.0040*t+.0010*on+.0007*hem,q=hypot(x/a,(z+.0015)/b),n=hypot(x/a/a,(z+.0015)/b/b)||1e-9;return max(q*(q-1)/n,y+.058,CUFF-y)}
export function body(x,y,z){let g=blend(palm(x,y,z),cuff(x,y,z),.005);for(let k=0;k<5;k++){const c=MADE[k].p[1];if(hypot(x-c[0],y-c[1],z-c[2])<.09){const f=finger(k,x,y,z);g=blend(g,f,k?.006:.014)}}return g}

// ---------- which bones a corner follows. A joint turns half as far as the bone after it, which keeps the roundness of a bent finger.
function weigh(x,y,z){
 const w=new Map(),add=(i,q)=>q>.004&&w.set(i,(w.get(i)||0)+q),share=[];let sum=0
 for(let k=0;k<5;k++){const q=exp(-max(0,finger(k,x,y,z))/(k?.0016:.0034));share.push(q);sum+=q}
 let free=1
 for(let k=0;k<5;k++){const {p,d}=MADE[k],r=FINGERS[k][2],c=share[k]/max(sum,1);if(c<.004)continue;const v=[x,y,z],s=j=>dot(v.map((q,i)=>q-p[j][i]),d[j][0]);let left=c
  for(let j=2;j>=0;j--){const wide=r*(j?1.0:k?1.35:2.1),u=clamp((s(j)-(j?0:k?.002:.002))/wide,-1,1),on=ease(u),off=ease(-u);add(B(k,j),left*on);add(J(k,j),left*(1-on-off));left*=off;if(left<.004)break}
  free-=c-left}
 const t=clamp((-.046-y)/.024,0,1);add(1,free*ease(2*t-1));add(2,free*(1-abs(2*t-1)));add(0,free*ease(1-2*t))
 const l=[...w].sort((a,b)=>b[1]-a[1]).slice(0,4),q=l.reduce((s,a)=>s+a[1],0);while(l.length<4)l.push([0,0]);const o=l.map(a=>Math.round(a[1]/q*255));o[0]+=255-o.reduce((a,b)=>a+b);return [l.map(a=>a[0]),o]}

export function glove(want,cell=.0020){
 const lo=[-.098,-.123,-.036],hi=[.118,.166,.092],{p,t}=thin(net(body,lo,hi,cell),want)
 return {t,v:p.map(q=>{q=settle(body,q);const [x,y,z]=q;let near=1,k=-1;for(let i=0;i<5;i++){const g=finger(i,x,y,z);if(g<near){near=g;k=i}}
  // How far this spot is past the edge of the leather, which covers the palm, reaches a little up the sides of the fingers and over their tips.
  let h=z+.0030,tip=-1;if(near<.0040&&k>=0){const {p:P,d}=MADE[k];let j=2;while(j>0&&dot([x-P[j][0],y-P[j][1],z-P[j][2]],d[j][0])<0)j--;const a=[x-P[j][0],y-P[j][1],z-P[j][2]];tip=j===2?dot(a,d[2][0])-FINGERS[k][1][2]*.62:-1;const on=ease((.0040-near)/.002)*ease((k?(y-FINGERS[k][0][1]):dot(a,d[0][0])+(j?1:0))/.012+(k?0:.2));h=(dot(a,d[j][2])+.0022)*on+(z+.0030)*(1-on)}
  const edge=max(h,tip)-.02*ease((-.050-y)/.012);const [b,w]=weigh(x,y,z);return {p:q,n:slope(body,q),edge:clamp(Math.round(128+edge/6e-5),0,255),b,w}})}}
if(import.meta.url===pathToFileURL(process.argv[1]).href){const [,,out,a=5200,b=1900]=process.argv,l=[glove(+a),glove(+b)].map(pack);writeFileSync(out,Buffer.concat(l));console.log(l.map(x=>x.readUInt32LE(4)+' triangles').join(', '),Buffer.concat(l).length,'bytes')}
