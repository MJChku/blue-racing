// The mechanic as others see him: body in overalls, head with cap, boots. node tools/shop/figure.mjs OUT writes the numbers that race/shop/figure.js reads (Node 22).
// Standing, looking along +z, y up, x to his left, the floor at 0. Lengths of a man of 1.75 m in boots (DIN 33402-2, 50th percentile). Legs and sleeves are tubes of
// cloth from cloth.cpp and are not in here; body and boots close them.
import {writeFileSync} from 'node:fs'
import {BODY,HEAD,BOOT} from '../../loop_transformer/race/shop/body.js'
import {hypot,min,max,abs,sin,cos,clamp,ease,mix,bump,blend,bone,egg,net,thin,slope,settle} from './solid.mjs'
const {sqrt}=Math,cut=(a,b,k)=>-blend(-a,b,k),ball=(x,y,z,c,r)=>hypot(x-c[0],y-c[1],z-c[2])-r,rgb=c=>[1,3,5].map(i=>parseInt(c.slice(i,i+2),16))
const NAVY=rgb('#202e42'),SKIN=rgb('#c99776'),ROSY=rgb('#c08068'),LIP=rgb('#b3705f'),HAIR=rgb('#3a2a20'),CAP=rgb('#1f3f86'),RUBBER=rgb('#141517'),LEATHER=rgb('#2a2522'),TOE=rgb('#1b1c1e'),SHIRT=rgb('#8f959b'),FRAME=rgb('#15171a'),LENS=rgb('#dfe8ee')
// ---------- body: bones 0 pelvis, 1 waist, 2 chest, 3 and 4 the halves of the shoulders (right, left), 5 and 6 the halves of the thighs,
// 7 and 8 the thighs, 9 and 10 the upper arms; their places stand in body.js
function plain(X,y,z){
 const x=abs(X);let g=egg(x,y,z,[0,.965,-.010],[.166,.125,.118]);
 g=blend(g,egg(x,y,z,[.070,.900,-.045],[.092,.095,.092]),.05);g=blend(g,bone(x,y,z,[.088,.93,-.004],[.0925,.845,.000],.098,.0985),.04);g=blend(g,bone(x,y,z,[.093,.845,.000],[.097,.790,.000],.0980,.083),.02)
 g=blend(g,egg(x,y,z,[0,1.095,.004],[.156,.15,.116]),.06);g=blend(g,egg(x,y,z,[0,1.285,-.006],[.170,.17,.122]),.06);g=blend(g,egg(x,y,z,[.070,1.33,.045],[.085,.075,.070]),.05)
 g=blend(g,bone(x,y,z,[.030,1.462,-.032],[.170,1.411,-.010],.056,.0605),.05);g=blend(g,egg(x,y,z,[0,1.425,-.045],[.075,.055,.055]),.04);g=blend(g,egg(x,y,z,[.09,1.38,-.055],[.095,.10,.065]),.04)
 return g}
function overall(X,y,z){
 const x=abs(X);let g=plain(X,y,z);const a=Math.atan2(X,z)
 // Loose cloth: it hangs over the belt, is pulled from the arms to the chest and from the crotch to the hips.
 g-=.0045*ease((y-1.045)/.05)*ease((1.24-y)/.10);g+=.0028*bump((y-1.045)/.020)
 g-=.0040*bump((y-1.10)/.045)*sin(a*9+sin(a*4+y*30)*1.4)*(.6+.4*sin(y*95+a*3));g-=.0032*bump((y-.985)/.045)*sin(a*11+1+sin(a*3)*1.2)
 g-=.0020*bump((hypot(x-.165,y-1.33)-.075)/.045)*sin((x*48-y*66)+sin(X*17+z*21)*1.1);g-=.0034*bump((y-.925)/.040)*sin(x*95+y*120*Math.sign(z+.001)+sin(X*31))*ease((x-.01)/.03)
 g-=.0030*bump((y-1.24)/.10)*sin(y*70+x*40*(z>0?1:-1)+sin(X*19)*1.5)*(.5+.5*sin(X*23+z*9))
 // The opening for the neck; the collar is a strip of its own.
 g=max(g,-max(hypot(X/1.02,z+.026+.25*(y-1.48))-.0660,1.440-.42*(z+.026)-y))
 return g}
