// Sound sources, computed sample by sample. sound.js sends the state of each car; nothing is recorded or downloaded.
const TAU=Math.PI*2,sr=sampleRate
const clamp=(x,a,b)=>x<a?a:x>b?b:x,step=(a,b,x)=>{const t=clamp((x-a)/(b-a),0,1);return t*t*(3-2*t)}
import {FIELDS} from './sound.js'
export {FIELDS}
const F=Object.fromEntries(FIELDS.map((k,i)=>[k,i]))
const N=4096,SINE=new Float32Array(N+1),BLOW=new Float32Array(N+1)
for(let i=0;i<=N;i++){
 const x=i/N;SINE[i]=Math.sin(x*TAU)
 // Exhaust flow over one 720 degree cycle: a sharp blowdown as the valve opens, then the piston pushes the rest out.
 const a=x/.045,b=(x-.05)/.24
 BLOW[i]=(x<.3?a*a*Math.exp(2*(1-a)):0)+(b>0&&b<1?.34*Math.sin(Math.PI*b)**2:0)
}
const wave=(t,p)=>{const x=(p-Math.floor(p))*N,i=x|0;return t[i]+(t[i+1]-t[i])*(x-i)}

class Random{   // fast and repeatable
 constructor(seed){this.s=(seed*2654435761>>>0)||1}
 next(){let s=this.s;s^=s<<13;s^=s>>>17;s^=s<<5;this.s=s>>>0;return this.s/4294967296}
 noise(){return this.next()*2-1}
}
class Band{     // state variable filter: low, band and high outputs
 constructor(f=1000,q=1){this.a=this.b=0;this.low=this.band=this.high=0;this.set(f,q)}
 set(f,q){const g=Math.tan(Math.PI*clamp(f,10,sr*.45)/sr);this.k=1/q;this.g1=1/(1+g*(g+this.k));this.g2=g*this.g1;this.g3=g*this.g2}
 run(x){
  const c=x-this.b,v1=this.g1*this.a+this.g2*c,v2=this.b+this.g2*this.a+this.g3*c
  this.a=2*v1-this.a;this.b=2*v2-this.b;this.low=v2;this.band=v1*this.k;this.high=x-this.k*v1-v2;return this.band
 }
}
class Pipe{     // a tube with one open end: the wave returns inverted and duller
 constructor(seconds,back,dull){this.n=Math.max(2,seconds*sr);this.d=new Float32Array(Math.ceil(this.n)+4);this.i=0;this.back=back;this.dull=dull;this.l=0}
 run(x){
  const L=this.d.length;let r=this.i-this.n;if(r<0)r+=L
  const j=r|0,f=r-j,y=this.d[j]*(1-f)+this.d[(j+1)%L]*f
  this.l+=(y-this.l)*this.dull
  const s=x-this.back*this.l;this.d[this.i]=Math.abs(s)<1e-15?0:s;this.i=(this.i+1)%L;return s
 }
}

