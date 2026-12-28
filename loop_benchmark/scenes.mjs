// Every scene of the real page, drawn with a real shader compiler. See scenes.py, which starts the server for it.
// A fault is: a program that does not link, a warning or an error of three.js, WebGL or the page, and an answer of the server that is an error.
import {mkdirSync} from 'node:fs'
import {createRequire} from 'node:module'
const [url,...rest]=process.argv.slice(2),QUALITIES=['High','Medium','Low','Ultra'],at=rest.indexOf('--pictures'),folder=at<0?null:rest.splice(at,2)[1]
const asked=QUALITIES.filter(q=>rest.includes(q)),words=rest.filter(w=>!QUALITIES.includes(w)),{chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT||'playwright')
const b=await chromium.launch({...(process.env.CHROME?{executablePath:process.env.CHROME}:{}),args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage']})
const p=await b.newPage({viewport:{width:320,height:200}}),LONG=600e3,faults=[],began=Date.now();p.setDefaultTimeout(LONG);if(folder)mkdirSync(folder,{recursive:true})
let playing='',scene='start',drawn=0,programs=0
const fault=t=>{t=t.replace(/\s+/g,' ').slice(0,600);if(!faults.some(f=>f.scene===scene&&f.t===t)){faults.push({scene,t});console.log('FAULT',scene+':',t)}}
p.on('pageerror',e=>fault('page: '+e.message+' '+(e.stack||'').split('\n')[1]));let loaded=0
p.on('response',r=>{if(r.status()<400)return;let d={};try{d=JSON.parse(r.request().postData()||'{}')}catch{}
 fault(`answer ${r.status()} to ${r.url()}, op ${d.op}, race ${String(d.key).slice(0,6)}, ${((Date.now()-loaded)/1000).toFixed(1)} s after loading; now in race ${String(playing).slice(0,6)}`)})
// A slow software renderer makes Chromium complain about speed; that is no fault of the page.
p.on('console',m=>{const t=m.text();if((m.type()==='error'||m.type()==='warning')&&!/GPU stall|Failed to load resource/.test(t))fault(m.type()+': '+t)})
await p.addInitScript(()=>{
 // three.js looks at a program only when it is first used. Here each one is asked, with the name of its material and the words of the compiler.
 const G=WebGL2RenderingContext.prototype,link=G.linkProgram,all=[];G.linkProgram=function(q){link.call(this,q);all.push({gl:this,q,parts:this.getAttachedShaders(q)})}
 window.programsSeen=()=>{const bad=[];let n=0;for(const {gl,q,parts} of all.splice(0)){if(!gl.isProgram(q))continue;n++;if(gl.getProgramParameter(q,gl.LINK_STATUS))continue
  const name=/#define SHADER_NAME (.*)/.exec(gl.getShaderSource(parts[0])||'')?.[1]||'?',type=/#define SHADER_TYPE (.*)/.exec(gl.getShaderSource(parts[0])||'')?.[1]||'?';bad.push(`program ${type} ${name}: ${gl.getProgramInfoLog(q)} ${parts.map(s=>gl.getShaderInfoLog(s)||'').join(' ')}`)}
  const gl=window.race?.view?.renderer.getContext(),e=gl?gl.getError():0;if(e&&e!==gl.CONTEXT_LOST_WEBGL)bad.push('WebGL error '+e);if(gl?.isContextLost())bad.push('the context is lost');return {n,bad}}
})
const wait=(f,a)=>p.waitForFunction(f,a,{polling:100,timeout:LONG}),click=s=>p.evaluate(s=>{const e=document.querySelector(s);if(!e)throw Error('no '+s);e.click()},s)
// The garage draws only when something moves there, so a while without a new picture is enough.
const pictures=async n=>{const from=await p.evaluate(()=>{window.idle=0;const t=()=>{window.idle++;requestAnimationFrame(t)};if(!window.ticking){window.ticking=true;t()}return race.view.renderer.info.render.frame});await wait(([v,least])=>race.view.renderer.info.render.frame>=v||race.garage?.active&&window.idle>=least,[from+n,n+6])}
async function show(name,go,n=3){
 scene=quality+' '+name
 try{await go();await pictures(n);if(folder)await p.screenshot({path:`${folder}/${scene.replace(/\W+/g,'-')}.jpg`,type:'jpeg',timeout:LONG,style:'body *{visibility:hidden!important}#view{visibility:visible!important}'});const r=await p.evaluate(()=>programsSeen());programs+=r.n;r.bad.forEach(fault);drawn++;console.log(`${((Date.now()-began)/1000).toFixed(0)} s  ${scene}: ${r.n} new programs`)}
 catch(e){fault('cannot be shown: '+e.message)}
}
// Each load forgets the race before it. Otherwise the page goes back to it, and its last question about it gets the answer 410, as it should.
const want=n=>!words.length||words.some(w=>n.includes(w)),load=async(weather,end='')=>{await p.goto(url+'/');await p.evaluate(([q,w])=>{sessionStorage.clear();localStorage.setItem('quality',q);localStorage.setItem('weather',w);localStorage.setItem('pilot','s'.repeat(40))},[quality,weather]);loaded=Date.now();await p.goto(url+'/'+end);await wait(()=>window.race?.ready)}
// A car from the crash before cannot start, so the crew repairs it first.
const repair=()=>p.evaluate(async()=>{const r=await fetch('/garage',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({op:'service',scope:'all',owner:'s'.repeat(40)})});if(!r.ok)throw Error('repair '+r.status+' '+await r.text())})
const drive=async()=>{await repair();await click('#test');await wait(()=>race.state?.state==='racing'&&race.state.car);playing=await p.evaluate(()=>JSON.parse(sessionStorage.getItem('raceKey'))[0])},camera=c=>p.evaluate(c=>{for(let i=0;i<9&&race.view.camera!==c;i++)document.querySelector('#cam').click();if(race.view.camera!==c)throw Error('no camera '+c)},c)
// scenes.py puts the car into a crash or before its box; what follows is the work of the engine.
const stage=async what=>{await p.evaluate(async w=>{const r=await fetch('/stage/'+w+'?'+JSON.parse(sessionStorage.getItem('raceKey'))[0]);if(!r.ok)throw Error(w+' '+r.status)},what)}
const CAMERAS=['Chase','Cockpit','Passenger','Bonnet','Trackside']
let quality
for(quality of asked.length?asked:QUALITIES){
 if(['lobby','garage','stand','tunnel'].some(want)){
  await show('lobby',()=>load('Dry'))
  if(['garage','stand','tunnel'].some(want)){
   await show('garage',async()=>{await click('#garage');await wait(()=>race.garage?.active)})
   await show('garage, part chosen and seen through',()=>p.evaluate(()=>{const u=[...document.querySelectorAll('#garageUi button,#workshop button')];race.garage.go.select('wing');u.find(b=>/See through/.test(b.textContent))?.click()}))
   await show('engine stand',()=>p.evaluate(()=>race.garage.stand(true)));await p.evaluate(()=>race.garage.stand(false))
   await show('wind tunnel',()=>p.evaluate(()=>race.garage.wind(true)))
   // The smoke exists only once the wind has been worked out.
   await show('wind tunnel, smoke',async()=>{await p.evaluate(()=>{race.garage.tunnel.run()});await wait(()=>race.garage.tunnel.air&&!race.garage.tunnel.busy)},12);
   await show('wind tunnel, pressure colours',()=>p.evaluate(()=>{const e=[...document.querySelectorAll('#garageUi button,#workshop button')].find(b=>b.textContent==='Pressure colours');if(!e)throw Error('no button');e.click()}));await p.evaluate(()=>race.garage.wind(false))
  }
 }
 if(['dry','replay'].some(want)){
  await load('Dry');await show('dry start',drive);for(const c of CAMERAS)await show('dry '+c,()=>camera(c))
  await show('dry Evening',async()=>{await camera('Chase');await p.evaluate(()=>race.view.setLight('Evening'))});await show('dry Overcast',()=>p.evaluate(()=>race.view.setLight('Overcast')))
  // The replay of a crash, with a few seconds of this drive in place of the crash.
  await show('replay',async()=>{await p.evaluate(async()=>{const l=[];for(let i=0;i<30;i++){const s=race.state;if(s?.car&&s.clock!==l.at(-1)?.clock)l.push({clock:s.clock,cars:s.grid.map(b=>b.id===s.car.id?{...b,...s.car}:b)});await new Promise(r=>setTimeout(r,120))}
   const mid=l[l.length>>1].clock;dispatchEvent(new CustomEvent('moment',{detail:{frames:l.map(f=>({...f,clock:f.clock-mid})),me:race.state.car.id,back(){}}}))});await wait(()=>document.body.classList.contains('replay'))},2)
 }
 // Sparks, smoke, dents, parts that come off, and the replay that the page starts by itself after a hard hit; dry and on the wet road.
 for(const weather of ['Dry','Rain'])if(want('crash')){
  await load(weather);await show('crash '+weather+', before',drive);if(weather==='Rain')await wait(()=>race.state.weather?.water>.05)
  await show('crash '+weather+', hit',async()=>{await camera('Chase');await stage('crash');await wait(()=>race.state.car.hits?.some(h=>h.closing>9))},4)
  await show('crash '+weather+', replay',()=>wait(()=>document.body.classList.contains('replay')),6);await p.evaluate(()=>document.querySelector('#skip').click());await wait(()=>!document.body.classList.contains('replay'))
  for(const c of ['Chase','Cockpit','Trackside'])await show('crash '+weather+', after, '+c,()=>camera(c),4)
  const [loose,harm]=await p.evaluate(()=>[race.state.loose?.length||0,JSON.stringify(race.state.car.damage)]);console.log(`   ${loose} loose parts, damage ${harm}`);if(!loose)fault('no part came off: the scene does not show what it should')
 }
 if(want('pits')){
  await load('Dry');await show('pits, before',drive);await stage('box');await wait(()=>race.state.car.stop?.state==='work')
  await p.waitForTimeout(3000);await click('#pause');await wait(()=>race.state.paused)      // the crew stays at the car for all three cameras
  for(const c of ['Chase','Passenger','Trackside'])await show('pits, crew at work, '+c,()=>camera(c),5)
 }
 if(want('wet')){await load('Rain');await show('wet start with rivals',async()=>{await repair();await click('#practice');await wait(()=>race.state?.car&&race.state.grid.length>1)});await wait(()=>race.state.state==='racing');await wait(()=>race.state.weather?.water>.05||race.state.weather?.rain>.2);for(const c of ['Chase','Cockpit','Trackside'])await show('wet '+c,()=>camera(c),6)}
}
// The speed test goes through High and Medium by itself.
quality='Any';if(want('gauge'))await show('gauge',async()=>{quality='High';await load('Dry','?gauge');await wait(()=>document.querySelector('#gauge.done'))},0)
console.log(`${drawn} scenes, ${programs} programs, ${faults.length} faults, ${((Date.now()-began)/1000).toFixed(0)} s`);await b.close();process.exit(faults.length||!drawn?1:0)
