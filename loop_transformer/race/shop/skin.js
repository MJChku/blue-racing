// How the solid shapes of the workshop look: one material that reads colour and finish from every corner, the faces of the room, and the paper on the walls.
import * as T from '../assets/three.js'
import {FACES,SHEET,PAPERS,LED} from './room.js'
export const BRIGHT=8                                      // the light that a full byte stands for, see tools/light_shop.py
const std=o=>new T.MeshStandardMaterial(o)
// Lamps are seen where they hang: the picture of the surroundings was taken in the middle of the room, so a ray is followed to the walls first.
const NEAR=T.ShaderChunk.envmap_physical_pars_fragment.replace('vec4 envMapColor = textureCubeUV( envMap, envMapRotation * reflectVec, roughness );',`
 vec3 here=cameraPosition+inverseTransformDirection(-vViewPosition,viewMatrix),lo=(vec3(-7.5,0.,-6.)-here)/reflectVec,hi=(vec3(7.5,4.6,6.)-here)/reflectVec,far_=max(lo,hi);
 float reach=min(far_.x,min(far_.y,far_.z));vec3 seen=normalize(here+reflectVec*max(reach,.01)-vec3(0.,1.5,0.));
 vec4 envMapColor=textureCubeUV(envMap,envMapRotation*seen,roughness);`)
// `lit`: the light at each corner was worked out before; otherwise it comes from the surroundings.
function dress(m,{lit=false,map=false}={}){
 const maps=T.ShaderChunk.lights_fragment_maps.replace('iblIrradiance += getIBLIrradiance( geometryNormal );',lit?'irradiance=vec3(vLit*vLit*'+BRIGHT.toFixed(1)+');':map?'':'iblIrradiance+=getIBLIrradiance(geometryNormal);')
 m.onBeforeCompile=s=>{
  s.uniforms.wear={value:m.userData.wear}
  if(!map){
   s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nattribute vec4 tint;attribute vec4 look;'+(lit?'attribute float lit;varying float vLit;':'')+'varying vec3 vTint;varying vec4 vLook;varying vec3 vSpot;varying vec3 vFace;')
    .replace('#include <begin_vertex>','#include <begin_vertex>\nvTint=tint.rgb*(tint.rgb*(tint.rgb*.305306011+.682171111)+.012522878);vLook=look;vSpot=position;vFace=normal;'+(lit?'vLit=lit;':''))
   s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\nuniform sampler2D wear;varying vec3 vTint;varying vec4 vLook;varying vec3 vSpot;varying vec3 vFace;'+(lit?'varying float vLit;':''))
    .replace('#include <color_fragment>',`vec3 side=abs(vFace);vec2 on=side.x>side.y&&side.x>side.z?vSpot.zy:side.y>side.z?vSpot.xz:vSpot.xy;
     float used=texture2D(wear,on*${lit?'.9':'5.'}).r-.5,fine=texture2D(wear,on.yx*${lit?'5.':'19.'}).r-.5;${lit?`
     // Wood has a grain along the room, a mat has ribs.
     if(vLook.w>.25&&vLook.w<.4){float g=texture2D(wear,vSpot.xz*vec2(.32,5.)+vSpot.y*.7).r-.5,h=texture2D(wear,vSpot.zx*vec2(1.7,.11)).r-.5;used=g*1.1+h*.8;fine=texture2D(wear,vSpot.xz*vec2(.9,17.)).r-.5;}
     if(vLook.w>.1&&vLook.w<.2&&side.y>.5){float w=vSpot.x*78.5,e=fwidth(w);fine+=sin(w)*.55*clamp(1.-e*.45,0.,1.);}`:''}
     diffuseColor.rgb*=vTint*(1.+vLook.z*(used*.5+fine*.35));`)
    .replace('#include <roughnessmap_fragment>','float roughnessFactor=clamp(vLook.y+vLook.z*(used*.55+fine*.35)*(.35+vLook.y),.05,1.);').replace('#include <metalnessmap_fragment>','float metalnessFactor=vLook.x;')
    .replace('#include <emissivemap_fragment>',`totalEmissiveRadiance=vTint*step(.5,vLook.w)*${LED.toFixed(1)}*(vTint.r<.8?.040*mix(vec3(.62,.68,.66),vec3(.88,1.,1.14),smoothstep(1.1,1.9,vSpot.y)):vec3(1.));`)
  }
  s.fragmentShader=s.fragmentShader.replace('#include <envmap_physical_pars_fragment>',NEAR).replace('#include <lights_fragment_maps>',maps+(lit?'\n radiance*=clamp(vLit*vLit*'+(BRIGHT*.55).toFixed(2)+',.06,1.);':map?'\n#ifdef USE_LIGHTMAP\n radiance*=clamp(lightMapIrradiance.g*.45,.08,1.);\n#endif':''))
 }
 m.customProgramCacheKey=()=>'shop'+lit+map;return m}
// ---------- gloves and clothes. The weave is worked out for the spot; seams, folds and pads come from a drawn sheet, see glove_sheet and the sleeve in hand.js.
const FABRIC=`
 uniform sampler2D wear,sheet;varying vec3 vTint;varying vec4 vLook;varying vec3 vSpot;varying vec3 vFace;
 float fade(float w){return clamp(1.3-fwidth(w)*.55,0.,1.);}
 // Height of the surface in metres, and how deep the spot lies between the threads.
 vec2 twill(vec2 on){float w=(on.x*.8+on.y*.6)*5200.,t=(on.x-on.y)*5600.,k=fade(w);return vec2(sin(w)*.00005*k,(sin(w)*.5+.25*sin(t))*k);}
 vec2 knit(vec2 on){float a=on.x*5600.,b=on.y*4300.,k=min(fade(a),fade(b)),v=sin(a)*.6+.5*sin(b+2.2*abs(sin(a*.5)));return vec2(v*.00006*k,v*k);}`
