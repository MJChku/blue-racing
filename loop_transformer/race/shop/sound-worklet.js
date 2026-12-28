// The workshop in the audio thread. Messages: [method, values], see sound.js.
import {Workshop} from './noise.js'
registerProcessor('shop',class extends AudioWorkletProcessor{
 constructor(){super();this.shop=new Workshop(sampleRate);this.rest=0;this.port.onmessage=({data:[k,o,kind]})=>{this.rest=0;if(k==='set')this.shop.set(kind,o);else if(['hit','click','step','drop'].includes(k))this.shop[k](o)}}
 process(_,[[l,r]]){if(this.shop.quiet&&(this.rest+=l.length)>sampleRate*1.2)return true;this.shop.run(l,r||new Float32Array(l.length));if(!this.shop.quiet)this.rest=0;return true}})
