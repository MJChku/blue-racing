// One sun, one sky, and what the forest leaves of both.
//
// Interface: LIGHT holds the uniforms every material of the track gets through world.js. createSun(scene) gives two shadow maps, a sharp one around the
// followed car and a wide one along the road; past them the cover map answers. createCover(renderer,track,crowns) computes that map once per position of
// the sun: seen from above, how much sky and how much sun reaches the ground under trees and hills. Chunks of the shader library are changed here once,
// and only act in a scene with haze and exactly two directional lights, which is the track. The garage and the tunnel keep their lamps.
import * as T from './assets/three.js'

const blank=new T.DataTexture(new Uint8Array([255,255,255,0]),1,1);blank.needsUpdate=true
export const LIGHT={coverMap:{value:blank},coverBox:{value:new T.Vector4(0,0,0,0)},
 // under: light between the trees where no sky is seen; bounce: sunlight thrown back by the ground; reach: metres across both shadow maps and along them, and 1 for edges that soften with distance.
 under:{value:new T.Vector3()},bounce:{value:new T.Vector3()},reach:{value:new T.Vector4(52,280,400,1)},tickOf:{value:0}}

/* ---------- shader library ---------- */
export const COVER=`
uniform sampler2D coverMap;uniform vec4 coverBox,reach;uniform vec3 under,bounce;uniform float tickOf;
// Share of the sky seen, share of the sun, the same over a wide area, height of the crowns above the ground in units of 40 m.
vec4 coverAt(vec3 p){return coverBox.z>0.?texture2D(coverMap,(p.xz-coverBox.xy)*coverBox.zw):vec4(1.,1.,1.,0.);}
float grainAt(vec2 p){return fract(52.9829189*fract(dot(p+5.588238*mod(tickOf,64.),vec2(.06711056,.00583715))));}`
const CAST=`
#if defined(USE_SHADOWMAP)&&defined(USE_FOG)&&NUM_DIR_LIGHT_SHADOWS==2
float sunTap(sampler2D m,vec2 uv,float z){return step(z,unpackRGBAToDepth(texture2D(m,uv)));}
// Soft edges as wide as the disc of the sun makes them: sharp under a car, a hand wide under a crown twelve metres up.
float sunCast(sampler2D m,vec3 c,float wide,float turn){
 vec2 spin=vec2(cos(turn),sin(turn));float soft=.030,seen=0.,deep=0.;
 #ifndef LEAFY
 if(reach.w>.5){
 for(int i=0;i<5;i++){float f=float(i),r=sqrt((f+.5)/5.)*.17/wide,a=f*2.39996;vec2 o=vec2(cos(a),sin(a));float d=unpackRGBAToDepth(texture2D(m,c.xy+r*vec2(o.x*spin.x-o.y*spin.y,o.x*spin.y+o.y*spin.x)));if(d<c.z){deep+=d;seen+=1.;}}
 if(seen<.5)return 1.;
 soft=clamp((c.z-deep/seen)*reach.z*.0050,.016,.12);
 }
 #endif
 #ifdef LEAFY
 // Leaves let the sun in: it fades over the first metres of a crown instead of ending at the first leaf.
 float thin=0.;for(int i=0;i<6;i++){float f=float(i),r=sqrt((f+.5)/6.)*.34/wide,a=f*2.39996;vec2 o=vec2(cos(a),sin(a));thin+=exp(-max(0.,c.z-.0006-unpackRGBAToDepth(texture2D(m,c.xy+r*vec2(o.x*spin.x-o.y*spin.y,o.x*spin.y+o.y*spin.x))))*reach.z*LEAFY);}return thin/6.;
 #endif
 float sum=0.,taps=reach.w>.5?10.:5.;
 for(int i=0;i<10;i++){float f=float(i);if(f>=taps)break;float r=sqrt((f+.5)/taps)*soft/wide,a=f*2.39996;vec2 o=vec2(cos(a),sin(a));sum+=sunTap(m,c.xy+r*vec2(o.x*spin.x-o.y*spin.y,o.x*spin.y+o.y*spin.x),c.z);}
 return sum/taps;
}
float sunThrough(float far){
 float turn=6.28318*grainAt(gl_FragCoord.xy),lit=far;
 vec3 w=vDirectionalShadowCoord[1].xyz/vDirectionalShadowCoord[1].w;vec2 e=abs(w.xy*2.-1.);float in_=smoothstep(1.,.86,max(e.x,e.y));
 vec3 n=vDirectionalShadowCoord[0].xyz/vDirectionalShadowCoord[0].w;vec2 g=abs(n.xy*2.-1.);float close=smoothstep(.99,.84,max(g.x,g.y));
 if(in_>0.&&close<1.&&w.z<1.){
  float s=0.,q=1.4*reach.y/float(directionalLightShadows[1].shadowMapSize.x);
  for(int i=0;i<4;i++){float f=float(i),r=sqrt((f+.5)/4.)*q/reach.y,a=f*2.39996+turn;
   #ifdef LEAFY
   s+=exp(-max(0.,w.z-.002-unpackRGBAToDepth(texture2D(directionalShadowMap[1],w.xy+r*vec2(cos(a),sin(a)))))*reach.z*LEAFY);
   #else
   s+=sunTap(directionalShadowMap[1],w.xy+r*vec2(cos(a),sin(a)),w.z+directionalLightShadows[1].shadowBias);
   #endif
  }
  lit=mix(lit,s*.25,in_);
 }
 if(close>0.&&n.z<1.)lit=mix(lit,sunCast(directionalShadowMap[0],vec3(n.xy,n.z+directionalLightShadows[0].shadowBias),reach.x,turn),close);
 return lit;
}
#endif`
const C=T.ShaderChunk,once=(k,a,b)=>{if(!C[k].includes(a))throw Error('Shader library: '+k);C[k]=C[k].replace(a,b)}
C.shadowmap_pars_fragment+=CAST
{
 const dir='#if ( NUM_DIR_LIGHTS > 0 ) && defined( RE_Direct )'
 once('lights_fragment_begin',dir,`#if (NUM_DIR_LIGHTS==2)&&defined(RE_Direct)&&defined(USE_FOG)
 {
  DirectionalLight directionalLight=directionalLights[0];getDirectionalLightInfo(directionalLight,directLight);vec4 over=coverAt(cameraPosition+vHaze);
  #ifdef CROWN
  over=mix(over,vec4(1.),CROWN);
  #endif
  skySeen=over.r;sunNear=over.b;sunLit=over.g;
  #if defined(USE_SHADOWMAP)&&NUM_DIR_LIGHT_SHADOWS==2
  if(receiveShadow)sunLit=sunThrough(over.g);
  #else
  // Without shadow maps the patches of sun on the road are drawn from noise.
  if(over.g<.97){vec2 q=(cameraPosition+vHaze).xz;float patch_=sin(q.x*1.9+2.*sin(q.y*.7))*sin(q.y*1.7+2.*sin(q.x*.9))+.6*sin(q.x*4.3+q.y*2.9)*sin(q.y*5.1);sunLit=smoothstep(-.35,.35,patch_*.8+over.g*2.6-1.3)*smoothstep(0.,.12,over.g);}
  #endif
  directLight.color*=sunLit;RE_Direct(directLight,geometryPosition,geometryNormal,geometryViewDir,geometryClearcoatNormal,material,reflectedLight);
 }
#elif ( NUM_DIR_LIGHTS > 0 ) && defined( RE_Direct )`)
 // The sky picture lights everything as if it stood in the open. Trees take most of it away, and mirror themselves in what is smooth.
 C.lights_fragment_maps+=`
#if (NUM_DIR_LIGHTS==2)&&defined(USE_FOG)
 #if defined(RE_IndirectDiffuse)
 {float up=(transpose(mat3(viewMatrix))*geometryNormal).y;iblIrradiance=iblIrradiance*mix(vec3(.84,.97,1.18),vec3(1.),skySeen)*skySeen+under*(1.-skySeen)+bounce*sunNear*(.5-.5*up);}
 #endif
 #if defined(USE_ENVMAP)&&defined(RE_IndirectSpecular)
 {float wall=.96-1.10*skySeen,wide=.16+.5*material.roughness;vec3 r=transpose(mat3(viewMatrix))*reflect(-geometryViewDir,geometryNormal);
  radiance=mix(under*(.30+.5*max(0.,r.y)),radiance,smoothstep(wall-wide,wall+wide,r.y));
  #ifdef USE_CLEARCOAT
  r=transpose(mat3(viewMatrix))*reflect(-geometryViewDir,geometryClearcoatNormal);clearcoatRadiance=mix(under*(.30+.5*max(0.,r.y)),clearcoatRadiance,smoothstep(wall-.16,wall+.16,r.y));
  #endif
 }
 #endif
#endif`
}

