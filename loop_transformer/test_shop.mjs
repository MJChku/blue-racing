// Checks of race/shop without a browser; test_shop.py runs them: node test_shop.mjs FOLDER, where FOLDER holds a copy of the scripts as modules.
import {readFileSync} from 'node:fs'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
const at=n=>pathToFileURL(process.argv[2]+'/'+n).href,use=n=>import(at(n)),d=JSON.parse(readFileSync(process.argv[2]+'/shop/tools.json')),{build}=await use('shop/room.js'),T=await use('shop/tools.js')
const fine=f=>f.p.every(Number.isFinite)&&f.n.every(Number.isFinite)&&f.i.every(i=>i<f.p.length/3)
// Tools: every model is sound, as long as its data says, and starts where it touches the screw.
let triangles=0
for(const t of d.tools){const size=t.model.places?+Object.keys(t.model.places)[0]:undefined,m=T.model(t,size);assert(fine(m.still),t.id);triangles+=m.still.triangles
 for(const x of t.moves||[])if(x.kind!=='slide'||m.move[x.name])assert(x.name in m.move,t.id+' has no '+x.name)
 for(const f of Object.values(m.move))if(f)assert(fine(f),t.id)
 if(t.turn&&!t.turn.axial&&t.turn.lever>.1&&!t.model.places){let far=0;for(let i=2;i<m.still.p.length;i+=3)far=Math.max(far,m.still.p[i]);assert(far>t.turn.lever&&far<t.turn.lever+.16,t.id+' reaches '+far+' for a lever of '+t.turn.lever)}}
assert(triangles<90000,'tools '+triangles)
// The light belongs to the corners of the room in their order.
const {coarse}=await use('shop/kit.js'),of=r=>[r.still,...Object.values(r.moves).filter(m=>m.side&&!m.lift).map(m=>m.form)],room=build(d),lit=of(room),plain=coarse(()=>build(d));assert(lit.every(fine)&&of(plain).every(fine))
for(const [l,n] of [[lit,'shop-light.bin'],[of(plain),'shop-light-low.bin']])assert.equal(l.reduce((n,f)=>n+f.p.length/3,0),readFileSync(process.argv[2]+'/assets/'+n).length,'The room changed: run tools/shop/light.py again')
// For slow computers half of all triangles are gone, and nothing is lost: every tool and every part of the room is still there.
{const all=r=>r.still.triangles+Object.values(r.moves).reduce((n,m)=>n+m.form.triangles,0);assert(all(room)<125000&&all(plain)<.56*all(room),'room '+all(room)+' '+all(plain));let low=0;for(const t of d.tools){const size=t.model.places?+Object.keys(t.model.places)[0]:undefined,m=coarse(()=>T.model(t,size));assert(fine(m.still),t.id);low+=m.still.triangles}assert(low<.60*triangles,'tools '+low+' of '+triangles)}
// Hands: the skin follows its bones and its fingertips are where the solver puts them, whatever the bends.
const H=await use('shop/hand.js'),bin=n=>{const b=readFileSync(process.argv[2]+'/assets/'+n);return b.buffer.slice(b.byteOffset,b.byteOffset+b.length)},gl=H.skins(bin('shop-hands.bin'));assert.equal(gl.length,2);assert(gl[0].i.length/3<11000&&gl[1].i.length/3<4000)
for(const g of gl)for(const bend of [Array(15).fill(0),[0,0,0,1.19,1.46,.95,1.33,1.56,1.01,1.25,1.46,.95,.99,1.26,.81],[.5,.4,.5,.3,.2,.1,.6,.6,.3,.9,.2,.2,.1,1.2,.4,.8,.5]]){
 const M=H.pose(bend),out=[];for(let i=0;i<g.p.length/3;i++){const q=[0,0,0];let sum=0;for(let k=0;k<4;k++){const w=g.w[i*4+k]/255,b=g.b[i*4+k]*16;sum+=w;for(let r=0;r<3;r++)q[r]+=w*(M[b+r]*g.p[i*3]+M[b+4+r]*g.p[i*3+1]+M[b+8+r]*g.p[i*3+2]+M[b+12+r])}assert(Math.abs(sum-1)<1e-6);out.push(q)}
 for(let k=0;k<5;k++){const p=H.bones(k,bend.slice(k*3,k*3+3),bend[15],bend[16]),r=H.FINGERS[k][2],near=Math.min(...out.map(q=>Math.hypot(...q.map((x,i)=>x-p[3][i]))));assert(near>.35*r&&near<1.3*r,`tip of finger ${k}: ${near} for ${r}`)}}