// Standard flat-plane V8, four evenly spaced firings per crank revolution.
const CYLINDERS=8
const RATIOS=[3.08,2.19,1.63,1.29,1.03,.84,.69],FINAL=5.14,RADIUS=.343
export class Voice{
 constructor(seed=1,rival=false){
  const r=this.r=new Random(seed+7),vary=1+(r.next()-.5)*.07;this.rival=rival
  this.p=new Float32Array(FIELDS.length);this.t=new Float32Array(FIELDS.length);this.fresh=true
  this.phase=r.next();this.amp=new Float32Array(CYLINDERS).fill(.1);this.was=new Float64Array(CYLINDERS)   // as exact as the phase: a rounded one makes a dead engine fire at every sample
  this.even=Float32Array.from({length:CYLINDERS},()=>1+(r.next()-.5)*.13);this.lag=Float32Array.from({length:CYLINDERS},()=>(r.next()-.5)*.0024)
  this.pipes=[new Pipe(.0031*vary,.42,.36),new Pipe(.0037*vary,.42,.36)];this.tail=new Pipe(.0021*vary,.35,.5)
  this.mufflers=[new Band(1500,.6),new Band(1650,.6)];this.throat=new Band(250*vary,.7);this.steady=0
  this.intake=new Band(290,2.2);this.hiss=new Band(1700,.8);this.whoosh=new Band(2300,.9);this.steam=new Band(5200,.6)
  this.spool=this.valve=this.flutter=this.whistle=this.gearA=this.gearB=this.shift=this.lastGear=this.pop=this.lastGas=this.bark=this.snap=this.snapA=this.snapB=0;this.popFilter=new Band(900,.8)
  this.roll=[new Band(150,.7),new Band(150,.7)];this.tread=[new Band(900,.8),new Band(900,.8)];this.wind=[new Band(500,.5),new Band(560,.5)];this.gust=0
  this.scrub=[0,1,2,3].map(()=>new Band(1300,.7));this.howl=[0,1,2,3].map(()=>new Band(800,5))
  this.grip=new Float32Array(4);this.full=new Float32Array(4);this.sing=new Float32Array(4);this.drift=new Float32Array(4)
  this.hose=[new Band(3600,.45),new Band(4100,.45)];this.rib=0;this.stone=[new Band(2600,3),new Band(3100,3)];this.stoneE=[0,0]
  this.rail=[410,730,1210,1990,3260].map(f=>new Band(f,11));this.grind=new Band(1500,.8);this.catch=0
  this.strike=[0,1,2].map(()=>[new Band(900,9),new Band(2100,12)]);this.struck=[0,0,0];this.wait=[0,0,0];this.heavy=[0,0,0];this.squeak=this.disc=0
  this.turn=new Float32Array(4);this.knock=this.knockT=this.lastStop=this.flap=this.flapped=this.valves=0;this.flank=[new Band(140,.7),new Band(150,.7)]
 }
 set(values){this.t.set(values);if(this.fresh){this.p.set(values);this.fresh=false}}
 // out: exhaust, engine bay (intake, turbo, gears, brakes), road left, road right
 render(out,n){
  const {p,t,r}=this,fast=1-Math.exp(-1/(.016*sr)),[A,B,L,R]=out,rival=this.rival,block=n/sr
  // Once per block.
  const speed=t[F.v],vn=speed/70,moving=Math.min(1,speed/12),gear=clamp(Math.round(t[F.gear]),1,7)
  if(gear!==this.lastGear){if(this.lastGear&&speed>3){this.shift=.085;if(gear>this.lastGear)this.bark=t[F.gas]}this.lastGear=gear}
  // The switch of a shift paddle, at the end of its stroke: a snap of its magnet in the carbon of the wheel.
  if(t[F.click]!==this.clicked){if(this.clicked!==undefined&&!rival)this.snap=1;this.clicked=t[F.click]}
  const load=t[F.gas],lift=this.lastGas-load;this.lastGas+=(load-this.lastGas)*Math.min(1,block/.09)
  const goal=t[F.boost]>=0?clamp(t[F.boost],0,1.4):load*step(1800,5200,t[F.rpm])
  this.spool+=(goal*t[F.on]-this.spool)*Math.min(1,block/(goal>this.spool?.42:.22))
  if(lift>.35&&this.spool>.35&&this.valve<.05)this.valve=this.spool
  this.valve*=Math.exp(-block/.17)
  for(let c=0;c<2;c++){this.hose[c].set(2100+speed*38+300*c,.45);this.roll[c].set(70+speed*2.3,.7);this.tread[c].set(520+speed*9,.9);this.wind[c].set(260+speed*(9+c),.55)}
  this.hiss.set(1200+2600*this.spool,.8);this.whoosh.set(3400-1700*(1-this.valve),1);this.intake.set(210+t[F.rpm]*.022,2.4);this.grind.set(700+speed*42,.7)
  // A bump stop knocks once when its load rises.
  if(t[F.stop]>this.lastStop+.06){this.knock=Math.min(1.5,t[F.stop]);this.knockT=0}this.lastStop=t[F.stop]
  this.flap=clamp(this.flap*.9+r.noise()*.42,-1.6,1.6)
  this.gust=clamp(this.gust*.99+r.noise()*.05,-.6,.6)
  const overrun=t[F.on]*step(3200,5200,t[F.rpm])*(1-step(.02,.16,load))*step(4,14,speed),miss=t[F.miss],limit=t[F.limit]||9000
  const mesh=RATIOS[gear-1]*FINAL
  if(p[F.rpm]<80)for(let c=0;c<CYLINDERS;c++)this.amp[c]*=.93   // a stopped engine holds no pressure
  // Rubber by wheel. Near the limit it scrubs, then sings as it sticks and slips, then tears into a rough, lower roar.
  const tone=this.tone||=new Float32Array(4),rough=this.rough||=new Float32Array(4),pitch=this.pitch||=new Float32Array(4),wantA=this.wantA||=new Float32Array(4),wantB=this.wantB||=new Float32Array(4)
  for(let i=0;i<4;i++){
   const slip=t[F.slip0+i],slide=Math.max(0,t[F.slide0+i]),T=t[F.temp0+i]||85,press=Math.sqrt(clamp(t[F.load0+i],0,2.5))*(1-t[F.grass])*step(.2,2.5,slide+speed*.12)
   const hot=step(105,135,T)
   wantA[i]=step(.72,1.15,slip)*(1-.35*step(1.5,3,slip))*press*(1-.45*t[F.wet])
   wantB[i]=step(.95,1.55,slip)*press*(1-.55*(1-step(40,70,T)))*(1-.8*t[F.wet])   // a wet tyre slides without singing
   rough[i]=clamp(step(1.4,4,slip)+.35*hot+.2*step(5,16,slide),0,1)
   this.drift[i]=clamp(this.drift[i]*.985+r.noise()*.07,-1,1)
   // Faster sliding raises the pitch; load and heat lower it.
   pitch[i]=(560+70*(i>1?0:1)+34*(i&1)+250*(1-Math.exp(-slide/5)))*(1.12-.13*press)*(1-.16*hot)*(1+.05*this.drift[i])
   this.howl[i].set(pitch[i]*1.02,5-3*rough[i]);this.scrub[i].set(620+slide*70+speed*5,.75)
  }
  for(let k=0;k<n;k++){
   for(let i=0;i<p.length;i++)p[i]+=(t[i]-p[i])*fast
   const rpm=Math.max(0,p[F.rpm]),v=Math.max(0,p[F.v]),on=p[F.on]
   if(this.shift>0)this.shift-=1/sr
   const gas=this.shift>0?0:p[F.gas],charge=on*(.10+.10*step(2500,900,rpm)+.86*gas*(.62+.38*this.spool))
   // --- engine
   this.phase+=rpm/120/sr;if(this.phase>=1)this.phase-=1
   let left=0,right=0,suck=0
   for(let c=0;c<CYLINDERS;c++){
    let x=this.phase+c/CYLINDERS+this.lag[c];x-=Math.floor(x)
    if(x<this.was[c]){   // this cylinder fires
     const limited=rpm>limit-60&&gas>.3&&r.next()<.55,dead=miss>.01&&r.next()<miss
     this.amp[c]=charge*this.even[c]*(1+r.noise()*(.05+.16*step(2200,800,rpm)))*(limited||dead?.04:1)
     if((overrun>.2&&r.next()<overrun*.075)||((limited||dead)&&r.next()<.4)||(this.bark>.5&&this.shift>0&&r.next()<.35))this.pop=Math.min(1.6,this.pop+.5+.6*r.next())
     if(this.shift<=0)this.bark=0
    }
    this.was[c]=x
    const y=wave(BLOW,x)*this.amp[c];if(c&1)right+=y;else left+=y
    if(!rival)suck+=wave(BLOW,x+.5)*this.amp[c]
   }
   const n1=r.noise(),n2=r.noise(),flow=left+right
   this.pop*=.9984;const crack=this.pop>.002?this.popFilter.run(n1*this.pop*this.pop)*1.7:0
   left=this.pipes[0].run(left*(1+.22*n1)+crack);right=this.pipes[1].run(right*(1+.22*n2)+crack*.8)
   this.mufflers[0].run(left);this.mufflers[1].run(right)
   let ex=(this.mufflers[0].low+this.mufflers[1].low)*.9+(left+right)*.16
   ex+=this.throat.run(ex)*.35;ex=this.tail.run(ex)
   // The outlet radiates the change of flow, so the steady part is removed.
   this.steady+=(ex-this.steady)*(TAU*38/sr);ex-=this.steady
   A[k]+=Math.tanh(ex*1.15)*(.26+.62*Math.min(1,rpm/8500))
   if(!rival){
    // --- engine bay
    let m=this.intake.run((suck-.25*on)*(1+.8*n2)*(.15+gas))*1.1
    m+=this.hiss.run(n1)*(.05*this.spool*this.spool*on)
    this.whistle+=Math.min(5200+8200*this.spool,sr*.42)/sr;this.whistle-=Math.floor(this.whistle)
    m+=wave(SINE,this.whistle)*.022*this.spool*this.spool*on
    if(this.valve>.003){this.flutter+=31/sr;m+=this.whoosh.run(n2)*this.valve*this.valve*(.62+.38*wave(SINE,this.flutter))*.55}
    const wheel=v/RADIUS/TAU,f1=Math.min(wheel*FINAL*13,sr*.4),f2=Math.min(wheel*mesh*19,sr*.4),whine=Math.min(1,v/30)*(.3+.7*Math.abs(gas-.15))
    this.gearA+=f1/sr;this.gearA-=Math.floor(this.gearA);this.gearB+=f2/sr;this.gearB-=Math.floor(this.gearB)
    m+=(wave(SINE,this.gearA)*.030+wave(SINE,this.gearB)*.022+wave(SINE,this.gearB*2)*.008)*whine
    // Low firing orders reach the body through the engine mounts.
    m+=(wave(SINE,this.phase*4)*.10+wave(SINE,this.phase*8+.2)*.055+wave(SINE,this.phase*12+.4)*.03)*on*(.3+.7*charge)
    if(this.snap>.002){this.snapA+=2650/sr;this.snapB+=4300/sr;m+=this.snap*(wave(SINE,this.snapA)*.10+wave(SINE,this.snapB)*.07+n2*.10*this.snap);this.snap*=Math.exp(-1/(.0045*sr))}
    if(this.shift>.07)m+=n1*.22*(this.shift-.07)/.015
    m+=n2*flow*.02
    // Brake pads: a rub that follows the disc, and a squeal near standstill.
    const press=p[F.brake]*Math.min(1,v/3);this.disc+=wheel/sr;this.disc-=Math.floor(this.disc)
    this.squeak+=(2350+60*this.drift[0])/sr;this.squeak-=Math.floor(this.squeak)
    m+=press*(n1*.016*(1+.5*wave(SINE,this.disc))+wave(SINE,this.squeak)*.03*step(13,4,v)*step(.12,.4,p[F.brake]))
    if(p[F.steam]>.005)m+=this.steam.run(n2*(1+.4*this.gust))*p[F.steam]*.16
    B[k]+=Math.tanh(m)
   }
   // --- road, left and right
   const soft=p[F.grass],kerb=p[F.kerb],scrape=p[F.scrape]
   let l=0,rr=0
   if(v>.15||scrape>.01){
    const ground=(.02+.15*vn*vn+.05*vn)*moving*(1-soft*.5)
    this.roll[0].run(n1);this.roll[1].run(n2)
    l+=this.roll[0].low*ground*2.6+this.tread[0].run(n1)*ground*.5*(1-soft);rr+=this.roll[1].low*ground*2.6+this.tread[1].run(n2)*ground*.5*(1-soft)
    const wet=p[F.wet];if(wet>.01){   // water torn off the tread hisses, and drums under the floor
     const h=wet*moving*(1-.6*soft)*(.05+.30*vn),d=wet*moving*vn*.5;l+=this.hose[0].run(n2)*h*.62+this.roll[0].band*d;rr+=this.hose[1].run(n1)*h*.62+this.roll[1].band*d
    }
    if(kerb>.01){   // blocks 1.5 m long: the front wheel meets a joint, then the rear one, 2.6 m behind
     this.rib+=v/1.5/sr;this.rib-=Math.floor(this.rib)
     let b=this.rib+.27;b-=Math.floor(b);let g=this.rib*3.33;g-=Math.floor(g)
     const beat=x=>Math.exp(-x*8)*(1-Math.exp(-x*90))*wave(SINE,x*2.5),thump=(beat(this.rib)+.8*beat(b)+.35*beat(g))*.8*moving,a=p[F.kerb0],c=p[F.kerb1]
     l+=thump*(a+.25*c)*(1+n1*.4);rr+=thump*(c+.25*a)*(1+n2*.4)
    }
    for(let i=0;i<4;i++){   // a flat spot strikes the road once in every turn of its wheel
     const f=p[F.flat0+i];if(f<.02)continue
     let x=this.turn[i]+p[F.turn0+i]/sr;x-=Math.floor(x);this.turn[i]=x
     const y=Math.exp(-x*9)*(1-Math.exp(-x*70))*wave(SINE,x*3)*f*.32*moving;l+=y*(i&1?.35:1);rr+=y*(i&1?1:.35)
    }
    const beaten=p[F.buffet];if(!rival&&Math.abs(beaten)>.01){   // torn air behind another car beats on the flank it comes from
     this.flapped+=(this.flap-this.flapped)*(TAU*14/sr);const g=Math.abs(beaten)*(.35+Math.abs(this.flapped))*Math.min(1,vn*1.8),side=beaten>0?-.3:.3   // positive air pushes the car to its left
     this.flank[0].run(n1);this.flank[1].run(n2);l+=(this.flank[0].low*1.5+this.wind[0].band*.3)*g*(1+side);rr+=(this.flank[1].low*1.5+this.wind[1].band*.3)*g*(1-side)
    }
    if(soft>.01){
     const g=soft*moving*(.35+.65*Math.min(1,vn*1.6));l+=this.roll[0].band*g*1.3;rr+=this.roll[1].band*g*1.3
     for(let c=0;c<2;c++){if(r.next()<g*v*1.1/sr)this.stoneE[c]=.3+.7*r.next();this.stoneE[c]*=.9955;const y=this.stone[c].run(r.noise()*this.stoneE[c]*this.stoneE[c])*.7;if(c)rr+=y;else l+=y}
    }
    for(let i=0;i<4;i++){
     let a=this.grip[i],b=this.full[i];a=this.grip[i]=a+(wantA[i]-a)*(wantA[i]>a?.0011:.0004);b=this.full[i]=b+(wantB[i]-b)*(wantB[i]>b?.0007:.0003)
     if(a+b<.003)continue
     const x=i&1?n1:n2,h=rough[i];this.sing[i]+=pitch[i]*(1+(.012+.11*h)*x)/sr;this.sing[i]-=Math.floor(this.sing[i])
     const q=this.sing[i],s=wave(SINE,q)+.5*wave(SINE,q*2+.1)+.3*wave(SINE,q*3+.3)
     const y=this.scrub[i].run(x)*.34*(a+.9*b*h)+b*((1-.6*h)*s*.15*(1+.4*x*h)+this.howl[i].run(x)*(.22+.55*h))
     if(i&1)rr+=y;else l+=y
    }
    if(!rival){
     const w=vn*vn*.34*(1+this.gust);this.wind[0].run(n1);this.wind[1].run(n2)
     l+=(this.wind[0].low*.55+this.wind[0].band*.35)*w;rr+=(this.wind[1].low*.55+this.wind[1].band*.35)*w
    }
    if(scrape>.01){   // sheet metal dragged along steel or tarmac: pitch and grain follow the sliding speed
     if(r.next()<(20+v*9)/sr)this.catch=.5+.5*r.next();this.catch*=.9975
     const x=n1*scrape*Math.min(1,.12+v/22);let y=this.grind.run(x)*.55;for(const b of this.rail)y+=b.run(x*(.35+2.4*this.catch))*.42;l+=y*.5;rr+=y*.5
    }
   }
   if(this.knock>.01){   // steel and rubber of a bump stop
    this.knockT+=1/sr;const x=this.knockT,y=this.knock*(wave(SINE,x*58)*Math.exp(-x*26)*.75+n1*.25*Math.exp(-x*90))*Math.min(1,x*900);l+=y;rr+=y;if(x>.25)this.knock=0
   }
   if(!rival&&p[F.abs]>.03){   // the valves open and close 11 times a second
    this.valves+=11.4/sr;this.valves-=Math.floor(this.valves);const x=this.valves,y=p[F.abs]*Math.exp(-x*16)*(1-Math.exp(-x*200))*(wave(SINE,x*9)*.16+n2*.07);l+=y;rr+=y
   }
   for(let i=0;i<3;i++){   // a loose part strikes its stops: a small one ticks, a heavy one thuds
    const a=p[F.blow0+i];if(a<.004)continue
    const kg=p[F.size0+i];if(Math.abs(kg-this.heavy[i])>.02*kg){this.heavy[i]=kg;const f=1100*Math.pow(.3/Math.max(.01,kg),1/3);this.strike[i][0].set(f,9);this.strike[i][1].set(f*2.7,12)}
    this.wait[i]-=1/sr;if(this.wait[i]<=0){this.wait[i]=(.5+r.next())/p[F.often0+i];this.struck[i]=.6+.4*r.next()}
    this.struck[i]*=1-90/sr;const x=n2*this.struck[i]*a,y=(this.strike[i][0].run(x)+.5*this.strike[i][1].run(x))*2.4,side=p[F.side0+i]*.6;l+=y*(1-side);rr+=y*(1+side)
   }
   L[k]+=Math.tanh(l);R[k]+=Math.tanh(rr)
  }
 }
}

