// The second mechanic, who comes when the work is too much for one body. Where he stands, what he holds and how his fingers lie comes from the solver, like everything about the first one
// (engine/two.hpp, Shop.second()); here he is only drawn. He looks where the solver looks, and when he stands by he breathes and watches the work.
const follow=(a,b,t)=>a.map((x,i)=>x+(b[i]-x)*t)
// His numbers come after those of the first one in each picture, and only when he is there.
const FIRST=92,mix=(a,b,t)=>a+(b-a)*t,near=(a,b)=>a+((b-a+Math.PI*5)%(Math.PI*2))-Math.PI
export const helper=l=>l.length>FIRST?{body:l.slice(FIRST,FIRST+6),lie:l[FIRST+6],tall:l[FIRST+7],gaze:l.slice(FIRST+8,FIRST+11),
 hands:[0,1].map(h=>{const o=FIRST+13+26*h;return {turn:l[FIRST+11+h],at:l.slice(o,o+7),bend:l.slice(o+7,o+24),kind:l[o+24],i:l[o+25]}})}:null
// Between two pictures; `turn` is that of the first one for a place with its direction.
export function halfway(a,b,t,turn){if(!a||!b)return b;const l=(p,q)=>p.map((x,i)=>mix(x,q[i],t)),body=l(a.body,b.body);body[2]=mix(a.body[2],near(a.body[2],b.body[2]),t)
 return {body,lie:mix(a.lie,b.lie,t),tall:b.tall,gaze:l(a.gaze,b.gaze),hands:a.hands.map((h,i)=>({at:turn(h.at,b.hands[i].at,t),bend:follow(h.bend,b.hands[i].bend,t),turn:mix(h.turn,near(h.turn,b.hands[i].turn),t),kind:h.kind,i:h.i}))}}
// figure and arms: a body and two hands of his own; relax: how somebody stands who has nothing to do; grip: how fingers close round tools and screws.
export function createSecond({root,figure,arms,relax,grip,film}){
 let before=null,gait=0,going=0,quiet=0,rest=0,still='',life=5,wait=0
 return {root,figure,arms,
  // p: the picture of now; he is drawn as often as it changes, and when he only breathes 30 times a second.
  frame(dt,p,shown){
   const him=shown&&p?.second;root.visible=!!him;arms.right.root.visible=arms.left.root.visible=!!him;figure.root.visible=!!him;if(!him)return false
   const speed=film.speed,v=before?Math.hypot(him.body[0]-before[0],him.body[1]-before[1])/Math.max(dt,.004)/speed:0;before=[him.body[0],him.body[1]];life+=dt;wait+=dt
   const key=him.body.map(x=>x.toFixed(3)).join()+him.hands.map(h=>h.at[1].toFixed(3)+h.kind).join(),same=key===still;still=key
   quiet=!same||him.hands.some(h=>h.kind)?0:quiet+dt;const to=quiet>.5?1:0;if(him.hands.some(h=>h.kind))rest=0;else rest=Math.max(0,Math.min(1,rest+(to?dt/1.3:-dt/.45)))
   going+=(Math.max(0,Math.min(1,v/.6))-going)*Math.min(1,dt*9*speed)
   if(same&&going<.01&&(rest===0||rest===1)&&wait<1/30)return false
   // In a hurry his legs, too, walk at a pace that the eye can follow.
   let q=him;if(film.hurry){gait+=Math.min(1.7,v*speed)*Math.min(dt,.1);q={...him,body:[...him.body.slice(0,5),gait]}}else gait=him.body[5]
   const at_work=[p.body[0],p.body[3]-.1,p.body[1]];if(rest>0)q=relax({...q,job:p.job},rest,life,Math.atan2(at_work[0]-q.body[0],at_work[2]-q.body[1]))
   figure.going=going;figure.pose({body:q.body,hands:q.hands,lie:q.lie,reach:.80,look:going>.55?null:rest>.5?at_work:q.gaze,clock:life,dt:wait});wait=0
   arms.show(grip?grip(q):q.hands,figure.shoulders,figure.sleeveWidth??1);return true}}}
