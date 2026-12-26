// Render independent constant-radius reference bends and evaluation views of the circuit.
// npm install --prefix /tmp/loop-race @napi-rs/canvas
// NODE_PATH=/tmp/loop-race/node_modules node camera.mjs /tmp/loop-race
import fs from 'node:fs'
import {createRequire} from 'node:module'
const {createCanvas}=createRequire(import.meta.url)('@napi-rs/canvas')
const src=fs.readFileSync(new URL('../loop_transformer/race/scene.js',import.meta.url))
const {scene,curve,length,setCircuit}=await import('data:text/javascript;base64,'+src.toString('base64'))
import {execFileSync} from 'node:child_process'
const base=new URL('../loop_transformer/',import.meta.url)
setCircuit(JSON.parse(execFileSync('.venv/bin/python',['-B','-c','import json,circuit;print(json.dumps(circuit.circuit()))'],{cwd:base})))
global.document={createElement:()=>createCanvas(1,1)}
const dir=process.argv[2]
const screen=createCanvas(1280,720),small=createCanvas(320,192)
let curvature
const draw=scene(screen,createCanvas(340,212),s=>curvature??curve(s))
function render(id,s,y=0,yaw=0){
 draw({s,y,yaw,steering:0,v:30,gear:3,rpm:.85})
 small.getContext('2d').drawImage(screen,140,190,1000,280,0,0,320,192)
 fs.writeFileSync(dir+'/'+id+'.jpg',small.toBuffer('image/jpeg',86))
}
const keys=[],samples=[]
for(const radius of [-.010,-.004,0,.004,.010]){
 curvature=radius
 for(const s of [43,268,671,935]){
  render('key'+keys.length,s)
  keys.push(radius)
 }
}
curvature=null
for(let i=0;i<24;i++){
 const s=length*(i+.25)/24
 render(i,s)
 samples.push(curve(s+26))
}
fs.writeFileSync(dir+'/keys.json',JSON.stringify(keys))
fs.writeFileSync(dir+'/samples.json',JSON.stringify(samples))
