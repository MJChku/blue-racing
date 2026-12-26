export const TAU=Math.PI*2,length=20832
let course
export function setCircuit(data){course=data}
export function curve(s){
 const p=((s%length)+length)%length/4,i=Math.floor(p)
 return course.curve[i]*(1-p+i)+course.curve[(i+1)%course.curve.length]*(p-i)
}
const noise=i=>{let v=Math.sin(i*127.1+311.7)*43758.5453;return v-Math.floor(v)}
export function scene(canvas,mini,road=curve){
 const c=canvas.getContext('2d',{willReadFrequently:true}),m=mini.getContext('2d')
 const rect=(x,y,w,h,color)=>{c.fillStyle=color;c.fillRect(x,y,w,h)}
 function poly(color,...pts){
   c.fillStyle=color;c.beginPath();c.moveTo(pts[0],pts[1])
   for(let i=2;i<pts.length;i+=2)c.lineTo(pts[i],pts[i+1])
   c.closePath();c.fill()
 }
 function line(color,w,...pts){
   c.beginPath();c.moveTo(...pts.slice(0,2))
   for(let i=2;i<pts.length;i+=2)c.lineTo(pts[i],pts[i+1])
   c.lineWidth=w;c.strokeStyle=color;c.stroke()
 }
 function grad(x,y,u,v,...colors){
  const g=c.createLinearGradient(x,y,u,v)
  colors.forEach((col,i)=>g.addColorStop(i/(colors.length-1),col))
  return g
 }
 function box(x,y,w,h,r,color){c.fillStyle=color;c.beginPath();c.roundRect(x,y,w,h,r);c.fill()}
 function label(text,x,y,size,color){c.font='italic 900 '+size+'px Helvetica,Arial';c.textAlign='center';c.fillStyle=color;c.fillText(text,x,y)}
 function pine(x,y,h,l){
  rect(x-h*.016,y-h*.36,h*.032,h*.36,'#443d36')
  for(let j=0;j<4;j++){
   let r=h*(.21-j*.028),b=y-h*(.11+j*.17)
   poly(l,x-r,b,x,b-h*.4,x+r,b,x,b-h*.036)
   poly('#b8d79332',x-r,b,x,b-h*.4,x-r*.4,b-h*.06)
  }
 }
 const back=document.createElement('canvas');back.width=2160;back.height=400
 const horizon=292
 rect(0,0,1280,315,grad(0,0,0,298,'#488bd0','#8bc8ee','#ffedcf'))
 let sun=c.createRadialGradient(885,120,4,885,120,345)
 sun.addColorStop(0,'#fffbea');sun.addColorStop(.16,'#ffefd294');sun.addColorStop(1,'#ffdeac00');rect(0,0,1280,292,sun)
 for(let i=0;i<80;i++){
  let x=noise(i)*1360,y=noise(i+92)*135
  c.fillStyle='#fffdf338';c.beginPath();c.ellipse(x,y,8+noise(i+8)*115,1+noise(i+10)*6,-.08,0,TAU);c.fill()
 }
 for(let l=0;l<3;l++){
  const heights=[]
  for(let i=0;i<120;i++){
   let x=i*12
   let y=195+31*l+32*Math.sin(i*.12+l*5)-23*Math.sin(i*.28+l)+12*Math.sin(i*.75)+noise(i)*15
   heights.push(y)
   if(i===0)continue
   const a=heights[i-1]
   poly(['#839eba','#546f8b','#385770'][l],x-13,a,x,y,x,315,x-13,315)
   poly(['#afbed0','#70859b','#547182'][l],x-12,a,x,y,x-50,278)

  }
 }
 for(let i=0;i<440;i++)pine(i*3,302,20+noise(i+64)*55+25*Math.cos(.06*i),'#274944')
 back.getContext('2d').drawImage(canvas,0,0)
 const texture=document.createElement('canvas');texture.width=512;texture.height=512
 const tx=texture.getContext('2d')
 for(let i=0;i<34000;i++){
  tx.fillStyle=i%2?'#ffffff14':'#0000001f'
  tx.fillRect(noise(i)*512,noise(i+1)*512,noise(i+21)*2,1.4)
 }
 const grain=c.createPattern(texture,'repeat')
 const map=course?.path||[[0,0],[1,1]]
 let xs=map.map(p=>p[0]),ys=map.map(p=>p[1])
 const fit=(v,list,size)=>15+(size-30)*(v-Math.min(...list))/(Math.max(...list)-Math.min(...list))
 const trail=map.map(([x,y])=>[fit(x,xs,340),fit(y,ys,212)])
 function drawMap(s,cars){
  m.clearRect(0,0,340,212);m.lineJoin='round';m.beginPath()
  trail.forEach(p=>m.lineTo(...p));m.closePath();m.lineWidth=13;m.strokeStyle='#0b1421cf';m.stroke()
  m.lineWidth=5;m.strokeStyle='#eff6ff';m.stroke()
  const dot=s=>trail[Math.floor((((s%length)+length)%length)/length*trail.length)]
  for(const a of cars){m.beginPath();m.arc(...dot(a.s),6,0,TAU);m.fillStyle=a.color;m.fill()}
  let point=dot(s)
  m.beginPath();m.arc(...point,10,0,TAU);m.fillStyle='#ceff36';m.fill();m.lineWidth=4;m.strokeStyle='#111';m.stroke()
 }
 function rival(car,z,x){
  const k=705/z
  c.save();c.translate(x,horizon+1.72*k);c.scale(k/100,k/100)
  box(-113,-20,226,31,12,'#0e1116a8')
  for(let d of [-1,1]){
   box(d*80-23,-78,46,78,10,'#111319')
   rect(d*76,-68,4,58,'#303038')
   rect(d*44,-94,6,65,'#171a1c')
  }
  poly(car.color,-90,-18,-73,-66,-31,-76,-17,-103,17,-103,31,-76,73,-66,90,-18)
  box(-85,-35,170,35,6,'#191c20');box(-104,-104,208,25,4,'#181c26')
  rect(-101,-102,202,5,car.color)
  for(let d of [-1,1])rect(d*66-14,-56,28,11,car.brake>.1?'#ff2711':'#8c1d26')
  rect(-9,-30,18,13,'#ff472b')
  label(car.name.slice(0,9),0,-81,18,'white');c.restore()
 }
 function cockpit(car){
  for(const side of [-1,1]){
   c.save();c.translate(640,0);c.scale(side,1)
   line('#0b0d12',22,62,661,360,513);line('#626b72',3,64,651,358,503)
   line('#101319',28,73,675,385,606)
   line('#101216',14,88,617,307,567)
   c.save();c.translate(372,564);c.rotate(car.steering*side*.55)
   box(-108,-129,203,332,66,grad(-108,0,95,0,'#0a0e14','#252d37','#343d47','#222831','#0a1018'))
   for(let i=0;i<95;i++)rect(-83+noise(i)*150,-105+noise(i+22)*256,2,12,'#ffffff07')
   for(let x of [-77,-62,61,76])rect(x,-104,3,255,'#0d11163d')
   box(-112,-89,16,206,8,'#101218');rect(-104,-70,4,147,'#ed4931')
   c.restore()
   poly('#0c1015',210,717,374,660,640,568,640,720)
   poly(grad(0,588,0,713,'#92ac32','#e2ff63','#92b523'),240,720,640,580,640,612,454,720)
   line('#0d1017',10,188,638,448,544,522,418)
   c.translate(531,399)
   box(-70,-19,143,55,18,'#0f1519')
   box(-67,-22,140,45,15,'#d1fb4c')
   box(-58,-16,117,36,10,grad(0,-16,0,18,'#6193b4','#c4ddf1','#50624d','#464851'))
   c.restore()
  }
  poly(grad(500,0,770,0,'#4a6125','#cff355','#eafd86','#809b26'),449,720,607,463,673,463,831,720)
  poly('#272f32',570,720,629,464,651,464,710,720)
  label('07',640,538,32,'#f8ffe6')
  c.save();c.translate(640,724);c.rotate(car.steering*2.7)
  box(-267,-120,534,229,76,'#090c0e')
  box(-217,-126,434,201,48,'#1d242a')
  box(-160,-117,320,200,29,'#0a1017')
  for(let i=0;i<19;i++){
   let x=i*14-128
   box(x,-109,9,6,3,i/19<car.rpm?(i<10?'#84ff40':i<15?'#ff5646':'#66bfff'):'#273639')
  }
  box(-104,-90,208,117,10,'#192632')
  label(car.gear,0,-21,66,'#f2f6ff')
  label(Math.round(car.v*3.6),-63,-56,20,'#cbf945');label('KPH',-63,-32,12,'#d6ebff')
  label('07',64,-53,22,'#5cc7fa')
  for(let s of [-1,1]){
   for(let i=0;i<3;i++)box(s*174-10,-85+i*33,20,20,10,['#e44740','#6fc3fe','#c7fa46'][i])
   box(s*237-42,-100,84,178,38,'#141a22');line('#d3fc59',9,s*218,-89,s*257,-62,s*265,19)
  }
  c.restore()
 }
 return function draw(car){
  c.drawImage(back,0,0)
  rect(0,horizon,1280,430,'#739544')
  const pts=[],offset=car.s%2
  let x=-car.y,yaw=-car.yaw
  for(let i=0;i<=95;i++){
   let z=2*(i+1)-offset
   const ds=i?2:z,turn=road(car.s+z-ds/2)
   x+=ds*(yaw+turn*ds/2);yaw+=turn*ds
   let scale=705/z
   pts.push({x:640+x*scale,y:horizon+1.72*scale,k:scale,ix:Math.floor(car.s/2)+i})
  }
  for(let i=pts.length-2;i>=0;i--){
   const a=pts[i],b=pts[i+1]
   function band(lo,hi,col){
    poly(col,a.x+a.k*lo,a.y+1,b.x+b.k*lo,b.y-.6,b.x+b.k*hi,b.y-.6,a.x+a.k*hi,a.y+1)
   }
   band(-120,120,a.ix%4<2?'#779744':'#82a24b')
   band(-6,6,['#55585b','#54575a','#545659','#54575a'][a.ix%4])
   for(const side of [-1,1]){
    const strip=(l,r,col)=>band(l*side,r*side,col)
    strip(6.6,8.5,'#478b75');strip(5.92,6.65,a.ix%4<2?'#f35542':'#ffefdf')
    strip(5.74,5.92,'#b5faff');strip(4.8,5.55,'#1c263122')
    strip(1.1,2,'#14172013')
   }
  }
  c.save();c.translate(0,(car.s*13)%512)
  rect(0,300-(car.s*13)%512,1280,440,grain);c.restore()
  for(let i=pts.length-2;i>=0;i--){
   const a=pts[i],b=pts[i+1]
   for(let side of [-1,1]){
    let k=a.k,u=a.x+side*k*10,v=b.x+side*b.k*10
    if(a.ix%2===0)pine(a.x+side*k*(14+noise(a.ix)*12),a.y,k*(6+noise(a.ix+11)*10),'#183f36')
    if(a.ix%3===0){
     line('#59626b',Math.max(1,k*.06),u,a.y,u,a.y-3.5*k)
     if(a.ix%12===0){
      poly(a.ix%24?'#cefa49':'#191e22',u,a.y-3*k,u+side*k*.62,a.y-3.2*k,u+side*k*.56,a.y-6.2*k,u,a.y-6.5*k)
     }
    }
    for(let h of [1.3,2.3,3.4])line('#53575b99',1,u,a.y-k*h,v,b.y-b.k*h)
    poly(a.ix%16<8?'#c0c8c9':'#a6afb7',u,a.y,v,b.y,v,b.y-b.k,u,a.y-k)
    line('#5a636d',Math.max(1,k*.09),u,a.y-.4*k,v,b.y-.4*b.k)
    if(a.ix%50===0){
     rect(u-k*.6,a.y-2.45*k,1.2*k,1.1*k,'white')
     label(String(50+(a.ix%150)),u,a.y-1.65*k,k*.6,'#1b2229')
    }
   }
   if(a.ix%135===35 && a.k<115){
    let k=a.k
    for(let s of [-1,1])rect(a.x+s*k*9,a.y-7*k,k*.38,7*k,'#202b32')
    rect(a.x-9.5*k,a.y-8*k,k*19,k*2.35,'#171d24')
    rect(a.x-9.5*k,a.y-5.75*k,k*19,k*.12,'#ccfa48')
    label('///   SLIPSTREAM',a.x,a.y-6.36*k,k*1.24,'#dcff6a')
   }
  }
  const cars=car.others||[]
  for(const b of cars.slice().sort((a,b)=>b.s-a.s)){
   const z=b.s-car.s
   if(z<1.2||z>182)continue
   const i=Math.max(0,Math.floor((z+offset)/2)-1),a=pts[i],q=pts[i+1]
   const ratio=(z+offset)/2-1-i
   rival(b,z,a.x+(q.x-a.x)*ratio+705*b.y/z)
  }
  cockpit(car);drawMap(car.s,cars)
 }
}
