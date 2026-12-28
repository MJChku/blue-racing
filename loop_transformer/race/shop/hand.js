// The mechanic's gloved hands: lengths and joints as in physics/grasp.hpp, how a hand closes round a thing, and the bones that move the skin. The skin itself comes
// from tools/shop/glove.mjs. Frame of a hand: origin in the middle of the palm, y to the fingers, z out of the palm, x to the thumb of the right hand; the left hand
// is its mirror. Metres, radians, quaternions w x y z.
export const PALM=.014,WRIST=.058,UPPER=.300,FORE=.270
export const FINGERS=[[[.030,-.022,.010],[.044,.033,.028],.0115],[[.031,.044,0],[.045,.027,.023],.0098],[[.010,.048,0],[.050,.031,.024],.0100],[[-.011,.045,0],[.046,.029,.024],.0096],[[-.031,.038,0],[.036,.022,.021],.0086]]
const {hypot,min,max,cos,sin}=Math
const unit=v=>{const l=hypot(...v)||1;return v.map(x=>x/l)},dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],mix=(a,b,t)=>a.map((x,i)=>x+(b[i]-x)*t)
// Direction of a finger, the way it closes, and the axis of its joints. The thumb turns at its root by `across`: -1 flat beside the palm, 0 half
// raised, 1 opposite to the fingers.
// `spread` turns the fingers apart, 1 being .20 rad from one to the next.
const THUMB=[[unit([.62,.66,.42]),unit([-.80,.10,.60])],[unit([.40,.36,.84]),unit([-.75,.62,-.10])]],APART=[0,-.20,0,.20,.40],SLANT=[0,.06,0,-.05,-.12]
export function frame(k,across=0,spread=0){
 let along,o;if(k){const s=APART[k]*spread;along=unit([SLANT[k],1,0]);along=[along[0]*cos(s)-along[1]*sin(s),along[0]*sin(s)+along[1]*cos(s),0];o=[0,0,1]}else{along=unit(mix(THUMB[0][0],THUMB[1][0],across));o=unit(mix(THUMB[0][1],THUMB[1][1],across))}
 const d=dot(o,along),over=unit(o.map((x,i)=>x-along[i]*d));return [along,over,cross(along,over)]}
const chain=([along,over,axis],k,bend)=>{const [base,l]=FINGERS[k],p=[base],d=[];let a=0;for(let j=0;j<3;j++){a+=bend[j];const u=along.map((x,i)=>x*cos(a)+over[i]*sin(a));d.push([u,axis,cross(axis,u)]);p.push(p[j].map((x,i)=>x+u[i]*l[j]))}return {p,d}}
// Knuckle, two joints and tip of finger k of a right hand; `full` with the frames of its bones: along, axis, pad.
export const bones=(k,bend,across=0,spread=0,full=false)=>{const c=chain(frame(k,across,spread),k,bend);return full?c:c.p}

// ---------- closing ----------
// How far the joints go: a fist, a flat hand that lies on something, and the thumb.
export const LIMIT={fist:[1.45,1.70,1.10],flat:[.60,.50,.35],thumb:[.95,.75,.90]}
const OFF=[-.45,-.12,-.05]                                   // the thumb opens this far before it closes
function close(k,gap,top,most,across,spread,from=[0,0,0]){
 const stop=[0,0,0],r=FINGERS[k][2];let b=from,touch=-1;for(let c=0;c<=most&&!(stop[0]&&stop[1]&&stop[2]);c+=.02){const n=b.map((x,j)=>stop[j]?x:from[j]+(top[j]-from[j])*c),p=bones(k,n,across,spread);let hit=-1;for(let j=0;j<3;j++)for(const t of [.35,.7,1])if(gap(p[j].map((x,i)=>x+(p[j+1][i]-x)*t))<r-.0015)hit=j
  if(hit>=0){touch=max(touch,hit);for(let j=0;j<=hit;j++)stop[j]=1;continue}b=n}
 return {b,touch}}
