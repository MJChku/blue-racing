// The mechanic in the garage: plays the pictures of the work that the solver sends (bay.py, engine/hands_work.cpp), and draws hands, body, tools and cart.
// Nothing is decided here. Between two pictures everything moves smoothly from the one to the other.
import * as T from './assets/three.js'
import {createArms} from './shop/arms.js'
import {Form} from './shop/kit.js'
import {geometry} from './shop/skin.js'
import {createFigure} from './shop/figure.js'
import {helper,halfway,createSecond} from './second.js'
import {chest,shoulder} from './pose.js'
const V=(x=0,y=0,z=0)=>new T.Vector3(x,y,z),UP=V(0,1,0),clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),mix=(a,b,t)=>a+(b-a)*t,ONE=V(1,1,1)
export const TOOL=1,PART=2,SCREW=3,CONTROL=4
export const NOTES='none done far blocked held sits heavy full empty nothing wrong stalls spins clicks out broke stretched fell shut stays loose lost under home seated ends off beyond slips stiff low bears'.split(' ')
// The numbers of a picture, in the order of Bay.line().
export const decode=l=>({body:l.slice(0,6),lie:l[87]||0,board:l.length>90?l.slice(88,91):null,lift:l[6],spin:l.slice(7,11),hands:[11,37].map(o=>({turn:l[85+(o>11)]||0,at:l.slice(o,o+7),bend:l.slice(o+7,o+24),kind:l[o+24],i:l[o+25]})),
 job:{on:l[63]>0,tool:l[64],screw:l[65],torque:l[66],angle:l[67]},note:NOTES[l[68]]||'none',who:[l[69],l[70]],value:l[71],time:l[72],shaken:l[73]??-1,by:l[74]||0,eye:l.slice(75,78),gaze:l.slice(78,81),dim:l[81]||0,view:l.slice(82,85),second:helper(l)})
const qa=new T.Quaternion(),qb=new T.Quaternion(),turn=(a,b,t)=>{qa.set(a[4],a[5],a[6],a[3]);qb.set(b[4],b[5],b[6],b[3]);qa.slerp(qb,t);return [mix(a[0],b[0],t),mix(a[1],b[1],t),mix(a[2],b[2],t),qa.w,qa.x,qa.y,qa.z]}
const near=(a,b)=>a+((b-a+Math.PI*5)%(Math.PI*2))-Math.PI,near_=(a,b)=>near(a,b)-a
export function between(a,b,t){
 const l=(p,q)=>p.map((x,i)=>mix(x,q[i],t)),body=l(a.body,b.body);body[2]=mix(a.body[2],near(a.body[2],b.body[2]),t)
 const board=a.board&&b.board?[...l(a.board,b.board).slice(0,2),mix(a.board[2],near(a.board[2],b.board[2]),t)]:b.board
 return {...(t<1?a:b),body,lie:mix(a.lie,b.lie,t),board,lift:mix(a.lift,b.lift,t),spin:l(a.spin,b.spin),hands:a.hands.map((h,i)=>({at:turn(h.at,b.hands[i].at,t),bend:l(h.bend,b.hands[i].bend),turn:mix(h.turn,b.hands[i].turn,t),kind:h.kind,i:h.i})),job:{...(b.job.on?b.job:a.job),torque:mix(a.job.torque,b.job.torque,t)},shaken:b.shaken,by:mix(a.by,b.by,t),eye:l(a.eye,b.eye),gaze:l(a.gaze,b.gaze),time:mix(a.time,b.time,t),second:halfway(a.second,b.second,t,turn)}
}

