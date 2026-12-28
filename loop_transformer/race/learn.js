// The pages that explain: parts, experiments, lessons, your own car and the last drive. Every word and every number comes from the
// server (learn.py); here is only how it looks. It opens when somebody asks for it and never during a drive.
import {lookback} from './lookback.js'
const A='#3987e5',B='#d95926',C='#98a4ae',BAR='#aab4bd'                         // first case, second case, the car in front; a length that belongs to no case
const $=id=>document.getElementById(id),NS='http://www.w3.org/2000/svg'
function el(tag,o={},...kids){const e=document.createElement(tag);for(const [k,v] of Object.entries(o)){if(v==null||v===false)continue;if(k==='text')e.textContent=v;else if(k.startsWith('on'))e[k]=v;else e.setAttribute(k,v===true?'':v)}e.append(...kids.flat(3).filter(x=>x!=null&&x!==false));return e}
function svg(tag,o={},...kids){const e=document.createElementNS(NS,tag);for(const [k,v] of Object.entries(o)){if(v==null)continue;if(k==='text')e.textContent=v;else if(k.startsWith('on'))e[k]=v;else e.setAttribute(k,v)}e.append(...kids.flat(3).filter(Boolean));return e}
const clamp=(x,a,b)=>Math.min(b,Math.max(a,x)),num=(x,n=0)=>x==null?'':(+x).toLocaleString('en-US',{minimumFractionDigits:n,maximumFractionDigits:n}).replace('-','−')
const wide=()=>innerWidth<760?360:640                                        // drawings have this many units, so that their letters stay readable on a phone
const say=(t,n)=>t.replace(/\{(\w+)\}/g,(_,k)=>n[k]??'')

