// The skeleton of the mechanic: named joints, what they may do, and how a pose of the engine becomes the place of every bone. Numbers only; figure.js draws it.
// He stands at 0, looks along +z, y is up, x to his left. Lengths of a man of 1.75 m in boots (DIN 33402-2, 50th percentile). Angles in degrees, metres elsewhere.
const {hypot,sin,cos,min,max,abs,sqrt,atan2,acos,PI}=Math,clamp=(x,a,b)=>max(a,min(b,x)),mix=(a,b,t)=>a+(b-a)*t,ease=x=>{x=clamp(x,0,1);return x*x*(3-2*x)}
export const THIGH=.445,SHIN=.435,UPPER=.300,FORE=.270,WRIST=.058,SHOULDER=.19,HIP=.092,ANKLE=.075,STRIDE=.68,CREEPER=.255
// parent, place when he stands with hanging arms, and the limits: bend (forward, or the way the joint folds), side, turn.
export const JOINTS={
 pelvis:[null,[0,.93,0]],waist:['pelvis',[0,1.06,-.005],{bend:[-15,40],side:[-15,15],turn:[-10,10]}],chest:['waist',[0,1.20,-.01],{bend:[-15,40],side:[-15,15],turn:[-25,25]}],
 neck:['chest',[0,1.455,-.02],{bend:[-30,30],side:[-20,20],turn:[-35,35]}],head:['neck',[0,1.565,-.01],{bend:[-30,30],side:[-20,20],turn:[-35,35]}],
 ...Object.fromEntries([['right',-1],['left',1]].flatMap(([n,s])=>[
  ['shoulder.'+n,['chest',[s*SHOULDER,1.42,-.01],{bend:[-50,170],side:[-30,170],turn:[-80,90]}]],['elbow.'+n,['shoulder.'+n,[s*SHOULDER,1.12,-.01],{bend:[0,145]}]],['wrist.'+n,['elbow.'+n,[s*SHOULDER,.85,-.01],{bend:[-65,70],side:[-20,30],turn:[-80,80]}]],
  ['hip.'+n,['pelvis',[s*HIP,.93,0],{bend:[-20,125],side:[-25,45],turn:[-35,45]}]],['knee.'+n,['hip.'+n,[s*HIP,.485,0],{bend:[0,150]}]],['ankle.'+n,['knee.'+n,[s*HIP,.05,0],{bend:[-50,35]}]],['toes.'+n,['ankle.'+n,[s*HIP,.005,.125],{bend:[0,70]}]]]))}
