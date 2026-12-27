#pragma once
#include <algorithm>
#include <cmath>
// Clamped joints that have lost their clamp: how far the faces slide, and what a weakly pressed seal lets through. SI units.
namespace phys {
// Force that still presses the faces together. The bolt feels `share` of an outside pull, the faces give up the rest.
inline double face_load(double clamp,double pull,double share){return std::max(0.,clamp-(1-share)*std::max(0.,pull));}
// Amplitude of a loose part whose support shakes with this acceleration: it stays behind, up to the room it has.
inline double loose_reach(double acceleration,double frequency,double room){
 const double w=6.283185307179586*frequency;return w>0?std::min(room,acceleration/(w*w)):0.;
}
// Metres slid per second by faces that shake to and fro.
inline double slide_rate(double reach,double frequency){return 4*reach*frequency;}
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
