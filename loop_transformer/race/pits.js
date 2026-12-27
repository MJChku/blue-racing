// The pit boxes beside the track: marked bays on the tarmac, and behind the rail the crew with air, tyres and boards.
// Places come from the server (course.boxes), and what happens there from the state of the cars. Nothing solid stands on the road or its verge:
// the physics has no such objects. Only the crew comes over the rail, while a car stands in its box, and it goes when another one comes too close.
import * as T from './assets/three.js'
import {CROWN,smooth,hash} from './track.js'
import {geometry,hazy,lettering} from './world.js'

const clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),V=(x,y,z)=>new T.Vector3(x,y,z),UP=V(0,1,0)
const PAD=6.6,LIFT=.10,RUN=4.6,GREY='#8b9197'      // depth of the paved strip and height of the jacks in metres, speed of the crew in m/s
const STOP=-1,GO=-2                                // signals beside the number of the box

/* ---------- shapes ---------- */
// Several shapes as one, each in its colour. team: share of the colour that the instance gives.
function merge(list){
 const p=[],n=[],c=[],t=[],i=[],hue=new T.Color()
 for(const [g,color,team=0] of list){const a=p.length/3,P=g.attributes.position,N=g.attributes.normal;hue.set(color)
  for(let k=0;k<P.count;k++){p.push(P.getX(k),P.getY(k),P.getZ(k));n.push(N.getX(k),N.getY(k),N.getZ(k));c.push(hue.r,hue.g,hue.b);t.push(team)}
  if(g.index)for(const k of g.index.array)i.push(a+k);else for(let k=0;k<P.count;k++)i.push(a+k)}
 const g=new T.BufferGeometry();for(const [k,v,s] of [['position',p,3],['normal',n,3],['color',c,3],['team',t,1]])g.setAttribute(k,new T.Float32BufferAttribute(v,s));g.setIndex(i);return g
}
const box=(x,y,z,a,b,c)=>new T.BoxGeometry(a,b,c).translate(x,y,z)
function bone(a,b,r,s=r){
 const d=b.clone().sub(a),l=d.length();return new T.LatheGeometry([[0,-r],[r*.94,-r*.34],[(r+s)*.52,l*.5],[s*.94,l+s*.34],[0,l+s]].map(q=>new T.Vector2(...q)),7).applyQuaternion(new T.Quaternion().setFromUnitVectors(UP,d.divideScalar(l))).translate(a.x,a.y,a.z)
}
// A mechanic, feet at the origin, looking along +z. Joints: pelvis, chest, head, then elbow, hand, knee and ankle, left and right.
function person([pelvis,chest,head,...j]){
 const q=j.map(v=>V(...v)),P=V(...pelvis),C=V(...chest),H=V(...head),suit='#262b33',list=[]
 list.push([bone(P,C,.142,.158).scale(1.28,1,1.02),suit],[bone(C,H.clone().lerp(C,.30),.085,.075),suit])
 list.push([bone(P.clone().lerp(C,.70),P.clone().lerp(C,.80),.158,.158).scale(1.30,1,1.05),'#fff',1])
 for(const s of [0,1]){const side=s?-1:1,shoulder=V(side*.200,.035,0).add(C),hip=V(side*.09,-.03,0).add(P),[elbow,hand,knee,ankle]=[q[s],q[2+s],q[4+s],q[6+s]]
  list.push([bone(shoulder,elbow,.074,.055),suit],[bone(elbow,hand,.053,.042),suit],[bone(hand,V(0,-.03,.05).add(hand),.045,.035),'#101113'],[bone(hip,knee,.102,.074),suit],[bone(knee,ankle,.070,.054),suit])
  list.push([bone(V(0,-.035,-.04).add(ankle),V(0,-.045,.15).add(ankle),.048,.040),'#0d0e10'])}
 list.push([new T.SphereGeometry(.152,12,8).scale(.94,1.02,1.08).translate(H.x,H.y,H.z),'#fff',1],[new T.SphereGeometry(.156,9,3,Math.PI*.10,Math.PI*.80,1.22,.52).scale(.95,1.02,1.09).translate(H.x,H.y,H.z),'#07090c'])
 return merge(list)
}
const POSES={
 stand:[[0,.95,0],[0,1.38,0],[0,1.63,.03],[.26,1.13,.0],[-.26,1.13,.0],[.23,.90,.13],[-.23,.90,.13],[.11,.51,.04],[-.11,.51,.04],[.13,.10,-.01],[-.13,.10,-.01]],
 hold:[[0,.94,0],[0,1.36,.05],[0,1.61,.11],[.25,1.11,.14],[-.25,1.11,.14],[.09,1.02,.42],[-.09,.97,.34],[.12,.50,.10],[-.12,.51,-.03],[.14,.10,.10],[-.14,.10,-.12]],
 run:[[0,.93,0],[0,1.34,.13],[0,1.58,.21],[.28,1.10,-.10],[-.26,1.10,.24],[.22,1.02,.16],[-.17,1.24,.44],[.10,.66,.36],[-.10,.52,-.04],[.10,.28,.22],[-.10,.32,-.42]],
 kneel:[[0,.50,-.16],[0,.90,.02],[0,1.14,.10],[.24,.66,.12],[-.23,.62,.10],[.07,.46,.32],[-.04,.42,.23],[.17,.50,.24],[-.14,.09,.06],[.17,.10,.20],[-.14,.10,-.34]]}
