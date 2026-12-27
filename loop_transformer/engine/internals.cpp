// What the inside of the engine does with the parts that are in it. The laws are in physics/; this file knows the layout of this engine.
#include <array>
#include <cstring>
#include "../physics/work_cycle.hpp"
#include "../physics/bearing.hpp"
#include "../physics/fastener.hpp"

namespace motor_parts {
using namespace phys;
#define X(name,count) double name[count];
struct CylinderIn {
#include "cylinder.def"
};
struct CylinderOut {
#include "cylinder_out.def"
};
struct BearingIn {
#include "bearing.def"
};
struct BearingOut {
#include "bearing_out.def"
};
struct OilIn {
#include "oil.def"
};
struct OilOut {
#include "oil_out.def"
};
struct SlackIn {
#include "slack.def"
};
struct SlackOut {
#include "slack_out.def"
};
#undef X
constexpr int steps=360;                               // of 2 crank degrees
constexpr double rpm_unit_=pi/30,ramp=.0003,ramp_run=.35;       // clearance ramp of all these cams, m and cam rad
using Cycle=std::array<double,steps>;
struct Train {
 const CylinderIn& in;LiftProfile cam[2];
 explicit Train(const CylinderIn& x):in(x){for(int k=0;k<2;k++)cam[k]=LiftProfile(in.cam_lift[k],in.cam_half[k],ramp,ramp_run);}
 bool same(int a,int b)const{return a/2==b/2 && in.valve_state[a]==in.valve_state[b] && in.valve_driven[a]==in.valve_driven[b] && in.valve_mass[a]==in.valve_mass[b] &&
  in.valve_rate[a]==in.valve_rate[b] && in.valve_load[a]==in.valve_load[b] && in.valve_play[a]==in.valve_play[b];}
 FollowerMotion lift(int v,double rpm,Cycle& out)const{   // height of valve v over its seat through one cycle, from firing dead centre
  const int k=v/2;out.fill(std::max(0.,-in.valve_play[v]));FollowerMotion m;m.least_force=0;
  if(in.valve_state[v]<=0){out.fill(in.valve_state[v]<0?.03:.01);return m;}
  if(!in.valve_driven[v])return m;
  Cycle row;const Follower f{in.valve_mass[v],in.valve_rate[v],in.valve_load[v],std::max(0.,in.valve_play[v])};
  m=follow(f,cam[k],.5*rpm*rpm_unit_,pi,steps,row.data());
  const int shift=int(std::lround(in.cam_centre[k]/(4*pi)*steps));
  for(int i=0;i<steps;i++){auto& q=out[((i-steps/2+shift)%steps+steps)%steps];q=std::max(q,row[i]+std::max(0.,-in.valve_play[v]));}
  return m;
 }
 double gap(int v,const Cycle& row)const{                 // least distance to the piston around the dead centre between exhaust and inlet
  const SliderCrank crank{in.crank_radius[0],in.rod_length[0]};double least=1;
  for(int i=steps/2-40;i<steps/2+40;i++)least=std::min(least,in.pocket[v/2]+crank.drop((i+.5)*4*pi/steps)-row[i]);
  return least;
 }
};
}

