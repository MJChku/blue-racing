// node tools/body/fingers.mjs   : how index and middle finger get from the rim of the steering wheel to the far side of a shift paddle, for some ways to lie on the rim.
// Searches the two joints of a finger for the shortest way that touches neither rim nor blade, and writes loop_transformer/race/reach.js.
import fs from 'node:fs'
import {bones,FINGERS,closeRound} from '../../loop_transformer/race/shop/hand.js'
import {onRim,toBlade,blade,ANGLE,ROUND,HALF} from '../../loop_transformer/race/paddles.js'
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),HOLD=.012,TIP=.7,DISTAL=.7,STEPS=10
export const ROLLS=[-.15,0,.15]
const near=(p,a,b)=>{const x=b.map((k,j)=>k-a[j]),y=p.map((k,j)=>k-a[j]),t=clamp((x[0]*y[0]+x[1]*y[1]+x[2]*y[2])/(x[0]**2+x[1]**2+x[2]**2),0,1);return Math.hypot(...y.map((k,j)=>k-x[j]*t))}
const rim=[];for(let i=-14;i<=14;i++){const a=i*.075,x=.157*Math.cos(a)**(2/3.2);rim.push([.118*Math.sign(a)*Math.abs(Math.sin(a))**(2/3.2)-HOLD,x-.157,0])}
const spoke=a=>{const x=Math.abs(a[1]+.062)-.049,y=Math.abs(a[0]+.006)-.0165,z=Math.abs(a[2]+.004)-.001;return Math.hypot(Math.max(x,0),Math.max(y,0),Math.max(z,0))+Math.min(Math.max(x,y,z),0)-.006}
const toRim=a=>{let d=9;for(let i=8;i<21;i++)d=Math.min(d,near(a,rim[i],rim[i+1]));return d-ROUND}
const shape=(roll,k,a,m,d=DISTAL*m)=>bones(k,[a,m,d]).map(p=>onRim(roll,p)),along=(p,i,t)=>p[i].map((x,j)=>x+(p[i+1][j]-x)*t)
const room=(roll,k,a,m,angle,d)=>{const p=shape(roll,k,a,m,d),r=FINGERS[k][2];let g=9;for(let i=0;i<3;i++)for(const t of i?[.25,.5,.75,1]:[.5,.75,1]){const q=along(p,i,t);g=Math.min(g,toRim(q)-r,toBlade(angle,q)-r)}return g}
// The pad on the blade: as near to its middle as the finger allows.
function lay(roll,k,angle){let best=1e9,at;const r=FINGERS[k][2],worth=(a,m)=>{const p=shape(roll,k,a,m),[e,n]=blade(angle,along(p,2,TIP)),g=room(roll,k,a,m,angle);return ((n+HALF+r)/.0005)**2+((e-.058)/.012)**2+(Math.min(0,g+.0007)/.0004)**2}
 for(let a=-.6;a<1.2;a+=.03)for(let m=0;m<1.8;m+=.03){const w=worth(a,m);if(w<best){best=w;at=[a,m]}}
 for(let s=.015;s>.001;s/=2)for(let z=0;z<4;z++)for(const [x,y] of [[s,0],[-s,0],[0,s],[0,-s],[s,-s],[-s,s]]){const w=worth(at[0]+x,at[1]+y);if(w<best){best=w;at=[at[0]+x,at[1]+y]}}
 return {at,worth:best}}
const S=.04,A0=-.6,NA=50,NM=54                                 // the grid: root joint from A0, middle joint from 0
function route(roll,k,from,to){
 const id=(a,m)=>Math.round((a-A0)/S)*NM+Math.round(m/S),free=new Float32Array(NA*NM).fill(NaN),gap=n=>{if(Number.isNaN(free[n]))free[n]=room(roll,k,A0+Math.floor(n/NM)*S,(n%NM)*S,0);return free[n]}
 const cost=new Float32Array(NA*NM).fill(1e9),back=new Int32Array(NA*NM).fill(-1),done=new Uint8Array(NA*NM),s=id(...from),e=id(...to);cost[s]=0
 for(;;){let b=-1,w=1e9;for(let i=0;i<cost.length;i++)if(!done[i]&&cost[i]<w){w=cost[i];b=i}if(b<0)return null;if(b===e)break;done[b]=1;const x=Math.floor(b/NM),y=b%NM
  for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++){const u=x+i,v=y+j;if(!i&&!j||u<0||v<0||u>=NA||v>=NM)continue;const n=u*NM+v,ends=Math.min(Math.hypot(u-Math.floor(s/NM),v-s%NM),Math.hypot(u-Math.floor(e/NM),v-e%NM))<4,g=gap(n);if(g<(ends?-.004:0))continue
   const c=w+Math.hypot(i,j)*(1+Math.max(0,.0025-g)/.0008);if(c<cost[n]){cost[n]=c;back[n]=b}}}
 let l=[];for(let n=e;n>=0;n=back[n])l.unshift([A0+Math.floor(n/NM)*S,(n%NM)*S]);l[0]=from;l[l.length-1]=to
 for(let z=0;z<6;z++)l=l.map((p,i)=>i&&i<l.length-1?[0,1].map(j=>.25*l[i-1][j]+.5*p[j]+.25*l[i+1][j]):p)                      // round off the corners of the grid
 const d=[0];for(let i=1;i<l.length;i++)d.push(d[i-1]+Math.hypot(l[i][0]-l[i-1][0],l[i][1]-l[i-1][1]))
 return Array.from({length:STEPS+1},(_,q)=>{const t=q/STEPS*d.at(-1);let i=0;while(i<l.length-2&&d[i+1]<t)i++;const u=(t-d[i])/(d[i+1]-d[i]||1);return [0,1].map(j=>l[i][j]+(l[i+1][j]-l[i][j])*u)})}
const out=[];let bad=0
for(const roll of ROLLS){const row={roll,way:[],pulled:[]};out.push(row)
 const grip=closeRound(p=>{const a=onRim(roll,p);return Math.min(toRim(a),spoke(a))})
 for(const k of [1,2]){const rest=lay(roll,k,0),pull=lay(roll,k,ANGLE),way=route(roll,k,grip.slice(k*3,k*3+2),rest.at);let low=9;if(way)for(const [a,m] of way.slice(2,-1))low=Math.min(low,room(roll,k,a,m,0))
  if(!way||rest.worth>5||pull.worth>5)bad++
  console.log(roll,k,'on',rest.at.map(x=>x.toFixed(2)).join(' '),'worth',rest.worth.toFixed(2),'pulled',pull.at.map(x=>x.toFixed(2)).join(' '),pull.worth.toFixed(2),'way',way?way.map(p=>p.map(x=>x.toFixed(2)).join(',')).join(' '):'none','room mm',(low*1e3).toFixed(1))
  row.way.push(way);row.pulled.push(pull.at)}}
if(process.argv[2]!=='--look'){if(bad)throw Error(bad+' ways are missing')
 const n=x=>+x.toFixed(3);fs.writeFileSync(new URL('../../loop_transformer/race/reach.js',import.meta.url),`// Written by tools/body/fingers.mjs: bends of root and middle joint of index and middle finger, for ways to lie on the rim: from the rim to the paddle, and with the paddle pulled.
export const DISTAL=${DISTAL}
export const WAYS=${JSON.stringify(out.map(r=>({roll:r.roll,way:r.way.map(w=>w.map(p=>p.map(n))),pulled:r.pulled.map(p=>p.map(n))})))}
`)}
