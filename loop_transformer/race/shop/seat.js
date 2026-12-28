import * as T from '../assets/three.js'
// The catalogue seats every head on the drawn parts. Only the modelled body panels are unknown to it, so there put the head where its
// axis leaves the panel, if that is within a few millimetres: count the faces the axis
// crosses, out as +1 and in as -1. A positive sum means the head is buried; a face just behind it means that it floats.
const o0=new T.Vector3(),d0=new T.Vector3(),q0=new T.Quaternion()
export const cross=[]
export function crossings(p,origin,along,least){
  q0.copy(p.q).invert();o0.copy(origin).sub(p.at).applyQuaternion(q0);d0.copy(along).applyQuaternion(q0)
  for(const g of p.mesh){
   const a=g.attributes.position.array,x=g.index?.array,n=x?x.length:a.length/3
   for(let i=0;i<n;i+=3){
    const A=(x?x[i]:i)*3,B=(x?x[i+1]:i+1)*3,C=(x?x[i+2]:i+2)*3,ax=a[A],ay=a[A+1],az=a[A+2],ux=a[B]-ax,uy=a[B+1]-ay,uz=a[B+2]-az,vx=a[C]-ax,vy=a[C+1]-ay,vz=a[C+2]-az
    const hx=d0.y*vz-d0.z*vy,hy=d0.z*vx-d0.x*vz,hz=d0.x*vy-d0.y*vx,det=ux*hx+uy*hy+uz*hz;if(det>-1e-13&&det<1e-13)continue
    const wx=o0.x-ax,wy=o0.y-ay,wz=o0.z-az,u=(wx*hx+wy*hy+wz*hz)/det;if(u<0||u>1)continue
    const kx=wy*uz-wz*uy,ky=wz*ux-wx*uz,kz=wx*uy-wy*ux,v=(d0.x*kx+d0.y*ky+d0.z*kz)/det;if(v<0||u+v>1)continue
    const t=(vx*kx+vy*ky+vz*kz)/det;if(t>least)cross.push([t,det<0?1:-1])   // det<0: the ray leaves through this face
   }
  }
}
export function seatHead(s,near,most=.012){
 cross.length=0;for(const p of near)if(p)crossings(p,s.pos,s.axis,-.03)
 if(!cross.length)return
 cross.sort((a,b)=>a[0]-b[0]);let inside=0,behind=-1;for(const [t,w] of cross)if(t>1e-4)inside+=w;else if(w>0)behind=t
 if(inside>0){for(const [t,w] of cross)if(t>1e-4&&(inside-=w)<=0){if(t<most)s.pos.addScaledVector(s.axis,t);return}}
 else if(behind>-.012&&behind<-.0008)s.pos.addScaledVector(s.axis,behind)
}
