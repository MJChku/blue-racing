// A scripted person at the wheel of a running race server, with the controls of the page and nothing else.
// node person.mjs ADDRESS lap|delay [keys|touch] [pace]              plain Node.js, through race/controls.js
// PLAYWRIGHT=/path/to/node_modules/playwright [CHROME=…] node person.mjs ADDRESS lap|delay|careless [keys|touch] [pace] page      the real page with real key and touch events
// pace: share of the speed that the built-in driver plans. .7 is a careful person; from about .9 this one runs out of road.
import {readFileSync} from 'node:fs'
import {createRequire} from 'node:module'
const [url,task='lap',how='keys',pace='.7',where]=process.argv.slice(2),race=new URL('../loop_transformer/race/',import.meta.url),sleep=ms=>new Promise(r=>setTimeout(r,ms)),LIMIT=900e3
const {Controls,lock}=await import('data:text/javascript,'+encodeURIComponent(readFileSync(new URL('controls.js',race),'utf8')))
const median=(l,f=.5)=>{const s=[...l].sort((a,b)=>a-b);return +s[Math.floor((s.length-1)*f)].toFixed(1)}

// Look ahead, turn towards the line, slow down for what is coming.
function steerFor(c,road,centre,pace){
 const n=road.line.length,at=(l,s)=>{const p=((s/4)%n+n)%n,i=Math.floor(p),t=p-i;return l[i]*(1-t)+l[(i+1)%n]*t},v=Math.max(5,c.v),lead=c.s+v*.09
 const place=(s,y)=>{const p=((s/4)%n+n)%n,i=Math.floor(p),t=p-i,A=centre[i],B=centre[(i+1)%n],Z=centre[(i+n-1)%n],l=Math.hypot(B[0]-Z[0],B[1]-Z[1]),tx=(B[0]-Z[0])/l,tz=(B[1]-Z[1])/l;return [A[0]+(B[0]-A[0])*t-tz*y,A[1]+(B[1]-A[1])*t+tx*y,tx,tz]}
 const look=Math.max(8,v*.55),me=place(lead,c.y+Math.sin(c.yaw)*v*.09),h=Math.atan2(me[3],me[2])+c.yaw,g=place(lead+look,at(road.line,lead+look)),dx=g[0]-me[0],dz=g[1]-me[1],f=dx*Math.cos(h)+dz*Math.sin(h),y=-dx*Math.sin(h)+dz*Math.cos(h)
 let goal=1e9;for(let d=0;d<Math.max(30,v*v/12);d+=4)goal=Math.min(goal,Math.sqrt((pace*at(road.speed,c.s+d))**2+2*5.5*Math.max(0,d-v*.2)))
 return {steer:2*y/(f*f+y*y)*(2.7+v*v*.0009)*1.12+.012*(at(road.line,c.s)-c.y)*Math.min(1,20/v),go:goal-c.v}
}
const keysFor=(m,wheel)=>({ArrowRight:m.steer-wheel>.006&&m.steer>-.01,ArrowLeft:m.steer-wheel<-.006&&m.steer<.01,ArrowUp:m.go>.3,ArrowDown:m.go<-1.5})
// How far the steering thumb is from the middle, and how high the others are on the pedals.
function thumbsFor(m,v){const most=Math.min(.6,1.2*lock(Math.max(5,v))),k=Math.min(1,Math.abs(m.steer)/most);let x=0;for(let a=0;a<=1;a+=.02)if(.45*a+.55*a**2.2<=k)x=a;return {steer:Math.sign(m.steer)*x,gas:m.go>.3?Math.min(1,.25+m.go/4):0,brake:m.go<-1.2?Math.min(.8,.15-m.go/9):0}}
const summary=c=>({laps:c.laps_done.map(x=>+x.toFixed(2)),km:+(c.s/1000).toFixed(2),incidents:c.incidents,wrecked:c.wrecked,note:c.note})

