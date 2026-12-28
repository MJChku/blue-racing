// Tools for soft solids: distance functions that flow into each other, a net over them, and fewer triangles where the skin is flat. Used by glove.mjs and figure.mjs.
export const {hypot,min,max,abs,exp,sin,cos,sqrt}=Math,clamp=(x,a,b)=>max(a,min(b,x)),ease=x=>{x=clamp(x,0,1);return x*x*(3-2*x)},dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],mix=(a,b,t)=>a+(b-a)*t,bump=x=>exp(-x*x)
export const blend=(a,b,k)=>{const h=max(k-abs(a-b),0)/k;return min(a,b)-h*h*h*k/6}
export const bone=(x,y,z,a,b,r,q)=>{const ux=b[0]-a[0],uy=b[1]-a[1],uz=b[2]-a[2],t=clamp(((x-a[0])*ux+(y-a[1])*uy+(z-a[2])*uz)/(ux*ux+uy*uy+uz*uz),0,1);return hypot(x-a[0]-ux*t,y-a[1]-uy*t,z-a[2]-uz*t)-r-(q-r)*t}
export const egg=(x,y,z,c,r)=>{const u=(x-c[0])/r[0],v=(y-c[1])/r[1],w=(z-c[2])/r[2],a=hypot(u,v,w),b=hypot(u/r[0],v/r[1],w/r[2]);return b<1e-9?-min(...r):a*(a-1)/b}
// ---------- the skin: surface nets on an even grid; far from the skin only every fourth cell is looked at
export function net(f,lo,hi,s){
 const n=lo.map((x,k)=>Math.ceil((hi[k]-x)/s)+1),N=n[0]*n[1]*n[2],v=new Float32Array(N).fill(1),at=(i,j,k)=>i+n[0]*(j+n[1]*k),B=4
 for(let K=0;K<n[2];K+=B)for(let J=0;J<n[1];J+=B)for(let I=0;I<n[0];I+=B){const h=(B-1)/2,g=f(lo[0]+(I+h)*s,lo[1]+(J+h)*s,lo[2]+(K+h)*s),far=abs(g)>s*(h+1.2)*2.2
  for(let k=K;k<min(K+B,n[2]);k++)for(let j=J;j<min(J+B,n[1]);j++)for(let i=I;i<min(I+B,n[0]);i++)v[at(i,j,k)]=far?g:f(lo[0]+i*s,lo[1]+j*s,lo[2]+k*s)}
 const id=new Int32Array(N).fill(-1),p=[],t=[],step=[1,n[0],n[0]*n[1]]
 for(let k=0;k+1<n[2];k++)for(let j=0;j+1<n[1];j++)for(let i=0;i+1<n[0];i++){const o=at(i,j,k);let m=0;for(let c=0;c<8;c++)if(v[o+(c&1)*step[0]+(c>>1&1)*step[1]+(c>>2)*step[2]]<0)m++;if(!m||m===8)continue
  let x=0,y=0,z=0,q=0;for(let c=0;c<8;c++)for(let a=0;a<3;a++)if(!(c>>a&1)){const e=c|1<<a,u=v[o+(c&1)*step[0]+(c>>1&1)*step[1]+(c>>2)*step[2]],w=v[o+(e&1)*step[0]+(e>>1&1)*step[1]+(e>>2)*step[2]];if(u<0===w<0)continue;const r=u/(u-w);x+=(c&1)+(a===0?r:0);y+=(c>>1&1)+(a===1?r:0);z+=(c>>2)+(a===2?r:0);q++}
  id[o]=p.length;p.push([lo[0]+(i+x/q)*s,lo[1]+(j+y/q)*s,lo[2]+(k+z/q)*s])}
 for(let k=1;k+1<n[2];k++)for(let j=1;j+1<n[1];j++)for(let i=1;i+1<n[0];i++){const o=at(i,j,k);for(let a=0;a<3;a++){const u=v[o]<0,w=v[o+step[a]]<0;if(u===w)continue;const b=step[(a+1)%3],c=step[(a+2)%3],q=[id[o-b-c],id[o-c],id[o],id[o-b]];if(q.some(x=>x<0))continue;u?t.push([q[0],q[1],q[2]],[q[0],q[2],q[3]]):t.push([q[0],q[2],q[1]],[q[0],q[3],q[2]])}}
 return {p,t}}
