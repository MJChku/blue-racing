#include "internal.hpp"
namespace foot {constexpr double down=7,up=5,bite=.3,open=.75;}      // strokes per second, and where the clutch bites, as shares of the way of its pedal (estimates)
static constexpr double least_slip=1.4;      // m/s, tread over ground: 5 km/h, a usual threshold of traction control (estimate)
struct LaunchRequest {double rpm,throttle=1.,clamp=1.;bool slipping=false,staged=false;};
static LaunchRequest launch_request(const Car& car,double pedal,double speed,double rpm,double ratio){
 const auto& s=car.setup->s;
 LaunchRequest req{s.idle[0]+1700*pedal};
 if(car.gear!=1 || ratio<=0 || !alive(car,J_gearbox))return req;
 if(s.tc_on[0])req.rpm=s.idle[0]+pedal*(car.setup->launch_rpm-s.idle[0]);
 if(car.shift>0)return req;
 const auto& c=car.c;
 const double radius=std::max(.10,.5*(c[2].radius+c[3].radius)),target=s.tc_slip[1];
 const double road_rpm=(1+target)*(speed/radius*ratio/rpm_unit);
 req.slipping=s.tc_on[0] && road_rpm<req.rpm;
 req.staged=s.tc_on[0] && speed<.5 && car.input[2]>.8 && pedal>.8;
 // Slip is specified against ground speed. Bristle strain uses peripheral speed.
 const double strain=target/(1+target);
 double thrust=0,torque=0;
 for(int i=2;i<4;i++){
  const auto& t=c[i];double force=0;
  for(int j=0;j<3;j++)force+=t.skin.fraction[j]*parabolic_traction(t.skin.stat[j],t.skin.moving[j],s.tyre_long[i]*strain).force;
  thrust+=t.load*force;
  const double dw=((1+target)*speed-t.spin.speed*t.radius)/radius;
  torque+=t.load*force*t.radius+t.spin.inertia*dw/.033;
 }
 torque=clip(torque/std::max(.1,ratio*s.drive_efficiency[0]),0.,s.clutch_torque[0]);
 // Without traction control the wheels may spin up, but the actuator still spares the shafts.
 req.clamp=clip((s.tc_on[0]?1.:1.6)*torque/std::max(1.,s.clutch_torque[0]),0.,1.);
 if(!s.tc_on[0])return req;
 // Meter air for the transmitted torque and acceleration of the rotating masses.
 const double accel=thrust/car.setup->total_mass;
 const double spin_up=(car.crank.inertia*ratio+(car.output.inertia+c[2].spin.inertia+c[3].spin.inertia)/ratio)*(1+target)*accel/radius;
 const double drag=s.engine_friction[0]+rpm*(s.engine_friction[1]+rpm*s.engine_friction[2]);
 const double desired=(req.staged?0:torque)+drag+(req.slipping?0:spin_up)
                   +car.crank.inertia*(std::max(req.rpm,road_rpm)-rpm)*rpm_unit/.033;
 const double indicated=std::max(1.,sample(s.torque_rpm,s.torque_nm,16,rpm)+drag);
 req.throttle=clip(desired/indicated*(101325+s.boost_ref[0])/(car.sky.pressure+s.boost_max[0])
                       *car.induction.charge_temperature/car.setup->charge_ref,0.,1.);
 return req;
}
void Car::asked(int from,int to){change.age=0;change.length=shift;change.from=from;change.to=to;}
// Who changes gear decides first, then the finger goes to the paddle, then it pulls: `finger` seconds. As the revs rise steadily he sees the moment
// coming and decides that much sooner. Where a bump throws the revs over the mark the change comes up to that much later.
// change.due: seconds until the pull, exact from the decision on, a guess from the revs before, 99 for never.
constexpr double finger=.10,resting=.05;
int Car::decide(double h,bool automatic,int gears){
 const auto& s=setup->s;change.age+=h;const double speed=std::abs(output.speed),v=std::abs(dot(body.v,body.R.z));
 // How fast the revs go up he feels in his back: the jumps of the wheels on a bumpy road say nothing about it.
 change.rate=relax(change.rate,(v-change.seen)/h,h,.12);change.seen=v;const double rate=change.rate*speed/std::max(v,3.);change.due=99;
 if(!automatic || shift>0 || gear<1){change.call=-1;change.next=gear;return gear;}
 const double per=rpm_unit/std::max(1e-6,std::abs(s.ratio[gear]*s.final[0])),high=s.shift_up_rpm[gear]*per,low=s.shift_down_rpm[gear]*per;
 const bool grip=traction>.96 && std::max(c[2].ratio,c[3].ratio)<.23;
 if(change.call>=0){
  change.call=std::max(0.,change.call-h);change.due=change.call;const bool up=change.next>gear;
  if(up?speed<.96*high:speed>1.04*low){change.call=-1;change.next=gear;change.due=99;return gear;}     // it has turned out otherwise: the finger goes back
  if(change.call>0)return gear;
  if(up && !grip){change.due=resting;return gear;}     // while the wheels spin the finger lies on the paddle and does not pull yet
  change.call=-1;return change.next;
 }
 const bool above=speed>high,below=speed<low,up=above || (!below && rate>0);change.next=gear;
 if(up?gear>=gears || v<=6:gear<=1)return gear;
 const double gap=above || below?0.:((up?high:low)-speed)/(std::abs(rate)>1e-3?rate:std::copysign(1e-3,rate));
 if(gap>=9)return gear;
 change.next=gear+(up?1:-1);change.due=std::max({hold,finger,gap});
 if(gap<=finger && hold<=finger)change.call=finger;
 return gear;
}
void Car::drivetrain(double h){
 auto& s=setup->s;double rpm=crank.speed/rpm_unit;
 double pedal=clip(input[1],0,1),speed=std::abs(dot(body.v,body.R.z));
 const double keys[]={0,.25,.5,.75,1};
 gas=relax(gas,sample(keys,s.throttle_map,5,pedal),h,std::max(.001,s.throttle_time[0]));
 pedal_box(h);
 int gears=int(clip(s.gears[0],1,7)),request=int(clip(input[3],0,gears));shift=std::max(0.,shift-h);
 if(shift==0 && shift_duration>0){gear=next_gear;shift_duration=0;}
 hold=std::max(0.,hold-h);const int wanted=decide(h,request==0,gears);if(!request)request=wanted;
 if(request!=gear && shift==0){
  downshift=request<gear;next_gear=request;
  shift_duration=std::max(h,downshift?s.shift_down_time[0]:s.shift_up_time[0]);
  shift=shift_duration;asked(gear,next_gear);hold=.32+shift;shift_from_speed=crank.speed;shift_start_clutch=clutch;
 }
 // The selector moves only after the old pair is unloaded.
 double release=shift>0 && shift_duration==0?0.:1.;
 if(shift>0 && shift_duration>0){
  release=clip(1-(shift_duration-shift)/std::min(.012,.15*shift_duration),0.,1.);
 }
 if(shift_duration>0 && release==0)gear=next_gear;
 const double ratio=s.ratio[gear]*s.final[0];
 // The speed at which this gear would turn the crank. A car that rolls against its gear would turn it backwards: there is no common speed then.
 const double coupled_rpm=std::max(0.,output.speed*ratio)/rpm_unit;
 const auto launch=launch_request(*this,pedal,std::max(0.,dot(body.v,body.R.z)),rpm,ratio);
 if(s.tc_on[0]){
  const double target=std::max(.01,s.tc_slip[gear]);
  // At walking pace a share of the road speed is less than wheel sensors resolve, and soft ground bears only when the tread moves over it.
  // The computer therefore always lets the tread run ahead by a least speed; from 12 m/s on, at 12 %, the share alone counts.
  // Each wheel is compared with the ground under itself: in a bend the outer one is faster than the car without spinning.
  const double allowed=std::max(target,least_slip/std::max(1.,speed)),slip=std::max(c[2].ratio,c[3].ratio);
  const double error=gear==1||speed>8?clip((slip-allowed)/allowed,-1.,1.):-1.;
  traction=clip(traction-h*error*(error>0?s.tc_cut[0]:s.tc_return[0]),.12,1.);
 }
 double throttle=std::min(gas*traction,launch.throttle);
 double idle=clip((s.idle[0]+80-rpm)/350.,0.,1.);
 if(shift>0 && release==0){
  throttle=0;
  if(downshift){
   const double target=std::abs(output.speed*s.final[0]*s.ratio[gear]);
   const double match=shift_from_speed+clip(s.blip[0],0.,1.)*std::max(0.,target-shift_from_speed);
   const double needed=crank.inertia*(match-crank.speed)/std::max(.012,shift);
   if(s.blip[0]>0 && target>shift_from_speed)
    throttle=clip(needed/std::max(1.,sample(s.torque_rpm,s.torque_nm,16,rpm))*(101325+s.boost_ref[0])/(sky.pressure+boost),0.,1.);
  }
 }
 const double opening=std::max(idle*.26,throttle);
 // The turbo gas path is quasi-steady on a 2 ms interval. Integrate rotor
 // kinetic energy from exhaust work, compressor enthalpy rise and bearing losses.
 auto& stage=induction;
 stage.elapsed+=h;
 if(stage.elapsed>=.002){
  const double ambient=sky.pressure,temperature=sky.temperature;const double radius=s.turbo[0]>0?s.turbo[0]:.026,omega_limit=tip_limit/radius,choke=s.turbo[1]>0?s.turbo[1]:.78;
  constexpr double eta=.74;
  const double exhaust_flow=stage.exhaust_flow;
  const double exhaust_temp=exhaust_state(stage.exhaust_power,exhaust_flow,temperature,ambient,{287.,1.34}).temperature;
  // The nozzles of the turbines must swallow all the gas: choked above a ratio of 1.86.
  const double choked=s.turbine_area[0]>0?exhaust_flow*std::sqrt(exhaust_temp)/(s.turbine_area[0]*.0397*ambient):0;
  const double exhaust_pr=1+std::min(2.5,s.turbine_area[0]>0?(choked>1.86?choked-1:.86*(choked/1.86)*(choked/1.86)):exhaust_flow*5.*2100./std::max(500.,s.boost_rpm[0]));
  const double port=.00166,pressure=ambient*(exhaust_pr-1); // 46 mm port.
  stage.leak_flow=0;
  for(int bank=0;bank<2;bank++){
   auto& joint=joints[J_turbo+bank];
   if(!joint.reaction(pressure*port,0)){stage.leak_flow+=.5*exhaust_flow;continue;}
   if(joint.play<=0)continue;
   double lifted=std::max(0.,pressure*port-joint.clamp_load());
   if(lifted<=0)continue;
   double gap=std::min(joint.play,lifted/2.e5);
   double rate=gas_orifice({ambient*exhaust_pr,exhaust_temp,0},{ambient,temperature,0},{287.,1.34},pi*.046*gap,.68);
   stage.leak_flow+=std::min(.5*exhaust_flow,rate);
  }
  const double turbo=.5*(alive(*this,J_turbo)+alive(*this,J_turbo+1));
  const double target=std::max(0.,s.boost_max[0])*turbo*opening;
  stage.leak_heat=exhaust_flow>0?stage.exhaust_power*(stage.leak_flow/exhaust_flow):0;
  const double available=std::min(std::max(0.,stage.exhaust_power-stage.leak_heat),
        turbine_power(exhaust_flow-stage.leak_flow,exhaust_temp,ambient*exhaust_pr,ambient,{287.,1.34},.72));
  const Blower map{radius,std::max(.05,choke*turbo),s.turbo[2]>0?s.turbo[2]:std::max(.000002,.00024*s.boost_time[0]),omega_limit,head_coefficient,eta,.000002,.018};
  const auto point=blow(map,stage.omega,ambient+boost,std::max(200.,stage.charge_temperature),s.turbo[3]>0?s.turbo[3]:.02,stage.air_flow,available,ambient+target,ambient,temperature,{287.,1.4},stage.elapsed);
  stage.omega=point.speed;
  // A closing throttle leaves the pipe under pressure: the blow-off valve opens a third of a bar above the plenum (spring, estimate).
  boost=turbo>0?std::min(point.pressure-ambient,target+35000):0;
  const double effectiveness=s.intercooler_effectiveness[0];
  const double pressed=turbo>0?point.temperature:temperature;
  if(s.core[8]>0){
   // The charge gives its heat to the metal of the intercoolers, and that to the air outside. After a stop they are warm, before a sprint they are cold.
   const Core core{s.core[6],s.core[7],s.core[8]};const double air=core_air[2]*sky.density,inside=stage.air_flow;
   const double give=inside>0?-std::expm1(-inner_conductance(core,inside)/(inside*1006)):1,take=air>0?-std::expm1(-air_conductance(core,air)/(air*1006)):0;
   stage.charge_temperature=pressed+(stage.core-pressed)*give;
   stage.core+=stage.elapsed*(inside*1006*(pressed-stage.charge_temperature)-(air*1006*take+2)*(stage.core-temperature))/std::max(500.,s.core_heat[0]);
  }else stage.charge_temperature=cooled_charge(pressed,temperature,effectiveness>0?effectiveness:.70);
  // One-zone Livengood-Wu end-gas residence near TDC (30 crank degrees).
  const double end_pressure=setup->compression_p*std::min(ambient+boost,(ambient+s.boost_max[0])*opening);
  const double delay=autoignition_delay(end_gas,stage.charge_temperature*setup->compression_t,end_pressure);
  const double integral=knock_integral_step(0,delay,std::max(1.,30+s.spark_trim_deg[0])/(6*std::max(400.,rpm)));
  // The torque table already holds the late spark that its own charge asks for. Only what goes beyond that costs more.
  const double usual=s.charge_ref[0]>0?knock_integral_step(0,autoignition_delay(end_gas,setup->charge_ref*setup->compression_t,end_pressure),30/(6*std::max(400.,rpm))):1;
  stage.timing=1/std::max(1.,integral/std::max(1.,usual));
  stage.elapsed=0;
 }
 // Pedal map requests a fraction of this hardware's full-load charge.
 const double metered=std::min(sky.pressure+boost,(sky.pressure+std::max(0.,s.boost_max[0]))*opening);
 const double manifold=std::max(25000.,metered);
 const double inlet=stage.charge_temperature;
 const double density=manifold/(287*inlet);
 auto gasoline=gasoline_fuel();
 // Between one atmosphere and the full boost both the filling and the share of the heat that becomes work go over from one table to the other.
 const double full=s.fill_low[0]>0 && s.boost_ref[0]>1e3?clip((manifold-101325)/s.boost_ref[0],0.,1.):1;
 int cell=1;while(cell<15 && s.torque_rpm[cell]<rpm)cell++;const double along=clip((rpm-s.torque_rpm[cell-1])/std::max(1e-9,s.torque_rpm[cell]-s.torque_rpm[cell-1]),0.,1.);
 auto table=[&](const double* low,const double* high){const double y=high[cell-1]+along*(high[cell]-high[cell-1]);return full<1?y+(1-full)*(low[cell-1]+along*(low[cell]-low[cell-1])-y):y;};
 double air=cycle_air_mass(.004,density,table(setup->ve_low,setup->ve));
 // The computer burns the correct mixture while little is asked for, and goes over to the one in its map between .8 and 1 bar in the plenum.
 mixture=s.fill_low[0]>0?1+(s.mixture[0]-1)*clip((manifold-8e4)/2e4,0.,1.):s.mixture[0];
 bool fires;const double turning=cranking(h,manifold,fires);
 double charge=air/gasoline.stoich_air_fuel*mixture*(metered/manifold);
 if(!fires || rpm>s.limiter[0] || fuel<=0 || !alive(*this,J_intake) || !alive(*this,J_tank))charge=0;
 double hz=std::max(0.,cycle_rate(crank.speed,2));if(s.fuel_rate[0]>0 && hz>0)charge=std::min(charge,s.fuel_rate[0]/hz);charge=charge_limit(charge,fuel,hz*h);
 // Early heat release in the compressed clearance gives a peak separating
 // force on the projected bore. A broken bank admits air but receives no fuel.
 const double early_heat=.45*std::min(charge,air/gasoline.stoich_air_fuel)*gasoline.heating_value;
 const double peak=manifold*setup->compression_p+.34*early_heat/(.004/9.2);
 const double seal=head_seal(peak,air,hz,h);
 fire_peak[0]=manifold*setup->compression_p;fire_peak[1]=peak;
 const double banks=.5*(alive(*this,J_head)+lid_open[0]+alive(*this,J_head+1)+lid_open[1]);
 charge*=banks;
 const double share=table(setup->share_low,setup->share)*health;
 auto cycle=combustion_energy(air*banks,charge,gasoline,share,stage.timing,s.cooled[0]>0?std::min(1.,table(s.cooled_low,s.cooled)/std::max(.1,1-share*stage.timing)):.29);
 const double retained=(banks>0?seal/banks:0)*sparks;
 // What leaves unburnt heats nothing in front of the turbines.
 if(s.cooled[0]>0)cycle.exhaust=std::max(0.,cycle.exhaust-(1-charge_heat*gasoline.stoich_air_fuel/gasoline.heating_value)*std::min(charge,air*banks/gasoline.stoich_air_fuel)*gasoline.heating_value);
 cycle.work*=retained;cycle.coolant*=retained;
 stage.air_flow=air*hz;stage.exhaust_flow=(air*banks+charge)*retained*hz;
 stage.exhaust_power=cycle.exhaust*retained*hz;
 double friction=s.engine_friction[0]+rpm*(s.engine_friction[1]+rpm*s.engine_friction[2]);
 // The full-open torque map includes gas exchange. A throttled intake adds a negative p–V loop.
 // Motored manifold vacuum is limited by leakage and residual gas to about 25 kPa absolute.
 double pump=pumping_work(clip(manifold,25000.,sky.pressure),sky.pressure,.004);
 engine_torque=cycle_torque(cycle.work+pump,2)-friction+turning;
 burn=charge*hz;fuel=std::max(0.,fuel-burn*h);
 double inlet_speed=std::max(0.,speed-wake_front);
 if(s.core[2]>0 && (thermal_tick&31u)==0){
  // Air comes through the radiator by the speed of the car or by its fan, water by the pump on the crank or by an electric one.
  const double ram=core_air[0],through=std::sqrt(ram*ram+s.fan_flow[0]*s.fan_flow[0]*(ram<.5?1:0));
  water_ua=core_exchange({s.core[0],s.core[1],s.core[2]},through*sky.density,s.water_flow[0]*rpm+s.water_flow[1],3600);
  oil_ua=core_exchange({s.core[3],s.core[4],s.core[5]},core_air[1]*sky.density,870*std::min(40./60000.,8e-6*.80*std::max(0.,rpm)/60.),2050);
 }
 double cooling=s.core[2]>0?water_ua*alive(*this,J_cooler)*(coolant.temperature-sky.temperature)*clip((coolant.temperature-s.water_opens[0])/10.,0.,1.)
  :convection_power(2850*(.22+inlet_speed*.020)*alive(*this,J_cooler),s.cool_area[0],coolant.temperature,sky.temperature)*clip((coolant.temperature-354)/10.,0.,1.);
 // Ring/liner losses heat the block; bearings and oil jets return heat to the sump.
 double friction_w=dissipated_power(friction,crank.speed);
 oil_input=.44*friction_w;
 // Effective gallery exchange: 8 cm³/rev pump, 80% delivery, relief at 40 L/min.
 double oil_flow=std::min(40./60000.,8e-6*.80*std::max(0.,rpm)/60.);
 double oil_to_block=convection_power(.55*870*2050*oil_flow,1.,oil.temperature,block.temperature);
 double jacket=convection_power(1400.,1.,block.temperature,coolant.temperature);
 // Compact finned core. Integrate heat each tick; air-side conductance varies on the flow time scale.
 if(rpm>setup->rev_limit)internals(rpm,0,h);
 if((thermal_tick++&31u)==0){
  internals(rpm,rpm*opening/6000,32*h);plugs(hz*cycle.coolant/8,32*h);age(rpm,opening,32*h);if(s.seal_n[0]>0 || leaking || lid_open[0] || lid_open[1])fluids(rpm,opening,32*h);bearings(rpm,opening,32*h);
  if(!(s.core[2]>0)){
  double length=.060,re=reynolds_number(1.16,.24*inlet_speed,length,1.85e-5);
  double air_h=std::max(5.,convection_coefficient(nusselt_plate(re,.71),.0265,length));
  oil_ua=air_h*s.oil_area[0]*8*.75;}
 }
 double oil_opening=clip((oil.temperature-372.15)/20.,.07,1.);
 double oil_cooling=convection_power(oil_ua*oil_opening*alive(*this,J_cooler+1),1.,oil.temperature,sky.temperature);
 oil=heat_added(oil,h*(oil_input-oil_to_block-oil_cooling));
 block=heat_added(block,h*(.50*friction_w+oil_to_block-jacket+.08*stage.leak_heat));
 if(core_opening>0 && !aligning && water_lost<s.coolant_mass[0]){
  double pressure=4500+90000*clip((coolant.temperature-293.15)/80.,0.,1.);
  water_lost=std::min(s.coolant_mass[0],water_lost+h*1000*std::sqrt(pressure/orifice_pressure_drop(1.,1000.,core_opening,.62)));
  coolant.capacity=4180*std::max(.1,s.coolant_mass[0]-water_lost);
 }
 if(water_lost>0){
  // The pump draws air once a third of the coolant is gone, and moves nothing when two thirds are (estimates). The heads then take up the heat.
  cooling*=clip(2-3*water_lost/std::max(.1,s.coolant_mass[0]),0.,1.);coolant.capacity=std::max(coolant.capacity,21000.);
 }
 heat_in=hz*cycle.coolant+jacket;heat_out=cooling;
 coolant=heat_added(coolant,h*(heat_in-cooling));
 if(coolant.temperature>399 || oil.temperature>440)health=std::max(0.,health-h*.015);
 V axis=motor.R.z;
 internal_drive(motor,crank,axis,std::max(-crank.inertia*crank.speed,h*engine_torque));

 output.inertia=std::max(.05,s.gear_inertia[0]*s.final[0]*s.final[0]);
 // Automated launch clutch holds the crank near its launch speed under full pedal.
 double demand=shift>0 || !alive(*this,J_gearbox)?0:clip((rpm-launch.rpm+450)/500,0.,1.);
 if(speed>11 && rpm>s.idle[0] && coupled_rpm>.5*s.idle[0])demand=shift>0?0:double(alive(*this,J_gearbox));
 // Near synchronous speed the clamp can close fully. Once locked its capacity
 // is an upper bound; the transmitted torque is set by the coupled inertias.
 if(gear==1 && coupled_rpm>=launch.rpm && shift==0 && alive(*this,J_gearbox))demand=1.;
 if(launch.slipping && rpm>coupled_rpm){
  // While the turbo spools, reserve actual crank torque for the run to launch
  // speed. A clamp based solely on rpm can stall this acceleration indefinitely.
  const double reserve=crank.inertia*(launch.rpm-rpm)*rpm_unit/.033;
  // The clamp is worked out for asphalt. On less grip the computer trims it with the throttle, or the crank's momentum would keep the wheels spinning.
  demand=clip((engine_torque-reserve)/std::max(1.,s.clutch_torque[0]),0.,launch.clamp*(s.tc_on[0]?traction:1.));
 }
 // A lifted pedal lowers the launch speed at once. Closing fully on a crank that
 // still runs far above the wheels would send its momentum through the shafts.
 if(rpm>coupled_rpm+300)demand=std::min(demand,launch.clamp);
 // Anti-stall: the clutch opens before the wheels can pull the crank below the speed at which it runs by itself.
 if(coupled_rpm<.5*s.idle[0] && (pedal<.01 || rpm<.7*s.idle[0]))demand=0.;
 if(launch.staged || (speed<.5 && pedal<.01) || gears_scuffed>=1 || (gear>0 && s.ratio[gear]<=0))demand=0.;      // no pair of teeth, no drive
 // The foot. The pedal lifts the pressure plate between these shares of its way: above the first the plates carry all they can, below the last nothing.
 clutch_pedal+=clip(clutch_foot-clutch_pedal,-foot::up*h,foot::down*h);
 const double pressed=clip((foot::open-clutch_pedal)/(foot::open-foot::bite),0.,1.);
 clutch=shift>0?shift_start_clutch*release:relax(clutch,demand,h,demand<clutch?.009:.033);
 clutch=std::min(clutch,pressed);
 double avg=(c[2].spin.speed+c[3].spin.speed)*.5;
 double rate=std::max(0.,s.shaft_rate[0]+s.shaft_rate[1]);
 const double inv_axle=.25*(1/c[2].spin.inertia+1/c[3].spin.inertia);
 auto solve=[&](bool connected){return coupled_shaft(crank,output,avg,inv_axle,ratio,s.drive_efficiency[0],
    h*clutch*s.clutch_torque[0],shaft_angle[0],connected?rate:0.,connected?35.:0.,h);};
 bool available=alive(*this,J_diff) && rate>0;
 for(int i=0;i<4;i++)available=available && alive(*this,J_shaft+i);
 auto impulses=solve(available);
 double axle=impulses.elastic/h;
 if(available){
  for(int i=0;i<2;i++)if(s.shaft_strength[i]>0 && std::abs(.5*axle)>s.shaft_strength[i])
   joints[J_shaft+i].broken=true;
  for(int i=0;i<4;i++){auto& j=joints[J_shaft+i];j.shuffle(axle/(2*.035));available=available && j.accepts(axle/(2*.035));}
  if(!available){impulses=solve(false);axle=0;}
 }
 shaft_engaged=available;
 if(!available)shaft_angle[0]=0;
 crank.kick(-impulses.clutch);output.kick(impulses.mesh-impulses.elastic);heat+=impulses.heat;slip_work+=std::abs(impulses.clutch*(crank.speed-ratio*output.speed));
 motor.impulse({},axis*impulses.clutch-body.R.x*impulses.mesh);
 double limit=s.diff_preload[0]+std::abs(axle)*(axle>=0?s.diff_power[0]:s.diff_coast[0]);
 double bias=differential_bias(available,c[2].spin.speed-c[3].spin.speed,s.diff_viscous[0],limit);
 clutch_load=impulses.clutch/h;mesh_load=impulses.mesh/h;
 drive[0]=axle*.5-bias;drive[1]=axle*.5+bias;
 V reaction=body.R.x*axle;
 for(int i=2;i<4;i++)reaction+=(c[i].flex||c[i].detached?c[i].loose.R.x:c[i].b.R*setup->c[i].axis)*(-drive[i-2]);
 body.impulse({},reaction*h);
 crank.advance(h);output.advance(h);
}
// Velocity of the air against a point of the car, in the axes of the body. Every piece meets the same twist of the body and the wake of the car ahead.
void Car::meet_air(){const M local=transpose(body.R);air_flow=local*(body.v-wind);air_spin=local*body.w;}
// Air against a place on the body that moves by `relative` against it. meet_air() takes the motion of the body for it.
V Car::air_at(V arm,V relative)const{
 V u=-(air_flow+cross(air_spin,arm)+relative);
 const double high=clip(.5+.5*arm.z/setup->hull.half.z,0.,1.);
 u.z+=wake_rear+high*(wake_front-wake_rear)-side_stream;u.x+=buffet;return u;
}
// Pressure coefficient on the cell of the skin that a cover lies on.
double Car::cover_pressure(const Piece& p,V along)const{
 if(p.near<0)return 0;
 const Hull& hull=setup->skin->hull;return skin_pressure(hull.slender,hull.cells[p.near].out,along,hull.flow[p.near]*along);}
