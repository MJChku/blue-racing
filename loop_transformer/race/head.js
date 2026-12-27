// Moving your head in a seat of the car: drag to look around, hold Shift or use two fingers to lean, scroll or pinch to zoom.
const TAU=Math.PI*2,clamp=(x,a,b)=>Math.max(a,Math.min(b,x))
// How far a belted person can turn and lean, from where the seat puts the eyes: metres to the right, up and forward, and radians.
export const REACH={
 Passenger:{yaw:[-2.35,1.75],pitch:[-1.05,.85],right:[-.20,.13],up:[-.16,.055],ahead:[-.10,.34]},
 Cockpit:{yaw:[-1.75,1.75],pitch:[-.95,.75],right:[-.17,.17],up:[-.12,.04],ahead:[-.08,.18]}}
const REST={yaw:0,pitch:0,right:0,up:0,ahead:0,zoom:1}
export class Head{
 constructor(canvas){
  this.want={};this.now={};this.seat=null;this.moved=false;this.reset(true)
  const fingers=new Map();let pinch=0,mid=[0,0],tap=0
  const middle=()=>{const [a,b]=fingers.values();return [(a.x+b.x)/2,(a.y+b.y)/2]},gap=()=>{const [a,b]=fingers.values();return Math.hypot(a.x-b.x,a.y-b.y)}
  canvas.addEventListener('pointerdown',e=>{
   if(!this.seat||e.button>2)return
   canvas.setPointerCapture(e.pointerId);fingers.set(e.pointerId,{x:e.clientX,y:e.clientY});if(fingers.size===2){pinch=gap();mid=middle()}
   canvas.style.cursor='grabbing'
  })
  canvas.addEventListener('pointermove',e=>{
   const f=fingers.get(e.pointerId);if(!f||!this.seat)return
   const dx=e.clientX-f.x,dy=e.clientY-f.y;f.x=e.clientX;f.y=e.clientY
   if(fingers.size===2){const g=gap(),m=middle();this.zoom(pinch/Math.max(20,g));this.lean((mid[0]-m[0])*.0011,(m[1]-mid[1])*.0011,0);pinch=g;mid=m}
   else if(e.shiftKey||e.buttons&6)this.lean(-dx*.0011,dy*.0011,0)
   else this.turn(-dx*.0036*this.now.zoom,dy*.0032*this.now.zoom)   // the picture follows the hand
  })
  for(const n of ['pointerup','pointercancel'])canvas.addEventListener(n,e=>{
   if(!fingers.delete(e.pointerId))return
   canvas.style.cursor=this.seat?'grab':''
   if(n==='pointerup'&&e.pointerType==='touch'&&!fingers.size){if(e.timeStamp-tap<320&&!this.dragged)this.reset();tap=e.timeStamp}
   this.dragged=false
  })
  canvas.addEventListener('dblclick',()=>{if(this.seat)this.reset()})
  canvas.addEventListener('contextmenu',e=>{if(this.seat)e.preventDefault()})
  canvas.addEventListener('wheel',e=>{if(!this.seat)return;e.preventDefault();const d=clamp(e.deltaY,-120,120);if(e.shiftKey)this.lean(0,0,-d*.0007);else this.zoom(Math.exp(d*.0011))},{passive:false})
  addEventListener('keydown',e=>{
   if(!this.seat||/INPUT|TEXTAREA|SELECT|BUTTON/.test(e.target.tagName)||e.metaKey||e.ctrlKey||e.altKey)return
   const [x,y]={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,1],ArrowDown:[0,-1]}[e.key]||[0,0]
   if(x||y){e.preventDefault();if(e.shiftKey)this.lean(x*.02,0,y*.02);else this.turn(x*.09,y*.07)}else if(e.key==='Home'){e.preventDefault();this.reset()}
  })
  this.canvas=canvas
 }
 // The seat the camera is in, or null. Each seat remembers nothing: a change of camera looks straight again.
 sit(name){if(name===this.seat)return;this.seat=name;this.reset(true);this.canvas.style.cursor=name?'grab':'';this.canvas.style.touchAction=name?'none':''}
 limit(k,v){const [a,b]=REACH[this.seat][k];this.want[k]=clamp(v,a,b);this.moved=this.dragged=true}
 turn(yaw,pitch){this.limit('yaw',this.want.yaw+yaw);this.limit('pitch',this.want.pitch+pitch)}
 lean(right,up,ahead){this.limit('right',this.want.right+right);this.limit('up',this.want.up+up);this.limit('ahead',this.want.ahead+ahead)}
 zoom(k){this.want.zoom=clamp(this.want.zoom*k,.38,1.3);this.moved=true}
 reset(now){Object.assign(this.want,REST);if(now)Object.assign(this.now,REST)}
 // Ease toward the wanted place. Then turn a target in the car's own axes (right, up, ahead) around the eye.
 step(dt){const k=1-Math.exp(-dt*16);for(const n in REST)this.now[n]+=(this.want[n]-this.now[n])*k}
 aim(eye,at){
  const x=at[0]-eye[0],y=at[1]-eye[1],z=at[2]-eye[2],flat=Math.hypot(x,z),far=Math.hypot(flat,y),n=this.now
  const yaw=Math.atan2(x,z)+n.yaw,pitch=clamp(Math.atan2(y,flat)+n.pitch,-1.35,1.35)
  const e=[eye[0]+n.right,eye[1]+n.up,eye[2]+n.ahead],c=Math.cos(pitch)*far
  return [e,[e[0]+Math.sin(yaw%TAU)*c,e[1]+Math.sin(pitch)*far,e[2]+Math.cos(yaw%TAU)*c]]
 }
}
