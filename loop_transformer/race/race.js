import './words.js'
import {scene,setCircuit,length} from './scene.js'
import {createView,CAMERAS,QUALITY} from './view.js'
import {sound} from './sound.js'
import {LIGHTS} from './world.js'
import {between} from './car.js'
import {createHuman,SWITCHES} from './human.js'
import {createNetwork,guest} from './network.js'
const $=id=>document.getElementById(id),camera=$('camera'),lens=camera.getContext('2d')
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),mix=(a,b,t)=>a+(b-a)*t
let laps=2,human=null,heldByMenu=false,remarks=[]
const labels=['Balanced','Push','Save fuel','Slow down','Protect tyres','Report']
let key='',agent='',car,state,visits=0,queue=[],radioJob=null,busy=false,reading=false,nextReport=7,lastLap=0
let received=0,nextCamera=0,view,noise,history=[],menu=true,last=performance.now(),playhead=null,alertUntil=0

const course=await (await fetch('/circuit')).json()
setCircuit(course)
// The driver's camera keeps its original renderer. Its steering readout was calibrated on these images.
const screen=Object.assign(document.createElement('canvas'),{width:1280,height:720})
const draw=scene(screen,Object.assign(document.createElement('canvas'),{width:340,height:212}))

// How long an answer may take, in ms. After a break in the network an old connection can stay silent for very long; a new one then works at once.
const PATIENCE={wheel:2000,state:4000}
async function post(path,payload){
 const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),signal:AbortSignal.timeout(path==='/arena'&&PATIENCE[payload.op]||45000)})
 const d=await r.json()
 if(r.status===401&&guest)location.reload()   // the host has shut the door, or this guest out: back to the page that asks for the code
 if(r.status===410&&payload.key===key&&payload.op!=='leave')outOfIt()
 if(!r.ok)throw Object.assign(Error(d.error?.message||'Server unavailable'),{reason:d.error?.reason||d.error,status:r.status})
 return d
}
// The server holds a place for a minute without a word from the page. After that the car has retired and the key opens nothing.
function outOfIt(){
 if(!key)return
 key=agent='';sessionStorage.removeItem('raceKey');cancelRadio();openMenu(true);$('close').hidden=$('cover').hidden=true;$('result').hidden=true
 text('error','Your car has retired: this page was not in touch with the game. The race goes on without you.')
}
// Race messages arrive once, in whichever answer comes next, so every answer is searched for them.
let mail=[]
async function api(op,data={}){
 const asked=key,d=await post('/arena',{op,key,...data});if(d.events?.length&&asked===key)mail.push(...d.events);return d
}
function time(t){return Number.isFinite(t)?Math.floor(t/60)+':'+(t%60).toFixed(3).padStart(6,'0'):'–:––.–––'}
const text=(id,v)=>{const e=$(id);if(e.textContent!==v)e.textContent=v}
const heat=t=>t<62?'#58a6ff':t<104?'#ffffff':t<116?'#ffb31f':'#ff4231'
const glow=t=>t<650?'#ffffff':t<800?'#ffb31f':'#ff4231'   // brake discs, °C
const harm=d=>d<.08?'#ffffff30':d<.25?'#ffb31fb0':'#ff4231d0'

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
function drawTach(rpm,limit=9000){
 const red=limit*.92,top=Math.ceil((limit+200)/1000)*1000,a0=Math.PI*1.06,a1=Math.PI*1.94,at=r=>mix(a0,a1,clamp(r/top,0,1))
 tach.clearRect(0,0,560,300);tach.lineWidth=15
 const arc=(a,b,c)=>{tach.beginPath();tach.arc(280,290,262,a,b);tach.strokeStyle=c;tach.stroke()}
 arc(a0,a1,'#ffffff2b');arc(at(red),a1,'#ff423180');arc(a0,at(rpm),rpm>red?'#ff4231':'#fff')
 tach.fillStyle='#e4eaf0';tach.font='500 19px Saira,Arial';tach.textAlign='center'
 for(let i=0;i<=top/1000;i++){const a=at(i*1000);tach.fillText(i,280+Math.cos(a)*230,297+Math.sin(a)*230)}
}
// One tyre and its brake at each corner of the small car. Tread per corner is drawn once the server sends tyre_life.
const corners=['Front left','Front right','Rear left','Rear right'].map(name=>{
 const box=document.createElement('div'),part=k=>box.appendChild(document.createElement(k)),tyre=part('i'),worn=tyre.appendChild(document.createElement('b')),disc=part('u'),t=part('span'),d=part('small')
 box.title=name+': tyre and brake temperature in °C';$('chassis').append(box);return {tyre,worn,disc,t,d}
})
const put=(e,v)=>{if(e.textContent!==v)e.textContent=v},paint=(e,k,v)=>{if(e['_'+k]!==v){e['_'+k]=v;e.style[k]=v}}
// Short facts above the dial, shown only while they matter.
const notes=new Map();for(const k of ['drift','pit','engine','water','lost','lag'])notes.set(k,$('notes').appendChild(document.createElement('span')))
function note(k,v,bad=false){const e=notes.get(k);if(e.hidden!==!v)e.hidden=!v;if(v)put(e,v);const c=k+(bad?' bad':'');if(e.className!==c)e.className=c}
let sliding=false,late=false,slow=[]
function facts(s){
 const angle=Math.abs(s.drift||0)*180/Math.PI;sliding=s.go>(sliding?3:8)&&angle>(sliding?6:9)
 note('drift',sliding&&(angle>90?'Spin':'Drift '+Math.round(angle)+'°'))
 const stop=car.stop;note('pit',stop&&(stop.state==='work'?'In the box '+Math.ceil(stop.left)+' s, shown simplified':stop.state==='in'?'Slowing for the box':'Box this lap'))
 // A person at the wheel gets what sensors of a real car say. Damage they hear, feel and see.
 const watched=!car.pilot
 note('engine',watched&&s.engine_health<.97&&'Engine health '+Math.round(s.engine_health*100)+'%',s.engine_health<.6)
 note('water',car.coolant>112&&'Coolant '+Math.round(car.coolant)+'°C',car.coolant>120)
 // `lag` is all the time that the race has lost so far. It matters only while it grows: the loss over the last four seconds.
 const now=performance.now(),lag=state.lag||0;if(slow.race!==state.race)slow=Object.assign([],{race:state.race,next:0})
 if(now>=slow.next){slow.next=now+1000;slow.push(lag);if(slow.length>5)slow.shift()}
 const lost=slow.length<5?0:lag-slow[0];late=lost>(late?.2:.4)
 note('lag',late&&'The simulation is running behind by '+lag.toFixed(1)+' s')
 note('lost',watched&&s.separated>0&&(s.separated>1?s.separated+' mountings broken':'1 mounting broken'),true)
}
function show(s){
 text('kmh',''+Math.round((s.go??s.v)*3.6));text('gear',s.gear<0?'R':s.gear===0?'N':''+s.gear)
 text('clock',time(outLap()?NaN:car.time-car.lapStart));text('best',time(car.best??NaN));text('lap',state.alone?car.s<length?'Out':''+Math.floor(car.s/length):clamp(Math.floor(car.s/length)+1,1,laps)+'/'+laps)
 text('fuel',car.fuel.toFixed(1));text('range',(car.fuel/car.usage).toFixed(1)+' laps left')
 text('life',''+Math.round(car.life));$('boostRow').hidden=!Number.isFinite(s.boost);if(Number.isFinite(s.boost))text('boost',(Math.max(0,s.boost)/1e5).toFixed(1))   // the state has pascal
 $('fuelM').max=car.setup?.fuel??60;$('fuelM').value=car.fuel;$('stressM').value=car.stress
 $('gas').style.transform='scaleX('+car.gas+')';$('brake').style.transform='scaleX('+car.brake+')'
 for(let i=0;i<4;i++){
  const c=corners[i],t=car.temps[i],d=car.discs?.[i],life=car.tyre_life?.[i]
  paint(c.tyre,'background',heat(t));paint(c.tyre,'outline',s.locked&&i<2||s.spinning&&i>1?'2px solid #ff4231':'none');put(c.t,Math.round(t)+'°')
  paint(c.worn,'height',Number.isFinite(life)?clamp(100-life,0,100).toFixed(0)+'%':'0');put(c.d,Number.isFinite(d)?Math.round(d)+'°':'');paint(c.disc,'background',Number.isFinite(d)?glow(d):'transparent');paint(c.d,'color',d>650?glow(d):'')
  paint($('z'+i),'fill',harm(car.pilot?0:car.body[i]))
 }
 const mm=state.weather?.water;text('road',mm>.02?'Water '+mm.toFixed(1)+' mm':'');if(state.weather?.text&&$('road').title!==state.weather.text)$('road').title=state.weather.text
 facts(s)
 text('grade',Math.abs(car.slope)<.015?'':(car.slope>0?'↑ ':'↓ ')+Math.abs(car.slope*100).toFixed(0)+'%')
}
function log(who,message,kind=''){
 const el=document.createElement('div'),name=document.createElement('small'),p=document.createElement('p')
 el.className='msg '+(who==='You'?'you':kind);name.textContent=who+'  '+time(car.time).slice(0,-4)
 p.textContent=message;el.append(name,p);$('messages').append(el);$('messages').scrollTop=$('messages').scrollHeight
 return el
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
const outLap=()=>state.alone&&car.s<length
function openMenu(on){
 menu=on;document.body.classList.toggle('menu',on);if(!car?.pilot||!human)return
 // The race waits while you read the menu. Others do not wait: there the built-in driver takes over.
 if(on&&car.finish===null&&state.state==='racing'){if(!state.solo)human.away();else if(!state.paused){heldByMenu=true;api('pause',{paused:true}).catch(()=>{})}}
 else if(!on&&heldByMenu){heldByMenu=false;api('pause',{paused:false}).catch(()=>{})}
 human.show();human.run()
}

/* ---------- race state ---------- */
let wetCalls=false
// Nothing of the last race stays on the page.
function fresh(){
 cancelRadio();endReplay();pending=null;view.restart();heldByMenu=false;remarks=[];visits=0;queue=[];nextReport=7;lastLap=0;nextCamera=0;history=[];playhead=null;mail=[]
 $('care').hidden=$('alert').hidden=true;$('messages').replaceChildren();$('history').replaceChildren();text('orders','No strategy request yet')
}
function update(s){
 if(state&&s.race===state.race&&s.clock<state.clock)return   // overtaken on the way by a newer one
 laps=s.alone?1e9:2
 if(state&&s.race!==state.race)fresh()   // also for the guests of a room, when the host starts the next race
 state=s;car=s.car;car.time=s.clock;learnLooks(s)
 car.others=s.grid.filter(b=>b.id!==car.id&&b.finish===null)
 const rank=s.grid.findIndex(x=>x.id===car.id)+1,of=document.createElement('small');of.textContent='/'+s.grid.length
 if($('rank').textContent!==rank+of.textContent)$('rank').replaceChildren(''+rank,of)
 // The gap uses the same rule as the standings: distance over speed.
 const rival=rank>1?s.grid[rank-2]:s.grid[1],racing=rival&&rival.finish===null&&car.finish===null,far=rival?Math.abs(rival.s-car.s):0
 if(!s.alone){text('rival',racing?(rank>1?'Behind ':'Ahead of ')+rival.name:'');text('gap',racing?(far/Math.max(20,rank>1?car.v:rival.v)).toFixed(1)+' s':'')}
 text('room',s.alone?'Test drive':s.solo?'Practice':'Room '+s.room);text('section',car.section);text('mode',car.pilot?.by==='you'?'You drive':car.mode);text('driverName',car.pilot?'Pit wall':car.name)
 standings(s)
 // The board at the pit wall: place, last lap, the gap to the car in front, laps to go.
 view.pits.board?.(car.id,car.pilot&&car.finish===null&&s.state==='racing'?[s.alone?'':'P'+rank,car.laps_done.length?time(car.laps_done.at(-1)).slice(0,-2):'',!s.alone&&rank>1&&racing?'+'+(far/Math.max(20,car.v)).toFixed(1):'',s.alone?'':'L'+Math.max(0,laps-Math.floor(car.s/length))].filter(Boolean):null)
 if(!history.length||s.clock>history.at(-1).clock||s.race!==history.at(-1).race){
  if(history.length&&s.race!==history.at(-1).race){history=[];playhead=null}
  history.push({clock:s.clock,race:s.race,loose:s.loose,cars:new Map(s.grid.map(b=>[b.id,b.id===car.id?{...b,...car}:b]))});while(s.clock-history[0].clock>7.5||history.length>400)history.shift()   // about seven seconds, enough to replay a crash
 }
 text('roomInfo',(s.solo?'Practice':('Room '+s.room+' · '+s.grid.filter(x=>x.human).length+' teams'))+' · '+s.state)
 watch(s)
 const preparing=s.state==='preparing',waiting=s.state==='waiting',done=car.finish!==null
 // A practice can start again at any time, a shared room only by its host and when every team is in.
 const ready=s.solo||s.host&&s.state==='finished',again=ready?s.alone?'Drive again':'New race':s.state==='finished'?'Waiting for host':'Race still on'
 text('again',again);$('again').disabled=!ready;$('resetRace').disabled=!ready
 $('cover').hidden=!waiting&&!preparing&&!s.paused||done;showResult(s,rank)
 text('coverText',waiting?'Room '+s.room:preparing?s.alone?'Your car is being warmed up':'Drivers are trying their cars':'Paused')
 text('coverNote',preparing?s.alone?'You start on the last straight. The first lap counts from the line.':s.ready+' of '+s.grid.length+' ready. The race starts by itself.':waiting?s.host?'The others join with this code. Then start the race.':'The host will start the race.':'')
 $('resume').hidden=preparing
 if(done&&car.bill?.length&&$('care').hidden&&sessionStorage.getItem('careDone')!==raceId()){const n=car.bill.length;showCare('The race damaged '+(n>1?n+' parts: ':'one part: ')+car.bill.slice(0,2).map(x=>x.text).join('; ')+(n>2?' and '+(n-2)+' more':'')+'.',car.bill[0].part)}
 text('resume',waiting?s.host?'Start race':'Waiting for host':'Resume')
 text('pause',done?again:waiting?s.host?'Start race':'On grid':s.solo?s.paused?'Resume':'Pause':'Live')
 $('pause').disabled=$('resume').disabled=done?!ready:(preparing||(waiting?!s.host:!s.solo))
 $('end').hidden=!s.alone||done||preparing;document.body.classList.toggle('alone',!!s.alone);$('neural').hidden=!!car.pilot
 $('agentPanel').hidden=!agent;$('agentKey').value=agent
 text('neural',agent?'Requested line offset '+car.line.toFixed(2)+' m':'Requested line offset '+clamp(car.turn*50,-.6,.6).toFixed(2)+' m')
 text('mix','Front wheels '+(car.steering*180/Math.PI).toFixed(2)+'° · '+car.incidents+' incidents · '+car.memory.length+' caution zones')
 // Calls for other tyres take the place of two messages while the road is wet or it rains.
 const soaked=!!s.weather&&(s.weather.rain>.02||s.weather.water>.05);if(soaked!==wetCalls){wetCalls=soaked;document.querySelectorAll('.quick [data-road]').forEach(b=>b.hidden=(b.dataset.road==='wet')!==soaked)}
 for(const msg of mail.splice(0)){
  log(/impact|barrier|Contact|Off track/i.test(msg)?'Race control':'Radio',msg,'pit')
  noise?.event(msg)
  if(!car.pilot&&/impact|barrier/i.test(msg)){text('alert',msg);$('alert').hidden=false;alertUntil=performance.now()+4200}
 }
 if(!agent&&!car.pilot&&s.state==='racing'&&!done&&!s.paused&&(car.time>=nextReport||car.lapStart>lastLap||car.stress>76&&nextReport-car.time<28)){
   if(!queue.length&&!radioJob)transmit('')
   nextReport=car.time+48;lastLap=car.lapStart
 }
 if(agent){text('look',s.connected?'Agent connected':'Waiting for agent');$('lamp').className='lamp '+(s.connected?'on':'')}
 received=performance.now();if(human&&car.pilot&&!human.running){human.show();human.run()}
}
/* ---------- result ---------- */
function rows(list,lines){list.replaceChildren(...lines.map(parts=>{const li=document.createElement('li');for(const x of parts){const e=document.createElement('span');e.textContent=x;li.append(e)}return li}))}
let shown=''
function showResult(s,rank){
 const done=car.finish!==null;$('result').hidden=!done||!!replay||!!pending;if(!done){shown='';return}
 const home=car.s>=laps*length,bill=car.bill||[],lapped=car.laps_done,sig=JSON.stringify([s.race,rank,bill.length,s.state,lapped,felt?.race===s.race]);if(sig===shown)return;shown=sig
 text('place',s.alone?car.wrecked?'Out':'Test drive':home?'Finished P'+rank:'Out of the race')
 text('ending',s.alone&&!car.wrecked?'Drive ended at '+car.section+'.':home?'Race time '+time(car.finish)+(s.state==='finished'?'':'. Other cars are still racing.'):car.wrecked?(car.impact>5?'Heavy crash':'Car failure')+' at '+car.section+(car.impact>5?'. Impact '+Math.round(car.impact*3.6)+' km/h.':'.'):'Retired at '+car.section+'.')
 rows($('laps'),s.alone?lapped.length?lapped.slice(-6).map((t,i)=>['Lap '+(Math.max(0,lapped.length-6)+i+1),time(t)]):[['No whole lap','']]:Array.from({length:laps},(_,i)=>['Lap '+(i+1),Number.isFinite(lapped[i])?time(lapped[i]):i<Math.floor(car.s/length)?'Not recorded':'Not finished']))
 text('bestLap',car.best?time(car.best):'None');text('incidents',''+car.incidents)
 $('billOpen').hidden=!bill.length;text('billHead',bill.length?bill.length===1?'One damaged part':bill.length+' damaged parts':'No damage recorded')
 tell(s);rows($('billList'),[...bill.slice(0,5).map(x=>[x.text]),...bill.length>5?[['And '+(bill.length-5)+' more']]:[]])
}
// What the car did under a person, in the words that the mechanic gets as well.
let felt=null
async function tell(s){
 const mine=!!car.pilot;$('askIt').hidden=!mine;$('whyIt').hidden=!mine||!felt?.story||felt.race!==s.race;$('feel').hidden=!mine||felt?.race!==s.race;if(!mine)return
 if(felt?.race!==s.race){
  const race=s.race;felt={race};let d=null;try{d=(await post('/garage',{owner:pilot(),op:'lastdrive'})).drive}catch{}
  if(!d||Date.now()/1000-d.when>600||state.race!==race)return
  felt.story=!!d.story
  if(remarks.length)post('/garage',{owner:pilot(),op:'write',text:('Said on the road:\n'+remarks.join('\n')).slice(0,1000)}).catch(()=>{});remarks=[]
  const more=(x,where)=>x===null?null:[where,Math.abs(x)<.6?'neutral':(x>0?'pushes, the front slides ':'loose, the rear slides ')+Math.abs(x).toFixed(1)+'° more']
  felt.rows=[more(d.balance_slow,'Slow bends'),more(d.balance_fast,'Fast bends'),['Wheels locked',d.wheels_locked_s.toFixed(1)+' s'],['Slides over 8°',''+d.slides+(d.spins?', '+d.spins+(d.spins>1?' spins':' spin'):'')],['Hottest tyres',d.tyre_temp_max.join(' / ')+' °C'],['Hottest brakes',d.disc_temp_max.join(' / ')+' °C'],
   ...d.splits.map(x=>[x.part,x.seconds.toFixed(1)+' s'])].filter(Boolean)
 }
 if(felt.rows){rows($('feel'),felt.rows);$('feel').hidden=false;$('whyIt').hidden=!felt.story}
}
$('askIt').onclick=()=>openGarage(undefined,'talk')
$('end').onclick=async()=>{const b=$('end');b.disabled=true;try{update(await api('finish'))}catch(e){tellNote(e.message)}finally{b.disabled=false}}
// A wreck opens as a whole car. Otherwise the first damaged part that is still on it: a torn off part leaves nothing to look at.
$('billOpen').onclick=()=>{const bill=car?.bill||[];openGarage(bill.length>5?undefined:bill.find(x=>!/torn off|lost/.test(x.text))?.part)}
// The next race stays in the same room with the same keys. The server settles the old one first.
let asked=false
async function nextRace(){
 if(!state||asked)return
 const old=key;asked=true;while(reading)await new Promise(r=>setTimeout(r,20))
 reading=true   // no late answer about the old race may arrive in between
 try{const s=await api(state.solo?'restart':'rematch');if(key===old){update(s);if(menu)openMenu(false)}}
 catch(e){
  const s=await api('state').catch(()=>null);if(key!==old)return
  if(s)update(s)
  if(e.reason?.code==='car_not_ready'){await refused(e);openMenu(true)}else{text('status',e.message);text('error',menu?e.message:'')}
 }finally{asked=reading=false}
}
$('again').onclick=nextRace
$('toMenu').onclick=()=>openMenu(true)
/* ---------- replay of a hard crash ---------- */
const HARD=9,AFTER=2.3   // m/s along the contact; seconds shown after it
let replay=null,pending=null,seen={};const replayed=new Set()
// Only when nothing is lost by looking back: when an agent drives and the race waits, or when the car can no longer drive.
// A person at the wheel stays in the car, wherever it has come to rest.
function watch(s){
 if(pending&&pending.race!==s.race)pending=null
 if(replay||matchMedia('(prefers-reduced-motion:reduce)').matches||menu||garage?.active){pending=null;return}
 for(const h of car.hits||[])if(h.closing>=HARD&&s.clock-h.t<3&&!replayed.has(s.race+h.id)&&!(seen.race===s.race&&h.t<seen.t+12&&h.closing<seen.closing*1.3)&&(!pending||h.closing>pending.hit.closing&&h.t-pending.hit.t<1.2))pending={hit:h,race:s.race}
 if(!pending||s.paused||s.clock<pending.hit.t+AFTER&&s.state==='racing')return
 const hit=pending.hit;pending=null;for(const h of car.hits||[])replayed.add(s.race+h.id);replayed.add(s.race+hit.id)
 if((!s.solo||car.pilot)&&!car.wrecked&&car.finish===null||s.clock>hit.t+AFTER+2.5||!history.length||history[0].clock>hit.t-.3)return
 const from=Math.max(history[0].clock,hit.t-1.1),until=Math.min(history.at(-1).clock,hit.t+AFTER),path=[]
 for(let t=from;t<until;t+=.1){const b=moment(t).list.find(b=>b.id===car.id);if(b)path.push({off:t-hit.t,s:b.s,y:b.y,yaw:b.yaw})}
 if(path.length<4)return
 seen={race:s.race,t:hit.t,closing:hit.closing}   // the tumble after a crash is no second replay
 replay={clock:from,until,hit,key,mode:view.camera,held:false,frames:history.slice()}
 replay.shot=view.beginReplay(car.id,path,hit);noise.forget((car.hits||[]).filter(h=>h.t>=from).map(h=>h.id))
 document.body.classList.add('replay');$('replay').hidden=false;$('skip').focus({preventScroll:true})
 if(s.solo&&s.state==='racing'&&car.finish===null){replay.held=true;api('pause',{paused:true}).catch(()=>{if(replay)replay.held=false})}
}
async function endReplay(){
 if(!replay)return
 const r=replay;replay=null;view.endReplay(r.mode);document.body.classList.remove('replay');$('replay').hidden=true;playhead=null;r.back?.()
 if(r.held&&r.key===key)try{await api('pause',{paused:false})}catch(e){text('status',e.message)}
}
// The page that looks back shows one of its moments here: the same replay, with the seconds that the engine ran again.
addEventListener('moment',e=>{
 const {frames,me,back}=e.detail,film=frames.map(f=>({clock:f.clock,loose:[],cars:new Map(f.cars.map(b=>[b.id===me?car.id:b.id,{...b,id:b.id===me?car.id:b.id,finish:null}]))})),path=[],until=film.at(-1).clock
 for(let t=Math.max(-3,film[0].clock);t<until;t+=.1){const b=moment(t,film).list.find(b=>b.id===car.id);if(b)path.push({off:t,s:b.s,y:b.y,yaw:b.yaw})}
 if(replay||path.length<4){back();return}
 const hit={t:0,closing:0};replay={clock:path[0].off,until,hit,key,mode:view.camera,held:false,frames:film,back};replay.shot=view.beginReplay(car.id,path,hit);document.body.classList.add('replay');$('replay').hidden=false;$('skip').focus({preventScroll:true})
})
$('skip').onclick=endReplay
addEventListener('keydown',e=>{if(replay&&(e.key==='Escape'||e.key===' '||e.key==='Enter')){e.preventDefault();endReplay()}})
/* ---------- garage ---------- */
let garage=null
function pilot(){
 // The same private profile owns the driver memory and the car.
 let id=localStorage.getItem('pilot')
 if(!id){id=[...crypto.getRandomValues(new Uint8Array(20))].map(b=>b.toString(16).padStart(2,'0')).join('');localStorage.setItem('pilot',id)}
 return id
}
async function openGarage(part,at){
 const b=$('garage');b.disabled=true;text('garageNote','Opening the workshop')
 try{
  garage??=await (await import('./garage.js')).createGarage($('workshop'),view,d=>post('/garage',{owner:pilot(),...d}),noise)
  await garage.open((note,now)=>{showOwn();text('garageNote',note);if(now.ready&&!now.damaged)endCare();b.focus()},{part,at});text('garageNote','Open')
 }catch(e){text('garageNote',e.message)}finally{b.disabled=false}
}
$('garage').onclick=()=>openGarage()
import('./learn.js').then(m=>m.attach(d=>post('/garage',{owner:pilot(),...d}),openGarage,()=>{
 // A lesson ends at the button of the test drive, also from the end of a race and when an agent was to drive.
 openMenu(true);const who=document.querySelector('[name=who][value=person]');if(!who.checked)who.click();$('test').scrollIntoView({block:'center'});$('test').focus()}))
// Why the car cannot start, or what the last race did to it, with two ways to put it right.
let carePart=null
function showCare(why,part){carePart=part;$('careFix').hidden=$('careMend').hidden=false;text('careText',why);$('care').hidden=false;$('careOpen').parentElement.hidden=false}
function endCare(){$('care').hidden=true;if(car)sessionStorage.setItem('careDone',raceId())}
const raceId=()=>key+':'+state?.race
async function refused(e){
 let part=e.reason?.parts?.[0];showCare(e.message,part)
 if(!part){const {inspect}=await post('/garage',{owner:pilot(),op:'inspect'}).catch(()=>({}));carePart=inspect?.problems?.find(x=>x.part)?.part}
}
$('careOpen').onclick=()=>openGarage(carePart)
// The mechanic starts at once, and the owner watches.
$('careMend').onclick=async()=>{const b=$('careMend');b.disabled=true;try{await openGarage(null,'talk');await post('/garage',{owner:pilot(),op:'job',do:'repair'})}catch(e){text('careText',e.message)}finally{b.disabled=false}}
// Another car as delivered. It costs everything that was built on this one, so it is asked twice.
$('careFix').onclick=async()=>{
 const b=$('careFix');if(!b.dataset.sure){b.dataset.sure=1;b.textContent='This one is taken away then. Order?';setTimeout(()=>{delete b.dataset.sure;b.textContent='Order another car'},5000);return}
 delete b.dataset.sure;b.disabled=$('careOpen').disabled=true
 try{await post('/garage',{owner:pilot(),op:'order',id:'car'});text('careText','Another car is ordered. It comes to your garage by the clock there, and the van takes this one away. Under Car and builds the garage lets that time pass.');b.hidden=$('careMend').hidden=true;if(car)sessionStorage.setItem('careDone',raceId())}
 catch(e){text('careText',$('careText').textContent+' No car was ordered. '+e.message)}finally{b.disabled=$('careOpen').disabled=false;b.textContent='Order another car'}
}
async function enter(op){
 text('error','');const alone=op==='test';if(alone)op='practice';const oldKey=key,person=chosen()==='person',external=chosen()==='external',b=$(alone?'test':'practice'),label=b.textContent,inner=[...b.childNodes]
 if(b.disabled)return
 b.disabled=true;if(op==='practice')b.textContent='Starting'
 try{
  if(!external&&!person&&!await localReady()){text('error','This computer cannot run the local model. Drive yourself, or choose Your own agent.');openMenu(true);return}
  const s=await api(op,{code:$('code').value,name:$('name').value,owner:pilot(),external,person,alone,...op==='join'?{}:{weather:document.querySelector('[name=weather]:checked').value}})
  // From here on an answer about the old race is no news about this car.
  if(oldKey){key='';await post('/arena',{op:'leave',key:oldKey}).catch(()=>{})}
  cancelRadio();$('care').hidden=true;key=s.manager;agent=s.agent;localStorage.setItem('pilot',s.owner)
  sessionStorage.setItem('raceKey',JSON.stringify([key,agent]))
  visits=0;queue=[];nextReport=7;lastLap=0;nextCamera=0;history=[];playhead=null;mail=[]
  $('messages').replaceChildren();$('history').replaceChildren()
  text('orders','No strategy request yet');text('status','Channel open');text('look',person?'Pit orders, and notes for your mechanic':'Camera starting');labelDriver();$('talk').querySelector('input').placeholder=person?'Box, or a note':'Talk to your driver';if(person){$('lamp').className='lamp on';fold(true)}
  update(s);$('close').hidden=false
  // An outside agent needs its key first, so the menu stays open for that driver.
  openMenu(!!agent)
 }catch(e){if(e.reason?.code==='car_not_ready'||/in the garage/.test(e.message))refused(e);else text('error',e.message);openMenu(true)}finally{b.disabled=false;b.replaceChildren(...inner)}
}
{const saved=document.querySelector('[name=weather][value="'+CSS.escape(localStorage.getItem('weather')||'Dry')+'"]');if(saved)saved.checked=true}
document.querySelectorAll('[name=weather]').forEach(i=>i.onchange=()=>localStorage.setItem('weather',i.value))
function labelDriver(){document.body.classList.toggle('person',!!car?.pilot||!agent&&chosen()==='person');seat();text('engine',car?.pilot||!agent&&chosen()==='person'?'You drive this car yourself.':agent?'Your program drives this car. It receives the track view while this tab is open.':'The driver reads the track ahead to choose a line and speed. Steering, braking and passing assistance are active.')}
// A car carries only the name of its look. Ask once for those that are new.
let asking=false
async function learnLooks(s){
 const ids=[...new Set([s.car,...s.grid].map(b=>b.look))].filter(i=>i&&!view.looks.has(i));if(!ids.length||asking)return
 asking=true;try{const {looks}=await api('look',{ids});for(const i in looks)await view.learn(i,looks[i])}catch{}finally{asking=false}
}
// The car in the menu is the one in the garage.
async function showOwn(){
 try{const r=await post('/garage',{owner:pilot(),op:'look'});await view.learn(r.name,r.look);parked.look=r.name;parked.stance=r.stance}catch{}
}
async function poll(){
 if(reading||!key||human?.running)return
 const active=key;reading=true
 try{const s=await api('state');if(key===active)update(s)}
 catch(e){if(key===active){text('status',e.message);$('lamp').className='lamp'}}
 finally{reading=false}
}
async function vision(){
 if(!key||busy||!car||car.pilot||car.finish!==null||performance.now()<nextCamera||state.paused||state.state==='preparing'||state.state==='waiting'&&!agent)return
 busy=true
 const active=key,race=state.race
 try{
  const lead=state.state==='racing'?clamp((performance.now()-received)/1000,0,.1):0
  // Its road is 12 m wide everywhere: lateral places are stretched so that the edge in the picture is the real edge.
  const edge=(s,y)=>y*6/view.track.half(s)
  draw({...car,y:edge(car.s+car.v*lead,car.y),rpm:.48+.47*(car.v%11.5)/11.5,s:car.s+car.v*lead,others:car.others.map(b=>({...b,s:b.s+b.v*lead,y:edge(b.s+b.v*lead,b.y)}))})
  lens.drawImage(screen,140,190,1000,280,0,0,320,192)
  const image=camera.toDataURL('image/jpeg',.86).split(',')[1]
  const d=agent?await api('frame',{image}):await post('/drive',{key,image})
  if(active!==key||race!==state.race)return
  if(!agent){
   text('look','Sees '+['hard left','left','straight','right','hard right'][d.road.indexOf(Math.max(...d.road))]+' · '+d.ms+' ms')
   if(!radioJob)$('lamp').className='lamp on'
  }
  nextCamera=performance.now()+(agent?180:radioJob?220:100)
  text('frames',(++visits)+' camera frames at 320 × 192')
 }catch(e){
  if(active===key&&race===state.race){if(e.status===503)localReady();text('look','Camera: '+e.message);if(!radioJob)$('lamp').className='lamp';nextCamera=performance.now()+500}
 }finally{busy=false}
}

function cancelRadio(){
 radioJob?.abort();radioJob=null;queue=[]
 text('status','Channel open')
}
// Radio streams independently of rendering and the camera request in flight.
async function transmit(message){
 const job=new AbortController()
 radioJob=job
 job.automatic=!message
 const timer=setTimeout(()=>job.abort(),90000)
 let row,done=false
 const current=()=>radioJob===job
 text('status',car.name+' is on the radio…'+(queue.length?' · '+queue.length+' queued':''))
 $('lamp').className='lamp talk'
 try{
  const response=await fetch('/radio',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({key,message}),signal:job.signal})
  if(!response.ok)throw Error((await response.json()).error?.message||'Radio unavailable')
  const reader=response.body.getReader(),decoder=new TextDecoder()
  let buffer=''
  while(!done){
   const chunk=await reader.read()
   if(!current())return
   if(chunk.done)throw Error('Radio disconnected')
   buffer+=decoder.decode(chunk.value,{stream:true})
   const lines=buffer.split('\n');buffer=lines.pop()
   for(const line of lines){
    const d=JSON.parse(line)
    if(d.error)throw Error(d.error)
    if(d.strategy_probs){
     const p=Math.max(...d.strategy_probs)
     text('orders','Driver’s choice: '+labels[d.strategy_probs.indexOf(p)]+' '+Math.round(100*p)+'%'+(p<1/3?', keeping the current pace':''))
    }
    if(d.delta||d.done){
     if(!row){row=log(car.name,'');job.row=row}
     const body=row.querySelector('p')
     if(d.delta)body.textContent+=d.delta
     if(d.done){
      if(!d.reply)throw Error('No text generated')
      body.textContent=d.reply
      const left=laps-car.s/length,detail=document.createElement('div');detail.className='detail'
      detail.textContent=d.mode+' · Tyres '+((car.life-20)/car.wear>=left?'should last':'may run short')+' · Fuel '+(car.fuel/car.usage>=left?'should last':'may run short')
      row.append(detail);done=true
     }
     $('messages').scrollTop=$('messages').scrollHeight
    }
   }
  }
  text('status','Channel open')
 }catch(e){
  if(!current())return
  if(row&&!row.querySelector('p').textContent)row.remove()
  const reason=job.signal.aborted?'Radio timed out':e.message
  text('status',reason);log('Radio',reason,'pit')
 }finally{
  clearTimeout(timer)
  if(current()){
   radioJob=null;$('lamp').className='lamp on'
   if(queue.length)transmit(queue.shift())
  }
 }
}
async function speak(message){
 if(!message.trim()||!car)return
 if(car.finish!==null){text('status','Race over');return}
 if(queue.length>=5){log('Radio','Queue full. Message not sent.','pit');return}
 if(car.pilot){
  // The pit wall takes orders for a stop. All else is for the mechanic, who gets it with the figures of the drive.
  log('You',message);try{const {said}=await api('crew',{message});if(!said){remarks.push(car.section+', '+Math.round(car.v*3.6)+' km/h: '+message.trim());if(remarks.length>12)remarks.shift()}log('Pit wall',said||'Noted for your mechanic: '+car.section,'pit')}catch(e){log('Pit wall',e.message,'pit')}
  return
 }
 if(radioJob?.automatic){
  radioJob.abort();radioJob.row?.remove();radioJob=null
 }
 log('You',message)
 if(agent){
  try{await api('message',{message})}catch(e){text('status',e.message)}
  return
 }
 if(!radioJob)transmit(message)
 else{queue.push(message);text('status',car.name+' is on the radio… · '+queue.length+' queued')}
}