// Whether the part that a piece belongs to has left the car, and where it stands if it moves on its own.
bool Car::gone(const Piece& p)const{
 if(p.part>=0 && held.any())return !held.h.pieces[p.part].there;
 return p.holder && !alive(*this,J_aero+setup->panel_joint[p.holder]);
}
Stance Car::stance(const Piece& p)const{
 Stance s;if(p.part<0 || !held.any())return s;
 const auto& all=held.h.pieces;const auto& q=all[p.part];if(!q.there || q.root<0)return s;
 const auto& r=all[q.root];if(r.node<0)return s;
 s.moved=true;s.about=r.c;s.shift=r.x;s.turn=r.R;s.velocity=r.v;s.spin=r.w;return s;
}
Panel Car::stand(const Piece& p,const Stance& at)const{
 Panel q=p.panel;q.at=at.about+at.turn*(q.at-at.about)+at.shift;q.out=at.turn*q.out;q.ahead=at.turn*q.ahead;return q;
}
// How much of its place a part leaves open that has lifted out of it, from the mean width of the gap along its edges, and the side the gap looks to.
double Car::open_share(const Piece& p,const Stance& at,V& gap)const{
 const Panel q=stand(p,at);const V across=cross(p.panel.ahead,p.panel.out);double sum=0;gap={};
 for(int k=0;k<4;k++){
  const V dir=k<2?p.panel.ahead*(k?-1.:1.):across*(k==2?-1.:1.),turned=k<2?q.ahead*(k?-1.:1.):cross(q.ahead,q.out)*(k==2?-1.:1.);
  const double reach=.5*(k<2?p.panel.chord:p.panel.span),off=std::abs(dot(q.at+turned*reach-p.panel.at-dir*reach,p.panel.out));
  sum+=off/4;gap+=dir*off;}
 return std::min(1.,2*(p.panel.span+p.panel.chord)*sum/p.panel.area());
}
// Air on one piece of the car, whether it is shut, open, loose or bent: all that its part feels, also from the air behind it.
AirLoad Car::piece_air(int i,const Stance& at,double* open)const{
 const Piece& p=setup->pieces[i];V gap{};const bool lies=p.kind==Piece::skin || p.kind==Piece::ground || p.kind==Piece::cover;
 const double share=at.moved && lies?open_share(p,at,gap):0;if(open)*open=share;
 Panel own;const Panel* its=&p.panel;if(at.moved){own=stand(p,at);its=&own;}
 if(p.flap_part>=0 && held.any() && !held.h.pieces[p.flap_part].there){own=*its;own.flap=0;its=&own;}
 const Panel& q=*its;const V u=air_at(q.at-cg,at.moved?at.velocity+cross(at.spin,q.at-at.about-at.shift):V{});
 if(p.kind==Piece::free || p.kind==Piece::skirt)return free_panel(q,p.kind==Piece::free?p.stream*u*p.share:u,sky.density);
 const double speed=norm(u);if(speed<.1)return {};
 const double ram=.5*sky.density*speed*speed,left=1-p.open;
 if(p.region>=0){       // a region of the skin: the pressure outside over all of it, the pressure behind on its area vector, and the air that rubs along it
  AirLoad f;if(share<1){
   const Skin& skin=*setup->skin;const auto load=skin.read(p.region,skin.look(u/speed));const auto& r=skin.regions[p.region];
   V force=(load.force+beside[i].force)*ram+r.face*inner_air+r.rub*u*(.5*sky.density*speed*(.0040+.02*q.rough)),turn=(load.moment+beside[i].moment)*ram;
   if(at.moved){force=at.turn*force;turn=at.turn*turn;}
   f.force=force*(1-share);f.moment=turn*(1-share);f.outside=load.pressure*ram;}
  if(share>0){const AirLoad free=free_panel(q,u,sky.density);f.force+=free.force*share;f.moment+=free.moment*share;}
  f.force=f.force*left;f.moment=f.moment*left;return f;}
 double outside=piece_outside[i];
 if(p.kind==Piece::skin)outside=ram*p.side;
 else if(p.kind==Piece::cover)outside=ram*cover_pressure(p,u/speed);
 AirLoad f=panel_air(q,u,sky.density,inner_air,outside,share);f.outside=outside;f.force=f.force*left;f.moment=f.moment*left;return f;
}
// The gap under the car: pressure under every piece that faces the ground, by its clearance to the surface that lies under its two ends.
void Car::under(double* pressure){
 const auto& all=setup->pieces;Gap gap[Channel::most];int at[Channel::most],n=0;double q=0;
 auto clear=[&](V arm){const V place=body.point(arm);return std::max(.004,(place.y-bed(road,place))*road.normal.y);};
 double nose=1,tail=0,high=0,low=0;Skin::Tilt t{};      // the plain gap: the plane of the underside from the back end of the shape to its front
 if(setup->skin){nose=setup->skin->front;tail=setup->skin->back;for(const auto& p:all)if(p.kind==Piece::ground){const double y=p.panel.at.y;high=clear(V{0,y,nose}-cg);low=clear(V{0,y,tail}-cg);break;}t=Skin::tilt(high,low);}
 bool before=false;                      // where a cover ends next to bare metal, its edge stands in the stream
 for(int i=0;i<int(all.size()) && n<Channel::most;i++)if(all[i].kind==Piece::ground){
  const auto& p=all[i].panel;const V half=p.ahead*(.5*p.chord);const double front=clear(p.at+half-cg),back=clear(p.at-half-cg);
  // Without its smooth cover the car shows tubes and pans to the ground: they lie higher and rub ten times as much.
  const bool bare=all[i].open>.5 || gone(all[i]);
  const double up=bare?.05:0,own=.5*(front+back)+up;double side=0,lip=0;
  for(int s=-1;s<2;s+=2){double shut=0,left=own;
   if(!bare)for(const auto& k:all)if(k.kind==Piece::skirt && k.panel.at.x*s>0 && !gone(k)){
    const double z=std::min(p.at.z+.5*p.chord,k.panel.at.z+.5*k.panel.chord)-std::max(p.at.z-.5*p.chord,k.panel.at.z-.5*k.panel.chord);
    shut=clip(z/p.chord,0.,1.);left=std::min(own,clear(k.panel.at-V{0,.5*k.panel.span,0}-cg));lip+=.5*shut*k.extra;}
   if(all[i].extra>1)left=std::min(left,front),shut=1;                      // fins reach down to the level of the floor: there air can only come in below them
   side+=.5*(own+shut*(left-own)+all[i].share);}
  Gap& now=gap[n];now=Gap{};now.front=front+up;now.back=back+up;now.length=p.chord;now.width=p.span;now.side=side;now.lip=lip;now.wall=.008*(1+9*bare)*(1+3*p.rough);
  now.fins=std::max(1,int(all[i].extra));now.sharp=!bare && n==0;now.edge=bare!=before;
  if(setup->skin)for(int k=0;k<=Channel::parts;k++){double a=all[i].along[k],b=all[i].aside[k];for(int c=0;c<Skin::steps*Skin::steps;c++){const auto& l=all[i].lean[c/Skin::steps][c%Skin::steps];a+=t.w[c]*l[0][k];b+=t.w[c]*l[1][k];}gap[n].along[k]=std::max(.1,a);gap[n].aside[k]=b;
   if(k==0 || k==Channel::parts)gap[n].even[k>0]=low+(high-low)*(p.at.z+p.chord*(.5-double(k)/Channel::parts)-tail)/(nose-tail);}
  before=bare;at[n++]=i;}
 if(!n)return;
 const V u=air_at(-cg+all[at[n/2]].panel.at,{});q=.5*sky.density*u.z*u.z;
 if(-u.z<2){for(int k=0;k<n;k++)pressure[at[k]]=q*BASE_PRESSURE;return;}
 double p[Channel::most],wake=BASE_PRESSURE;for(int i=0;i<int(all.size());i++)wake+=all[i].draw*bound[i];channel.solve(gap,n,p,std::clamp(wake,-1.,.5));for(int k=0;k<n;k++)pressure[at[k]]=q*p[k];
}
// N m at the crank with the pedal down for as long as it takes: the boost that the turbines hold, and the fuel that the pump brings.
double Build::full_torque(double rpm)const{
 const double hold=s.boost_reach[0]>0?sample(s.torque_rpm,s.boost_reach,16,rpm):1,boost=hold*std::max(0.,s.boost_max[0]),full=s.fill_low[0]>0 && s.boost_ref[0]>1e3?clip(boost/s.boost_ref[0],0.,1.):1;
 auto table=[&](const double* low,const double* high){return sample(s.torque_rpm,low,16,rpm)*(1-full)+sample(s.torque_rpm,high,16,rpm)*full;};
 const FuelData fuel=gasoline_fuel();const double air=cycle_air_mass(.004,(101325+boost)/(287*charge_ref),table(ve_low,ve)),hz=rpm/120;
 double charge=air/fuel.stoich_air_fuel*s.mixture[0];if(s.fuel_rate[0]>0)charge=std::min(charge,s.fuel_rate[0]/hz);
 return cycle_torque(combustion_energy(air,charge,fuel,table(share_low,share)*s.engine_health[0],1,.29).work,2)-s.engine_friction[0]-rpm*(s.engine_friction[1]+rpm*s.engine_friction[2]);
}
// What the maker would write on the sheet: greatest power in W and torque in N m below the limiter, then the front share of the brakes and the four torques
// with pads of 300 C, all wheels turning and the foot at its full force.
extern "C" __attribute__((visibility("default"))) int engine_rated(const double* p,double* out){
 Spec s;std::memcpy(&s,p,sizeof s);for(size_t i=0;i<sizeof s/sizeof(double);i++)if(!std::isfinite(p[i]))return -1;
 std::fill(out,out+7,0.);
 try{
  const Build b(s);const double top=std::min(s.limiter[0],s.torque_rpm[15]);
  for(double r=s.torque_rpm[0];r<=top;r+=10){const double t=b.full_torque(r);out[1]=std::max(out[1],t);out[0]=std::max(out[0],t*r*rpm_unit);}
  double all=0;
  for(int i=0;i<4;i++){const int a=i/2;const double line=s.pedal_force[0]*s.pedal_ratio[0]*(a?1-s.balance_bar[0]:s.balance_bar[0])/std::max(1e-6,s.master_area[a])*(1-s.brake_air[i]);
   out[3+i]=2*sample(s.pad_temp,s.pad_mu+5*i,5,300)*line*s.piston_area[i]*s.pad_radius[i];all+=out[3+i];}
  out[2]=all>0?(out[3]+out[4])/all:0;
 }catch(...){return -2;}
 return 0;
}
// A part that sits tight hands its load on to the body here. One that moves on its own passes on only what its screws, hinges and straps bear (holding.cpp);
// the air behind it still presses on the body on the other side.
void Car::aero(double h){
 const auto& s=setup->s;const auto& all=setup->pieces;const int count=int(clip(s.aero_n[0],0,16)),n=int(all.size());
 sky=sea.above(body.p.y);core_air[0]=core_air[1]=core_air[2]=0;meet_air();bool off[80];for(int i=0;i<n;i++)off[i]=gone(all[i]);
 static const Stance still;static thread_local Stance moves[80];const Stance* stands[80];const bool some=held.h.loose_count>0;
 for(int i=0;i<n;i++){stands[i]=&still;if(some && !off[i]){moves[i]=stance(all[i]);if(moves[i].moved)stands[i]=&moves[i];}}
 for(int k=0;k<16;k++){surface_force[k]={};surface_lever[k]=0;}
 double open[80]{},hole[80]{};Skin::Push push[80];bool whole[80]{};under(piece_outside);
 // Openings let the outer pressure into the body. Closed, it only has its seams: a little at the nose, more at the back (estimates).
 const V front=air_at({0,0,setup->hull.half.z},{});const double q=.5*sky.density*dot(front,front);
 Opening ways[164]{{.02,.5*q},{.06,BASE_PRESSURE*q}};int way=2;double swept=0;
 for(int i=0;i<n;i++)if((all[i].kind==Piece::skin && all[i].share>0) || all[i].kind==Piece::cover){
  V gap{};const auto& p=all[i];const double share=off[i]?1:stands[i]->moved?open_share(p,*stands[i],gap):0;
  open[i]=share+(1-share)*p.open;hole[i]=0;
  if(stands[i]->moved && p.kind==Piece::skin){const Panel now=stand(p,*stands[i]);swept+=dot(stands[i]->velocity+cross(stands[i]->spin,now.at-stands[i]->about-stands[i]->shift),now.out)*now.area()*(1-open[i]);}
  if(open[i]>0){const V u=air_at(p.panel.at-cg,{});const double speed=std::max(.1,norm(u)),wide=norm(gap);
   // A gap looks to the side that has lifted; a missing panel leaves a hole that looks out.
   const double ram=.5*sky.density*speed*speed;const bool lifted=wide>1e-9 && share<1;whole[i]=p.region>=0 && !lifted;
   if(whole[i]){       // air is pushed in on one part of the hole and drawn out on the rest
    const Skin& skin=*setup->skin;const auto look=skin.look(u/speed);auto& b=push[i];b=skin.push(p.region,look);const double area=skin.regions[p.region].area,rest=area-b.area,sum=skin.read(p.region,look).pressure*area;
    if(b.area>1e-6)ways[way++]={open[i]*b.area,ram*b.load/b.area};
    if(rest>1e-6)ways[way++]={open[i]*rest,ram*(sum-b.load)/rest};
    b.force=b.force*ram;
   }else{hole[i]=ram*(lifted && setup->skin?skin_pressure(setup->skin->hull.slender,unit(gap+p.panel.out*(wide*share)),u/speed,p.stream*u/speed):p.kind==Piece::cover?cover_pressure(p,u/speed):p.side);
    ways[way++]={open[i]*p.panel.area(),hole[i]};}}}
 // Two fifths of the box round the body are air (estimate).
 const V half=setup->hull.half;const double inner=inner_air=way==2 && swept==0?-.13*q:breathe(inner_air,ways,way,swept,.4*8*half.x*half.y*half.z,std::max(h,air_since),sky.density);air_since=0;
 V total{},turning{},aside{};auto onto=[&](int k,V arm,const AirLoad& f){total+=f.force;turning+=cross(arm,f.force)+f.moment;surface_force[k]+=f.force;surface_lever[k]-=f.force.y*(arm+cg).z;};
 // First what stands free in the stream: its circulation changes the pressure on the skin near it.
 AirLoad single[80];
 for(int i=0;i<n;i++)if(all[i].kind==Piece::free || all[i].kind==Piece::skirt){
  const auto& p=all[i];bound[i]=0;if(off[i])continue;
  single[i]=piece_air(i,*stands[i]);
  if(p.kind==Piece::free)bound[i]=circulation(p.panel,single[i].force,air_at(p.panel.at-cg,{}),sky.density);
 }
 std::fill(beside,beside+n,Nudge{});for(const auto& r:setup->reach){beside[r.to].force+=r.force*bound[r.from];beside[r.to].moment+=r.moment*bound[r.from];}
 for(int i=0;i<n;i++){
  const auto& p=all[i];const int k=p.holder;const V arm=p.panel.at-cg;piece_force[i]={};
  if(p.kind==Piece::skin && open[i]>0){
   // Where air flows out, the inner pressure is missing on the hole; where it flows in, it strikes what lies behind with the pressure from outside.
   // The stream over the hole rolls into it.
   const V u=air_at(arm,{}),flat=u-p.panel.out*dot(u,p.panel.out),strike=whole[i]?push[i].force-(setup->skin->regions[p.region].face-push[i].face)*inner:p.panel.out*(-std::max(inner,hole[i])*p.panel.area());
   onto(0,arm,{(strike+flat*(.5*sky.density*norm(u)*HOLLOW*p.panel.area()))*open[i],{}});}
  if(p.kind==Piece::ground && (off[i] || p.open>.5)){          // where the cover is missing the pressure reaches the pans and the tub behind it
   onto(0,arm,skin_panel(p.panel,air_at(arm,{}),sky.density,0,piece_outside[i]));continue;}
  if(off[i])continue;
  if(p.kind==Piece::duct){
   const V u=air_at(arm,{});const double here=.5*sky.density*dot(u,u),speed=std::max(.1,norm(u));
   const double wake=here*(setup->skin?skin_pressure(setup->skin->hull.slender,p.panel.out,u/speed,p.stream*u/speed):BASE_PRESSURE),outlet=p.panel.area()*p.share;
   if(p.flap_part>=0 && p.flap_part<3)core_air[p.flap_part]+=outlet*passage_speed(p.extra,sky.density,.8*here,wake);
   onto(k,arm,{passage(outlet,p.extra,p.panel.out,u,sky.density,.8*here,wake),{}});continue;}
  AirLoad load=p.kind==Piece::free || p.kind==Piece::skirt?single[i]:piece_air(i,*stands[i]);
  if(p.kind==Piece::skin)piece_outside[i]=load.outside;
  piece_force[i]=load.force;piece_moment[i]=load.moment;if(p.kind==Piece::cover)continue;      // its pull is in that of the skin
  V behind{};if(p.kind==Piece::skin || p.kind==Piece::ground)behind=p.panel.out*(inner*p.panel.area()*(1-open[i]));
  if(stands[i]->moved){surface_force[k]+=load.force;surface_lever[k]-=load.force.y*p.panel.at.z;aside+=load.force;total+=-behind;turning+=cross(arm,-behind);continue;}
  load.force=load.force-behind;onto(k,arm,load);
 }
 if(!count)return;
 total.x+=side_force;aero_force=total+aside;aero_moment=turning;body.impulse(body.R*(total*h),body.R*(turning*h));
}
// Drag over dynamic pressure, m2: what the air behind the car has lost.
double Car::drag_area()const{
 const double along=dot(body.v-wind,body.R.z),q=.5*sky.density*along*along;return along>5 && aero_force.z!=0?std::max(0.,-aero_force.z/q):.6;
}

