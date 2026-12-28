// What moves on the car and what stands: `node tools/shop/moving.mjs [names]` opens doors and bonnet, turns, lifts and lowers the wheels, takes out along a line what is serviced often,
// and says which of the others they run into.
// Two parts share room where a point of one lies more than DEEP inside the other, or where an edge of one goes through a sheet of the other and stands out by that much on both sides.
// Needs Python for the catalogue. test_shells.py runs it.
import {readFileSync} from 'node:fs'
import {execFileSync} from 'node:child_process'
import {fileURLToPath} from 'node:url'
import {carOf} from './car.mjs'
const DEEP=+process.env.DEEP||.004,game=new URL('../../loop_transformer/',import.meta.url),race=new URL('race/',game),rad=Math.PI/180
const book=JSON.parse(execFileSync(process.env.PYTHON||'python3',['-c','import json,assembly;print(json.dumps(assembly.catalogue()))'],{cwd:fileURLToPath(game),maxBuffer:1<<28}))
const {parts}=await carOf(book,n=>import(new URL(n,race)),fileURLToPath(new URL('assets/car.glb',race))),of=new Map(book.parts.map(p=>[p.id,p])),geo=JSON.parse(execFileSync(process.env.PYTHON||'python3',['-c','import json;from parts.geometry import *;print(json.dumps(dict(track=HALF_TRACK,y=WHEEL_Y,axle=AXLE)))'],{cwd:fileURLToPath(game)}))
const turn=([x,y,z,w],[a,b,c])=>{const i=w*a+y*c-z*b,j=w*b+z*a-x*c,k=w*c+x*b-y*a,l=-x*a-y*b-z*c;return [i*w-l*x-j*z+k*y,j*w-l*y-k*x+i*z,k*w-l*z-i*y+j*x]}
const TRI=new Map(parts.filter(p=>p.id).map(p=>{const q=p.q.toArray(),t=[];for(const {P} of p.mesh)for(let i=0;i<P.length;i+=3){const v=turn(q,[P[i],P[i+1],P[i+2]]);t.push(v[0]+p.at.x,v[1]+p.at.y,v[2]+p.at.z)}return [p.id,Float64Array.from(t)]}))
if(process.env.DUMP){const {writeFileSync}=await import('node:fs');writeFileSync(process.env.DUMP,JSON.stringify(Object.fromEntries([...TRI].map(([k,t])=>[k,Array.from(t,x=>+x.toFixed(4))]))));process.exit()}
function tree(t){const n=t.length/9,id=Uint32Array.from({length:n},(_,i)=>i),C=new Float64Array(n*3);for(let i=0;i<n;i++)for(let k=0;k<3;k++)C[i*3+k]=(t[i*9+k]+t[i*9+3+k]+t[i*9+6+k])/3
 const box=[],left=[],num=[];const split=(a,b)=>{const me=box.length,B=[9,9,9,-9,-9,-9];box.push(B);left.push(0);num.push(0);for(let i=a;i<b;i++)for(let j=0;j<9;j++){const v=t[id[i]*9+j],k=j%3;if(v<B[k])B[k]=v;if(v>B[k+3])B[k+3]=v}
  if(b-a<=4){left[me]=a;num[me]=b-a;return me}const w=[0,1,2].map(k=>B[k+3]-B[k]),k=w.indexOf(Math.max(...w)),s=id.subarray(a,b);s.sort((x,y)=>C[x*3+k]-C[y*3+k]);const m=(a+b)>>1;split(a,m);left[me]=split(m,b);return me};split(0,n);return {t,id,box,left,num}}
