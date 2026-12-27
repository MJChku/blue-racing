// Smoke, dust, sparks, skid marks and wreckage. Everything here reacts to the simulated state:
// slip, load and temperature of each wheel, contacts with their point and closing speed, damage and lost joints.
import * as T from './assets/three.js'
import {wheelWork} from './sound.js'

const clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),rand=(a=1)=>(Math.random()-.5)*2*a
const WIND=[1.9,.15,1.1]

/* ---------- smoke and dust ---------- */
// Soft billows lit by the sun. Each slows to the speed of the wind, grows and thins out.
class Clouds{
 constructor(max){
  this.max=max;this.limit=max;this.next=0
  const f=n=>new Float32Array(max*n);this.life=f(1);this.span=f(1).fill(1);this.vel=f(3);this.grow=f(1);this.rise=f(1);this.start=f(1)
  const g=new T.BufferGeometry();for(const [k,n] of [['position',3],['tint',4],['form',3]]){const a=new T.BufferAttribute(f(n),n);a.setUsage(T.DynamicDrawUsage);g.setAttribute(k,a)}
  this.a=g.attributes;this.cabin=new T.Matrix4();this.uniforms={unit:{value:600},inside:{value:0},cabin:{value:this.cabin},sun:{value:new T.Vector3(0,1,0)},key:{value:new T.Color()},fill:{value:new T.Color()}}
  this.mesh=new T.Points(g,new T.ShaderMaterial({transparent:true,depthWrite:false,uniforms:this.uniforms,
   vertexShader:`attribute vec4 tint;attribute vec3 form;uniform float unit,inside;uniform mat4 cabin;uniform vec3 sun;varying vec4 c;varying vec2 seed;varying vec3 light;
void main(){c=tint;seed=form.yz;vec4 p=modelViewMatrix*vec4(position,1.);light=normalize(mat3(viewMatrix)*sun);
 gl_PointSize=min(form.x*unit/max(.3,-p.z),460.);c.a*=smoothstep(.4,2.2,-p.z);gl_Position=form.x>0.?projectionMatrix*p:vec4(2.,2.,2.,1.);
 // Judge the depth at the near side of the cloud, so that the road does not cut it off in a straight line.
 // Seen from a seat it does: smoke stays outside the bodywork.
 if(inside>.5){vec3 b=abs((cabin*vec4(position,1.)).xyz-vec3(0.,.62,.1));c.a*=smoothstep(0.,.35,max(b.x-.92,max(b.y-.52,b.z-1.7)));}
 else if(form.x>0.){vec4 q=projectionMatrix*vec4(p.xy,p.z+min(form.x*1.1,-p.z*.5),1.);gl_Position.z=q.z/q.w*gl_Position.w;}}`,
   fragmentShader:`uniform vec3 key,fill;varying vec4 c;varying vec2 seed;varying vec3 light;
float h(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
void main(){vec2 p=(gl_PointCoord-.5)*2.;p.y=-p.y;float a=seed.y;p=mat2(cos(a),-sin(a),sin(a),cos(a))*p;float r=length(p);if(r>1.)discard;
 vec2 q=p*1.7+seed.x*40.;float m=n(q)*.55+n(q*2.3+4.)*.3+n(q*5.1)*.15,body=smoothstep(1.,.25,r+.62*(m-.45));
 vec3 bump=vec3((gl_PointCoord-.5)*vec2(2.,-2.),sqrt(max(0.,1.-r*r))+.35*m);float lit=.5+.5*dot(normalize(bump),light);
 vec3 hue=c.r>1.2?c.rgb:c.rgb*(fill+key*(.18+.82*lit*lit)*(.72+.45*m));
 gl_FragColor=vec4(hue,c.a*body);
 #include <tonemapping_fragment>
 #include <colorspace_fragment>
}`}))
  this.mesh.frustumCulled=false;this.mesh.renderOrder=5
 }
 emit(x,y,z,vx,vy,vz,r,g,b,alpha,size,grow,span,rise=.5){
  const i=this.next;this.next=(i+1)%this.limit
  this.a.position.setXYZ(i,x,y,z);this.a.tint.setXYZW(i,r,g,b,0);this.a.form.setXYZ(i,size,Math.random(),Math.random()*6.28)
  const v=this.vel,k=i*3;v[k]=vx;v[k+1]=vy;v[k+2]=vz;this.life[i]=this.span[i]=span;this.grow[i]=grow;this.rise[i]=rise;this.start[i]=alpha;this.busy=true
 }
 step(dt){
  if(!this.busy)return
  const P=this.a.position.array,C=this.a.tint.array,F=this.a.form.array,v=this.vel,drag=Math.exp(-dt*1.9);let any=false
  for(let i=0;i<this.max;i++){
   if(this.life[i]<=0){F[i*3]=0;continue}
   any=true;this.life[i]-=dt;const k=i*3,age=1-this.life[i]/this.span[i]
   v[k]=WIND[0]+(v[k]-WIND[0])*drag;v[k+1]=this.rise[i]+(v[k+1]-this.rise[i])*drag;v[k+2]=WIND[2]+(v[k+2]-WIND[2])*drag
   P[k]+=v[k]*dt;P[k+1]+=v[k+1]*dt;P[k+2]+=v[k+2]*dt;F[k]+=this.grow[i]*dt*(1-.6*age);F[k+2]+=dt*.35*(i%2?1:-1)
   C[i*4+3]=this.start[i]*Math.min(1,age*9)*(1-age)*(1-age);if(this.life[i]<=0)F[k]=0
  }
  this.busy=any;this.a.position.needsUpdate=this.a.tint.needsUpdate=this.a.form.needsUpdate=true
 }
}