// Struck objects: decaying modes, a burst of noise and optional crackle.
export class Strikes{
 constructor(){this.v=[];this.r=new Random(99)}
 // hit: {gain,pan,delay,modes:[[hz,decay seconds,level,pitch drop]],noise:[level,decay,hz,q],crackle:[per second,seconds]}
 add(h){
  if(this.v.length>47)this.v.shift()
  this.v.push({t:-Math.round((h.delay||0)*sr),h,life:Math.max(...(h.modes||[]).map(m=>m[1]*7),(h.noise?.[1]||0)*7,(h.crackle?.[1]||0)+.2)*sr,f:new Band(h.noise?.[2]||1000,h.noise?.[3]||.8),e:0,ph:(h.modes||[]).map(()=>0)})
 }
 render(L,R,n){
  for(const v of this.v){
   const {h}=v,g=h.gain,a=Math.cos((h.pan+1)*Math.PI/4)*1.414,b=Math.sin((h.pan+1)*Math.PI/4)*1.414
   for(let k=0;k<n;k++,v.t++){
    if(v.t<0)continue
    const t=v.t/sr,rise=Math.min(1,t*1400);let y=0,x=0
    if(h.modes)for(let i=0;i<h.modes.length;i++){const m=h.modes[i];if(t<m[1]*7){v.ph[i]+=m[0]*(1+(m[3]||0)*Math.exp(-t*24))/sr;y+=wave(SINE,v.ph[i])*m[2]*Math.exp(-t/m[1])}}
    if(h.noise){
     x=this.r.noise()*h.noise[0]*Math.exp(-t/h.noise[1])
     if(h.crackle){if(t<h.crackle[1]&&this.r.next()<h.crackle[0]*(1-t/h.crackle[1])/sr)v.e=.4+.6*this.r.next();v.e*=.994;x+=this.r.noise()*v.e}
     x=v.f.run(x)
    }
    y=(y+x)*g*rise;L[k]+=y*a;R[k]+=y*b
   }
  }
  if(this.v.some(v=>v.t>=v.life))this.v=this.v.filter(v=>v.t<v.life)
 }
}