// A hand closes further round a thin bar than round a thick one; its thumb goes round to the other side, near to the first finger and through nothing.
const rod=r=>p=>Math.hypot(p[1]-.032,p[2]-H.PALM-r)-r,sum=l=>l.slice(3,15).reduce((a,b)=>a+b),fist=r=>H.closeRound(rod(r));assert(sum(fist(.010))>sum(fist(.020))&&sum(fist(.020))>sum(fist(.035)))
for(const r of [.0095,.0135,.0185]){const b=fist(r),t=H.bones(0,b,b[15]),f=H.bones(1,b.slice(3)),near=Math.min(...[1,2,3].flatMap(i=>[0,.5,1].map(u=>Math.hypot(...t[3].map((x,k)=>x-f[i-1][k]-(f[i][k]-f[i-1][k])*u)))));assert(b[15]>.5&&t[3][2]>H.PALM+2*r&&t[3][0]<.055,'the thumb comes round '+t[3]);assert(near<.034&&near>.018,'thumb and first finger '+near);for(const p of t.slice(1))assert(rod(r)(p)>.0095)}
// The squares of the sleeve are cut along its folds: over the cut the direction of the cloth changes less than over the other diagonal; and they stay whole.
{const c=new H.Cloth(bin('shop-sleeve.bin'),H.FORE,.055),d=(a,b)=>[0,1,2].reduce((s,k)=>s+c.N[a*3+k]*c.N[b*3+k],0);for(const a of [.2,1.1,2]){c.bend(a);let turned=0;for(let k=0;k<c.i.length;k+=6){const q=new Set(c.i.slice(k,k+6));assert.equal(q.size,4);const two=[...q].filter(x=>c.i.slice(k,k+6).filter(y=>y===x).length===2),one=[...q].filter(x=>!two.includes(x));assert(two.length===2&&d(...two)>=d(...one)-1e-6);turned+=two[0]===c.i[k]?1:0}assert(turned>200)}}
// The pad of the thumb lies on a finger or on the bar and does not hang in the air; with a caliper it is at the wheel of the slide.
{const A=await use('shop/arms.js'),{Matrix4,Vector3,Quaternion}=await use('assets/three.js'),tip=b=>{const p=H.bones(0,b,b[15]);return p[2].map((x,i)=>x+(p[3][i]-x)*.85)}
 const lies=(q,a,b)=>{const u=b.map((x,i)=>x-a[i]),t=Math.max(0,Math.min(1,u.reduce((s,x,i)=>s+x*(q[i]-a[i]),0)/u.reduce((s,x)=>s+x*x,0)));return Math.hypot(...q.map((x,i)=>x-a[i]-u[i]*t))}
 for(const r of [.004,.0095,.0135,.0185]){const b=fist(r),q=tip(b),away=Math.min(rod(r)(q),...[1,2,3,4].flatMap(k=>{const p=H.bones(k,b.slice(3*k));return [0,1,2].map(j=>lies(q,p[j],p[j+1])-H.FINGERS[k][2])}))-H.FINGERS[0][2];assert(Math.abs(away)<.0015,'pad of the thumb '+away)}
 const g=d.tools.find(t=>t.id==='caliper').grips[0],m=new Matrix4().setPosition(0,.1,0),h=A.hold(g,m),i=new Matrix4().compose(new Vector3(...h.at),new Quaternion(h.at[4],h.at[5],h.at[6],h.at[3]),new Vector3(1,1,1)).invert(),w=new Vector3(...g.push).applyMatrix4(m).applyMatrix4(i).toArray(),q=tip(h.bend);assert(Math.hypot(...q.map((x,k)=>x-w[k]))<.020,'thumb and wheel of the caliper')}