const worn=(m,wear,sheet,colour,key,extra='')=>{m.onBeforeCompile=s=>{
  Object.assign(s.uniforms,{wear:{value:wear},sheet:{value:sheet}})
  s.vertexShader=s.vertexShader.replace('#include <common>','#include <common>\nattribute vec4 tint;attribute vec4 look;varying vec3 vTint;varying vec4 vLook;varying vec3 vSpot;varying vec3 vFace;'+extra).replace('#include <begin_vertex>','#include <begin_vertex>\nvTint=tint.rgb*(tint.rgb*(tint.rgb*.305306011+.682171111)+.012522878);vLook=look;vSpot=position;vFace=normal;'+(extra?'vPlace=place;':''))
  s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\n'+FABRIC+extra.replace('attribute vec2 place;','')).replace('#include <color_fragment>',`vec3 side=abs(vFace);vec2 on=side.x>side.y&&side.x>side.z?vSpot.zy:side.y>side.z?vSpot.xz:vSpot.xy;float used=texture2D(wear,on*4.).r-.5;vec2 thread=vec2(0.),fold=vec2(0.);float rough=.9;${colour}`)
   .replace('#include <roughnessmap_fragment>','float roughnessFactor=clamp(rough,.2,1.);').replace('#include <metalnessmap_fragment>','float metalnessFactor=0.;')
   .replace('#include <normal_fragment_maps>','{vec3 px=dFdx(-vViewPosition),py=dFdy(-vViewPosition),r1=cross(py,normal),r2=cross(normal,px);float det=dot(px,r1);vec2 dh=fold+vec2(dFdx(thread.x),dFdy(thread.x));normal=normalize(abs(det)*normal-sign(det)*(dh.x*r1+dh.y*r2));}')
   .replace('#include <envmap_physical_pars_fragment>',NEAR)}
 m.customProgramCacheKey=()=>key;return m}
export const SHEETS=[[-.098,-.122],[.216,.288]]               // corner and size of the drawn glove, m
// Back of heathered cloth with rubber over the knuckles, palm of black leather, a strap round the wrist.
// The look of the driver: fireproof knit in one colour, palm of suede, no rubber. Colours as #rrggbb.
const glsl=c=>'vec3('+new T.Color(c).toArray().map(x=>x.toFixed(4)).join()+')'
export const gloves=(wear,sheet,{look='work',cloth='#15171b',palm='#7b1a18'}={})=>{const race=look==='race';return worn(std({roughness:.8}),wear,sheet,`
  vec2 uv=(vSpot.xy-vec2(${SHEETS[0]}))/vec2(${SHEETS[1]})*vec2(.5,1.),gx=dFdx(uv),gy=dFdy(uv);if(vFace.z>0.)uv.x+=.5;
  vec4 s=textureGrad(sheet,uv,gx,gy);float turned=smoothstep(.12,.45,abs(vFace.z));fold=vec2(textureGrad(sheet,uv+gx,gx,gy).r-s.r,textureGrad(sheet,uv+gy,gx,gy).r-s.r)*.0024*turned;
  float edge=(vLook.x*255.-128.)*6e-5+used*.0003,w=max(fwidth(edge),2e-5),dip=smoothstep(-.5,.5,edge/w),grain=texture2D(wear,on*34.).r-.5,pad=s.g*turned*(1.-dip),strap=smoothstep(-.0945,-.0938,vSpot.y)*smoothstep(-.0672,-.0679,vSpot.y);
  vec2 k=knit(on),t=vec2(sin((vSpot.y+vSpot.x*.2)*4200.)*.00005,sin(vSpot.y*4200.))*fade(vSpot.y*4200.);
  thread=mix(k,vec2(grain*.00016*fade(on.x*2900.),grain*.4),dip);thread=mix(thread,vec2(grain*.00003,0.),pad);thread=mix(thread,t,strap);
  // The edge of the leather is turned in and sewn.
  float seam=edge-.0013,run=(vSpot.y+vSpot.x*.7)*2300.,stitch=smoothstep(.00042,.00020,abs(seam))*smoothstep(-.2,.35,sin(run))*fade(run)*(1.-strap);thread.x+=.00030*smoothstep(0.,.0008,edge)+.00022*stitch;
  ${race?'pad=0.;':''}float heather=(texture2D(wear,on*vec2(61.,23.)).r-.5)*${race?'.12':'.5'};vec3 cloth_=${race?glsl(cloth):'vec3(.034,.052,.088)'}*(1.+k.y*.30+heather+used*.35),skin_=${race?glsl(palm):'vec3(.0165,.0170,.0180)'}*(1.+grain*.7+used*.9),rubber=vec3(.020,.022,.026);
  vec3 c=mix(cloth_,skin_,dip);c=mix(c,rubber,pad);c=mix(c,vec3(.016,.017,.019)*(1.+t.y*.35),strap);c=mix(c,vec3(.085,.10,.125),stitch*.8);diffuseColor.rgb=c*mix(1.,s.b*2.,turned);
  rough=mix(.92,.58+grain*.35+used*.3-.10*(s.b-.5),dip);rough=mix(rough,.68+used*.3,pad);rough=mix(rough,.8,strap);`,race?'glove '+cloth+palm:'glove')}
// Work clothes: twill with sewn hems. `place` is round the limb (0 to 1) and metres from the hem; `cuff` the width of the band.
const SEW=`
  #define SEW(d,along) (smoothstep(.00050,.00022,abs(d))*smoothstep(-.3,.3,sin((along)*2100.))*fade((along)*2100.))
  #define RIM(d) (smoothstep(.0009+fwidth(d),.0,abs(d))*min(1.,.0016/(.0009+fwidth(d))))
`
export const twill=(wear,{round=.36,cuff=.030,key='sleeve',snap=true,more=''}={})=>worn(std({roughness:.9,side:T.DoubleSide}),wear,null,`
  vec2 at=vec2(vPlace.x*${round.toFixed(3)},vPlace.y);thread=twill(at);${SEW}
  float felled=at.x-${(round*.62).toFixed(4)},band=at.y-${cuff.toFixed(4)},on_=step(at.y,${cuff.toFixed(4)});
  float sew=max(max(SEW(at.y-.0024,at.x),SEW(band+.0024,at.x)),max(SEW(felled-.0012,at.y),SEW(felled-.0074,at.y))*(1.-on_)),line=max(RIM(band),max(smoothstep(.0008,.0,abs(felled)),smoothstep(.0008,.0,abs(at.x-${(round*.30).toFixed(4)}))*on_*${snap?'1.':'0.'}));
  float knob=length(at-vec2(${(round*.325).toFixed(4)},${(cuff/2).toFixed(4)})),button=smoothstep(.0062,.0058,knob)*${snap?'1.':'0.'};vec3 base=vTint;float extra=0.;${more}
  thread.x+=extra+.0005*smoothstep(-.0004,.0004,-band)+.0004*smoothstep(-.0004,.0008,felled)*smoothstep(.0092,.0082,felled)*(1.-on_)+.0002*sew-.0003*line+button*(.0012-.0005*smoothstep(.0030,.0036,knob)*smoothstep(.0050,.0044,knob));
  float soil=texture2D(wear,at*2.3).r-.5;vec3 c=base*(1.+thread.y*.26*(1.-button)+used*.30+soil*.5)*(1.-.45*line);c=mix(c,vTint*3.2+.02,sew*.8);diffuseColor.rgb=mix(c,vec3(.012,.013,.016),button);
  rough=mix(.88+used*.2,.35,button);`,key,'attribute vec2 place;varying vec2 vPlace;')
