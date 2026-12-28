// SI input, controller and energy checks independent of a driving trace.
static void audit_inputs(Spec spec){
 // Compare the tabulated periodic terrain to its analytic surface in metres.
 for(int j=-500;j<=500;j++)for(double scale:{.001,1.,918.13,998765.43}){
  Road r;r.s=j*scale;int surf;V p{2.,0.,0.};
  double expected=.0009*std::sin(1.31*r.s+.6)+.00045*std::sin(3.64*r.s-1.4);
  near(terrain(r,p,surf,false),expected,4e-18,"phase reduction of paved terrain");
 }
 Road course;course.course=true;course.s=.75;course.kerb=true;
 for(auto sample:{std::pair<double,double>{6.18,.060},{6.62,.072},{6.975,.045375}}){
  int tag;near(terrain(course,{sample.first,0,0},tag,false),sample.second,1e-12,"drawn kerb cross section");
  check(tag==1,"kerb material");
 }
 course.s=0;int tag;near(terrain(course,{6.62,0,0},tag,false),.069,1e-12,"block joint");
 course.kerb=false;course.bank=1/std::sqrt(3.);
 V normal=surface_normal(course,{3,0,0});
 near(-normal.x/normal.y,-course.bank-.07*3/36,1e-12,"bank and crown slope at inner lane");
 double tr[]={0,0,0,0,0, 0,8,0,0,0, 0,16,0,0,0, 8,8,0,0,0};
 Track track(tr,4);Road r=track.at(16e12+4.5);double x;
 int index=track.span(r,r.p+r.ahead*4,x);
 check(index==1,"large lap index wraps before integer conversion");
 near(x,2.5,1e-12,"four geometric metres in an eight-metre span");
 tr[2]=NAN;
 check(!world_new(tr,3,.0005),"reject non-finite track height");
 World w;w.track=std::make_shared<Track>(nullptr,0);
 check(std::isnan(world_ground(&w,NAN,0)),"reject nonfinite elevation query");
 double raw[sizeof(Spec)/sizeof(double)];std::memcpy(raw,&spec,sizeof spec);
 check(car_add(&w,raw,INFINITY,0,0)==-1 && car_add(&w,raw,0,NAN,0)==-1,"finite initial coordinates");
 spec.inertia[3]=2*std::sqrt(spec.inertia[0]*spec.inertia[1]);
 std::memcpy(raw,&spec,sizeof spec);
 check(car_add(&w,raw,0,0,10)==-1 && w.cars.empty(),"reject negative principal inertia");
}
static void audit_wake(const Spec& spec){
 World w;w.track=std::make_shared<Track>(nullptr,0);auto build=std::make_shared<Build>(spec);
 w.cars.emplace_back(build);w.cars.emplace_back(build);
 w.cars[0].place(w.track->at(20),0,40);w.cars[1].place(w.track->at(0),0,35);
 // Prescribe the two poses used by the wind-tunnel calculation.
 for(int i=0;i<2;i++){auto& b=w.cars[i].body;b.q={};b.p={0,0,i?0.:20.};b.sync();b.v={0,0,i?35.:40.};}
 World reversed=w;std::reverse(reversed.cars.begin(),reversed.cars.end());
 w.air_field();reversed.air_field();
 near(w.cars[1].wake,reversed.cars[0].wake,0,"wake is independent of storage order");
 double down=20-build->hull.half.z,wy=.8*build->hull.half.x+.045*down,wz=build->hull.half.y+.035*down;
 double core=40*(1-std::sqrt(1-w.cars[0].drag_area()/(pi*wy*wz)));
 near(w.cars[1].wake,core*std::exp(-.5*.55*.55/(wz*wz)),1e-12,"simultaneous Gaussian momentum deficit");
}
static void audit_selector(const Spec& spec){
 for(int scene=0;scene<4;scene++){
  Car c(std::make_shared<Build>(spec));c.gear=2;c.body.v=c.body.R.z*(scene==0?-12:12);
  // The automatic decides, and pulls a tenth of a second later.
  double pulled=0;const auto hold=[&]{c.output.speed=(spec.shift_up_rpm[2]+1000)*rpm_unit/(spec.final[0]*spec.ratio[2]);c.c[2].ratio=scene==1?-6.7:scene==2?.6:0;c.c[3].ratio=0;c.traction=1;};
  for(double t=.0005;t<.15 && !pulled;t+=.0005){hold();c.select_drive(.0005);if(c.shift>0)pulled=t;}
  check(c.gear==2 && (pulled>0)==(scene==3),"upshift needs forward travel and coupled contacts");
  if(scene==3)near(pulled,.1,.002,"the finger takes a tenth of a second");
  if(scene==3)check(c.next_gear==3,"requested pair engages after unloading the clutch");
 }
}
static void audit_springs(const Spec& spec){
 near(compression_work(1e5,3e6,.05),250,1e-12,"integral of rising spring force");
 near(compression_rate(1e5,3e6,.05),4e5,1e-8,"tangent rate at 50 mm");
 near(compression_rate(1e5,0,-.01),0,0,"slack coil");
 Car full(std::make_shared<Build>(spec)),soft=full;
 for(int i=0;i<4;i++){
  full.c[i].b.v=soft.c[i].b.v={0,.1,0};
  soft.joints[J_coil_top+i].factor=.25;
 }
 full.springs(.0005);soft.springs(.0005);
 check(full.heat>0,"oscillating dampers dissipate");
 near(soft.heat,full.heat,1e-10,"seated eye bears against the hole at full damping rate");
 Joint floating;floating.play=.001;floating.breakaway=0.;InertialSeat seat;
 near(seat.fraction(floating,1000.,2.,.001),0,1e-12,"free insert before 2 ms seating");
 near(seat.fraction(floating,1000.,2.,.002),.5,1e-12,"fraction after crossing clearance");
 full.joints[J_arb_link].play=.003;
 near(full.bar_extension(0,.002),0,0,"bar link lost motion at 2 mm");
 near(full.bar_extension(0,.005),.002,1e-12,"seated bar resumes nominal slope");
 Car sealed(std::make_shared<Build>(spec)),leaky=sealed,open=sealed;open.joints[J_turbo].broken=true;
 for(int bank=0;bank<2;bank++){auto& j=leaky.joints[J_turbo+bank];j.play=.003;j.preload=0;}
 for(Car* rig:{&sealed,&leaky,&open}){
  rig->induction.exhaust_flow=.3;rig->induction.exhaust_power=180000;rig->induction.air_flow=.27;
  rig->gear=3;rig->body.v=rig->body.R.z*35;rig->induction.omega=6000;rig->input[1]=rig->gas=1;rig->crank.speed=6500*rpm_unit;
  rig->drivetrain(.002);
 }
 near(open.induction.leak_flow,.15,1e-12,"open flange exhausts its complete bank");
 near(open.induction.leak_heat,90000.,1e-8,"open bank exhaust enthalpy");
 check(sealed.induction.leak_heat==0 && leaky.induction.leak_heat>1000,"loose turbine joint vents enthalpy");
 check(leaky.induction.omega<sealed.induction.omega,"bypass flow reduces shaft acceleration");
 Spec different=spec;different.tyre_mu[1]=.5*different.tyre_mu[0];
 Build table(different);
 check(full.setup->c[0].rubber.grid==full.setup->c[1].rubber.grid &&
       table.c[0].rubber.grid!=table.c[1].rubber.grid,"share only identical material tables");
 // Compare total energy to an independent difference of work between two assemblies.
 Spec base=spec;base.arb_rate[0]=0;Spec loaded=base;loaded.arb_preload[0]=.02;loaded.arb_rate[0]=5e4;
 Car a(std::make_shared<Build>(base)),b(std::make_shared<Build>(loaded));
 near(b.elastic_energy()-a.elastic_energy(),.5*5e4*.02*.02,1e-8,"preloaded bar at equal strokes");
 b.joints[J_arb_link+1].strength=100;b.springs(.0005);a.springs(.0005);
 check(b.joints[J_arb_link+1].broken,"right end fractures at 1 kN");
 near(norm(a.c[0].b.v-b.c[0].b.v)+norm(a.c[1].b.v-b.c[1].b.v),0,1e-12,"fractured bar unloads both ends");
}
