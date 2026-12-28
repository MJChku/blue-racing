// What hands and feet want, from keys, stick, thumbs or tilt: a push on the steering wheel, throttle, brake, clutch, starter button and gear.
// steer is a push, -1 to 1 of what two arms can do, right positive. How fast the muscles follow, how far the wheel turns against the front tyres and
// how fast a foot moves, the physics engine works out. So nothing here knows the speed, the road or a slide.
// Nothing here knows the page: keys, a gamepad, thumbs on glass and a tilted phone all end in `step`, so an app can use the same file.
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x))
export const KEYS={ArrowLeft:'left',KeyA:'left',ArrowRight:'right',KeyD:'right',ArrowUp:'gas',KeyW:'gas',ArrowDown:'brake',KeyS:'brake',KeyE:'up',KeyQ:'down',Space:'clutch',KeyI:'starter'}
export const PAD={clutch:0,starter:2,brake:6,gas:7,down:4,up:5,camera:3,hand:8,pause:9}      // standard mapping of a gamepad
export const CALM=.7     // seconds after a hand-over in which no input takes the wheel back
// Held like a wheel, a phone says where the steering wheel stands, not how hard to push: the same angle near the middle, and more of it further
// round, so that a hairpin needs no more than wrists can do: 10 degrees give 10, 45 give 90, 60 give 165.
export const wheelFor=lean=>lean*(1+1.6*lean*lean)
// A stick or a thumb is fine near the middle.
export const force=x=>Math.sign(x)*(.35*Math.abs(x)+.65*Math.abs(x)**2.2)
export class Controls{
 constructor(){this.held=new Set();this.keys=new Set();this.thumb={steer:0,gas:0,brake:0,clutch:0,starter:0,on:false};this.stick={steer:0,gas:0,brake:0,on:false};this.lean=null;this.manual=false;this.pushed={steer:0,gas:0,brake:0};this.mine=false;this.given=-Infinity;this.pulls=[0,0];this.release()}
 // Hands off everything.
 release(){this.held.clear();this.keys.clear();Object.assign(this.thumb,{steer:0,gas:0,brake:0,clutch:0,starter:0,on:false});Object.assign(this.stick,{steer:0,gas:0,brake:0});this.push=this.gas=this.brake=0;this.gear=0;this.shift=0;this.back=false;this.still=0;this.fresh=0;this.touched=false}
 // Whether the person wants the wheel back; ask before each message. by and why: who has the car, as the server says; now in seconds.
 // Hands that were still busy at the hand-over do not count: only a new press does, and none in the first moment. After a lost
 // connection, which nobody asked for, it is enough to go on holding the controls for that moment.
 wants(now,by,why){
  const press=this.touched;this.touched=false
  if(by==='you'){this.mine=true;return false}
  if(this.mine){this.mine=false;this.given=now}
  return now-this.given>=CALM&&(press||why==='signal'&&this.active)
 }
 // Whether a press would count now.
 ready(now){return !this.mine&&now-this.given>=CALM&&!this.active}
 // Returns true when this key drives the car. again: the keyboard repeats a key that is held; that is no new press.
 key(code,down,again=false){
  const what=KEYS[code];if(!what)return false
  if(down)this.with='keys'
  if(down)this.keys.add(code);else this.keys.delete(code)
  if(down&&!this.held.has(what)){this.held.add(what);if(!again){this.touched=true;this.fresh=.025;if(what==='up')this.pull(1);if(what==='down')this.pull(-1)}}
  else if(!down&&![...this.keys].some(k=>KEYS[k]===what))this.held.delete(what)      // W and the arrow do the same: one of them is enough
  return true
 }
 // steer -1 to 1, gas, brake, clutch and starter 0 to 1; on: whether a thumb is on the glass; press: whether one has just come down.
 touch(o,press=false){Object.assign(this.thumb,o);if(press){this.touched=true;this.with='glass'}}
 // angle in rad that the phone is turned like a wheel, right positive; null when tilt is off.
 tilt(angle){this.lean=angle}
 // The same from what the phone feels: gravity across and up its own edges, m/s2, how far the picture is turned on it, rad, and the time, s.
 // Some phones give gravity the other way round, so "up" is what it was when the phone was last held level. The picture may flip while you
 // steer; the middle moves with it only when the phone then rests level for two seconds.
 feel(gx,gy,turned,now){
  const g=this.grip??={turned,up:0,angle:null,level:null},at=(o)=>[gx*Math.cos(o)+gy*Math.sin(o),-gx*Math.sin(o)+gy*Math.cos(o)]
  if(Math.hypot(gx,gy)<3)return this.lean                                  // lies flat: no telling
  if(turned!==g.turned){
   const [x,y]=at(turned);if(Math.abs(x)>.2*Math.abs(y))g.level=null;else if(g.level===null)g.level=now
   if(g.level!==null&&now-g.level>=2)Object.assign(g,{turned,up:0,angle:null,level:null})
  }else g.level=null
  const [x,y]=at(g.turned);if(!g.up)g.up=Math.sign(y)||1
  let a=Math.atan2(-x*g.up,y*g.up);if(g.angle!==null){a-=2*Math.PI*Math.round((a-g.angle)/(2*Math.PI));a=g.angle+(a-g.angle)*.35}
  g.angle=clamp(a,-2.4,2.4);return this.lean=g.angle
 }
 pad(p){
  if(!p){this.pushed={steer:0,gas:0,brake:0};this.stick.on=false;Object.assign(this.stick,{steer:0,gas:0,brake:0});return}
  const x=p.axes[0]||0,dead=.07,button=i=>p.buttons[i]?.value||0,s=this.stick,old=this.pushed,was=this.pressed||new Set(),now=new Set(p.buttons.map((b,i)=>b.pressed?i:-1).filter(i=>i>=0))
  const steer=Math.abs(x)<dead?0:Math.sign(x)*(Math.abs(x)-dead)/(1-dead),gas=button(PAD.gas),brake=button(PAD.brake)
  if(Math.abs(steer)>.2&&Math.abs(old.steer)<=.2||gas>.2&&old.gas<=.2||brake>.2&&old.brake<=.2)this.touched=true
  this.pushed={steer,gas,brake}
  Object.assign(s,{steer,gas,brake,on:s.on||!!(steer||gas||brake)});this.pressed=now;if(now.size||steer||gas||brake)this.with='pad'
  const hit=i=>now.has(i)&&!was.has(i);if(hit(PAD.up))this.pull(1);if(hit(PAD.down))this.pull(-1)
  return {camera:hit(PAD.camera),hand:hit(PAD.hand),pause:hit(PAD.pause)}
 }
 // A paddle of the steering wheel, 1 up or -1 down. Counted for the picture: the hand pulls it whatever the gearbox makes of it.
 pull(n){this.shift+=n;this.pulls[n>0?0:1]++}
 // An engine that stands says so, and where the starter is on what the person last used. It stands until it runs by itself again, not while the starter turns it.
 // glass: whether the page shows its button. car: rpm, fuel (l) and wrecked.
 stands(car,glass=false){
  this.dead=!car.wrecked&&car.rpm<(this.dead?500:50);if(!this.dead)return ''
  if(car.fuel<=0)return 'The engine has stopped. The tank is empty'
  return 'The engine has stopped. '+({keys:'Hold I to start it',pad:'Hold X (Xbox) or square (PlayStation) to start it',glass:'Hold Start to start it'})[this.with??(glass?'glass':'keys')]
 }
 get active(){return this.held.size>0||this.thumb.on||!!(this.stick.steer||this.stick.gas||this.stick.brake)}
 // car: v (m/s, along the nose, negative backwards) and gear, both only for the pedals.
 step(dt,car){
  dt=Math.min(.1,Math.max(dt,this.fresh));this.fresh=0
  const v=Math.abs(car.v||0),h=this.held,s=this.stick,t=this.thumb
  const on=(h.has('right')?1:0)-(h.has('left')?1:0),analog=s.steer||t.steer,held=this.lean===null||on||analog?{}:{angle:wheelFor(this.lean)}
  this.push=on||(analog?force(analog):0)
  const go=Math.max(s.gas,t.gas),stop=Math.max(s.brake,t.brake)
  this.gas=h.has('gas')?1:go;this.brake=h.has('brake')?1:stop
  // Backwards: hold the brake at a standstill. The brake then is the throttle, until the car is to go forward again: then the throttle first brakes it to a standstill.
  let gear=0,gas=this.gas,brake=this.brake
  if(this.manual){
   if(!this.gear)this.gear=clamp(car.gear||1,1,7)
   if(this.shift){this.gear=clamp(this.gear+Math.sign(this.shift),-1,7);if(!this.gear)this.gear=this.shift>0?1:-1}
   gear=this.gear;this.back=false
  }else{
   this.gear=0;this.still=v<.7&&brake>.4&&gas<.1?this.still+dt:0
   if(!this.back&&this.still>.35)this.back=true
   if(this.back&&v<.7&&gas>.1&&brake<.1)this.back=false
   if(this.back){gear=-1;[gas,brake]=[brake,gas]}
  }
  const down=k=>h.has(k)||t[k]||this.pressed?.has(PAD[k])?1:0
  this.shift=0;return {steer:this.push,throttle:gas,brake,clutch:down('clutch'),starter:down('starter')===1,gear,firm:true,...held}
 }
}
// How strongly a gamepad shakes, 0 to 1 for the slow and the fast motor: the seat and the steering wheel as the engine shakes them (c.feel), and
// the blows of bump stops and loose parts.
export function shake(c){
 const f=c.feel;if(!f)return {strong:0,weak:0}
 const blow=(f.knocks||[]).reduce((n,k)=>Math.max(n,Math.sqrt(k[3]/Math.max(.5,k[4]))),0),stop=c.stop_load?.length?Math.max(...c.stop_load)/12000:0
 return {strong:clamp((Math.hypot(...f.seat)-.8)/7+stop,0,1),weak:clamp(f.rim/3+Math.min(.5,blow*3),0,1)}
}
