// The circuit and its surroundings: road, verges, rails, forest, signs, sky and light.
// It is computed from the course, the terrain grid and a few textures when the page loads.
import * as T from './assets/three.js'
import {STEP,CROWN,KERB,smooth,hash,noise} from './track.js'

const CHUNK=64
const mix=(a,b,t)=>a+(b-a)*t
export function geometry(position,index,extra={}){
 const g=new T.BufferGeometry()
 g.setAttribute('position',new T.Float32BufferAttribute(position,3))
 for(const [k,[v,n]] of Object.entries(extra))g.setAttribute(k,new T.Float32BufferAttribute(v,n))
 g.setIndex(index);g.computeVertexNormals()
 return g
}
export async function images(renderer){
 const loader=new T.TextureLoader(),max=renderer.capabilities.getMaxAnisotropy()
 const load=async(file,color,repeat)=>{
  const t=await loader.loadAsync('assets/'+file)
  if(color)t.colorSpace=T.SRGBColorSpace
  if(repeat){t.wrapS=t.wrapT=T.RepeatWrapping;t.anisotropy=Math.min(8,max)}
  return t
 }
 const [road,roadN,grass,forest,trees,treesN,sky,hdr]=await Promise.all([load('road.jpg',1,1),load('road-n.jpg',0,1),
  load('grass.jpg',1,1),load('forest.jpg',1,1),load('trees.webp',1),load('trees-n.webp',0),load('sky.jpg',1),new T.HDRLoader().loadAsync('assets/sky.hdr')])
 trees.anisotropy=treesN.anisotropy=4;hdr.mapping=T.EquirectangularReflectionMapping
 return {road,roadN,grass,forest,trees,treesN,sky,hdr}
}

/* ---------- light, haze and grading ---------- */
// sun: direction; key: sunlight; fill: strength of the sky; haze: horizon colour; glow: haze toward the sun.
export const LIGHTS={
 Noon:{look:0,sun:[.553,.743,.377],key:'#fff1da',power:4.1,fill:.80,leaf:'#5d6f7d',haze:'#a4b8c8',glow:'#d9d6c8',density:.00040,exposure:.92},
 Evening:{look:1,sun:[.80,.26,.54],key:'#ffdfb8',power:5.4,fill:1.25,leaf:'#77747a',haze:'#b7b2ab',glow:'#ffdcae',density:.00048,exposure:1.2},
 Overcast:{look:2,sun:[.40,.86,.31],key:'#e9eef4',power:1.0,fill:1.5,leaf:'#8b969c',haze:'#a9b2b8',glow:'#b6bdc1',density:.00085,exposure:1.3}}
// What rain makes of any of them.
const RAIN={sun:[.40,.86,.31],key:'#dfe6ec',power:.32,fill:1.24,leaf:'#59646a',haze:'#8d979e',glow:'#98a1a7',density:.0026,exposure:1.22}
// wet: water film 0..1, mean depth in mm, rain 0..1, clock. wetCar: place and heading of cars the road mirrors; wetHue: paint and brake light.
export const air={hazeSun:{value:new T.Vector3(0,1,0)},hazeGlow:{value:new T.Color()},hazeBase:{value:0},wet:{value:new T.Vector4()},wetHaze:{value:new T.Color()},
 wetCars:{value:0},wetCar:{value:Array.from({length:8},()=>new T.Vector4())},wetHue:{value:Array.from({length:8},()=>new T.Vector4())},
 nearRoad:{value:new T.Vector4()},nearAt:{value:new T.Vector4()},nearWood:{value:new T.Vector2()},nearHue:{value:new T.Color()},nearSide:{value:new T.Vector3()}},LEAF={value:new T.Color()}
// Exponential haze that thins with height and brightens toward the sun.
T.ShaderChunk.fog_pars_vertex='#ifdef USE_FOG\nvarying vec3 vHaze;\n#endif'
T.ShaderChunk.fog_vertex='#ifdef USE_FOG\nvHaze=transpose(mat3(viewMatrix))*mvPosition.xyz;\n#endif'
T.ShaderChunk.fog_pars_fragment=`#ifdef USE_FOG
uniform vec3 fogColor;varying vec3 vHaze;
#ifdef FOG_EXP2
uniform float fogDensity;
#else
uniform float fogNear;uniform float fogFar;
#endif
uniform vec3 hazeSun;uniform vec3 hazeGlow;uniform float hazeBase;
#endif`
T.ShaderChunk.fog_fragment=`#ifdef USE_FOG
{float d=length(vHaze);vec3 ray=vHaze/max(d,.001);
#ifdef FOG_EXP2
 float top=cameraPosition.y+vHaze.y-hazeBase,mean=max(-80.,.5*(top+cameraPosition.y-hazeBase));
 float f=1.-exp(-d*fogDensity*exp(-mean*.0045));
#else
 float f=smoothstep(fogNear,fogFar,d);
#endif
 float s=max(0.,dot(ray,hazeSun));vec3 hue=mix(fogColor,hazeGlow,.75*s*s*s*s);
 gl_FragColor.rgb=mix(gl_FragColor.rgb,hue,clamp(f,0.,1.));}
#endif`
// Share the haze uniforms with every material. Those with their own shader edits go through hazy().
T.Material.prototype.onBeforeCompile=function(s){Object.assign(s.uniforms,air)}
export function hazy(material){
 const before=material.onBeforeCompile,key=before.toString()
 material.onBeforeCompile=function(s,r){before.call(this,s,r);Object.assign(s.uniforms,air)}
 material.customProgramCacheKey=()=>key
 return material
}
// A film curve with slightly cool shadows, warm highlights and gentle highlight desaturation.
T.ShaderChunk.tonemapping_pars_fragment=T.ShaderChunk.tonemapping_pars_fragment.replace('vec3 CustomToneMapping( vec3 color ) { return color; }',`vec3 CustomToneMapping(vec3 color){
 vec3 c=max(color,0.)*toneMappingExposure*.62;
 float peak=max(c.r,max(c.g,c.b));c=mix(c,vec3(dot(c,vec3(.27,.67,.06))),smoothstep(.8,6.,peak)*.55);
 c=clamp((c*(2.51*c+.03))/(c*(2.43*c+.59)+.14),0.,1.);
 float l=dot(c,vec3(.2126,.7152,.0722));c=mix(vec3(l),c,.94);
 return clamp(c+mix(vec3(-.0004,.0002,.0016),vec3(.008,.003,-.006),smoothstep(0.,.7,l)),0.,1.);
}`)

