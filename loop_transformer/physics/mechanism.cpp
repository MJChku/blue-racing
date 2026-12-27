#include "mechanism.hpp"
#include <limits>

namespace phys {
LiftProfile::Point LiftProfile::at(double angle)const{
 const double a=std::abs(angle),reach=half+run;if(a>=reach)return {0,0,0};
 Point p{crown*(1-a*a/(reach*reach)),-2*crown*angle/(reach*reach),-2*crown/(reach*reach)};
 if(a<half){
  const double x=a/half,x2=x*x,x4=x2*x2,x8=x4*x4,x16=x8*x8,x24=x16*x8;
  const double q[5]={1,x8,x16,x24,x16*x16};double h=1,s=0,k=0;      // x^(e-2)
  for(int i=0;i<5;i++){double v=c[i]*q[i];h+=v*x2;s+=v*x*e[i];k+=v*e[i]*(e[i]-1);}
  p.height+=lift*h;p.slope+=(angle<0?-1:1)*lift*s/half;p.curvature+=lift*k/(half*half);
 }
 return p;
}
double lift_off_speed(const Follower& f,const LiftProfile& cam){
 double least=std::numeric_limits<double>::infinity();
 for(int i=0;i<=200;i++){auto p=cam.at(cam.half*i/200.);
  double open=p.height-f.play;if(open<=0 || p.curvature>=0)continue;
  least=std::min(least,(f.load+f.rate*open)/(-f.mass*p.curvature));}
 return std::sqrt(least);
}
FollowerMotion follow(const Follower& f,const LiftProfile& cam,double speed,double reach,int count,double* out){
 FollowerMotion m;const double step=2*reach/count,w=std::max(1e-6,speed),dt=step/w;
 double z=0,v=0;bool touching=false,landed=true,closed=false;double pressed=0;
 for(int i=0;i<count;i++){
  const double a=-reach+(i+.5)*step;auto p=cam.at(a);double target=p.height-f.play;
  if(landed && target<=0){out[i]=0;z=v=0;continue;}
  if(landed){landed=false;touching=true;}
  if(touching){
   double need=f.mass*p.curvature*w*w+f.load+f.rate*std::max(0.,target);
   if(target>0)m.least_force=std::min(m.least_force,need);
   if(need<0 && target>0){touching=false;}      // the spring cannot hold the mass on the falling surface
   else{z=target;v=p.slope*w;pressed+=std::max(0.,need);}
  }
  if(!touching){
   const double back=(f.load+f.rate*z)/f.mass;z+=(v-.5*back*dt)*dt;v-=back*dt;
   if(z<=target){z=target;v=p.slope*w;touching=true;}
   else m.flight=std::max(m.flight,z-std::max(0.,target));
  }
  if(z<=0){
   double hit=-v;if(hit>0 && !closed){m.seating_speed=hit;closed=true;}
   if(hit*f.restitution>.05 && target<=0){z=0;v=hit*f.restitution;touching=false;}
   else{z=v=0;landed=true;touching=false;}
  }
  m.top=std::max(m.top,z);out[i]=std::max(0.,z);
 }
 m.mean_force=pressed*step/(2*pi);
 return m;
}
}
