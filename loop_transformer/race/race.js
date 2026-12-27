import {scene,setCircuit,length} from './scene.js'
import {createView,CAMERAS,QUALITY} from './view.js'
const $=id=>document.getElementById(id),camera=$('camera'),lens=camera.getContext('2d')
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),mix=(a,b,t)=>a+(b-a)*t,laps=2
const labels=['Balanced','Push','Save fuel','Slow down','Protect tyres','Report']
let key='',agent='',car,state,visits=0,queue=[],busy=false,reading=false,nextReport=7,lastLap=0
let received=0,nextCamera=0,view,history=[],menu=true,last=performance.now(),playhead=null,alertUntil=0

const course=await (await fetch('/circuit')).json()
setCircuit(course)
// The driver's camera keeps its original renderer. Its steering readout was calibrated on these images.
const screen=Object.assign(document.createElement('canvas'),{width:1280,height:720})
const draw=scene(screen,Object.assign(document.createElement('canvas'),{width:340,height:212}))

async function post(path,payload){
 const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),signal:AbortSignal.timeout(45000)})
 const d=await r.json()
 if(!r.ok)throw Error(d.error?.message||'Server unavailable')
 return d
}
const api=(op,data={})=>post('/arena',{op,key,...data})
function time(t){return Number.isFinite(t)?Math.floor(t/60)+':'+(t%60).toFixed(3).padStart(6,'0'):'–:––.–––'}
const text=(id,v)=>{const e=$(id);if(e.textContent!==v)e.textContent=v}
const heat=t=>t<62?'#58a6ff':t<104?'#ffffff':t<116?'#ffb31f':'#ff4231'
const harm=d=>d<.03?'#ffffff30':d<.25?'#ffb31fb0':'#ff4231d0'

/* ---------- instruments ---------- */
const map=$('map').getContext('2d'),path=course.path
const box=[0,1].map(k=>[Math.min(...path.map(p=>p[k])),Math.max(...path.map(p=>p[k]))])
const unit=Math.min(440/(box[0][1]-box[0][0]),340/(box[1][1]-box[1][0]))
const trail=path.map(p=>[20+(p[0]-box[0][0])*unit,20+(p[1]-box[1][0])*unit])
function drawMap(list,me){
 map.clearRect(0,0,480,380);map.lineJoin='round'
 for(const [w,c] of [[11,'#05080c90'],[4.5,'#ffffffe0']]){map.beginPath();trail.forEach(p=>map.lineTo(...p));map.closePath();map.lineWidth=w;map.strokeStyle=c;map.stroke()}
 for(const b of [...list.filter(b=>b.id!==me.id),me]){
  const [x,y]=trail[Math.floor((((b.s%length)+length)%length)/length*trail.length)%trail.length],mine=b.id===me.id
  map.beginPath();map.arc(x,y,mine?11:7,0,7);map.fillStyle=mine?'#2f7bff':b.color;map.fill();map.lineWidth=mine?4:2;map.strokeStyle=mine?'#fff':'#05080c';map.stroke()
 }
}
const tach=$('tach').getContext('2d')
function drawTach(rpm){
 const a0=Math.PI*1.06,a1=Math.PI*1.94,at=r=>mix(a0,a1,clamp(r/9200,0,1))
 tach.clearRect(0,0,560,300);tach.lineWidth=15
 const arc=(a,b,c)=>{tach.beginPath();tach.arc(280,290,262,a,b);tach.strokeStyle=c;tach.stroke()}
 arc(a0,a1,'#ffffff2b');arc(at(8300),a1,'#ff423180');arc(a0,at(rpm),rpm>8300?'#ff4231':'#fff')
 tach.fillStyle='#e4eaf0';tach.font='500 19px Saira,Arial';tach.textAlign='center'
 for(let i=0;i<10;i++){const a=at(i*1000);tach.fillText(i,280+Math.cos(a)*230,297+Math.sin(a)*230)}
}
function show(s){
 text('kmh',''+Math.round(s.v*3.6));text('gear',s.v<1?'N':''+s.gear)
 text('clock',time(car.time-car.lapStart));text('best',time(car.best??NaN));text('lap',clamp(Math.floor(car.s/length)+1,1,laps)+'/'+laps)
 text('fuel',car.fuel.toFixed(1));text('range',(car.fuel/car.usage).toFixed(1)+' laps left')
 text('life',''+Math.round(car.life));text('temp',Math.round(car.temp)+'°C')
 $('fuelM').value=car.fuel;$('stressM').value=car.stress
 $('gas').style.transform='scaleX('+car.gas+')';$('brake').style.transform='scaleX('+car.brake+')'
 const wheels=$('chassis').querySelectorAll('i')
 car.temps.forEach((t,i)=>wheels[i].style.background=heat(t));car.body.forEach((d,i)=>$('z'+i).style.fill=harm(d))
 text('grade',Math.abs(car.slope)<.015?'':(car.slope>0?'↑ ':'↓ ')+Math.abs(car.slope*100).toFixed(0)+'%')
}
function log(who,message,kind=''){
 const el=document.createElement('div'),name=document.createElement('small'),p=document.createElement('p')
 el.className='msg '+(who==='You'?'you':kind);name.textContent=who+'  '+time(car.time).slice(0,-4)
 p.textContent=message;el.append(name,p);$('messages').append(el);$('messages').scrollTop=$('messages').scrollHeight
}
function standings(s){
 const lead=s.grid[0]
 const rows=s.grid.map((b,i)=>{
  const gap=b.finish!==null?(b.s>=laps*length?time(b.finish).slice(0,-2):'Out'):i?'+'+((lead.s-b.s)/Math.max(20,b.v)).toFixed(1):'Leader'
  return {b,gap,i}
 })
 const sig=rows.map(r=>r.b.id+r.gap).join();if($('grid').dataset.sig===sig)return
 $('grid').dataset.sig=sig
 $('grid').replaceChildren(...rows.map(({b,gap,i})=>{
  const li=document.createElement('li');li.className=(b.id===car.id?'me ':'')+(gap==='Out'?'out':'')
  const bar=document.createElement('i');bar.style.background=b.color
  li.append(...[i+1,bar,b.name,gap].map(x=>{if(x instanceof Node)return x;const e=document.createElement('span');e.textContent=x;return e}));return li
 }))
}
function openMenu(on){menu=on;document.body.classList.toggle('menu',on)}