// Rain around the listener: a hiss outdoors, single drops on roof and glass inside, and the wipers.
export class Shower{
 constructor(){
  this.r=new Random(41);this.t={rain:0,inside:0,v:0,wipe:0,rate:0};this.rain=this.inside=this.v=this.on=0;this.phase=0
  this.air=[new Band(5200,.4),new Band(5700,.4)];this.leaf=[new Band(1500,.5),new Band(1650,.5)]
  this.roof=[0,1].map(c=>[new Band(310+40*c,3.5),new Band(760+70*c,3),new Band(2300+240*c,1.4)]);this.hit=[0,0]
  this.rub=new Band(980,1.1);this.slap=new Band(170,1.4);this.knock=this.motor=0
 }
 set(x){this.t=x;let d=x.wipe-this.phase;d-=Math.round(d);if(Math.abs(d)>.12||!x.rate)this.phase=x.wipe;else this.pull=d}
 render(L,R,n){
  const {t,r}=this,ease=1-Math.exp(-1/(.08*sr)),out=[L,R];let pull=(this.pull||0)/(n*12);this.pull=(this.pull||0)*(1-1/12)
  for(let k=0;k<n;k++){
   this.rain+=(t.rain-this.rain)*ease;this.inside+=(t.inside-this.inside)*ease;this.v+=(t.v-this.v)*ease;this.on+=((t.rate?1:0)-this.on)*ease
   const rain=this.rain,inside=this.inside,open=1-inside
   if(rain>.002)for(let c=0;c<2;c++){
    const x=r.noise();let y=(this.air[c].run(x)*.10+this.leaf[c].run(x)*.05)*rain*(open+.10*inside)
    // More drops meet the windscreen as the car goes faster.
    if(inside>.01){
     if(r.next()<(14+380*rain*rain+rain*this.v*5)/sr)this.hit[c]+=(.25+.75*r.next()**3)*(r.next()<.5?-1:1)
     const h=this.hit[c]*inside,[a,b,d]=this.roof[c];this.hit[c]*=.93;y+=a.run(h)*.50+b.run(h)*.42+d.run(h+x*.02*rain*inside)*.40
    }
    out[c][k]+=y
   }
   if(this.on>.003&&inside>.01){
    // The blade rubs fastest in mid stroke and flips over at each end.
    const was=this.phase;this.phase+=t.rate/sr+pull;if(was<.5&&this.phase>=.5||this.phase>=1)this.knock=1;if(this.phase>=1)this.phase-=1
    const go=Math.abs(Math.sin(TAU*this.phase)),x=r.noise();this.knock*=.9992;this.motor+=(88+14*go)/sr;this.motor-=Math.floor(this.motor)
    const y=(this.rub.run(x)*.055*go*go+this.slap.run(x*this.knock*this.knock)*.30+(wave(SINE,this.motor)+.4*wave(SINE,this.motor*3))*.006)*this.on*inside
    L[k]+=y*(1.1-.5*this.phase);R[k]+=y*(.6+.5*this.phase)
   }
  }
 }
}