/* ---------- the sun ---------- */
export function createSun(scene){
 const near=new T.DirectionalLight('#fff',4),far=new T.DirectionalLight('#000',1),maps=[near,far],tmp=new T.Vector3(),across=new T.Vector3(),along=new T.Vector3(),size=[52,280]
 maps.forEach((l,i)=>{const c=l.shadow.camera,h=size[i]/2;Object.assign(c,{left:-h,right:h,top:h,bottom:-h,near:10,far:410});c.updateProjectionMatrix();l.castShadow=true;l.shadow.bias=i?-.0016:-.0004;l.shadow.normalBias=i?.10:.036;scene.add(l,l.target)})
 let turn=0,stale=true;const held=new T.Vector3(1e9,0,0),was=new T.Vector3()
 return {
  near,far,size,
  // map: texels of the sharp map, 0 for none; wide: of the wide one.
  quality(map,wide=map/2){maps.forEach((l,i)=>{l.castShadow=map>0;if(map){l.shadow.mapSize.setScalar(i?wide:map);l.shadow.map?.dispose();l.shadow.map=null}l.shadow.autoUpdate=!i});stale=true},
  set(color,power){near.color.copy(color);near.intensity=power},
  // car: middle of the sharp map; road: middle of the wide one. Both move in whole texels, so that edges stand still.
  place(sun,car,road){
   across.set(-sun.z,0,sun.x).normalize();along.crossVectors(sun,across)
   // Only trees, rails and huts stand in the wide map. None of them moves, so it holds until the road has moved on by twenty metres.
   const again=stale||held.distanceTo(road)>20||was.distanceTo(sun)>.002;if(again){held.copy(road);was.copy(sun);stale=false}
   maps.forEach((l,i)=>{if(i&&!again)return;const texel=size[i]/l.shadow.mapSize.x,at=i?road:car;tmp.copy(at);const u=tmp.dot(across),w=tmp.dot(along);tmp.addScaledVector(across,Math.round(u/texel)*texel-u).addScaledVector(along,Math.round(w/texel)*texel-w);l.target.position.copy(tmp);l.position.copy(tmp).addScaledVector(sun,210)})
   if(again)far.shadow.needsUpdate=true;LIGHT.tickOf.value=++turn
  }
 }
}