#pragma GCC visibility push(default)
extern "C" int engine_cylinder(const double* p,double* q){
 using namespace motor_parts;
 CylinderIn in;std::memcpy(&in,p,sizeof in);CylinderOut out{};
 for(size_t i=0;i<sizeof in/sizeof(double);i++)if(!std::isfinite(p[i]))return -1;
 const Train train(in);
 // Rings: steel, mean 220 C on top and 180 C below it in a bore of 130 C at the standard charge (estimates).
 constexpr double land=.0005,side=.158e-6,open_ring=13.5e-6;  // m between piston and bore above a ring; m^2 round a sound set besides the gaps; m^2 without a ring (estimates)
 double series=0;
 for(int k=0;k<2;k++){
  const double hot=110+(k?50:90)*in.ring_heat[0];
  out.ring_warm[k]=in.ring_gap[k]<0?0:end_gap(in.ring_gap[k],in.bore[0],12e-6*hot,in.bore_growth[0]*110);
  const double way=in.ring_gap[k]<0?open_ring:.86*land*std::max(1e-5,out.ring_warm[k]);series+=1/(way*way);
  // Ends that press hard scuff: Archard with k = 1e-4 for torn steel (Stachowiak), 2.2 GPa, and .1 mm gone means no seal.
  if(in.ring_gap[k]>=0)out.scuff_rate[0]+=archard_rate(1e-4,ring_pressure(-out.ring_warm[k],in.bore[0],.0032,205e9),
   mean_slide_speed(2*in.crank_radius[0],100),2.2e9)/1e-4;
 }
 out.leak_area[0]=side+1/std::sqrt(series)+in.scored[0]*4e-6;
 // The bolts feel a fifth of the pull while the cap is pressed on, so it lifts at clamp/.8. Then they carry all of it.
 const SliderCrank slide{in.crank_radius[0],in.rod_length[0]};
 out.rod_open_rpm[0]=inertia_speed(slide,in.slide_mass[0],in.pin_mass[0],in.rod_clamp[0]/.8)/rpm_unit_;
 out.rod_break_rpm[0]=std::max(1.,inertia_speed(slide,in.slide_mass[0],in.pin_mass[0],in.rod_yield[0])/rpm_unit_);
 for(int j=0;j<16;j++){
  Cycle in_area{},out_area{},row{};
  for(int v=0;v<4;v++){
   if(!(v%2 && train.same(v,v-1)))train.lift(v,in.rpm[j],row);
   auto& to=v<2?in_area:out_area;const double d=in.valve_diameter[v/2];
   for(int i=0;i<steps;i++)to[i]+=valve_area(row[i],d,.75);
  }
  // The charge at .8 bar of boost behind an intercooler, and the pressure in front of the turbines.
  const double w=in.rpm[j]*rpm_unit_;
  const Chamber chamber{{in.crank_radius[0],in.rod_length[0]},in.bore[0],std::max(1e-6,in.clearance[0]),out.leak_area[0]};
  const auto r=work_cycle(chamber,in_area.data(),out_area.data(),{w,181325,310,180000,1000,2.75e6*.92},steps);
  out.work[j]=r.work;out.fresh[j]=r.fresh;out.leaked[j]=r.leaked;
 }
 // Heat balance of a valve head: gas on one side, seat and stem on the other. A sound exhaust valve of 1000 K passes three quarters of its
 // heat to the seat while it is shut (Heywood, Internal Combustion Engine Fundamentals, ch. 12). Held open, it keeps only the stem, and hot
 // gas blows through the gap: the area it heats grows with the jet, as much again for each .1 mm (estimate).
 // Life is creep rupture at 50 MPa of 21-4N valve steel, Larson-Miller parameter 24500 (estimate from published curves).
 for(int v=0;v<4;v++){
  const double gas=v<2?620:1300,cold=430,open=std::max(0.,-in.valve_play[v]),supply=1+open/1e-4,seat=open>0?0:.40,stem=.126;
  out.valve_temp[v]=(supply*gas+(seat+stem)*cold)/(supply+seat+stem);
  if(v>1 && in.valve_state[v]>0)out.burn_rate[0]=std::max(out.burn_rate[0],1/rupture_time(out.valve_temp[v],24500));
 }
 if(out.burn_rate[0]<1e-6)out.burn_rate[0]=0;          // lasts longer than any engine runs between two overhauls
 for(int v=0;v<4;v++){
  if(v%2 && train.same(v,v-1)){out.float_rpm[v]=out.float_rpm[v-1];out.hit_rpm[v]=out.hit_rpm[v-1];out.valve_gap[v]=out.valve_gap[v-1];out.seat_speed[v]=out.seat_speed[v-1];continue;}
  Cycle row;train.lift(v,1000,row);out.valve_gap[v]=train.gap(v,row);
  const Follower f{in.valve_mass[v],in.valve_rate[v],in.valve_load[v],std::max(0.,in.valve_play[v])};
  const bool moves=in.valve_state[v]>0 && in.valve_driven[v];
  out.float_rpm[v]=moves?std::min(20000.,2*lift_off_speed(f,train.cam[v/2])/rpm_unit_):0;
  out.seat_speed[v]=train.lift(v,8000,row).seating_speed;
  auto meets=[&](double rpm){train.lift(v,rpm,row);return train.gap(v,row)<0;};
  if(in.valve_state[v]==0)continue;                    // no valve, nothing to meet
  if(out.valve_gap[v]<0)out.hit_rpm[v]=1;
  else if(moves)for(double r=std::max(1000.,out.float_rpm[v]-500);r<14000;r+=500)if(meets(r)){
   double a=r-500,b=r;for(int i=0;i<4;i++){double m=.5*(a+b);(meets(m)?b:a)=m;}
   out.hit_rpm[v]=b;break;}
 }
 for(int j=0;j<3;j++)for(int v=0;v<4;v++){Cycle row;out.cam_force[j]+=train.lift(v,1000+4000*j,row).mean_force;}
 std::memcpy(q,&out,sizeof out);return 0;
}
#pragma GCC visibility pop

