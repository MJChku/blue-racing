// Fewer corners for a shape seen from further away. An edge is folded onto one of its ends as long as no corner leaves the planes that met there by
// about a given distance (squared distances from all planes, Garland and Heckbert 1997). Corners are only left out, never moved, so normals, places on
// the cloth and paint stay those of the shape. Runs in a worker of its own beside the garage: post {id,P,N,I,tol:[...],turn}, where `turn` is the cosine by which a normal may change on faces that are not small, on small ones it may turn further; with `shade` one more list that far off, for shadows, whatever the normals do; `C`, four bytes of colour for each corner, keeps the lines between two colours. Back comes {id,out:[corners...]}.
export function thin(P,N,I,tol,turn=.94,shade=0,C=null){
 const nv=P.length/3,nt=I.length/3,at=new Int32Array(nv),X=[],same=[],H=new Map(),k=1e5
 for(let i=0;i<nv;i++){const x=Math.round(P[i*3]*k),y=Math.round(P[i*3+1]*k),z=Math.round(P[i*3+2]*k),h=(x*73856093^y*19349663^z*83492791)|0;let l=H.get(h),v=-1;if(l)for(const q of l)if(Math.abs(X[q*3]*k-x)<=1&&Math.abs(X[q*3+1]*k-y)<=1&&Math.abs(X[q*3+2]*k-z)<=1){v=q;break}
  if(v<0){v=same.length;same.push([]);X.push(x/k,y/k,z/k);l?l.push(v):H.set(h,[v])}at[i]=v;same[v].push(i)}
 const n=same.length,T=new Int32Array(nt*3),gone=new Uint8Array(nt),M=new Float64Array(nt*3),Q=new Float64Array(n*10),K=new Float64Array(n);let left=0
 const normal=(a,b,c,o)=>{const ux=X[b*3]-X[a*3],uy=X[b*3+1]-X[a*3+1],uz=X[b*3+2]-X[a*3+2],vx=X[c*3]-X[a*3],vy=X[c*3+1]-X[a*3+1],vz=X[c*3+2]-X[a*3+2];o[0]=uy*vz-uz*vy;o[1]=uz*vx-ux*vz;o[2]=ux*vy-uy*vx;const h=Math.hypot(o[0],o[1],o[2]);if(h<1e-13)return 0;o[0]/=h;o[1]/=h;o[2]/=h;return h}
 const plane=(v,a,b,c,p)=>{const d=-(a*X[p*3]+b*X[p*3+1]+c*X[p*3+2]),o=v*10;Q[o]+=a*a;Q[o+1]+=a*b;Q[o+2]+=a*c;Q[o+3]+=a*d;Q[o+4]+=b*b;Q[o+5]+=b*c;Q[o+6]+=b*d;Q[o+7]+=c*c;Q[o+8]+=c*d;Q[o+9]+=d*d;K[v]++}
 const m=[0,0,0],sides=new Map()
 for(let t=0;t<nt;t++){const a=T[t*3]=at[I[t*3]],b=T[t*3+1]=at[I[t*3+1]],c=T[t*3+2]=at[I[t*3+2]];if(a===b||b===c||a===c||!normal(a,b,c,m)){gone[t]=1;continue}left++;M.set(m,t*3);for(const v of [a,b,c])plane(v,m[0],m[1],m[2],a)
  for(const [p,q] of [[a,b],[b,c],[c,a]]){const e=p<q?p*n+q:q*n+p;sides.set(e,sides.has(e)?-1:t)}}
 // A free border keeps its line, and so does the edge of a colour.
 const other=(i,j)=>C&&Math.abs(C[i*4]-C[j*4])+Math.abs(C[i*4+1]-C[j*4+1])+Math.abs(C[i*4+2]-C[j*4+2])>70
 if(C)for(let t=0;t<nt;t++)if(!gone[t])for(let c=0;c<3;c++){const i=I[t*3+c],j=I[t*3+(c+1)%3];if(!other(i,I[t*3+(c+2)%3])||other(i,j))continue;const p=T[t*3+c],q=T[t*3+(c+1)%3],e=p<q?p*n+q:q*n+p;if(sides.get(e)<0)sides.set(e,t)}
 for(const [e,t] of sides)if(t>=0){const q=e%n,p=(e-q)/n,ex=X[q*3]-X[p*3],ey=X[q*3+1]-X[p*3+1],ez=X[q*3+2]-X[p*3+2],a=ey*M[t*3+2]-ez*M[t*3+1],b=ez*M[t*3]-ex*M[t*3+2],c=ex*M[t*3+1]-ey*M[t*3],h=Math.hypot(a,b,c);if(h>1e-12)for(const v of [p,q])plane(v,a/h,b/h,c/h,p)}
 const cost=(a,b,v)=>{const x=X[v*3],y=X[v*3+1],z=X[v*3+2],i=a*10,j=b*10,q=o=>Q[i+o]+Q[j+o];return (x*x*q(0)+y*y*q(4)+z*z*q(7)+q(9)+2*(x*y*q(1)+x*z*q(2)+x*q(3)+y*z*q(5)+y*q(6)+z*q(8)))*Math.min(1,4/(K[a]+K[b]))}
 let least=turn,small=0,loose=-9;const wear=Int32Array.from(I),far=(a,b)=>(X[a*3]-X[b*3])**2+(X[a*3+1]-X[b*3+1])**2+(X[a*3+2]-X[b*3+2])**2,like=(i,v)=>{let best=-1,d=-9;for(const j of same[v]){const s=N[j*3]*N[i*3]+N[j*3+1]*N[i*3+1]+N[j*3+2]*N[i*3+2]-(other(i,j)?3:0);if(s>d){d=s;best=j}}return d>=least?best:-1}   // which corner of the shape each place wears, so that light runs over it as before
 const from=new Int32Array(n+1),list=new Int32Array(nt*3),lock=new Uint8Array(n),out=[]
 const round=most=>{
  from.fill(0);lock.fill(0);for(let t=0;t<nt;t++)if(!gone[t])for(let c=0;c<3;c++)from[T[t*3+c]+1]++;for(let v=0;v<n;v++)from[v+1]+=from[v];const fill=from.slice(0,n);for(let t=0;t<nt;t++)if(!gone[t])for(let c=0;c<3;c++)list[fill[T[t*3+c]]++]=t
  let done=0
  const fits=(a,b)=>{let both=0;if(small<9&&other(same[a][0],same[b][0]))return false;for(let i=from[a];i<from[a+1];i++){const t=list[i];if(gone[t])continue;let p=T[t*3],q=T[t*3+1],r=T[t*3+2];if(p===b||q===b||r===b){both++;continue}if(p===a)p=b;else if(q===a)q=b;else r=b;const h=normal(p,q,r,m);if(!h||m[0]*M[t*3]+m[1]*M[t*3+1]+m[2]*M[t*3+2]<.35)return false;least=far(p,q)>small||far(q,r)>small||far(r,p)>small?turn:loose;let ok=true;if(least>-1)for(let c=0;c<3;c++)if(T[t*3+c]===a&&like(I[t*3+c],b)<0)ok=false;least=turn;if(!ok)return false}return both<=2}
  const fold=(a,b)=>{for(let i=from[a];i<from[a+1];i++){const t=list[i];if(gone[t])continue;let hit=false;for(let c=0;c<3;c++){const v=T[t*3+c];lock[v]=1;if(v===b)hit=true}if(hit){gone[t]=1;left--;continue}for(let c=0;c<3;c++)if(T[t*3+c]===a){T[t*3+c]=b;least=-9;wear[t*3+c]=like(I[t*3+c],b);least=turn}if(normal(T[t*3],T[t*3+1],T[t*3+2],m))M.set(m,t*3)}for(let i=from[b];i<from[b+1];i++)if(!gone[list[i]])for(let c=0;c<3;c++)lock[T[list[i]*3+c]]=1;for(let o=0;o<10;o++)Q[b*10+o]+=Q[a*10+o];K[b]+=K[a];done++}
  for(let t=0;t<nt;t++)for(let c=0;c<3;c++){if(gone[t])break;const a=T[t*3+c],b=T[t*3+(c+1)%3];if(lock[a]||lock[b])continue;const ab=cost(a,b,b),ba=cost(a,b,a);if(ab<=ba){if(ab<most&&fits(a,b))fold(a,b);else if(ba<most&&fits(b,a))fold(b,a)}else if(ba<most&&fits(b,a))fold(b,a);else if(ab<most&&fits(a,b))fold(a,b)}
  return done}
 let was=1e-7
 for(const e of shade?[...tol,shade]:tol){small=shade&&out.length===tol.length?9:turn>.97?0:(e*12)**2;loose=small<9&&e<.005?e<.003?.7:.5:-9;for(let i=1;i<=6;i++)round((was+(e-was)*(i/6)**1.5)**2);for(let i=0;i<12&&round(e*e)>n*.004;i++);was=e
  const o=new Uint32Array(left*3);let w=0
  for(let t=0;t<nt;t++)if(!gone[t])for(let c=0;c<3;c++)o[w++]=wear[t*3+c]
  out.push(o)}
 return out}
