// The tools as solid models, drawn from the measures in tools.json. Each builder gives the still metal and the parts that move, by the names in `moves`.
import {Form,flats,lobes,circle} from './kit.js'
const TAU=Math.PI*2,mm=1e-3,HEXROLL=Math.PI/6
const line=(...p)=>p
// Turns letters and scales, drawn flat and read from above, onto a face that looks to -Z, upright.
const OUT=[-Math.PI/2,Math.PI,0]

/* ---------- sockets, bits, extensions: origin on top where the square goes in, mouth down ---------- */
export function socket(size,out,length,drive,{black=false}={}){
 const f=new Form(),s=size*mm,r=out*mm/2,l=length,d=drive*mm,neck=Math.min(r,Math.max(d*.78,r*.86)),deep=Math.min(l*.62,s*.95+.004),six=flats(6,s*1.02)
 f.is(black?'black':'chrome').loft([[six,-l+.0012],[a=>Math.min(r-.0004,six(a)+.0012),-l],[r-.0006,-l],[r,-l+.0006],[r,-l+deep*.9],[neck,-l+deep*.9+(r-neck)*1.4+.0004],[neck,-.0022],[neck-.0006,-.0016],[neck-.0006,-.0012],[neck,-.0006],[neck-.0006,0],[flats(4,d*1.02),0]],{seg:24,open:true,crease:28})
 f.is('satin').loft([[six,-l+.0012],[six,-l+deep]].reverse(),{seg:24,open:true,crease:28});f.is('bore').loft([[six,-l+deep-.0001],[.0001,-l+deep]].reverse(),{seg:12,open:true})
 f.is('satin').loft([[flats(4,d*1.02),-.0115],[flats(4,d*1.02),0]].reverse(),{seg:24,open:true,crease:28});f.is('bore').loft([[.0001,-.0115],[flats(4,d*1.02),-.0115]],{seg:12,open:true})
 // The size stands on the side.
 const n=String(size),h=Math.min(.0052,l*.17,3.4*r/n.length*.5);f.is('bore');for(const a of [0])f.in([Math.sin(a)*(r+.00012),-l+deep*.45,Math.cos(a)*(r+.00012)],[0,a,0],g=>g.in([0,0,0],[Math.PI/2,0,0],q=>q.text(n,h)))
 return f}
export function bit(kind,size,length,drive){
 const f=new Form(),d=drive*mm,r=d*.86,w=kind==='torx'?({20:3.86,25:4.43,30:5.52,40:6.65,45:7.82}[size]||size*.17)*mm:size*mm
 f.is('chrome').loft([[r-.0006,-length*.62],[r,-length*.6],[r,-.0006],[r-.0006,0],[flats(4,d*1.02),0]],{seg:28,open:true}).is('bore').loft([[.0001,-.009],[flats(4,d*1.02),-.009],[flats(4,d*1.02),0]].reverse(),{seg:28,open:true})
 return f.is('forged').loft(kind==='cross'?[[a=>.0009+.0006*Math.cos(4*a),-length-.003],[a=>.0024+.0011*Math.cos(4*a),-length+.002],[.003,-length+.006],[.003,-length*.6]]:[[a=>(kind==='torx'?lobes(w,w*.73)(a):flats(6,w)(a))-.0004,-length-.004],[kind==='torx'?lobes(w,w*.73):flats(6,w),-length-.0035],[kind==='torx'?lobes(w,w*.73):flats(6,w),-length*.6]],{seg:24,crease:24})}
export function extension(length,drive){
 const f=new Form(),d=drive*mm,r=d*.72,q=d*.5
 return f.is('chrome').loft([[flats(4,d*.96),-length-d*.92],[flats(4,d*.98),-length-d*.88],[flats(4,d*.98),-length]],{seg:32}).round(r,-length,-length+d*.9,{seg:24}).loft([[r,-length+d*.9],[q,-length+d*1.5],[q,-d*2.2],[r,-d*1.7],[r,-.0008],[r-.0008,0],[flats(4,d*1.02),0]],{seg:24,open:true}).is('bore').loft([[.0001,-.0095],[flats(4,d*1.02),-.0095],[flats(4,d*1.02),0]].reverse(),{seg:24,open:true}).is('steel').ball(d*.14,[0,-length-d*.5,d*.47],{seg:8})}
const square=(f,d,y,h)=>f.is('satin').loft([[a=>flats(4,d*.96)(a)-.0004,y-h],[flats(4,d*.97),y-h+.0005],[flats(4,d*.97),y]],{seg:32}).is('steel').ball(d*.15,[0,y-h*.5,d*.45],{seg:8})

/* ---------- tools that turn ---------- */
function head(f,m,turn,name='chrome'){          // a round ratchet head with its lever, in the plane of the handle
 const [r,h]=m.head,y=turn.neck,move={}
 f.is(name).plate([...circle(r,30,0,0,-.30*Math.PI+Math.PI,2.30*Math.PI),[r*.52,r*1.45],[-r*.52,r*1.45]].map(p=>[p[0],p[1]]),y-h/2,y+h/2,{bevel:Math.min(.0022,h*.12)})
 f.is('steel').round(r*.80,y-h/2-.0012,y-h/2+.001,{seg:28,cham:.0005});f.is('steel').round(r*.70,y+h/2-.001,y+h/2+.0012,{seg:28,cham:.0005})
 for(let k=0;k<3;k++){const a=k*TAU/3+.5;f.is('bore').round(r*.085,y-h/2-.0014,y-h/2-.0011,{seg:8,cham:.00005,x:Math.sin(a)*r*.66,z:Math.cos(a)*r*.66})}
 move.lever=new Form().is('black').plate([[-r*.24,-r*.42],[r*.24,-r*.42],[r*.2,r*.2],[r*.13,r*.92],[-r*.13,r*.92],[-r*.2,r*.2]],y+h/2+.0008,y+h/2+.0052,{bevel:.0008}).round(r*.40,y+h/2+.0006,y+h/2+.0040,{seg:18})
 return move}
