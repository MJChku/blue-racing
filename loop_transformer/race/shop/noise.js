// The noise of work in the shop, sample by sample from masses, speeds, torques and materials. No recordings, and no sound has a name: a wheel nut that falls
// into a steel tray and a gearbox set down on wood are the same few lines with other numbers. SI units. Runs in the audio thread and in Node.
const TAU=Math.PI*2,{exp,sqrt,sin,min,max,abs,PI}=Math,clamp=(x,a,b)=>x<a?a:x>b?b:x
// Stiffness Pa, density kg/m3, share of the energy lost in each swing, share of its speed that a thing keeps when it bounces.
export const MATTER={steel:[2.0e11,7850,.0035,.55],alloy:[7.0e10,2700,.005,.5],titanium:[1.1e11,4430,.003,.55],carbon:[5.0e10,1550,.030,.35],plastic:[2.4e9,1150,.055,.4],rubber:[6.0e7,1150,.35,.30],
 wood:[1.0e10,680,.045,.32],concrete:[3.0e10,2400,.030,.4],card:[2.0e9,200,.18,.12],foam:[2.0e5,60,.6,.04],cloth:[1.0e5,300,.7,.02]}
// What things fall on: material, size of the piece that swings, its thickness, m.
export const PLACE={tray:['steel',.26,.0012],bench:['wood',.62,.045],trolley:['steel',.55,.0030],floor:['concrete',2.0,.18],mat:['rubber',.9,.010],shelf:['steel',.9,.0022],drawer:['foam',.5,.02]}
const BAR=[1,2.756,5.404,8.933,13.34],PLATE=[1,2.5,4,5,6.5,8.5,10,13,17,20,26,32,41,50,61,74]
class Random{constructor(s=1){this.s=s*2654435761>>>0||1}next(){let s=this.s;s^=s<<13;s^=s>>>17;s^=s<<5;this.s=s>>>0;return this.s/4294967296}get any(){return this.next()*2-1}}
class Band{constructor(sr,f,q){this.sr=sr;this.a=this.b=0;this.set(f,q)}set(f,q){const g=Math.tan(PI*clamp(f,10,this.sr*.45)/this.sr);this.k=1/q;this.g1=1/(1+g*(g+this.k));this.g2=g*this.g1;this.g3=g*this.g2}
 run(x){const c=x-this.b,v=this.g1*this.a+this.g2*c,w=this.b+this.g2*this.a+this.g3*c;this.a=2*v-this.a;this.b=2*w-this.b;this.low=w;this.high=x-this.k*v-w;return v*this.k}}

