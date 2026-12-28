// Part geometry for the garage, built from the catalogue's mesh descriptions. Metres; round parts turn about local Y unless `axis` says otherwise.
import * as T from './assets/three.js'
const V=(x,y,z)=>new T.Vector3(x,y,z),TAU=Math.PI*2,clamp=(x,a,b)=>Math.max(a,Math.min(b,x))

/* ---------- finishes ---------- */
function picture(size,paint){const c=document.createElement('canvas');c.width=c.height=size;paint(c.getContext('2d'),size);const t=new T.CanvasTexture(c);t.wrapS=t.wrapT=T.RepeatWrapping;t.anisotropy=4;return t}
function grain(strength,soft){
 // A tiling normal map from random height, smoothed `soft` times.
 return picture(128,(g,n)=>{
  let h=new Float32Array(n*n);let seed=7;for(let i=0;i<h.length;i++){seed=(seed*16807)%2147483647;h[i]=seed/2147483647}
  for(let k=0;k<soft;k++){const o=new Float32Array(n*n);for(let y=0;y<n;y++)for(let x=0;x<n;x++){let s=0;for(let j=-1;j<2;j++)for(let i=-1;i<2;i++)s+=h[((y+j+n)%n)*n+(x+i+n)%n];o[y*n+x]=s/9}h=o}
  const d=g.createImageData(n,n),gain=strength*(1+soft*3)
  for(let y=0;y<n;y++)for(let x=0;x<n;x++){const i=y*n+x,a=(h[y*n+(x+1)%n]-h[i])*gain,b=(h[((y+1)%n)*n+x]-h[i])*gain,l=Math.hypot(a,b,1);d.data.set([127-a/l*127,127-b/l*127,127+127/l,255],i*4)}
  g.putImageData(d,0,0)
 })
}
let store
export function finishes(){
 if(store)return store
 const cast=grain(.8,2),fine=grain(.4,1),cloth=picture(64,(g,n)=>{for(let y=0;y<8;y++)for(let x=0;x<8;x++){const up=((x+y)>>1)%2;g.fillStyle=up?'#34373b':'#17191c';g.fillRect(x*8,y*8,8,8);g.fillStyle=up?'#ffffff14':'#ffffff08';for(let k=0;k<8;k+=2)up?g.fillRect(x*8+k,y*8,1,8):g.fillRect(x*8,y*8+k,8,1)}})
 cloth.colorSpace=T.SRGBColorSpace
 const std=(color,metalness,roughness,o={})=>new T.MeshStandardMaterial({color,metalness,roughness,...o}),bump=(t,k)=>({normalMap:t,normalScale:new T.Vector2(k,k)})
 store={
  steel:std('#a9aeb4',1,.34,bump(fine,.1)),black:std('#24272b',.75,.46,bump(fine,.3)),alloy:std('#c3c8cd',1,.30,bump(fine,.1)),cast:std('#9a9fa4',.85,.56,bump(cast,.8)),
  iron:std('#5b5856',.9,.60,bump(cast,.7)),carbon:std('#8d9094',.25,.36,{map:cloth}),rubber:std('#17181a',0,.88,bump(cast,.35)),plastic:std('#1c1f23',0,.58,bump(fine,.3)),
  white:std('#e9ebee',0,.6),gold:std('#c99a3f',1,.32,bump(fine,.2)),blue:std('#1f56c8',.55,.34),red:std('#b3201c',.35,.42),copper:std('#b56a3e',1,.38),titanium:std('#8f8a86',1,.36,bump(fine,.25)),
  paint:std('#1f5fe0',.4,.3),ceramic:std('#6d6f72',.25,.55,bump(cast,.35)),core:std('#5e646a',.8,.55),glass:std('#aebfca',0,.08,{transparent:true,opacity:.35,depthWrite:false}),pad:std('#4a4038',.1,.9,bump(cast,.8)),yellow:std('#d8b400',.2,.4)}
 for(const k in store)store[k].name=k
 return store
}