if(typeof WorkerGlobalScope!=='undefined'&&self instanceof WorkerGlobalScope)self.onmessage=({data:{id,P,N,I,tol,turn,shade,C}})=>{let out=null;try{out=thin(P,N,I,tol,turn,shade,C)}catch(e){}self.postMessage({id,out},out?out.map(o=>o.buffer):[])}
// The mark by which a shape is known again: triangles, and in millimetres the box, the size of its surface, of what of it one can look through and of what is seen from both sides, its middle
// and its spread. Sums over the surface, so the last digits of another browser's sine change nothing, but a hole, a bump or a moved bolt does. `list`: [{P, I or null, clear, both}].
export function print(list){
 let n=0,area=0,clear=0,two=0,x0=9,y0=9,z0=9,x1=-9,y1=-9,z1=-9,cx=0,cy=0,cz=0,xx=0,yy=0,zz=0,xy=0,yz=0,zx=0
 const reach=(x,y,z)=>{if(x<x0)x0=x;if(x>x1)x1=x;if(y<y0)y0=y;if(y>y1)y1=y;if(z<z0)z0=z;if(z>z1)z1=z}
 for(const {P,I,clear:see,both} of list){const m=I?I.length:P.length/3;n+=m/3
  for(let i=0;i<m;i+=3){const a=(I?I[i]:i)*3,b=(I?I[i+1]:i+1)*3,c=(I?I[i+2]:i+2)*3,ax=P[a],ay=P[a+1],az=P[a+2],bx=P[b],by=P[b+1],bz=P[b+2],dx=P[c],dy=P[c+1],dz=P[c+2]
   reach(ax,ay,az);reach(bx,by,bz);reach(dx,dy,dz);const ux=bx-ax,uy=by-ay,uz=bz-az,vx=dx-ax,vy=dy-ay,vz=dz-az,nx=uy*vz-uz*vy,ny=uz*vx-ux*vz,nz=ux*vy-uy*vx,w=Math.sqrt(nx*nx+ny*ny+nz*nz)/2,x=(ax+bx+dx)/3,y=(ay+by+dy)/3,z=(az+bz+dz)/3
   area+=w;if(see)clear+=w;if(both)two+=w;cx+=x*w;cy+=y*w;cz+=z*w;xx+=x*x*w;yy+=y*y*w;zz+=z*z*w;xy+=x*y*w;yz+=y*z*w;zx+=z*x*w}}
 const mm=x=>Math.round(x*1e4)/10,A=area||1,root=x=>mm(Math.sign(x)*Math.sqrt(Math.abs(x)/A));return [n,...[x0,y0,z0,x1,y1,z1,Math.sqrt(area),Math.sqrt(clear),Math.sqrt(two),cx/A,cy/A,cz/A].map(mm),...[xx,yy,zz,xy,yz,zx].map(root)]}
// A line of hidden.json is that mark, the place and the turn (in thousandths) of the part, and its place in the catalogue. Is it the same part in the same place? A
// millimetre is allowed, and five for the roots of the mixed products, which grow out of small sums; to a part in the game (`live`) its settings may do a little more.
export const alike=(a,b,live=false)=>!!a&&!!b&&a[0]===b[0]&&a.length===b.length&&a.every((x,i)=>Math.abs(x-b[i])<=(i>15&&i<19?5:live&&i>18&&i<22?25:live&&i>21&&i<26?60:1))
