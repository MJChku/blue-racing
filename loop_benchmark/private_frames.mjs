// Same canvas dependency and working directory as camera.mjs.
import fs from 'node:fs'
import {createRequire} from 'node:module'
import {execFileSync} from 'node:child_process'
const {createCanvas}=createRequire(import.meta.url)('@napi-rs/canvas')
const base=new URL('../loop_transformer/',import.meta.url)
const src=fs.readFileSync(new URL('race/scene.js',base))
const {scene,setCircuit}=await import('data:text/javascript;base64,'+src.toString('base64'))
setCircuit(JSON.parse(execFileSync('.venv/bin/python',['-B','-c','import json,circuit;print(json.dumps(circuit.circuit()))'],{cwd:base})))
global.document={createElement:()=>createCanvas(1,1)}
const screen=createCanvas(1280,720),small=createCanvas(320,192)
const draw=scene(screen,createCanvas(340,212))
const dir=process.argv[2]
fs.mkdirSync(dir,{recursive:true})
for(let i=0;i<48;i++){
 const s=95+20*i
 draw({s,y:.55*Math.sin(s/42),yaw:.008*Math.cos(s/42),steering:0,v:40,gear:4,rpm:.8})
 small.getContext('2d').drawImage(screen,140,190,1000,280,0,0,320,192)
 fs.writeFileSync(dir+'/'+i+'.jpg',small.toBuffer('image/jpeg',86))
}