const tyre=()=>merge([[new T.LatheGeometry([[.300,-.150],[.343,-.10],[.343,.10],[.300,.150],[.235,.125],[0,.105]].map(p=>new T.Vector2(...p)),14),'#17181a'],[new T.RingGeometry(.278,.291,14).rotateX(-Math.PI/2).translate(0,.1485,0),'#d8a800']])
const gun=()=>merge([[new T.CylinderGeometry(.045,.05,.17,10).rotateX(Math.PI/2).translate(0,.44,.32),'#b31b14'],[new T.CylinderGeometry(.028,.028,.12,8).rotateX(Math.PI/2).translate(0,.44,.46),'#9aa0a5'],[box(0,.36,.27,.035,.13,.05),'#15171a']])
// A hose from (0,0) to (1,-1), thinner in the plane where the instance stretches it.
function hose(){
 const p=[],i=[],n=12,m=4;for(let k=0;k<=n;k++){const t=k/n,x=t,y=-Math.pow(t,1.45);for(let j=0;j<m;j++){const a=j/m*6.2832;p.push(x+.0075*Math.cos(a),y+.0045*Math.cos(a),.016*Math.sin(a));if(k<n){const q=k*m+j,r=k*m+(j+1)%m;i.push(q,r,q+m,r,r+m,q+m)}}}
 return geometry(p,i)
}

