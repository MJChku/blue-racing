// Race sound, computed on the fly from the state of the cars. The sources are in sound-worklet.js; this file places them round the listener.
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),step=(a,b,x)=>{const t=clamp((x-a)/(b-a),0,1);return t*t*(3-2*t)}
// Shared state layout for the page and its audio worklet.
export const FIELDS=['rpm','gas','boost','gear','v','brake','on','kerb','grass','scrape','miss','limit','steam','slip0','slip1','slip2','slip3','load0','load1','load2','load3','slide0','slide1','slide2','slide3','temp0','temp1','temp2','temp3','wet','kerb0','kerb1','flat0','flat1','flat2','flat3','turn0','turn1','turn2','turn3','buffet','stop','abs','blow0','blow1','blow2','often0','often1','often2','size0','size1','size2','side0','side1','side2']
const RATIOS=[3.08,2.19,1.63,1.29,1.03,.84,.69],G=9.81,AIR=343,RIVALS=4
// Loudness of exhaust, engine bay and road, then the cut-off in Hz for each, then the room. Inside, the exhaust comes through the body.
const PLACES={
 Chase:[.62,.26,.85,9000,6000,9000,.10],Trackside:[.85,.34,.95,15000,11000,15000,.16],Bonnet:[.42,.50,.95,2600,6500,13000,.05],
 Cockpit:[.46,.62,.85,900,3600,2600,.12],Passenger:[.46,.62,.85,950,3800,2800,.12]}
const INSIDE=/Cockpit|Passenger/
const four=(...names)=>{for(const x of names)if(x&&x.length>=4&&Number.isFinite(x[0]))return x;return null}
const num=(...x)=>x.find(Number.isFinite)

