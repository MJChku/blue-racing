// What can be seen from a place on the circuit: hills, and woods more than forty metres deep, hide what stands behind them.
//
// Interface: const sight=createSight(track,relief) with the heights that light.js has collected; sight.look(x,y,z) every picture, sight.turn grows when the answer
// has changed; sight.sees(x,z,top) says whether the point at height top can be seen. In doubt it says yes. A look costs about a millisecond, once every eight metres.
const WAYS=256,RINGS=[];for(let r=8;r<4200;r+=Math.max(4,r*.055))RINGS.push(r)
const RING=new Uint8Array(1101);for(let i=0,k=0;i<RING.length;i++){while(k<RINGS.length-1&&RINGS[k+1]<=i*4)k++;RING[i]=k}
export function createSight(track,{W,H,px,ground}){
 const N=RINGS.length,edge=new Float32Array(WAYS*N),road=new Uint8Array(W*H),at={x:1e9,y:0,z:0},cs=[],sn=[];for(let a=0;a<WAYS;a++){cs.push(Math.cos(a/WAYS*Math.PI*2));sn.push(Math.sin(a/WAYS*Math.PI*2))}
 // Under the crowns over the road one sees along it.
 for(let i=0;i<track.n;i++)for(const t of [0,.5]){const s=(i+t)*track.length/track.n,l=track.rail(s,-1)+2,r=track.rail(s,1)+2,b=Math.min(track.n-1,i+1);for(let y=-l;y<=r;y+=1.5){const x=track.x[i]*(1-t)+track.x[b]*t-track.tz[i]*y,z=track.z[i]*(1-t)+track.z[b]*t+track.tx[i]*y,a=Math.floor((x-track.ox)/px),c=Math.floor((z-track.oz)/px);if(a>=0&&c>=0&&a<W&&c<H)road[c*W+a]=1}}
 const self={turn:0,on:true,at,
  look(x,y,z){
   if((x-at.x)**2+(z-at.z)**2<64&&Math.abs(y-at.y)<2.5)return
   at.x=x;at.y=y;at.z=z;self.turn++;const eye=y+1.5-track.base
   for(let a=0;a<WAYS;a++){let hide=-9,run=0,low=9;for(let k=0;k<N;k++){
    const r=RINGS[k],i=Math.floor((x+cs[a]*r-track.ox)/px),j=Math.floor((z+sn[a]*r-track.oz)/px);edge[a*N+k]=hide;if(i<0||j<0||i>=W||j>=H)continue
    const q=j*W+i,g=ground[q*2],c=road[q]?g:ground[q*2+1],step=k?r-RINGS[k-1]:r
    if(r>24)hide=Math.max(hide,(g-1-eye)/r)
    if(c-g>5){run+=step;low=Math.min(low,(g+(c-g)*.78-eye)/r);if(run>40){hide=Math.max(hide,low);run=0;low=9}}else{run=0;low=9}}}
  },
  sees(x,z,top){
   if(!self.on)return true
   const dx=x-at.x,dz=z-at.z,r=Math.hypot(dx,dz);if(r<45||r>4100)return r<45
   const a=Math.round(Math.atan2(dz,dx)/(Math.PI*2)*WAYS)+WAYS,k=Math.max(0,RING[Math.floor(r/4)]-1),h=Math.min(edge[(a-1)%WAYS*N+k],edge[a%WAYS*N+k],edge[(a+1)%WAYS*N+k])
   return (top+1-at.y)/r>h
  }}
 return self
}