const build={
 ratchet(t){
  const f=new Form(),m=t.model,y=t.turn.neck,[r,h]=m.head,b=t.turn.bar,d=t.fits.drive*mm,L=m.length-r,q=b*.56,z0=L-t.turn.lever<.05?L-.10:t.turn.lever-.055,move=head(f,m,t.turn)
  f.in([0,y,0],[Math.PI/2,0,0],g=>{g.is('chrome').loft([[a=>q*(1+.25*Math.abs(Math.sin(a))),r*1.2],[q,r*2.1],[q*.92,z0-.012],[q*1.25,z0-.004],[q*1.25,z0]],{seg:20});
   // Two materials: a hard core and soft sides for the fingers.
   g.is('grip').loft([[b*.62,z0],[b*.80,z0+.002],[b*.98,z0+.018],[b*.90,z0+(L-z0)*.42],[b,z0+(L-z0)*.72],[b*1.02,L-.010],[b*.86,L-.0015],[b*.6,L]],{seg:22});g.is('bluegrip');for(let k=0;k<3;k++){const z=z0+.016+k*(L-z0-.030)*.40;g.loft([[b*.93,z-.0016],[b*1.04,z-.0004],[b*1.04,z+.0028],[b*.93,z+.004]],{seg:22,open:true})}g.is('satin').round(b*.42,L-.001,L+.0008,{seg:14})})
  f.is('bore').in([0,y+q*.93,(r*2.1+z0)/2],null,g=>g.in([0,.00015,0],[0,Math.PI/2,0],o=>o.text({6.35:'1/4',9.525:'3/8',12.7:'1/2',19.05:'3/4'}[t.fits.drive],b*.55)))
  move.drive=square(new Form(),d,y-h/2-.0008,d*.92);return {still:f,move}},
 breaker(t){
  const f=new Form(),m=t.model,y=t.turn.neck,b=t.turn.bar,d=t.fits.drive*mm,q=b*.62,L=m.length-.02
  f.in([0,y,0],[Math.PI/2,0,0],g=>{g.is('chrome').loft([[q*.9,.016],[q*1.35,.020],[q*1.35,.034],[q,.046],[q,L-.15]],{seg:20});g.is('grip').loft([[q*1.05,L-.152],[b,L-.146],[b*.94,L-.10],[b,L-.05],[b,L-.004],[b*.7,L]],{seg:22});g.is('bluegrip').loft([[b*.99,L-.030],[b*1.03,L-.0285],[b*1.03,L-.0215],[b*.99,L-.020]],{seg:22,open:true})})
  for(const s of [-1,1])f.is('chrome').box(d*.34,d*1.25,d*2.1,[s*d*.80,y,d*.35],d*.12);f.is('chrome').box(d*1.9,d*1.2,d*.55,[0,y,d*1.28],d*.1);f.is('steel').bar([-d*1.02,y,0],[d*1.02,y,0],d*.26,{seg:16})
  const h=new Form();h.is('satin').in([0,y,0],[0,0,Math.PI/2],g=>g.round(d*.60,-d*.60,d*.60,{seg:22}));square(h,d,y-d*.42,d*.95);return {still:f,move:{head:h}}},
 torque(t){
  const f=new Form(),m=t.model,y=t.turn.neck,[r,h]=m.head,b=t.turn.bar,d=t.fits.drive*mm,q=m.tube,g_=t.moves[0],[lo,hi]=g_.range,z1=g_.at[2],L=m.length-r,move=head(f,m,t.turn,'satin'),turn90=[Math.PI/2,0,0]
  const run=(hi-lo)/g_.per_turn*Math.abs(g_.pitch),end=L-run      // the grip at the lowest value
  f.in([0,y,0],turn90,g=>{g.is('steel').loft([[q*.75,r*1.1],[q*.75,r*1.6]],{seg:16});g.is('satin').loft([[q*.92,r*1.55],[q,r*1.62],[q,end*.52]],{seg:24});g.is('black').loft([[q*1.16,r*1.9],[q*1.22,r*2.0],[q*1.22,r*2.9],[q*1.16,r*3.0]],{seg:24,open:true}).loft([[q*1.002,r*3.6],[q*1.02,r*3.62],[q*1.02,r*3.62+.05],[q*1.002,r*3.62+.052]],{seg:24,open:true});g.is('satin').loft([[q,end*.50],[q,L-.030]],{seg:24})})
  // The scale lies on the tube under the edge of the grip, readable from above with the head to the left.
  const face=q+.00025,steps=Math.round((hi-lo)/g_.per_turn),p=run/steps;for(const side of [0,Math.PI])f.in([0,y,0],[0,0,side],g=>{g.is('white').in([0,q*.62,z1+run/2],null,o=>o.box(q*1.15,(face-q*.62)*2-.0002,run+.012,[0,0,0],.0004))
   g.is('bore').in([0,face,z1],[0,-Math.PI/2,0],o=>{o.in([0,0,q*.42],null,u=>u.ticks(steps,p,q*.36,{weight:.0005}));for(let k=0;k<=steps;k++){const n=lo+k*g_.per_turn,every=run/steps<.008&&n>=100?2:1;if(k%every===0)o.in([k*p,0,-q*.30],null,u=>u.text(String(+n.toFixed(1)),Math.min(.0042,q*.42),{weight:.15}))}})})
  const grip=new Form();grip.in([0,y,0],turn90,g=>{const a=z1,w=t.turn.lever+.050;   // the middle of the hand is the lever, and all of it lies on the grip
   g.is('satin').loft([[q*1.01,a],[q*1.10,a+.0002],[b*1.02,a+.007],[b*1.02,a+.011]],{seg:30,open:true});g.is('grip').loft([[b,a+.011],[a_=>b*(1+.045*Math.max(-.4,Math.cos(10*a_))),a+.014],[a_=>b*(1+.045*Math.max(-.4,Math.cos(10*a_))),w-.012],[b*.94,w-.008]],{seg:60,crease:30,open:true});g.is('bluegrip').loft([[b*.94,w-.010],[b*1.05,w-.0085],[b*1.05,w-.002],[b*.9,w]],{seg:24})
   // Fine divisions round the edge.
   g.is('bore');const n=Math.min(25,Math.round(g_.per_turn/g_.step));for(let k=0;k<n;k++)g.in([0,0,0],[0,k*TAU/n,0],o=>o.in([0,a+.0036,q*1.10+(b*1.02-q*1.10)*.5+.0002],[Math.PI/2+Math.atan2(b*1.02-q*1.10,.007)*0,0,0],u=>u.box(.0004,.0003,k%5?.0022:.0040,[0,0,0],0)))})
  move.grip=grip;move.click=null;move.drive=square(new Form(),d,y-h/2-.0008,d*.92);return {still:f,move}},
 gun(t){
  const f=new Form(),d=t.fits.drive*mm,G=.112
  // Body along the drive, grip across it, battery at its foot.
  f.is('forged').loft([[.0145,.030],[.0165,.032],[.0215,.050],[.0285,.066],[.0300,.082]],{seg:32});f.is('grip').loft([[.0305,.080],[.0322,.083],[.0322,.096],[.0312,.099]],{seg:32,open:true})
  f.is('blue').loft([[.0305,.097],[.0335,.101],[.0345,.120],[.0345,.172],[.0325,.186]],{seg:32});f.is('grip').loft([[.0318,.184],[.0318,.196],[.0290,.204],[.0200,.207]],{seg:32});for(let k=0;k<5;k++)for(const s of [-1,1])f.is('bore').box(.0012,.0022,.026,[s*.0341,.128+k*.0055,-.002],.0003)
  f.in([0,G,.030],[Math.PI/2-.11,0,0],g=>{const o=a=>.0205*(1+.10*Math.cos(2*a));g.is('grip').loft([[a=>o(a)*1.22,-.012],[a=>o(a)*1.02,.008],[a=>o(a)*.94,.030],[a=>o(a)*1.0,.060],[a=>o(a)*1.02,.092],[a=>o(a)*1.12,.104]],{seg:28});g.is('blue').loft([[a=>o(a)*1.10,-.004],[a=>o(a)*1.09,.004]],{seg:28,open:true})})
  f.in([0,G-.008,.150],[-.0,0,0],g=>{g.is('grip').box(.070,.098,.018,[0,0,-.012],.006);g.is('black').box(.074,.112,.040,[0,.002,.016],.008);g.is('blue').box(.0752,.05,.006,[0,.004,.012],.001);for(let k=0;k<4;k++)g.is(k<3?'green':'grey').box(.005,.0012,.004,[-.012+k*.008,.0586,.012],.0004)})
  const trig=new Form().is('red').box(.013,.026,.013,[0,G-.0215,.056],.004);return {still:f,move:{drive:square(new Form().is('forged').round(.0095,.010,.034,{seg:20}),d,.012,.0125),trigger:trig}}},
 spanner(t,size=t.model.nominal){
  const f=new Form(),s=size*mm,{length:L}=t.model.by[size],R=s*.76,J=s*1.06,th=Math.max(.0042,s*.34),h=th*.62,w=s*.42,z0=0,z1=L-R-s*.35
  const ring=circle(R,34),a0=15*Math.PI/180
  f.is('chrome').plate(ring,-th*.55,th*.55,{holes:[Array.from({length:36},(_,i)=>{const a=i/36*TAU,k=flats(6,s*1.02)(a);return [Math.sin(a)*k,Math.cos(a)*k]})],bevel:Math.min(.0012,th*.2),crease:26})
  // The shank is waisted and carries a flat with the size.
  const n=10,left=[],right=[];for(let i=0;i<=n;i++){const u=i/n,z=R*.86+(z1-J*.72-R*.86)*u,k=w*(.92+.30*(2*u-1)**4+.10*u);left.push([-k,z]);right.push([k,z])}
  f.plate([...left,...right.reverse()],-h/2,h/2,{bevel:h*.28})
  f.is('satin').box(w*1.02,h*.5+.0004,(z1-R)*.62,[0,h*.25+.0001-.0,(R+z1)/2-J*.2],.0003);f.box(w*1.02,h*.5+.0004,(z1-R)*.62,[0,-h*.25-.0001,(R+z1)/2-J*.2],.0003)
  // Open jaw, 15 degrees to the shank.
  const jaw=[],half=s*.51,mouth=J*1.02;jaw.push([half,mouth]);for(let i=0;i<=26;i++){const a=.32*Math.PI*0+Math.PI/2-.95+(-i/26)*(TAU-1.9)*1;jaw.push([Math.cos(a)*J*1.0,Math.sin(a)*J*.98])}jaw.push([-half,mouth]);for(let i=0;i<=6;i++){const a=Math.PI+i/6*Math.PI;jaw.push([Math.cos(a)*half,Math.sin(a)*half*.55-s*.10])}
  const c=Math.cos(a0),k=Math.sin(a0);f.is('chrome').plate(jaw.map(([x,z])=>[x*c+z*k,z1+z*c-x*k]),-th*.5,th*.5,{bevel:Math.min(.0014,th*.22),crease:26})
  f.is('bore');for(const e of [0,Math.PI])f.in([0,0,(R+z1)/2-J*.2],[0,0,e],g=>g.in([0,h*.5+.00045,0],[0,Math.PI/2,0],o=>o.text(String(size),w*1.0,{weight:.15})))
  return {still:f,move:{}}},
 key(t,size=t.model.nominal){
  const f=new Form(),m=t.model.by[size],six=t.model.profile==='hex',w=six?size*mm:m.width*mm,r=w*1.4,p=[[0,0,0],[0,m.short-r,0]];for(let i=1;i<=7;i++){const a=i/7*Math.PI/2;p.push([0,m.short-r+Math.sin(a)*r,r-Math.cos(a)*r])}p.push([0,m.short,m.length])
  const N=six?6:24,rad=six?flats(6,w):lobes(w,w*.73);f.is(six?'forged':'satin');sweep(f,p,rad,six?24:36);
  // A coloured sleeve tells the size from afar.
  const col=['yellow','orange','green','blue','red','white'][(Object.keys(t.model.by).indexOf(String(size)))%6];f.is(col).in([0,m.short,0],[Math.PI/2,0,0],g=>g.pipe(w*.66+.0011,w*.45,m.length*.40,m.length*.74,{seg:18,cham:.0006}));f.is('white').in([0,m.short+w*.66+.0013,m.length*.57],[0,Math.PI/2,0],g=>g.text((six?'':'T')+size,Math.min(.007,w*1.1+.0012),{weight:.16}));return {still:f,move:{}}},
 driver(t){
  const f=new Form(),m=t.model,L=m.length,b=m.blade/2,r=m.radius,h=L-.105
  if(m.tip==='cross')f.is('forged').loft([[a=>.0010+.0005*Math.cos(4*a),-.001],[a=>.0022+.0010*Math.cos(4*a),.003],[b,.008],[b,.024]],{seg:32});else f.is('forged').loft([[a=>Math.min(m.blade/2/Math.abs(Math.sin(a)+1e-6),.0004/Math.abs(Math.cos(a)+1e-6)),0],[a=>Math.min(m.blade/2/Math.abs(Math.sin(a)+1e-6),.0010/Math.abs(Math.cos(a)+1e-6),m.blade*.55),.010],[b,.020],[b,.028]],{seg:40,crease:25})
  f.is('chrome').loft([[b,.024],[b,h]],{seg:18});const lob=(k,e)=>a=>k*(1+e*Math.cos(3*a));f.is('bluegrip').loft([[b*1.3,h-.002],[r*.52,h],[r*.62,h+.010],[lob(r*.62,.02),h+.018],[lob(r*.88,.07),h+.036],[lob(r*.95,.08),h+.060],[lob(r*.97,.07),h+.085],[r*.88,h+.098],[r*.6,h+.104],[r*.3,h+.105]],{seg:36,crease:50})
  f.is('grip');for(let k=0;k<3;k++)f.in([0,0,0],[0,(k+.5)*TAU/3,0],g=>g.in([0,h+.060,r*.86],null,o=>o.box(r*.75,.046,.004,[0,0,0],.0018)));f.is('white').in([0,L+.0001,0],null,g=>g.text(m.tip==='cross'?'+':'-',.011,{weight:.16}));return {still:f,move:{}}},
 pliers(t){
  const m=t.model,p=m.pivot,L=m.length,still=new Form(),half=s=>{const f=new Form();
   f.is('forged').in([0,0,0],[Math.PI/2,0,0],g=>{      // drawn in x and z, thick in y
    const jaw=m.jaw==='pins'?[[0,-.018],[.0045,-.018],[.0085,-p*.72],[.0125,-p],[.0125,-p-.012],[-.004,-p-.012],[-.006,-p],[0,-p*.75]]:m.jaw==='duck'?[[0,0],[.0062,-.001],[.0085,-.020],[.0120,-p*.75],[.0145,-p],[.0120,-p-.016],[-.005,-p-.014],[-.010,-p],[0,-p*.72]]:[[0,0],[.0060,-.0008],[.0095,-.018],[.0130,-p*.8],[.0135,-p],[.0115,-p-.015],[-.005,-p-.013],[-.0100,-p],[0,-p*.70]]
    g.plate(jaw.map(([x,y])=>[s*x,-y]),s*.0012-.0040,s*.0012+.0040,{bevel:.0010})
    const n=9,o=[],i_=[];for(let k=0;k<=n;k++){const u=k/n,z=p+.010+(L-p-.012)*u,x=.0075+.0165*Math.sin(Math.PI*Math.min(1,u*1.25)*.62);o.push([s*(x+.0040),-z]);i_.push([s*(x-.0040),-z])}g.plate([[s*-.003,-p-.004],[s*.010,-p-.002],...o,...i_.reverse()],-.0034,.0034,{bevel:.0010})})
   const n=8,pts=[];for(let k=0;k<=n;k++){const u=.16+.84*k/n;pts.push([s*(.0075+.0165*Math.sin(Math.PI*Math.min(1,u*1.25)*.62)),p+.010+(L-p-.012)*u,0])}
   f.is(m.jaw==='duck'?'black':'bluegrip');if(m.jaw!=='duck')f.bend(pts,u=>.0074*(1-.12*Math.sin(u*9))*(u<.03?1.18:u>.985?.72:1),{seg:14,flat:.86,steps:3})
   if(m.jaw==='pins')f.is('satin').bar([s*.0022,0,0],[s*.0024,.020,0],.0011,{seg:10});else{f.is('bore');for(let k=0;k<9;k++)f.box(.0004,.0007,.0070,[s*.0003,.003+k*.0022,0],0)}return f}
  still.is('steel').in([0,p,0],[Math.PI/2,0,0],g=>g.round(.0062,-.0062,.0062,{seg:20}));const move={left:half(-1),right:half(1)}
  if(m.jaw==='duck'){still.is('steel').bar([0,p,0],[0,L-.01,0],.0032,{seg:12});move.knob=new Form().is('steel').bar([0,L-.03,0],[0,L-.006,0],.0045,{seg:14}).is('red').in([0,0,0],null,g=>g.loft([[.004,L-.010],[.010,L-.006],[.0115,L+.002],[.009,L+.008],[.004,L+.010]],{seg:20}))}
  return {still,move}},
 hammer(t){
  const f=new Form(),[r,h]=t.model.head,y=h/2,L=t.model.length;f.is('forged').loft([[r*.93,0],[r,.0012],[r,.016],[r*.82,.021],[r*.80,.030],[flats(8,r*1.75),.036],[flats(8,r*1.75),.066],[r*.70,.073],[r*.68,.078]],{seg:32}).ball(r*.93,[0,h-r*.93,0],{seg:20});f.is('satin').round(r*.92,-.0002,.0004,{seg:28,cham:.0001})
  handle(f,y,L,r);return {still:f,move:{}}},
 mallet(t){
  const f=new Form(),[r,h]=t.model.head,y=h/2,L=t.model.length;f.is('forged').loft([[r*.80,.024],[r*.86,.027],[r*.86,h-.027],[r*.80,h-.024]],{seg:28});for(const [a,b,c] of [[0,.028,'orange'],[h-.028,h,'white']])f.is(c).loft([[r*.90,a],[r,a+.003],[r,b-.003],[r*.90,b]],{seg:28});handle(f,y,L,r*.7);return {still:f,move:{}}},
 drift(t){const m=t.model;return {still:new Form().is('brass').loft([[m.radius*.80,0],[m.radius*.85,.0008],[m.radius,.030],[m.radius,m.length-.003],[m.radius*.85,m.length]],{seg:22}).is('black').loft([[m.radius*1.01,.095],[m.radius*1.08,.096],[m.radius*1.08,.130],[m.radius*1.01,.131]],{seg:22,open:true}),move:{}}},
 pry(t){const m=t.model,f=new Form();f.is('black').bend([[0,.012,.012],[0,.030,.003],[0,.060,0],[0,.29,0]],.0068,{seg:6,steps:5,crease:20}).in([0,.010,.013],[.62,0,0],g=>g.box(.019,.034,.0046,[0,-.002,0],.0012));f.is('bluegrip').loft([[.009,.283],[.0135,.287],[.0145,.300],[.0165,.340],[.0165,.380],[.0145,.396],[.010,.400]],{seg:26});f.is('steel').round(.0085,.3995,.4055,{seg:18});f.is('grip');for(let k=0;k<4;k++)f.loft([[.0150,.314+k*.018],[.0172,.316+k*.018],[.0172,.322+k*.018],[.0150,.324+k*.018]],{seg:24,open:true});return {still:f,move:{}}},

 /* ---------- measuring ---------- */
 feeler(t){
  const f=new Form(),n=t.model.leaves.length,w=.0127,leaf=(i)=>{const g=new Form(),x=(i-(n-1)/2)*.00052;g.is('satin').in([x,0,0],[0,0,Math.PI/2],o=>o.plate([[0,-w/2+.003],[.002,-w/2],[.100,-w/2],[.106,-.003],[.107,0],[.106,.003],[.100,w/2],[.002,w/2],[0,w/2-.003]].map(([a,b])=>[a,b]),-.00018,.00018,{bevel:.00004}));return g}
  for(const s of [-1,1])f.is('forged').in([s*.0050,.146,0],[0,0,Math.PI/2],g=>g.plate([...circle(.0085,14,-.040,0,Math.PI/2,Math.PI*1.5),...circle(.0085,14,.040,0,-Math.PI/2,Math.PI/2)],-.0007,.0007,{bevel:.0003}));f.is('steel').bar([-.0068,.106,0],[.0068,.106,0],.0042,{seg:16}).bar([-.0062,.186,0],[.0062,.186,0],.0030,{seg:14})
  for(let i=0;i<n;i++)if(i!==7)f.in([0,.106,0],[i%2?-.06*(i-7):-.05*(i-7),0,0],g=>g.add(leaf(i),[0,-.106,0]));const one=leaf(7);one.is('bore').in([.0004,.030,0],[0,0,-Math.PI/2],g=>g.in([0,.0001,0],[0,Math.PI/2,0],o=>o.text('0.45',.0052)));return {still:f,move:{leaf:one}}},
 caliper(t){                                                          // the beam runs along Z, the jaws reach down to Y=0
  const f=new Form(),y=t.moves[0].at[1],flat=(g,o,a=-.0017,b=.0017)=>g.in([0,0,0],[0,0,Math.PI/2],q=>q.plate(o.map(([z,u])=>[u,z]),a,b,{bevel:.0004}))
  f.is('satin');flat(f,[[-.022,y-.009],[-.004,y-.012],[-.0045,.012],[0,0],[0,y+.016],[-.003,y+.030],[-.005,y+.016],[-.010,y+.010],[-.022,y+.009]]);flat(f,[[-.002,y-.008],[.213,y-.008],[.213,y+.008],[-.002,y+.008]]);f.is('bore')
  for(const s of [-1])f.in([s*.00185,y+.0005,.008],[0,0,Math.PI/2],g=>g.in([0,0,0],[0,-Math.PI/2,0],o=>{o.ticks(150,.001,.0052,{weight:.00016});for(let k=0;k<=15;k++)o.in([k*.010,0,-.0066],null,u=>u.text(String(k),.0026,{weight:.15}))}))
  const j=new Form();j.is('satin');flat(j,[[0,0],[.0045,.012],[.004,y-.012],[.050,y-.0125],[.052,y-.0085],[-.0,y-.0085]],-.0030,.0030);flat(j,[[-.0,y+.0083],[.052,y+.0083],[.050,y+.0125],[.006,y+.0125],[.003,y+.030],[0,y+.016]],-.0030,.0030);j.is('satin').box(.0008,.0205,.050,[.0025,y,.026],.0002);j.box(.0008,.005,.050,[-.0025,y-.0066,.026],.0002)
  j.is('bore').in([-.00295,y-.0040,.008],[0,0,Math.PI/2],g=>g.in([0,0,0],[0,-Math.PI/2,0],o=>o.ticks(20,.00195,.0030,{weight:.00016})));j.is('satin').in([0,y-.0135,.044],[0,0,Math.PI/2],g=>g.round(.0060,-.0032,.0032,{seg:20}));j.is('brass').bar([0,y+.0125,.030],[0,y+.0185,.030],.0032,{seg:14});return {still:f,move:{jaw:j}}},
 micrometer(){
  const f=new Form(),arc=[];for(let i=0;i<=16;i++){const a=Math.PI*(1.02+.96*i/16)*1;arc.push([.0,.0-Math.sin(a)*.0305*-1*-1,.0125+Math.cos(a)*.0215])}
  f.is('coat').bend([[0,0,-.0075],[0,.013,-.0125],[0,.028,-.004],[0,.034,.0135],[0,.028,.031],[0,.013,.0385],[0,0,.0365]],u=>.0062-.0008*Math.cos(u*TAU),{seg:12,flat:.62,steps:5});f.is('steel').bar([0,0,-.012],[0,0,0],.0033,{seg:18}).bar([0,0,.031],[0,0,.041],.0066,{seg:20});f.is('satin').bar([0,0,.040],[0,0,.070],.0056,{seg:24});f.is('blue').box(.0012,.012,.018,[-.0040,.031,.0135],.0004)
  f.is('bore').in([-.00575,.0002,.0425],[0,0,Math.PI/2],g=>g.in([0,0,0],[0,-Math.PI/2,0],o=>o.ticks(25,.001,.0036,{weight:.00016})))
  const s=new Form();s.is('steel').bar([0,0,0],[0,0,.040],.0032,{seg:18});s.is('satin').in([0,0,0],[Math.PI/2,0,0],g=>{g.loft([[.0058,.0425],[.0066,.0427],[.0082,.0480],[.0082,.060]],{seg:36,open:true});g.loft([[a=>.0084+.00022*Math.cos(30*a),.060],[a=>.0084+.00022*Math.cos(30*a),.080],[.0076,.082],[.0046,.0825],[.0046,.0845]],{seg:120,crease:20,open:true});g.loft([[a=>.0050+.0002*Math.cos(20*a),.0845],[a=>.0050+.0002*Math.cos(20*a),.0955],[.0040,.0965]],{seg:80,crease:20})})
  s.is('bore');for(let k=0;k<50;k++)s.in([0,0,0],[0,0,k*TAU/50],g=>g.box(.00016,.0002,k%5?.0018:.0034,[0,.0075,.0452+(k%5?0:.0004)],0));return {still:f,move:{spindle:s}}},
 dial(t){
  const f=new Form(),C=.075,face=-.012,turn=OUT
  f.is('satin').in([0,C,0],[Math.PI/2,0,0],g=>{g.loft([[.0265,.013],[.0285,.012],[.0290,.006],[.0290,-.008]],{seg:44});g.is('chrome').loft([[.0290,-.007],[a=>.0302+.0003*Math.cos(40*a),-.0085],[a=>.0302+.0003*Math.cos(40*a),-.0125],[.0282,-.0140],[.0268,-.0136],[.0268,-.0118]],{seg:120,crease:24,open:true})})
  f.is('white').in([0,C,face+.0006],[Math.PI/2,0,0],g=>g.round(.0269,0,.0006,{seg:44,cham:.0001}));f.is('bore').in([0,C,face+.0004],turn,g=>{for(let k=0;k<100;k++)g.in([0,0,0],[0,-k*TAU/100,0],o=>o.box(k%10?.00022:.0005,.0001,k%5?.0018:.0032,[0,.0000,-.0252+(k%5?-.0004:.0004)],0));for(let k=0;k<10;k++){const a=k*TAU/10;g.in([Math.sin(a)*.0192,.0001,-Math.cos(a)*.0192],null,o=>o.text(String(k*10),.0042))}g.in([0,.0001,.009],null,o=>o.text('0.01 mm',.0026))})
  f.is('satin').bar([0,C-.029,0],[0,C-.045,0],.0040,{seg:18}).bar([0,C+.029,0],[0,C+.038,0],.0045,{seg:18});f.is('steel').box(.006,.018,.012,[0,C,.017],.002)
  // Foot, post and arm.
  f.is('coat').box(.050,.052,.060,[0,.027,.155],.003);f.is('satin').box(.0505,.006,.0605,[0,.004,.155],.001);f.is('satin').bar([0,.052,.155],[0,.250,.155],.0060,{seg:20}).bar([0,C,.020],[0,.205,.150],.0045,{seg:18});for(const p of [[0,.205,.153],[0,C,.024]])f.is('black').box(.020,.022,.020,p,.004).is('steel').bar([.008,p[1],p[2]],[.024,p[1],p[2]],.0062,{seg:16})
  const pin=new Form().is('satin').bar([0,.004,0],[0,C-.040,0],.0022,{seg:14}).is('steel').ball(.0024,[0,.0022,0],{seg:12}).bar([0,.003,0],[0,.008,0],.0032,{seg:14});const hand=new Form().is('bore').in([0,C,face-.0006],turn,g=>g.plate([[-.0007,.007],[.0007,.007],[.00018,-.0245],[-.00018,-.0245]],0,.0004,{bevel:.00005}).round(.0024,0,.0010,{seg:16}))
  const mag=new Form().is('black').in([.025,.027,.155],[0,0,-Math.PI/2],g=>g.round(.0115,0,.007,{seg:22}).is('white').box(.0025,.001,.018,[0,.0072,0],.0003));return {still:f,move:{pin,pointer:hand,magnet:mag}}},
 tread(){
  const f=new Form();f.is('satin').box(.030,.0055,.0085,[0,.00275,0],.0008);f.is('bluegrip').loft([[.0048,.005],[.0058,.007],[.0058,.060],[.0048,.062]],{seg:20});f.is('white').box(.0060,.044,.0012,[0,.034,-.0054],.0003);f.is('bore').in([-.0024,.0125,-.0061],OUT,g=>g.in([0,0,0],[0,Math.PI/2,0],o=>o.ticks(20,.002,.0036,{weight:.0003})))
  return {still:f,move:{pin:new Form().is('steel').bar([0,0,0],[0,.085,0],.0014,{seg:10}).is('black').bar([0,.078,0],[0,.092,0],.0050,{seg:16})}}},
 pressure(){
  const f=new Form(),C=.135,face=-.017;f.is('rubber').in([0,C,0],[Math.PI/2,0,0],g=>g.loft([[.030,.018],[.036,.015],[.0375,.008],[.0375,-.010],[.0355,-.0175],[.0325,-.0180]],{seg:44}));f.is('white').in([0,C,face-.0008],[Math.PI/2,0,0],g=>g.round(.0320,0,.0008,{seg:40,cham:.0001}))
  f.is('bore').in([0,C,face-.0010],OUT,g=>{for(let k=0;k<=40;k++){const a=(-135+k*6.75)*Math.PI/180;g.in([0,0,0],[0,-a,0],o=>o.box(k%10?.0003:.0007,.0001,k%5?.0022:.0040,[0,0,-.0295+(k%5?-.0005:.0005)],0));if(k%10===0)g.in([Math.sin(a)*.0215,.0001,-Math.cos(a)*.0215],null,o=>o.text(String(k/10),.0056))}g.in([0,.0001,.0195],null,o=>o.text('bar',.004).text('B',.0001))});
  f.is('blue').in([0,C,face-.0010],OUT,g=>{for(let k=17;k<22;k++){const a=(-135+(k+.5)*6.75)*Math.PI/180;g.in([0,0,0],[0,-a,0],o=>o.box(.0034,.0001,.0016,[0,0,-.0262],0))}})
  f.is('brass').bar([0,C-.036,0],[0,C-.052,0],.0065,{seg:6}).is('satin').bar([0,C-.050,0],[0,.024,0],.0045,{seg:18}).is('brass').bar([0,.026,0],[0,.010,0],.0075,{seg:18}).is('rubber').bar([0,.012,0],[0,0,0],.0068,{seg:18,inner:.003});const hand=new Form().is('red').in([0,C,face-.0016],OUT,g=>g.plate([[-.0010,.008],[.0010,.008],[.0003,-.0265],[-.0003,-.0265]],0,.0004,{bevel:.00005}).is('bore').round(.0034,0,.0014,{seg:16}))
  return {still:f,move:{pointer:hand,bleed:new Form().is('brass').bar([0,C-.043,.005],[0,C-.043,.013],.0034,{seg:14})}}},
 meter(){
  const f=new Form();f.is('blue').box(.082,.040,.170,[0,.0205,.085],.009);f.is('grip').box(.072,.0415,.158,[0,.0212,.085],.006);f.is('screen').box(.054,.001,.032,[0,.0422,.036],.0004);f.is('bore').in([.002,.04285,.036],null,g=>g.text('12.64',.017,{weight:.12}));for(let k=0;k<4;k++)f.is(k===3?'blue':'grey').box(.011,.002,.0055,[-.021+k*.014,.0424,.0605],.0008)
  f.is('white');for(const [i,s] of ['V','A','Ohm'.slice(0,1),'V','A','Hz'.slice(0,1)].entries()){const a=-1.6+i*.64;f.in([Math.sin(a)*.0255,.0421,.103-Math.cos(a)*.0255],null,g=>g.text(s.toUpperCase(),.0052))}for(const [x,c] of [[-.022,'red'],[0,'grey'],[.022,'black']])f.is(c).round(.0060,.038,.0432,{seg:18,x,z:.150}).is('bore').round(.0022,.043,.0434,{seg:12,x,z:.150})
  // Leads, coiled beside it.
  for(const [x,c,s] of [[-.022,'red',-1],[.022,'black',1]]){f.is(c).bar([x,.043,.150],[x,.058,.150],.0048,{seg:14}).bend([[x,.057,.150],[x*1.4,.060,.168],[s*.060,.030,.180],[s*.070,.004,.130],[s*.062,.004,.050],[s*.075,.004,-.010],[s*.050,.004,-.040]],.0017,{seg:8,steps:6});f.bend([[s*.050,.0055,-.040],[s*.030,.0065,-.075],[s*.010,.0065,-.110]],.0048,{seg:10,steps:3}).is('steel').bar([s*.010,.0065,-.110],[s*.004,.0065,-.128],.0012,{seg:8})}
  return {still:f,move:{dial:new Form().is('black').round(.0165,.0418,.0490,{seg:30,x:0,z:.103}).is('white').box(.0018,.0006,.012,[0,.0492,.0960],.0002)}}},
 lamp(){
  const f=new Form();f.is('grip').loft([[.0150,.010],[.0172,.014],[.0165,.050],[.0172,.090],[.0180,.118]],{seg:26});f.is('bluegrip').loft([[.0178,.117],[.0190,.119],[.0190,.126],[.0180,.128]],{seg:26,open:true});f.is('dark').box(.036,.172,.030,[0,.214,.002],.006);f.is('lamp').box(.027,.150,.002,[0,.214,-.0135],.0005);f.is('red').box(.010,.014,.003,[0,.100,-.0170],.001)
  return {still:f,move:{hook:new Form().is('steel').bend([[0,.012,0],[0,-.004,0],[0,-.016,.006],[0,-.026,0],[0,-.030,-.012],[0,-.022,-.022]],.0021,{seg:8,steps:5})}}},

 /* ---------- fluids and care ---------- */
 oilcan(){
  const f=new Form();f.is('zinc').loft([[.040,0],[.0445,.002],[.0450,.006],[.0430,.060],[.0300,.082],[.0170,.092],[.0170,.104]],{seg:36});f.is('red').loft([[.0452,.018],[.0455,.019],[.0445,.050],[.0440,.051]],{seg:36,open:true});f.is('brass').round(.0185,.102,.114,{seg:26}).round(.007,.112,.126,{seg:16});f.is('brass').bend([[0,.122,0],[0,.140,-.010],[0,.180,-.060],[0,.215,-.110]],u=>.0044-.0026*u,{seg:10,steps:6});f.is('zinc').bend([[0,.112,.010],[0,.110,.045],[0,.090,.066],[0,.050,.066],[0,.026,.052],[0,.024,.043]],.0052,{seg:10,flat:1,steps:6})
  return {still:f,move:{trigger:new Form().is('zinc').bend([[0,.124,.004],[0,.130,.030],[0,.112,.052],[0,.084,.052]],.0034,{seg:8,steps:5})}}},
 spray(){
  const f=new Form();f.is('zinc').loft([[.029,0],[.0318,.002],[.0325,.006],[.0325,.008]],{seg:36});f.is('blue').loft([[.0325,.008],[.0325,.196]],{seg:36,open:true});f.is('white').loft([[.0329,.070],[.0329,.140]],{seg:36,open:true});f.is('zinc').loft([[.0325,.196],[.0332,.198],[.0325,.201],[.0270,.210],[.0170,.217],[.0165,.221]],{seg:36});f.is('bore');f.in([0,.118,-.0334],OUT,g=>g.text('BRAKE',.0095)).in([0,.102,-.0334],OUT,g=>g.text('CLEANER',.0070))
  for(let k=0;k<3;k++)f.is(k===1?'orange':'white').box(.013,.010,.001,[-.016+k*.016,.052,-.0318-.0006*(k===1)],.0002);return {still:f,move:{button:new Form().is('red').loft([[.0060,.220],[.0085,.222],[.0085,.232],[.0060,.235]],{seg:18}).box(.004,.004,.010,[0,.231,-.007],.001)}}},
 bottle(){
  const f=new Form(),o=(w,d,n=5)=>a=>{const c=Math.abs(Math.sin(a)),s=Math.abs(Math.cos(a));return 1/((c/w)**n+(s/d)**n)**(1/n)};f.is('blue').loft([[o(.048,.028),0],[o(.052,.0325),.004],[o(.0525,.033),.010],[o(.0525,.033),.120],[o(.050,.032),.160],[o(.036,.026),.186],[o(.018,.018,2),.200],[.0165,.208]],{seg:44,crease:40});f.is('white').in([0,.075,.0331],null,g=>g.box(.084,.075,.0006,[0,0,0],.0002)).in([0,.075,-.0331],null,g=>g.box(.084,.075,.0006,[0,0,0],.0002))
  f.is('blue');f.in([0,.092,.0336],[Math.PI/2,0,0],g=>g.text('ENGINE OIL',.0085));f.is('bore').in([0,.070,.0336],[Math.PI/2,0,0],g=>g.text('5W-40',.013));f.is('grey').in([0,.050,.0336],[Math.PI/2,0,0],g=>g.text('1 L',.007));f.is('screen').box(.006,.090,.0008,[-.0465,.100,.0318],.0002)
  return {still:f,move:{cap:new Form().is('black').loft([[.0175,.205],[a=>.0190+.0003*Math.cos(28*a),.206],[a=>.0190+.0003*Math.cos(28*a),.226],[.0175,.2275]],{seg:112,crease:24})}}},
 threadlock(){const f=new Form();f.is('red').loft([[.0150,0],[.0168,.002],[.0170,.005],[.0170,.066],[.0140,.074],[.0080,.079]],{seg:30});f.is('white').loft([[.01712,.018],[.01712,.056]],{seg:30,open:true});f.is('bore').in([0,.040,.0173],[Math.PI/2,0,0],g=>g.text('LOCK',.0075)).in([0,.029,.0173],[Math.PI/2,0,0],g=>g.text('MEDIUM',.0042));f.is('blue').loft([[.0100,.078],[.0105,.079],[.0085,.100],[.0035,.113],[.002,.115]],{seg:22});return {still:f,move:{}}},
 rag(){                                                               // a crumpled cloth: a height field with folds
  const f=new Form(),n=30,t=[],p=(i,j)=>{const u=i/n*2-1,v=j/n*2-1,q=Math.hypot(u,v),k=1-.18*Math.max(0,q-.75)*(1+.8*Math.sin(5*Math.atan2(v,u)+1)),e=Math.max(0,1-(q/1.28)**2.4),fold=Math.abs(Math.sin(3.1*u+1.7*v+.9*Math.sin(2.3*v)))**1.4*.55+Math.abs(Math.sin(2.2*v-3.7*u+1.3*Math.sin(3*u)+.6))**1.6*.45;return [u*.088*k+.006*Math.sin(4*v),.0022+e*(.007+.024*fold)+.0016*(1-e)*fold,v*.070*k+.005*Math.sin(5*u+1)]}
  for(let i=0;i<n;i++)for(let j=0;j<n;j++){const a=p(i,j),b=p(i,j+1),c=p(i+1,j+1),e=p(i+1,j);t.push(...a,...b,...c,...a,...c,...e)}f.is('cloth').faces(t,80);return {still:f,move:{}}},
 funnel(){const f=new Form();return {still:f.is('orange').loft([[.0075,0],[.0085,0],[.0105,.085],[.0640,.150],[.0660,.183],[.0670,.185],[.0655,.186],[.0635,.183],[.0615,.152],[.0085,.087],[.0065,.002]],{seg:40,open:true,crease:40}),move:{}}},
 tray(){const f=new Form();return {still:f.is('chrome').loft([[.0001,.0040],[.060,.0042],[.0690,.0120],[.0730,.0275],[.0745,.0290],[.0760,.0280],[.0720,.0105],[.0620,.0015],[.0560,0],[.0001,0]].reverse(),{seg:44,open:true}).is('rubber').pipe(.050,.030,-.0002,.0012,{seg:32}),move:{}}},
 // Pressure testers for a cylinder: the thread for the hole of the spark plug is the origin, a hose, then one gauge or two on a block.
 tester(t){
  const f=new Form(),m=t.model,[x,y]=m.gauge,plug=g=>g.is('brass').round(.0070,0,.019,{seg:20,cham:.0008}).is('rubber').pipe(.0095,.0068,.0185,.0215,{seg:20}).is('brass').round(.0105,.0215,.0315,{seg:6}).round(.0060,.031,.044,{seg:16})
  plug(f);for(let k=0;k<8;k++)f.pipe(.0074,.0066,.0016+k*.002,.0024+k*.002,{seg:18,cham:.0002});const move={}
  if(m.dials===1){f.is('rubber').bend([[0,.042,0],[0,.085,0],[.030,.140,.004],[-.020,.200,0],[0,y-.075,0],[0,y-.052,0]],.0052,{seg:12,steps:7});f.is('brass').bar([0,y-.056,0],[0,y-.036,0],.0075,{seg:6});dial_(f,[0,y,0],.036,m);move.pointer=needle([0,y,0],.036);move.valve=new Form().is('zinc').bar([.004,y-.046,0],[.017,y-.046,0],.0035,{seg:12})}
  else{f.is('rubber').bend([[0,.042,0],[0,.080,0],[-.045,.130,.006],[-.010,.185,0],[x,y-.070,0],[x,y-.045,0]],.0052,{seg:12,steps:7});f.is('blue').box(.150,.030,.030,[0,y-.050,0],.004);for(const s of [-1,1]){f.is('brass').bar([s*x,y-.040,0],[s*x,y-.030,0],.0075,{seg:6});dial_(f,[s*x,y,0],.032,s<0?m:m.other)}
   f.is('brass').bar([-.074,y-.050,0],[-.098,y-.050,0],.0065,{seg:6}).is('satin').bar([-.096,y-.050,0],[-.118,y-.050,0],.0055,{seg:16});move.pointer=needle([-x,y,0],.032);move.pointer2=needle([x,y,0],.032);move.knob=new Form().is('black').in([0,y-.050,.015],[Math.PI/2,0,0],g=>g.loft([[.006,0],[.006,.008],[a=>.0140+.0006*Math.cos(14*a),.010],[a=>.0140+.0006*Math.cos(14*a),.030],[.0120,.032]],{seg:56,crease:30}))}
  return {still:f,move}},
 beltgauge(){                                                         // pressed on the middle of the belt until it clicks; the arm stays where it was pushed to
  const f=new Form();f.is('black').box(.021,.150,.013,[0,.085,0],.003).box(.030,.014,.020,[0,.007,0],.003).is('rubber').box(.026,.004,.018,[0,.001,0],.001).is('white').box(.0165,.090,.0008,[0,.112,-.0066],0).is('bore').in([-.0070,.072,-.0071],OUT,g=>g.in([0,0,0],[0,Math.PI/2,0],o=>{o.ticks(20,.004,.0055,{weight:.0005});for(let k=0;k<=20;k+=5)o.in([k*.004,0,-.0095],null,u=>u.text(String(k*20),.0036))}))
  f.is('bluegrip').box(.023,.040,.015,[0,.040,0],.003);return {still:f,move:{arm:new Form().is('red').box(.0225,.0030,.0150,[0,.072,0],.0006)}}},
 bleeder(){                                                           // a clear bottle that hangs at the wheel; its hose goes on the nipple of the caliper
  const f=new Form(),c=[0,0,.150];f.is('rubber').pipe(.0062,.0034,0,.022,{seg:16});f.is('glass').bend([[0,.020,0],[0,.050,0],[.012,.120,.030],[.004,.215,.110],[0,.222,.150],[0,.195,.150]],.0038,{seg:10,steps:7});f.in(c,null,g=>{g.is('glass').loft([[.033,.002],[.036,.004],[.036,.118],[.030,.134],[.017,.142],[.017,.150]],{seg:32}).is('orange','#c98a2a').loft([[.0355,.0035],[.0364,.0045],[.0364,.046],[.0355,.047]],{seg:32}).is('white').box(.030,.050,.0010,[0,.085,-.0362],0).is('bore').in([0,.092,-.0369],OUT,o=>o.text('BRAKE',.0070)).in([0,.078,-.0369],OUT,o=>o.text('FLUID',.0070)).is('steel').box(.022,.022,.007,[0,.105,.0385],.002)})
  return {still:f,move:{cap:new Form().is('black').in(c,null,g=>g.loft([[.0185,.146],[a=>.0205+.0004*Math.cos(20*a),.148],[a=>.0205+.0004*Math.cos(20*a),.162],[.0185,.164]],{seg:80,crease:28}))}}},
 pan(){                                                               // 10 litres, with a lip to pour over and two handles
  const f=new Form(),r=(w,d)=>a=>{const c=Math.abs(Math.sin(a)),s=Math.abs(Math.cos(a));return 1/((c/w)**6+(s/d)**6)**(1/6)};f.is('black').loft([[.001,.005],[r(.188,.143),.005],[r(.200,.155),.012],[r(.222,.177),.108],[r(.226,.181),.110],[r(.236,.191),.110],[r(.236,.191),.104],[r(.226,.181),.103],[r(.204,.159),.008],[r(.190,.145),0],[.001,0]].reverse(),{seg:52,crease:34,open:true})
  for(const s of [-1,1])f.is('grip').bend([[s*.232,.106,-.060],[s*.262,.112,-.045],[s*.266,.113,0],[s*.262,.112,.045],[s*.232,.106,.060]],.0085,{seg:10,steps:4});f.is('bore').box(.300,.0010,.210,[0,.0062,0],0);return {still:f,move:{}}},
 depth(){                                                             // the foot stands on the edge, the rod goes down into the hole
  const f=new Form();f.is('satin').box(.100,.010,.012,[0,.005,0],.001).box(.020,.040,.0060,[0,.028,0],.001).is('steel').box(.0205,.004,.0064,[0,.046,0],.0005);f.is('bore').in([-.0060,.010,-.00315],OUT,g=>g.in([0,0,0],[0,Math.PI/2,0],o=>o.ticks(10,.0019,.0040,{weight:.00016})));f.is('black').bar([0,.034,.003],[0,.034,.011],.0050,{seg:14})
  return {still:f,move:{rod:new Form().is('chrome').box(.0090,.180,.0034,[0,.090,-.0002],.0004).is('bore').in([-.0040,.010,-.00205],OUT,g=>g.in([0,0,0],[0,Math.PI/2,0],o=>{o.ticks(150,.001,.0040,{weight:.00016});for(let k=1;k<15;k++)o.in([k*.010,0,-.0058],null,u=>u.text(String(k),.0024))}))}}},
 grease(){const f=new Form();f.is('red').loft([[.0430,0],[.0460,.002],[.0465,.006],[.0465,.052],[.0450,.054],[.0420,.054],[.0420,.030],[.001,.030]],{seg:40,open:true}).is('brass','#b08a4a').loft([[.0419,.0315],[.030,.036],[.016,.0335],[.001,.038]],{seg:26,open:true,crease:70}).is('white').loft([[.04665,.014],[.04665,.040]],{seg:40,open:true}).is('bore').in([0,.027,.0469],[Math.PI/2,0,0],g=>g.text('GREASE',.0090));return {still:f,move:{lid:new Form().is('red').loft([[.0462,.046],[.0482,.046],[.0482,.058],[.0470,.0605],[.0400,.0605],[.0390,.0590],[.001,.0590]],{seg:40,open:true})}}},
 wire(){                                                              // a coil of 0.8 mm steel wire in a flat tin, its end pulled out
  const f=new Form();f.is('zinc').pipe(.0400,.0150,0,.0022,{seg:36}).pipe(.0400,.0150,.0238,.026,{seg:36}).pipe(.0165,.0145,0,.026,{seg:24}).is('steel').loft(Array.from({length:19},(_,k)=>[k%2?.0356:.0344,.0024+k*.00118]),{seg:30,open:true,crease:70});f.is('chrome').bend([[.0350,.012,.004],[.0350,.013,-.020],[.0360,.016,-.050],[.0320,.026,-.080],[.0300,.034,-.115]],.0004,{seg:5,steps:6});return {still:f,move:{}}},
 sealer(){                                                            // a tube, flat and folded at its end, with a nozzle
  const f=new Form(),o=(w,d)=>a=>1/((Math.abs(Math.sin(a))/w)**2+(Math.abs(Math.cos(a))/d)**2)**.5;f.is('grey').loft([[o(.0255,.0012),0],[o(.0255,.0014),.010],[o(.0235,.0090),.050],[o(.0205,.0160),.100],[o(.0190,.0185),.118],[.0185,.121],[.0085,.127],[.0085,.136]],{seg:34}).box(.052,.007,.0042,[0,.0035,0],.001).is('bore').in([0,.080,.0140],[Math.PI/2-.13,0,0],g=>g.text('SEALER',.0062));return {still:f,move:{cap:new Form().is('blue').loft([[.0105,.129],[.0105,.139],[.0060,.150],[.0022,.176],[.0012,.178]],{seg:20})}}},
 glasses(){
  const f=new Form();for(const s of [-1,1]){f.is('blue').bend([[s*.062,.034,.002],[s*.069,.033,.018],[s*.068,.031,.080],[s*.064,.018,.128]],.0021,{seg:8,flat:1.6,steps:6});f.is('glass').in([s*.034,.022,-.004],[0,s*.26,0],g=>g.in([0,0,0],[Math.PI/2,0,0],o=>o.plate([[-.029,.012],[-.022,.018],[.020,.018],[.029,.008],[.028,-.012],[.016,-.019],[-.012,-.017],[-.025,-.006]].map(([a,b])=>[a*(s>0?-1:1),b]),-.0010,.0010,{bevel:.0005})))}
  f.is('blue').bend([[-.064,.036,.004],[-.034,.041,-.004],[0,.040,-.009],[.034,.041,-.004],[.064,.036,.004]],.0022,{seg:8,steps:6});f.is('grey').bend([[-.008,.022,-.004],[0,.034,-.008],[.008,.022,-.004]],.0020,{seg:8,steps:6});return {still:f,move:{}}},
 gloves(){                                                            // a pair, laid flat one on the other
  const f=new Form();for(const [s,x,z,y,q] of [[1,.012,0,0,.10],[-1,-.022,.012,.0135,-.16]])f.in([x,y+.007,z],[0,q,0],g=>{g.is('dark').box(.088,.0125,.095,[0,0,.050],.006);[[-.033,-.052,.0088,-.12],[-.011,-.068,.0095,-.04],[.012,-.064,.0095,.03],[.033,-.046,.0082,.10]].forEach(([u,e,r,a],i)=>g.is(i%2?'dark':'dark').bend([[u,0,.010],[u+a*.02,0,-.02],[u+a*.06,0,e]],r,{seg:12,flat:.66,steps:4}).is('grip').in([u+a*.05,.0062,e*.72],null,o=>o.box(.012,.002,.018,[0,0,0],.0008)));g.is('dark').bend([[s*.036,0,.062],[s*.055,0,.040],[s*.064,0,.008]],.0098,{seg:12,flat:.66,steps:4});g.is('bluegrip').box(.080,.0145,.034,[0,0,.112],.006);g.is('grip').box(.052,.0025,.050,[0,.0068,.044],.001)});return {still:f,move:{}}}
}
// The face of a round gauge that looks to -Z: `top` its end value, `step` between the numbers, `unit`; and its hand.
function dial_(f,[x,y,z],r,{top,step,unit,per=5}){const n=Math.round(top/step)*per,face=z-.0125;f.in([x,y,z],[Math.PI/2,0,0],g=>g.is('black').loft([[r*.86,.013],[r,.010],[r*1.02,.004],[r*1.02,-.0095],[r*.97,-.0135],[r*.90,-.0135],[r*.90,-.0118]],{seg:40}).is('white').round(r*.90,-.0122,-.0116,{seg:36,cham:.0001}));f.is('bore').in([x,y,face],OUT,g=>{for(let k=0;k<=n;k++){const a=(-135+k*270/n)*Math.PI/180;g.in([0,0,0],[0,-a,0],o=>o.in([0,0,-r*(k%per?.84:.80)],null,u=>u.ticks(0,1,k%per?.0020:.0036,{weight:k%per?.0003:.0006})));if(k%per===0)g.in([Math.sin(a)*r*.61,.0001,-Math.cos(a)*r*.61],null,o=>o.text(String(+(k/per*step).toFixed(1)),r*.115))}g.in([0,.0001,r*.56],null,o=>o.text(unit,r*.12))})}
const needle=([x,y,z],r)=>new Form().is('red').in([x,y,z-.0134],OUT,g=>g.plate([[-.0010,r*.2],[.0010,r*.2],[.0003,-r*.74],[-.0003,-r*.74]],0,.0004,{bevel:.00005}).is('bore').round(.0030,0,.0014,{seg:14}))
function handle(f,y,L,r){f.in([0,y,0],[Math.PI/2,0,0],g=>{const o=(k,e=.16)=>a=>k*(1-e*Math.cos(2*a));g.is('ash').loft([[o(.0086),-r*1.02],[o(.0088),r*1.1],[o(.0092,.10),.06],[o(.0108),L*.42],[o(.0140),L*.62],[o(.0130),L*.80],[o(.0152),L*.94],[o(.0140),L*.985],[o(.0105),L]],{seg:24,crease:50});g.is('blue').loft([[o(.01375),L*.905],[o(.01545),L*.907],[o(.01575),L*.935],[o(.0150),L*.939]],{seg:24,open:true})})}
function sweep(f,p,rad,seg){              // a profile along a line in the YZ plane, its corners kept
 const t=[],R=p.map((c,i)=>{const a=p[Math.max(0,i-1)],b=p[Math.min(p.length-1,i+1)],l=Math.hypot(b[1]-a[1],b[2]-a[2]),u=[(b[1]-a[1])/l,(b[2]-a[2])/l],v=[-u[1],u[0]],cut=i&&i<p.length-1?1:1;return Array.from({length:seg+1},(_,j)=>{const e=(j%seg)/seg*TAU,q=rad(e)*cut;return [c[0]+Math.sin(e)*q,c[1]+v[0]*Math.cos(e)*q,c[2]+v[1]*Math.cos(e)*q]})})
 for(let k=0;k+1<R.length;k++)for(let j=0;j<seg;j++)t.push(...R[k][j],...R[k+1][j+1],...R[k][j+1],...R[k][j],...R[k+1][j],...R[k+1][j+1])
 for(const [k,up] of [[0,false],[R.length-1,true]])for(let j=0;j<seg;j++)up?t.push(...p[k],...R[k][j+1],...R[k][j]):t.push(...p[k],...R[k][j],...R[k][j+1])
 return f.faces(t,24)}
// The model of a tool from tools.json: {still, move:{name: form}}. `size` picks one of a set (spanners, keys).
export const model=(tool,size)=>build[tool.model.kind](tool,size)
export const KINDS=Object.keys(build)