// The bones that the skins of figure.mjs follow.
export const BODY=['pelvis','waist','chest','shoulder.right','shoulder.left','hip.right','hip.left','hip.right','hip.left','shoulder.right','shoulder.left'].map(n=>JOINTS[n][1])
export const HEAD=[JOINTS.neck[1],JOINTS.head[1]],BOOT=[[0,0,0],[0,-.045,.125]]
const add=(a,b,k=1)=>[a[0]+b[0]*k,a[1]+b[1]*k,a[2]+b[2]*k],sub=(a,b)=>add(a,b,-1),dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
const unit=a=>{const l=hypot(...a)||1;return a.map(x=>x/l)},lerp=(a,b,t)=>a.map((x,i)=>mix(x,b[i],t))
// Turns are kept as the three axes of the turned body: his left, up, ahead.
const about=(yaw,bend)=>{const c=cos(yaw),s=sin(yaw),C=cos(bend),S=sin(bend);return [[c,0,-s],[s*S,C,c*S],[s*C,-S,c*C]]}
const turned=(R,v)=>[0,1,2].map(i=>R[0][i]*v[0]+R[1][i]*v[1]+R[2][i]*v[2]),within=(R,v)=>R.map(a=>dot(a,v)),times=(A,B)=>B.map(b=>turned(A,b))
const frame=(y,ahead)=>{y=unit(y);const x=unit(cross(y,ahead));return [x,y,cross(x,y)]},half=(A,B)=>frame(add(A[1],B[1]),add(A[2],B[2]))
// The shortest turn that takes the direction a to b, or a share of it.
const swing=(a,b,part=1)=>{const d=clamp(dot(a,b),-1,1),k=unit(hypot(...cross(a,b))>1e-6?cross(a,b):cross(a,[1,0,0])),w=acos(d)*part,c=cos(w),s=sin(w);return [[1,0,0],[0,1,0],[0,0,1]].map(v=>{const x=cross(k,v),t=dot(k,v)*(1-c);return v.map((q,i)=>q*c+x[i]*s+k[i]*t)})}
// Column by column, as three.js wants a bone: turns about the place where the joint was drawn and brings it to `at`.
const bone=(out,i,R,at,from)=>{const o=i*16,p=turned(R,from);for(let k=0;k<3;k++){out[o+k*4]=R[k][0];out[o+k*4+1]=R[k][1];out[o+k*4+2]=R[k][2];out[o+k*4+3]=0;out[o+12+k]=at[k]-p[k]}out[o+15]=1}
export function chest([x,z,yaw,high,lean]){return [x+sin(yaw)*lean,high,z+cos(yaw)*lean]}
// How far down in the knees; the same law as in race/pose.js.
export function hips([,,,high,lean]){const h0=min(.44,1.22*lean+.06),knees=clamp((sqrt(.25-h0*h0)+.93-high)/.66,0,1),back=min(.44,h0+.4*knees*(1-knees));return {back,y:high-sqrt(.25-back*back),knees}}
// ---------- one foot. Each gives how far the ankle is ahead of the body, its height, how far the heel is up and how far the toes are bent.
const roll=(ahead,heel,ball)=>{const y=ANKLE,z=ball?-.125:.045,c=cos(heel),s=sin(heel);return [ahead-z+y*s+z*c,y*c-z*s,heel,ball?heel:0]}
// A stride: heel first, the whole sole while the body goes over it, heel up over the ball, then through the air. `u`: 0 to 1 for two steps.
export function stride(u){u-=Math.floor(u);const S=.60,on=.26,way=u=>on-2*STRIDE*u
 if(u<.09)return roll(way(u),-.30*(1-u/.09),false);if(u<.34)return [way(u),ANKLE,0,0];if(u<S)return roll(way(u),.98*((u-.34)/(S-.34))**1.4,true)
 const v=(u-S)/(1-S),a=roll(way(S),.98,true),b=roll(on,-.30,false),t=.5-.5*cos(PI*v)*(1-.12*sin(PI*v));return [mix(a[0],b[0],t),mix(a[1],b[1],ease(v*1.3))+.045*sin(PI*v)**2,mix(a[2],b[2],ease(v*1.05)),a[3]*(1-ease(v*3))]}
