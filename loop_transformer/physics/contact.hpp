#pragma once
#include "solid.hpp"
namespace phys {
inline double hertz(double E,double radius,double x){return x>0?(4./3)*E*std::sqrt(radius*x)*x:0;}
inline double hertz_peak(double f,double radius,double x){return x>0?1.5*f/(pi*radius*x):0;}
inline double stribeck(double stat,double slide,double speed,double transition){
 double u=speed/transition;return slide+(stat-slide)*std::exp(-u*u);}
inline double hysteresis(double normal,double lag,double radius){return normal*lag/radius;}
inline double normal_force(double depth,double compression_speed,double rate,double damping){
 return depth>0?std::max(0.,elastic(rate,depth)+damping*compression_speed):0;}
inline double mobility(const Body& a,V r,V dir){V t=cross(r,dir);return a.im+dot(t,a.inv_world*t);}
struct Impact {double closing,impulse;};
inline Impact impact(Body& a,Body& b,V point,V n,double restitution,double mu,Ledger& loss){
 V ra=point-a.p,rb=point-b.p;
 V rel=a.velocity(ra)-b.velocity(rb);double vn=dot(rel,n);
 if(vn>=0)return {};
 auto response=[&](V impulse){return impulse*(a.im+b.im)+cross(a.inv_world*cross(ra,impulse),ra)
                                                 +cross(b.inv_world*cross(rb,impulse),rb);};
 if(a.im+b.im<=0)return {};
 M K{response({1,0,0}),response({0,1,0}),response({0,0,1})};
 double target=-restitution*vn;
 V impulse=inverse(K)*(n*target-rel);
 double j=dot(impulse,n);
 V tangent=impulse-n*j;
 if(j<0 || norm(tangent)>mu*j){
  // Slide opposite the tangential motion after the normal-only impulse.
  V kn=K*n;double knn=dot(n,kn);V trial=rel+kn*((target-vn)/knn);
  V dir=unit(trial-n*dot(n,trial));double cross_term=dot(n,K*dir);
  double friction=mu;
  if(cross_term>0)friction=std::min(mu,.99*knn/cross_term);
  j=(target-vn)/(knn-friction*cross_term);tangent=dir*(-friction*j);impulse=n*j+tangent;
 }
 V average=rel+(K*impulse)*.5;double dissipated=std::max(0.,-dot(average,impulse));
 double heat=std::clamp(-dot(average,tangent),0.,dissipated);
 loss.heat+=heat;loss.deformation+=dissipated-heat;
 a.at(impulse,ra);b.at(-impulse,rb);return {-vn,j};
}
inline void separate(Body& a,Body& b,V n,double depth){
 if(depth<=0 || a.im+b.im==0)return;
 V d=n*(depth/(a.im+b.im));a.p+=d*a.im;b.p+=d*(-b.im);
}
inline V gyro_reaction(V angular_velocity,V spin_momentum){return cross(spin_momentum,angular_velocity);}
struct Spring {
 double k,rise,rest,minimum,maximum,stop;
 double force(double length)const{return std::max(0.,elastic(k,rest-length,rise))
   +stop*(std::max(0.,minimum-length)-std::max(0.,length-maximum));}
};
struct Medium {double temperature=293.15,pressure=101325,density=1.204;V wind{};};
}
