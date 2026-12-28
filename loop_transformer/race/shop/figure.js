// The mechanic in the scene, as others see him: overalls, boots, cap and safety glasses on the skeleton of body.js. His hands and sleeves are drawn by arms.js; they end
// in the shoulders of this body.
import * as T from '../assets/three.js'
import {stand,parts,limb,solid,JOINTS,SHIN,CREEPER} from './body.js'
import {worn,limb as trouser} from './arms.js'
import {overalls,trousers,face,pane,touch} from './skin.js'
export {JOINTS,CREEPER}
const V=()=>new T.Vector3(),read=async n=>(await fetch(new URL('../assets/'+n,import.meta.url))).arrayBuffer()
const skin=d=>{const g=new T.BufferGeometry(),n=d.p.length/3,look=new Uint8Array(n*4);for(let i=0;i<n;i++){look[i*4+1]=d.c[i*4+3];look[i*4+2]=120}
 for(const [k,a,size,unit] of [['position',d.p,3],['normal',d.n,4,true],['tint',d.c,4,true],['look',look,4,true],['skinIndex',d.b,4],['skinWeight',d.w,4,true]])g.setAttribute(k,new T.BufferAttribute(a,size,unit));g.setIndex(new T.BufferAttribute(d.i,1));return g}
// Leather takes light by its roughness, skin and glass by their shine.
const dull=g=>{const l=g.attributes.look;for(let i=0;i<l.count;i++)l.setY(i,1-l.getY(i)*.85);return g}
let shared=null
// `mats`: the rubber mats of the room (data.room.mats); he stands on them and not in them.
export function createFigure(scene,shop,{fine=true,mats=[]}={}){
 const floor=(x,z)=>mats.some(m=>x>m.x&&x<m.x+m.w&&z>m.z&&z<m.z+m.d)?.010:0,dark=[0,1,2].map(touch)
 shared??=Promise.all([read('shop-figure.bin'),read('shop-leg.bin')]).then(([a,leg])=>{const k=fine?0:1,p=parts(a);return {body:skin(p[k]),head:skin(p[2+k]),boot:dull(skin(p[4+k])),lens:skin(p[6]),leg}})
 const root=new T.Group(),head=new T.Group();root.add(head,...dark);scene.add(root);root.visible=false;const chest=V(),brow=V(),shin=[V(),V()];let own=null,last=null,now=null;const wear=shop.wear
 const f={root,head,eye:V(),going:0,shoulders:[[0,0,0],[0,0,0]],solid:[],
  // A pose of the engine, {body,hands}; more of it: lie, reach, look, see body.js.
  pose(p){last=p;const s=now=stand({going:f.going,...p});f.eye.fromArray(s.J.eye);chest.fromArray(s.J.chest);brow.fromArray(s.J.eye);f.shoulders=[s.J['shoulder.right'],s.J['shoulder.left']];f.solid=solid(s);if(!own)return s
   const put=(m,a)=>{m.skeleton.boneMatrices.set(a);m.skeleton.boneTexture.needsUpdate=true};put(own.body,s.bones.body);put(own.head,s.bones.head);put(own.lens,s.bones.head)
   for(const h of [0,1]){const n=h?'left':'right',o=own.legs[h];const J=s.J['ankle.'+n],toe=s.J['toes.'+n],on=floor((J[0]+toe[0])/2,(J[2]+toe[2])/2),up=Math.max(0,Math.min(J[1]-.075,toe[1]-.012)),b=s.bones.boots[h];b[13]+=on;b[29]+=on;put(own.boots[h],b)
    const flat=1-Math.min(1,Math.max(0,s.T['ankle.'+n][1][1]<.99?(J[1]-.075)/.10:0)),m=dark[h];m.position.set(toe[0]+(J[0]-toe[0])*.62*flat,on+.002,toe[2]+(J[2]-toe[2])*.62*flat);m.rotation.y=Math.atan2(toe[0]-J[0],toe[2]-J[2]);m.scale.set(.25,1,.24+.22*flat);m.material.opacity=Math.max(0,1-up/.05);m.visible=up<.05
    if(h){const K=s.J['knee.left'],k=dark[2];k.position.set(K[0],floor(K[0],K[2])+.002,K[2]);k.scale.set(.26,1,.26);k.visible=K[1]<.14;k.material.opacity=Math.max(0,1-(K[1]-.078)/.06);
     if(p.lie>.5){const a=s.J.pelvis,b=s.J.neck;k.position.set((a[0]+b[0])/2,floor(a[0],a[2])+.002,(a[2]+b[2])/2);k.rotation.y=Math.atan2(b[0]-a[0],b[2]-a[2]);k.scale.set(.85,1,1.45);k.visible=true;k.material.opacity=.8}else k.rotation.y=0}
    shin[h].set(J[0],J[1],J[2]);const l=limb(s.J['ankle.'+n],s.J['knee.'+n],s.J['hip.'+n],SHIN,s.T['knee.'+n][2].map(x=>-x),o.m.skeleton.boneMatrices);o.m.skeleton.boneTexture.needsUpdate=true;o.bend(l.angle)}
   return s},
  // Places and turns of all joints by name, and how far a place is from his body.
  get joints(){return now},gap(p){let g=9;for(const [a,b,r] of f.solid){const d=b.map((x,i)=>x-a[i]),q=[p.x-a[0],p.y-a[1],p.z-a[2]],t=Math.max(0,Math.min(1,(d[0]*q[0]+d[1]*q[1]+d[2]*q[2])/(d[0]**2+d[1]**2+d[2]**2||1)));g=Math.min(g,Math.hypot(...q.map((x,i)=>x-d[i]*t))-r)}return g},
  triangles(){let n=0;root.traverse(o=>{if(o.isMesh&&o.material.colorWrite)n+=Math.min(o.geometry.index.count,o.geometry.drawRange.count)/3});return n}}
 f.ready=shared.then(d=>{const cloth=trousers(wear),low=!fine,leg=h=>trouser(d.leg,SHIN,.085,cloth,undefined,shin[h],{fine,size:.45});own={body:worn(d.body,overalls(wear),11,chest,{size:.35,low}),head:worn(d.head,face(wear),2,brow,{size:.15,low}),lens:worn(d.lens,pane(),2,brow,{size:.1,low,shade:false}),boots:[0,1].map(h=>worn(d.boot,shop.boots,2,shin[h],{size:.2,low})),legs:[leg(0),leg(1)]}
  own.lens.castShadow=false;own.lens.renderOrder=6;head.add(own.head,own.lens);root.add(own.body,...own.boots,...own.legs.map(l=>l.m));if(last)f.pose(last)})
 return f}