// Takes away the edge whose loss moves the skin least, again and again, until `want` corners are left (Garland and Heckbert). Corners of `keep` stay on their line.
export function thin({p,t},want,keep=()=>false){
 const Q=p.map(()=>new Float64Array(10)),near=p.map(()=>new Set()),alive=t.map(()=>true),sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],cr=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
 const add=(q,n,d,w)=>{const v=[...n,d];let o=0;for(let i=0;i<4;i++)for(let j=i;j<4;j++)q[o++]+=v[i]*v[j]*w}
 t.forEach((f,i)=>{const n=cr(sub(p[f[1]],p[f[0]]),sub(p[f[2]],p[f[0]])),l=hypot(...n)||1e-12,u=n.map(x=>x/l),d=-dot(u,p[f[0]]);for(const v of f){add(Q[v],u,d,l);near[v].add(i)}})
 const cost=(q,x)=>{const v=[...x,1];let o=0,s=0;for(let i=0;i<4;i++)for(let j=i;j<4;j++)s+=q[o++]*v[i]*v[j]*(i===j?1:2);return s}
 const heap=[],age=new Int32Array(p.length),less=(a,b)=>a[0]<b[0],push=e=>{let i=heap.push(e)-1;while(i){const k=(i-1)>>1;if(!less(heap[i],heap[k]))break;[heap[i],heap[k]]=[heap[k],heap[i]];i=k}},pop=()=>{const e=heap[0],l=heap.pop();if(heap.length){heap[0]=l;let i=0;for(;;){let c=2*i+1;if(c>=heap.length)break;if(c+1<heap.length&&less(heap[c+1],heap[c]))c++;if(!less(heap[c],heap[i]))break;[heap[i],heap[c]]=[heap[c],heap[i]];i=c}}return e}
 const fixed=p.map(keep),edge=(a,b)=>{const q=Q[a].map((x,i)=>x+Q[b][i]);let best=1e9,at=null;for(const s of fixed[a]&&!fixed[b]?[0]:fixed[b]&&!fixed[a]?[1]:[0,.25,.5,.75,1]){const x=p[a].map((v,i)=>mix(v,p[b][i],s)),c=cost(q,x);if(c<best){best=c;at=x}}const l=hypot(...sub(p[a],p[b]));push([best+1e-13*l+1e-6*l**4,a,b,age[a],age[b],at])}
 const around=v=>{const s=new Set();for(const f of near[v])for(const w of t[f])if(w!==v)s.add(w);return s}
 for(let v=0;v<p.length;v++)for(const w of around(v))if(w>v)edge(v,w)
 let left=p.length;const dead=new Uint8Array(p.length)
 while(left>want&&heap.length){const [,a,b,x,y,at]=pop();if(dead[a]||dead[b]||age[a]!==x||age[b]!==y)continue;const A=around(a),C=around(b);let both=0;for(const v of A)if(C.has(v))both++;if(both!==2&&!(both===1&&fixed[a]&&fixed[b]))continue
  let turns=false;for(const v of [a,b])for(const f of near[v]){const c=t[f];if(c.includes(a)&&c.includes(b))continue;const o=c.map(i=>p[i]),n=c.map(i=>i===v?at:p[i]),u=cr(sub(o[1],o[0]),sub(o[2],o[0])),w=cr(sub(n[1],n[0]),sub(n[2],n[0]));if(dot(u,w)<.35*hypot(...u)*hypot(...w)){turns=true;break}}if(turns)continue
  p[a]=at;fixed[a]||=fixed[b];for(let i=0;i<10;i++)Q[a][i]+=Q[b][i];for(const f of near[b]){if(t[f].includes(a)){alive[f]=false;for(const v of t[f])if(v!==b)near[v].delete(f)}else{t[f]=t[f].map(v=>v===b?a:v);near[a].add(f)}}near[b].clear();dead[b]=1;left--;age[a]++
  for(const w of around(a)){age[w]++}for(const w of around(a)){for(const q of around(w))if(q!==a&&!dead[q])edge(w,q);edge(a,w)}}
 const id=new Int32Array(p.length).fill(-1),out=[];for(let v=0;v<p.length;v++)if(!dead[v]&&near[v].size){id[v]=out.length;out.push(p[v])}
 return {p:out,t:t.filter((_,i)=>alive[i]).map(f=>f.map(v=>id[v]))}}

// Back onto the solid after thinning, and its direction there.
export const slope=(f,q,e=.0006)=>{const g=[0,1,2].map(i=>{const a=[...q],b=[...q];a[i]+=e;b[i]-=e;return f(...a)-f(...b)}),l=hypot(...g)||1;return g.map(x=>x/l)}
export const settle=(f,q,most=.001,e=.0006)=>{for(let i=0;i<3;i++){const g=clamp(f(...q),-most,most),u=slope(f,q,e);q=q.map((x,k)=>x-u[k]*g)}return q}
// Numbers of one skin: corners, triangles, then places in units of 6 micrometres, normals, edge of the leather, bones, shares, corners of the triangles.
export function pack({v,t}){
 const n=v.length,b=Buffer.alloc(8+n*(6+4+4+4)+t.length*6);let o=0;b.writeUInt32LE(n,0);b.writeUInt32LE(t.length,4);o=8
 for(const c of v)for(const x of c.p){b.writeInt16LE(Math.round(x/6e-6),o);o+=2}for(const c of v){for(const x of c.n)b.writeInt8(Math.round(x*127),o++);b.writeUInt8(c.edge,o++)}for(const c of v)for(const x of c.b)b.writeUInt8(x,o++);for(const c of v)for(const x of c.w)b.writeUInt8(x,o++);for(const f of t)for(const i of f){b.writeUInt16LE(i,o);o+=2}
 return b}
