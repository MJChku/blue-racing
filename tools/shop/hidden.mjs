// What of the closed car nobody can see from outside: `node tools/shop/hidden.mjs` writes race/shop/hidden.json again, in about ten minutes. Run it after every change
// of a shape or a place of the car. Needs Python for the catalogue; PYTHON, RAYS, SPOTS and JOBS in the environment change how it is done, an argument where it is written.
// `--check` only says which parts and screws the table no longer fits, in five seconds; test_shop.py does that too. In the game those are drawn and hide nothing.
// Rays go from many spots on a part in all directions. If every one of them ends on something opaque, the part is hidden as long as those
// parts are on the car. A sheet with one side covers only those behind it. Two states: the whole car, and the car without its panels and wheels. Only parts that can themselves be seen may
// cover others, so nothing depends on itself.
import {readFileSync,writeFileSync} from 'node:fs'
import {execFileSync} from 'node:child_process'
import {Worker,isMainThread,parentPort,workerData} from 'node:worker_threads'
import {fileURLToPath,pathToFileURL} from 'node:url'
import {carOf} from './car.mjs'
const RAYS=+process.env.RAYS||128,SPOTS=+process.env.SPOTS||400
// The car for all helpers at once: what they share is there only once.
const game=new URL('../../loop_transformer/',import.meta.url),race=process.env.RACE?pathToFileURL(process.env.RACE+'/'):new URL('race/',game),TABLE=fileURLToPath(new URL('race/shop/hidden.json',game))
async function read(){const book=JSON.parse(execFileSync(process.env.PYTHON||'python3',['-c','import json,assembly;print(json.dumps(assembly.catalogue()))'],{cwd:fileURLToPath(game),maxBuffer:1<<28})),{parts,screws}=await carOf(book,n=>import(new URL(n,race)),fileURLToPath(new URL('assets/car.glb',race))),had=new Map()
 // The lamp that throws the shadow, as the car sees it: the car goes up and down below it.
 const [,x,y,z]=readFileSync(new URL('workshop.js',race),'utf8').match(/key\.position\.set\(([-\d.]+),([-\d.]+),([-\d.]+)\)/).map(Number),up=+readFileSync(new URL('engine/hands_work.cpp',game),'utf8').match(/most_lift=([\d.]+)/)[1]
 const share=P=>{if(!had.has(P)){const S=new Float32Array(new SharedArrayBuffer(P.length*4));S.set(P);had.set(P,S)}return had.get(P)}
 return {lamp:[x,y-up,y,z],parts:parts.map(p=>({id:p.id,panel:p.panel,at:p.at.toArray(),q:p.q.toArray(),print:p.print,mesh:p.mesh.map(x=>[share(x.P),(x.clear?1:0)+(x.both?2:0)])})),screws:screws.map(f=>({...f,pos:f.pos.toArray(),axis:f.axis.toArray()}))}}
const turn=(q,v)=>{const [x,y,z,w]=q,[a,b,c]=v,i=w*a+y*c-z*b,j=w*b+z*a-x*c,k=w*c+x*b-y*a,l=-x*a-y*b-z*c;return [i*w-l*x-j*z+k*y,j*w-l*y-k*x+i*z,k*w-l*z-i*y+j*x]}
function world(d,on){      // triangles of the parts that are on; glass and other clear matter does not cover
 const tri=[],own=[],clear=[];d.parts.forEach((p,k)=>{if(!on(p))return;for(const [P,see] of p.mesh)for(let i=0;i<P.length;i+=9){for(let c=0;c<9;c+=3){const v=i+c,q=turn(p.q,[P[v],P[v+1],P[v+2]]);tri.push(q[0]+p.at[0],q[1]+p.at[1],q[2]+p.at[2])}own.push(k);clear.push(see)}})
 return {t:Float64Array.from(tri),own:Int32Array.from(own),clear:Uint8Array.from(clear)}}
