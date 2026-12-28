#pragma once
#include <algorithm>
#include <cmath>
// What a weakly pressed seal lets through, and how a crank drive shakes. Screws are in fastening.hpp. SI units.
namespace phys {
// A force swings on a body of mass m1 that hangs on a spring k and a damper c on a second free body m2. `on` is the share of the force that goes
// through them, `left` the share that still shakes the first body, both as amplitudes.
struct Isolation {double on,left;};
inline Isolation isolation(double k,double c,double m1,double m2,double w){
 const double mu=m1*m2/(m1+m2),share=mu/m1,re=k-mu*w*w,im=c*w,size=std::max(1e-300,re*re+im*im);
 const double a=share*(k*re+im*im)/size,b=share*im*(re-k)/size;return {std::hypot(a,b),std::hypot(1-a,b)};
}
// Second harmonic of the force of a slide driven by a crank (mass m, throw r, rod l), N.
inline double second_harmonic(double mass,double radius,double rod,double speed){return mass*radius*speed*speed*radius/rod;}
// A flat seal under pressure. The fluid pushes the faces apart over `area`; what is left of the clamp has to press the seal with `factor` times
// the pressure over its own `contact` area. Below that the fluid finds the unevenness `gap` around the perimeter.
struct Seal {double clamp,area,contact,perimeter,factor,gap;};
inline double seal_opening(const Seal& a,double pressure){
 if(pressure<=0)return 0;
 const double need=a.factor*pressure*a.contact,left=a.clamp-pressure*a.area;
 return a.perimeter*a.gap*(need>0?std::clamp(1-left/need,0.,1.):double(left<=0));
}
} // namespace phys
