// Solid shapes for tools, room and mechanic, as plain arrays. Nothing here needs a browser: the light of the room is worked out from the same arrays.
// Metres. Every corner carries a colour and a finish, so a whole workshop is drawn with one material (skin.js).
import {ShapeUtils,Vector2} from '../assets/three.js'
const TAU=Math.PI*2,clamp=(x,a,b)=>Math.max(a,Math.min(b,x))
// Colour as seen, how much metal, how rough, how much wear shows in it.
export const FINISH={
 chrome:['#d3d7db',1,.20,.35],satin:['#b9bec4',1,.36,.45],steel:['#8e949a',1,.42,.6],forged:['#5d6268',.95,.5,.7],black:['#2b2e32',.85,.44,.5],
 rubber:['#1b1d20',0,.82,.5],mat:['#2b2f34',0,.86,.6,.15],grip:['#24272b',0,.66,.4],blue:['#1f5fe0',0,.42,.3],bluegrip:['#1d57cc',0,.6,.4],red:['#c0281f',0,.42,.4],orange:['#e8731a',0,.5,.3],yellow:['#efb912',0,.45,.4],
 green:['#2f8f4e',0,.45,.3],white:['#eceef0',0,.5,.25],wall:['#e4e7ea',0,.8,.3],dark:['#30363e',.1,.5,.4],coat:['#4b5560',.1,.46,.4],grey:['#8b939b',.1,.5,.4],light:['#c9ced3',.1,.5,.35],
 zinc:['#a9afb5',.95,.46,.7],wood:['#c79a63',0,.5,.8,.3],ash:['#d9b988',0,.5,.6],card:['#b98f5f',0,.86,.6],brass:['#c9a24a',1,.32,.5],copper:['#b9714a',1,.35,.5],foam:['#23262b',0,.95,.3],foamblue:['#2160d8',0,.92,.2],
 screen:['#b9c7a6',0,.25,.1],glass:['#9fb4c2',.1,.08,.1],leather:['#7d5a3c',0,.75,.7],cloth:['#b8322a',0,.95,.6],paper:['#f4f4f0',0,.85,.1],lamp:['#ffffff',0,.5,0,1],cast:['#777d83',.7,.62,.9],bore:['#15171a',.3,.8,.2]}
const hex=c=>[1,3,5].map(i=>parseInt(c.slice(i,i+2),16))

// Everything built inside `coarse` is made for slow computers: half the sides on what is round, no bevels, no small letters. Forms that need no more than a glance
// (`mesh`: the room) leave out bevels under 2.5 mm in any case.
let low=false
export function coarse(f){const old=low;low=true;try{return f()}finally{low=old}}
const sides=(n,least=6)=>low?Math.max(Math.min(n,least),Math.ceil(n/2)):n

