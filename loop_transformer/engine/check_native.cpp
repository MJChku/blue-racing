#include "internal.hpp"
#include "../physics/system.hpp"
#include <cstdio>
#include <cstdlib>
#include <fstream>
static void check(bool ok,const char* name){if(!ok){std::fprintf(stderr,"failed %s\n",name);std::exit(1);}}
static void near(double a,double b,double t,const char* name){check(std::abs(a-b)<=t,name);}
static Body body(double m,V I){Body b;b.set_mass(m,diag(I));return b;}
static void review(const Spec& s){
 BrushPatch patch{.2,1e6,1000,1,1};
 near(brush_patch(patch,{1,10,0,0}).force_x,-1000,1e-10,"1 circular limit");
 auto d=brush_patch(patch,{1,10,10,0});near(std::atan2(-d.force_y,-d.force_x),pi/4,1e-12,"2 shear direction");
 V arm=circular_contact({0,1,0},{std::cos(pi/6),.5,0},.3);
 near(arm.y,-.259807621135,1e-12,"3 contact height");near(cross(arm,{0,1000,0}).z,150,1e-12,"3 moment");
 near(braking_slip(-10,0),-1,0,"4 reverse lock");near(braking_slip(10,0),-1,0,"4 forward lock");
 Body base=body(0,{}),block=body(1,{1,1,1});block.v={2,-1,0};Ledger l;
 double e=block.kinetic();impact(block,base,{1,-1,0},{0,1,0},0,1,l);
 near(block.velocity({1,-1,0}).y,0,1e-12,"5 contact speed");near(block.kinetic()+l.balance(),e,1e-12,"5 energy");
 V n{0,std::cos(pi/6),-.5};Body sphere=body(1,{1,1,1});sphere.v=n*(-100);
 near(impact(sphere,base,sphere.p-n*.3,n,0,0,l).impulse*n.z,-50,1e-12,"6 slope impulse");
 Body pair=body(40,{1,1,2});pair.L={0,0,20};pair.sync();Body part=body(20,{.5,.5,.8});
 part.p={.1,0,0};part.v=pair.velocity(part.p);part.L={0,0,8};part.sync();
 pair.redistribute(20,diag({.5,.5,.8}),{-.1,0,0});Ledger sum;sum.observe(pair);sum.observe(part);
 near(pair.v.y,-1,0,"7 residual velocity");near(norm(sum.momentum),0,0,"7 linear");near(sum.angular.z,20,1e-12,"7 angular");
 Body carrier=body(1,{1,1,1});Rotor rotor{1,10,0};double heat=axial_friction(carrier,rotor,{1,0,0},1000);
 near(heat,25,1e-12,"8 heat");near(carrier.w.x,5,1e-12,"8 lock");near(carrier.kinetic()+rotor.energy()+heat,50,1e-12,"8 total");
 near(sliding_power({100,-100,0},{1,1,0}),0,0,"9 signed power");
 Body motor=body(1,{1,1,1});Rotor crank{1,0,0};internal_drive(motor,crank,{0,0,1},100*.0005);
 near(motor.L.z,-.05,1e-15,"10 motor reaction");near(crank.speed+motor.L.z,0,1e-15,"10 momentum");
 Rotor a{1,10,0},b{1,-10,0};double j=couple(a,b,1,100,l);transmission_loss(b,j,.9);
 near(b.energy(),0,0,"11 loss at rest");near(differential_bias(false,20-10,35,75),0,0,"12 open connection");
 near(charge_limit(1e-5,1e-6,1)*44e6,44,1e-12,"13 fuel bound");
 Car car(std::make_shared<Build>(s));double stat,sliding;
 for(double slip:{3.,8.,15.,30.}){
  car.setup->c[0].rubber.coefficients(slip,343.15,215000.,stat,sliding);
  check(sliding>.75*stat && sliding<.90*stat,"warm sliding friction drop");}
 double m=car.body.mass;car.fuel-=10;car.mass_update();
 near((m-car.body.mass)*G,98.1,1e-10,"14 tank weight");
 System sys;sys.gravity={};sys.bodies={body(1,{1,1,1}),body(1,{1,1,1})};
 sys.bodies[0].p.y=-.5;sys.bodies[1].p.y=.5;sys.bodies[1].v.x=10;
 Thread fast{.001,.01,.1,.01,.1,1e6,1e6,2e6};sys.threaded={{0,1,{0,1,0},fast,20000}};
 double H=sys.audit().angular.z;sys.step(.0005);
 near(sys.bodies[0].v.x,1,1e-12,"15 friction impulse");near(sys.audit().angular.z,H,1e-12,"15 clamp moments");
 GasProperties air{287,1.4},he{2077,5./3};Reservoir x{gas_volume(.01,1e5,300,air),air},y{gas_volume(.01,2e5,300,he),he};
 double old=y.state.mass;transfer(x,y,.0001,1,.0001);near((y.state.mass-old)/.0001,-.018393,1e-6,"16 upstream gas");
 double pressure=force_pressure(500,.0001),bulk=mixture_bulk_modulus(1.5e9,.01,pressure+101325,1.4);
 near(pressure,5e6,0,"17 master reaction");check(pressure/bulk>pressure/1.5e9,"17 piston stroke");
 near(dynamic_pressure(1.2,20-wake_deficit(0,.54,1.8,9,.1)),240,0,"18 stationary wake");
 near(effective_rate(1e5,1,.5)*.001,50,1e-12,"19 spring attachment");
}
static void patch_quadrants(){
 Body target=body(1,{1,1,1}),other=target;
 Box face{{},{1,1,1}},offset{{.25,-.5,2},{.5,1,1}};
 // Clipped footprint [-.25,.75] x [-1,.5] has width share 3:1 and height share 2:1.
 auto f=footprint(face,target,offset,other,{0,0,1},4);
 near(f.coverage,.375,1e-12,"loaded face area");
 near(f.area[0],.5,1e-12,"lower left area");near(f.area[1],1./6,1e-12,"lower right area");
 near(f.area[4],.25,1e-12,"upper left area");near(f.area[5],1./12,1e-12,"upper right area");
}
static void receding_patch(const Spec& s){
 World w;auto build=std::make_shared<Build>(s);Car a(build),b(build);b.id=1;
 double span=s.hull[5]-s.hull[2]-.002;
 auto move=[span](Body& t){t.v={0,0,1};t.p.z+=span;};
 move(b.body);move(b.motor);for(auto& t:b.c)move(t.b);
 w.pair_hit(a,b,{0,0,-1},.002);
 near(norm(a.body.v)+norm(b.body.v-V{0,0,1}),0,0,"initial overlap separating");
 near(a.shell_elastic+b.shell_elastic,0,0,"initial overlap has no preload");
}
static void panel_inertia(Spec s){
 s.aero_n[0]=2;
 for(int i=0;i<2;i++){s.aero_mass[i]=i?20.:10.;s.aero_joint[i]=i;}
 Car c(std::make_shared<Build>(s));double h=.0005;
 c.before_v=c.body.v;c.body.v+=V{0,-G,100}*h;c.shock(h);
 near(c.joints[J_aero].peak,1000,1e-9,"10 kg support at 100 m/s2");
 near(c.joints[J_aero+1].peak,2000,1e-9,"20 kg support at 100 m/s2");
}
// Square plates that face ahead. Their drag area by the law: 1.128 times the area at aspect ratio 1.
constexpr double PLATE=1.128*.36;
static void plates(Spec& s,int n){
 s.aero_n[0]=s.air_n[0]=n;for(int i=0;i<n;i++){
  const double row[23]={0,double(i),0,0,0,0,0,1,0,1,0,.6,.6,0,0,0,1,0,0,0,0,1,0};
  std::copy(row,row+23,s.air+23*i);s.aero_joint[i]=i;}}
