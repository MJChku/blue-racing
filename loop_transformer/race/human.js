// You at the wheel: listens to keys, gamepad, thumbs and tilt, and trades them for the state of the race once per tick of the server.
import {Controls,shake,KEYS} from './controls.js'
const $=id=>document.getElementById(id),clamp=(x,a,b)=>Math.max(a,Math.min(b,x))
// The switches that the real car has, and how you hold the wheel on a phone.
export const SWITCHES=[['tc','Traction control'],['abs','ABS'],['auto','Automatic gearbox'],['tilt','Tilt to steer']]
const USUAL={tc:true,abs:true,auto:true,tilt:false}
export function createHuman({api,update,race,note,camera,pause}){
 const c=new Controls(),saved=JSON.parse(localStorage.getItem('aids')||'{}'),aids=Object.fromEntries(Object.entries(USUAL).map(([k,v])=>[k,saved[k]??(k==='tilt'?matchMedia('(pointer:coarse)').matches:v)])),glass=matchMedia('(pointer:coarse)').matches
 // The numbers go on from the clock: the server drops what is older than the last it heard, also what a reloaded page counts from one again.
 let running=false,seq=Date.now(),last=0,sent=0,want=null,by='',lost=false,shaken=0,hits=0
 const stats={wait:[],gap:[]},keep=(l,x)=>{l.push(x);if(l.length>400)l.shift()}
 c.manual=!aids.auto
 const on=()=>{const {key,car,state,menu}=race();return !!(key&&car?.pilot&&!document.hidden&&!menu&&car.finish===null&&state.state==='racing')}
 async function send(extra){
  const {car}=race(),now=performance.now(),hands=c.step(last?(now-last)/1000:.025,{v:car.along??car.v,gear:car.gear});last=sent=now
  // T and the button work at once. A key, a pedal or a thumb takes the wheel back from the built-in driver; what is merely held down does so only after a moment without a connection.
  let act=want;want=null;if(c.wants(now/1000,car.pilot.by,car.pilot.why)&&!act)act='take'
  const late=setTimeout(()=>{lost=true;show()},700)
  const s=await api('wheel',{...hands,tc:aids.tc,abs:aids.abs,seq:++seq,...(act?{do:act}:{}),...extra}).finally(()=>clearTimeout(late))
  keep(stats.wait,performance.now()-now);return s
 }
 async function run(){
  if(running)return;running=true;last=0;let before=0,failed=0
  while(on()){
   const key=race().key
   try{
    pads();const s=await send();if(race().key!==key)break
    const now=performance.now();if(before)keep(stats.gap,now-before);before=now;failed=0;lost=false;update(s);feel(s.car)
   }catch(e){
    // The server's own rule: without a word for half a second its driver has the car. What is held down stays held, so the wheel is yours again with the first answer.
    if(race().key!==key||[403,404,410].includes(e.status))break
    lost=++failed>2;show();await new Promise(r=>setTimeout(r,lost?250:15))
   }
   show()
  }
  running=false;c.release();show()
 }
 // A press does not wait for the round that is under way.
 function hurry(){if(running&&performance.now()-sent>3)send().then(s=>{if(running)update(s)}).catch(()=>{})}
 function give(why='give'){c.release();want=why;if(running)hurry()}
 // The tab goes into the background: say so while there is time, the driver takes over at once.
 function away(){
  const {key,car}=race();if(!key||!car?.pilot||car.pilot.by!=='you')return
  c.release();fetch('/arena',{method:'POST',keepalive:true,headers:{'Content-Type':'application/json'},body:JSON.stringify({op:'wheel',key,seq:++seq,do:'hidden'})}).catch(()=>{})
 }
 document.addEventListener('visibilitychange',()=>{if(document.hidden)away()})
 addEventListener('blur',()=>{if(c.held.size){c.release();if(running)give('hidden')}})
 const typing=e=>/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)&&e.target.type!=='range'||e.metaKey||e.ctrlKey||e.altKey
 addEventListener('keydown',e=>{
  if(!on()||typing(e))return
  if(e.code==='KeyT'){if(!e.repeat)toggle()}
  else if(e.code==='KeyP'){if(!e.repeat)pause()}
  else if(c.key(e.code,true,e.repeat)){if(!e.repeat)hurry()}
  else return
  e.preventDefault();e.stopImmediatePropagation()         // the arrows would turn the head in the seats
 },true)
 addEventListener('keyup',e=>{if(KEYS[e.code]){c.key(e.code,false);hurry()}},true)
 const toggle=()=>{if(race().car?.pilot?.by==='you')give();else{want='take';if(running)hurry()}}
 /* ---------- gamepad ---------- */
 function pads(){
  let p=null;for(const g of navigator.getGamepads?.()||[])if(g?.connected&&g.mapping==='standard'){p=g;break}
  const hit=c.pad(p);if(hit?.camera)camera();if(hit?.hand)toggle();if(hit?.pause)pause();return p
 }
 function feel(car){
  const now=performance.now(),blow=(car.hits||[]).reduce((m,h)=>h.t>hits?Math.max(m,h.closing):m,0);hits=Math.max(hits,...(car.hits||[]).map(h=>h.t));if(car.time<hits-5)hits=0
  if(car.pilot?.by!=='you'||now-shaken<50&&!blow)return
  shaken=now;const s=shake(car);if(blow>1)s.strong=Math.max(s.strong,Math.min(1,blow/8))
  if(s.strong+s.weak>.05){
   const p=c.stick.on&&[...navigator.getGamepads?.()||[]].find(g=>g?.connected);p?.vibrationActuator?.playEffect?.('dual-rumble',{duration:blow>1?220:70,strongMagnitude:s.strong,weakMagnitude:s.weak}).catch?.(()=>{})
   if(glass&&(blow>1||s.weak>.35))navigator.vibrate?.(blow>1?90:15)
  }
 }
 /* ---------- thumbs ---------- */
 const pads_=$('touch'),steer=$('tSteer'),knob=$('tKnob');let thumb=null
 steer.addEventListener('pointerdown',e=>{e.preventDefault();steer.setPointerCapture(e.pointerId);thumb={id:e.pointerId,x:e.clientX};c.touch({on:true},true);move(e)})
 const move=e=>{
  if(thumb?.id!==e.pointerId)return
  // The middle is where the thumb came down, and follows it when it goes further than the glass has room for.
  const reach=clamp(steer.clientWidth*.40,48,110);let x=(e.clientX-thumb.x)/reach;if(Math.abs(x)>1.15){thumb.x=e.clientX-Math.sign(x)*1.15*reach;x=Math.sign(x)}
  c.touch({steer:clamp(x,-1,1),on:true});knob.style.transform='translateX('+(clamp(x,-1,1)*reach).toFixed(0)+'px)'
 }
 steer.addEventListener('pointermove',move)
 for(const n of ['pointerup','pointercancel'])steer.addEventListener(n,e=>{if(thumb?.id!==e.pointerId)return;thumb=null;c.touch({steer:0,on:!!(c.thumb.gas||c.thumb.brake)});knob.style.transform=''})
 for(const [id,k] of [['tGas','gas'],['tBrake','brake']]){
  // Higher on the pedal is more. The upper third is all of it.
  const b=$(id),fill=b.querySelector('i');let mine=null
  const press=e=>{const r=b.getBoundingClientRect(),x=clamp((r.bottom-e.clientY)/r.height*1.35+.08,.15,1);c.touch({[k]:x,on:true});fill.style.transform='scaleY('+x.toFixed(2)+')'}
  b.addEventListener('pointerdown',e=>{e.preventDefault();b.setPointerCapture(e.pointerId);mine=e.pointerId;c.touch({on:true},true);press(e);hurry()});b.addEventListener('pointermove',e=>{if(e.pointerId===mine)press(e)})
  for(const n of ['pointerup','pointercancel'])b.addEventListener(n,e=>{if(e.pointerId!==mine)return;mine=null;c.touch({[k]:0});c.thumb.on=!!(thumb||c.thumb.gas||c.thumb.brake);fill.style.transform='scaleY(0)';hurry()})
 }
 // Clutch and starter are down or up.
 for(const [id,k] of [['tClutch','clutch'],['tStart','starter']]){
  const b=$(id);let mine=null
  b.addEventListener('pointerdown',e=>{e.preventDefault();b.setPointerCapture(e.pointerId);mine=e.pointerId;b.classList.add('down');c.touch({[k]:1,on:true},true);hurry()})
  for(const n of ['pointerup','pointercancel'])b.addEventListener(n,e=>{if(e.pointerId!==mine)return;mine=null;b.classList.remove('down');c.touch({[k]:0,on:!!(thumb||c.thumb.gas||c.thumb.brake)});hurry()})
 }
 for(const [id,n] of [['tUp',1],['tDown',-1]])$(id).addEventListener('pointerdown',e=>{e.preventDefault();c.pull(n);hurry()})
 /* ---------- tilt ---------- */
 // Held like a wheel: the angle of gravity in the plane of the screen.
 function lean(e){const g=e.accelerationIncludingGravity;if(g&&g.x!==null)c.feel(g.x,g.y,(screen.orientation?.angle??window.orientation??0)*Math.PI/180,performance.now()/1000)}
 let refused=false,asking=false
 async function tilt(yes){
  removeEventListener('devicemotion',lean);c.tilt(null);c.grip=null;if(!yes)return true
  const D=window.DeviceMotionEvent;if(!D)return false
  if(D.requestPermission){const said=await D.requestPermission().catch(()=>'');if(said!=='granted'){refused=said==='denied';return false}}
  addEventListener('devicemotion',lean);return true
 }
 // A phone steers by turning it, unless its owner chose the thumb. Some phones allow that only from a tap.
 // It asks again with the next tap until there is an answer, and says so when it is no.
 if(aids.tilt&&!window.DeviceMotionEvent?.requestPermission)tilt(true)
 addEventListener('click',async()=>{
  if(!aids.tilt||c.lean!==null||refused||asking||!window.DeviceMotionEvent?.requestPermission)return
  asking=true;await tilt(true);asking=false;if(refused)note('The browser does not tell the game how you hold the phone. Allow motion for this page in its settings, or steer with your thumb')
 })
 async function set(name,yes){
  if(name==='tilt'&&!await tilt(yes)){note('This device does not tell the page how it is held');yes=false}
  aids[name]=yes;c.manual=!aids.auto;localStorage.setItem('aids',JSON.stringify(aids));show();return yes
 }
 /* ---------- what the page says about it ---------- */
 function show(){
  const {car,menu}=race(),mine=!!car?.pilot&&!menu&&car.finish===null,now=!mine?'':lost?'lost':car.pilot.by==='you'?'you':'driver'
  const thumbs=mine&&(glass||c.thumb.on);if(pads_.hidden===thumbs){pads_.hidden=!thumbs;document.body.classList.toggle('thumbs',thumbs)}
  $('tUp').hidden=$('tDown').hidden=aids.auto;steer.hidden=aids.tilt&&c.lean!==null
  const b=$('hand');b.hidden=!mine;const t=now==='you'?'Hand over':'Take the wheel';if(b.textContent!==t)b.textContent=t
  const line=now==='lost'?'No connection. Your driver has the car':now==='driver'?({start:'Your driver holds the car',hidden:'You looked away. Your driver has the car',signal:'No signal from your controls. Your driver has the car',pit:'Your driver does the pit stop',asked:'Your driver has the car'}[car.pilot.why]||'Your driver has the car')+(car.pilot.why==='start'||c.ready(performance.now()/1000)?glass?' · Touch the controls to drive':' · Press a driving key to drive':glass?' · Lift your thumbs, then touch the controls to drive':' · Let go, then press a driving key to drive'):''
  const still=now==='you'?c.stands(car,glass):'',said=still||line      // the engine comes first: without it nothing else helps
  if(said!==by){by=said;note(said)}
 }
 $('hand').onclick=()=>{toggle();$('hand').blur()}
 return {controls:c,aids,set,run,show,away,give,stats,get running(){return running},
  get pulls(){return c.pulls},
  // How long a state waits before it is drawn: one tick, and what the last answers came late.
  get delay(){const g=stats.gap.slice(-80);if(g.length<20)return .05;const s=[...g].sort((a,b)=>a-b);return clamp((s[Math.floor(s.length*.95)]-s[Math.floor(s.length*.5)])/1000,.004,.08)+.026}}
}