export class Form{
 constructor(mesh=0){this.mesh=mesh;this.p=[];this.n=[];this.c=[];this.l=[];this.i=[];this.m=[[1,0,0,0,1,0,0,0,1,0,0,0]];this.is('steel')}
 // The finish of what comes next. A second colour takes the place of its own.
 is(name,colour){const f=FINISH[name];if(!f)throw Error('No finish '+name);this.tint=[...hex(colour||f[0]),255];this.look=[f[1]*255|0,f[2]*255|0,f[3]*255|0,(f[4]||0)*255|0];return this}
 // Everything drawn in `f` is moved by `at` and turned by Euler angles XYZ.
 in(at,turn,f){
  const [a,b,c]=turn||[0,0,0],A=Math.cos(a),D=Math.sin(a),B=Math.cos(b),E=Math.sin(b),C=Math.cos(c),F=Math.sin(c)
  const r=[B*C,-B*F,E,A*F+D*E*C,A*C-D*E*F,-D*B,D*F-A*E*C,D*C+A*E*F,A*B],o=this.m.at(-1),m=[]
  for(let i=0;i<3;i++)for(let j=0;j<3;j++)m[i*3+j]=o[i*3]*r[j]+o[i*3+1]*r[3+j]+o[i*3+2]*r[6+j]
  for(let i=0;i<3;i++)m[9+i]=o[i*3]*at[0]+o[i*3+1]*at[1]+o[i*3+2]*at[2]+o[9+i]
  this.m.push(m);f(this);this.m.pop();return this}
 // Triangles as a row of points. Corners flatter than `crease` degrees are smooth, larger faces lead.
 faces(t,crease=40){
  const k=t.length/9,fn=new Float64Array(k*3),fa=new Float64Array(k),lim=Math.cos(crease*Math.PI/180),at=new Map(),q=x=>Math.round(x*4e4)+65536
  for(let f=0;f<k;f++){const o=f*9,ux=t[o+3]-t[o],uy=t[o+4]-t[o+1],uz=t[o+5]-t[o+2],vx=t[o+6]-t[o],vy=t[o+7]-t[o+1],vz=t[o+8]-t[o+2],x=uy*vz-uz*vy,y=uz*vx-ux*vz,z=ux*vy-uy*vx,a=Math.hypot(x,y,z)
   fa[f]=a;if(a<1e-14)continue;fn[f*3]=x/a;fn[f*3+1]=y/a;fn[f*3+2]=z/a
   for(let j=0;j<3;j++){const key=(q(t[o+j*3])*131072+q(t[o+j*3+1]))*131072+q(t[o+j*3+2]);const l=at.get(key);if(l)l.push(f*3+j);else at.set(key,[f*3+j])}}
  const m=this.m.at(-1),id=new Int32Array(k*3).fill(-1)
  for(const l of at.values()){const made=[]
   for(const v of l){const f=v/3|0;let x=0,y=0,z=0;for(const w of l){const g=w/3|0;if(fn[f*3]*fn[g*3]+fn[f*3+1]*fn[g*3+1]+fn[f*3+2]*fn[g*3+2]>lim){x+=fn[g*3]*fa[g];y+=fn[g*3+1]*fa[g];z+=fn[g*3+2]*fa[g]}}
    const s=Math.hypot(x,y,z)||1;x/=s;y/=s;z/=s;let e=made.find(e=>e[1]*x+e[2]*y+e[3]*z> .99)
    if(!e){const X=t[v*3],Y=t[v*3+1],Z=t[v*3+2];e=[this.p.length/3,x,y,z];made.push(e)
     this.p.push(m[0]*X+m[1]*Y+m[2]*Z+m[9],m[3]*X+m[4]*Y+m[5]*Z+m[10],m[6]*X+m[7]*Y+m[8]*Z+m[11]);this.n.push(m[0]*x+m[1]*y+m[2]*z,m[3]*x+m[4]*y+m[5]*z,m[6]*x+m[7]*y+m[8]*z);this.c.push(...this.tint);this.l.push(...this.look)}
    id[v]=e[0]}}
  for(let f=0;f<k;f++)if(fa[f]>=1e-14&&id[f*3]!==id[f*3+1]&&id[f*3+1]!==id[f*3+2]&&id[f*3]!==id[f*3+2])this.i.push(id[f*3],id[f*3+1],id[f*3+2])
  return this}
 // A box with narrow bevels.
 box(w,h,d,at=[0,0,0],r=.12*Math.min(w,h,d)){
  r=Math.min(r,.49*Math.min(w,h,d));if(low?r<.012:this.mesh&&r<.0025)r=0;const x=w/2,y=h/2,z=d/2,t=[],v=(sx,sy,sz,k)=>[at[0]+sx*(x-(k===0?0:r)),at[1]+sy*(y-(k===1?0:r)),at[2]+sz*(z-(k===2?0:r))]
  // Faces longer than `mesh` are cut, so that light and shade can change along them.
  const put=(a,b,c,e,n)=>{const ux=b[0]-a[0],uy=b[1]-a[1],uz=b[2]-a[2],vx=c[0]-a[0],vy=c[1]-a[1],vz=c[2]-a[2],s=(uy*vz-uz*vy)*n[0]+(uz*vx-ux*vz)*n[1]+(ux*vy-uy*vx)*n[2];s>0?t.push(...a,...b,...c,...a,...c,...e):t.push(...a,...c,...b,...a,...e,...c)}
  const quad=(a,b,c,e,n)=>{const far=(p,q)=>Math.hypot(q[0]-p[0],q[1]-p[1],q[2]-p[2]),cut=l=>this.mesh&&l>this.mesh*1.6?Math.ceil(l/this.mesh/(low?1.6:1)):1,i=cut(far(a,b)),j=cut(far(a,e));if(i*j===1)return put(a,b,c,e,n)
   const mix=(p,q,t)=>p.map((x,k)=>x+(q[k]-x)*t),at=(u,v)=>mix(mix(a,b,u),mix(e,c,u),v);for(let x=0;x<i;x++)for(let y=0;y<j;y++)put(at(x/i,y/j),at((x+1)/i,y/j),at((x+1)/i,(y+1)/j),at(x/i,(y+1)/j),n)}
  for(let k=0;k<3;k++)for(const s of [-1,1]){const f=(a,b)=>{const q=[0,0,0];q[k]=s;q[(k+1)%3]=a;q[(k+2)%3]=b;return v(...q,k)},n=[0,0,0];n[k]=s;quad(f(-1,-1),f(1,-1),f(1,1),f(-1,1),n)}
  if(r>0){for(let k=0;k<3;k++)for(const a of [-1,1])for(const b of [-1,1]){const u=(k+1)%3,w_=(k+2)%3,f=(e,g)=>{const q=[0,0,0];q[k]=e;q[u]=a;q[w_]=b;return v(...q,g)},n=[0,0,0];n[u]=a;n[w_]=b;quad(f(-1,u),f(1,u),f(1,w_),f(-1,w_),n)}
   for(const a of [-1,1])for(const b of [-1,1])for(const c of [-1,1]){const A=v(a,b,c,0),B=v(a,b,c,1),C=v(a,b,c,2);a*b*c>0?t.push(...A,...B,...C):t.push(...A,...C,...B)}}
  // Bevels belong to the faces beside them: the light then runs round the edge.
  return this.faces(t,50)}
 // Rings of `seg` points one above the other along Y, joined to a skin. A ring: [radius or function of the angle, height, x, z]. Ends are closed unless `open`.
 loft(rings,{seg=24,crease=32,open=false,arc=TAU}={}){
  seg=rings.some(q=>typeof q[0]==='function')?sides(seg,12):sides(seg);const t=[],whole=arc>=TAU-1e-6,at=(q,j)=>{const a=j/seg*arc,r=typeof q[0]==='function'?q[0](a):q[0];return [r*Math.sin(a)+(q[2]||0),q[1],r*Math.cos(a)+(q[3]||0)]}
  const g=rings.map(q=>Array.from({length:seg+1},(_,j)=>at(q,whole&&j===seg?0:j)))
  for(let k=0;k+1<g.length;k++)for(let j=0;j<seg;j++){const a=g[k][j],b=g[k][j+1],c=g[k+1][j+1],d=g[k+1][j];t.push(...a,...b,...c,...a,...c,...d)}
  if(!open)for(const [l,up] of [[g[0],false],[g.at(-1),true]]){const c=[0,l[0][1],0];for(const q of l.slice(0,seg)){c[0]+=q[0]/seg;c[2]+=q[2]/seg}for(let j=0;j<seg;j++)up?t.push(...c,...l[j],...l[j+1]):t.push(...c,...l[j+1],...l[j])}
  return this.faces(t,crease)}
 // A bar about Y from height a to b, its ends bevelled.
 round(r,a,b,{seg=20,cham=Math.min(r*.2,(b-a)*.3,.002),top=r,x=0,z=0}={}){if(low)cham=0;if(this.mesh&&r<.012)seg=Math.min(seg,8);const n=this.mesh?Math.ceil((b-a)/this.mesh/1.6):1,l=[];for(let i=0;i<=n;i++)l.push([r+(top-r)*i/n,a+cham+(b-a-2*cham)*i/n,x,z]);return this.loft(cham>0&&!(this.mesh&&cham<.0006)?[[r-cham,a,x,z],...l,[top-cham,b,x,z]]:l,{seg})}
 // A tube about Y: outer and inner radius.
 pipe(r,q,a,b,{seg=24,cham=Math.min((r-q)*.3,.0015),x=0,z=0}={}){if(low)return this.loft([[q,a,x,z],[r,a,x,z],[r,b,x,z],[q,b,x,z],[q,a,x,z]],{seg,open:true});return this.loft([[q,a+cham,x,z],[q+cham,a,x,z],[r-cham,a,x,z],[r,a+cham,x,z],[r,b-cham,x,z],[r-cham,b,x,z],[q+cham,b,x,z],[q,b-cham,x,z],[q,a+cham,x,z]],{seg,open:true})}
 // Between two points.
 bar(a,b,r,o={}){const d=b.map((x,i)=>x-a[i]),l=Math.hypot(...d),u=d.map(x=>x/l);return this.in(a,aim(u),f=>o.inner?f.pipe(r,o.inner,0,l,o):f.round(r,0,l,o))}
 // A bent bar through points; `r` may be a function of the way along it, 0 to 1. `flat` squeezes it across.
 bend(points,r,{seg=12,steps=8,flat=1,crease=50,cap=true,smooth=true}={}){
  seg=sides(seg,5);steps=sides(steps,3);const l=smooth&&points.length>2?spline(points,steps):points,t=[],R=typeof r==='function'?r:()=>r;let len=0;const s=[0];for(let i=1;i<l.length;i++)s.push(len+=Math.hypot(...l[i].map((x,k)=>x-l[i-1][k])))
  let u=null;const rings=l.map((p,i)=>{const a=l[Math.max(0,i-1)],b=l[Math.min(l.length-1,i+1)],d=unit(b.map((x,k)=>x-a[k]));if(!u)u=Math.abs(d[1])<.9?unit(cross(d,[0,1,0])):[1,0,0];u=unit(u.map((x,k)=>x-d[k]*dot(u,d)));const v=cross(d,u),q=R(s[i]/len)
   return Array.from({length:seg+1},(_,j)=>{const e=(j%seg)/seg*TAU,c=Math.cos(e)*q,w=Math.sin(e)*q*flat;return p.map((x,k)=>x+u[k]*c+v[k]*w)})})
  for(let k=0;k+1<rings.length;k++)for(let j=0;j<seg;j++){const a=rings[k][j],b=rings[k][j+1],c=rings[k+1][j+1],d=rings[k+1][j];t.push(...a,...b,...c,...a,...c,...d)}
  if(cap)for(const [k,up] of [[0,false],[rings.length-1,true]])for(let j=0;j<seg;j++)up?t.push(...l[k],...rings[k][j],...rings[k][j+1]):t.push(...l[k],...rings[k][j+1],...rings[k][j])
  return this.faces(t,crease)}
 // An outline in x and z, thick in Y from a to b, with bevelled edges and holes.
 plate(outline,a,b,{bevel=Math.min(.0012,(b-a)*.25),holes=[],crease=32}={}){
  if(low||this.mesh&&bevel<.0006)bevel=0;const area=l=>l.reduce((s,p,i)=>{const q=l[(i+1)%l.length];return s+p[0]*q[1]-q[0]*p[1]},0),t=[]
  const turn=(l,ccw)=>area(l)>0===ccw?l:l.slice().reverse(),shrink=(l,e)=>l.map((p,i)=>{const o=l[(i+l.length-1)%l.length],q=l[(i+1)%l.length],u=unit([p[0]-o[0],p[1]-o[1],0]),v=unit([q[0]-p[0],q[1]-p[1],0]),n=[-(u[1]+v[1]),u[0]+v[0]],s=Math.max(.35,(1+u[0]*v[0]+u[1]*v[1]));return [p[0]+n[0]/s*e,p[1]+n[1]/s*e]})
  const loops=[turn(outline,true),...holes.map(h=>turn(h,false))],inner=bevel?loops.map(l=>shrink(l,bevel)):loops,flat=inner.flat(),tri=ShapeUtils.triangulateShape(inner[0].map(p=>new Vector2(...p)),inner.slice(1).map(h=>h.map(p=>new Vector2(...p))))
  for(const [i,j,k] of tri){const P=flat[i],Q=flat[j],S=flat[k],s=(Q[0]-P[0])*(S[1]-P[1])-(Q[1]-P[1])*(S[0]-P[0]),[q,r]=s>0?[Q,S]:[S,Q];t.push(P[0],b,P[1],r[0],b,r[1],q[0],b,q[1],P[0],a,P[1],q[0],a,q[1],r[0],a,r[1])}
  loops.forEach((l,k)=>{const n=l.length;for(const [A,y,B,z] of bevel?[[inner[k],a,l,a+bevel],[l,a+bevel,l,b-bevel],[l,b-bevel,inner[k],b]]:[[l,a,l,b]])for(let i=0;i<n;i++){const j=(i+1)%n;t.push(A[i][0],y,A[i][1],B[j][0],z,B[j][1],A[j][0],y,A[j][1],A[i][0],y,A[i][1],B[i][0],z,B[i][1],B[j][0],z,B[j][1])}})
  return this.faces(t,crease)}
 ball(r,at=[0,0,0],{seg=16,squash=1}={}){const k=Math.max(4,sides(seg)>>1);return this.in(at,null,f=>f.loft(Array.from({length:k+1},(_,i)=>{const a=(i/k-.5)*Math.PI;return [Math.max(1e-5,Math.cos(a)*r),Math.sin(a)*r*squash]}),{seg,crease:60,open:true}))}
 // Another form, moved.
 add(o,at=[0,0,0],turn){return this.in(at,turn,()=>{const m=this.m.at(-1),b=this.p.length/3;for(let i=0;i<o.p.length;i+=3){const [x,y,z]=[o.p[i],o.p[i+1],o.p[i+2]],[u,v,w]=[o.n[i],o.n[i+1],o.n[i+2]];this.p.push(m[0]*x+m[1]*y+m[2]*z+m[9],m[3]*x+m[4]*y+m[5]*z+m[10],m[6]*x+m[7]*y+m[8]*z+m[11]);this.n.push(m[0]*u+m[1]*v+m[2]*w,m[3]*u+m[4]*v+m[5]*w,m[6]*u+m[7]*v+m[8]*w)}for(const x of o.c)this.c.push(x);for(const x of o.l)this.l.push(x);for(const i of o.i)this.i.push(b+i)})}
 get triangles(){return this.i.length/3}
}
// Letters as strokes on a grid of 4 by 6, for sizes and scales that stay sharp from near.
const STROKES={0:'10 30 41 45 36 16 05 01 10',1:'02 20 26,06 46',2:'01 10 30 41 42 06 46',3:'01 10 30 41 42 33 44 45 36 16 05,33 13',4:'36 30 04 44',5:'40 00 03 32 43 45 36 16 05',6:'40 20 02 05 16 36 45 44 33 13 04',7:'00 40 16',8:'10 30 41 42 33 13 02 01 10,13 04 05 16 36 45 44 33',9:'06 26 44 41 30 10 01 02 13 33 42',
 '.':'25 26','/':'06 40','-':'13 33',',':'25 16','+':'21 25,03 43',x:'02 46,06 42',m:'06 02,03 12 22 26,23 32 42 46',n:'06 02,03 12 32 43 46',
 A:'06 20 46,14 34',B:'00 06 36 45 44 33 03,33 42 41 30 00',C:'41 30 10 01 05 16 36 45',D:'00 06 26 45 41 20 00',E:'40 00 06 46,03 33',F:'40 00 06,03 33',G:'41 30 10 01 05 16 36 45 43 23',H:'00 06,40 46,03 43',I:'20 26',J:'40 45 36 16 05',K:'00 06,40 03 46',L:'00 06 46',M:'06 00 23 40 46',N:'06 00 46 40',O:'10 30 41 45 36 16 05 01 10',P:'06 00 30 41 42 33 03',Q:'10 30 41 45 36 16 05 01 10,24 46',R:'06 00 30 41 42 33 03,23 46',S:'41 30 10 01 02 13 33 44 45 36 16 05',T:'00 40,20 26',U:'00 05 16 36 45 40',V:'00 26 40',W:'00 16 23 36 40',X:'00 46,06 40',Y:'00 23 40,23 26',Z:'00 40 06 46'}