/* ---------- race state ---------- */
function update(s){
 state=s;car=s.car;car.time=s.clock
 car.others=s.grid.filter(b=>b.id!==car.id&&b.finish===null)
 const rank=s.grid.findIndex(x=>x.id===car.id)+1
 $('rank').innerHTML=rank+'<small>/'+s.grid.length+'</small>'
 text('room',s.solo?'Practice':'Room '+s.room);text('section',car.section);text('mode',car.mode);text('driverName',car.name)
 standings(s)
 if(!history.length||s.clock>history.at(-1).clock||s.race!==history.at(-1).race){
  if(history.length&&s.race!==history.at(-1).race){history=[];playhead=null}
  history.push({clock:s.clock,race:s.race,cars:new Map(s.grid.map(b=>[b.id,b.id===car.id?{...b,...car}:b]))});if(history.length>30)history.shift()
 }
 text('roomInfo',(s.solo?'Practice':('Room '+s.room+' · '+s.grid.filter(x=>x.human).length+' teams'))+' · '+s.state)
 const waiting=s.state==='waiting',done=car.finish!==null
 $('cover').hidden=!waiting&&!s.paused&&!done
 text('coverText',done?car.wrecked?'Out of the race':car.note==='Chequered flag'?'Finished P'+rank:car.note:waiting?'Room '+s.room:'Paused')
 text('coverNote',done?car.wrecked?'Heavy crash at '+car.section+'. Impact '+Math.round(car.impact*3.6)+' km/h.':time(car.finish)+' · '+car.incidents+' incidents':waiting?s.host?'Share the room code, then start when everyone has joined.':'The host will start the race.':'')
 text('resume',done?'New practice':waiting?s.host?'Start race':'Waiting for host':'Resume')
 text('pause',done?'New race':waiting?s.host?'Start race':'On grid':s.solo?s.paused?'Resume':'Pause':'Live')
 $('pause').disabled=$('resume').disabled=!done&&(waiting?!s.host:!s.solo)
 $('resetRace').disabled=!s.solo&&!done
 $('agentPanel').hidden=!agent;$('agentKey').value=agent
 text('neural',(agent?'Agent':'Model')+' line '+(agent?car.line:car.turn*140).toFixed(2)+' m')
 text('mix','Front wheels '+(car.steering*180/Math.PI).toFixed(2)+'° · '+car.incidents+' incidents · '+car.memory.length+' caution zones')
 for(const msg of s.events||[]){
  log(/impact|barrier|Contact|Off track/i.test(msg)?'Race control':'Radio',msg,'pit')
  if(/impact|barrier/i.test(msg)){text('alert',msg);$('alert').hidden=false;alertUntil=performance.now()+4200}
 }
 if(!agent&&s.state==='racing'&&!done&&!s.paused&&(car.time>=nextReport||car.lapStart>lastLap||car.stress>76&&nextReport-car.time<28)){
   if(!queue.length)queue.push('')
   nextReport=car.time+48;lastLap=car.lapStart
 }
 if(agent){text('look',s.connected?'Agent connected':'Waiting for agent');$('lamp').className='lamp '+(s.connected?'on':'')}
 received=performance.now()
}
async function enter(op){
 text('error','');const oldKey=key,external=document.querySelector('[name=driver]:checked').value==='external'
 try{
  const s=await api(op,{code:$('code').value,name:$('name').value,owner:localStorage.getItem('pilot'),external})
  if(oldKey)await post('/arena',{op:'leave',key:oldKey}).catch(()=>{})
  key=s.manager;agent=s.agent;localStorage.setItem('pilot',s.owner)
  sessionStorage.setItem('raceKey',JSON.stringify([key,agent]))
  visits=0;queue=[];nextReport=7;lastLap=0;nextCamera=0;history=[];playhead=null
  $('messages').replaceChildren();$('history').replaceChildren()
  text('orders','No strategy request yet');text('status','Channel open');text('look','Camera starting');labelDriver()
  update(s);$('close').hidden=false
  // An outside agent needs its key first, so the menu stays open for that driver.
  openMenu(!!agent)
 }catch(e){text('error',e.message);openMenu(true)}
}
function labelDriver(){text('engine',agent?'Driven by your agent through the arena API.':'Two passes through 24 vision blocks and the language loop. Bend predictions adjust the line and speed. The server assists steering, braking and overtaking.')}
async function poll(){
 if(reading||!key)return
 const active=key;reading=true
 try{const s=await api('state');if(key===active)update(s)}
 catch(e){text('status',e.message);$('lamp').className='lamp'}
 finally{reading=false}
}
async function vision(){
 if(!key||busy||!car||car.finish!==null||(!queue.length&&(performance.now()<nextCamera||state.paused||state.state==='waiting'&&!agent)))return
 busy=true
 const active=key,order=queue.shift(),radio=order!==undefined
 const lead=state.state==='racing'&&!state.paused?clamp((performance.now()-received)/1000,0,.1):0
 draw({...car,rpm:.48+.47*(car.v%11.5)/11.5,s:car.s+car.v*lead,others:car.others.map(b=>({...b,s:b.s+b.v*lead}))})
 lens.drawImage(screen,140,190,1000,280,0,0,320,192)
 const image=camera.toDataURL('image/jpeg',.86).split(',')[1]
 try{
  if(agent){await api('frame',{image});nextCamera=performance.now()+180}
  else{
   if(radio){text('status',car.name+' is on the radio…');$('lamp').className='lamp talk'}
   const d=await post('/drive',{key,image,radio,message:order||''})
   if(active!==key)return
   text('look','Sees '+['hard left','left','straight','right','hard right'][d.road.indexOf(Math.max(...d.road))]+' · '+d.ms+' ms')
   $('lamp').className='lamp on'
   if(d.strategy_probs){
    const p=Math.max(...d.strategy_probs)
    text('orders','Radio decision: '+labels[d.strategy_probs.indexOf(p)]+' '+Math.round(100*p)+'%'+(p<1/3?', held mode':''))
   }
   if(radio){
    log(car.name,d.reply||'Empty model output')
    const left=laps-car.s/length,detail=document.createElement('div');detail.className='detail'
    detail.textContent=d.mode+' · Tyres '+((car.life-20)/car.wear>=left?'on target':'short')+' · Fuel '+(car.fuel/car.usage>=left?'on target':'short')
    $('messages').lastChild.append(detail);$('messages').scrollTop=$('messages').scrollHeight
   }
   nextCamera=performance.now()+100
  }
  text('status','Channel open');text('frames',(++visits)+' camera frames at 320 × 192')
 }catch(e){
   if(active===key){text('status',e.message);$('lamp').className='lamp';nextCamera=performance.now()+2000}
 }finally{busy=false}
}
async function speak(message){
 if(!message.trim()||!car||car.finish!==null||queue.length>=5)return
 log('You',message)
 try{if(agent){await api('message',{message});return}}catch(e){text('status',e.message);return}
 queue.push(message);text('status','Transmitting…')
}

