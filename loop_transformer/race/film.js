// From the drawn scene to a photograph: ambient shade and light shafts, one steady picture out of several (anti-aliasing over time),
// motion blur from the real motion of camera and cars, glow, the curve of the film and its grain.
//
// Interface: const film=new Film(renderer,scene,camera); film.quality({...}); film.size(w,h,ratio); film.render(dt,{cars,sun,glow,...}) instead of renderer.render.
// cars: [{now: matrixWorld of the body, hubs: world places of the wheels or null, turn: how fast each turns in rad/s}], at most eight. A point inside the box of a car moves with that car, every other point stands still in the world,
// so blur comes from depth and matrices alone and needs no second drawing of the scene. film.blur=false and film.shutter set the motion blur.
import * as T from './assets/three.js'
import {LIGHT} from './light.js'

/* ---------- the curve of the film ---------- */
// Exposed light to picture: soft shoulder that loses colour toward white, a toe that keeps detail in the shade, greens held back.
export const DEVELOP=`
vec3 develop(vec3 c){
 c=max(c,0.)*.62;float peak=max(c.r,max(c.g,c.b)),l=dot(c,vec3(.27,.67,.06));
 c*=1.+.55*exp(-l*22.);   // the deepest shade opens a little, so that a road under trees keeps its form
 c=mix(c,vec3(l),smoothstep(.7,7.,peak)*.62);
 float lush=clamp((c.g-max(c.r,c.b))/max(c.g,1e-4),0.,1.);c=mix(c,vec3(l)*vec3(1.05,1.,.86),lush*.26);
 c=clamp((c*(2.51*c+.03))/(c*(2.43*c+.59)+.14),0.,1.);
 l=dot(c,vec3(.2126,.7152,.0722));c=mix(vec3(l),c,.93+.05*l);
 return clamp(c+mix(vec3(-.006,.0005,.012)*smoothstep(0.,.05,l),vec3(.010,.004,-.010),smoothstep(.05,.6,l)),0.,1.);
}`
const FULL='varying vec2 v;void main(){v=uv;gl_Position=vec4(position.xy,0.,1.);}'
const COMMON=`
uniform sampler2D tDepth;uniform mat4 toView,toPast,toWorld;uniform vec2 px;uniform float near,far,tick;varying vec2 v;
vec3 viewAt(vec2 uv){vec4 p=toView*vec4(vec3(uv,texture2D(tDepth,uv).r)*2.-1.,1.);return p.xyz/p.w;}
float grain(vec2 p){return fract(52.9829189*fract(dot(p+5.588238*mod(tick,64.),vec2(.06711056,.00583715))));}`
const MAX=8

