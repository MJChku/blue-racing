// Heights of the ground that the page draws, for test_land.py: node test_land.mjs < {"course":…,"places":[[x,z],…]}; without places at `random` ones beside the road.
// Everything comes from the page's own files; only the walk through the strips and hills (buildRoad and buildTerrain in race/world.js) is written again here.
import fs from 'fs'
const T=await import('data:text/javascript;base64,'+fs.readFileSync(new URL('race/track.js',import.meta.url)).toString('base64')),w=fs.readFileSync(new URL('race/world.js',import.meta.url),'utf8')
const from=w.indexOf('const BEHIND='),to=w.indexOf('\nexport ',from);if(from<0||to<0)throw 'race/world.js has changed: the rows behind the rail are not where they were'
const {STEP,smooth}=T,[seams,rowAt,ROWS]=new Function('STEP','smooth',w.slice(from,to)+';return [seams,rowAt,ROWS]')(STEP,smooth),mix=(a,b,t)=>a+(b-a)*t
const ask=JSON.parse(fs.readFileSync(0,'utf8')),raw=fs.readFileSync(new URL('race/assets/terrain.bin',import.meta.url)),track=new T.Track(ask.course,raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.length))
const soil=seams(track),n=track.n,pos=[],tri=[],q={}
const point=(i,side,r)=>{const s=i*STEP,j=i%n;let y=side*rowAt(track,s,side,r);track.at(s,y,q);const k=j*2+(side>0),end=soil.limit[k],past=Math.abs(y)>end,deep=past&&r>0&&rowAt(track,s,side,r-1)>end,d=past?end:Math.abs(y)
 if(past)track.at(s,y=side*(end-.7),q);const h=track.ground(q.x,q.z)+soil.rise(k,d);if(past)track.at(s,y=side*(end+1.6),q)
 pos.push(q.x,h-(deep?5:past?.12:0),q.z)}
for(const side of [-1,1])for(let i=0;i<=n;i++)for(let j=0;j<ROWS;j++)point(i,side,side<0?ROWS-1-j:j)
for(let e=0;e<2;e++)for(let i=0;i<n;i++)for(let j=0;j<ROWS-1;j++){const a=(e*(n+1)+i)*ROWS+j,b=a+ROWS;tri.push(a,a+1,b,a+1,b+1,b)}
const base=pos.length/3,W=track.nx
for(let j=0;j<track.nz;j++)for(let i=0;i<W;i++){const x=track.ox+i*track.cell,z=track.oz+j*track.cell,d=track.nearest(x,z,84).d;pos.push(x,track.dem(x,z)-(d<84?mix(7,.4,smooth(40,84,d)):.1),z)
 if(i<W-1&&j<track.nz-1){const a=base+j*W+i;tri.push(a,a+W,a+1,a+1,a+W,a+W+1)}}
const C=16,cells=new Map();for(let t=0;t<tri.length;t+=3){const v=[0,1,2].map(k=>tri[t+k]*3),X=v.map(a=>pos[a]),Z=v.map(a=>pos[a+2])
 for(let i=Math.floor(Math.min(...X)/C);i<=Math.floor(Math.max(...X)/C);i++)for(let j=Math.floor(Math.min(...Z)/C);j<=Math.floor(Math.max(...Z)/C);j++){const k=i*65536+j;if(!cells.has(k))cells.set(k,[]);cells.get(k).push(t)}}
const top=(x,z)=>{let best=-1e9;for(const t of cells.get(Math.floor(x/C)*65536+Math.floor(z/C))||[]){const [a,b,c]=[0,1,2].map(k=>3*tri[t+k]),ax=pos[a],az=pos[a+2],bx=pos[b]-ax,bz=pos[b+2]-az,cx=pos[c]-ax,cz=pos[c+2]-az,D=bx*cz-bz*cx;if(!D)continue
 const u=((x-ax)*cz-(z-az)*cx)/D,v=(bx*(z-az)-bz*(x-ax))/D;if(u<-1e-9||v<-1e-9||u+v>1+1e-9)continue;best=Math.max(best,pos[a+1]*(1-u-v)+pos[b+1]*u+pos[c+1]*v)}return best}
let seed=ask.seed||1;const rnd=()=>{seed=(seed+0x6D2B79F5)|0;let t=Math.imul(seed^seed>>>15,1|seed);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}
// Up to 200 m behind either rail. Where the place lies on another part of the road, the page draws tarmac there: not a matter of this test.
const places=ask.places||[];while(!ask.places&&places.length<ask.random){const s=rnd()*track.length,side=rnd()<.5?-1:1;track.at(s,side*(track.rail(s,side)+.7+rnd()**1.5*199.3),q);if(track.nearest(q.x,q.z).past>.7)places.push([q.x,q.z])}
console.log(JSON.stringify(places.map(([x,z])=>{const r=track.nearest(x,z,400);return [x,z,top(x,z),r.past===Infinity?999:r.past]})))
