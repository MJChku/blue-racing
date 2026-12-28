// The order of a change of gear in the picture: hand, paddle, gear, body. Run by test_shift.py with a drive from the engine.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {Paddles,STROKE,QUICK,fingers,onRim,toBlade,SPREAD,ANGLE,ROUND,HALF} from './race/paddles.js'
import {WAYS,DISTAL} from './race/reach.js'
import {Occupant} from './race/occupant.js'
import {bones,FINGERS} from './race/shop/hand.js'
import {Controls} from './race/controls.js'
const tape=JSON.parse(readFileSync(process.argv[2]))
// As car.js shows it: the gear is in 12 ms after it was asked for. `ahead`: s that the page knows more than it shows, as for other cars.
function play(fps,ahead=0){
 const p=new Paddles(),out=[];let i=1,j=1
 for(let t=tape[0].clock+.05;t<tape.at(-1).clock-ahead;t+=1/fps){while(tape[i].clock<t)i++;while(tape[j].clock<t+ahead)j++
  const a=tape[i-1],b=tape[i],gear=b.gear!==a.gear&&t<b.shift[2]+.012?a.gear:b.gear;p.step(1/fps,{clock:t,gear,shift:tape[j].shift,due:tape[j].due});out.push({t,gear,ask:b.shift?.[2],reach:p.sides.map(s=>s.reach),pull:p.sides.map(s=>s.pull),clicks:p.clicks})}
 return out}
for(const fps of [24,60])for(const ahead of [0,.13]){
 const run=play(fps,ahead);let n=0;const first=run[0].clicks
 for(let i=1;i<run.length;i++)if(run[i].gear!==run[i-1].gear){const k=run[i].gear>run[i-1].gear?0:1;n++
  let j=i;while(j&&run[j-1].reach[k]>0)j--;const lead=run[i].t-run[j].t;assert(run[j].reach[k]>0&&j<i&&lead>.05,`${fps}/s: the hand sets off ${lead.toFixed(3)} s before the gear`)
  let c=i;while(c&&run[c].t>run[i].t-.3&&!(run[c].clicks>run[c-1].clicks))c--;let d=i;while(d<run.length-1&&run[d].clicks===run[i].clicks&&!(run[i].clicks>run[c-1]?.clicks))d++;const click=run[c].clicks>run[c-1].clicks?run[c].t:run[d].t
  assert(Math.abs(click-run[i].ask)<(ahead?1/fps+.02:.22),`${fps}/s: click ${(click-run[i].ask).toFixed(3)} s from the request`)
  assert(run.slice(j,i+Math.ceil(.12*fps)).some(x=>x.pull[k]>.8),`${fps}/s: a picture shows the paddle pulled`);assert(run.slice(j,i).every(x=>x.reach[1-k]===0||x.pull[1-k]===0),'only one paddle')}
 assert(n>=8);assert.equal(run.at(-1).clicks-first,n,'one click for each change, and none without')
 console.log(`${fps} pictures a second${ahead?', other car':''}: ${n} changes, hand first in all`)}
// A key: the hand moves with the next picture, before the gear. A pull that the gearbox refuses moves the paddle and nothing else.
for(const fps of [24,60]){const c=new Controls(),p=new Paddles();let t=5;const s=()=>({clock:t+=1/fps,gear:7,shift:null,due:null,pulls:[...c.pulls]});p.step(1/fps,s());c.key('KeyE',true);p.step(1/fps,s());assert(p.sides[0].reach>.2,'at once');assert.equal(p.sides[1].reach,0)
 let top=0,k=0;for(;k<fps*.12;k++){p.step(1/fps,s());top=Math.max(top,p.sides[0].pull)}assert.equal(top,1);assert.equal(p.clicks,1);for(let i=0;i<fps*.5;i++)p.step(1/fps,s());assert.deepEqual([p.sides[0].reach,p.sides[0].pull,p.clicks],[0,0,1],'and back on the rim')}
// The request that follows from the key is the same pull, not a second one.
{const p=new Paddles();let t=5,shift=null;for(let i=0;i<60;i++){t+=1/60;if(i===8)shift=[3,4,t-.01,.08];p.step(1/60,{clock:t,gear:i<9?3:4,shift,due:null,pulls:[i>4?1:0,0]})}assert.equal(p.clicks,1)}
// A hand that has slid away along the rim leaves the paddle alone.
{const p=new Paddles();let t=5;for(let i=0;i<60;i++)p.step(1/60,{clock:t+=1/60,gear:3,shift:i>30?[3,2,5.5,.1]:null,due:null},[false,false]);assert.equal(p.sides[1].reach,0);assert.equal(p.clicks,0)}

// The fingers touch neither rim nor blade on the way, and the pads lie on the far side, pulled or not.
const at=(p,i,t)=>p[i].map((x,j)=>x+(p[i+1][j]-x)*t);let least=9
for(const w of WAYS)for(const k of [1,2])for(let q=.25;q<=1;q+=.05)for(const pull of q>.99?[0,.5,1]:[0]){const b=fingers(Array(6).fill(0),0,Array(6).fill(.9),w.roll,q,pull).slice(k*3-3,k*3),p=bones(k,b).map(x=>onRim(w.roll,x)),r=FINGERS[k][2]
 for(let i=0;i<3;i++)for(const t of [.4,.7,1]){const c=at(p,i,t);least=Math.min(least,Math.hypot(c[1],c[2])-ROUND-r,toBlade(pull*ANGLE,c)-r)}
 if(q>.99){const pad=at(p,2,.7),gap=toBlade(pull*ANGLE,pad)-r;assert(Math.abs(gap)<.003,`pad ${(gap*1e3).toFixed(1)} mm from the blade`)}}
assert(least>-.002,`${(least*1e3).toFixed(1)} mm`)

// Neck and trunk: their own frequencies, and that muscles take over what lasts.
const beats=(part,axis)=>{const o=new Occupant();o[part]['v'+axis]=.2;let last=0,n=[],t=0;for(let i=0;i<3e3;i++){o.step(.001,0,0);t+=.001;const x=o[part][axis];if(last<0&&x>=0||last>0&&x<=0)n.push(t);if(x)last=x}return 1/(2*(n[1]-n[0]))}
{const f=beats('trunk','z');assert(f>3&&f<3.5,'trunk '+f);const h=beats('head','z');assert(h>1.2&&h<1.7,'head '+h)}         // damped, so a little below 3.5 and 1.8 Hz
{const o=new Occupant();let peak=0;for(let i=0;i<120;i++){o.step(1/60,0,-10);peak=Math.max(peak,o.head.z)}assert(peak>.015&&o.head.z<.6*peak,'braking throws the head forward, then the neck holds it')}
// A jolt is the same at 24 and at 60 pictures a second.
{const nod=fps=>{const o=new Occupant();let top=0;for(let i=0;i<fps;i++){o.step(1/fps,0,i<fps/12?-6:0);top=Math.max(top,o.head.z+1.28*o.trunk.z)}return top},[a,b]=[24,60].map(nod);assert(Math.abs(a-b)<.15*b,`${a} ${b}`)}
console.log(`fingers stay ${(least*1e3).toFixed(1)} mm clear; shifting ok`)
