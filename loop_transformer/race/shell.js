// Body panels in other shapes, fitted to the surface of the car model, and the signs painted on it.
// Everything is worked out in the frame of the model: metres, +X left, +Y up, +Z forward. parts/shells.py has the sizes and what they do.
import * as T from './assets/three.js'
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),ease=(a,b,x)=>{x=clamp((x-a)/(b-a),0,1);return x*x*(3-2*x)},mix=(a,b,t)=>a+(b-a)*t

/* ---------- long tail ---------- */
const TAIL={from:-1.71,to:-1.93,length:.24,taper:.038}
// Where a point of the standard car goes. Everything behind the rear wheels moves back and draws in a little towards the end.
export function stretch(p,o=p){
 const t=ease(TAIL.from,TAIL.to,p[2]),x=p[0],y=p[1];o[2]=p[2]-TAIL.length*t
 o[0]=x-Math.sign(x)*TAIL.taper*t*ease(.45,1.1,Math.abs(x));o[1]=y-TAIL.taper*t*ease(.55,.95,y)+.02*t*ease(.45,.10,y);return o
}
// The same for a whole geometry, whose own origin lies at `at`. Normals turn with the surface.
export function stretched(g,at=[0,0,0]){
 const P=g.attributes.position.array,z=TAIL.from-at[2];let any=false;for(let i=2;i<P.length;i+=3)if(P[i]<z){any=true;break}
 if(!any)return g
 const out=g.clone(),X=out.attributes.position.array,N=out.attributes.normal.array,p=[0,0,0],q=[0,0,0],a=[0,0,0],h=1e-4;out.userData.ranges=g.userData.ranges
 for(let i=0;i<P.length;i+=3){
  if(P[i+2]>=z)continue
  for(let k=0;k<3;k++)p[k]=P[i+k]+at[k]
  stretch(p,q);for(let k=0;k<3;k++)X[i+k]=q[k]-at[k]
  // The field moves x and y by amounts that depend on z too, so its Jacobian is needed: n' = J^-T n.
  const J=[];for(let k=0;k<3;k++){a[0]=p[0];a[1]=p[1];a[2]=p[2];a[k]+=h;stretch(a);J.push([(a[0]-q[0])/h,(a[1]-q[1])/h,(a[2]-q[2])/h])}
  const [u,v,w]=J,n=[N[i],N[i+1],N[i+2]],c=[cross(v,w),cross(w,u),cross(u,v)];let l=0
  for(let k=0;k<3;k++){a[k]=c[0][k]*n[0]+c[1][k]*n[1]+c[2][k]*n[2];l+=a[k]*a[k]}
  l=Math.sqrt(l)||1;for(let k=0;k<3;k++)N[i+k]=a[k]/l
 }
 out.boundingBox=out.boundingSphere=null;return out
}
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]