// Trouser legs: a pad pocket of stronger cloth over the knee, open at its lower end, and a pocket for a rule on the outside.
export const trousers=wear=>twill(wear,{round:.56,cuff:.020,key:'leg',snap:false,more:`
  {vec2 d=abs(at-vec2(.280,.415))-vec2(.078,.125);float in_=max(d.x,d.y),pad=smoothstep(.0006,-.0006,in_);base=mix(base,vec3(.0125,.0145,.0180),pad);sew=mix(sew,max(SEW(in_+.004,d.x>d.y?at.y:at.x),SEW(at.y-.415,at.x)),pad);line=max(line,RIM(in_));extra+=.0009*pad;}
  {vec2 d=abs(at-vec2(.115,.600))-vec2(.036,.085);float in_=max(d.x,d.y),pad=smoothstep(.0006,-.0006,in_);sew=mix(sew,max(SEW(in_+.0022,d.x>d.y?at.y:at.x),0.),pad);line=max(line,max(RIM(in_),RIM(at.y-.655)*pad));extra+=.0006*pad;}`})
// The body of the overalls, drawn from where a spot lies on the standing man: yoke, zip under a flap, waistband, pockets. The shirt is seen at the neck.
export const overalls=wear=>worn(std({roughness:.9,side:T.DoubleSide}),wear,null,`${SEW}
  thread=twill(on);float x=abs(vSpot.x),y=vSpot.y,z=vSpot.z,front=step(0.,z),shirt=vLook.y>.03?0.:smoothstep(.0006,.0,length(vec2(x/1.02,z+.026+.25*(y-1.48)))-mix(.0590,.0662,smoothstep(.0,.035,z)))*step(1.41,y),sew=0.,line=0.,up=0.;vec3 navy=vec3(.0144,.0273,.0545),grey=vec3(.275,.301,.328),base=navy;
  float yoke=y-mix(front>.5?1.372+.16*x:1.350,1.325,smoothstep(.140,.185,x)),above=smoothstep(-.0006,.0006,yoke);base=mix(base,vec3(.0140,.0410,.1450),above);line=max(line,RIM(yoke));sew=max(sew,max(SEW(yoke-.0022,x),SEW(yoke-.0085,x)));up+=.0005*above;
  float waist=abs(y-1.045)-.0205;sew=max(sew,max(SEW(waist+.0025,vSpot.x+z),SEW(waist+.0190,vSpot.x+z)));line=max(line,RIM(waist));up+=.0004*smoothstep(.0005,-.0005,waist);
  float fly=vSpot.x-.0160,flap=smoothstep(.0005,-.0005,abs(vSpot.x)-.0160)*front*step(.93,y)*step(z*8.,8.);line=max(line,RIM(fly)*front*step(.93,y));sew=max(sew,SEW(fly+.0030,y)*front*step(.93,y));up+=.0008*flap;
  {vec2 d=abs(vec2(x,y)-vec2(.0930,1.292))-vec2(.0470,.0560);float in_=max(d.x,d.y),pad=smoothstep(.0006,-.0006,in_)*front,lid=y-1.322;sew=mix(sew,max(SEW(in_+.0022,d.x>d.y?y:x),SEW(lid-.0025,x)),pad);line=max(line,max(RIM(in_)*front,RIM(lid)*pad));up+=(.0006+.0008*smoothstep(-.0005,.0005,lid))*pad;}
  {vec2 d=abs(vec2(x,y)-vec2(.0860,.922))-vec2(.0500,.0580);float in_=max(d.x,d.y+max(0.,abs(x-.086)-.02)*.35),pad=smoothstep(.0006,-.0006,in_)*(1.-front);sew=mix(sew,max(SEW(in_+.0022,d.x>d.y?y:x),SEW(y-.962,x)),pad);line=max(line,RIM(in_)*(1.-front));up+=.0006*pad;}
  {float in_=(x-.105)*.83+(y-.965)*.55,at_=step(.905,y)*step(y,1.022)*front;line=max(line,RIM(in_)*at_);sew=max(sew,max(SEW(in_-.0024,y),SEW(in_-.0080,y))*at_);}
  sew=max(sew,SEW(vSpot.x-.0014,y)*(1.-front)*step(y,1.02));line=max(line,RIM(vSpot.x)*(1.-front)*step(y,1.02));
  float knob=min(length(vec2(x-.093,y-1.332)),9.),button=smoothstep(.0062,.0056,knob)*front;thread.x+=up+.0002*sew-.0003*line+button*.0010;
  float soil=texture2D(wear,on*2.3).r-.5,worn_=smoothstep(.62,.80,texture2D(wear,on*.9).r)*.25;vec3 c=base*(1.+thread.y*.26*(1.-button)+used*.30+soil*.5)*(1.-.45*line);c=mix(c,navy*3.2+.02,sew*.8);c=mix(c,vec3(.012,.013,.016),button);
  vec2 kn=knit(on);c=mix(c,grey*(1.+kn.y*.12+used*.1),shirt);thread=mix(thread,kn*.6,shirt);diffuseColor.rgb=c*(1.-worn_*(1.-shirt));rough=mix(.88+used*.2,.35,button);`,'overalls')