// ---------- head: bones 0 neck, 1 head
const DOWN=.020                                              // the head was drawn this much too high
function face(X,Y,z){
 const x=abs(X),y=Y+DOWN;let g=egg(x,y,z,[0,1.692,-.014],[.0765,.086,.096]);g=blend(g,egg(x,y,z,[0,1.634,.022],[.0650,.080,.0670]),.030)
 g=blend(g,bone(x,y,z,[.0460,1.606,.000],[.0120,1.5630,.063],.0165,.0172),.030);g=blend(g,egg(x,y,z,[0,1.5600,.0725],[.0175,.0135,.0135]),.014)
 g=blend(g,egg(x,y,z,[.0400,1.6340,.0585],[.0205,.0150,.0165]),.022);g=blend(g,egg(x,y,z,[.0425,1.6110,.0375],[.0185,.0280,.0235]),.032);g=blend(g,egg(x,y,z,[.0330,1.5850,.0530],[.0150,.0170,.0140]),.026)                                                   // cheek
 g=blend(g,bone(x,y,z,[.0060,1.6795,.0800],[.0420,1.6825,.0610],.0088,.0080),.014)                                      // brow
 g=cut(g,egg(x,y,z,[.0325,1.6605,.0930],[.0190,.0118,.0185]),.009);g=cut(g,egg(x,y,z,[.0170,1.6630,.0960],[.0070,.0090,.0150]),.008)              // socket, deeper beside the nose
 g=blend(g,egg(x,y,z,[.0325,1.6600,.0640],[.0165,.0124,.0150]),.004);g=cut(g,egg(x,y,z,[.0325,1.6597,.0810],[.0128,.0040,.0060]),.0012)                                                   ;g=blend(g,egg(x,y,z,[.0325,1.6500,.0672],[.0160,.0062,.0098]),.0035)  // the lids over the ball
 g+=.0011*bump((y-1.6668+.10*(x-.0325)**2*60)/.0011)*ease((.0165-abs(x-.0325))*220)*ease((z-.055)*80)                   // crease of the upper lid
 g+=.0007*bump((y-1.6492-(x-.0325)**2*9)/.0016)*ease((.0165-abs(x-.0315))*220)*ease((z-.055)*80)                        // and below the eye
 g=blend(g,bone(x,y,z,[0,1.6720,.0790],[0,1.6420,.0925],.0062,.0070),.009);g=blend(g,egg(x,y,z,[0,1.6300,.0970],[.0092,.0088,.0098]),.007)          // back and tip of the nose
 g=blend(g,egg(x,y,z,[.0122,1.6268,.0865],[.0058,.0068,.0092]),.0045);g+=.0020*bump(hypot((x-.0064)/.0032,(z-.0895)/.0050))*ease((1.6245-y)*300)*ease((y-1.6110)*300)          // wings, nostrils
 g=blend(g,egg(x,y,z,[0,1.5950,.0700],[.0320,.0220,.0160]),.018)                                                       // mouth
 g+=.0008*bump(x/.0050)*bump((y-1.6075)/.0050)*ease((z-.07)*90)                                                         // the groove under the nose
 {const bow=1.5985+.0016*bump((x-.0060)/.0050)-.0006*bump(x/.0025);g=blend(g,bone(x,y,z,[.0030,bow,.0833],[.0225,1.5974,.0715],.0038,.0014),.0050);g=blend(g,bone(x,y,z,[0,1.5880,.0828],[.0215,1.5946,.0712],.0047,.0016),.0050)
  g+=.0006*bump((y-1.5934-x*x*6.0)/.0018)*ease((z-.05)*80)*ease((.0270-x)*110);g+=.0012*bump((y-1.5790)/.0045)*bump(x/.016)*ease((z-.05)*80)}      // lips, the line between them, the hollow over the chin
 g+=.0010*bump((x-.0275-(1.618-y)*.42)/.0040)*bump((y-1.610)/.013)*ease((z-.05)*60)                                    // the fold beside a smile
 {const e=egg(x-.18*(z+.006),y-.12*(z+.006),z,[.0765,1.6500,-.0060],[.0070,.0270,.0165]),h=egg(x,y,z,[.0840,1.6530,-.0010],[.0055,.0175,.0095]);g=blend(g,cut(e,h,.005),.006)}      // ear
 g=blend(g,bone(x,Y,z,[0,1.42,-.020],[0,1.590,-.020],.0540,.0510),.020);g=blend(g,bone(x,Y,z,[.012,1.465,.028],[.052,1.585,-.016],.0110,.0110),.018);g=blend(g,egg(x,Y,z,[0,1.525,.034],[.011,.012,.011]),.018)
 return g}