// The two bones from a to c, folding towards `pole`: gives the joint between them.
const fold=(a,c,A,B,pole)=>{const d=sub(c,a),l=min(hypot(...d),A+B-.002),n=unit(d),p=unit(add(pole,n,-dot(pole,n))),u=(l*l+A*A-B*B)/(2*l);return add(add(a,n,u),p,sqrt(max(0,A*A-u*u)))}
export function elbow(w,s,left,turn=0){const d=unit(sub(s,w));let out=cross([0,1,0],d);out=hypot(...out)>1e-3?unit(out).map(x=>left?-x:x):[0,0,0];let p=add([0,-1,0],out,.35);if(turn){const u=unit(add(p,d,-dot(p,d)));p=add(add([0,0,0],u,cos(turn)),cross(d,u),(left?-1:1)*sin(turn))}return fold(w,s,FORE,UPPER,p)}
// ---------- the whole man
// body: [x, z between the feet, yaw, height of the middle between the shoulders, how far it is ahead of the feet, metres walked]; hands: right and left, `at` as the engine
// gives it; going: 0 stands, 1 walks; lie: 0 upright, 1 on his back on the roller board, feet where he would look; reach: how far the heels are from the hips then;
// look: a place for his eyes, otherwise he looks at his hands.
export function stand({body,hands=[],going=0,lie=0,reach=.50,look=null}){
 const [x,z,yaw,,lean,walked=0]=body,Y=about(yaw,0),[left,up,f]=Y,C=chest(body),J={},T={},low=hips(body),down=1-lie
 // A hand that is further away than his arm is long takes the shoulders with it, so that no sleeve lets go of them; at most .30 m.
 {const from=[...C],turn=[-1,1].map(s=>[left[0]*s*SHOULDER,0,left[2]*s*SHOULDER]);for(let i=0;i<24;i++)for(const s of [0,1])if(hands[s]&&hands[s].kind!==0){const d=sub(wrist(hands[s].at),add(C,turn[s])),over=hypot(...d)-(UPPER+FORE-.03);if(over>0)for(let k=0;k<3;k++)C[k]+=d[k]/hypot(...d)*over*.6}
  const off=sub(C,from),l=hypot(...off);if(l>.30)for(let k=0;k<3;k++)C[k]=from[k]+off[k]*.30/l}
 // Who is nearly down on his knee goes down all the way. Below that he sits back gently: where the thigh stands upright a small drop would throw the knee far ahead.
 const seat=low.y<.52?.52-(.52-low.y)**2/(.58-low.y):low.y-(low.y-.52)*(1-ease((low.y-.56)/.32))
 // The back: more bend in the chest than in the pelvis. Nobody sits lower than on his own heel.
 const tall=.486;const flat=-lie*PI/2,u=walked/(2*STRIDE),sway=going*sin(2*PI*u);let want=clamp(C[1]-max(seat,.395),-tall,tall),bend,sit;const back=()=>{bend=down*max(atan2(low.back,C[1]-seat),acos(clamp(want/tall,-1,1)));sit=1-ease((C[1]-want-.55)/.27);T.pelvis=about(yaw+.10*going*cos(2*PI*(u-.02)),bend*mix(.66,.41,sit)+flat);T.waist=about(yaw+.05*going*cos(2*PI*(u-.02)),bend*mix(1.02,1.04,sit)+flat);T.chest=about(yaw,bend*mix(1.26,1.36,sit)+flat*(1-.06*lie))
  return [turned(T.pelvis,[0,.13,-.005]),turned(T.waist,[0,.14,-.005]),turned(T.chest,[0,.22,0])]}
 let spine=back();for(let i=0;i<4&&down;i++){const y=C[1]-spine[0][1]-spine[1][1]-spine[2][1]-max(seat,.395);if(y<.001)break;want=clamp(want+y,-tall,tall);spine=back()}
 const P=sub(C,spine.reduce((a,b)=>add(a,b)));P[0]-=left[0]*.016*sway;P[2]-=left[2]*.016*sway;P[1]-=down*going*(.012+.012*cos(4*PI*u));P[1]=min(P[1],mix(.945,9,lie))
 J.pelvis=P;J.waist=add(P,spine[0]);J.chest=sub(C,spine[2])
 // The legs. Low down the left knee goes to the floor and the right foot stands ahead.
 const kneel=down*(1-ease((P[1]-.53)/.31)),hz=dot(sub(P,[x,0,z]),f),feet=[]
 for(const s of [0,1]){const n=s?'left':'right',side=s?1:-1,H=J['hip.'+n]=add(P,turned(T.pelvis,[side*HIP,0,0]))
  let ahead_=0,a=[-.02+(s?-.035:.035),ANKLE,0,0];if(going>0)a=lerp(a,stride(u+s*.5),ease(going))
  if(kneel>0){ahead_=hz+sqrt(max(0,THIGH**2-(H[1]-.078)**2-.018**2)+.0009)-.03;const k=s?[ahead_-.4291,.150,1.12,1.05]:[hz+sqrt(max(0,THIGH**2-(H[1]-ANKLE-SHIN)**2))+.03,ANKLE,0,0];a=lerp(a,k,kneel);if(a[2]>0)a[1]=roll(0,a[2],true)[1]}
  if(lie>0)a=lerp(a,[dot(sub(H,[x,0,z]),f)+reach+(s?-.05:.04),ANKLE,0,0],lie)
  const wide=side*mix(mix(.108,.095,going),.135,max(kneel,lie)),ankle=()=>[x+f[0]*a[0]+left[0]*wide,a[1],z+f[2]*a[0]+left[2]*wide]
  // A leg that is too short lifts its heel.
  if(!lie&&a[2]<0)for(let i=0;i<20&&hypot(...sub(ankle(),H))>THIGH+SHIN-.003;i++)a[0]-=.005;else if(!lie){const flat_=a[0]-(a[2]>0?roll(0,a[2],true)[0]:0);for(let i=0;i<20&&hypot(...sub(ankle(),H))>THIGH+SHIN-.003&&a[2]<1;i++)a=roll(flat_,max(0,a[2])+.05,true)}
  const pole=unit(add(add(f,left,side*(s?.14-.13*kneel:.14+.06*kneel)),up,lie*1.4));
  const A=J['ankle.'+n]=ankle(),K=J['knee.'+n]=fold(H,A,THIGH,SHIN,pole);
  // The knee that carries him lies on the floor.
  if(s&&kneel>0){const q=[x+f[0]*ahead_+left[0]*.11,.078,z+f[2]*ahead_+left[2]*.11];for(let i=0;i<3;i++)K[i]=mix(K[i],q[i],kneel**4);const u=unit(sub(K,H));for(let i=0;i<3;i++)K[i]=H[i]+u[i]*THIGH}if(!lie&&K[1]<.078)K[1]=.078;
  // and the foot comes with it, as long as the shin is.
  if(s&&kneel>0){const h=hypot(A[0]-K[0],A[2]-K[2])||1,l=sqrt(max(0,SHIN**2-(A[1]-K[1])**2))/h;for(const i of [0,2])A[i]=K[i]+(A[i]-K[i])*l}
  T['hip.'+n]=frame(sub(H,K),add(T.pelvis[2],pole,1.5));T['knee.'+n]=frame(sub(K,A),pole);T['ankle.'+n]=about(yaw+side*mix(.12,.05,going),a[2]);T['toes.'+n]=about(yaw+side*mix(.12,.05,going),a[2]-a[3]);J['toes.'+n]=add(A,turned(T['ankle.'+n],BOOT[1]));feet.push(a)}
 // Arms: the shoulder turns by the shortest way; the cloth takes half of it.
 for(const s of [0,1]){const n=s?'left':'right',S=J['shoulder.'+n]=add(C,turned(T.chest,[(s?1:-1)*SHOULDER,0,0])),h=hands[s];const W=J['wrist.'+n]=h?wrist(h.at):add(S,turned(Y,[(s?1:-1)*.05,-.53,.10])),E=J['elbow.'+n]=elbow(W,S,s,h?.turn),d=within(T.chest,unit(sub(E,S)));T['shoulder.'+n]=times(T.chest,swing([0,-1,0],d));T['arm.'+n]=times(T.chest,swing([0,-1,0],d,.5))}
 // The neck and the head share the way to what he looks at.
 {const N=J.neck=add(C,turned(T.chest,[0,.035,-.01])),eye=add(N,turned(T.chest,[0,.18,.09])),idle=hands.every(h=>!h||h.kind===0),mid=hands[0]&&hands[1]?lerp(hands[0].at.slice(0,3),hands[1].at.slice(0,3),.5):null,ahead=add(add(C,f,3),up,-.25);let p=look||(mid?lerp(mid,ahead,idle?1:ease(going)):ahead);const d=within(T.chest,unit(sub(p,eye))),r=clamp(atan2(d[0],max(.05,hypot(d[2],.25*d[1]))),-1.05,1.05),b=clamp(atan2(-d[1],hypot(d[0],d[2])),-.95,.80)
  T.head=times(T.chest,about(r,b));T.neck=half(T.chest,T.head);J.head=add(N,turned(T.neck,[0,.11,.01]));J.eye=add(J.head,turned(T.head,[0,.075,.085]))}
 return {J,T,kneel,feet,bones:skins(J,T)}}