// Slip speed in m/s, load in N and tread temperature for one wheel, from per-wheel data when it is there.
// v: speed of the hub over the ground, ahead: the part of it along the nose. In a spin they have little to do with each other.
export function wheelWork(c,i,out,v=c.go??Math.max(0,c.v||0),ahead=v){
 const rear=i>1
 let ratio=c.slip_ratio?.[i],angle=c.slip_angle?.[i]
 if(ratio===undefined){ratio=(!rear&&c.locked>i?-1:0)+(rear&&c.spinning>i-2?.6:0);angle=rear?(c.slip||0):0}
 // Along the wheel: tread speed minus road speed. Near grip the ratio of the engine is finer than two rounded speeds.
 const roll=v*Math.cos(angle||0),turning=c.spin?.[i]
 out.along=Math.abs(ratio||0)>.15&&turning!==undefined?turning*.343-(ahead<0?-roll:roll):(ratio||0)*roll;out.across=Math.abs(Math.sin(angle||0))
 out.slip=Math.hypot(out.along,out.across*v)
 out.load=c.loads?.[i]??(rear?4300:3300);out.temp=c.tread_temp?.[i]??c.temps?.[i]??90
 out.soil=c.soil_cover?.[i]||0;out.stop=c.stop_load?.[i]||0
 out.earth=c.surface?c.surface[i]>=1.5:(c.offroad||0)>=2
 // How far the tyre slides past its grip peak (about 10 % or 6 degrees): 0 is normal hard driving, 1 a full slide.
 out.loose=clamp((out.slip/Math.max(v,4)-.12)/.16,0,1)
 out.power=.95*out.load*out.slip;return out
}
const work={}
// What the physics state says about noise. Newer fields are used when they exist, and estimated from older ones when not.
export function values(c,track,out,memory,dt,wet=0){
 const raw=Math.max(0,c.v||0),gear=clamp(Math.round(c.gear||1),1,7),given=num(c.throttle,c.gas)
 const pull=memory.v===undefined||dt<=0?0:clamp((raw-memory.v)/dt,-20,20);memory.v=raw;memory.a=(memory.a||0)+(pull-(memory.a||0))*Math.min(1,dt*6)
 // After a wreck the server stops the car's clock. The car slides to a halt and the engine dies.
 const over=c.wrecked?memory.over=(memory.over||0)+dt:memory.over=0,go=c.go??raw,hubs=Math.hypot(go,1.4*(c.turn||0)),v=c.wrecked&&c.finish!=null?go*Math.exp(-over/.9)*(over<4?1:0):go   // go: over the ground, also sideways and backwards
 const gas=over?0:given??(c.brake>.05?0:clamp(.35+memory.a*.14,0,1)),health=Math.min(num(c.engine_health,1),1-.6*(c.engine||0))
 const rpm=num(c.rpm,clamp(raw/.343*RATIOS[gear-1]*5.14*60/Math.PI/2,1000,9100))*(over?Math.exp(-over*1.1)*(over<2.3?1:0):1)
 const y=Math.abs(c.y||0),tilt=Math.abs(Math.sin(c.yaw||0)),reach=2.2*tilt+Math.abs(Math.cos(c.yaw||0))
 const at=((((c.s||0)%track.length)+track.length)%track.length/4)|0,bend=Math.abs(track.bend[at%track.n]||0)
 const body=Math.max(0,...(four(c.body)||[0])),roof=c.on_roof||c.roof?1:0,off=Array.isArray(c.offroad)?c.offroad.filter(Boolean).length:+c.offroad||0
 const edge=track.half(c.s||0),rail=track.rail(c.s||0,c.y||0)
 const o={wet,rpm,gas,boost:Number.isFinite(c.boost)?clamp(c.boost/1e5,0,1.4):-1,gear,v,brake:over?0:c.brake||0,on:over>2.3||c.finish!=null&&!c.wrecked&&go<.5?0:1,
  kerb:bend>.0075&&y+.83>edge-.1&&y-.83<edge+.95?1:0,grass:clamp(off/4,0,1),
  scrape:v>.3?Math.max(y+reach>rail-.12?1:0,roof,over?.8:0,c.scrape||0):0,
  miss:over?clamp(.35+over*.3,0,.95):clamp((.8-health)*1.1,0,.6),limit:c.limiter||8950,steam:c.coolant_leak_area!==undefined?(c.coolant_leak_area>0?clamp(.35+c.coolant_leak_area*2500,.35,1)*Math.exp(-over/16):0):over>.4?Math.exp(-over/16)*step(.4,1.6,over):clamp((.45-health)*.9,0,.4)}
 const ratio=four(c.slip_ratio,c.slipRatio,c.ratio),angle=four(c.slip_angle,c.slipAngle,c.angle),loads=four(c.load,c.loads),temps=four(c.temps,c.tread_temp)
 // Without slip per wheel: grip in use from the accelerations, and the slip angle of the rear axle.
 const use=Number.isFinite(c.ay)?Math.hypot(c.ay,Math.min(0,c.ax||0))/G/(.98+.16*(raw/70)**2):0,rear=Math.abs(c.slip||0)
 for(let i=0;i<4;i++){
  const back=i>1,stuck=back?c.spinning:c.locked
  if(over){o['slip'+i]=3;o['slide'+i]=v}
  else if(ratio||angle){const k=ratio?ratio[i]:0,a=angle?angle[i]:0;o['slip'+i]=Math.hypot(k/.10,a/.12);o['slide'+i]=wheelWork(c,i,work,hubs,Math.cos(c.drift||0)).slip}
  else{o['slip'+i]=Math.max(use*.92,back?rear/.11:0)+(stuck?1.3:0);o['slide'+i]=Math.max(raw*Math.sin(Math.min(1.5,back?rear:use*.08)),stuck?back?7:raw:0)}
  o['load'+i]=loads?clamp(loads[i]/3900,0,2.5):1;o['temp'+i]=temps?temps[i]:85
 }
 // Signals of the engine: blows of kerbs and bump stops in N, flat spots in m, side gusts of a wake in m/s, opening of the brake valves.
 const blows=four(c.kerb_load),flat=four(c.flat_depth),stops=four(c.stop_load),valves=four(c.abs_fraction),spin=four(c.spin),under=four(c.surface)
 for(let i=0;i<2;i++)o['kerb'+i]=over?0:blows?clamp(Math.max(blows[i],blows[i+2])/6500,0,1.7):under?clamp(Math.max(under[i]===1?o['load'+i]:0,under[i+2]===1?o['load'+(i+2)]:0)*.6,0,1.7):o.kerb&&(c.y>0?1:0)===i?.8:0
 if(blows||under)o.kerb=Math.min(1,Math.max(o.kerb0,o.kerb1))
 for(let i=0;i<4;i++){o['flat'+i]=flat&&!over?Math.min(1.4,Math.sqrt(Math.max(0,flat[i])/.00025)):0;o['turn'+i]=(spin?Math.abs(spin[i]):v/.343)/Math.PI/2}
 o.buffet=over?0:clamp(num(c.wake_buffet,0)/3,-1.5,1.5);o.stop=stops&&!over?clamp((Math.max(...stops)-400)/4600,0,1.5):0;o.abs=valves&&v>2&&o.brake>.05?1-clamp(Math.min(...valves),0,1):0
 // Loose things that strike, as the engine says: energy of a blow in J, blows a second, kg, and the side they are on. Loudness goes with the root of the energy.
 for(let i=0;i<3;i++){const k=over?null:c.feel?.knocks?.[i];o['blow'+i]=k?Math.min(1.2,Math.sqrt(k[3]/Math.max(.5,k[4])/.02)):0;o['often'+i]=k?clamp(k[4],.5,60):1;o['size'+i]=k?k[5]:1;o['side'+i]=k?clamp(-k[0],-1,1):0}
 for(let i=0;i<FIELDS.length;i++)out[i]=Number.isFinite(o[FIELDS[i]])?o[FIELDS[i]]:0
 return out
}