/* ---------- surfaces ---------- */
// One picture holds the boards of the teams, the signals with the numbers, and the digits on the tarmac: [x, y, width, height] in pixels.
const WIDE=1024,ROW=70,rows=n=>Math.ceil(n/2),tall=n=>(rows(n)+Math.ceil((n+2)/9))*ROW+150
const teamAt=k=>[k%2*512,Math.floor(k/2)*ROW,512,ROW],signalAt=(k,n)=>{const j=k<0?n-1-k:k;return [j%9*113,(rows(n)+Math.floor(j/9))*ROW,113,ROW]},digitAt=(d,n)=>[d*102,tall(n)-150,102,150]
function draw(c,teams){
 const n=teams.length,font=(w,h)=>{c.font=w+' '+h+'px Saira,Arial'},plain=(text,[x,y,w,h],back,size)=>{c.fillStyle=back;c.fillRect(x,y,w,h);c.fillStyle='#fff';c.textAlign='center';font(800,size);c.fillText(text,x+w/2,y+h*.54,w-6)}
 c.textBaseline='middle';c.fillStyle='#000';c.fillRect(0,0,WIDE,tall(n))
 teams.forEach((t,k)=>{
  const [x,y,w,h]=teamAt(k);c.fillStyle=t?'#15181d':'#4b5157';c.fillRect(x,y,w,h);c.fillStyle=t?t.color:GREY;c.fillRect(x,y,96,h);c.fillRect(x,y+h-7,w,7)
  c.fillStyle='#0d0f12';c.textAlign='center';font(800,56);c.fillText(k+1,x+48,y+h*.51,88)
  if(t){c.fillStyle='#f4f5f6';c.textAlign='left';font(700,44);c.fillText(t.name,x+114,y+h*.50,w-130)}
  plain(k+1,signalAt(k,n),'#20252b',56)})
 plain('STOP',signalAt(STOP,n),'#c4140f',44);plain('GO',signalAt(GO,n),'#0b8a3c',52)
 for(let d=0;d<10;d++)plain(d,digitAt(d,n),'#000',150)
}
// Lines are computed from metres in the bay, so they stay sharp at any distance. spot: along, across, half length, half width; or a digit.
function markMaterial(map){
 const m=new T.MeshStandardMaterial({map,transparent:true,depthWrite:false,roughness:.8,polygonOffset:true,polygonOffsetFactor:-2})
 m.onBeforeCompile=s=>{
  s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nattribute vec4 spot;attribute vec3 hue;varying vec4 vSpot;varying vec3 vHue;').replace('#include <begin_vertex>','#include <begin_vertex>\nvSpot=spot;vHue=hue;')
  s.fragmentShader=s.fragmentShader.replace('#include <common>',`#include <common>
uniform vec4 wet;varying vec4 vSpot;varying vec3 vHue;
float h2(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
float n2(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h2(i),h2(i+vec2(1,0)),f.x),mix(h2(i+vec2(0,1)),h2(i+vec2(1,1)),f.x),f.y);}
float bar(float x,float a,float b){float w=max(fwidth(x),.004);return clamp((x-a)/w+.5,0.,1.)*clamp((b-x)/w+.5,0.,1.);}`)
  .replace('#include <map_fragment>',`
float worn=.55+.45*smoothstep(.22,.55,.6*n2(vSpot.xy*vec2(3.,9.))+.4*n2(vSpot.xy*31.)),ink=0.;vec3 coat=vec3(.60,.60,.57);
if(vSpot.z<0.)ink=texture2D(map,vMapUv).r;
else{
 float x=vSpot.x,y=vSpot.y,L=vSpot.z,W=vSpot.w,rim=bar(y,-W,-W+.10)+bar(y,W-.10,W);
 ink=bar(x,L-.28,L)*bar(y,-W,W)+bar(x,-L,-L+.10)*bar(y,-W,W)*(1.-bar(y,-W+.7,W-.7))+rim*bar(x,-L,L);
 // The team's colour inside the left line and in front of the stop line.
 float team=bar(y,-W+.16,-W+.30)*bar(x,-L+.2,L-.4)+bar(x,L-.46,L-.34)*bar(y,-W+.16,W-.16);coat=mix(coat,vHue,clamp(team,0.,1.));ink=max(min(ink,1.),team);
}
diffuseColor=vec4(coat*(1.-.35*wet.x),.86*clamp(ink,0.,1.)*worn);`)
  .replace('#include <roughnessmap_fragment>','#include <roughnessmap_fragment>\nroughnessFactor=mix(roughnessFactor,.28,wet.x);')
 }
 return hazy(m)
}