/* ---------- sparks ---------- */
// Glowing splinters of steel. Each is a thin ribbon along its flight, at least a pixel wide, that cools from white to red.
class Sparks{
 constructor(max=420){
  this.max=max;this.next=0;const f=n=>new Float32Array(max*n);this.life=f(1);this.span=f(1).fill(1);this.p=f(3);this.v=f(3);this.floor=f(1)
  const g=new T.BufferGeometry(),idx=[];for(const [k,n] of [['position',3],['flight',3],['form',2]]){const a=new T.BufferAttribute(new Float32Array(max*4*n),n);a.setUsage(T.DynamicDrawUsage);g.setAttribute(k,a)}
  for(let i=0;i<max;i++)idx.push(i*4,i*4+1,i*4+2,i*4+1,i*4+3,i*4+2);g.setIndex(idx);this.a=g.attributes;this.unit={value:600}
  this.mesh=new T.Mesh(g,new T.ShaderMaterial({transparent:true,depthWrite:false,side:T.DoubleSide,blending:T.CustomBlending,blendSrc:T.OneFactor,blendDst:T.OneMinusSrcAlphaFactor,uniforms:{unit:this.unit},
   vertexShader:`attribute vec3 flight;attribute vec2 form;uniform float unit;varying vec2 v;varying float heat;
void main(){float end=mod(form.x,2.),side=form.x<2.?-1.:1.;vec4 p=modelViewMatrix*vec4(position-flight*end*.022,1.);vec3 d=mat3(modelViewMatrix)*flight;vec2 n=normalize(vec2(-d.y,d.x)+1e-5);
 p.xy+=n*side*max(.007,.9*-p.z/unit);v=vec2(side,end);heat=form.y;gl_Position=heat>0.?projectionMatrix*p:vec4(2.,2.,2.,1.);}`,
   fragmentShader:`varying vec2 v;varying float heat;void main(){float a=(1.-v.y*.9)*(1.-.5*v.x*v.x)*min(1.,heat*3.);vec3 c=mix(vec3(1.7,.25,.03),vec3(5.,2.2,.55),heat*heat);
 gl_FragColor=vec4(c,1.);
 #include <tonemapping_fragment>
 #include <colorspace_fragment>
 gl_FragColor=vec4(gl_FragColor.rgb*a,a*.75);}`}));this.mesh.frustumCulled=false;this.mesh.visible=false;this.mesh.renderOrder=6
 }
 emit(x,y,z,vx,vy,vz,span,floor){
  const i=this.next,k=i*3;this.next=(i+1)%this.max;this.p[k]=x;this.p[k+1]=y;this.p[k+2]=z;this.v[k]=vx;this.v[k+1]=vy;this.v[k+2]=vz;this.life[i]=this.span[i]=span;this.floor[i]=floor;this.mesh.visible=true
 }
 step(dt){
  if(!this.mesh.visible)return
  const {p,v}=this,P=this.a.position.array,D=this.a.flight.array,F=this.a.form.array;let any=false
  for(let i=0;i<this.max;i++){
   const k=i*3,q=i*8;if(this.life[i]<=0){if(F[q+1])F[q+1]=F[q+3]=F[q+5]=F[q+7]=0;continue}
   any=true;this.life[i]-=dt;v[k+1]-=9.81*dt;for(let j=0;j<3;j++)p[k+j]+=v[k+j]*dt
   if(p[k+1]<this.floor[i]){p[k+1]=this.floor[i];v[k+1]*=-.42;v[k]*=.75;v[k+2]*=.75}
   const heat=Math.max(0,this.life[i]/this.span[i])
   for(let c=0;c<4;c++){const o=i*12+c*3;P[o]=p[k];P[o+1]=p[k+1];P[o+2]=p[k+2];D[o]=v[k];D[o+1]=v[k+1];D[o+2]=v[k+2];F[q+c*2]=c;F[q+c*2+1]=heat}
  }
  this.mesh.visible=any;this.a.position.needsUpdate=this.a.flight.needsUpdate=this.a.form.needsUpdate=true
 }
}