export function buildSky(tex,scene){
 const dome=new T.SphereGeometry(6000,48,32,0,Math.PI*2,0,Math.PI*1100/2048);{const u=dome.attributes.uv;for(let i=0;i<u.count;i++)u.setX(i,1-u.getX(i))}
 const u={map:{value:tex.sky},look:{value:0},gloom:{value:0},sun:air.hazeSun,haze:{value:new T.Color()},glow:air.hazeGlow}
 const m=new T.ShaderMaterial({side:T.BackSide,depthWrite:false,uniforms:u,
  vertexShader:'varying vec2 at;varying vec3 ray;void main(){at=uv;ray=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader:`uniform sampler2D map;uniform float look,gloom;uniform vec3 sun,haze,glow;varying vec2 at;varying vec3 ray;
void main(){
 vec3 d=normalize(ray),c=texture2D(map,at).rgb;float hi=max(c.r,max(c.g,c.b)),lo=min(c.r,min(c.g,c.b)),l=dot(c,vec3(.25,.6,.15));
 float cloud=smoothstep(.72,.28,(hi-lo)/max(hi,.01)),up=max(d.y,0.),s=max(0.,dot(d,sun));
 vec3 day=c*1.55,sky;
 if(look<.5)sky=day;
 else if(look<1.5){
  float side=.5+.5*dot(normalize(d.xz+1e-4),normalize(sun.xz));
  vec3 low=mix(vec3(.50,.40,.47),vec3(1.25,.60,.26),side*side),high=vec3(.13,.21,.42);
  sky=mix(low,high,smoothstep(0.,.55,pow(up,.7)));
  sky+=vec3(1.4,.62,.2)*(.35*pow(s,9.)+.9*pow(s,90.))+vec3(24.,15.,7.)*smoothstep(.99985,.99995,s);
  vec3 lit=mix(vec3(.34,.26,.32),mix(vec3(.85,.52,.42),vec3(1.7,.86,.42),side),smoothstep(.25,.95,l));
  sky=mix(sky,lit,cloud*.88);
 }else{
  // A closed deck: the clear parts of the picture become thicker cloud.
  float deck=mix(.62,.98,cloud*smoothstep(.1,1.,l))+.10*smoothstep(.5,1.,up);
  sky=vec3(.74,.79,.85)*deck*mix(.92,1.05,s);
 }
 // Rain cloud: low, torn and darker overhead.
 if(gloom>0.){float torn=.5*l+.5*texture2D(map,vec2(at.x*1.7+.13,at.y*.92+.05)).g;sky=mix(sky,haze*(.80+.42*smoothstep(.1,.95,torn)-.20*smoothstep(.15,.9,up)),gloom);}
 // The horizon melts into the same haze as the hills.
 vec3 h=mix(haze,glow,.75*s*s*s*s);
 sky=mix(sky,h,exp(-max(d.y+.006,0.)*mix(look>1.5?9.:21.,5.5,gloom))*.96);
 gl_FragColor=vec4(sky,1.);
 #include <tonemapping_fragment>
 #include <colorspace_fragment>
}`})
 const mesh=new T.Mesh(dome,m);mesh.renderOrder=-1;mesh.frustumCulled=false;scene.add(mesh)
 return {mesh,set(p){u.look.value=p.look;u.gloom.value=p.gloom;u.haze.value.copy(p.haze)}}
}
// The light of a preset with 0..1 of rain cloud in front of it.
export function setAir(name,base,gloom=0,rain=0){
 const a=LIGHTS[name],b=RAIN,m=(x,y)=>x+(y-x)*gloom,dim=name==='Evening'?.72:1,hue=(x,y,k=1)=>new T.Color(x).lerp(new T.Color(y).multiplyScalar(k),gloom)
 const p={look:a.look,gloom,sun:a.sun.map((x,i)=>m(x,b.sun[i])),key:hue(a.key,b.key),power:m(a.power,b.power*dim),fill:m(a.fill,b.fill*dim),leaf:hue(a.leaf,b.leaf,dim),haze:hue(a.haze,b.haze,dim),glow:hue(a.glow,b.glow,dim),density:m(a.density,.0010+(b.density-.0010)*rain),exposure:m(a.exposure,b.exposure)}
 air.hazeSun.value.set(...p.sun).normalize();air.hazeGlow.value.copy(p.glow);air.wetHaze.value.copy(p.haze);air.hazeBase.value=base;LEAF.value.copy(p.leaf);return p
}

/* ---------- materials ---------- */
const NOISE=`
float h1(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
float n1(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+vec2(1,1)),f.x),f.y);}`
// What a wet road mirrors besides the sky: forest and rail at the sides, and the bodies and lamps of nearby cars.
const MIRROR=`
uniform vec4 wet;uniform vec3 wetHaze;uniform int wetCars;uniform vec4 wetCar[8],wetHue[8];
vec2 rings(vec2 p){vec2 sum=vec2(0.);for(int o=0;o<2;o++){vec2 q=p*(o==0?5.5:8.3)+float(o)*3.7,i=floor(q);float t=wet.w*(1.3+.5*h1(i))+h1(i+5.)*9.,k=floor(t);t-=k;
 if(h1(i+k*1.7)<wet.z*.85){vec2 d=q-i-.3-.4*vec2(h1(i+k),h1(i+k+3.));float l=length(d),w=l-t*.42;sum+=d/max(l,.02)*sin(w*46.)*exp(-w*w*170.)*(1.-t)*.22;}}return sum;}
vec3 mirror(vec3 sky,vec3 at,vec3 ray,vec4 rim,vec2 rails,float y,float along,float rough,float far){
 float across=dot(ray.xz,rim.xy),hand=across<0.?-1.:1.,run=1./max(abs(across),.004),up=max(ray.y,.0),steel=(hand<0.?rails.x:rails.y)-y*hand,trees=steel+4.;
 float wood=(hand<0.?rim.z:rim.w)*smoothstep(260.,60.,trees*run),h=up*trees*run,top=wetCars<0?14.5:12.+5.*n1(vec2((along+run*13.*dot(ray.xz,vec2(-rim.y,rim.x)))*.16,hand));
 sky=mix(sky,wetHaze*vec3(.17,.20,.13),wood*smoothstep(top+1.5+9.*rough,top-1.5-9.*rough,h));
 float g=up*steel*run;sky=mix(sky,wetHaze*.42,smoothstep(.22,.34,g)*smoothstep(1.02+rough,.92,g)*smoothstep(60.,15.,10.*run)*.8);
 if(far<90.)for(int i=0;i<wetCars;i++){
  vec4 c=wetCar[i],hue=wetHue[i];vec3 d=at-c.xyz;if(dot(d,d)>3600.)continue;float s=sin(c.w),k=cos(c.w);
  vec3 o=vec3(d.x*k-d.z*s,d.y,d.x*s+d.z*k),q=vec3(ray.x*k-ray.z*s,ray.y,ray.x*s+ray.z*k);
  // The body as an ellipsoid, softer where the road is rough.
  vec3 R=vec3(1.04,.66,2.42),O=(o-vec3(0.,.60,0.))/R,Q=q/R;float b=dot(O,Q),a=dot(Q,Q),e=dot(O,O)-b*b/a,soft=.10+.9*rough;
  if(b<0.)sky=mix(sky,wetHaze*(hue.rgb*.75+.05),smoothstep(1.+soft*.5,1.-soft*.6,e));
  // The light bar behind and the headlamps in front, drawn out toward the viewer.
  float z=o.z<-1.?-2.28:2.05,t=(z-o.z)/(abs(q.z)<.001?.001:q.z);
  if(t>0.&&o.z*z>0.&&abs(o.z)>1.9){vec2 p=o.xy+q.xy*t;float blur=.05+t*(.05+rough*.55),edge=.03+t*(.02+rough*.25),v=(p.y-(z<0.?.80:.72))/blur;
   float x=z<0.?smoothstep(.84+edge,.80-edge,abs(p.x)):exp(-pow((abs(p.x)-.77)/(.10+edge),2.));
   sky+=(z<0.?vec3(3.6,.09,.04)*hue.w:vec3(3.2,3.5,3.8))*x*exp(-v*v)*(.09/(.05+blur))*exp(-t*.035);}
 }
 return sky;
}`
function roadMaterial(tex){
 const m=new T.MeshStandardMaterial({map:tex.road,normalMap:tex.roadN,normalScale:new T.Vector2(.9,.9),roughness:.93,envMapIntensity:.6})
 m.onBeforeCompile=s=>{
  s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nattribute vec4 lane,rim,side;attribute vec3 dip;varying vec4 vLane,vRim,vSide,vRoad;varying vec2 vWorn;')
   .replace('#include <begin_vertex>','#include <begin_vertex>\nvLane=lane;vRim=rim;vRoad=vec4(position,dip.x);vWorn=dip.yz;vSide=side;')
  s.fragmentShader=s.fragmentShader.replace('#include <common>',`#include <common>
varying vec2 vWorn;varying vec4 vLane,vRim,vSide,vRoad;   // vWorn: braking and cornering; vSide: crossfall, half width, rails left and right; vRoad.w: 0 to 1 from the foot to the top of the banked lane
${NOISE}${MIRROR}
float rubber,paint,tar,flood=0.,soaked=0.;`)
  .replace('#include <map_fragment>',`
float y=vLane.x,along=vLane.y,vFall=vSide.x,edge_=abs(y)-vSide.y,bank=vRoad.w,far=length(vViewPosition),fine=smoothstep(95.,20.,far);
vec3 grain=texture2D(map,vMapUv).rgb,broad=texture2D(map,vMapUv.yx*.137+.31).rgb;
float stone=dot(grain,vec3(.33))/.262,stain=dot(broad,vec3(.33))/.262;
// Surfaces laid in different years; some cover only one half of the road.
float cut=floor((along+7.*n1(vec2(along*.004,2.)))/141.),age=h1(vec2(cut,3.)),half_=step(.62,h1(vec2(cut,9.)));
age=mix(age,h1(vec2(cut,17.)),half_*step(0.,y));
float tone=mix(.052,.150,age);
// Rectangular repairs with sealed edges.
vec2 cell=vec2(floor((y+9.)/3.02),floor(along/11.));float pick=h1(cell+.7);
vec2 q=vec2(fract((y+9.)/3.02)*3.02,fract(along/11.)*11.);
vec2 a0=vec2(.15+.5*h1(cell+3.),.6+3.*h1(cell+5.)),a1=vec2(2.9-.6*h1(cell+8.),10.4-4.*h1(cell+11.));
float edge=min(min(q.x-a0.x,a1.x-q.x),min(q.y-a0.y,a1.y-q.y)),patch_=step(.86,pick)*smoothstep(-.015,.015,edge);
tone=mix(tone,tone*mix(.62,.92,h1(cell+2.)),patch_);
tar=.7*step(.86,pick)*smoothstep(.040,.018,abs(edge));
// Centre seam and wandering sealed cracks.
tar=max(tar,.8*smoothstep(.03,.012,abs(y+.05+.05*n1(vec2(along*.8,1.))))*step(.3,age));
float snake=y-3.6*(n1(vec2(along*.035,cut))-.5)*2.-.5*n1(vec2(along*.7,5.));
tar=max(tar,(.45+.4*n1(vec2(along*1.7,4.)))*smoothstep(.032,.012,abs(snake))*step(.55,h1(vec2(floor(along/37.),21.))));
// Fine cracks across and along older tarmac.
float web=abs(n1(vec2(y*.9+cut,along*.55))-.5)+.6*abs(n1(vec2(y*3.1,along*2.2)+7.)-.5);
tar=max(tar,.75*smoothstep(.030,.008,web)*step(.45,age)*smoothstep(.45,.6,n1(vec2(y*.3,along*.04))));
tar*=smoothstep(140.,40.,far);
diffuseColor.rgb=vec3(tone)*mix(1.,stone,mix(.35,.95,fine))*mix(1.,stain,.55)*vec3(1.,.995,.97);
diffuseColor.rgb*=.86+.28*n1(vec2(y*.6,along*.03));
// The banked lane of a Karussell: concrete slabs three metres long, with tarred joints and an edge worn round.
float slab=vFall==0.?0.:smoothstep(.01,.05,abs(vFall))*smoothstep(-.01,.01,bank)*smoothstep(1.01,.99,bank);
if(slab>0.){
 float n=floor(along/3.),j=abs(fract(along/3.+.5)-.5)*3.,seam=min(j,abs(3.3*(bank-.5)+.02*n1(vec2(along*2.,3.)))),wide=max(.012,fwidth(along)*.7);
 vec3 c=vec3(.225,.215,.195)*(.80+.34*h1(vec2(n,step(bank,.5))))*mix(1.,stone,.45*fine)*mix(1.,stain,.8)*(.80+.40*n1(vec2(y*1.7,along*.6)));
 c*=1.-.30*smoothstep(.42,.75,n1(vec2(y*5.,along*.25)));c=mix(c,vec3(.018),.8*smoothstep(wide,wide*.3,seam)*min(1.,.02/wide+.25));
 c*=1.-.35*smoothstep(.20,.0,abs(y));diffuseColor.rgb=mix(diffuseColor.rgb,c,slab);tar*=1.-slab;
}
// Rubber on the racing line: two wheel tracks inside a broad dark band, darker where cars brake and corner than where they only roll.
float off=y-vLane.z,busy=clamp(.38+.62*max(vWorn.x*1.2,vWorn.y),0.,1.);
rubber=(exp(-pow((off-.80)/.33,2.))+exp(-pow((off+.80)/.33,2.)))*(.5+.5*n1(vec2(y*4.,along*.05)));
rubber=clamp(rubber*.85+.55*exp(-pow(off/mix(1.5,1.9,busy),2.)),0.,1.)*busy;
diffuseColor.rgb*=1.-.62*rubber;
// Marks of tyres that locked before a bend or slid through it: pairs of stripes near the line, each some tens of metres long.
if(max(vWorn.x,vWorn.y)>.25&&far<170.)for(int i=0;i<3;i++){
 float f=float(i),span=mix(34.,71.,h1(vec2(f,4.))),run=along/span+f*.37,id=floor(run),t=fract(run),pick=h1(vec2(id,f+31.)),slid=h1(vec2(id,f+57.));
 if(pick>mix(.92,.42,max(vWorn.x,vWorn.y*.75)))continue;
 float y0=off-(slid-.5)*1.5-(pick-.3)*1.6*t*t*vWorn.y,front=step(.5,slid),w=mix(.15,.115,front),soft=max(.03,fwidth(y)*.8),d=abs(abs(y0)-.80);
 float only=pick*7.;only=fract(only)<.4?step(0.,y0*(fract(only*3.)-.5)):1.;   // often one wheel only
 diffuseColor.rgb*=1.-.55*only*smoothstep(w+soft,w-soft,d)*min(1.,w/soft)*smoothstep(0.,.08,t)*smoothstep(1.,.45+.4*slid,t)*(.7+.3*n1(vec2(y*30.,along*.7)))*smoothstep(170.,90.,far);
}
// Dust and moss collect where nobody drives.
float dirt=smoothstep(-1.2,.25,edge_+.5*n1(vec2(along*.5,y)))*(1.-rubber);
diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.115,.105,.075)*(.7+.6*stone*.5),dirt*.55);
paint=smoothstep(.075,.055,abs(edge_+.30))*smoothstep(.18,.42,n1(vec2(y*14.,along*1.7))*.6+.55*stone*.5+.12);
diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.55,.55,.52),paint*.92);
diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.012),tar*.85);
// Grass creeps over the edge of the tarmac, in the colours of the verge.
if(edge_>-.35){
 float turf=smoothstep(.03,.10,edge_+.05+.22*n1(vec2(along*1.9,sign(y)*5.))*n1(vec2(along*.21,sign(y)*9.))+.05*n1(vec2(along*9.,y*9.)));
 float mid=n1(vRoad.xz*.11),wide=n1(vRoad.xz*.017);vec3 lawn=mix(vec3(.040,.058,.019),vec3(.078,.090,.036),wide*.8+.2*mid);
 lawn=mix(lawn,vec3(.135,.120,.060),smoothstep(.55,.9,mid*.6+wide*.5)*.6);lawn=mix(lawn,vec3(.090,.080,.053),.3)*(.70+.62*n1(vec2(along*23.,y*31.)));
 diffuseColor.rgb=mix(diffuseColor.rgb,lawn,turf);paint*=1.-turf;tar*=1.-turf;
}
// Past the range of the shadow map, trees still shade the road.
diffuseColor.rgb*=1.-vLane.w*smoothstep(62.,96.,far)*smoothstep(.22,.62,n1(vec2(y*.22,along*.11))*.8+.25);
if(wet.x>.004){
 // Water stands in hollows, along the kerbs and on the inside of bends; tyres push it off the driven line.
 float hollow=n1(vec2(along*.085,y*.36+3.))*.62+n1(vec2(along*.33,y*1.4))*.38,tracks=exp(-pow((off-.80)/.42,2.))+exp(-pow((off+.80)/.42,2.));
 float k=6./vSide.y,inner=smoothstep(1.5,4.5,abs(vLane.z)*k)*smoothstep(.5,5.8,y*k*sign(vLane.z)),brim=smoothstep(4.3,5.9,abs(y)*k);
 float depth=wet.y*(.30+2.4*smoothstep(.47,.76,hollow)+.9*brim+.7*inner)*(1.-.55*tracks*smoothstep(2.6,.5,wet.y))+.10*wet.z;
 // The stones stand about a millimetre proud of the gaps between them.
 float proud=mix(.75,1.35*stone-.55,.6*fine);flood=smoothstep(proud,proud+.75,depth);soaked=wet.x*smoothstep(-.02,.16,depth-.22*tracks*(1.-wet.z)*smoothstep(1.2,.2,wet.y));
 diffuseColor.rgb*=mix(1.,.46,soaked)*mix(1.,.72,flood);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.030,.028,.022),.35*flood*brim);
}`)
  .replace('#include <roughnessmap_fragment>','#include <roughnessmap_fragment>\nroughnessFactor=clamp(roughnessFactor-.10*rubber-.12*paint-.38*tar,.3,1.);\nroughnessFactor=mix(mix(roughnessFactor,.40,soaked),.055,flood);')
  .replace('#include <normal_fragment_maps>',`#include <normal_fragment_maps>
