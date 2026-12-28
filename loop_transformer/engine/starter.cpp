// Starting the engine: battery, cables, starter motor and pinion against friction and the gas in the cylinders (physics/circuit.hpp, gas_spring).
#include "internal.hpp"
#include "../physics/work_cycle.hpp"
namespace start {
constexpr double shut=pi-.9;            // rad before the dead centre at which the inlet valve is shut (estimate, 50 degrees after the lower one)
constexpr double counts=2*pi;           // rad/s, 60 a minute: below this the engine computer cannot follow the teeth on the crank (Bosch gives 60 to 90 as the slowest start)
constexpr double lost=2;                // rad/s at which it has lost them
constexpr double knows=4*pi;            // rad: after two turns it knows the crank and the cams, and gives fuel and spark
constexpr double lives=6;               // V: with less the engine computer falls out (the lowest level of ISO 16750-2 is 6)
}
// Torque on the crank from the gas shut in the cylinders. They fire a quarter turn apart.
static double squeezed(const Spec& s,double angle,double pressure,double outside){
 double torque=0;constexpr double bore=.086,area=.25*pi*bore*bore,stroke=.086;
 for(int i=0;i<8;i++)if(s.compression_ratio[i]>1)
  torque+=gas_spring({{.5*stroke,.143},bore,area*stroke/(s.compression_ratio[i]-1)},start::shut,pressure,outside,angle-i*.5*pi);
 return torque;
}
// Brass and copper, 1 GPa hard, with a dull film of 1e-10 ohm m^2 (estimate).
static double line(const Spec& s){double r=s.battery[2];for(int i=0;i<int(clip(s.lug_n[0],0,6));i++)r+=contact_resistance(7e-8,1e9,1e-10,s.lugs[i]);return r;}
static DirectDrive pull(const Spec& s,double speed){
 if(s.starter[3]<=0 || s.battery[0]<=0)return {0,s.battery[0],0};
 return direct_drive({s.starter[0],s.starter[1],s.starter[2]},{s.battery[0],s.battery[1]},line(s),speed*s.starter[3]);
}
bool Car::follow(double h,double volts){
 if(crank.speed<start::lost || volts<start::lives)turned=0;else if(crank.speed>start::counts)turned=std::min(start::knows,turned+crank.speed*h);
 return turned>=start::knows;
}
double Car::cranking(double h,double pressure,bool& fires){
 const auto& s=setup->s;const bool pressed=starter_key && alive(*this,J_battery);
 starting=pressed?pull(s,crank.speed):DirectDrive{0,s.battery[0],0};
 fires=follow(h,pressed?starting.volts:start::knows);
 // While it fires, the torque of the engine is the mean over a turn, and the gas gives back what it takes.
 return starting.torque*s.starter[3]+(fires?0:squeezed(s,crank.angle,pressure,sky.pressure));
}
// What the starter does to this engine without fuel: the speed (turns a minute) at which the computer finds its place, and its mean speed, volts and amperes in the second second.
Build::Start Build::start_test(bool whole)const{
 Start r;double speed=0,angle=0,turned=0;constexpr double h=5e-4;
 const double inertia=std::max(.01,s.crank_inertia[0]);
 for(int n=0;n<4000;n++){
  const auto d=pull(s,speed);const double rpm=speed/rpm_unit;
  const double torque=d.torque*s.starter[3]+squeezed(s,angle,5e4,101325)-s.engine_friction[0]-rpm*(s.engine_friction[1]+rpm*s.engine_friction[2]);
  speed=std::max(0.,speed+h*torque/inertia);angle+=speed*h;
  if(speed<start::lost || d.volts<start::lives)turned=0;else if(speed>start::counts)turned+=speed*h;
  if(n>=2000){r.rpm+=rpm/2000;r.volts+=d.volts/2000;r.amps+=d.current/2000;}
  if(turned>=start::knows){r.starts=true;if(!whole)break;}
 }
 return r;
}
extern "C" __attribute__((visibility("default"))) int engine_start(const double* p,double* out){
 Spec s;std::memcpy(&s,p,sizeof s);for(size_t i=0;i<sizeof s/sizeof(double);i++)if(!std::isfinite(p[i]))return -1;
 try{const auto r=Build(s).start_test(true);out[0]=r.starts;out[1]=r.rpm;out[2]=r.volts;out[3]=r.amps;return 0;}catch(const std::exception&){return -1;}
}
