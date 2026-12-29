#include <utility>
#include "internal.hpp"
#include <stdexcept>
static M tensor(const double *p){return {{p[0],p[3],p[5]},{p[3],p[1],p[4]},{p[5],p[4],p[2]}};}
// The fuel lies on the floor of its tank, so it sinks as it burns.
void Build::add_fuel(MassProperties& to,double kg,double sign)const{
 V at=vec(s.tank_pos),size=vec(s.tank_size);M own=diag({});
 if(size.x>0 && kg>0){size.y=filled_height(kg/745,size.x*size.z);at.y+=.5*size.y;Spread fill;block(fill,1,at,{},size);own=scaled(fill.inertia(),kg/fill.amount);}
 to.add(sign*kg,at,scaled(own,sign));
}
// The table of a compound is the same for every car that runs it.
static std::shared_ptr<const FrictionGrid> rubber_table(const RubberCurve& c){
 static std::mutex door;static std::map<std::array<double,11>,std::shared_ptr<const FrictionGrid>> known;
 static_assert(sizeof(RubberCurve)==11*sizeof(double));std::array<double,11> key;std::memcpy(key.data(),&c,sizeof c);
 {std::lock_guard<std::mutex> l(door);const auto k=known.find(key);if(k!=known.end())return k->second;}
 auto grid=std::make_shared<FrictionGrid>();grid->build(c);std::lock_guard<std::mutex> l(door);if(known.size()>=64)known.clear();return known[key]=std::move(grid);
}
Build::Build(const Spec& spec):s(spec){
 const double tightest=*std::max_element(s.compression_ratio,s.compression_ratio+8);
 const double compression=tightest>1?tightest:9.8;
 // Relative to the calibrated end-gas state of the standard combustion chamber.
 const double volume_ratio=compression/9.8;
 compression_t=2.36*std::pow(volume_ratio,.35);compression_p=20.4*volume_ratio*compression_t/2.36;
 brake_laws();
 rev_limit=1e9;for(int i=0;i<8;i++)for(double x:{s.valve_hit_rpm[i],s.rod_open_rpm[i],s.rod_break_rpm[i]})if(x>0)rev_limit=std::min(rev_limit,x);
 compile_gears(s);if(s.lug_n[0]>0)start=start_test();else start.starts=true;esc_tangent=s.esc_threshold[0]>=pi/2?1e100:std::tan(std::max(0.,s.esc_threshold[0]));
 MassProperties shell;
 shell.add(s.mass[0],vec(s.com),tensor(s.inertia));
 shell.add(s.driver_mass[0],vec(s.driver_pos),tensor(s.driver_inertia));add_fuel(shell,s.fuel[0],1);
 motor_mass=clip(s.engine_mass[0],0.,s.mass[0]*.8);engine_pos=vec(s.engine_pos);
 bool located=std::any_of(s.mount_pos,s.mount_pos+12,[](double v){return v!=0;});
 for(int i=0;i<4;i++)mount_arm[i]=located?vec(s.mount_pos+3*i)-engine_pos:
     V{(i%2?-1.:1.)*(i/2?.28:.30),-.02,(i/2?-.31:.31)};
 // Without its own inertia: a block of .55 x .46 x .70 m.
 motor_inertia=s.engine_inertia[0]>0?tensor(s.engine_inertia):diag({motor_mass*.058,motor_mass*.063,motor_mass*.043});
 shell.add(-motor_mass,engine_pos,scaled(motor_inertia,-1));
 for(int i=0;i<4;i++){
  if(s.disc_specific_heat[i]<=0)s.disc_specific_heat[i]=470;
  if(s.disc_density[i]<=0)s.disc_density[i]=7200;
  if(s.pad_wear_factor[i]<=0)s.pad_wear_factor[i]=1;
  auto& a=c[i];auto hub=vec(s.wheel_pos+3*i);
  double side=i%2?-1.:1.;
  a.face=rotation({0,1,0},-side*s.wheel_toe[i])*rotation({0,0,1},-side*s.wheel_camber[i]);
  a.axis=basis(a.face).x;a.hub=hub+a.axis*(side*s.wheel_offset[i]);
  MassProperties unsprung;unsprung.add(s.upright_mass[i],vec(s.upright_com+3*i),diag(vec(s.upright_inertia+3*i)));
  unsprung.add(s.wheel_mass[i],a.hub,diag({.015*s.wheel_spin_inertia[i],s.wheel_diam_inertia[i],s.wheel_diam_inertia[i]}));
  for(int j=0;j<5;j++){int l=5*i+j;a.in[j]=vec(s.link_in+3*l);a.out[j]=vec(s.link_out+3*l);
   a.shared_xy[j]=j>0 && a.out[j].x==a.out[j-1].x && a.out[j].y==a.out[j-1].y;
   if(j)a.out_step[j]=a.out[j].z-a.out[j-1].z;
   shell.add(.5*s.link_mass[l],a.in[j],diag({}));unsprung.add(.5*s.link_mass[l],a.out[j],diag({}));
   a.length[j]=s.link_len[l];a.tear_set[j]=a.length[j]*(1-std::cos(.5));double L=std::max(.05,a.length[j]);
   constexpr double radii[]={.014,.014,.011,.011,.010};
   const double* tube=s.link_tube+4*l;bool given=std::any_of(tube,tube+4,[](double x){return x!=0;});
   // Legacy packed ends already include the complete assembly yield limit.
   if(given){
    V direction=unit(a.out[j]-a.in[j]);
    double diameter=j<2?.014:.012;
    // Class 12.9 shank in the catalogue double clevis. The eye bears on the central land.
    a.pin_yield[j][0]=pin_limit(diameter,.050,.022,1080e6)/std::max(.01,std::sqrt(std::max(0.,1-direction.z*direction.z)));
    a.pin_yield[j][1]=pin_limit(diameter,.048,.022,1080e6)/std::max(.01,std::sqrt(std::max(0.,1-direction.y*direction.y)));
   }else a.pin_yield[j][0]=a.pin_yield[j][1]=1e100;
   double radius=given?tube[0]:radii[j],wall=given?tube[1]:.002;
   if(!(radius>0 && wall>0 && wall<=radius) || (given && (tube[2]<=0 || tube[3]<=0)))
    throw std::invalid_argument("invalid link section");
   // Equivalent end compliance from the measured straight assembly rate.
   double area=pi*.002*(2*radii[j]-.002);
   double seats=L*(1/(70e9*.00024)-1/(205e9*area));
   a.tubes[j]=Column::tube(L,radius,wall,given?tube[2]:205e9,given?tube[3]:700e6,seats,L/1000);
   if(given){
    auto& col=a.tubes[j];double squash=pi*wall*(2*radius-wall)*tube[3];
    col.critical=std::min(Column::tube(L,radius,wall,tube[2],tube[3],seats).critical,col.collapse(squash,L/1000));
   }
   a.k[j]=given?a.tubes[j].straight:rod_rate(70e9,.00024,L);
   if(s.link_set[l]<0 || s.link_set[l]>a.tubes[j].stroke)throw std::invalid_argument("invalid link set");}
  a.mass=unsprung.mass;a.centre=unsprung.centre();a.inertia=unsprung.central();
  a.spinI=std::max(.03,s.wheel_spin_inertia[i]);
  a.fraction=clip(s.coil_bottom_link[i],.01,1.);
  a.design_coil=norm(vec(s.coil_top+3*i)-vec(s.coil_bottom+3*i));
  a.coil_top=a.out[0]+(vec(s.coil_top+3*i)-vec(s.coil_bottom+3*i))/a.fraction;

  // Both sides of an axle usually use the same compound and inflation data.
  for(int j=0;j<i;j++)if(s.tyre_mu[i]==s.tyre_mu[j] && s.tyre_temp_best[i]==s.tyre_temp_best[j]
    && s.tyre_temp_width[i]==s.tyre_temp_width[j] && s.tyre_pressure[i]==s.tyre_pressure[j]
    && s.tyre_load_sens[i]==s.tyre_load_sens[j]){a.rubber=c[j].rubber;break;}
  if(!a.rubber.grid)a.rubber.grid=rubber_table({{s.tyre_mu[i]*.22,.32,.93},{s.tyre_mu[i]*.78,1.4,5.6},s.tyre_temp_best[i]+273.15,
            1.6,2*std::max(10.,s.tyre_temp_width[i]),s.tyre_pressure[i],s.tyre_load_sens[i]});
 }
 for(int i=0;i<16;i++){int j=panel_joint[i]=int(clip(s.aero_joint[i],0,15));
  if(i<s.aero_n[0] && s.aero_mass[i]>0 && (j==13 || j==14))door_slot[j-13]=i;}
 cg=shell.centre();inertia=shell.central();shell_mass=shell.mass;
 // Reject a residual body with a singular or negative rotational inertia before inversion.
 if(!positive_inertia(tensor(s.inertia)) || !positive_inertia(inertia))
  throw std::invalid_argument("invalid sprung inertia");
 for(const auto& a:c)if(!positive_inertia(a.inertia))throw std::invalid_argument("invalid upright inertia");
 V lo=vec(s.hull),hi=vec(s.hull+3);hull={(lo+hi)*.5-cg,(hi-lo)*.5};
 for(int i=0;i<int(clip(s.air_n[0],0,80));i++){
  const double* a=s.air+24*i;Piece p{};p.kind=Piece::Kind(int(clip(a[0],0,5)));p.holder=int(clip(a[1],0,15));p.part=int(a[23])-1;p.near=-1;
  p.panel={vec(a+2),unit(vec(a+5)),unit(vec(a+8)),a[11],a[12],a[13],a[14],a[15],a[16],a[17],a[18]};
  p.flap_part=int(a[19])-1;p.extra=a[20];p.share=a[21];p.open=clip(a[22],0.,1.);p.region=-1;
  if(p.kind==Piece::skin && p.share>0){
   if(!skin)skin=skin_of(s.air_hull[0]);
   if(!skin)continue;                                  // a car without a shape has no skin
   p.region=int(p.extra);if(p.region<0 || p.region>=int(skin->regions.size()))throw std::invalid_argument("unknown region of the skin");
   const auto& r=skin->regions[p.region];const double size=norm(r.face);if(size<1e-6)continue;
   p.panel.at=r.at;p.panel.out=r.face/size;p.panel.ahead=Skin::lead(p.panel.out);p.panel.span=r.span;p.panel.chord=r.chord;}
  if(p.panel.area()<=0)continue;
  pieces.push_back(p);}
 if(!skin)skin=skin_of(s.air_hull[0]);
 meet_shape();
 FuelData fuel=gasoline_fuel();eta=indicated_efficiency(10.2,1.35,1,.66,.1);
 auto nominal=gas_volume(.004,101325+s.boost_ref[0],charge_ref=s.charge_ref[0]>0?s.charge_ref[0]:310,{287,1.4});
 double rho=gas_state(nominal,{287,1.4}).density;
 for(int j=0;j<16;j++){double rpm=s.torque_rpm[j];double friction=s.engine_friction[0]+rpm*(s.engine_friction[1]+rpm*s.engine_friction[2]);
  ve[j]=steady_ve(s.torque_nm[j]+friction,.004,rho,fuel,eta);share[j]=eta;
  if(s.fill[j]>0){ve[j]=s.fill[j];share[j]=(s.torque_nm[j]+friction)*4*pi/(rho*.004*ve[j]/fuel.stoich_air_fuel*std::min(1.,s.mixture[0])*fuel.heating_value);}
  ve_low[j]=ve[j];share_low[j]=share[j];
  if(s.fill_low[j]>0){ve_low[j]=s.fill_low[j];
   share_low[j]=(s.torque_low[j]+friction)*4*pi/(101325/(287*293.15)*.004*ve_low[j]/fuel.stoich_air_fuel*std::min(1.,s.mixture[0])*fuel.heating_value);}}
 // Select the lowest crank speed at which the engine holds what the rear tyres can take: with
 // the boost that its turbos hold there in full, or without any if nothing is known of them. Static axle moments and longitudinal load transfer set the target.
 double mass=shell_mass+motor_mass;
 V moment=cg*shell_mass+engine_pos*motor_mass;
 for(const auto& axle:c){mass+=axle.mass;moment+=axle.centre*axle.mass;}
 total_mass=mass;const V centre=moment/mass;
 double wheelbase=std::max(.1,c[0].hub.z-c[2].hub.z);
 double mu=.5*(s.tyre_mu[2]+s.tyre_mu[3]),rear=clip((c[0].hub.z-centre.z)/wheelbase,0.,1.);
 double traction=mu*rear*mass*G/std::max(.1,1-mu*centre.y/wheelbase);
 double torque=traction*.5*(c[2].hub.y+c[3].hub.y)/std::max(.1,s.ratio[1]*s.final[0]*s.drive_efficiency[0]);
 double best=0;launch_rpm=s.idle[0];
 for(int j=0;j<16;j++){
  double r=s.torque_rpm[j];if(r>s.limiter[0])break;
  double drag=s.engine_friction[0]+r*(s.engine_friction[1]+r*s.engine_friction[2]);
  double off_boost=s.fill_low[0]>0?full_torque(r):(s.torque_nm[j]+drag)*(101325./(101325+s.boost_ref[0]))*(charge_ref/293.15)-drag;
  if(off_boost>best){best=off_boost;launch_rpm=r;}
  if(best>=torque && !(s.boost_reach[j]>0 && s.boost_reach[j]<.99 && j<15))break;
 }
 launch_rpm=std::max(s.idle[0],launch_rpm);
}
Car::Car(std::shared_ptr<const Build> data):setup(std::move(data)){
 std::copy(setup->s.mount_rate,setup->s.mount_rate+4,mount_k);
 for(auto& j:joints){j.limit=4e5;j.strength=6e5;}
 for(int i=0;i<40;i++){joints[i].limit=160000;joints[i].strength=180000;}
 for(int i=0;i<16;i++){joints[J_aero+i].limit=7500;joints[J_aero+i].strength=12000;}
 auto& b=*setup;auto& s=b.s;body.set_mass(b.shell_mass,b.inertia);body.p=cg=b.cg;fuel_accounted=s.fuel[0];
 motor.set_mass(b.motor_mass,b.motor_inertia);motor.p=b.engine_pos;
 for(int i=0;i<4;i++){
  auto& t=c[i];auto& a=b.c[i];t.b.set_mass(a.mass,a.inertia);t.b.p=t.centre=a.centre;t.spin.inertia=a.spinI;
  for(int j=0;j<5;j++){auto& tube=a.tubes[j];double set=t.shortening[j]=s.link_set[5*i+j];
   t.fractured[j]=set>=a.tear_set[j];t.folded|=set>0;t.rate[j]=set?tube.rate(set):a.k[j];t.capacity[j]=tube.resistance(set);
   double f=t.rate[j]/a.k[j];t.damping[j]=1800*f*f;}
  double T=s.tyre_temp[i]+273.15;t.tread={2500,T};t.core={7500,T};t.rim_heat.temperature=T;t.gas={std::max(40.,s.tyre_gas_mass[i]*718),T};
  t.disc={std::max(.1,s.disc_mass[i])*s.disc_specific_heat[i],293.15};t.burst=s.tyre_burst[i]>0;t.radius=s.tyre_radius[i];
  const double* profile=s.tyre_flat_marks+48*i;
  for(auto& mark:t.flats){
   mark={std::remainder(profile[0],2*pi),clip(profile[1],0.,std::max(0.,s.tyre_tread[i]))};profile+=2;
   if(mark.depth>t.flat){t.flat=mark.depth;t.flat_phase=mark.phase;}
  }
  if(s.wheel_mass[i]<=0)joints[J_wheel+i].broken=true;}
 fuel=s.fuel[0];health=s.engine_health[0];coolant={std::max(.1,s.coolant_mass[0])*4180,359.15};std::copy(s.brake_air,s.brake_air+4,line_air);
 for(int i=0;i<4;i++){c[i].pads.capacity=std::max(.05,s.pad_mass[i])*900;c[i].caliper.capacity=std::max(.1,s.caliper_mass[i])*900;c[i].carrier.capacity=std::max(1.,s.upright_mass[i]-s.caliper_mass[i])*carrier_heat;}
 induction.core=induction.charge_temperature=sky.temperature;block={std::max(25.,b.motor_mass*.46)*750,363.15};oil={std::max(.1,s.oil_mass[0])*2050,363.15};
 crank={std::max(.01,s.crank_inertia[0]),setup->start.starts?s.idle[0]*rpm_unit:0,0};turned=4*pi;output={.8,0,0};prepare_links();
}
V Car::hub(int i)const{const auto& a=setup->c[i];return (c[i].detached||c[i].flex)?c[i].loose.p:c[i].b.point(a.hub-c[i].centre);}
Q Car::orient(int i)const{return (c[i].detached||c[i].flex)?c[i].loose.q:c[i].b.q*setup->c[i].face;}
void Car::joint(int j,const double* p,double room){
 if(j<0 || j>=nj || !std::all_of(p,p+4,[](double x){return std::isfinite(x);}))return;
 for(auto& t:c)t.block.remaining=0;
 auto& a=joints[j];a.factor=clip(p[0],0,1e4);a.play=std::max(0.,p[1]);a.room=room;
 if(j==J_rack && a.give()<=0)rack_seat={};
 if(j>=J_subframe && a.give()<=0)subframe_seat[j-J_subframe]={};
 if(j>=J_caliper && j<J_caliper+4 && a.give()<=0)c[j-J_caliper].caliper_seat=0;
 if(j>=J_disc && j<J_disc+4 && a.give()<=0)c[j-J_disc].disc_seat={};
 a.preload=a.breakaway=-1;
 a.limit=std::max(0.,p[2]);a.strength=std::max(0.,p[3]);a.broken=a.factor==0 || a.strength==0;
 prepare_links();
 if(!a.broken && j>=J_wheel && j<J_hub+4){int i=(j-J_wheel)%4;
  if((c[i].detached || c[i].flex) && alive(*this,J_wheel+i) && alive(*this,J_hub+i) && a.factor>=.999 && !a.play)refit(i);}
}
void Car::prepare_links(){
 aero_age=0;
 for(int i=0;i<4;i++){auto& t=c[i];t.block.remaining=0;t.tight=true;t.astray=joints[J_wheel+i].play+joints[J_hub+i].play>=.001;      // a wheel can only point elsewhere with a rod gone or a millimetre of play
  for(int j=0;j<5;j++){int k=5*i+j;auto& r=t.rods[j];auto& x=joints[J_link_in+k];auto& y=joints[J_link_out+k];
   r.factor=std::min(x.factor,y.factor);r.play=x.play+y.play;x.side=y.side=r.side;r.limit=std::min({x.bound(),y.bound(),setup->c[i].pin_yield[j][0]+t.pin_gain[j][0],setup->c[i].pin_yield[j][1]+t.pin_gain[j][1]});
   r.strength=std::min(x.strength,y.strength);if(t.fractured[j])y.broken=true;
   r.broken=x.broken||y.broken||!alive(*this,J_subframe+i/2);
   t.tight&=!r.broken && !r.play && r.factor>0;t.astray|=r.broken || r.factor<=0 || r.play>=.001;}}
}
// Plastic end travel is outside the ordinary elastic suspension path.
static void pin_slip(const CornerBuild& a,Corner& t,int j,Joint& x,Joint& y,double inner,double outer){
 auto& r=t.rods[j];
   double projection[]={std::sqrt(std::max(.0001,1-inner*inner)),std::sqrt(std::max(.0001,1-outer*outer))};
   double diameter=j<2?.014:.012,span[]={.050,.048};Joint* ends[]={&x,&y};
   auto gain=[&](int n,double advance){
    return pin_membrane(t.pin_set[j][n]+advance/projection[n],span[n],diameter,205e9,1080e6)/projection[n];};
   auto bound=[&](int n,double advance){
    return std::min(ends[n]->bound(),a.pin_yield[j][n]+gain(n,advance));};
   // In series both flowing pins carry the same load. Split a return crossing
   // their two envelopes instead of alternating whole increments between the ends.
   double split=r.slip;
   if(bound(0,r.slip)>bound(1,0)){
    split=0;
    if(bound(0,0)<bound(1,r.slip)){
     double lo=0,hi=r.slip;
     for(int k=0;k<32;k++){double mid=.5*(lo+hi);
      if(bound(0,mid)<bound(1,r.slip-mid))lo=mid;else hi=mid;}
     split=.5*(lo+hi);
    }
   }
   for(int n=0;n<2;n++){double dx=n?r.slip-split:split;if(dx<=0)continue;
    if(a.pin_yield[j][n]+t.pin_gain[j][n]<ends[n]->bound()){
     t.pin_gain[j][n]=gain(n,dx);t.pin_set[j][n]+=dx/projection[n];ends[n]->slip+=dx/projection[n];
    }else{auto& e=*ends[n];e.slip+=dx*projection[n];if(e.room>0)e.seat=std::clamp(e.seat+e.side*dx,-e.room,e.room);}
   }
   r.limit=std::min({x.bound(),y.bound(),a.pin_yield[j][0]+t.pin_gain[j][0],a.pin_yield[j][1]+t.pin_gain[j][1]});r.slip=0;
}
void Car::links(int i,double h){
 auto& a=setup->c[i];auto& t=c[i];Row row[5];V delta[5],centres=t.b.p-body.p;double length[5],inverse[5];
 for(int j=0;j<5;j++){V in=a.in[j];
  in+=subframe_seat[i/2].position;
  if(j==4 && i<2){in.x+=rack;in+=rack_seat.position;}
  V rb=j==0?t.lower:(a.shared_xy[j]?row[j-1].rb+t.b.R.z*a.out_step[j]:t.b.R*(a.out[j]-t.centre));
  row[j].ra=body.R*(in-cg);row[j].rb=rb;delta[j]=centres+rb-row[j].ra;
  length[j]=dot(delta[j],delta[j]);}
 // Independent lengths permit packed square roots and reciprocals.
 for(int j=0;j<5;j++){length[j]=std::max(.00001,std::sqrt(length[j]));inverse[j]=1/length[j];}
 for(int j=0;j<5;j++){auto& r=row[j];auto& rod=t.rods[j];rod.peak=0;
  r.n=delta[j]*inverse[j];r.error=length[j]-a.length[j]+t.shortening[j];
  r.k=t.rate[j];r.c=t.damping[j];r.joint=&rod;
  row[j].compression=t.capacity[j];row[j].room=std::max(0.,a.tubes[j].stroke-t.shortening[j]);}
 V carried{};
 bool impact=rail_face>=0 || t.casing_stroke.depth>0 || t.metal_stroke.depth>0 || t.folded;
 if(t.prior_lock!=t.locked && !t.tight)t.block.remaining=0;
 if(impact || !(t.tight?t.block.apply(body,t.b,row,h,t.prior_lock!=t.locked,&carried,true):t.block.apply_loose(body,t.b,row,h,&carried))){
  t.block.remaining=0;
  if(impact){Ledger loss;connect(body,t.b,row,h,&loss);heat+=loss.heat+loss.deformation;}
  else connect(body,t.b,row,h);
  for(auto& r:row)carried+=r.n*(r.applied*h);}
 subframe_force[i/2]+=carried*(-1/h);
 t.prior_lock=t.locked;
 if(i<2)rack_reaction+=row[4].n*(-row[4].applied);
 if(!t.tight)rattle(i,row);
 for(int j=0;j<5;j++){int k=5*i+j;auto& r=t.rods[j];auto& x=joints[J_link_in+k];auto& y=joints[J_link_out+k];
  if(row[j].shortened>0 && !r.broken){
   const auto& load=row[j];double before=t.rate[j];
   if(!impact)heat+=load.applied*load.shortened;
   t.folded=true;t.shortening[j]=std::min(a.tear_set[j],t.shortening[j]+load.shortened);
   t.rate[j]=a.tubes[j].rate(t.shortening[j]);
   t.capacity[j]=a.tubes[j].resistance(t.shortening[j]);t.block.remaining=0;
   double fraction=t.rate[j]/a.k[j];t.damping[j]=1800*fraction*fraction;
   if(t.shortening[j]>=a.tear_set[j])t.fractured[j]=r.broken=y.broken=true;
   double speed=dot(t.b.velocity(load.rb)-body.velocity(load.ra),load.n);
   double stretch=deadband(load.error-r.offset+h*speed+load.shortened,r.play);
   heat+=.5*r.factor*(before-(r.broken?0:t.rate[j]))*stretch*stretch;
  }
  // Inner clevis pin is fore/aft; outer pin stands through the upright.
  double inner=(j==1||j==3?1:-1)*dot(body.R.z,row[j].n);
  double outer=(j==2||j==3?1:-1)*dot(t.b.R.y,row[j].n);
  x.record_axis(-inner*row[j].demand,r.peak);y.record_axis(outer*row[j].demand,r.peak);
  x.peak=std::max(x.peak,r.peak);y.peak=std::max(y.peak,r.peak);
  if(r.broken){t.tight=false;t.astray=true;x.accepts(r.peak);y.accepts(r.peak);}
  if(const double side=row[j].demand>0?-1:1;x.room+y.room>0 && side!=r.side){
   x.side=y.side=r.side=side;const double limit=std::min({x.bound(),y.bound(),a.pin_yield[j][0]+t.pin_gain[j][0],a.pin_yield[j][1]+t.pin_gain[j][1]});if(limit!=r.limit){r.limit=limit;t.block.remaining=0;}}
  if(r.slip)pin_slip(a,t,j,x,y,inner,outer);}
}
// A rod with play knocks from one end of it to the other whenever its load changes sign. Each knock slides its pins through their holes.
void Car::rattle(int i,const Row* row){
 for(int j=0;j<5;j++){
  const auto& r=c[i].rods[j];auto& side=rod_side[i][j];if(r.play<=0 || r.broken){side=0;continue;}
  const double e=row[j].error-r.offset;const int now=e>r.play?1:e<-r.play?-1:0;
  if(!now || now==side)continue;
  if(side)for(auto* pin:{&joints[J_link_in+5*i+j],&joints[J_link_out+5*i+j]})pin->slip+=2*pin->play;
  side=now;
 }
}
void Car::joint_reactions(double h){
 V reaction=transpose(body.R)*rack_reaction;rack_force=reaction.x;
 auto& r=joints[J_rack];
 if(!r.broken){
  r.resultant(-reaction.z,dot(reaction,reaction));
  if(r.give()>0)rack_seat.advance(r,{reaction.x,reaction.y,0},3.0,h,setup->c[0].k[4]+setup->c[1].k[4]);}
 for(int axle=0;axle<2;axle++){
  auto& joint=joints[J_subframe+axle];if(joint.broken)continue;
  V force=transpose(body.R)*subframe_force[axle];
  if(!joint.resultant((axle?-1:1)*force.z,dot(force,force))){prepare_links();continue;}
  if(joint.give()>0)subframe_seat[axle].advance(joint,{force.x,force.y,0},axle?41.:22.,h,4*setup->c[2*axle].k[0]);
 }
}
void Car::springs(double h){
 auto& s=setup->s;V reaction{},moment{};
 for(int i=0;i<4;i++){auto& a=setup->c[i];auto& t=c[i];
  t.lower=t.b.R*(a.out[0]-t.centre);t.upper=body.R*(a.coil_top-cg);
  V d=t.b.p+t.lower-body.p-t.upper;double len=std::max(.00001,norm(d));
  t.spring_dir=d/len;t.coil=len*a.fraction;
  t.coil_speed=a.fraction*dot(t.spring_dir,t.b.velocity(t.lower)-body.velocity(t.upper));}
 double bar[4]{};
 for(int i:{0,2}){
  auto& left=joints[J_arb_link+i];auto& right=joints[J_arb_link+i+1];auto& mount=joints[J_arb_mount+i/2];
  if(c[i].rods[1].broken || c[i+1].rods[1].broken || left.broken || right.broken || mount.broken)continue;
  double f=elastic(s.arb_rate[i/2],bar_extension(i,c[i+1].coil-c[i].coil+s.arb_preload[i/2]));
  bool a=left.reaction(0,f),b=right.reaction(0,-f),held=mount.reaction(0,f);
  if(a && b && held){bar[i]=f;bar[i+1]=-f;}
 }
 for(int i=0;i<4;i++){
  auto& t=c[i];auto& a=setup->c[i];auto& top=joints[J_coil_top+i];auto& bottom=joints[J_coil_bottom+i];
  double rest=s.spring_free[i]+s.spring_seat[i];
  Spring spring{s.spring_rate[i],s.spring_rise[i],rest,s.coil_min[i],s.coil_max[i],s.stop_rate[i]};
  auto damping=[&](double v){return std::copysign(sample(s.damper_v,(v<0?s.damper_bump:s.damper_rebound)+8*i,8,std::abs(v)),-v);};
  const double gap=top.play+bottom.play;
  // The lower eye is on the lower-front link, the upper eye is on the subframe.
  bool supported=!t.rods[0].broken && !top.broken && !bottom.broken;
  double design=a.design_coil;
  auto stopped=[&](double length){return elastic(s.stop_rate[i],std::max(0.,design-s.stop_gap[i]-length));};
  double f=t.eyes.through(t.coil,t.coil_speed,gap,h,[&](double length,double v){return spring.force(length)+s.damper_gas[i]+damping(v)+stopped(length);});
  const double damper=f!=0?damping(t.coil_speed):0,stop=f!=0?stopped(t.coil+t.eyes.at):0;
  double stiffness=supported?1.:0.;
  f*=stiffness;
  double axial=dot(t.spring_dir,body.R.z)*f;
  top.record_axis(-axial,f);bottom.record_axis(i<2?axial:-axial,f);
  double limit=std::min(top.limit,bottom.limit);top.shuffle(f);bottom.shuffle(f);
  if(!top.accepts(f)||!bottom.accepts(f))f=0;
  else{
   double transmitted=std::abs(f)>limit?limit/std::abs(f):1.;
   heat+=std::abs(damper*t.coil_speed)*h*stiffness*transmitted;
   double bottom_force=stop+elastic(s.stop_rate[i],std::max(0.,s.coil_min[i]-t.coil-top.play-bottom.play));
   t.stop_load=std::max(t.stop_load,bottom_force*stiffness*transmitted*a.fraction);
   f=clip(f,-limit,limit);
  }
  f+=bar[i];
  V impulse=t.spring_dir*(h*a.fraction*f);
  t.b.at(impulse,t.lower);reaction+=impulse;moment+=cross(t.upper,impulse);}
 body.impulse(-reaction,-moment);
}
void Car::mounts(double h){
 if(!motor.im)return;
 PairImpulseBatch batch(body,motor);
 for(int i=0;i<4;i++){
  auto& m=joints[J_engine_mount+i];if(m.broken || mount_k[i]<=0)continue;
  V r=mount_arm(i);
  V a=body.R*(setup->engine_pos+r-cg),b=motor.R*r;
  V delta=motor.p+b-body.p-a,velocity=batch.velocity(a,b);
  V force;
  if(!tight_radial(body,motor,a,b,delta,velocity,m,mount_k[i],3600,1100,h,force)){
   double len=norm(delta);V n=len>1e-9?delta/len:unit(velocity);
   // Isotropic elastomer mount, one implicit radial row, tangential damping.
   double proj=dot(n,body.R.y),transverse=std::sqrt(std::max(0.,1-proj*proj));
   const bool slides=m.breakaway>=0 && std::abs(m.offset)<m.room;      // friction holds it as far as its holes let it go, then the shanks bear
   double limit=slides?m.breakaway:m.limit,old_slip=m.slip;
   double speed=dot(velocity,n),inv=mobility(body,a,n)+mobility(motor,b,n),demand;
   double f=scalar_load(m,len,speed,mount_k[i],3600,inv,h,!slides?limit:transverse>1e-9?limit/transverse:1e300,demand);
   m.slip=old_slip+(m.slip-old_slip)*transverse;
   V drag=(velocity-n*speed)*(-1100*std::min(1.,m.factor));force=n*(m.broken?demand:f)+drag;
  }
  if(!m.broken)batch.push(force*h,a,b);
  m.resultant(-dot(force,body.R.y),dot(force,force));
 }
 batch.finish();
}
// Slot zero in the compiled transmission holds the idler pair. Selector zero still requests automatic.
void Car::select_drive(double h){
 double selector=input[3];
 if(selector>=0 && gear>0){
  // During a spin the two driven contacts can both move backwards or lock.
  // An elevated output speed then supplies no evidence for an automatic upshift.
  if(selector==0 && (std::min(c[2].ratio,c[3].ratio)<-.23 || dot(body.v,body.R.z)<0)){
   auto& s=setup->s;double coupled=std::abs(output.speed*s.final[0]*s.ratio[gear]);
   if(coupled>s.shift_up_rpm[gear]*rpm_unit)input[3]=gear;
  }
  drivetrain(h);input[3]=selector;return;
 }
 double forward=dot(body.v,body.R.z);
 bool requested=selector<0;
 if((gear==0)!=requested && std::abs(forward)<.75 && shift<=0){
  shift=setup->s.shift_down_time[0];asked(gear,requested?0:1);gear=change.to;hold=.32+shift;clutch=0;
 }
 // Hold the engaged gear until a direction change is safe, even if the selector is returned to auto.
 // Until then the pedal gets no throttle: it would drive the car on in the direction that the driver wants to leave.
 const double pedal=input[1];if((gear==0)!=requested)input[1]=0;
 input[3]=gear;
 if(gear==0)hold=std::max(hold,2*h);
 drivetrain(h);input[3]=selector;input[1]=pedal;
}
void Car::aero_step(double h){
 if(setup->s.aero_n[0]<=0)return;
 // A load needs some six chords of travel to follow a change of its flow (Wagner): 1.4 m for the smallest wing. A sample every .38 m of air resolves that, 4 ms at 95 m/s.
 // A change of the flow by a quarter of a percent, at the centre or by a turn at the ends 2 m away, or of ride height or wake, forces a
 // fresh sample; and a car that turns gets one every hundredth of a radian.
 V v=transpose(body.R)*body.v,w=transpose(body.R)*body.w;
 double height=body.p.y-road.p.y;
 V dv=v-sample_v,dw=w-sample_w;const double speed=norm(body.v-wind),change=.0025*speed*.0025*speed;
 // However fine the steps of a contact are, the air is read at most once in half a millisecond, the step of a car that drives.
 aero_rest=std::max(0.,aero_rest-h);
 if(aero_rest>1e-9 || (aero_age>0 && dot(dv,dv)<std::max(.005,change) && dot(dw,dw)<std::max(.0001,.25*change) &&
    std::abs(height-sample_height)<.001 && std::abs(wake-sample_wake)<.05)){
  if(aero_rest<=1e-9){--aero_age;aero_rest=.0005;}body.impulse(body.R*(aero_force*h),body.R*(aero_moment*h));return;
 }
 sample_v=v;sample_w=w;sample_height=height;sample_wake=wake;aero_rest=.0005;
 aero_age=int(std::min(clip(.38/std::max(1.,speed),.004,.012),.01/std::max(1e-3,norm(w)))/.0005+1e-9)-1;
 aero(h);
}
// An engine that strikes something is not stopped from one instant to the next: sump, cases and covers break at about 250 kN (estimate: walls of 4 mm that yield at
// 150 MPa, over some .4 m), which is 60 g for its 420 kg. What is crushed stays so;
// aluminium at 150 MPa over .32 m of wall has given by .7 mm, and only that springs back: 3.7e8 N/m.
phys::Impact Car::engine_blow(int on,Body& other,V point,V n,double depth,double h){
 motor_on|=1u<<on;auto& set=motor_set[on];const double gap=depth-set;if(gap<=0){heat+=motor_touch[on].release();return {};}
 const auto hit=motor_touch[on].apply({motor,nullptr,{},{},point-motor.p},{other,nullptr,{},{},point-other.p},n,gap,3.7e8,8000,on==0?.62:on==1?.35:.45,h,250e3);
 set+=hit.yielded;heat+=hit.support.heat;phys::Impact out{};out.closing=hit.closing;out.impulse=hit.support.impulse;return out;}
