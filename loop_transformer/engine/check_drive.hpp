// Installed rates, load direction and the transmission on the assembled car.
static void bracket_rates(const Spec& spec){
 World w;w.cars.emplace_back(std::make_shared<Build>(spec));Car& car=w.cars[0];
 const double rate[]={1.4e6,6e6,4e7,0};double h=.0005;
 Spec custom=spec;std::copy(rate,rate+4,custom.mount_rate);
 put(custom.mount_pos+3,V{-0.41,.31,-.54});Car installed(std::make_shared<Build>(custom));
 for(int i=0;i<4;i++){
  near(installed.mount_k[i],rate[i],0,"packed bracket rates");
  near(norm(installed.mount_arm(i)+installed.setup->engine_pos-vec(custom.mount_pos+3*i)),0,2e-15,"packed bracket coordinates");
 }
 check(car_mount_rates(&w,0,rate)==0,"install individual brackets");
 for(V d:{V{.00002,-.00005,.00001},V{.002,.001,-.001}})for(V v:{V{-.21,.33,.12},V{.6,-.21,.23}}){
  V r=car.mount_arm(1),a=car.body.R*(car.setup->engine_pos+r-car.cg),b=car.motor.R*r;
  V n=unit(d),actual;double vn=dot(v,n),inv=mobility(car.body,a,n)+mobility(car.motor,b,n),demand;
  Joint j;double scalar=scalar_load(j,norm(d),vn,6e6,3600,inv,h,1e30,demand);
  V full=n*scalar-(v-n*vn)*1100;
  check(tight_radial(car.body,car.motor,a,b,d,v,j,6e6,3600,1100,h,actual),"ordinary bracket row reduction");
  near(norm(actual-full),0,1e-10,"vector reduction agrees with scalar row plus drag");
  j.limit=100;check(!tight_radial(car.body,car.motor,a,b,d,v,j,6e6,3600,1100,h,actual),"overload uses slip and fracture solver");
 }
 // The compact pair update must reproduce individually applied off-centre impulses.
 Body a=car.body,b=car.motor,full_a=a,full_b=b;PairImpulseBatch batch(a,b);
 for(int i=0;i<4;i++){
  V rb=car.mount_arm(i),ra=car.setup->engine_pos+rb-car.cg,p{-.04+.1*i,.31-.01*i,-.13*i};
  near(norm(batch.velocity(ra,rb)-(full_b.velocity(rb)-full_a.velocity(ra))),0,1e-13,"sequential impulse velocity");
  full_a.at(-p,ra);full_b.at(p,rb);batch.push(p,ra,rb);
 }
 batch.finish();
 near(norm(a.v-full_a.v)+norm(b.v-full_b.v)+norm(a.w-full_a.w)+norm(b.w-full_b.w)+norm(a.L-full_a.L)+norm(b.L-full_b.L),
      0,1e-13,"batched linear and angular impulses");
 double measured[4]{};
 for(int i=0;i<4;i++)for(V n:{V{0,1,0},V{1,0,0}}){
  Car c=car;for(int j=0;j<4;j++)if(j!=i)c.joints[J_engine_mount+j].broken=true;
  V r=c.mount_arm(i),arm=c.setup->engine_pos+r-c.cg;
  c.motor.p+=n*.001;
  double inv=mobility(c.motor,r,n)+mobility(c.body,arm,n);
  double expected=rate[i]*.001/(1+h*(3600+h*rate[i])*inv);
  c.mounts(h);auto& j=c.joints[J_engine_mount+i];
  near(norm(c.motor.v*c.motor.mass+c.body.v*c.body.mass),0,1e-11,"equal and opposite bracket impulses");
  near(dot(c.body.v,n)*c.body.mass/h,expected,1e-7,"isolated implicit bracket");
  if(rate[i]>0){
   near(j.axial_max,expected*n.y,1e-7,"bracket signed axial reaction");
   near(j.shear_max(),expected*n.x,1e-7,"bracket lateral reaction");}
  if(n.y)measured[i]=expected;
  if(i==0){
   Car slide=car;for(int j=1;j<4;j++)slide.joints[J_engine_mount+j].broken=true;
   auto& joint=slide.joints[J_engine_mount];joint.breakaway=900;joint.room=.002;
   slide.motor.p+=n*.001;slide.mounts(h);
   if(n.y){near(joint.slip,0,0,"no slip along bolt axis");near(joint.axial_max,expected,1e-7,"axial loading bypasses shear stop");}
   else{check(joint.slip>0,"transverse bracket slip");near(joint.shear_max(),900,1e-7,"seat slip force");
    Car stop=car;for(int j=1;j<4;j++)stop.joints[J_engine_mount+j].broken=true;auto& end=stop.joints[J_engine_mount];end.breakaway=900;end.room=.002;end.offset=.002;stop.motor.p+=n*.003;stop.mounts(h);
    check(end.shear_max()>900,"at the end of its hole the shank bears");}
  }
 }
 Spec empty=spec;empty.engine_mass[0]=0;Car shell(std::make_shared<Build>(empty));
 double before=shell.elastic_energy();shell.motor.p+=V{0,3,0};near(shell.elastic_energy(),before,0,"absent motor stores no strain energy");
 std::printf("road, race, solid and absent bracket under 1 mm (N): %.1f %.1f %.1f %.1f\n",measured[0],measured[1],measured[2],measured[3]);
}
// A prescribed acceleration step through four equal supports has a damped, closed-form response.
static void mount_pulse(Spec spec){
 double K=6e6,C=3600,A=25*G,step=.0005,T=.021;
 for(int i=0;i<4;i++){spec.mount_rate[i]=K;put(spec.mount_pos+3*i,vec(spec.engine_pos));}
 Car base(std::make_shared<Build>(spec));base.body.set_mass(0,diag({}));
 double m=base.motor.mass,omega=std::sqrt(4*K/m),alpha=2*C/m,wd=std::sqrt(omega*omega-alpha*alpha);
 double old_error=1.,coarse=0,exact=0;
 for(int n=0;n<4;n++,step*=.5){
  Car c=base;for(auto& j:c.joints){j.strength=j.limit=1e30;}
  double peak=0,error=0;
  for(int k=0;k<int(T/step);k++){
   // The base accelerates at A. Compare motor acceleration at the tick midpoint.
   double t=k*step;c.body.p=base.body.p+V{.5*A*t*t,0,0};c.body.v={A*t,0,0};
   double v=c.motor.v.x;c.mounts(step);c.motor.p+=c.motor.v*step;
   double observed=(c.motor.v.x-v)/(step*A);
   t+=.5*step;
   double predicted=1+std::exp(-alpha*t)*(-std::cos(wd*t)+alpha/wd*std::sin(wd*t));
   peak=std::max(peak,observed);exact=std::max(exact,predicted);
   error=std::max(error,std::abs(observed-predicted));
  }
  check(error<.70*old_error,"first-order convergence of mount step response");old_error=error;
  if(n==0)coarse=peak;
 }
 check(old_error<.045,"refined force matches prescribed acceleration");
 std::printf("motor acceleration / base step: %.3f at 0.5 ms; closed form %.3f\n",coarse,exact);
}
// Use the same station coordinates, parts, joint limits and free coast as loop_benchmark/rail.py.
static void install_test_joint(Car& car,int j,const double row[6]){
 car.joint(j,row);car.joints[j].preload=row[4];car.joints[j].breakaway=row[5];
}
static void parked_beside_rail(const Spec& spec){
 double track[17*5]{};for(int i=0;i<17;i++)track[i*5+1]=4.*i;
 std::unique_ptr<World> w(world_new(track,17,.0005));
 int id=car_add(w.get(),reinterpret_cast<const double*>(&spec),32,8.55,0);
 check(id>=0,"parked car geometry");
 world_step(w.get(),.025);
 check(w->cars[id].impact_window==0 && w->posts.empty(),"stationary clear wheel leaves normal grid step");
 auto& c=w->cars[id];
 for(auto& corner:c.c)corner.b.v=-c.road.left*12;
 w->contacts(c);
 check(c.impact_window>0,"moving wheel refines before rail contact");
}
static void pose_for_rail(Car& c,Q q,V offset={},V velocity={}){
 const V centre=c.body.p;M R=basis(q);
 auto move=[&](Body& b){
  b.p=centre+R*(b.p-centre)+offset;b.v=R*b.v+velocity;b.q=q*b.q;b.L=R*b.L;b.sync();
 };
 move(c.body);move(c.motor);
 for(auto& corner:c.c){move(corner.b);if(corner.flex || corner.detached)move(corner.loose);}
}
static void rail_stretch(Spec spec,const double joints[][6]){
 RailPost span{0,{}};
 // A midpoint displaced 0.65 m has two chords of 1.193 m. At 0.68 m each is 1.209 m.
 // Equal motion of the two supports translates the sheet and adds no elongation.
 double support_travel=.20,force=2*rail_post_rate*support_travel;
 span.stretch(1,.65+support_travel,force,{},10);
 check(!span.broken(),"sheet below ultimate strain on moving supports");
 span.stretch(1,.68+support_travel,force,{},10);span.stretch(1,0,0,{},10);
 check(span.broken(),"sheet tears at peak stretch and stays torn after unloading");
 std::vector<double> table(400*5);
 for(int i=0;i<400;i++){table[5*i]=i<200?0:100;table[5*i+1]=4*(i<200?i:399-i);}
 std::unique_ptr<World> w(world_new(table.data(),400,.0005));
 spec.fuel[0]=0;
 int id=car_add(w.get(),reinterpret_cast<const double*>(&spec),400,0,95);
 check(id>=0,"assembled car on straight course");auto& c=w->cars[id];
 for(int i=0;i<nj;i++)install_test_joint(c,i,joints[i]);
 pose_for_rail(c,rotation({0,1,0},.49));
 double first_tear=-1,crossing=-1,height=0;
 for(int step=1;step<=800;step++){
  world_step(w.get(),.0005);
  if(crossing<0 && c.body.p.x>10.9){crossing=step*.0005;height=c.body.p.y;}
  if(first_tear<0 && std::any_of(w->posts.begin(),w->posts.end(),[](const RailPost& p){return p.broken();}))
   first_tear=step*.0005;
 }
 std::printf("95 m/s rail: centre passes 0.90 m beyond original face at %.4f s (y %.3f m), first torn span %.4f s\n",
             crossing,height,first_tear);
 check(!w->posts.empty() && c.rail_work>0,"95 m/s strike loads the rail");
 check(crossing<0 || (first_tear>0 && first_tear<=crossing),
       "loaded rail contains the body or tears before it crosses the barrier");
 // Drop the roof onto the opposite contact surface, the upper lip. With zero
 // initial steel strain, the rail cannot supply net energy to crush the roof.
 std::unique_ptr<World> roof(world_new(table.data(),400,.0005));
 int upside_down=car_add(roof.get(),reinterpret_cast<const double*>(&spec),400,0,0);
 check(upside_down>=0,"roof drop geometry");auto& landing=roof->cars[upside_down];
 for(int i=0;i<nj;i++)install_test_joint(landing,i,joints[i]);
 pose_for_rail(landing,rotation({0,0,1},pi),{10,2,0},{0,-3,0});
 world_step(roof.get(),.30);
 check(landing.body.p.y>1.35 && landing.body.v.y>-1.,"roof is supported above the ground");
 world_step(roof.get(),1.60);
 State state{};landing.state(state,roof->clock.time);
 check(state.rail_work_j[0]>=0,"unstrained rail cannot pay for permanent roof crush");
}
static void rail_bracket_balance(const Spec& s,const double joints[][6],double kmh){
 // Read instantaneous signed reactions at a quarter of the step of metal contact.
 double h=World::contact_step/4,angle=25*rad;std::vector<double> track(5000);
 for(int i=0;i<1000;i++){double d=i*4.,b=std::max(0.,d-400.);
  track[5*i]=std::min(d,400.)+b*std::cos(angle);track[5*i+1]=b*std::sin(angle);}
 World w;w.clock.step=h;w.track=std::make_shared<Track>(track.data(),1000);
 w.cars.emplace_back(std::make_shared<Build>(s));auto& c=w.cars[0];
 check(c.fit(),"rail fixture geometry");c.settle();c.place(w.track->at(330),0,kmh/3.6);
 for(int j=0;j<nj;j++)install_test_joint(c,j,joints[j]);
 RailSequence sequence;bool failed[4]{};int first=-1;double net_peak=0,individual=0;
 for(int step=0;step<int(8./h);step++){
  V v=c.motor.v,up=c.body.R.y;
  for(int i=0;i<4;i++){auto& j=c.joints[J_engine_mount+i];j.clear_loads();j.peak=0;}
  w.step(h);double events[7*16];int n=world_events(&w,events,16);sequence.sample(c,step*h,events,n);
  for(int i=0;i<n;i++)if(first<0 && events[7*i+1]==-1)first=step;
  if(first<0)continue;
  for(int i:{0,2})if(!failed[i] && c.joints[J_hub+i].broken){
   failed[i]=true;auto& b=c.c[i].balance;M axis=basis(c.orient(i));V f=b.force,m=b.moment+cross(axis.x*(std::abs(s.wheel_pos[3*i])+s.wheel_offset[i]-.889),f);
   double axial=dot(f,axis.x),shear=norm(f-axis.x*axial),opening=seated_opening(axial,dot(m,axis.y),dot(m,axis.z),.056,.066);
   std::printf("%.0f km/h hub %d at %.1f ms: axial %.1f kN, shear %.1f kN, bending %.2f kNm, opening %.1f kN, bolt-group equivalent %.1f kN, ultimate %.1f kN\n",
    kmh,i,1000*(step-first)*h,axial/1000,shear/1000,std::hypot(dot(m,axis.y),dot(m,axis.z))/1000,opening/1000,c.joints[J_hub+i].peak/1000,joints[J_hub+i][3]/1000);
  }
  V force=((c.motor.v-v)/h+V{0,G,0})*c.motor.mass;
  double axis=0,bound=0;bool supported=true;
  for(int i=0;i<4;i++){auto& j=c.joints[J_engine_mount+i];supported&=!j.broken;
   axis-=j.axial_max;bound+=j.peak;individual=std::max(individual,j.peak);}
  if(supported){
   // Vertical on the base-side bolts is a signed force. Other components bound the resultant.
   near(dot(force,up),axis,1e-5,"engine acceleration versus signed bracket reactions");
   check(norm(force)<=bound+1e-5,"bracket capacity bounds net engine force");
   net_peak=std::max(net_peak,norm(force));
  }
  if((step-first)*h>2.5)break;
 }
 sequence.check_end(c,s);
 int lost=0;for(int i=0;i<4;i++)lost+=c.joints[J_engine_mount+i].broken;
 check(first>=0 && net_peak>c.motor.mass*G,"real assembly loading in oblique rail strike");
 if(kmh==100)check(lost==0,"100 km/h glance retains engine supports");
 std::printf("%.0f km/h rail: applied total %.1f kN, highest bracket %.1f kN, %d mount separations\n",
             kmh,net_peak/1000,individual/1000,lost);
}
// One car hits the rail and another drives on out of reach: each does to the last bit what it does with the track to itself.
static void crash_alone(const Spec& spec){
 double track[101*5]{};for(int i=0;i<101;i++)track[i*5+1]=4.*i;
 auto drive=[&](bool crasher,bool other,int ticks){
  auto w=std::make_unique<World>();w->track=std::make_shared<Track>(track,101);
  auto add=[&](double at,double off,double turn){
   w->cars.emplace_back(std::make_shared<Build>(spec));auto& c=w->cars.back();c.id=int(w->cars.size())-1;
   check(c.fit(),"geometry");c.settle();c.place(w->track->at(at),off,30);
   const V centre=c.body.p;Q q=rotation({0,1,0},turn);M R=basis(q);
   auto move=[&](Body& b){b.p=centre+R*(b.p-centre);b.v=R*b.v;b.q=q*b.q;b.sync();};
   move(c.body);move(c.motor);for(auto& t:c.c)move(t.b);c.input[1]=.3;};
  w->cars.reserve(2);
  if(crasher)add(40,6.5,-.26);
  if(other)add(240,0,0);
  for(int i=0;i<ticks;i++)world_step(w.get(),.025);
  return w;};
 constexpr int ticks=24;auto both=drive(true,true,ticks),first=drive(true,false,ticks),second=drive(false,true,ticks);
 auto same=[&](const Car& a,const Car& b,const char* what){State x{},y{};a.state(x,0);b.state(y,0);check(std::memcmp(&x,&y,sizeof x)==0,what);};
 double crushed=0;for(double x:first->cars[0].crush)crushed+=x;
 check(crushed>1000,"the car hit the rail");
 same(both->cars[0],first->cars[0],"a crash does not depend on a car out of reach");
 same(both->cars[1],second->cars[0],"a car out of reach of a crash drives on unchanged");
 // Cars side by side share their steps, and so does one in reach of a wheel that has come off another.
 auto& a=both->cars[0];auto& b=both->cars[1];check(!World::near(a,b),"out of reach");
 Car close=b;V gap=a.body.p+V{3,0,0}-close.body.p;close.body.p+=gap;check(World::near(a,close)&&World::near(close,a),"in reach");
 a.loose_wheels|=2;a.c[1].loose.p=b.body.p+V{2,0,0};check(World::near(a,b)&&World::near(b,a),"a loose wheel reaches the other car");
}
static void reverse_drive(Spec spec){
 // Probe an arbitrary tooth-count ratio with an unloaded output shaft.
 spec.ratio[0]=-53./17;spec.shaft_rate[0]=spec.shaft_rate[1]=0;spec.drive_efficiency[0]=1.;
 Car rig(std::make_shared<Build>(spec));
 rig.gear=0;rig.fuel=0;rig.input[3]=-1;rig.clutch=1;rig.body.v.z=-12;
 rig.output.speed=-42;rig.crank.speed=spec.ratio[0]*spec.final[0]*rig.output.speed;
 rig.select_drive(.0005);
 near(rig.crank.speed/rig.output.speed,-53./17*spec.final[0],1e-9,"reverse tooth count and final drive");
}
static void reverse_rail(const Spec& spec,const double (*joints)[6]){
 double track[17*5]{};for(int i=0;i<17;i++)track[i*5+1]=4.*(i-8);
 World w;w.track=std::make_shared<Track>(track,17);w.cars.emplace_back(std::make_shared<Build>(spec));
 auto& c=w.cars[0];check(c.fit(),"nose-in geometry");c.settle();Road road=w.track->at(32);
 c.place(road,0,0);if(joints)for(int i=0;i<nj;i++)install_test_joint(c,i,joints[i]);
 V origin=c.origin(),target=road.p-V{10-spec.hull[5]+.002,0,0};
 Q toward=rotation({0,1,0},-.5*pi);M R=basis(toward);
 auto park=[&](Body& b){b.p=target+R*(b.p-origin);b.q=toward*b.q;b.v=b.L={};b.sync();};
 park(c.body);park(c.motor);for(auto& t:c.c)park(t.b);
 c.road=w.track->project(c.origin(),road);w.contacts(c);
 check(!w.posts.empty(),"stopped nose is against rail");
 double start=c.origin().x;
 c.input[1]=.45;c.input[3]=-1;world_step(&w,1.5);State out{};c.state(out,1.5);
 double clearance=c.origin().x-start,backward=dot(c.body.v,c.body.R.z);
 check(out.gear[0]==-1 && clearance>1 && backward<-1 && out.separated[0]==0,"back away from rail on power");
 c.input[3]=0;world_step(&w,.01);check(c.gear==0,"forward direction interlock");
 c.input[1]=0;c.input[2]=1;world_step(&w,2);check(c.gear==1,"forward engagement after braking to rest");
 std::printf("reverse from rail: %.2f m clearance gained, %.2f m/s after 1.5 s\n",clearance,backward);
}