const hairy=(x,Y,z)=>{x=abs(x);const y=Y+DOWN,line=1.655+.055*ease((z-.012)/.03)+.022*ease((.010-z)/.02)*ease((.034-abs(z+.006))/.012)-.075*ease((-.050-z)/.03)-.016*bump((z-.020)/.007);return ease((y-line)/.006+.5)*ease((.0785-x)/.002+.5)}
const crown=(x,Y,z)=>{const y=Y+DOWN;return max(egg(x,y,z,[0,1.696,-.014],[.0825,.0915,.1025]),1.700+.10*(z+.01)-y)}
function head(x,y,z){return min(face(x,y,z)-.0045*hairy(x,y,z)*(.85+.15*sin(abs(x)*900+z*300)*sin(y*700)),crown(x,y,z))}
// ---------- boot of the right foot, seen from its ankle: bones 0 foot, 1 toes
function boot(x,y,z){
 const w=x+.006*ease((z-.05)/.08);let g=bone(w,y,z,[0,.075,-.012],[0,-.01,-.012],.052,.050);g=blend(g,egg(w,y,z,[0,-.030,-.030],[.0410,.046,.045]),.03);g=blend(g,bone(w,y,z,[0,-.005,.010],[-.002,-.034,.110],.046,.0365),.03);g=blend(g,egg(w,y,z,[-.002,-.034,.142],[.0480,.0340,.0560]),.02)
 g-=.0022*bump((hypot(y+.034,(z-.142)*.7)-.0)/.001)*0;g+=.0018*bump((z-.108-.15*(y+.034))/.0030)*ease((y+.055)*60)                                        // edge of the toe cap
 g-=.0022*sin((y-z*.55)*170)*bump((z-.040)/.035)*ease((y+.03)*40);g-=.0030*bump((y-.075)/.010)                                                          // creases, padded edge
 const L=clamp((z+.075)/.27,0,1),half=.0345+.0150*sin(Math.PI*clamp((L-.28)/.95,0,1))-.004*bump((L-.35)/.14),end=hypot(max(0,abs(z-.062)-.095),0),sole=max(hypot(max(0,abs(w+.002)-half+.026),max(0,abs(z-.062)-.136+.026))-.026-.004,abs(y+.0635)-.0115);g=blend(g,sole,.004)
 return max(g,-(y+.075),y-.088)}                                                                            // the shaft is closed, with a sock in it
const BOX={overall:[[-.29,.69,-.21],[.29,1.53,.21]],head:[[-.10,1.40,-.135],[.10,1.80,.125]],boot:[[-.075,-.085,-.095],[.075,.10,.215]]}
// ---------- which bones a corner follows, four at most
const near=(l)=>{const q=l.sort((a,b)=>b[1]-a[1]).slice(0,4),s=q.reduce((a,b)=>a+b[1],0);while(q.length<4)q.push([0,0]);const o=q.map(a=>Math.round(a[1]/s*255));o[0]+=255-o.reduce((a,b)=>a+b);return [q.map(a=>a[0]),o]}
const share={
 overall(x,y,z){const up=ease((y-.965)/.12),top=ease((y-1.07)/.14),arm=ease((abs(x)-.105)/.075)*ease((y-1.27)/.10),far=ease((abs(x)-.180)/.045)*ease((y-1.31)/.06),leg=ease((.965-y)/.085)*ease((abs(x)+.035)/.06),low=ease((.895-y)/.075)*ease(abs(x)/.05),side=.5+.5*ease(abs(x)/.03),r=x<0;return near([[0,(1-up)*(1-leg)],[1,up*(1-top)],[2,top*(1-arm)],[r?3:4,top*arm*(1-far)],[r?9:10,top*arm*far],[r?5:6,(1-up)*leg*(1-low)*side],[r?6:5,(1-up)*leg*(1-low)*(1-side)],[r?7:8,(1-up)*leg*low]])},
 head(x,y,z){const t=ease((y-1.48-.25*(z+.01))/.075);return near([[0,1-t],[1,t]])},
 boot(x,y,z){const t=ease((z-.098)/.050);return near([[0,1-t],[1,t]])}}