// A valve that has left its cam meets the piston and stays bent; one that is held off its seat burns away. Either way its cylinder no longer
// holds pressure, so the engine loses one part in eight. `load` is speed times throttle over that of full power.
// Rings whose ends press score the bore; half the work of that cylinder goes past them. A rod cap that lifts hammers on its bolts, which last
// about 20 s of it (estimate); at their yield load they go at once, and a rod through the side stops the engine.
void Car::internals(double rpm,double load,double h){
 if(aligning)return;
 const auto& s=setup->s;load=std::min(1.5,load);
 for(int i=0;i<8;i++){
  const double before=std::max({valve_bent[i],valve_burnt[i],.5*ring_scored[i]});
  if(s.valve_hit_rpm[i]>0 && rpm>s.valve_hit_rpm[i])valve_bent[i]=1;
  valve_burnt[i]=std::min(1.,valve_burnt[i]+s.valve_burn[i]*load*h);
  ring_scored[i]=std::min(1.,ring_scored[i]+s.ring_scuff[i]*load*h);
  health=std::max(0.,health-.125*(std::max({valve_bent[i],valve_burnt[i],.5*ring_scored[i]})-before));
  if(s.rod_break_rpm[i]>0 && rpm>s.rod_break_rpm[i])rod_failed[i]=1;
  else if(s.rod_open_rpm[i]>0 && rpm>s.rod_open_rpm[i])rod_failed[i]=std::min(1.,rod_failed[i]+h/20);
  if(rod_failed[i]>=1)health=0;
 }
}

