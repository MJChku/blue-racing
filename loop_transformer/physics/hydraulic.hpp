#pragma once
#include <algorithm>
#include <cmath>
#include "heat.hpp"

// Force through a liquid: a piston pushes a volume, and the pressure is what the volume finds at the other end.
namespace phys {
constexpr double atmosphere=101325;
// What one line takes in before it stands at the gauge pressure p, m^3: the way of the pistons to the work, the give of walls and liquid, gas bubbles
// (Boyle) and vapour, which stays at its own pressure until it has all turned to liquid.
struct LineDemand {
 double gap=0,seal=1e5,give=0,gas=0,vapour=0,boil=1e4;   // m^3; Pa that move the pistons; m^3/Pa; m^3 at rest; m^3; Pa gauge
 double volume(double p)const{p=std::max(0.,p);return gap*std::min(1.,p/seal)+give*p+gas*p/(atmosphere+p)+vapour*std::min(1.,p/boil);}
 double rate(double p)const{p=std::max(0.,p);const double q=atmosphere+p;return (p<seal?gap/seal:0)+give+gas*atmosphere/(q*q)+(p<boil?vapour/boil:0);}
};
// Pressure of a pump piston that is pushed with `pressure` times its area and can give `supply` to two lines. At its end stop it can give no more.
inline double master_pressure(double pressure,double supply,const LineDemand& a,const LineDemand& b){
 if(a.volume(pressure)+b.volume(pressure)<=supply)return pressure;
 double low=0,high=pressure;for(int k=0;k<24;k++){const double m=.5*(low+high);(a.volume(m)+b.volume(m)>supply?high:low)=m;}
 return low;
}
// A limb that presses on something that yields. A contracting muscle gives less force the faster it shortens; for the stretching of a whole leg that is a
// straight line from the greatest standing force F0 to the greatest speed v0 (Bobbert 2012, Alcazar and others 2018). The nerves switch the muscle on
// with a time constant, and near the wanted force they hold it there. `yielding` is what the thing gives way, m/N. Returns the new force.
struct Limb {double strength=1900,speed=2.0,activation=.048;       // N, m/s, s (20.8 Hz fresh)
 double press(double force,double wanted,double yielding,double dt)const{
  wanted=std::min(std::max(0.,wanted),strength);const double ask=(wanted-force)/activation,soft=std::max(yielding,3e-6);
  // Withdrawn, it falls behind at its greatest speed at most.
  const double most=ask>0?speed*std::max(0.,1-force/strength)/soft:speed/soft;
  return std::max(0.,force+dt*std::copysign(std::min(std::abs(ask),most),ask));}
};
// Slow flow through a round pipe, Pa per m^3/s (Hagen and Poiseuille).
inline double pipe_resistance(double viscosity,double length,double radius){return 8*viscosity*length/(3.14159265358979*radius*radius*radius*radius);}
// Boiling point at one atmosphere of a liquid with some water in it: both vapours together reach the pressure of the air (Raoult), but the liquid binds
// the water, so that it presses with `activity` times its share of the molecules. K; `water` in kg per kg; molar masses in kg/mol.
inline double steam_pressure(double T){return atmosphere*std::exp(2.26e6/461.5*(1/373.15-1/T));}
inline double molar_share(double water,double molar){const double w=water/.018;return w/(w+(1-water)/molar);}
inline double wet_boiling(double dry,double latent,double molar,double water,double activity){
 const double x=molar_share(water,molar);double low=373.15,high=std::max(dry,374.);
 if(water<=0)return dry;
 for(int k=0;k<50;k++){const double T=.5*(low+high),p=x*activity*steam_pressure(T)+(1-x)*atmosphere*std::exp(latent*molar/8.314*(1/dry-1/T));(p>atmosphere?high:low)=T;}
 return .5*(low+high);
}
// That activity, from one measured pair of dry and wet boiling points.
inline double water_activity(double dry,double latent,double molar,double water,double wet){
 const double x=molar_share(water,molar);return (atmosphere-(1-x)*atmosphere*std::exp(latent*molar/8.314*(1/dry-1/wet)))/(x*steam_pressure(wet));}
// A little liquid that is heated under a pressure that changes. Vapour that forms has the pressure of its own temperature.
struct BoilingLiquid {
 double boiling,cp,latent,gas_constant,density;          // K at one atmosphere, J/(kg K), J/kg, J/(kg K), kg/m^3
 double boils_at(double absolute)const{return saturation_temperature(absolute,atmosphere,boiling,gas_constant,latent);}
 double pressure_at(double T)const{return atmosphere*std::exp(latent/gas_constant*(1/boiling-1/T));}
 PhaseState step(PhaseState s,double mass,double energy,double absolute)const{return phase_heat(s,{boils_at(absolute),cp,cp,latent},mass,energy);}
 double vapour(PhaseState s,double mass)const{return s.vapor_fraction*mass*gas_constant*s.temperature/pressure_at(s.temperature);}
};
}