const tint={
 overall:(x,y,z)=>hypot(x/1.02,z+.026+.25*(y-1.48))<.0665&&y>1.41?[...SHIRT,0]:[...NAVY,0],
 head(x,Y,z){if(crown(x,Y,z)<face(x,Y,z)-.0045*hairy(x,Y,z)-.0004)return [...CAP,90];const y=Y+DOWN,red=max(bump((abs(x)-.040)/.016)*bump((y-1.620)/.016)*ease((z-.04)*40),bump(x/.012)*bump((y-1.628)/.012)*ease((z-.09)*150)*.8,ease((abs(x)-.072)*200)*.8*ease((.03-abs(y-1.645))*100));let c=SKIN.map((v,i)=>mix(v,ROSY[i],.22*red));return [...c.map(Math.round),115]},
 boot(x,y,z){return y<-.0575||y>.0868?[...RUBBER,40]:z>.108+.15*(y+.034)?[...TOE,130]:[...LEATHER,110]}}
export function part(name,want,cell){
 const f={overall,head,boot}[name],[lo,hi]=BOX[name],even=name==='head',a=even?[-(Math.ceil(hi[0]/cell)+.5)*cell,lo[1],lo[2]]:lo;let m=net(f,a,hi,cell)
 // A face is thinned out on one side, with the middle line kept, and mirrored.
 if(even){const id=new Map(),p=[],t=[];for(const c of m.t){if(c.some(i=>m.p[i][0]<-1e-6))continue;t.push(c.map(i=>{if(!id.has(i)){id.set(i,p.length);p.push([abs(m.p[i][0])<1e-6?0:m.p[i][0],m.p[i][1],m.p[i][2]])}return id.get(i)}))}
  m=thin({p,t},want/2,q=>q[0]===0);const n=m.p.length,other=m.p.map((q,i)=>q[0]===0?i:-1);let k=n;m.p.forEach((q,i)=>{if(other[i]<0)other[i]=k++});m={p:[...m.p,...m.p.filter(q=>q[0]!==0).map(q=>[-q[0],q[1],q[2]])],t:[...m.t,...m.t.map(c=>[other[c[0]],other[c[2]],other[c[1]]])]}}
 else m=thin(m,want)
 return {t:m.t,v:m.p.map(q=>{q=settle(f,q,cell*.5,cell*.12);return {p:q,n:slope(f,q,cell*.25),c:tint[name](...q),w:share[name](...q)}})}}
// A strip of cloth or card with two sides: f(u,v) gives a place, u and v from 0 to 1; `shell` its thickness.
function strip(f,nu,nv,shell,colour,weights){
 const v=[],t=[],e=1e-3,at=(u,w)=>{const p=f(u,w),a=f(min(1,u+e),w),b=f(max(0,u-e),w),c=f(u,min(1,w+e)),d=f(u,max(0,w-e)),x=a.map((q,i)=>q-b[i]),y=c.map((q,i)=>q-d[i]),n=[x[1]*y[2]-x[2]*y[1],x[2]*y[0]-x[0]*y[2],x[0]*y[1]-x[1]*y[0]],l=hypot(...n)||1;return [p,n.map(q=>q/l)]}
 for(const s of [1,-1]){const o=v.length;for(let i=0;i<=nu;i++)for(let j=0;j<=nv;j++){const [p,n]=at(i/nu,j/nv),edge=i&&j&&i<nu&&j<nv?1:.35,q=p.map((x,k)=>x+n[k]*s*shell*edge);v.push({p:q,n:n.map(x=>x*s),c:colour(i/nu,j/nv,s),w:weights(...q)})}
  for(let i=0;i<nu;i++)for(let j=0;j<nv;j++){const a=o+i*(nv+1)+j,b=a+nv+1;s>0?t.push([a,b,a+1],[a+1,b,b+1]):t.push([a,a+1,b],[a+1,b+1,b])}}
 return {v,t}}
