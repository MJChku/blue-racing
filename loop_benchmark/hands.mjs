// What a scripted person at the wheel does with eyes and hands. person.mjs and together.mjs hand these functions to the page as text,
// so each stands alone. `force` of race/controls.js has to be a global.
// Look ahead, turn towards the line, slow down for what is coming.
// How far the wheel has to go in a fast bend this person does not know. He compares what he steers with how hard the bend pushes, and trusts the last
// kilometre of bends more than the ones before: `more` is the angle beyond the way of the wheels, in rad per m/s2. He starts with a car that hardly asks for more.
// Before, the script used .0009 for ever, times 1.12 on everything. At 46 m/s that is half of what the car needs, and it ran wide in every fast bend.
// Laps by touch with the old formula at pace .70: dd92b2b 6 incidents and finished, at .72 (one run) wrecked at km 25.8; the car with soft rear springs wrecked twice at km 26.1.
// With this one, three runs each at .70: dd92b2b finished with 0, 0, 0 incidents, the car with soft rear springs with 0, 2, 2; at .75 both are wrecked in all three.
// By keys both finish at .70 and .75 without an incident. Both cars get the same code and numbers.
export function steerFor(c,road,centre,pace){
 const know=steerFor.know??=new Map(),m=know.get(c.id)??{s:c.s,push:0,wheel:0,seen:150,sum:.135};know.set(c.id,m)
 const way=Math.min(30,Math.max(0,c.s-m.s)),part=1-Math.exp(-way/12);m.s=c.s
 if(way>0&&c.v>8){
  m.push+=(c.roll-m.push)*part;m.wheel+=(c.steering-2.7*c.roll/(c.v*c.v)-m.wheel)*part      // both as they feel over some 12 m
  if(Math.abs(m.push)>2&&Math.abs(c.slip)<.1){const old=Math.exp(-way/1000);m.seen=m.seen*old+way*m.push*m.push;m.sum=m.sum*old+way*m.push*m.wheel}
 }
 const more=Math.min(.008,Math.max(0,m.sum/m.seen))
 const n=road.line.length,at=(l,s)=>{const p=((s/4)%n+n)%n,i=Math.floor(p),t=p-i;return l[i]*(1-t)+l[(i+1)%n]*t},v=Math.max(5,c.v),lead=c.s+v*.09
 const place=(s,y)=>{const p=((s/4)%n+n)%n,i=Math.floor(p),t=p-i,A=centre[i],B=centre[(i+1)%n],Z=centre[(i+n-1)%n],l=Math.hypot(B[0]-Z[0],B[1]-Z[1]),tx=(B[0]-Z[0])/l,tz=(B[1]-Z[1])/l;return [A[0]+(B[0]-A[0])*t-tz*y,A[1]+(B[1]-A[1])*t+tx*y,tx,tz]}
 const look=Math.max(8,v*.55),me=place(lead,c.y+Math.sin(c.yaw)*v*.09),h=Math.atan2(me[3],me[2])+c.yaw,g=place(lead+look,at(road.line,lead+look)),dx=g[0]-me[0],dz=g[1]-me[1],f=dx*Math.cos(h)+dz*Math.sin(h),y=-dx*Math.sin(h)+dz*Math.cos(h)
 let goal=1e9;for(let d=0;d<Math.max(30,v*v/12);d+=4)goal=Math.min(goal,Math.sqrt((pace*at(road.speed,c.s+d))**2+2*5.5*Math.max(0,d-v*.2)))
 return {steer:2*y/(f*f+y*y)*(2.7+v*v*more)+.012*(at(road.line,c.s)-c.y)*Math.min(1,20/v),go:goal-c.v}
}
// The hands in the engine stay on the wheel: a key turns it on, no key lets it come back. So this person presses towards the angle that they want,
// as soon as the pull to the side would be 1.5 m/s2 off.
export function keysFor(m,c){const e=m.steer-c.steering,v=Math.max(5,c.v),b=Math.min(.03,Math.max(.006,4*(1+v*v/900)/(v*v)));return {ArrowRight:e>b,ArrowLeft:e<-b,ArrowUp:m.go>.3,ArrowDown:m.go<-1.5}}
// How far the steering thumb is from the middle, and how high the others are on the pedals.
export function thumbsFor(m,c){const k=Math.max(-1,Math.min(1,(m.steer-c.steering)/.03));let x=0;for(let a=0;a<=1;a+=.01)if(force(a)<=Math.abs(k))x=a;return {steer:Math.sign(k)*x,gas:m.go>.3?Math.min(1,.25+m.go/4):0,brake:m.go<-1.2?Math.min(.8,.15-m.go/9):0}}