if(soaked>0.){normal=normalize(mix(normal,nonPerturbedNormal,.55*soaked+.45*flood));if(wet.z>.01&&far<17.&&wetCars>=0){vec2 r=rings(vRoad.xz)*flood*smoothstep(17.,6.,far);normal=normalize(normal+(viewMatrix*vec4(r.x,0.,r.y,0.)).xyz);}}`)
  .replace('#include <lights_fragment_maps>',`#include <lights_fragment_maps>
if(soaked>0.)radiance=mirror(radiance,vRoad.xyz,inverseTransformDirection(reflect(-geometryViewDir,geometryNormal),viewMatrix),vRim,vSide.zw,y,along,material.roughness,far);`)
 }
 return hazy(m)
}
function groundMaterial(tex){
 const m=new T.MeshStandardMaterial({map:tex.grass,roughness:1,envMapIntensity:.45})
 m.onBeforeCompile=s=>{
  s.uniforms.forest={value:tex.forest}
  s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nattribute vec4 wood;varying vec4 vWood;varying vec3 vAt;')
   .replace('#include <begin_vertex>','#include <begin_vertex>\nvWood=wood;vAt=position;')
  s.fragmentShader=s.fragmentShader.replace('#include <common>',`#include <common>
uniform sampler2D forest;uniform vec4 wet;varying vec4 vWood;varying vec3 vAt;float bog=0.;${NOISE}`)
  .replace('#include <map_fragment>',`
float far=length(vViewPosition),wide=n1(vAt.xz*.017),mid=n1(vAt.xz*.11),near_=n1(vAt.xz*.9);
float blade=dot(texture2D(map,vAt.xz*.42).rgb,vec3(.33))/.16,clump=dot(texture2D(map,vAt.zx*.061).rgb,vec3(.33))/.16;
vec3 lawn=mix(vec3(.040,.058,.019),vec3(.078,.090,.036),wide*.8+.2*mid);
lawn=mix(lawn,vec3(.135,.120,.060),smoothstep(.55,.9,mid*.6+wide*.5)*.6);
lawn*=mix(1.,blade,smoothstep(70.,8.,far)*.85+.1)*mix(1.,clump,.6)*(.80+.35*near_);
// Worn dust in patches at the road edge and under the rail. vWood: forest, metres past the edge, shade, metres past the rail.
float side=vWood.y,worn=smoothstep(.75,.15,side+.9*mid)+.45*exp(-pow(vWood.w/.45,2.));
lawn=mix(lawn,vec3(.115,.098,.066)*(.6+.5*blade),clamp(worn,0.,1.)*.8);
vec3 leaves=texture2D(forest,vAt.xz*.21).rgb*vec3(.62,.64,.46)*(.5+.6*mid);
leaves=mix(leaves,vec3(.030,.048,.014)*blade,smoothstep(.45,.75,near_*.5+wide*.6)*.7);
diffuseColor.rgb=mix(lawn,leaves,vWood.x);
diffuseColor.rgb*=1.-vWood.z*smoothstep(62.,96.,far)*(.6+.4*mid);
if(wet.x>.004){diffuseColor.rgb*=1.-.36*wet.x;bog=wet.x*smoothstep(.70,.90,mid*.55+near_*.35+.22*smoothstep(2.2,.4,side)+.05*min(wet.y,3.))*smoothstep(70.,30.,far);diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.026,.022,.015),bog*.8);}`)
  .replace('#include <roughnessmap_fragment>','#include <roughnessmap_fragment>\nroughnessFactor=mix(mix(roughnessFactor,.72,wet.x),.16,bog);')
  .replace('#include <lights_fragment_maps>','#include <lights_fragment_maps>\nradiance*=1.-.55*bog;   // the trees stand in front of most of the sky')
 }
 return hazy(m)
}
function kerbMaterial(){
 const m=new T.MeshStandardMaterial({roughness:.75,envMapIntensity:.6})
 m.onBeforeCompile=s=>{
  s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nattribute vec2 lane;varying vec2 vLane;').replace('#include <begin_vertex>','#include <begin_vertex>\nvLane=lane;')
  s.fragmentShader=s.fragmentShader.replace('#include <common>',`#include <common>\nvarying vec2 vLane;uniform vec4 wet;${NOISE}`).replace('#include <color_fragment>',`