// The tip of a plug sits in the flame and gives its heat to the head, a cold plug by a shorter way than a hot one. Below 500 C the soot of a rich mixture,
// or oil that comes past bad rings, stays on it and leads the spark away; above 950 C it lights the charge before the spark does, and the piston under it melts within minutes (temperatures as makers
// of plugs give them; times are estimates).
void Car::plugs(double heat,double h){
 const auto& s=setup->s;if(aligning || !(s.plug_rise[0]>0))return;
 // A fourth more power asks for a plug one step of 90 K colder: the tip gets hotter with about the third root of the heat.
 double work=0;const double load=std::pow(std::max(0.,heat)/20000,.35);
 for(int i=0;i<8;i++){
  double& T=plug_temp[i];if(T<=0)T=coolant.temperature;
  T=relax(T,coolant.temperature+s.plug_rise[i]*load,h,3);
  plug_fouled[i]=clip(plug_fouled[i]+(crank.speed<20?0:T<773?h/900*(std::max(0.,mixture-1)/.16+ring_scored[i]):-h/20),0.,1.);
  const double early=clip((T-1223)/100,0.,1.);
  if(early>0){const double before=ring_scored[i];ring_scored[i]=std::min(1.,ring_scored[i]+early*h/120);health=std::max(0.,health-.0625*(ring_scored[i]-before));}
  work+=(1-.5*early)*(1-clip(2*plug_fouled[i]-1,0.,1.));
 }
 sparks=work/8;
}