/* ---------- helpers ---------- */
function flat(g){g=g.index?g.toNonIndexed():g;for(const k of Object.keys(g.attributes))if(k!=='position'&&k!=='normal')g.deleteAttribute(k);if(!g.attributes.normal)g.computeVertexNormals();return g}
function merge(list){
 let n=0;list=list.map(flat);for(const g of list)n+=g.attributes.position.count
 const p=new Float32Array(n*3),q=new Float32Array(n*3);let o=0
 for(const g of list){p.set(g.attributes.position.array,o);q.set(g.attributes.normal.array,o);o+=g.attributes.position.array.length}
 const g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(p,3));g.setAttribute('normal',new T.BufferAttribute(q,3));return g
}
// Smooth normals across shallow edges only.
function crease(g,degrees=38){
 g=flat(g);g.computeVertexNormals();const p=g.attributes.position.array,n=g.attributes.normal.array,at=new Map(),lim=Math.cos(degrees*Math.PI/180),out=new Float32Array(n.length)
 const area=new Float32Array(p.length/3)
 for(let i=0;i<p.length;i+=9){const ax=p[i+3]-p[i],ay=p[i+4]-p[i+1],az=p[i+5]-p[i+2],bx=p[i+6]-p[i],by=p[i+7]-p[i+1],bz=p[i+8]-p[i+2],a=Math.hypot(ay*bz-az*by,az*bx-ax*bz,ax*by-ay*bx);area[i/3]=area[i/3+1]=area[i/3+2]=a}
 const key=i=>Math.round(p[i]*2e4)+','+Math.round(p[i+1]*2e4)+','+Math.round(p[i+2]*2e4)
 for(let i=0;i<p.length;i+=3){const k=key(i);let l=at.get(k);if(!l)at.set(k,l=[]);l.push(i)}
 for(const l of at.values())for(const i of l){
  let x=0,y=0,z=0;for(const j of l)if(n[i]*n[j]+n[i+1]*n[j+1]+n[i+2]*n[j+2]>lim){const a=area[j/3];x+=n[j]*a;y+=n[j+1]*a;z+=n[j+2]*a}
  const r=Math.hypot(x,y,z)||1;out[i]=x/r;out[i+1]=y/r;out[i+2]=z/r
 }
 n.set(out);return g
}
// Texture coordinates in metres from the dominant direction of each normal.
function unwrap(g,scale=9){
 const p=g.attributes.position.array,n=g.attributes.normal.array,uv=new Float32Array(p.length/3*2)
 for(let i=0,j=0;i<p.length;i+=3,j+=2){const a=Math.abs(n[i]),b=Math.abs(n[i+1]),c=Math.abs(n[i+2]);if(a>=b&&a>=c){uv[j]=p[i+2];uv[j+1]=p[i+1]}else if(b>=c){uv[j]=p[i];uv[j+1]=p[i+2]}else{uv[j]=p[i];uv[j+1]=p[i+1]}uv[j]*=scale;uv[j+1]*=scale}
 g.setAttribute('uv',new T.BufferAttribute(uv,2));return g
}
function rounded(w,h,d,r=.12){
 // Box with bevelled edges, centred.
 const b=Math.min(w,h,d)*clamp(r,.01,.45),s=new T.Shape(),x=w/2-b,y=h/2-b;s.moveTo(-x,-y);s.lineTo(x,-y);s.lineTo(x,y);s.lineTo(-x,y);s.closePath()
 return crease(new T.ExtrudeGeometry(s,{depth:Math.max(1e-4,d-2*b),bevelThickness:b,bevelSize:b,bevelSegments:2,steps:1}).translate(0,0,-(d-2*b)/2),50)
}
const lathe=(pts,seg=40,angle=36)=>crease(new T.LatheGeometry(pts.map(p=>new T.Vector2(Math.max(0,p[0]),p[1])),seg),angle)
// Hollow or solid cylinder with small chamfers. Axis Y, centred.
function barrel(r,l,inner=0,seg=36,cham=.08){
 const c=Math.min(r-inner,l/2)*cham,h=l/2
 return lathe(inner>0?[[inner,-h+c],[inner+c,-h],[r-c,-h],[r,-h+c],[r,h-c],[r-c,h],[inner+c,h],[inner,h-c],[inner,-h+c]]:[[0,-h],[r-c,-h],[r,-h+c],[r,h-c],[r-c,h],[0,h]],seg)
}
// An engine has hundreds of rings, springs and cups of a few centimetres: fewer facets do for those.
const facets=(r,n)=>r<.02?Math.round(n*.5):n
// Plain round bar along Y with its normals written directly: the catalogue has well over a thousand of them as bosses and webs.
function pin(r,l,seg){
 const p=new Float32Array(seg*36),n=new Float32Array(seg*36),h=l/2;let o=0
 const add=(x,y,z,a,b,c)=>{p[o]=x;p[o+1]=y;p[o+2]=z;n[o]=a;n[o+1]=b;n[o+2]=c;o+=3}
 for(let i=0;i<seg;i++){
  const a=i/seg*TAU,b=(i+1)/seg*TAU,c=Math.cos(a),s=Math.sin(a),C=Math.cos(b),S=Math.sin(b)
  add(c*r,-h,s*r,c,0,s);add(C*r,h,S*r,C,0,S);add(C*r,-h,S*r,C,0,S);add(c*r,-h,s*r,c,0,s);add(c*r,h,s*r,c,0,s);add(C*r,h,S*r,C,0,S)
  add(0,h,0,0,1,0);add(C*r,h,S*r,0,1,0);add(c*r,h,s*r,0,1,0);add(0,-h,0,0,-1,0);add(c*r,-h,s*r,0,-1,0);add(C*r,-h,S*r,0,-1,0)
 }
 const g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(p,3));g.setAttribute('normal',new T.BufferAttribute(n,3));return g
}
function between(g,a,b){const d=b.clone().sub(a),l=d.length()||1e-6;return g.applyMatrix4(new T.Matrix4().compose(a.clone().addScaledVector(d,.5),new T.Quaternion().setFromUnitVectors(V(0,1,0),d.divideScalar(l)),V(1,1,1)))}
const arr=a=>V(...a)
function line(m,sag=0){
 // The centre path of a hose or pipe.
 let p=m.path?.map(arr)||(m.from?[arr(m.from),arr(m.to)]:[V(0,-(m.length||.3)/2,0),V(0,(m.length||.3)/2,0)])
 if(sag&&p.length===2){const c=p[0].clone().lerp(p[1],.5);c.y-=sag;p=[p[0],c,p[1]]}
 return p
}
function along(points,r,seg=14,closed=false){
 if(points.length===2&&r<.011)return between(pin(r,points[0].distanceTo(points[1]),clamp(Math.round(r*2000),14,20)),points[0],points[1])   // too thin for a visible chamfer
 if(points.length===2)return between(barrel(r,points[0].distanceTo(points[1]),0,seg*2),points[0],points[1])
 const c=new T.CatmullRomCurve3(points,closed,'centripetal'),n=clamp(Math.ceil(c.getLength()/Math.max(.012,r*.8)),8,120)
 const g=[flat(new T.TubeGeometry(c,n,r,seg,closed))]
 if(!closed)for(const [t,s] of [[0,-1],[1,1]]){const d=c.getTangentAt(t).multiplyScalar(s);g.push(flat(new T.CircleGeometry(r,seg).applyMatrix4(new T.Matrix4().compose(c.getPointAt(t),new T.Quaternion().setFromUnitVectors(V(0,0,1),d),V(1,1,1)))))}
 return merge(g)
}
const ends=p=>[[p[0],p[1]],[p.at(-1),p.at(-2)]].map(([a,b])=>({p:a,d:a.clone().sub(b).normalize()}))
const place=(g,p,d)=>g.applyMatrix4(new T.Matrix4().compose(p,new T.Quaternion().setFromUnitVectors(V(0,1,0),d),V(1,1,1)))
const box=(w,h,d,x=0,y=0,z=0,r)=>rounded(w,h,d,r).translate(x,y,z)
function outline(points,depth,bevel=0,holes=[]){
 const s=new T.Shape(points.map(p=>new T.Vector2(...p)));for(const [x,y,r] of holes){const h=new T.Path();h.absarc(x,y,r,0,TAU,true);s.holes.push(h)}
 return crease(new T.ExtrudeGeometry(s,{depth:depth-2*bevel,bevelEnabled:bevel>0,bevelThickness:bevel,bevelSize:bevel,bevelSegments:1,curveSegments:20}).translate(0,0,-depth/2+bevel),34)
}
const upY=g=>g.rotateX(-Math.PI/2)   // extruded along Z to standing on Y
// A solid through rings of points, closed at both ends.
function loft(rings,angle=34){
 const p=[],n=rings[0].length,mid=r=>{const c=V(0,0,0);for(const q of r)c.add(q);return c.divideScalar(n)},tri=(...l)=>{for(const q of l)p.push(q.x,q.y,q.z)},a=mid(rings[0]),b=mid(rings.at(-1))
 for(let i=0;i<rings.length-1;i++)for(let k=0;k<n;k++){const u=rings[i],v=rings[i+1],m=(k+1)%n;tri(u[k],u[m],v[k],v[k],u[m],v[m])}
 for(let k=0;k<n;k++){const m=(k+1)%n;tri(a,rings[0][m],rings[0][k]);tri(b,rings.at(-1)[k],rings.at(-1)[m])}
 let volume=0;for(let i=0;i<p.length;i+=9)volume+=p[i]*(p[i+4]*p[i+8]-p[i+5]*p[i+7])+p[i+1]*(p[i+5]*p[i+6]-p[i+3]*p[i+8])+p[i+2]*(p[i+3]*p[i+7]-p[i+4]*p[i+6])
 if(volume<0)for(let i=0;i<p.length;i+=9)for(let k=0;k<3;k++)[p[i+3+k],p[i+6+k]]=[p[i+6+k],p[i+3+k]]
 const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(p,3));return crease(g,angle)
}
// Letters for the sidewalls, as strokes on a grid of 4 by 6.
const LETTERS={A:[[0,0,2,6],[2,6,4,0],[1,2,3,2]],E:[[0,0,0,6],[0,6,4,6],[0,3,3,3],[0,0,4,0]],I:[[1,0,1,6]],L:[[0,0,0,6],[0,0,4,0]],M:[[0,0,0,6],[0,6,2,2],[2,2,4,6],[4,6,4,0]],P:[[0,0,0,6],[0,6,3,6],[3,6,4,4.7],[4,4.7,3,3],[3,3,0,3]],
 R:[[0,0,0,6],[0,6,3,6],[3,6,4,4.7],[4,4.7,3,3],[0,3,3,3],[2,3,4,0]],S:[[4,5,3,6],[3,6,1,6],[1,6,0,4.6],[0,4.6,1,3.2],[1,3.2,3,2.8],[3,2.8,4,1.4],[4,1.4,3,0],[3,0,1,0],[1,0,0,1]],T:[[0,6,4,6],[2,0,2,6]]}