// Skin, hair and cap: hairline, brows, lips and iris are drawn at the spot and not at the corners. `tint.a` is the shine.
export const face=wear=>worn(std({roughness:.55}),wear,null,`${SEW}
  #define SEW_(b) SEW(b,vSpot.x+vSpot.z)
  #define E(a) smoothstep(0.,1.,a)
  #define B(a) exp(-(a)*(a))
  float shine=vLook.y,x=abs(vSpot.x),y=vSpot.y+.020,z=vSpot.z;vec3 c=vTint;rough=1.-shine*.9;
  bool frame=shine>.6&&shine<.75,eye=shine>.9,peak=shine<.31;
  // Next to the cap the colour of a corner may not run into the skin.
  if(!peak)c=mix(c,vec3(.584,.309,.181),smoothstep(.36,.46,vTint.b/max(vTint.r,.001)));if(eye||frame)c=vTint;
  if(eye){vec2 q=vec2(x-.0330,y-1.6600);float d=length(q),a=atan(q.y,q.x);vec3 iris=mix(vec3(.10,.055,.025),vec3(.22,.13,.06),smoothstep(.0025,.0050,d)*(.6+.4*sin(a*31.)));
   c=mix(iris,vec3(.70,.66,.62),smoothstep(.0053,.0060,d));c=mix(c,vec3(.03,.02,.015),B((d-.0053)/.0006)*.8);c=mix(vec3(.004),c,smoothstep(.0019,.0024,d));c*=1.-.55*smoothstep(.0035,.0080,abs(q.y));rough=.12;}
  else if(!frame){float cap=smoothstep(-.0002,.0003,y-1.700-.10*(z+.01));if(peak)cap=1.;
   float edge=1.655+.055*E((z-.012)/.03)+.022*E((.010-z)/.02)*E((.034-abs(z+.006))/.012)-.075*E((-.050-z)/.03)-.016*B((z-.020)/.007),strand=texture2D(wear,vec2(z*9.+y*3.,y*60.)).r-.5+.5*(texture2D(wear,vec2(z*31.,y*190.)).r-.5);
   float hair=E((y-edge+strand*.007)/.006+.5)*E((.0790-x)/.002+.5)*step(z,.075);
   float bow=1.5932-.010*E(1.-x/.010)*.12+x*x*6.0,mouth=E((.0265-x)/.004)*step(.055,z),lip=mouth*E((.0060*(1.-.6*x/.027)-abs(y-bow+.0006))/.0018),gap=mouth*B((y-bow)/.0009);
   float brow=B((y-1.6815-.10*(.032-abs(x-.032)))/.0032)*E((.0195-abs(x-.0325))/.006)*step(.045,z)*(.75+strand),hairs=texture2D(wear,vec2(vSpot.x+z*.7,y)*13.).r,beard=(.20+.42*smoothstep(.46,.66,hairs))*max(E((1.606-y+x*.35)/.016),.8*B((y-1.6060)/.0050)*E((.026-x)/.006))*E((y-1.530)/.02)*E((z+.018)*26.)*(1.-.9*B((y-1.5935)/.0055)*E((.026-x)/.004));
   // Skin is not one colour: redder on nose, cheeks and ears, paler on the brow, pores, freckles, a beard two days old and dark nostrils.
   float flush=.8*B((x-.041)/.017)*B((y-1.632)/.017)*step(.03,z)+.9*B(x/.019)*B((y-1.630)/.013)*step(.085,z),pore=.5*(texture2D(wear,on*7.).r+texture2D(wear,on*2.6).r)-.5,spot=smoothstep(.70,.86,texture2D(wear,on*3.1+.37).r)*B((y-1.640)/.024)*step(.03,z);
   c*=mix(vec3(1.),vec3(1.10,.80,.76),flush*.42);c*=1.+pore*.20+.045*B((y-1.700)/.02);c*=1.-.16*spot;
   c*=1.-.62*B((x-.0066)/.0030)*B((y-1.6205)/.0028)*step(.082,z);
   c*=1.-.22*B((x-.0205)/.006)*B((y-1.6600)/.008)*step(.055,z)-.16*B((y-1.6480)/.004)*B((x-.031)/.013)*step(.055,z);
   c=mix(c,vec3(.30,.105,.080),lip*.62);c=mix(c,vec3(.09,.030,.022),gap*.8);c=mix(c,vec3(.060,.045,.040),beard);c*=1.+used*.16;
   c*=1.-.35*B((y-1.6700)/.0022)*E((.0150-abs(x-.0325))/.004)*step(.05,z);
   c=mix(c,vec3(.040,.024,.015)*(1.+strand*1.6),max(hair,clamp(brow,0.,1.)*.85));rough=mix(rough+used*.15+pore*.16-.10*flush,.62,hair);
   float grain=texture2D(wear,on*15.).r-.5;thread.x+=(grain*.00026+pore*.00040*(1.-lip)-spot*.00006+(.5-abs(fract(x*620.)-.5))*.00016*lip)*(1.-hair)*fade(on.x*2900.)+strand*.0005*hair;
   if(cap>0.){float a=atan(vSpot.x,vSpot.z+.014)*.95493,s=abs(fract(a+.5)-.5)*.0905,band=y-1.7185-.10*(z+.01);vec3 blue=vec3(.0140,.0480,.2100)*(1.+used*.35);float w=twill(on).y;blue*=1.+w*.2;if(!peak){float l=RIM(s*.9)*step(0.,band);blue*=1.-.5*l;blue=mix(blue,vec3(.10,.18,.42),SEW_(band)*.7);}
    c=mix(c,blue,cap);rough=mix(rough,.85,cap);thread=mix(thread,twill(on),cap);}}
  diffuseColor.rgb=c;`,'face')
// A clear lens takes away almost nothing and gives back what shines in it: its light is added at full strength, however thin the pane is.
export const pane=()=>{const m=std({color:'#c8d6dc',roughness:.03,metalness:0,transparent:true,opacity:.05,depthWrite:false,premultipliedAlpha:true});
 m.onBeforeCompile=s=>{s.fragmentShader=s.fragmentShader.replace('#include <opaque_fragment>','gl_FragColor=vec4(totalSpecular*1.4+totalDiffuse*diffuseColor.a,diffuseColor.a);').replace('#include <premultiplied_alpha_fragment>','')};m.customProgramCacheKey=()=>'pane';return m}

