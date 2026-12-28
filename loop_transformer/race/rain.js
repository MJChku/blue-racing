// Rain: falling drops, spray from the tyres, the wet windscreen and its wipers.
// Nearly all of it is computed in vertex and pixel shaders. Each frame the page sends only where the cars have been.
import * as T from './assets/three.js'
import {air} from './world.js'

const clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),smooth=(a,b,x)=>{const t=clamp((x-a)/(b-a),0,1);return t*t*(3-2*t)}
const HASH=`
float h1(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
float n1(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+vec2(1,1)),f.x),f.y);}`
const FINISH='\n #include <tonemapping_fragment>\n #include <colorspace_fragment>\n}'
const quads=(count,seeds)=>{
 const g=new T.InstancedBufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute([-1,-1,0,1,-1,0,1,1,0,-1,1,0],3));g.setIndex([0,1,2,0,2,3])
 for(const [k,[a,n]] of Object.entries(seeds))g.setAttribute(k,new T.InstancedBufferAttribute(a,n));g.instanceCount=count;return g
}

/* ---------- falling drops ---------- */
// A box of drops travels with the camera. Each streak is the drop's path past the lens during one exposure.
const DROPS=2600
function falling(shared){
 const seed=Float32Array.from({length:DROPS*4},()=>Math.random())
 const u={...shared,move:{value:new T.Vector3()},from:{value:new T.Vector3()},near:{value:.7},pixel:{value:.001}}
 const m=new T.Mesh(quads(DROPS,{seed:[seed,4]}),new T.ShaderMaterial({transparent:true,depthWrite:false,side:T.DoubleSide,uniforms:u,
  vertexShader:`attribute vec4 seed;uniform vec3 move,from;uniform vec4 wet;uniform float near,pixel;varying vec2 v;varying float a;
const vec3 box=vec3(26.,13.,26.);
void main(){v=position.xy;float fall=7.+3.5*seed.w;vec3 drop=vec3(1.9,-fall,1.1);
 vec3 p=mod(seed.xyz*box+drop*wet.w-from,box)-box*.5;
 vec3 path=(drop-move)*.016;float l=length(path);path*=min(1.,1.5/l);
 vec4 c=viewMatrix*vec4(cameraPosition+p+path*position.y*.5,1.);vec3 way=mat3(viewMatrix)*path;float d=max(.2,-c.z);
 vec2 side=normalize(vec2(-way.y,way.x)+1e-5);float w=max(.0016+.0012*seed.w,d*pixel*.75);
 c.xy+=side*position.x*w;a=(.0022/w)*smoothstep(near,near*1.6,length(p))*smoothstep(13.,8.,length(p));gl_Position=projectionMatrix*c;}`,
  fragmentShader:`uniform vec3 haze;varying vec2 v;varying float a;void main(){gl_FragColor=vec4(haze*1.55,a*.62*max(0.,1.-v.x*v.x)*max(0.,1.-v.y*v.y));`+FINISH}))
 m.frustumCulled=false;m.renderOrder=7;m.visible=false;return m
}

