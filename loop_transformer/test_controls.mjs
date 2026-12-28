// Keys, stick, thumbs and tilt become steering, throttle, brake and gear. Run with: node test_controls.mjs
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
const src=readFileSync(new URL('./race/controls.js',import.meta.url),'utf8'),{Controls,KEYS,CALM,force,shake,wheelFor}=await import('data:text/javascript,'+encodeURIComponent(src))
const car=(v,o={})=>({v,gear:3,...o}),run=(c,n,k)=>{let r;for(let i=0;i<n;i++)r=c.step(.025,k);return r}
// A key is a push with both arms. What becomes of it is the engine's work: the same at every speed, and whatever the car does.
{const c=new Controls();c.key('ArrowRight',true);assert.equal(c.step(0,car(40)).steer,1);c.key('ArrowRight',false);assert.equal(c.step(.025,car(40)).steer,0)}
{const c=new Controls();c.key('KeyA',true);c.key('ArrowUp',true);for(const k of [[8],[70],[40,{drift:.4,slip:.4}]]){const r=c.step(.025,car(...k));assert.deepEqual([r.steer,r.throttle],[-1,1])}}
{const c=new Controls();c.key('KeyW',true);c.key('ArrowUp',true);c.key('ArrowUp',false);assert.equal(c.step(.025,car(20)).throttle,1);c.key('KeyW',false);assert.equal(c.step(.025,car(20)).throttle,0)}
{assert.equal(force(1),1);assert.equal(force(-1),-1);assert(force(.2)<.1&&force(.2)>0)}
{const c=new Controls();c.key('ArrowDown',true);assert.equal(run(c,40,car(30)).gear,0);let r=run(c,40,car(0));assert.equal(r.gear,-1);assert(r.throttle>.9&&r.brake===0,'at rest the brake becomes reverse');c.key('ArrowDown',false);c.key('ArrowUp',true);r=c.step(.025,car(-5));assert(r.gear===-1&&r.brake>0);run(c,40,car(-5));r=run(c,5,car(0));assert(r.gear===0&&r.throttle>.9)}
{const c=new Controls();c.manual=true;assert.equal(c.step(.025,car(30)).gear,3);c.key('KeyE',true);assert.equal(c.step(.025,car(30)).gear,4);c.key('KeyE',true);assert.equal(c.step(.025,car(30)).gear,4,'a key that stays down shifts once');for(let i=0;i<9;i++){c.key('KeyQ',true);c.step(.025,car(30));c.key('KeyQ',false)}assert.equal(c.gear,-1)}
{const c=new Controls(),pad=(x,g=0,b=0,on=[])=>({axes:[x],buttons:[...Array(17)].map((_,i)=>({value:i===7?g:i===6?b:0,pressed:on.includes(i)}))});c.pad(pad(.05));assert.equal(c.step(.025,car(30)).steer,0,'dead zone');c.pad(pad(.5,.4,.2));const r=c.step(.025,car(30));assert(r.steer>0&&r.steer<.4&&r.throttle===.4&&r.brake===.2);assert(c.touched);assert.equal(c.pad(pad(0,0,0,[8])).hand,true);assert.equal(c.pad(pad(0,0,0,[8])).hand,false);c.pad(null);assert.equal(c.active,false)}
{const c=new Controls();c.touch({steer:-1,on:true},true);assert(c.touched&&c.step(.025,car(30)).steer===-1);c.touch({steer:0,on:false});c.tilt(.2);{const r=c.step(.025,car(30));assert(r.steer===0&&r.angle>.2&&r.angle<.23)}c.release();c.tilt(null);const r=c.step(.025,car(30));assert.deepEqual([r.steer,r.throttle,r.brake],[0,0,0])}
// After a hand-over: what was held, what repeats and what comes in the first moment does not take the wheel back.
const given=why=>{const c=new Controls();c.key('ArrowUp',true);assert(c.wants(0,'driver','start'),'at the start the first press counts at once');assert(!c.wants(1,'you',''));return c}
{const c=given();assert(!c.wants(2,'driver','asked'));assert(!c.wants(5,'driver','asked'),'a held key never counts');assert(!c.ready(5));c.key('ArrowUp',false);assert(c.ready(5));c.key('ArrowUp',true);assert(c.wants(5,'driver','asked'),'released and pressed again it does')}
{const c=given();c.release();assert(!c.wants(2,'driver','asked'));for(let t=2;t<6;t+=.03){c.key('ArrowUp',true,true);assert(!c.wants(t,'driver','asked'),'the repeats of a held key do not count')}}
{const c=given();c.release();assert(!c.wants(2,'driver','hidden'));c.key('KeyA',true);assert(!c.wants(2+CALM-.05,'driver','hidden'),'too early');assert(!c.wants(2+CALM+1,'driver','hidden'),'nor later, while it stays down');c.key('KeyA',false);c.key('KeyA',true);assert(c.wants(4,'driver','hidden'))}
{const c=given();assert(!c.wants(2,'driver','signal'));assert(!c.wants(2+CALM-.05,'driver','signal'));assert(c.wants(2+CALM+.01,'driver','signal'),'after a lost connection, hands that go on driving get the car back')}
{const c=given(),pad=x=>({axes:[x],buttons:[...Array(17)].map(()=>({value:0,pressed:false}))});c.key('ArrowUp',false);c.pad(pad(.6));c.wants(1.5,'you','');c.release();assert(!c.wants(2,'driver','asked'));c.pad(pad(.6));assert(!c.wants(4,'driver','asked'),'a stick that stays pushed');c.pad(pad(0));c.pad(pad(.6));assert(c.wants(4.1,'driver','asked'))}
{const c=given();c.key('ArrowUp',false);c.touch({gas:.5,on:true},true);c.wants(1.5,'you','');c.release();assert(!c.wants(2,'driver','asked'));c.touch({gas:.6,on:true});assert(!c.wants(4,'driver','asked'),'a thumb that only moves');c.touch({gas:.6,on:true},true);assert(c.wants(4.1,'driver','asked'))}
{const quiet={seat:[.3,.4,.3],rim:.05,knocks:[]};assert.deepEqual(shake({feel:quiet}).strong,0);assert(shake({feel:{...quiet,seat:[1,6,1]}}).strong>.5);assert(shake({feel:{...quiet,rim:2}}).weak>.5);assert(shake({feel:{...quiet,knocks:[[.9,.4,1.2,.007,24,.3]]}}).weak>shake({feel:quiet}).weak);assert.deepEqual(shake({v:50}),{strong:0,weak:0},'nothing is made up')}
// The starter runs as long as a finger is on it: key, pad or glass.
{const c=new Controls(),car={v:0,gear:1};c.key('KeyI',true);if(c.step(.02,car).starter!==true)throw Error('key starts');c.key('KeyI',false);if(c.step(.02,car).starter!==false)throw Error('key let go')
c.touch({starter:1,clutch:1,on:true},true);let s=c.step(.02,car);if(s.starter!==true||s.clutch!==1)throw Error('glass');c.release();s=c.step(.02,car);if(s.starter!==false||s.clutch!==0)throw Error('let go')
const b=Array.from({length:16},(_,i)=>({value:i===2?1:0,pressed:i===2}));c.pad({axes:[0,0],buttons:b});if(c.step(.02,car).starter!==true)throw Error('pad starts')}
// A phone held like a wheel says where the steering wheel stands: as good as the same angle near the middle, more further round, and never a jump.
{const deg=Math.PI/180;assert(Math.abs(wheelFor(10*deg)/deg-10)<1);assert(Math.abs(wheelFor(60*deg)/deg-165)<5);assert.equal(wheelFor(-.5),-wheelFor(.5))
 for(const sign of [1,-1])for(const turned of [90,270,-90,0])for(const back of [0,40]){       // both ways in which phones give gravity, both ways to hold it, upright and leant back
  const c=new Controls(),g=9.81*Math.cos(back*deg)*sign,o=turned*deg,feel=(a,t,shown=o)=>{const x=-g*Math.sin(a),y=g*Math.cos(a);return c.feel(x*Math.cos(o)-y*Math.sin(o),x*Math.sin(o)+y*Math.cos(o),shown,t)}
  let t=0,last=0,was=0;const to=a=>{let r;for(let i=1;i<=70;i++){r=feel((was+(a-was)*Math.min(1,i/40))*deg,t+=1/60);assert(Math.abs(r-last)<.12,'no jump');last=r}was=a;return r/deg}
  assert(Math.abs(to(0))<.1);for(const a of [2,30,75,100,-60,-110,0])assert(Math.abs(to(a)-a)<.5,`${sign} ${turned} ${a}: ${last/deg}`)
  // The picture flips while the phone is far round: the wheel must not jump. Held level in the new picture for two seconds, the middle moves there.
  to(70);for(let i=0;i<60;i++){const r=feel(70*deg,t+=1/60,o+90*deg);assert(Math.abs(r/deg-70)<1)}
  for(let i=0;i<200;i++)last=feel(90*deg,t+=1/60,o+90*deg);assert(Math.abs(last/deg)<1,'level again '+last/deg)}
 const c=new Controls();c.feel(0,9.81,0,0);assert(Math.abs(c.feel(.1,.2,0,.1))<1e-9,'lying flat it says nothing');c.tilt(.3);c.key('KeyA',true);assert(!('angle' in c.step(.025,car(30))),'a key goes first')}