// The sheet of the glove: red is height (.5 level, 2.4 mm from black to white), green rubber, blue light and dirt. Left the back, right the palm, both seen along z.
export function glove_sheet(made,fingers,fine=true){
 const D=fine?3700:2000,[lo,size]=SHEETS,w=Math.round(size[0]*D),h=Math.round(size[1]*D),W=w*2,sheets=['#808080','#000','#808080'].map(c=>{const e=document.createElement('canvas');e.width=W;e.height=h;const g=e.getContext('2d',{willReadFrequently:true});g.fillStyle=c;g.fillRect(0,0,W,h);g.lineCap=g.lineJoin='round';return g})
 const [H,R,S]=sheets;let side=0;const X=p=>[(p[0]-lo[0])*D+side*w,h-(p[1]-lo[1])*D]
 const path=(g,l,closed)=>{g.beginPath();l.forEach((p,i)=>{const [x,y]=X(p);if(!i)g.moveTo(x,y);else if(p.length>3){const a=X([p[2],p[3]]);g.quadraticCurveTo(a[0],a[1],x,y)}else g.lineTo(x,y)});if(closed)g.closePath()}
 // A soft line: `up` millimetres high in its middle; `dark` below 0 lies in shade.
 const line=(l,wide,up,dark=0)=>{for(const [g,v] of [[H,up/1.2],[S,dark]]){if(!v)continue;g.strokeStyle=v>0?'#fff':'#000';const n=5;for(let i=0;i<n;i++){g.globalAlpha=Math.min(1,Math.abs(v)/n*1.25);g.lineWidth=wide*1e-3*D*(1-i/n)*1.5;path(g,l);g.stroke()}g.globalAlpha=1}}
 const stitches=(l)=>{line(l,1.1,-.10,-.22);H.setLineDash([.0019*D,.0013*D]);S.setLineDash([.0019*D,.0013*D]);line(l,.55,.24,.30);H.setLineDash([]);S.setLineDash([])}
 const seam=(l,off=.0016)=>{line(l,.8,-.30,-.40);const o=l.map(p=>p.length>3?[p[0]+off,p[1],p[2]+off,p[3]]:[p[0]+off,p[1]]);stitches(o)}
 const pad=(l,up)=>{const n=5;for(let i=0;i<n;i++){H.globalAlpha=up/1.2/n*1.3;H.fillStyle=H.strokeStyle='#fff';path(H,l,1);H.lineWidth=.0011*D*(1-i/n);H.stroke();H.fill()}H.globalAlpha=1;R.fillStyle=R.strokeStyle='#fff';path(R,l,1);R.lineWidth=.0004*D;R.stroke();R.fill();line([...l,l[0]],.7,-.12,-.25)}
 let q=7;const rnd=()=>(q=q*16807%2147483647)/2147483647
 // A place on finger k: along its bone j from its joint, and to the side.
 const on=(k,j,s,a)=>{const {p,d}=made[k],u=d[j][0],l=Math.hypot(u[0],u[1]),n=[u[1]/l,-u[0]/l];return [p[j][0]+u[0]*s+n[0]*a,p[j][1]+u[1]*s+n[1]*a]}
 const across=(k,j,s,half,sag,wide,up,dark)=>{const a=on(k,j,s,-half),b=on(k,j,s,half),m=on(k,j,s+sag,0);line([a,[b[0],b[1],m[0],m[1]]],wide,up,dark)}
 const oval=(k,j,s0,s1,a0,a1)=>{const l=[],n=22;for(let i=0;i<n;i++){const t=i/n*2*Math.PI,c=Math.cos(t),s=Math.sin(t),e=.62,x=Math.sign(c)*Math.abs(c)**e,y=Math.sign(s)*Math.abs(s)**e,m=(s0+s1)/2+(s1-s0)/2*x;l.push(on(k,j,m,(a0+(a1-a0)*(x+1)/2)*y))}return l}
 // ----- back
 side=0
 for(let k=0;k<5;k++){const [,l,r]=fingers[k]
  // Cloth bunches over the joints of a finger that is nearly straight, and is pulled tight between them.
  for(const j of [1,2])for(let i=-2;i<=2;i++)across(k,j,i*.0024+(rnd()-.5)*.001,r*(.95-.1*Math.abs(i)),(rnd()-.5)*.003,1.5,-.30+.04*Math.abs(i),-.20)
  for(let i=0;i<4;i++){const j=i%2,s=l[j]*(.25+.5*rnd()),z=(rnd()-.5)*.008;line([on(k,j,s,-r*.9),[...on(k,j,s+z,r*.8),...on(k,j,s+z*2,0)]],2.4,-.14,-.06)}
  if(k){pad(oval(k,0,.0165,l[0]-.0075,.0052,.0046),.55);for(const s of [.4,.6])across(k,0,.0165+(l[0]-.024)*s,.0040,0,.9,-.30,-.25);pad(oval(k,1,.0062,l[1]-.0055,.0043,.0038),.42)}else pad(oval(0,1,.0075,l[1]-.007,.0055,.0048),.5)
  for(const a of [-1,1])line([0,1,2].flatMap(j=>[on(k,j,j?0:.012,a*r*.80),on(k,j,l[j]*.96,a*r*.76)]),.7,-.22,-.24)}      // seams along the sides
 for(let k=1;k<5;k++)pad(oval(k,0,-.0125,.0085,.0078,.0066),.8)                                // the guard over the knuckles
 for(let k=1;k<5;k++)for(const s of [-.006,-.001,.004])across(k,0,s,.0052,.001,1.0,-.35,-.25)
 for(const [x,b] of [[.0205,.012],[-.0005,-.001],[-.0210,-.013]]){line([[x,.022],[b,-.050,x*.75,-.015]],.8,-.26,-.28);stitches([[x+.0016,.020],[b+.0014,-.048,x*.75+.0016,-.015]])}
 for(let i=0;i<9;i++){const y=-.040-.024*rnd(),x=-.030+.052*rnd(),l=.012+.016*rnd();line([[x,y],[x+l,y+(rnd()-.5)*.010,x+l/2,y+(rnd()-.5)*.010]],2.6,-.26,-.10)}      // folds where the wrist bends
 pad([[.021,-.0905],[.021,-.0715],[-.012,-.0715],[-.0165,-.074],[-.0165,-.088],[-.012,-.0905]],.75);for(let i=0;i<4;i++)line([[-.0135+i*.0032,-.0745],[-.0135+i*.0032,-.0875]],1.1,-.5,-.4);line([[.018,-.0895],[.018,-.0725]],.7,-.3,-.3)
 // ----- palm
 side=1
 for(let k=0;k<5;k++){const [,l,r]=fingers[k];for(const [j,s,d] of [[0,k?.0165:.0,.55],[1,-.0014,.75],[1,.0018,.55],[2,0,.60]])if(k||j)across(k,j,s,r*1.05,(k?.0012:.001),1.7,-d,-.55)
  for(let i=0;i<7;i++){const j=i%3,s=l[j]*(.2+.6*rnd());across(k,j,s,r*(.5+.4*rnd()),(rnd()-.5)*.004,1.2,-.16,-.12)}
  const t=on(k,2,l[2]*.75,0),c=X(t),g=S.createRadialGradient(...c,0,...c,.0085*D);g.addColorStop(0,'rgba(255,255,255,.22)');g.addColorStop(1,'rgba(255,255,255,0)');S.fillStyle=g;S.fillRect(c[0]-.01*D,c[1]-.01*D,.02*D,.02*D)}
 const heart=[[-.040,.022],[.0,.020,-.018,.012],[.022,.038,.016,.026]],head=[[-.034,.004],[.040,.014,.006,.018]],life=[[.034,.012],[.004,-.044,.004,.002]];for(const l of [heart,head,life]){line(l,2.6,-.62,-.55);line(l,6,.16,.05)}
 seam([[.0405,.018],[.012,-.006,.022,.018],[.0095,-.050,.004,-.026]],-.0016)                    // the piece round the ball of the thumb
 const patch=[[-.0385,.0355],[.0385,.0405,.0,.052],[.034,.0275,.0385,.030],[-.036,.0245,.0,.030]];stitches([...patch,patch[0]])
 const heel=[[-.036,-.012],[-.013,-.013,-.022,-.004],[-.012,-.050,-.008,-.034],[-.030,-.050]];stitches([...heel,heel[0]])
 for(let i=0;i<26;i++){const x=-.036+.07*rnd(),y=-.052+.09*rnd(),l=.006+.012*rnd(),b=(rnd()-.5)*2;line([[x,y],[x+l*Math.cos(b),y+l*Math.sin(b),x+l*.5,y+(rnd()-.5)*.008]],1.0,-.13,-.10)}
 for(let i=0;i<8;i++){const y=-.044-.018*rnd(),x=-.030+.05*rnd(),l=.012+.018*rnd();line([[x,y],[x+l,y+(rnd()-.5)*.006,x+l/2,y+(rnd()-.5)*.006]],2.4,-.36,-.20)}
 for(side=0;side<2;side++){for(const y of [-.0925,-.0695])stitches([[-.045,y],[.045,y]]);stitches([[-.045,-.1125],[.045,-.1125]])}
 // Dust and oil of the day.
 for(let i=0;i<40;i++){const x=rnd()*W,y=rnd()*h,r=D*(.004+.012*rnd()),g=S.createRadialGradient(x,y,0,x,y,r),v=rnd()<.6;g.addColorStop(0,v?'rgba(0,0,0,.16)':'rgba(255,255,255,.10)');g.addColorStop(1,'rgba(0,0,0,0)');S.fillStyle=g;S.fillRect(x-r,y-r,2*r,2*r)}
 const [a,b,c]=sheets.map(g=>g.getImageData(0,0,W,h).data),o=new Uint8Array(W*h*4);for(let y=0;y<h;y++)for(let x=0;x<W;x++){const i=(y*W+x)*4,j=((h-1-y)*W+x)*4;o[i]=a[j];o[i+1]=b[j];o[i+2]=c[j];o[i+3]=255}
 const t=new T.DataTexture(o,W,h);t.minFilter=T.LinearMipmapLinearFilter;t.magFilter=T.LinearFilter;t.generateMipmaps=true;t.anisotropy=4;t.needsUpdate=true;return t}
