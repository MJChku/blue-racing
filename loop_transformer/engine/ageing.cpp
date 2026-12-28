// How a drive ages the car: sums that each follow a law of physics/ageing.hpp, added up from the running state every 32 steps (16 ms). They change nothing
// in the motion. wear.py makes wear of them, part by part.
#include "internal.hpp"
#include <cstring>

// Samples of 16 ms follow the suspension (up to 15 Hz) in the mean. Single peaks between them are lost.
void Car::age(double rpm,double opening,double h){
 if(aligning)return;
 const auto& s=setup->s;auto& a=life;const double v=dot(body.v,body.R.z),flow=std::abs(v);
 a.distance[0]+=flow*h;
 if(rpm>300){
  a.run_time[0]+=h;const double turns=rpm/60*h;a.crank_turns[0]+=turns;
  a.oil_heat[0]+=h*heat_ageing(oil.temperature,383.15,9e4);
  const double friction=s.engine_friction[0]+rpm*(s.engine_friction[1]+rpm*s.engine_friction[2]);
  // Rings: the mean pressure of the cycle and 2 bar of compression press them on the bore, over the way of a stroke of 86 mm.
  const double mean=std::max(0.,engine_torque+friction)*4*pi/.004;a.ring_work[0]+=(mean+2e5)*2*.086*turns;
  double x=rpm/8500;x*=x;x*=x;x*=x;a.rod_cycles[0]+=turns*x*x;                                            // force ~ speed^2, Basquin exponent 8 of forged steel
  a.pressure_cycles[0]+=load_cycles(.5*turns,(25+75*opening)*(101325+boost)/181325,100,6);
  a.fuel_used[0]+=burn*h;a.air_used[0]+=induction.air_flow*h;
  a.turbo_slide[0]+=std::abs(induction.omega)*.004*h;
  if(induction.exhaust_flow>1e-4){
   const double T=exhaust_state(induction.exhaust_power,induction.exhaust_flow,293.15,101325.,{287.,1.34}).temperature;
   a.exhaust_heat[0]+=h*heat_ageing(std::min(1600.,T),1373.15,2e5);}
  x=engine_torque/500;x*=x;a.mount_load[0]+=x*x*h;
 }
 a.coolant_heat[0]+=h*heat_ageing(coolant.temperature,368.15,9e4);
 // Clutch: 3 kg of steel plates and cover, cooled by the air of the housing. A hot lining wears faster, from about 250 C.
 const double slipped=slip_work;slip_work=0;
 clutch_plate=heat_added(clutch_plate,slipped-h*(9+.004*rpm)*(clutch_plate.temperature-330));
 a.clutch_work[0]+=hot_wear(1.,clutch_plate.temperature,523.15,150)*slipped;
 a.clutch_temp[0]=clutch_plate.temperature-273.15;a.clutch_peak[0]=std::max(a.clutch_peak[0],a.clutch_temp[0]);
 // Gears: contact stress goes with the root of the torque and life with stress to the power 13.2 (ISO 6336-2), so with torque to the 6.6.
 const double axle=drive[0]+drive[1],turn=std::abs(output.speed)/(2*pi)*h;
 if(gear>0 && gear<8){
  const double ratio=std::max(.1,s.ratio[gear]*s.final[0]);
  a.gear_load[gear-1]+=load_cycles(turn*ratio,axle/ratio,600,6.6);
  if(aged_gear!=gear && aged_gear>0){const double w=output.speed*s.final[0]*(s.ratio[gear]-s.ratio[aged_gear]);a.shift_work[gear-1]+=.5*.02*w*w;}      // 0.02 kg m2 that the new pair has to bring along (clutch plate and shaft, estimate)
  aged_gear=gear;
 }
 a.final_load[0]+=load_cycles(turn,axle,3000,6.6);
 a.diff_work[0]+=std::abs(.5*(drive[1]-drive[0])*(c[2].spin.speed-c[3].spin.speed))*h;
 for(int i=0;i<2;i++)a.shaft_load[i]+=std::abs(c[2+i].spin.speed)/(2*pi)*h*cubed(std::abs(drive[i])/1500);
 a.rack_work[0]+=(std::abs(c[0].rods[4].peak)+std::abs(c[1].rods[4].peak))*std::abs(rack-aged_rack);aged_rack=rack;
 for(int i=0;i<4;i++){
  auto& t=c[i];if(t.detached)continue;
  // The side force acts at the ground and tilts the bearing: it counts double (estimate).
  const double force=t.load*(1+2*std::abs(t.skin.lateral)),turns=std::abs(t.spin.speed)/(2*pi)*h,x=cubed(force/5000);
  a.bearing_load[i]+=turns*x;a.hub_load[i]+=turns*x*x;
  const double way=std::abs(t.coil_speed)*h;
  // Lower and upper arms swing with the travel at their outer end, on balls of 10 mm radius.
  for(int j=0;j<5;j++)a.joint_work[5*i+j]+=std::abs(t.rods[j].peak)*.010*way/std::max(.1,setup->c[i].fraction*setup->c[i].length[j]);
  a.damper_slide[i]+=way;a.damper_work[i]+=way*sample(s.damper_v,(t.coil_speed<0?s.damper_bump:s.damper_rebound)+8*i,8,std::abs(t.coil_speed));
  const double press=std::max(0.,s.spring_rate[i]*(s.spring_free[i]+s.spring_seat[i]-t.coil))/4000;a.spring_load[i]+=press*press*press*h;
  a.rubber_heat[i]+=h*heat_ageing(t.tread.temperature,373.15,8e4);
  const double swing=swings[i].follow(t.disc.temperature,25);if(swing>0)a.disc_swings[i]+=load_cycles(1,swing,400,4);
  const auto& f=t.fluid;a.fluid_heat[i]+=h*heat_ageing(f.temperature,393.15,9e4);
  a.fluid_temp[i]=f.temperature-273.15;a.fluid_peak[i]=std::max(a.fluid_peak[i],a.fluid_temp[i]);a.line_work[i]+=t.line*h;
 }
}
extern "C" {
int car_ageing(const World* world,int id,double* out){
 if(!world || !out || id<0 || std::size_t(id)>=world->cars.size() || !world->cars[id].active)return -1;
 std::memcpy(out,&world->cars[id].life,sizeof(LifeSums));return 0;
}
/* Plain laws for the workshop: flow of a filter, oil thinned with fuel (m2/s). */
double age_filter(double cake){return clogged_flow(cake);}
double age_blend(double a,double b,double share){return blended_viscosity(a,b,share);}
}