/* ---------- the surface of the body ---------- */
// The outermost painted surface seen from one side or from above, on a grid of 8 mm.
const CELL=.008,Y0=.05,Z0=-2.1,X0=-1.2
function relief(body,axis,sign,want){
 const [a,b,c]=axis==='x'?[2,1,0]:[2,0,1],A0=Z0,B0=axis==='x'?Y0:X0,w=Math.ceil(4.7/CELL),h=Math.ceil((axis==='x'?1.2:2.4)/CELL),H=new Float32Array(w*h).fill(-9)
 for(const {g,m} of body){
  if(!want.test(m.name))continue
  const P=g.attributes.position.array,I=g.index.array
  for(let i=0;i<I.length;i+=3){
   const p=I[i]*3,q=I[i+1]*3,r=I[i+2]*3;if(Math.max(P[p+c]*sign,P[q+c]*sign,P[r+c]*sign)<.6)continue
   const pa=(P[p+a]-A0)/CELL,pb=(P[p+b]-B0)/CELL,qa=(P[q+a]-A0)/CELL,qb=(P[q+b]-B0)/CELL,ra=(P[r+a]-A0)/CELL,rb=(P[r+b]-B0)/CELL,d=(qb-rb)*(pa-ra)+(ra-qa)*(pb-rb);if(Math.abs(d)<1e-9)continue
   for(let j=Math.max(0,Math.ceil(Math.min(pb,qb,rb)));j<=Math.min(h-1,Math.max(pb,qb,rb));j++)for(let k=Math.max(0,Math.ceil(Math.min(pa,qa,ra)));k<=Math.min(w-1,Math.max(pa,qa,ra));k++){
    const s=((qb-rb)*(k-ra)+(ra-qa)*(j-rb))/d,t=((rb-pb)*(k-ra)+(pa-ra)*(j-rb))/d;if(s<-1e-6||t<-1e-6||s+t>1+1e-6)continue
    const x=(s*P[p+c]+t*P[q+c]+(1-s-t)*P[r+c])*sign,o=j*w+k;if(x>H[o])H[o]=x
   }
  }
 }
 // Height at a place, or null where there is no surface.
 return (u,v)=>{
  const x=(u-A0)/CELL,y=(v-B0)/CELL,i=Math.floor(x),j=Math.floor(y);if(i<0||j<0||i>=w-1||j>=h-1)return null
  const f=x-i,g=y-j;let sum=0,all=0;for(const [k,l,m] of [[i,j,(1-f)*(1-g)],[i+1,j,f*(1-g)],[i,j+1,(1-f)*g],[i+1,j+1,f*g]]){const z=H[l*w+k];if(z>-8){sum+=z*m;all+=m}}
  return all>.24?sum/all:null
 }
}
const maps=new WeakMap()
function surface(kit){
 let m=maps.get(kit);if(!m){const paint=/^Paint/;maps.set(kit,m={left:relief(kit.body,'x',1,paint),right:relief(kit.body,'x',-1,paint),top:relief(kit.body,'y',1,/^Paint|^Glass|^$/),skin:relief(kit.body,'y',1,paint)})}
 return m
}