// An engine that stands says so and names the starter of what the person uses: whoever presses only W is told, and told until it runs.
{const c=new Controls(),off={rpm:0,fuel:40,v:0,gear:1};c.key('KeyW',true);assert.match(c.stands(off),/engine has stopped.*Hold I /);assert.equal(c.step(.025,off).starter,false)
 assert.match(c.stands({...off,rpm:300}),/Hold I /,'while the starter turns it');assert.equal(c.stands({...off,rpm:900}),'');assert.equal(c.stands({...off,rpm:300}),'','an engine that is only slow runs')
 c.touch({gas:1,on:true},true);assert.match(c.stands(off),/Hold Start /);const b=Array.from({length:16},(_,i)=>({value:i===7?1:0,pressed:i===7}));c.pad({axes:[0,0],buttons:b});assert.match(c.stands(off),/Hold X /)
 assert.match(c.stands({...off,fuel:0}),/tank is empty/);assert.equal(c.stands({...off,wrecked:true}),'');assert.match(new Controls().stands(off,true),/Hold Start /);assert.match(new Controls().stands(off),/Hold I /)
 assert.equal(KEYS.KeyI,'starter');assert.match(readFileSync(new URL('./race/index.html',import.meta.url),'utf8'),/id="tStart"[^>]*>Start</)}
console.log('controls ok')