Form.prototype.text=function(s,high,{weight=.13,align=.5}={}){           // flat on Y=0, read from above with -Z up, about the origin
 if(low&&high<.02)return this;const g=high/6,w=high*weight/2,wide=[...s].length*5.6*g-1.6*g,t=[];let x=-wide*align
 for(const ch of s){for(const line of (STROKES[ch]||'').split(',')){const p=line.split(' ').filter(q=>q.length===2).map(q=>[x+(+q[0])*g,(+q[1]-3)*g]);for(let i=0;i+1<p.length;i++){const [a,b]=[p[i],p[i+1]],l=Math.hypot(b[0]-a[0],b[1]-a[1])||1,u=[(b[0]-a[0])/l*w,(b[1]-a[1])/l*w],n=[-u[1],u[0]],q=[[a[0]-u[0]*.6+n[0],0,a[1]-u[1]*.6+n[1]],[b[0]+u[0]*.6+n[0],0,b[1]+u[1]*.6+n[1]],[b[0]+u[0]*.6-n[0],0,b[1]+u[1]*.6-n[1]],[a[0]-u[0]*.6-n[0],0,a[1]-u[1]*.6-n[1]]];t.push(...q[0],...q[1],...q[2],...q[0],...q[2],...q[3])}}x+=5.6*g}
 return this.faces(t,5)}