void Car::tick(double h,bool plate,const Track* track){
 const auto& s=setup->s;V initial=body.v;
 pushed+=transpose(body.R)*(body.v-pushed_v-gravity*h);pushed_v=body.v;   // with the blows since the last step
 if(feel.on)sense(h);
 double target=clip(input[0]*s.rack_per_rad[0]+s.rack_offset[0],-s.rack_max[0],s.rack_max[0]);
 if(hands.on)steer(h);else if(alive(*this,J_column)&&alive(*this,J_rack))rack+=clip(target-rack,-s.rack_rate[0]*h,s.rack_rate[0]*h);
 rack_force=0;rack_reaction=subframe_force[0]=subframe_force[1]={};select_drive(h);aero_step(h);
 // Sample contact velocities from the constrained state at the start of the step.
 for(int i=0;i<4;i++)tyres(i,h,plate,track);
 if(shaft_engaged)shaft_angle[0]+=h*(output.speed-.5*(c[2].spin.speed+c[3].spin.speed));
 body.v+=gravity*h;if(motor.im)motor.v+=gravity*h;
 for(auto& t:c){t.b.v+=gravity*h;if(t.flex)t.loose.v+=gravity*h;}
 springs(h);
 for(int i=0;i<4;i++){if(c[i].flex)bearing(i,h);if(c[i].detached?!c[i].left_parent:c[i].folded || c[i].astray || c[i].balance.active)arch_support(i,h);links(i,h);}
 joint_reactions(h);mounts(h);body.advance_axial(h,{1,0,0},output.inertia*output.speed);
 if(motor.im)motor.advance_axial(h,{0,0,1},crank.inertia*crank.speed);
 loose_wheels=0;
 if(std::none_of(c,c+4,[](const Corner& t){return t.flex || t.detached || t.locked;})){          // four sound wheels go on side by side
  Body* const all[]={&c[0].b,&c[1].b,&c[2].b,&c[3].b};const V own[]={setup->c[0].axis,setup->c[1].axis,setup->c[2].axis,setup->c[3].axis};V now[4];
  double turning[4];for(int i=0;i<4;i++){turning[i]=c[i].spin.inertia*c[i].spin.speed;c[i].loose_seeded=false;}
  advance_axial(all,h,own,turning,now);
  for(int i=0;i<4;i++)c[i].spin.angle+=h*(c[i].spin.speed-dot(c[i].b.w,now[i]));
 }else for(int i=0;i<4;i++){
  auto& t=c[i];if(t.flex||t.detached)t.b.advance(h);
  if(!t.detached){t.loose_seeded=false;Body& support=t.flex?t.loose:t.b;V local=t.flex?V{1,0,0}:setup->c[i].axis;
   V axis;
   if(t.locked){support.advance(h);unlock_axis(support,t.spin,local,t.free_inverse);axis=support.R*local;}
   else axis=support.advance_axial(h,local,t.spin.inertia*t.spin.speed);
   t.spin.angle+=h*(t.spin.speed-dot(support.w,axis));}
  else {t.spin.advance(h);loose_wheels|=1u<<i;}
 }
 if(!motor_supported() && motor.im){
  Box casting{{},{.28,.23,.32}};V n=plate?V{0,1,0}:surface_normal(road,motor.p);
  V point=support(casting,motor,-n);int surf;double g=terrain(road,point,surf,plate);
  if(point.y<g){Body ground;ground.set_mass(0,{});engine_blow(0,ground,point,n,(g-point.y)*n.y,h);}else heat+=motor_touch[0].release();
 }
 strewn+=h;strewing=strewn>=parts_step-1e-9 || impact_window<=0;if(strewing){strew(strewn,plate,track);strewn=0;}
 if(fuel_accounted-fuel>.05)mass_update();
 acceleration=(body.v-initial)/h;
}
// What has come off, one step.
void Car::strew(double h,bool plate,const Track* track){
 for(auto& part:debris){
  if(part.rests){const V gust=wind-part.air;if(dot(gust,gust)<.25 && dot(part.b.v,part.b.v)+dot(part.b.w,part.b.w)<1e-12)continue;part.rests=false;part.still=0;}
  // What has come off flies by the same law as before, with air on both faces. A part without a panel of its own tumbles as a box that shows a third of
  // its faces, with a drag coefficient of 1.1 (estimate).
  const V a=part.half;Body& b=part.b;
  if(part.sails.empty()){const double show=4./3*(a.x*a.y+a.y*a.z+a.z*a.x);const V u=b.v-wind;b.v=wind+u*(1/(1+h*.5*sky.density*1.1*show*norm(u)/b.mass));}
  else{const M turn=transpose(b.R);const V u=turn*(wind-b.v),w=turn*b.w;V force{},moment{};
   for(const auto& p:part.sails){const auto load=free_panel(p,u-cross(w,p.at),sky.density);force+=load.force;moment+=cross(p.at,load.force)+load.moment;}
   b.impulse(b.R*(force*h),b.R*(moment*h));}
  b.v+=gravity*h;b.advance(h);
  // It lies where it fell, however far the car has gone on: the ground is that of its own place.
  if(track && (!part.placed || norm(b.p-part.over)>.25)){part.ground=track->project(b.p,part.placed?part.ground.s:road.s);part.over=b.p;part.placed=true;part.up={};}
  const Road& here=part.placed?part.ground:road;
  // The height is asked again when a point has gone a centimetre along the ground; until then it is the plane that it was there.
  int surface;const auto moved=[](V p,V q){const double x=p.x-q.x,z=p.z-q.z;return x*x+z*z>1e-4;};const bool fresh=part.up.y==0;
  if(fresh || moved(b.p,part.under[8])){part.under[8]={b.p.x,terrain(here,b.p,surface,plate),b.p.z};if(b.p.y<=part.under[8].y+4*norm(a)+.5)part.up=plate?V{0,1,0}:surface_normal(here,b.p);else{part.up={};continue;}      // far above any slope
   if(fresh)for(int k=0;k<8;k++)part.under[k]={1e30,0,0};}
  if(b.p.y>part.under[8].y+4*norm(a)+.5)continue;
  const V n=part.up;const auto height=[&](int k,V p){V& q=part.under[k];if(moved(p,q))q={p.x,terrain(here,p,surface,plate),p.z};return q.y-((p.x-q.x)*n.x+(p.z-q.z)*n.z)/n.y;};
  const auto corner_of=[&](int k){return b.p+b.R*V{k&1?a.x:-a.x,k&2?a.y:-a.y,k&4?a.z:-a.z};};
  const V down=transpose(b.R)*-n;const int lowest=(down.x>0)+2*(down.y>0)+4*(down.z>0);const V low=corner_of(lowest);
  if(low.y<height(lowest,low)+2*norm(a)){
   // Every corner stands on the ground below itself, two sweeps over them. With the lowest one alone a flat part would rock from corner to corner and walk downhill.
   Body ground;ground.set_mass(0,{});Ledger loss;double depth[8],deepest=0;V corner[8];
   for(int k=0;k<8;k++){corner[k]=corner_of(k);depth[k]=(height(k,corner[k])-corner[k].y)*n.y;deepest=std::max(deepest,depth[k]);}
   double borne=0;for(int sweep=0;sweep<2;sweep++)for(int k=0;k<8;k++)if(depth[k]>-1e-4)borne+=impact(b,ground,corner[k],n,.16,.65,loss).impulse;
   // Nothing here is round: what tumbles is braked by the edge that it goes over next, by about half a g (accident reconstruction finds .4 to .65 g for vehicles that roll over; for parts an estimate).
   if(const double turns=norm(b.L);turns>0 && borne>0){b.L=b.L*std::max(0.,1-.5*borne*std::cbrt(a.x*a.y*a.z)/turns);b.sync();}
   separate(b,ground,n,deepest);
   // Half a second within two millimetres: it lies (what is left is the trembling of its corners on the ground). Whatever strikes it or a wind that turns moves it again.
   const Q turned=b.q*conj(part.laid);const V off=b.p-part.anchor;part.still+=h;
   if(dot(off,off)>4e-6 || (turned.x*turned.x+turned.y*turned.y+turned.z*turned.z)*4*dot(a,a)>4e-6){part.anchor=b.p;part.laid=b.q;part.still=0;}
   else if(part.still>.5){part.rests=true;part.air=wind;b.v=b.w=b.L={};}}
 }
}
bool Car::fit(){
 for(int i=0;i<4;i++){const auto& a=setup->c[i];V fixed[5],local[5];double length[5];unsigned held=0;
  for(int j=0;j<5;j++){fixed[j]=a.in[j];if(j==4 && i<2)fixed[j].x+=rack;
   local[j]=a.out[j]-a.hub;length[j]=a.length[j]+c[i].rods[j].offset-c[i].shortening[j];if(!(length[j]>0))return false;
   if(!c[i].rods[j].broken)held|=1u<<j;}
  bool found=false;
  for(double dz:{0.,-.012,.012,-.035,.035,-.08,.08,-.15,.15}){
   V centre=a.hub;Q q{};
   if(fit_platform(fixed,local,length,centre,q,a.hub.y+dz,held)){
    c[i].b.q=q;c[i].b.sync();c[i].b.p=centre+c[i].b.R*(c[i].centre-a.hub);found=true;break;}}
  if(!found)return false;
 }
 return true;
}
void Car::settle(){Rest r;settle(r,Rest::all);}
// The next n steps of it. True when the car stands still.
bool Car::settle(Rest& r,int n){
 if(!r.done){r.fuel=fuel;r.water=coolant;r.lube=oil;r.metal=block;aligning=true;}
 for(;n>0 && r.done<Rest::all;n--,r.done++){if(r.done==Rest::all-1)for(auto& j:joints)j.clear_loads();tick(.0005,true);}
 if(r.done<Rest::all)return false;
 aligning=false;
 for(auto& t:c){t.lagx=0;t.lagy=0;t.stop_load=t.kerb_load=0;}
 fuel=r.fuel;coolant=r.water;oil=r.lube;block=r.metal;thermal_tick=0;burn=0;heat=0;
 for(auto& j:joints){j.peak=0;j.slip=0;}
 return true;
}
void Car::place(Road r,double offset,double speed){
 calm=0;
 // Before departure the brake sees the warm inner barrel through part of its solid angle.
 for(auto& t:c)t.disc.temperature=enclosure_equilibrium(t.core.temperature,sky.temperature,.20,.78,16.);
 aero_age=0;road=r;road.y=offset;
 Q q=rotation({0,1,0},std::atan2(r.ahead.x,r.ahead.z))*
     rotation({1,0,0},std::asin(clip(dot(r.normal,r.ahead),-1.,1.)));
 V p=r.p-r.left*offset;
 if(r.course){int material;p.y=terrain(r,p,material,false);V n=surface_normal(r,p);
  q=q*rotation({0,0,1},-std::asin(clip(dot(n,r.left),-1.,1.)));}
 M R=basis(q);V v=R.z*speed;
 auto move=[&](Body& b){b.p=p+R*b.p;b.q=q*b.q;b.v=v;b.L={};b.sync();};
 move(body);move(motor);
 for(int i=0;i<4;i++){move(c[i].b);if(c[i].detached || c[i].flex)move(c[i].loose);
  c[i].spin.speed=speed/std::max(.1,c[i].radius);}
 auto& s=setup->s;gear=1;
 while(gear<int(s.gears[0]) && std::abs(c[2].spin.speed)*s.final[0]*s.ratio[gear]>s.shift_up_rpm[gear]*rpm_unit*.94)gear++;
 output.speed=c[2].spin.speed;if(setup->start.starts)crank.speed=std::max(s.idle[0]*rpm_unit,output.speed*s.ratio[gear]*s.final[0]);
 acceleration={};pushed={};pushed_v=body.v;change={};change.seen=std::abs(dot(body.v,body.R.z));
}
// The car as `b` says, on the joints and with the bent links of this one, before it stands on its wheels. Nothing when its links do not fit.
// `height`: worked out ahead, in the air of that height above the sea. It then takes nothing that changes with every tremble.
std::unique_ptr<Car> Car::renewed(std::shared_ptr<const Build> b,unsigned links,const double* height)const{
 auto whole=std::make_unique<Car>(b);Car& fresh=*whole;fresh.sea=sea;fresh.sky=height?sea.above(*height):sky;fresh.rack=rack;fresh.individual_mounts=individual_mounts &&
     std::equal(b->s.mount_rate,b->s.mount_rate+4,setup->s.mount_rate);
 if(fresh.individual_mounts)std::copy(mount_k,mount_k+4,fresh.mount_k);
 for(int i=0;i<4;i++)for(int j=0;j<5;j++){
  int l=5*i+j;auto& t=fresh.c[i];auto& tube=b->c[i].tubes[j];
  if(b->s.link_set[l]==setup->s.link_set[l] && !(links&(1u<<l))){
   std::copy_n(c[i].pin_set[j],2,t.pin_set[j]);std::copy_n(c[i].pin_gain[j],2,t.pin_gain[j]);
   t.rods[j].offset=c[i].rods[j].offset;
   t.shortening[j]=std::min(c[i].shortening[j],tube.stroke);
   t.fractured[j]=c[i].fractured[j];t.folded|=t.shortening[j]>0;t.rate[j]=t.shortening[j]?tube.rate(t.shortening[j]):b->c[i].k[j];t.capacity[j]=tube.resistance(t.shortening[j]);
   double f=t.rate[j]/b->c[i].k[j];t.damping[j]=1800*f*f;}
 }
 for(int j=0;j<nj;j++){fresh.joints[j]=joints[j];if(height)fresh.joints[j].side=1;}      // side: which way it is pulled turns with every tremble of the engine, and comes back at once
 for(int l=0;l<20;l++)if(c[l/5].fractured[l%5] && !fresh.c[l/5].fractured[l%5]){
  auto& j=fresh.joints[J_link_out+l];j.broken=j.strength<=0 || j.factor<=0;
 }
 for(int i=0;i<4;i++)if(setup->s.wheel_mass[i]!=b->s.wheel_mass[i])fresh.joints[J_wheel+i].broken=b->s.wheel_mass[i]<=0;
 fresh.input[0]=std::abs(b->s.rack_per_rad[0])>1e-12?(rack-b->s.rack_offset[0])/b->s.rack_per_rad[0]:0;
 fresh.prepare_links();if(!fresh.fit())return nullptr;
 return whole;
}
// All that renewed() takes from this car.
std::vector<double> Car::handed_on()const{
 std::vector<double> l{sea.temperature,sea.pressure,sea.humidity,sea.density,rack,double(individual_mounts)};
 const auto add=[&](const double* x,int n){l.insert(l.end(),x,x+n);};
 add(mount_k,4);add(setup->s.mount_rate,4);add(setup->s.wheel_mass,4);add(setup->s.link_set,20);
 for(const auto& t:c)for(int j=0;j<5;j++){add(t.pin_set[j],2);add(t.pin_gain[j],2);l.insert(l.end(),{t.rods[j].offset,t.shortening[j],double(t.fractured[j])});}
 for(const auto& j:joints)l.insert(l.end(),{j.factor,j.play,j.limit,j.strength,j.offset,double(j.broken),j.preload,j.breakaway,j.room,j.seat,j.tears});
 return l;
}
// `rested`: what renewed() has given, settled already.
bool Car::respec(std::shared_ptr<const Build> b,unsigned replaced,unsigned links,const Car* rested){
 calm=0;std::unique_ptr<Car> own;if(rested)own=std::make_unique<Car>(*rested);else{own=renewed(b,links);if(!own)return false;own->settle();}
 Car& fresh=*own;if(rested)fresh.sky=sky;
 Q dq=body.q*conj(fresh.body.q);M R=basis(dq);V base=fresh.origin(),target=origin();
 auto move=[&](Body& part){part.p=target+R*(part.p-base);part.q=dq*part.q;part.sync();
  part.v=body.velocity(part.p-body.p);if(part.im){part.L=inverse(part.inv_world)*body.w;part.sync();}};
 move(fresh.body);move(fresh.motor);
 for(int i=0;i<4;i++){auto& t=fresh.c[i];move(t.b);if(t.flex||t.detached)move(t.loose);
  t.spin.angle=c[i].spin.angle;t.spin.speed=c[i].spin.speed;
  if(!(replaced&(4096u<<i))){
   std::copy_n(c[i].spoke_set,10,t.spoke_set);std::copy_n(c[i].lip_set,t.sectors,t.lip_set);t.rim_set=c[i].rim_set;t.rim_phase=c[i].rim_phase;t.rim_radial=c[i].rim_radial;}
  bool same_tread=!(replaced&(1u<<i)) && b->s.tyre_temp[i]==setup->s.tyre_temp[i] && b->s.tyre_radius[i]==setup->s.tyre_radius[i] && b->s.tyre_tread[i]==setup->s.tyre_tread[i];
  if(!(replaced&(4096u<<i)))t.rim_heat=c[i].rim_heat;
  if(same_tread){t.tread.temperature=c[i].tread.temperature;t.core.temperature=c[i].core.temperature;
   t.gas.temperature=c[i].gas.temperature;t.skin=c[i].skin;t.skin.material_time=0;}
  else{t.tread.temperature=t.core.temperature=t.gas.temperature=b->s.tyre_temp[i]+273.15;}
  if(!(replaced&(16u<<i)) && b->s.disc_mass[i]==setup->s.disc_mass[i] && b->s.disc_specific_heat[i]==setup->s.disc_specific_heat[i]){
   t.disc=c[i].disc;t.disc_wear=c[i].disc_wear;
  }else t.disc.temperature=sky.temperature;
  if(!(replaced&(256u<<i)) && b->s.pad_depth[i]==setup->s.pad_depth[i]){t.pad_wear=c[i].pad_wear;t.pads.temperature=c[i].pads.temperature;}
  t.carrier.temperature=c[i].carrier.temperature;
  if(b->s.caliper_mass[i]==setup->s.caliper_mass[i]){t.caliper.temperature=c[i].caliper.temperature;t.fluid=c[i].fluid;t.vapour=c[i].vapour;t.boil_gauge=c[i].boil_gauge;}
  if(t.detached && c[i].detached){t.loose=c[i].loose;t.left_parent=c[i].left_parent;
   t.loose_station=c[i].loose_station;t.loose_seeded=c[i].loose_seeded;}
  if(same_tread){t.dirt=c[i].dirt;t.wear=c[i].wear;t.flat=c[i].flat;t.flat_phase=c[i].flat_phase;std::copy_n(c[i].flats,24,t.flats);
   if(b->s.tyre_burst[i]==setup->s.tyre_burst[i])t.burst=c[i].burst;}
  t.pressure=t.burst?(same_tread && c[i].burst?c[i].pressure:0):sealed_gauge_pressure(b->s.tyre_pressure[i],t.gas.temperature);
 }
 // The new specification knows nothing of what lies on the road.
 fresh.debris=debris;for(auto& piece:fresh.debris)piece.counted=false;
 fresh.held=std::move(held);fresh.held.started=false;fresh.air_pushes();
 if(!fresh.motor_supported() && fresh.motor.mass==motor.mass){fresh.motor=motor;fresh.motor_path=motor_path;std::copy_n(motor_touch,3,fresh.motor_touch);std::copy_n(motor_set,3,fresh.motor_set);}
 if(b->s.fuel[0]==setup->s.fuel[0]){fresh.fuel=fuel;fresh.mass_update();}
 if(b->s.engine_health[0]==setup->s.engine_health[0])fresh.health=health;
 fresh.life=life;fresh.slip_work=slip_work;fresh.aged_rack=aged_rack;fresh.aged_gear=aged_gear;fresh.clutch_plate=clutch_plate;
 std::copy(swings,swings+4,fresh.swings);
 fresh.hands=hands;fresh.feel=feel;fresh.gas=gas;fresh.brake=brake;fresh.clutch=clutch;fresh.traction=traction;fresh.boost=boost;
 fresh.induction=induction;std::copy(core_air,core_air+3,fresh.core_air);fresh.shift_duration=shift_duration;fresh.shift_from_speed=shift_from_speed;
 fresh.shift_start_clutch=shift_start_clutch;fresh.clutch_foot=clutch_foot;fresh.clutch_pedal=clutch_pedal;fresh.downshift=downshift;fresh.next_gear=std::clamp(next_gear,0,int(b->s.gears[0]));
 fresh.change=change;fresh.pushed=pushed;fresh.pushed_v=pushed_v;
 fresh.shift=shift;fresh.hold=hold;fresh.id=id;fresh.road=road;fresh.gear=std::min(gear,int(b->s.gears[0]));fresh.output.speed=output.speed;
 if(b->s.coolant_mass[0]==setup->s.coolant_mass[0]){fresh.core_opening=alive(*this,J_cooler)?core_opening:0;fresh.water_lost=water_lost;fresh.coolant.capacity=coolant.capacity;}
 if(b->s.engine_health[0]==setup->s.engine_health[0]){std::copy(gasket_gap,gasket_gap+2,fresh.gasket_gap);
  std::copy(valve_bent,valve_bent+8,fresh.valve_bent);std::copy(plug_temp,plug_temp+8,fresh.plug_temp);std::copy(plug_fouled,plug_fouled+8,fresh.plug_fouled);fresh.sparks=sparks;std::copy(valve_burnt,valve_burnt+8,fresh.valve_burnt);
  std::copy(ring_scored,ring_scored+8,fresh.ring_scored);std::copy(rod_failed,rod_failed+8,fresh.rod_failed);std::copy(bearing_worn,bearing_worn+13,fresh.bearing_worn);}
 if(b->s.oil_mass[0]==setup->s.oil_mass[0]){fresh.oil_lost=oil_lost;fresh.oil_dry=oil_dry;fresh.oil.capacity=oil.capacity;fresh.leaking=leaking;}
 if(b->s.gears[0]==setup->s.gears[0]){fresh.gear_oil_lost=gear_oil_lost;fresh.gears_scuffed=gears_scuffed;}
 for(int i=0;i<4;i++){fresh.line_air[i]=b->s.brake_air[i];if(b->s.brake_air[i]==setup->s.brake_air[i]){fresh.line_lost[i]=line_lost[i];fresh.line_air[i]=line_air[i];}}
 fresh.crank=Rotor{fresh.crank.inertia,crank.speed,crank.angle};fresh.turned=turned;fresh.starter_key=starter_key;fresh.coolant.temperature=coolant.temperature;fresh.oil.temperature=oil.temperature;fresh.block.temperature=block.temperature;
 std::copy(input,input+8,fresh.input);std::copy(damage,damage+8,fresh.damage);fresh.dented=dented;
 std::copy(crush,crush+8,fresh.crush);std::copy(residual,residual+8,fresh.residual);std::copy(dent,dent+8,fresh.dent);
 std::copy_n(door_set,2,fresh.door_set);std::memcpy(fresh.plastic,plastic,sizeof plastic);fresh.shell_elastic=shell_elastic;fresh.rail_elastic=rail_elastic;fresh.rail_work=rail_work;fresh.heat=heat;*this=std::move(fresh);return true;
}
// Something came loose while the car drives. Takes over what a screw can change without touching any motion: the engine map, clutch, cooling, brakes,
// electronics, seals, rod lengths and air forces. Masses and hard points stay as they are.
static Spec moved_on(const Spec& now,const Spec& given){
 Spec next=now;
#define TAKE(name) std::memcpy(next.name,given.name,sizeof next.name);
 TAKE(torque_nm) TAKE(boost_ref) TAKE(charge_ref) TAKE(fuel_rate) TAKE(turbo) TAKE(turbine_area) TAKE(plug_rise) TAKE(fill) TAKE(torque_low) TAKE(fill_low) TAKE(cooled) TAKE(cooled_low) TAKE(boost_reach) TAKE(core) TAKE(core_heat) TAKE(water_flow) TAKE(water_opens) TAKE(fan_flow) TAKE(boost_max) TAKE(boost_time) TAKE(engine_friction) TAKE(limiter) TAKE(mixture) TAKE(throttle_time) TAKE(cool_area) TAKE(oil_area)
 TAKE(intercooler) TAKE(intercooler_effectiveness) TAKE(engine_health) TAKE(battery) TAKE(lug_n) TAKE(lugs) TAKE(starter) TAKE(compression_ratio) TAKE(clutch_torque) TAKE(shift_up_time) TAKE(shift_down_time) TAKE(drive_efficiency)
 TAKE(pedal_force) TAKE(pedal_ratio) TAKE(balance_bar) TAKE(piston_area) TAKE(duct_flow) TAKE(brake_air) TAKE(master_stroke) TAKE(hose_give) TAKE(brake_reserve) TAKE(pad_mass) TAKE(rack_rate) TAKE(steer_assist) TAKE(steer_stiffness) TAKE(tyre_pressure)
 TAKE(valve_hit_rpm) TAKE(valve_burn) TAKE(ring_scuff) TAKE(rod_open_rpm) TAKE(rod_break_rpm) TAKE(bearing_wear) TAKE(seal_n) TAKE(seals)
 TAKE(air_n) TAKE(air) TAKE(link_len) TAKE(damper_bump) TAKE(damper_rebound) TAKE(damper_gas) TAKE(line_volume) TAKE(brake_time) TAKE(diff_preload) TAKE(diff_power) TAKE(diff_coast) TAKE(fluid_boil)
 TAKE(shaft_strength) TAKE(spring_rate) TAKE(spring_free) TAKE(arb_rate) TAKE(stop_rate) TAKE(mount_rate) TAKE(ratio)
 // The driver may have switched these off. Only a failure takes them away.
 if(given.abs_on[0]==0)next.abs_on[0]=0;
 if(given.tc_on[0]==0)next.tc_on[0]=0;
 if(given.esc_gain[0]==0)next.esc_gain[0]=0;
#undef TAKE
 return next;
}
bool Car::adjust(const double* p){
 Spec given;std::memcpy(&given,p,sizeof given);const auto now=std::make_shared<const Build>(moved_on(setup->s,given));const Spec& next=now->s;
 if(!std::equal(next.mount_rate,next.mount_rate+4,setup->s.mount_rate))std::copy(next.mount_rate,next.mount_rate+4,mount_k);
 const double before=setup->s.engine_health[0];
 const bool air=std::memcmp(next.air,setup->s.air,sizeof next.air)!=0;
 setup=now;if(air)air_pushes();
 if(next.engine_health[0]<before)health*=before>0?next.engine_health[0]/before:0;
 for(int i=0;i<4;i++){c[i].block.remaining=0;if(given.tyre_mu[i]>0)c[i].supple=given.tyre_mu[i]/next.tyre_mu[i];}      // the friction table stays, all of it is scaled
 aero_age=0;return true;
}
void Car::refit(int i){
 auto& t=c[i];auto& a=setup->c[i];
 t.b.redistribute(a.mass,a.inertia,a.centre-t.centre);t.centre=a.centre;t.detached=t.flex=false;
 t.spin.speed=dot(t.b.v,t.b.R.z)/std::max(.1,t.radius);
}
void Car::mass_update(){
 aero_age=0;
 MassProperties parts;parts.add(setup->shell_mass,setup->cg,setup->inertia);
 setup->add_fuel(parts,setup->s.fuel[0],-1);setup->add_fuel(parts,fuel,1);
 for(auto& part:debris)if(part.counted)parts.add(-part.b.mass,part.centre,diag(part.inertia*-1.));
 V next=parts.centre();body.redistribute(parts.mass,parts.central(),next-cg);cg=next;fuel_accounted=fuel;
}