// The sound graph for any audio context, live or offline.
export async function graph(ctx,track,url='sound-worklet.js'){
 await ctx.audioWorklet.addModule(url)
 const gain=(x,to)=>{const g=ctx.createGain();g.gain.value=x;if(to)g.connect(to);return g}
 const low=(f,to)=>{const b=ctx.createBiquadFilter();b.type='lowpass';b.frequency.value=f;b.Q.value=.1;b.connect(to);return b}
 // Race -> ears -> compressor -> volume -> soft limit. Tools join after the ears.
 const clip=ctx.createWaveShaper(),curve=new Float32Array(2049);for(let i=0;i<2049;i++){const x=i/1024-1;curve[i]=.97*Math.tanh(x*1.5)/Math.tanh(1.5)}clip.curve=curve
 const press=ctx.createDynamicsCompressor();press.threshold.value=-16;press.ratio.value=4;press.attack.value=.004;press.release.value=.18
 const volume=gain(0),ears=low(20000,press),race=gain(0,ears),tools=gain(1,press);press.connect(volume);volume.connect(clip);clip.connect(ctx.destination)
 // Two small rooms made from decaying noise: the cabin, and the trees and rails outside.
 const room=(seconds,f,level)=>{
  const n=Math.ceil(seconds*ctx.sampleRate),b=ctx.createBuffer(2,n,ctx.sampleRate);let s=1
  for(let c=0;c<2;c++){const d=b.getChannelData(c);let l=0;for(let i=0;i<n;i++){s=(s*48271)%2147483647;l+=((s/1073741823-1)-l)*f;d[i]=l*Math.exp(-6*i/n)}}
  const r=ctx.createConvolver();r.buffer=b;const wet=gain(0,race),into=gain(level,r);r.connect(wet);return {into,wet}
 }
 const cabin=room(.09,.35,.5),outside=room(1.1,.12,.5)
 const struck=()=>new AudioWorkletNode(ctx,'struck',{numberOfInputs:0,outputChannelCount:[2]}),hits=struck(),shocks=struck(),muffle=low(15000,race),rain=new AudioWorkletNode(ctx,'rain',{numberOfInputs:0,outputChannelCount:[2]});rain.connect(race)
 hits.connect(tools);shocks.connect(muffle);muffle.connect(outside.into);muffle.connect(cabin.into)
 const ramp=(param,x,seconds=.03)=>param.setTargetAtTime(x,ctx.currentTime,seconds)
 const here={},ear={x:0,y:0,z:0,rx:1,rz:0,fx:0,fz:-1},sources=new Map()

 class Source{
  constructor(id,rival){
   this.id=id;this.rival=rival;this.memory={};this.data=new Float32Array(FIELDS.length);this.body=0;this.age=0
   let seed=0;for(const ch of String(id))seed=(seed*31+ch.charCodeAt(0))>>>0
   this.node=new AudioWorkletNode(ctx,'car',{numberOfInputs:0,numberOfOutputs:3,outputChannelCount:[1,1,2],processorOptions:{seed:seed%9973+1,rival}})
   // Sound takes time to arrive. A changing delay is the Doppler effect.
   this.pan=ctx.createStereoPanner();this.level=gain(0,race);this.pan.connect(this.level);this.level.connect(outside.into);this.level.connect(cabin.into)
   this.delay=ctx.createDelay(1.2);this.delay.connect(this.pan)
   this.parts=[0,1,2].map(i=>{const f=low(8000,this.delay),g=gain(0,f);this.node.connect(g,i);return {g,f}})
  }
  update(c,dt,mode,wet){
   values(c,track,this.data,this.memory,dt,wet);this.node.port.postMessage(this.data)
   const at=track.at(c.s,c.y,here),dx=at.x-ear.x,dy=at.y+.5-ear.y,dz=at.z-ear.z,d=Math.max(.1,Math.hypot(dx,dy,dz))
   const own=!this.rival&&mode!=='Chase'&&mode!=='Trackside',side=own?0:(dx*ear.rx+dz*ear.rz)/d,front=own?1:(dx*ear.fx+dz*ear.fz)/d
   const near=own?1:Math.min(1,(this.rival?5:7)/Math.max(d,1))**(mode==='Trackside'?.72:1),far=own?1:1/(1+(d/170)**2)*(front<0?.75+.25*(1+front):1)
   // The tail pipes face backwards, so a car that has gone past is louder than one coming.
   const tail=own?1:.72+.28*(dx*at.tx+dz*at.tz)/d,wall=this.rival&&INSIDE.test(mode)
   const k=this.rival?[.85,0,.8,wall?1500:15000,1000,wall?1200:9000]:PLACES[mode]||PLACES.Chase
   this.parts.forEach(({g,f},i)=>{ramp(g.gain,k[i]*(i?1:tail),.05);ramp(f.frequency,clamp(k[i+3]*far,300,ctx.sampleRate*.45),.05)})
   const loud=near*(wall?.55:1);ramp(this.pan.pan,clamp(side*.85,-1,1)*Math.min(1,d/3),.04)
   const t=own?0:Math.min(1.1,d/AIR),p=this.delay.delayTime,now=ctx.currentTime
   // A cut to another camera moves the listener at once: dip the level instead of bending the pitch.
   if(this.t===undefined)p.setValueAtTime(t,now)
   if(this.t!==undefined&&Math.abs(t-this.t)>Math.max(.016,dt)*.35){this.cut=now+.05;ramp(this.level.gain,0,.008)}
   if(this.cut){if(now>this.cut){p.cancelScheduledValues(now);p.setValueAtTime(t,now);this.cut=0}}
   else{p.setTargetAtTime(t,now,.03);ramp(this.level.gain,loud,.04)}
   this.t=t;this.side=clamp(side,-1,1)*.8;this.near=loud
   const body=(c.body||[]).reduce((a,b)=>a+b,0)
   if(this.rival&&!c.hits&&body>this.body+.02&&this.age>.5)crash(Math.min(20,4+18*(body-this.body)),{pan:this.side,near:loud})
   if(c.hits)this.contacts(c.hits,own)
   this.body=body;this.age+=dt
   if(!this.rival&&this.memory.over>1.5)cooling(this.memory.over,dt)
  }
  // Contacts from the engine: [{point, closing, impulse, other}], each reported once or repeated with the same id or time.
  contacts(list,own){
   const seen=this.seen||=new Set()
   for(const h of list){
    if(!h||typeof h!=='object')continue
    const key=h.id??h.t??h.time??`${h.closing}|${h.impulse}|${h.other}`;if(seen.has(key))continue;seen.add(key);if(seen.size>200)seen.delete(seen.values().next().value)
    const q=h.point||[h.x,h.y,h.z];let pan=this.side||0,near=this.near??1
    if(Number.isFinite(q[0])&&Number.isFinite(q[2])){const dx=q[0]-ear.x,dz=q[2]-ear.z,d=Math.hypot(dx,dz)||1;pan=clamp((dx*ear.rx+dz*ear.rz)/d,-1,1)*Math.min(1,d);if(!own)near=Math.min(1,7/Math.max(1,d))}
    const speed=Math.max(num(h.closing,h.speed,0),num(h.impulse,0)/1540*.9);if(speed>.5)crash(speed,{pan,near,other:h.other})
   }
  }
  end(){ramp(this.level.gain,0,.03);setTimeout(()=>{this.node.port.postMessage(null);this.node.disconnect();this.level.disconnect()},400)}
 }
 const strike=h=>hits.port.postMessage({pan:0,gain:1,...h}),shock=h=>shocks.port.postMessage(h),any=(a,b)=>a+(b-a)*Math.random()
 // closing: speed in m/s along the contact normal. other: -1 rail, -2 ground, otherwise a car.
 let place='Chase',dull=0
 function crash(closing,{pan=0,near=1,other=-1}={}){
  const e=clamp(closing/14,.04,1.4),g=Math.min(1,.22+.78*e)*near,ground=other===-2
  // The body drops low and stops dead; heavier hits go lower and last longer.
  shock({gain:.85*g,pan:pan*.4,modes:[[42+9/Math.sqrt(e),.11+.12*e,.95,1.1],[78,.07+.03*e,.5,.7]],noise:[.9,.025+.05*e,ground?300:420,.6]})
  // Sheet metal folds in many small steps.
  shock({gain:(ground?.3:.55)*g,pan,noise:[.6,.05+.16*e,1350,.45],crackle:[90+420*e,.12+.55*e],modes:[[any(250,340),.10,.13],[any(500,600),.12,.10],[any(850,980),.10,.08],[any(1400,1550),.07,.05]]})
  if(!ground&&closing>2.5&&other===-1)shock({gain:.32*g,pan,modes:[[186,.32,.22],[433,.36,.17],[811,.28,.12],[1377,.18,.08]],noise:[.2,.02,2400,1]})
  if(closing>8)shock({gain:.34*g,pan:pan*.7,delay:.045,noise:[.35,.05,5600,1.1],crackle:[700*Math.min(1.2,e),.6+.6*e],modes:[[4150,.05,.05],[6400,.035,.04]]})
  // Pieces land and skip along the ground.
  const bits=closing>4?Math.min(9,Math.round(closing*.6)):0
  for(let i=0;i<bits;i++){
   const f=any(700,3400),delay=any(.18,.5+1.3*e),side=clamp(pan+any(-.6,.6),-1,1)
   for(let j=0;j<3;j++)shock({gain:.20*g*.55**j*any(.4,1),pan:side,delay:delay+j*any(.09,.16)*(1-j*.2),modes:[[f,.035,.4],[f*2.7,.02,.22]],noise:[.5,.007,f*1.4,1]})
  }
  // After a very heavy hit, someone in the cabin hears dully for a few seconds.
  if(closing>12&&INSIDE.test(place)&&near>.6){dull=ctx.currentTime+2.2;const f=ears.frequency,t=ctx.currentTime;f.cancelScheduledValues(t);f.setTargetAtTime(480,t+.12,.05);f.setTargetAtTime(20000,t+1.5,1.1)}
 }
 // A stopped wreck: hot metal ticks as it shrinks, more and more slowly.
 function cooling(over,dt){
  if(Math.random()<dt*(5.5*Math.exp(-over/14)+.25)){const f=any(1900,4600);shock({gain:.07*any(.4,1),pan:any(-.5,.5),modes:[[f,.012,.8],[f*1.6,.007,.4]],noise:[.3,.002,4000,1]})}
 }
 let rested=false,poured=false
 // weather: {rain, film, wipe, rate} as the view shows it.
 function update(dt,list,me,camera,mode,quiet=false,weather=null){
  const e=camera?.matrixWorld?.elements;if(e){
   ear.x=e[12];ear.y=e[13];ear.z=e[14];let l=Math.hypot(e[0],e[2])||1;ear.rx=e[0]/l;ear.rz=e[2]/l;l=Math.hypot(e[8],e[10])||1;ear.fx=-e[8]/l;ear.fz=-e[10]/l
  }
  const inside=INSIDE.test(mode),k=PLACES[mode]||PLACES.Chase
  if(place!==mode&&!inside&&dull>ctx.currentTime){ears.frequency.cancelScheduledValues(ctx.currentTime);ramp(ears.frequency,20000,.05)}
  place=mode
  ramp(race.gain,quiet?0:.9,quiet?.12:.06);ramp(cabin.wet.gain,inside?k[6]*3:0,.05);ramp(outside.wet.gain,inside?0:k[6],.05);ramp(muffle.frequency,inside?4200:15000,.05)
  const pours=!quiet&&!!(weather?.rain||weather?.rate);if(pours||poured)rain.port.postMessage({rain:pours?weather.rain:0,inside:inside?1:0,v:Math.max(0,me.go??me.v??0),wipe:weather?.wipe||0,rate:pours?weather.rate||0:0});poured=pours
  if(quiet){if(!rested){rested=true;setTimeout(()=>{if(rested)for(const s of sources.values())s.node.port.postMessage('rest')},700)}return}
  rested=false
  const close=list.filter(c=>c.id!==me.id&&Math.abs(c.s-me.s)<330).sort((a,b)=>Math.abs(a.s-me.s)-Math.abs(b.s-me.s)).slice(0,RIVALS);close.push(me)
  for(const [id,s] of sources)if(!close.some(c=>c.id===id)||(id===me.id)===s.rival){s.end();sources.delete(id)}
  for(const c of close){let s=sources.get(c.id);if(!s)sources.set(c.id,s=new Source(c.id,c.id!==me.id));s.update(c,dt,mode,weather?.film||0)}
 }
 // Workshop sounds for the garage. Sizes and torques are the real ones, so a wheel nut sounds heavier than a trim screw.
 const vary=()=>any(.975,1.025)
 const tool={
  ratchet(force=.3){const s=vary();strike({gain:.16+.16*force,modes:[[2950*s,.007,.8],[4720*s,.005,.5],[7300*s,.003,.3]],noise:[.5,.003,5200,1.2]})},
  click(torque=100){const s=vary(),big=clamp(Math.log10(Math.max(1,torque))/2.8,0,1);strike({gain:.42,modes:[[2300*s*(1.3-.5*big),.016,.8],[3900*s,.010,.45],[420-190*big,.022,.7]],noise:[.6,.004,3800,1]})},
  // Call while a thread turns: rate in turns per second, load from 0 (free) to 1 (tight).
  thread(rate=1,load=0){const s=vary();strike({gain:.05+.16*load,noise:[.5,.018+.03*load,1500+900*Math.min(3,Math.abs(rate)),1.1],modes:load>.55?[[(820+500*load)*s,.045,.35*load,.05],[(1650+960*load)*s,.03,.2*load,.05]]:[]})},
  seat(size=8){const f=1/Math.sqrt(size/5);strike({gain:.22,modes:[[3600*f,.011,.6],[1500*f,.016,.5]],noise:[.4,.005,2500,1]})},
  snap(size=8){const f=1/Math.sqrt(size/5);strike({gain:.7,modes:[[5200*f,.05,.5],[2900*f,.03,.6]],noise:[1,.012,3000,.7]})},
  // mass in kg; kind: steel, alloy, carbon or rubber
  down(mass=1,kind='steel'){
   const m=Math.cbrt(Math.max(.004,mass)),[ring,bright,soft]={steel:[.10,1,1],alloy:[.13,1.25,.8],carbon:[.018,.8,.9],rubber:[.012,.25,1.2]}[kind]||[.08,1,1],f=1150/Math.max(.35,m)*bright*vary(),g=clamp(.12+.32*m,.1,.75)
   strike({gain:g,modes:[[f,ring,.30],[f*2.76,ring*.6,.20],[f*5.4,ring*.35,.10],[95+40/Math.max(.4,m),.045,.7*soft*Math.min(1,m)]],noise:[.5,.012,900*bright+400,.8]})
   strike({gain:g*.35,delay:.075+.05*m,modes:[[f*1.02,ring*.7,.30],[f*2.8,ring*.4,.18]],noise:[.4,.008,1200,.8]})
  }
 }
 // Let these contacts sound once more, for a replay.
 const forget=keys=>{for(const s of sources.values())for(const k of keys)s.seen?.delete(k)}
 return {ctx,update,crash,forget,tool,volume:(x,seconds=.05)=>ramp(volume.gain,x,seconds)}
}