/* ---------- pieces ---------- */
// A sheet of points, rows by columns, with smooth normals. `flip` turns its front to the other side.
function sheet(rows,flip=false){
 const n=rows[0].length,P=[],I=[];for(const r of rows)for(const p of r)P.push(p[0],p[1],p[2])
 for(let i=1;i<rows.length;i++)for(let j=1;j<n;j++){const a=(i-1)*n+j-1,b=a+1,c=a+n,d=c+1;flip?I.push(a,c,b,b,c,d):I.push(a,b,c,b,d,c)}
 const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(P,3));g.setIndex(I);g.computeVertexNormals();return g
}
const mirrored=(g,s)=>{if(s>0)return g;g.scale(-1,1,1);const I=g.index.array;for(let i=0;i<I.length;i+=3){const t=I[i];I[i]=I[i+1];I[i+1]=t}g.computeVertexNormals();return g}
const PAINT='Paint 1',DARK='Paint 2'
// Wheel arch trims. The opening is found on the model, and the trim follows the panel around it.
const WIDE={f:.045,r:.050}
function arch(kit,id,v,near){
 const corner=id.slice(5),k=['fl','fr','rl','rr'].indexOf(corner),side=k%2?-1:1,wheel=kit.wheels[k].c,at=surface(kit)[side>0?'left':'right'],wide=v==='wide',n=near?44:22,m=wide?(near?9:6):3
 const W=wide?WIDE[corner[0]]:.005,band=wide?.125:.018,from=wide?.10:.16,to=Math.PI-from,lip=[],edge=[]
 for(let i=0;i<=n;i++){
  const t=mix(from,to,i/n),c=Math.cos(t),s=Math.sin(t);let r=.375,x=null
  for(;r<.56;r+=.004){x=at(wheel.z+c*r,wheel.y+s*r);if(x!==null&&x>.96)break;x=null}
  lip.push(x===null?null:r);edge.push(x)
 }
 // Close gaps and smooth the opening: the panel's own edge is ragged at this scale.
 const fill=l=>{for(let i=0;i<=n;i++)if(l[i]===null){let a=i,b=i;while(a>=0&&l[a]===null)a--;while(b<=n&&l[b]===null)b++;l[i]=a<0?l[b]:b>n?l[a]:mix(l[a],l[b],(i-a)/(b-a))}return l}
 let R=fill(lip);if(R.some(x=>x===null||x===undefined))return []
 for(let q=0;q<3;q++)R=R.map((r,i)=>(R[Math.max(0,i-1)]+2*r+R[Math.min(n,i+1)])/4)
 // Over the crest of the wing the side of the car turns into its top. The trim has to end before that.
 let reach=[];for(let i=0;i<=n;i++){const t=mix(from,to,i/n),c=Math.cos(t),s=Math.sin(t),x0=at(wheel.z+c*(R[i]+.008),wheel.y+s*(R[i]+.008))??1.09;let r=.02;for(;r<band;r+=.004){const x=at(wheel.z+c*(R[i]+r),wheel.y+s*(R[i]+r));if(x===null||x<x0-.030)break}reach.push(r)}
 for(let q=0;q<2;q++)reach=reach.map((r,i)=>Math.min(r,((reach[i-1]??r)+(reach[i+1]??r))/2+.004))
 for(let q=0;q<4;q++)reach=reach.map((r,i)=>((reach[i-1]??r)+2*r+(reach[i+1]??r))/4)
 const outer=[],inner=[]
 for(let i=0;i<=n;i++){
  const t=mix(from,to,i/n),c=Math.cos(t),s=Math.sin(t),fade=wide?ease(0,.26,i/n)*ease(1,.74,i/n)*.92+.08:1,row=[];let last=null
  for(let j=m;j>=0;j--){
   const u=j/m,r=R[i]-.004+reach[i]*(.55+.45*fade)*u,x=at(wheel.z+c*Math.max(r,R[i]+.006),wheel.y+s*Math.max(r,R[i]+.006))??last??1.09;last=x
   const h=W*fade*(1-ease(.10,1,u))+(u>.99?-.0025:.0016);row.unshift([x+h,wheel.y+s*r,wheel.z+c*r])
  }
  outer.push(row);const [x,y,z]=row[0],r=R[i]-.004,q=r+(wide?.010:.004);inner.push([[x,y,z],[x-.006,wheel.y+s*(r-.002),wheel.z+c*(r-.002)],[Math.min(x-.02,1.085),wheel.y+s*q,wheel.z+c*q]])
 }
 return [[wide?PAINT:DARK,mirrored(sheet(outer,true),side)],[DARK,mirrored(sheet(inner,false),side)]]
}
// Slats over the front wheels, on a dark opening. Their raised rear edges let the air out of the arch.
function louvres(kit,near){
 const at=surface(kit).skin,out=[],n=near?10:4,y0=(x,z)=>at(z,x)??at(z,x-.012)??.8
 for(const side of [1,-1]){
  const f=(x,z)=>y0(side*x,z),a=z=>mix(.690,.700,(z-1.30)/.38),b=z=>mix(.850,.885,ease(1.70,1.40,z)),bed=[]
  for(let i=0;i<=(near?16:6);i++){const z=mix(1.370,1.690,i/(near?16:6)),k=.018*(1-Math.min(1,Math.min(z-1.370,1.690-z)/.02))**2,r=[];for(let j=0;j<=n;j++){const x=mix(a(z)-.012+k,b(z)+.012-k,j/n);r.push([x,f(x,z)+.0022,z])}bed.push(r)}
  out.push([DARK,mirrored(sheet(bed,true),side)])
  for(let i=0;i<4;i++){
   const z=1.383+i*.073,rows=[],back=[],ends=[]
   for(let j=0;j<=n;j++){const u=j/n,p=(q,h)=>{const x=mix(a(z+q),b(z+q),u);return [x,f(x,z+q)+h,z+q]};rows.push([p(.050,.001),p(.036,.0095),p(.018,.0155),p(0,.017)]);back.push([p(0,.017),p(.0015,.0145),p(.012,.0115),p(.030,.002)])}
   for(const [r,flip] of [[rows[0],false],[rows[n],true]])ends.push([PAINT,mirrored(sheet([r,r.map(p=>[p[0],f(p[0],p[2])+.001,p[2]])],flip),side)])
   out.push([PAINT,mirrored(sheet(rows,true),side)],[DARK,mirrored(sheet(back,true),side)],...ends)
  }
 }
 return out
}
// A scoop on the roof: a rounded hood that ends in the roof line, with a dark duct behind its mouth.
function scoop(kit,near){
 const at=surface(kit).skin,n=near?26:14,m=near?16:8,mouth=.17,end=-.43,shell=[],duct=[],rim=[]
 const roof=(x,z)=>at(clamp(z,-.44,.24),clamp(x,-.6,.6))??1.14
 const ring=(z,w,h,sink)=>{const r=[];for(let j=0;j<=n;j++){const t=Math.PI*j/n,c=Math.cos(t),s=Math.sin(t),x=w*Math.sign(c)*Math.abs(c)**.55;r.push([x,roof(x,z)-sink+h*Math.abs(s)**.62,z])}return r}
 for(let i=0;i<=m;i++){const u=i/m,z=mix(mouth,end,u),k=1-ease(.18,1,u);shell.push(ring(z,mix(.10,.205,1-u*u),.004+.088*k,.004))}
 const lip=ring(mouth+.004,.199,.086,.004),deep=ring(mouth-.16,.15,.045,.004);rim.push(shell[0],lip,ring(mouth-.004,.190,.078,.004));duct.push(ring(mouth-.004,.190,.078,.004),deep)
 return [[DARK,sheet(shell,false)],[DARK,sheet(rim,true)],['',sheet(duct,true)],['',sheet([deep,deep.map(p=>[p[0]*.02,1.14,p[2]])],true)]]
}
// A fin over the engine cover. Its foot follows the bodywork.
function fin(kit,v,near){
 const at=surface(kit).top,line=z=>at(z,.004)??at(z,.03)
 if(v==='blank')return [-.50,-1.60].flatMap(z=>{const rows=[];for(let i=0;i<=3;i++){const q=z+.035-.07*i/3,r=[];for(const x of [-.034,-.031,.031,.034])r.push([x,(at(q,x)??1.05)+(Math.abs(x)>.032||i%3===0?-.002:.004),q]);rows.push(r)}return [[DARK,sheet(rows,false)]]})
 const tall=v==='tall',a=tall?-.44:-.80,b=-1.63,n=near?30:14,left=[],right=[],top=(line(a)??1.13)+.010
 let foot=null
 for(let i=0;i<=n;i++){
  const u=i/n,z=mix(a,b,u),y=line(z)??foot??1.1;foot=y;const h=tall?top+.165*ease(-.06,.62,u)-.015*u-.012*ease(.9,1,u)-y:Math.max(.008,.012+.115*ease(-.05,.7,u)-.012*ease(.9,1,u)),t=.0065*Math.min(1,.25+6*u*(1-u)),lean=tall?-.030:-.015
  // From the foot up one side: a small flange, the blade, the rounded top edge.
  const half=s=>[[s*.026,y+.001,z],[s*.012,y+.004,z],[s*t,y+.020,z],[s*t,y+h*.6,z+lean*.5*u],[s*t*.8,y+h*.94,z+lean*u],[s*t*.35,y+h*.99,z+lean*u],[0,y+h,z+lean*u]].map(p=>[p[0],Math.min(p[1],y+h),p[2]])
  left.push(half(1));right.push(half(-1))
 }
 const close=(r,flip)=>sheet([r.map(p=>[p[0],p[1],p[2]]),r.map(p=>[-p[0],p[1],p[2]])],flip)
 return [[PAINT,sheet(left,true)],[PAINT,sheet(right,false)],[PAINT,close(left[0],false)],[PAINT,close(left[n],true)]]
}
// A camera pod on a short arm in place of the mirror.
function camera(id){
 const s=id.endsWith('.l')?1:-1,pod=new T.SphereGeometry(1,20,14).scale(.026,.024,.075).translate(1.085,.968,.405),arm=[],lens=new T.CircleGeometry(.015,18).rotateY(Math.PI).translate(1.085,.968,.3335),ring=new T.TorusGeometry(.0165,.004,8,20).translate(1.085,.968,.336)
 for(let i=0;i<=6;i++){const u=i/6,x=mix(.915,1.075,u),y=mix(.925,.962,u),r=[];for(let j=0;j<=12;j++){const t=j/12*Math.PI*2;r.push([x,y+.0055*Math.sin(t),mix(.41,.40,u)+mix(.040,.026,u)*Math.cos(t)])}arm.push(r)}
 return [[PAINT,mirrored(pod,s)],[DARK,mirrored(sheet(arm,false),s)],[DARK,mirrored(ring,s)],['Mirror',mirrored(lens,s)]]
}
// The versions of a part that are shaped here, and whether they take the place of the model's own panel.
export const FITTED=/^(arch|fin)(\.|$)/

