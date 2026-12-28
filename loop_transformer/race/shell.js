// Body panels in other shapes, as tools/body/game.py made them, and the signs painted on the car.
// Everything is worked out in the frame of the model: metres, +X left, +Y up, +Z forward. parts/shells.py has the sizes and what they do.
import * as T from './assets/three.js'
const ease=(a,b,x)=>{x=Math.max(0,Math.min(1,(x-a)/(b-a)));return x*x*(3-2*x)}

/* ---------- long tail ---------- */
const TAIL={from:-1.73,to:-1.99,length:.24,taper:.038}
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

/* ---------- versions ---------- */
export const FITTED=/^(arch|fin)(\.|$)/          // parts that are drawn in the model but hang on another panel
export const longTail=look=>look.variant.rear_clam==='longtail'
// What a version of a part adds to it: [[material name, geometry]].
export const pieces=(kit,id,v)=>(kit.shells.get(id)||[]).filter(x=>x.only.includes(v)).map(x=>[x.name,x.g])
export function join(list){
 let n=0,m=0;for(const g of list){n+=g.attributes.position.count;m+=g.index.count}
 const P=new Float32Array(n*3),N=new Float32Array(n*3),I=new Uint32Array(m);let o=0,k=0
 for(const g of list){P.set(g.attributes.position.array,o*3);N.set(g.attributes.normal.array,o*3);for(const i of g.index.array)I[k++]=i+o;o+=g.attributes.position.count}
 const g=new T.BufferGeometry();g.setAttribute('position',new T.BufferAttribute(P,3));g.setAttribute('normal',new T.BufferAttribute(N,3));g.setAttribute('uv',new T.BufferAttribute(new Float32Array(n*2),2));g.setIndex(new T.BufferAttribute(I,1));return g
}
// The pieces of every part in `ids` ([id, version]) as [{name, g}], one geometry per material with the range of each part.
export function assemble(kit,ids){
 const by=new Map();for(const [id,v] of ids)for(const [name,g] of pieces(kit,id,v)){if(!by.has(name))by.set(name,[]);by.get(name).push([id,g])}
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
