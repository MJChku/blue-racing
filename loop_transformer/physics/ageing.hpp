#pragma once
#include <algorithm>
#include <cmath>
// How matter grows old: by heat, by load cycles, by swings of temperature, by what a filter catches and a liquid takes up. SI units, temperatures in K.
namespace phys {
// Seconds at `reference` that age a material as much as one second at `temperature` (Arrhenius 1889), activation energy E in J/mol.
inline double heat_ageing(double temperature,double reference,double energy){
 return std::exp(energy/8.314462618*(1/reference-1/std::max(1.,temperature)));
}
// n cycles at `load` use up as much life as this many at the reference load (Palmgren 1924, Miner 1945), with cycles to failure ~ load^-m (Basquin 1910).
inline double load_cycles(double n,double load,double reference,double m){
 const double x=std::abs(load)/reference;return x>0?n*std::exp(m*std::log(x)):0.;
}
inline double cubed(double x){return x*x*x;}
// Half swings of a temperature that turns by at least `least`, for thermal fatigue: life ~ swing^-c (Coffin 1954, Manson 1953).
struct HeatSwings {
 double low=0,high=0;bool rising=true,begun=false;
 // The size of the swing up that has just ended, otherwise 0.
 double follow(double temperature,double least){
  if(!begun){low=high=temperature;begun=true;return 0;}
  if(rising){
   if(temperature>=high){high=temperature;return 0;}
   if(high-temperature<least)return 0;
   const double swing=high-low;rising=false;low=temperature;return swing>least?swing:0;
  }
  if(temperature<=low){low=temperature;return 0;}
  if(temperature-low>=least){rising=true;high=temperature;}
  return 0;
 }
};
// Flow at equal pressure through a filter whose cake has grown to `cake` times the resistance of the clean medium (Darcy; Ruth 1935).
inline double clogged_flow(double cake){return 1/(1+std::max(0.,cake));}
// Viscosity of a mixture: logarithms add by their shares (Arrhenius 1887).
inline double blended_viscosity(double a,double b,double share_b){const double x=std::clamp(share_b,0.,1.);return std::exp((1-x)*std::log(a)+x*std::log(b));}
} // namespace phys
