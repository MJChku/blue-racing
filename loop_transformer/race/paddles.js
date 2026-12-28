// Shifting at the wheel: which hand pulls which paddle, and when. The times come from the engine (engine/power.cpp): it tells when a change was asked for and when the
// automatic will ask for the next one. The fingers leave the rim before that, reach behind it, pull, and the paddle clicks at the moment of the request.
import {PALM} from './shop/hand.js'
import {WAYS,DISTAL} from './reach.js'
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),{cos,sin,hypot,max,min,abs}=Math
// Seconds: the fingers set off this long before the click, the way from the rim to the paddle, the stroke of the paddle, how long it is held, and its spring.
export const LEAD=.20,REACH=.12,STROKE=.035,KEEP=.055,SPRING=.040,HOME=.16,QUICK=.030
const CALM=.05                                              // s: a rev counter jumps on kerbs, and nobody follows every jump
export const ANGLE=.069                                     // rad of a whole stroke, 5 mm at the fingers (tools/body/cabin.py)
export const TURNED=.28                                     // rad: a hand that has slid further than this along the rim cannot reach its paddle
const rank=g=>g<0?0:g
export class Paddles{
 // Side 0 is the right hand and shifts up, side 1 the left one and shifts down. `reach` goes from the rim (0) to the paddle (1), `pull` over the stroke.
 constructor(){this.sides=[0,1].map(()=>({at:null,key:false,sure:false,reach:0,pull:0,clicked:false}));this.last=null;this.pulls=null;this.clicks=0;this.missed=0;this.clock=null}
 // state: clock, shift [from, to, clock, s without drive], due [clock, gear], and pulls [up, down] counted from the keys of a person. near: which hands can reach.
 step(dt,state,near=[true,true]){
  const now=state.clock;if(!Number.isFinite(now))return this
  if(this.clock===null||now<this.clock-.05||now>this.clock+1){for(const s of this.sides){s.at=null;s.key=s.sure=false}this.last=state.shift?.[2]<=now?state.shift[2]:null;this.pulls=null}
  this.clock=now
  // A person at the keys: the hand follows at once, whatever the gearbox makes of it.
  if(state.pulls){if(this.pulls)for(const i of [0,1])if(state.pulls[i]!==this.pulls[i]){const s=this.sides[i];s.at=now+STROKE+QUICK*(1-s.reach);s.key=true;s.sure=false}
   this.pulls=[...state.pulls]}else this.pulls=null
  const g=state.shift;if(g&&g[2]!==this.last){this.last=g[2];const s=this.sides[rank(g[1])>rank(g[0])?0:1];if(s.key&&s.at!==null&&abs(s.at-g[2])<.5)s.key=false,s.sure=true;else if(g[2]>now-.4){s.at=g[2];s.sure=true}}
  const d=state.due,one=d&&d[0]-now<LEAD+.05?this.sides[d[1]>rank(state.gear)?0:1]:null
  if(one&&!one.key&&(one.at===null||!one.sure)){const t=max(d[0],now);one.at=one.at===null?max(t,now+LEAD*.5):one.at+(t-one.at)*min(1,dt/CALM);one.sure=false}
  for(const s of this.sides)if(s!==one&&s.at!==null&&!s.key&&!s.sure&&!s.clicked)s.at=null            // the revs went another way: the fingers go back to the rim
  const total=max(0,min(dt,.25)),n=max(1,Math.ceil(total/.005)),h=total/n
  for(let i=1;i<=n;i++)for(const k of [0,1])this.move(this.sides[k],now-total+h*i,h,near[k])
  return this
 }
 move(s,t,h,near){
  let left=s.at===null?9:s.at-t                                                        // until the click
  if(s.at!==null&&left<-KEEP&&(s.clicked||left<-.3)){if(!s.clicked)this.missed++;s.at=null;s.key=s.sure=false;left=9}
  const busy=s.at!==null&&left<LEAD&&(near||s.reach>.5),speed=clamp((1-s.reach)/max(.001,left-STROKE),1/REACH,1/QUICK)
  if(busy)s.reach=min(1,s.reach+speed*h);else if(s.pull<=.05)s.reach=max(0,s.reach-h/HOME)
  if(busy&&s.reach>=1&&left<=STROKE)s.pull=min(1,s.pull+h/STROKE);else s.pull=max(0,s.pull-h/SPRING)
  if(s.pull>=1&&!s.clicked){s.clicked=true;this.clicks++}
  if(s.clicked&&s.pull<.2)s.clicked=false
 }
}

// ---------- the fingers ----------
// The frame of the wheel at a hand: v along the rim, u outwards from it, w towards the driver, metres. Where a point of the hand's own frame lies when it has rolled on the rim by `roll`.
export const GRIP=.034,ROUND=.0155                           // the rim crosses the palm this far below the fingers; its radius
export const onRim=(roll,p)=>{const c=cos(roll),q=sin(roll),F=p[1]-GRIP,L=p[2]-PALM-ROUND;return [p[0],-q*F-c*L,-c*F+q*L]}
export const HALF=.0015
const PIN=[-.101,-.066],LONG=.078                 // pin of the paddle and its blade, as in tools/body/cabin.py
export const blade=(angle,[,u,w])=>{const a=u-PIN[0],b=w-PIN[1];return [a*cos(angle)+b*sin(angle),b*cos(angle)-a*sin(angle)]}      // along the blade from its pin, and out of it towards the driver
export const toBlade=(angle,p)=>{const [e,n]=blade(angle,p);return hypot(max(0,-e,e-LONG),max(0,abs(n)-HALF))}
// A hand opens on the rim before its fingers can go round the paddle: it then lies on it between these two.
export const SPREAD=[WAYS[0].roll,WAYS.at(-1).roll]
// Bends of index and middle finger, six numbers, from the bends `rim` they have on it: `reach` from the rim to the paddle, `pull` of its stroke.
export function fingers(out,at,rim,roll,reach,pull){
 const x=clamp((roll-SPREAD[0])/(WAYS[1].roll-SPREAD[0]),0,WAYS.length-1.001),r=Math.floor(x),t=x-r,q=reach*(WAYS[0].way[0].length-1),n=min(WAYS[0].way[0].length-2,Math.floor(q)),u=q-n
 for(const k of [0,1]){const of=(w,j)=>{const a=w.way[k],b=a[n][j]+(a[n+1][j]-a[n][j])*u;return b+(w.pulled[k][j]-a.at(-1)[j])*pull},v=[0,1].map(j=>of(WAYS[r],j)*(1-t)+of(WAYS[r+1],j)*t),on=max(0,1-reach*5)
  for(let j=0;j<3;j++){const i=at+k*3+j,b=j<2?v[j]:v[1]*DISTAL;out[i]=rim[i]*on+b*(1-on)}}
 return out
}
