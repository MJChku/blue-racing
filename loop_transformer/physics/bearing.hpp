#pragma once
// Journals in oil: viscosity of the oil, the path of a loaded journal in its shell, the metal that touches, heat and flow. SI units.
#include <algorithm>
#include <cmath>
#include "geometry.hpp"

namespace phys {
// Kinematic viscosity (m^2/s) at T (K) from the two on a data sheet, at 40 and 100 C: log log(v + .7) falls linearly with log T, v in mm^2/s (Walther, ASTM D341).
double oil_viscosity(double temperature,double at40,double at100);
// Steady load W (N) of a short journal bearing at eccentricity ratio e, half film (Ocvirk): W = mu U L^3/(4 c^2) e/(1-e^2)^2 sqrt(16 e^2 + pi^2 (1-e^2)).
double short_bearing_load(double mu,double surface_speed,double length,double clearance,double e);
// Friction torque (N m) of the film (Petroff, with Ocvirk's eccentricity term): 2 pi mu w R^3 L/(c sqrt(1-e^2)).
inline double film_torque(double mu,double speed,double radius,double length,double clearance,double e){
 return 2*pi*mu*speed*radius*radius*radius*length/(clearance*std::sqrt(std::max(1e-4,1-e*e)));}
// Nominal pressure (Pa) between two rough faces h apart: K E F(h/s), F = 4.4086e-5 (4 - h/s)^6.804 (Greenwood and Tripp 1971, fit of Hu 1994).
inline double asperity_pressure(double film,double roughness,double stiffness){
 const double x=4-film/roughness;return x<=0?0:stiffness*4.4086e-5*std::pow(x,6.804);}

struct JournalBearing{
 double radius,length,clearance;                 // m, radial clearance
 double roughness=.45e-6,stiffness=1.6e8;        // m, both faces together; Pa, 16 sqrt2/15 pi (s b n)^2 sqrt(s/b) E' for ground steel on a soft overlay
 double feed=.34;                                // oil conductance of the supply: flow = feed c^3 p/mu
 double friction=.10;                            // of metal in contact
};
struct BearingOil{double temperature,at40,at100;   // K, m^2/s
 double pressure,supply;                          // Pa at the feed hole; 0 to 1, share of the film that gets oil
 double thinning=.85;};                           // of the viscosity at 1e6 /s and more
struct BearingMotion{
 double least_film,torque,contact,flow,film_temperature;   // m; N m mean; N mean load on metal; m^3/s mean; K
};
// Path of the journal under a load that repeats after `count` steps of `dt`: Booker's mobility method (1965) for the short bearing,
// de/dt = F (c/R)^2/(mu L D) M + w x e. `turn` is the mean angular speed of journal and shell, `slip` their difference.
BearingMotion journal_path(const JournalBearing& b,const BearingOil& oil,const double* fx,const double* fy,int count,double dt,double turn,double slip);
}