/* ---------- marks on the road ---------- */
// One ring buffer of short quads. Width follows load, darkness follows slip; the oldest marks go first.
class Marks{
 constructor(max=6000){
  this.max=max;this.next=0;this.last=new Map()
  const g=new T.BufferGeometry();this.pos=new T.BufferAttribute(new Float32Array(max*12),3);this.ink=new T.BufferAttribute(new Float32Array(max*8),2)
  for(const a of [this.pos,this.ink])a.setUsage(T.DynamicDrawUsage);g.setAttribute('position',this.pos);g.setAttribute('ink',this.ink)
  const idx=new Uint32Array(max*6);for(let i=0;i<max;i++)idx.set([i*4,i*4+1,i*4+2,i*4+1,i*4+3,i*4+2],i*6);g.setIndex(new T.BufferAttribute(idx,1));g.setDrawRange(0,0)
  this.mesh=new T.Mesh(g,new T.ShaderMaterial({transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-3,polygonOffsetUnits:-3,side:T.DoubleSide,
   vertexShader:'attribute vec2 ink;varying vec2 v;varying vec3 w;void main(){v=ink;w=position;gl_Position=projectionMatrix*viewMatrix*vec4(position,1.);}',
   fragmentShader:`varying vec2 v;varying vec3 w;float h(vec2 p){return fract(sin(dot(p,vec2(12.98,78.23)))*43758.5);}
void main(){float e=abs(v.y),rib=.80+.20*smoothstep(.1,.35,abs(fract((v.y+1.)*2.)-.5)),grain=.72+.28*h(floor(w.xz*55.));
 vec3 hue=v.x<0.?vec3(.045,.032,.016):vec3(.008,.008,.009);gl_FragColor=vec4(hue,abs(v.x)*smoothstep(1.,.86,e)*rib*grain);
 #include <colorspace_fragment>
}`}));this.mesh.frustumCulled=false;this.from=max;this.to=0;this.full=false
 }
 // key: car and wheel; x,y,z: contact point; ink below zero is earth. The mark runs where the wheel goes, not where it points.
 add(key,x,y,z,ink,width){
  let l=this.last.get(key);if(!l)this.last.set(key,l={on:false,x:0,y:0,z:0,ax:0,az:0,ay:0,bx:0,bz:0,by:0,nx:0,nz:0,ink:0})
  if(Math.abs(ink)<.03){l.on=false;return}
  if(!l.on){l.on=true;l.x=x;l.y=y;l.z=z;l.first=true;l.ink=0;return}
  const dx=x-l.x,dz=z-l.z,d=Math.hypot(dx,dz);if(d<.16)return
  if(d>7){l.on=false;return}
  const nx=-dz/d*width/2,nz=dx/d*width/2
  if(l.first||(nx*l.nx+nz*l.nz)<0){l.first=false;   // a wheel that turns back begins a new strip
   l.ax=l.x+nx;l.az=l.z+nz;l.bx=l.x-nx;l.bz=l.z-nz;l.ay=l.by=l.y}
  const i=this.next,P=this.pos.array,I=this.ink.array,o=i*12;this.next=(i+1)%this.max;if(!this.next)this.full=true
  P[o]=l.ax;P[o+1]=l.ay;P[o+2]=l.az;P[o+3]=l.bx;P[o+4]=l.by;P[o+5]=l.bz;P[o+6]=x+nx;P[o+7]=y;P[o+8]=z+nz;P[o+9]=x-nx;P[o+10]=y;P[o+11]=z-nz
  const q=i*8;I[q]=l.ink;I[q+1]=1;I[q+2]=l.ink;I[q+3]=-1;I[q+4]=ink;I[q+5]=1;I[q+6]=ink;I[q+7]=-1
  l.x=x;l.y=y;l.z=z;l.ax=P[o+6];l.ay=y;l.az=P[o+8];l.bx=P[o+9];l.by=y;l.bz=P[o+11];l.nx=nx;l.nz=nz;l.ink=ink
  this.from=Math.min(this.from,i);this.to=Math.max(this.to,i+1)
 }
 step(){
  if(this.to<=this.from)return
  for(const [a,n] of [[this.pos,12],[this.ink,8]]){a.addUpdateRange(this.from*n,(this.to-this.from)*n);a.needsUpdate=true}
  this.mesh.geometry.setDrawRange(0,(this.full?this.max:this.next)*6);this.from=this.max;this.to=0
 }
}