const shaped=(id,v)=>FITTED.test(id)||id==='front_clam'&&v==='louvred'||id==='roof'&&v==='scoop'||/^mirror/.test(id)&&v==='camera'
export const replaced=(id,v)=>/^mirror/.test(id)&&v==='camera'
export const longTail=look=>look.variant.rear_clam==='longtail'
// Pieces of one part: [[material name, geometry]], with the attributes that the model's panels have.
export function pieces(kit,id,v,near=true){
 if(!shaped(id,v))return []
 const store=kit.shells||(kit.shells=new Map()),key=id+' '+v+near;if(store.has(key))return store.get(key)
 const list=id==='fin'?fin(kit,v,near):id.startsWith('arch.')?arch(kit,id,v,near):id==='roof'?scoop(kit,near):id==='front_clam'?louvres(kit,near):camera(id),by=new Map()
 for(const [name,g] of list){if(!by.has(name))by.set(name,[]);by.get(name).push(g)}
 const out=[...by].map(([name,l])=>[name,join(l)]);store.set(key,out);return out
}
export function join(list){
 let n=0,m=0;for(const g of list){n+=g.attributes.position.count;m+=g.index.count}
 const P=new Float32Array(n*3),N=new Float32Array(n*3),I=new Uint32Array(m);let o=0,k=0
 for(const g of list){P.set(g.attributes.position.array,o*3);N.set(g.attributes.normal.array,o*3);for(const i of g.index.array)I[k++]=i+o;o+=g.attributes.position.count}
 const g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(P,3));g.setAttribute('normal',new T.BufferAttribute(N,3));g.setAttribute('uv',new T.BufferAttribute(new Float32Array(n*2),2));g.setIndex(new T.BufferAttribute(I,1));return g
}
// The pieces of every part in `ids` ([id, version]) as [{name, g}], one geometry per material with the range of each part.
export function assemble(kit,ids,near){
 const by=new Map();for(const [id,v] of ids)for(const [name,g] of pieces(kit,id,v,near)){if(!by.has(name))by.set(name,[]);by.get(name).push([id,g])}
 return [...by].map(([name,l])=>{const g=join(l.map(x=>x[1])),ranges=new Map();let o=0;for(const [id,p] of l){if(!ranges.has(id))ranges.set(id,[]);ranges.get(id).push([o,p.index.count]);o+=p.index.count}g.userData.ranges=ranges;return {name,g}})
}

/* ---------- signs ---------- */
// The start number and the team name, drawn as text on a canvas: red holds the letters, green the edge round them.
export function signs({number,name}){
 if(number==null&&!name)return null
 const c=Object.assign(document.createElement('canvas'),{width:512,height:384}),x=c.getContext('2d');x.fillStyle='#000';x.fillRect(0,0,512,384);x.textAlign='center';x.textBaseline='middle';x.lineJoin='round'
 const span=[0,0],write=(text,y,size,edge,most,i)=>{x.font=`italic 800 ${size}px Saira,Arial`;const w=x.measureText(text).width,k=Math.min(1,most/w);span[i]=w*k/1024+.012;x.save();x.translate(256,y);x.scale(k,1);x.globalCompositeOperation='lighter';x.strokeStyle='#0f0';x.lineWidth=edge;x.strokeText(text,0,0);x.fillStyle='#f00';x.fillText(text,0,0);x.restore()}
 if(number!=null)write(String(number),134,226,24,470,0)
 if(name)write(name,322,96,9,480,1)
 const t=new T.CanvasTexture(c);t.span=span;   // half the width of each, as a share of the canvas
 t.anisotropy=8;t.generateMipmaps=true;t.minFilter=T.LinearMipmapLinearFilter;return t
}