const lanes=(k,b,across,spread)=>{const p=bones(k,b,across,spread);return [0,1,2].map(j=>[p[j],p[j+1],FINGERS[k][2]])}
const beside=(gap,seg)=>q=>{let g=gap(q);for(const [a,b,r] of seg){const u=[b[0]-a[0],b[1]-a[1],b[2]-a[2]],v=[q[0]-a[0],q[1]-a[1],q[2]-a[2]],t=max(0,min(1,dot(u,v)/dot(u,u)));g=min(g,hypot(v[0]-u[0]*t,v[1]-u[1]*t,v[2]-u[2]*t)-r)}return g}
// Fingers without work hang curled, the little one most; they open as far as something is in the way.
const IDLE=[null,[.34,.52,.28],[.48,.72,.38],[.64,.90,.46],[.80,1.00,.50]]
const rest=(k,gap,spread)=>{const free=b=>{const p=bones(k,b,0,spread);return [0,1,2].every(j=>[.35,.7,1].every(t=>gap(p[j].map((x,i)=>x+(p[j+1][i]-x)*t))>FINGERS[k][2]-.0005))};for(const c of [1,.85,.7,.55,.4,.2])if(free(IDLE[k].map(x=>x*c)))return IDLE[k].map(x=>x*c);return IDLE[k].map(x=>x*.1)}
// The numbers of a hand that closes round something: `gap` is the distance of a point in the hand's frame to it. The fingers come first, joint after joint. The thumb
// then looks for the bends and the way across the palm that lay its pad on the first two fingers or on the thing.
// Or its pad goes to the place `push`, such as the wheel of a caliper. Seventeen numbers: three for each finger, then `across` and `spread`.
export function closeRound(gap,most=1,{way='fist',spread=0,thumb=null,open=OFF,push=null}={}){
 const out=[],seg=[];for(let k=1;k<5;k++){out[k]=close(k,gap,LIMIT[way],most,0,spread).b;seg.push(...lanes(k,out[k],0,spread))}
 const near=beside(gap,seg);if(push){const [b,across]=reach(0,near,push,WAYS,0,true);return [...b,...out.slice(1).flat(),across,spread]}
 if(way!=='fist'||thumb!==null){const across=thumb??0;out[0]=close(0,near,LIMIT.thumb,most,across,0,open).b;return [...out.flat(),across,spread]}
 // The pad lies down on the first or second finger, or on the thing if that is in between.
 let best=1e9,across=0;for(const k of [1,2])for(const j of [1,2]){const p=bones(k,out[k],0,spread),m=p[j].map((x,i)=>(x+p[j+1][i])/2),[b,a]=reach(0,near,m,WAYS),q=bones(0,b,a),tip=q[2].map((x,i)=>x+(q[3][i]-x)*.85),c=Math.abs(near(tip)-FINGERS[0][2])+.15*hypot(...tip.map((x,i)=>x-m[i]))+.004*(k-1)+.006*max(0,-b[0]);if(c<best){best=c;out[0]=b;across=a}}
 return [...out.flat(),across,spread]}