function tree({t,own}){          // boxes in boxes, four triangles at the end
 const n=own.length,id=Uint32Array.from({length:n},(_,i)=>i),C=new Float32Array(n*3);for(let i=0;i<n;i++)for(let k=0;k<3;k++)C[i*3+k]=(t[i*9+k]+t[i*9+3+k]+t[i*9+6+k])/3
 const box=new Float32Array(n*2*6),left=new Int32Array(n*2),num=new Int32Array(n*2);let used=1
 const split=(node,a,b)=>{const B=box.subarray(node*6,node*6+6);B.set([9,9,9,-9,-9,-9]);const lo=[9,9,9],hi=[-9,-9,-9];for(let i=a;i<b;i++)for(let k=0;k<3;k++){const c=C[id[i]*3+k];if(c<lo[k])lo[k]=c;if(c>hi[k])hi[k]=c;for(let j=0;j<3;j++){const v=t[id[i]*9+j*3+k];if(v-1e-6<B[k])B[k]=v-1e-6;if(v+1e-6>B[k+3])B[k+3]=v+1e-6}}
  if(b-a<=4){left[node]=a;num[node]=b-a;return}const w=hi.map((h,k)=>h-lo[k]),k=w.indexOf(Math.max(...w)),mid=(lo[k]+hi[k])/2;let i=a,j=b-1;while(i<=j){if(C[id[i]*3+k]<mid)i++;else{const x=id[i];id[i]=id[j];id[j--]=x}}
  if(i===a||i===b){i=(a+b)>>1;const s=id.subarray(a,b);s.sort((x,y)=>C[x*3+k]-C[y*3+k])}
  const l=used;used+=2;left[node]=l;num[node]=0;split(l,a,i);split(l+1,i,b)}
 split(0,0,n);return {id,box,left,num}}
// Calls hit(triangle, distance, is it seen from out there) for all triangles on a ray; it returns true to stop.
function shoot(w,b,o,d,hit){const st=[0],{t}=w,{id,box,left,num}=b,ix=1/d[0],iy=1/d[1],iz=1/d[2]
 while(st.length){const n=st.pop(),B=n*6;let a=(box[B]-o[0])*ix,c=(box[B+3]-o[0])*ix,lo=Math.min(a,c),hi=Math.max(a,c);a=(box[B+1]-o[1])*iy;c=(box[B+4]-o[1])*iy;lo=Math.max(lo,Math.min(a,c));hi=Math.min(hi,Math.max(a,c));a=(box[B+2]-o[2])*iz;c=(box[B+5]-o[2])*iz;lo=Math.max(lo,Math.min(a,c));hi=Math.min(hi,Math.max(a,c))
  if(hi<Math.max(lo,0))continue;if(!num[n]){st.push(left[n],left[n]+1);continue}
  for(let i=left[n];i<left[n]+num[n];i++){const k=id[i]*9,ax=t[k],ay=t[k+1],az=t[k+2],ux=t[k+3]-ax,uy=t[k+4]-ay,uz=t[k+5]-az,vx=t[k+6]-ax,vy=t[k+7]-ay,vz=t[k+8]-az,px=d[1]*vz-d[2]*vy,py=d[2]*vx-d[0]*vz,pz=d[0]*vy-d[1]*vx,det=ux*px+uy*py+uz*pz;if(det<1e-14&&det>-1e-14)continue
   const f=1/det,sx=o[0]-ax,sy=o[1]-ay,sz=o[2]-az,u=(sx*px+sy*py+sz*pz)*f;if(u<0||u>1)continue;const qx=sy*uz-sz*uy,qy=sz*ux-sx*uz,qz=sx*uy-sy*ux,v=(d[0]*qx+d[1]*qy+d[2]*qz)*f;if(v<0||u+v>1)continue;const r=(vx*qx+vy*qy+vz*qz)*f;if(r>1e-5&&hit(id[i],r,det<0))return}}}
const rnd=s=>()=>((s=(s*48271)%2147483647)/2147483647)
const DIRS=Array.from({length:4096},(_,i)=>{const y=1-2*(i+.5)/4096,a=i*2.399963,r=Math.sqrt(1-y*y);return [Math.cos(a)*r+1e-7,y+1e-7,Math.sin(a)*r+1e-7]})
// Spots on a part or a screw, a hair above the surface.
function spots(w,k,r){const l=[],A=[];let s=0;w.first??=(()=>{const m=new Map();w.own.forEach((o,i)=>{if(!m.has(o))m.set(o,[i,i]);m.get(o)[1]=i+1});return m})();const [a,b]=w.first.get(k)||[0,0]
 for(let i=a;i<b;i++){const t=w.t,j=i*9,ux=t[j+3]-t[j],uy=t[j+4]-t[j+1],uz=t[j+5]-t[j+2],vx=t[j+6]-t[j],vy=t[j+7]-t[j+1],vz=t[j+8]-t[j+2],n=[uy*vz-uz*vy,uz*vx-ux*vz,ux*vy-uy*vx],h=Math.hypot(...n);s+=h;A.push(s);if(!h)continue}
 const put=i=>{const t=w.t,j=(a+i)*9;let u=r(),v=r();if(u+v>1){u=1-u;v=1-v}const e=[0,1,2].map(k=>t[j+3+k]-t[j+k]),f=[0,1,2].map(k=>t[j+6+k]-t[j+k]),n=[e[1]*f[2]-e[2]*f[1],e[2]*f[0]-e[0]*f[2],e[0]*f[1]-e[1]*f[0]],h=(Math.hypot(...n)||1)*(w.clear[a+i]&2&&r()<.5?-1:1);l.push([[0,1,2].map(k=>t[j+k]+e[k]*u+f[k]*v+n[k]/h*2e-4),n.map(x=>x/h)])}
 if(b>a)for(let q=0;q<SPOTS;q++){const x=r()*s;let lo=0,hi=A.length-1;while(lo<hi){const m=(lo+hi)>>1;if(A[m]<x)lo=m+1;else hi=m}put(lo);if(q<SPOTS*.4)put(Math.floor(r()*(b-a)))}
 return l}
