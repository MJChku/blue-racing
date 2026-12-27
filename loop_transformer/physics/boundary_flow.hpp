#pragma once
#include "motion.hpp"
namespace phys {
// Half-space Gaussian momentum wake. Integral of rho u (U-u) equals drag.
struct MomentumWake {
 double amplitude,wy,wz;
 double deficit(double lateral,double height)const{
  double y=lateral/wy,z=height/wz;
  return amplitude*std::exp(-.5*(y*y+z*z));
 }
};
inline MomentumWake momentum_wake(double speed,double drag_area,double width,double height,double downstream){
 double wy=.4*width+.045*downstream,wz=.5*height+.035*downstream;
 double c=std::clamp(drag_area/(pi*wy*wz),0.,.95);
 return {speed*c/(1+std::sqrt(1-c)),wy,wz};
}
// Potential flow about a cylinder. Increment at (lateral, axial), undisturbed flow along z.
inline V dipole_flow(double speed,double radius,double x,double z){
 double d=x*x+z*z;if(d<=radius*radius || d==0)return {};
 double k=speed*radius*radius/(d*d);return {-2*k*x*z,0,k*(x*x-z*z)};
}
// First-order deposition / removal per distance travelled. Bounded implicit update.
inline double coverage(double current,double target,double distance,double path){
 return (path*current+distance*target)/(path+distance);
}
// Drained Mohr-Coulomb shear limit, N for area in m² and cohesion in Pa.
inline double soil_shear(double normal,double area,double cohesion,double friction){
 return cohesion*area+normal*friction;
}
// Compaction work per travel distance: mean bearing stress times swept frontal section.
inline double rut_resistance(double pressure,double width,double depth){return pressure*width*depth;}
}