export class Film{
 constructor(renderer,scene,camera){
  this.renderer=renderer;this.scene=scene;this.camera=camera;this.blur=true;this.shutter=1/40;this.at=new T.Vector3();this.on={ao:8,shafts:8,time:true,taps:12,glow:true};this.w=this.h=0;this.tick=0;this.fresh=true
  this.eye=new T.Camera();this.quad=new T.Mesh(new T.PlaneGeometry(2,2));this.quad.frustumCulled=false;this.stage=new T.Scene();this.stage.add(this.quad)
  this.timing=false;this.times={};this.asked=[];this.past=new T.Matrix4();this.pastCars=new Map();this.was=new T.Vector3();this.passes=0
  const v2=()=>({value:new T.Vector2()}),m4=()=>({value:new T.Matrix4()}),tex=()=>({value:null}),u=this.u={tDepth:tex(),tScene:tex(),tVeil:tex(),tSoft:tex(),tMove:tex(),tTile:tex(),tPast:tex(),tLit:tex(),tGlow:tex(),
   toView:m4(),toPast:m4(),toWorld:m4(),px:v2(),near:{value:.1},far:{value:7000},tick:{value:0},carNow:{value:Array.from({length:MAX},()=>new T.Matrix4())},hub:{value:Array.from({length:MAX*4},()=>new T.Vector4())},open01:{value:0},carPast:{value:Array.from({length:MAX},()=>new T.Matrix4())},carFrom:{value:Array.from({length:MAX},()=>new T.Matrix4())},cars:{value:0},
   shut:{value:1},reachPx:{value:40},jitter:v2(),past01:{value:0},ao:{value:1},shafts:{value:0},sun:{value:new T.Vector3()},glowHue:{value:new T.Color()},farShadow:tex(),farMatrix:m4(),exposure:{value:1},gloss:{value:.05},time:{value:0},vignette:{value:.24},noise:{value:.013},edge_:{value:.35},focus:{value:new T.Vector2(0,0)}}
  const pass=(fragmentShader,defines={})=>new T.ShaderMaterial({toneMapped:false,depthTest:false,depthWrite:false,uniforms:u,defines,vertexShader:FULL,fragmentShader:COMMON+fragmentShader})
  // Half size, two pictures in one go. First: shade in corners and under things, sunlight in the air between here and there, distance.
  // Second: where each point was one picture ago, in shares of the picture; how far away it is; whether it belongs to a car.
  this.half=pass(`
#include <packing>
layout(location=0) out highp vec4 veil_;layout(location=1) out highp vec4 move_;
uniform float ao,shafts,tanV,shut,reachPx;uniform sampler2D farShadow;uniform mat4 carPast[${MAX}],carFrom[${MAX}];uniform int cars;uniform mat4 farMatrix;
void main(){
 vec2 one=px;float raw=texture2D(tDepth,v).r;vec3 p=viewAt(v);float turn=grain(gl_FragCoord.xy),shade=1.,air=0.;
 #if AO>0||SHAFTS>0
 if(raw<1.){
  // No sky reaches the road under a car, whatever the samples below find.
  for(int i=0;i<cars;i++){vec3 c=(carFrom[i]*vec4(p,1.)).xyz;vec2 e=vec2(max(0.,abs(c.x)-.72),max(0.,abs(c.z)-(c.z<0.?1.62:1.95))*1.25);shade*=1.-.80*exp(-dot(e,e)*9.)*smoothstep(.22,.06,c.y)*smoothstep(-.5,-.1,c.y);
   // Nor the floor and the diffuser, which lie under the body.
   if(abs(c.x)<1.0&&abs(c.z)<2.75&&c.y>.05&&c.y<.36)shade*=1.-.75*smoothstep(.36,.24,c.y)*smoothstep(1.0,.90,abs(c.x))*(abs(c.z)<1.35||c.z<-1.9?1.:0.);}
  #if AO>0
  float dist=-p.z;
  if(dist<90.){
   vec3 a=viewAt(v+vec2(one.x,0.))-p,b=p-viewAt(v-vec2(one.x,0.)),c=viewAt(v+vec2(0.,one.y))-p,d=p-viewAt(v-vec2(0.,one.y));
   vec3 n=normalize(cross(abs(a.z)<abs(b.z)?a:b,abs(c.z)<abs(d.z)?c:d));
   float sum=0.,wide=clamp(.55+dist*.02,.55,2.);float r=min(wide/dist*.5/tanV,.16);
   for(int i=0;i<AO;i++){float f=(float(i)+turn)/float(AO),g=float(i)*2.39996+turn*6.283;vec2 o=vec2(cos(g)*px.x/px.y,sin(g))*r*(.06+.94*f*f);vec3 q=viewAt(v+o)-p;float l=dot(q,q);sum+=max(0.,dot(q,n)-.004*dist-.015)/(l+.012)*sqrt(l)*smoothstep(wide*wide*2.2,wide*wide*.4,l);}
   shade=min(shade,mix(clamp(1.-1.35*sum/float(AO),.42,1.),1.,smoothstep(50.,90.,dist)));}
  #endif
 }
 #endif
 #if SHAFTS>0
 {vec3 q=p*min(1.,95./length(p));for(int i=0;i<SHAFTS;i++){float f=(float(i)+turn)/float(SHAFTS);vec4 s=farMatrix*vec4(q*f,1.);vec2 e=abs(s.xy*2.-1.);air+=max(e.x,e.y)<1.?step(s.z-.002,unpackRGBAToDepth(texture2D(farShadow,s.xy))):.5;}air*=length(q)/95./float(SHAFTS);}
 #endif
 veil_=vec4(shade,air,clamp(-p.z/300.,0.,1.),1.);
 // The nearest of four points, so that thin things keep their own motion.
 vec2 best=v;float z=1.;for(int i=0;i<4;i++){vec2 q=v+(vec2(float(i%2),float(i/2))-.5)*px;float d=texture2D(tDepth,q).r;if(d<z){z=d;best=q;}}
 vec4 h=toView*vec4(vec3(best,z)*2.-1.,1.);h/=h.w;vec4 q=toPast*h;float mine=0.;
 for(int i=0;i<cars;i++){vec3 c=(carFrom[i]*h).xyz;if(abs(c.x)<1.12&&c.y>.13&&c.y<1.42&&abs(c.z)<2.62){q=carPast[i]*h;mine=1.;break;}}
 vec2 d=q.w>.01?best-(q.xy/q.w*.5+.5):vec2(0.);vec2 long_=d*shut;float l=length(long_/px);long_*=min(1.,reachPx/max(l,1e-3));
 move_=vec4(long_,clamp(-h.z,0.,6000.),mine);
}`,{AO:8,SHAFTS:8});this.half.glslVersion=T.GLSL3;this.half.uniforms={...u,tanV:this.tanV={value:.5}}
  // Largest motion in a tile of 20 x 20 points and in the tiles around it. The picture this makes has a few thousand points only.
  this.tile=pass(`uniform sampler2D tMove;uniform vec2 cell;void main(){vec2 m=vec2(0.);float b=0.;for(int j=0;j<12;j++)for(int i=0;i<12;i++){vec2 q=texture2D(tMove,v+(vec2(float(i),float(j))/4.-1.375)*cell).xy;float l=dot(q/px,q/px);if(l>b){b=l;m=q;}}gl_FragColor=vec4(m,0.,1.);}`);this.tile.uniforms={...u,cell:this.cell={value:new T.Vector2()}}
  // Shade and shafts go onto the scene, and the pictures before it steady the new one.
  this.join=pass(`uniform sampler2D tScene,tVeil,tMove,tPast;uniform mat4 carPast[${MAX}],carFrom[${MAX}];uniform mat4 carNow[${MAX}];uniform vec4 hub[${MAX*4}];uniform float open01;uniform int cars;uniform vec2 jitter;uniform float past01;uniform vec3 glowHue,sun;
float lum(vec3 c){return dot(c,vec3(.25,.6,.15));}
// The old picture is read between its points at every step; a plain mean would soften it a little each time.
vec4 crisp(vec2 uv){vec2 s=1./px,p=uv*s,m=floor(p-.5)+.5,f=p-m,a=f*(-.5+f*(1.-.5*f)),b=1.+f*f*(-2.5+1.5*f),c=f*(.5+f*(2.-1.5*f)),d=f*f*(-.5+.5*f),n=b+c,t0=(m-1.)*px,t3=(m+2.)*px,t1=(m+c/n)*px;
 vec4 r=texture2D(tPast,t1)*n.x*n.y+texture2D(tPast,vec2(t1.x,t0.y))*n.x*a.y+texture2D(tPast,vec2(t0.x,t1.y))*a.x*n.y+texture2D(tPast,vec2(t3.x,t1.y))*d.x*n.y+texture2D(tPast,vec2(t1.x,t3.y))*n.x*d.y;return max(r/(n.x*n.y+n.x*a.y+a.x*n.y+d.x*n.y+n.x*d.y),0.);}
void main(){
 vec3 c=texture2D(tScene,v).rgb;
 #ifdef STEADY
 // A wheel turns while the shutter is open: its picture is the mean over that angle. hub: place in the car, w how fast it turns.
 if(open01>0.){vec4 eye=vec4(viewAt(v),1.);if(eye.z>-26.)for(int i=0;i<cars;i++){vec3 k=(carFrom[i]*eye).xyz;if(abs(k.x)>1.12||abs(k.x)<.55||k.y>.80||abs(k.z)>2.4)continue;
  for(int j=0;j<4;j++){vec4 h=hub[i*4+j];vec2 d=k.yz-h.yz;if(h.w<1.||abs(k.x-h.x)>.24||dot(d,d)>.108)continue;
   float turn=min(h.w*open01,6.28),off=grain(gl_FragCoord.xy);vec3 sum=vec3(0.);for(int n=0;n<10;n++){float a=((float(n)+off)/10.-.5)*turn,s=sin(a),o=cos(a);vec4 q=carNow[i]*vec4(k.x,h.y+d.x*o-d.y*s,h.z+d.x*s+d.y*o,1.);sum+=min(texture2D(tScene,q.xy/q.w*.5+.5).rgb,vec3(6.));}
   c=sum/10.;}}}
 #endif
 // The shade was made at half size with a few samples: its neighbours at the same distance even it out.
 vec4 veil=vec4(1.,0.,0.,1.);float l=lum(c),car=0.;
 #ifdef VEIL
 veil=texture2D(tVeil,v);{vec2 s=veil.rg;float w=1.;for(int i=0;i<4;i++){vec2 o=(vec2(float(i%2),float(i/2))*2.-1.)*px*2.4;if(i==0||i==3)o=o.yx*vec2(1.,.5);vec4 q=texture2D(tVeil,v+o);float k=max(.0005,1.-abs(q.b-veil.b)*(18./(veil.b*3.+.02)));s+=q.rg*k;w+=k;}veil.rg=s/w;}
 #endif
 #ifdef VEIL
 c*=mix(veil.r,1.,.55*smoothstep(.25,2.5,l*EXPO)*smoothstep(.25,.6,veil.r));
 vec3 ray=normalize(mat3(toWorld)*viewAt(v));float to=max(0.,dot(ray,sun));c+=glowHue*veil.g*(.25+1.5*to*to*to*to);
 #endif
 #ifdef STEADY
 if(past01>0.){
  // How the points around it look decides what the old picture may still say.
  vec3 m1=vec3(0.),m2=vec3(0.);float z=1.;vec2 best=v;for(int j=-1;j<2;j++)for(int i=-1;i<2;i++){vec2 o=vec2(float(i),float(j))*px;vec3 q=texture2D(tScene,v+o).rgb;q/=1.+lum(q)*EXPO;m1+=q;m2+=q*q;float d=texture2D(tDepth,v+o).r;if(d<z){z=d;best=v+o;}}
  m1/=9.;vec3 sd=sqrt(max(vec3(0.),m2/9.-m1*m1))*1.15+.002;
  vec4 p=toView*vec4(vec3(best,z)*2.-1.,1.);p/=p.w;vec4 q=toPast*p;float mine=0.;for(int i=0;i<cars;i++){vec3 k=(carFrom[i]*p).xyz;if(abs(k.x)<1.12&&k.y>.13&&k.y<1.42&&abs(k.z)<2.62){q=carPast[i]*p;mine=1.;break;}}
  vec2 at=v-(best-(q.xy/q.w*.5+.5));car=mine;
  if(q.w>0.&&at.x>0.&&at.y>0.&&at.x<1.&&at.y<1.){
   // Within reach of the eye are the displays: their figures change at once and must not show the last ones through.
   vec4 before=crisp(at);vec3 old=before.rgb;old/=1.+lum(old)*EXPO;float shade_=mix(1.,veil.r,.6);old=clamp(old,(m1-sd)*shade_,m1+sd);c/=1.+lum(c)*EXPO;float moved=length((at-v)/px);
   c=mix(c,old,past01*(1.-.75*abs(before.a-mine))*mix(1.,.86,smoothstep(2.,40.,moved))*(mine>0.&&p.z>-1.6?.76:1.));c/=max(.02,1.-lum(c)*EXPO);}
 }
 #endif
 gl_FragColor=vec4(max(c,0.),car);
}`.replaceAll('EXPO','1.4'),{VEIL:'',STEADY:''})
  // Glow of the lens: one copy of a quarter of the size. The graphics chip makes the smaller ones from it, and the print reads two of them.
  this.down=pass(`uniform sampler2D tLit;void main(){vec3 s=vec3(0.);for(int i=0;i<4;i++)s+=min(texture2D(tLit,v+(vec2(float(i%2),float(i/2))*2.-1.)*px).rgb,vec3(40.))*.25;gl_FragColor=vec4(s,1.);}`)
  // The shutter is open while everything moves: samples along the motion, near things over far ones.
  this.print=pass(`uniform sampler2D tLit,tMove,tTile,tGlow;uniform float exposure,gloss,vignette,noise,edge_;uniform vec2 focus;
${DEVELOP}
float cone(float d,float l){return clamp(1.-d/max(l,.001),0.,1.);}float full(float d,float l){return 1.-smoothstep(.95*l,1.05*l,d);}
void main(){
 vec3 c=texture2D(tLit,v).rgb;float turn=fract(sin(dot(gl_FragCoord.xy+fract(tick*.419)*91.,vec2(41.417,289.13)))*24634.6345);   // grain without a pattern: this is the last pass, nothing evens it out
 #if TAPS>0
 vec2 m=texture2D(tTile,v+(vec2(turn,fract(turn*7.13))-.5)*.35*vec2(20.)*px).xy;float most=length(m/px);
 if(most>.7){
  // Motion is known at half size. Of the four points around this one take the one at its distance, so that edges stay clean.
  float z0=-viewAt(v).z,off=1e9;vec4 own=vec4(0.);for(int i=0;i<4;i++){vec4 n=texture2D(tMove,v+(vec2(float(i%2),float(i/2))-.5)*px*2.);float e=abs(n.z-z0);if(e<off){off=e;own=n;}}float len=length(own.xy/px),w=float(TAPS)/(40.*max(len,.6)/max(most,.7))+.02;vec3 s=c*w;vec2 way=len>.7?own.xy:m;
  for(int i=0;i<TAPS;i++){
   float t=((float(i)+turn)/float(TAPS)-.5);vec2 d=(i%2==0?m:way)*t,q=v+d;if(q.x<0.||q.y<0.||q.x>1.||q.y>1.)continue;
   vec4 there=texture2D(tMove,q);float dist=length(d/px)*2.,l=length(there.xy/px),size=max(.15,min(there.z,own.z)*.05),front=clamp(1.-(there.z-own.z)/size,0.,1.),back=clamp(1.-(own.z-there.z)/size,0.,1.);
   // A point of a sharp car never smears over the road beside it.
   float k=front*cone(dist,l)+back*cone(dist,len)+2.*full(dist,min(l,len));if(own.w>.5&&there.w<.5&&len<1.5)k*=.15;s+=texture2D(tLit,q).rgb*k;w+=k;}
  c=s/w;
 }
 if(most<3.){
  // What stands still in the picture is drawn a little harder, as a lens in focus does.
  vec3 s=vec3(0.);for(int i=0;i<4;i++)s+=min(texture2D(tLit,v+(i<2?vec2(float(i)*2.-1.,0.):vec2(0.,float(i)*2.-5.))*px).rgb,c*3.+.02);c=max(c+(c-s*.25)*edge_*smoothstep(3.,1.,most),c*.5);
 }
 #endif
 #ifdef GLOW
 {vec3 s=vec3(0.);for(int i=0;i<4;i++){float a=(float(i)+turn)*1.5708;vec2 o=vec2(cos(a),sin(a))*px;s+=textureLod(tGlow,v+o*7.,1.6).rgb*.14+textureLod(tGlow,v+o*22.,3.2).rgb*.11;}c=mix(c,s,gloss);}
 #endif
 vec2 e=(v-.5)*vec2(px.y/px.x*.72,1.);float r=dot(e,e);c*=1.-vignette*smoothstep(.05,.62,r);
 c=develop(c*exposure);
 c=mix(c*12.92,1.055*pow(max(c,vec3(.0031308)),vec3(1./2.4))-.055,step(.0031308,c));
 float g=fract(sin(dot(gl_FragCoord.xy+fract(tick*.731)*173.,vec2(12.9898,78.233)))*43758.5453)-.5;float l=dot(c,vec3(.3,.6,.1));
 gl_FragColor=vec4(c+g*noise*(1.-.65*l)+(turn-.5)/255.,1.);
}`,{TAPS:12,GLOW:''})
 }
 quality(on){
  Object.assign(this.on,on);const {ao,shafts,time,taps,glow}=this.on;this.half.defines={AO:ao,SHAFTS:shafts};this.join.defines={...(ao||shafts?{VEIL:''}:{}),...(time?{STEADY:''}:{})};this.print.defines={TAPS:taps,...(glow?{GLOW:''}:{})}
  for(const m of [this.half,this.join,this.print])m.needsUpdate=true;this.w=0
 }
 size(w,h,ratio=1){
  w=Math.max(8,Math.round(w*ratio));h=Math.max(8,Math.round(h*ratio));if(w===this.w&&h===this.h)return;this.free();this.w=w;this.h=h;this.fresh=true
  const t=(w,h,o={})=>new T.WebGLRenderTarget(Math.max(2,Math.ceil(w)),Math.max(2,Math.ceil(h)),{type:T.HalfFloatType,depthBuffer:false,minFilter:T.LinearFilter,magFilter:T.LinearFilter,...o}),{ao,shafts,time,taps,glow}=this.on
  // Colours of the scene in 32 bits, a third of them for each of red, green and blue, where the browser can draw on such a picture.
  const small=this.renderer.extensions.has('EXT_color_buffer_float')?{type:T.UnsignedInt101111Type,format:T.RGBFormat}:{}
  this.t={scene:t(w,h,{...small,samples:this.on.samples??4,depthBuffer:true,depthTexture:new T.DepthTexture(w,h,T.UnsignedIntType)}),lit:t(w,h)}
  if(time)this.t.old=t(w,h)
  if(taps||ao||shafts){const m=this.t.half=t(w/2,h/2,{count:2});m.textures[0].type=T.UnsignedByteType;m.textures[1].minFilter=m.textures[1].magFilter=T.NearestFilter}
  if(taps)this.t.tile=t(w/20,h/20,{minFilter:T.NearestFilter,magFilter:T.NearestFilter})
  if(glow)this.t.glow=t(w/4,h/4,{generateMipmaps:true,minFilter:T.LinearMipmapLinearFilter})
 }
 free(){if(this.t)for(const k in this.t){this.t[k].depthTexture?.dispose();this.t[k].dispose()}this.t=null}
 dispose(){this.free()}
 // Bytes of all pictures it keeps, with the samples of the first.
 get bytes(){let b=0;for(const k in this.t){const t=this.t[k],n=t.width*t.height;for(const x of t.textures)b+=n*(x.type===T.HalfFloatType?8:4)*(1+(t.samples||0))*(x.generateMipmaps?4/3:1);b+=t.depthTexture?n*4*(1+(t.samples||0)):0}return b}
 // How long the graphics chip works on a pass, where the browser tells. Answers come some pictures later.
 timed(name,work){
  if(!this.timing)return work();const gl=this.renderer.getContext(),x=this.clock??=gl.getExtension('EXT_disjoint_timer_query_webgl2')||false;if(!x)return work()
  while(this.asked.length&&gl.getQueryParameter(this.asked[0].q,gl.QUERY_RESULT_AVAILABLE)){const {q,name}=this.asked.shift();if(!gl.getParameter(x.GPU_DISJOINT_EXT)){const t=gl.getQueryParameter(q,gl.QUERY_RESULT)/1e6;this.times[name]=this.times[name]===undefined?t:this.times[name]*.95+t*.05}gl.deleteQuery(q)}
  if(this.asked.length>120)return work();const q=gl.createQuery();gl.beginQuery(x.TIME_ELAPSED_EXT,q);work();gl.endQuery(x.TIME_ELAPSED_EXT);this.asked.push({q,name})
 }
 pass(material,to,w,h){this.u.px.value.set(1/w,1/h);this.quad.material=material;this.renderer.setRenderTarget(to);this.timed(this.names.get(material),()=>this.renderer.render(this.stage,this.eye));this.passes++}
 // A cut: nothing moved, and there is no picture before.
 cut(){this.fresh=true}
 render(dt,{cars=[],sun,glowHue,far,exposure=1,still=false}={}){
  this.names??=new Map([[this.half,'shade, shafts and motion'],[this.tile,'motion tiles'],[this.join,'steady'],[this.down,'glow'],[this.print,'print']])
  const {renderer:R,camera:C,u,t,w,h}=this,{ao,shafts,time,taps,glow}=this.on;this.tick++;this.passes=0;u.tick.value=this.tick
  C.updateMatrixWorld();const leap=C.position.distanceTo(this.was);if(leap>Math.max(4,dt*140))this.fresh=true;this.was.copy(C.position)
  C.updateProjectionMatrix();const plain=C.projectionMatrix.clone(),view=C.matrixWorldInverse
  if(time){const k=this.tick%8+1,ht=(i,b)=>{let f=1,r=0;while(i>0){f/=b;r+=f*(i%b);i=Math.floor(i/b)}return r-.5};u.jitter.value.set(ht(k,2)/w,ht(k,3)/h);C.projectionMatrix.elements[8]+=u.jitter.value.x*2;C.projectionMatrix.elements[9]+=u.jitter.value.y*2;C.projectionMatrixInverse.copy(C.projectionMatrix).invert()}
  R.setRenderTarget(t.scene);this.timed('scene and shadows',()=>R.render(this.scene,C));this.passes++
  u.tDepth.value=t.scene.depthTexture;u.tScene.value=t.scene.texture;u.toView.value.copy(C.projectionMatrixInverse);u.toWorld.value.copy(C.matrixWorld);C.projectionMatrix.copy(plain);C.projectionMatrixInverse.copy(plain).invert()
  // Camera of the last picture, seen from this one; and for each car the same with its own motion between the two. Worked out in double precision.
  const now=new T.Matrix4().multiplyMatrices(plain,view),shift=new T.Matrix4();if(this.fresh){this.past.copy(now);this.pastCars.clear()}
  u.toPast.value.multiplyMatrices(this.past,C.matrixWorld);let n=0;const seen=new Map()
  for(const c of cars){if(n>=MAX)break;const m=c.now,o=this.pastCars.get(c.id)||m;u.carFrom.value[n].copy(m).invert().multiply(C.matrixWorld);u.carPast.value[n].multiplyMatrices(this.past,shift.copy(o)).multiply(u.carFrom.value[n]);for(let i=0;i<4;i++){const e=u.hub.value[n*4+i],h=c.hubs?.[i];if(h){this.at.copy(h).applyMatrix4(shift.copy(m).invert());e.set(this.at.x,this.at.y,this.at.z,Math.abs(c.turn[i]||0))}else e.set(0,0,0,0)}
   u.carNow.value[n].multiplyMatrices(now,m);seen.set(c.id,m.clone());n++}
  u.cars.value=n;u.open01.value=this.blur&&!still&&dt>1e-4?this.shutter:0
  if(ao||shafts){u.sun.value.copy(sun);u.glowHue.value.copy(glowHue);this.tanV.value=Math.tan(C.fov*Math.PI/360);if(shafts&&far?.shadow.map){u.farShadow.value=far.shadow.map.texture;u.farMatrix.value.multiplyMatrices(far.shadow.matrix,C.matrixWorld)}}
  const go=this.blur&&!still&&dt>1e-4;u.shut.value=go?Math.min(3.2,this.shutter/dt):0;u.reachPx.value=h*.11;this.cell.value.set(20/w,20/h)
  if(t.half){this.pass(this.half,t.half,w,h);u.tVeil.value=t.half.textures[0];u.tMove.value=t.half.textures[1]}
  if(taps){this.pass(this.tile,t.tile,w,h);u.tTile.value=t.tile.texture}
  u.past01.value=time&&!this.fresh?.90:0;if(time)u.tPast.value=t.old.texture;this.pass(this.join,t.lit,w,h);u.tLit.value=t.lit.texture
  if(glow){this.pass(this.down,t.glow,w,h);u.tGlow.value=t.glow.texture}
  u.exposure.value=exposure;this.pass(this.print,null,w,h)
  if(time)[t.old,t.lit]=[t.lit,t.old];this.past.copy(now);this.pastCars=seen;this.fresh=false
 }
}
