// The conversation with the mechanic in the garage. Every word on both sides is put on the page as plain text.
export function createTalk({el,button,post,note,draw,invite}){
 let messages=[],mechanic='',jobs=[],chosen='',job=null,drive=null,last=0,draft='',busy=false,seen=0,stood='',ended=0,chat=null      // stood: whether somebody was at work when the last line was shown; ended: the last line before the job that ended while this page was open
 const box=el('textarea',{rows:3,maxlength:1000,placeholder:'For example: it pushes in fast bends and I am scared at Fuchsröhre','aria-label':'Message to the mechanic',oninput:e=>{draft=e.target.value},onkeydown:e=>{e.stopPropagation();if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();send()}}})
 const go=button('Send',()=>send(),{class:'g-main'})
 function set(now){if(now==='doing')ended=0;else if(mechanic==='doing')ended=1;mechanic=now}
 async function load(){
  const r=await post({op:'talk',after:last});if(r.messages.length){messages.push(...r.messages.filter(m=>m.id>last));last=messages.at(-1).id}
  set(r.mechanic);job=r.job;jobs=r.jobs||[];drive=r.drive
 }
 async function send(){
  const text=draft.trim();if(!text||busy)return
  busy=true;go.disabled=true
  try{await post({op:'write',text});draft=box.value='';await load()}catch(e){note(e.message,'bad')}finally{busy=false;go.disabled=false;draw(true)}
 }
 // Whole jobs that the mechanic can do without an AI, with the same hands and step by step.
 async function ask(d){if(busy)return;busy=true;try{await post({op:'job',...d});await load()}catch(e){note(e.message,'bad')}finally{busy=false;draw(true)}}
 function order(){
  if(mechanic==='working'||mechanic==='doing')return []
  const groups=new Map();for(const j of jobs){if(!groups.has(j.group))groups.set(j.group,[]);groups.get(j.group).push(j)}
  chosen||=jobs[0]?.id||'';const pick=el('select',{'aria-label':'Job for the mechanic',onchange:e=>{chosen=e.target.value;draw(true)}},...[...groups].map(([g,l])=>el('optgroup',{label:g},...l.map(j=>el('option',{value:j.id,text:j.name})))));pick.value=chosen
  const j=jobs.find(j=>j.id===chosen)
  return [el('div',{class:'g-row'},button('Repair the damage',()=>ask({do:'repair'}),{class:'g-main'})),el('p',{class:'g-soft',text:'After a crash. The mechanic looks for the damage and repairs what is possible, step by step.'}),el('h4',{text:'Ask for a job'}),j?pick:null,j?el('p',{class:'g-soft',text:'About '+j.minutes+' minutes on the workshop clock, with the wait for the parts. You see every step, and you can make it faster, pause it or stop it.'}):null,
   el('div',{class:'g-row'},j?button('Do this job',()=>ask({id:chosen}),{class:'g-main'}):null,button('Look the car over',()=>ask({do:'look'})),button('Put back what is off',()=>ask({do:'finish'})))]
 }
 const works=()=>mechanic==='working'||mechanic==='doing'
 const WHO={you:'You',agent:'Mechanic',garage:'Garage'}
 const HERE={listening:['ok','The mechanic is listening'],working:['ok','The mechanic is at work'],doing:['ok','The mechanic is at work'],away:['warn','A mechanic has a key to this garage, but is not here now. Your message is read when the mechanic comes back.'],none:['warn','No AI is connected. The mechanic does the jobs listed here.']}
 function panel(){
  const [kind,line]=HERE[mechanic]||['','Looking for the mechanic'],ago=drive&&Math.max(0,Date.now()/1000-drive.when),when=ago<90?'just now':ago<5400?Math.round(ago/60)+' minutes ago':new Date(drive?.when*1000).toLocaleString()
  // The last line is shown when it is new, and when a job begins or ends: then the choice of jobs above it goes or comes and moves it away.
  // The conversation rolls by itself and is built anew with every drawing, so its place is kept. All this before the picture is shown.
  const y=chat?.isConnected?chat.scrollTop:0;queueMicrotask(()=>{chat=log;log.scrollTop=y;const l=log.lastElementChild,at_=String(works());if(l?.isConnected&&(seen!==last||stood!==at_)){seen=last;stood=at_;l.scrollIntoView({block:'nearest'})}})
  const log=el('div',{class:'g-chat',role:'log','aria-label':'Conversation with the mechanic'},...messages.map(m=>el('div',{class:'g-say '+m.who},el('small',{text:WHO[m.who]||'Garage'}),el('p',{text:m.text}))))
  const alone=mechanic==='none'||mechanic==='doing'
  return [el('h3',{text:'Your mechanic'}),el('p',{class:'g-chip '+(kind==='ok'?'':kind),role:'status',text:line}),...order(),alone?null:el('h4',{text:'Talk with the mechanic'}),
   ...(alone?[]:[el('p',{class:'g-soft',text:drive?'Your last drive, '+when+': '+drive.summary+'. The mechanic sees its figures.':'Drive the car, and the mechanic sees what it did in every bend. Without a drive of yours only your words count.'})]),
   messages.length?log:alone?null:el('p',{class:'g-soft',text:'Say in your own words how the car feels and what you want. The mechanic asks when something is not clear, works on the car, and tells you what changed and why.'}),
   ...(alone?[]:[box,el('div',{class:'g-row'},go)]),
   job&&job.changes.length?el('div',{class:'g-block g-job'},el('b',{text:mechanic==='working'||mechanic==='doing'?'So far':'The mechanic’s last job'}),el('ul',{},...job.changes.slice(0,14).map(t=>el('li',{text:t})),job.changes.length>14?el('li',{text:'and '+(job.changes.length-14)+' more'}):null)):null,
   ...(mechanic==='doing'?[]:invite())]
 }
 // Something came in: from the garage's news.
 async function news(here){if(here!==undefined&&here!==mechanic){set(here);draw()}}
 async function fetchNew(){try{await load()}catch{}draw()}
 // What a job that has just ended leaves: what is missing on the car, or that it is ready. Until the next job, or until somebody touches the car (forget).
 const MISSING=/^(Still off the car|On the car, but not with all its screws|Still broken|These parts are still off): /
 function closing(){
  if(!ended)return [];const l=messages.slice(messages.findLastIndex(m=>m.who==='you')+1).filter(m=>m.who==='agent').map(m=>m.text),bad=l.filter(t=>MISSING.test(t));
  return bad.length?bad:l.some(t=>/^I am through, /.test(t))?['The car is ready.']:l.slice(-1)}
 return {closing,forget(){ended=0},panel,news,fetchNew,load,get box(){return box},get waiting(){return messages.at(-1)?.who==='agent'&&seen!==last}}
}