// ---------- at rest ----------
// How somebody stands who has nothing to do: a step back from the work, upright, the arms down, breathing, the weight now on one foot and now on the other. This is only the picture; the hands of the solver stay where they are,
// and he comes out of it as soon as they move. `w`: 0 as the solver has him, 1 at rest; t: s.
export function resting(p,w,t,to){
 if(w<=0)return p;const e=w*w*(3-2*w),[x,z,yaw,high,lean,step]=p.body,back=.34,turn_=near(yaw,to??yaw),sway=Math.sin(t*.42)*.6+Math.sin(t*.17+1)*.4,breath=Math.sin(t*1.45)
 const Y=mix(yaw,turn_,e),f=[Math.sin(Y),Math.cos(Y)],body=[x-Math.sin(yaw)*back*e+f[1]*.016*sway*e,z-Math.cos(yaw)*back*e-f[0]*.016*sway*e,Y,mix(high,1.418+.0035*breath,e),mix(lean,.012+.004*Math.sin(t*.31),e),step+back*e]
 const c=chest(body),q=new T.Quaternion(),M=new T.Matrix4(),X=V(),Yd=V(),Z=V()
 const hands=p.hands.map((h,i)=>{const s=i?1:-1,swing=.012*Math.sin(t*.42+i*2),out=.245,at=[c[0]+f[1]*s*out+f[0]*(.055+swing),body[3]-.555+.002*breath,c[2]-f[0]*s*out+f[1]*(.055+swing)]
  Yd.set(f[0]*.16,-.985,f[1]*.16).normalize();X.set(f[0],0,f[1]).multiplyScalar(i?-1:1);X.addScaledVector(Yd,-X.dot(Yd)).normalize();Z.crossVectors(X,Yd);q.setFromRotationMatrix(M.makeBasis(X,Yd,Z))
  const loose=[.18,.22,.18,...[.30,.36,.42,.46].flatMap(b=>[b,b*1.15,b*.6]),.25,.05];return {...h,at:turn(h.at,[...at,q.w,q.x,q.y,q.z],e),bend:h.bend.map((b,k)=>mix(b,loose[k],e)),turn:mix(h.turn,0,e)}})
 return {...p,body,hands}}