/* ---------- controls ---------- */
$('teams').onclick=()=>openMenu(true);$('close').onclick=()=>openMenu(false);$('close').hidden=true
for(const op of ['host','practice'])$(op).onclick=()=>enter(op)
$('enter').onsubmit=e=>{e.preventDefault();enter('join')}
$('copy').onclick=async()=>{await navigator.clipboard.writeText(agent);text('copy','Copied')}
$('journal').onclick=async()=>{
 if(!key){text('history','Start a race to load this driver’s memory.');return}
 let offset=0;$('history').replaceChildren()
 const more=document.createElement('button');more.textContent='Earlier entries'
 more.onclick=async()=>{
   const d=await api('history',{offset});more.remove()
   const group=document.createElement('div')
   group.textContent=d.history.map(x=>new Date(x.ts*1000).toLocaleString()+' · '+x.place+' · '+x.kind+'\n'+x.text).join('\n\n')||'No saved entries'
   $('history').append(group);offset+=d.history.length
   if(d.history.length===100)$('history').append(more)
 }
 await more.onclick()
}
$('pause').onclick=$('resume').onclick=async()=>{
 if(car.finish!==null)return enter('practice')
 try{await api(state.state==='waiting'?'start':'pause');poll()}catch(e){text('status',e.message)}
}
$('resetRace').onclick=()=>enter('practice')
document.querySelectorAll('.quick button').forEach(b=>b.onclick=()=>speak(b.textContent))
$('talk').onsubmit=e=>{e.preventDefault();const input=e.target.querySelector('input');speak(input.value);input.value=''}
$('fold').onclick=()=>{const shut=$('radio').classList.toggle('shut');text('fold',shut?'+':'–');$('fold').setAttribute('aria-label',(shut?'Show':'Hide')+' team radio')}
function pick(id,options,apply){
 const saved=localStorage.getItem(id),set=v=>{text(id,v);localStorage.setItem(id,v);apply(v)}
 $(id).onclick=()=>set(options[(options.indexOf($(id).textContent)+1)%options.length]);set(options.includes(saved)?saved:$(id).textContent)
}
addEventListener('keydown',e=>{if(e.key==='c'&&!/INPUT|TEXTAREA/.test(e.target.tagName)&&!e.metaKey&&!e.ctrlKey&&!menu)$('cam').click()})