// The bends that bring the pad of finger k onto the thing beside `middle`, without a bone going through it; `ways`: how far the thumb may go across. With `there` the
// place itself counts and not the thing around it. Gives [bends, across].
function reach(k,gap,middle,ways=[0],spread=0,there=false){
 const r=FINGERS[k][2],top=k?[1.5,.9]:[1.1,1.25],low=k?[-.1,0]:[-.55,-.1];let best=1e9,at=null,across=0,wide=[.28,.25],m=[k?.7:.2,.5],list=ways
 const cost=(b,a)=>{const {p,d}=bones(k,b,a,spread,true),pad=d[2][2],tip=p[2].map((x,i)=>x+(p[3][i]-x)*.85),g=gap(tip),t=g-r;const off=hypot(...tip.map((x,i)=>x-middle[i]));let c=there?3*max(0,off-r-.004):2*Math.abs(t)+.25*off;if(t<0)c-=3*t
  for(let j=0;j<3;j++)for(const u of [.4,.8,1]){const e=gap(p[j].map((x,i)=>x+(p[j+1][i]-x)*u))-r+.0008;if(e<0)c-=4*e}
  // The pad looks at the thing: a step towards it brings the skin nearer by as much.
  return c+.012*(1+(gap(tip.map((x,i)=>x+pad[i]*.004))-g)/.004)+.0012*b.reduce((s,x)=>s+x*x,0)}
 for(let round=0;round<5;round++){let mm=m,aa=across;for(const a of list)for(let i=-3;i<=3;i++)for(let j=-3;j<=3;j++){const x=max(low[0],min(top[0],m[0]+i*wide[0])),u=max(low[1],min(top[1],m[1]+j*wide[1])),b=k?[x,1.6*u,.75*u]:[x,.75*u,.9*u],c=cost(b,a);if(c<best){best=c;at=b;mm=[x,u];aa=a}}
  m=mm;across=aa;if(!k)list=[-1,0,1].map(s=>max(0,min(1,aa+s*.12/(round+1))));wide=wide.map(x=>x*.42)}
 return [at,across]}
const WAYS=[0,.2,.4,.6,.8,1]
// The numbers of a hand that holds something small with the pads of thumb and fingers; `middle` is where. Fingers that are not in `only` hang loosely.
export function pinch(gap,middle,{only=[1,2],spread=0}={}){
 const out=[],seg=[];for(let k=1;k<5;k++){out[k]=only.includes(k)?reach(k,gap,middle,[0],spread)[0]:rest(k,gap,spread);seg.push(...lanes(k,out[k],0,spread))}
 const [b,across]=reach(0,beside(gap,seg),middle,WAYS.slice(1));out[0]=b;return [...out.flat(),across,spread]}

// ---------- the skin and its bones ----------
// It was made with the fingers spread and a little bent, so that they do not grow together, and the thumb half way across.
const REST=[[.10,.14,.12],[.10,.16,.12],[.10,.16,.12],[.10,.16,.12],[.10,.16,.12]],MIDWAY=.4,WIDE=1.0
export const MADE=FINGERS.map((_,k)=>chain(frame(k,MIDWAY,WIDE),k,REST[k]))
// Bones by number: 0 palm, 1 forearm, 2 wrist, then for each finger three bones and three joints; a joint is half way between the bones beside it.
export const COUNT=33,B=(k,j)=>3+k*6+j,J=(k,j)=>6+k*6+j
// One skin after the other from the file of tools/shop/glove.mjs: places, normals and leather edge, bones, shares, triangles.
export function skins(buffer){const v=new DataView(buffer),out=[];let o=0;while(o+8<=buffer.byteLength){const n=v.getUint32(o,true),t=v.getUint32(o+4,true);o+=8;const p=new Float32Array(n*3);for(let i=0;i<n*3;i++,o+=2)p[i]=v.getInt16(o,true)*6e-6
  const u=new Uint8Array(buffer,o,n*4),N=new Int8Array(n*4),l=new Uint8Array(n*4);for(let i=0;i<n;i++){N.set([u[i*4]<<24>>24,u[i*4+1]<<24>>24,u[i*4+2]<<24>>24,0],i*4);l.set([u[i*4+3],240,50,128],i*4)}o+=n*4
  const b=new Uint8Array(buffer.slice(o,o+=n*4)),w=new Uint8Array(buffer.slice(o,o+=n*4)),i=new Uint16Array(buffer.slice(o,o+=t*6));out.push({p,n:N,l,b,w,i})}return out}
