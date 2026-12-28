// How a person strapped into the seat follows the car: accelerations of the seat in m/s² (right, forward), movements in metres (right, forward).
// The trunk against backrest and belts moves as one mass on a spring of about 3.5 Hz: Fairley and Griffin 1990, J. Sound Vib. 139, 299, apparent mass of seated people
// fore and aft, one resonance once a backrest holds the back. Its damping of .4 is an estimate.
// The head turns on the neck: 22 N m/rad and 2.4 N m s/rad, the stiff end of Simoneau, Denninger and Hain 2008, J. Biomech. 41, 2097, for a loaded neck. Head and helmet
// have 6 kg at .155 m, together .18 kg m². That gives 1.8 Hz, between the 1.3 Hz of relaxed necks (Willinger 2005, J. Sound Vib. 280) and the 2.1 Hz of Peng 1996.
// The muscles take over what lasts: four fifths of a steady acceleration, a third of a second later (estimate). To the sides the seat holds shoulders and helmet.
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x))
const NECK=.155,KG=6,INERTIA=.18,STIFF=22,VISCOUS=2.4,HELD=.8,LATE=.35,SIDE=.35
const TRUNK={k:(3.5*6.283)**2,c:2*.4*3.5*6.283,share:1,held:0,x:[-.05,.05],z:[-.02,.07]},HEAD={k:STIFF/INERTIA,c:VISCOUS/INERTIA,share:KG*NECK*NECK/INERTIA,held:HELD,x:[-.04,.04],z:[-.02,.055]}      // headrest and neck restraint
export const LEVER=1.28                                    // the neck stands this much further from the hips than the middle of the trunk
export class Occupant{
 constructor(){this.trunk={x:0,z:0,vx:0,vz:0};this.head={x:0,z:0,vx:0,vz:0};this.slow={x:0,z:0};this.eyes={x:0,y:0,z:0}}
 spring(s,m,axis,a,h){const v='v'+axis,g=-m.share*(axis==='x'?SIDE:1)*a-m.k*s[axis]-m.c*s[v];s[v]+=g*h;s[axis]+=s[v]*h;const [lo,hi]=m[axis];if(s[axis]<lo||s[axis]>hi){s[axis]=clamp(s[axis],lo,hi);s[v]*=-.15}return g}
 step(dt,right,forward){
  const n=Math.max(1,Math.ceil(Math.min(dt,.1)/.004)),h=Math.min(dt,.1)/n
  for(let i=0;i<n;i++)for(const [axis,a] of [['x',right],['z',forward]]){
   const base=a+LEVER*this.spring(this.trunk,TRUNK,axis,a,h);this.slow[axis]+=(a-this.slow[axis])*h/LATE;this.spring(this.head,HEAD,axis,base-HELD*this.slow[axis],h)}
  return this
 }
 // Where the eyes go, for a camera in a seat: `share` of it, since a picture that moves as much as a real head makes one ill.
 look(dt,right,forward,share){this.step(dt,right,forward);const {trunk:b,head:h}=this;const e=this.eyes;e.x=share*(b.x*LEVER+h.x);e.y=-share*.5*(h.x*h.x+h.z*h.z)/NECK;e.z=share*(b.z*LEVER+h.z);return e}
 rest(){for(const s of [this.trunk,this.head,this.slow])for(const k in s)s[k]=0}
}
export const NOD=1/NECK                                    // rad of the head for a metre