// Text round a wheel at radius r and height y on the side s of the axle, `size` high.
function ringText(text,r,y,s,size,from){
 const p=[],k=size/6,w=size*.075,wide=c=>c===' '?3:c==='I'?3.4:5.6;let u=-[...text].reduce((a,c)=>a+wide(c),0)/2
 const at=(a,b)=>{const q=from-s*a/(r+size/2);return [Math.cos(q)*(r+b),y,-Math.sin(q)*(r+b)*1]}
 for(const c of text){for(const [x0,y0,x1,y1] of LETTERS[c]||[]){
   const dx=x1-x0,dy=y1-y0,l=Math.hypot(dx,dy),ex=dx/l*w,ey=dy/l*w,nx=-ey,ny=ex,n=Math.abs(dx)>2?2:1
   for(let i=0;i<n;i++){const P=(t,e,o)=>at((u+x0+dx*t)*k+ex*e+nx*o,(y0+dy*t)*k+ey*e+ny*o),a=P(i/n,i?0:-1,-1),b=P((i+1)/n,i<n-1?0:1,-1),c=P((i+1)/n,i<n-1?0:1,1),d=P(i/n,i?0:-1,1);p.push(...(s>0?[a,b,c,a,c,d]:[a,c,b,a,d,c]).flat())}
  }u+=wide(c)}
 const g=new T.BufferGeometry(),q=new Float32Array(p.length);for(let i=1;i<q.length;i+=3)q[i]=s;g.setAttribute('position',new T.Float32BufferAttribute(p,3));g.setAttribute('normal',new T.BufferAttribute(q,3));return g
}

