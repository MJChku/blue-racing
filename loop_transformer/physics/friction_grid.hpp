#pragma once
#include "elements.hpp"
namespace phys {
// Bilinear samples of the measured speed/temperature curve. Pressure separates multiplicatively.
struct FrictionGrid {
 static constexpr int N=112,T=100,P=128;double table[T+1][N+1]{},load[P+1]{};
 RubberCurve curve{};
 void build(RubberCurve material){
  curve=material;
  for(int i=0;i<=T;i++)for(int j=0;j<=N;j++){
   double speed=.3+100.*j*j/(N*N);
   table[i][j]=rubber_friction(curve,speed,223.15+i*2.5,curve.reference_pressure);}
  for(int i=0;i<=P;i++)load[i]=std::pow(.04+8.*i*i/(P*P),-curve.pressure_exponent);
 }
 void coefficients(double speed,double temp,double pressure,double& stat,double& kinetic)const{
  double ratio=pressure/curve.reference_pressure;
  if(temp<223.15 || temp>=473.15 || speed>=100.3 || ratio<.04 || ratio>=8.04 || std::abs(temp-curve.reference_temperature+curve.wlf_c2*.5)<2.5){
   stat=rubber_friction(curve,.3,temp,pressure);kinetic=rubber_friction(curve,std::max(.3,speed),temp,pressure);return;}
  double ti=(temp-223.15)*.4,x=N*.1*std::sqrt(std::max(0.,speed-.3)),u=P*std::sqrt((ratio-.04)/8);
  int t=int(ti),j=int(x),p=int(u);double b=ti-t,f=x-j,g=u-p;
  double scale=load[p]+g*(load[p+1]-load[p]);
  stat=scale*(table[t][0]+b*(table[t+1][0]-table[t][0]));
  double a=table[t][j]+f*(table[t][j+1]-table[t][j]),c=table[t+1][j]+f*(table[t+1][j+1]-table[t+1][j]);
  kinetic=scale*(a+b*(c-a));
 }
};
}