export class Workshop{
 constructor(sr=48000,seed=3){
  this.sr=sr;this.r=new Random(seed);this.ring=[];this.wait=[];this.t=0
  // The room: 15 by 12 by 4.6 m with hard walls. Sound comes back from four pairs of them and dies within a second.
  this.lines=[.0137,.0229,.0353,.0411].map(s=>({d:new Float32Array(s*sr|0),i:0,l:0}))
  this.on={};this.ear={gain:1,pan:0}}
 // Swings of a body: how high, how long and how loud each one is after a blow that lasts `touch` seconds.
 modes(matter,size,thick,many,blow,touch,pan,delay,damp=1){
  const [E,rho,loss]=MATTER[matter],c=sqrt(E/rho),f1=.92*c*thick/(size*size),sr=this.sr
  for(let i=0;i<many.length;i++){const f=f1*many[i]*(1+.03*this.r.any);if(f<24)continue;if(f>min(17500,sr*.44))break
   // A blow longer than half a swing hardly moves it.
   // Large slow waves on a small sheet only push the air to and fro and are hardly heard.
   const x=f*touch,q=(f*size/230)**2,a=blow*q/(1+q)/(1+4*x*x*x)/sqrt(1+i*.5)*(.55+.45*this.r.next()),tau=damp/(PI*f*(loss+.0025+1.4/(f*size+30)));if(a<2e-5)continue
   const k=exp(-1/(tau*sr)),w=TAU*f/sr;this.ring.push({a1:2*k*Math.cos(w),a2:-k*k,y1:0,y2:0,x:a*sin(w),wait:delay*sr|0,l:sqrt(.5-.5*pan),r:sqrt(.5+.5*pan),left:tau*sr*7|0})}
  if(this.ring.length>260)this.ring.splice(0,this.ring.length-260)}
 // Something of `mass` meets a place, or another body, with `speed`. It bounces until it lies.
 hit({mass=.1,speed=1,of='steel',on='bench',size=0,gain=1,pan=0,delay=0,still=false}={}){
  const A=MATTER[of]||MATTER.steel,[om,os,ot]=PLACE[on]||[on in MATTER?on:'steel',.3,.02],B=MATTER[om],L=size||2.6*Math.cbrt(mass/A[1]/.6),R=max(.0008,L*.12),E=1/(1/A[0]+1/B[0]),keep=min(A[3],B[3])*1.05
  let v=min(speed,12),t=delay,n=0
  while(v>.045&&n<(still?1:9)){const touch=max(1.5e-5,2.9*(mass*mass/(E*E*R*v))**.2),blow=gain*.62*(mass*v)**.42*(v/(v+.35));
   this.modes(of,L,L*.15,BAR,blow*.55,touch,pan,t,on==='foam'||on==='drawer'||on==='mat'?.12:.55);this.modes(om,os,ot,PLATE,blow*(om==='steel'?.60:.95),touch,pan,t,om==='steel'?.5+.5/(1+mass*3):1)
   if(mass*v>.02)this.wait.push({t:t*this.sr|0,n:.004*this.sr*(1+mass)**.4|0,g:blow*.22,f:clamp(.35/touch,150,9000),pan})
   // The thud of something heavy: it swings once or twice on its own soft face and on what it stands on.
   if(mass>.5){const f=clamp(.42/touch,52,420),k=exp(-f*.11*TAU/this.sr),w=TAU*f/this.sr;this.ring.push({a1:2*k*Math.cos(w),a2:-k*k,y1:0,y2:0,x:blow*.42*mass/(mass+5)*sin(w),wait:t*this.sr|0,l:sqrt(.5-.5*pan),r:sqrt(.5+.5*pan),left:this.sr*.35|0})}
   n++;t+=2*v/9.81*(.8+.35*this.r.next())+.004;v*=keep*(.75+.4*this.r.next())}}
 // The click of a torque wrench: a block tips under its spring and strikes the tube. What the spring gives up in a few degrees goes into the blow.
 click({torque=100,gain=1,pan=0}={}){const mass=.012+.0009*torque,speed=sqrt(2*torque*.012/max(.05,mass+.02));this.hit({mass,speed:min(speed,5.5),of:'steel',on:'steel',size:.05+.02*Math.cbrt(torque/10),gain:gain*1.05,pan,still:true});this.hit({mass:mass*.6,speed:speed*.4,of:'steel',on:'steel',size:.045,gain:gain*.6,pan,delay:.021,still:true})}
 step({mass=78,speed=.7,on='floor',gain=1,pan=0}={}){for(const [m,v,t,of] of [[mass*.09,speed,0,'rubber'],[mass*.05,speed*.6,.085+.05/max(.4,speed),'rubber']])this.hit({mass:m,speed:v,of,on,size:.11,gain:gain*.8,pan,delay:t,still:true});this.wait.push({t:this.sr*.03|0,n:this.sr*.07|0,g:.020*gain*speed,f:2600,pan})}
 // A drop that falls into oil or water of some depth: a small slap, then a bubble that rings (Minnaert: 3.26 over its radius).
 drop({mass=5e-5,height=.4,depth=.02,gain=1,pan=0}={}){const v=sqrt(2*9.81*height),r=.55*Math.cbrt(mass/900*.75/PI);this.wait.push({t:0,n:this.sr*.003|0,g:.05*gain*v,f:4200,pan});if(depth>.002){const f=3.26/r/ (1+.4*this.r.next()),k=exp(-1/(.016*this.sr)),w=TAU*f/this.sr;this.ring.push({a1:2*k*Math.cos(w),a2:-k*k,y1:0,y2:0,x:.09*gain*sin(w)*min(1,v/2),wait:this.sr*.012|0,l:.7,r:.7,left:this.sr*.12|0})}}
 // Things that go on until they are given a speed of 0. A state holds its values; they are followed smoothly.
 set(kind,o){const s=this.on[kind]||(this.on[kind]={v:{},to:{},p:0,q:0,e:0,pan:0,gain:1});Object.assign(s.to,o);s.pan=o.pan??s.pan;s.gain=o.gain??s.gain;s.live=true}
 follow(s,k,by=.004){const a=s.v[k]??0,b=s.to[k]??0;return s.v[k]=a+(b-a)*by}
 // One block of `n` samples into two arrays.
 run(L,R,n=L.length){
  const {sr,on}=this;L.fill(0);R.fill(0);const r=this.r
  for(const kind in on){const s=on[kind];if(!s.live)continue;const l=sqrt(.5-.5*s.pan)*s.gain,q=sqrt(.5+.5*s.pan)*s.gain;let loud=0
   for(let i=0;i<n;i++){let x=0
    if(kind==='ratchet'){                                   // speed rad/s, teeth, torque N m on the way: the pawl drops into the next tooth
     const v=abs(this.follow(s,'speed',.02));s.p+=v*(s.to.teeth||72)/TAU/sr;loud=max(loud,v);if(s.p>=1){s.p-=1;const hard=.5+.5*r.next();this.hit({mass:.004,speed:(.75+.35*min(1,v/6))*hard,of:'steel',on:'steel',size:.030,gain:.85*s.gain,pan:s.pan,delay:i/sr,still:true})}
    }else if(kind==='screw'){                               // speed rad/s, torque N m that it resists with: it sticks, winds up the tool and slips
     const v=abs(this.follow(s,'speed',.01)),T=abs(this.follow(s,'torque',.01));loud=max(loud,v*T>.02?1:0);const slip=(.035+.05*s.e)*T,stiff=60+26*T;s.p+=v*stiff/sr;if(v>.004&&T>4&&s.p>slip){s.p=0;s.e=r.next();const j=slip*slip/stiff;this.hit({mass:.02+.0012*T,speed:min(2.4,sqrt(2*j/(.02+.0012*T))),of:'steel',on:'steel',size:.09+.03*Math.cbrt(T/30),gain:.55*s.gain,pan:s.pan,delay:i/sr,still:true})}
     // Metal that rubs all the time, louder with load.
     s.f||=new Band(sr,1600,1.2);if(!(i&63))s.f.set(700+700*min(4,v),1.2);x=s.f.run(r.any)*.05*min(1,sqrt(T)/14+.02)*min(1,v*.7)
    }else if(kind==='gun'){                                 // speed of the spindle rad/s, blows a second, torque of a blow
     const v=abs(this.follow(s,'speed',.0004)),b=this.follow(s,'blows',.002),T=s.to.torque||0;loud=max(loud,v+b);s.p+=v*16/TAU/sr;s.q+=v*16*7/TAU/sr;const a=min(1,v/160);
     x=a*(.030*sin(TAU*s.p)+.018*sin(TAU*2*s.p+.5)+.020*sin(TAU*s.q)*(1+.3*sin(TAU*s.p/16)))+a*a*.020*r.any
     s.e+=b/sr;if(s.e>=1){s.e-=1;const m=.28,w=min(7,sqrt(2*T*.05/m));this.hit({mass:m,speed:w*(.85+.3*r.next()),of:'steel',on:'steel',size:.13,gain:.62*s.gain,pan:s.pan,delay:i/sr,still:true});this.hit({mass:.05,speed:w*.6,of:'steel',on:'steel',size:.055,gain:.42*s.gain,pan:s.pan,delay:i/sr+.0006,still:true})}
    }else if(kind==='lift'){                                // speed of the arms m/s, load N: a motor on 50 Hz, a belt, a long screw and the hum of the posts
     const v=abs(this.follow(s,'speed',.00012)),N=this.follow(s,'load',.0003),a=min(1,v/.02),pull=.35+.65*min(1,N/16000);loud=max(loud,a);s.p+=(49.2-1.6*pull)/sr*a;const p=TAU*s.p;s.f||=new Band(sr,420,.7);s.g||=new Band(sr,2100,3)
     x=a*(.040*pull*sin(2*p)+.022*sin(4*p+.4)+.012*pull*sin(6*p)+.015*sin(p*.485*23)+.009*pull*sin(p*.485*46+1)+s.f.run(r.any)*.045+s.g.run(r.any)*.016*(.6+.4*sin(p*.121)))
    }else if(kind==='spray'){                               // flow kg/s through a nozzle of 0.5 mm: a jet, bright, with small gusts
     const m=this.follow(s,'flow',.0012);loud=max(loud,m*300);s.f||=new Band(sr,6200,.6);s.g||=new Band(sr,1300,.8);const g=r.any;s.e+=(r.any-s.e)*.0009;x=min(1,m*400)*(s.f.run(g)*.17+s.g.run(g)*.045)*(1+2.5*s.e)
    }else if(kind==='rag'){                                 // speed m/s and force N of cloth over a surface
     const v=abs(this.follow(s,'speed',.003)),N=this.follow(s,'force',.003);loud=max(loud,v);s.f||=new Band(sr,2000,.6);if(!(i&63))s.f.set(700+2600*min(1.6,v),.55);x=s.f.run(r.any)*.10*min(1,v)*sqrt(max(0,N)/20)*(.75+.5*sin(s.p+=v*220/sr))}
    L[i]+=x*l;R[i]+=x*q}
   if(loud<.0005&&!(s.to.speed||s.to.flow||s.to.blows))s.live=false}
  for(let k=this.wait.length-1;k>=0;k--){const w=this.wait[k];w.b||=new Band(sr,w.f,.7);const l=sqrt(.5-.5*w.pan)*w.g,q=sqrt(.5+.5*w.pan)*w.g;for(let i=0;i<n;i++){if(w.t>0){w.t--;continue}const e=(w.i=(w.i||0)+1)/w.n;if(e>5)break;const x=w.b.run(r.any)*exp(-e*1.6)*min(1,w.i/6);L[i]+=x*l;R[i]+=x*q}if(w.i>w.n*5)this.wait.splice(k,1)}
  for(let k=this.ring.length-1;k>=0;k--){const m=this.ring[k];let {y1,y2}=m;const {a1,a2,l,r:q}=m;for(let i=0;i<n;i++){if(m.wait>0){m.wait--;continue}const y=a1*y1+a2*y2+m.x;m.x=0;y2=y1;y1=y;L[i]+=y*l;R[i]+=y*q;m.left--}m.y1=y1;m.y2=y2;if(m.left<=0)this.ring.splice(k,1)}
  for(let i=0;i<n;i++){                                     // what the walls send back
   const x=(L[i]+R[i])*.5,[a,b,c,d]=this.lines.map(o=>o.d[o.i]),h=(a+b+c+d)*.5,o=[a,b,c,d];for(let k=0;k<4;k++){const e=this.lines[k],y=(o[k]-h)*.90;e.l+=(y-e.l)*.55;e.d[e.i]=e.l+x*.5;e.i=(e.i+1)%e.d.length}
   const l=L[i]+(a-c)*.20+b*.08,q=R[i]+(b-d)*.20+a*.08;L[i]=l/(1+.4*abs(l));R[i]=q/(1+.4*abs(q))}
  this.t+=n/sr}
 get quiet(){return !this.ring.length&&!this.wait.length&&!Object.values(this.on).some(s=>s.live)}
}
