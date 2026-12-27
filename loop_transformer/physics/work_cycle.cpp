#include "work_cycle.hpp"

namespace phys {
double valve_area(double lift,double diameter,double discharge){
 return lift<=0?0:discharge*std::min(pi*diameter*lift*.7071,.72*.25*pi*diameter*diameter);
}
CycleResult work_cycle(const Chamber& c,const double* in,const double* out,const CycleInput& d,int n){
 const double step=4*pi/n,dt=step/std::max(1.,d.speed),area=.25*pi*c.bore*c.bore,R=d.gas.gas_constant,k=d.gas.gamma,cv=R/(k-1),cp=cv+R;
 const double stroke=2*c.crank.r,mean=2*stroke*d.speed/(2*pi);
 auto volume=[&](double a){return c.clearance+area*c.crank.drop(a);};
 auto burnt=[&](double a){double x=(a-d.burn_start)/d.burn_length;return x<=0?0.:x>=1?1.:(1-std::exp(-5*x*x*x))/.9933;};
 // Critical pressure ratio and flow function, evaluated once: the loop below runs some thousand times per result.
 const double critical=std::pow(2/(k+1),k/(k-1)),choked=std::sqrt(k/R*std::pow(2/(k+1),(k+1)/(k-1)));
 auto flow=[&](double p,double T,double q,double a){             // kg/s from p to q
  if(a<=0 || p<=q)return 0.;
  const double r=q/p;if(r<=critical)return a*p/std::sqrt(T)*choked;
  const double x=std::exp(std::log(r)/k);return a*p*std::sqrt(2*k/((k-1)*R*T)*x*(x-r));   // x^2 - x r, since r^((k+1)/k) = x r
 };
 // Start where the outlet has opened and the burnt gas has blown down; one earlier cycle settles the residual gas.
 const int start=int(n*.36);double V=volume(start*step),T=1100,m=1.25*d.outlet_pressure*V/(R*T),fresh=0;
 CycleResult result{};
 for(int turn=0;turn<2;turn++){
  double work=0,peak=0,leaked=0,lost=0,total=0,trapped=0,share=0;bool closed=false;double heat=0;
  for(int j=0;j<n;j++){
   const int i=(start+j)%n;const double a=i*step,b=a+step;       // 0 .. 4 pi, firing dead centre at 0
   double p=m*R*T/V;const double next=volume(b);
   const double at=a>2*pi+pi?a-4*pi:a;                            // near firing, angles run from negative
   if(at<0 && at>=-pi && !closed){closed=true;trapped=fresh;total=m;share=1-fresh/std::max(1e-12,m);heat=fresh*d.heat;}
   const double q=closed || i<start?heat*(burnt(at+step)-burnt(at)):0;
   // Flows, first law and the work of the moving wall, at the state of the step's start.
   const double ai=in[i],ao=out[i];
   const double mi=flow(d.inlet_pressure,d.inlet_temperature,p,ai)*dt,back=flow(p,T,d.inlet_pressure,ai)*dt;
   const double mo=flow(p,T,d.outlet_pressure,ao)*dt,ro=flow(d.outlet_pressure,d.outlet_temperature,p,ao)*dt,ml=flow(p,T,c.leak_pressure,c.leak)*dt;
   // Wall heat transfer after Hohenberg (SAE 790825): h = 130 V^-.06 p^.8 T^-.4 (v + 1.4)^.8 with p in bar.
   const double film=130*std::exp(-.06*std::log(V)+.8*std::log(p*1e-5*(mean+1.4))-.4*std::log(T));
   const double wall=film*(2.2*area+pi*c.bore*(V-c.clearance)/area)*(T-c.wall)*dt;
   const double left=std::max(.02*m,m+mi+ro-back-mo-ml),gone=back+mo+ml;
   double U=m*cv*T+q-wall+mi*cp*d.inlet_temperature+ro*cp*d.outlet_temperature-gone*cp*T;
   // Implicit in the work term: p dV with the mean of both pressures keeps an adiabatic step adiabatic to second order.
   const double g=.5*(next-V)*R/cv,after=std::max(.05*m*cv*T,(U-.5*p*(next-V))/(1+g/next));
   const double T2=after/(left*cv),p2=left*R*T2/next;
   work+=(.5*(p+p2)-c.leak_pressure)*(next-V);peak=std::max(peak,p2);lost+=wall;if(closed && at<pi)leaked+=ml;
   fresh=std::max(0.,fresh+mi-back*fresh/std::max(1e-12,m)-(i>=start && !closed?mo*fresh/std::max(1e-12,m):0));
   if(i<start && at>=0)fresh=0;                                   // burnt by now
   m=left;T=T2;V=next;
  }
  result={work,trapped,peak,leaked/std::max(1e-12,total),share,lost};
 }
 return result;
}
}