const scratch=Array.from({length:4},()=>new Float32Array(128))
class Car extends AudioWorkletProcessor{
 constructor(o){
  super();const {seed,rival}=o.processorOptions;this.voice=new Voice(seed,rival);this.live=true;this.quiet=true
  this.port.onmessage=e=>{if(e.data===null)this.live=false;else if(e.data==='rest')this.quiet=true;else{this.voice.set(e.data);this.quiet=false}}
 }
 process(_,out){
  if(this.quiet)return this.live
  const n=out[0][0].length;for(const b of scratch)b.fill(0)
  this.voice.render(scratch,n)
  out[0][0].set(scratch[0]);out[1][0].set(scratch[1]);out[2][0].set(scratch[2]);out[2][1].set(scratch[3])
  return this.live
 }
}
class Struck extends AudioWorkletProcessor{
 constructor(){super();this.s=new Strikes();this.port.onmessage=e=>this.s.add(e.data)}
 process(_,out){if(this.s.v.length)this.s.render(out[0][0],out[0][1],out[0][0].length);return true}
}
class Rain extends AudioWorkletProcessor{
 constructor(){super();this.s=new Shower();this.port.onmessage=e=>this.s.set(e.data)}
 process(_,out){if(this.s.t.rain||this.s.t.rate||this.s.rain>.002)this.s.render(out[0][0],out[0][1],out[0][0].length);return true}
}
registerProcessor('rain',Rain);registerProcessor('car',Car);registerProcessor('struck',Struck)