function around(f){const l=[],ax=f.axis,u=Math.abs(ax[1])<.9?[0,1,0]:[1,0,0],p=[ax[1]*u[2]-ax[2]*u[1],ax[2]*u[0]-ax[0]*u[2],ax[0]*u[1]-ax[1]*u[0]],h=Math.hypot(...p),e=p.map(x=>x/h),g=[ax[1]*e[2]-ax[2]*e[1],ax[2]*e[0]-ax[0]*e[2],ax[0]*e[1]-ax[1]*e[0]]
 const put=(r,y,up)=>{for(let i=0;i<8;i++){const a=i/8*6.2832+.3,c=Math.cos(a),s=Math.sin(a),o=e.map((x,k)=>x*c+g[k]*s);l.push([f.pos.map((x,k)=>x+o[k]*r+ax[k]*y),up?ax:o])}};const R=f.flats*.62,H=f.flats*.75;put(R*.6,H*1.45,1);put(R*1.6,H*.7,0);put(R*1.05,H*.3,0)
 for(const y of [.15,.35,.55,.75,1])put(f.dia*.52,-f.len*y,0);l.push([f.pos.map((x,k)=>x-ax[k]*f.len*1.01),ax.map(x=>-x)]);return l}
// With `lamp` the rays go only there, from all heights of the car, and what counts are the backs of the faces: those throw the shadow.
function look(w,b,list,self,r,seen,lamp){ // -> 'seen', or for every ray the parts on it
 const rays=new Map();let free_=0,all_=0;let k=Math.floor(r()*4096);for(const [spot,n] of list)for(let i=0;i<(lamp?8:RAYS);i++){let d,o=spot;if(lamp){const y=i<2?lamp[1+i]:lamp[1]+(lamp[2]-lamp[1])*r();o=spot.map((x,k)=>x-n[k]*4e-4);d=[lamp[0]-o[0],y-o[1],lamp[3]-o[2]];const l=Math.hypot(...d);d=d.map(x=>x/l+1e-9)}else{k=(k+1531)%4096;d=DIRS[k]}if((d[0]*n[0]+d[1]*n[1]+d[2]*n[2])*(lamp?-1:1)<=.02)continue;const on=new Set();let free=true
  shoot(w,b,o,d,(t,_,seenOut)=>{if(w.clear[t]&1||seenOut===!!lamp&&!w.clear[t])return false;const p=w.own[t];if(p===self){on.add(-1);return false}on.add(p);return !seen});if(!on.size){if(!seen){free_++;continue}return null}if(!seen){all_++;continue}
  if(seen){const s=[...on].filter(p=>p===-1?false:seen.has(p));if(!s.length){if(on.has(-1))continue;return null}rays.set(s.sort((a,b)=>a-b).join(),s)}}
 return seen?rays:free_/(free_+all_||1)}