/* ---------- controls ---------- */
// Without its packages or weights the local model cannot drive. Its card in the menu says so; the server's own message names files and stays in the console.
const chosen=()=>guest||document.querySelector('[name=who]:checked').value==='person'?'person':document.querySelector('[name=driver]:checked').value
function whoDrives(){const me=chosen()==='person';$('aids').hidden=$('test').hidden=!me;$('drivers').hidden=me;if(!me&&chosen()==='local')localReady()}
{const saved=localStorage.getItem('who');if(saved==='agent')document.querySelector('[name=who][value=agent]').checked=true}
document.querySelectorAll('[name=who]').forEach(i=>i.onchange=()=>{localStorage.setItem('who',i.value);whoDrives();if(!key)labelDriver()})
async function localReady(){
 let ready=true;try{const r=await fetch('/driver');if(r.status===503){ready=false;console.info((await r.json()).error?.message)}}catch{}
 text('local',ready?'Runs on this computer':'This computer cannot run it.');$('local').className=ready?'':'no';return ready
}
document.querySelectorAll('[name=driver]').forEach(i=>i.onchange=()=>{if(i.value==='local')localReady()})
$('teams').onclick=()=>openMenu(true);$('close').onclick=()=>openMenu(false);$('close').hidden=true
for(const op of ['host','practice','test'])$(op).onclick=()=>enter(op)
$('enter').onsubmit=e=>{e.preventDefault();enter('join')}
createNetwork({post,box:$('door'),button:$('network'),seen:()=>menu,busy:()=>false,join:code=>{$('code').value=code;enter('join')}})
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
 if(car.finish!==null)return nextRace()
 try{await(state.state==='waiting'?api('start'):api('pause',{paused:!state.paused}));poll()}catch(e){if(e.reason?.code==='car_not_ready'){await refused(e);openMenu(true)}else text('status',e.message)}
}
$('resetRace').onclick=nextRace;$('resetRace').disabled=!state
document.querySelectorAll('.quick button').forEach(b=>b.onclick=()=>speak(b.textContent))
$('talk').onsubmit=e=>{e.preventDefault();const input=e.target.querySelector('input');speak(input.value);input.value=''}
const fold=shut=>{$('radio').classList.toggle('shut',shut);text('fold',shut?'+':'–');$('fold').setAttribute('aria-label',(shut?'Show':'Hide')+' team radio')}
$('fold').onclick=()=>fold(!$('radio').classList.contains('shut'))
if(innerWidth<=720||innerHeight<=480)fold(true)   // a phone shows the road first
const settings=on=>{$('bar').classList.toggle('open',on);$('more').setAttribute('aria-expanded',on)}
$('more').onclick=()=>settings(!$('bar').classList.contains('open'))
addEventListener('pointerdown',e=>{if(!e.target.closest?.('#bar'))settings(false)})
function pick(id,options,apply){
 const saved=localStorage.getItem(id),set=v=>{text(id,v);localStorage.setItem(id,v);apply(v)}
 $(id).onclick=()=>set(options[(options.indexOf($(id).textContent)+1)%options.length]);set(options.includes(saved)?saved:$(id).textContent)
}
addEventListener('keydown',e=>{if(e.key==='c'&&!/INPUT|TEXTAREA/.test(e.target.tagName)&&!e.metaKey&&!e.ctrlKey&&!menu&&!replay)$('cam').click()})

