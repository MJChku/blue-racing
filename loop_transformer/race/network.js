// "Play on this network" in the menu. The host opens the door and sees who has come in; a guest sees the races that wait for them.
import {drawing} from './qr.js'
const el=(tag,o={},...inside)=>{const e=document.createElement(tag);for(const k in o)k==='class'?e.className=o[k]:k.startsWith('on')?e[k]=o[k]:e.setAttribute(k,o[k]);e.append(...inside.filter(x=>x!=null));return e}
export const guest=document.body.classList.contains('guest')
export function createNetwork({post,box,button,seen,join,busy}){
 let now={on:false},open=false,timer=0,drawn='',sure='',waiting=false
 const ask=async op=>{
  try{now=await post('/network',typeof op==='string'?{op}:op);if(op!=='status')problem.textContent=''}catch(e){problem.textContent=e.message}
  draw();if(op==='on')box.scrollIntoView({block:'nearest'})
 }
 const problem=el('p',{role:'alert',class:'warn'}),body=el('div'),press=(name,op,o={})=>el('button',{type:'button',...o,onclick:async e=>{if(waiting)return;waiting=true;e.target.disabled=true;await ask(op);waiting=false;e.target.disabled=false}},name)
 box.append(body,problem)
 function draw(){
  button.setAttribute('aria-expanded',open);box.hidden=!open
  const n=now.on?now.guests.length:0;button.querySelector('span').textContent=!now.on?'A phone or a second Mac joins':n?n+(n>1?' guests':' guest')+' connected':'Open. Nobody has joined yet'
  // Redrawn only when something else is to be seen, so that a button does not vanish under the finger. The clock of the code ticks by itself.
  const clock=body.querySelector('time');if(clock&&now.left)clock.textContent=time(now.left)
  const sig=JSON.stringify({...now,left:!!now.left,guests:now.guests?.map(g=>[g.id,g.name,g.seen>20]),sure});if(sig===drawn)return;drawn=sig
  if(!now.on)return body.replaceChildren(el('p',{},'Off. While it is on, devices in your home network can ask to join. Each needs a code from this screen. It ends when you quit the game.'),press('Switch on','on',{class:'go'}))
  const how=now.moved?el('p',{class:'warn'},'This computer has a new address in the network. Switch off and on again; the guests then need a new code.'):now.code?el('div',{class:'invite'},drawing(now.link),el('div',{},
    el('p',{},'Point the phone’s camera at the picture, or open'),...now.addresses.map((a,i)=>el('p',{},i?'or ':'',el('b',{},a.replace(/\/$/,'')))),
    el('p',{},'and enter ',el('strong',{class:'code'},now.code)),el('p',{class:'soft'},'Works once. ',el('time',{},time(now.left)),' left')))
   :el('p',{class:now.spoilt?'warn':''},now.spoilt?'Five wrong codes were entered, so the code was cancelled. If that was none of you, someone else in your network is trying. ':'')
  const list=now.guests.length?el('ul',{},...now.guests.map(g=>el('li',{},el('span',{},(g.name||'New guest')+' · '+g.device+' · '+g.address+(g.seen>20?' · away':'')),
    sure===g.id?press('Really throw out',{op:'out',id:g.id}):el('button',{type:'button',onclick:()=>{sure=g.id;draw()}},'Throw out')))):null
  const safe=now.secure
   ?el('details',{},el('summary',{},'The browser warns about the connection'),el('p',{},'That is expected once on each device: the connection is encrypted, but with a certificate that this computer made itself. On a Mac or iPhone choose Show Details, then visit this website. In Chrome choose Advanced, then Proceed.'),
     el('p',{},'To be certain that nobody sits in between, open the certificate in the browser and compare its SHA-256 fingerprint:'),el('code',{},now.fingerprint))
   :el('p',{class:'warn'},'Not encrypted: this computer has no openssl program. Anyone in the same network could read along and take over a guest’s place. There is no sound and no tilt steering on the guest’s device.')
  body.replaceChildren(how,el('div',{class:'row'},press(now.code?'New code':'Invite someone','code'),press('Switch off','off')),...[list,safe].filter(Boolean))
 }
 const time=s=>Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0')
 // A guest: the open races, by name.
 async function rooms(){
  try{const {rooms}=await (await fetch('/rooms')).json(),sig=JSON.stringify(rooms);if(sig===drawn)return;drawn=sig
   box.hidden=!rooms.length;body.replaceChildren(...rooms.map(r=>el('button',{type:'button',class:'go',onclick:()=>join(r.code)},'Join '+r.host+'’s race')))}catch{}
 }
 async function tick(){
  clearTimeout(timer)
  if(seen()&&!document.hidden&&!busy()){if(guest)await rooms();else if(open||now.on)await ask('status')}
  timer=setTimeout(tick,guest?2500:open?1000:4000)
 }
 if(guest)button.hidden=true
 else{button.onclick=()=>{open=!open;sure='';draw();if(open)box.scrollIntoView({block:'nearest'});tick()};draw();post('/network',{op:'status'}).then(s=>{now=s;draw()}).catch(()=>{button.hidden=true})}
 tick()
 return {get on(){return now.on}}
}