// Thumb and two fingers hold a nut with their pads, from two sides.
{const c=[.022,.050,.082],f=[0,.548,.837],nut=p=>{const q=p.map((x,i)=>x-c[i]),t=q[1]*f[1]+q[2]*f[2],a=Math.hypot(...q.map((x,i)=>x-f[i]*t))-.0105,b=Math.abs(t)-.006;return Math.hypot(Math.max(a,0),Math.max(b,0))+Math.min(Math.max(a,b),0)},b=H.pinch(nut,c),tip=k=>{const p=H.bones(k,b.slice(k*3),k?0:b[15]);return p[2].map((x,i)=>x+(p[3][i]-x)*.85)},side=k=>tip(k).map((x,i)=>x-c[i]);for(const k of [0,1,2])assert(Math.abs(nut(tip(k))-H.FINGERS[k][2])<.0015,'pad '+k+' '+nut(tip(k)));assert(side(0).reduce((s,x,i)=>s+x*(side(1)[i]+side(2)[i]),0)<0)}
// The folds of the sleeve belong to an arm of these lengths.
{const c=new H.Cloth(bin('shop-sleeve.bin'),H.FORE,.055),low=new H.Cloth(bin('shop-sleeve.bin'),H.FORE,.055,2);assert(c.bend(.3)&&!c.bend(.3)&&c.bend(1.7));assert(c.p.every(Number.isFinite)&&low.i.length<c.i.length/3);for(let i=0;i<c.n;i++){const r=Math.hypot(c.p[i*3],c.p[i*3+2]);assert(r>.018&&r<.14,'cloth at '+r)}}
// What lies on the bench lies on it: nothing hangs over the edge or sinks into the wood.
{const {Vector3,Quaternion}=await use('assets/three.js'),v=new Vector3(),q=new Quaternion(),[b]=d.room.boxes;for(const t of d.tools)if(t.home?.on==='bench'){const m=T.model(t);let low=9;q.set(t.home.turn[1],t.home.turn[2],t.home.turn[3],t.home.turn[0]);for(const f of [m.still,...Object.values(m.move)])if(f?.p)for(let i=0;i<f.p.length;i+=3){v.set(f.p[i],f.p[i+1],f.p[i+2]).applyQuaternion(q);const z=v.z+t.home.at[2];low=Math.min(low,v.y+t.home.at[1]);assert(z<-5.305&&z>-6,t.id+' hangs over the edge, z '+z)}assert(low>.946&&low<.962,t.id+' does not lie on the bench, y '+low)}}
// The mechanic: bones keep their length, joints their limits, nothing goes through the floor, a foot on the floor stays where it is.
{const B=await use('shop/body.js'),far=(a,b)=>Math.hypot(...a.map((x,i)=>x-b[i])),hand=(x,y,z)=>({at:[x,y,z,1,0,0,0]}),poses=[]
 for(let y=1.42;y>.71;y-=.05)for(const lean of [0,.12,.25,.40])if(y<1.42-lean*.4)poses.push({body:[.4,-1,.7,y,lean,0],hands:[hand(.2,y-.3,-.6),hand(.6,y-.3,-.6)]});for(let w=0;w<1.36;w+=.04)poses.push({body:[0,w,0,1.42,0,w],going:1});poses.push({body:[0,0,0,B.CREEPER,0,0],lie:1})
 for(const p of poses){const s=B.stand(p),{J}=s,say=JSON.stringify(p.body)+' ';for(const n of ['right','left']){assert(Math.abs(far(J['hip.'+n],J['knee.'+n])-B.THIGH)<.035&&Math.abs(far(J['knee.'+n],J['ankle.'+n])-B.SHIN)<.035,say+'leg '+far(J['hip.'+n],J['knee.'+n])+' '+far(J['knee.'+n],J['ankle.'+n]));assert(J['ankle.'+n][1]>.06&&J['knee.'+n][1]>.07&&J['toes.'+n][1]>.008,say+'floor');assert(J['ankle.'+n][1]<.24,say+'foot in the air')}
  for(const [k,v] of Object.entries(B.angles(s))){const [a,b]=B.JOINTS[k][2].bend;assert(v>a-1.5&&v<b+1.5,say+k+' '+v.toFixed(0))}for(const m of [s.bones.body,s.bones.head,...s.bones.boots])assert(m.every(Number.isFinite))}
 // A hand out of reach takes the shoulder with it; on the way down no joint jumps, and the knee that carries him ends on the floor.
 {const {J}=B.stand({body:[1.85,1.28,-1.5708,.93,.14,0],hands:[hand(1.27,.36,1.36),hand(1.30,.42,1.02)]});for(const n of ['right','left'])assert(far(J['shoulder.'+n],J['elbow.'+n])<B.UPPER+.01,'the sleeve lets go of the shoulder');assert(J['knee.left'][1]<.085,'the knee hangs in the air')}
 {let last=null;for(let y=1.42;y>.70;y-=.002){const {J}=B.stand({body:[0,0,0,y,.12,0]});if(last)for(const k in J)assert(far(J[k],last[k])<.03,k+' jumps at '+y);last=J}}
 let old=null;for(let w=.13;w<.45;w+=.02){const z=B.stand({body:[0,w,0,1.42,0,w],going:1}).J['ankle.right'][2];if(old!==null)assert(Math.abs(z-old)<.004,'the foot slips '+(z-old));old=z}
 // His skins: whole, every corner held by bones that exist, and the sleeve ends inside the shoulder.
 const l=B.parts(bin('shop-figure.bin'));assert.equal(l.length,7);[11,11,2,2,2,2,2].forEach((n,k)=>{const d=l[k],c=d.p.length/3;assert(d.i.every(i=>i<c)&&d.b.every(b=>b<n));for(let i=0;i<c;i++)assert.equal(d.w[i*4]+d.w[i*4+1]+d.w[i*4+2]+d.w[i*4+3],255)});for(const k of [0,2,4])assert(l[k+1].i.length<l[k].i.length*.45,'the low one is not low')
 const c=new H.Cloth(bin('shop-sleeve.bin'),H.FORE,.055);c.bend(.2);for(let i=c.n-c.across;i<c.n;i++)assert(Math.hypot(c.p[i*3],c.p[i*3+2])<.068,'the sleeve stands out of the shoulder');const g=new H.Cloth(bin('shop-leg.bin'),B.SHIN,.085);g.bend(1.4);assert(g.p.every(Number.isFinite)&&Math.max(...g.p.filter((_,i)=>i%3===1))>.80)}
