#include <utility>
#include "internal.hpp"
#include <stdexcept>
static constexpr V gravity{0,-G,0};
static M tensor(const double *p){return {{p[0],p[3],p[5]},{p[3],p[1],p[4]},{p[5],p[4],p[2]}};}
Build::Build(const Spec& spec):s(spec){
 const double tightest=*std::max_element(s.compression_ratio,s.compression_ratio+8);
 const double compression=tightest>1?tightest:9.8;
 // Relative to the calibrated end-gas state of the standard combustion chamber.
 const double volume_ratio=compression/9.8;
 compression_t=2.36*std::pow(volume_ratio,.35);compression_p=20.4*volume_ratio*compression_t/2.36;
 rev_limit=1e9;for(int i=0;i<8;i++)for(double x:{s.valve_hit_rpm[i],s.rod_open_rpm[i],s.rod_break_rpm[i]})if(x>0)rev_limit=std::min(rev_limit,x);
 compile_gears(s);esc_tangent=s.esc_threshold[0]>=pi/2?1e100:std::tan(std::max(0.,s.esc_threshold[0]));
 MassProperties shell;
 shell.add(s.mass[0],vec(s.com),tensor(s.inertia));
 shell.add(s.driver_mass[0],vec(s.driver_pos),diag({}));shell.add(s.fuel[0],vec(s.tank_pos),diag({}));
 motor_mass=clip(s.engine_mass[0],0.,s.mass[0]*.8);engine_pos=vec(s.engine_pos);
 bool located=std::any_of(s.mount_pos,s.mount_pos+12,[](double v){return v!=0;});
 for(int i=0;i<4;i++)mount_arm[i]=located?vec(s.mount_pos+3*i)-engine_pos:
     V{(i%2?-1.:1.)*(i/2?.28:.30),-.02,(i/2?-.31:.31)};
 M motorI=diag({motor_mass*.058,motor_mass*.063,motor_mass*.043});
 shell.add(-motor_mass,engine_pos,diag({-motorI.x.x,-motorI.y.y,-motorI.z.z}));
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
  if(!a.rubber.grid){auto grid=std::make_shared<FrictionGrid>();grid->build({{s.tyre_mu[i]*.22,.32,.93},{s.tyre_mu[i]*.78,1.4,5.6},s.tyre_temp_best[i]+273.15,
            1.6,2*std::max(10.,s.tyre_temp_width[i]),s.tyre_pressure[i],s.tyre_load_sens[i]});a.rubber.grid=std::move(grid);}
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
  const double* a=s.air+23*i;Piece p{};p.kind=Piece::Kind(int(clip(a[0],0,4)));p.holder=int(clip(a[1],0,15));
  p.panel={vec(a+2),unit(vec(a+5)),unit(vec(a+8)),a[11],a[12],a[13],a[14],a[15],a[16],a[17],a[18]};
  p.flap_holder=int(a[19])-1;p.extra=a[20];p.share=a[21];p.open=clip(a[22],0.,1.);
  if(p.panel.area()<=0)continue;
  pieces.push_back(p);}
 // The body and its underside make the flow around it. 
 std::vector<Panel> closed;for(const auto& p:pieces)if((p.kind==Piece::skin && p.share>0) || p.kind==Piece::ground){
  Panel q=p.panel;if(p.kind==Piece::ground){q.chord-=q.tips;q.at=q.at-q.ahead*(.5*q.tips);}closed.push_back(q);}
 shape.build(closed,hi.y,hi.z-lo.z);int k=0;std::vector<std::pair<Panel,V>> skin;
 for(auto& p:pieces){const V at=p.panel.at;
  if(p.kind==Piece::skin && p.share>0){p.stream=shape.on(k++,at);skin.push_back({p.panel,p.stream*V{0,0,-1}});}
  else if(p.kind==Piece::ground){p.stream=shape.on(k++,at);}
  else p.stream=shape.stream(at);}
 shape.nose=fit_nose(shape,skin);
 for(int i=0;i<int(pieces.size());i++)if(pieces[i].kind==Piece::free)for(int j=0;j<int(pieces.size());j++){
  const auto& p=pieces[j];if(p.kind!=Piece::skin || p.share<=0)continue;
  // Mean over the panel on a grid finer than the gap between the two.
  const V run=p.stream*V{0,0,-1},flow=run-p.panel.out*dot(run,p.panel.out),side=cross(p.panel.out,p.panel.ahead);double gain=0;
  if(p.panel.out.z<-.35 || pieces[i].panel.area()<.03)continue;      // behind a blunt end lies the wake
  const int n=std::clamp(int(p.panel.span/.07),4,24),m=std::clamp(int(p.panel.chord/.05),4,30);
  for(int a=0;a<n;a++)for(int b=0;b<m;b++)gain-=4*dot(flow,vortex(pieces[i].panel,p.panel.at+side*(p.panel.span*((a+.5)/n-.5))+p.panel.ahead*(p.panel.chord*((b+.5)/m-.5))))/(n*m);
  if(std::abs(gain)>.02)reach.push_back({i,j,gain});}
 FuelData fuel=gasoline_fuel();eta=indicated_efficiency(10.2,1.35,1,.66,.1);
 auto nominal=gas_volume(.004,101325+s.boost_ref[0],310,{287,1.4});
 double rho=gas_state(nominal,{287,1.4}).density;
 for(int j=0;j<16;j++){double rpm=s.torque_rpm[j];double friction=s.engine_friction[0]+rpm*(s.engine_friction[1]+rpm*s.engine_friction[2]);
  ve[j]=steady_ve(s.torque_nm[j]+friction,.004,rho,fuel,eta);}
 // Select the lowest crank speed that can support rear adhesion before boost
 // arrives. Static axle moments and longitudinal load transfer set the target.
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
  double off_boost=(s.torque_nm[j]+drag)*(101325./(101325+s.boost_ref[0]))*(310./293.15)-drag;
  if(off_boost>best){best=off_boost;launch_rpm=r;}
  if(best>=torque)break;
 }
 launch_rpm=std::max(s.idle[0],launch_rpm);
}
Car::Car(std::shared_ptr<const Build> data):setup(std::move(data)){
 std::copy(setup->s.mount_rate,setup->s.mount_rate+4,mount_k);
 for(auto& j:joints){j.limit=4e5;j.strength=6e5;}
 for(int i=0;i<40;i++){joints[i].limit=160000;joints[i].strength=180000;}
 for(int i=0;i<16;i++){joints[J_aero+i].limit=7500;joints[J_aero+i].strength=12000;}
 auto& b=*setup;auto& s=b.s;body.set_mass(b.shell_mass,b.inertia);body.p=cg=b.cg;fuel_accounted=s.fuel[0];
 motor.set_mass(b.motor_mass,diag({b.motor_mass*.058,b.motor_mass*.063,b.motor_mass*.043}));motor.p=b.engine_pos;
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
 fuel=s.fuel[0];health=s.engine_health[0];coolant={std::max(.1,s.coolant_mass[0])*4180,359.15};
 block={std::max(25.,b.motor_mass*.46)*750,363.15};oil={std::max(.1,s.oil_mass[0])*2050,363.15};
 crank={std::max(.01,s.crank_inertia[0]),s.idle[0]*rpm_unit,0};output={.8,0,0};prepare_links();
}
V Car::hub(int i)const{const auto& a=setup->c[i];return (c[i].detached||c[i].flex)?c[i].loose.p:c[i].b.point(a.hub-c[i].centre);}
Q Car::orient(int i)const{return (c[i].detached||c[i].flex)?c[i].loose.q:c[i].b.q*setup->c[i].face;}
void Car::joint(int j,const double* p){
 if(j<0 || j>=nj || !std::all_of(p,p+4,[](double x){return std::isfinite(x);}))return;
 for(auto& t:c)t.block.remaining=0;
 auto& a=joints[j];a.factor=clip(p[0],0,1e4);a.play=std::max(0.,p[1]);
 if(j>=J_aero && j<J_aero+16 && a.play<=0)
  for(int i=0;i<16;i++)if(setup->panel_joint[i]==j-J_aero)panel_seat[i]={};
 if(j==J_rack && a.play<=0)rack_seat={};
 if(j>=J_subframe && a.play<=0)subframe_seat[j-J_subframe]={};
 if(j>=J_caliper && j<J_caliper+4 && a.play<=0)c[j-J_caliper].caliper_seat=0;
 if(j>=J_disc && j<J_disc+4 && a.play<=0)c[j-J_disc].disc_seat={};
 a.preload=a.breakaway=-1;
 a.limit=std::max(0.,p[2]);a.strength=std::max(0.,p[3]);a.broken=a.factor==0 || a.strength==0;
 prepare_links();
 if(!a.broken && j>=J_wheel && j<J_hub+4){int i=(j-J_wheel)%4;
  if((c[i].detached || c[i].flex) && alive(*this,J_wheel+i) && alive(*this,J_hub+i) && a.factor>=.999 && !a.play)refit(i);}
}
void Car::prepare_links(){
 aero_age=0;tight_panels=true;for(int i=0;i<16;i++)tight_panels&=joints[J_aero+i].play==0;
 for(int i=0;i<4;i++){auto& t=c[i];t.block.remaining=0;t.tight=true;
  for(int j=0;j<5;j++){int k=5*i+j;auto& r=t.rods[j];auto& x=joints[J_link_in+k];auto& y=joints[J_link_out+k];
   r.factor=std::min(x.factor,y.factor);r.play=x.play+y.play;r.limit=std::min({x.limit,y.limit,setup->c[i].pin_yield[j][0]+t.pin_gain[j][0],setup->c[i].pin_yield[j][1]+t.pin_gain[j][1]});
   r.strength=std::min(x.strength,y.strength);if(t.fractured[j])y.broken=true;
   r.broken=x.broken||y.broken||!alive(*this,J_subframe+i/2);
   t.tight&=!r.broken && !r.play && r.factor>0;}}
}
// Plastic end travel is outside the ordinary elastic suspension path.
static void pin_slip(const CornerBuild& a,Corner& t,int j,Joint& x,Joint& y,double inner,double outer){
 auto& r=t.rods[j];
   double projection[]={std::sqrt(std::max(.0001,1-inner*inner)),std::sqrt(std::max(.0001,1-outer*outer))};
   double diameter=j<2?.014:.012,span[]={.050,.048};Joint* ends[]={&x,&y};
   auto gain=[&](int n,double advance){
    return pin_membrane(t.pin_set[j][n]+advance/projection[n],span[n],diameter,205e9,1080e6)/projection[n];};
   auto bound=[&](int n,double advance){
    return std::min(ends[n]->limit,a.pin_yield[j][n]+gain(n,advance));};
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
    if(a.pin_yield[j][n]+t.pin_gain[j][n]<ends[n]->limit){
     t.pin_gain[j][n]=gain(n,dx);t.pin_set[j][n]+=dx/projection[n];ends[n]->slip+=dx/projection[n];
    }else ends[n]->slip+=dx*projection[n];
   }
   r.limit=std::min({x.limit,y.limit,a.pin_yield[j][0]+t.pin_gain[j][0],a.pin_yield[j][1]+t.pin_gain[j][1]});r.slip=0;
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
 if(impact || !t.tight || !t.block.apply(body,t.b,row,h,t.prior_lock!=t.locked,&carried,true)){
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
  if(r.broken){t.tight=false;x.accepts(r.peak);y.accepts(r.peak);}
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
  if(r.play>0)rack_seat.advance(r,{reaction.x,reaction.y,0},3.0,h,setup->c[0].k[4]+setup->c[1].k[4]);}
 for(int axle=0;axle<2;axle++){
  auto& joint=joints[J_subframe+axle];if(joint.broken)continue;
  V force=transpose(body.R)*subframe_force[axle];
  if(!joint.resultant((axle?-1:1)*force.z,dot(force,force))){prepare_links();continue;}
  if(joint.play>0)subframe_seat[axle].advance(joint,{force.x,force.y,0},axle?41.:22.,h,4*setup->c[2*axle].k[0]);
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
  double f=spring.force(t.coil+top.play+bottom.play)+s.damper_gas[i];
  double damper=std::copysign(sample(s.damper_v,(t.coil_speed<0?s.damper_bump:s.damper_rebound)+8*i,8,std::abs(t.coil_speed)),-t.coil_speed);f+=damper;
  // The lower eye is on the lower-front link, the upper eye is on the subframe.
  bool supported=!t.rods[0].broken && !top.broken && !bottom.broken;
  double design=a.design_coil;
  double stop=elastic(s.stop_rate[i],std::max(0.,design-s.stop_gap[i]-t.coil));f+=stop;
  double stiffness=supported?1.:0.; // Steel bearing after the eye takes up its clearance.
  f*=stiffness;
  double axial=dot(t.spring_dir,body.R.z)*f;
  top.record_axis(-axial,f);bottom.record_axis(i<2?axial:-axial,f);
  double limit=std::min(top.limit,bottom.limit);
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
   double limit=m.breakaway>=0?m.breakaway:m.limit,old_slip=m.slip;
   double speed=dot(velocity,n),inv=mobility(body,a,n)+mobility(motor,b,n),demand;
   double f=scalar_load(m,len,speed,mount_k[i],3600,inv,h,transverse>1e-9?limit/transverse:1e300,demand);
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
  gear=requested?0:1;shift=setup->s.shift_down_time[0];hold=.32+shift;clutch=0;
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
 // A load needs some six chords of travel to follow a change of its flow (Wagner), 15 ms for the smallest wing at 95 m/s. Samples 4 ms apart resolve that.
 // A large change in flow, twist, ride height or wake forces a fresh sample immediately.
 V v=transpose(body.R)*body.v,w=transpose(body.R)*body.w;
 double height=body.p.y-road.p.y;
 V dv=v-sample_v,dw=w-sample_w;
 if(aero_age>0 && dot(dv,dv)<.005 && dot(dw,dw)<.0001 &&
    std::abs(height-sample_height)<.001 && std::abs(wake-sample_wake)<.05){
  if(panel_read){for(int i=0;i<int(clip(setup->s.aero_n[0],0,16));i++)
    if(alive(*this,J_aero+setup->panel_joint[i]))panel_reaction(i,surface_force[i]+surface_pull[i]);}
  panel_read=false;--aero_age;surface_basis=body.R;body.impulse(body.R*(aero_force*h),body.R*(aero_moment*h));return;
 }
 panel_read=false;sample_v=v;sample_w=w;sample_height=height;sample_wake=wake;aero_age=tight_panels && dot(w,w)<1?7:0;
 aero(h);
}
void Car::tick(double h,bool plate,const Track* track){
 const auto& s=setup->s;V initial=body.v;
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
 for(int i=0;i<4;i++){if(c[i].flex)bearing(i,h);if(c[i].detached?!c[i].left_parent:c[i].folded || !c[i].tight || c[i].balance.active)arch_support(i,h);links(i,h);}
 joint_reactions(h);mounts(h);body.advance_axial(h,{1,0,0},output.inertia*output.speed);
 if(motor.im)motor.advance_axial(h,{0,0,1},crank.inertia*crank.speed);
 loose_wheels=0;
 for(int i=0;i<4;i++){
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
  if(point.y<g){Body ground;ground.set_mass(0,{});Ledger loss;impact(motor,ground,point,n,.08,.62,loss);
   separate(motor,ground,n,(g-point.y)*n.y);heat+=loss.heat+loss.deformation;}
 }
 for(auto& part:debris){
  // What has come off flies by the same law as before, with air on both faces.
  auto& b=part.b;const M turn=transpose(b.R);const V centre=vec(s.aero_pos+3*part.panel),u=turn*(wind-b.v),w=turn*b.w;V force{},moment{};
  for(const auto& p:setup->pieces)if(p.holder==part.panel && p.kind!=Piece::duct){
   const V arm=p.panel.at-centre;const auto load=free_panel(p.panel,u-cross(w,arm),AIR);force+=load.force;moment+=cross(arm,load.force)+load.moment;}
  b.impulse(b.R*(force*h),b.R*(moment*h));
  b.v+=gravity*h;b.advance(h);int surface;
  double g=terrain(road,part.b.p,surface,plate);
  if(part.b.p.y<g+.04){Body ground;ground.set_mass(0,{});Ledger loss;
   V n=plate?V{0,1,0}:surface_normal(road,part.b.p);impact(part.b,ground,part.b.p-n*.04,n,.16,.65,loss);
   separate(part.b,ground,n,(g+.04-part.b.p.y)*n.y);}
 }
 if(fuel_accounted-fuel>.05)mass_update();
 acceleration=(body.v-initial)/h;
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
void Car::settle(){
 double start_fuel=fuel;auto water=coolant,lube=oil,metal=block;
 aligning=true;for(int k=0;k<7999;k++)tick(.0005,true);
 for(auto& j:joints)j.clear_loads();
 tick(.0005,true);aligning=false;
 for(auto& t:c){t.lagx=0;t.lagy=0;t.stop_load=t.kerb_load=0;}
 fuel=start_fuel;coolant=water;oil=lube;block=metal;thermal_tick=0;burn=0;heat=0;
 for(auto& j:joints){j.peak=0;j.slip=0;}
}
void Car::place(Road r,double offset,double speed){
 // Before departure the brake sees the warm inner barrel through part of its solid angle.
 for(auto& t:c)t.disc.temperature=enclosure_equilibrium(t.core.temperature,293.15,.20,.78,16.);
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
 output.speed=c[2].spin.speed;crank.speed=std::max(s.idle[0]*rpm_unit,output.speed*s.ratio[gear]*s.final[0]);
 acceleration={};
}
bool Car::respec(std::shared_ptr<const Build> b,unsigned replaced,unsigned links){
 Car fresh(b);fresh.rack=rack;fresh.individual_mounts=individual_mounts &&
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
 for(int j=0;j<nj;j++)fresh.joints[j]=joints[j];
 for(int l=0;l<20;l++)if(c[l/5].fractured[l%5] && !fresh.c[l/5].fractured[l%5]){
  auto& j=fresh.joints[J_link_out+l];j.broken=j.strength<=0 || j.factor<=0;
 }
 for(int i=0;i<4;i++)if(setup->s.wheel_mass[i]!=b->s.wheel_mass[i])fresh.joints[J_wheel+i].broken=b->s.wheel_mass[i]<=0;
 fresh.input[0]=std::abs(b->s.rack_per_rad[0])>1e-12?(rack-b->s.rack_offset[0])/b->s.rack_per_rad[0]:0;
 fresh.prepare_links();if(!fresh.fit())return false;fresh.settle();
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
  }else t.disc.temperature=293.15;
  if(!(replaced&(256u<<i)) && b->s.pad_depth[i]==setup->s.pad_depth[i])t.pad_wear=c[i].pad_wear;
  if(t.detached && c[i].detached){t.loose=c[i].loose;t.left_parent=c[i].left_parent;
   t.loose_station=c[i].loose_station;t.loose_seeded=c[i].loose_seeded;}
  if(same_tread){t.dirt=c[i].dirt;t.wear=c[i].wear;t.flat=c[i].flat;t.flat_phase=c[i].flat_phase;std::copy_n(c[i].flats,24,t.flats);
   if(b->s.tyre_burst[i]==setup->s.tyre_burst[i])t.burst=c[i].burst;}
  t.pressure=t.burst?(same_tread && c[i].burst?c[i].pressure:0):sealed_gauge_pressure(b->s.tyre_pressure[i],t.gas.temperature);
 }
 for(auto& piece:fresh.debris){
  auto old=std::find_if(debris.begin(),debris.end(),[&](const Debris& d){return piece.panel==d.panel;});
  if(old!=debris.end())piece=*old;else move(piece.b);
 }
 if(!fresh.motor_supported() && fresh.motor.mass==motor.mass){fresh.motor=motor;fresh.motor_path=motor_path;}
 if(b->s.fuel[0]==setup->s.fuel[0]){fresh.fuel=fuel;fresh.mass_update();}
 if(b->s.engine_health[0]==setup->s.engine_health[0])fresh.health=health;
 fresh.hands=hands;fresh.feel=feel;fresh.gas=gas;fresh.brake=brake;fresh.clutch=clutch;fresh.traction=traction;fresh.boost=boost;
 fresh.induction=induction;fresh.shift_duration=shift_duration;fresh.shift_from_speed=shift_from_speed;
 fresh.shift_start_clutch=shift_start_clutch;fresh.downshift=downshift;fresh.next_gear=std::clamp(next_gear,0,int(b->s.gears[0]));
 fresh.shift=shift;fresh.hold=hold;fresh.id=id;fresh.road=road;fresh.gear=std::min(gear,int(b->s.gears[0]));fresh.output.speed=output.speed;
 if(b->s.coolant_mass[0]==setup->s.coolant_mass[0]){fresh.core_opening=alive(*this,J_cooler)?core_opening:0;fresh.water_lost=water_lost;fresh.coolant.capacity=coolant.capacity;}
 if(b->s.engine_health[0]==setup->s.engine_health[0]){std::copy(gasket_gap,gasket_gap+2,fresh.gasket_gap);
  std::copy(valve_bent,valve_bent+8,fresh.valve_bent);std::copy(valve_burnt,valve_burnt+8,fresh.valve_burnt);
  std::copy(ring_scored,ring_scored+8,fresh.ring_scored);std::copy(rod_failed,rod_failed+8,fresh.rod_failed);std::copy(bearing_worn,bearing_worn+13,fresh.bearing_worn);}
 if(b->s.oil_mass[0]==setup->s.oil_mass[0]){fresh.oil_lost=oil_lost;fresh.oil_dry=oil_dry;fresh.oil.capacity=oil.capacity;fresh.leaking=leaking;}
 if(b->s.gears[0]==setup->s.gears[0]){fresh.gear_oil_lost=gear_oil_lost;fresh.gears_scuffed=gears_scuffed;}
 for(int i=0;i<4;i++){fresh.line_air[i]=b->s.brake_air[i];if(b->s.brake_air[i]==setup->s.brake_air[i]){fresh.line_lost[i]=line_lost[i];if(leaking)fresh.line_air[i]=line_air[i];}}
 fresh.crank.speed=crank.speed;fresh.coolant.temperature=coolant.temperature;fresh.oil.temperature=oil.temperature;fresh.block.temperature=block.temperature;
 std::copy(input,input+8,fresh.input);std::copy(damage,damage+8,fresh.damage);fresh.dented=dented;
 std::copy(crush,crush+8,fresh.crush);std::copy(residual,residual+8,fresh.residual);std::copy(dent,dent+8,fresh.dent);
 std::copy_n(door_set,2,fresh.door_set);std::memcpy(fresh.plastic,plastic,sizeof plastic);fresh.shell_elastic=shell_elastic;fresh.rail_elastic=rail_elastic;fresh.rail_work=rail_work;fresh.heat=heat;*this=std::move(fresh);return true;
}
// Something came loose while the car drives. Takes over what a screw can change without touching any motion: the engine map, clutch, cooling, brakes,
// electronics, seals, rod lengths and air forces. Masses and hard points stay as they are.
bool Car::adjust(const double* p){
 Spec next=setup->s,given;std::memcpy(&given,p,sizeof given);
#define TAKE(name) std::memcpy(next.name,given.name,sizeof next.name);
 TAKE(torque_nm) TAKE(boost_max) TAKE(boost_time) TAKE(engine_friction) TAKE(limiter) TAKE(mixture) TAKE(throttle_time) TAKE(cool_area) TAKE(oil_area)
 TAKE(intercooler) TAKE(intercooler_effectiveness) TAKE(engine_health) TAKE(compression_ratio) TAKE(clutch_torque) TAKE(shift_up_time) TAKE(shift_down_time) TAKE(drive_efficiency)
 TAKE(pedal_force) TAKE(pedal_ratio) TAKE(balance_bar) TAKE(piston_area) TAKE(duct_flow) TAKE(brake_air) TAKE(rack_rate) TAKE(steer_assist) TAKE(steer_stiffness) TAKE(tyre_pressure)
 TAKE(valve_hit_rpm) TAKE(valve_burn) TAKE(ring_scuff) TAKE(rod_open_rpm) TAKE(rod_break_rpm) TAKE(bearing_wear) TAKE(seal_n) TAKE(seals)
 TAKE(air_n) TAKE(air) TAKE(link_len)
 // The driver may have switched these off. Only a failure takes them away.
 if(given.abs_on[0]==0)next.abs_on[0]=0;
 if(given.tc_on[0]==0)next.tc_on[0]=0;
 if(given.esc_gain[0]==0)next.esc_gain[0]=0;
#undef TAKE
 const double before=setup->s.engine_health[0];
 setup=std::make_shared<const Build>(next);
 if(next.engine_health[0]<before)health*=before>0?next.engine_health[0]/before:0;
 for(auto& t:c)t.block.remaining=0;
 aero_age=0;return true;
}
void Car::refit(int i){
 auto& t=c[i];auto& a=setup->c[i];
 t.b.redistribute(a.mass,a.inertia,a.centre-t.centre);t.centre=a.centre;t.detached=t.flex=false;
 t.spin.speed=dot(t.b.v,t.b.R.z)/std::max(.1,t.radius);
}
void Car::shock(double h){
 const auto& s=setup->s;V linear=(body.v-before_v)/h,angular=(body.w-before_w)/h;
 V centre=cg,omega=(body.w+before_w)*.5;
 for(int i=0;i<int(clip(s.aero_n[0],0,16));i++){
  int j=J_aero+int(clip(s.aero_joint[i],0,15));if(!alive(*this,j))continue;
  V arm=body.R*(vec(s.aero_pos+3*i)-centre);
  V acceleration=linear+cross(angular,arm)+cross(omega,cross(omega,arm));
  // Only the force required to accelerate this attached part crosses its mounting.
  V load=surface_basis*surface_force[i]-(acceleration-V{0,-G,0})*s.aero_mass[i];
  if(i==setup->door_slot[0])load+=door_force[0];
  if(i==setup->door_slot[1])load+=door_force[1];
  if(!panel_reaction(i,transpose(body.R)*load) && s.aero_mass[i]>0){
   std::size_t before=debris.size();detach_panel(i);if(before==debris.size())continue;
   V release=load*(h*std::max(0.,1-joints[j].strength/std::max(1e-12,norm(load))));
   auto& part=debris.back().b;part.impulse(release,{});body.at(-release,part.p-body.p);}
 }
}
void Car::detach_panel(int i){
 for(auto& part:debris)if(part.panel==i)return;
 double m=setup->s.aero_mass[i];if(m<=0 || m>body.mass*.5)return;
 V pos=vec(setup->s.aero_pos+3*i);Body panel;panel.q=body.q;
 M inertia=diag({m*.03,m*.20,m*.20});panel.set_mass(m,inertia);
 panel.p=body.point(pos-cg);panel.v=body.velocity(panel.p-body.p);
 panel.L=panel.R*(inertia*(transpose(panel.R)*body.w));panel.sync();
 debris.push_back({panel,i});mass_update();
}
void Car::mass_update(){
 aero_age=0;
 MassProperties parts;parts.add(setup->shell_mass,setup->cg,setup->inertia);
 parts.add(fuel-setup->s.fuel[0],vec(setup->s.tank_pos),diag({}));
 for(auto& part:debris){double m=part.b.mass;
  parts.add(-m,vec(setup->s.aero_pos+3*part.panel),diag({-m*.03,-m*.20,-m*.20}));}
 V next=parts.centre();body.redistribute(parts.mass,parts.central(),next-cg);cg=next;fuel_accounted=fuel;
}