function shoot({t,id,box,left,num},o,d,far,hit){const st=[0];while(st.length){const n=st.pop(),B=box[n];let lo=0,hi=far;for(let k=0;k<3;k++){if(Math.abs(d[k])<1e-12){if(o[k]<B[k]||o[k]>B[k+3]){hi=-1;break}continue}const a=(B[k]-o[k])/d[k],c=(B[k+3]-o[k])/d[k];lo=Math.max(lo,Math.min(a,c));hi=Math.min(hi,Math.max(a,c))}if(hi<lo)continue
  if(!num[n]){st.push(left[n],n+1);continue}for(let i=left[n];i<left[n]+num[n];i++){const k=id[i]*9,u=[t[k+3]-t[k],t[k+4]-t[k+1],t[k+5]-t[k+2]],v=[t[k+6]-t[k],t[k+7]-t[k+1],t[k+8]-t[k+2]],p=[d[1]*v[2]-d[2]*v[1],d[2]*v[0]-d[0]*v[2],d[0]*v[1]-d[1]*v[0]],det=u[0]*p[0]+u[1]*p[1]+u[2]*p[2];if(Math.abs(det)<1e-15)continue
   const f=1/det,s=[o[0]-t[k],o[1]-t[k+1],o[2]-t[k+2]],a=(s[0]*p[0]+s[1]*p[1]+s[2]*p[2])*f;if(a<0||a>1)continue;const q=[s[1]*u[2]-s[2]*u[1],s[2]*u[0]-s[0]*u[2],s[0]*u[1]-s[1]*u[0]],b=(d[0]*q[0]+d[1]*q[1]+d[2]*q[2])*f;if(b<0||a+b>1)continue;const r=(v[0]*q[0]+v[1]*q[1]+v[2]*q[2])*f
   if(r>1e-7&&r<far){const nn=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]],l=Math.hypot(...nn);if(hit(r,Math.abs(nn[0]*d[0]+nn[1]*d[1]+nn[2]*d[2])/l))return true}}}return false}
const WAYS=[[1,.013,.007],[-1,.011,-.017],[.009,1,.015],[-.012,-1,.006],[.008,-.014,1],[.016,.005,-1]].map(d=>d.map(x=>x/Math.hypot(...d)))
// Deep inside a closed thing: rays to all sides leave it through an odd number of faces, and none of them soon.
const inside=(tr,p)=>{const B=tr.box[0];for(let k=0;k<3;k++)if(p[k]<B[k]+DEEP||p[k]>B[k+3]-DEEP)return false;let odd=0;for(const d of WAYS){let n=0,near=9;shoot(tr,p,d,9,r=>{n++;near=Math.min(near,r);return false});if(near<DEEP)return false;odd+=n%2}return odd===6}
const pierces=(tr,a,b)=>{const d=b.map((x,k)=>x-a[k]),l=Math.hypot(...d);if(l<2*DEEP)return false;const u=d.map(x=>x/l);return shoot(tr,a,u,l,(r,c)=>r*c>DEEP&&(l-r)*c>DEEP)}
const cache=new Map(),wood=id=>{if(!cache.has(id))cache.set(id,tree(TRI.get(id)));return cache.get(id)}
// Points and edges of a part, not closer together than makes sense.
const sketch=new Map(),lines=id=>{if(!sketch.has(id)){const t=TRI.get(id),P=new Map(),E=new Map(),key=(x,y,z)=>[x,y,z].map(v=>Math.round(v*400)).join();for(let i=0;i<t.length;i+=9)for(let c=0;c<3;c++){const a=[...t.subarray(i+c*3,i+c*3+3)],q=(c+1)%3,b=[...t.subarray(i+q*3,i+q*3+3)],k=key(...a),m=key(...b);if(!P.has(k))P.set(k,a);if(k!==m){const e=k<m?k+m:m+k;if(!E.has(e))E.set(e,[a,b])}
   const g=[0,1,2].map(j=>(t[i+j]+t[i+3+j]+t[i+6+j])/3);P.set(key(...g),g)}sketch.set(id,{P:[...P.values()],E:[...E.values()]})}return sketch.get(id)}
// Only a closed thing has an inside. Sheets like the tub, the floor and the doors are open, and there only edges through them count.
const shut=new Map(),closed=id=>{if(!shut.has(id)){const t=TRI.get(id),E=new Map(),key=i=>[t[i],t[i+1],t[i+2]].map(v=>Math.round(v*5000)).join();for(let i=0;i<t.length;i+=9){const k=[key(i),key(i+3),key(i+6)];if(new Set(k).size<3)continue;for(let c=0;c<3;c++){const a=k[c],b=k[(c+1)%3],e=a<b?a+'|'+b:b+'|'+a;E.set(e,(E.get(e)||0)+1)}}
  let free=0;for(const n of E.values())free+=n%2;shut.set(id,free<.01*E.size)}return shut.get(id)}