/* ---------- cover ---------- */
const FULL='varying vec2 v;void main(){v=uv;gl_Position=vec4(position.xy,0.,1.);}'
// crowns: Float32Array of x, z, radius, height of the top and height of the lowest leaves above the sea, five numbers a tree.
export function createCover(renderer,track,crowns,W=2048){
 const ox=track.ox,oz=track.oz,w=(track.nx-1)*track.cell,h=(track.nz-1)*track.cell,H=Math.round(W*h/w),px=w/W,ground=new Float32Array(W*H*2)
 for(let j=0,k=0;j<H;j++)for(let i=0;i<W;i++,k+=2){const y=track.dem(ox+(i+.5)*px,oz+(j+.5)*px)-track.base;ground[k]=ground[k+1]=y}
 // Beside the road the ground is the road's own height.
 for(let i=0;i<track.n;i++)for(let y=-16;y<=16;y+=4){const a=Math.floor((track.x[i]-track.tz[i]*y-ox)/px),b=Math.floor((track.z[i]+track.tx[i]*y-oz)/px);if(a<0||b<0||a>=W||b>=H)continue;const k=(b*W+a)*2;ground[k]=ground[k+1]=track.h[i]-track.base}
 for(let t=0;t<crowns.length;t+=5){
  const x=(crowns[t]-ox)/px-.5,z=(crowns[t+1]-oz)/px-.5,r=crowns[t+2]/px,top=crowns[t+3]-track.base
  for(let j=Math.max(0,Math.ceil(z-r));j<=Math.min(H-1,z+r);j++)for(let i=Math.max(0,Math.ceil(x-r));i<=Math.min(W-1,x+r);i++){const d=((i-x)**2+(j-z)**2)/(r*r);if(d<1){const k=(j*W+i)*2+1;ground[k]=Math.max(ground[k],top-(top-crowns[t+4]+track.base)*.55*d)}}
 }
 const relief=new T.DataTexture(ground,W,H,T.RGFormat,T.FloatType);relief.needsUpdate=true
 const target=()=>new T.WebGLRenderTarget(W,H,{depthBuffer:false,generateMipmaps:false,minFilter:T.LinearFilter,magFilter:T.LinearFilter}),half=target(),out=target()
 const u={relief:{value:relief},half_:{value:half.texture},sun:{value:new T.Vector3(0,1,0)},px:{value:px},stage:{value:0}}
 const quad=new T.Mesh(new T.PlaneGeometry(2,2),new T.ShaderMaterial({depthTest:false,depthWrite:false,uniforms:u,vertexShader:FULL,fragmentShader:`
uniform sampler2D relief,half_;uniform vec3 sun;uniform float px;uniform int stage;varying vec2 v;
vec2 tall(ivec2 p){return texelFetch(relief,clamp(p,ivec2(0),textureSize(relief,0)-1),0).rg;}
void main(){
 ivec2 p=ivec2(gl_FragCoord.xy);vec2 own=tall(p);
 if(stage==0){
  // Sky: the horizon in twelve directions. A crown right above lets a quarter through.
  float open=0.;for(int a=0;a<12;a++){float t=0.,g=float(a)*.5236;vec2 d=vec2(cos(g),sin(g));for(int i=0;i<9;i++){float r=px*(1.+float(i)*(1.+.42*float(i)));t=max(t,(tall(p+ivec2(round(d*r/px))).g-own.r-1.)/r);}open+=1./(1.+t*t);}
  float roof=own.g-own.r;open*=1./12.;if(roof>4.)open=min(open,.16)+.05;
  // Sun: how much foliage the ray crosses on its way up.
  float leafy=0.,step_=px*.55;vec2 way=normalize(sun.xz);float rise=sun.y/length(sun.xz);
  for(int i=1;i<46;i++){float r=step_*float(i)*(1.+.016*float(i)),y=own.r+1.+rise*r;vec2 q=tall(p+ivec2(round(way*r/px)));float ground_=smoothstep(0.,2.,q.r-y),crown=smoothstep(-1.,2.5,q.g-y)*smoothstep(1.,4.,q.g-q.r);leafy+=ground_*4.+crown*step_*(1.+.032*float(i));}
  gl_FragColor=vec4(open,exp(-leafy*.21),0.,clamp((own.g-own.r)/40.,0.,1.));
 }else{
  vec4 c=texture2D(half_,v);float s=0.,o=0.;vec2 one=1./vec2(textureSize(half_,0));for(int i=0;i<16;i++){float f=float(i),r=sqrt((f+.5)/16.)*7.;vec2 q=v+one*r*vec2(cos(f*2.4),sin(f*2.4));s+=texture2D(half_,q).g;}
  for(int i=0;i<5;i++){vec2 q=v+one*vec2(i==1?1.:i==2?-1.:0.,i==3?1.:i==4?-1.:0.);o+=texture2D(half_,q).r;}
  gl_FragColor=vec4(o/5.,c.g,s/16.,c.a);
 }
}`})),scene=new T.Scene(),eye=new T.Camera();quad.frustumCulled=false;scene.add(quad)
 const sky=new Float32Array(track.n),sun=new Float32Array(track.n)
 LIGHT.coverMap.value=out.texture;LIGHT.coverBox.value.set(ox,oz,1/w,1/h)
 return {
  sky,sun,bytes:W*H*8,relief:{W,H,px,ground},   // ground: height of soil and of crowns above track.base, in pairs
  // Again for another position of the sun. Afterwards sky and sun hold what reaches the middle of the road, station by station.
  bake(dir){
   const was=renderer.getRenderTarget();u.sun.value.copy(dir);u.stage.value=0;u.half_.value=blank;renderer.setRenderTarget(half);renderer.render(scene,eye);u.stage.value=1;u.half_.value=half.texture;   // a pass must not read what it writes
   renderer.setRenderTarget(out);renderer.render(scene,eye)
   const P=new Uint8Array(W*H*4);renderer.readRenderTargetPixels(out,0,0,W,H,P);renderer.setRenderTarget(was)
   for(let i=0;i<track.n;i++){const a=Math.min(W-1,Math.max(0,Math.floor((track.x[i]-ox)/px))),b=Math.min(H-1,Math.max(0,Math.floor((track.z[i]-oz)/px))),k=(b*W+a)*4;sky[i]=P[k]/255;sun[i]=P[k+2]/255}
  }
 }
}