const wrist=a=>{const [w,x,y,z]=a.slice(3),v=[0,-WRIST,0];return [a[0]+2*(x*y-w*z)*v[1],a[1]+(1-2*(x*x+z*z))*v[1],a[2]+2*(y*z+w*x)*v[1]]}
function skins(J,T){
 const body=new Float32Array(176),head=new Float32Array(32),boots=[new Float32Array(32),new Float32Array(32)],R=JOINTS,put=(o,i,t,j,from)=>bone(o,i,T[t],J[j],from)
 for(const [i,n] of ['pelvis','waist','chest'].entries())put(body,i,n,n,BODY[i]);for(const s of [0,1]){const n=s?'left':'right';put(body,3+s,'arm.'+n,'shoulder.'+n,BODY[3+s]);bone(body,5+s,half(T.pelvis,T['hip.'+n]),J['hip.'+n],BODY[5+s]);put(body,7+s,'hip.'+n,'hip.'+n,BODY[7+s]);put(body,9+s,'shoulder.'+n,'shoulder.'+n,BODY[9+s]);put(boots[s],0,'ankle.'+n,'ankle.'+n,BOOT[0]);put(boots[s],1,'toes.'+n,'toes.'+n,BOOT[1])}
 put(head,0,'neck','neck',HEAD[0]);put(head,1,'head','head',HEAD[1]);return {body,head,boots}}
