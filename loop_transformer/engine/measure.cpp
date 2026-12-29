#include "internal.hpp"
void Car::state(State& o,double time)const{
 auto& s=setup->s;M inv=transpose(body.R);
 o.time[0]=time;o.s[0]=road.s;o.y[0]=road.y;
 o.yaw[0]=std::atan2(-dot(body.R.z,road.left),dot(body.R.z,road.ahead));
 put(o.position,origin());put(o.quaternion,body.q);put(o.velocity,inv*body.v);
 o.change[0]=change.from;o.change[1]=change.to;o.change[2]=change.age;o.change[3]=change.length;o.change_due[0]=change.due;o.change_due[1]=change.next;put(o.seat_push,pushed);
 put(o.angular_velocity,inv*body.w);put(o.acceleration,inv*acceleration);
 o.engine_torque[0]=engine_torque;o.rpm[0]=crank.speed/rpm_unit;o.gear[0]=gear?gear:-1;o.boost[0]=boost;o.throttle[0]=gas;
 o.brake[0]=brake;o.clutch[0]=clutch;o.starter_current[0]=starting.current;o.starter_volts[0]=starting.volts;o.steering[0]=std::abs(s.rack_per_rad[0])>1e-12?rack/s.rack_per_rad[0]:0;
 double span=s.wheel_pos[2]-s.wheel_pos[8];
 if(span>0)for(int j=0;j<int(clip(s.aero_n[0],0,16));j++)if(alive(*this,J_aero+setup->panel_joint[j])){
  double down=-surface_force[j].y,front=(surface_lever[j]-s.wheel_pos[8]*down)/span;
  o.axle_downforce[0]+=front;o.axle_downforce[1]+=down-front;
 }
 o.oil_cooler_ua[0]=oil_ua;std::copy(core_air,core_air+3,o.cooling_air);o.coolant_heat_in[0]=heat_in;o.air_temp[0]=sky.temperature-273.15;o.turbo_speed[0]=induction.omega;o.turbine_temp[0]=(induction.exhaust_flow>1e-6?exhaust_state(induction.exhaust_power,induction.exhaust_flow,sky.temperature,sky.pressure,{287.,1.34}).temperature:coolant.temperature)-273.15;o.coolant_heat_out[0]=heat_out;o.charge_temp[0]=induction.charge_temperature-273.15;o.wake_speed[0]=wake;o.inlet_deficit[0]=wake_front;o.wake_buffet[0]=buffet;o.side_draft_force[0]=side_force;
 o.exhaust_leak_flow[0]=induction.leak_flow;o.exhaust_leak_heat[0]=induction.leak_heat;
 put(o.aero_force,aero_force);put(o.aero_moment,aero_moment);o.tc_fraction[0]=traction;
 for(int i=0;i<4;i++){auto& t=c[i];
  o.kerb_load[i]=t.kerb_load;o.scrub_power[i]=t.scrub;o.flat_depth[i]=t.flat;o.flat_phase[i]=t.flat_phase;o.flat_runout[i]=t.flat_runout;
  o.stop_load[i]=t.stop_load;o.soil_cover[i]=t.dirt;o.abs_fraction[i]=t.abs;o.brake_pressure[i]=t.line*t.abs;
  std::copy_n(t.shortening,5,o.link_shortening+5*i);
  for(int j=0;j<5;j++)o.link_fractured[5*i+j]=t.fractured[j];
  Q q=conj(body.q)*orient(i);V pos=inv*(hub(i)-origin());
  put(o.wheel_position+3*i,pos);put(o.wheel_quaternion+4*i,q);
  o.spin_angle[i]=t.spin.angle;o.spin_speed[i]=t.spin.speed-(t.detached?0:dot((t.flex?t.loose:t.b).w,basis(orient(i)).x));
  o.load[i]=t.load;o.slip_ratio[i]=t.ratio;o.slip_angle[i]=std::atan2(t.slip_side,t.slip_forward);
  o.tread_temp[i]=t.tread.temperature-273.15;o.carcass_temp[i]=t.core.temperature-273.15;
  o.pad_wear[i]=t.pad_wear;o.disc_wear[i]=t.disc_wear;
  o.tread_depth[i]=s.tyre_tread[i]*(1-t.wear);o.gas_temp[i]=t.gas.temperature-273.15;
  o.disc_temp[i]=t.disc.temperature-273.15;o.rim_crush_m[i]=t.rim_set;o.pressure[i]=t.pressure;o.wear[i]=t.wear;
  o.burst[i]=t.burst;o.travel[i]=pos.y-s.wheel_pos[3*i+1];
  V axis=basis(q).x;double side=i%2?-1.:1.;
  o.camber_deg[i]=-side*std::asin(clip(axis.y,-1.,1.))/rad;
  o.toe_deg[i]=side*std::atan2(axis.z,axis.x)/rad;o.surface[i]=t.surface;
 }
 o.block_temp[0]=block.temperature-273.15;o.oil_friction_w[0]=oil_input;
 o.rack_force[0]=rack_force;o.steering_torque[0]=rack_force*s.rack_per_rad[0];
 o.coolant_temp[0]=coolant.temperature-273.15;o.oil_temp[0]=oil.temperature-273.15;
 o.coolant_leak_area[0]=core_opening;o.coolant_remaining[0]=std::max(0.,s.coolant_mass[0]-water_lost);
 std::copy(gasket_gap,gasket_gap+2,o.gasket_gap);for(int i=0;i<8;i++){o.plug_temp[i]=(plug_temp[i]>0?plug_temp[i]:coolant.temperature)-273.15;o.plug_fouled[i]=plug_fouled[i];}std::copy(valve_bent,valve_bent+8,o.valve_bent);std::copy(valve_burnt,valve_burnt+8,o.valve_burnt);
 std::copy(ring_scored,ring_scored+8,o.ring_scored);std::copy(rod_failed,rod_failed+8,o.rod_failed);std::copy(bearing_worn,bearing_worn+13,o.bearing_worn);
 o.oil_lost[0]=1e3*oil_lost;o.gear_oil_lost[0]=1e3*gear_oil_lost;for(int i=0;i<4;i++){o.brake_fluid_lost[i]=1e3*line_lost[i];o.line_air[i]=line_air[i];o.brake_fluid_temp[i]=c[i].fluid.temperature-273.15;o.brake_vapour[i]=1e6*c[i].vapour;o.pad_temp[i]=c[i].pads.temperature-273.15;o.caliper_temp[i]=c[i].caliper.temperature-273.15;}
 o.pedal_travel[0]=std::min(1.,pedal_way);
 o.gears_scuffed[0]=gears_scuffed;o.oil_pressure[0]=leaking?oil_pressure:std::min(5.5e5,std::pow(6.4e-6*std::max(0.,crank.speed/rpm_unit)/60/2.39e-7,2));
 o.fuel[0]=fuel;o.fuel_burn[0]=burn;o.engine_health[0]=health;
 std::copy(damage,damage+8,o.damage);for(auto& j:joints)o.separated[0]+=j.broken;
 std::copy(crush,crush+8,o.crush_energy_j);o.contact_heat_j[0]=heat;o.elastic_energy_j[0]=elastic_energy()+shell_elastic+rail_elastic;
 o.rail_work_j[0]=rail_work-rail_elastic;
 o.residual_vehicle_crush_m[0]=*std::max_element(residual,residual+8);
 V first{},P{},H{};double mass=0;V reference=body.p;
 auto add=[&](const Body& b){if(b.im){V r=b.p-reference,p=b.v*b.mass;
  first+=r*b.mass;mass+=b.mass;P+=p;H+=b.L+cross(r,p);}};
 add(body);add(motor);H+=motor.R.z*(crank.inertia*crank.speed)+body.R.x*(output.inertia*output.speed);
 for(int i=0;i<4;i++){auto& t=c[i];add(t.b);if(t.detached||t.flex)add(t.loose);
  if(!t.detached)H+=basis(orient(i)).x*(t.spin.inertia*t.spin.speed);}
 for(auto& p:debris)add(p.b);
 put(o.angular_momentum_com,H-cross(first/mass,P));
 for(int k:held.h.nodes){const auto& q=held.h.pieces[k];const Body& on=q.base==0?body:q.base<5?c[q.base-1].b:motor;P+=on.R*(q.v*q.m);}      // what has come loose goes on by itself
 put(o.momentum,P);
 o.on_roof[0]=body.R.y.y<-.5;
}
int Car::measure(Measure& m)const{
 static_assert(sizeof(m.joint_axial_min)/sizeof(double)==nj);
 for(int j=0;j<nj;j++){auto& a=joints[j];
  m.joint_axial_min[j]=a.axial_min<=a.axial_max?a.axial_min:0;
  m.joint_axial_max[j]=a.axial_min<=a.axial_max?a.axial_max:0;m.joint_shear_max[j]=a.shear_max();}
 auto& s=setup->s;State st{};state(st,0);MassProperties total;
 total.add(body.mass,body.p,diag({}));total.add(motor.mass,motor.p,diag({}));
 double roll[2]{};
 for(int i=0;i<4;i++){
  auto& t=c[i];auto& a=setup->c[i];if(t.detached || !(t.load>10) || norm(body.v)>.08 ||
     !alive(*this,J_coil_top+i)||!alive(*this,J_coil_bottom+i))return -2;
  if(t.flex)total.add(t.loose.mass,t.loose.p,diag({}));
  total.add(t.b.mass,t.b.p,diag({}));m.load[i]=t.load;m.camber_deg[i]=st.camber_deg[i];m.toe_deg[i]=st.toe_deg[i];
  V p=hub(i);Covector rows[6]{};
  for(int j=0;j<5;j++){
   if(!alive(*this,J_link_in+5*i+j)||!alive(*this,J_link_out+5*i+j))return -2;
   V in=a.in[j]+subframe_seat[i/2].position;if(i<2 && j==4){in.x+=rack;in+=rack_seat.position;}
   V outer=t.b.point(a.out[j]-t.centre),n=unit(outer-body.point(in-cg));
   rows[j]={n,cross(outer-p,n)};}
  rows[5]={{0,1,0},{}};double rates[]={0.,0.,0.,0.,0.,1.};V v,w;
  if(!twist(rows,rates,v,w))return -3;
  V arm=t.b.point(a.out[0]-t.centre)-p;
  double mr=-a.fraction*dot(t.spring_dir,v+cross(w,arm));
  m.motion_ratio[i]=mr;
  double seated=t.coil+joints[J_coil_top+i].play+joints[J_coil_bottom+i].play;
  double k=compression_rate(s.spring_rate[i],s.spring_rise[i],s.spring_free[i]+s.spring_seat[i]-seated);
  if(seated<s.coil_min[i] || seated>s.coil_max[i])k+=s.stop_rate[i];
  if(t.coil<a.design_coil-s.stop_gap[i])k+=s.stop_rate[i];
  m.wheel_rate[i]=effective_rate(k,mr,1.);
  V cp{0,-p.y,0};V patch_v=v+cross(w,cp);
  if(std::abs(patch_v.y)<1e-10)return -3;
  m.roll_centre[i/2]+=.5*p.x*patch_v.x/patch_v.y;
  double lever=std::abs(p.x-origin().x);
  double arb=alive(*this,J_arb_link+i)&&alive(*this,J_arb_link+(i^1))&&alive(*this,J_arb_mount+i/2)?s.arb_rate[i/2]:0;
  int left=i&~1;double travel=c[left+1].coil-c[left].coil+s.arb_preload[i/2];
  if(joints[J_arb_link+left].play+joints[J_arb_link+left+1].play+joints[J_arb_mount+i/2].play>std::abs(travel))arb=0;
  roll[i/2]+=pendular_rate(m.wheel_rate[i]+2*pendular_rate(arb,mr),lever);
  // Steering screw axis from tie displacement at constant hub height.
  rates[4]=1;rates[5]=0;if(!twist(rows,rates,v,w)||std::abs(w.y)<1e-8)return -3;
  V axis_point=p+cross(w,v)/dot(w,w);
  V intersection=axis_point-w*(axis_point.y/w.y);
  m.scrub_radius[i]=(p.x-intersection.x)*(i%2?-1.:1.);
  m.caster_deg[i]=std::atan(-w.z/w.y)/rad;
 }
 for(int k=0;k<2;k++)m.ride_height[k]=body.point(V{0,s.hull[1],s.wheel_pos[6*k+2]}-cg).y;
 if(m.ride_height[0]<0||m.ride_height[1]<0)return -2;
 m.mass[0]=total.mass;put(m.com,transpose(body.R)*(total.centre()-origin()));
 if(!(roll[0]+roll[1]>0))return -3;
 m.roll_stiffness_share[0]=roll[0]/(roll[0]+roll[1]);return 0;
}