// Metal that touches through the film wears the overlay of a bearing; the table is worked out from the build in internals.cpp. A bearing without
// its overlay seizes on the journal and stops the engine. Without a sump the oil is gone.
void Car::bearings(double rpm,double load,double h){
 if(aligning || rpm<100)return;
 const auto& s=setup->s;const double x=clip((rpm-1000)/2000,0.,4.),hot=clip((oil.temperature-383.15)/40,0.,1.5);const int k=std::min(3,int(x));const double u=x-k;
 const bool dry=!alive(*this,J_sump);const double thin=dry?0:oil_dry;auto at=[&](const double* row){return row[k]+(row[k+1]-row[k])*u;};
 for(int i=0;i<13;i++){
  const double cool=at(s.bearing_wear+5*i),warm=at(s.bearing_wear+65+5*i);double rate=dry?at(s.bearing_dry):std::max(0.,cool+(warm-cool)*hot);
  if(thin>0)rate=std::max(rate,at(s.bearing_dry)*thin);
  if(rate<=0)continue;
  bearing_worn[i]=std::min(1.,bearing_worn[i]+rate*std::max(.1,load)*h);
  if(bearing_worn[i]>=1)health=0;
 }
}

// What runs out through seals with slack screws, and what the car misses then. Oil: the gallery pressure falls when the hole takes more than the pump
// has to spare, and below two litres the pump draws air. A rod gets its oil against the spin of the journal. Brakes: what leaves during a stroke is
// missing at the end of the pedal (pedal_box). Gears without oil scuff.
void Car::fluids(double rpm,double load,double h){
 if(aligning)return;
 const auto& s=setup->s;const double full=std::max(1e-6,s.oil_mass[0]/870),left=std::max(0.,full-oil_lost),drawn=6.4e-6*std::max(0.,rpm)/60*clip(left/.002,0.,1.);
 leaking=true;const int n=int(clip(s.seal_n[0],0,24));
 auto hole=[&](int kind,double pressure){double sum=0;
  for(int i=0;i<n;i++){const double* q=s.seals+7*i;if(int(q[0])==kind)sum+=seal_opening({q[1],q[2],q[3],q[4],q[5],q[6]},pressure);}
  const auto& m=held.machine;
  if((kind==0 || kind==2) && lid_time>0)for(int b=0;b<2;b++)if(lid_open[b])sum+=phys::slit(kind==0?m.oil_area:m.water_area,kind==0?m.oil_edge:m.water_edge,lid_way[b]/lid_time);
  return sum;};
 auto flow=[](double area,double density,double pressure){return area>0?std::sqrt(pressure/orifice_pressure_drop(1.,density,area,.62)):0.;};
 // The engine itself takes 1.07e-4 m3/s at 2 bar (from engine_oil for the standard build).
 double p=5.5e5,out;
 auto want=[&](double x){return 2.39e-7*std::sqrt(x)+flow(hole(0,x),870,x);};
 if(want(p)>drawn){double low=0;for(int k=0;k<20;k++){const double m=.5*(low+p);(want(m)>drawn?p:low)=m;}}
 out=std::min(flow(hole(0,p),870,p),drawn);oil_pressure=p;
 oil_lost=std::min(full,oil_lost+h*(out+(left>0?flow(hole(1,3e3),870,3e3):0)));oil.capacity=2050*std::max(.5,870*(full-oil_lost));
 const double turn=rpm*rpm_unit*.030,head=std::max(3e4,.5*830*turn*turn);oil_dry=rpm>300?1-clip(left/.002,0.,1.)*std::min(1.,p/head):0;
 const double hot=4500+90000*clip((coolant.temperature-293.15)/80.,0.,1.),water=hole(2,hot);
 if(water>0){water_lost=std::min(s.coolant_mass[0],water_lost+h*1000*flow(water,1000,hot));coolant.capacity=4180*std::max(.1,s.coolant_mass[0]-water_lost);}
 if(rpm>100)fuel=std::max(0.,fuel-h*745*flow(hole(3,4e5),745,4e5));
 for(int axle=0;axle<2;axle++){
  double lost=0;
  for(int i=2*axle;i<2*axle+2;i++){
   const double line=c[i].line,leak=line>1e4?flow(hole(4+i,line),1050,line)*h:0;line_lost[i]+=leak;lost+=leak;
  }
  stroke_lost[axle]=std::max(c[2*axle].line,c[2*axle+1].line)>1e4?stroke_lost[axle]+lost:0;
 }
 // Two litres, of which the teeth need a quarter. Dry teeth scuff through in about 8 minutes at full load (estimate).
 constexpr double box=.002;gear_oil_lost=std::min(box,gear_oil_lost+h*flow(hole(8,3e3),880,3e3));
 gears_scuffed=std::min(1.,gears_scuffed+clip((gear_oil_lost-.75*box)/(.25*box),0.,1.)*std::max(.1,load)*h/480);
 lid_way[0]=lid_way[1]=lid_time=0;
}

