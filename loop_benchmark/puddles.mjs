// Compares the water depth of weather.py with the shader text in race/world.js, at places given as JSON on stdin: [{along,y,line,half,water,rain,depth}].
// The shader's own lines are translated and run in 32-bit arithmetic, so a change of the picture shows up here.
import fs from 'node:fs'
const src=fs.readFileSync(new URL('../loop_transformer/race/world.js',import.meta.url),'utf8'),r=Math.fround
const grab=(from,to)=>{const i=src.indexOf(from),j=src.indexOf(to,i);if(i<0||j<0)throw Error('Shader text not found: '+from);return src.slice(i,j)}
if(!src.includes('float h1(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}'))throw Error('The hash changed')
const fract=x=>r(x-Math.floor(x))
const h1=(x,y)=>{let q=[x,y,x].map(v=>fract(r(v*r(.1031))));const c=r(33.33),d=r(r(r(q[0]*r(q[1]+c))+r(q[1]*r(q[2]+c)))+r(q[2]*r(q[0]+c)));q=q.map(v=>r(v+d));return fract(r(r(q[0]+q[1])*q[2]))}
const mix=(a,b,t)=>a+(b-a)*t,n1=([x,y])=>{x=r(x);y=r(y);const i=Math.floor(x),j=Math.floor(y);let f=r(x-i),g=r(y-j);f=f*f*(3-2*f);g=g*g*(3-2*g);return mix(mix(h1(i,j),h1(i+1,j),f),mix(h1(i,j+1),h1(i+1,j+1),f),g)}
const smoothstep=(a,b,x)=>{const t=Math.min(1,Math.max(0,(x-a)/(b-a)));return t*t*(3-2*t)}
const code=grab(' float hollow=',' // The stones stand').replace(/\bfloat /g,'let ').replace(/vec2\(/g,'V(')
const depth=new Function('along','y','vLane','vSide','wet','off','n1','smoothstep','V','exp','pow','abs','sign',code+';return depth')
let worst=0;for(const p of JSON.parse(fs.readFileSync(0,'utf8'))){
 const d=depth(p.along,p.y,{z:p.line},{y:p.half},{y:p.water,z:p.rain},p.y-p.line,n1,smoothstep,(...v)=>v,Math.exp,Math.pow,Math.abs,Math.sign);worst=Math.max(worst,Math.abs(d-p.depth))
 if(p.show)console.log(`${p.along.toFixed(1)} m, y ${p.y.toFixed(2)}: page ${d.toFixed(3)} mm, tyres ${p.depth.toFixed(3)} mm`)}
console.log('largest difference',worst.toFixed(3),'mm');process.exit(worst>.08?1:0)