/* ---------- broken pieces ---------- */
// Splinters of carbon, paint, glass and earth. They tumble, bounce, slide to rest and stay.
class Shards{
 constructor(max=260){
  this.max=max;this.next=0;const f=n=>new Float32Array(max*n);this.p=f(3);this.v=f(3);this.w=f(3);this.r=f(3);this.s=f(3);this.floor=f(1);this.slope=f(2);this.moving=new Uint8Array(max);this.count=0
  const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute([-.5,0,-.4,.55,.03,-.25,.15,-.03,.5,-.35,.05,.2, -.5,-.06,-.4,.55,-.03,-.25,.15,-.09,.5,-.35,-.01,.2],3));g.setIndex([0,2,1,0,3,2,4,5,6,4,6,7,0,1,5,0,5,4,1,2,6,1,6,5,2,3,7,2,7,6,3,0,4,3,4,7]);g.computeVertexNormals()
  this.mesh=new T.InstancedMesh(g,new T.MeshStandardMaterial({roughness:.45,metalness:.2,side:T.DoubleSide}),max);this.mesh.setColorAt(0,new T.Color());this.mesh.count=0;this.mesh.frustumCulled=false;this.mesh.castShadow=true
  this.m=new T.Matrix4();this.q=new T.Quaternion();this.e=new T.Euler();this.a=new T.Vector3();this.b=new T.Vector3();this.c=new T.Color()
 }
 emit(x,y,z,vx,vy,vz,size,color,at){
  const i=this.next;this.next=(i+1)%this.max;this.count=Math.max(this.count,i+1);this.mesh.count=this.count
  this.p.set([x,y,z],i*3);this.v.set([vx,vy,vz],i*3);this.w.set([rand(18),rand(18),rand(18)],i*3);this.r.set([rand(3),rand(3),rand(3)],i*3);this.s.set([size*(.5+Math.random()),size*(.4+Math.random()*.8),size*(.5+Math.random())],i*3)
  const sx=at.slope*at.tx-(at.cross||0)*at.tz,sz=at.slope*at.tz+(at.cross||0)*at.tx;this.floor[i]=at.y+.025-sx*at.x-sz*at.z;this.slope[i*2]=sx;this.slope[i*2+1]=sz;this.moving[i]=1;this.mesh.setColorAt(i,this.c.set(color));this.mesh.instanceColor.needsUpdate=true;this.busy=true
 }
 step(dt){
  if(!this.busy)return
  const {p,v,w,r}=this;let any=false
  for(let i=0;i<this.count;i++){
   if(!this.moving[i])continue
   any=true;const k=i*3;v[k+1]-=9.81*dt
   for(let j=0;j<3;j++){p[k+j]+=v[k+j]*dt;r[k+j]+=w[k+j]*dt}
   const y=this.floor[i]+this.slope[i*2]*p[k]+this.slope[i*2+1]*p[k+2]
   if(p[k+1]<y){p[k+1]=y;const speed=Math.hypot(v[k],v[k+2]);if(v[k+1]<-.6)v[k+1]*=-.34;else{v[k+1]=0;r[k]*=.6;r[k+2]*=.6}
    // Sliding friction takes the rest.
    const f=Math.max(0,1-6*dt/Math.max(.2,speed));v[k]*=f;v[k+2]*=f;for(let j=0;j<3;j++)w[k+j]*=.6
    if(speed<.15&&v[k+1]===0){this.moving[i]=0;r[k]=r[k+2]=0}}
   this.mesh.setMatrixAt(i,this.m.compose(this.a.set(p[k],p[k+1],p[k+2]),this.q.setFromEuler(this.e.set(r[k],r[k+1],r[k+2])),this.b.set(this.s[k],this.s[k+1],this.s[k+2])))
  }
  this.busy=any;this.mesh.instanceMatrix.needsUpdate=true
 }
}

