// The conversation with the mechanic in the garage. Every word on both sides is put on the page as plain text.
export function createTalk({el,button,post,note,draw,refresh,invite}){
 let messages=[],mechanic='',job=null,drive=null,last=0,draft='',busy=false,seen=0
 const box=el('textarea',{rows:3,maxlength:1000,placeholder:'For example: it pushes in fast bends and I am scared at Fuchsröhre','aria-label':'Message to the mechanic',oninput:e=>{draft=e.target.value},onkeydown:e=>{e.stopPropagation();if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();send()}}})
 const go=button('Send',()=>send(),{class:'g-main'})
 async function load(){
  const r=await post({op:'talk',after:last});if(r.messages.length){messages.push(...r.messages.filter(m=>m.id>last));last=messages.at(-1).id}
  mechanic=r.mechanic;job=r.job;drive=r.drive
 }
 async function send(){
  const text=draft.trim();if(!text||busy)return
  busy=true;go.disabled=true
  try{await post({op:'write',text});draft=box.value='';await load()}catch(e){note(e.message,'bad')}finally{busy=false;go.disabled=false;draw(true)}
 }
 async function undo(){
  try{const r=await post({op:'undo'});await load();await refresh();note(r.undone.length?'The agent’s last job is undone':'Undone')}catch(e){note(e.message,'bad')}draw(true)
 }
 const WHO={you:'You',agent:'Mechanic',garage:'Garage'}
 const HERE={listening:['ok','The mechanic is listening'],working:['ok','The mechanic is at work'],away:['warn','An agent has a key to this garage, but it is not here now. It reads your message when it comes back.'],none:['warn','No mechanic is connected. Your message waits here until you let an agent in.']}
 function panel(){
  const [kind,line]=HERE[mechanic]||['','Looking for the mechanic'],ago=drive&&Math.max(0,Date.now()/1000-drive.when),when=ago<90?'just now':ago<5400?Math.round(ago/60)+' minutes ago':new Date(drive?.when*1000).toLocaleString()
  setTimeout(()=>{const l=log.lastElementChild;if(l&&seen!==last){seen=last;l.scrollIntoView({block:'nearest'})}})
  const log=el('div',{class:'g-chat',role:'log','aria-label':'Conversation with the mechanic'},...messages.map(m=>el('div',{class:'g-say '+m.who},el('small',{text:WHO[m.who]||'Garage'}),el('p',{text:m.text}))))
  return [el('h3',{text:'Your mechanic'}),el('p',{class:'g-chip '+(kind==='ok'?'':kind),role:'status',text:line}),
   el('p',{class:'g-soft',text:drive?'Your last drive, '+when+': '+drive.summary+'. The mechanic sees its figures.':'Drive the car, and the mechanic sees what it did in every bend. Without a drive of yours only your words count.'}),
   messages.length?log:el('p',{class:'g-soft',text:'Say in your own words how the car feels and what you want. The mechanic asks when something is not clear, works on the car, and tells you what changed and why.'}),
   box,el('div',{class:'g-row'},go),
   job&&!job.undone&&job.changes.length?el('div',{class:'g-block g-job'},el('b',{text:'The mechanic’s last job'}),el('ul',{},...job.changes.slice(0,14).map(t=>el('li',{text:t})),job.changes.length>14?el('li',{text:'and '+(job.changes.length-14)+' more'}):null),button('Undo the whole job',undo)):null,
   job?.undone?el('p',{class:'g-soft',text:'The mechanic’s last job is undone.'}):null,
   ...invite()]
 }
 // Something came in: from the garage's news.
 async function news(here){if(here!==undefined&&here!==mechanic){mechanic=here;draw()}}
 async function fetchNew(){try{await load()}catch{}draw()}
 return {panel,news,fetchNew,load,get box(){return box},get waiting(){return messages.at(-1)?.who==='agent'&&seen!==last}}
}
