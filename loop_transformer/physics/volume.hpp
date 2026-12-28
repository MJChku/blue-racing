#pragma once
#include "panel.hpp"
// Air in a hollow body with openings, whose walls may move. SI units.
namespace phys {
// Pressure inside after `step` seconds, against the still air. It follows what flows through the openings (orifices with a coefficient of .6) and what the
// walls sweep: `swept` is the volume that they add per second. The air is squeezed without a loss of heat. Solved backwards, so that a small hollow,
// which follows within milliseconds, stays steady.
inline double breathe(double inside,const Opening* o,int n,double swept,double volume,double step,double density){
 const double give=volume/(1.4*101325*step),root=.6*std::sqrt(2/density);double lo=inside,hi=inside;
 for(int i=0;i<n;i++)if(o[i].area>0){lo=std::min(lo,o[i].pressure);hi=std::max(hi,o[i].pressure);}
 const double most=std::abs(swept)/give;lo-=most+1;hi+=most+1;
 for(int k=0;k<40;k++){const double m=.5*(lo+hi);double flow=-swept-give*(m-inside);
  for(int i=0;i<n;i++)if(o[i].area>0){const double d=o[i].pressure-m;flow+=std::copysign(o[i].area*root*std::sqrt(std::abs(d)),d);}
  (flow>0?lo:hi)=m;}
 return .5*(lo+hi);
}
// What the air brings with it. On a panel that sits in its place the load swings with the gusts of open country: they make a twentieth of the speed, so a
// tenth of the pressure (estimate). One that has lifted sheds eddies as long as itself, at a Strouhal number of .2: three tenths of its load, and half of
// that sideways (estimates). `run` is the way of the stream past the panel, m.
constexpr double GUST=.1,EDDY=.3,STROUHAL=.2;
inline double eddy(double run,double size){return EDDY*std::sin(2*3.14159265358979*STROUHAL*run/size);}
}