// Peak envelope of one firing cylinder per bank. The four chambers share the
// bank preload. Blow-by crosses the open part of the fire ring near firing TDC.
double Car::head_seal(double pressure,double air,double hz,double h){
 constexpr double bore=.086,area=.25*pi*bore*bore; // m, matching the assembly fire ring
 double load=std::max(0.,pressure-sky.pressure)*area,retained=0;
 for(int i=0;i<2;i++){auto& j=joints[J_head+i];
  if(lid_open[i]){retained+=.5*shots[i].share;if(shots[i].share<1)gasket_gap[i]=.0005;continue;}      // free of its bolts; its fluids leave in fluids()
  bool held=!j.broken && j.reaction(load,0);
  double lift=held?std::max(0.,load-.25*j.clamp_load())/(2e8*std::max(.04,j.factor)):0.;
  if(!aligning && lift>.00025)gasket_gap[i]=std::max(gasket_gap[i],std::min(.0005,lift-.00025));
  double gap=std::max(gasket_gap[i],lift);
  if(held && gap==0){retained+=.5;continue;}
  double opening=.25*pi*bore*std::min(.001,held?gap:.001);
  if(held && air>0 && hz>0 && pressure>sky.pressure){
   GasState gas={pressure,1600,pressure/(287*1600)};
   double leak=gas_orifice(gas,{sky.pressure,373.15,.95},{287,1.35},opening,.7);
   retained+=.5*std::max(0.,1-leak/(12*hz*(air/8)));
  }else if(held)retained+=.5;
  if(!aligning && opening>0){
   double resistance=orifice_pressure_drop(1.,1000.,opening*.03,.62);
   water_lost=std::min(setup->s.coolant_mass[0],water_lost+h*1000*std::sqrt(1e5/resistance));
   coolant.capacity=4180*std::max(.1,setup->s.coolant_mass[0]-water_lost);}
 }
 return retained;
}