/* ---------- shapes: each returns [finish, geometry] pairs ---------- */
const S={
 // A plate with an outline of its own, lying (x and z) or standing along the car (z and y).
 sheet({outline:o,thickness:t=.006,plane='xz'}){const g=outline(o,t,Math.min(.0016,t*.3));return [['carbon',plane==='xz'?g.rotateX(Math.PI/2):g.rotateY(-Math.PI/2)]]},
 // The post of a wing: a web with a rim round it like a milled I-beam, and two holes where the web carries least.
 post({outline:o,thickness:t=.012,rim=.026,holes=[]}){
  const n=o.length,area=o.reduce((s,[x,y],i)=>{const [u,v]=o[(i+1)%n];return s+x*v-u*y},0),q=Math.sign(area)*.0065,inside=o.map(([x,y],i)=>{const [a,b]=o[(i+n-1)%n],[c,d]=o[(i+1)%n],l=Math.hypot(c-a,d-b);return [x-(d-b)/l*q,y+(c-a)/l*q]})
  const s=new T.Shape(o.map(p=>new T.Vector2(...p)));s.holes.push(new T.Path(inside.map(p=>new T.Vector2(...p)).reverse()))
  const edge=crease(new T.ExtrudeGeometry(s,{depth:rim-.004,bevelEnabled:true,bevelThickness:.002,bevelSize:.0012,bevelSegments:1}).translate(0,0,-rim/2+.002),34)
  const ring=holes.map(([x,y,r])=>{const g=new T.Shape();g.absarc(x,y,r+.005,0,TAU,false);const h=new T.Path();h.absarc(x,y,r,0,TAU,true);g.holes.push(h);return crease(new T.ExtrudeGeometry(g,{depth:rim*.7,bevelEnabled:false,curveSegments:20}).translate(0,0,-rim*.35),34)})
  return [['alloy',merge([outline(o,t,.001,holes),edge,...ring]).rotateY(-Math.PI/2)]]
 },
 // The diffuser: a floor that rises along `profile` ([y,z] from front to back). Its strakes start thin under the floor, bow outwards and end in a swept
 // edge; the outer ones stand up beside it as far as the bodywork.
 ramp({profile:q,width:w=1.4,thickness:t=.008,ribs=5}){
  const g=[loft(q.map(([y,z],i)=>{const h=t/2,x=w/2;return [V(-x,y+h,z),V(x,y+h,z),V(x,y-h,z),V(-x,y-h,z)]}))]
  const N=22,[z0,z1]=[q[0][1],q.at(-1)[1]],on=z=>{let i=1;while(i<q.length-1&&q[i][1]>z)i++;const [a,b]=[q[i-1],q[i]];return a[0]+(b[0]-a[0])*(z-a[1])/(b[1]-a[1])},ease=x=>{x=Math.max(0,Math.min(1,x));return x*x*(3-2*x)}
  for(let k=0;k<ribs;k++){
   const e=k/(ribs-1)*2-1,outer=Math.abs(e)>.99,x=e*(w/2-(outer?.004:.062)),deep=outer?.15:.125,rings=[]
   for(let i=0;i<=N;i++){
    const u=i/N,z=z0+(z1-z0)*(.05+.95*u)-(outer?0:.022*ease((u-.9)*10)),y=on(Math.max(z,z1)),low=Math.max(q[0][0]+.004,y-deep*(.25+.75*ease(u*1.6))+(outer?.055:.040)*ease((u-.72)/.28)**2),c=x+Math.sign(e)*(outer?0:.052*u*u),h=(outer?.004:.0032)*(.45+.55*Math.min(1,5*u,6*(1-u)+.2)),foot=(outer?1.3:2.1)*h,top=outer?y+.012+.105*ease((u-.10)/.62)*(1-.35*ease((u-.8)/.2)):y,b=Math.min(low,y-.005),lean=outer?Math.sign(e)*.10*(top-y):0
    rings.push([V(c-h+lean,top,z),V(c+h+lean,top,z),V(c+h,y,z),V(c+h,b+.010,z),V(c+foot,b+.003,z),V(c+foot,b,z),V(c-foot,b,z),V(c-foot,b+.003,z),V(c-h,b+.010,z),V(c-h,y,z)])
   }
   g.push(loft(rings,40))
  }
  // The rear edge turns up into a wall that closes the space to the bodywork: higher in the middle, hollow like a scoop, with a small lip below it.
  const y=on(z1),rows=[];for(let i=0;i<=28;i++){const e=i/14-1,x=e*(w/2-.001),h=.078-.026*ease((Math.abs(e)-.50)/.42),a=[],b=[];for(let j=0;j<=6;j++){const v=j/6;a.push(V(x,y+h*v,z1+.004+.052*v**1.7));b.unshift(V(x,y+h*v+.001,z1+.010+.052*v**1.7))}rows.push([V(x,y-t/2,z1-.001),V(x,y+.001,z1-.009),V(x,y+.007,z1-.009),...a.slice(1),...b])}
  g.push(loft(rows,30))
  return [['carbon',merge(g)]]
 },
 box:({size:[w,h,d]=[.1,.1,.1],bevel=.12})=>[['black',rounded(w,h,d,bevel)]],
 plate({size=[.2,.006,.1],holes=0,ribs=0}){
  const thin=size.indexOf(Math.min(...size)),[a,b]=[0,1,2].filter(i=>i!==thin).map(i=>size[i]),t=size[thin],c=Math.min(a,b)*.12,x=a/2,y=b/2,cut=[]
  const rows=holes>5?2:1,per=Math.ceil(holes/rows);for(let i=0;i<holes;i++)cut.push([((i%per+.5)/per-.5)*a*.86,rows>1?(i<per?-1:1)*b*.36:0,Math.min(a/per*.24,b*(rows>1?.09:.22))])
  const g=[outline([[-x+c,-y],[x-c,-y],[x,-y+c],[x,y-c],[x-c,y],[-x+c,y],[-x,y-c],[-x,-y+c]],t,Math.min(t*.2,.002),cut)]
  for(let i=0;i<ribs;i++)g.push(box(a*.9,Math.min(.01,b*.05),t*1.8,0,((i+.5)/ribs-.5)*b*.86,t*.8))
  const m=merge(g);if(thin===1)m.rotateX(-Math.PI/2);if(thin===0)m.rotateY(Math.PI/2).rotateX(Math.PI/2)
  return [['alloy',m]]
 },
 bracket({size:[w,h,d]=[.06,.06,.04],bend='l'}){
  const t=Math.min(w,h,d)*.16,g=[box(w,t,d,0,-h/2+t/2,0,.2),box(t,h,d,-w/2+t/2,0,0,.2)]
  if(bend==='u')g.push(box(t,h,d,w/2-t/2,0,0,.2));else g.push(outline([[-w/2+t,-h/2+t],[w*.25,-h/2+t],[-w/2+t,h*.25]],t*.8))
  return [['steel',merge(g)]]
 },
 housing({size:[w,h,d]=[.3,.3,.3],ribs=4,flange=true}){
  const g=[box(w*.92,h*.92,d*.94,0,0,0,.2)]
  for(let i=0;i<ribs;i++){const z=((i+.5)/ribs-.5)*d*.84;g.push(box(w,h*.8,d*.018,0,0,z,.3),box(w*.78,h,d*.018,0,0,z,.3))}
  if(flange)for(const s of [-1,1])g.push(box(w,h,d*.035,0,0,s*d*.48,.25))
  g.push(place(barrel(Math.min(w,h)*.16,w*.1),V(w*.47,-h*.12,d*.1),V(1,0,0)))
  return [['cast',merge(g)]]
 },
 block({size:[w,h,d]=[.45,.4,.55],cylinders=8,bank=90}){
  const per=cylinders/2,a=bank*Math.PI/360,g=[box(w*.5,h*.52,d,0,-h*.2,0,.1),box(w*.62,h*.06,d*1.02,0,-h*.44,0,.2)],lin=[],l=h*.52
  for(const s of [-1,1]){
   const dir=V(s*Math.sin(a),Math.cos(a),0),q=new T.Quaternion().setFromUnitVectors(V(0,1,0),dir),m=new T.Matrix4().compose(dir.clone().multiplyScalar(l*.52),q,V(1,1,1))
   g.push(box(w*.36,l*.9,d*.96,0,0,0,.08).applyMatrix4(m))
   for(let i=0;i<per;i++){const z=((i+.5)/per-.5)*d*.92,r=d/per*.38;lin.push(barrel(r,.012,r*.88,32).translate(0,l*.452,z).applyMatrix4(m));lin.push(new T.CircleGeometry(r*.88,24).rotateX(-Math.PI/2).translate(0,l*.4515,z).applyMatrix4(m))
    g.push(box(.014,l*.8,.02,s*w*.185,-l*.04,z,.3).applyMatrix4(m))}
  }
  for(let i=0;i<=per;i++)g.push(box(w*.56,h*.36,.016,0,-h*.22,(i/per-.5)*d*.96,.3))
  g.push(place(barrel(h*.15,d*1.03),V(0,-h*.26,0),V(0,0,1)))
  return [['cast',merge(g)],['steel',merge(lin)]]
 },
 head({size:[w,h,d]=[.2,.12,.5],cylinders=4}){
  const g=[box(w,h*.55,d,0,-h*.2,0,.1)],c=[]
  for(let i=0;i<cylinders;i++){const z=((i+.5)/cylinders-.5)*d*.9;g.push(place(barrel(h*.2,w*.12,h*.15,24),V(w*.52,-h*.2,z),V(1,0,0)));c.push(barrel(.017,h*.16,.009,20).translate(0,h*.46,z))}
  g.push(...[-1,1].map(s=>place(barrel(h*.24,d*.97),V(s*w*.24,h*.12,0),V(0,0,1))),box(w*.56,h*.3,d*.95,0,h*.2,0,.25))
  return [['cast',merge(g)],['black',merge(c)]]
 },
 rod(m){
  const p=line(m),r=m.radius||.009,g=[along(p,r)],b=[],kind=m.ends||'plain'
  for(const e of ends(p)){
   if(kind==='ball'){b.push(new T.SphereGeometry(r*1.5,20,14).translate(...e.p.toArray()));g.push(place(barrel(r*1.35,r*2.4,0,6),e.p.clone().addScaledVector(e.d,-r*4),e.d))}
   if(kind==='eye'){const side=Math.abs(e.d.y)>.8?V(0,0,1):V(0,1,0);b.push(place(barrel(r*1.15,r*1.9,r*.55,24),e.p,side));g.push(place(barrel(r*2.1,r*1.5,r*1.2,28),e.p,side),place(barrel(r*1.35,r*2.2,0,6),e.p.clone().addScaledVector(e.d,-r*4),e.d))}
   if(kind==='thread')b.push(place(threaded(r*.92,r*5),e.p.clone().addScaledVector(e.d,r*2.4),e.d))
  }
  return [['black',merge(g)],...(b.length?[['steel',merge(b)]]:[])]
 },
 tube(m){
  if(m.path&&m.path.length>2)return [['steel',along(line(m),m.radius||.02,18)]]
  const p=line(m),l=p[0].distanceTo(p[1]),r=m.radius||.02;return [['steel',between(barrel(r,l,m.inner??r*.82,facets(r,36)),p[0],p[1])]]
 },
 hose(m){
  const p=line(m,m.sag??.03),r=m.radius||.01,c=[]
  for(const e of ends(p)){c.push(place(barrel(r*1.35,r*1.5,0,6),e.p.clone().addScaledVector(e.d,-r*.6),e.d),place(barrel(r*1.12,r*2.6),e.p.clone().addScaledVector(e.d,-r*2.4),e.d))}
  return [['rubber',along(p,r,12)],['alloy',merge(c)]]
 },
 pipe(m){
  const p=line(m),r=m.radius||.025,f=[];if(m.flange!==false)for(const e of ends(p))f.push(place(barrel(r*1.45,r*.28,r*.8),e.p.clone().addScaledVector(e.d,-r*.14),e.d))
  return [['titanium',along(p,r,20)],...(f.length?[['steel',merge(f)]]:[])]
 },
 arm({points=[[.3,0,.12],[.3,0,-.12],[0,0,0]],radius:r=.013}){
  const p=points.map(arr),tip=p.at(-1),g=[],b=[]
  for(const a of p.slice(0,-1)){
   const d=tip.clone().sub(a).normalize();g.push(between(barrel(r,a.distanceTo(tip)-r*2.2,0,24),a.clone().addScaledVector(d,r*1.6),tip.clone().addScaledVector(d,-r*.6)))
   g.push(place(barrel(r*1.55,r*3.4,r*.75,28),a,V(0,0,1)));b.push(place(barrel(r*.85,r*4.1,r*.45,20),a,V(0,0,1)))
  }
  g.push(place(barrel(r*2,r*2.2,0,32),tip,V(0,1,0)));b.push(new T.SphereGeometry(r*1.25,22,16).translate(tip.x,tip.y+r*1.1,tip.z))
  if(p.length===3){const a=p[0].clone().lerp(tip,.38),c=p[1].clone().lerp(tip,.38);g.push(between(barrel(r*.8,a.distanceTo(c)),a,c))}
  return [['black',merge(g)],['steel',merge(b)]]
 },
 upright({size:[w,h,d]=[.09,.32,.16],bore=.045}){
  const y=h/2,z=d/2,b=bore,pts=[[-z*.42,-y],[z*.42,-y],[z*.62,-y*.72],[z*.98,-y*.18],[z*.98,y*.22],[z*.5,y*.78],[z*.3,y],[-z*.3,y],[-z*.5,y*.78],[-z*.98,y*.22],[-z*.98,-y*.18],[-z*.62,-y*.72]]
  const g=[outline(pts,w*.42,w*.05,[[0,0,b],[0,y*.72,z*.16],[0,-y*.68,z*.18]]).rotateY(Math.PI/2),place(barrel(b*1.42,w*.95,b,44),V(0,0,0),V(1,0,0))]
  for(const s of [-1,1])g.push(place(barrel(w*.22,h*.09,w*.09,24),V(0,s*y*.93,0),V(0,1,0)))
  return [['alloy',merge(g)]]
 },
 shaft({radius:r=.014,length:l=.5,joints='spline'}){
  const g=[barrel(r,l)],b=[]
  if(joints==='cv')for(const s of [-1,1]){const a=[];for(let i=0;i<7;i++){a.push([r*(1.25+i*.24),(i*.62)*r],[r*(1.05+i*.24),(i*.62+.31)*r])}b.push(lathe(a,28,30).applyMatrix4(new T.Matrix4().makeScale(1,s,1)).translate(0,s*(l/2-r*7.4),0));g.push(barrel(r*2.9,r*3.4,0,40).translate(0,s*(l/2-r*1.7),0))}
  if(joints==='spline')for(const s of [-1,1])g.push(cog(r*1.02,0,r*2.4,18,.12).translate(0,s*(l/2+r*.9),0))
  // Scale(1,-1,1) flips the winding, so rebuild those normals from the outside.
  return [['steel',merge(g)],...(b.length?[['rubber',merge(b.map((x,i)=>i?turn(x):x))]]:[])]
 },
 spring({radius:R=.035,wire:w=.006,length:l=.2,coils:n=7}){
  class Helix extends T.Curve{getPoint(t,o=new T.Vector3()){const a=t*n*TAU,e=.11,k=t<e?t*t/(2*e):t>1-e?1-e-(1-t)*(1-t)/(2*e)+e*0:t-e/2;return o.set(Math.cos(a)*R,(k/(1-e)-.5)*(l-2*w),Math.sin(a)*R)}}
  return [['blue',merge([flat(new T.TubeGeometry(new Helix(),Math.round(n*facets(R,26)),w,facets(R,12)>6?9:6)),...[0,1].map(t=>new T.SphereGeometry(w,9,7).translate(...new Helix().getPoint(t).toArray()))])]]
 },
 damper({radius:r=.023,rod=.008,length:l=.34,reservoir=false}){
  const h=l/2,g=[barrel(r,l*.5,0,40).translate(0,-h+l*.30,0),barrel(r*1.08,l*.03).translate(0,-h+l*.56,0)],s=[barrel(rod,l*.44,0,24).translate(0,h-l*.24,0)],e=[]
  for(const k of [-1,1])e.push(place(barrel(r*.72,r*.85,r*.36,28),V(0,k*(h-r*.4),0),V(1,0,0)))
  e.push(barrel(r*.55,l*.05).translate(0,-h+l*.045,0));s.push(place(barrel(r*.40,r*1.15,r*.24,22),V(0,h-r*.4,0),V(1,0,0)),place(barrel(r*.40,r*1.15,r*.24,22),V(0,-h+r*.4,0),V(1,0,0)))
  const t=threaded(r*1.05,l*.26).translate(0,-h+l*.42,0)
  if(reservoir)g.push(barrel(r*.8,l*.34,0,32).translate(r*2.2,-h+l*.28,0),along([V(0,-h+l*.09,0),V(r*1.2,-h+l*.06,0),V(r*2.2,-h+l*.11,0)],r*.2,10))
  return [['black',merge([...g])],['steel',merge(s)],['alloy',merge([...e,t])]]
 },
 disc({radius:R=.19,inner:q=.11,width:w=.034,vents=true,drilled=true}){
  const g=[],n=clamp(Math.round(R*170),18,44);const face=s=>{const holes=[];if(drilled)for(let i=0;i<n;i++){const k=i%3,a=i/n*TAU;holes.push([Math.cos(a)*(q+(R-q)*(.28+.22*k)),Math.sin(a)*(q+(R-q)*(.28+.22*k)),.0032])}
   const t=vents?w*.3:w,sh=new T.Shape();sh.absarc(0,0,R,0,TAU);const c=new T.Path();c.absarc(0,0,q,0,TAU,true);sh.holes.push(c);for(const [x,y,r] of holes){const h=new T.Path();h.absarc(x,y,r,0,TAU,true);sh.holes.push(h)}
   return upY(crease(new T.ExtrudeGeometry(sh,{depth:t,bevelEnabled:false,curveSegments:drilled?28:40}).translate(0,0,-t/2),30)).translate(0,s*(w-t)/2,0)}
  if(vents){g.push(face(-1),face(1));const m=30;for(let i=0;i<m;i++)g.push(box((R-q)*.86,w*.42,.004,(R+q)/2,0,0,.05).rotateY(i/m*TAU+.0))}else g.push(face(0))
  return [['iron',merge(g)]]
 },
 ring:({radius=.05,inner,width=.01})=>[['steel',barrel(radius,width,inner??radius*.8,facets(radius,44))]],
 gear({radius:r=.05,inner=.015,width=.02,teeth=0,helix=0}){return [['steel',merge([cog(r,inner,width,teeth||Math.round(r*560),.045/r*.05+.05,helix),barrel(Math.max(inner*1.6,r*.34),width*1.3,inner,32)])]]},
 bearing({radius:r=.04,inner:q=.02,width:w=.02}){const b=[],m=(r+q)/2,k=(r-q)*.26,n=Math.max(7,Math.floor(TAU*m/(k*2.5)));for(let i=0;i<n;i++)b.push(new T.SphereGeometry(k,12,9).translate(Math.cos(i/n*TAU)*m,0,Math.sin(i/n*TAU)*m));return [['steel',merge([barrel(r,w,r-(r-q)*.28,44),barrel(q+(r-q)*.28,w,q,44)])],['alloy',merge(b)]]},
 belt({path,radius=.1,width:w=.02,thickness:t=.005}){
  const p=(path||Array.from({length:16},(_,i)=>[Math.cos(i/16*TAU)*radius,Math.sin(i/16*TAU)*radius,0])).map(arr),c=new T.CatmullRomCurve3(p,true,'centripetal',.2),n=Math.max(48,p.length*12),pos=[],o=V(0,0,1)
  const q=Array.from({length:n},(_,i)=>{const a=c.getPointAt(i/n),d=c.getTangentAt(i/n),s=V(-d.y,d.x,0).normalize();return [[-1,-1],[1,-1],[1,1],[-1,1]].map(([u,v])=>a.clone().addScaledVector(s,u*t/2).addScaledVector(o,v*w/2))})
  for(let i=0;i<n;i++)for(let k=0;k<4;k++){const a=q[i][k],b=q[i][(k+1)%4],d=q[(i+1)%n][k],e=q[(i+1)%n][(k+1)%4];for(const v of [a,d,b,b,d,e])pos.push(v.x,v.y,v.z)}
  const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(pos,3));return [['rubber',crease(g,30)]]
 },
 caliper({size:[w,h,d]=[.12,.08,.26],pistons=6,radius:R=.19}){
  // Tangent along Z, outward along Y; the disc centre is `radius` below.
  const a=Math.min(1.2,d/2/R),out=h*.55,inn=-h*.45,ring=(r0,r1,z,t)=>{const p=[];for(let i=0;i<=14;i++){const u=-a+2*a*i/14;p.push([Math.sin(u)*(R+r1),Math.cos(u)*(R+r1)-R])}for(let i=14;i>=0;i--){const u=-a+2*a*i/14;p.push([Math.sin(u)*(R+r0),Math.cos(u)*(R+r0)-R])}return outline(p,t,Math.min(.004,t*.12)).rotateY(Math.PI/2).translate(z,0,0)}
  const g=[ring(inn,out*.8,-w*.34,w*.3),ring(inn,out*.8,w*.34,w*.3),ring(out*.55,out,0,w*.98)],c=[],n=Math.max(1,Math.round(pistons/2))
  for(let i=0;i<n;i++){const u=(-a+2*a*(i+.5)/n)*.82;for(const s of [-1,1])c.push(place(barrel(h*.24,.008,0,28),V(s*w*.49,Math.cos(u)*(R-h*.02)-R,Math.sin(u)*(R-h*.02)),V(1,0,0)))}
  c.push(along([V(w*.3,h*.2,-d*.49),V(0,h*.62,-d*.47),V(-w*.3,h*.2,-d*.49)],.0032,10))
  return [['yellow',merge(g)],['steel',merge(c)]]
 },
 pad({size:[w,h,d]=[.018,.06,.12]}){return [['black',box(w*.32,h,d,w*.34,0,0,.1)],['pad',merge([-1,1].map(s=>box(w*.66,h*.9,d*.45,-w*.16,0,s*d*.24,.08)))]]},
 turbo({radius:r=.075}){
  // Snail housing whose section grows round the wheel; axis Y through both wheels.
  const snail=(R,y)=>{const n=40,m=14,pos=[];const at=(i,k)=>{const t=i/n,a=t*TAU*.97,s=R*(.16+.30*t),b=k/m*TAU,q=R*.68+s*(1+Math.cos(b));return V(Math.cos(a)*q,y+Math.sin(b)*s,Math.sin(a)*q)}
   for(let i=0;i<n;i++)for(let k=0;k<m;k++)for(const [u,v] of [[0,0],[0,1],[1,0],[1,0],[0,1],[1,1]]){const p=at(i+u,k+v);pos.push(p.x,p.y,p.z)}
   const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(pos,3));const t=R*.46,e=V(R*.68+t,y,0)
   return merge([crease(g,40),place(barrel(t,R*.8,t*.86,28),V(e.x,y,-R*.36),V(0,0,1)),place(barrel(t*1.3,R*.09,t*.86,28),V(e.x,y,-R*.76),V(0,0,1)),barrel(R*.74,R*.5,0,36).translate(0,y,0)])}
  return [['iron',snail(r,-r*.95)],['cast',merge([snail(r*1.02,r*.95),barrel(r*.62,r*.7,r*.52,36).translate(0,r*1.5,0)])],['black',merge([barrel(r*.42,r*1.4,0,30),barrel(r*.62,r*.12).translate(0,-r*.42,0),barrel(r*.62,r*.12).translate(0,r*.42,0)])],
   ['alloy',merge(Array.from({length:9},(_,i)=>box(r*.42,r*.22,.0015,r*.24,r*1.7,0,.05).rotateZ(.0).rotateY(i/9*TAU)))]]
 },
 radiator({size:[w,h,d]=[.5,.35,.05],tanks='sides'}){
  const side=tanks==='sides',a=side?w*.86:w,b=side?h:h*.86,g=[],f=[],n=clamp(Math.round(b/.011),6,60)
  for(let i=0;i<n;i++)f.push(new T.BoxGeometry(a,b/n*.32,d*.8).translate(0,((i+.5)/n-.5)*b,0))
  f.push(new T.BoxGeometry(a,b,d*.55))
  for(const s of [-1,1]){g.push(side?box(w*.075,h,d,s*w*.46,0,0,.3):box(w,h*.075,d,0,s*h*.46,0,.3));g.push(side?box(w*.9,h*.02,d*.9,0,s*h*.49,0):box(w*.02,h*.9,d*.9,s*w*.49,0,0));{const l=Math.min(d*.9,.045);g.push(place(barrel(Math.min(d*.38,.02),l),V(s*w*.45,s*h*.36,-d*.5-l*.35),V(0,0,1)))}}
  return [['core',merge(f)],['alloy',merge(g)]]
 },
 // Upside down, so that it pulls to the road. The chord shrinks towards the ends behind a straight trailing edge, which carries the gurney; pitch in radians.
 wing({span=1.4,chord=.25,thickness=.03,camber=.02,pitch=0}){
  const n=16,rows=[],half=span/2,p=[],y=x=>5*thickness*(.2969*Math.sqrt(x)-.126*x-.3516*x*x+.2843*x**3-.1015*x**4)+.0011,m=x=>-4*camber*x*(1-x),ease=t=>(t=clamp(t,0,1),t*t*(3-2*t))
  for(let i=0;i<=n;i++){const x=(1-Math.cos(i/n*Math.PI))/2;p.push([x,m(x)+y(x)])}for(let i=n;i>=0;i--){const x=(1-Math.cos(i/n*Math.PI))/2;p.push([x,m(x)-y(x)])}
  for(let i=0;i<=30;i++){const x=(i/15-1)*half,e=Math.abs(x)/half,c=chord*(1-.28*e**4),a=pitch*(.75+.25*Math.cos(e*Math.PI/2)),back=chord*.5-.75*c,drop=.010+(.75*chord*Math.sin(pitch)-.75*c*Math.sin(a))-.022*ease((e-.86)/.14)
   rows.push(p.map(([u,v])=>{const z=(.25-u)*c,h=v*(.6+.4*c/chord);return V(x,drop+h*Math.cos(a)-z*Math.sin(a),-back+z*Math.cos(a)+h*Math.sin(a))}))}
  return [['carbon',loft(rows,50)]]
 },
 tyre({radius:R=.343,inner:q=.24,width:w=.28,mark,wet}){
  const h=w/2,d=R-q,o=[-.56,-.19,.19,.56],side=[[q+.001,.80],[q+.004,.900],[q+.009,.935],[q+.014,.925],[q+.020,.950],[q+d*.36,.990],[q+d*.52,1.0],[q+d*.66,.990],[q+d*.70,1.0],[q+d*.74,.985],[R-d*.15,.935],[R-d*.075,.885],[R-d*.03,.825],[R-.0012,.76]]
  const p=side.map(([r,x])=>[r,-x*h]);for(const g of o)p.push([R,(g-.050)*h],[R-.0065,(g-.040)*h],[R-.0065,(g+.040)*h],[R,(g+.050)*h])
  p.push(...side.slice().reverse().map(([r,x])=>[r,x*h]),[q-.003,0],[q+.001,-h*.80])
  // Short slanted grooves in the blocks, longer and closer on the wet tyre. They stand a hair above the tread, as dark as the grooves.
  const cut=[],n=wet?64:40;for(let i=0;i<n;i++)for(const s of [-1,1]){cut.push(new T.BoxGeometry(.0012,h*(wet?.40:.24),wet?.009:.0045).rotateX(.55*s).translate(R-.0001,s*h*.375,0).rotateY(i/n*TAU));if(wet||i%2)cut.push(new T.BoxGeometry(.0012,h*.16,.005).rotateX(.3*s).translate(R-.0014,s*h*.69,0).rotateY((i+.5)/n*TAU))}
  const out=[['rubber',lathe(p,88,30)],['plastic',merge(cut)]]
  // The name of the game twice on each side. Its colour says which rubber it is.
  if(mark)out.push([{hard:'white',medium:'yellow',soft:'red',wet:'blue'}[mark],merge([-1,1].flatMap(s=>[Math.PI/2,-Math.PI/2].map(a=>ringText('SLIPSTREAM',q+d*.375,s*(h+.0004),s,d*.27,a))))])
  return out
 },
 // A forged wheel: every spoke parts in two on its way out, and rises from the hub to the lip.
 rim({radius:R=.24,width:w=.27,spokes=5}){
  const h=w/2,g=[lathe([[R*.975,-h],[R*1.045,-h],[R*1.045,-h*.95],[R*.97,-h*.86],[R*.915,-h*.5],[R*.915,h*.45],[R*.97,h*.84],[R*1.045,h*.95],[R*1.045,h*.985],[R*1.035,h],[R*1.012,h*.985],[R*.985,h*.93],[R*.965,h*.88],[R*.945,h*.72],[R*.89,h*.42],[R*.885,-h*.48],[R*.93,-h*.84],[R*.975,-h]],88,26)],n=spokes,m=9
  const spread=TAU/n*.245,ease=t=>t*t*(3-2*t),slim=clamp(7/n,.62,1.15)
  for(let i=0;i<n;i++)for(const s of [-1,1]){
   const rows=[];for(let k=0;k<=m;k++){const t=k/m,r=R*(.20+.755*t),a=i/n*TAU+s*spread*(.10+.90*ease(Math.min(1,t*1.05))),top=h*(.60+.285*t**2.1),half=R*slim*(.052-.014*t+.012*t**6),deep=h*(.26-.05*t),c=V(Math.cos(a),0,Math.sin(a)),e=V(-Math.sin(a),0,Math.cos(a)),at=(u,y)=>c.clone().multiplyScalar(r).addScaledVector(e,u*half).setY(y);rows.push([at(-1,top-deep),at(-1,top-deep*.22),at(-.62,top),at(.62,top),at(1,top-deep*.22),at(1,top-deep)])}
   g.push(loft(rows,28))
  }
  g.push(lathe([[.030,h*.30],[R*.27,h*.30],[R*.30,h*.36],[R*.30,h*.575],[R*.285,h*.62],[R*.16,h*.62],[R*.15,h*.60],[.034,h*.60],[.030,h*.58],[.030,h*.30]],64,30))
  return [['black',merge(g)]]
 },
 tank({size,radius:r=.05,length:l=.2}){
  if(size){const [w,h,d]=size;return [['plastic',box(w,h,d,0,0,0,.18)],['black',merge([barrel(Math.min(w,d)*.16,h*.1,0,32).translate(w*.2,h*.54,0)])]]}
  return [['alloy',merge([barrel(r,l,0,44,.3)])],['black',barrel(r*.5,l*.12,0,28).translate(0,l*.55,0)]]
 },
 arch({radius:r=.39,width:w=.26,angle=200,thickness:t=.004}){ // wheel-arch liner, open at the bottom; axis Y
  const a=angle*Math.PI/360,p=[];for(let i=0;i<=28;i++){const u=-a+2*a*i/28;p.push([Math.sin(u)*r,Math.cos(u)*r])}for(let i=28;i>=0;i--){const u=-a+2*a*i/28;p.push([Math.sin(u)*(r-t),Math.cos(u)*(r-t)])}
  return [['plastic',upY(outline(p,w))]]
 },
 battery({size:[w,h,d]=[.24,.18,.17]}){return [['plastic',merge([box(w,h*.84,d,0,-h*.06,0,.05),box(w*1.01,h*.1,d*1.01,0,h*.33,0,.1)])],['steel',merge([-1,1].map(s=>barrel(.009,h*.12,0,24).translate(s*w*.36,h*.42,d*.28)))],['red',box(.03,.012,.03,w*.36,h*.385,d*.28)]]}
}
function turn(g){ // reverse triangle winding after a mirror
 g=flat(g);const p=g.attributes.position.array;for(let i=0;i<p.length;i+=9)for(let k=0;k<3;k++){const t=p[i+3+k];p[i+3+k]=p[i+6+k];p[i+6+k]=t}return crease(g)
}
function cog(r,inner,width,teeth,depth=.08,helix=0){
 const s=new T.Shape(),n=clamp(teeth,6,90),q=r*(1-Math.max(.05,Math.min(.2,depth)))
 for(let i=0;i<n;i++)for(const [u,k] of [[0,q],[.22,q],[.36,r],[.64,r],[.78,q]]){const a=(i+u)/n*TAU,x=Math.cos(a)*k,y=Math.sin(a)*k;i||u?s.lineTo(x,y):s.moveTo(x,y)}
 s.closePath();if(inner>0){const h=new T.Path();h.absarc(0,0,inner,0,TAU,true);s.holes.push(h)}
 const g=new T.ExtrudeGeometry(s,{depth:width,steps:helix?4:1,bevelEnabled:false,curveSegments:20}).translate(0,0,-width/2)
 if(helix){const p=g.attributes.position;for(let i=0;i<p.count;i++){const a=p.getZ(i)/r*Math.tan(helix*Math.PI/180),x=p.getX(i),y=p.getY(i);p.setX(i,x*Math.cos(a)-y*Math.sin(a));p.setY(i,x*Math.sin(a)+y*Math.cos(a))}}
 return upY(crease(g,25))
}
function threaded(r,l){const n=clamp(Math.round(l/.0022),4,40),p=[[0,-l/2]];for(let i=0;i<n;i++)p.push([r*.88,(i/n-.5)*l],[r,((i+.5)/n-.5)*l]);p.push([r*.88,l/2],[0,l/2]);return lathe(p,20,20)}