// Sounds follow their numbers.
const {Workshop}=await use('shop/noise.js'),hear=(f,s=1,sr=24000)=>{const w=new Workshop(sr),n=s*sr|0,L=new Float32Array(n),R=new Float32Array(n);f(w);for(let i=0;i+128<=n;i+=128)w.run(L.subarray(i,i+128),R.subarray(i,i+128));assert(L.every(Number.isFinite));let e=0,z=0;for(let i=1;i<n;i++){e+=L[i]*L[i];z+=(L[i]-L[i-1])**2}return {loud:Math.sqrt(e/n),pitch:Math.sqrt(z/e)*sr/2/Math.PI,peak:Math.max(...L.map(Math.abs)),w}}
const hit=o=>hear(w=>w.hit(o));assert(hit({mass:2,speed:1}).loud>2*hit({mass:.01,speed:1}).loud);assert(hit({mass:.1,speed:3}).loud>1.3*hit({mass:.1,speed:.5}).loud)
assert(hit({mass:.006,speed:1.5,on:'tray'}).pitch>2*hit({mass:5,speed:.6,of:'alloy',on:'bench'}).pitch)
assert(hear(w=>w.click({torque:10})).pitch>hear(w=>w.click({torque:600})).pitch)
assert(hear(w=>w.set('screw',{speed:.4,torque:300})).loud>5*hear(w=>w.set('screw',{speed:.4,torque:.5})).loud,'only a tight screw creaks')
assert(hear(w=>w.set('gun',{speed:60,blows:38,torque:500})).loud>2*hear(w=>w.set('gun',{speed:60,blows:0})).loud)
for(const o of [{mass:20,speed:3,on:'floor'},{mass:20,speed:4,on:'tray'}])assert(hit(o).peak<1.5,'too loud '+hit(o).peak)
{const w=hear(w=>{w.set('lift',{speed:.03,load:9000});w.set('ratchet',{speed:5,teeth:72})},.5).w;w.set('lift',{speed:0,load:0});w.set('ratchet',{speed:0});const l=new Float32Array(128);for(let i=0;i<3000;i++)w.run(l,new Float32Array(128));assert(w.quiet&&l.every(x=>Math.abs(x)<1e-3),'it goes on for ever')}
console.log('ok',triangles,room.still.triangles)
// Shapes for further away: far fewer corners, no place further off than allowed, light from the same side, and all of it the corners that were there.
{const {thin}=await use('shop/thin.js'),P=[],N=[],I=[],n=48,m=24,R=.10;for(let j=0;j<=m;j++)for(let i=0;i<=n;i++){const a=i/n*2*Math.PI,b=(j/m-.5)*Math.PI,q=[Math.cos(a)*Math.cos(b),Math.sin(b),Math.sin(a)*Math.cos(b)];N.push(...q);P.push(...q.map(x=>x*R))}
 for(let j=0;j<m;j++)for(let i=0;i<n;i++){const a=j*(n+1)+i,b=a+n+1;I.push(a,b,a+1,a+1,b,b+1)}
 const l=thin(Float32Array.from(P),Float32Array.from(N),Uint32Array.from(I),[.001,.004],.94,.010);assert.equal(l.length,3);let was=I.length
 l.forEach((o,k)=>{assert(o.length>20&&o.length<was*.75,'list '+k+' has '+o.length/3);was=o.length;for(let t=0;t<o.length;t+=3){const c=[0,1,2].map(q=>(P[o[t]*3+q]+P[o[t+1]*3+q]+P[o[t+2]*3+q])/3),h=Math.hypot(...c);assert(R-h<[.004,.012,.030][k],'list '+k+' is '+(R-h));const u=[0,1,2].map(q=>P[o[t+1]*3+q]-P[o[t]*3+q]),v=[0,1,2].map(q=>P[o[t+2]*3+q]-P[o[t]*3+q]),w=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]];assert(w[0]*c[0]+w[1]*c[1]+w[2]*c[2]>0,'inside out')}})}
