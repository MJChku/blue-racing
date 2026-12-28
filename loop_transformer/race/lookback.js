// The look back at a drive: the seconds round a moment from above and over time, the chain of what led to it, the same seconds again with one
// thing changed, another drive beside it, and what repeats. It draws only what the server recorded or computed (moment.py, again.py, compare.py).
// One colour, one meaning: blue is this drive, orange the run or drive it is held against, amber a tyre that slides, dashed grey the limit.
const YOU='#3987e5',OTHER='#d95926',SLIDE='#ffb31f',LIMIT='#98a4ae',GAS='#dfe5ea',BRAKE='#9085e9'
export function lookback({el,svg,p,W,num,say,wide,chart,ask,go,drawer,leave}){
 const L=W.look,nice=(span,n)=>{const r=span/n,e=10**Math.floor(Math.log10(r));return [1,2,5,10].map(k=>k*e).find(k=>k>=r)}
 const key=l=>el('p',{class:'l-legend'},l.map(([c,t,dash])=>el('span',{},el('i',{class:dash||null,style:`--c:${c}`}),t)))
 const nearest=(l,t)=>{let k=0;while(k<l.length-1&&Math.abs(l[k+1]-t)<=Math.abs(l[k]-t))k++;return k}
 const path=(l,X,Y)=>{let d='',pen='M';for(const q of l){if(!q||q[1]==null){pen='M';continue}d+=pen+X(q[0]).toFixed(1)+' '+Y(q[1]).toFixed(1);pen='L'}return d}

 /** The road from above. It keeps the car in view as the time moves on, or shows the whole stretch. */
 function above(road,lines,o={}){
  const w=wide(),h=w<500?230:300,all=lines.flatMap(l=>l.xz),a=all[0],b=lines[0].xz.at(-1),turn=-Math.atan2(b[1]-a[1],b[0]-a[0]),c=Math.cos(turn),n=Math.sin(turn),R=([x,z])=>[x*c-z*n,x*n+z*c]
  const pts=all.map(R),lo=[0,1].map(i=>Math.min(...pts.map(q=>q[i]))-9),hi=[0,1].map(i=>Math.max(...pts.map(q=>q[i]))+9),full=Math.min(w/(hi[0]-lo[0]),h/(hi[1]-lo[1])),near=Math.max(full,w/(w<500?75:120))
  const poly=l=>l.map(q=>R(q).map(v=>v.toFixed(2)).join(' ')).join('L'),line=(l,k,cls)=>svg('path',{d:'M'+poly(l),class:cls,'stroke-width':k})
  const cars=svg('g'),grey=line([...road.left,...road.right.slice().reverse()],0,'l-tar'),own=lines.map(l=>svg('path',{d:'M'+poly(l.xz),fill:'none',stroke:l.colour,'stroke-width':.45,'stroke-linejoin':'round',opacity:.9}))
  const marks=(o.marks||[]).flatMap((m,j)=>m.map((q,i)=>{const was=o.marks[j-1]?.[i];if(!q||!was)return null;const [x,y]=R(q),[u,v]=R(was);return Math.hypot(x-u,y-v)<8?svg('path',{d:`M${u.toFixed(2)} ${v.toFixed(2)}L${x.toFixed(2)} ${y.toFixed(2)}`,stroke:SLIDE,'stroke-width':.3}):null}))
  const world=svg('g',{},grey,line(road.left,.2,'l-edge'),line(road.right,.2,'l-edge'),...road.rails.map(r=>line(r,.18,'l-rail')),marks,own,cars)
  const back=svg('rect',{width:w,height:h,fill:'#141b22'}),bar=svg('g',{transform:`translate(12 ${h-14})`}),pic=svg('svg',{viewBox:`0 0 ${w} ${h}`,class:'l-above',role:'img','aria-label':o.label},back,world,bar)
  let whole=!!o.whole,last=null
  const show=list=>{last=list
   const k=whole?full:near,m=whole||!list.length?[(lo[0]+hi[0])/2,(lo[1]+hi[1])/2]:R(list[0].at);for(const o of own)o.setAttribute('stroke-width',Math.max(.45,2/k).toFixed(2));world.setAttribute('transform',`translate(${(w/2-m[0]*k).toFixed(1)} ${(h/2-m[1]*k).toFixed(1)}) scale(${k.toFixed(3)})`)
   const ten=k*20>w/4?10:k*20<30?50:20;bar.replaceChildren(svg('path',{d:`M0 -4V0H${ten*k}V-4`,stroke:'#fff',fill:'none'}),svg('text',{x:ten*k+7,y:3,text:ten+' m'}))
   cars.replaceChildren(...list.map(q=>{const [x,y]=R(q.at),f=R([Math.sin(q.at[2]),Math.cos(q.at[2])]),t=Math.atan2(f[1],f[0])*180/Math.PI,s=Math.max(1,3.2/k);return svg('g',{transform:`translate(${x.toFixed(2)} ${y.toFixed(2)}) rotate(${t.toFixed(1)}) scale(${s.toFixed(2)})`},svg('rect',{x:-2.25,y:-1,width:4.5,height:2,rx:.6,fill:q.colour,stroke:'#0b1016','stroke-width':.2}),svg('rect',{x:.1,y:-.75,width:1,height:1.5,rx:.25,fill:'#0b1016bb'}))}))}
  return {pic,show,set whole(x){whole=x;if(last)show(last)},get whole(){return whole}}
 }

 /** Speed, pedals, steering and the four tyres over one time axis with one cursor. */
 function tracks(m,other,move){
  const w=wide(),small=w<500,LEFT=small?34:44,R=8,q=m.look,x0=q.t[0],x1=q.t.at(-1),X=t=>LEFT+(t-x0)/(x1-x0)*(w-LEFT-R),parts=[];let y=0
  const panel=(title,h,lo,hi,ticks)=>{const top=y+20,Y=v=>top+h-(v-lo)/(hi-lo)*h;parts.push(svg('text',{x:0,y:y+12,class:'l-name',text:title}),ticks.map(v=>[svg('path',{class:'grid',d:`M${LEFT} ${Y(v)}H${w-R}`}),svg('text',{x:LEFT-6,y:Y(v)+4,'text-anchor':'end',class:'tick',text:num(v)})]));y=top+h+10;return Y}
  const series=k=>q.t.map((t,i)=>[t,q[k][i]]),top=Math.max(...q.v,...(other?.rows.map(r=>r[3])||[0])),dy=nice(top,small?3:4),up=Math.ceil(top/dy)*dy
  const S=panel(L.speed,small?96:120,0,up,Array.from({length:Math.round(up/dy)+1},(_,i)=>i*dy))
  parts.push(svg('path',{d:path(series('limit').map(([t,v])=>[t,v==null||v>up?null:v]),X,S),stroke:LIMIT,class:'l-line','stroke-dasharray':'5 5'}))
  if(other)parts.push(svg('path',{d:path(other.rows.filter(r=>r[0]>=x0&&r[0]<=x1).map(r=>[r[0],r[3]]),X,S),stroke:OTHER,class:'l-line'}))
  parts.push(svg('path',{d:path(series('v'),X,S),stroke:YOU,class:'l-line'}))
  const P=panel(L.pedals,small?48:56,0,100,[0,100]);parts.push(svg('path',{d:`M${X(x0)} ${P(0)}`+path(series('brake'),X,P).replace('M','L')+`L${X(x1)} ${P(0)}Z`,fill:BRAKE,opacity:.75}),svg('path',{d:path(series('gas'),X,P),stroke:GAS,class:'l-line'}))
  const most=Math.max(30,...q.wheel.map(Math.abs)),half=Math.ceil(most/30)*30,T=panel(L.steering,small?48:56,-half,half,[-half,0,half]);parts.push(svg('path',{d:path(q.t.map((t,i)=>[t,-q.wheel[i]]),X,T),stroke:YOU,class:'l-line'}))
  // The left hand is up, as when you look along the road.
  parts.push(svg('text',{x:0,y:y+12,class:'l-name',text:L.grip}));y+=20
  const cell=(x1-x0)/(q.t.length-1),wpx=X(x0+cell)-X(x0)
  for(let i=0;i<4;i++){parts.push(svg('text',{x:LEFT-6,y:y+11,'text-anchor':'end',class:'tick',text:L.wheels[i]}),q.t.map((t,j)=>{const g=q.grip[j][i];return svg('rect',{x:(X(t)-wpx/2).toFixed(1),y,width:(wpx+.4).toFixed(1),height:14,fill:g>100?SLIDE:YOU,opacity:g>100?1:Math.max(.04,(g/100)**1.6).toFixed(2)})}));y+=17}
  const dx=small?2:1;for(let t=Math.ceil(x0/dx)*dx;t<=x1;t+=dx)parts.push(svg('text',{x:X(t),y:y+14,'text-anchor':'middle',class:'tick',text:t?num(t):L.zero}))
  y+=20;parts.push(svg('text',{x:w-R,y:y+11,'text-anchor':'end',class:'tick',text:L.time}));y+=16
  const zero=svg('path',{class:'mark',d:`M${X(0)} 20V${y-34}`}),cross=svg('path',{class:'cross'}),dot=svg('circle',{r:4.5,fill:YOU,stroke:'#0b1016','stroke-width':2})
  const pic=svg('svg',{viewBox:`0 0 ${w} ${y}`,role:'img','aria-label':L.chart},parts,zero,cross,dot),at=e=>{const b=pic.getBoundingClientRect();move(x0+((e.clientX-b.left)/b.width*w-LEFT)/(w-LEFT-R)*(x1-x0))}
  pic.onpointerdown=at;pic.onpointermove=e=>{if(e.pointerType==='mouse'||e.buttons)at(e)}
  return {pic,show(t){const k=nearest(q.t,t);cross.setAttribute('d',`M${X(t)} 20V${y-34}`);dot.setAttribute('cx',X(q.t[k]));dot.setAttribute('cy',S(q.v[k]))}}
 }

 const reasons=m=>m.causes.map(c=>el('div',{class:'l-cause'},el('p',{},el('b',{text:c.name}),'. '+c.what),p(c.why),el('p',{class:'l-road'},el('b',{text:W.road+': '}),c.road)))
 /** One moment with everything that belongs to it. */
 function moment(m,k,d){
  const q=m.look;let t=0,other=null,play=0,then=0
  const said=el('p',{class:'l-now'}),slide=el('input',{type:'range',min:q.t[0],max:q.t.at(-1),step:.1,value:0,'aria-label':L.time,oninput:e=>{stop();move(+e.target.value)}}),stage=el('div',{class:'l-stage'}),lines=el('div'),legend=el('div')
  let map,trackView
  const between=(l,t,get)=>{const k=nearest(l.map(x=>x[0]),t);return l[k]&&Math.abs(l[k][0]-t)<.3?get(l[k],k):null}
  const side=(rows,xz,t)=>between(rows,t,(r,k)=>{const a=xz[Math.max(0,k-1)],b=xz[Math.min(xz.length-1,k+1)];return [...xz[k],Math.atan2(b[0]-a[0],b[1]-a[1])]})
  const move=x=>{t=Math.min(q.t.at(-1),Math.max(q.t[0],x));slide.value=t;const j=nearest(q.t,t),near=q.others.map(o=>({at:between(o.at,t,r=>r.slice(1)),colour:'#c9d2da'})).filter(o=>o.at),run=other&&side(other.rows,other.xz[0],t)
   map.show([{at:q.at[j],colour:YOU},...run?[{at:run,colour:OTHER}]:[],...near]);trackView.show(q.t[j])
   const turn=q.wheel[j];said.textContent=say(L.now,{t:(q.t[j]>=.05?'+':'')+num(Math.abs(q.t[j])<.05?0:q.t[j],1),v:num(q.v[j]),gas:q.gas[j],brake:q.brake[j],turn:Math.abs(turn)<2?L.ahead:Math.abs(turn)+'° '+(turn>0?L.right:L.left)})+(other?' '+say(L.now_other,{v:num(between(other.rows,t,r=>r[3])??0)}):'')}
  const stop=()=>{play=0;go_.textContent=L.play},tick=now=>{if(!play||!said.isConnected)return;const dt=Math.min(.1,(now-then)/1000);then=now;if(t+dt/2>=q.t.at(-1)){stop();return}move(t+dt/2);slide.value=t;requestAnimationFrame(tick)}     // half the real pace
  const go_=el('button',{text:L.play,onclick:()=>{if(play){stop();return}if(t>=q.t.at(-1)-.2)t=q.t[0];play=1;go_.textContent=L.pause;then=performance.now();requestAnimationFrame(tick)}})
  const size=el('button',{text:L.whole,'aria-pressed':'false',onclick:()=>{map.whole=!map.whole;size.setAttribute('aria-pressed',String(map.whole))}})
  const film=m.can?.length&&!d.example&&d.replay?el('button',{text:L.film,onclick:async e=>{const b=e.target;b.disabled=true;try{const {replay}=await ask({what:'replay',moment:k});leave(replay)}catch(x){note.textContent=x.message}finally{b.disabled=false}}}):null,note=p('','l-soft');note.setAttribute('role','status')
  function paint(){
   const l=[{xz:q.at,colour:YOU}];if(other)l.unshift({xz:other.xz[0],colour:OTHER});l.sort((a,b)=>(a.colour===YOU?0:1)-(b.colour===YOU?0:1))
   const was=map?.whole;map=above(m.road,l,{marks:q.marks,label:L.from_above+'. '+m.what,whole:was});trackView=tracks(m,other,x=>{stop();move(x)})
   stage.replaceChildren(map.pic);lines.replaceChildren(trackView.pic)
   legend.replaceChildren(key([[YOU,L.mine],...(other?[[OTHER,other.name]]:[]),...(q.others.length?[['#c9d2da',L.others]]:[]),[LIMIT,W.limit,'dash'],[GAS,L.gas,'line'],[BRAKE,L.brake],[SLIDE,L.slides]]),p(L.shade,'l-soft'));move(t)}
  paint()
  // What if
  const answers=el('div'),pick=el('div',{class:'l-row l-if',role:'group','aria-label':L.what_if},(m.can||[]).map(c=>el('button',{text:d.asked.names[c],'aria-pressed':'false',onclick:async e=>{
   const b=e.currentTarget;if(b.getAttribute('aria-pressed')==='true'){b.setAttribute('aria-pressed','false');other=null;answers.replaceChildren();paint();return}
   for(const x of pick.children)x.setAttribute('aria-pressed','false');b.disabled=true;answers.replaceChildren(p(W.running+' …','l-soft'))
   try{const r=m.again?.[c]||(await ask({what:'again',moment:k,change:c})).again;(m.again??={})[c]=r;other=r;b.setAttribute('aria-pressed','true');answers.replaceChildren(el('div',{class:'l-answer',role:'status'},p(r.about,'l-soft'),p(r.says),r.means?el('p',{},el('b',{text:r.means})):null));paint();if(!play)move(0)}catch(x){answers.replaceChildren(p(x.message,'l-soft'))}finally{b.disabled=false}}})))
  const chain=el('ol',{class:'l-chain'},m.chain.map(s=>el('li',{},el('h5',{text:s.title}),s.links.map(l=>el('p',{},l.text,' ',el('small',{text:l.by}))))))
  const g=m.gauges,wheelTable=el('table',{},el('thead',{},el('tr',{},el('td'),L.wheels_long.map(x=>el('th',{scope:'col',text:x})))),el('tbody',{},[['tyres',0],['inside',0],['pressure',2],['rubber',0],['discs',0]].map(([n,f])=>el('tr',{},el('th',{scope:'row',text:L.gauges[n]}),g[n].map(v=>el('td',{text:num(v,f)}))))))
  const car=[m.car.length?el('ul',{class:'l-carpart'},m.car.map(c=>el('li',{},el('b',{text:c.title+'. '}),c.what,c.check?el('span',{class:'l-check2',text:L.check+': '+c.check}):null,el('button',{text:L.explain,onclick:()=>go('parts',c.part)})))):p(m.no_car),el('details',{class:'l-sources'},el('summary',{text:L.measured}),wheelTable)]
  return el('section',{class:'l-moment'},el('h3',{text:m.title}),p(m.what,'l-lead'),
   el('figure',{class:'l-scene'},stage,el('div',{class:'l-play'},go_,slide,size,film),said,note,lines,legend),
   el('h4',{text:L.chain}),chain,p(m.sure,'l-sure'),el('h4',{text:L.why}),reasons(m),
   el('h4',{text:L.what_if}),(m.can||[]).length?[pick,answers,el('details',{class:'l-sources'},el('summary',{text:L.limits}),p(d.asked.limits))]:p(d.asked.gone,'l-soft'),
   el('h4',{text:L.car}),car)
 }

 /** Two drives at one place. */
 function beside(d){
  const out=el('div',{'aria-live':'polite'}),state={with:null,place:null}
  async function load(){
   out.replaceChildren(p('…','l-soft'))
   try{
    const {beside:b}=await ask({what:'beside',with:state.with,place:state.place}),name=b.who||L.other_drive,low=b.a.reduce((m,r)=>r[1]!=null&&r[1]<m[1]?r:m,[b.a[0][0],1e9])[0],series=(rows,k)=>rows.map(r=>[r[0]-low,r[k]])
    const map=above(b.road,[{xz:b.xa,colour:YOU},{xz:b.xb,colour:OTHER}],{label:L.from_above}),spot=(xz,i,colour)=>{const a=xz[Math.max(0,i-1)],c=xz[Math.min(xz.length-1,i+1)];return {at:[...xz[Math.min(i,xz.length-1)],Math.atan2(c[0]-a[0],c[1]-a[1])],colour}},size=el('button',{text:L.whole,'aria-pressed':'false',onclick:()=>{map.whole=!map.whole;size.setAttribute('aria-pressed',String(map.whole))}})
    map.show([spot(b.xa,b.slowest[0],YOU),spot(b.xb,b.slowest[1],OTHER)])
    const choose=el('select',{'aria-label':L.place,onchange:e=>{state.place=e.target.value;load()}},b.spots.map(s=>el('option',{value:s.place,selected:s.place===b.place,text:s.place+' ('+(s.seconds>0?'+':'−')+num(Math.abs(s.seconds),1)+' s)'})))
    const bar=(rows,k)=>chart([{name:L.mine,colour:YOU,points:series(b.a,k)},{name,colour:OTHER,points:series(b.b,k)}],L.from_slowest,k===1?W.speed_axis:L.brake+', %',{h:k===1?200:120,legend:false})
    out.replaceChildren(el('label',{class:'l-place'},L.place,choose),el('ul',{},b.facts.map(f=>el('li',{text:f}))),el('figure',{},map.pic),el('div',{class:'l-play'},size,p(L.slowest,'l-soft')),key([[YOU,L.mine],[OTHER,name]]),bar(b.a,1),bar(b.a,3),p(L.no_ranking,'l-soft'))
   }catch(x){out.replaceChildren(p(x.message))}
  }
  const when=t=>new Date(t*1000).toLocaleString(undefined,{dateStyle:'medium',timeStyle:'medium'}),own=(d.earlier||[]).map(e=>el('button',{class:'l-earlier',onclick:q=>{for(const x of q.currentTarget.parentElement.children)x.setAttribute('aria-pressed',String(x===q.currentTarget));state.with=e.id;state.place=null;load()}},el('b',{text:when(e.when)}),el('span',{text:[num(e.km,1)+' km',e.weather,say(L.top,{v:num(e.fastest)}),L.ends[e.end],e.moments?say(L.went_wrong[+(e.moments>1)],{n:e.moments}):L.nothing_wrong].filter(Boolean).join(' · ')}))),race=el('div')
  const people=o=>{race.replaceChildren(...!o?[]:[el('label',{class:'l-check'},el('input',{type:'checkbox',checked:o.mine,onchange:async e=>people((await ask({what:'agree',yes:e.target.checked})).others)}),L.agree),p(L.agree_about,'l-soft'),el('div',{class:'l-row'},o.others.map(x=>el('button',{text:x.who+(x.yes?'':' · '+L.not_yet),disabled:!(x.yes&&o.mine),onclick:()=>{state.with=x.k;state.place=null;load()}})))])};people(d.others)
  return own.length||d.others?[el('h3',{text:L.beside}),p(L.beside_about,'l-soft'),own.length?el('div',{class:'l-row'},own):null,race,out]:null
 }
 function trend(d){
  const t=d.trend;if(!t)return null
  return [el('h3',{text:L.trend}),t.n<2?p(L.trend_few):[t.repeats.length||t.changes.length?el('ul',{},[...t.repeats,...t.changes].map(x=>el('li',{text:x}))):p(L.trend_none),t.n<4?p(L.trend_soon,'l-soft'):null,
   el('details',{class:'l-sources'},el('summary',{text:W.table}),el('table',{},el('thead',{},el('tr',{},L.trend_table.map(x=>el('th',{scope:'col',text:x})))),el('tbody',{},t.drives.map(q=>el('tr',{},el('th',{scope:'row',text:new Date(q.when*1000).toLocaleDateString()+' '+q.weather}),[[q.km,1],[q.moments,1],[q.close,0],[q.blind,0],[q.clean,0]].map(([v,f])=>el('td',{text:v==null?'–':num(v,f)}))))))),p(L.trend_about,'l-soft')]]
 }
 /** All moments, one at a time. */
 function moments(l,d){
  const with_=l.filter(m=>m.look),plain=l.filter(m=>!m.look).map(m=>el('section',{class:'l-moment'},el('h3',{text:m.title}),p(m.what,'l-lead'),reasons(m)));if(!with_.length)return plain    // a drive from before the look back was drawn
  const spot=el('div'),show=m=>{spot.replaceChildren(moment(m,l.indexOf(m),d));for(const b of bar.children)b.setAttribute('aria-current',String(b.moment===m))}
  const bar=el('div',{class:'l-row',role:'group','aria-label':W.happened},with_.map((m,i)=>{const b=el('button',{},el('b',{text:(i+1)+' '}),m.title);b.moment=m;b.onclick=()=>show(m);return b}));show(with_[d.first??0]||with_[0]);return [with_.length>1?bar:null,spot,plain]
 }
 return {moments,beside,trend}
}