export function attach(post,garage,testDrive){
 let box,book,W,tab='parts',at={},results={},busy=false,serial=0
 const ask=d=>post({op:'learn',lang:localStorage.getItem('language')||navigator.language.slice(0,2),...d})
 $('learnIt').onclick=()=>open('parts');$('whyIt').onclick=()=>open('drive')
 addEventListener('learn',e=>open('parts',e.detail.part));addEventListener('language',()=>{book=null;results={};if(box?.open)open(tab,at[tab])})
 async function open(where,what){
  if(!box){box=el('dialog',{id:'learn','aria-labelledby':'learnTitle'});document.body.append(box);box.addEventListener('keydown',e=>e.stopPropagation());box.addEventListener('close',()=>{serial++})}
  if(!box.open)box.showModal()
  try{if(!book){box.replaceChildren(el('p',{class:'l-wait',text:'…'}));book=await ask({what:'words'});W=book.words}}catch(e){box.replaceChildren(el('p',{class:'l-wait',role:'alert',text:e.message}),el('button',{text:'Close',onclick:()=>box.close()}));return}
  go(where,what)
 }
 function go(where,what){tab=where;at={...at,[where]:what};draw()}
 async function draw(focus=true){
  const n=++serial,tabs=el('div',{class:'l-tabs',role:'tablist'},Object.entries(W.tabs).map(([k,t])=>el('button',{role:'tab','aria-selected':String(tab===k),tabindex:tab===k?0:-1,text:t,onclick:()=>go(k),onkeydown:e=>{const d={ArrowRight:1,ArrowLeft:-1}[e.key];if(!d)return;e.preventDefault();const l=Object.keys(W.tabs);go(l[(l.indexOf(tab)+d+l.length)%l.length]);box.querySelector('[aria-selected=true]').focus()}})))
  const body=el('div',{class:'l-body',role:'tabpanel',tabindex:-1},el('p',{class:'l-soft',text:'…'}))
  box.replaceChildren(el('header',{},el('h2',{id:'learnTitle',text:W.title}),tabs,el('button',{class:'l-close',text:W.close,onclick:()=>box.close()})),body);box.querySelector('[aria-selected=true]').scrollIntoView({block:'nearest',inline:'nearest'})
  try{const page=await {parts,trials,lessons,own,drive}[tab](at[tab]);if(n!==serial)return;body.replaceChildren(...[page].flat().filter(Boolean));if(focus&&at[tab])body.focus({preventScroll:true})}catch(e){if(n===serial)body.replaceChildren(el('p',{role:'alert',text:e.message}))}
 }
 const p=(t,c)=>el('p',{class:c,text:t}),back=k=>el('button',{class:'l-back',text:'‹ '+W.back,onclick:()=>go(k)})
 const sources=l=>el('details',{class:'l-sources'},el('summary',{text:W.sources}),el('ul',{},l.map(s=>el('li',{},s.url?el('a',{href:s.url,target:'_blank',rel:'noopener noreferrer',text:s.name}):[s.name,el('i',{text:' · '+W.book})]))))
 const named=l=>sources((l||[]).map(k=>book.sources[k]))

 /* ---------- parts ---------- */
 async function parts(id){
  const list=el('div',{class:'l-list'}),find=el('input',{type:'search',placeholder:W.search,'aria-label':W.search,value:at.find||null})
  const fill=()=>{const q=(at.find=find.value).toLowerCase().trim(),l=book.parts.filter(x=>!q||(x.name+' '+x.words+' '+x.short).toLowerCase().includes(q));let last;list.replaceChildren(...l.flatMap(x=>{const h=x.group!==last&&el('h4',{text:x.group[0].toUpperCase()+x.group.slice(1)});last=x.group;return [h,el('button',{'aria-current':id&&(x.id===id||x.key===at.key)?'true':null,onclick:()=>go('parts',x.id)},el('b',{text:x.name}))].filter(Boolean)}),...l.length?[]:[p(W.found_none,'l-soft')])}
  find.oninput=fill
  let page=null;at.key=null
  if(id){const {part}=await ask({what:'part',id});at.key=part.key;page=article(part)}
  fill()
  return el('div',{class:'l-split'+(id?' one':'')},el('nav',{'aria-label':W.tabs.parts},p(say(W.parts_about,book),'l-soft'),find,list),el('article',{},id?[back('parts'),page]:[el('h3',{text:W.about}),drawing('patch'),p(book.parts[0].short,'l-lead')]))
 }
 function article(d){
  const chips=(t,l)=>l.length?el('p',{class:'l-chips'},el('span',{text:t}),l.map(x=>el('button',{text:x.name,onclick:()=>go('parts',x.id)}))):null
  const more=(k,open)=>el('details',{class:'l-more',open,ontoggle:e=>localStorage.setItem('learn-'+k,e.target.open?1:0)},el('summary',{text:W[k]}),p(d[k]),k==='physics'?p(d.yours?W.yours:W.delivered,'l-soft'):null)
  if(!d.written)return [el('h3',{text:d.name}),p(W.none),chips(W.sits_on,d.sits_on),chips(W.carries,d.carries)]
  return [el('h3',{text:d.topic}),d.topic===d.name?null:p(d.name,'l-soft'),p(d.short,'l-lead'),drawing(d.drawing),more('how',localStorage.getItem('learn-how')!=='0'),more('physics',localStorage.getItem('learn-physics')==='1'),
   el('dl',{class:'l-facts'},['wears','worn','loose','missing','check'].map(k=>el('div',{},el('dt',{text:W[k]}),el('dd',{text:d[k]})))),
   el('section',{class:'l-own'},el('h4',{text:W.own}),p(d.own)),el('h4',{text:W.race}),p(d.race),d.game?[el('h4',{text:W.game}),p(d.game)]:null,
   d.trials.length?el('div',{class:'l-row'},d.trials.map(k=>el('button',{text:W.try+': '+book.trials.find(t=>t.id===k).name,onclick:()=>go('trials',k)}))):null,chips(W.sits_on,d.sits_on),chips(W.carries,d.carries),sources(d.sources)]
 }

 /* ---------- experiments ---------- */
 function trials(id){
  if(!id)return el('div',{class:'l-cards'},book.trials.map(t=>el('button',{onclick:()=>go('trials',t.id)},el('b',{text:t.name}),el('span',{text:t.ask}))))
  const t=book.trials.find(x=>x.id===id),s=results[id]??={choice:t.choices[0],guess:null,own:false,r:null},out=el('div',{class:'l-out','aria-live':'polite'})
  const radio=(name,l,now,pick)=>l.map((x,i)=>el('label',{},el('input',{type:'radio',name,value:String(i),checked:now===i,onchange:()=>{pick(i)}}),el('span',{text:x})))
  const run=el('button',{class:'go',text:W.run,disabled:s.guess==null||busy,onclick:async()=>{
   busy=true;const was=serial;run.disabled=true;run.textContent=W.running+' …';out.replaceChildren()
   const wanted={choice:s.choice,own:s.own}
   try{s.r=(await ask({what:'try',trial:id,...wanted})).result;s.r.guess=s.guess;if(serial===was)out.replaceChildren(...result(t,s.r))}catch(e){if(serial===was)out.replaceChildren(el('p',{role:'alert',text:e.message}))}
   busy=false;run.textContent=W.run;run.disabled=s.guess==null}})
  const stale=()=>{s.r=null;out.replaceChildren()}
  if(s.r)out.append(...result(t,s.r))
  return el('div',{class:'l-trial'},back('trials'),el('h3',{text:t.name}),p(t.ask,'l-lead'),p(t.setup,'l-soft'),
   el('fieldset',{class:'l-pick'},el('legend',{text:t.choice}),radio('choice',t.choices.map(c=>c+' '+t.unit),t.choices.indexOf(s.choice),i=>{s.choice=t.choices[i];stale()})),
   el('label',{class:'l-check'},el('input',{type:'checkbox',checked:s.own,onchange:e=>{s.own=e.target.checked;stale()}}),W.own_car),
   el('fieldset',{class:'l-guess'},el('legend',{text:W.guess}),radio('guess',t.options,s.guess,i=>{s.guess=i;run.disabled=busy})),run,out,named(book.from_.trials[id]))
 }
 function result(t,r){
  const [a,b]=r.cases.map(c=>c.numbers),names=r.cases_named,row=(k,f,n=1)=>[W[k],...[a,b].map(x=>num(x[f],n))]
  const [view,plot,table]=t.id==='distance'?gapView(r,names,row):t.id==='nuts'?nutView(r,names,row):stopView(r,names,row)
  return [el('p',{class:'l-verdict'},el('b',{text:r.guess===r.answer?W.right:W.wrong+t.options[r.answer]+'.'})),p(r.says,'l-lead'),view,plot,el('h4',{text:W.why}),p(r.why),el('section',{class:'l-own'},el('h4',{text:W.road}),p(r.road)),
   el('details',{class:'l-sources'},el('summary',{text:W.table}),el('table',{},el('thead',{},el('tr',{},el('td'),names.map(x=>el('th',{scope:'col',text:x})))),el('tbody',{},table.map(([h,...c])=>el('tr',{},el('th',{scope:'row',text:h}),c.map(x=>el('td',{text:x})))))),p(W.live,'l-soft'))]
 }
 const legend=l=>el('p',{class:'l-legend'},l.map(([c,t,dash])=>el('span',{},el('i',{class:dash||null,style:`--c:${c}`}),t)))
 const car=(x,y,k,c)=>svg('g',{transform:`translate(${x.toFixed(1)} ${y}) scale(${k.toFixed(3)})`},svg('rect',{x:-4.35,y:-1,width:4.35,height:2,rx:.6,fill:c}),svg('rect',{x:-2.9,y:-.75,width:1.5,height:1.5,rx:.3,fill:'#0b1016aa'}))
 function stopView(r,names,row){
  // To scale: the way of one second, then the way of the brakes.
  const l=r.cases.map(c=>c.numbers),w=wide(),far=Math.max(...l.map(x=>x.whole)),m=(w-110)/far
  const pic=svg('svg',{viewBox:`0 0 ${w} 132`,role:'img','aria-label':r.says},l.flatMap((x,i)=>{const y=34+i*58,c=[A,B][i];return [svg('text',{x:15,y:y-14,text:names[i]}),svg('rect',{x:.75,y:y+.75,width:x.react_m*m-1.5,height:12.5,fill:'#ffffff1f',stroke:BAR,'stroke-width':1.5}),svg('circle',{cx:5,cy:y-19,r:5,fill:c}),svg('rect',{x:x.react_m*m+2,y,width:Math.max(1,x.metres*m-2),height:14,rx:3,fill:BAR}),car(x.whole*m+22,y+7,4.6,'#fff'),svg('text',{x:x.whole*m+30,y:y+12,text:num(x.whole)+' m'}),x.react_m*m>42?svg('text',{x:6,y:y+11.5,class:'tick',text:num(x.react_m)+' m'}):null,x.metres*m>42?svg('text',{x:x.react_m*m+8,y:y+11.5,class:'on',text:num(x.metres,1)+' m'}):null]}))
  return [el('figure',{},pic,legend([[BAR,W.reaction,'open'],[BAR,W.braking]])),chart(r.cases.map((c,i)=>({name:names[i],colour:[A,B][i],points:c.trace.map(x=>[x[1],x[2]])})),W.way_axis,W.speed_axis),
   [row('row_way','metres'),row('row_time','seconds',2),row('row_g','mean_g',2),row('row_energy','energy_kj',0),row('row_disc','disc_front',0)]]
 }
 function gapView(r,names,row){
  const w=wide(),l=r.cases.map(c=>({n:c.numbers,e:c.trace.at(-1)})),far=Math.max(...l.map(x=>x.e[3])),m=(w-50)/far
  const pic=svg('svg',{viewBox:`0 0 ${w} 140`,role:'img','aria-label':r.says},l.flatMap(({n,e},i)=>{const y=40+i*66;return [svg('rect',{x:0,y:y-11,width:w,height:22,fill:'#ffffff0d'}),svg('text',{x:0,y:y-18,text:names[i]}),svg('text',{x:w,y:y-18,'text-anchor':'end',text:n.hit?W.touch+': +'+num(n.closing)+' km/h':num(n.left_m)+' m'}),car((e[1]+4.35)*m,y,m*(m<3?1.4:1),[A,B][i]),car((e[3]+4.35)*m,y,m*(m<3?1.4:1),C),n.hit?null:svg('path',{d:`M${(e[1]+4.35)*m+3} ${y}H${e[3]*m-3}`,stroke:'#fff','stroke-dasharray':'3 4'})]}))
  return [el('figure',{},pic,legend([[A,names[0]],[B,names[1]],[C,W.front]])),chart([...r.cases.map((c,i)=>({name:names[i],colour:[A,B][i],points:c.trace.map(x=>[x[0],x[2]])})),{name:W.front,colour:C,dash:true,points:r.cases[1].trace.map(x=>[x[0],x[4]])}],W.row_time,W.speed_axis),
   [row('row_gap','gap_m'),row('row_left','left_m'),row('row_closing','closing',0)]]
 }
 function nutView(r,names,row){
  const w=wide(),l=r.cases.map(c=>c.numbers),m=(w-40)/1500
  const pic=svg('svg',{viewBox:`0 0 ${w} 128`,role:'img','aria-label':r.says},l.flatMap((n,i)=>{const y=36+i*58,end=n.lost?n.lost_m:n.way;return [svg('text',{x:15,y:y-13,text:names[i]}),svg('rect',{x:0,y:y-4,width:w,height:8,fill:'#ffffff14'}),svg('rect',{x:0,y:y-4,width:end*m,height:8,rx:3,fill:BAR}),svg('circle',{cx:5,cy:y-18,r:5,fill:[A,B][i]}),svg('circle',{cx:end*m+(n.lost?16:9),cy:y,r:8,fill:'none',stroke:'#fff','stroke-width':4}),svg('text',{x:Math.min(end*m+32,w-150),y:y+22,text:(n.lost?W.comes_off:W.holds)+', '+num(end)+' m'})]}))
  return [el('figure',{},pic),chart(r.cases.map((c,i)=>({name:names[i],colour:[A,B][i],points:c.trace.map(x=>[x[1],x[3]])})),W.way_since,W.clamp_axis),
   [row('row_torque','torque',0),row('row_clamp','clamp_kn',0),[W.row_lost,...l.map(n=>n.lost?num(n.lost_m):'–')]]]
 }
 /** Lines over one common axis, with a cross-hair for mouse, touch and arrow keys. `null` in a line is a gap. */
 function chart(series,xname,yname,o={}){
  const w=wide(),h=o.h||230,L=44,R=12,Tp=22,Bt=34,all=series.flatMap(s=>s.points.filter(q=>q[1]!=null)),x0=Math.min(0,...all.map(q=>q[0])),x1=Math.max(...all.map(q=>q[0])),top=Math.max(...all.map(q=>q[1]))*1.06||1
  const nice=(span,n)=>{const r=span/n,e=10**Math.floor(Math.log10(r));return [1,2,5,10].map(k=>k*e).find(k=>k>=r)},X=x=>L+(x-x0)/(x1-x0||1)*(w-L-R),Y=y=>h-Bt-y/top*(h-Tp-Bt),dy=nice(top,4),dx=nice(x1-x0,w/100),grid=[]
  for(let y=0;y<=top;y+=dy)grid.push(svg('path',{class:'grid',d:`M${L} ${Y(y)}H${w-R}`}),svg('text',{x:L-7,y:Y(y)+4,'text-anchor':'end',class:'tick',text:num(y,dy<1?1:0)}))
  for(let x=Math.ceil(x0/dx)*dx;x<=x1;x+=dx)grid.push(svg('text',{x:X(x),y:h-Bt+17,'text-anchor':'middle',class:'tick',text:num(x,dx<1?1:0)}))
  const path=q=>{let d='',pen='M';for(const [x,y] of q){if(y==null){pen='M';continue}d+=pen+X(x).toFixed(1)+' '+Y(y).toFixed(1);pen='L'}return d}
  const marks=(o.marks||[]).map(x=>svg('path',{class:'mark',d:`M${X(x)} ${Y(0)}v-7M${X(x)} ${Tp}V${Y(0)}`})),cross=svg('path',{class:'cross'}),dots=series.map(s=>svg('circle',{r:4.5,fill:s.colour,stroke:'#0b1016','stroke-width':2,visibility:'hidden'})),tip=el('p',{class:'l-tip',hidden:true})
  const s=svg('svg',{viewBox:`0 0 ${w} ${h}`,role:'img',tabindex:0,'aria-label':yname+', '+xname+': '+series.map(q=>q.name).join(', ')},grid,svg('text',{x:0,y:12,class:'tick',text:yname}),svg('text',{x:w-R,y:h-3,'text-anchor':'end',class:'tick',text:xname}),marks,[...series].reverse().map(q=>svg('path',{d:path(q.points),fill:'none',stroke:q.colour,'stroke-width':2.2,'stroke-dasharray':q.dash?'6 5':null,'stroke-linejoin':'round'})),series.map(q=>{const [x,y]=q.points.at(-1);return y!=null&&x<x1-(x1-x0)/40?svg('circle',{cx:X(x),cy:Y(y),r:5,fill:q.colour,stroke:'#0b1016','stroke-width':2}):null}),cross,dots)
  let now=x0
  const show=x=>{now=clamp(x,x0,x1);cross.setAttribute('d',`M${X(now)} ${Tp}V${h-Bt}`);const text=series.map((q,i)=>{const l=q.points,j=l.reduce((m,v,k)=>Math.abs(v[0]-now)<Math.abs(l[m][0]-now)?k:m,0),v=l[j],on=v[1]!=null&&Math.abs(v[0]-now)<(x1-x0)/20;dots[i].setAttribute('visibility',on?'visible':'hidden');if(on){dots[i].setAttribute('cx',X(v[0]));dots[i].setAttribute('cy',Y(v[1]))}return on?[el('i',{style:`background:${q.colour}`}),q.name+' '+num(v[1])]:null}).filter(Boolean);tip.hidden=false;tip.replaceChildren(el('b',{text:num(now,x1-x0<20?1:0)}),...text.map(t=>el('span',{},t)))}
  const hide=()=>{cross.setAttribute('d','');dots.forEach(d=>d.setAttribute('visibility','hidden'));tip.hidden=true}
  s.onpointermove=e=>{const b=s.getBoundingClientRect();show(x0+((e.clientX-b.left)/b.width*w-L)/(w-L-R)*(x1-x0))};s.onpointerleave=hide;s.onblur=hide
  s.onkeydown=e=>{const d={ArrowRight:1,ArrowLeft:-1}[e.key];if(d){e.preventDefault();show(now+d*(x1-x0)/40)}}
  return el('figure',{class:'l-chart'},s,tip,o.legend===false?null:legend([...series.map(q=>[q.colour,q.name,q.dash&&'dash']),...o.mark&&marks.length?[['#fff',o.mark,'upright']]:[]]))
 }

 /* ---------- lessons ---------- */
 function lessons(id){
  if(!id)return Object.entries(book.lessons).map(([k,c])=>el('section',{class:'l-course'},el('h3',{text:c.name}),p(c.about),p(c.note,'l-note'),el('div',{class:'l-cards'},Object.entries(c.lessons).map(([i,l])=>el('button',{onclick:()=>go('lessons',[k,i,0])},el('b',{text:l.name}),el('span',{text:l.goal}))))))
  const [k,i,n]=id,l=book.lessons[k].lessons[i],s=l.steps[n],act=book.acts[i].acts[n],end=n===l.steps.length-1
  const out=[back('lessons'),p(l.name+' · '+say(W.step,{n:n+1,all:l.steps.length}),'l-soft'),el('progress',{max:l.steps.length,value:n+1,'aria-hidden':'true'}),el('h3',{text:s.title}),p(s.text,'l-lead')]
  if(s.do)out.push(el('section',{class:'l-do'},p(s.do),act==='star'?star(s):act==='circle'?circle(s):act?.startsWith('trial:')?el('button',{text:W.try,onclick:()=>go('trials',act.slice(6))}):act?.startsWith('garage')?el('button',{text:W.open_garage,onclick:()=>{box.close();garage(act.slice(7)||undefined)}}):null))
  if(act==='test')out.push(el('div',{class:'l-row'},el('button',{text:W.test_drive,onclick:()=>{box.close();testDrive()}}),el('button',{text:W.see_drive,onclick:()=>go('drive')})))
  out.push(el('div',{class:'l-row l-next'},n?el('button',{text:W.previous,onclick:()=>go('lessons',[k,i,n-1])}):null,el('button',{class:'go',text:end?W.finish:W.next,onclick:()=>go('lessons',end?undefined:[k,i,n+1])})),end?named(book.acts[i].sources):null)
  return el('article',{class:'l-lesson'},out)
 }
 function star(s){
  const done=[],told=p('','l-soft');told.setAttribute('role','status');const at=j=>[100+52*Math.sin(j*Math.PI*.4),100-52*Math.cos(j*Math.PI*.4)]
  const nuts=[0,1,2,3,4].map(j=>{const [x,y]=at(j),t=svg('text',{x,y:y+5,'text-anchor':'middle'}),g=svg('g',{role:'button',tabindex:0,'aria-label':W.nut+' '+(j+1),onclick:()=>press(j),onkeydown:e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();press(j)}}},svg('circle',{cx:x,cy:y,r:22,class:'hit'}),svg('path',{class:'nut',d:'M'+[0,1,2,3,4,5].map(q=>[x+15*Math.cos(q*Math.PI/3),y+15*Math.sin(q*Math.PI/3)].map(v=>v.toFixed(1)).join(' ')).join('L')+'Z'}),t);return {g,t}})
  function press(j){if(done.includes(j)||done.length===5)return;const last=done.at(-1);if(last!=null&&[1,4].includes((j-last+5)%5)&&done.length<4){told.textContent=s.wrong;return}done.push(j);nuts[j].g.classList.add('on');nuts[j].t.textContent=done.length;told.textContent=done.length===5?s.right:''}
  return el('figure',{class:'l-small'},svg('svg',{viewBox:'0 0 200 200'},svg('circle',{cx:100,cy:100,r:92,class:'rim'}),svg('circle',{cx:100,cy:100,r:20,class:'rim'}),nuts.map(n=>n.g)),told)
 }
 function circle(s){
  const [brake,bend]=W.drawings.circle,dot=svg('circle',{r:7,fill:'#fff'}),line=svg('path',{stroke:'#fff','stroke-width':2.5}),left=svg('path',{stroke:B,'stroke-width':6}),told=el('p',{role:'status'}),R=80
  const set=()=>{const x=+slide.value/100,y=Math.sqrt(1-x*x);dot.setAttribute('cx',100+R*x);dot.setAttribute('cy',100+R*y);line.setAttribute('d',`M100 100L${100+R*x} ${100+R*y}`);left.setAttribute('d',`M${100+R*x} 100V${100+R*y}`);told.textContent=`${W.bend} ${slide.value} %. ${W.brakes}: ${Math.round(100*y)} %.`+(+slide.value===80?' '+s.right:'')}
  const slide=el('input',{type:'range',min:0,max:100,step:5,value:30,'aria-label':W.bend,oninput:()=>set()});const f=el('figure',{class:'l-small'},svg('svg',{viewBox:'0 0 200 205','aria-hidden':'true'},svg('circle',{cx:100,cy:100,r:R,class:'rim'}),svg('path',{class:'grid',d:'M12 100H188M100 12V188'}),left,line,dot,svg('text',{x:106,y:196,text:brake}),svg('text',{x:150,y:94,text:bend})),el('label',{},W.bend,slide),told);set();return f
 }

 /* ---------- your own car ---------- */
 const own=()=>{const o=book.own;return el('article',{class:'l-lesson'},el('h3',{text:o.name}),p(o.about,'l-lead'),o.topics.map(t=>[el('h4',{text:t.title}),el('ul',{},t.items.map(x=>el('li',{text:x})))]),el('section',{class:'l-own'},el('h4',{text:W.race}),p(o.race)),named(book.from_.own))}

 /* ---------- the last drive ---------- */
 async function drive(example){
  const got=await ask({what:'drive',example}),{review:d}=got,others=el('div',{class:'l-row'},Object.entries(W.examples).filter(([k])=>k!==example).map(([k,t])=>el('button',{text:t,onclick:()=>go('drive',k)})))
  if(!d)return el('article',{class:'l-lesson'},p(W.no_drive,'l-lead'),p(W.examples_about),others)
  const see=lookback({el,svg,p,W,num,say,wide,chart,ask,go,leave:r=>{box.close();dispatchEvent(new CustomEvent('moment',{detail:{...r,back:()=>open('drive')}}))}}),more={...got,example,replay:!!window.race?.state?.car}
  const cause=c=>el('div',{class:'l-cause'},el('p',{},el('b',{text:c.what})),p(c.why),el('p',{class:'l-road'},el('b',{text:W.road+': '}),c.road))
  return el('article',{class:'l-lesson'},example?back('drive'):null,el('h3',{text:example?W.examples[example]:W.see_drive}),example?p(W.examples_about,'l-soft'):null,p(say(W.drive_about,{...d,time:say(W.time[+(d.minutes>=2)],{n:d.minutes<2?Math.round(d.minutes*60):num(d.minutes,1)})}),'l-lead'),p(W.track,'l-note'),
   el('h3',{text:W.happened}),d.moments.length?see.moments(d.moments,more):p(W.calm),d.more?p(say(W.more,d),'l-soft'):null,
   el('h3',{text:W.all_drive}),chart([{name:W.you,colour:A,points:d.line}],W.way_since,W.speed_axis,{h:180,marks:d.marks,mark:W.marks}),
   d.good.length?[el('h3',{text:W.good}),el('ul',{},d.good.map(g=>el('li',{},el('b',{text:g.title+'. '}),g.what)))]:null,
   d.habits.length?[el('h3',{text:W.habits}),d.habits.map(h=>el('section',{class:'l-moment'},el('h4',{text:h.title}),cause(h)))]:null,p(W.estimate,'l-soft'),example?null:[see.beside(more),see.trend(more)],example?null:[el('h4',{text:W.examples_title}),p(W.examples_about,'l-soft')],others,named(book.from_.drive))
 }

 /* ---------- drawings ---------- */
 function drawing(k){
  if(!k||!W.drawings[k])return null
  const t=W.drawings[k],T=(x,y,i,a='start')=>svg('text',{x,y,'text-anchor':a,text:t[i]}),line=(d,c='ln')=>svg('path',{d,class:c}),arrow=(x,y,x2,y2,c='ar')=>{const q=Math.atan2(y2-y,x2-x),h=9,e=s=>`${(x2-h*Math.cos(q+s)).toFixed(1)} ${(y2-h*Math.sin(q+s)).toFixed(1)}`;return line(`M${x} ${y}L${x2} ${y2}M${e(.5)}L${x2} ${y2}L${e(-.5)}`,c)}
  const shapes={
   patch:()=>['0 0 420 170',svg('circle',{cx:110,cy:78,r:66,class:'rim'}),svg('circle',{cx:110,cy:78,r:42,class:'ln'}),line('M10 145H410'),svg('rect',{x:84,y:141,width:52,height:7,fill:B}),arrow(110,30,110,100),T(102,82,0,'end'),T(110,166,1,'middle'),svg('ellipse',{cx:310,cy:84,rx:62,ry:50,class:'rim'}),arrow(310,84,310,34),arrow(310,84,372,84),T(312,166,2,'middle')],
   star:()=>['0 0 420 170',svg('circle',{cx:210,cy:85,r:78,class:'rim'}),line('M'+[0,2,4,1,3].map(j=>[210+48*Math.sin(j*Math.PI*.4),85-48*Math.cos(j*Math.PI*.4)].map(v=>v.toFixed(1)).join(' ')).join('L'),'dash'),[0,2,4,1,3].map((j,i)=>{const x=210+48*Math.sin(j*Math.PI*.4),y=85-48*Math.cos(j*Math.PI*.4);return [svg('circle',{cx:x,cy:y,r:14,class:'nut'}),svg('text',{x,y:y+5,'text-anchor':'middle',text:i+1})]}),T(300,40,0)],
   brake:()=>['0 -8 420 174',line('M30 30L62 100','thick'),arrow(5,96,48,96),T(5,122,0),svg('rect',{x:78,y:66,width:64,height:26,class:'rim'}),line('M52 79H100','thick'),T(78,56,1),line('M142 79H238V79H290','pipe'),T(40,142,2),svg('rect',{x:330,y:14,width:12,height:130,class:'rim'}),svg('rect',{x:312,y:40,width:14,height:42,fill:B}),svg('rect',{x:346,y:40,width:14,height:42,fill:B}),line('M290 79V28H384V94H362M290 79V94H310'),T(410,158,3,'end'),T(352,10,4)],
   suspension:()=>['0 0 420 190',svg('rect',{x:38,y:42,width:44,height:122,rx:9,class:'rim'}),line('M10 164H410'),svg('rect',{x:270,y:36,width:130,height:98,rx:8,class:'rim'}),line('M86 72L270 80','thick'),line('M86 136L270 124','thick'),line('M170 130L232 84','pipe'),line('M180 122l14 4-6-16 16 6-6-16 16 6-6-16 14 4','ln'),svg('path',{d:'M232 84L262 40H270',class:'pipe'}),T(120,60,0),T(120,158,1),T(150,30,2),T(335,90,3,'middle'),T(60,186,4,'middle')],
   stroke:()=>['0 0 420 180',[0,1,2,3].map(i=>{const x=20+i*102,y=[92,46,72,60][i];return [line(`M${x} 26V132M${x+72} 26V132M${x} 26H${x+72}`),svg('rect',{x:x+3,y,width:66,height:24,fill:i===2?B:'#aab4bd'}),line(`M${x+36} ${y+24}L${x+[52,38,54,20][i]} 146`,'thick'),line(`M${x+12} ${i===0?36:26}h16`,'thick'),line(`M${x+44} ${i===3?36:26}h16`,'thick'),i===0||i===2?arrow(x+80,60,x+80,96):arrow(x+80,96,x+80,60),T(x+36,172,i,'middle')]})],
   gears:()=>['0 0 420 180',[[130,85,30,10],[232,85,68,22]].map(([x,y,r,n],i)=>svg('circle',{cx:x,cy:y,r,class:'gear','stroke-dasharray':`${(Math.PI*r/n).toFixed(2)}`,stroke:[A,B][i]})),[[130,85,30],[232,85,68]].map(([x,y,r])=>[svg('circle',{cx:x,cy:y,r:r-5,class:'rim'}),svg('circle',{cx:x,cy:y,r:5,class:'nut'})]),T(6,16,0),T(232,176,1,'middle')],
   wing:()=>['0 0 420 170',line('M20 40C120 40 150 66 210 72S330 70 400 30M20 128C120 128 160 122 220 118S330 92 400 58','dash'),svg('path',{d:'M130 88C180 104 250 100 300 66C260 82 200 86 130 88Z',fill:'#aab4bd'}),arrow(214,96,214,150),arrow(300,80,368,80),T(20,30,0),T(224,146,1),T(330,102,2)]}
  const [view,...kids]=shapes[k]();return el('figure',{class:'l-drawing'},svg('svg',{viewBox:view,role:'img','aria-label':t.join(', ')},kids))
 }
}
