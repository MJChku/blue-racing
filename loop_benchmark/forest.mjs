// Plants the forest of race/forest.js without a screen and checks every tree. Argument: a folder with the page's modules and wood.bin; the circuit comes on stdin.
import fs from 'node:fs'
import {pathToFileURL} from 'node:url'
const at=name=>import(pathToFileURL(process.argv[2]+'/'+name)),still=new Proxy(function(){},{get:(o,k)=>k===Symbol.toPrimitive?()=>0:still,set:()=>true,apply:()=>still})
globalThis.document={createElement:()=>({width:0,height:0,getContext:()=>still})}
const T=await at('assets/three.js'),{Track}=await at('track.js'),{buildWorld,woods,postAt,GAP}=await at('world.js'),{GROW}=await at('forest.js'),{createCover}=await at('light.js'),{createSight}=await at('sight.js'),{report,measure}=await at('gauge.js')
const b=fs.readFileSync(process.argv[2]+'/assets/terrain.bin'),track=new Track(JSON.parse(fs.readFileSync(0,'utf8')),b.buffer.slice(b.byteOffset,b.byteOffset+b.length)),f=fs.readFileSync(process.argv[2]+'/wood.bin'),w=f.readInt32LE(0),h=f.readInt32LE(4)
const tex={plants:{leaves:new T.Texture(),leavesN:new T.Texture(),wood:{w,h,cover:f.subarray(8,8+w*h),pine:f.subarray(8+w*h)}}},world=new T.Group(),began=performance.now()
const {crowns,trees,...circuit}=buildWorld(still,track,new Proxy(tex,{get:(o,k)=>o[k]??=new T.Texture()}),world),took=performance.now()-began
const wrong=[],check=(ok,text)=>{if(!ok)wrong.push(text)}
let near=1e9,posts=1e9;const cameras=Array.from({length:Math.floor(track.length/GAP)},(_,k)=>postAt(track,k,{}))
for(let i=0;i<crowns.length;i+=5){const q=track.nearest(crowns[i],crowns[i+1],90);near=Math.min(near,q.past);if(q.d<60)for(const c of cameras)posts=Math.min(posts,Math.hypot(c.x-crowns[i],c.z-crowns[i+1]));check(crowns[i+3]>crowns[i+4]&&crowns[i+2]>0,'crown without a height')}
check(near>.5,'a trunk stands '+near.toFixed(1)+' m from the rail');check(posts>9,'a trunk stands '+posts.toFixed(1)+' m from a camera')
// Places known from the orthophoto: forest on both sides after Hatzenbach, a meadow on the right of it, fields at Quiddelbacher Hoehe.
check(woods(1840,-1)>.7&&woods(1840,1)>.7,'no forest at 1840 m');check(woods(1480,1)<.2&&woods(1480,-1)>.6,'no meadow at 1480 m');
// Triangles of a picture on High from the chase camera at the densest place: near trees, clumps and plants in front of the camera.
const camera=new T.PerspectiveCamera(75,16/9,.1,7000),p={},q={};let worst=0,where=0,hidden=0,looks=0;const sight=createSight(track,createCover(still,track,crowns).relief);circuit.detail({near:40,mid:120,floor:1})
for(let s=1000;s<20000;s+=500){track.at(s,0,p);track.at(s+20,0,q);camera.position.set(p.x,p.y+2.2,p.z);camera.lookAt(q.x,q.y+1,q.z);camera.updateMatrixWorld();sight.look(p.x,p.y+2.2,p.z);trees.update(camera,2400,s,sight,camera.position);
 // The road ahead as far as it runs straight is seen; most of what lies half a kilometre to the side is not.
 for(const d of [30,60,90]){track.at(s+d,0,q);const turn=Math.abs(Math.atan2(q.tz,q.tx)-Math.atan2(p.tz,p.tx));if(turn<.08&&Math.abs(q.y-p.y)<2)check(sight.sees(q.x,q.z,q.y+1.4),'the road '+d+' m ahead of '+s+' m counts as hidden')}
 for(const y of [-600,-450,450,600]){track.at(s,y,q);looks++;hidden+=!sight.sees(q.x,q.z,track.dem(q.x,q.z)+3)}
 let n=0;world.traverse(o=>{if(o.isInstancedMesh&&o.seen!==undefined&&o.visible)n+=o.seen*o.geometry.index.count/3});if(n>worst){worst=n;where=s}}
check(hidden>looks*.6,'only '+hidden+' of '+looks+' places behind the woods count as hidden')
check(worst<1.0e6,'trees need '+(worst/1e6).toFixed(2)+' M triangles at '+where+' m')
check(GROW.eyeAt.value.distanceTo(camera.position)<.01,'the levels are not judged from the camera')
// The picture test says in plain words what it measured.
const quick=Array(400).fill(16.7),slow_=Array.from({length:400},(_,i)=>i%7?24:41),run_=(quality,f)=>({quality,scenes:[{name:'x',...measure(f)}],all:measure(f),chip:{print:1.5},info:{width:1918,height:1199,triangles:1.1e6,calls:230,passes:6,filmMB:96,scale:1}}),mac={chip:'Apple M2',browser:'Chrome 140',width:1440,height:900,density:2}
{const a=report([run_('High',quick)],mac),b=report([run_('High',slow_),run_('Medium',quick)],mac),c=report([run_('High',slow_),run_('Medium',slow_)],mac)
check(a.head==='High runs smoothly on this computer.'&&a.chip[0].includes('1.5 ms'),'picture test: '+a.head);check(/High is too slow here. Medium runs/.test(b.head)&&/Choose Medium/.test(b.todo),'picture test: '+b.head);check(!c.smooth&&/even on Medium/.test(c.head),'picture test: '+c.head)}
// Every shader of the forest, put together as the renderer does it: brackets must close once comments are taken out, or the graphics chip refuses it.
const seenShaders=new Set();world.traverse(o=>{for(const m of [o.material,o.customDepthMaterial].flat())if(m&&!seenShaders.has(m)&&(o.isInstancedMesh)){seenShaders.add(m);const lib=T.ShaderLib[m.isMeshDepthMaterial?'depth':m.isMeshLambertMaterial?'lambert':m.isMeshStandardMaterial?'physical':'basic'],s={uniforms:{},vertexShader:lib.vertexShader,fragmentShader:lib.fragmentShader};m.onBeforeCompile(s)
 for(const k of ['vertexShader','fragmentShader']){const code=s[k].replace(/\/\/.*$/gm,'').replace(/\/\*[^]*?\*\//g,''),count=c=>code.split(c).length;check(count('{')===count('}')&&count('(')===count(')'),k+' of '+m.type+' does not close its brackets')}}})
check(seenShaders.size>=6,'only '+seenShaders.size+' shaders looked at')
console.log(JSON.stringify({trees:trees.trees,'nearest rail m':+near.toFixed(2),'nearest camera m':+posts.toFixed(1),'trees in view M':+(worst/1e6).toFixed(2),'at m':where,'hidden places':hidden+'/'+looks,'planted in ms':Math.round(took)}))
if(wrong.length){console.log('FAIL '+[...new Set(wrong)].slice(0,8).join('; '));process.exit(1)}