const picture=(w,h,draw,space=T.SRGBColorSpace)=>{const c=document.createElement('canvas');c.width=w;c.height=h;draw(c.getContext('2d'),w,h);const t=new T.CanvasTexture(c);t.colorSpace=space;t.anisotropy=8;return t}

export async function skin(base=new URL('../assets/',import.meta.url).href,{fine=true}={}){
 await document.fonts?.load('800 20px Saira').catch(()=>0)
 const load=async(n,o={})=>{const t=await new T.TextureLoader().loadAsync(base+n);t.wrapS=t.wrapT=T.RepeatWrapping;t.anisotropy=8;Object.assign(t,o);return t}
 const [wear,light]=await Promise.all([load('shop-floor.jpg'),load('shop-light.jpg',{colorSpace:T.SRGBColorSpace,channel:1,flipY:false,wrapS:T.ClampToEdgeWrapping,wrapT:T.ClampToEdgeWrapping}).catch(()=>null)])
 const make=o=>dress(Object.assign(std({roughness:.5}),{userData:{wear}}),o),plain={lightMap:light,lightMapIntensity:BRIGHT}
 const rough=wear.clone();rough.repeat.set(5.2,4.2);rough.needsUpdate=true
 const dots=picture(64,64,(g,n)=>{g.fillStyle='#5b656f';g.fillRect(0,0,n,n);g.fillStyle='#15181c';g.beginPath();g.arc(n/2,n/2,n*.115,0,7);g.fill();g.strokeStyle='#8b96a1';g.lineWidth=1.5;g.beginPath();g.arc(n/2,n/2+1,n*.13,.3,2.8);g.stroke()});dots.wrapS=dots.wrapT=T.RepeatWrapping;dots.repeat.set(160,35)
 const look={floor:{map:floor(wear.image,fine?2048:1024),roughness:.92,roughnessMap:rough},ceiling:{color:'#d3d7da',roughness:.95},wall:{map:walls(),roughness:.7},board:{map:dots,roughness:.5,metalness:.1}}
 const glass=o=>Object.assign(make(o),{transparent:true,opacity:.13,depthWrite:false});
 return {solid:make({lit:!!light}),free:make({}),boots:make({}),ghost:{lit:glass({lit:!!light}),free:glass({})},wear,faces:FACES.map(f=>{const m=dress(std({...(look[f.id]||look.wall),...(light?plain:{})}),{map:true});return {...f,material:m}}),paper:std({map:papers(),roughness:.75}),sign:std({map:sign(),transparent:true,roughness:.7,polygonOffset:true,polygonOffsetFactor:-2})}}