double Car::elastic_energy()const{
 auto& s=setup->s;double E=0,length[4]{};
 for(int i=0;i<4;i++){auto& a=setup->c[i];auto& t=c[i];
  for(int j=0;j<5;j++)if(!t.rods[j].broken){
   V anchor=a.in[j]+subframe_seat[i/2].position;if(i<2 && j==4){anchor.x+=rack;anchor+=rack_seat.position;}
   double len=norm(t.b.point(a.out[j]-t.centre)-body.point(anchor-cg));
   double ext=deadband(len-a.length[j]+t.shortening[j]-t.rods[j].offset,t.rods[j].play);
   E+=spring_energy(t.rate[j]*t.rods[j].factor,ext);}
  length[i]=a.fraction*norm(t.b.point(a.out[0]-t.centre)-body.point(a.coil_top-cg));
  if(!t.rods[0].broken&&alive(*this,J_coil_top+i)&&alive(*this,J_coil_bottom+i)){
   const auto& top=joints[J_coil_top+i];const auto& bottom=joints[J_coil_bottom+i];
   double seated=length[i]+top.play+bottom.play;
   double coil=compression_work(s.spring_rate[i],s.spring_rise[i],s.spring_free[i]+s.spring_seat[i]-seated);
   double stops=compression_work(s.stop_rate[i],0,s.coil_min[i]-seated)
               +compression_work(s.stop_rate[i],0,seated-s.coil_max[i])
               +compression_work(s.stop_rate[i],0,a.design_coil-s.stop_gap[i]-length[i]);
   E+=(coil+stops+s.damper_gas[i]*(s.coil_max[i]-length[i]));}
  const auto& mount=joints[J_engine_mount+i];
  if(motor.im && !mount.broken && mount_k[i]>0){V arm=mount_arm(i);
   double dx=norm(motor.point(arm)-body.point(setup->engine_pos+arm-cg));
   E+=spring_energy(mount_k[i]*mount.factor,deadband(dx-mount.offset,mount.play));}
  if(!t.detached && t.load>0){E+=spring_energy(carcass_rate(i),t.compression);
   if(t.burst)E+=spring_energy(5.5e5,std::max(0.,t.compression-s.tyre_radius[i]*(1-.254/.356)+.014));}
 }
 for(int i:{0,2})if(!c[i].rods[1].broken && !c[i+1].rods[1].broken && alive(*this,J_arb_mount+i/2)
                   && alive(*this,J_arb_link+i) && alive(*this,J_arb_link+i+1))
  E+=spring_energy(s.arb_rate[i/2],bar_extension(i,length[i]-length[i+1]-s.arb_preload[i/2]));
 return E;
}