/* ---------- tyre spray ---------- */
// Each puff stays where a wheel threw it. trail holds where every car was in the last seconds and how much water it lifted.
const CARS=8,MARKS=10,PUFFS=72,TICK=.2,LIFE=1.7
function spray(shared){
 const n=CARS*PUFFS,seed=new Float32Array(n*4),slot=new Float32Array(n*2)
 for(let j=0;j<PUFFS;j++)for(let c=0;c<CARS;c++){const i=j*CARS+c;slot[i*2]=c;slot[i*2+1]=(j*.618034)%1;for(let k=0;k<4;k++)seed[i*4+k]=Math.random()}
 const u={...shared,trail:{value:new Float32Array(CARS*MARKS*4)},since:{value:0},own:{value:-1},brakes:{value:new Float32Array(CARS)}}
 const m=new T.Mesh(quads(n,{seed:[seed,4],slot:[slot,2]}),new T.ShaderMaterial({transparent:true,depthWrite:false,uniforms:u,
  vertexShader:`attribute vec4 seed;attribute vec2 slot;uniform vec4 trail[${CARS*MARKS}];uniform float brakes[${CARS}];uniform float since,own;uniform vec4 wet;uniform float thick;varying vec2 v,s;varying float a,fade;varying vec3 glow;
void main(){v=position.xy;s=seed.xy;int c=int(slot.x+.5);
 float age=mod(wet.w+slot.y*${LIFE.toFixed(2)},${LIFE.toFixed(2)}),k=age<since?0.:1.+(age-since)/${TICK.toFixed(2)};int i=int(min(floor(k),${(MARKS-2).toFixed(1)}));
 float f=i==0?age/max(since,.001):min(k-float(i),1.);vec4 A=trail[c*${MARKS}+i],B=trail[c*${MARKS}+i+1],at=mix(A,B,f);
 vec3 go=A.xyz-B.xyz;float gone=length(go),span=i==0?max(since,.001):${TICK.toFixed(2)},speed=gone/span;go=gone>.01?go/gone:vec3(0.,0.,1.);
 vec3 side=normalize(vec3(-go.z,0.,go.x)+vec3(1e-5,0.,0.));float hand=seed.x<.5?-1.:1.,slow=(1.-exp(-2.3*age))/2.3;
 vec3 p=at.xyz-go*(.9+.9*seed.w)+side*hand*(.62+.35*seed.y);
 p+=(go*speed*(.22+.30*seed.z)+side*hand*(.4+2.2*seed.y)+vec3(0.,1.5+3.4*seed.z*seed.w*seed.w+.03*speed,0.))*slow+vec3(1.9,-.25*age,1.1)*age*.7;
 float size=.32+age*(1.5+1.1*seed.w)*(.55+.010*speed);p.y+=size*.42;
 vec4 q=viewMatrix*vec4(p,1.);float d=-q.z,mine=abs(slot.x-own)<.5?1.:0.;
 a=at.w*smoothstep(0.,.10,age)*pow(1.-age/${LIFE.toFixed(2)},1.35)*mix(.36,.12,mine)*smoothstep(mix(1.6,2.6,mine),mix(4.5,7.5,mine),d);
 // It comes in gusts: every second or two the curtain tears, and the lamps and the body ahead show.
 {float t=wet.w-age*.6,c_=slot.x*2.4;a*=mix(.22,1.,smoothstep(-.35,.55,sin(t*2.1+c_)*.6+sin(t*3.7+c_*1.9)*.4+(seed.y-.5)*.7));}
 fade=1.-exp(-d*thick);glow=vec3(1.,.05,.02)*brakes[c]*exp(-age*7.)*.8*smoothstep(.1,.6,dot(go,normalize(p-cameraPosition)));
 q.xy+=position.xy*size;gl_Position=a>.004?projectionMatrix*q:vec4(2.,2.,2.,1.);}`,
  fragmentShader:`uniform vec3 haze;varying vec2 v,s;varying float a,fade;varying vec3 glow;${HASH}
void main(){float r=length(v);if(r>1.)discard;vec2 q=v*1.5+s*37.;float m=n1(q)*.6+n1(q*2.7)*.4,body=smoothstep(1.,.15,r+.95*(m-.5))*smoothstep(1.,.8,r);
 vec3 hue=haze*(.72+.34*m+.16*v.y)+glow;gl_FragColor=vec4(mix(hue,haze,fade),a*body*(1.-.35*fade));`+FINISH}))
 m.frustumCulled=false;m.renderOrder=6;m.visible=false;return m
}

