#include "bearing.hpp"

namespace phys {
double oil_viscosity(double T,double at40,double at100){
 auto z=[](double v){return std::log10(std::log10(v*1e6+.7));};
 const double a=std::log10(313.15),b=std::log10(373.15),slope=(z(at100)-z(at40))/(b-a);
 return (std::pow(10,std::pow(10,z(at40)+slope*(std::log10(T)-a)))-.7)*1e-6;
}
double short_bearing_load(double mu,double U,double L,double c,double e){
 const double g=1-e*e;return mu*U*L*L*L/(4*c*c)*e/(g*g)*std::sqrt(16*e*e+pi*pi*g);
}
BearingMotion journal_path(const JournalBearing& b,const BearingOil& oil,const double* fx,const double* fy,int n,double dt,double turn,double slip){
 constexpr double air=2e-5,heat_capacity=2050;
 const double c=b.clearance,R=b.radius,LD=b.length/(2*R),arc=2*R*b.length*.5;           // metal meets over about half the projected area
 BearingMotion out{};double T=oil.temperature+15,x=0,y=0;
 // Eccentricity at which metal alone bears the load, from the inverse of the asperity law.
 auto stop=[&](double F){return 1-b.roughness/c*std::max(0.,4-std::pow(F/(arc*b.stiffness*4.4086e-5),1/6.804));};
 for(int turn_=0;turn_<4;turn_++){
  const double density=870-.65*(T-288),mu=std::max(air,oil.supply*density*oil_viscosity(T,oil.at40,oil.at100)*oil.thinning);
  const double k=(c/R)*(c/R)/(mu*b.length*2*R);double film=1,torque=0,contact=0,side=0,feed=0;
  for(int i=0;i<n;i++){
   const double F=std::hypot(fx[i],fy[i]),ux=F>0?fx[i]/F:1,uy=F>0?fy[i]/F:0,most=std::min(.9999,stop(F));
   double left=dt;
   for(int s=0;s<60 && left>0;s++){
    const double z=std::min(.99999,x*ux+y*uy),h=-x*uy+y*ux,root=std::sqrt(1-z);        // along the load and across it
    const double Mz=root*root*root*root*root/(pi*LD*LD),Mh=-4*h*root*root*root/(pi*pi*LD*LD);
    const double vz=F*k*Mz-turn*h,vh=F*k*Mh+turn*z,v=std::hypot(vz,vh),e=std::hypot(x,y);
    const double step=s==59?left:std::min(left,std::max(1e-3,.2*(1-e))/std::max(1e-9,v));
    const double z2=z+vz*step,h2=h+vh*step;x=z2*ux-h2*uy;y=z2*uy+h2*ux;left-=step;
    const double r=std::hypot(x,y);if(r>most){x*=most/r;y*=most/r;}
   }
   const double e=std::hypot(x,y),gap=c*(1-e),metal=std::min(F,arc*asperity_pressure(gap,b.roughness,b.stiffness));
   film=std::min(film,gap);contact+=metal;torque+=film_torque(mu,std::abs(slip),R,b.length,c,e)+b.friction*metal*R;
   side+=e;feed+=1+1.5*e*e;
  }
  out={film,torque/n,contact/n,(side/n*std::abs(turn)*R*b.length*c+feed/n*b.feed*c*c*c*oil.pressure/mu)*std::max(.02,oil.supply),T};
  // The oil leaves with the heat of friction; the film is at the mean of the way through.
  const double warm=oil.temperature+.5*std::min(120.,out.torque*std::abs(slip)/(density*heat_capacity*std::max(1e-9,out.flow)));
  T=turn_?.5*(T+warm):warm;
 }
 return out;
}
}