// The line between two colours stays where it is, and the colours do not mix.
{const {thin,print,alike}=await use('shop/thin.js'),n=40,P=[],N=[],I=[],C=[];for(let j=0;j<=n;j++)for(let i=0;i<=n;i++){P.push(i/n*.2,0,j/n*.2);N.push(0,1,0);C.push(...(j<17?[20,20,200,255]:[90,50,30,255]))}
 for(let j=0;j<n;j++)for(let i=0;i<n;i++){const a=j*(n+1)+i,b=a+n+1;I.push(a,b,a+1,a+1,b,b+1)}const a=[Float32Array.from(P),Float32Array.from(N),Uint32Array.from(I),[.002],.9,0],[o]=thin(...a,Uint8Array.from(C)),[plain]=thin(...a);assert(plain.length<I.length*.1&&o.length<I.length*.1,'nothing saved: '+o.length/3)
 let mixed=0;for(let t=0;t<o.length;t+=3){const c=[0,1,2].map(q=>C[o[t+q]*4]),z=[0,1,2].map(q=>P[o[t+q]*3+2]);if(new Set(c).size>1){mixed++;assert(Math.max(...z)-Math.min(...z)<.0095,'the edge of the colour has teeth')}}assert(mixed)
 // The mark of a shape: the same with another start of the triangles and the last digits of another sine, different with a hole or a moved part.
 const mark=(p,i,clear=false)=>[...print([{P:Float32Array.from(p),I:i,clear}]),1,2,3,0,0,0,1000,1,2,3],m=mark(P,I);assert(alike(m,mark(P.map((x,i)=>x+(i%2?1e-7:-1e-7)),[...I.slice(3),...I.slice(0,3)])));assert(!alike(m,mark(P,I.slice(6))));assert(!alike(m,mark(P,I,true)));assert(!alike(m,mark(P.map((x,i)=>i>2400&&i%3===1?x+.01:x),I)))
 const moved=[...m];moved[19]+=20;assert(alike(m,moved,true)&&!alike(m,moved))}