// Marks of a scale along X: `count` steps of `step`, every fifth and tenth longer.
Form.prototype.ticks=function(count,step,long,{weight=.12*step,every=5}={}){const t=[];for(let i=0;i<=count;i+=low?every:1){const x=i*step,h=long*(i%10===0?1:i%every===0?.78:.55),w=weight/2;t.push(x-w,0,0,x-w,0,-h,x+w,0,-h,x-w,0,0,x+w,0,-h,x+w,0,0)}for(let i=0;i<t.length;i+=9){const n=(t[i+5]-t[i+2])*(t[i+6]-t[i])-(t[i+3]-t[i])*(t[i+8]-t[i+2]);if(n<0)for(let k=0;k<3;k++)[t[i+3+k],t[i+6+k]]=[t[i+6+k],t[i+3+k]]}return this.faces(t,5)}
export const unit=a=>{const l=Math.hypot(...a)||1;return a.map(x=>x/l)},dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
// Euler angles that turn Y to `u`.
export function aim(u){const c=Math.atan2(-u[0],Math.hypot(u[1],u[2])),a=Math.atan2(u[2],u[1]);return [a,0,c]}
function spline(p,n){
 const out=[],q=[p[0].map((x,k)=>2*x-p[1][k]),...p,p.at(-1).map((x,k)=>2*x-p.at(-2)[k])]
 for(let i=1;i<q.length-2;i++){const [a,b,c,d]=[q[i-1],q[i],q[i+1],q[i+2]];for(let j=0;j<n;j++){const t=j/n;out.push(b.map((_,k)=>.5*(2*b[k]+(c[k]-a[k])*t+(2*a[k]-5*b[k]+4*c[k]-d[k])*t*t+(3*b[k]-a[k]-3*c[k]+d[k])*t*t*t)))}}
 out.push(p.at(-1));return out}
// Radius of a regular shape at an angle, for loft: across its flats.
export const flats=(n,across,turn=0)=>a=>{const s=TAU/n,b=((a+turn)%s+s)%s-s/2;return across/2/Math.cos(b)}
// Six rounded lobes (Torx), across the outside.
export const lobes=(outer,inner,n=6)=>a=>{const m=(outer+inner)/4,e=(outer-inner)/4;return m+e*Math.cos(n*a)}
export const circle=(r,n=24,x=0,y=0,from=0,to=TAU)=>{n=sides(n,8);return Array.from({length:to-from>=TAU-1e-6?n:n+1},(_,i)=>{const a=from+(to-from)*i/n;return [x+Math.cos(a)*r,y+Math.sin(a)*r]})}