const AXIS={x:g=>g.rotateZ(-Math.PI/2),y:g=>g,z:g=>g.rotateX(Math.PI/2)}
const known=new Map()
// -> [{finish, geometry}] in the part's own frame; identical descriptions share geometry.
export function partMesh(mesh){
 const key=JSON.stringify(mesh);if(known.has(key))return known.get(key)
 const by=new Map(),add=m=>{
  if(m.shape==='group'){for(const x of m.parts)add({...x,at:[0,1,2].map(i=>(x.at?.[i]||0)+(m.at?.[i]||0))});return}
  let list;try{list=(S[m.shape]||S.box)(m)}catch(e){console.warn('Part shape',m.shape,e.message);list=S.box({})}
  list.forEach(([f,g],i)=>{
   if(m.axis)g=AXIS[m.axis](g);if(m.at)g.translate(...m.at)
   const name=i===0&&m.finish?m.finish:f;if(!by.has(name))by.set(name,[]);by.get(name).push(g)
  })
 }
 add(mesh);const out=[...by].map(([finish,l])=>({finish,geometry:unwrap(merge(l),finish==='carbon'?44:22)}))
 known.set(key,out);return out
}

/* ---------- screws ---------- */
// Unit heads: 1 across the flats, seat at y=0. Shanks are 1 in diameter and 1 long, below the seat.
const hexagon=(r,k=0)=>Array.from({length:6},(_,i)=>[Math.cos(i*TAU/6+k)*r,Math.sin(i*TAU/6+k)*r]),HEX=1/Math.sqrt(3)
function socketed(profile,recess,depth,top){ // solid of revolution with a dark-walled recess in its top face
 const s=new T.Shape();s.absarc(0,0,top,0,TAU);const h=new T.Path(recess.map(p=>new T.Vector2(...p)).reverse());s.holes.push(h)
 const y=profile.at(-1)[1],cap=new T.ShapeGeometry(s,28).rotateX(-Math.PI/2).translate(0,y,0),wall=[],n=recess.length
 for(let i=0;i<n;i++){const a=recess[i],b=recess[(i+1)%n];const A=[a[0],y,-a[1]],B=[b[0],y,-b[1]],C=[a[0],y-depth,-a[1]],D=[b[0],y-depth,-b[1]];wall.push(...A,...B,...C,...B,...D,...C)}
 const w=new T.BufferGeometry();w.setAttribute('position',new T.Float32BufferAttribute(wall,3))
 const floor=new T.ShapeGeometry(new T.Shape(recess.map(p=>new T.Vector2(...p)))).rotateX(-Math.PI/2).translate(0,y-depth,0)
 const lit=merge([lathe(profile,28,30),cap]),g=merge([lit,w,floor]);g.userData.dark=lit.attributes.position.count;return g
}
const lobes=r=>Array.from({length:36},(_,i)=>{const a=i/36*TAU,k=r*(1+.13*Math.cos(6*a));return [Math.cos(a)*k,Math.sin(a)*k]})
const cross=r=>[[-.3,-1],[.3,-1],[.3,-.3],[1,-.3],[1,.3],[.3,.3],[.3,1],[-.3,1],[-.3,.3],[-1,.3],[-1,-.3],[-.3,-.3]].map(p=>[p[0]*r,p[1]*r])
const HEADS={
 hex:()=>merge([upY(outline(hexagon(HEX*.97),.62,.03)).translate(0,.36,0),barrel(.62,.1,0,32,.4).translate(0,.05,0)]),
 nut:()=>merge([upY(outline(hexagon(HEX*.97),.72,.04,[[0,0,.27]])).translate(0,.42,0),barrel(.62,.1,.27,32,.4).translate(0,.05,0)]),
 socket:()=>socketed([[0,0],[.88,0],[.9,.03],[.9,1.02],[.84,1.08]],hexagon(.5*HEX*2*.98),.62,.84),
 button:()=>socketed([[0,0],[1,0],[1.02,.05],[.92,.28],[.62,.46]],hexagon(HEX*.98),.3,.62),
 torx:()=>socketed([[0,0],[.86,0],[.9,.04],[.88,.46],[.74,.56]],lobes(.45),.4,.74),
 flush:()=>socketed([[0,-.10],[.86,-.02],[.88,.01],[.85,.035]],lobes(.45),.4,.85),      // countersunk, level with a panel
 cross:()=>socketed([[0,0],[.98,0],[1,.05],[.88,.3],[.62,.42]],cross(.42),.3,.62),
 slot:()=>socketed([[0,0],[.98,0],[1,.05],[.94,.3],[.8,.36]],[[-.72,-.09],[.72,-.09],[.72,.09],[-.72,.09]],.2,.8),
 grub:()=>socketed([[0,-.1],[.86,-.1],[.9,-.05],[.9,.06],[.86,.1]],hexagon(HEX*.98),.5,.86),
 clip:()=>merge([barrel(1.05,.16,0,36,.4).translate(0,.08,0),box(1.5,.1,.16,0,.2,0,.2)]),
 bleed:()=>merge([upY(outline(hexagon(HEX*.97),.5,.03)).translate(0,.25,0),lathe([[.22,.5],[.22,1.0],[.3,1.06],[.18,1.3],[.07,1.3],[.07,.9]],20)])}