/* ---------- windscreen ---------- */
// Two arms on the cowl. x is to the driver's side and z forward, in metres on the car, then the angle in which the arm parks, pointing right.
const ARMS=[[.40,1.3785,.13],[.08,1.4955,.34]],REACH=[.07,.52],SWEEP=1.26
const ARM=`const vec3 A0=vec3(${ARMS[0]}),A1=vec3(${ARMS[1]});`
// Height of the glass as a polynomial of x and z, fitted to its vertices.
function fit(P){
 const terms=(x,z)=>[1,z,z*z,z*z*z,x*x,x*x*z,x*x*x*x],n=7,M=Array.from({length:n},()=>new Array(n+1).fill(0))
 for(let i=0;i<P.count;i++){const t=terms(P.getX(i),P.getZ(i)),y=P.getY(i);for(let r=0;r<n;r++){for(let c=0;c<n;c++)M[r][c]+=t[r]*t[c];M[r][n]+=t[r]*y}}
 for(let i=0;i<n;i++){let b=i;for(let r=i;r<n;r++)if(Math.abs(M[r][i])>Math.abs(M[b][i]))b=r;[M[i],M[b]]=[M[b],M[i]];for(let r=0;r<n;r++)if(r!==i){const f=M[r][i]/M[i][i];for(let c=i;c<=n;c++)M[r][c]-=f*M[i][c]}}
 return M.map((r,i)=>r[n]/r[i])
}
function screen(shared,source){
 const u={...shared,wipe:{value:new T.Vector4()},soak:{value:0},pace:{value:0}}
 const glass=new T.Mesh(source,new T.ShaderMaterial({transparent:true,depthWrite:false,side:T.DoubleSide,uniforms:u,polygonOffset:true,polygonOffsetFactor:-1,
  vertexShader:'varying vec3 at;void main(){at=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  // wipe: angle along the stroke 0..1, seconds per stroke pair, seconds parked, strokes so far.
  fragmentShader:`uniform vec4 wipe,wet;uniform float soak,pace;uniform vec3 haze;varying vec3 at;${HASH}${ARM}
float last,round_;
void swept(vec3 c){vec2 d=at.xz-c.xy;float r=length(d),a=(atan(-d.y,-d.x)-c.z)/${SWEEP.toFixed(2)};
 if(r<${REACH[0]}||r>${REACH[1]}||a<0.||a>1.)return;
 float up=acos(1.-2.*a)/6.28319,p=wipe.x,t;float n;
 if(p>1.-up){t=(p-1.+up)*wipe.y;n=2.;}else if(p>up){t=(p-up)*wipe.y;n=1.;}else{t=(p+up)*wipe.y+wipe.z;n=0.;}
 if(t<last){last=t;round_=wipe.w*2.+n;}}
vec4 beads(vec2 p,float k,float share,float seed){
 vec2 q=p*k,i=floor(q),f=q-i;float pick=h1(i+seed*7.3+round_*3.1);if(pick>share)return vec4(0.);
 vec2 c=vec2(.3+.4*h1(i+seed+round_),.3+.4*h1(i+seed+round_+9.)),d=f-c;float r=.12+.17*h1(i+seed+4.);d.y*=.86;float l=length(d)/r;
 return vec4(d/r,smoothstep(1.,.72,l),l);}
void main(){last=9.;round_=0.;float fine=length(fwidth(at.xz));if(wipe.y>0.){swept(A0);swept(A1);}
 float grown=1.-exp(-last*soak*.55);vec2 p=vec2(at.x,at.z);
 // Drops nobody wipes creep up the glass with the wind.
 if(last>8.)p.y+=wet.w*.012*pace*(.6+.8*h1(vec2(floor(p.x*70.),3.)));
 vec4 b=beads(p,44.,grown*.5,1.);b.z*=1.-smoothstep(.25,.6,fine*44.);if(b.z<.05){b=beads(p+.37,78.,grown*.6,2.);b.z*=1.-smoothstep(.25,.6,fine*78.);}if(b.z<.05){b=beads(p+.11,150.,grown*.70,3.);b.z*=.8-.8*smoothstep(.25,.6,fine*150.);}
 // A bead turns the scene upside down: sky in its lower half, road in the upper.
 float low=smoothstep(-.75,.8,b.y),rim=smoothstep(.55,1.,b.w);vec3 hue=mix(vec3(.05),haze*1.25,low)*(1.-.45*rim)+haze*.8*smoothstep(.30,.0,length(b.xy-vec2(.25,.42)));
 // The blade leaves a thin film that closes behind it.
 float trace=last<8.?exp(-last*7.)*.16*(.4+.6*n1(vec2(length(at.xz-A0.xy)*260.,2.))):.05*grown;trace+=.16*grown*smoothstep(.2,.6,fine*78.);   // drops too small to draw blur the view instead
 float alpha=max(b.z*.62,trace*soak);gl_FragColor=vec4(mix(haze,hue,step(.05,b.z)),alpha);`+FINISH}))
 glass.renderOrder=8
 // One strip for arm, blade and rubber of each wiper; the vertex shader lays it on the glass.
 const pos=[],idx=[],form=[]
 for(const w of [0,1])for(const [r0,r1,wide,up,side] of [[-.02,.34,.008,.010,.022],[REACH[0]-.02,REACH[1],.005,.010,0],[REACH[0]-.02,REACH[1],.002,.004,0]])for(let i=0;i<=16;i++){
  const a=pos.length/3,r=r0+(r1-r0)*i/16,off=side*(1-i/16),thin=wide*(side?1.25-.6*i/16:1)
  for(const [e,h] of [[-1,0],[-1,1],[1,1],[1,0]]){pos.push(r,h*up+(side?.010:.0015),off+e*thin);form.push(w)}
  if(i<16)for(let k=0;k<3;k++)idx.push(a+k,a+k+1,a+k+4,a+k+1,a+k+5,a+k+4)}
 const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(pos,3));g.setAttribute('arm',new T.Float32BufferAttribute(form,1));g.setIndex(idx)
 const k=fit(source.attributes.position).map(x=>x.toFixed(6))
 const arms=new T.Mesh(g,new T.ShaderMaterial({side:T.DoubleSide,uniforms:u,
  vertexShader:`attribute float arm;uniform vec4 wipe;varying float lit;${ARM}
float tall(vec2 p){float x=p.x*p.x,z=p.y;return ${k[0]}+z*(${k[1]}+z*(${k[2]}+z*(${k[3]})))+x*(${k[4]}+z*(${k[5]})+x*(${k[6]}));}
void main(){vec3 c=arm<.5?A0:A1;float t=c.z+${SWEEP.toFixed(2)}*(.5-.5*cos(6.28319*wipe.x));vec2 d=vec2(-cos(t),-sin(t)),s=vec2(-d.y,d.x),p=c.xy+d*position.x+s*position.z;
 lit=position.y*22.;gl_Position=projectionMatrix*modelViewMatrix*vec4(p.x,tall(p)+position.y,p.y,1.);}`,
  fragmentShader:`uniform vec3 haze;varying float lit;void main(){gl_FragColor=vec4(haze*(.012+.10*lit*lit),1.);`+FINISH}))
 glass.frustumCulled=arms.frustumCulled=false
 const group=new T.Group();group.add(arms,glass);group.userData={glass,u};return group
}