/* ---------- playback ---------- */
const turn=(a,b,t)=>a+(((b-a+Math.PI)%(2*Math.PI)+2*Math.PI)%(2*Math.PI)-Math.PI)*t
function sample(dt){
 // Play a little behind the server so motion between updates is smooth.
 const newest=history.at(-1);if(!newest)return null
 const runs=state.state==='racing'&&!state.paused,mine=human?.running&&car.pilot?.by==='you'
 // At the wheel nothing is drawn that has not happened: the newest states with one tick between them, never a guess beyond the last.
 const goal=mine?Math.min(newest.clock,newest.clock+(runs?(performance.now()-received)/1000:0)-human.delay):newest.clock+(runs?Math.min(.12,(performance.now()-received)/1000):0)-.13
 playhead=playhead===null||Math.abs(goal-playhead)>.6?goal:playhead+dt*(state.state==='racing'&&!state.paused?1:0)+(goal-playhead)*Math.min(1,dt*(mine?8:3))
 if(mine)playhead=Math.min(playhead,newest.clock)
 return moment(playhead).list
}
// The cars at one moment, between the two states around it.
function moment(clock,from=history){
 let b=from.length-1;while(b>0&&from[b-1].clock>=clock)b--
 const B=from[b],A=from[Math.max(0,b-1)],t=B===A?1:clamp((clock-A.clock)/(B.clock-A.clock),0,1),list=[]
 for(const [id,to] of B.cars){
  if(to.gone&&id!==car.id)continue            // a car that has retired stands there, and can be hit, until the marshals have cleared it
  const was=A.cars.get(id)||to,o={...to}
  for(const k of ['s','y','v','steering','roll','pitch'])o[k]=mix(was[k],to[k],t)
  // The hands know a little before the picture what the gearbox was asked for.
  o.clock=clock;const soon=from.at(-1);if(soon.clock-clock<.35){const n=soon.cars.get(id);if(n){o.shift=n.shift;o.due=n.due}}
  if(id===car.id)o.pulls=human?.running&&car.pilot?.by==='you'?[...human.pulls]:null
  o.yaw=turn(was.yaw,to.yaw,t);if(id===car.id)o.rpm=mix(was.rpm,to.rpm,t);between(o,was,to,t,B.clock-A.clock)
  list.push(o)
 }
 return {list,loose:B.loose}
}
const parked={id:'show',s:6,y:0,v:0,yaw:0,steering:-.22,roll:0,pitch:0,brake:0,color:'#1f5fe0',body:[0,0,0,0]}
let over=0;const LINGER=15e3      // ms
function animate(now){
 const ms=now-last,dt=Math.min(.1,ms/1000),gone=Math.min(5,ms/1000);last=now      // gone: s since the last picture, for sounds that die away in real time on a slow computer too
 const hush=()=>noise.update(dt,[parked],parked,view.eye,'Chase',true)      // nobody hears the track in there
 if(garage?.active){hush();garage.frame(Math.min(.5,ms/1000));if(car)vision();requestAnimationFrame(animate);return}
 if($('learn')?.open){hush();if(car)vision();requestAnimationFrame(animate);return}      // the pages that explain cover the whole picture
 view.pace(ms)   // before drawing, because a resize clears the canvas
 if(replay&&(menu&&!replay.back||replay.key!==key))endReplay()
 if(replay){
  // Slowest around the impact.
  const off=replay.clock-replay.hit.t,slow=dt*(off>-.4&&off<.8?.28:.8);replay.clock+=slow;replay.shot.off=replay.clock-replay.hit.t
  const {list,loose}=moment(replay.clock,replay.frames),me=list.find(b=>b.id===car.id)
  if(me){view.setWeather(state.weather);view.frame(slow,list,me,false,loose);noise.update(dt,list,me,view.eye,'Trackside',false,view.weather)}
  if(!me||replay.clock>=replay.until)endReplay()
  requestAnimationFrame(animate);return
 }
 const list=car&&!(menu&&!agent)?sample(dt):null
 if(list){
  const me=list.find(b=>b.id===car.id)
  view.box=state.box;view.setWeather(state.weather);view.frame(dt,list,me,menu,state.loose);if(!menu){show(me);drawMap(list,me);drawTach(me.rpm,me.limiter)}
  // A wreck is still heard for a while after the race has ended for it: it hisses and ticks. Then the track falls silent with it.
  if(car.finish===null)over=0;else over||=now
  noise.update(gone,list,me,view.eye,view.camera,menu||state.paused||state.state!=='racing'&&state.state!=='finished'||car.finish!==null&&(!car.wrecked||now-over>LINGER),view.weather)
 }else{view.setWeather(null);view.frame(dt,[parked],parked,true);noise.update(dt,[parked],parked,view.eye,'Chase',true)}
 if(car)vision()
 if(alertUntil&&now>alertUntil){$('alert').hidden=true;alertUntil=0}
 requestAnimationFrame(animate)
}
try{
 view=await createView($('view'),course,t=>text('loadText',t))
}catch(e){text('loadText','The 3D view could not start: '+e.message);throw e}
noise=sound(view.track,$('sound'),$('volume'))
const tellNote=t=>{$('wheelNote').hidden=!t;if(t)text('wheelNote',t)}
human=createHuman({api,update,race:()=>({key,car,state,menu:menu||!!garage?.active}),note:tellNote,camera:()=>$('cam').click(),pause:()=>{if(!$('pause').disabled)$('pause').click()}})
$('aids').append(...SWITCHES.map(([id,name])=>{const l=document.createElement('label'),i=document.createElement('input'),s=document.createElement('span');i.type='checkbox';i.checked=human.aids[id];i.onchange=async()=>{i.checked=await human.set(id,i.checked)};s.textContent=name;l.append(i,s);if(id==='tilt'&&!matchMedia('(pointer:coarse)').matches)l.hidden=true;return l}));whoDrives()
// The seats let you look around. Say so until somebody has done it.
let hinted=0
function seatHint(name){
 clearTimeout(hinted);const on=/Passenger|Cockpit/.test(name)&&!menu&&!localStorage.getItem('looked');$('seatHint').hidden=!on
 if(on){text('seatHint',matchMedia('(pointer:coarse)').matches?'Drag to look around. Use two fingers to lean and zoom.':'Drag to look around, scroll to zoom, hold Shift to lean. Double-click looks ahead again.');hinted=setTimeout(()=>{$('seatHint').hidden=true},7000)}
}
$('view').addEventListener('pointerup',()=>{if(view.head.moved){localStorage.setItem('looked','1');$('seatHint').hidden=true}})
// Who drives sits in the car; who only watches follows it. Each choice is kept on its own.
const drives=()=>document.body.classList.contains('person')
function look(v){text('cam',v);view.camera=v;seatHint(v)}
function seat(){const saved=localStorage.getItem(drives()?'seat':'cam');look(CAMERAS.includes(saved)?saved:drives()?'Cockpit':'Chase')}
$('cam').onclick=()=>{const v=CAMERAS[(CAMERAS.indexOf(view.camera)+1)%CAMERAS.length];localStorage.setItem(drives()?'seat':'cam',v);look(v)}
// At the wheel the car's own instruments are all there is, until somebody asks for more.
pick('displays',['Car instruments','All displays'],v=>document.body.classList.toggle('bare',v==='Car instruments'));seat();pick('quality',Object.keys(QUALITY),v=>view.setQuality(v));pick('light',Object.keys(LIGHTS),v=>view.setLight(v))
// Blur and shake as a film camera has them, no blur, or neither.
if(matchMedia('(prefers-reduced-motion: reduce)').matches)text('motion','Calm')
pick('motion',['Film motion','No blur','Calm'],v=>{view.calm=v==='Calm';view.film.blur=v==='Film motion'})
const cached=sessionStorage.getItem('raceKey')
if(cached){
 ;[key,agent]=JSON.parse(cached)
 try{
  const s=await api('state');update(s);labelDriver();$('name').value=car.name;$('close').hidden=false
  document.querySelector('[name=who][value='+(car.pilot?'person':'agent')+']').checked=true;if(!car.pilot)document.querySelector('[name=driver][value='+(agent?'external':'local')+']').checked=true;whoDrives();labelDriver();if(car.pilot)fold(true);openMenu(false)
 }catch{key='';agent=''}
}
await showOwn();$('loading').classList.add('done');if(chosen()==='local')localReady()
// Requests go on in a hidden tab, and there the driver's camera follows them, because no picture is drawn to trigger it.
const pulse=new Worker('pulse.js');pulse.onmessage=()=>{poll();if(document.hidden)vision()}
window.race={view,sound:noise,ready:true,human,get state(){return state},get playhead(){return playhead},get garage(){return garage}}
requestAnimationFrame(animate)
