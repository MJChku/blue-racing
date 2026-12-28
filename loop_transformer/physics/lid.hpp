// A row of closed chambers under one lid that may lift. Gas is pressed together, burns, and pushes on piston and lid; through the gap under the lid it
// gets out at the speed of sound, and with it goes the work it would have done and the force that lifts the lid.
#pragma once
#include <algorithm>
#include <cmath>
namespace phys {
struct LidCylinder {
 double bore=0,ratio=1,volume=0;                        // m; swept and clearance volume over the latter; clearance volume, m3
 double area()const{return .7853981633974483*bore*bore;}
 double edge()const{return 3.141592653589793*bore;}
 // Volume over clearance volume at an angle from the top, of a long rod.
 double room(double angle)const{return 1+.5*(ratio-1)*(1-std::cos(angle));}
};
struct Shot {
 double angle=-1.5707963267948966,left=1,work=0,whole=0,share=1;      // of the crank from the top; share of the gas that is still inside; work of this shot over that of a tight chamber; the same of the last full one
 // One step of `turn` radians in h seconds with a gap that opens at `speed`. `squeezed`: pressure at the top without fire, `fired`: with it, `outside`; Pa.
 // Gives the mean force that lifts the lid, N. The chambers take turns, one in each half turn; what the others hold is a few percent and left out.
 double advance(const LidCylinder& c,double turn,double h,double gap,double speed,double squeezed,double fired,double outside,double sound){
  if(h<=0 || !(turn>1e-9))return 0;
  constexpr double half=1.5707963267948966,burn=.26,expand=1.32,choked=.67,coefficient=.7;      // the fire lasts 15 degrees past the top; both numbers of a gas jet from a sharp slit
  const int n=std::clamp(int(std::ceil(turn/.05)),4,64);const double da=turn/n,dt=h/n;double force=0;
  for(int k=0;k<n;k++){
   const double v0=c.room(angle),v1=c.room(angle+da),mid=angle+.5*da,v=.5*(v0+v1),heat=1+(std::max(1.,fired/std::max(1.,squeezed))-1)*std::clamp(mid/burn,0.,1.);
   const double full=squeezed*std::pow(v,-expand)*heat,wide=std::max(0.,gap+speed*(k+.5)*dt);
   const double rate=coefficient*choked*sound*c.edge()*wide/(c.volume*v),least=std::min(1.,outside/std::max(1.,full));      // flow out over what is inside
   left=std::max(std::min(left,least),left*std::exp(-rate*dt));
   const double p=full*left-outside;force+=p*c.area()/n;work+=p*(v1-v0);whole+=(full-outside)*(v1-v0);angle+=da;
   if(angle>=half){share=whole>0?std::clamp(work/whole,0.,1.):left;angle-=2*half;left=1;work=whole=0;}}
  return force;
 }
};
// Two faces a gap apart open a slit round every passage that crosses them, and the passage itself is the most that opens.
inline double slit(double area,double perimeter,double gap){return std::min(area,perimeter*std::max(0.,gap));}
}