// Matrices of the bones, column by column as three.js wants them, from the numbers of closeRound (fifteen are enough). `wrist` is the forearm seen from the hand: w x y z.
const turnOf=(A,D)=>{const m=[];for(let i=0;i<3;i++)for(let j=0;j<3;j++)m.push(A[0][i]*D[0][j]+A[1][i]*D[1][j]+A[2][i]*D[2][j]);return m}      // brings frame D onto frame A
const set=(o,i,m,p,q)=>{for(let c=0;c<3;c++)for(let r=0;r<3;r++)o[i*16+c*4+r]=m[r*3+c];for(let r=0;r<3;r++)o[i*16+12+r]=p[r]-m[r*3]*q[0]-m[r*3+1]*q[1]-m[r*3+2]*q[2];o[i*16+3]=o[i*16+7]=o[i*16+11]=0;o[i*16+15]=1}
export const spin=([w,x,y,z])=>[1-2*(y*y+z*z),2*(x*y-w*z),2*(x*z+w*y),2*(x*y+w*z),1-2*(x*x+z*z),2*(y*z-w*x),2*(x*z-w*y),2*(y*z+w*x),1-2*(x*x+y*y)]
export const half=([w,x,y,z])=>{if(w<0){w=-w;x=-x;y=-y;z=-z}const l=hypot(w+1,x,y,z);return [(w+1)/l,x/l,y/l,z/l]}
// Half way between two turns, both given as matrices row by row.
const between=(a,b)=>{const m=[];for(let i=0;i<3;i++)for(let j=0;j<3;j++)m.push(b[i*3]*a[j*3]+b[i*3+1]*a[j*3+1]+b[i*3+2]*a[j*3+2]);const c=max(-1,min(1,(m[0]+m[4]+m[8]-1)/2)),w=Math.sqrt((1+c)/2),s=w>1e-4?1/(4*w):0,h=spin(half([w,(m[7]-m[5])*s,(m[2]-m[6])*s,(m[3]-m[1])*s])),o=[];for(let i=0;i<3;i++)for(let j=0;j<3;j++)o.push(h[i*3]*a[j]+h[i*3+1]*a[3+j]+h[i*3+2]*a[6+j]);return o}
const ID=[1,0,0,0,1,0,0,0,1],AT=[0,-WRIST,0]
export function pose(bend,wrist=[1,0,0,0],o=new Float32Array(COUNT*16)){
 set(o,0,ID,AT,AT);set(o,1,spin(wrist),AT,AT);set(o,2,spin(half(wrist)),AT,AT)
 for(let k=0;k<5;k++){const {p,d}=chain(frame(k,bend[15]||0,bend[16]||0),k,[bend[k*3]||0,bend[k*3+1]||0,bend[k*3+2]||0]),M=MADE[k];let last=ID
  for(let j=0;j<3;j++){const m=turnOf(d[j],M.d[j]);set(o,B(k,j),m,p[j],M.p[j]);set(o,J(k,j),between(last,m),p[j],M.p[j]);last=m}}
 return o}