float u=vLane.y/1.5,b=fract(u),band=step(.5,fract(u*.5)),worn=n1(vLane.yx*vec2(3.,11.))*.6+n1(vLane.yx*vec2(17.,31.))*.4;
vec3 coat=mix(vec3(.62,.60,.56),vec3(.42,.032,.022),band),bare=vec3(.27,.26,.24);
diffuseColor.rgb=mix(coat,bare,smoothstep(.56,.80,worn)*.75);
// Tyre marks along the inner half, a joint between blocks.
diffuseColor.rgb*=1.-.6*smoothstep(.62,.05,vLane.x)*(.4+.6*n1(vec2(vLane.x*9.,vLane.y*.12)));
diffuseColor.rgb*=1.-.6*smoothstep(.03,.0,min(b,1.-b))*step(length(vViewPosition),60.);diffuseColor.rgb*=1.-.38*wet.x;`)
  .replace('#include <roughnessmap_fragment>','#include <roughnessmap_fragment>\nroughnessFactor=mix(roughnessFactor,.16+.25*worn,wet.x);').replace('#include <lights_fragment_maps>','#include <lights_fragment_maps>\nradiance*=1.-.45*wet.x;')
 }
 return hazy(m)
}
function steelMaterial(){
 const m=new T.MeshStandardMaterial({color:'#a9aeb0',metalness:.55,roughness:.52,envMapIntensity:.9,side:T.DoubleSide})
 m.onBeforeCompile=s=>{
  s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nattribute vec3 lane;varying vec3 vLane;').replace('#include <begin_vertex>','#include <begin_vertex>\nvLane=lane;')
  s.fragmentShader=s.fragmentShader.replace('#include <common>',`#include <common>\nvarying vec3 vLane;uniform vec4 wet;${NOISE}`).replace('#include <color_fragment>',`
// Zinc sheets differ in age; joints and bolts every 4 m; streaks of dirt from the top edge.
float sheet=h1(vec2(floor(vLane.y/4.),floor(vLane.x*2.4))),j=fract(vLane.y/4.)*4.,seen=step(length(vViewPosition),70.);
diffuseColor.rgb*=mix(.62,1.02,sheet)*(.80+.30*n1(vec2(vLane.y*1.3,vLane.x*3.)));
diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.10,.085,.06),.5*smoothstep(.45,.9,n1(vec2(vLane.y*4.,vLane.x*1.5))));
diffuseColor.rgb*=1.-seen*.55*smoothstep(.02,.0,abs(j-.32));
diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.62,.63,.64),vLane.z);diffuseColor.rgb*=1.-.22*wet.x;`)
  .replace('#include <roughnessmap_fragment>','#include <roughnessmap_fragment>\nroughnessFactor=mix(roughnessFactor,.24,wet.x);')
 }
 return hazy(m)
}

/* ---------- layout ---------- */
// Television camera posts, one every 240 m, a metre inside the guard rail.
export const GAP=160,postAt=(track,k,out)=>{
 // Trackside cameras stand on the outside of a bend, where the view is open.
 const s=k*GAP+50,at=Math.floor(s/STEP);let b=0;for(let i=-8;i<9;i++)b+=track.bend[(at+i+track.n)%track.n]
 const side=Math.abs(b)>.02?-Math.sign(b):hash(k,5)>.5?1:-1;return track.at(s,side*(track.rail(s,side)-1),out)
}
// What polished paint mirrors besides the sky: the forest, the rail and the road around the followed car, computed from where it is.
// So the reflections stream over the body as it drives. nearRoad: direction, distance s, on; nearAt: a point on the centre line, and 1 where the cabin has no lamp; nearWood: forest left and right; nearSide: half width, rails left and right.
export const AROUND=`
uniform vec4 nearRoad,nearAt;uniform vec2 nearWood;uniform vec3 nearHue,nearSide;
vec3 around(vec3 sky,vec3 at,vec3 ray,float rough){
 vec2 d=nearRoad.xy,o=vec2(-d.y,d.x),p=at.xz-nearAt.xz;float y=dot(p,o),across=dot(ray.xz,o),hand=across<0.?-1.:1.,high=at.y-nearAt.y,soft=.012+rough,far=1./max(abs(across),.012),steel=hand<0.?nearSide.y:nearSide.z;
 float run=(steel+5.-y*hand)*far,s=nearRoad.z+dot(p,d)+dot(ray.xz,d)*run,up=high+ray.y*run,wood=(hand<0.?nearWood.x:nearWood.y)*smoothstep(500.,150.,run);
 float top=1.5+wood*(9.+7.*n1(vec2(s*.12,hand*3.))+2.5*n1(vec2(s*.7,hand))),blur=.3+soft*run;
 sky*=2.1;   // the sky picture holds less light than a real sky
 sky=mix(sky,nearHue*vec3(.050,.066,.030)*(.45+1.1*n1(vec2(s*.45,up*.4)))*(.55+.6*clamp(up/top,0.,1.)),smoothstep(top+blur,top-blur,up)*smoothstep(700.,250.,run));
 float rail=high+ray.y*(steel-y*hand)*far;sky=mix(sky,nearHue*.17,smoothstep(.22,.34,rail)*smoothstep(1.04+soft*3.,.94,rail)*smoothstep(90.,25.,steel*far));
 float t=max(high,.05)/max(-ray.y,.002),side=abs(y+across*t)-nearSide.x;
 vec3 floor_=mix(vec3(.088),vec3(.070,.082,.034),smoothstep(0.,.5,side));floor_+=.42*smoothstep(.16+soft*t,.05,abs(side+.3));
 return mix(sky,nearHue*floor_*(1.-.55*smoothstep(1.6,.4,t)),smoothstep(0.,soft*1.5,-ray.y)*smoothstep(steel+2.,steel-1.,side+nearSide.x));
}`
export function surround(track,s,y,light,on,lamp){
 const p=track.at(s,0,spot);air.nearRoad.value.set(p.tx,p.tz,s%2000,on?1:0);air.nearAt.value.set(p.x,p.y,p.z,lamp?0:1);air.nearWood.value.set(woods(s,-1),woods(s,1));air.nearSide.value.set(track.half(s),track.rail(s,-1),track.rail(s,1))
 const L=LIGHTS[light];air.nearHue.value.set(L.key).multiplyScalar((L.power*L.sun[1]+L.fill*1.6)/3.14)
}
const spot={}
const wooded=(x,z)=>smooth(.36,.50,.65*noise(x/230,z/230)+.35*noise(x/61+9,z/61))
// Forest right beside the road, by distance and side. The long straight is more open.
function woods(s,side){
 const open=smooth(18150,18500,s)*smooth(20300,19900,s)*.32
 return smooth(.34,.47,.62*noise(s/310+7*side+50,3.3)+.38*noise(s/88+90,side*4+9)-open)
}
const fenced=(track,i,side)=>{
 if(track.pitAt(i%track.n*STEP,side,4))return false   // the crew climbs over the rail here
 // Catch fences stand outside the fast bends and at the start.
 const b=track.bend[i%track.n]*side,s=i*STEP
 return b<-.0055||s<260||s>track.length-340||noise(s/170,side*3+20)>.69
}
// One upright card for every plant. It turns to the viewer, and to the sun when it casts its shadow.
const sprites=()=>{const p=[],uv=[],i=[];[0,.33,.68,1].forEach((y,k)=>{p.push(-.5,y,0,.5,y,0);uv.push(0,y,1,y);if(k){const a=k*2-2;i.push(a,a+1,a+3,a,a+3,a+2)}});return geometry(p,i,{uv:[uv,2]})}
// Marshal posts stand every 760 m, on this side.
const hutAt=i=>hash(i,8)>.5?1:-1
const BREEZE={value:0}
function plantMaterials(tex){
 const atlas=toward=>s=>{
  s.uniforms.breeze=BREEZE
  s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nattribute float kind;uniform float breeze;const vec4 hull[8]=vec4[8](vec4(1.00,0.90,0.48,0.06),vec4(1.00,0.90,0.44,0.08),vec4(1.00,0.98,0.46,0.06),vec4(0.26,0.98,1.00,0.08),vec4(1.00,1.00,0.98,0.26),vec4(0.70,1.00,0.96,0.44),vec4(1.00,0.88,0.70,0.02),vec4(1.00,1.00,0.58,0.08));varying float vUp;varying vec3 vAcross;')
   .replace('#include <uv_vertex>','#include <uv_vertex>\nvec3 root=instanceMatrix[3].xyz;float flip=fract(root.x*.37+root.z*.61)<.5?-1.:1.;vec4 cut=hull[int(kind+.5)];float slim=uv.y<.2?cut.x:uv.y<.5?cut.y:uv.y<.8?cut.z:cut.w;vMapUv=vec2(((uv.x-.5)*slim*flip*.97+.5+kind)*.125,uv.y*.995);vUp=uv.y;')
   .replace('#include <begin_vertex>',`vec3 to=${toward};to=normalize(vec3(to.x,0.,to.z)+1e-5);vec3 across=vec3(to.z,0.,-to.x);vAcross=across*flip;
vec3 transformed=vec3(across.x*position.x*slim,position.y,across.z*position.x*slim);
{float g=sin(breeze*1.3+root.x*.07+root.z*.05)*.6+sin(breeze*2.9+root.x*.31)*.4;transformed.x+=g*.014*uv.y*uv.y;}`)
 }
 const mat=new T.MeshLambertMaterial({map:tex.trees,alphaTest:.33,alphaToCoverage:true,side:T.DoubleSide}),turned=atlas('cameraPosition-root')
 mat.onBeforeCompile=s=>{turned(s)
  s.uniforms.leafSky=LEAF;s.uniforms.facing={value:tex.treesN}
  s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\nvarying float vUp;varying vec3 vAcross;uniform vec3 hazeSun,leafSky;uniform sampler2D facing;')
   // Small copies of the picture lose cover, so distant crowns get it back.
   .replace('#include <map_fragment>',`#include <map_fragment>
{vec2 a=dFdx(vMapUv)*vec2(4096.,1024.),b=dFdy(vMapUv)*vec2(4096.,1024.);diffuseColor.a=min(1.,diffuseColor.a*(1.+.16*max(0.,.5*log2(max(dot(a,a),dot(b,b))))));}`)
   // The second picture says where each leaf faces and how much sky it sees through the leaves around it.
   .replace('#include <normal_fragment_begin>',`vec3 leaf=texture2D(facing,vMapUv).xyz;float open=leaf.z*mix(.62,1.,smoothstep(0.,.55,vUp));leaf.xy=leaf.xy*2.-1.;