/* ---------- exposure ---------- */
// The eye of the camera opens in the forest and closes in the open, within a second or two, and never all the way: shade stays dark.
export class Iris{
 constructor(){this.now=1;this.local=1;this.sky=1}
 // key and fill: light of sun and sky on open ground. Returns what to multiply the exposure of the preset with.
 // aside: an operator beside the road sets his lens for the sunny part of what he sees, so that nothing burns out.
 step(dt,cover,track,s,key,fill,cut,aside=false){
  let e=0,n=0,open=0,top=0;for(let d=0;d<70;d+=10){const i=Math.floor(((s+d)%track.length+track.length)%track.length/track.length*track.n)%track.n;const here=cover.sun[i]*key+cover.sky[i]*fill+.02*(key+fill);e+=here;top=Math.max(top,here);open+=cover.sky[i];n++}
  this.sky+=(open/n-this.sky)*(cut?1:1-Math.exp(-dt*2.5));   // share of the sky over the road ahead
  this.local=(aside?.3*e/n+.7*top:e/n)/(key+fill);const goal=Math.min(aside?1.35:2.0,Math.pow(this.local,-.38));this.now=cut?goal:this.now+(goal-this.now)*(1-Math.exp(-dt*(goal<this.now?2.6:1.5)));return this.now
 }
}