// Live sound with its button. It starts at the first click or key, as browsers require.
export function sound(track,button,slider){
 let on=localStorage.getItem('sound')!=='off',level=clamp(+(localStorage.getItem('volume')??.7),0,1)||0,g=null,starting=null,radio=false,shown=-1,hits=false
 const silent=()=>!on||document.hidden,full=()=>silent()?0:level**1.6*(radio||window.speechSynthesis?.speaking?.32:1)
 const label=()=>{if(button){button.textContent=on?'Sound':'Muted';button.setAttribute('aria-pressed',on);button.title=(on?'Mute':'Turn on')+' sound (M)'}if(slider)slider.value=level}
 function start(){
  const Context=window.AudioContext||window.webkitAudioContext;if(starting||!on||!Context)return
  starting=(async()=>{try{const ctx=new Context({latencyHint:'interactive'});ctx.resume();g=await graph(ctx,track);apply()}catch(e){console.warn('Sound is not available: '+e.message)}})()
 }
 function apply(){if(!g)return;shown=full();g.volume(shown);if(silent())setTimeout(()=>{if(silent())g.ctx.suspend()},300);else g.ctx.resume()}
 const set=x=>{on=x;localStorage.setItem('sound',on?'on':'off');label();start();apply()}
 if(button)button.onclick=()=>set(!on)
 if(slider)slider.oninput=()=>{level=+slider.value;localStorage.setItem('volume',level);apply()}
 addEventListener('keydown',e=>{if(e.key==='m'&&!/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)&&!e.metaKey&&!e.ctrlKey&&!e.altKey)set(!on)})
 const wake=()=>{start();if(g&&!silent()&&g.ctx.state!=='running')g.ctx.resume()}
 for(const k of ['pointerdown','keydown'])addEventListener(k,wake,{capture:true,passive:true})
 document.addEventListener('visibilitychange',apply)
 label()
 return {
  // Call once per drawn frame, with quiet set in the menu, when paused and after the finish.
  update(dt,list,me,camera,mode,quiet,weather){if(!g||silent())return;hits=!!me.hits;const x=full();if(x!==shown){shown=x;g.volume(x,.08)}g.update(dt,list,me,camera,mode,quiet,weather)},
  // Race control messages carry the closing speed. They are used until the state reports contacts itself.
  event(message){const m=/(\d+) km\/h impact/.exec(message);if(m&&g&&!hits&&!silent())g.crash(+m[1]/3.6,{other:/barrier/.test(message)?-1:0})},
  forget(keys){g?.forget(keys)},
  // Lower the race while a voice speaks.
  duck(x){radio=!!x},
  tool:Object.fromEntries(['ratchet','click','thread','seat','snap','down'].map(k=>[k,(...a)=>{if(g&&!silent())g.tool[k](...a)}])),
  get running(){return !!g&&g.ctx.state==='running'}
 }
}
