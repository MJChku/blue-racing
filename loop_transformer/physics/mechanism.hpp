#pragma once
// Crank and cam mechanisms with their one-sided contacts. SI units, angles in radians.
#include <algorithm>
#include <cmath>
#include <vector>
#include "motion.hpp"

namespace phys {

// Crank of radius r and connecting link of length l; the slide moves on a line through the crank centre.
// Angle zero is the far dead centre. `drop` is the distance back from there.
struct SliderCrank {
 double r,l;
 double drop(double a)const{double s=r*std::sin(a);return r*(1-std::cos(a))+l-std::sqrt(l*l-s*s);}
 double slope(double a)const{double s=std::sin(a),c=std::cos(a),q=std::sqrt(l*l-r*r*s*s);return r*s+r*r*s*c/q;}      // m/rad
 double curvature(double a)const{double s=std::sin(a),c=std::cos(a),q=std::sqrt(l*l-r*r*s*s);   // m/rad^2
  return r*c+r*r*((c*c-s*s)/q+r*r*s*s*c*c/(q*q*q));}
 double tilt(double a)const{return std::asin(r*std::sin(a)/l);}      // of the link against the line of travel
};
inline double mean_slide_speed(double stroke,double turns_per_second){return 2*stroke*turns_per_second;}

// Follower displacement of a polynomial cam (Dudley 1948; Norton, Cam Design and Manufacturing Handbook):
// h = L (1 + sum C_i x^e_i), x = |angle|/half. With C_i = -prod_{j!=i} e_j/(e_j-e_i) the first n-1 derivatives vanish at x = 1.
// A wide shallow parabola under the lobe adds a clearance ramp: `ramp` high where the lobe begins, `run` long, nearly constant in speed.
struct LiftProfile {
 static constexpr double e[5]={2,10,18,26,34};
 double lift=0,half=1,crown=0,run=.3,c[5]{};
 LiftProfile()=default;
 LiftProfile(double lift_,double half_,double ramp_,double run_):lift(lift_),half(half_),
  crown(ramp_/(1-half_*half_/((half_+run_)*(half_+run_)))),run(run_){
  for(int i=0;i<5;i++){c[i]=-1;for(int j=0;j<5;j++)if(j!=i)c[i]*=e[j]/(e[j]-e[i]);}}
 struct Point {double height,slope,curvature;}; // m, m/rad, m/rad^2
 Point at(double angle)const;
 double height()const{return lift+crown;}
 double span()const{return half+run;}           // the follower rests on the base circle beyond this
};

// One mass pressed on a cam by a spring, free to leave it. The contact is rigid and only pushes; the seat under
// the mass is rigid too. `play` is the gap to the base circle. Displacements are along the travel of the mass.
struct Follower {
 double mass,rate,load,play;          // kg, N/m, N with the mass on its seat, m
 double restitution=.25;              // of steel on a seat at about 1 m/s (estimate)
};
struct FollowerMotion {
 double least_force=1e300;            // N, contact force; negative values are the pull the contact lacked
 double seating_speed=0;              // m/s, first landing on the seat
 double flight=0;                     // greatest distance from the cam surface while open, m
 double mean_force=0;                 // N, over a whole turn
 double top=0;                        // m
};
// Turns the cam at `speed` rad/s and records the displacement at `count` equal angles over [-reach, reach].
FollowerMotion follow(const Follower& f,const LiftProfile& cam,double speed,double reach,int count,double* displacement);
// Speed (rad/s) up to which spring force beats inertia everywhere on the lobe. Infinite if it never needs to pull.
double lift_off_speed(const Follower& f,const LiftProfile& cam);

// End gap of a split ring of diameter D when ring and bore have grown by their own strains: g = g0 - pi D (e_ring - e_bore). Negative: the ends press.
inline double end_gap(double cold,double diameter,double ring_strain,double bore_strain){return cold-pi*diameter*(ring_strain-bore_strain);} // m
// Pressure of a thin ring on its bore once its ends have met with `overlap` left over: hoop strain overlap/(pi D), p = E e t/(D/2).
inline double ring_pressure(double overlap,double diameter,double thickness,double modulus){
 return overlap<=0?0:modulus*overlap/(pi*diameter)*thickness/(.5*diameter);} // Pa
// Depth lost per second by sliding under pressure p at speed v (Archard 1953): k p v / H.
inline double archard_rate(double coefficient,double pressure,double speed,double hardness){return coefficient*pressure*speed/hardness;} // m/s
// Speed at which a slide of mass m and a mass m2 on the crank pin pull with force F at the far dead centre, F = r w^2 (m (1 + r/l) + m2).
inline double inertia_speed(const SliderCrank& c,double slide,double pin,double force){
 return std::sqrt(std::max(0.,force)/std::max(1e-9,slide*c.curvature(0)+pin*c.r));} // rad/s

// Creep rupture (Larson and Miller 1952): T (C + log10 t) = P with t in hours and T in kelvin.
inline double rupture_time(double temperature,double parameter,double constant=20){
 return 3600*std::pow(10.,std::min(60.,parameter/std::max(1.,temperature)-constant));} // s
}
