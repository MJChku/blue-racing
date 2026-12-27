// Keys, stick, thumbs and tilt become steering, throttle, brake and gear. Run with: node test_controls.mjs
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
const src=readFileSync(new URL('./race/controls.js',import.meta.url),'utf8'),{Controls,lock,shake}=await import('data:text/javascript,'+encodeURIComponent(src))
const car=(v,o={})=>({v,drift:0,gear:3,...o}),run=(c,n,k)=>{let r;for(let i=0;i<n;i++)r=c.step(.025,k);return r}
{const c=new Controls();c.key('ArrowRight',true);const a=c.step(0,car(40)).steer;assert(a>0&&a<.03,'the first step comes with the press, and is small: '+a)
 const b=run(c,30,car(40)).steer;assert(Math.abs(b-lock(40))<1e-9);c.key('ArrowRight',false);assert.equal(run(c,40,car(40)).steer,0)}
{for(const v of [8,20,40,70]){const c=new Controls();c.key('KeyA',true);let n=0;while(c.step(.025,car(v)).steer>-lock(v)+1e-9)n++;assert(n*.025<1.4&&n*.025>.2,'full lock at '+v+' m/s after '+n*.025+' s')}
 assert(lock(10)>lock(30)&&lock(30)>lock(80)&&lock(80)>.11)}
{const c=new Controls();c.key('ArrowLeft',true);assert(run(c,60,car(40,{drift:-.4})).steer<-lock(40)-.3,'a slide to the left lets more lock be reached on that side');const d=new Controls();d.key('ArrowRight',true);assert(run(d,60,car(40,{drift:-.4})).steer<=lock(40)+1e-9)}
{const c=new Controls();c.key('ArrowDown',true);assert.equal(run(c,40,car(30)).gear,0);let r=run(c,40,car(0));assert.equal(r.gear,-1);assert(r.throttle>.9&&r.brake===0,'at rest the brake becomes reverse');c.key('ArrowDown',false);c.key('ArrowUp',true);r=c.step(.025,car(-5));assert(r.gear===-1&&r.brake>0);run(c,40,car(-5));r=run(c,5,car(0));assert(r.gear===0&&r.throttle>.9)}
{const c=new Controls();c.manual=true;assert.equal(c.step(.025,car(30)).gear,3);c.key('KeyE',true);assert.equal(c.step(.025,car(30)).gear,4);c.key('KeyE',true);assert.equal(c.step(.025,car(30)).gear,4,'a key that stays down shifts once');for(let i=0;i<9;i++){c.key('KeyQ',true);c.step(.025,car(30));c.key('KeyQ',false)}assert.equal(c.gear,-1)}
{const c=new Controls(),pad=(x,g=0,b=0,on=[])=>({axes:[x],buttons:[...Array(17)].map((_,i)=>({value:i===7?g:i===6?b:0,pressed:on.includes(i)}))});c.pad(pad(.05));assert.equal(c.step(.025,car(30)).steer,0,'dead zone');c.pad(pad(.5,.4,.2));const r=c.step(.025,car(30));assert(r.steer>0&&r.steer<lock(30)*.6&&r.throttle===.4&&r.brake===.2);assert(c.touched);assert.equal(c.pad(pad(0,0,0,[8])).hand,true);assert.equal(c.pad(pad(0,0,0,[8])).hand,false);c.pad(null);assert.equal(c.active,false)}
{const c=new Controls();c.touch({steer:-1,on:true});assert(c.touched&&c.step(.025,car(30)).steer<-lock(30));c.touch({steer:0,on:false});c.tilt(.2);assert(c.step(.025,car(30)).steer>0);c.release();c.tilt(null);const r=c.step(.025,car(30));assert.deepEqual([r.steer,r.throttle,r.brake],[0,0,0])}
{const s=shake({v:50,kerb_load:[9000,0,0,0],stop_load:[0,0,0,0]});assert(s.weak>.9&&s.strong===0);assert.deepEqual(shake({v:0}),{strong:0,weak:0})}
console.log('controls ok')