/* ---------- playback ---------- */
const turn=(a,b,t)=>a+(((b-a+Math.PI)%(2*Math.PI)+2*Math.PI)%(2*Math.PI)-Math.PI)*t
function sample(dt){
 // Play a little behind the server so motion between updates is smooth.
 const newest=history.at(-1);if(!newest)return null
 const goal=newest.clock+(state.state==='racing'&&!state.paused?Math.min(.12,(performance.now()-received)/1000):0)-.13
 playhead=playhead===null||Math.abs(goal-playhead)>.6?goal:playhead+dt*(state.state==='racing'&&!state.paused?1:0)+(goal-playhead)*Math.min(1,dt*3)
 let b=history.findIndex(h=>h.clock>=playhead);if(b<0)b=history.length-1
 const B=history[b],A=history[Math.max(0,b-1)],t=B===A?1:clamp((playhead-A.clock)/(B.clock-A.clock),0,1)
 const list=[]
 for(const [id,to] of B.cars){
  if(to.finish!==null&&id!==car.id)continue
  const from=A.cars.get(id)||to,o={...to}
  for(const k of ['s','y','v','steering','roll','pitch'])o[k]=mix(from[k],to[k],t)
  o.yaw=turn(from.yaw,to.yaw,t);if(id===car.id)o.rpm=mix(from.rpm,to.rpm,t)
  list.push(o)
 }
 return list
}
const parked={id:'show',s:6,y:0,v:0,yaw:0,steering:-.22,roll:0,pitch:0,brake:0,color:'#1f5fe0',body:[0,0,0,0]}
function animate(now){
 const ms=now-last,dt=Math.min(.1,ms/1000);last=now
 view.pace(ms)   // before drawing, because a resize clears the canvas
 const list=car&&!(menu&&!agent)?sample(dt):null
 if(list){
  const me=list.find(b=>b.id===car.id)
  view.frame(dt,list,me,menu);if(!menu){show(me);drawMap(list,me);drawTach(me.rpm)}
 }else view.frame(dt,[parked],parked,true)
 if(car)vision()
 if(alertUntil&&now>alertUntil){$('alert').hidden=true;alertUntil=0}
 requestAnimationFrame(animate)
}
try{
 view=await createView($('view'),course,t=>text('loadText',t))
}catch(e){text('loadText','The 3D view could not start: '+e.message);throw e}
pick('cam',CAMERAS,v=>view.camera=v);pick('quality',Object.keys(QUALITY),v=>view.setQuality(v))
const cached=sessionStorage.getItem('raceKey')
if(cached){
 ;[key,agent]=JSON.parse(cached)
 try{
  const s=await api('state');update(s);labelDriver();$('name').value=car.name;$('close').hidden=false
  document.querySelector('[name=driver][value='+(agent?'external':'local')+']').checked=true;openMenu(false)
 }catch{key='';agent=''}
}
$('loading').classList.add('done')
setInterval(poll,50)
window.race={view,ready:true}
requestAnimationFrame(animate)
