// Sounds of the workshop, from what happens in it. Every call takes physical values and, if known, `at`: the place in the room, x y z in metres.
//  hit({mass,speed,of,on,size})   something meets a place: kg, m/s, what it is made of, where it lands (PLACE in noise.js: tray bench trolley floor mat shelf drawer)
//  click({torque})                the torque wrench lets go, N m
//  step({mass,speed,on})          a foot, speed of the heel
//  drop({mass,height,depth})      a drop falls into a pan
//  ratchet({speed,teeth,torque})  the way back of a ratchet, rad/s; ends with speed 0, as all that follow
//  screw({speed,torque})          a screw turns against torque: silent when loose, creaks when it is tight
//  gun({speed,blows,torque})      the impact gun: spindle rad/s, blows a second, N m of a blow
//  lift({speed,load})             m/s, N      spray({flow}) kg/s      rag({speed,force}) m/s, N
const ONCE=['hit','click','step','drop'],LONG=['ratchet','screw','gun','lift','spray','rag']
export async function createShopSound(ctx,out){
 await ctx.audioWorklet.addModule(new URL('sound-worklet.js',import.meta.url).href)
 const node=new AudioWorkletNode(ctx,'shop',{numberOfInputs:0,outputChannelCount:[2]});node.connect(out)
 let m=null;const heard=({at,...o}={})=>{                    // louder near the ear, and from its side
  if(at&&m){const x=at[0]-m[12],y=at[1]-m[13],z=at[2]-m[14],d=Math.hypot(x,y,z)||1;o.gain=(o.gain??1)*Math.min(1.4,1.2/Math.max(.6,d))**.8;o.pan=Math.max(-.8,Math.min(.8,(x*m[0]+y*m[1]+z*m[2])/d*Math.min(1,d)))}return o}
 const api={ear(camera){m=camera.matrixWorld.elements}}
 for(const k of ONCE)api[k]=o=>node.port.postMessage([k,heard(o)]);for(const k of LONG)api[k]=o=>node.port.postMessage(['set',heard(o),k])
 return api}