function cover(rays){let left=[...rays.values()];const out=[];while(left.length){const n=new Map();for(const s of left)for(const p of s)n.set(p,(n.get(p)||0)+1);const [p]=[...n].sort((a,b)=>b[1]-a[1])[0];out.push(p);left=left.filter(s=>!s.includes(p))}return out}
if(isMainThread&&process.argv[2]==='--check'){
 const t=JSON.parse(readFileSync(TABLE)),d=await read(),{alike}=await import(new URL('shop/thin.js',race)),rest=new Set(t.rest),l=[...d.parts.filter(p=>t.prints[p.id]?!alike(t.prints[p.id],p.print):!rest.has(p.id)).map(p=>p.id),...d.screws.filter(f=>t.heads[f.id]?.some((x,i)=>Math.abs(x-f.print[i])>1)).map(f=>'screw '+f.id)]
 if(t.lamp.join()!==d.lamp.join()){console.error('The lamp or the height of the lift has changed since race/shop/hidden.json was made. The game draws all shadows, which costs speed. Make the table again: node tools/shop/hidden.mjs');process.exit(1)}
 if(l.length||t.screws!==d.screws.length){console.error(`The car has changed since race/shop/hidden.json was made: ${l.length} parts and screws are new or have another shape or place${l.length?' ('+l.slice(0,12).join(', ')+(l.length>12?', ...':'')+')':''}, ${d.screws.length} screws instead of ${t.screws}. The game draws them all, which costs speed. Make the table again: node tools/shop/hidden.mjs`);process.exit(1)}
 console.log('the table fits',d.parts.length,'parts and',d.screws.length,'screws');process.exit()
}else if(isMainThread){const out=process.argv[2]||TABLE,N=+process.env.JOBS||8,self=fileURLToPath(import.meta.url),d=await read(),run=(job)=>Promise.all(Array.from({length:N},(_,i)=>new Promise((ok,no)=>{const w=new Worker(self,{workerData:{d,i,N,...job}});w.on('message',ok);w.on('error',no)}))).then(l=>l.flat())
 const t0=Date.now(),out_={names:[],closed:{},open:{},peep:{},prints:{},heads:{},rest:[],screws:d.screws.length},prints=new Map(d.parts.map(p=>[p.id,p.print])),name=i=>{const l=out_.names;let k=l.indexOf(i);if(k<0){k=l.length;l.push(i);out_.prints[i]=prints.get(i)}return k}
 // Only what is needed: covers and what they hide, with the marks by which the garage knows them again; of the parts seen in the closed car those that hardly show.
 for(const [state,key] of [['whole','closed'],['open','open']]){const first=await run({state}),seen=first.map(x=>x[0]),res=await run({state,seen}),o=out_[key]={parts:{},screws:{}};if(state==='whole')for(const [,i,x] of first)if(x<.004)out_.peep[i]=+x.toPrecision(1)
  for(const [what,id,c] of res){if(what==='parts')name(id);if(!out_.closed[what][id]?.every(k=>c.includes(out_.names[k])))o[what][id]=c.map(name)}console.log(key,seen.length,'parts seen,',Object.keys(o.parts).length,'parts and',Object.keys(o.screws).length,'screws hidden',Math.round((Date.now()-t0)/1000)+' s')}
 // Parts that the lamp does not reach need not be in the shadow.
 {const lamp=d.lamp,first=await run({state:'whole',lamp}),seen=first.map(x=>x[0]),res=await run({state:'whole',seen,lamp});out_.lamp=lamp;out_.dark={};for(const [what,id,c] of res)if(what==='parts'){name(id);out_.dark[id]=c.map(name)}console.log('the lamp reaches',seen.length,'parts; in the dark',Object.keys(out_.dark).length,Math.round((Date.now()-t0)/1000)+' s')}
 for(const f of d.screws)if(out_.closed.screws[f.id]||out_.open.screws[f.id])out_.heads[f.id]=f.print
 out_.rest=d.parts.map(p=>p.id).filter(i=>!out_.prints[i]);writeFileSync(out,JSON.stringify(out_))}
else{const {d,i:me,N,state,seen,lamp}=workerData,m={d},on=state==='whole'?()=>true:p=>p.id&&!p.panel&&!/^(rim|tyre|wheel)/.test(p.id),w=world(d,on),b=tree(w),set=seen&&new Set(seen),out=[]
 m.d.parts.forEach((p,k)=>{if(k%N!==me||!on(p))return;const r=rnd(k*77+13);if(!seen){const x=look(w,b,spots(w,k,r),k,r,null,lamp);if(x)out.push([k,p.id,x])}else if(!set.has(k)){const x=look(w,b,spots(w,k,r),k,r,set,lamp);if(x)out.push(['parts',p.id,cover(x).map(c=>m.d.parts[c].id)])}})
 if(seen&&!lamp)m.d.screws.forEach((f,k)=>{if(k%N!==me)return;const r=rnd(k*31+7),x=look(w,b,around(f),-2,r,set);if(x)out.push(['screws',f.id,cover(x).map(c=>m.d.parts[c].id)])})
 parentPort.postMessage(out)}
