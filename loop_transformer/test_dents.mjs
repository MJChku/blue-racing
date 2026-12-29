// Dents of a car in the race, worked out a little in each picture: test_damage.py runs node test_dents.mjs FOLDER, which holds a copy of the scripts as modules.
import assert from 'node:assert/strict'
import {pathToFileURL} from 'node:url'
const use=n=>import(pathToFileURL(process.argv[2]+'/'+n).href),{RaceCar,crush}=await use('car.js'),T=await use('assets/three.js'),V=(...a)=>new T.Vector3(...a)
// A flat side of the car, x metres from its middle, with two parts in it.
function side(x,kind,size=1){
 const g=new T.PlaneGeometry(4*size,size,120,60).rotateY(Math.PI/2).translate(x,.6,0),n=g.index.count,half=Math.floor(n/6)*3;g.userData.ranges=new Map([['wing.a',[[0,half]]],['door.a',[[half,n-half]]]])
 return {geometry:g,material:null,visible:true,castShadow:false,removeFromParent(){},userData:{source:g,rigid:false,kind,done:0}}}
const car=()=>{const c=Object.create(RaceCar.prototype),m=()=>({kit:{low:0,mid:0},panels:[side(-.9,'Interior 1'),side(-.9,'Paint 1'),side(.9,'Paint 2'),side(.9,'Glass',.5)]});return Object.assign(c,{blows:[],known:[1,1,1,1],near:true,task:null,wanted:new Set(),rooms:{parts:new Map()},models:[m(),m()]})}
const blow=(x,z,depth)=>({p:V(x,.6,z),n:V(-Math.sign(x),0,0),depth,radius:.34+depth*.9,scrape:.4}),BLOWS=[blow(.95,1,.3),blow(-.95,-.8,.2),blow(.9,.7,.25),blow(.9,.7,0)],arrays=g=>['position','normal','harm'].map(k=>g.attributes[k]?.array).concat(g.index.array)
const same=(a,b,why)=>arrays(a).forEach((x,i)=>{if(x||arrays(b)[i])assert.deepEqual(x,arrays(b)[i],why)})
const picture=c=>{RaceCar.left=0;c.wear({hits:[1]},.016)},ready=c=>c.models.every(m=>m.panels.every(p=>p.userData.done===c.blows.length))
// What each panel looks like after none, one, two … of the blows, each worked out in one go.
const looks=side=>{const g0=side.userData.source,l=[g0];for(const b of BLOWS)l.push(crush(l.at(-1)===g0?g0:l.at(-1).clone(),g0,b,/^Glass/.test(side.userData.kind)));l.forEach((g,i)=>{if(g.attributes.harm===undefined&&i&&g!==g0)assert.fail('no harm')});return l}
{const c=car(),want=c.models[0].panels.map(looks);let pictures=0,order=[]
 c.blows.push(BLOWS[0],BLOWS[1]);let was=c.models[0].panels.map(p=>p.userData.done)
 for(;!ready(c)||c.blows.length<BLOWS.length;pictures++){
  assert(pictures<5000);picture(c);if(pictures===3)c.blows.push(BLOWS[2],BLOWS[3])          // two more, while the first is not yet done
  c.models[0].panels.forEach((p,i)=>{const n=p.userData.done;if(n!==was[i])order.push([i,n]);was[i]=n;same(p.geometry,want[i][n],'panel '+i+' shows '+n+' whole blows and nothing between')})
 }
 assert(pictures>40,'spread over '+pictures);assert.equal(order[0][0]===2||order[0][0]===1,true,'the skin where it was hit comes first: '+order[0]);assert(order.findIndex(x=>x[0]===0)>order.findIndex(x=>x[0]===1),'the inside waits')
 c.models[1].panels.forEach((p,i)=>same(p.geometry,want[i].at(-1),'the model for far away'))
 // The limit holds for all cars of a picture together, and yet each of them gets on.
 const d=car();d.blows.push(BLOWS[0]);RaceCar.left=0;d.wear({hits:[1]},.016);assert(d.task)}
// A part that comes off meanwhile takes every blow with it, and so does the panel it leaves behind.
{const a=car(),b=car();for(const c of [a,b])c.blows.push(...BLOWS);while(!ready(a))picture(a);for(let i=0;i<5;i++)picture(b);assert(!ready(b))
 const [x,y]=[a,b].map(c=>c.take(c.models[0],['door.a']));assert.equal(x.length,4);x.forEach((m,i)=>same(m.geometry,y[i].geometry,'piece '+i));while(!ready(b))picture(b);a.models[0].panels.forEach((p,i)=>same(p.geometry,b.models[0].panels[i].geometry,'what is left of '+i))}
console.log('dents ok')