static void panel_wrench(Spec spec){
 plates(spec,2);spec.aero_mass[0]=spec.aero_mass[1]=0;
 Car c(std::make_shared<Build>(spec));
 for(int i=0;i<2;i++){const V at=c.cg+V{i?1.:-1.,0,0};put(spec.aero_pos+3*i,at);put(spec.air+23*i+2,at);}
 Car full(std::make_shared<Build>(spec)),half=full;half.joints[J_aero+1].broken=true;
 full.body.v=half.body.v={0,0,30};double h=.0005,F=.5*1.2*900*PLATE;
 full.aero(h);half.aero(h);
 near((30-full.body.v.z)*full.body.mass/h,2*F,1e-8,"paired panel drag");
 near(norm(full.body.L),0,1e-13,"paired moments cancel");
 near(half.body.L.y,-F*h,1e-13,"single panel yaw impulse");
}
static void sampled_wrench(const Spec& spec){
 auto build=std::make_shared<Build>(spec);Car full(build),sampled(build);double h=.0005;
 for(int i=0;i<120;i++){
  V v{0,0,35+.018*i+(i>=60?25:0)};
  full.body.v=sampled.body.v=v;full.body.w=sampled.body.w={0,.12,0};
  full.body.L=sampled.body.L={};full.aero(h);sampled.aero_step(h);
  double F=norm(full.body.v-v);
  near(norm(sampled.body.v-full.body.v),0,.006*F,"sampled pressure force");
  near(norm(sampled.body.L-full.body.L),0,.006*norm(full.body.L),"sampled pressure moment");
  if(i==60)near(norm(sampled.body.v-full.body.v),0,1e-12,"abrupt flow resampled");
 }
}
static void panel_sample_changes(Spec spec){
 plates(spec,2);spec.air_n[0]=1;spec.air[1]=1;spec.aero_mass[1]=10;      // number 0 is the body itself, which cannot come loose
 Car c(std::make_shared<Build>(spec));double h=.0005;V flow{0,0,30};
 c.body.v=flow;c.aero_step(h);check(c.aero_age>0,"rigid panel held between flow samples");
 const double loose[]={1,.005,1e6,1e6};c.joint(J_aero+1,loose);
 c.joints[J_aero+1].breakaway=0;
 double previous=0;
 for(int tick=0;tick<3;tick++){
  c.body.v=flow;c.body.L={};c.body.sync();c.aero_step(h);
  double travel=-c.panel_seat[1].position.z;
  check(travel>previous && travel<loose[1],"unseated panel advances each mechanics tick");
  near(c.body.v.z-flow.z,0,1e-10,"free transverse panel transmits zero force");
  near(c.joints[J_aero+1].slip,travel,1e-7,"one sliding distance reported per tick");
  previous=travel;
 }
 const double tight[]={1,0,1e6,1e6};c.joint(J_aero+1,tight);
 c.body.v=flow;c.body.L={};c.body.sync();c.aero_step(h);
 near((flow.z-c.body.v.z)*c.body.mass/h,.5*1.2*900*PLATE,1e-8,"tightened panel carries full drag immediately");
 const double absent[]={0,0,0,0};c.joint(J_aero+1,absent);
 c.body.v=flow;c.body.L={};c.body.sync();c.aero_step(h);
 near(norm(c.body.v-flow),0,1e-9,"removed panel carries zero drag immediately");
}
static void pit_drivetrain(const Spec& spec){
 auto build=std::make_shared<Build>(spec);Car c(build);
 c.shift_duration=.16;c.shift=.06;c.shift_from_speed=410;c.shift_start_clutch=.83;
 c.gear=3;c.next_gear=2;c.downshift=true;c.induction={8100,.2,.21,23000,320,.93,.001};
 check(c.respec(build),"pit service during shift");
 check(c.shift_duration==.16 && c.shift==.06 && c.shift_from_speed==410 && c.shift_start_clutch==.83 &&
       c.gear==3 && c.next_gear==2 && c.downshift,"retain clutch release and shift target");
 const auto& s=c.induction;
 check(s.omega==8100 && s.air_flow==.2 && s.exhaust_flow==.21 && s.exhaust_power==23000 &&
       s.charge_temperature==320 && s.timing==.93 && s.elapsed==.001,"retain charge and rotor histories");
}
static void thermal_wear(const Spec& spec){
 for(double T:{293.15,853.15}){
  Car c(std::make_shared<Build>(spec));auto& t=c.c[0];
  t.b.p.y+=5;t.spin.speed=100;t.disc.temperature=T;c.brake=.5;
  double before=t.spin.energy()+t.b.kinetic(),h=.0005;
  c.tyres(0,h,true);
  double energy=before-t.spin.energy()-t.b.kinetic();
  check(t.load==0 && energy>0,"isolated axial friction");
  // Test Archard from the measured kinetic-energy loss and the two swept faces.
  double mu=sample(spec.pad_temp,spec.pad_mu,5,T-273.15);
  double scale=1+std::pow(std::max(0.,(T-623.15)/180),2);
  near(t.pad_wear,3e-5*scale*energy/(mu*3e8*2.8*spec.piston_area[0]),1e-14,"pad recession");
  scale=1+std::pow(std::max(0.,(T-773.15)/200),2);
  near(t.disc_wear,8e-5*scale*energy/(mu*2e9*4*pi*spec.pad_radius[0]*.052),1e-15,"disc recession");
 }
 // Unfuelled free crank, same speed, open and closed throttle. The incremental loop is Δp V per cycle.
 Spec bench=spec;bench.tc_on[0]=0;
 Car open(std::make_shared<Build>(bench)),closed=open;
 for(auto c:{&open,&closed}){c->fuel=0;c->joints[J_gearbox].broken=true;c->crank.speed=4000*rpm_unit;}
 open.gas=1;open.input[1]=1;open.drivetrain(.0005);closed.drivetrain(.0005);
 near((open.crank.speed-closed.crank.speed)*open.crank.inertia/.0005,76325*.004/(4*pi),1e-7,"overrun pressure work");
 Spec high=spec;double rpm=7000,loss=200000*.0038/(4*pi);
 high.engine_friction[0]=loss;high.engine_friction[1]=high.engine_friction[2]=0;
 Car c(std::make_shared<Build>(high));c.crank.speed=rpm*rpm_unit;c.drivetrain(.0005);
 near(c.oil_input,.44*200000*.0038*rpm/120.,1e-8,"two bar FMEP gallery heat");
}
static void track_polynomial(){
 const double data[]={0,0,1,0,0, 3,2,3,0,0, 5,6,2,0,0, 1,8,1,0,0};
 Track track(data,4);const auto& a=track.stations[1];const auto& b=track.stations[2];
 for(double t:{.125,.5,.875}){
  double t2=t*t,t3=t2*t;V p=a.p*(2*t3-3*t2+1)+b.p*(3*t2-2*t3)+
                             a.t*(a.d*(t3-2*t2+t))+b.t*(a.d*(t3-t2));
  p.y=a.p.y+t*(b.p.y-a.p.y);auto r=track.at(4+4*t);
  near(norm(r.p-p),0,2e-14,"Hermite polynomial equals endpoint basis");
  near(norm(r.normal),1,2e-15,"profile unit normal");
 }
}
static void patch_samples(){
 double stations[]={0,0,0,.012,0,0,4,.08,.012,0,0,8,-.2,.012,0,0,12,.15,.012,0};
 Track grade(stations,4);Road level;level.bend=.012;level.slope=.04;level.normal=unit(V{0,1,-.04});
 for(Road road:{level,grade.at(5.2)})for(double x:{-6.85,-5.7,-.03,.02,2.,6.05})for(double z:{.13,4.,7.99,174.32,9001.23}){
  V p{x,0,z},dx{.103,0,.02},dz{-.011,0,.075};double expected=0;int type=0,surface=0;
  for(int i:{-1,1})for(int j:{-1,1}){int f;expected+=.25*terrain(road,p+dx*i+dz*j,f,false);type=std::max(type,f);}
  near(patch_height(road,p,dx,dz,surface,false),expected,2e-11,"four patch samples");
  check(type==surface,"edge classification");
 }
}
static void floor_scuff(const Spec& spec){
 World w;Car c(std::make_shared<Build>(spec));
 V point=c.body.point({.8,-.4,1.3});c.body.v={0,5,30};
 V p=c.body.p,v=c.body.v,m=c.motor.p;
 w.floor_hit(c,0,point,{0,1,0},.002);
 near(norm(c.body.p-p)+norm(c.body.v-v)+norm(c.motor.p-m),0,0,"separating sill scuff");
 c.body.v.y=-2;w.floor_hit(c,0,point,{0,1,0},.002);
 check(c.body.v.y> -2 && norm(c.body.p-p)==0 && norm(c.motor.p-m)==0,"loaded sill applies impulse only");
 auto& t=c.c[0];t.locked=true;c.joints[J_wheel].strength=1.;t.b.p.y-=.02;
 c.tyres(0,.0005,true);
 check(c.joints[J_wheel].broken && !t.locked,"fracture releases rotor hold");
}
static void flight(const Spec& spec){
 std::array<double,sizeof(Spec)/sizeof(double)> s;std::memcpy(s.data(),&spec,sizeof spec);
 std::unique_ptr<World,decltype(&world_free)> w(world_new(nullptr,0,.0005),world_free);
 check(bool(w)&&car_add(w.get(),s.data(),0,0,0)==0,"spawn");auto& c=w->cars[0];
 Q flip=rotation({0,0,1},pi-.15);M R=basis(flip);
 auto lift=[&](Body& b){b.p=R*b.p+V{0,4,0};b.q=flip*b.q;b.L={};b.sync();b.v={};};
 lift(c.body);lift(c.motor);for(auto& t:c.c)lift(t.b);
 world_step(w.get(),.2);State state{};c.state(state,.2);
 check(state.on_roof[0] && state.load[0]==0,"inverted flight");double momentum=c.body.mass*c.body.v.y+c.motor.mass*c.motor.v.y,mass=c.body.mass+c.motor.mass;
 for(auto& t:c.c){momentum+=t.b.mass*t.b.v.y;mass+=t.b.mass;}near(momentum/mass,-9.81*.2,.001,"free fall");
 // Resolve the roof event against the same deformed geometry used by the solver.
 bool landed=false;
 for(int k=0;k<8000;k++){
  w->step(.0005);double e[56];int n=world_events(w.get(),e,8);
  for(int j=0;j<n && !landed;j++)if(e[7*j+1]==-2 && e[7*j+3]>0){
   V point=vec(e+7*j+4);auto box=c.hull();double distance=1e6;
   for(int z=4;z<8;z++){V v{(z&1?-1.:1.)*box.half.x,box.half.y,(z&2?-1.:1.)*box.half.z};
    distance=std::min(distance,norm(point-c.body.point(box.centre+v+c.dent[z])));}
   landed=distance<.008;
  }
 }
 check(landed,"ground impulse at deformed roof");
 check(c.body.p.y>.1 && c.body.p.y<1.4,"roof support");
 check(norm(c.body.v)<.2,"roof impact and rest");
 World* copy=world_copy(w.get());world_assign(copy,w.get());world_free(copy);
}
#include "check_rolling.hpp"
static void mounting_reactions(const Spec& spec){
 Car c(std::make_shared<Build>(spec));
 auto& cal=c.joints[J_caliper];double r=spec.pad_radius[0];
 c.c[0].spin.inertia=2;c.c[0].spin.speed=20;
 Body fixed;fixed.set_mass(0,{});
 near(c.caliper_capacity(0,fixed,{1,0,0},250,.001),250,0,"seated bracket transmits pad torque");
 near(cal.shear_max(),250/r,1e-8,"torque divided by pad radius");
 near(cal.axial_max,0,0,"pad tangential reaction");
 cal.play=.00034;cal.breakaway=0;double speed=c.c[0].spin.speed*r;
 near(c.caliper_capacity(0,fixed,{1,0,0},250,.001),250*(1-.00034/(speed*.001)),1e-9,"pad takes up 0.34 mm");
 near(cal.slip,.00034,1e-12,"pad transverse travel");
 // A separating reaction does not spend transverse clearance.
 auto& head=c.joints[J_head];head.preload=1e7;double peak_pressure=5101325.;
 near(c.head_seal(peak_pressure,.004,30,.0005),1,0,"clamped combustion seal");
 near(head.axial_max,5e6*pi*.043*.043,1e-8,"projected peak firing force");
 near(head.shear_max()+head.slip,0,0,"pure firing tension has no transverse slip");
 head.factor=.1;head.preload=1000.;double water_before=c.water_lost;
 check(c.head_seal(peak_pressure,.004,30,.0005)<1 && c.water_lost>water_before && c.gasket_gap[0]>0,"lifted fire ring leaks");
 c.rack_reaction={-950,0,0};c.subframe_force[0]={300,400,-400};c.joint_reactions(.001);
 near(c.joints[J_rack].shear_max(),950,0,"opposed tie reactions at rack");
 near(c.joints[J_subframe].axial_min,-400,0,"frame fore-aft compression");
 near(c.joints[J_subframe].shear_max(),500,0,"frame load in mounting plane");
 c.subframe_force[0]={0,0,250};c.joint_reactions(.001);
 near(c.joints[J_subframe].axial_max,250,0,"frame reversed tension");
 c.panel_reaction(7,{100,-300,400});
 near(c.joints[J_aero+7].axial_max,100,0,"wing post bolt axis");
 near(c.joints[J_aero+7].shear_max(),500,0,"wing post bolt plane");
}
#include "check_drive.hpp"
static void lost_spring_support(const Spec& s){
 Car c(std::make_shared<Build>(s));
 // Isolate the spring/damper path from the blade on the other lower arm.
 c.joints[J_arb_mount].broken=true;
 c.springs(.0005);
 check(norm(c.c[0].b.v)>1e-8,"loaded lower arm transmits spring force");
 double absent[4]{};c.joint(J_link_out,absent);
 V before=c.c[0].b.v;c.springs(.0005);
 near(norm(c.c[0].b.v-before),0,0,"separated outer joint disconnects spring from upright");
 c.c[0].burst=true;c.c[0].load=0;c.c[0].radius=.69*s.tyre_radius[0];
 double unloaded=c.elastic_energy();c.c[0].radius=s.tyre_radius[0];
 near(c.elastic_energy(),unloaded,0,"collapsed airborne casing stores no radial compression");
 c.c[0].burst=false;c.c[0].b.p.y-=.02;
 Car smooth=c;auto& worn=c.c[0];
 worn.rim_radial=.006;worn.rim_phase=worn.spin.angle;
 smooth.tyres(0,.0005,true);c.tyres(0,.0005,true);
 double down=std::sqrt(1-std::pow(dot(worn.b.R*c.setup->c[0].axis,V{0,1,0}),2));
 near(smooth.c[0].compression-worn.compression,.006*down,1e-10,"metal chord changes actual ground compression");
 auto& t=c.c[0];double r=.254;t.rim_radial=.012;t.rim_phase=.31;t.spin.angle=.31;
 near(t.rim_runout(r),.012,1e-12,"flat sector depth under hub");
 t.spin.angle+=pi;near(t.rim_runout(r),0,1e-12,"intact opposite flange");
 Car pit(c.setup);pit.c[0].rim_set=.021;pit.c[0].rim_radial=.012;pit.c[0].rim_phase=.31;
 check(pit.respec(c.setup,1u),"replace left-front tyre");
 near(pit.c[0].rim_set,.021,0,"new rubber retains metal indentation");
 near(pit.c[0].rim_phase,.31,0,"new rubber retains flange phase");
 check(pit.respec(c.setup,4096u),"replace left-front rim");
 near(pit.c[0].rim_set+pit.c[0].rim_radial,0,0,"replacement restores round flange");
}
#include "check_audit.hpp"
#include "check_rubbing.hpp"
int main(int argc,char** argv){
 check(argc>=2 && argc<=4,"fixture path");Spec s;std::ifstream f(argv[1],std::ios::binary);
 check(bool(f.read(reinterpret_cast<char*>(&s),sizeof s)),"packed spec");
 Spec standard=s;double joints[nj][6]{};if(argc>=3){std::ifstream game(argv[2],std::ios::binary);
  check(bool(game.read(reinterpret_cast<char*>(&standard),sizeof standard)),"standard assembly fixture");
  check(bool(game.read(reinterpret_cast<char*>(joints),sizeof joints)),"installed joint fixture");}
 audit_inputs(s);audit_wake(s);audit_selector(s);audit_springs(s);
 if(argc==4){check(std::strcmp(argv[3],"rubbing")==0,"grid name");rubbing_grid(standard,joints,true);return 0;}
 if(argc==3){rim_sections();sliding_flank(standard);rubbing_grid(standard,joints,false);parked_beside_rail(standard);crash_alone(standard);rail_stretch(standard,joints);
  rail_bracket_balance(standard,joints,100);rail_bracket_balance(standard,joints,180);}
 bracket_rates(standard);mount_pulse(standard);reverse_drive(standard);reverse_rail(standard,argc==3?joints:nullptr);
 free_remote(s);loose_obstacles(s);rotating_contacts(s);sliding_shell(s,pi);sliding_shell(s,.5*pi);
 pit_drivetrain(s);panel_sample_changes(s);sampled_wrench(standard);patch_quadrants();receding_patch(s);panel_inertia(s);review(s);lost_spring_support(s);mounting_reactions(s);panel_wrench(s);thermal_wear(s);track_polynomial();patch_samples();floor_scuff(s);flight(s);std::puts("19 review examples and flight scenes passed");
}
