import {scene,setCircuit,length} from './scene.js'
const $=id=>document.getElementById(id),screen=$('screen'),camera=$('camera'),lens=camera.getContext('2d')
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),laps=2
const labels=['Balanced','Push','Save fuel','Slow down','Protect tyres','Report']
setCircuit(await (await fetch('/circuit')).json())
const draw=scene(screen,$('map'))
let key='',agent='',car,state,visits=0,queue=[],busy=false,reading=false,nextReport=7,lastLap=0
let received=0,nextCamera=0
async function post(path,payload){
 const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),signal:AbortSignal.timeout(45000)})
 const d=await r.json()
 if(!r.ok)throw Error(d.error?.message||'Server unavailable')
 return d
}
const api=(op,data={})=>post('/arena',{op,key,...data})
function telemetry(){
 return {speed:Math.round(car.v*3.6),lap:clamp(Math.floor(car.s/length)+1,1,laps),
   fuel:car.fuel,range:car.fuel/car.usage,life:car.life,tyreLaps:Math.max(0,(car.life-20)/car.wear),
   temp:car.temp,stress:car.stress}
}
function time(t){return Number.isFinite(t)?Math.floor(t/60)+':'+(t%60).toFixed(3).padStart(6,'0'):'–:––.–––'}
function show(){
 const t=telemetry()
 $('kmh').textContent=t.speed;$('gear').textContent=car.gear
 $('clock').textContent=time(car.time-car.lapStart);$('best').textContent=time(car.best)
 $('lap').innerHTML='0'+t.lap+' <small>/ 02</small>'
 $('fuel').innerHTML=t.fuel.toFixed(2)+' <small>L</small>'
 $('range').textContent=t.range.toFixed(1)+' laps of fuel'
 $('life').innerHTML=Math.round(t.life)+'<small>%</small>'
 $('temp').textContent=Math.round(t.temp)+'°C · '+t.tyreLaps.toFixed(1)+' laps to 20%'
 $('stress').innerHTML=Math.round(t.stress)+'<small>%</small>'
 $('strain').textContent=t.stress<36?'Low workload':t.stress<65?'Focused':'High workload'
 for(const k of ['fuel','life','stress'])$(k+'M').value=t[k]
 $('gas').style.width=car.gas*100+'%';$('brake').style.width=car.brake*100+'%'
 $('steer').style.left=clamp(46+car.steering*500,0,92)+'%'
}
function log(who,text){
 const el=document.createElement('div'),name=document.createElement('small'),p=document.createElement('p')
 el.className='msg '+(who==='You'?'you':'')
 name.textContent=who.toUpperCase()+'   ·   '+time(car.time).slice(0,-4)
 p.textContent=text;el.append(name,p);$('messages').append(el);$('messages').scrollTop=$('messages').scrollHeight
}
function update(s){
 state=s;car=s.car;car.time=s.clock
 car.others=s.grid.filter(b=>b.id!==car.id&&b.finish===null)
 car.gear=clamp(Math.ceil(car.v/11.5),1,8);car.rpm=.48+.47*(car.v%11.5)/11.5
 const rank=s.grid.findIndex(x=>x.id===car.id)+1
 $('rank').textContent='P'+rank
 $('room').textContent=s.solo?'Practice':'Room '+s.room
 $('section').textContent=car.section
 $('mode').textContent=car.mode
 $('driverName').textContent=car.name
 const list=s.grid.map((b,i)=>{
  const span=document.createElement('span');span.style.borderColor=b.color
  span.textContent=(i+1)+' '+b.name+(b.id===car.id?' •':'')
  if(b.id===car.id)span.style.color='#cefa49'
  return span
 })
 if($('grid').textContent!==list.map(x=>x.textContent).join(''))$('grid').replaceChildren(...list)
 $('roomInfo').textContent=(s.solo?'Practice':('Room '+s.room+' · '+s.grid.filter(x=>x.human).length+' teams'))+' · '+s.state
 const waiting=s.state==='waiting',done=car.finish!==null
 $('cover').hidden=!waiting&&!s.paused&&!done
 $('coverText').textContent=done?car.note+' · P'+rank:waiting?'Room '+s.room:'Paused'
 $('resume').textContent=done?'New practice':waiting?s.host?'Start race':'Waiting for host':'Resume'
 $('pause').textContent=done?'New race':waiting?s.host?'Start race':'On grid':s.solo?s.paused?'Resume':'Ⅱ Pause':'Live'
 $('pause').disabled=$('resume').disabled=!done&&(waiting?!s.host:!s.solo)
 $('resetRace').disabled=!s.solo&&!done
 $('agentPanel').hidden=!agent
 $('agentKey').value=agent
 $('neural').textContent=(agent?'Agent':'Model')+' line '+(agent?car.line:car.turn*140).toFixed(2)+' m'
 $('mix').textContent='Front wheels '+(car.steering*180/Math.PI).toFixed(2)+'° · '+car.incidents+' incidents · '+car.memory.length+' caution zones'
 for(const msg of s.events||[])log('Radio',msg)
 if(!agent&&s.state==='racing'&&!done&&!s.paused&&(car.time>=nextReport||car.lapStart>lastLap||car.stress>76&&nextReport-car.time<28)){
   if(!queue.length)queue.push('')
   nextReport=car.time+48;lastLap=car.lapStart
 }
 if(agent){
  $('look').textContent=s.connected?'Agent connected':'Waiting for agent'
  $('network').textContent=s.connected?'Agent live':'Awaiting agent'
 }
 received=performance.now()
 show()
}
async function enter(op){
 $('error').textContent=''
 const oldKey=key
 try{
  const s=await api(op,{code:$('code').value,name:$('name').value,owner:localStorage.getItem('pilot'),external:$('driver').value==='external'})
  if(oldKey)await post('/arena',{op:'leave',key:oldKey}).catch(()=>{})
  key=s.manager;agent=s.agent;localStorage.setItem('pilot',s.owner)
  sessionStorage.setItem('raceKey',JSON.stringify([key,agent]))
  visits=0;$('frames').textContent='CAMERA 320 × 192';queue=[];nextReport=7;lastLap=0;nextCamera=0
  $('messages').replaceChildren();$('history').replaceChildren()
  $('orders').textContent='No strategy request yet'
  $('status').textContent='Channel open';$('look').textContent='Camera starting'
  $('engine').textContent=agent?'External agent':'Qwen3.5-2B · Local Metal'
  $('explain').hidden=!!agent
  $('modelName').textContent=agent?'EXTERNAL DRIVER':'LOOP 2B · QWEN3.5 × 2 · METAL'
  update(s);draw(car)
  if(agent&&!$('lobby').open)$('lobby').showModal()
  if(!agent)$('lobby').close()
 }catch(e){$('error').textContent=e.message;$('lobby').showModal()}
}
async function poll(){
 if(reading||!key)return
 const active=key;reading=true
 try{const s=await api('state');if(key===active)update(s)}
 catch(e){$('network').textContent='Offline';$('status').textContent=e.message}
 finally{reading=false}
}
async function vision(){
 if(!key||busy||!car||car.finish!==null||(!queue.length&&(performance.now()<nextCamera||state.paused||state.state==='waiting'&&!agent)))return
 busy=true
 const active=key,order=queue.shift(),radio=order!==undefined
 lens.drawImage(screen,140,190,1000,280,0,0,320,192)
 const image=camera.toDataURL('image/jpeg',.86).split(',')[1]
 try{
  if(agent){
   await api('frame',{image})
   nextCamera=performance.now()+180
  }else{
   if(radio)$('status').textContent=car.name+' is on the radio…'
   const d=await post('/drive',{key,image,radio,message:order||''})
   if(active!==key)return
   $('look').textContent='Camera · '+['Hard left','Left','Straight','Right','Hard right'][d.road.indexOf(Math.max(...d.road))]+' / '+d.ms+' ms'
   $('network').textContent='Model online'
   if(d.strategy_probs){
    const p=Math.max(...d.strategy_probs)
    $('orders').textContent='Radio decision · '+labels[d.strategy_probs.indexOf(p)]+' '+Math.round(100*p)+'%'+(p<1/3?' · Held mode':'')
   }
   if(radio){
    log(car.name,d.reply||'Empty model output')
    const detail=document.createElement('div');detail.className='detail'
    detail.textContent=d.mode+' · Stress '+Math.round(car.stress)+'% · Tyres '+((car.life-20)/car.wear>=laps-car.s/length?'on target':'short')+' · Fuel '+(car.fuel/car.usage>=laps-car.s/length?'on target':'short')
    $('messages').lastChild.append(detail);$('messages').scrollTop=$('messages').scrollHeight
   }
   nextCamera=performance.now()+100
  }
  $('status').textContent='Channel open'
  $('frames').textContent='CAMERA 320 × 192 · '+(++visits)+' FRAMES'
 }catch(e){
   if(active===key){$('status').textContent=e.message;$('network').textContent='Link lost';nextCamera=performance.now()+2000}
 }finally{busy=false}
}
async function speak(text){
 if(!text.trim()||!car||car.finish!==null||queue.length>=5)return
 log('You',text)
 if(agent){await api('message',{message:text});return}
 queue.push(text);$('status').textContent='Transmitting…'
}
$('teams').onclick=()=>$('lobby').showModal()
$('close').onclick=()=>$('lobby').close()
for(const op of ['join','host','practice'])$(op).onclick=()=>enter(op)
$('copy').onclick=async()=>{await navigator.clipboard.writeText(agent);$('copy').textContent='Copied'}
$('journal').onclick=async()=>{
 let offset=0
 $('history').replaceChildren()
 const more=document.createElement('button');more.textContent='Earlier entries'
 more.onclick=async()=>{
   const d=await api('history',{offset});more.remove()
   const group=document.createElement('div')
   group.textContent=d.history.map(x=>new Date(x.ts*1000).toLocaleString()+' · '+x.place+' · '+x.kind+'\n'+x.text).join('\n\n')||'No saved entries'
   $('history').append(group)
   offset+=d.history.length
   if(d.history.length===100)$('history').append(more)
 }
 await more.onclick()
}
$('pause').onclick=$('resume').onclick=async()=>{
 if(car.finish!==null)return enter('practice')
 await api(state.state==='waiting'?'start':'pause');poll()
}
$('resetRace').onclick=()=>enter('practice')
document.querySelectorAll('.quick button').forEach(btn=>btn.onclick=()=>speak(btn.textContent))
document.querySelector('form').onsubmit=e=>{e.preventDefault();const input=e.target.querySelector('input');speak(input.value);input.value=''}
function animate(now){
 if(car){
  const dt=state.state==='racing'&&!state.paused&&car.finish===null&&(state.connected||!state.solo)?clamp((now-received)/1000,0,.1):0
  draw({...car,s:car.s+car.v*dt,others:car.others.map(b=>({...b,s:b.s+b.v*dt}))})
  vision()
 }
 requestAnimationFrame(animate)
}
const cached=sessionStorage.getItem('raceKey')
if(cached){
 ;[key,agent]=JSON.parse(cached)
 try{
  update(await api('state'));$('driver').value=agent?'external':'local';$('name').value=car.name
  $('explain').hidden=!!agent;$('engine').textContent=agent?'External agent':'Qwen3.5-2B · Local Metal'
  if(agent)$('modelName').textContent='EXTERNAL DRIVER'
 }catch{key='';agent=''}
}
if(!key)await enter('practice')
setInterval(poll,67)
requestAnimationFrame(animate)