static int joint_envelopes(World* w,int i,double* out,bool complete){
 if(!out||!w||i<0||std::size_t(i)>=w->cars.size()||!w->cars[i].active)return -1;
 auto& c=w->cars[i];c.drain();
 for(int j=0;j<nj;j++){auto& a=c.seen[1][j];
  if(complete){*out++=a.peak;*out++=a.slip;*out++=c.joints[j].broken;a.peak=a.slip=0;}
  const bool any=a.low<=a.high;*out++=any?a.low:0;*out++=any?a.high:0;*out++=std::sqrt(a.shear);a.low=1e300;a.high=-1e300;a.shear=0;}
 return nj;
}
extern "C" int car_joint_loads(World* w,int i,double* out){return joint_envelopes(w,i,out,false);}
extern "C" int car_joint_feedback(World* w,int i,double* out){return joint_envelopes(w,i,out,true);}
extern "C" int car_joint_clamp(World* w,int i,int j,double preload,double transverse){
 if(!w||i<0||std::size_t(i)>=w->cars.size()||!w->cars[i].active||j<0||j>=nj||
    !std::isfinite(preload)||preload<0||!std::isfinite(transverse)||transverse<0)return -1;
 auto& car=w->cars[i];auto& a=car.joints[j];
 if(j>=J_aero && j<J_aero+16 && (a.preload!=preload || a.breakaway!=transverse))car.aero_age=0;
 a.preload=preload;a.breakaway=transverse;return 0;
}
