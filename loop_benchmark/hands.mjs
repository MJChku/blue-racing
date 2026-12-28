// What a scripted person at the wheel does with eyes and hands. person.mjs and together.mjs hand these functions to the page as text,
// so each stands alone. `force` of race/controls.js has to be a global.
// Look ahead, turn towards the line, slow down for what is coming.
export function steerFor(c,road,centre,pace){
 const n=road.line.length,at=(l,s)=>{const p=((s/4)%n+n)%n,i=Math.floor(p),t=p-i;return l[i]*(1-t)+l[(i+1)%n]*t},v=Math.max(5,c.v),lead=c.s+v*.09
 const place=(s,y)=>{const p=((s/4)%n+n)%n,i=Math.floor(p),t=p-i,A=centre[i],B=centre[(i+1)%n],Z=centre[(i+n-1)%n],l=Math.hypot(B[0]-Z[0],B[1]-Z[1]),tx=(B[0]-Z[0])/l,tz=(B[1]-Z[1])/l;return [A[0]+(B[0]-A[0])*t-tz*y,A[1]+(B[1]-A[1])*t+tx*y,tx,tz]}
 const look=Math.max(8,v*.55),me=place(lead,c.y+Math.sin(c.yaw)*v*.09),h=Math.atan2(me[3],me[2])+c.yaw,g=place(lead+look,at(road.line,lead+look)),dx=g[0]-me[0],dz=g[1]-me[1],f=dx*Math.cos(h)+dz*Math.sin(h),y=-dx*Math.sin(h)+dz*Math.cos(h)
 let goal=1e9;for(let d=0;d<Math.max(30,v*v/12);d+=4)goal=Math.min(goal,Math.sqrt((pace*at(road.speed,c.s+d))**2+2*5.5*Math.max(0,d-v*.2)))
 return {steer:2*y/(f*f+y*y)*(2.7+v*v*.0009)*1.12+.012*(at(road.line,c.s)-c.y)*Math.min(1,20/v),go:goal-c.v}
}
// The push from -1 to 1 that turns the wheel where it is wanted: what the tyres pull, a share for the way to go, and less while it moves fast.
export const mind={at:0,t:0,speed:0}
export function pushFor(m,c){if(c.time!==mind.t){mind.speed=(c.steering-mind.at)/Math.max(.025,c.time-mind.t);mind.at=c.steering;mind.t=c.time}return Math.max(-1,Math.min(1,(150*(m.steer-c.steering)-(c.pilot.wheel_pull||0))/20-.1*mind.speed))}
// Of the two keys and none, the one whose push will be nearest: this person knows how fast the own arms are (engine/hands.cpp).
export const press=(p,on,dt)=>!on?p*Math.exp(-dt/.2):p*on<0?p*Math.exp(-dt/.05)+on*dt*1.2:on*Math.min(1,Math.abs(p)+dt*(1.2+2*Math.abs(p)))
export function keysFor(m,c){const now=c.pilot.effort||0;const want=pushFor(m,c),on=[0,-1,1].map(o=>[Math.abs(press(now,o,.03)-want),o]).sort((a,b)=>a[0]-b[0])[0][1];return {ArrowRight:on>0,ArrowLeft:on<0,ArrowUp:m.go>.3,ArrowDown:m.go<-1.5}}
// How far the steering thumb is from the middle, and how high the others are on the pedals.
export function thumbsFor(m,c){const k=pushFor(m,c);let x=0;for(let a=0;a<=1;a+=.01)if(force(a)<=Math.abs(k))x=a;return {steer:Math.sign(k)*x,gas:m.go>.3?Math.min(1,.25+m.go/4):0,brake:m.go<-1.2?Math.min(.8,.15-m.go/9):0}}