const apart=(A,B)=>[0,1,2].some(k=>A[k]>B[k+3]||A[k+3]<B[k])
function meet(id,move,back,other){           // `move` and `back` bring a point of the moving part to its place and one of the car to it
 const a=wood(id),b=wood(other),B=[9,9,9,-9,-9,-9];for(let c=0;c<8;c++){const p=move([0,1,2].map(k=>a.box[0][k+3*(c>>k&1)]));for(let k=0;k<3;k++){B[k]=Math.min(B[k],p[k]);B[k+3]=Math.max(B[k+3],p[k])}}if(apart(B,b.box[0]))return null
 for(const [from,to,m] of [[id,b,move],[other,a,back]]){const {P,E}=lines(from),T=to.box[0],close=p=>[0,1,2].every(k=>p[k]>T[k]-.1&&p[k]<T[k+3]+.1)
  if(closed(from===id?other:id))for(const p of P){const q=m(p);if(close(q)&&inside(to,q))return from===id?q:move(q)}for(const [x,y] of E){const p=m(x),q=m(y);if((close(p)||close(q))&&pierces(to,p,q))return from===id?p:move(p)}}return null}
const about=(o,axis,a)=>{const c=Math.cos(a),s=Math.sin(a),R=s=>p=>{const d=p.map((x,k)=>x-o[k]),x=[axis[1]*d[2]-axis[2]*d[1],axis[2]*d[0]-axis[0]*d[2],axis[0]*d[1]-axis[1]*d[0]],t=(axis[0]*d[0]+axis[1]*d[1]+axis[2]*d[2])*(1-c);return p.map((_,k)=>o[k]+d[k]*c+x[k]*s+axis[k]*t)};return [R(s),R(-s)]}
// What sits on a part and goes with it.
const riders=id=>{const out=new Set([id]);for(let more=true;more;){more=false;for(const p of book.parts)if(!out.has(p.id)&&p.needs.some(n=>out.has(n))&&p.needs.every(n=>out.has(n)||n==='tub')&&p.group==='body'||!out.has(p.id)&&p.needs.length&&p.needs.every(n=>out.has(n))){out.add(p.id);more=true}}return out}
const have=l=>[...l].filter(i=>TRI.has(i))
const opening=id=>{const {at,axis,open}=of.get(id).hinge;return [0,.015,.03,.06,.1,.17,.27,.4,.55,.75,1].map(k=>[(k*open/rad).toFixed(1)+' deg',...about(at,axis,k*open)])}
const JOBS={}
for(const s of 'lr')JOBS['door.'+s]={goes:have(riders('door.'+s)),steps:opening('door.'+s)}
JOBS.bonnet={goes:have(riders('front_clam')),steps:opening('front_clam')}
const ENDS=JSON.parse(execFileSync(process.env.PYTHON||'python3',[fileURLToPath(new URL('../body/envelope.py',import.meta.url)),'--ends'],{encoding:'utf8'}))
for(const [c,s] of [['fl',1],['fr',-1],['rl',1],['rr',-1]]){const home=of.get('hub.'+c).needs&&(c[0]==='f'?[geo.track[0]*s,geo.y,geo.axle]:[geo.track[1]*s,geo.y,-geo.axle])
 // The right side is the mirror image of the left one.
 const steps=ENDS[c[0]==='f'?0:1].map(([say,at,R])=>{const m=p=>{const d=[(p[0]-home[0])*s,p[1]-home[1],p[2]-home[2]],q=R.map((r,k)=>at[k]+r[0]*d[0]+r[1]*d[1]+r[2]*d[2]);q[0]*=s;return q},b=p=>{const d=[p[0]*s-at[0],p[1]-at[1],p[2]-at[2]],q=[0,1,2].map(k=>R[0][k]*d[0]+R[1][k]*d[1]+R[2][k]*d[2]);return [q[0]*s+home[0],q[1]+home[1],q[2]+home[2]]};return [say,m,b]})
 JOBS['wheel.'+c]={goes:have(['rim.'+c,'tyre.'+c]),steps,leave:new RegExp(`^(hub|disc|caliper|upright|bearing|pad|spacer|wheel_(nut|sensor|bolt)|bell|brake_|valve|tie|upper|lower|link|damper|spring|drive_shaft|abs|speed|pickup|arb|bump|perch|camber).*`)}}
