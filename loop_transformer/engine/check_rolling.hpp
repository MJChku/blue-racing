// Native contact fixtures with prescribed initial orientation and rotor speed.
static void free_remote(const Spec& s){
 double data[5*160]{};for(int i=0;i<160;i++){data[5*i+1]=4.*i;data[5*i+2]=i<45?12.:0.;}
 World w;w.track=std::make_shared<Track>(data,160);w.cars.emplace_back(std::make_shared<Build>(s));
 auto& c=w.cars[0];c.place(w.track->at(72),0,0);
 c.joints[J_wheel].broken=true;c.tyres(0,.0005,false,w.track.get());c.loose_wheels=1;
 auto& t=c.c[0];auto& b=t.loose;b.p={14,2,340};b.v={-3,0,0};b.L={};b.sync();
 t.loose_seeded=true;t.loose_station=340;
 c.tyres(0,.0005,false,w.track.get());near(b.p.y,2-G*.0005*.0005,1e-10,"free body ground uses its station");
 double e=b.kinetic();w.free_beams(c);near(b.kinetic(),e,0,"empty space outside band");
 b.q={};b.p={10+.08+.5*s.tyre_width[0]-.002,.61,340};b.sync();t.free_previous=b.p-b.v*.0005;
 w.free_beams(c);check(b.kinetic()<=e && b.v.x>-3,"strikes back of finite band passively");
 check(w.count==0,"detached body cannot report an impact on its owner");
}
static void rail_materials(){
 // A 4 m span, 10 kN at midspan, deflection at quarter-span per Euler–Bernoulli.
 near(10000*beam_influence(4.,1.,2.,750000.),.01222222222222222,1e-12,"off-centre rail deflection");
 near(beam_influence(4,2,1,750000),beam_influence(4,1,2,750000),0,"Maxwell reciprocity");
 // Two elastic layers in parallel against an elastic backing, both touch.
 CrushLaw insert{2e6,.02,1e6,.1,5e6,2e6,1e12},base{8e5,.1,2e6,.5,6e6,1e6,1e12};
 auto p=backed_contact(.03,.010,2e5,insert,0,base,0);
 double d=(2e5*.03+2e6*.010)/(1e6+2e5+2e6);
 near(p.soft,2e5*(.03-d),.001,"compressed casing");
 near(p.hard,2e6*(.010-d),.001,"parallel metal contact");
 near(p.soft+p.hard,1e6*d,.001,"backing in equilibrium");
 auto lip=strip_touch({.24,.99,0},{0,0,1},.35,.10,{},{1,0,0},.32,.81);
 near(lip.gap,-.05,1e-8,"diagonal lip penetration");
 near(norm(lip.normal-V{.8,.6,0}),0,.00003,"lip contact has vertical normal");
 ContactStroke stroke;near(stroke.approach(.3,15,.0005),.0075,1e-12,"fresh contact accumulates incoming motion");
 stroke.yield(.006);near(stroke.approach(.3,-3,.0005),0,1e-12,"unloading retained deformation");
}
static void loose_obstacles(const Spec& s){
 // A free casting hits the beam normally with its centre at mid-height.
 double data[5*60]{};for(int i=0;i<60;i++)data[5*i+1]=4.*i;
 World w;w.track=std::make_shared<Track>(data,60);auto build=std::make_shared<Build>(s);
 w.cars.emplace_back(build);w.cars.emplace_back(build);Car& owner=w.cars[0];auto& target=w.cars[1];
 owner.strewing=true;owner.place(w.track->at(72),0,0);target.place(w.track->at(120),0,0);
 for(int i=0;i<4;i++)owner.joints[J_engine_mount+i].broken=true;
 auto& motor=owner.motor;motor.p={9.725,.56,72};motor.v={10,0,0};motor.L={};motor.sync();
 // Its walls break at 250 kN: it is braked by that at most, over the way m v^2 / 2 F and the time m v / F, and what is crushed gives next to nothing back.
 {const double h=w.clock.step,F=250e3,m=motor.mass,way=.5*m*100/F,time=m*10/F;double hardest=0,deepest=motor.p.x,stood=0;
  for(int i=0;i<int(3*time/h);i++){const double was=motor.v.x;w.loose_contacts(owner);hardest=std::max(hardest,(was-motor.v.x)/h*m);if(motor.v.x>0)stood=(i+1)*h;motor.p=motor.p+motor.v*h;deepest=std::max(deepest,motor.p.x);}
  std::printf("casting on the band: %.0f kN, crushed %.0f mm of %.0f in %.1f ms of %.1f, then %.2f m/s\n",hardest*1e-3,(deepest-9.725)*1e3,way*1e3,stood*1e3,time*1e3,motor.v.x);
  check(hardest<F*1.001,"a casting pushes no harder than its walls bear");near(deepest-9.725,way,.15*way,"crushed way of a casting");near(stood,time,.15*time,"time that a casting takes to stop");check(motor.v.x<=0 && motor.v.x>-1.2,"it hardly springs back");}
 std::fill_n(owner.motor_touch,3,ContactRegion{});std::fill_n(owner.motor_set,3,0.);
 motor.p={9.725,1.3,72};motor.v={10,0,0};w.loose_contacts(owner);
 near(motor.v.x,10,0,"casting clears upper edge");
 // Strike a different car at its side with a detached panel. The collision
 // must conserve the combined momentum and dissipate kinetic energy.
 motor.p={0,2,82};auto box=target.hull();V centre=target.body.point(box.centre);
 Body panel;panel.set_mass(15,diag({.45,3,3}));panel.p=centre+target.body.R.x*(box.half.x+.705);
 panel.v=target.body.R.x*(-12);owner.debris.push_back({panel,0,{},{.45,3,3},{.71,.04,.30}});
 ImpactGroup before;target.collect(before);V p0=before.combined.v*before.combined.mass+panel.v*panel.mass;
 double e0=before.combined.kinetic()+panel.kinetic();w.loose_contacts(owner);
 ImpactGroup after;target.collect(after);auto& free=owner.debris[0].b;
 near(norm(after.combined.v*after.combined.mass+free.v*free.mass-p0),0,1e-8,"free panel and chassis conserve momentum");
 check(free.v.x>panel.v.x && target.body.v.x<0,"both bodies respond to free panel");
 near(e0-after.combined.kinetic()-free.kinetic(),target.heat,1e-6,"free impact losses enter ledger");
 check(owner.debris[0].path.left_parent,"clear of parent before future self contact");
}
struct RailSequence {
 double first=-1,skin=-1,metal=-1,front_hub=-1;V point{};
 void sample(const Car& c,double t,const double* events,int rows){
  for(int i=0;i<rows && first<0;i++)if(events[7*i+1]==-1){
   first=t;point=transpose(c.body.R)*(vec(events+7*i+4)-c.origin());}
  if(first<0)return;
  if(skin<0 && c.crush[0]+c.crush[4]>.01)skin=t;
  if(metal<0 && c.c[0].rim_set>.0001){
   metal=t;check(c.c[1].rim_set==0,"far rim clear at initial lip yield");}
  if(front_hub<0 && c.joints[J_hub].broken)front_hub=t;
 }
 void check_end(const Car& c,const Spec& s)const{
  // A rail at 25 degrees meets the point of the outline that lies farthest out in its direction.
  double far=-1e9;V corner{};for(int i=0;i<15;i++){const double x=s.outline[2*i],z=s.outline[2*i+1],d=x*std::cos(25*rad)+z*std::sin(25*rad);if(d>far){far=d;corner={x,0,z};}}
  check(first>=0 && std::abs(point.z-corner.z)<.12 && std::abs(point.x-corner.x)<.06,"first rail contact at left front shoulder");
  check(skin>=first && metal>=first,"skin and rim both deform");
  check(front_hub<0 || front_hub>=metal,"rim yields before bearing separation");
  check(c.c[0].rim_set>.0001,"struck metal retains set");
  std::printf("first contact z %.3f m; skin / flange / hub %.2f / %.2f / %.2f ms; rim %.1f mm\n",
              point.z,1000*(skin-first),1000*(metal-first),front_hub<0?-1.:1000*(front_hub-first),1000*c.c[0].rim_set);
 }
};
static void rotating_contacts(const Spec& spec){
 rail_materials();
 World w;auto build=std::make_shared<Build>(spec);w.cars.emplace_back(build);w.cars.emplace_back(build);
 auto& a=w.cars[0];auto& b=w.cars[1];b.id=1;
 double R=spec.tyre_radius[0];V axis{1,0,0};
 for(auto* car:{&a,&b})for(int i=0;i<4;i++){
  auto& t=car->c[i];t.b.q=conj(build->c[i].face);t.b.sync();
  V target{100.+10*i+200*car->id,0,0};
  if(i==0)target={0,.5,car->id*(2*R-.008)};
  t.b.p+=target-car->hub(i);t.b.v={};t.spin.speed=0;
 }
 // Bring the two shoulders together. Spin alone supplies no normal preload.
 a.c[0].b.v.z=1;b.c[0].b.v.z=-1;
 a.c[0].spin.speed=55;
 auto linear=[&](){return a.c[0].b.v*a.c[0].b.mass+b.c[0].b.v*b.c[0].b.mass;};
 auto angular=[&](){V total{};for(auto* car:{&a,&b}){
  auto& t=car->c[0];total+=t.b.L+cross(t.b.p,t.b.v*t.b.mass)+axis*(t.spin.inertia*t.spin.speed);
 }return total;};
 auto tread_energy=[&](){
  double e=0;for(auto* car:{&a,&b}){auto& t=car->c[0];e+=t.b.kinetic()+t.spin.energy()+car->heat;}
  for(const auto& patch:w.tread_contacts)e+=patch.region.stored;
  return e;
 };
 double energy=tread_energy();V H=angular();w.wheel_pairs(a,b);
 near(tread_energy(),energy,1e-10,"work and stored strain of two contacting treads");
 near(norm(linear()),0,1e-12,"paired rim linear impulse");near(norm(angular()-H),0,2e-12,"paired rim angular impulse");
 check(a.c[0].b.v.y>0 && b.c[0].b.v.y<0 && a.c[0].spin.speed<55,"interlocked rising tread");
 double n=a.c[0].b.mass*(1-a.c[0].b.v.z),lift=a.c[0].b.mass*a.c[0].b.v.y;
 near(lift,.70*n,1e-10,"saturated tread contact shear");
 double events[7];check(world_events(&w,events,1)==1 && events[1]==1,"paired contact event");
 w.release_treads();w.release_treads();
 near(tread_energy(),energy,1e-10,"separating treads release their last stored energy");
 // A single exposed shoulder strikes the beam while the shell clears it.
 double stations[]={0,0,0,0,0,0,4,0,0,0,0,8,0,0,0,0,12,0,0,0};
 w.track=std::make_shared<Track>(stations,4);a.road=w.track->at(4);a.road.y=9.2;
 V normal=a.road.left;auto& t=a.c[0];double width=spec.tyre_width[0];
 V hub=a.road.p-normal*(10-width*.5+.005);hub.y=.50;
 t.b.p+=hub-a.hub(0);t.b.v=normal*(-3);V initial=t.b.v;
 // All other corners stay inside the beam.
 for(int i=1;i<4;i++)a.c[i].b.p+=a.road.p+V{0,.50,0}-a.hub(i);
 V shell=a.body.v;w.wheel_beam(a,normal,{});double impulse=dot(t.b.v-initial,normal)*t.b.mass;
 check(impulse>0 && norm(a.body.v-shell)==0,"rail first loads upright");check(world_events(&w,events,1)==1 && events[1]==-1,"beam contact event");
 near(events[3],impulse,1e-10,"rail impulse");
 std::printf("interlocked pair normal/up %.4f / %.4f Ns; exposed shoulder/rail %.4f Ns\n",n,lift,impulse);
}
static void sliding_shell(Spec s,double angle){
 s.aero_n[0]=s.air_n[0]=0;
 // This fixture measures the steel shell's sliding coefficient. Its sill
 // must touch first, including when a pneumatic sidewall protrudes at 90°.
 for(int i=0;i<4;i++){
  double outside=std::abs(s.wheel_pos[3*i])+std::abs(s.wheel_offset[i])+.5*s.tyre_width[i]+.035;
  s.hull[0]=std::min(s.hull[0],-outside);s.hull[3]=std::max(s.hull[3],outside);
 }
 World w;w.track=std::make_shared<Track>(nullptr,0);w.cars.emplace_back(std::make_shared<Build>(s));
 auto& c=w.cars[0];check(c.fit(),"slide geometry");c.settle();c.place(w.track->at(0),0,0);
 Q flip=rotation({0,0,1},angle);M R=basis(flip);
 auto orient=[&](Body& b){b.p=R*b.p;b.q=flip*b.q;b.L={};b.sync();b.v={};};
 orient(c.body);orient(c.motor);for(auto& t:c.c)orient(t.b);
 double shift=-support(c.hull(),c.body,{0,-1,0}).y+.003;
 c.body.p.y+=shift;c.motor.p.y+=shift;for(auto& t:c.c)t.b.p.y+=shift;
 world_step(&w,.65);double start=c.body.p.z;
 c.body.v.z=12;c.motor.v.z=12;for(auto& t:c.c)t.b.v.z=12;
 world_step(&w,.04);double rows[56];int count=world_scrapes(&w,rows,8);
 check(count>=2,"sustained body scrape reaches effects");double normal=0;
 for(int i=0;i<count;i++){auto r=rows+7*i;
  check(std::abs(r[3])<.025 && r[5]>11 && r[6]>0,"scrape location, sliding speed and force");
  normal+=r[6];}
 for(int i=0;i<90 && c.body.v.z>.1;i++)world_step(&w,.04);
 double travel=c.body.p.z-start,expected=12.*12/(2*.57*G);
 std::printf("%.0f degree slide from 12 m/s: %.3f m; %.1f kN peak sampled support\n",angle/rad,travel,normal/1000);
 near(travel,expected,.10*expected,"dry shell stopping distance");
 check(std::abs(c.body.v.z)<.15,"dry shell comes to rest");
}