/* ---------- reading the state ---------- */
export const corner=(c,k)=>c.damage?Math.max(c.damage[k],c.damage[k+4]||0):(c.body?.[k]||0)

export function createEffects(scene,track,circuit){
 const clouds=new Clouds(760),sparks=new Sparks(),marks=new Marks(),shards=new Shards()
 scene.add(marks.mesh,clouds.mesh,sparks.mesh,shards.mesh)
 let film=0;const w={},q={},P=new T.Vector3(),memory=new Map()
 const often=(rate,dt)=>{const x=rate*dt;return Math.floor(x)+(Math.random()<x%1?1:0)}

 // wheels: world matrices of the four wheel hubs. A car in view leaves marks, smoke, dust and sparks.
 function car(c,at,model,dt,hero){
  let m=memory.get(c.id);if(!m)memory.set(c.id,m={seen:new Map(),gas:0,rpm:0,impact:c.impact||0,lost:new Set(c.lost||[]),fresh:true})
  // f: along the nose. g: how the car moves.
  const fx=at.tx*Math.cos(c.yaw)-at.tz*Math.sin(c.yaw),fz=at.tz*Math.cos(c.yaw)+at.tx*Math.sin(c.yaw),gx=c.vx,gz=c.vz,go=c.go
  const near=Math.hypot(at.x-hero.x,at.z-hero.z)<160
  if(near&&!c.on_roof)for(let i=0;i<4;i++){
   const hub=model.hub(i,P);if(!hub)continue
   const dx=hub.x-at.x,dz=hub.z-at.z,ux=gx-c.turn*dz,uz=gz+c.turn*dx,v=Math.hypot(ux,uz),ahead=ux*fx+uz*fz;wheelWork(c,i,w,v,ahead)   // u: how this wheel moves
   const y=track.at(c.s+dx*at.tx+dz*at.tz,c.y+dz*at.tx-dx*at.tz,q).y,gone=w.load<60
   const side=i%2?-1:1,press=clamp(.72+.28*w.load/4000,.6,1.15),width=Math.hypot((i<2?.245:.315)*Math.sqrt(1-w.across*w.across),.15*w.across)*press   // a tyre that slides sideways draws the length of its contact patch
   const ink=gone?0:w.earth?-clamp(Math.max((v-3)/25,w.slip/12),0,.62)*clamp(.4+w.slip/5,0,1):w.soil>.04?-.42*Math.min(1,w.soil*1.4)*(1-.6*film):clamp((w.slip-1.0)/6.5,0,1)*clamp(w.load/4200,.25,1.3)*.78*(1-.85*film)
   // A bump stop under full load: the skid blocks beneath that axle strike the road.
   const stops=m.stops||=[0,0,0,0];if(w.stop>stops[i]+300&&w.stop>2800&&go>20&&!w.earth&&!m.fresh)for(let k=Math.round(clamp((w.stop-2400)/110,3,30)*(1-.7*film));k--;)sparks.emit(hub.x-fz*side*.45+rand(.12),y+.05,hub.z+fx*side*.45+rand(.12),ux*(.45+Math.random()*.4)+rand(1.2),.4+Math.random()*1.8,uz*(.45+Math.random()*.4)+rand(1.2),.2+Math.random()*.45,y+.02)
   stops[i]=w.stop
   marks.add(c.id+i,hub.x,y+(w.earth?-.015:.042),hub.z,ink,width)
   if(gone||v<1.5&&w.slip<2)continue
   const tx=ux-fx*(ahead+w.along),tz=uz-fz*(ahead+w.along)   // the tread against the road: what it throws goes this way
   if(w.earth){
    const dig=clamp(w.load/3800,.2,1.6),tear=clamp(w.slip/12,0,1)
    for(let k=often(clamp(v/3+w.slip*1.6,0,26)*dig*(1-film),dt);k--;)   // no dust from wet earth
    {const t=.8+Math.random()*.4;clouds.emit(hub.x+rand(.2),y+.12,hub.z+rand(.2),ux*.32+tx*.12+rand(1),.8+Math.random()*(1.2+1.4*tear),uz*.32+tz*.12+rand(1),.36*t,.29*t,.19*t,.30+.10*tear,.45,2.6+1.2*tear,1.7+.8*tear,.35)}
    // Rolling flicks up blades of grass; a wheel that slides tears out turf and earth.
    if(v>3)for(let k=often(clamp(w.slip*1.5+v*.12,0,22)*dig,dt);k--;)shards.emit(hub.x+rand(.12),y+.1,hub.z+rand(.12),ux*.40+tx*.16+rand(1.6),1.2+Math.random()*(2.4+2.6*tear),uz*.40+tz*.16+rand(1.6),.03+Math.random()*(.04+.06*tear),Math.random()<.5?'#3c5a22':'#4a3826',at)
   }else{
    // Earth that sticks to the tread flies off and rubs away on the road.
    if(w.soil>.04&&v>5){
     for(let k=often(w.soil*clamp(v*.5,0,16)*(1-film),dt);k--;){const t=.8+Math.random()*.4;clouds.emit(hub.x-fx*.3+rand(.12),y+.1,hub.z-fz*.3+rand(.12),ux*.5+rand(.8),.5+Math.random(),uz*.5+rand(.8),.38*t,.31*t,.21*t,.26,.35,2.2,1.2,.35)}
     for(let k=often(w.soil*6,dt);k--;)shards.emit(hub.x,y+.1,hub.z,ux*.55+rand(1),.8+Math.random()*2,uz*.55+rand(1),.02+Math.random()*.03,'#4a3826',at)
    }
    // Rubber smokes when friction heat outruns cooling: sliding power, helped by a hot tread. Braking near the limit does not smoke.
    const heat=clamp((w.power-clamp(9500-60*(w.temp-80),2500,9500))/24000,0,1.8)*w.loose*(1-.88*film)   // water carries the heat away
    for(let k=often(heat*30,dt);k--;){
     const blue=clamp((w.temp-130)/120,0,1),t=.86+Math.random()*.14
     clouds.emit(hub.x+rand(.14),y+.10,hub.z+rand(.14),ux*.26+tx*.10-fz*side*.7+rand(.7),.5+Math.random()*.7,uz*.26+tz*.10+fx*side*.7+rand(.7),t*(1-.14*blue),t*(1-.05*blue),t,.24+.40*Math.min(1,heat),.45,2.8+2.8*Math.min(1,heat),1.9+1.9*Math.random(),.45)
    }
   }
  }
  // Coolant steam from the nose, oil smoke from the engine behind the cabin.
  const nose=c.coolant_leak_area===undefined?Math.max(corner(c,0),corner(c,1)):c.coolant_leak_area>0?clamp(.6+c.coolant_leak_area*5000,.6,1):0,hurt=c.engine_health!==undefined?1-c.engine_health:(c.engine||0),boil=clamp(((c.coolant||0)-112)/20,0,1)
  if(near){
   for(let k=often(clamp((nose-.35)*48,0,28)+boil*14,dt);k--;)clouds.emit(at.x+fx*1.7+rand(.6),at.y+.6+rand(.15),at.z+fz*1.7+rand(.6),gx*.55+rand(.5),1.6+Math.random(),gz*.55+rand(.5),.93,.95,.97,.20+.12*Math.random(),.35,2.2+Math.random(),1.7+Math.random(),1.5)
   for(let k=often(clamp((hurt-.3)*30,0,18),dt);k--;){const g=.30-.22*clamp(hurt,0,1)+Math.random()*.05;clouds.emit(at.x-fx*1.3+rand(.4),at.y+.95,at.z-fz*1.3+rand(.4),gx*.6+rand(.4),1.5+Math.random()*1.2,gz*.6+rand(.4),g,g,g*1.04,.40,.45,2.4,2.4,1.8)}
   // Unburnt fuel lights in the pipes when the throttle shuts at high revs.
   const gas=c.gas??m.gas;if(m.gas>.7&&gas<.25&&(c.rpm||0)>(c.limiter||9000)*.68)m.pop=.28
   m.gas=gas;if(m.pop>0){m.pop-=dt;for(let k=often(26,dt);k--;)for(const o of [-.19,.19])clouds.emit(at.x-fx*2.28-fz*o,at.y+.40,at.z-fz*2.28+fx*o,gx-fx*7,.1,gz-fz*7,9,3.4+Math.random()*2,1.1,.55,.16,1.6,.07+Math.random()*.05,0)}
  }
  const blow=contacts(c,at,model,m,fx,fz);if(near&&Math.abs(c.y)>track.rail(c.s,c.y)-2.6)lean(c);if(near&&c.rail_set>.01)circuit.bendRail(c.s,c.y>0?1:-1,Math.min(c.rail_set,3),1.35)
  for(const j of c.lost||[])if(!m.lost.has(j)){m.lost.add(j);if(!m.fresh)model.shed?.(j)}
  m.fresh=false;return blow
 }
 // The rail is never inside the car: the flank and the corners push it out, also where the engine has not reported its bend yet.
 function lean(c){
  const side=c.y>0?1:-1,sin=Math.sin(c.yaw),cos=Math.cos(c.yaw)
  for(let f=-2.2;f<2.4;f+=.88)for(let r=-.96;r<1;r+=1.92){const s=c.s+f*cos-r*sin,out=(c.y+f*sin+r*cos)*side-track.rail(s,side);if(out>.03&&out<4)circuit.bendRail(s,side,out,1.35)}
 }
 // New contacts since the last frame. Force and place come from the engine; older servers only report the hardest hit.
 function contacts(c,at,model,m,fx,fz){
  const list=c.hits||[];let blow=0
  for(const h of list){
   const before=m.seen.get(h.id);if(before!==undefined&&h.impulse<=before*1.05)continue
   m.seen.set(h.id,h.impulse);if(m.fresh)continue
   strike(c,at,model,h.point,h.closing,Math.max(0,h.impulse-(before||0)),h.other,before===undefined,fx,fz,h);if(before===undefined)blow=Math.max(blow,h.closing)
  }
  if(m.seen.size>60)for(const id of m.seen.keys()){m.seen.delete(id);if(m.seen.size<=30)break}
  if(!c.hits&&(c.impact||0)>m.impact+.3&&!m.fresh){
   const side=Math.sign(c.y)||1,rail=Math.abs(c.y)>track.rail(c.s,side)-3
   strike(c,at,model,[at.x-at.tz*side*(rail?1:0)+fx*1.7,at.y+.5,at.z+at.tx*side*(rail?1:0)+fz*1.7],c.impact,c.impact*1500,rail?-1:0,true,fx,fz);blow=c.impact
  }
  m.impact=c.impact||0;return blow
 }
 function strike(c,at,model,point,closing,impulse,other,first,fx,fz,hit=null){
  const [x,y,z]=point,v=c.go,force=clamp(impulse/9000,0,2.4),floor=at.y+.03,gx=c.vx,gz=c.vz
  // Steel on steel throws sparks along the slide; a hard blow adds splinters and dust.
  const metal=other===-1||other===-2
  // Bare earth gives no sparks.
  const edge=track.half(c.s),soil=other===-2&&Math.abs(c.y)>edge+.9
  for(let k=soil?0:Math.round(clamp((metal?8:3)+force*34+v*.2,0,70)*(v>2||closing>2?1:0));k--;)sparks.emit(x+rand(.15),y+rand(.12),z+rand(.15),gx*(.35+Math.random()*.6)+rand(1.2+closing*.12),Math.random()*(1.6+closing*.12),gz*(.35+Math.random()*.6)+rand(1.2+closing*.12),.25+Math.random()*.7,floor)
  if(first&&closing>2.2&&!soil){
   const n=Math.round(clamp((closing-2)*3.4,0,46)),paint='#'+model.livery.color.getHexString()
   for(let k=n;k--;)shards.emit(x+rand(.3),y+rand(.25),z+rand(.3),gx*(.3+Math.random()*.5)+rand(1.5+closing*.3),.8+Math.random()*(1+closing*.28),gz*(.3+Math.random()*.5)+rand(1.5+closing*.3),.035+Math.random()**3*.22,k%5===0?'#c9d6d8':k%3===0?paint:'#101214',at)
   // Glass: small bright crumbs. Then dust: paint, rust and, beside the road, the earth that the posts tear up.
   for(let k=Math.round(clamp((closing-9)*2.2,0,34));k--;)shards.emit(x+rand(.4),y+.2+rand(.3),z+rand(.4),gx*(.2+Math.random()*.7)+rand(3+closing*.2),1+Math.random()*(1+closing*.2),gz*(.2+Math.random()*.7)+rand(3+closing*.2),.012+Math.random()*.03,k%2?'#e4f3f4':'#9fb9bd',at)
   const verge=Math.abs(c.y)>edge+.6&&other!==-2?1-film:0
   for(let k=Math.round(clamp(closing*2.1,0,44));k--;){const t=.85+Math.random()*.3,d=k%3?verge:0;clouds.emit(x+rand(.7),y+rand(.4)-.15,z+rand(.7),gx*Math.random()*.55+rand(1.5+closing*.09),.5+Math.random()*(1+closing*.07),gz*Math.random()*.55+rand(1.5+closing*.09),(.56-.18*d)*t,(.53-.23*d)*t,(.48-.28*d)*t,.30+.14*Math.random(),.5,2.4+closing*.07,1.5+closing*.05+Math.random(),.35)}
  }
  if(soil&&closing>1)for(let k=Math.round(clamp(closing*2.5,0,26));k--;){shards.emit(x+rand(.5),y+.05,z+rand(.5),gx*.5+rand(2),1+Math.random()*(1+closing*.2),gz*.5+rand(2),.04+Math.random()*.07,k%2?'#4a3826':'#3c5a22',at);if(k%2)clouds.emit(x+rand(.6),y+.1,z+rand(.6),gx*.4+rand(1.5),.7+Math.random(),gz*.4+rand(1.5),.36,.29,.19,.36,.5,2.6,1.6,.3)}
  model.strike?.(point,closing,impulse,other,at,hit)
  if(other===-1&&closing>1.2&&first){const r=track.nearest(x,z,30);if(r.i>=0)circuit.bendRail(r.along,r.side,clamp(closing*closing/230,.03,.35),1.5+closing*.05)}
 }
 return {
  car,shards,lean,
  // The car whose cabin holds the camera, or null.
  seat(g){clouds.uniforms.inside.value=g?1:0;if(g)clouds.cabin.copy(g.matrixWorld).invert()},
  frame(dt,sun,key,fill){clouds.uniforms.sun.value.copy(sun);clouds.uniforms.key.value.copy(key);clouds.uniforms.fill.value.copy(fill);clouds.step(dt);sparks.step(dt);marks.step();shards.step(dt)},
  forget(id){memory.delete(id)},unit(v){clouds.uniforms.unit.value=sparks.unit.value=v},mend(s=0,reach=130){circuit.mendRail(s,reach)},set film(x){film=x},limit(share){clouds.limit=Math.round(clouds.max*share);clouds.next%=clouds.limit}
 }
}