vec3 right=normalize(vAcross),out_=normalize(vec3(vHaze.x,0.,vHaze.z));vec3 turned=normalize(right*leaf.x+vec3(0.,leaf.y,0.)-out_*sqrt(max(0.,1.-dot(leaf.xy,leaf.xy))));
vec3 normal=normalize((viewMatrix*vec4(turned,0.)).xyz);vec3 nonPerturbedNormal=normal;`)
   .replace('#include <lights_fragment_end>','#include <lights_fragment_end>\nfloat lit=smoothstep(.06,.62,open);reflectedLight.directDiffuse*=lit;')
   // Light from the sky, and light that shines through the leaves on the side away from the sun.
   .replace('#include <opaque_fragment>',`{vec3 ray=normalize(vHaze);float through=pow(max(0.,dot(ray,hazeSun)),3.);
outgoingLight+=diffuseColor.rgb*(vec3(1.,1.02,.42)*(.9*through+.30*max(0.,-dot(turned,hazeSun)))*lit+leafSky*(1.2+4.4*open)*(.72+.28*turned.y));}
#include <opaque_fragment>`)
  s.fragmentShader=s.fragmentShader.replace('#include <fog_pars_fragment>',T.ShaderChunk.fog_pars_fragment.replace('uniform vec3 hazeSun;',''))
 }
 const depth=new T.MeshDepthMaterial({depthPacking:T.RGBADepthPacking,map:tex.trees,alphaTest:.4,side:T.DoubleSide});depth.onBeforeCompile=atlas('vec3(viewMatrix[0][2],viewMatrix[1][2],viewMatrix[2][2])')
 return {mat:hazy(mat),depth}
}
export function lettering(draw,w=512,h=512){
 const c=document.createElement('canvas');c.width=w;c.height=h;draw(c.getContext('2d'),w,h)
 const t=new T.CanvasTexture(c);t.colorSpace=T.SRGBColorSpace;t.anisotropy=8;return t
}
// One picture holds all road paint; each mark is a cell of a 4 by 8 grid.
const WORDS=['VOLLGAS','NOVA','RING ♥','GRÜNE HÖLLE','07','BLUE','EIFEL','GO ATLAS','SORA','20.832','VEGA','ION !!','LÄUFT','GAS!','EMBER 44','♥♥','HALLO MAMA','☺','FLAT OUT','1:1','LOOP','NOCH 5 KM','→','!!!','TEAM NOVA','BREMSEN?','99','☆','SCHNELLER','OLÉ','WIR 2','MOIN']
const roadPaint=()=>lettering((c,w,h)=>{
 WORDS.forEach((word,i)=>{
  const cw=w/4,ch=h/8;c.save();c.beginPath();c.rect(i%4*cw,Math.floor(i/4)*ch,cw,ch);c.clip();c.translate((i%4+.5)*cw,(Math.floor(i/4)+.5)*ch);c.rotate((hash(i,3)-.5)*.16)
  c.textAlign='center';c.textBaseline='middle';c.fillStyle=['#efefec','#e4ebf2','#f0dfa6','#efefec','#c7d8f4','#f2b9ae'][i%6]
  c.font='700 '+Math.min(ch*.74,cw*1.45/word.length)+'px "Comic Sans MS","Marker Felt","Segoe Print",cursive'
  c.globalAlpha=.8;c.fillText(word,0,0);c.globalAlpha=.35;c.fillText(word,2,2);c.restore()
 })
 // Traffic has worn holes in the paint.
 c.globalCompositeOperation='destination-out';for(let i=0;i<9000;i++){c.globalAlpha=.5*hash(i,1);c.fillRect(hash(i,2)*w,hash(i,4)*h,1+hash(i,6)*5,1+hash(i,7)*3)}
},1024,1024)
// Signs share one picture too: chevrons, numbers and banners.
const SIGNS=['Nova','SLIPSTREAM','Atlas','EIFEL LOOP','Vega','Ember','GO EASY','Sora']
const signPaint=()=>lettering((c,w,h)=>{
 c.fillStyle='#fff';c.fillRect(0,0,w,h)
 for(const d of [0,1]){c.save();c.beginPath();c.rect(d*256,0,256,256);c.clip();c.fillStyle='#e9e7e2';c.fillRect(d*256,0,256,256);c.fillStyle='#b3130f'
  for(const o of [0,128]){const x=d*256+o,f=d?1:-1;c.beginPath();const m=x+64;c.moveTo(m-f*46,10);c.lineTo(m+f*2,10);c.lineTo(m+f*50,128);c.lineTo(m+f*2,246);c.lineTo(m-f*46,246);c.lineTo(m+f*2,128);c.fill()}c.restore()}
 c.textAlign='center';c.textBaseline='middle'
 for(let i=0;i<16;i++){const x=512+i%8*64,y=Math.floor(i/8)*128;c.fillStyle=i%8<6?'#e8b20c':'#e6e6e2';c.fillRect(x,y,64,128);c.fillStyle='#111';c.font='800 44px Saira,Arial';c.fillText(''+(i+1),x+32,y+66)}
 SIGNS.forEach((t,i)=>{const x=i%4*256,y=256+Math.floor(i/4)*128;c.fillStyle=['#0b3fd1','#101418','#d8d5cc','#0d5b3b','#c11f1a','#e2e0da','#101418','#1c4c8c'][i];c.fillRect(x,y,256,128)
  c.fillStyle=[2,5].includes(i)?'#15181b':'#f2f3f3';c.font='italic 800 '+Math.min(74,360/t.length)+'px Saira,Arial';c.fillText(t,x+128,y+68)})
 c.fillStyle='#e8570c';c.fillRect(0,512-0,1,1)
},1024,512)

