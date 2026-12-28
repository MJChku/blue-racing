// Two scripted people in one race: the host on this computer, and a guest who comes in through "Play on this network" over a bad Wi-Fi.
// Run by together.py: node together.mjs HOST_ADDRESS GUEST_ADDRESS CODE, the state of the air goes to standard output as `AIR …`.
import {createRequire} from 'node:module'
import {readFileSync} from 'node:fs'
import * as hands from './hands.mjs'
const [home,away,code,which]=process.argv.slice(2),sleep=ms=>new Promise(r=>setTimeout(r,ms)),{chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT||'playwright')
const {force}=await import('data:text/javascript,'+encodeURIComponent(readFileSync(new URL('../loop_transformer/race/controls.js',import.meta.url),'utf8')))
// A browser for each: without a graphics card one page would hold up the other.
const launch=()=>chromium.launch({env:{...process.env,DISPLAY:''},...(process.env.CHROME?{executablePath:process.env.CHROME}:{}),args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--host-resolver-rules=MAP anna.local 127.0.0.2']}),browsers=[],errors=[],air=x=>console.log('AIR '+x)
const text=Object.fromEntries(['steerFor','pushFor','press','keysFor'].map(k=>[k,hands[k]+'']))
let road
async function page(name){
 const b=await launch();browsers.push(b);const x=await b.newContext({viewport:{width:640,height:400},ignoreHTTPSErrors:true}),p=await x.newPage();p.on('pageerror',e=>errors.push(name+': '+e.message))
 await p.addInitScript(()=>{window.requestAnimationFrame=f=>setTimeout(()=>f(performance.now()),window.race?.ready?100:3000);localStorage.setItem('quality','Low');localStorage.setItem('garageStart','done')});await p.emulateMedia({reducedMotion:'reduce'});return p
}
// Without a graphics card the picture would take all the time there is. It is not drawn; all else runs.
async function seat(p){
 await p.waitForFunction(()=>window.race?.ready,null,{polling:200,timeout:120e3}).catch(e=>{throw Error(errors.join()||e.message)})
 await p.addStyleTag({content:'#view,#map,#tach{display:none!important}*{backdrop-filter:none!important}'})
 await p.evaluate(({text,force,road})=>{
  race.view.frame=()=>{};race.sound.update=()=>{};const f=s=>(0,eval)('('+s+')');window.force=f(force);window.mind={at:0,t:0,speed:0};for(const k in text)window[k]=f(text[k])
  window.log={you:0,driver:0,lost:[],gaps:[],by:'',at:0,clock:0,still:0};let from=0,why='',beat=performance.now()
  setInterval(()=>{
   const s=race.state,now=performance.now();log.still=Math.max(log.still,now-beat);beat=now;if(!s||s.state!=='racing')return
   const c=s.car;if(s.clock!==log.clock){if(log.at)log.gaps.push(now-log.at);log.at=now;log.clock=s.clock}
   if(c.finish!==null)return
   if(c.pilot.by!==log.by){if(log.by==='you'){from=now;why=c.pilot.why}else if(from)log.lost.push([why,Math.round(now-from)]);log.by=c.pilot.by}
   log[c.pilot.by]++
   const m=steerFor(c,road,road.centre,.5),k=keysFor(m,{...c,time:s.clock});for(const n in k)if(k[n]!==race.human.controls.held.has(n==='ArrowUp'?'gas':n==='ArrowDown'?'brake':n==='ArrowLeft'?'left':'right'))race.human.controls.key(n,k[n])
  },10)},{text,force:force+'',road})
}
const read=async p=>{const o=await p.evaluate(()=>{const l=log,c=race.state.car,o={you:l.you/Math.max(1,l.you+l.driver),lost:l.lost,gaps:l.gaps,trip:race.human.stats.wait.slice(-300),by:c.pilot.by,km:c.s/1000,note:c.note,finish:c.finish,incidents:c.incidents,lag:race.state.lag,still:Math.round(l.still),status:document.querySelector('#wheelNote').hidden?'':document.querySelector('#wheelNote').textContent};l.you=l.driver=0;l.lost=[];l.gaps=[];l.still=0;return o})
 const q=(l,f)=>l.length?Math.round([...l].sort((a,b)=>a-b)[Math.floor((l.length-1)*f)]):null
 return {at_the_wheel:+o.you.toFixed(3),taken_over:o.lost,between_states_ms:[q(o.gaps,.5),q(o.gaps,.95),q(o.gaps,1)],round_trip_ms:[q(o.trip,.5),q(o.trip,.95)],by:o.by,km:+o.km.toFixed(2),incidents:o.incidents,page_stood_still_ms:o.still,lag:o.lag,note:o.note,says:o.status}}
const h=await page('host'),g=await page('guest'),out={}
await h.goto(home+'/');road=await (await fetch(home+'/road')).json();road.centre=(await (await fetch(home+'/circuit')).json()).center
await seat(h);await g.goto(away+'/#'+code);await seat(g)
await h.fill('#name','Anna');await h.click('#host');await g.waitForSelector('#door .go');await g.fill('#name','Bea');await g.click('#door .go');await g.waitForFunction(()=>race.state?.grid.length===2)
await sleep(300);await h.click('#resume');await h.waitForFunction(()=>race.state?.state==='racing',null,{timeout:120e3,polling:50});await sleep(4000)
const say=async(name)=>{const r={guest:await read(g).catch(e=>({gone:e.message.slice(0,80)})),host:await read(h)};console.log('GOT '+JSON.stringify({[name]:r}))},part=async(name,weather,ms)=>{await read(g);await read(h);if(weather)air(weather);await sleep(ms);await say(name)}
const parts={
 good:()=>part('good','0.002 0.002 0 0',12e3),
 breaks:async()=>{await read(g);await read(h);for(let i=0;i<3;i++){air('down');await sleep(1500);air('0.004 0.003 0 0');await sleep(4500)}await say('breaks of 1.5 s')},
 busy:()=>part('busy','0.008 0.01 4 0.2',25e3),
 lid:async()=>{await read(g);await read(h);await g.evaluate(()=>race.human.away());air('down');await sleep(20e3);air('0.004 0.003 0 0');await sleep(6e3);await say('lid shut for 20 s')},
 reload:async()=>{await read(h);await g.reload({waitUntil:'commit',timeout:120e3});const t=Date.now();await seat(g);await sleep(6e3);await say('reloaded, page ready after '+Math.round((Date.now()-t-6e3)/1000)+' s')},
 long:async()=>{air('down');await sleep(66e3);air('0.004 0.003 0 0');await sleep(8e3);await say('away for 66 s');console.log('GOT '+JSON.stringify({'page then':await g.evaluate(()=>[document.body.className,...['error','status','coverText','wheelNote','place','ending'].map(i=>document.getElementById(i)?.innerText).filter(Boolean)])}))}}
for(const k of which?which.split(','):Object.keys(parts))await parts[k]()
console.log('GOT '+JSON.stringify({errors:[...new Set(errors)]}));await Promise.all(browsers.map(b=>b.close()));process.exit(0)
