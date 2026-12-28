// The sound of a car whose engine has died: nothing. Run with: node test_sound.mjs
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
const made={};globalThis.sampleRate=48000;globalThis.AudioWorkletProcessor=class{constructor(){this.port={}}};globalThis.registerProcessor=(n,c)=>{made[n]=c}
const read=n=>readFileSync(new URL('./race/'+n,import.meta.url),'utf8'),url=s=>'data:text/javascript,'+encodeURIComponent(s).replace(/'/g,'%27'),table=url(read('sound.js').replace(/import .*shop.*/,''))
const {FIELDS}=await import(url(read('sound-worklet.js').replace("'./sound.js'","'"+table+"'"))),N=128
for(let seed=1;seed<=12;seed++){
 const c=new made.car({processorOptions:{seed,rival:false}}),set=o=>c.port.onmessage({data:Float32Array.from(FIELDS,k=>o[k]||0)})
 const loud=s=>{let e=0,n=0;for(let i=0;i<s*sampleRate/N;i++){const o=[[new Float32Array(N)],[new Float32Array(N)],[new Float32Array(N),new Float32Array(N)]];c.process([],o);if(i>s*sampleRate/N/2)for(const l of o.flat())for(const v of l){e+=v*v;n++}}return Math.sqrt(e/n)}
 const drive={rpm:7500,gas:1,boost:.9,gear:4,v:45,on:1,limit:9000,often0:1,often1:1,often2:1,size0:1,size1:1,size2:1};set(drive);assert(loud(.4)>.02,'it runs')
 set({...drive,rpm:0,gas:0,on:0,v:0,boost:0,miss:.95,slip0:3,slip1:3,slip2:3,slip3:3});loud(1);assert(loud(1)<1e-4,'a dead engine is silent, seed '+seed)
}
console.log('sound ok')