// Service: the way out of a part, in straight legs, and what is off before.
const slide=way=>{const out=[],at=[0,0,0];let far=0;for(const leg of way){const l=Math.hypot(...leg),n=Math.ceil(l/.03);for(let i=0;i<=n;i++){const d=leg.map((v,k)=>at[k]+v*i/n);out.push([((far+l*i/n)*1000).toFixed(0)+' mm',p=>p.map((v,k)=>v+d[k]),p=>p.map((v,k)=>v-d[k])])}leg.forEach((v,k)=>at[k]+=v);far+=l}return out}
const UNDER_=['floor','floor_hatch','skirt.l','skirt.r'];for(const [id,way,off] of [['battery_cover',[[0,.20,0],[0,0,-.07],[0,.11,0],[-.9,0,0]],[...riders('door.r')]],['battery',[[0,.20,0],[0,0,-.07],[0,.11,0],[-.9,0,0]],['battery_cover',...riders('door.r')]],['oil_cooler_lines',[[0,-.4,0]],UNDER_],['oil_cooler',[[0,-.4,0]],[...UNDER_,'oil_cooler_lines']],['oil_filter',[[-.055,0,0],[0,-.3,0]],['floor_hatch']],['floor_hatch',[[0,-.3,0]],[]]])JOBS[id]={goes:[id],steps:slide(way),leave:new RegExp('^('+['-',...off].join('|').replaceAll('.','\\.')+')$')}
if(process.env.SHOW){       // all points of two parts that share room, in the state with this number
 const [job,k,x,y]=process.env.SHOW.split(','),[say,f,b]=JOBS[job].steps[+k],box=id=>wood(id).box[0].map(v=>+v.toFixed(3)).join(' ');console.log(say,x,box(x),'|',y,box(y))
 for(const [from,to,m,mv] of [[x,y,f,p=>p],[y,x,b,f]]){const {P,E}=lines(from),I=[],Q=[];for(const p of P){const q=m(p);if(inside(wood(to),q))I.push(mv(q))}for(const [a,c] of E){const p=m(a),q=m(c);if(pierces(wood(to),p,q))Q.push(mv(p),mv(q))}
  for(const [n,l] of [['points in',I],['edges through',Q]]){if(!l.length)continue;const r=[0,1,2].map(k=>l.map(p=>p[k]).sort((a,b)=>a-b));console.log(' ',from,n,to,l.length,r.map(a=>`${a[0].toFixed(3)}..${a[a.length>>1].toFixed(3)}..${a.at(-1).toFixed(3)}`).join('  '))}}
 process.exit()}
const only=process.argv.slice(2),bad=[]
for(const [name,{goes,steps,leave}] of Object.entries(JOBS)){if(only.length&&!only.includes(name))continue;const set=new Set(goes),rest=[...TRI.keys()].filter(i=>!set.has(i)&&!leave?.test(i)),found=new Map()
 for(const [say,f,b] of steps)for(const id of goes)for(const o of rest){const k=id+' / '+o;if(found.has(k))continue;const p=meet(id,f,b,o);if(p)found.set(k,[say,p.map(x=>+x.toFixed(3)).join(' ')])}
 console.log(name,goes.length,goes.length>1?'parts move,':'part moves,',rest.length,'stand;',found.size?'shared room:':'free');for(const [k,[a,p]] of found){console.log('  ',k,'from',a,'at',p);bad.push(k)}}
process.exit(bad.length?1:0)