/* ---------- build ---------- */
// How far the ground beside each station belongs to this part of the circuit, and not to another one or to the far side of the same bend.
// Both parts meet there at one height: lift is what this side must add. Index: station * 2, + 1 on the right.
// Rows of the land strip: two between the tarmac and the rail, one just inside it, the others behind it.
const BEHIND=[1.2,2.5,4.5,8,14,23,36,54,82],ROWS=BEHIND.length+3
const rowAt=(track,s,side,j)=>{const h=track.half(s),r=track.rail(s,side),gap=r-h;return j>2?r+BEHIND[j-3]:j?r-(j===1?gap*.6:Math.min(.6,gap*.2)):h+Math.min(.3,gap*.2)}
function seams(track){
 const n=track.n,limit=new Float32Array(n*2).fill(1e9),lift=new Float32Array(n*2),from=new Float32Array(n*2),p={},ground=y=>track.ground(track.at(p.s,y,p).x,p.z)
 for(let i=0;i<n;i++)for(const side of [-1,1]){
  p.s=i*STEP
  const foreign=y=>{track.at(p.s,side*y,p);return track.nearest(p.x,p.z,y).d<y*.985-.35}
  const inner=track.rail(p.s,side)+1.2;let near=0
  for(let j=0;j<ROWS;j++){const y=rowAt(track,p.s,side,j)
   if(foreign(y)){
    let far=y;for(let k=0;k<5;k++){const m=(near+far)/2;foreign(m)?far=m:near=m}
    const k=i*2+(side>0);limit[k]=near;from[k]=Math.min(inner,near*.8);lift[k]=(ground(side*(near+.7))-ground(side*(near-.7)))/2;break
   }
   near=y
  }
 }
 const rise=(k,d)=>lift[k]&&lift[k]*smooth(from[k],limit[k],d)
 return {limit,rise,ground(x,z){const q=track.nearest(x,z);return track.ground(x,z)+(q.i<0?0:rise(q.i*2+(q.side>0),q.d))}}
}
export function buildWorld(track,tex,group){
 const chunks=[],n=track.n,p={},q={}
 const road=roadMaterial(tex),land=groundMaterial(tex),kerb=kerbMaterial(),steel=steelMaterial()
 const paint=hazy(new T.MeshStandardMaterial({map:roadPaint(),transparent:true,opacity:.78,roughness:.8,polygonOffset:true,polygonOffsetFactor:-2,depthWrite:false}))
 // Seen from behind, a board is bare metal, not mirrored writing.
 const bare=new T.MeshStandardMaterial({map:signPaint(),roughness:.55,side:T.DoubleSide});bare.onBeforeCompile=s=>{s.fragmentShader=s.fragmentShader.replace('#include <map_fragment>','#include <map_fragment>\nif(!gl_FrontFacing)diffuseColor.rgb=vec3(.30,.31,.32);')}
 const signs=hazy(bare),props=hazy(new T.MeshStandardMaterial({vertexColors:true,roughness:.75}))
 const galv=hazy(new T.MeshStandardMaterial({color:'#7f8586',metalness:.5,roughness:.55}))
 // Chain link drawn in the shader: crisp wires close up, an even veil once they are finer than a pixel.
 const mesh=new T.MeshLambertMaterial({color:'#6b7377',transparent:true,side:T.DoubleSide,depthWrite:false});mesh.defines={USE_UV:''}
 mesh.onBeforeCompile=s=>{s.fragmentShader=s.fragmentShader.replace('#include <color_fragment>',`#include <color_fragment>
vec2 link=vec2(vUv.x+vUv.y,vUv.x-vUv.y)*8.,wide=fwidth(link),off=abs(fract(link)-.5);vec2 on=clamp((off-.45)/max(wide,vec2(.012))+.5,0.,1.);
diffuseColor.a*=mix(max(on.x,on.y),.15,smoothstep(.25,.7,max(wide.x,wide.y)));`)}
 hazy(mesh)
 const plants=plantMaterials(tex),card=sprites()
 // Rows across the road: [share of the half width, metres past the edge].
 const skirt=[[1,0],[1,.08],[1,.35]],across=inner=>[...skirt.map(([a,b])=>[-a,-b]).reverse(),...inner.map(a=>[a,0]),...skirt]
 const lanes=across([-.83,-.5,-.17,.17,.5,.83])
 // The same from the low side of a banking, with the foot and the top of the lane twice for sharp folds: distance from the centre line.
 const bowl=(s,j)=>{const h=track.half(s);if(j<3||j>12)return j<3?-h-skirt[2-j][1]:h+skirt[j-13][1];const w=track.lane(s),foot=track.lip-h,top=foot+w;return j<9?foot+w*[0,0,1/3,2/3,1,1][j-3]:mix(top,h,(j-8)/5)}
 const soil=seams(track)
 const postShape=new T.BoxGeometry(.09,1,.14),place=new T.Matrix4(),turn=new T.Quaternion(),upright=new T.Quaternion(),up=new T.Vector3(0,1,0),pos3=new T.Vector3(),size3=new T.Vector3(),tint=new T.Color()
 const noonX=LIGHTS.Noon.sun[0],noonZ=LIGHTS.Noon.sun[2]
 // How far the forest between a point beside the road and the sun shades it.
 const shade=(s,y,at)=>{const toward=(noonX*-at.tz+noonZ*at.tx)>0?1:-1,reach=Math.abs(noonX*-at.tz+noonZ*at.tx);return woods(s,toward)*smooth(.1,.55,reach)*smooth(-9,7,y*toward)*.62}
 for(let first=0;first<n;first+=CHUNK){
  const count=Math.min(CHUNK,n-first),g=new T.Group(),near=new T.Group();g.add(near)
  const strip=(w,offset,each,out,idx,parts=1)=>{   // w points at offset(s,j); parts: rows for each station
   const base=out.length/3
   for(let k=0;k<=count*parts;k++){
    const s=(first+k/parts)*STEP
    for(let j=0;j<w;j++){const y=offset(s,j);track.at(s,y,p);each(p,y,s,Math.floor(first+k/parts)%n,j)}
    if(k<count*parts)for(let j=0;j<w-1;j++){const a=base+k*w+j,b=a+w;idx.push(a,a+1,b,a+1,b+1,b)}
   }
  }
  const add=(geo,mat,to=g,receive=true,cast=false)=>{const m=new T.Mesh(geo,mat);m.receiveShadow=receive;m.castShadow=cast;to.add(m);return m}
  {const pos=[],idx=[],lane=[],uv=[],rim=[],wide=[];let low=0;for(let k=0;k<=count&&!low;k++)low=Math.sign(track.fall[(first+k)%n])   // side of the high edge
   const w=low?16:lanes.length,last=w-3,row=low?(s,j)=>low*bowl(s,low>0?j:w-1-j):(s,j)=>lanes[j][0]*track.half(s)+lanes[j][1],dip=[]
   strip(w,row,(q,y,s,i,j)=>{const h=track.half(s);dip.push(low?(low*y+h-track.lip)/track.lane(s):-9,track.local(track.braked,s),track.local(track.cornered,s))
    pos.push(q.x,q.y+(j<2||j>last?-.05:CROWN*(1-(y/h)**2)),q.z);wide.push(track.local(track.fall,s),h,track.rail(s,-1),track.rail(s,1));lane.push(y,s,track.local(track.line,s),shade(s,y,q));uv.push(y/1.9,s/1.9);rim.push(-q.tz,q.tx,woods(s,-1),woods(s,1))},pos,idx,low?4:1)   // in the banking a straight of 4 m would cut the bend
   add(geometry(pos,idx,{lane:[lane,4],uv:[uv,2],rim:[rim,4],side:[wide,4],dip:[dip,3]}),road)}
  {const pos=[],idx=[],wood=[],uv=[]
   for(const side of [-1,1]){
    const turn=j=>side<0?ROWS-1-j:j,row=(s,j)=>side*rowAt(track,s,side,turn(j))
    strip(ROWS,row,(q,y,s,i,j)=>{
     // Past the seam the strip turns straight down, so that no gap shows.
     const k=i*2+(side>0),end=soil.limit[k],past=Math.abs(y)>end,deep=past&&turn(j)>0&&rowAt(track,s,side,turn(j)-1)>end,out=(past?end:Math.abs(y))-track.rail(s,side),d=past?end:Math.abs(y)
     if(past)track.at(s,y=side*(end-.7),q)
     const h=track.ground(q.x,q.z)+soil.rise(k,d);if(past)track.at(s,y=side*(end+1.6),q)
     pos.push(q.x,h-(deep?5:past?.12:0),q.z);uv.push(q.x*.3,q.z*.3)
     wood.push(Math.max(woods(s,side)*smooth(1.2,3.6,out)*smooth(60,30,out),wooded(q.x,q.z)*smooth(14,36,out)),d-track.half(s),shade(s,y,q),out)},pos,idx)
   }
   add(geometry(pos,idx,{wood:[wood,4],uv:[uv,2]}),land)}
  // Two stacked W-beams on posts, every 2 m so a crash can bend them.
  const shape=[[0,.30],[.08,.38],[.02,.455],[.08,.53],[0,.61],[0,.66],[.08,.74],[.02,.815],[.08,.89],[0,.97]],W=shape.length
  const rp=[],ri=[],rl=[],posts=[]
  for(const side of [-1,1]){
   const base=rp.length/3
   for(let k=0;k<=count*2;k++){
    const s=(first+k/2)*STEP,far=track.rail(s,side);track.at(s,side*(far+.08),p)
    for(const [o,h] of shape){rp.push(p.x+p.tz*side*o,p.y+h,p.z-p.tx*side*o);rl.push(h,s,0)}
    if(k<count*2)for(let j=0;j<W-1;j++){if(j===4)continue;const a=base+k*W+j,b=a+W;side>0?ri.push(a,b,a+1,a+1,b,b+1):ri.push(a,a+1,b,a+1,b+1,b)}
    if(k<count*2)posts.push([s,side*(far+.2),1.0,1])
   }
  }
  const rail=add(geometry(rp,ri,{lane:[rl,3]}),steel,g,true,true),half=rl.length/6,soft=[{mesh:rail,at:rl.map((v,i)=>i%3===2?(i/3<half?-1:1):v),slack:0}]
  // Catch fence behind the rail.
  {const fp=[],fi=[],fu=[],fa=[]
   for(const side of [-1,1])for(let k=0;k<count;k++){
    if(!fenced(track,first+k,side))continue
    const a=fp.length/3
    for(const e of [0,1]){const s=(first+k+e)*STEP;track.at(s,side*(track.rail(s,side)+.75),p);const y=track.ground(p.x,p.z);for(const h of [.05,3.1,3.55]){const lean=h>3.2?.32:0;fp.push(p.x+p.tz*side*lean,y+h,p.z-p.tx*side*lean);fu.push(s*2.2,h*2.2);fa.push(h,s,side)}}
    fi.push(a,a+3,a+1,a+1,a+3,a+4,a+1,a+4,a+2,a+2,a+4,a+5);{const s=(first+k)*STEP;posts.push([s,side*(track.rail(s,side)+.79),3.3,.7])}
   }
   if(fi.length)soft.push({mesh:add(geometry(fp,fi,{uv:[fu,2]}),mesh,near,false),at:fa,slack:.62})}
  {const m=new T.InstancedMesh(postShape,galv,posts.length)
   posts.forEach(([s,y,h,w],i)=>{track.at(s,y,p);turn.setFromAxisAngle(up,Math.atan2(p.tx,p.tz));m.setMatrixAt(i,place.compose(pos3.set(p.x,(h>2?track.ground(p.x,p.z):p.y)+h/2-.06,p.z),turn,size3.set(w,h,w)))})
   m.computeBoundingSphere();m.castShadow=true;near.add(m);soft.posts={mesh:m,list:posts,give:null}}
  // Kerbs on bends: a low rounded block with a dropped outer edge.
  {const kp=[],kl=[],ki=[],R=KERB.length
   for(const side of [-1,1])for(let k=0;k<count*2;k++){
    if(Math.abs(track.bend[Math.floor(first+k/2)%n])<.0075)continue
    const a=kp.length/3
    for(const e of [0,1])for(const [y,h] of KERB){const s=(first+k/2)*STEP+e*2;track.at(s,side*(track.half(s)+y),p);kp.push(p.x,p.y+h,p.z);kl.push(y,s)}
    for(let j=0;j<R-1;j++)side>0?ki.push(a+j,a+j+1,a+j+R,a+j+1,a+j+R+1,a+j+R):ki.push(a+j,a+j+R,a+j+1,a+j+1,a+j+R,a+j+R+1)
   }
   if(ki.length)add(geometry(kp,ki,{lane:[kl,2]}),kerb)}
  // Road paint: dense near the start and at popular corners, rare elsewhere. Those at one place write the same way round, mostly for the driver.
  {const pos=[],uv=[],idx=[]
   for(let k=0;k<26;k++){
    const s=(first+hash(first,k)*count)*STEP,busy=noise(s/420,71)
    if(s<30||hash(k,first+9)>smooth(.42,.78,busy)*1.05)continue
    const word=Math.floor(hash(first+k,12)*32),half=Math.min(track.half(s),track.half(s+6)),w=Math.min(1.1+hash(k,first+5)*1.6,half*.5),y=(hash(k,first+2)-.5)*2*(half-.45-w*.85),l=w*(1.5+hash(first,k+3)*1.6),u=word%4/4,v=1-Math.floor(word/4)/8,flip=hash(Math.floor(s/90)+4,7)>.2,rows=Math.ceil(l/1.5),a=pos.length/3
    for(let i=0;i<=rows;i++)for(const e of [0,1]){track.at(s+l*i/rows,y+(e-.5)*w*1.7,p);pos.push(p.x,p.y+CROWN*(1-((y+(e-.5)*w*1.7)/track.half(s+l*i/rows))**2)+.012,p.z)
     const f=i/rows;uv.push(u+(flip?e:1-e)*.25,v-.125+(flip?f:1-f)*.125);if(i<rows&&!e){const b=a+i*2;idx.push(b,b+1,b+2,b+1,b+3,b+2)}}
   }
   if(idx.length)add(geometry(pos,idx,{uv:[uv,2]}),paint,near)}
  // Signs and marshal posts.
  {const pos=[],uv=[],idx=[],bp=[],bc=[],bi=[],foot=[]
   // Every board turns its front to the reader: the driver coming up to it, or with face the road beside it.
   const board=(s,y,h0,h1,w,cell,face=0)=>{track.at(s,y,p);const gy=track.ground(p.x,p.z),a=pos.length/3,to=-Math.sign(y),cx=face?p.tx*to:-p.tz,cz=face?p.tz*to:p.tx
    for(const [e,h] of [[-1,h0],[1,h0],[1,h1],[-1,h1]]){pos.push(p.x+cx*e*w/2,gy+h,p.z+cz*e*w/2);uv.push(e<0?cell[0]:cell[2],h===h0?cell[1]:cell[3]);foot.push(h,s,Math.sign(y))}
    idx.push(a,a+1,a+2,a,a+2,a+3)}
   const box=(x,y,z,tx,tz,sx,sy,sz,c)=>{const b=new T.BoxGeometry(sx,sy,sz),P=b.attributes.position,a=bp.length/3;tint.set(c)
    for(let i=0;i<P.count;i++){const u=P.getX(i),w=P.getZ(i);bp.push(x-tz*u+tx*w,y+P.getY(i)+sy/2,z+tx*u+tz*w);bc.push(tint.r,tint.g,tint.b)}for(const i of b.index.array)bi.push(a+i)}
   for(let k=0;k<count;k++){
    const i=first+k,s=i*STEP,b=track.bend[i%n]
    // Chevrons on the outside of tight bends.
    if(Math.abs(b)>.0135&&i%4===0){const side=-Math.sign(b);board(s,side*(track.rail(s,side)+.95),1.25,2.25,1.9,b>0?[.25,.5,.5,1]:[0,.5,.25,1],1)}
    if(i%50===25){const m=Math.floor(i/50)%16,side=hash(i,2)>.5?1:-1;board(s,side*(track.rail(s,side)+.45),1.05,1.65,.32,[.5+m%8*.0625,.75-Math.floor(m/8)*.25,.5625+m%8*.0625,1-Math.floor(m/8)*.25])}
    if(noise(s/260,33)>.70&&i%3===0){const side=hash(Math.floor(s/260),1)>.5?1:-1,m=Math.floor(s/36)%8;board(s,side*(track.rail(s,side)+.3),.06,.95,0,[0,0,0,0]);idx.length-=6
     // Banners hang on the rail, facing the road.
     const a=pos.length/3-4;for(let e=0;e<4;e++){const f=e===0||e===3?0:1;track.at(s+f*7,side*(track.rail(s+f*7,side)-.02),p);const h=e<2?.32:.95;pos.splice((a+e)*3,3,p.x,p.y+h,p.z);foot.splice((a+e)*3,2,h,s+f*7);const c=side>0?1-f:f;uv.splice((a+e)*2,2,(m%4+c)*.25,(e<2?0:.25)+(m<4?.25:0))}
     side>0?idx.push(a,a+2,a+1,a,a+3,a+2):idx.push(a,a+1,a+2,a,a+2,a+3)}
    if(i%190===95){const side=hutAt(i);track.at(s,side*(track.rail(s,side)+2.6),p);const y=track.ground(p.x,p.z)
     box(p.x,y-.4,p.z,p.tx,p.tz,1.9,2.5,2.2,'#c9c7be');box(p.x,y+2.1,p.z,p.tx,p.tz,2.3,.12,2.7,'#3a3f42');box(p.x-(-p.tz)*side*.96,y+.95,p.z-p.tx*side*.96,p.tx,p.tz,.05,.8,1.5,'#11161a');box(p.x-(-p.tz)*side*.97,y+.35,p.z-p.tx*side*.97,p.tx,p.tz,.05,.5,2.0,'#d9540e')}
   }
   if(idx.length)soft.push({mesh:add(geometry(pos,idx,{uv:[uv,2]}),signs,near),at:foot,slack:.35})
   if(bi.length)add(geometry(bp,bi,{color:[bc,3]}),props,near,true,true)}
  // Long grass at the foot of the rail and behind it.
  {const list=[]
   for(let k=0;k<count*4;k++)for(const side of [-1,1]){
    const s=(first+k/4)*STEP+hash(k,first)*1.3,y=side*(track.rail(s,side)+(hash(first,k+side)<.4?hash(k,side)*.5-.45:.3+hash(k+side,first)*2.6));track.at(s,y,p)
    if(track.pitAt(s,side)&&y>track.rail(s,1)+.2)continue
    if(noise(p.x*.05,p.z*.05)<.33)continue
    list.push([p.x,soil.ground(p.x,p.z)-.05,p.z,.22+.34*hash(p.x,p.z),7])
   }
   near.add(scatter(list,.55))}
  function scatter(list,cut){
   const b=card.clone(),m=new T.InstancedMesh(b,plants.mat,list.length)
   b.setAttribute('kind',new T.InstancedBufferAttribute(Float32Array.from(list,t=>t[4]),1))
   list.forEach(([x,y,z,h],i)=>{m.setMatrixAt(i,place.compose(pos3.set(x,y,z),turn.identity(),size3.set(h*1.5,h,h*1.5)));const v=.95+.5*hash(z,1);m.setColorAt(i,tint.setRGB(v*(1.0+.3*hash(x,2)),v,v*.72))})
   m.receiveShadow=true;m.computeBoundingSphere();return m
  }
  track.at((first+count/2)*STEP,0,p)
  chunks.push({g,near,rail,soft,x:p.x,z:p.z,first,count});group.add(g)
 }
 buildTerrain(track,land,group)
 const trees=buildTrees(track,soil,plants,card,group);dress(track,group)
 return {
  update(camera,range,time){
   BREEZE.value=time
   for(const c of chunks)for(const o of c.soft)if(o.moved){o.moved=false;const G=o.mesh.geometry;G.attributes.position.needsUpdate=true;if(G.attributes.lane)G.attributes.lane.needsUpdate=true;G.computeVertexNormals();G.computeBoundingSphere()}
   for(const c of chunks){const dx=c.x-camera.position.x,dz=c.z-camera.position.z,d=Math.sqrt(dx*dx+dz*dz);c.g.visible=d<range+200;c.near.visible=d<range*.45+140;c.rail.castShadow=d<230}
   for(const t of trees){const dx=t.x-camera.position.x,dz=t.z-camera.position.z,d=Math.sqrt(dx*dx+dz*dz);t.g.visible=d<range*1.9;t.g.castShadow=d<290}
  },
  density(share){for(const t of trees)t.g.count=Math.max(1,Math.round(t.count*share))},
  // Push the rail outward around s, to at least `depth` metres. It stays bent; past a metre the posts give way and it goes down with the fence.
  bendRail(s,side,depth,width=2.6){
   const L=track.length;s=((s%L)+L)%L
   for(const c of chunks){
    const from=c.first*STEP;if(s<from-9||s>from+c.count*STEP+9)continue
    for(const o of c.soft){
     const P=o.mesh.geometry.attributes.position,A=o.at,Q=o.slack?null:o.mesh.geometry.attributes.lane
     for(let i=0,k=0;i<P.count;i++,k+=3){
      if(A[k+2]!==side)continue
      const d=A[k+1]-s;if(d>width*2||d<-width*2)continue
      const give=Math.min(depth,1.7)*Math.exp(-((d/width)**2))-o.slack;if(give<.01)continue
      o.base||=P.array.slice();o.give||=new Float32Array(P.count);if(give<=o.give[i]+.01)continue
      o.give[i]=give;track.at(A[k+1],0,q);const h=A[k],B=o.base,tip=o.slack?1.45*smooth(0,1,give):0,push=o.slack?h*Math.sin(tip):give*(.62+.45*Math.min(1,h)),fall=o.slack?h*(1-Math.cos(tip)):h*(.22*Math.min(1,give)+.62*smooth(.8,1.6,give))
      // The beam leans back, sags and twists at the edge of the dent.
      P.setXYZ(i,B[k]-q.tz*side*push,B[k+1]-fall+(Q?.05*Math.sin(d*3.1+h*9)*Math.min(1,give):0),B[k+2]+q.tx*side*push);o.moved=true
      if(Q)Q.setZ(i,Math.max(Q.getZ(i),Math.min(1,give*2.4)*smooth(.35,.75,hash(Math.round(A[k+1]*2),Math.round(h*20)))))
     }
    }
    const o=c.soft.posts;if(o)o.list.forEach(([at,y,h,w],i)=>{
     const d=at-s;if(y*side<0||d>width*2||d<-width*2)return
     const give=Math.min(depth,1.7)*Math.exp(-((d/width)**2))-(h>2?.62:0);o.give||=new Float32Array(o.list.length);if(give<.03||give<=o.give[i]+.02)return
     o.give[i]=give;const ground=h>2,lean=h>2?1.45*smooth(0,1,give):Math.min(1.35,give*.95);track.at(at,y,q);const base=(ground?track.ground(q.x,q.z):q.y)-.06
     // It turns about its foot, away from the road.
     turn.setFromAxisAngle(size3.set(q.tx*side,0,q.tz*side),lean).multiply(upright.setFromAxisAngle(up,Math.atan2(q.tx,q.tz)))
     o.mesh.setMatrixAt(i,place.compose(pos3.set(q.x-q.tz*side*Math.sin(lean)*h/2,base+Math.cos(lean)*h/2,q.z+q.tx*side*Math.sin(lean)*h/2),turn,size3.set(w,h,w)));o.mesh.instanceMatrix.needsUpdate=true
    })
   }
  },
  // Straightens the rail within reach of s, for a replay that bends it again.
  mendRail(s,reach){
   for(const c of chunks){
    const from=c.first*STEP;if(s+reach<from||s-reach>from+c.count*STEP)continue
    for(const o of c.soft)if(o.base){o.mesh.geometry.attributes.position.array.set(o.base);o.give.fill(0);o.moved=true;const Q=o.mesh.geometry.attributes.lane;if(Q){for(let i=0;i<Q.count;i++)Q.setZ(i,0);Q.needsUpdate=true}}
    const o=c.soft.posts;if(o?.give){o.give.forEach((g,i)=>{if(!g)return;const [at,y,h,w]=o.list[i];track.at(at,y,q);turn.setFromAxisAngle(up,Math.atan2(q.tx,q.tz));o.mesh.setMatrixAt(i,place.compose(pos3.set(q.x,(h>2?track.ground(q.x,q.z):q.y)+h/2-.06,q.z),turn,size3.set(w,h,w)))});o.give.fill(0);o.mesh.instanceMatrix.needsUpdate=true}
   }
  }
 }
}