/* ---------- build ---------- */
export function buildPits(track,group){
 const P=track.pits,none={bays:[],step(){},show(){},reset(){}};if(!P)return none
 const L=track.length,list=P.s,n=list.length,p={},root=new T.Group(),near=new T.Group();root.add(near);group.add(root)
 const teams=Array(n).fill(null),map=lettering(c=>draw(c,teams),WIDE,tall(n)),ctx=map.image.getContext('2d')
 const rail=k=>track.rail(list[k],1),crown=(s,y)=>CROWN*Math.max(0,1-(y/track.half(s))**2)
 // Height of the ground: tarmac, verge, or the paved strip.
 const level=(s,y)=>{const e=track.at(s,y,p).y;return y<track.rail(s,1)+.3?e+(y<track.half(s)?crown(s,y):-.04):e+.05}
 // A point of box k, f metres along the road and r metres right of its middle, u above the ground there.
 const put=(k,f,r,u,out)=>{const h=level(list[k]+f,r);return out.set(p.x,h+u,p.z)}
 const props=hazy(new T.MeshStandardMaterial({vertexColors:true,roughness:.72}))

 // Paint on the tarmac.
 const mark=markMaterial(map),hues=[]
 {const pos=[],uv=[],spot=[],idx=[]
  const patch=(k,f0,f1,r0,r1,nf,nr,each)=>{const a=pos.length/3;for(let i=0;i<=nf;i++)for(let j=0;j<=nr;j++){const f=f0+(f1-f0)*i/nf,r=r0+(r1-r0)*j/nr;track.at(list[k]+f,r,p);pos.push(p.x,p.y+crown(list[k]+f,r)+.012,p.z);each(f,r,i/nf,j/nr);hues.push(k)
    if(i<nf&&j<nr){const b=a+i*(nr+1)+j,c=b+nr+1;idx.push(b,b+1,c,b+1,c+1,c)}}}
  for(let k=0;k<n;k++){
   let half=1e9;for(let f=-3;f<=3;f++)half=Math.min(half,track.half(list[k]+f));const W=Math.min(1.22,half-.05-P.y)
   patch(k,-2.95,2.95,P.y-W-.03,P.y+W+.03,4,4,(f,r)=>{spot.push(f,r-P.y,2.9,W);uv.push(0,0)})
   const text=String(k+1),w=.62;[...text].forEach((d,i)=>{const r=P.y+(i-(text.length-1)/2)*w;patch(k,3.25,4.75,r-w/2,r+w/2,1,1,(f,_,a,b)=>{spot.push(f,r,-1,0);const [x,y,w_,h]=digitAt(+d,n);uv.push((x+w_*b)/WIDE,1-(y+h*(1-a))/tall(n))})})
  }
  const m=new T.Mesh(geometry(pos,idx,{uv:[uv,2],spot:[spot,4],hue:[new Float32Array(pos.length),3]}),mark);m.receiveShadow=true;root.add(m);hues.mesh=m}

 // Behind the rail: a paved strip, a roof, tools, a fuel rig, and a gantry whose arm ends above the verge.
 const pieces=[],lay=(g,k,f,r,color,turn=0)=>{put(k,f,r,0,at);pieces.push([g.rotateY(Math.atan2(p.tx,p.tz)+turn).translate(at.x,at.y,at.z),color])},at=V(),tip=[],stacks=[]
 {const pos=[],col=[],idx=[],w=5,c=new T.Color();let a=0
  for(let s=P.from;s<=P.to;s+=2,a+=w)for(let j=0;j<w;j++){const r=track.rail(s,1)+.42+PAD*j/(w-1),y=level(s,r);pos.push(p.x,y-(j?0:.12),p.z);c.set(hash(Math.floor(s/6),3)>.5?'#55544f':'#5f5e58');col.push(c.r,c.g,c.b);if(s+2<=P.to&&j<w-1){const b=a+j;idx.push(b,b+1,b+w,b+1,b+w+1,b+w)}}
  const g=geometry(pos,idx,{color:[col,3]}),m=new T.Mesh(g,props);m.receiveShadow=true;near.add(m)}
 const signs=[],plate=(k,f,r,u,w,h,face)=>{put(k,f,r,u,at);signs.push({k,face,at:at.clone(),w,h,tx:p.tx,tz:p.tz})}
 for(let k=0;k<n;k++){
  const R=rail(k),edge=track.half(list[k]+2.3)
  for(const f of [-3.1,1.1])for(const r of [2.5,5.4])lay(box(0,1.25,0,.06,2.5,.06),k,f,R+r,'#c9ccce')
  lay(box(0,2.54,0,3.3,.07,4.6),k,-1,R+3.95,'#d5d7d6');lay(box(0,1.1,0,.05,2.1,4.4),k,-1,R+5.45,'#3b4148')
  plate(k,-1,R+2.27,2.30,4.6,.62,1)
  lay(box(0,.48,0,.62,.92,1.5),k,-1.9,R+4.7,'#2a2f36');lay(box(0,.96,0,.66,.05,1.56),k,-1.9,R+4.7,'#8d1712');lay(box(0,.42,0,.55,.05,1.3),k,.1,R+4.8,'#9aa0a5')
  lay(new T.CylinderGeometry(.24,.24,1.15,12).translate(0,.58,0),k,2.4,R+2.7,'#a3150f');lay(box(0,1.24,0,.26,.18,.34),k,2.4,R+2.7,'#d8dadb')
  for(const o of [0,.3])lay(new T.CylinderGeometry(.12,.12,1.3,10).translate(0,.65,0),k,3+o,R+2.1,'#4c6b86')
  const f=2.3,reach=R+.65-edge;lay(box(0,1.75,0,.12,3.5,.12),k,f,R+.75,'#30353b');lay(box(reach/2,3.42,0,reach+.2,.10,.10),k,f,R+.75,'#30353b')
  lay(new T.TorusGeometry(.24,.05,6,16).rotateY(Math.PI/2).translate(.05,1.5,0),k,f,R+.90,'#15171a')
  put(k,f,edge+.15,3.36,at);tip.push(at.clone());plate(k,f,edge+.62,2.92,.98,.60,0)
  for(let i=0;i<2;i++)for(let j=0;j<4;j++){put(k,4.3+i*.76,R+1.35,.16+j*.302,at);stacks.push(at.clone())}
 }
 {const m=new T.Mesh(merge(pieces),props);m.castShadow=m.receiveShadow=true;near.add(m)}

 // Boards: the team's above its place, a signal at the arm of the gantry facing the car that arrives.
 const boards=(()=>{
  const pos=[],uv=[],idx=[];signs.forEach(({at,w,h,tx,tz,face},i)=>{const x=face?-tx:-tz,z=face?-tz:tx;for(const [e,u] of [[-1,-1],[1,-1],[1,1],[-1,1]])pos.push(at.x+x*e*w/2+(face?tz*.04:0),at.y+u*h/2,at.z+z*e*w/2-(face?tx*.04:0));uv.push(0,0,0,0,0,0,0,0);idx.push(i*4,i*4+1,i*4+2,i*4,i*4+2,i*4+3)})
  const m=new T.MeshStandardMaterial({map,emissiveMap:map,emissive:'#fff',emissiveIntensity:.22,roughness:.5,side:T.DoubleSide});m.onBeforeCompile=s=>{s.fragmentShader=s.fragmentShader.replace('#include <map_fragment>','#include <map_fragment>\nif(!gl_FrontFacing)diffuseColor.rgb=vec3(.16,.17,.18);').replace('#include <emissivemap_fragment>','#include <emissivemap_fragment>\nif(!gl_FrontFacing)totalEmissiveRadiance=vec3(0.);')}
  const o=new T.Mesh(geometry(pos,idx,{uv:[uv,2]}),hazy(m));near.add(o);return o})()
 const sign=(i,k)=>{const [x,y,w,h]=signs[i].face?teamAt(k):signalAt(k,n),A=boards.geometry.attributes.uv;[[0,1],[1,1],[1,0],[0,0]].forEach(([a,b],j)=>A.setXY(i*4+j,(x+1+a*(w-2))/WIDE,1-(y+1+b*(h-2))/tall(n)));A.needsUpdate=true}
 const signal=Array(n).fill(null);
 // The board that the own team holds out at the rail: place, last lap, the gap in front and the laps to go. Read it when you pass.
 const paper=lettering(()=>{},256,320),pen=paper.image.getContext('2d'),held=new T.Mesh(new T.PlaneGeometry(1.15,1.44),hazy(new T.MeshStandardMaterial({map:paper,emissiveMap:paper,emissive:'#fff',emissiveIntensity:.25,roughness:.6}))),stick=new T.Mesh(box(0,-1.2,0,.05,1.1,.05),props);held.add(stick);held.visible=false;near.add(held);let written=''
for(let i=0;i<signs.length;i++)sign(i,signs[i].k)

 // Everything that moves is instanced.
 const crewed=hazy((()=>{const m=new T.MeshStandardMaterial({vertexColors:true,roughness:.7});m.onBeforeCompile=s=>{s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nattribute float team;').replace('#include <color_vertex>','vColor=vec3(1.);\n#ifdef USE_INSTANCING_COLOR\nvColor=color*mix(vec3(1.),instanceColor,team);\n#endif')};return m})())
 const sphere=(()=>{const a=put(0,0,P.y,1,V()),b=put(n-1,0,P.y,1,V());return new T.Sphere(a.clone().add(b).multiplyScalar(.5),a.distanceTo(b)/2+16)})()
 const many=(g,m,max,cast=true)=>{const o=new T.InstancedMesh(g,m,max);o.count=0;o.visible=false;o.castShadow=cast;o.receiveShadow=true;o.boundingSphere=sphere;near.add(o);return o}
 const SIX=6,poses=Object.fromEntries(Object.entries(POSES).map(([k,j])=>{const o=many(person(j),crewed,n*SIX);o.setColorAt(0,new T.Color());return [k,o]}))
 const tyres=many(tyre(),props,stacks.length),guns=many(gun(),props,n*4),legs=many(new T.CylinderGeometry(.032,.045,1,8).translate(0,.5,0),hazy(new T.MeshStandardMaterial({color:'#a8adb1',metalness:.6,roughness:.4})),n*4,false),hoses=many(hose(),hazy(new T.MeshStandardMaterial({color:'#17191c',roughness:.55})),n*6)
 const M=new T.Matrix4(),Q=new T.Quaternion(),S=V(1,1,1),A=V(),B=V(),X=V(),Z=V(),tint=new T.Color(),moving=[...Object.values(poses),guns,legs,hoses]
 const add=(o,m,color)=>{if(o.count>=o.instanceMatrix.count)return;o.setMatrixAt(o.count,m);if(color)o.setColorAt(o.count,color);o.count++}
 stacks.forEach((s,i)=>add(tyres,M.compose(s,Q.setFromAxisAngle(UP,hash(i,2)*6),S)));tyres.visible=true

 // Who is at which box: roles 0-3 stand at the wheels (front left, front right, rear left, rear right), 4 fuels, 5 stays behind the rail.
 const bays=list.map((_,k)=>({k,car:null,work:false,tyres:false,fuel:false,time:0,lift:0,go:0,crew:Array.from({length:SIX},(_,i)=>{const f=-2.6+i*.95+.3*hash(k,i),r=rail(k)+1.05+.55*(i%2)+.2*hash(i,k);return {f,r,home:[f,r],goal:'home',path:[],face:0,moving:false}})}))
 // The box of a car, as the server says. An older one names only that of the followed car: then the others have the box in their colour,
 // and where two share a colour, the place where one stops tells which it is.
 const homes=new Map()
 function place(c,own){
  let k=homes.get(c.id)??-1;const said=Number.isFinite(c.box)?c.box:own&&c.stop!==undefined?own.s:null,at=said??(c.pit&&c.v<.5?c.s:null)
  if(at!==null){const n=list.findIndex((s,i)=>Math.abs(gap(at,s))<2.2&&(said!==null||P.color[i]===c.color));if(n>=0)k=n}
  if(k<0)k=list.findIndex((_,i)=>P.color[i]===c.color&&![...homes.values()].includes(i))
  if(k>=0&&homes.get(c.id)!==k){for(const [id,x] of homes)if(x===k)homes.delete(id);const old=homes.get(c.id);if(old!==undefined)teams[old]=null;homes.set(c.id,k)}
  return k
 }
 // The car in its box, in metres along and across the road.
 const local=(c,k,right,ahead,out)=>{const cos=Math.cos(c.yaw),sin=Math.sin(c.yaw);out[0]=gap(c.s,list[k])+ahead*cos-right*sin;out[1]=c.y+right*cos+ahead*sin;return out}
 const gap=(a,b)=>{const d=((a-b)%L+L)%L;return d>L/2?d-L:d},E=[0,0]
 function send(b,i,goal){
  const m=b.crew[i];if(m.goal===goal)return;m.goal=goal;m.path.length=0;const c=b.car,left=i===0||i===2,end=i===0?3.0:-3.1
  // The way leads round the car, not through its corners.
  if(goal==='home'){if(left&&m.r<P.y+1.4){const e=m.f>2.3?3.0:-3.1,r=Math.min(m.r,P.y-1.9);if(m.r<P.y-1)m.path.push([m.f,r],[e,r]);m.path.push([e,P.y+1.5])}m.path.push(m.home);return}
  if(goal==='aside'){m.path.push([end,m.r],[end,P.y-.1]);return}
  const wheel=i<4?local(c,b.k,left?-1.66:1.66,i<2?1.4:-1.4,[0,0]):local(c,b.k,1.42,-.55,[0,0])
  if(left)m.path.push(...(m.r>P.y?[[end,P.y+1.5]]:[]),[end,Math.min(P.y-1.7,wheel[1])]);m.path.push(wheel)
 }
 let dirty=true
 const facing=(m,f,r)=>{m.face=Math.atan2(r,f)}
 const api={bays,
  // id: whose team; lines: up to four short ones, or null for no board.
  board(id,lines){
   const k=homes.get(id),text=k===undefined||!lines?'':k+'|'+lines.join('|');if(text===written)return;written=text;held.visible=!!text;if(!text)return
   put(k,-8,rail(k)+.32,2.05,at);held.position.copy(at);held.rotation.set(0,Math.atan2(-p.tx,-p.tz),0)
   pen.fillStyle='#0c0e10';pen.fillRect(0,0,256,320);pen.textAlign='center';pen.textBaseline='middle'
   lines.forEach((line,i)=>{const h=320/lines.length,y=h*(i+.5);pen.fillStyle=i%2?'#ffe14a':'#fff';pen.font='800 '+Math.min(84,h*.86)+'px Saira,Arial';pen.fillText(line,128,y+3,240)});paper.needsUpdate=true
  },
  // Before the cars are posed: who works where, and how high the jacks stand (c.lift).
  step(dt,cars,own=null){
   for(const b of bays)b.car=null
   for(const c of cars){
    c.lift=0;if(c.id==='show'||!c.color)continue
    const k=place(c,own);if(k<0)continue
    const t=teams[k];if(!t||t.name!==c.name||t.color!==c.color){teams[k]={name:String(c.name??''),color:c.color};dirty=true}
    const b=bays[k],f=gap(c.s,list[k]);b.car=c
    // Only the followed car says what is done to it. Of the others we know that they stand in their box.
    const work=c.stop?c.stop.state==='work':!!c.pit&&c.v<.5&&Math.abs(f)<2.2&&Math.abs(c.y-P.y)<1.3
    if(work&&!b.work){b.time=0;const jobs=(c.stop?.jobs||[]).join();b.tyres=/tyres|repair|job/.test(jobs);b.fuel=/ L fuel/.test(jobs)}
    if(!work&&b.work)b.go=4
    b.work=work;b.called=!!c.pit||!!c.stop;b.left=c.stop&&work?c.stop.left:null
   }
   for(const b of bays){
    if(!b.car){b.work=b.called=false}
    b.time+=dt;b.go=Math.max(0,b.go-dt)
    const c=b.car,up=b.work&&(b.left===null||b.left>2)?LIFT:0;b.lift+=clamp(up-b.lift,-dt*(b.work?.06:.3),dt*.06);if(c)c.lift=b.lift
    const now=b.go?GO:b.called?STOP:b.k;if(now!==signal[b.k]){signal[b.k]=now;sign(b.k*2+1,now)}
    // A car that comes close on their side sends the left mechanics in line with their own car; one that slides toward the box sends everybody over the rail.
    let aside=false,flee=false
    if(b.work)for(const o of cars){if(o===c||!(o.go>1.5||o.v>1.5))continue;const d=gap(o.s,list[b.k]);if(d>5||d<-Math.max(9,(o.go||o.v)*2.4))continue;if(o.y>.15)aside=true;if(o.y>.9&&o.v>9)flee=true}
    for(let i=0;i<SIX;i++){
     const m=b.crew[i],out=i<4||i===4&&b.fuel;send(b,i,!b.work||flee||!out||b.left!==null&&b.left<2.4?'home':aside&&(i===0||i===2)?'aside':'work')
     let reach=RUN*dt;m.moving=m.path.length>0
     while(reach>0&&m.path.length){const [f,r]=m.path[0],x=f-m.f,y=r-m.r,d=Math.hypot(x,y);if(d<=reach){m.f=f;m.r=r;m.path.shift();reach-=d}else{m.f+=x/d*reach;m.r+=y/d*reach;facing(m,x,y);reach=0}}
     if(!m.path.length){if(m.goal==='work'&&c){local(c,b.k,0,i<2?1.4:i<4?-1.4:-.55,E);facing(m,E[0]-m.f,E[1]-m.r)}else facing(m,-.35-.3*hash(i,b.k),m.goal==='home'?-1:-.4)}
    }
   }
   if(dirty){dirty=false;draw(ctx,teams);map.needsUpdate=true;const H=hues.mesh.geometry.attributes.hue;hues.forEach((k,i)=>{tint.set(teams[k]?.color||GREY);H.setXYZ(i,tint.r*.8,tint.g*.8,tint.b*.8)});H.needsUpdate=true}
  },
  // After that: write the instances, if the camera is near enough to see them.
  show(camera,range){
   const d=camera.position.distanceTo(sphere.center)-sphere.radius;root.visible=d<range*.7;near.visible=d<range*.45+90;if(!near.visible)return
   for(const o of moving)o.count=0
   for(const b of bays){
    if(!teams[b.k])continue
    put(b.k,0,P.y,0,A);if(A.distanceToSquared(camera.position)>32400)continue
    const c=b.car,k=b.k;tint.set(teams[k].color)
    for(let i=0;i<SIX;i++){
     const m=b.crew[i],over=1-((m.r-rail(k))/.75)**2,working=!m.moving&&m.goal==='work',pose=m.moving?poses.run:working&&i<4?poses.kneel:working?poses.hold:poses.stand
     put(k,m.f,m.r,m.moving?.80*Math.max(0,over)+.05*Math.abs(Math.sin((m.f+m.r)*2.6)):0,A)
     Q.setFromAxisAngle(UP,Math.atan2(p.tx*Math.cos(m.face)-p.tz*Math.sin(m.face),p.tz*Math.cos(m.face)+p.tx*Math.sin(m.face)));add(pose,M.compose(A,Q,S),tint)
     if(!working)continue
     if(i<4&&b.tyres){add(guns,M);tube(k,B.set(0,.40,.24).applyMatrix4(M))}
     if(i===4)tube(k,B.set(0,1.0,.36).applyMatrix4(M))
    }
    if(!c||b.lift<.005)continue
    for(const [r,f] of [[-.55,1.75],[.55,1.75],[-.5,-1.95],[.5,-1.95]]){local(c,k,r,f,E);put(k,E[0],E[1],0,A);add(legs,M.compose(A,Q.identity(),X.set(1,.06+b.lift,1)))}
    local(c,k,.42,-2.32,E);put(k,E[0],E[1],.42+b.lift,B);tube(k,B)   // air for the jacks
   }
   for(const o of moving){o.visible=o.count>0;if(o.count){o.instanceMatrix.needsUpdate=true;if(o.instanceColor)o.instanceColor.needsUpdate=true}}
  },
  reset(){written='';held.visible=false;homes.clear();teams.fill(null);dirty=true;for(const b of bays){b.work=false;b.lift=b.go=0;for(const m of b.crew){m.goal='home';m.path.length=0;[m.f,m.r]=m.home}}}
 }
 function tube(k,to){const a=tip[k];X.set(to.x-a.x,0,to.z-a.z);const l=X.length()||1;X.divideScalar(l);Z.crossVectors(X,UP);M.makeBasis(X.multiplyScalar(l),A.set(0,a.y-to.y,0),Z).setPosition(a);add(hoses,M)}
 return api
}
