// The picture test: open the page with ?gauge at the end of the address and wait a minute. Six cars drive by themselves through four places on the circuit, the
// page measures how long pictures take, and shows the answer in plain words on one page, made to be photographed. No race is needed and nothing is sent anywhere.
//
// Interface: createGauge(view) after the view is ready. measure and report work on plain numbers, so that loop_benchmark/forest.mjs can check them.
const at=(a,q)=>a.length?[...a].sort((x,y)=>x-y)[Math.min(a.length-1,Math.floor(a.length*q))]:0
export const SCENES=[
 {name:'Behind the car, in the forest',mode:'Chase',s:1000},{name:'From beside the track',mode:'Trackside',s:1500},
 {name:'From the passenger seat',mode:'Passenger',s:2300},{name:'Rain, behind the car',mode:'Chase',s:1100,rain:1}]
const SECONDS=8,WARM=2.5,FIELD=6,SPEED=46
// frames: milliseconds between pictures. Smooth: 57 pictures a second or more, and of a hundred at most one takes longer than two at 60 a second.
export function measure(frames){
 const mid=at(frames,.5),slow=at(frames,.99),mean=frames.reduce((a,b)=>a+b,0)/Math.max(1,frames.length)
 return {fps:mean?1000/mean:0,mid,slow,smooth:frames.length>30&&1000/mean>=57&&slow<=34,fair:frames.length>30&&1000/mean>=40}
}
// runs: [{quality, scenes: [{name, fps, slow, smooth}], all: measure(...), chip: {pass: ms}, info}] in the order they were measured. Returns the words of the page.
export function report(runs,machine){
 const good=runs.find(r=>r.all.smooth),first=runs[0],last=runs.at(-1)
 const head=good===first?`${first.quality} runs smoothly on this computer.`:good?`${first.quality} is too slow here. ${good.quality} runs smoothly.`:last.all.fair?`Playable, but not smooth, even on ${last.quality}.`:`Too slow on this computer, even on ${last.quality}.`
 const todo=good===first?'Nothing to change.':good?`Choose ${good.quality} under View in the game.`:'Choose Low under View in the game, or make the window smaller.'
 return {head,todo,smooth:!!good,
  rows:runs.flatMap(r=>[{strong:true,name:r.quality+', all four places',fps:r.all.fps,slow:r.all.slow,smooth:r.all.smooth},...r.scenes]),
  chip:runs.filter(r=>Object.keys(r.chip).length).map(r=>{const sum=Object.values(r.chip).reduce((a,b)=>a+b,0);return `${r.quality}: the graphics chip works ${sum.toFixed(1)} ms on a picture, of the 16.7 ms there are at 60 a second. `+Object.entries(r.chip).sort((a,b)=>b[1]-a[1]).map(([k,t])=>`${k} ${t.toFixed(1)} ms`).join(', ')+'.'}),
  facts:runs.map(r=>`${r.quality}: ${r.info.width} x ${r.info.height} points, ${(r.info.triangles/1e6).toFixed(1)} million triangles, ${r.info.calls} draw calls, ${r.info.passes} passes, ${r.info.filmMB} MB for them`+(r.info.scale<1?`, drawn at ${Math.round(r.info.scale*100)} % to keep up`:'')+'.'),
  machine:`${machine.chip}. ${machine.browser}. Window ${machine.width} x ${machine.height}, ${machine.density} screen points for each.`}
}
const browser=()=>{const u=navigator.userAgent,m=/(Edg|Firefox|Chrome)\/([\d.]+)/.exec(u)||/Version\/([\d.]+).*Safari/.exec(u);return m?m[2]?`${{Edg:'Edge'}[m[1]]||m[1]} ${m[2].split('.')[0]}`:`Safari ${m[1]}`:'Unknown browser'}
const chip=gl=>{const x=gl.getExtension('WEBGL_debug_renderer_info'),t=String(gl.getParameter(x?x.UNMASKED_RENDERER_WEBGL:gl.RENDERER)||'');return (/Apple M[^,)]*|Apple GPU|ANGLE \([^,]*,\s*([^,(]+)/.exec(t)||[t])[0].replace(/^ANGLE \([^,]*,\s*/,'').trim()||'Graphics chip not named'}

export function createGauge(view,{ask=['High','Medium']}={}){
 const el=(tag,o={},...kids)=>{const e=document.createElement(tag);Object.assign(e,o);e.append(...kids);return e}
 const style=el('style',{textContent:`#gauge{position:fixed;inset:0;z-index:99;display:grid;place-items:center;font:16px/1.5 system-ui,sans-serif;color:#15181b;overflow:auto}
#gauge.running{place-items:end center;pointer-events:none}#gauge>div{background:#fff;border-radius:12px;padding:28px 34px;margin:16px;max-width:820px;box-shadow:0 8px 40px #0008}#gauge.running>div{padding:12px 20px}
#gauge.done{background:#0b0d10}#gauge h1{font-size:28px;line-height:1.25;margin:0 0 6px}#gauge p{margin:6px 0}#gauge table{border-collapse:collapse;width:100%;margin:14px 0}#gauge td,#gauge th{text-align:left;padding:5px 14px 5px 0;border-bottom:1px solid #dcdfe2;font-weight:400}
#gauge th{color:#5b636b}#gauge tr.strong td{font-weight:650}#gauge td.num{font-variant-numeric:tabular-nums}#gauge .yes{color:#0a6b32}#gauge .no{color:#a33400}#gauge .small{font-size:13px;color:#3c434a}#gauge button{font:inherit;margin-top:10px;padding:8px 16px;border:1px solid #9aa2a9;border-radius:8px;background:#fff;color:#15181b;cursor:pointer}#gauge .ask{font-weight:650}
.gauging>body>*:not(#view):not(#gauge){visibility:hidden!important}`})
 const card=el('div'),box=el('div',{id:'gauge'},card);document.head.append(style);document.body.append(box)
 const own={frame:view.frame,pace:view.pace,camera:view.camera,quality:view.info().quality};let run=null,stopped=false,hidden=false
 document.addEventListener('visibilitychange',()=>{if(document.hidden)hidden=true})
 // Six cars that follow the line, without a race behind them.
 const colours=['#d8a21c','#1f5fe0','#c11f1a','#e9ebee','#2f8f4e','#17191c'],field=(s,v)=>colours.map((color,i)=>{
  const L=view.track.length,at=((s+(i<3?(3-i)*17:-(i-2)*15))%L+L)%L,k=Math.floor(at/L*view.track.n)%view.track.n,bend=view.track.bend[k]||0
  return {id:'gauge'+i,s:at,y:(view.track.line?.[k]||0)*.6+(i%2?.9:-.9),v,yaw:0,steering:Math.max(-.3,Math.min(.3,bend*3)),roll:0,pitch:0,brake:i%3?0:.3,gas:.6,gear:4,rpm:7200,limiter:9000,color,body:[0,0,0,0],spin:[v/.343,v/.343,v/.343,v/.343]}})
 const begin=()=>{
  document.documentElement.classList.add('gauging');box.className='running';card.replaceChildren(el('p',{className:'ask',id:'gaugeSay'}));view.frame=()=>{};view.pace=()=>{};hidden=false
  run={q:0,scene:-1,clock:0,runs:[],frames:[],last:0,s:0};next()
 }
 const next=()=>{
  const r=run;r.scene++
  if(r.scene===SCENES.length||!r.runs.length){
   if(r.runs.length){close();if(r.runs.at(-1).all.smooth||++r.q===ask.length){finish();return}}
   r.scene=0;r.all=[];view.setQuality(ask[r.q]);if(view.film){view.film.timing=true;view.film.times={}}r.runs.push({quality:ask[r.q],scenes:[],chip:{},info:null,all:null})
  }
  const c=SCENES[r.scene];view.restart();view.setLight('Noon');view.setWeather(c.rain?{rain:.8,water:1.2}:null);view.camera=c.mode;r.s=c.s;r.clock=0;r.frames=[]
  document.getElementById('gaugeSay').textContent=`Measuring ${ask[r.q]}, place ${r.scene+1} of ${SCENES.length}: ${c.name}. Please leave the window as it is.`
 }
 const close=()=>{const r=run.runs.at(-1);r.all=measure(run.all);r.chip={...(view.film?.times||{})}}
 const tick=now=>{
  if(stopped)return
  const r=run;if(!r)return
  const ms=r.last?now-r.last:16.7;r.last=now;const dt=Math.min(.05,ms/1000);r.clock+=ms/1000;r.s+=SPEED*dt
  const list=field(r.s,SPEED);own.frame.call(view,dt,list,list[3],false,[])
  if(r.clock>WARM){r.frames.push(ms);r.all.push(ms)}
  const c=view.renderer.domElement;if(r.clock>WARM&&!r.runs.at(-1).info)r.runs.at(-1).info={...view.info(),width:c.width,height:c.height}
  if(r.clock>=SECONDS&&r.frames.length>5){r.runs.at(-1).scenes.push({name:SCENES[r.scene].name,...measure(r.frames)});next()}
  if(run)requestAnimationFrame(tick)
 }
 const finish=()=>{
  const gl=view.renderer.getContext(),words=report(run.runs,{chip:chip(gl),browser:browser(),width:innerWidth,height:innerHeight,density:window.devicePixelRatio||1});run=null;api.words=words
  view.setWeather(null);view.restart();if(view.film)view.film.timing=false
  const cell=(t,c='')=>el('td',{textContent:t,className:c}),row=r=>el('tr',{className:r.strong?'strong':''},cell(r.name),cell(r.fps.toFixed(0),'num'),cell(r.slow.toFixed(0)+' ms','num'),cell(r.smooth?'smooth':'not smooth',r.smooth?'yes':'no'))
  box.className='done';card.replaceChildren(el('h1',{textContent:words.head,className:words.smooth?'yes':'no'}),el('p',{textContent:words.todo}),
   el('table',{},el('tr',{},...['Place','Pictures a second','Slowest one in a hundred',''].map(textContent=>el('th',{textContent}))),...words.rows.map(row)),
   el('p',{className:'small',textContent:'Smooth means 57 pictures a second or more, with the slowest one in a hundred under 34 ms.'}),
   ...(words.chip.length?words.chip:['This browser does not tell how long each part of a picture takes. Chrome does.']).map(textContent=>el('p',{className:'small',textContent})),
   ...words.facts.map(textContent=>el('p',{className:'small',textContent})),el('p',{className:'small',textContent:words.machine}),
   ...(hidden?[el('p',{className:'no',textContent:'The window was hidden for a while, so these numbers are not reliable. Please measure again.'})]:[]),
   el('p',{className:'ask',textContent:'Please send a photograph of this page (Mac: Shift, Command and 4).'}),el('button',{type:'button',textContent:'Measure again',onclick:()=>{begin();requestAnimationFrame(tick)}}),' ',el('button',{type:'button',textContent:'To the game',onclick:leave}))
 }
 const leave=()=>{stopped=true;view.frame=own.frame;view.pace=own.pace;view.setQuality(own.quality);view.camera=own.camera;box.remove();style.remove();document.documentElement.classList.remove('gauging')}
 const api={words:null,get running(){return !!run},leave};begin();requestAnimationFrame(tick);return api
}