// A tube of cloth over two bones, from the end w over the joint e to s: three bones for Cloth of hand.js and the angle at the joint. `long`: from w to e. `spare`:
// where the upper bone would fold to, for a limb that is straight.
export function limb(w,e,s,long,spare,out=new Float32Array(48)){
 const Y=unit(sub(e,w)),u=unit(sub(s,e)),angle=acos(clamp(dot(u,Y),-1,1)),q=add(add(u,Y,-dot(u,Y)),add(spare,Y,-dot(spare,Y)),.08),Z=unit(q),R=[cross(Y,Z),Y,Z]
 for(let i=0;i<3;i++){const t=angle*i/2,c=cos(t),n=sin(t);bone(out,i,times(R,[[1,0,0],[0,c,n],[0,-n,c]]),e,[0,long,0])}return {angle,bones:out}}
// The angles of all joints in degrees: how far each is bent against the one before it.
export function angles({J,T}){const g=180/PI,o={},b=(A,B)=>{const v=within(A,B[1]);return atan2(v[2],v[1])*g};o.waist=b(T.pelvis,T.waist);o.chest=b(T.waist,T.chest);o.neck=b(T.chest,T.neck);o.head=b(T.neck,T.head)
 for(const n of ['right','left']){const at=(a,j,c)=>acos(clamp(dot(unit(sub(J[j],J[a])),unit(sub(J[c],J[j]))),-1,1))*g;o['elbow.'+n]=at('shoulder.'+n,'elbow.'+n,'wrist.'+n);o['knee.'+n]=at('hip.'+n,'knee.'+n,'ankle.'+n);o['hip.'+n]=-b(T.pelvis,T['hip.'+n]);o['ankle.'+n]=b(T['knee.'+n],T['ankle.'+n]);o['toes.'+n]=-b(T['ankle.'+n],T['toes.'+n])}return o}
// The solid of his body for those who look for a free place: rods [from, to, radius].
export function solid({J}){const l=[[J.pelvis,J.chest,.16],[J.chest,lerp(J['shoulder.right'],J['shoulder.left'],.5),.15],[J.neck,J.head,.11]];for(const n of ['right','left'])l.push([J['shoulder.'+n],J['elbow.'+n],.07],[J['hip.'+n],J['knee.'+n],.10],[J['knee.'+n],J['ankle.'+n],.075]);return l}
// The skins of figure.mjs: places and normals, colours with their shine, bones and shares, corners of the triangles.
export function parts(buffer){const v=new DataView(buffer),out=[];let o=0;while(o+8<=buffer.byteLength){const n=v.getUint32(o,true),t=v.getUint32(o+4,true);o+=8;const p=new Float32Array(n*3);for(let i=0;i<n*3;i++,o+=2)p[i]=v.getInt16(o,true)*6e-5
 const take=()=>new Uint8Array(buffer.slice(o,o+=n*4)),N=new Int8Array(take().buffer),c=take(),b=take(),w=take(),i=new Uint16Array(buffer.slice(o,o+=t*6));out.push({p,n:N,c,b,w,i})}return out}
