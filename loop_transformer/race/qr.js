// A QR code for a short text: bytes, error correction M, versions 1 to 10 (up to 213 bytes). Returns rows of true (dark) and false.
const PER=[10,16,26,18,24,16,18,22,22,26],BLOCKS=[1,1,1,2,2,4,4,4,5,5]      // correction bytes per block, and blocks, of level M
const times=(a,b)=>{let z=0;for(let i=7;i>=0;i--){z=z<<1^(z>>>7)*0x11d;z^=(b>>>i&1)*a}return z&255}
// Data bits that a symbol has room for, without the fixed patterns.
const room=v=>{let n=(16*v+128)*v+64;if(v>1){const a=Math.floor(v/7)+2;n-=(25*a-10)*a-55;if(v>6)n-=36}return n}
function correction(data,n){
 const g=Array(n).fill(0);g[n-1]=1;let r=1
 for(let i=0;i<n;i++){for(let j=0;j<n;j++){g[j]=times(g[j],r);if(j+1<n)g[j]^=g[j+1]}r=times(r,2)}
 const out=Array(n).fill(0);for(const b of data){const f=b^out.shift();out.push(0);g.forEach((x,i)=>out[i]^=times(x,f))}
 return out
}
const MASKS=[(x,y)=>(x+y)%2,(x,y)=>y%2,(x,y)=>x%3,(x,y)=>(x+y)%3,(x,y)=>(Math.floor(x/3)+Math.floor(y/2))%2,(x,y)=>x*y%2+x*y%3,(x,y)=>(x*y%2+x*y%3)%2,(x,y)=>((x+y)%2+x*y%3)%2]
export function qr(text){
 const bytes=[...new TextEncoder().encode(text)];let v=1,space=0
 for(;;v++){if(v>10)throw Error('Too long for a QR code');space=(room(v)>>3)-PER[v-1]*BLOCKS[v-1];if(4+(v<10?8:16)+8*bytes.length<=8*space)break}
 const bits=[],put=(x,n)=>{for(let i=n-1;i>=0;i--)bits.push(x>>>i&1)}
 put(4,4);put(bytes.length,v<10?8:16);bytes.forEach(b=>put(b,8));put(0,Math.min(4,8*space-bits.length));put(0,(8-bits.length%8)%8)
 for(let p=0xec;bits.length<8*space;p^=0xec^0x11)put(p,8)
 const data=[];for(let i=0;i<bits.length;i+=8)data.push(parseInt(bits.slice(i,i+8).join(''),2))
 // Blocks, the short ones first, and then a byte of each in turn.
 const raw=room(v)>>3,nb=BLOCKS[v-1],ne=PER[v-1],short=nb-raw%nb,len=Math.floor(raw/nb)-ne,blocks=[];for(let i=0,k=0;i<nb;i++){const d=data.slice(k,k+=len+(i>=short?1:0));blocks.push([d,correction(d,ne)])}
 const all=[];for(let i=0;i<=len;i++)for(const [d] of blocks)if(i<d.length)all.push(d[i]);for(let i=0;i<ne;i++)for(const [,e] of blocks)all.push(e[i])
 // The fixed patterns.
 const size=17+4*v,m=Array.from({length:size},()=>Array(size).fill(false)),fixed=m.map(r=>r.map(()=>false)),set=(x,y,on)=>{if(x>=0&&y>=0&&x<size&&y<size){m[y][x]=!!on;fixed[y][x]=true}}
 for(let i=0;i<size;i++){set(6,i,i%2===0);set(i,6,i%2===0)}
 for(const [cx,cy] of [[3,3],[size-4,3],[3,size-4]])for(let y=-4;y<=4;y++)for(let x=-4;x<=4;x++){const d=Math.max(Math.abs(x),Math.abs(y));set(cx+x,cy+y,d!==2&&d!==4)}
 if(v>1){
  const n=Math.floor(v/7)+2,step=Math.ceil((size-13)/(2*n-2))*2,at=[6];for(let p=size-7;at.length<n;p-=step)at.splice(1,0,p)
  at.forEach((cy,i)=>at.forEach((cx,j)=>{if(i===0&&(j===0||j===n-1)||i===n-1&&j===0)return;for(let y=-2;y<=2;y++)for(let x=-2;x<=2;x++)set(cx+x,cy+y,Math.max(Math.abs(x),Math.abs(y))!==1)}))
 }
 const about=mask=>{
  let r=mask;for(let i=0;i<10;i++)r=r<<1^(r>>>9)*0x537;const b=(mask<<10|r)^0x5412,bit=i=>b>>>i&1        // level M is 00
  for(let i=0;i<=5;i++)set(8,i,bit(i));set(8,7,bit(6));set(8,8,bit(7));set(7,8,bit(8));for(let i=9;i<15;i++)set(14-i,8,bit(i))
  for(let i=0;i<8;i++)set(size-1-i,8,bit(i));for(let i=8;i<15;i++)set(8,size-15+i,bit(i));set(8,size-8,true)
 }
 about(0)
 if(v>6){let r=v;for(let i=0;i<12;i++)r=r<<1^(r>>>11)*0x1f25;const b=v<<12|r;for(let i=0;i<18;i++){const x=size-11+i%3,y=Math.floor(i/3);set(x,y,b>>>i&1);set(y,x,b>>>i&1)}}
 // The data, in pairs of columns from the right, up and down in turn.
 let k=0;for(let right=size-1;right>0;right-=2){if(right===6)right=5;for(let n=0;n<size;n++)for(let j=0;j<2;j++){const x=right-j,y=(right+1&2)===0?size-1-n:n;if(!fixed[y][x]){m[y][x]=k<all.length*8&&!!(all[k>>3]>>>7-(k&7)&1);k++}}}
 // Of the eight masks the one with the fewest patterns that confuse a reader.
 const flip=n=>{for(let y=0;y<size;y++)for(let x=0;x<size;x++)if(!fixed[y][x]&&MASKS[n](x,y)===0)m[y][x]=!m[y][x]}
 const bad=()=>{
  let sum=0,dark=0;const lines=[...m,...m.map((_,x)=>m.map(r=>r[x]))]
  for(const l of lines){let run=1;for(let i=1;i<=size;i++)if(i<size&&l[i]===l[i-1])run++;else{if(run>4)sum+=run-2;run=1}
   const s='0000'+l.map(x=>+x).join('')+'0000';for(let i=s.indexOf('1011101');i>=0;i=s.indexOf('1011101',i+1))sum+=40*((s.slice(Math.max(0,i-4),i)==='0000')+(s.slice(i+7,i+11)==='0000'))}
  for(let y=0;y<size;y++)for(let x=0;x<size;x++){dark+=m[y][x];if(x&&y&&m[y][x]===m[y-1][x]&&m[y][x]===m[y][x-1]&&m[y][x]===m[y-1][x-1])sum+=3}
  return sum+10*Math.floor(Math.abs(dark*20/size/size-10))
 }
 let best=0,least=Infinity;for(let n=0;n<8;n++){flip(n);about(n);const s=bad();if(s<least){least=s;best=n}flip(n)}
 flip(best);about(best);return m
}
// The same as a drawing, with the quiet edge that readers need.
export function drawing(text){
 const m=qr(text),n=m.length+8,svg=document.createElementNS('http://www.w3.org/2000/svg','svg'),path=document.createElementNS(svg.namespaceURI,'path')
 svg.setAttribute('viewBox',`0 0 ${n} ${n}`);svg.setAttribute('shape-rendering','crispEdges');svg.setAttribute('role','img');svg.setAttribute('aria-label','QR code with the address and the code')
 path.setAttribute('d',m.map((r,y)=>r.map((on,x)=>on?`M${x+4} ${y+4}h1v1h-1z`:'').join('')).join(''));svg.append(path);return svg
}
