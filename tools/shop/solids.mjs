// node solids.mjs out: the standing metal of the workshop as numbers for light.cpp. Needs Node 22.
import {readFileSync,writeFileSync} from 'node:fs'
const race=new URL('../../loop_transformer/race/shop/',import.meta.url),{build,FACES,SHEET,LED}=await import(new URL('room.js',race)),d=JSON.parse(readFileSync(new URL('tools.json',race))),room=build(d),{coarse}=await import(new URL('kit.js',race)),plain=coarse(()=>build(d))
const lin=b=>{const x=b/255;return x*(x*(x*.305306011+.682171111)+.012522878)},tri=[],spots=[]
const add=(f,light,stands=true)=>{if(stands)for(let i=0;i<f.i.length;i+=3){const t=f.i.slice(i,i+3);for(const v of t)tri.push(f.p[v*3],f.p[v*3+1],f.p[v*3+2]);const c=[0,1,2].map(k=>lin(f.c[t[0]*4+k])),glow=f.l[t[0]*4+3]>127,metal=f.l[t[0]*4]/255,e=glow?LED*(c[0]<.8?.16:1):0;tri.push(...c.map(x=>glow?0:x*(1-.45*metal)),...c.map(x=>x*e))}
 if(light)for(let i=0;i<f.p.length;i++)spots.push(0);if(light){const o=spots.length-f.p.length;for(let i=0;i<f.p.length;i++)spots[o+i]=f.p[i]
  // A corner is often buried in what stands beside it. The light is looked up a little way into the faces it belongs to.
  const n=f.p.length/3,mid=new Float64Array(n*4);for(let i=0;i<f.i.length;i+=3){const t=f.i.slice(i,i+3),c=[0,1,2].map(k=>(f.p[t[0]*3+k]+f.p[t[1]*3+k]+f.p[t[2]*3+k])/3),u=[0,1,2].map(k=>f.p[t[1]*3+k]-f.p[t[0]*3+k]),v=[0,1,2].map(k=>f.p[t[2]*3+k]-f.p[t[0]*3+k]),a=Math.hypot(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]);for(const q of t){for(let k=0;k<3;k++)mid[q*4+k]+=c[k]*a;mid[q*4+3]+=a}}
  for(let i=0;i<n;i++)if(mid[i*4+3]>0){const e=[0,1,2].map(k=>mid[i*4+k]/mid[i*4+3]-f.p[i*3+k]),l=Math.hypot(...e)||1,s=Math.min(.2,.05/l);for(let k=0;k<3;k++)spots[o+i*3+k]+=e[k]*s}
  lights.push(f)}},lights=[]
add(room.still,true);for(const m of Object.values(room.moves))if(m.side&&!m.lift)add(m.form,true);else if(!m.lift){const f=m.form,p=f.p.map((x,i)=>x+m.at[i%3]);add({...f,p,i:f.i,c:f.c,l:f.l},false)}
// The coarse workshop of slow computers stands in the same light, but has corners of its own.
const fine=spots.length/3;add(plain.still,true,false);for(const m of Object.values(plain.moves))if(m.side&&!m.lift)add(m.form,true,false)
const albedo={floor:[.27,.28,.29],ceiling:[.58,.60,.62],board:[.09,.10,.11]}
for(const f of FACES){const c=albedo[f.id]||[.70,.72,.74],q=(u,v)=>f.at.map((x,k)=>x+f.u[k]*u+f.v[k]*v);for(const t of [[[0,0],[1,0],[1,1]],[[0,0],[1,1],[0,1]]]){for(const p of t)tri.push(...q(...p));tri.push(...c,0,0,0)}}
const n=[];for(const f of lights)for(const x of f.n)n.push(x)
const faces=FACES.flatMap(f=>[...f.at,...f.u,...f.v,...f.px]),head=[tri.length/15,spots.length/3,FACES.length,...SHEET]
const all=[head,faces,tri,spots,n],out=new Float32Array(all.reduce((a,l)=>a+l.length,0));let o=0;for(const l of all){out.set(l,o);o+=l.length}writeFileSync(process.argv[2],Buffer.from(out.buffer));console.log(head.join(' '),fine)