// Arrays of a Form as geometry the material understands.
export function geometry(form,lit){
 const g=new T.BufferGeometry(),n=form.p.length/3;g.setAttribute('position',new T.BufferAttribute(new Float32Array(form.p),3));const q=new Int8Array(n*4);for(let i=0;i<n;i++)for(let k=0;k<3;k++)q[i*4+k]=Math.round(form.n[i*3+k]*127)
 g.setAttribute('normal',new T.BufferAttribute(q,4,true));g.setAttribute('tint',new T.BufferAttribute(new Uint8Array(form.c),4,true));g.setAttribute('look',new T.BufferAttribute(new Uint8Array(form.l),4,true));if(lit)g.setAttribute('lit',new T.BufferAttribute(lit,1,true))
 g.setIndex(new T.BufferAttribute(n>65535?new Uint32Array(form.i):new Uint16Array(form.i),1));return g}
export function plane(f){                                  // a face of the room, with its place in the picture of the light
 const g=new T.BufferGeometry(),p=[],a=[],b=[],n=new T.Vector3().crossVectors(new T.Vector3(...f.v),new T.Vector3(...f.u)).normalize(),N=[],[x,y,w,h]=f.px
 for(const [u,v] of [[0,0],[1,0],[1,1],[0,1]]){for(let k=0;k<3;k++)p.push(f.at[k]+f.u[k]*u+f.v[k]*v);a.push(u,1-v);b.push((x+.5+u*(w-1))/SHEET[0],(y+.5+v*(h-1))/SHEET[1]);N.push(n.x,n.y,n.z)}
 g.setAttribute('position',new T.Float32BufferAttribute(p,3));g.setAttribute('normal',new T.Float32BufferAttribute(N,3));g.setAttribute('uv',new T.Float32BufferAttribute(a,2));g.setAttribute('uv1',new T.Float32BufferAttribute(b,2));g.setIndex([0,3,2,0,2,1]);return g}

/* ---------- pictures ---------- */
function floor(stone,w){return picture(w,w*.8,(g,W,H)=>{
 // Poured resin, light grey, with the lines of the bay, tyre marks towards the lift and the wear of years.
 const k=W/15,X=x=>(x+7.5)*k,Y=z=>(z+6)*k;g.fillStyle='#7f858a';g.fillRect(0,0,W,H);g.globalCompositeOperation='overlay';g.globalAlpha=.16;const s=k*3.4;for(let i=0;i<5;i++)for(let j=0;j<4;j++){g.save();g.translate((i+.5)*s,(j+.5)*s);g.scale(i%2?-1:1,j%2?-1:1);g.drawImage(stone,-s/2-.5,-s/2-.5,s+1,s+1);g.restore()}g.globalCompositeOperation='source-over';g.globalAlpha=1
 const line=(x,z,a,b,c)=>{g.fillStyle=c;g.fillRect(X(x),Y(z),a*k,b*k)},white='#e9ecee',blue='#2a62c4'
 for(const x of [-1.92,1.86])line(x,-3.0,.06,8.95,blue);line(-1.92,-3.06,3.84,.06,blue);for(const x of [-5.6])for(let z=-5;z<5.4;z+=.62)line(x,z,.05,.36,white)
 const hatch=(x,z,a,b)=>{g.save();g.beginPath();g.rect(X(x),Y(z),a*k,b*k);g.clip();g.strokeStyle='#d9a514';g.lineWidth=.075*k;for(let i=-20;i<40;i++){g.beginPath();g.moveTo(X(x)+i*.19*k,Y(z));g.lineTo(X(x)+(i*.19-b)*k,Y(z+b));g.stroke()}g.lineWidth=.05*k;g.strokeRect(X(x)+.025*k,Y(z)+.025*k,(a-.05)*k,(b-.05)*k);g.restore()};hatch(6.6,3.35,.9,1.0);hatch(-2.02,5.2,4.04,.72)
 g.filter=`blur(${W/1000}px)`;for(const x of [-.80,.80]){const a=g.createLinearGradient(0,Y(6),0,Y(1));a.addColorStop(0,'#1a1c1e55');a.addColorStop(1,'#1a1c1e10');g.fillStyle=a;g.fillRect(X(x-.125),Y(1),.25*k,5*k)}
 let q=5;const r=()=>(q=q*16807%2147483647)/2147483647;for(let i=0;i<26;i++){const x=-7+14*r(),z=-5+10*r(),e=.02+.10*r()**3;g.fillStyle=`rgba(30,30,28,${.05+.13*r()})`;g.beginPath();g.ellipse(X(x),Y(z),e*k,e*k*(.6+.4*r()),r()*3,0,7);g.fill()}
 g.filter='none';for(let i=0;i<90;i++){const x=-7+14*r(),z=-5.4+11*r(),a=r()*3,l=.05+.4*r()*r();g.strokeStyle=`rgba(${r()<.5?'235,238,240':'60,63,66'},${.08+.16*r()})`;g.lineWidth=.6+r();g.beginPath();g.moveTo(X(x),Y(z));g.lineTo(X(x+Math.cos(a)*l),Y(z+Math.sin(a)*l));g.stroke()}})}