namespace motor_parts {
constexpr int path_steps=240;                          // of 3 crank degrees
// Gas in the closed cylinder at crank angle a after firing dead centre: compression and expansion with exponent 1.33, and burning that makes it
// 4.3 times as hot at the end (full charge, estimate: 95 bar at 14 degrees). Burning as in work_cycle.
double gas_pressure(double a,double charge,const SliderCrank& c,double compression){
 if(a>2*pi)a-=4*pi;
 if(a<-pi || a>2.3)return charge;
 const double stroke=2*c.r,rest=stroke/(compression-1),x=(a+.38)/1.05,burnt=x<=0?0:x>=1?1:(1-std::exp(-5*x*x*x))/.9933;
 return charge*std::pow((stroke+rest)/(c.drop(a)+rest),1.33)*(1+3.3*burnt);
}
}
#pragma GCC visibility push(default)
// Pressure in the main gallery: what the pump delivers leaves through the bearings, c^3 p/mu, and through holes, sqrt(p). A relief valve opens at the top.
extern "C" int engine_oil(const double* p,double* q){
 using namespace motor_parts;
 OilIn in;std::memcpy(&in,p,sizeof in);OilOut out{};
 for(size_t i=0;i<sizeof in/sizeof(double);i++)if(!std::isfinite(p[i]))return -1;
 const double T=in.oil_temperature[0],density=870-.65*(T-288),mu=density*.85*oil_viscosity(T+15,in.viscosity40[0],in.viscosity100[0]);double leak=0;
 for(int i=0;i<13;i++)leak+=in.feed[i]*in.clearance[i]*in.clearance[i]*in.clearance[i]/mu;
 for(int j=0;j<5;j++){
  const double w=in.rpm[j]*rpm_unit_,give=in.pump[0]*in.rpm[j]/60;double low=0,high=in.relief[0];
  auto use=[&](double x){return leak*x+.65*std::sqrt(2*x/density)*(in.holes[0]+(x>2e5?in.jets[0]:0.));};      // piston jets have a check valve at 2 bar
  if(use(high)>give)for(int k=0;k<40;k++){const double m=.5*(low+high);(use(m)>give?high:low)=m;}
  out.pressure[j]=give>0?high:0;
  // A main bearing fills through its groove at .3 bar. The oil for a rod enters the turning journal against its own weight, rho (w R)^2/2.
  const double head=.5*density*w*w*in.radius[0]*in.radius[0];
  out.supply_main[j]=in.air[0]*std::min(1.,out.pressure[j]/.3e5);out.supply_rod[j]=in.air[0]*std::min(1.,out.pressure[j]/std::max(.3e5,head));
 }
 std::memcpy(q,&out,sizeof out);return 0;
}
// A cluster of slack screws. Everything that pulls and shoves at the part meets the friction that is left between the faces. A fast load moves the part
// only as far as its mass lets it, a vibration only as far as the loose part stays behind. A load that comes now and then frees the faces for a tenth of
// a second each time (estimate), and one that comes and goes all the time for half of it.
extern "C" int engine_slack(const double* p,double* q){
 using namespace motor_parts;
 SlackIn in;std::memcpy(&in,p,sizeof in);SlackOut out{};
 for(size_t i=0;i<sizeof in/sizeof(double);i++)if(!std::isfinite(p[i]))return -1;
 double worst=0,at=0;for(int k=0;k<3;k++)if(in.shake[k]>worst){worst=in.shake[k];at=in.shake_rate[k];}
 const double jerk=in.mass[0]*worst,n=std::max(1.,in.screws[0]),high=in.pull_high[0]+jerk*in.lever[0],low=in.pull_low[0]-jerk*in.lever[0],shove=in.shear[0]+jerk;
 const double faces=face_load(in.clamp[0],high,in.share[0]);out.faces[0]=faces;
 out.rate[0]=in.shear[0]+in.pull_high[0]-in.pull_low[0]>jerk*(1+in.lever[0])?in.rate[0]:at;
 if(shove>in.friction[0]*faces){
  const double reach=in.mass[0]>0?loose_reach(in.shear[0]/in.mass[0],in.rate[0],in.room[0]):in.room[0],free=jerk>in.friction[0]*face_load(in.clamp[0],jerk*in.lever[0],in.share[0])?1:std::min(.5,.1*in.rate[0]);
  double travel=in.shear[0]>0?slide_rate(reach,in.rate[0]):0;
  for(int k=0;k<3;k++)travel+=free*slide_rate(loose_reach(in.shake[k],in.shake_rate[k],in.room[0]),in.shake_rate[k]);
  out.slide[0]=travel;out.bear[0]=shove/n;
 }
 // Until the faces part the screws feel a share of the pull, then all of it.
 const double each=in.clamp[0]/n;auto felt=[&](double x){x/=n;return each-(1-in.share[0])*x>0?std::max(0.,each+in.share[0]*x):x;};
 out.swing[0]=std::max(0.,felt(high)-felt(low));
 std::memcpy(q,&out,sizeof out);return 0;
}
// Second-order shake of a bank of four on one plane of cranks, N.
extern "C" double engine_shake(double mass,double radius,double rod,double rpm){return 4*phys::second_harmonic(mass,radius,rod,rpm*3.14159265358979/30);}
extern "C" int engine_bearing(const double* p,double* q){
 using namespace motor_parts;
 BearingIn in;std::memcpy(&in,p,sizeof in);BearingOut out{};
 for(size_t i=0;i<sizeof in/sizeof(double);i++)if(!std::isfinite(p[i]))return -1;
 const SliderCrank c{in.crank_radius[0],in.rod_length[0]};const double area=.25*pi*in.bore[0]*in.bore[0];
 for(int j=0;j<5;j++){
  const double w=in.rpm[j]*rpm_unit_;double fx[path_steps]{},fy[path_steps]{};
  for(int k=0;k<4;k++)if(in.slide_mass[k]>=0)for(int i=0;i<path_steps;i++){
   // Forces of the rod on its pin: along the cylinder a = (sin, cos) of its lean and across it, and what flies round with the pin.
   const double t=i*4*pi/path_steps;double a=std::fmod(t-in.fires[k]+8*pi,4*pi);const double lean=in.bank[k];
   const double along=area*(gas_pressure(a,in.charge[j],c,in.compression[0])-101325)-in.slide_mass[k]*w*w*c.curvature(a);
   const double push=-along,side=along*std::tan(c.tilt(a)),spin=(in.pin_mass[k]-(in.main[0]>0?in.balance[0]:0))*c.r*w*w;
   const double ax=std::sin(lean),ay=std::cos(lean),px=std::sin(lean+a),py=std::cos(lean+a),share=in.main[0]>0?.5:1;
   fx[i]+=share*(push*ax+side*ay+spin*px);fy[i]+=share*(push*ay-side*ax+spin*py);
  }
  const JournalBearing b{in.radius[0],in.length[0],in.clearance[0],.45e-6,1.6e8,in.feed[0]};
  const BearingOil oil{in.oil_temperature[0],in.viscosity40[0],in.viscosity100[0],in.pressure[j],in.supply[j]};
  // A rod only rocks, so in both kinds of bearing the journal turns and the shell stands still.
  const auto m=journal_path(b,oil,fx,fy,path_steps,4*pi/path_steps/w,.5*w,w);
  out.film[j]=m.least_film;out.torque[j]=m.torque;out.contact[j]=m.contact;out.flow[j]=m.flow;out.film_temp[j]=m.film_temperature;
  // Archard on an overlay of 120 MPa and 15 um: k = 1e-7 under a film with additives, 1e-6 where the oil has gone (boundary lubrication after
  // Stachowiak, Engineering Tribology; estimates for this pair).
  out.wear[j]=archard_rate(1e-6-9e-7*std::min(1.,in.supply[j]*in.additives[0]),m.contact/(in.radius[0]*in.length[0]),w*in.radius[0],120e6)/15e-6;
  if(out.wear[j]<2e-7)out.wear[j]=0;                     // over a thousand hours
  for(int i=0;i<path_steps;i++){out.peak_down[0]=std::max(out.peak_down[0],-fy[i]);out.peak_side[0]=std::max(out.peak_side[0],std::abs(fx[i]));}
 }
 std::memcpy(q,&out,sizeof out);return 0;
}
#pragma GCC visibility pop