// ---------- cloth round a limb with two bones, as tools/shop/cloth.cpp found its folds at some angles of the joint ----------
// y runs along the limb away from the hand, z is the side to which the joint bends; the lower end of the limb is at 0. `every` leaves out rows and threads.
export class Cloth{
 constructor(buffer,joint,wide,every=1){
  const v=new DataView(buffer);let o=0;const u=()=>v.getInt16((o+=2)-2,true),R=u(),C=u(),A=u();const ease=x=>{x=max(0,min(1,x));return x*x*(3-2*x)};this.angles=Array.from({length:A},()=>u()*Math.PI/180);const s=Array.from({length:R},()=>u()*1e-4),unit=s[R-1]>.6?3e-5:2e-5
  const rows=[],cols=[];for(let i=0;i<R-1;i+=every)rows.push(i);rows.push(R-1);for(let j=0;j<C;j+=every)cols.push(j);cols.push(C)
  const n=this.n=(rows.length+2)*cols.length,all=[-2,-1,...rows];this.at=this.angles.map((_,k)=>{const p=new Float32Array(n*3),N=new Float32Array(n*3),b=o+k*R*C*9;let q=0
   for(const r of all)for(const c of cols){const i=Math.max(0,r)*C+c%C;for(let a=0;a<3;a++){p[q+a]=v.getInt16(b+(i*3+a)*2,true)*unit;N[q+a]=-v.getInt8(b+R*C*6+i*3+a)/127}
    if(r<0){const l=hypot(p[q],p[q+2]);p[q]*=1-.0022/l*(r===-1?1:2);p[q+2]*=1-.0022/l*(r===-1?1:2);p[q+1]+=r===-2?.016:0;if(r===-2){N[q]*=-1;N[q+2]*=-1}else{N[q]=N[q+2]=0;N[q+1]=-1}}q+=3}
   // The upper end lies smooth and goes under the cloth of the body, so that no cut edge is seen.
   {const m=cols.length,end=s[R-1];for(let k=2;k<all.length;k++){const y=s[all[k]],t=ease((y-end+.125)/.07),d=ease((y-end+.040)/.040);if(!t)continue;let r=0;for(let j=0;j+1<m;j++)r+=hypot(p[(k*m+j)*3],p[(k*m+j)*3+2])/(m-1);for(let j=0;j<m;j++){const i=(k*m+j)*3,l=hypot(p[i],p[i+2]),u=p[i]/l,v=p[i+2]/l,w=(l+(r-l)*t)*(1-.20*d);p[i]=u*w;p[i+2]=v*w;const a=N[i]+(u-N[i])*t,b=N[i+1]*(1-t),c=N[i+2]+(v-N[i+2])*t,n=hypot(a,b,c);N[i]=a/n;N[i+1]=b/n;N[i+2]=c/n}}}
   return [p,N]})
  this.place=new Float32Array(n*2);this.b=new Uint8Array(n*4);this.w=new Uint8Array(n*4);let q=0
  for(const r of all)for(const c of cols){const y=s[max(0,r)],t=max(-1,min(1,(y-joint)/wide)),off=Math.round(ease(-t)*255),on=Math.round(ease(t)*255);this.place.set([c/C,y-s[0]],q*2);this.b.set([0,1,2,0],q*4);this.w.set([off,255-off-on,on,0],q*4);q++}
  const m=cols.length,t=[];for(let i=0;i+1<all.length;i++)for(let j=0;j+1<m;j++){const a=i*m+j,d=a+m;t.push(a,a+1,d,a+1,d+1,d)}this.i=new Uint16Array(t);this.across=m;this.first=t.filter((_,k)=>k%6===0);this.p=new Float32Array(n*3);this.N=new Float32Array(n*3);this.angle=NaN}
 // The cloth for this angle; says whether anything changed.
 bend(a){if(Math.abs(a-this.angle)<.004)return false;this.angle=a;const l=this.angles;let k=0;while(k<l.length-2&&a>l[k+1])k++;const t=max(0,min(1,(a-l[k])/(l[k+1]-l[k]))),[p,n]=this.at[k],[q,m]=this.at[k+1];for(let i=0;i<p.length;i++){this.p[i]=p[i]+(q[i]-p[i])*t;this.N[i]=n[i]+(m[i]-n[i])*t}this.cut();return true}
 // Every square is cut along the fold and not across it, otherwise the light on a slanting fold looks like the teeth of a saw.
 cut(){const N=this.N,I=this.i,d=(a,b)=>N[a*3]*N[b*3]+N[a*3+1]*N[b*3+1]+N[a*3+2]*N[b*3+2],m=this.across;for(let k=0,q=0;k<I.length;k+=6,q++){const a=this.first[q],b=a+m,c=a+1,e=b+1,on=d(a,e)>d(b,c);I[k]=a;I[k+1]=on?e:c;I[k+2]=b;I[k+3]=on?a:c;I[k+4]=on?c:e;I[k+5]=on?e:b}}}