function buildTerrain(track,land,group){
 // Distant hills. The strip beside the road covers everything near the circuit.
 const pos=[],idx=[],wood=[],uv=[],w=track.nx
 for(let j=0;j<track.nz;j++)for(let i=0;i<w;i++){
  const x=track.ox+i*track.cell,z=track.oz+j*track.cell,d=track.nearest(x,z,84).d
  pos.push(x,track.dem(x,z)-(d<84?mix(7,.4,smooth(40,84,d)):.1),z);wood.push(wooded(x,z),99,0,99);uv.push(x*.3,z*.3)
  if(i<w-1&&j<track.nz-1){const a=j*w+i;idx.push(a,a+w,a+1,a+1,a+w,a+w+1)}
 }
 group.add(new T.Mesh(geometry(pos,idx,{wood:[wood,4],uv:[uv,2]}),land))
}

function buildTrees(track,soil,plants,card,group){
 const cells=new Map(),size=256,posts=Array.from({length:Math.floor(track.length/GAP)},(_,k)=>postAt(track,k,{})),p={}
 // kind: 0-2 fir, 3 birch, 4-5 beech, 6 bush. r decides which plants the lower settings leave out.
 const hut=(s,side)=>{const i=Math.floor(s/STEP/190)*190+95;return Math.abs(s-i*STEP)<5&&hutAt(i)===side}
 const put=(x,z,kind,h,wide,r)=>{
  const k=Math.floor(x/size)*4096+Math.floor(z/size);if(!cells.has(k))cells.set(k,[])
  cells.get(k).push({x,z,y:soil.ground(x,z)-h*.03-.1,h,w:h*wide,kind,r})
 }
 const species=(x,z,i)=>{const fir=noise(x/140+5,z/140)>.52,r=hash(x*1.3,z+i);return fir?(r<.86?Math.floor(r/.287):4):(r<.42?4:r<.80?5:r<.92?3:0)}
 const WIDE=[.50,.46,.50,.62,.86,.86,1.25]
 // Rows beside the road, from the rail: hedge, forest edge, then deeper trees.
 const rows=[[1.6,1.5,2.3,1],[2.7,2.2,4.1,0],[8.2,4,5.6,0],[14.5,6,7.4,0],[24,8,10,0],[36,11,13.5,0],[50,10,17,0]]
 rows.forEach(([from,depth,gap,bush],row)=>{
  for(let s=0;s<track.length;s+=gap)for(const side of [-1,1]){
   const at=s+hash(s,row)*gap,past=from+hash(row,s+side)*depth,w=woods(at,side),r=hash(s*1.7,side+row)
   if(past<10.5&&track.pitAt(at,side,3))continue
   if(r>(row>4?w*.9:w)*.98+(row===1?.035:.012))continue
   track.at(at,side*(past+track.rail(at,side)),p)
   const kind=bush?6:species(p.x,p.z,row),shrub=bush||row===1&&hash(p.z,p.x)<.45,tall=(11+hash(p.z,p.x)*10)*(kind===3?.8:1)
   // The low branches of a fir end behind the rail.
   if(!shrub&&kind<3&&past<tall*WIDE[kind]/2+.4)track.at(at,side*(tall*WIDE[kind]/2+.4+track.rail(at,side)),p)
   const q=track.nearest(p.x,p.z,90)
   if(q.past<from-.8||row<2&&hut(at,side)||posts.some(c=>(c.x-p.x)**2+(c.z-p.z)**2<90))continue   // another part of the circuit, or a camera
   if(bush)put(p.x,p.z,6,1.3+2.6*hash(p.x,p.z)**1.6,WIDE[6],hash(p.x,p.z+7)*.7)
   else put(p.x,p.z,shrub?6:kind,shrub?3+3*hash(p.x,4):tall,shrub?.95:WIDE[kind],hash(p.x,p.z+7))
  }
 })
 // Forest over the hills.
 const x1=track.ox+(track.nx-1)*track.cell,z1=track.oz+(track.nz-1)*track.cell
 for(let gx=track.ox;gx<x1;gx+=19)for(let gz=track.oz;gz<z1;gz+=19){
  const x=gx+hash(gx,gz)*17,z=gz+hash(gz,gx)*17;if(hash(x*.37,z*.71)>wooded(x,z)*.94||track.nearest(x,z,90).d<=72)continue
  const kind=species(x,z,9);put(x,z,kind,13+hash(z,x)*9,WIDE[kind]*1.45,hash(x,z+7))
 }
 const m=new T.Matrix4(),q=new T.Quaternion(),up=new T.Vector3(0,1,0),col=new T.Color(),at=new T.Vector3(),big=new T.Vector3(),list=[]
 for(const trees of cells.values()){
  trees.sort((a,b)=>a.r-b.r)
  const g=card.clone(),mesh=new T.InstancedMesh(g,plants.mat,trees.length)
  g.setAttribute('kind',new T.InstancedBufferAttribute(Float32Array.from(trees,t=>t.kind),1))
  let sx=0,sz=0
  trees.forEach((t,i)=>{
   mesh.setMatrixAt(i,m.compose(at.set(t.x,t.y,t.z),q,big.set(t.w,t.h,t.w)))
   const v=.80+.42*hash(t.x,1),warm=hash(t.z,2);mesh.setColorAt(i,col.setRGB(v*(.86+.34*warm),v,v*(1.05-.25*warm)));sx+=t.x;sz+=t.z
  })
  mesh.castShadow=true;mesh.customDepthMaterial=plants.depth;mesh.computeBoundingSphere()
  list.push({g:mesh,x:sx/trees.length,z:sz/trees.length,count:trees.length});group.add(mesh)
 }
 return list
}

