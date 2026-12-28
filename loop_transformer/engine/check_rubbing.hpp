// Two identical assembled chassis, settled with the requested rack position.
// Both translate at 40 m/s. Set lateral velocity independently of heading and spin.
static void rub_move(Car& car,V distance,V velocity={}){
 auto move=[&](Body& body){body.p+=distance;body.v+=velocity;};
 move(car.body);move(car.motor);for(auto& t:car.c){move(t.b);if(t.flex || t.detached)move(t.loose);}
}
static bool rub_touch(const Car& a,const Car& b){
 V normal;double depth;
 if(overlap(a.hull(),a.body,b.hull(),b.body,normal,depth))return true;
 auto profile=[](const Car& c,int i){auto& s=c.setup->s;
  return RoundedDisc{c.hub(i),basis(c.orient(i)).x,s.tyre_radius[i],.5*s.tyre_width[i]};};
 Touch t;int face;for(int i:{1,3})if(door_touch(profile(a,i),b,face,t))return true;
 for(int i:{0,2})if(door_touch(profile(b,i),a,face,t))return true;
 for(int i:{1,3})for(int j:{0,2})if(shoulder_touch(profile(a,i),profile(b,j),t))return true;
 return false;
}
struct RubResult {
 double shell=0,shoulder=0,door=0,metal=0,rods[5]{},usage=0,set=0,rim=0,dent=0,skin_work=0;
 double ms=0,pulse_ms=0,closing=0,hub=0;int torn=0;
};
static RubResult rub_trial(World w,double speed,double offset,double h){
 auto& a=w.cars[0];auto& b=w.cars[1];
 w.clock.step=h;rub_move(a,{0,0,offset});
 // Start one millimetre outside the first envelope. Starting at a prescribed
 // centre distance can let the ground arrest a gentle slide before the touch.
 double lo=1.8,hi=2.6,last=0;
 for(int k=0;k<32;k++){double x=.5*(hi+lo);rub_move(a,{x-last,0,0});last=x;
  if(rub_touch(a,b))lo=x;else hi=x;}
 rub_move(a,{hi+.001-last,0,0},{-.5*speed,0,0});rub_move(b,{},{.5*speed,0,0});
 RubResult out;std::vector<double> pulse;
 for(int tick=0;tick<int(.45/h);tick++){
  w.step(h);
  double f=0,r=0,d=0,m=0;for(auto& patch:w.patches)f+=patch.force;
  for(auto& patch:w.tread_contacts){if(patch.wheel_b<4)r+=patch.force;else if(patch.wheel_b<8)d+=patch.force;else m+=patch.force;}
  out.door=std::max(out.door,d);out.metal=std::max(out.metal,m);pulse.push_back(f+r+d+m);
  if(f+r+d+m>1)out.ms+=1000*h;
  out.shell=std::max(out.shell,f);out.shoulder=std::max(out.shoulder,r);
  while(w.count){auto& event=w.events[w.first];if(event.data[1]>=0)out.closing=std::max(out.closing,event.data[2]);
   w.first=(w.first+1)%w.events.size();--w.count;}
  for(auto& c:w.cars)for(int i=0;i<4;i++){auto& t=c.c[i];
   for(int j=0;j<5;j++){
    double force=t.rods[j].peak;
    out.rods[j]=std::max(out.rods[j],force);
    out.usage=std::max(out.usage,force/c.setup->c[i].tubes[j].critical);
    out.set=std::max(out.set,t.shortening[j]);}
   out.rim=std::max(out.rim,t.rim_set);out.hub=std::max(out.hub,c.joints[J_hub+i].peak);}
 }
 double peak=*std::max_element(pulse.begin(),pulse.end());
 for(double f:pulse)if(f>0 && f>=.5*peak)out.pulse_ms+=1000*h;
 for(auto& c:w.cars){double work=0;for(double e:c.crush)work+=e;out.skin_work=std::max(out.skin_work,work);
  for(double d:c.residual)out.dent=std::max(out.dent,d);
  for(auto& t:c.c)for(bool fractured:t.fractured)out.torn+=fractured;}
 return out;
}
static void rubbing_grid(const Spec& s,const double (&joints)[nj][6],bool list){
 World base;base.track=std::make_shared<Track>(nullptr,0);
 auto setup=std::make_shared<Build>(s);
 Car straight(setup);
 for(int j=0;j<nj;j++){straight.joint(j,joints[j]);straight.joints[j].preload=joints[j][4];straight.joints[j].breakaway=joints[j][5];}
 if(list)std::puts("steer_rad,offset_m,lateral_mps,h_ms,shell_kN,shoulders_kN,doors_kN,barrels_kN,low1_kN,low2_kN,up1_kN,up2_kN,toe_kN,max_abs_over_column,link_set_mm,rim_set_mm,shell_set_mm,max_shell_work_J,active_ms,half_peak_ms,event_mps,hub_kN,torn");
 for(double steer:{0.,.05}){
  base.cars.clear();
  for(int id:{0,1}){Car c=straight;c.id=id;c.input[0]=id?0:steer;c.rack=c.input[0]*s.rack_per_rad[0]+s.rack_offset[0];
   check(c.fit(),"side rub assembled fit");c.settle();c.place(base.track->at(0),0,40);base.cars.push_back(c);}
  if(!list){
   // A 300 mm stagger puts the shoulder force ahead of a steering axis.
   // Compression below the tube's calculated column capacity leaves no set.
   auto rub=rub_trial(base,3,.30,.0005);check(rub.shoulder>0 && rub.shell>0,"flank and shoulder share the rub");
   check(rub.usage<1 && !rub.torn && rub.set==0,"subcritical staggered rub preserves straight tubes");
   // The shoulder stands 12 mm inside the widest line of the body, so the flanks have to give before it reaches the door.
   auto door=rub_trial(base,3,1.40,.0005);
   check(door.door>0 && door.shoulder==0 && door.shell>0,"exposed shoulder rubs the opposite door");
   // Radial metal engagement needs overlapping barrels. At this stagger
   // it shares force with the casings without exhausting the end hardware.
   auto strike=rub_trial(base,4,.30,.0005);
   check(strike.metal>0 && strike.shoulder>strike.metal && !strike.torn,"grazing barrel engagement");
   continue;
  }
  for(double step:{.0005,.00025})for(double offset:{0.,.30,1.40,2.50,2.80})for(double speed:{.5,1.,2.,3.,4.}){
   auto r=rub_trial(base,speed,offset,step);
   std::printf("%.2f,%.2f,%.1f,%.2f,%.3f,%.3f,%.3f,%.3f",steer,offset,speed,step*1000,r.shell/1000,r.shoulder/1000,r.door/1000,r.metal/1000);
   for(double x:r.rods)std::printf(",%.3f",x/1000);
   std::printf(",%.5f,%.5f,%.5f,%.4f,%.2f,%.2f,%.2f,%.3f,%.3f,%d\n",r.usage,r.set*1000,r.rim*1000,r.dent*1000,r.skin_work,r.ms,r.pulse_ms,r.closing,r.hub/1000,r.torn);
  }
 }
}
// The longitudinal midpoint of two aligned overlapping faces advances half
// their relative slide. A material anchor from first contact stays behind.
static void sliding_flank(const Spec& s){
 World w;auto setup=std::make_shared<Build>(s);Car a(setup),b(setup);b.id=1;
 double width=s.hull[3]-s.hull[0];
 rub_move(a,{width-.002,0,0},{-1,0,0});rub_move(b,{},{1,0,0});
 w.pair_hit(a,b,{1,0,0},.002);rub_move(b,{0,0,1.2});
 w.count=0;w.pair_hit(a,b,{1,0,0},.002);check(w.count==1,"sliding shell carries load");
 near(w.events[w.first].data[6],.5*(s.hull[2]+s.hull[5]+1.2),1.e-9,"current overlap pressure centroid");
}

static void rim_sections(){
 RoundedDisc a{{},{1,0,0},.254,.1205},b=a;Touch t;
 b.centre={.25,0,.49};check(!barrel_touch(a,b,t),"separate axial bands");
 b.centre.x=.20;check(barrel_touch(a,b,t),"radial lip reaches barrel");
 // The outer lips bound all the profiled sections in the overlap.
 check(t.depth>0 && t.depth<=2*1.045*.254-.49+1e-10,"finite catalogue sections bound the overlap");
 near(dot(cross(a.axis,t.point-a.centre)*120-cross(b.axis,t.point-b.centre)*110,t.normal),0,1e-10,"rolling barrels only slide tangentially");
}