/* ---------- weather ---------- */
export function createRain(scene,track,model){
 const shared={wet:air.wet,haze:air.wetHaze,thick:{value:.002}},drops=falling(shared),mist=spray(shared);scene.add(drops,mist)
 let glass=null,worn=null,look=null,stage='Medium',stamp=-1,placed=false
 const now={rain:0,water:0,film:0,soak:0,wipe:0,rate:0},want={rain:0,water:0},was=new T.Vector3(),speed=new T.Vector3(),step=new T.Vector3(),slots=new Map(),free=[7,6,5,4,3,2,1,0],trail=mist.material.uniforms.trail.value,brakes=mist.material.uniforms.brakes.value
 let phase=0,rest=0,strokes=0,clock=0,first=true
 const source=()=>{const o=model.getObjectByName('BodyWindshield');if(!o)return null;o.updateWorldMatrix(true,true);const P=o.geometry.attributes.position,g=new T.BufferGeometry(),at=new T.Vector3(),flat=new Float32Array(P.count*3);for(let i=0;i<P.count;i++)at.fromBufferAttribute(P,i).applyMatrix4(o.matrixWorld).toArray(flat,i*3);g.setAttribute('position',new T.BufferAttribute(flat,3));g.setIndex(o.geometry.index);return g}
 // Fit the moving wipers to the followed car in place of the fixed ones.
 function fitted(car){
  if(worn===car&&look===car.look)return
  if(!glass){const g=source();if(!g)return;glass=screen(shared,g)}
  worn=car;look=car.look;car.take(car.models[0],['#wipers']);car.models[0].body.add(glass)
 }
 function wipers(dt,on){
  // Faster with more water on the glass, with pauses in a drizzle, and always back to the rest position.
  const T_=now.soak>.55?.95:1.35,wait=now.soak>.3?0:3.2-9*now.soak;now.rate=0
  if(rest>0||phase===0&&!on){rest=Math.max(0,rest-dt);if(on&&rest===0)phase=1e-4;else return T_}
  phase+=dt/T_;now.rate=1/T_;if(phase>=1){strokes++;phase=on&&!wait?phase-1:0;rest=on?wait:0}
  return T_
 }
 return {
  now,
  set(w){want.rain=clamp(+w?.rain||0,0,1);want.water=clamp(+w?.water||0,0,12);if(first){now.rain=want.rain;now.water=want.water;first=false}},
  quality(name){stage=name;mist.geometry.instanceCount=CARS*(name==='Low'?18:name==='Medium'?56:PUFFS)},
  // Called before the cars are drawn. inside: the camera sits in the followed car.
  frame(dt,list,cars,hero,camera,mode,menu,pixel,thick){
   clock+=dt;const ease=1-Math.exp(-dt/1.2);now.rain+=(want.rain-now.rain)*ease;now.water+=(want.water-now.water)*ease
   if(now.rain<.002&&!want.rain)now.rain=0;if(now.water<.002&&!want.water)now.water=0
   now.film=smooth(0,.16,now.water);air.wet.value.set(now.film,now.water,now.rain,clock%3600);shared.thick.value=thick
   const cab=!menu&&(mode==='Cockpit'||mode==='Passenger'),wet=now.film>0||now.rain>0
   // Camera speed, without the jumps of a cut.
   step.subVectors(camera.position,was);was.copy(camera.position);const leap=step.length();if(leap<Math.max(3,dt*110)&&dt>0)speed.lerp(step.divideScalar(dt),1-Math.exp(-dt*9));else if(leap>=3)speed.set(0,0,0)
   drops.visible=now.rain>.01;if(drops.visible){const u=drops.material.uniforms;drops.geometry.instanceCount=Math.round(({Low:420,Medium:1500}[stage]||DROPS)*Math.min(1,.15+now.rain));u.move.value.copy(speed);u.from.value.set(camera.position.x%26,camera.position.y%13,camera.position.z%26);u.near.value=cab?2.6:.8;u.pixel.value=pixel}
   mist.visible=now.film>.02&&!menu;air.wetCars.value=stage==='Low'?-1:0   // -1: no ripples and no cars in the reflections
   let ahead=0
   if(wet&&!menu)follow(dt,list,cars,hero,camera,mode);else if(placed){placed=false;stamp=-1;slots.clear();free.length=0;for(let i=7;i>=0;i--)free.push(i);trail.fill(0)}
   if(mist.visible){const h=list.find(c=>c.id===hero.id);if(h)for(const c of list){const gap=c.s-h.s;if(c!==h&&gap>3&&gap<55&&Math.abs(c.y-h.y)<4)ahead+=smooth(8,40,c.v)*Math.min(1,now.water)*(1-gap/55)}}
   now.soak=clamp(now.rain*(.55+.45*Math.min(1,(hero.go??hero.v)/30))+.8*ahead,0,1.5)
   const T_=wipers(dt,wet&&!menu&&now.soak>.015);now.wipe=phase
   const car=cars.get(hero.id);if(glass)glass.visible=false
   if(car&&wet&&!menu){fitted(car);if(glass){
    const m=car.models[0];glass.visible=car.near&&!car.look.off.includes('windscreen')&&!(car.blows.some(b=>b.depth>.12));glass.userData.glass.visible=cab||mode==='Bonnet'||mode==='Chase'&&stage!=='Low'
    const u=glass.userData.u;u.wipe.value.set(phase,now.rate||phase?T_:strokes?T_:0,rest>0?Math.max(0,3.2-9*now.soak-rest):0,strokes%512);u.soak.value=now.soak;u.pace.value=Math.min(1,(hero.go??hero.v)/45)}}
   else if(glass&&car===worn&&car){glass.visible=car.near;glass.userData.glass.visible=false}
  }
 }
 function follow(dt,list,cars,hero,camera,mode){
  const tick=Math.floor(clock/TICK),u=mist.material.uniforms,at=air.wetCar.value,hue=air.wetHue.value;u.since.value=clock-tick*TICK;u.own.value=-1;let n=0
  for(const [id,i] of slots){let kept=false;for(const c of list)if(c.id===id)kept=true;if(!kept){slots.delete(id);free.push(i);trail.fill(0,i*MARKS*4,(i+1)*MARKS*4)}}
  for(const c of list){
   const car=cars.get(c.id);if(!car)continue
   let i=slots.get(c.id),fresh=false;if(i===undefined){if(!free.length)continue;i=free.pop();slots.set(c.id,i);fresh=true}
   const o=i*MARKS*4,p=car.root.position,e=car.root.matrixWorld.elements,on=c.on_roof?0:smooth(7,46,c.go??c.v)*Math.min(1.25,Math.pow(now.water/.9,.6))*((c.offroad||0)>=3?.45:1),jump=Math.abs(trail[o]-p.x)+Math.abs(trail[o+2]-p.z)>14
   if(fresh||jump)for(let k=0;k<MARKS;k++){trail[o+k*4]=p.x;trail[o+k*4+1]=p.y;trail[o+k*4+2]=p.z;trail[o+k*4+3]=0}
   else if(stamp>=0&&tick>stamp){
    for(let k=Math.min(MARKS,tick-stamp);k--;)trail.copyWithin(o+4,o,o+(MARKS-1)*4)
    // Where the car was at the tick itself, between the last frame and this one.
    const f=clamp(1-u.since.value/Math.max(dt,1e-3),0,1);trail[o+4]+=(p.x-trail[o+4])*f;trail[o+5]+=(p.y-trail[o+5])*f;trail[o+6]+=(p.z-trail[o+6])*f
   }
   trail[o]=p.x;trail[o+1]=p.y;trail[o+2]=p.z;trail[o+3]=on;brakes[i]=c.brake>.04?1:.22
   if(c.id===hero.id&&mode!=='Trackside')u.own.value=i
   // What the wet road mirrors: the body and lamps of cars near the camera.
   const dx=p.x-camera.position.x,dz=p.z-camera.position.z
   if(stage!=='Low'&&n<8&&dx*dx+dz*dz<110*110&&car.root.visible){at[n].set(p.x,p.y,p.z,Math.atan2(e[8],e[10]));hue[n].set(car.livery.color.r,car.livery.color.g,car.livery.color.b,c.brake>.04?1.8:1.);n++}
  }
  stamp=tick;placed=true;if(stage!=='Low')air.wetCars.value=n
 }
}