// White above, a grey band that takes the knocks, and the blue line of the team between them.
const walls=()=>picture(8,512,(g,w,h)=>{const y=m=>h*(1-m/4.6);g.fillStyle='#e6e9ec';g.fillRect(0,0,w,h);g.fillStyle='#59636e';g.fillRect(0,y(1.05),w,h);g.fillStyle='#1f5fe0';g.fillRect(0,y(1.10),w,y(1.05)-y(1.10))})
// The number of the bay, painted on the wall over the shelves.
const sign=()=>picture(1024,256,g=>{g.fillStyle='#1f5fe0';g.font='800 238px Saira,Helvetica,Arial,sans-serif';g.textAlign='center';g.fillText('BAY 1',512,214,1000)})
export function papers(){return picture(1536,1024,g=>{                // four sheets of 768 x 1024, two and two at half size
 const S=[[0,0],[384,0],[768,0],[1152,0]],W=384,H=512,F=(s,b='')=>`${b} ${s}px Saira,Helvetica,Arial,sans-serif`,put=(s,x,y,c='#16202b',f=F(15),a='left')=>{g.fillStyle=c;g.font=f;g.textAlign=a;g.fillText(s,x,y)}
 g.fillStyle='#fff';g.fillRect(0,0,1536,1024);g.scale(1,2);const top=(i,s,c)=>{g.fillStyle='#fbfbf8';g.fillRect(S[i][0],0,W,H);g.fillStyle=c;g.fillRect(S[i][0],0,W,58);put(s,S[i][0]+18,39,'#fff',F(25,'700'))}
 {top(0,'Which spanner fits?','#1d57cc');const x=18;put('Thread',x,88,'#51606e',F(14));put('Hexagon head',x+92,88,'#51606e',F(14));put('Socket head',x+232,88,'#51606e',F(14));[['M5',8,4],['M6',10,5],['M8',13,6],['M10',16,8],['M12',18,10],['M14',21,12],['M16',24,14],['M20',30,17]].forEach(([m,a,b],i)=>{const y=122+i*47;g.fillStyle=i%2?'#eef2f6':'#fbfbf8';g.fillRect(8,y-30,368,45);put(m,x,y,'#16202b',F(24,'700'));put(a+' mm',x+110,y,'#16202b',F(22));put(b+' mm',x+250,y,'#16202b',F(22));const hx=(cx,cy,r,o)=>{g.beginPath();for(let k=0;k<6;k++)g.lineTo(cx+r*Math.cos(k*Math.PI/3),cy+r*Math.sin(k*Math.PI/3));g.closePath();o?g.stroke():g.fill()};g.fillStyle='#8a97a4';hx(x+80,y-8,4+a*.36);g.strokeStyle='#8a97a4';g.lineWidth=2;hx(x+226,y-8,2+b*.55,1)})}
 {top(1,'Tighten crosswise','#1d57cc');const c=[384+192,214],R=112;g.strokeStyle='#8a97a4';g.lineWidth=10;g.beginPath();g.arc(...c,R+34,0,7);g.stroke();g.lineWidth=2;g.beginPath();g.arc(...c,36,0,7);g.stroke();const at=k=>[c[0]+Math.sin(k*2*Math.PI/5)*R*.72,c[1]-Math.cos(k*2*Math.PI/5)*R*.72];g.strokeStyle='#e8731a';g.lineWidth=3;g.beginPath();for(const k of [0,2,4,1,3])g.lineTo(...at(k));g.stroke();[0,2,4,1,3].forEach((k,i)=>{const [x,y]=at(k);g.fillStyle='#16202b';g.beginPath();g.arc(x,y,20,0,7);g.fill();put(i+1,x,y+9,'#fff',F(25,'700'),'center')});['1  All screws in by hand first.','2  Half the torque, in this order.','3  Full torque, same order.','4  Once round again to check.'].forEach((s,i)=>put(s,384+20,404+i*28,'#16202b',F(19)))}
 {top(2,'Before you go under the car','#b3261e');[['Lift','Arms on the four lifting points, pads flat.'],['Shake it','Push the car hard, 10 cm above the floor.'],['Locks','Lower it onto the locks. Listen for both clicks.'],['Glasses','On your nose, not on your head.'],['Loose parts','Nothing heavy above your face.'],['Fuel','No lamp or spark near a fuel line.'],['Rags','Oily ones into the red bin, lid shut.']].forEach(([a,b],i)=>{const y=98+i*58;g.fillStyle='#1d57cc';g.beginPath();g.arc(768+30,y-6,15,0,7);g.fill();put(i+1,768+30,y+1,'#fff',F(18,'700'),'center');put(a,768+58,y-6,'#16202b',F(20,'700'));put(b,768+58,y+15,'#41505e',F(14.5))})}
 {top(3,'What a tyre tells you','#1d57cc');[['Worn in the middle','too much air',x=>Math.exp(-((x/.35)**2))],['Worn at both edges','too little air',x=>x*x*1.1],['Worn on the inside','too much camber or toe',x=>Math.max(0,.55-x*.6)],['Even','leave it as it is',()=>.12]].forEach(([a,b,h],i)=>{const y=92+i*104,x0=1152+22;g.fillStyle='#2b2f34';g.beginPath();g.moveTo(x0,y+62);for(let k=0;k<=30;k++){const u=k/15-1;g.lineTo(x0+k*4.4,y+6+h(u)*24)}g.lineTo(x0+132,y+62);g.fill();g.fillStyle='#fbfbf8';for(let k=1;k<5;k++){const u=k/2.5-1;g.fillRect(x0+k*26.4-3,y,6,38)}put(a,1152+172,y+26,'#16202b',F(18,'700'));put(b,1152+172,y+50,'#41505e',F(16))})}
})}
export function sheet(i){const g=new T.PlaneGeometry(1,1),u=g.attributes.uv;for(let k=0;k<4;k++)u.setX(k,(u.getX(k)+i)/4);return g}
export {PAPERS}
// The dark rim where something stands on the floor; the shadow of the lamps alone leaves it out.
export const touch=(()=>{let o=null;return ()=>{if(!o){const n=32,d=new Uint8Array(n*n*4);for(let i=0;i<n*n;i++){const x=(i%n+.5)/n*2-1,y=((i/n|0)+.5)/n*2-1,k=Math.max(0,1-Math.hypot(x,y));d[i*4+3]=235*Math.min(1,k*k*(3-2*k)*1.5)}const t=new T.DataTexture(d,n,n);t.magFilter=t.minFilter=T.LinearFilter;t.needsUpdate=true;const g=new T.PlaneGeometry(1,1);g.rotateX(-Math.PI/2);o=[g,t]}
 const m=new T.Mesh(o[0],new T.MeshBasicMaterial({color:0,map:o[1],transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-2,polygonOffsetUnits:-2}));m.renderOrder=1;return m}})()