// What the mechanic wears: fewer triangles from further away, an even plainer list for the shadow, and nothing of that list in the picture.
{const T=await use('assets/three.js'),{limb}=await use('shop/arms.js'),{SHIN}=await use('shop/body.js'),b=readFileSync(process.argv[2]+'/assets/shop-leg.bin'),l=limb(b.buffer.slice(b.byteOffset,b.byteOffset+b.length),SHIN,.085,new T.MeshBasicMaterial(),undefined,new T.Vector3());l.bend(1)
 const g=new T.Group(),c=new T.PerspectiveCamera(40),r={domElement:{height:800,clientHeight:800}},n=[];g.add(l.m);for(const z of [.5,2.8,6]){c.position.z=z;c.updateMatrixWorld();l.m.onBeforeRender(r,null,c);n.push(l.m.geometry.drawRange.count)}
 assert(n[0]>3*n[1]&&n[1]>2*n[2],n.join());const [s]=l.m.children;assert(!l.m.castShadow&&s.castShadow);s.onBeforeShadow();assert(l.m.geometry.drawRange.count<n[2]);s.onBeforeRender();assert.equal(l.m.geometry.drawRange.count,0)}
// The second mechanic: his numbers follow those of the first one; without them nobody is drawn; between two pictures he goes the short way round.
{const S=await use('second.js'),one=Array(92).fill(0),him=(yaw,x)=>[x,2,yaw,1.4,.1,3,0,1.68, 0,1,0, .1,.2, ...[0,1].flatMap(h=>[h,1,x,0,0,0,1,...Array(17).fill(.2),2,40+h])]
 assert.equal(S.helper(one),null);const a=S.helper([...one,...him(3.1,0)]),b=S.helper([...one,...him(-3.1,1)]);assert.equal(one.length+him(0,0).length,157)
 assert.deepEqual([a.tall,a.body.length,a.hands.map(h=>h.kind),a.hands.map(h=>h.i),a.hands[1].at[0],a.hands[1].bend.length],[1.68,6,[2,2],[40,41],1,17])
 const m=S.halfway(a,b,.5,(p,q,t)=>p.map((x,i)=>x+(q[i]-x)*t));assert(Math.abs(m.body[0]-.5)<1e-9&&Math.abs(Math.abs(m.body[2])-Math.PI)<1e-9);assert.equal(S.halfway(null,b,.5),b);assert.equal(S.halfway(a,null,.5),null)
 // He is drawn while he is there, holds the part with both hands, and goes out of the picture with the numbers.
 const got=[],stub=()=>({root:{}}),figure={root:{},pose:o=>got.push(o)},arms={right:stub(),left:stub(),show:h=>got.push(h)},film={speed:1,hurry:false},s=S.createSecond({root:{},figure,arms,relax:q=>q,film})
 assert(s.frame(.03,{body:[1,2,0,1.4,0,0],second:b},true));assert.deepEqual(got[0].body,b.body);assert(figure.root.visible&&got[1].every(h=>h.kind===2));assert(!s.frame(.03,{body:[1,2,0,1.4,0,0],second:null},true)&&!figure.root.visible)}