const join=(...l)=>{const v=[],t=[];for(const m of l){const o=v.length;v.push(...m.v);t.push(...m.t.map(c=>c.map(i=>i+o)))}return {v,t}}
// The collar stands round the neck, folds over and lies open at the throat.
const collar=(fine)=>strip((u,w)=>{const a=(u-.5)*2*(Math.PI-.30),k=abs(u-.5)*2,s=sin(a),c=-cos(a),up=w<.5?w*2:2-w*2,out=ease((w-.42)/.25),r=.0685+.006*(w<.5?w*2:1)+.017*out*ease((w-.5)*2)+.010*ease((k-.8)/.2)*out;return [s*r*1.04,1.441+.046*up*(1-.25*k)+.020*(1-c)*.0+.007*-c-.010*ease((w-.5)*2)-.018*k*k,-.026+c*r*(1.02+.10*k*k)+.012*k*k]},fine?36:14,fine?8:4,.0011,()=>[...NAVY,20],(x,y,z)=>near([[2,1]]))
// The peak of the cap.
const peak=(fine)=>strip((u,w)=>{const a=(u-.5)*2*1.18,s=sin(a),c=cos(a),e=[s*.0815,1.7105-DOWN-.0065*(1-c)*2,-.014+c*.1012],long=.062*Math.max(0,cos(a*1.30))**.8;return [e[0]*(1+.02*w),e[1]-.010*w*w*(.5+.5*c)-.012*s*s*w*long/.062,e[2]+long*w-.004*(1-w)]},fine?18:8,fine?5:2,.0016,()=>[...CAP,70],()=>near([[1,1]]))
// The seam round the edge of the cap, over the line where cap and head meet.
const band=fine=>strip((u,w)=>{const a=u*2*Math.PI,x=sin(a),z=cos(a),Z=-.014+z*.1037,y=1.6975+.10*(Z+.01)+.0085*w,f=sqrt(max(0,1-((y-1.696)/.0915)**2));return [x*.0838*f,y-DOWN,-.014+z*.1037*f]},fine?44:20,fine?2:1,.0009,()=>[...CAP,70],()=>near([[1,1]]))
// Eyes that look calmly ahead, with lids: white, iris and pupil are colours of one ball.
const eye=(s,fine)=>{const o=[s*.0325,1.6600-DOWN,.0672],r=.0120,n=fine?8:5,ball=strip((u,w)=>{const a=(u-.5)*2.6,b=(w-.5)*1.7;return [o[0]+r*sin(a)*cos(b),o[1]+r*sin(b),o[2]+r*cos(a)*cos(b)]},n*2,n*2,0,()=>[226,222,214,240],()=>near([[1,1]]))
 const lid=(from,to)=>strip((u,w)=>{const a=(u-.5)*3.0,b=mix(from,to*(1-.55*(abs(u-.5)*2)**2)+.0,w);return [o[0]+(r+.0007)*sin(a)*cos(b),o[1]+(r+.0007)*sin(b),o[2]+(r+.0007)*cos(a)*cos(b)]},n*2,fine?5:2,.0005,(u,w)=>[...(w>.90?[140,96,76]:[198,148,117]),110],()=>near([[1,1]]))
 const low=lid(-1.0,-.31);for(const c of low.v)if(c.n[2]>0){const n=[c.n[0]*.8,.25,c.n[2]+.5],h=hypot(...n);c.n=n.map(x=>x/h)}      // the lower lid passes into the cheek without an edge of shade
 return join({v:ball.v.slice(0,ball.v.length/2),t:ball.t.slice(0,ball.t.length/2)},lid(1.05,.30),low)}
