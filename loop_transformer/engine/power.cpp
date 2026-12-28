#include "internal.hpp"
static constexpr double least_slip=1.4;      // m/s, tread over ground: 5 km/h, a usual threshold of traction control (estimate)
// Starter with its reduction at the ring gear: torque on the crank at standstill and the crank speed at which it no longer pulls (estimates for about 2 kW).
static constexpr double starter_torque=190.,starter_rpm=420.;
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
 req.throttle=clip(desired/indicated*(101325+s.boost_ref[0])/(101325+s.boost_max[0])
                       *car.induction.charge_temperature/310.,0.,1.);
 return req;
}
void Car::drivetrain(double h){
 auto& s=setup->s;double rpm=crank.speed/rpm_unit;
 double pedal=clip(input[1],0,1),speed=std::abs(dot(body.v,body.R.z));
 const double keys[]={0,.25,.5,.75,1};
 gas=relax(gas,sample(keys,s.throttle_map,5,pedal),h,std::max(.001,s.throttle_time[0]));
 brake=relax(brake,clip(input[2],0,1),h,std::max(.001,s.brake_time[0]));
 int gears=int(clip(s.gears[0],1,7)),request=int(clip(input[3],0,gears));shift=std::max(0.,shift-h);
 if(shift==0 && shift_duration>0){gear=next_gear;shift_duration=0;}
 hold=std::max(0.,hold-h);
 if(!request){request=gear;
  double coupled_rpm=std::abs(output.speed*s.final[0]*s.ratio[gear])/rpm_unit;
  if(coupled_rpm>s.shift_up_rpm[gear] && gear<gears && speed>6 && hold==0 && traction>.96 && std::max(c[2].ratio,c[3].ratio)<.23)request++;
  else if(coupled_rpm<s.shift_down_rpm[gear] && gear>1 && hold==0)request--;}
 if(request!=gear && shift==0){
  downshift=request<gear;next_gear=request;
  shift_duration=std::max(h,downshift?s.shift_down_time[0]:s.shift_up_time[0]);
  shift=shift_duration;hold=.32+shift;shift_from_speed=crank.speed;shift_start_clutch=clutch;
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
    throttle=clip(needed/std::max(1.,sample(s.torque_rpm,s.torque_nm,16,rpm))*(101325+s.boost_ref[0])/(101325+boost),0.,1.);
  }
 }
 const double opening=std::max(idle*.26,throttle);
 // The turbo gas path is quasi-steady on a 2 ms interval. Integrate rotor
 // kinetic energy from exhaust work, compressor enthalpy rise and bearing losses.
 auto& stage=induction;
 stage.elapsed+=h;
 if(stage.elapsed>=.002){
  constexpr double ambient=101325.,temperature=293.15,radius=.026,omega_limit=21000.;
  constexpr double eta=.74;
  // Flow capacity of both inlets at sonic conditions, approximately 0.78 kg/s.
  const double exhaust_flow=stage.exhaust_flow;
  const double exhaust_temp=exhaust_state(stage.exhaust_power,exhaust_flow,temperature,ambient,{287.,1.34}).temperature;
  const double exhaust_pr=1+std::min(2.5,exhaust_flow*5.*2100./std::max(500.,s.boost_rpm[0]));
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
  TurboMap map{radius,std::max(.000002,.00024*s.boost_time[0]),omega_limit,.64,eta,
               std::max(.05,.78*turbo),.16*turbo,.000002,.018};
  const auto point=regulated_stage(map,stage.omega,stage.air_flow,available,ambient+target,ambient,temperature,{287.,1.4},stage.elapsed);
  stage.omega=point.speed;
  boost=turbo>0?point.discharge.pressure-ambient:0;
  const double effectiveness=s.intercooler_effectiveness[0];
  stage.charge_temperature=cooled_charge(turbo>0?point.discharge.temperature:temperature,temperature,effectiveness>0?effectiveness:.70);
  // One-zone Livengood-Wu end-gas residence near TDC (30 crank degrees).
  const double end_pressure=setup->compression_p*std::min(ambient+boost,(ambient+s.boost_max[0])*opening);
  const double delay=autoignition_delay({.0035,760.,4e6,10000.,1.15},stage.charge_temperature*setup->compression_t,end_pressure);
  const double integral=knock_integral_step(0,delay,std::max(1.,30+s.spark_trim_deg[0])/(6*std::max(400.,rpm)));
  stage.timing=1/std::max(1.,integral);
  stage.elapsed=0;
 }
 // Pedal map requests a fraction of this hardware's full-load charge.
 const double metered=std::min(101325+boost,(101325+std::max(0.,s.boost_max[0]))*opening);
 const double manifold=std::max(25000.,metered);
 const double inlet=stage.charge_temperature;
 const double density=manifold/(287*inlet);
 auto gasoline=gasoline_fuel();
 double air=cycle_air_mass(.004,density,sample(s.torque_rpm,setup->ve,16,rpm));
 double charge=air/gasoline.stoich_air_fuel*s.mixture[0]*(metered/manifold);
 if(rpm>s.limiter[0] || fuel<=0 || !alive(*this,J_intake) || !alive(*this,J_tank))charge=0;
 double hz=std::max(0.,cycle_rate(crank.speed,2));charge=charge_limit(charge,fuel,hz*h);
 // Early heat release in the compressed clearance gives a peak separating
 // force on the projected bore. A broken bank admits air but receives no fuel.
 const double early_heat=.45*std::min(charge,air/gasoline.stoich_air_fuel)*gasoline.heating_value;
 const double peak=manifold*setup->compression_p+.34*early_heat/(.004/9.2);
 const double seal=head_seal(peak,air,hz,h);
 const double banks=.5*(alive(*this,J_head)+alive(*this,J_head+1));
 charge*=banks;
 auto cycle=combustion_energy(air*banks,charge,gasoline,setup->eta*health,stage.timing,.29);
 const double retained=banks>0?seal/banks:0;
 cycle.work*=retained;cycle.coolant*=retained;
 stage.air_flow=air*hz;stage.exhaust_flow=(air*banks+charge)*retained*hz;
 stage.exhaust_power=cycle.exhaust*retained*hz;
 double friction=s.engine_friction[0]+rpm*(s.engine_friction[1]+rpm*s.engine_friction[2]);
 // The full-open torque map includes gas exchange. A throttled intake adds a negative p–V loop.
 // Motored manifold vacuum is limited by leakage and residual gas to about 25 kPa absolute.
 double pump=pumping_work(clip(manifold,25000.,101325.),101325.,.004);
 engine_torque=cycle_torque(cycle.work+pump,2)-friction;
 burn=charge*hz;fuel=std::max(0.,fuel-burn*h);
 double inlet_speed=std::max(0.,speed-wake_front);
 double cooling=convection_power(2850*(.22+inlet_speed*.020)*alive(*this,J_cooler),s.cool_area[0],
                                coolant.temperature,293.15)*clip((coolant.temperature-354)/10.,0.,1.);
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
  internals(rpm,rpm*opening/6000,32*h);if(s.seal_n[0]>0 || leaking)fluids(rpm,opening,32*h);bearings(rpm,opening,32*h);
  double length=.060,re=reynolds_number(1.16,.24*inlet_speed,length,1.85e-5);
  double air_h=std::max(5.,convection_coefficient(nusselt_plate(re,.71),.0265,length));
  oil_ua=air_h*s.oil_area[0]*8*.75;
 }
 double oil_opening=clip((oil.temperature-372.15)/20.,.07,1.);
 double oil_cooling=convection_power(oil_ua*oil_opening*alive(*this,J_cooler+1),1.,oil.temperature,293.15);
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
 coolant=heat_added(coolant,h*(hz*cycle.coolant+jacket-cooling));
 if(coolant.temperature>399 || oil.temperature>440)health=std::max(0.,health-h*.015);
 // An engine that stands is started again by the driver who wants to drive on.
 if(pedal>.05 && rpm<starter_rpm && clutch<.05 && fuel>0 && health>.05)engine_torque+=starter_torque*(1-rpm/starter_rpm);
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
 if(launch.staged || (speed<.5 && pedal<.01) || gears_scuffed>=1)demand=0.;
 clutch=shift>0?shift_start_clutch*release:relax(clutch,demand,h,demand<clutch?.009:.033);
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
  for(int i=0;i<4;i++)available=available && joints[J_shaft+i].accepts(axle/(2*.035));
  if(!available){impulses=solve(false);axle=0;}
 }
 shaft_engaged=available;
 if(!available)shaft_angle[0]=0;
 crank.kick(-impulses.clutch);output.kick(impulses.mesh-impulses.elastic);heat+=impulses.heat;
 motor.impulse({},axis*impulses.clutch-body.R.x*impulses.mesh);
 double limit=s.diff_preload[0]+std::abs(axle)*(axle>=0?s.diff_power[0]:s.diff_coast[0]);
 double bias=differential_bias(available,c[2].spin.speed-c[3].spin.speed,s.diff_viscous[0],limit);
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
Panel Car::stand(const Piece& p,const Stance& at)const{
 const V centre=vec(setup->s.aero_pos+3*p.holder);Panel q=p.panel;
 q.at=centre+at.turn*(q.at-centre)+at.shift;q.out=at.turn*q.out;q.ahead=at.turn*q.ahead;return q;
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
// Air on one piece of the car. Everything that is fitted, loose, open or bent goes through here. `inner`: pressure behind the skin.
AirLoad Car::panel_load(const Piece& p,const Stance& at,double inner,double* open,double beside)const{
 V gap{};const bool moved=norm(at.shift)>0 || at.turn.x.x<1 || at.turn.y.y<1;const double share=moved && p.kind==Piece::skin?open_share(p,at,gap):0;
 if(open)*open=share;
 const Panel q=moved?stand(p,at):p.panel;const V centre=vec(setup->s.aero_pos+3*p.holder);
 V u=air_at(q.at-cg,at.velocity+cross(at.spin,q.at-centre));
 if(p.kind==Piece::free || p.kind==Piece::skirt)return free_panel(q,p.kind==Piece::free?p.stream*u*p.share:u,AIR);
 const double speed=norm(u);if(speed<.1)return {};
 return panel_air(q,u,AIR,inner,.5*AIR*speed*speed*(skin_pressure(setup->shape,q.out,u/speed,p.stream*u/speed)+beside),share);
}
// The gap under the car: pressure under every piece that faces the ground, by its clearance to the surface that lies under its two ends.
void Car::under(double* pressure){
 const auto& all=setup->pieces;Gap gap[Channel::most];double outer[Channel::most];int at[Channel::most],n=0;double q=0;
 auto clear=[&](V arm){const V place=body.point(arm);return std::max(.004,(place.y-bed(road,place))*road.normal.y);};
 bool before=false;                      // where a cover ends next to bare metal, its edge stands in the stream
 for(int i=0;i<int(all.size()) && n<Channel::most;i++)if(all[i].kind==Piece::ground){
  const auto& p=all[i].panel;const V half=p.ahead*(.5*p.chord);const double front=clear(p.at+half-cg),back=clear(p.at-half-cg);
  // Without its smooth cover the car shows tubes and pans to the ground: they lie higher and rub ten times as much.
  const bool bare=all[i].open>.5 || (all[i].holder && !alive(*this,J_aero+setup->panel_joint[all[i].holder]));
  const double up=bare?.05:0,own=.5*(front+back)+up;double side=0,lip=0;
  for(int s=-1;s<2;s+=2){double shut=0,left=own;
   if(!bare)for(const auto& k:all)if(k.kind==Piece::skirt && k.panel.at.x*s>0 && alive(*this,J_aero+setup->panel_joint[k.holder])){
    const double z=std::min(p.at.z+.5*p.chord,k.panel.at.z+.5*k.panel.chord)-std::max(p.at.z-.5*p.chord,k.panel.at.z-.5*k.panel.chord);
    shut=clip(z/p.chord,0.,1.);left=std::min(own,clear(k.panel.at-V{0,.5*k.panel.span,0}-cg));lip+=.5*shut*k.extra;}
   side+=.5*(own+shut*(left-own)+all[i].share);}
  const V past=all[i].stream*V{0,0,-1};outer[n]=1-dot(past,past);
  gap[n]={front+up,back+up,p.chord,p.span,side,lip,.008*(1+9*bare)*(1+3*p.rough),all[i].share>0?BASE_PRESSURE-outer[n]:0,std::max(1,int(all[i].extra)),!bare && n==0,bare!=before};before=bare;at[n++]=i;}
 if(!n)return;
 const V u=air_at(-cg+all[at[n/2]].panel.at,{});q=.5*AIR*u.z*u.z;
 if(-u.z<2){for(int k=0;k<n;k++)pressure[at[k]]=q*BASE_PRESSURE;return;}
 double p[Channel::most];channel.solve(gap,n,p);for(int k=0;k<n;k++)pressure[at[k]]=q*std::max(-4.,p[k]+outer[k]);
}
void Car::aero(double h){
 const auto& s=setup->s;const auto& all=setup->pieces;const int count=int(clip(s.aero_n[0],0,16)),n=int(all.size());
 bool held[16]{};for(int i=0;i<count;i++){held[i]=alive(*this,J_aero+setup->panel_joint[i]);if(!held[i])detach_panel(i);}
 surface_basis=body.R;meet_air();Stance stance[16];
 for(int i=0;i<count;i++){surface_force[i]=surface_pull[i]={};surface_lever[i]=0;
  if(held[i] && joints[J_aero+setup->panel_joint[i]].play>0){stance[i].shift=panel_seat[i].position;stance[i].velocity=panel_seat[i].velocity;}}
 double outside[80]{},open[80]{},hole[80]{};under(outside);
 V moment[16]{};
 // Openings let the outer pressure into the body. Closed, it only has its seams: a little at the nose, more at the back (estimates).
 const V front=air_at({0,0,setup->hull.half.z},{});const double q=.5*AIR*dot(front,front);
 Opening ways[84]{{.02,.5*q},{.06,BASE_PRESSURE*q}};int way=2;double inner=-.13*q;
 for(int i=0;i<n;i++)if(all[i].kind==Piece::skin && all[i].share>0){
  V gap{};const auto& p=all[i];const bool off=p.holder && !held[p.holder];
  hole[i]=0;const double share=off?1:norm(stance[p.holder].shift)>0?open_share(p,stance[p.holder],gap):0;open[i]=share+(1-share)*p.open;
  if(open[i]>0){const V u=air_at(p.panel.at-cg,{});const double speed=std::max(.1,norm(u)),wide=norm(gap);
   // A gap looks to the side that has lifted; a missing panel leaves a hole that looks out.
   hole[i]=.5*AIR*speed*speed*skin_pressure(setup->shape,wide>1e-9 && share<1?unit(gap+p.panel.out*(wide*share)):p.panel.out,u/speed,p.stream*u/speed,false);
   ways[way++]={open[i]*p.panel.area(),hole[i]};}}
 if(way>2)inner=inner_pressure(ways,way);
 inner_air=inner;V body_force{},body_moment{};double lever=0;
 auto onto=[&](V arm,const AirLoad& f){body_force+=f.force;body_moment+=cross(arm,f.force)+f.moment;lever-=f.force.y*(arm+cg).z;};
 // First what stands free in the stream: its circulation changes the pressure on the skin near it.
 AirLoad single[80];
 for(int i=0;i<n;i++)if(all[i].kind==Piece::free || all[i].kind==Piece::skirt){
  const auto& p=all[i];const int k=p.holder;bound[i]=0;if(k && !held[k])continue;
  if(p.flap_holder>=0 && !held[p.flap_holder]){Piece bare=p;bare.panel.flap=0;single[i]=panel_load(bare,stance[k],0);}
  else single[i]=panel_load(p,stance[k],0);
  if(p.kind==Piece::free)bound[i]=circulation(p.panel,single[i].force,air_at(p.panel.at-cg,{}),AIR);
 }
 double beside[80]{};for(const auto& r:setup->reach)beside[r.to]+=r.gain*bound[r.from];
 for(int i=0;i<n;i++){
  const auto& p=all[i];const int k=p.holder;const V arm=p.panel.at-cg;const bool off=k && !held[k];
  if(p.kind==Piece::skin && open[i]>0){
   // Where air flows out, the inner pressure is missing on the hole; where it flows in, it strikes what lies behind with the pressure from outside.
   // The stream over the hole rolls into it.
   const V u=air_at(arm,{}),flat=u-p.panel.out*dot(u,p.panel.out),f=(p.panel.out*(-std::max(inner,hole[i]))+flat*(.5*AIR*norm(u)*HOLLOW))*(open[i]*p.panel.area());
   onto(arm,{f,{}});}
  AirLoad load;V pull{};
  if(p.kind==Piece::ground){
   // Where the cover is missing the pressure reaches the pans and the tub behind it.
   const auto f=skin_panel(p.panel,air_at(arm,{}),AIR,0,outside[i]);
   if(off || p.open>.5){onto(arm,f);continue;}
   load=f;pull=p.panel.out*(inner*p.panel.area());
  }else if(p.kind==Piece::duct){
   if(off)continue;
   const V u=air_at(arm,{});const double here=.5*AIR*dot(u,u),speed=std::max(.1,norm(u));
   load.force=passage(p.panel.area()*p.share,p.extra,p.panel.out,u,AIR,.8*here,here*skin_pressure(setup->shape,p.panel.out,u/speed,p.stream*u/speed));
  }else{
   if(off)continue;
   load=p.kind==Piece::skin?panel_load(p,stance[k],inner,nullptr,beside[i]):single[i];
   if(p.kind==Piece::skin){const double left=1-p.open;pull=p.panel.out*(inner*p.panel.area()*left*(1-(open[i]-p.open)/std::max(1e-9,1-p.open)));load.force=load.force*left-pull;load.moment=load.moment*left;}
  }
  const V at=arm+(k?stance[k].shift:V{});
  if(!k){onto(at,load);continue;}
  surface_force[k]+=load.force;surface_pull[k]+=pull;surface_lever[k]-=load.force.y*p.panel.at.z;moment[k]+=cross(at,load.force)+load.moment;
 }
 surface_force[0]=body_force;moment[0]=body_moment;
 V total=body_force,turning=body_moment;surface_lever[0]=lever;
 for(int k=1;k<count;k++)if(held[k]){
  const V f=surface_force[k],passed=aero_reaction(k,f,surface_pull[k],h);
  if(!alive(*this,J_aero+setup->panel_joint[k])){surface_lever[k]=0;continue;}
  total+=passed;turning+=moment[k]+cross(vec(s.aero_pos+3*k)-cg,passed-f);
 }
 total.x+=side_force;aero_force=total;aero_moment=turning;body.impulse(body.R*(total*h),body.R*(turning*h));
}

// Drag over dynamic pressure, m2: what the air behind the car has lost.
double Car::drag_area()const{
 const double along=dot(body.v-wind,body.R.z),q=.5*AIR*along*along;return along>5 && aero_force.z!=0?std::max(0.,-aero_force.z/q):.6;
}
// Representative fastening direction of each assembly surface (outward from the support).
static constexpr V panel_axes[]={{0,1,0},{0,-1,0},{1,0,0},{-1,0,0},{0,1,0},{0,-1,0},{0,-1,0},{1,0,0},
 {0,0,-1},{1,0,0},{-1,0,0},{0,1,0},{0,1,0},{0,0,1},{0,0,1},{1,0,0}};
bool Car::panel_reaction(int i,V force){
 int j=setup->panel_joint[i];double axial=dot(force,panel_axes[j]);
 bool held=joints[J_aero+j].resultant(axial,dot(force,force));if(!held)aero_age=0;return held;
}
// The stream shakes a loose cover. Eddies as long as the cover pass at a Strouhal number of .2; they carry three tenths of the pressure, half of that
// sideways (estimates). The air inside the shell pushes back on the shell, so only the fastening feels this.
V Car::flutter(int i,V pull,double h){
 const double speed=std::max(0.,dot(body.v,body.R.z));
 double& phase=panel_phase[i];phase=std::remainder(phase+2*pi*.2*speed/1.*h,2*pi);
 const V axis=panel_axes[setup->panel_joint[i]],side=std::abs(axis.x)>.5?V{0,0,1}:V{1,0,0};const double eddy=.3*std::sin(phase),load=norm(pull);
 return pull+axis*(load*eddy)+side*(load*.5*eddy);
}
V Car::aero_reaction(int i,V force,V pull,double h){
 const auto& s=setup->s;auto& joint=joints[J_aero+setup->panel_joint[i]];
 if(joint.play>0 && s.aero_mass[i]>0){
  auto& seat=panel_seat[i];V before=seat.velocity;
  V axis=panel_axes[setup->panel_joint[i]];
  const V all=flutter(i,force+pull,h),extra=all-force;
  seat.advance(joint,all-axis*dot(all,axis),s.aero_mass[i],h);
  force=force-(seat.velocity-before)*(s.aero_mass[i]/h);
  return panel_reaction(i,force+extra)?force:V{};}
 return panel_reaction(i,force+pull)?force:V{};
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
// missing at the end of the pedal, and with an empty reservoir air comes back. Gears without oil scuff.
void Car::fluids(double rpm,double load,double h){
 if(aligning)return;
 const auto& s=setup->s;const double full=std::max(1e-6,s.oil_mass[0]/870),left=std::max(0.,full-oil_lost),drawn=6.4e-6*std::max(0.,rpm)/60*clip(left/.002,0.,1.);
 if(!leaking)for(int i=0;i<4;i++)line_air[i]=s.brake_air[i];
 leaking=true;const int n=int(clip(s.seal_n[0],0,24));
 auto hole=[&](int kind,double pressure){double sum=0;
  for(int i=0;i<n;i++){const double* q=s.seals+7*i;if(int(q[0])==kind)sum+=seal_opening({q[1],q[2],q[3],q[4],q[5],q[6]},pressure);}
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
  const double stroke=s.master_area[axle]*.018,reserve=5e-5;double lost=0,sucked=0;
  for(int i=2*axle;i<2*axle+2;i++){
   const double line=c[i].line,leak=line>1e4?flow(hole(4+i,line),1050,line)*h:0;line_lost[i]+=leak;lost+=leak;
   const double excess=std::max(0.,line_lost[i]-reserve);sucked+=excess;line_air[i]=std::max(s.brake_air[i],clip(excess/std::max(1e-5,s.line_volume[axle]),0.,.9));
  }
  stroke_lost[axle]=std::max(c[2*axle].line,c[2*axle+1].line)>1e4?stroke_lost[axle]+lost:0;
  line_share[axle]=clip(1-(stroke_lost[axle]+sucked)/std::max(1e-7,stroke),0.,1.);
 }
 // Two litres, of which the teeth need a quarter. Dry teeth scuff through in about 8 minutes at full load (estimate).
 constexpr double box=.002;gear_oil_lost=std::min(box,gear_oil_lost+h*flow(hole(8,3e3),880,3e3));
 gears_scuffed=std::min(1.,gears_scuffed+clip((gear_oil_lost-.75*box)/(.25*box),0.,1.)*std::max(.1,load)*h/480);
}

// Peak envelope of one firing cylinder per bank. The four chambers share the
// bank preload. Blow-by crosses the open part of the fire ring near firing TDC.
double Car::head_seal(double pressure,double air,double hz,double h){
 constexpr double bore=.086,area=.25*pi*bore*bore; // m, matching the assembly fire ring
 double load=std::max(0.,pressure-101325.)*area,retained=0;
 for(int i=0;i<2;i++){auto& j=joints[J_head+i];
  bool held=!j.broken && j.reaction(load,0);
  double lift=held?std::max(0.,load-.25*j.clamp_load())/(2e8*std::max(.04,j.factor)):0.;
  if(!aligning && lift>.00025)gasket_gap[i]=std::max(gasket_gap[i],std::min(.0005,lift-.00025));
  double gap=std::max(gasket_gap[i],lift);
  if(held && gap==0){retained+=.5;continue;}
  double opening=.25*pi*bore*std::min(.001,held?gap:.001);
  if(held && air>0 && hz>0 && pressure>101325){
   GasState gas={pressure,1600,pressure/(287*1600)};
   double leak=gas_orifice(gas,{101325,373.15,.95},{287,1.35},opening,.7);
   retained+=.5*std::max(0.,1-leak/(12*hz*(air/8)));
  }else if(held)retained+=.5;
  if(!aligning && opening>0){
   double resistance=orifice_pressure_drop(1.,1000.,opening*.03,.62);
   water_lost=std::min(setup->s.coolant_mass[0],water_lost+h*1000*std::sqrt(1e5/resistance));
   coolant.capacity=4180*std::max(.1,setup->s.coolant_mass[0]-water_lost);}
 }
 return retained;
}
