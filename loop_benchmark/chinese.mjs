// The page in Chinese, looked at by a program. See chinese.py, which starts the server for it.
import {mkdirSync,readFileSync,readdirSync,existsSync} from 'node:fs'
import {createRequire} from 'node:module'
import {spawn} from 'node:child_process'
const [url,lists,...rest]=process.argv.slice(2),at=rest.indexOf('--pictures'),folder=at<0?null:rest.splice(at,2)[1],loud=rest.includes('-v')&&!!rest.splice(rest.indexOf('-v'),1),{catalogue,server,race:scripts}=JSON.parse(readFileSync(lists,'utf8')),PARTS=['lobby','race','crash','garage','parts','tunnel','learn','pair','turn','narrow','lists']
const child=rest.includes('--child')&&!!rest.splice(rest.indexOf('--child'),1)
for(const n of rest)if(!PARTS.includes(n))throw Error(`No such part: ${n}. There are ${PARTS.join(' ')}`)
// Each part has a browser and a player of its own, and they run side by side.
if(!child){
 const began=Date.now(),texts=new Map(),faults=[],all=rest.length?rest:PARTS
 await Promise.all(all.map(n=>new Promise(done=>{const k=spawn(process.execPath,[process.argv[1],url,lists,n,'--child',...loud?['-v']:[],...folder?['--pictures',folder]:[]],{stdio:['ignore','pipe','inherit']});let rest='',ended=false
  const line=l=>{if(l.startsWith('{')){const d=JSON.parse(l);ended=true;d.left.forEach(([t,w])=>texts.has(t)||texts.set(t,w));faults.push(...d.faults);console.log(`${n}: ${d.left.length} texts left, ${d.faults.length} faults, ${d.time} s`)}else if(l)console.log(l)}
  k.stdout.setEncoding('utf8').on('data',d=>{const l=(rest+d).split('\n');rest=l.pop();l.forEach(line)});k.on('close',()=>{line(rest);if(!ended)faults.push(n+' ended early');done()})})))
 report(texts,faults,(Date.now()-began)/1000)
}
function report(texts,faults,time){
 for(const [t,where] of texts)console.log(`${where}\t${JSON.stringify(t)}`);for(const f of faults)console.log('FAULT '+f)
 console.log(`${texts.size} texts without Chinese, ${faults.length} faults, ${time.toFixed(0)} s`);process.exit(texts.size||faults.length?1:0)
}
const me=PARTS.indexOf(rest[0])
const {chromium}=createRequire(import.meta.url)(process.env.PLAYWRIGHT||'playwright'),began=Date.now(),left=new Map(),faults=[]
const b=await chromium.launch({...(process.env.CHROME?{executablePath:process.env.CHROME}:{}),args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage']})
const MAC={width:1440,height:860},PHONE={width:844,height:390},c=await b.newContext({viewport:MAC,locale:'zh-CN',deviceScaleFactor:1}),p=await c.newPage();p.setDefaultTimeout(240e3)
if(folder)mkdirSync(folder,{recursive:true})
p.on('pageerror',e=>faults.push('page: '+e.message+' '+(e.stack||'').split('\n').slice(1,3).join(' ')))
// The 3D picture is not needed for words, and in software it takes nearly all of the time. For pictures it is drawn, in a small window between them.
const DRAW=folder&&rest[0]!=='narrow',REST=DRAW?{width:844,height:240}:MAC;if(DRAW){await p.setViewportSize(REST);await p.addInitScript(()=>{const real=requestAnimationFrame,late=[];window.hold=false;window.requestAnimationFrame=f=>hold?late.push(f):real(f);window.goOn=()=>{hold=false;late.splice(0).forEach(f=>real(f))}})}else await p.addInitScript(()=>{const G=WebGL2RenderingContext.prototype;for(const k of ['drawElements','drawArrays','drawElementsInstanced','drawArraysInstanced','drawRangeElements'])G[k]=()=>{}})
const pilot='c'.repeat(39)+me;await p.addInitScript(x=>{localStorage.setItem('quality','Low');localStorage.setItem('pilot',x)},pilot);await p.emulateMedia({reducedMotion:'reduce'})
let page=''
const log=t=>console.log(`${((Date.now()-began)/1000).toFixed(0)} s  ${t}`)
const add=(t,where)=>{if(!left.has(t))left.set(t,where)}
// What the book lacked while this page was open, and what stands on it in English now.
async function look(name){
 page=name;const l=await p.evaluate(()=>{const l=[...words.missing];words.missing.clear();const seen=[],w=document.createTreeWalker(document.body,4);let t
  while((t=w.nextNode())){const e=t.parentElement;if(e.closest('script,style,code,#tongue,textarea,#grid,.msg:not(.pit) p,.g-say:not(.garage) p,#driverName')||!e.getClientRects().length)continue;if(/[A-Za-z]{2}/.test(t.data)&&(words.tongue.say(t.data,true)!==null||e.closest('#learn')&&!/[\u4e00-\u9fff]/.test(t.data)&&!e.closest('.l-sources')&&(t.data.match(/[A-Za-z]{2,}/g)||[]).some(w=>w.length>2&&!words.tongue.keep.has(w.toLowerCase()))))seen.push(t.data.trim())}
  for(const e of document.querySelectorAll('[title],[placeholder],[aria-label],[aria-valuetext]'))if(!e.closest('#tongue')&&e.getClientRects().length)for(const k of ['title','placeholder','aria-label','aria-valuetext']){const at=[...e.attributes].find(a=>a.name===k)?.value;if(at&&!/[\u4e00-\u9fff]/.test(at)&&(at.match(/[A-Za-z]{2,}/g)||[]).some(w=>w.length>2&&!words.tongue.keep.has(w.toLowerCase())))seen.push(k+' '+at)}
  return {l,seen}});for(const t of l.l)add(t,name);for(const t of l.seen)add(t.replace(/\d[\d.,]*\d|\d/g,'#'),name+', seen');if(loud)log(name+': '+(l.l.length+l.seen.length))
}
async function picture(name){
 if(!folder)return;
 for(const [size,k] of [[MAC,'mac'],[PHONE,'phone']]){await p.setViewportSize(size);await p.waitForTimeout(200);await drawn();await p.evaluate(()=>{window.hold=true});await p.screenshot({path:`${folder}/${name}-${k}.jpg`,type:'jpeg',quality:80,timeout:600e3});await p.evaluate(()=>window.goOn?.())
  // Text that is cut off or sticks out of its button.
  const wide=await p.evaluate(()=>[...document.querySelectorAll('button,label,th,dt,dd,h1,h2,h3,h4,b,strong')].filter(e=>{const r=e.getBoundingClientRect();return r.width&&r.bottom>0&&r.top<innerHeight&&e.scrollWidth>e.clientWidth+2&&getComputedStyle(e).display!=='inline'}).map(e=>e.textContent.slice(0,40)+' '+e.scrollWidth+'>'+e.clientWidth).slice(0,8));if(wide.length)log(`   ${name} ${k}, wider than its place: ${wide.join(' | ')}`)}
 await p.setViewportSize(REST)
}
const wait=(f,a)=>p.waitForFunction(f,a,{polling:60}),click=s=>p.evaluate(s=>{const e=document.querySelector(s);if(!e)throw Error('no '+s);e.click()},s),rest_=ms=>p.waitForTimeout(ms)
const drawn=()=>p.evaluate(async()=>{for(let i=0;i<3;i++)await new Promise(f=>requestAnimationFrame(f))})
const load=async()=>{await p.goto(url+'/');await p.evaluate(()=>{sessionStorage.clear()});await p.goto(url+'/');await wait(()=>window.race?.ready);if(await p.evaluate(()=>document.documentElement.lang)!=='zh-CN')throw Error('The page did not start in Chinese')}
const repair=()=>p.evaluate(async x=>{await fetch('/garage',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({op:'service',scope:'all',owner:x})})},pilot)
const drive=async()=>{await repair();await click('#test');await wait(()=>race.state?.state==='racing'&&race.state.car)}
const stage=what=>p.evaluate(async w=>{const r=await fetch('/stage/'+w+'?'+JSON.parse(sessionStorage.getItem('raceKey'))[0]);if(!r.ok)throw Error(w+' '+r.status)},what)

async function lobby(){
 await look('lobby');await picture('lobby')
 for(const s of ['[name=who][value=agent]','[name=driver][value=external]','[name=driver][value=local]']){await p.evaluate(s=>document.querySelector(s).click(),s);await rest_(150);await look('lobby, agent')}
 await click('[name=who][value=person]')
 for(const id of ['quality','light','motion','displays','cam','sound'])for(let i=0;i<5&&await p.$('#'+id);i++){await click('#'+id);await rest_(20)}
 await p.evaluate(()=>{const q=document.querySelector('#quality');for(let i=0;i<4&&q.textContent!=='Low';i++)q.click()});await look('settings')
 await click('#journal');await click('#network');await rest_(300);await look('network, off')
 await p.evaluate(()=>[...document.querySelectorAll('#door button')].find(b=>b.textContent==='Switch on')?.click());await rest_(1200);await look('network, on');await picture('network')
 // English and back: everything has to return as it was.
 const there=await p.evaluate(async()=>{const all=()=>{const l=[],w=document.createTreeWalker(document.querySelector('#lobby'),4);let t;while((t=w.nextNode()))if(!t.parentElement.closest('time,#tongue'))l.push(t.data);return l.join('|')};const zh=all();await words.speak('en');const en=all(),lang=document.documentElement.lang;await words.speak('zh');return {same:all()===zh,han:/[\u4e00-\u9fff]/.test(en),lang}})
 if(!there.same||there.han||there.lang!=='en')faults.push('The switch does not lead back: '+JSON.stringify(there));await click('#network')
}
async function race(){
 await drive();await rest_(1500);await look('race');await picture('race')
 await p.evaluate(()=>document.querySelector('#more').click());await p.evaluate(()=>{if(document.querySelector('#radio').classList.contains('shut'))document.querySelector('#fold').click()});await rest_(200)
 for(const t of ['进站，换雨胎，加二十升油','不进站了','刹车有点软'])await p.evaluate(t=>{const f=document.querySelector('#talk');f.querySelector('input').value=t;f.requestSubmit()},t),await rest_(350)
 await look('radio');await picture('radio');const said=await p.evaluate(()=>[...document.querySelectorAll('#messages .pit p')].map(e=>e.firstChild.data));log('   radio: '+said.join(' / '))
 await click('#hand');await rest_(500);await look('handed over');await click('#pause');await rest_(500);await look('pause');await picture('pause');await click('#resume');await rest_(300)
 await click('#end');await wait(()=>!document.querySelector('#result').hidden);await rest_(1200);await look('result');await picture('result')
}
async function crash(){
 await load();await drive();await stage('crash');await wait(()=>race.state.car.hits?.some(h=>h.closing>9));await rest_(2500);await look('crash');await picture('crash')
 await p.evaluate(()=>document.querySelector('#skip').click());if(await p.evaluate(()=>race.state.car.finish===null))await click('#end');await wait(()=>!document.querySelector('#result').hidden);await rest_(1000);await look('result of a crash');await picture('result-crash')
 await p.evaluate(()=>document.querySelector('#toMenu').click());await rest_(200);await look('lobby after a crash');await picture('lobby-crash')
 await click('#billOpen');await wait(()=>race.garage?.active);await rest_(900);await look('garage after a crash');await picture('garage-crash')
 await p.evaluate(()=>[...document.querySelectorAll('.g-tabs button')].find(b=>/Car and builds/.test(b.textContent))?.click());await rest_(200);await look('garage after a crash, car')
}
const press=t=>p.evaluate(t=>{const l=[...document.querySelectorAll('#workshop button')].filter(b=>!b.disabled&&!b.hidden&&b.textContent.trim()===t);l[0]?.click();return !!l.length},t),tab=async t=>{await press(t);await rest_(120)}
async function garage(){
 await open();await look('garage');await picture('garage')
 for(const t of ['All parts','Body and paint','Car and builds','Mechanic','Part']){await tab(t);await look('garage, '+t);await picture('garage-'+t.toLowerCase().replace(/ /g,'-'));await p.evaluate(()=>document.querySelectorAll('#workshop details').forEach(d=>d.open=true));await rest_(80);await look('garage, '+t)}
 await tab('Body and paint');await press('Shell');await rest_(100);await look('garage, shell');await tab('Car and builds')
 for(const n of await p.evaluate(()=>[...document.querySelectorAll('#workshop button')].filter(b=>/^(See the order|See the work)$/.test(b.textContent)).length?[0,1,2,3,4,5,6,7]:[])){await p.evaluate(n=>[...document.querySelectorAll('#workshop button')].filter(b=>/^(See the order|See the work|Close)$/.test(b.textContent))[n]?.click(),n);await rest_(500);await look('garage, order');if(n===3)await picture('garage-order')}
 for(const [id,b] of [['rim.fl',/^(Undo .*take off|Take off.*)$/],['rim.fl',/^Fit/],['damper.fl',/^Take off/],['disc.fl',/^(Take off|Undo .*take off)/]]){await p.evaluate(([id,b])=>{race.garage.go.select(id);[...document.querySelectorAll('#workshop button')].find(x=>new RegExp(b).test(x.textContent))?.click()},[id,b.source]);await rest_(500);await look('garage, work on '+id)}
 await tab('Car and builds');await look('garage, parts off');await tab('All parts');await look('garage, parts off');await repair()
 if(await p.evaluate(()=>!!race.garage.stand)){await p.evaluate(()=>race.garage.stand(true));await tab('Part');await p.evaluate(()=>race.garage.go.select(null));await rest_(400);await look('engine stand');await picture('engine-stand');await p.evaluate(()=>race.garage.stand(false))}
 await press('Done');await rest_(200);await look('lobby')
}
const open=async()=>{await load();await repair();await click('#garage');await wait(()=>race.garage?.active);await rest_(900)}
async function parts(){
 await open()
 // One part of each kind, all of its panel; then with a screw, and off the car.
 const ids=await p.evaluate(async()=>{const seen=new Set();return (await (await fetch('/parts')).json()).parts.filter(x=>{const k=x.id.split('.')[0];return !seen.has(k)&&seen.add(k)}).map(x=>x.id)})
 for(let i=0;i<ids.length;i+=20)await p.evaluate(async l=>{for(const id of l){race.garage.go.select(id);await new Promise(r=>setTimeout(r,12));document.querySelector('#workshop [data-screw]')?.click();await new Promise(r=>setTimeout(r,8))}},ids.slice(i,i+20))
 await look('garage, every kind of part');await p.evaluate(()=>race.garage.go.select('damper.fl'));await rest_(250);await picture('garage-part')
}
async function tunnel(){
 await open()
 if(await p.evaluate(()=>!!race.garage.wind)){await p.evaluate(()=>race.garage.wind(true));await rest_(300);await look('wind tunnel');await p.evaluate(()=>race.garage.tunnel.run());await wait(()=>race.garage.tunnel.last||!race.garage.tunnel.busy);await rest_(1500);await look('wind tunnel, numbers');await picture('wind-tunnel');await p.evaluate(()=>race.garage.wind(false))}
}
// The language is changed in the middle of things: all of the page follows at once, both ways, and says the same as before.
async function turn(){
 const all=()=>p.evaluate(()=>{const l=[],w=document.createTreeWalker(document.body,4);let t;while((t=w.nextNode())){const e=t.parentElement;if(!e.closest('script,style,#tongue,textarea,#learn .l-sources')&&e.getClientRects().length&&t.data.trim())l.push(t.data.trim())}return l})
 const both=async(name,ms=400)=>{await p.evaluate(()=>words.speak('en'));await rest_(ms);const en=(await all()).filter(t=>/[\u4e00-\u9fff]/.test(t));for(const t of en)faults.push(`${name}, turned to English, still says ${t}`)
  await p.evaluate(()=>words.speak('zh'));await rest_(ms);await p.evaluate(()=>words.missing.clear());await look(name+', turned back');if(!(await all()).some(t=>/[\u4e00-\u9fff]/.test(t)))faults.push(name+': no Chinese after turning back')}
 await both('lobby');await drive();await rest_(1200);await both('drive');await click('#pause');await rest_(300);await both('pause');await click('#resume')
 await click('#end');await wait(()=>!document.querySelector('#result').hidden);await rest_(900);await both('result')
 await open();for(const t of ['Part','All parts','Body and paint','Car and builds','Mechanic']){await tab(t);await both('garage, '+t)}
 await tab('Part');await p.evaluate(()=>race.garage.go.select('damper.fl'));await rest_(200);await both('garage, a part');await press('Done')
 if(await p.$('#learnIt')){await click('#learnIt');await wait(()=>document.querySelector('#learn .l-split'));await rest_(300);await both('learn',2000)}
}
// A phone held upright, 375 points wide, and on its side, in both languages: no text is wider than its button, and nothing sticks out of the screen.
async function narrow(){
 const tight=async name=>{for(const l of ['zh','en'])for(const [width,height] of [[844,390],[375,812]]){await p.setViewportSize({width,height});await p.evaluate(l=>words.speak(l),l);await rest_(l==='en'||/learn/.test(name)?400:200);const out=await p.evaluate(()=>{const l=[],scrolls=e=>{for(let x=e.parentElement;x;x=x.parentElement)if(/auto|scroll|hidden/.test(getComputedStyle(x).overflowX))return x!==document.body&&x!==document.documentElement;return false}
   for(const e of document.querySelectorAll('button,label,summary,h1,h2,h3,h4,p,b,strong,span,dt,dd,th,td,input')){const r=e.getBoundingClientRect(),c=getComputedStyle(e);if(!r.width||!r.height||c.visibility==='hidden'||c.opacity==='0'||!e.textContent.trim())continue;const t=e.innerText?.trim().replace(/\s+/g,' ').slice(0,50)
    if(c.display!=='inline'&&c.textOverflow!=='ellipsis'&&!/auto|scroll/.test(c.overflowX)&&e.scrollWidth>e.clientWidth+2)l.push(`${t} is ${e.scrollWidth-e.clientWidth} wider than its ${e.tagName.toLowerCase()}`);else if((r.right>innerWidth+2||r.left<-2)&&!scrolls(e))l.push(`${t} sticks out of the screen, ${Math.round(r.left)} to ${Math.round(r.right)}`)}
   for(const e of document.querySelectorAll('.g-body,.l-body,#lobby,#result>div,#radio,#messages'))if(e.getClientRects().length&&e.scrollWidth>e.clientWidth+2)l.push(`${e.className||e.id} can be pushed sideways by ${e.scrollWidth-e.clientWidth}`)
   return [...new Set(l)]});for(const t of out)faults.push(`${name}, ${l}, ${width} wide: ${t}`)}
  await p.evaluate(()=>words.speak('zh'));await rest_(100);if(folder)await p.screenshot({path:`${folder}/${name.replace(/\W+/g,'-')}-upright.jpg`,type:'jpeg',quality:80,timeout:200e3})}
 await p.setViewportSize({width:375,height:812});await tight('lobby');await click('#network');await rest_(300);await tight('network');await click('#network')
 await drive();await rest_(1200);await tight('drive');await p.evaluate(()=>{document.querySelector('#more').click();if(document.querySelector('#radio').classList.contains('shut'))document.querySelector('#fold').click()});await rest_(200);await tight('radio')
 await click('#end');await wait(()=>!document.querySelector('#result').hidden);await rest_(900);await tight('result')
 await open();for(const t of ['Part','All parts','Body and paint','Car and builds','Mechanic']){await tab(t);await tight('garage, '+t)}
 await tab('Part');await p.evaluate(()=>race.garage.go.select('damper.fl'));await rest_(200);await tight('garage, a part');await press('Done')
 if(!await p.$('#learnIt'))return
 await click('#learnIt');await wait(()=>document.querySelector('#learn .l-split'));await rest_(200);await tight('learn');for(const k of [1,2,3,4]){await p.evaluate(k=>document.querySelectorAll('#learn [role=tab]')[k].click(),k);await rest_(400);await tight('learn, tab '+k)}
}
// The page before the game. It has a dictionary of its own, because a device that is not in yet gets nothing else.
async function pair(){
 if(!existsSync(scripts+'/pair.html'))return log('no pairing here')
 const own=/id="tongue"/.test(readFileSync(scripts+'/pair.html','utf8')),home=own?scripts:new URL('../loop_transformer/race',import.meta.url).pathname   // a branch without it gets the one of this branch
 const at='http://pair.test',lan=readFileSync(scripts+'/../lan.py','utf8').split('def pair(')[1].split('    def ')[0],reasons=[...lan.matchAll(/Closed\('([^']+)'/g)].map(m=>m[1]);let said=''
 await p.route(at+'/**',r=>{const n=new URL(r.request().url()).pathname;return n==='/rooms'?r.fulfill({status:401,json:{}}):n==='/pair'?r.fulfill({status:403,json:{error:{message:said}}}):r.fulfill({path:home+(n==='/'?'/pair.html':n)})})
 await p.goto(at+'/');const shown=()=>p.evaluate(()=>[document.title,...[...document.querySelectorAll('label,form button,#say')].map(e=>e.textContent)]),english=l=>l.forEach(t=>/[A-Za-z]{3}/.test(t.replace('Slipstream',''))&&add(t,'pairing page'))
 english(await shown());await picture('pair')
 for(said of reasons){await p.evaluate(()=>{const c=document.querySelector('#code');c.value='ABCD2345';c.form.requestSubmit()});await p.waitForFunction(()=>!document.querySelector('form button').disabled);english((await shown()).slice(3))}
 await click('#tongue [value=en]');if((await shown())[2]!=='Join')faults.push('pairing page: the switch does nothing')
}
async function lessons(){
 await load();if(!await p.$('#learnIt'))return log('no lessons here');await click('#learnIt');await wait(()=>document.querySelector('#learn .l-split'));await look('learn');await picture('learn')
 const n=await p.evaluate(()=>document.querySelectorAll('#learn nav button').length)
 for(let i=0;i<n;i++){await p.evaluate(i=>document.querySelectorAll('#learn nav button')[i]?.click(),i);await rest_(110);if(i===6||i===12)await picture('learn-part')}
 await look('learn, parts')
 for(const k of [1,2,3,4]){await p.evaluate(k=>document.querySelectorAll('#learn [role=tab]')[k].click(),k);await rest_(500);await look('learn, tab '+k);await picture('learn-tab-'+k)
  const cards=await p.evaluate(()=>document.querySelectorAll('#learn .l-cards button').length);for(let i=0;i<cards;i++){await p.evaluate(([k,i])=>{document.querySelectorAll('#learn [role=tab]')[k].click()},[k,i]);await rest_(60);await p.evaluate(i=>document.querySelectorAll('#learn .l-cards button')[i]?.click(),i);await rest_(60)
   if(k===1&&i===0){await p.evaluate(()=>{document.querySelectorAll('#learn .l-guess input')[1].click();document.querySelector('#learn .go').click()});await wait(()=>document.querySelector('#learn .l-verdict,#learn .l-out [role=alert]'));await rest_(200);await picture('learn-experiment')}
   if(k===2)for(let j=0;j<8&&await p.evaluate(()=>{const b=document.querySelector('#learn .l-next .go');if(!b||/完成|Done/.test(b.textContent))return false;b.click();return true});j++)await rest_(30)
   if(k===2&&i===1)await picture('learn-lesson');await look('learn, tab '+k+' card '+i)}}
 for(const i of [0,1]){await p.evaluate(()=>document.querySelectorAll('#learn [role=tab]')[4].click());await rest_(400);await p.evaluate(i=>[...document.querySelectorAll('#learn .l-row button')].slice(-2)[i]?.click(),i);await rest_(900);await look('learn, example '+i);await picture('learn-drive-'+i)}
}
// Literals in the scripts that look like text. A part of a sentence counts as known when a text of the book contains it.
const {literals,shown}=await import('./literals.mjs')
async function inScripts(){
 const files=[...readdirSync(scripts),...existsSync(scripts+'/shop')?readdirSync(scripts+'/shop').map(f=>'shop/'+f):[]].filter(f=>f.endsWith('.js')&&!/^(scene|words|pair)\.js$|worklet/.test(f)),l=[]
 for(const f of files){const seen=new Set();for(const {s,line} of literals(readFileSync(scripts+'/'+f,'utf8')))if(shown(s,f)&&!seen.has(s)){seen.add(s);l.push([f+':'+line,s])}}
 await list(l,true)
}
async function list(l,part){
 const bad=await p.evaluate(async([l,part])=>{const t=words.tongue,book=await (await fetch('/zh.json')).json(),keep=new Set(book.keep),keys=part?Object.values((b=>({...b.texts,terms:b.terms,at:Object.assign({},...b.at.map(a=>a.texts||{}))}))(book)).flatMap(Object.keys).map(k=>k.toLowerCase().replace(/\{\w*\}|\d+/g,'#').replace(/\s+/g,' ')).join('\n'):''
  const known=s=>t.say(s,true)!==null||(s.match(/[A-Za-z]{2,}/g)||[]).every(w=>keep.has(w.toLowerCase()))||part&&s.toLowerCase().replace(/\d[\d.,]*/g,'#').split(/\{\}|\n/).every(x=>{x=x.replace(/\s+/g,' ').trim();return x.replace(/[^a-z]/g,'').length<3||keys.includes(x)||keys.includes(x.replace(/^[^a-z#]+|[^a-z#%)]+$/g,''))})
  const out=[];for(const [at,s] of l){const try_=[s,s.replace(/([a-z])\{\}/g,'$1'),s.replace(/([a-z])\{\}/g,'$1s')].some(s=>['7','Hatzenbach','Damper, front left','Wheel nut'].some(x=>known(s.replace(/\{\}/g,x))));if(!try_)out.push([at,s])}words.missing.clear();return out},[l,part])
 for(const [at,s] of bad)add(s,at)
}
const jobs={lobby,race,crash,garage,parts,tunnel,learn:lessons,pair,turn,narrow,lists:async()=>{await list(catalogue);await list(server);await inScripts()}}
try{await load();await jobs[rest[0]]()}catch(e){faults.push(`${rest[0]}, after ${page}: ${e.message.split('\n')[0]}`)}
console.log(JSON.stringify({left:[...left],faults,time:Math.round((Date.now()-began)/1000)}));await Promise.race([b.close(),new Promise(r=>setTimeout(r,5e3))]);process.exit()