// ---------- pictures ----------
// A row of pictures with their times. `on(thing)` is called for everything that moved; a thing is {kind,i,where,p,q,a,b,c}.
export class Film{
 constructor(on,event){this.on=on;this.event=event;this.things=new Map();this.queue=[];this.pose=null;this.now=null;this.clock=0;this.speed=1;this.last=null;this.mean=0;this.hurry=false}
 thing(kind,i){const k=kind*1e5+i;let t=this.things.get(k);if(!t)this.things.set(k,t={kind,i,where:-1,p:V(),q:new T.Quaternion(),a:0,b:0,c:1});return t}
 set(r){const t=this.thing(r[0],r[1]);t.was=t.where;t.where=r[2];t.p.set(r[3],r[4],r[5]);t.q.set(r[7],r[8],r[9],r[6]);t.a=r[10];t.b=r[11];t.c=r[12];return t}
 // Everything at once, when the page opens or was away for too long.
 whole(rows,line){this.queue=[];const seen=[];for(const r of rows)seen.push(this.set(r));this.pose=this.now=decode(line);this.clock=this.pose.time;this.next=null;for(const t of seen)this.on(t);this.event('all')}
 add(list){for(const [line,rows,landed] of list){const pose=decode(line);this.weigh(pose);this.queue.push({pose,rows,landed})}}
 // In a `hurry`, from 16x on, a walk round the car is over in a blink, and a screw takes as long. So the clock of the film runs evenly over what moves and not over the time: walking gets more of the film, turning less, and all of it together takes as long as before.
 weigh(p){
  const o=this.queue.at(-1)?.pose||this.pose;if(!o||!this.hurry)return;const dt=Math.max(1e-4,p.time-o.time),way=Math.hypot(p.body[0]-o.body[0],p.body[1]-o.body[1])+.35*Math.abs(near_(o.body[2],p.body[2]))+.5*Math.abs(p.body[3]-o.body[3])+Math.abs(p.lift-o.lift)+.3*Math.max(...p.hands.map((h,i)=>Math.hypot(...[0,1,2].map(k=>h.at[k]-o.hands[i].at[k]))))
  this.mean+=(way/dt-this.mean)*Math.min(1,dt/60);p.rate=1/(.2+.8*clamp(way/dt/Math.max(.02,this.mean),0,6))}
 get lag(){let t=this.clock,all=0;for(const {pose:p} of this.queue){all+=Math.max(0,p.time-t)/(p.rate||1);t=Math.max(t,p.time)}return all}
 begin(){const n=this.next=this.queue[0];if(!n)return;n.move=n.rows.map(r=>{const t=this.thing(r[0],r[1]);return {r,t,known:t.where>=0,where:r[2]||t.where,p0:t.p.clone(),q0:t.q.clone(),a0:t.a,p1:V(r[3],r[4],r[5]),q1:new T.Quaternion(r[7],r[8],r[9],r[6])}})}
 // Returns whether anything moved.
 step(dt){
  if(!this.pose)return false;if(!this.queue.length){this.now=this.pose;return false}
  // A little behind the newest picture, so that there is always one to go to.
  const want=(this.hurry?.9:this.near?.055:this.speed>2?.8:.13)*this.speed,rate=clamp(1+(this.lag-want)/want*.35,.6,this.lag>want*(this.hurry?2.5:6)?8:2);let left=dt*this.speed*rate
  for(const {pose:{time,rate:r=1}} of this.queue){const all=(time-this.clock)/r;if(all>left){this.clock+=left*r;break}left-=Math.max(0,all);this.clock=Math.max(this.clock,time)}return this.run()
 }
 run(){
  while(this.queue.length){
   if(this.next!==this.queue[0])this.begin();const n=this.next;if(this.clock<n.pose.time-1e-9)break
   for(const r of n.rows)this.on(this.set(r));if(n.landed)this.event('landed',n.landed,this.thing(PART,n.landed[0]));this.event('picture',n.pose,this.pose);this.pose=this.now=n.pose;this.queue.shift();this.next=null
  }
  if(!this.queue.length){this.clock=Math.min(this.clock,this.pose.time+.05*this.speed);return true}
  const n=this.next,t=clamp((this.clock-this.pose.time)/Math.max(1e-6,n.pose.time-this.pose.time),0,1);this.now=between(this.pose,n.pose,t)
  for(const m of n.move)if(m.known){m.t.p.lerpVectors(m.p0,m.p1,t);m.t.q.slerpQuaternions(m.q0,m.q1,t);if(m.t.where!==m.where){m.t.was=m.t.where;m.t.where=m.where}m.t.a=m.r[0]===SCREW?mix(m.a0,m.r[10],t):m.t.a;this.on(m.t)}
  return true
 }
}