function dress(track,group){
 // Start line and gantries.
 const line=hazy(new T.MeshStandardMaterial({roughness:.7,transparent:true,polygonOffset:true,polygonOffsetFactor:-2,depthWrite:false,map:lettering((c,w,h)=>{for(let i=0;i<24;i++)for(let j=0;j<4;j++){c.fillStyle=(i+j)%2?'#d9d9d4':'#17181a';c.fillRect(i*w/24,j*h/4,w/24,h/4)}},768,64)}))
 const pos=[],uv=[],p={};for(const k of [0,1])for(const e of [0,1]){track.at(k*1.8,(e*2-1)*(track.half(k*1.8)-.4),p);pos.push(p.x,p.y+.045,p.z);uv.push(e,k)}
 const start=new T.Mesh(geometry(pos,[0,1,2,1,3,2],{uv:[uv,2]}),line);start.receiveShadow=true;group.add(start)
 const dark=hazy(new T.MeshStandardMaterial({color:'#23272b',metalness:.6,roughness:.5})),q={}
 const banner=text=>hazy(new T.MeshStandardMaterial({roughness:.6,map:lettering((c,w,h)=>{c.fillStyle='#0b3fd1';c.fillRect(0,0,w,h);c.fillStyle='#fff'
  c.font='italic 800 84px Saira,Arial';c.textAlign='center';c.textBaseline='middle';c.fillText(text,w/2,h/2+5)},1024,128)}))
 for(const [s,text] of [[3,'SLIPSTREAM  /  NORDSCHLEIFE'],[9000,'BERGWERK'],[18700,'DÖTTINGER HÖHE']]){
  const right=track.rail(s,1)+.9,left=track.rail(s,-1)+.9;track.at(s,(right-left)/2,q);const g=new T.Group();g.position.set(q.x,q.y,q.z);g.rotation.y=Math.atan2(q.tx,q.tz)
  for(const x of [-(left+right)/2,(left+right)/2]){const leg=new T.Mesh(new T.BoxGeometry(.4,7.4,.4),dark);leg.position.set(x,3.7,0);leg.castShadow=true;g.add(leg)}
  const beam=new T.Mesh(new T.BoxGeometry(left+right+.4,1.5,.5),[dark,dark,dark,dark,banner(text),banner(text)]);beam.position.y=6.7;beam.castShadow=true;g.add(beam)
  group.add(g)
 }
}
