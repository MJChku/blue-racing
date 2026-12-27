// What hands and feet do, made into the angle of the front wheels, throttle, brake and gear.
// Nothing here knows the page: keys, a gamepad, thumbs on glass and a tilted phone all end in `step`, so an app can use the same file.
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),near=(x,goal,by)=>x<goal?Math.min(goal,x+by):Math.max(goal,x-by)
export const KEYS={ArrowLeft:'left',KeyA:'left',ArrowRight:'right',KeyD:'right',ArrowUp:'gas',KeyW:'gas',ArrowDown:'brake',KeyS:'brake',KeyE:'up',KeyQ:'down'}
export const PAD={brake:6,gas:7,down:4,up:5,camera:3,hand:8,pause:9}      // standard mapping of a gamepad
export const CALM=.7     // seconds after a hand-over in which no input takes the wheel back
const FULL=.60,PEAK=.11,GRIP=34      // rad: the most lock, the slip where a front tyre holds most, and 2.6 m of wheelbase times 13 m/s²
// The angle of the front wheels that a full key or stick asks for: what the bend takes at the limit of grip, and a little more.
export const lock=v=>Math.min(FULL,PEAK+GRIP/Math.max(1,v*v))
export class Controls{
 constructor(){this.held=new Set();this.thumb={steer:0,gas:0,brake:0,on:false};this.stick={steer:0,gas:0,brake:0,on:false};this.lean=null;this.manual=false;this.pushed={steer:0,gas:0,brake:0};this.mine=false;this.given=-Infinity;this.release()}
 // Hands off everything.
 release(){this.held.clear();Object.assign(this.thumb,{steer:0,gas:0,brake:0,on:false});Object.assign(this.stick,{steer:0,gas:0,brake:0});this.wheel=this.gas=this.brake=0;this.gear=0;this.shift=0;this.back=false;this.still=0;this.fresh=0;this.touched=false}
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
  if(down&&!this.held.has(what)){this.held.add(what);if(!again){this.touched=true;this.fresh=.025;if(what==='up')this.shift++;if(what==='down')this.shift--}}
  else if(!down)this.held.delete(what)
  return true
 }
 // steer -1 to 1, gas and brake 0 to 1; on: whether a thumb is on the glass; press: whether one has just come down.
 touch(o,press=false){Object.assign(this.thumb,o);if(press)this.touched=true}
 // angle in rad that the phone is turned like a wheel, right positive; null when tilt is off.
 tilt(angle){this.lean=angle}
 pad(p){
  if(!p){this.pushed={steer:0,gas:0,brake:0};this.stick.on=false;Object.assign(this.stick,{steer:0,gas:0,brake:0});return}
  const x=p.axes[0]||0,dead=.07,button=i=>p.buttons[i]?.value||0,s=this.stick,old=this.pushed,was=this.pressed||new Set(),now=new Set(p.buttons.map((b,i)=>b.pressed?i:-1).filter(i=>i>=0))
  const steer=Math.abs(x)<dead?0:Math.sign(x)*(Math.abs(x)-dead)/(1-dead),gas=button(PAD.gas),brake=button(PAD.brake)
  if(Math.abs(steer)>.2&&Math.abs(old.steer)<=.2||gas>.2&&old.gas<=.2||brake>.2&&old.brake<=.2)this.touched=true
  this.pushed={steer,gas,brake}
  Object.assign(s,{steer,gas,brake,on:s.on||!!(steer||gas||brake)});this.pressed=now
  const hit=i=>now.has(i)&&!was.has(i);if(hit(PAD.up))this.shift++;if(hit(PAD.down))this.shift--
  return {camera:hit(PAD.camera),hand:hit(PAD.hand),pause:hit(PAD.pause)}
 }
 get active(){return this.held.size>0||this.thumb.on||!!(this.stick.steer||this.stick.gas||this.stick.brake)}
 // car: v (m/s, forward), drift (rad, where the car goes against where it points, right positive), gear, lock (the car's own, rad).
 step(dt,car){
  dt=Math.min(.1,Math.max(dt,this.fresh));this.fresh=0
  const v=Math.abs(car.v||0),h=this.held,s=this.stick,t=this.thumb,full=lock(v),drift=v>5?clamp(car.drift||0,-.6,.6):0
  // A slide needs more lock on the side that the car slides to. Nobody turns the wheel for you: this only lets you reach it.
  const most=side=>Math.min(FULL,full+Math.max(0,side*drift))
  const on=(h.has('right')?1:0)-(h.has('left')?1:0),analog=s.steer||t.steer||(this.lean===null?0:clamp(this.lean/.45,-1,1))
  if(on){
   // A key is all or nothing, so the wheel takes time: full lock in about .3 s, and faster on the way back through the middle.
   const goal=on*most(on),back=this.wheel*on<0;this.wheel=near(this.wheel,goal,dt*(back?Math.max(1.1,5*full):Math.max(.45,3.2*full)))
  }else if(analog){
   // Fine near the middle, everything at the end. The rack of the car is what limits the speed.
   this.wheel=Math.sign(analog)*(.45*Math.abs(analog)+.55*Math.abs(analog)**2.2)*Math.min(FULL,1.2*most(Math.sign(analog)))
  }else this.wheel=near(this.wheel,0,dt*Math.max(.6,3.4*full))
  const go=Math.max(s.gas,t.gas),stop=Math.max(s.brake,t.brake)
  this.gas=h.has('gas')?near(this.gas,1,dt*4):go?go:near(this.gas,0,dt*9)
  this.brake=h.has('brake')?near(this.brake,1,dt*5):stop?stop:near(this.brake,0,dt*12)
  // Backwards: hold the brake at a standstill. The brake then is the throttle, until the car is to go forward again.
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
  this.shift=0;return {steer:this.wheel,throttle:gas,brake,gear}
 }
}
// How strongly a gamepad shakes, 0 to 1 for the slow and the fast motor: only what the state of the car says.
export function shake(c){
 const top=a=>a?.length?Math.max(...a):0,go=Math.min(1,Math.abs(c.v||0)/20)
 return {strong:clamp(top(c.stop_load)/12000+(c.offroad?.3*go:0),0,1),weak:clamp(go*(top(c.kerb_load)/9000+.25*(c.locked||0)/2+.2*(c.spinning||0)/2),0,1)}
}