// Safety glasses on the bridge of the nose: two clear lenses bent round the face in a thin half frame, pads, and arms that lie on the ears.
const sheet=(x,y)=>.0275+.0705*sqrt(max(0,1-(x/.0810)**2))-.13*(1.6700-y)-.0016*bump(x/.012)
const rim=t=>{const c=cos(t),s=sin(t),x=.0352+.0288*Math.sign(c)*abs(c)**.72,y=1.6560+(s>0?.0145:.0190)*Math.sign(s)*abs(s)**.80+.0020*(c>0?c:0)-.0035*ease((-c-.2)/.8)*(s<0?-1:0);return [x,y]}
const wire=(l,r,seg,colour)=>{const v=[],t=[],n=l.length;l.forEach((p,i)=>{const a=l[max(0,i-1)],b=l[min(n-1,i+1)];let d=b.map((x,k)=>x-a[k]);const h=hypot(...d);d=d.map(x=>x/h);const u=[d[2],0,-d[0]],m=hypot(...u)||1,q=u.map(x=>x/m),w=[d[1]*q[2]-d[2]*q[1],d[2]*q[0]-d[0]*q[2],d[0]*q[1]-d[1]*q[0]],R=Array.isArray(r)?r:[r,r];for(let j=0;j<seg;j++){const e=j/seg*2*Math.PI,N=q.map((x,k)=>x*cos(e)+w[k]*sin(e));v.push({p:p.map((x,k)=>x+q[k]*cos(e)*R[0]+w[k]*sin(e)*R[1]),n:N,c:colour,w:near([[1,1]])})}})
 for(let i=0;i+1<n;i++)for(let j=0;j<seg;j++){const a=i*seg+j,b=i*seg+(j+1)%seg;t.push([a,a+seg,b],[b,a+seg,b+seg])}return {v,t}}
const lens=fine=>join(...[-1,1].map(s=>strip((u,w)=>{const [x,y]=rim(u*2*Math.PI),X=mix(.0345,x,w),Y=mix(1.6545,y,w);return [s*X,Y-DOWN,sheet(X,Y)]},fine?28:14,fine?3:1,.0008,()=>[...LENS,250],()=>near([[1,1]]))))
const frame=fine=>{const at=([x,y],s=1,o=0)=>[s*x,y-DOWN,sheet(x,y)+o],C=[...FRAME,170],n=fine?22:10,k=fine?6:4,l=[]
 for(const s of [-1,1]){l.push(wire(Array.from({length:n+1},(_,i)=>at(rim(mix(3.75,-.55,i/n)),s)),[.0010,.0013],k,C))                                                                                 // over the lens, down to the nose
  const h=at(rim(.35),s);l.push(wire([h,[s*.0668,h[1]+.0002,h[2]-.007],[s*.0752,1.6715-DOWN,.030],[s*.0822,1.6790-DOWN,.000],[s*.0826,1.6765-DOWN,-.016],[s*.0812,1.6600-DOWN,-.034]],[.0010,.0019],k,C))    // arm
  l.push(wire([[s*.0082,1.6600-DOWN,sheet(.0082,1.660)],[s*.0088,1.6560-DOWN,.0905],[s*.0098,1.6520-DOWN,.0893]],[.0007,.0016],k,[150,156,160,190]))}                                                 // pads
 l.push(wire(Array.from({length:7},(_,i)=>{const x=(i-3)/3*.0080,y=1.6655+.0018*(1-(x/.008)**2);return [x,y-DOWN,sheet(x,y)+.0006]}),[.0012,.0014],k,C));return join(...l)}
// Corners, triangles; then places in units of 60 micrometres, normals and a spare byte, colours and shine, bones, shares, corners of the triangles.
export function pack({v,t}){const n=v.length,b=Buffer.alloc(8+n*(6+4+4+4+4)+t.length*6);let o=8;b.writeUInt32LE(n,0);b.writeUInt32LE(t.length,4);for(const c of v)for(const x of c.p){b.writeInt16LE(Math.round(x/6e-5),o);o+=2}
 for(const c of v){for(const x of c.n)b.writeInt8(Math.round(x*127),o++);o++}for(const c of v)for(const x of c.c)b.writeUInt8(x,o++);for(const c of v)for(const x of c.w[0])b.writeUInt8(x,o++);for(const c of v)for(const x of c.w[1])b.writeUInt8(x,o++);for(const f of t)for(const i of f){b.writeUInt16LE(i,o);o+=2}return b}
const out=process.argv[2];if(out){const build=(name,want,cell,fine)=>{const m=part(name,want,cell);return pack(name==='overall'?join(m,collar(fine)):name==='head'?join(m,peak(fine),band(fine),eye(-1,fine),eye(1,fine),frame(fine)):m)},l=[['overall',2600,.0075,1],['overall',900,.0075,0],['head',4200,.0022,1],['head',1000,.0026,0],['boot',900,.0036,1],['boot',330,.0036,0]].map(a=>build(...a));l.push(pack(lens(1)));writeFileSync(out,Buffer.concat(l));console.log(l.map(x=>x.readUInt32LE(4)).join(' '),Buffer.concat(l).length,'bytes')}