const ALIAS=[[/clip|dzus|quarter/,'clip'],[/bleed/,'bleed'],[/nut/,'nut'],[/button|dome/,'button'],[/torx|star/,'torx'],[/cross|phil|pozi/,'cross'],[/slot|flat/,'slot'],[/grub|set/,'grub'],[/socket|cap|allen/,'socket']]
export const headKind=(name='')=>ALIAS.find(([r])=>r.test(name.toLowerCase()))?.[1]||'hex'
const heads=new Map()
export function headMesh(kind){if(!heads.has(kind))heads.set(kind,shade(unwrap(HEADS[kind](),1)));return heads.get(kind)}
function shade(g){const n=g.attributes.position.count,c=new Float32Array(n*3).fill(1),d=g.userData.dark??n;c.fill(.09,d*3);g.setAttribute('color',new T.BufferAttribute(c,3));return g}
let shank
export function shankMesh(){
 // Stripes stand in for the thread; the tip is chamfered.
 if(shank)return shank
 const g=new T.LatheGeometry([[0,-1],[.40,-1],[.5,-.95],[.5,0]].map(p=>new T.Vector2(...p)),14)
 const map=picture(64,(c,n)=>{for(let y=0;y<n;y++){const s=Math.sin(y/n*TAU*4),k=127+s*100;c.fillStyle=`rgb(127,${k|0},${(150+60*Math.abs(Math.cos(y/n*TAU*4)))|0})`;c.fillRect(0,y,n,1)}})
 map.repeat.set(1,5);shank={geometry:g,material:new T.MeshStandardMaterial({color:'#b9bdc2',metalness:1,roughness:.4,normalMap:map,normalScale:new T.Vector2(1.1,1.1)})}
 return shank
}