async function plain(){
 const post=async d=>{const r=await fetch(url+'/arena',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d)}),j=await r.json();if(!r.ok)throw Error(JSON.stringify(j));return j}
 let s=await post({op:'practice',person:true,alone:true,owner:[...crypto.getRandomValues(new Uint8Array(20))].map(b=>b.toString(16).padStart(2,'0')).join(''),name:'Script',weather:'Dry'});const key=s.manager
 while(s.state!=='racing'){await sleep(100);s=await post({op:'state',key})}
 const road=await post({op:'road',key}),centre=(await (await fetch(url+'/circuit')).json()).center,c=new Controls(),began=Date.now(),trip=[],felt=[];let last=performance.now(),seq=0,pressed=0,next=began+4000,lost=0
 while(Date.now()-began<(task==='delay'?25e3:LIMIT)){
  const a=s.car;if(a.finish!==null||a.wrecked||task!=='delay'&&a.laps_done.length)break
  const m=steerFor(a,road,centre,+pace)
  if(how==='touch')c.touch({...thumbsFor(m,a.v),on:true});else for(const [k,on] of Object.entries(keysFor(m,c.wheel)))c.key(k,on)
  // Delay: a light touch of the brake, until a state shows that the car has it. 7 ms steps move the press through the tick.
  if(task==='delay'){c.key('ArrowDown',false);if(!pressed&&Date.now()>next&&a.brake===0){await sleep(3+felt.length*7%23);pressed=performance.now()}if(pressed)c.brake=.05}
  const now=performance.now(),h=c.step((now-last)/1000,{v:a.v,drift:a.slip,gear:a.gear});last=now;if(pressed)h.brake=.05
  s=await post({op:'wheel',key,...h,seq:++seq,...(a.pilot.by==='driver'?{do:'take'}:{})});trip.push(performance.now()-now);if(a.pilot.by==='driver'&&seq>5)lost++
  if(pressed&&s.car.brake>0){felt.push(performance.now()-pressed);pressed=0;next=Date.now()+500}
 }
 const out={...summary(s.car),handed_over:lost,round_trip_ms:[median(trip),median(trip,.95)],...(felt.length?{input_to_answer_ms:[median(felt),median(felt,.95)],presses:felt.length}:{})}
 if(s.car.finish===null)await post({op:'finish',key});await post({op:'leave',key});return out
}