// ---------- everything together ----------
const KIND=['hex',0,'socket','torx','cross'],DARK=new T.MeshStandardMaterial({color:'#111824',roughness:1})
export function createMechanic({scene,room,tools,places,quality,on}){
 const shop=room.shop,arms=createArms(scene,shop.skin.wear,{fine:quality!=='Low'}),figure=createFigure(scene,shop.skin,{fine:quality!=='Low',mats:shop.data?.room?.mats}),group=new T.Group(),pieces=new Map(),m=new T.Matrix4();scene.add(group)
 {// the cart at the car
  const {cart:[x0,z0,x1,z1,y]}=places,w=x1-x0,d=z1-z0,f=new Form();f.is('coat').box(w,.022,d,[0,y-.012,0],.004).box(w,.02,d,[0,.30,0],.004).is('mat').box(w-.03,.002,d-.03,[0,y-.001,0],0)
  for(const s of [-1,1]){f.is('coat').box(w,.05,.014,[0,y-.030,s*(d/2-.007)],.002).box(.014,.05,d,[s*(w/2-.007),y-.030,0],.002);for(const q of [-1,1])f.is('coat').box(.034,y-.12,.034,[s*(w/2-.02),(y-.12)/2+.10,q*(d/2-.02)],.003).is('rubber').bar([s*(w/2-.02)-.014,.05,q*(d/2-.02)],[s*(w/2-.02)+.014,.05,q*(d/2-.02)],.05)}
  const o=new T.Mesh(geometry(f),shop.skin.free);o.position.set((x0+x1)/2,0,(z0+z1)/2);o.castShadow=o.receiveShadow=true;group.add(o)}
 // ---------- tools: the piece of the workshop that a number stands for, with what is plugged into it
 function piece(t){const d=tools[t.i],c=Math.round(t.a/1000),size=t.a-1000*c;return {d,c,size,p:shop.tool(d.id,size||undefined)||shop.tool(d.id)}}
 function drawTool(t){
  const {d,c,size,p}=piece(t);if(!p)return;const old=pieces.get(t.i),key=p.size+'|'+t.a+'|'+t.b
  if(old&&old.p!==p)old.p.rest();if(!old||old.key!==key){if(d.bits&&size)shop.fit(p,size,{kind:KIND[c],ext:t.b});pieces.set(t.i,{p,key})}
  p.put(m.compose(t.p,t.q,ONE))
 }
 // ---------- sounds: from what moves, how fast and against what
 // In a hurry one hears a soft step with each step that is drawn and a blow now and then, and no wrench: a rattle of hundreds of them is no sound of a workshop.
 let heard=null,noise=null,hush=0;const blow=(kind,o)=>{if(film.hurry){const now=performance.now();if(now<hush)return;hush=now+500+600*Math.random();if(o.speed)o={...o,speed:o.speed*.5}}noise.shop[kind](o)},at=p=>[p.x,p.y,p.z],spot=V()
 function sounds(n,o){
  const s=noise?.shop;if(!s||!o)return;const dt=Math.max(.01,n.time-o.time),h=n.hands[0].at,here=[h[0],h[1],h[2]],fast=film.hurry
  if(!fast&&Math.floor(n.body[5]/.68)!==Math.floor(o.body[5]/.68))blow('step',{mass:82,speed:.7,on:'floor',at:[n.body[0],0,n.body[1]]})
  const v=Math.abs(n.lift-o.lift)/dt;s.lift({speed:v>.002?v:0,load:14000,at:[1.6,1.6,-.1]})
  const same=n.job.on&&o.job.on&&n.job.screw===o.job.screw,w=same?(n.job.angle-o.job.angle)/dt:0,t=n.job.on&&n.job.tool>=0?tools[n.job.tool]:null,turned=same&&!fast&&film.turned>1e-4,gun=t?.id==='impact_gun'
  s.screw({speed:turned&&!gun?film.turned/dt:0,torque:n.job.torque,at:here});s.ratchet({speed:t?.ratchet&&!turned&&!fast?Math.abs(w):0,teeth:72,torque:n.job.torque,at:here});s.gun({speed:gun&&turned?140:0,blows:gun&&n.job.torque>30?28:0,torque:n.job.torque,at:here});film.turned=0
  if(n.note==='clicks'&&o.note!=='clicks')blow('click',{torque:n.value,at:here});if(n.note==='broke'&&o.note!=='broke')noise.tool?.snap(10)
  for(const k of [0,1])if(o.hands[k].kind===TOOL&&n.hands[k].kind===0)blow('hit',{mass:.6,speed:.35,of:'steel',on:'trolley',at:here});else if(o.hands[k].kind===SCREW&&n.hands[k].kind===0&&!n.job.on)blow('hit',{mass:.02,speed:.8,of:'steel',on:'tray',at:here})
 }
 const film=new Film(t=>{if(t.kind===TOOL)drawTool(t);else{if(t.kind===SCREW){film.turned+=Math.abs(t.a-(t.last??t.a))*Math.PI*2;t.last=t.a}on(t)}},(what,a,b)=>{
  if(what==='picture')sounds(a,b);if(what==='landed'&&noise?.shop){const [i,speed]=a;blow('hit',{mass:on.mass?.(i)??1,speed,of:on.stuff?.(i)??'steel',on:'mat',at:at(b.p)})}on.event?.(what,a,b)})
 film.turned=0
 let before=null,gait=0,going=0,rest=0,quiet=0,still='',life=0
 const idle=(p,dt,works)=>{
  const key=p.body.map(x=>x.toFixed(3)).join()+p.hands[0].at[1].toFixed(3)+p.hands[1].at[1].toFixed(3);quiet=key!==still||works||p.lie>.02||p.job.on||p.hands.some(h=>h.kind)?0:quiet+dt;still=key
  const to=quiet>1.4?1:0;if(to&&rest===0)turned=null;rest=clamp(rest+(to?dt/1.3:-dt/.45),0,1);life+=dt;return rest>0}
 let turned=null,calm=0
 // Who pulls at a long lever keeps its head on the screw with the other hand. Only the picture: the solver leaves an empty hand where it is.
 let leans=0,palm=null;const Y=V(),X=V(),Z=V(),place=new T.Matrix4(),q=new T.Quaternion()
 const steady=(p,dt)=>{
  const j=p.job,h=j.on&&j.tool>=0?p.hands.findIndex(h=>h.kind===TOOL&&h.i===j.tool):-1,k=1-h,r=h>=0?tools[j.tool].row:null,t=r&&film.things.get(TOOL*1e5+j.tool);let to=0
  if(t&&!p.hands[k].kind&&!r[6]&&!r[7]&&r[0]>.16&&!(p.lie>.5)){
   Y.set(0,1,0).applyQuaternion(t.q);spot.copy(t.p).addScaledVector(Y,t.b+.062);const s=shoulder(p.body,k),d=Math.hypot(spot.x-s[0],spot.y-s[1],spot.z-s[2])
   if(d<.56&&d>.2){to=1;Z.copy(Y).negate();Yd_.set(spot.x-s[0],spot.y-s[1]+.25,spot.z-s[2]);Yd_.addScaledVector(Z,-Yd_.dot(Z)).normalize();X.crossVectors(Yd_,Z);q.setFromRotationMatrix(place.makeBasis(X,Yd_,Z));palm={k,at:[spot.x-Yd_.x*.03,spot.y-Yd_.y*.03,spot.z-Yd_.z*.03,q.w,q.x,q.y,q.z]}}}
  leans=clamp(leans+(to?dt/.45:-dt/.3)*film.speed,0,1);if(!leans||!palm||p.hands[palm.k].kind)return p
  const e=leans*leans*(3-2*leans),CURL=[.25,.35,.3,...[0,1,2,3].flatMap(()=>[.75,.7,.35]),.35,.08];return {...p,hands:p.hands.map((h,i)=>i!==palm.k?h:{...h,at:turn(h.at,palm.at,e),bend:h.bend.map((b,n)=>mix(b,CURL[n],e)),turn:mix(h.turn,0,e)})}}
 const Yd_=V()
 // Through his own eyes one looks down into the collar: something dark fills it, and the overalls have an inside.
 figure.ready?.then?.(()=>{for(const o of figure.root.children)if(o.isSkinnedMesh)o.material.side=T.DoubleSide})
 const plug=new T.Mesh(new T.SphereGeometry(.1,20,12).scale(1,.75,1),DARK);plug.visible=false;scene.add(plug)
 const crew=new T.Group();scene.add(crew);const mate={root:crew,figure:createFigure(scene,shop.skin,{fine:quality!=='Low',mats:shop.data?.room?.mats}),arms:createArms(scene,shop.skin.wear,{fine:quality!=='Low'})};crew.add(mate.figure.root,mate.arms.left.root,mate.arms.right.root);const second=createSecond({...mate,relax:resting,film})
 return {film,arms,figure,tools,decode,
  sound(x){noise=x},
  get pose(){return film.now},
  thing:(kind,i)=>film.things.get(kind*1e5+i),
  // The mechanic up to now. `own`: seen through the mechanic's own eyes, so that only the arms are there.
  frame(dt,own,shown=true,near=false,works=false,eye=null){film.near=near;
   const moved=film.step(dt);let p=film.now;const rests=p&&!own&&shown&&idle(p,Math.min(dt,.1),works);if(rests){turned??=eye?(()=>{const to=Math.atan2(eye.x-p.body[0],eye.z-p.body[1]),d=near_(p.body[2],to);return p.body[2]+clamp(d,-1.1,1.1)})():p.body[2];p=resting(p,rest,life,turned)}if(p&&shown)p=steady(p,Math.min(dt,.1));this.seen=p;const helps=second.frame(dt,p,shown);group.visible=shown;arms.right.root.visible=arms.left.root.visible=shown&&!!p;figure.root.visible=shown&&!!p;figure.head.visible=!own;plug.visible=own&&shown&&!!p;if(!p||!shown)return moved||helps
   const v=before?Math.hypot(p.body[0]-before[0],p.body[1]-before[1])/Math.max(dt,.004)/film.speed:0;
   // In a hurry the legs would flicker: they walk at a pace that the eye can follow, however far each step takes him.
   if(film.hurry){const o=gait;gait+=Math.min(1.7,v*film.speed)*Math.min(dt,.1);p={...p,body:[...p.body.slice(0,5),gait]};if(Math.floor(gait/.68)!==Math.floor(o/.68))noise?.shop?.step({mass:82,speed:.4,on:'floor',at:[p.body[0],0,p.body[1]]})}else gait=p.body[5]
   before=[p.body[0],p.body[1]];going+=(clamp(v/.6,0,1)-going)*Math.min(1,dt*9*film.speed);figure.going=going
   if(rests&&rest===1&&!moved&&going<.01&&own===this.own&&++calm%3)return helps      // who only breathes is drawn less often
   if(moved||rests||going>.01||own!==this.own||leans>0&&leans<1){if(p.board&&shop.moves?.creeper){const c=shop.moves.creeper.group;c.position.set(p.board[0],0,p.board[1]);c.rotation.y=p.board[2]}figure.pose({body:p.body,hands:p.hands,lie:p.lie,reach:.80,look:rest>.5&&eye?[eye.x,Math.min(eye.y,1.9),eye.z]:going>.3||!p.hands.some(h=>h.kind)?null:p.gaze});arms.show(p.hands,figure.shoulders);if(own&&figure.joints)plug.position.fromArray(figure.joints.J.neck);this.own=own;return moved||rests}return moved||helps},
  // The eyes of the mechanic, and what they look at.
  eyes(o){return film.now.eye?.length===3?o.fromArray(film.now.eye):o.copy(figure.eye)},
  work(o){const p=film.now;if(p.gaze&&!p.job.on&&p.hands.some(h=>h.kind===PART))return o.fromArray(p.gaze);if(p.job.on){const s=film.things.get(SCREW*1e5+p.job.screw),far=h=>spot.fromArray(p.hands[h].at).distanceTo(s.p);if(s&&s.where===0){const h=p.job.tool>=0?+!(p.hands[0].kind===TOOL&&p.hands[0].i===p.job.tool):+(far(1)<far(0));return o.fromArray(p.hands[h].at).lerp(s.p,.6)}}      // bare fingers: the hand that is at the screw
   const busy=p.hands.filter(h=>h.kind);o.set(0,0,0);const l=busy.length?busy:p.hands;for(const h of l)o.add(spot.fromArray(h.at));return o.divideScalar(l.length)},
  // Whether he has something big in his arms.
  big(){const h=film.now?.hands;return !!h&&h[0].kind===PART&&h[1].kind===PART&&h[0].i===h[1].i},
  // The thing in a hand of this kind.
  held(kind){const h=film.now?.hands.find(h=>h.kind===kind);return h?film.things.get(kind*1e5+h.i):null}}
}
