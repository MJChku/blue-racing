// The run of cloth.cpp for the page: node tools/shop/cloth.mjs RUN OUT [every n-th row] [every n-th thread]. Places in units of 20 micrometres (30 for cloth that is longer than 0.6 m), normals in 127ths.
// Head: rows, threads, angles; the angles in degrees; how far each row lies along the limb, 0.1 mm; then for every angle the places and the normals.
import {readFileSync,writeFileSync} from 'node:fs'
const [,,from,out,a=2,b=2]=process.argv,f=readFileSync(from),d=new Float32Array(f.buffer.slice(f.byteOffset,f.byteOffset+f.length)),[R,C,A]=d,rows=[],cols=[]
for(let i=0;i<R-1;i+=+a)rows.push(i);rows.push(R-1);for(let j=0;j<C;j+=+b)cols.push(j)
// The run has more threads than the page: a soft pass first, so that a sharp fold does not turn into teeth. The band and the ends stay.
const at=(k,r,c)=>4+A+R+(k*R*C+r*C+(c+C)%C)*6;
{const e=d.slice();for(let pass=0;pass<2;pass++){const f=e.slice();for(let k=0;k<A;k++)for(let r=8;r<R-1;r++)for(let c=0;c<C;c++)for(let i=0;i<6;i++){const q=at(k,r,c);e[q+i]=.25*(f[q+i]*1+f[at(k,r-1,c)+i]*.5+f[at(k,r+1,c)+i]*.5+f[at(k,r,c-1)+i]+f[at(k,r,c+1)+i])}}d.set(e)}
const unit=d[4+A+R-1]>.6?3e-5:2e-5,o=[],w=(x)=>{const q=Math.round(x);o.push(q&255,q>>8&255)};w(rows.length);w(cols.length);w(A);for(let i=0;i<A;i++)w(d[4+i]);for(const r of rows)w(d[4+A+r]*1e4)
for(let k=0;k<A;k++)for(const part of [0,1])for(const r of rows)for(const c of cols){const q=4+A+R+(k*R*C+r*C+c)*6;for(let i=0;i<3;i++)part?o.push(Math.round(d[q+3+i]*127)&255):w(d[q+i]/unit)}
writeFileSync(out,Buffer.from(o));console.log(rows.length,'x',cols.length,o.length,'bytes')