async function page(){
 const {chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT||'playwright'),glass=how==='touch'
 const b=await chromium.launch({...(process.env.CHROME?{executablePath:process.env.CHROME}:{}),args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']}),x=await b.newContext(glass?{viewport:{width:844,height:390},hasTouch:true,isMobile:true,deviceScaleFactor:1}:{viewport:{width:1280,height:720}}),p=await x.newPage(),errors=[]
 p.on('pageerror',e=>errors.push(e.message));await p.addInitScript(()=>localStorage.setItem('quality','Low'));await p.emulateMedia({reducedMotion:'reduce'});// One request in some hundred is lost, as when a network changes: whoever holds a pedal must not notice.
 if(task==='lap'){let n=0;await p.route('**/arena',r=>/"op":"wheel"/.test(r.request().postData())&&++n%400===0?r.abort():r.continue())}
 await p.goto(url+'/');await p.waitForFunction(()=>window.race?.ready,null,{polling:200,timeout:120e3})
 // Without a graphics card the picture takes so long that the page would miss its own input. It is not drawn here; all else runs.
 await p.evaluate(()=>{race.drawn=null;race.view.frame=(dt,list,me)=>{race.drawn={t:performance.now(),brake:me.brake,steering:me.steering}};race.sound.update=()=>{}});await p.addStyleTag({content:'#view,#map,#tach{display:none!important}*{backdrop-filter:none!important}'})
 await p.click('#test');await p.waitForFunction(()=>race.state?.state==='racing',null,{timeout:120e3,polling:50})
 await p.evaluate(async src=>{const f=s=>(0,eval)('('+s+')');window.lock=f(src.lock);window.steerFor=f(src.steerFor);window.keysFor=f(src.keysFor);window.thumbsFor=f(src.thumbsFor);window.PEAK=.11;window.GRIP=34;window.FULL=.6
  const key=JSON.parse(sessionStorage.raceKey)[0];window.lineData=await (await fetch('/arena',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({op:'road',key})})).json();window.centre=(await (await fetch('/circuit')).json()).center},{lock:lock+'',steerFor:steerFor+'',keysFor:keysFor+'',thumbsFor:thumbsFor+''})
 const look=()=>p.evaluate(pace=>{const c=race.state.car,m=steerFor(c,lineData,centre,pace);return {keys:keysFor(m,race.human.controls.wheel),thumbs:thumbsFor(m,c.v),c:{s:c.s,laps_done:c.laps_done,incidents:c.incidents,wrecked:c.wrecked,finish:c.finish,note:c.note,by:c.pilot.by}}},+pace)
 const down=new Set(),press=async(k,on)=>{if(on===down.has(k))return;on?down.add(k):down.delete(k);await (on?p.keyboard.down(k):p.keyboard.up(k))}
 const cdp=await x.newCDPSession(p),box=glass&&await p.evaluate(()=>Object.fromEntries(['tSteer','tGas','tBrake'].map(i=>{const r=document.getElementById(i).getBoundingClientRect();return [i,{x:r.x,y:r.y,w:r.width,h:r.height}]})));let on={},busy=false
 const send=(type,o)=>cdp.send('Input.dispatchTouchEvent',{type,touchPoints:Object.entries(o).map(([id,q])=>({id:+id,...q}))})
 async function fingers(t){
  if(busy)return;busy=true;const mid={x:box.tSteer.x+box.tSteer.w/2,y:box.tSteer.y+50},reach=Math.min(110,Math.max(48,box.tSteer.w*.4)),pedal=(q,x)=>({x:q.x+q.w/2,y:q.y+q.h-(x-.08)/1.35*q.h}),next={0:on[0]?{x:mid.x+t.steer*reach,y:mid.y}:mid}
  if(t.gas>.05)next[1]=pedal(box.tGas,t.gas);if(t.brake>.05)next[2]=pedal(box.tBrake,t.brake)
  const gone=Object.keys(on).filter(i=>!next[i]);if(gone.length)await send('touchEnd',Object.fromEntries(gone.map(i=>[i,on[i]])))      // a touchEnd lists the points that leave the glass
  await send(Object.keys(next).some(i=>!on[i])?'touchStart':'touchMove',next);on=next;busy=false
 }
 let m,began=Date.now(),lost=0,n=0
 if(task==='delay'){
  // From the moment the page hears the key until it hands over the first picture that shows the car braking.
  await press('ArrowUp',true);await sleep(1500);await press('ArrowUp',false);const l=[]
  for(let i=0;i<24;i++){
   m=await look();for(const k of ['ArrowRight','ArrowLeft'])await press(k,m.keys[k]);await sleep(60+i*7%25)
   l.push(await p.evaluate(()=>new Promise(done=>{if(race.drawn.brake>0)return done(null);const t=performance.now();dispatchEvent(new KeyboardEvent('keydown',{code:'ArrowDown'}));const f=()=>{if(race.drawn.t>t&&race.drawn.brake>0){dispatchEvent(new KeyboardEvent('keyup',{code:'ArrowDown'}));done(race.drawn.t-t)}else if(performance.now()-t>1500)done(null);else requestAnimationFrame(f)};requestAnimationFrame(f)})));await sleep(250)
  }
  const ok=l.filter(x=>x!==null);m={key_to_picture_ms:[median(ok),median(ok,.95)],presses:ok.length}
 }else while(Date.now()-began<LIMIT){
  m=await look();n++;if(m.c.finish!==null||m.c.wrecked||m.c.laps_done.length)break
  if(m.c.by==='driver'&&n>80)lost++
  if(task==='careless'){await press('ArrowUp',true);await press('ArrowRight',m.c.s>19900&&m.c.s<19960)}else if(glass)fingers(m.thumbs).catch(e=>errors.push(e.message));else for(const [k,on] of Object.entries(m.keys))await press(k,on)
  await sleep(8)
 }
 const stats=await p.evaluate(()=>{const h=race.human;return {trip:h.stats.wait,gap:h.stats.gap,behind:h.delay*1000}}),out={...(m.c?summary(m.c):m),...(m.c?{handed_over:lost}:{}),round_trip_ms:[median(stats.trip),median(stats.trip,.95)],between_states_ms:[median(stats.gap),median(stats.gap,.95)],drawn_behind_ms:Math.round(stats.behind),errors}
 if(process.env.SHOT){if(m.c&&!m.c.wrecked)await p.evaluate(()=>document.querySelector('#end').click());await p.waitForFunction(()=>!document.querySelector('#result').hidden,null,{timeout:60e3,polling:200});await sleep(2500);await p.screenshot({path:process.env.SHOT});out.result=(await p.evaluate(()=>document.querySelector('#result>div').innerText)).replace(/\n+/g,' | ')}
 await b.close();return out
}
console.log(JSON.stringify({task,how,pace:+pace,where:where==='page'?'page':'controls.js',...await (where==='page'?page():plain())}));process.exit()
