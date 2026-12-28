// The air behind the cars: it bends grass and leaves beside the road and lifts what has fallen on it.
//
// Interface: const wake=createWake(scene,track,woods); wake.frame(dt,list) once per picture, before the scene is drawn. list: the cars as the engine reports
// them. Only their place, speed and direction are read; nothing here acts on a car. woods(s,side) says how much forest stands beside the road.
import * as T from './assets/three.js'
import {GROW} from './forest.js'
import {hazy} from './world.js'

const SPAN=2.4
export function createWake(scene,track,woods,max=240){
 const leaf=new T.BufferGeometry();leaf.setAttribute('position',new T.Float32BufferAttribute([0,0,-.040, .022,.006,0, -.022,.006,0, 0,0,.040],3));leaf.setAttribute('normal',new T.Float32BufferAttribute([0,1,0,0,1,0,0,1,0,0,1,0],3));leaf.setIndex([0,2,1,1,2,3])
 const mesh=new T.InstancedMesh(leaf,hazy(new T.MeshStandardMaterial({side:T.DoubleSide,roughness:.85})),max),p=new Float32Array(max*3),v=new Float32Array(max*3),life=new Float32Array(max),low=new Float32Array(max),spin=new Float32Array(max*3),m=new T.Matrix4(),q=new T.Quaternion(),e=new T.Euler(),at=new T.Vector3(),one=new T.Vector3(),hue=new T.Color(),HUES=['#7a5526','#8f6a2c','#5d3d1d','#6e7a2c','#a07c38'].map(c=>new T.Color(c)),spot={}
 mesh.frustumCulled=false;mesh.receiveShadow=true;mesh.visible=false;scene.add(mesh);let next=0,debt=0,random=9;const rand=(a=0,b=1)=>{random=random*16807%2147483647;return a+(b-a)*random/2147483647}
 return {mesh,frame(dt,list){
  const W=GROW.wake.value,fast=[...list].filter(c=>c.v>14&&!c.garage);for(let i=0;i<4;i++){const c=fast[i];if(!c){W[i].z=0;continue}track.at(c.s-3,c.y,spot);W[i].set(spot.x,spot.z,Math.min(1.6,(c.v/45)**2),Math.atan2(spot.tz,spot.tx))}
  for(const c of fast){
   const wood=Math.max(woods(c.s,-1),woods(c.s,1));debt+=dt*wood*wood*Math.min(1,(c.v/50)**2)*26
   while(debt>1){debt--;const side=rand()<.5?-1:1,y=c.y+side*rand(.5,2.4);track.at(c.s-rand(1.5,4.5),y,spot);const i=next,k=i*3;next=(i+1)%max;life[i]=SPAN*rand(.6,1);p[k]=spot.x;p[k+1]=spot.y+.03;p[k+2]=spot.z;low[i]=spot.y+.012
    const along=c.v*rand(.12,.42),out=side*rand(.3,2.6);v[k]=spot.tx*along-spot.tz*out;v[k+1]=rand(.8,3.4);v[k+2]=spot.tz*along+spot.tx*out;for(let j=0;j<3;j++)spin[k+j]=rand(-9,9);mesh.setColorAt(i,hue.copy(HUES[Math.floor(rand(0,4.99))]));mesh.instanceColor.needsUpdate=true}
  }
  let any=false;for(let i=0;i<max;i++){const k=i*3;if(life[i]<=0){m.makeScale(0,0,0);mesh.setMatrixAt(i,m);continue}
   any=true;life[i]-=dt;const drag=Math.exp(-dt*1.7);v[k]*=drag;v[k+2]*=drag;v[k+1]=(v[k+1]+1.1)*drag-1.1-dt*1.2;for(let j=0;j<3;j++)p[k+j]+=v[k+j]*dt;if(p[k+1]<low[i]){p[k+1]=low[i];v[k]*=.6;v[k+2]*=.6;v[k+1]=0}
   const t=life[i],still=p[k+1]<=low[i];q.setFromEuler(e.set(still?0:spin[k]*t,spin[k+1]*t,still?0:spin[k+2]*t));m.compose(at.set(p[k],p[k+1],p[k+2]),q,one.setScalar(Math.min(1.25,life[i]*5)));mesh.setMatrixAt(i,m)}
  mesh.visible=any;if(any)mesh.instanceMatrix.needsUpdate=true
 }}
}
