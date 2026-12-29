// What holds the car together: its parts and screws as car_hold() gives them, worked on by what shell, wheel carriers and engine really do.
// The laws are in physics/fastening.hpp and physics/holding.hpp. This file only takes accelerations and loads from the car, passes the reactions of
// loose parts back to it, and tells the functional joints how their screws stand.
#include "internal.hpp"
#include <cstring>
#include <memory>
using phys::Screw;using phys::Tie;

// ---------- joints from their screws ----------
JointState row_state(const ScrewRow& row,const std::vector<Screw>& screws,const std::vector<double>& want,bool& open){
 JointState o;const double n=std::max<double>(1,row.screws.size()),stick=row.screws.empty()?0.:screws[row.screws[0]].stick;
 if(row.data.nut>0){                                  // a lock nut on a thread that bears the load itself
  double loose=0;for(int i:row.screws){const auto& s=screws[i];loose+=s.holds()?1-clip(s.clamp/(.3*want[i]),0.,1.):1.;}
  loose/=n;const auto& s=screws[row.screws[0]];open=false;return {1-.4*loose,row.data.backlash*loose,s.yield,s.ultimate,0,1e30};}
 double clamp=0,full=0,held=0,pull=0,push=0,gap=0,room=0;V all[32],left[32],middle{};int a=0,b=0;
 for(int i:row.screws){const auto& s=screws[i];full+=want[i];if(a<32){all[a++]=s.at;if(s.holds())left[b++]=s.at;}if(!s.holds())continue;
  clamp+=s.clamp;const double grip=s.engaged()*s.thread,shear=.6*grip*(s.good>.5?1.:.5+s.good);      // a thread sheared off at .6 of its tensile strength
  pull+=shear*s.ultimate;push+=shear*s.yield;held+=grip;gap+=std::max(0.,s.seated()-s.turns)*s.pitch;room=std::max(room,2*s.hole);}
 open=held<=0;if(open)return o;
 // The load goes on through the middle of the whole row. With screws missing it acts beside those that are left, and pulls harder at the worst of them.
 if(b<a && b){for(int i=0;i<a;i++)middle+=all[i]*(1./a);const double grip=.65*screws[row.screws[0]].d,more=std::max(1.,phys::worst_share(left,b,middle,grip)/phys::worst_share(all,a,middle,grip));pull/=more;push/=more;clamp/=more;}
 // Contact stiffness of rough faces rises with about the square root of the pressure (Greenwood and Williamson give a similar curve). Faces that
 // slide do so within the room of the holes, against friction as long as there is clamp; past that the shanks bear, and bend for good at their shear yield.
 o.stiff=clip(std::sqrt(clamp/full/.8),.04,1.);o.play=(clamp>0?0.:room)+std::min(gap/n,.004);o.room=clamp>0?room:0.;o.clamp=clamp;
 o.bend=std::max(push*row.data.pins,stick*row.data.pins*clamp)*row.data.whole;o.strength=pull*row.data.pins*row.data.whole;o.hold=stick*row.data.pins*clamp;
 // One bolt in shear parts after .34 in for 3/4 in of diameter, what it has dug into its holes counted in (Crawford and Kulak 1971, the curve behind the AISC tables for groups of bolts).
 o.tears=.45*screws[row.screws[0]].d;
 return o;
}
// Members in series: the weakest one decides.
JointState join(const JointState* each,const bool* open,const ScrewRow* const*,int n,const HoldSeat& seat){
 JointState o{1e30,seat.slop,seat.bend,seat.strength,1e30,1e30};
 for(int k=0;k<n;k++){if(open[k])return {};const auto& e=each[k];
  o.stiff=std::min(o.stiff,e.stiff);o.play+=e.play;if(e.bend<o.bend)o.bend=e.bend,o.tears=e.tears;o.strength=std::min(o.strength,e.strength);if(e.hold<o.hold)o.hold=e.hold,o.clamp=e.clamp,o.room=e.room;}
 o.stiff=std::min(o.stiff,1.);o.bend=std::min(o.bend,o.strength);return o;
}
JointState Car::hold_joint(int j)const{
 const auto& a=held;JointState each[8];bool open[8];const ScrewRow* rows[8];int n=0;const bool panel=j>=J_aero && j<J_aero+16;
 for(const auto& r:a.rows)if(int(r.data.joint)==j && n<8){const auto& s=a.h.screws[r.screws[0]];const bool there=a.h.pieces[s.part].there && a.h.pieces[s.host].there;
  if(panel && !there)continue;
  if(!there)return {};
  each[n]=row_state(r,a.h.screws,a.want,open[n]);rows[n++]=&r;}
 if(panel){                                          // a panel is on as long as one of its parts is; how it moves is the business of the parts
  const auto& p=a.panel[j-J_aero];if(p.empty())return n?JointState{1,0,1e30,1e30,0,1e30}:JointState{};for(int i:p)if(a.h.pieces[i].there)return {1,0,1e30,1e30,0,1e30};return {};}
 if(!n)return {};
 JointState o=join(each,open,rows,n,a.seats[j]);if(a.seats[j].idle>0 && o.stiff>0)o.play=o.room=0;return o;
}
void Car::hold_joints(bool all){
 auto& a=held;for(auto& r:a.rows)(void)r;
 std::vector<char> has(nj,0);for(const auto& r:a.rows)has[int(r.data.joint)]=1;
 for(int j=0;j<nj;j++){if(!has[j])continue;const JointState now=hold_joint(j);auto& was=a.last[j];
  const bool same=std::abs(now.stiff-was.stiff)<1e-4 && std::abs(now.play-was.play)<1e-7 && now.room==was.room && std::abs(now.bend-was.bend)<=1e-3*was.bend && std::abs(now.strength-was.strength)<=1e-3*was.strength && std::abs(now.hold-was.hold)<=2e-3*was.hold;
  if(same && !all)continue;
  was=now;joints[j].room=now.room;joints[j].tears=now.tears;if(all || joints[j].broken)continue;         // what broke on the road stays broken until somebody repairs it
  const double p[4]={now.stiff,now.play,now.bend,now.strength};joint(j,p,now.room);
  if(now.hold<1e29){joints[j].preload=now.clamp;joints[j].breakaway=now.hold;}}
}
void Car::drain(){for(int j=0;j<nj;j++){auto& a=joints[j];for(auto& s:seen)s[j].add(a);a.peak=a.slip=0;a.clear_loads();}}

// Screws of the joints that the engine drives loads through: friction holds them or they slide by the room in their holes, and each window counts as one load
// swing between the lowest and the highest load that it saw.
bool Car::hold_wear(){                                   // whether a screw or a thread has turned or gone
 auto& a=held;drain();auto* env=seen[0];bool turned=false;
 for(int j=0;j<nj;j++){const auto& seat=a.seats[j];const Envelope e=env[j];env[j]={};if(seat.idle>0 || (j>=J_aero && j<J_aero+16))continue;
  if(!(e.peak>0 || e.slip>0 || e.high>e.low || joints[j].broken))continue;
  const double high=std::max(0.,e.high),low=std::min(0.,e.low),shear=std::sqrt(e.shear);double most=0;
  ScrewRow* mine[8];int n=0;for(int k:a.rows_of[j])if(n<8)mine[n++]=&a.rows[k];
  if(joints[j].broken){                              // the weakest member went; when that was the screws they are broken
   double weak=seat.strength;ScrewRow* which=nullptr;for(int k=0;k<n;k++){bool open;const auto s=row_state(*mine[k],a.h.screws,a.want,open);if(!open && s.strength<weak)weak=s.strength,which=mine[k];}
   if(which && e.peak>=.99*weak)for(int i:which->screws){auto& s=a.h.screws[i];if(s.good>0)s.turns=s.clamp=s.good=0,turned=true;}
   continue;}
  for(int pass=0;pass<2;pass++)for(int k=0;k<n;k++){ScrewRow& r=*mine[k];if((r.data.nut>0)!=(pass==1))continue;
   double clamp=0,count=0;for(int i:r.screws){const auto& s=a.h.screws[i];if(s.holds()){clamp+=s.clamp;count++;}}
   if(!count)continue;
   double move=most;bool slides=false;
   if(pass==0){const double faces=clamp-(1-a.h.screws[r.screws[0]].phi)*high,grip=a.h.screws[r.screws[0]].stick*r.data.pins*std::max(0.,faces);slides=faces<=0 || shear>grip;
    const double give=joints[j].give();move=slides && give>0?e.slip*std::max(0.,give-seat.slop)/give:0;most=std::max(most,move);}
   for(int i:r.screws){auto& s=a.h.screws[i];if(!s.holds())continue;const double pull=s.shank(high/count);
    if(move>0)turned=true,phys::turn(s,-std::min(s.turns,phys::turned_back(s,move*phys::sliding_share(s,2*s.hole,pull),pull)));
    if(!s.holds())continue;
    if(pass==0){auto feels=[&](double axial){return s.shank(axial/count);};
     const double swing=(feels(high)-feels(low))/(2*s.area),bear=slides?shear/(r.data.pins*count*s.area):0;
     s.used+=phys::life_used(std::sqrt(swing*swing+3*bear*bear),s.endurance,1);if(s.used>=1){s.turns=s.clamp=s.good=0;turned=true;}}}}
  for(auto& k:a.knobs)if(int(k.joint)==j){             // a thread that sets a length turns as its joint works, unless the nut on it holds more than the load turns
   const auto& s=a.h.screws[int(k.lock)];const double nut=s.holds()?s.clamp*phys::rubs(s):0.,load=std::max(high,shear)*k.share;
   Screw t;t.d=k.diameter;t.pitch=k.pitch;const double by=e.slip>0?e.slip:0.;if(by>0 && nut<load*k.pitch/(2*pi))k.turned+=phys::turned_back(t,by,1.);}
 }
 bool lighter=false;for(const auto& k:a.knobs)if(const int p=a.h.screws[int(k.lock)].part;k.turned>=k.room && a.h.pieces[p].there)lighter|=let_go(p);
 if(lighter)mass_update();
 if(!a.h.planned){a.h.plan();hold_joints(false);}
 return turned;
}
void Car::hold_rest(double seconds){
 auto& a=held;const bool turned=hold_wear(),changed=a.h.rest(seconds) || turned;
 for(auto& k:a.knobs)if(k.joint<0){                    // no joint of the engine knows this thread: what its carrier shakes works on it
  const auto& s=a.h.screws[int(k.lock)];if(s.holds() && s.clamp>0)continue;const auto& b=a.h.bases[a.h.pieces[s.part].base];Screw t;t.d=k.diameter;t.pitch=k.pitch;
  k.turned+=phys::turned_back(t,seconds*4*t.thread_room()*std::max(1.,b.hertz),1.)*(norm(b.a)>0);}
 if(!a.h.planned)a.h.plan();else if(!changed && a.h.looks)return;      // what creeps slower than a thousandth a look is told with every long look
 hold_joints(false);
}

// ---------- loads ----------
void Car::hold_signals(double h){
 auto& a=held;auto& q=a.h.signals;const double rpm=crank.speed/rpm_unit,turn=rpm/60,speed=norm(body.v),run=rpm>300,load=gas;
 auto set=[&](int i,double mean,double swing,double hertz){q[i]={mean,swing,hertz};};
 set(S_torque,clutch_load,std::abs(engine_torque)*load,4*turn);                     // each power stroke gives about twice the mean torque
 const double peak=(25+75*load)*1e5*run;set(S_fire,.55*peak,.45*peak,.5*turn);            // 25 to 100 bar over a piston, once in two turns
 const double pull=.5*a.machine.slide*a.machine.throw_*crank.speed*crank.speed;set(S_slide,pull,pull,turn);set(S_saddle,.5*peak,.5*peak,turn);set(S_lean,0,peak,.5*turn);set(S_clutch,a.machine.clutch,0,1);
 set(S_gear,mesh_load/std::max(1.,setup->s.final[0]),0,0);set(S_axle,mesh_load,0,0);
 set(S_shift,0,shift>0,1);set(S_oil,oil_pressure,.05*oil_pressure,2*turn);set(S_water,4500+90000*clip((coolant.temperature-293.15)/80.,0.,1.),0,1);set(S_fuel,4e5*run,2e4*run,.5*turn);set(S_crankcase,0,3e3*run,2*turn);
 set(S_boost,std::max(0.,boost),.1*std::max(0.,boost),2*turn);set(S_exhaust,1.0e5*load,.5e5*load,2*turn);for(int i=0;i<4;i++)set(S_line+i,c[i].line,0,1);
 for(int b=0;b<2;b++)if(!lid_open[b]){const double most=std::max(0.,fire_peak[1]-sky.pressure)*bank_chamber.area()*run;set(S_lid+b,.5*most,.5*most,2*turn);}      // a lifted one gets the course of each shot, see lids()
 set(S_pedal,4500*brake,0,1);set(S_running,0,run,2*turn);set(S_one,1,0,1);
 // Gusts on every panel, see physics/volume.hpp.
 const auto& air=setup->pieces;
 for(int i=0;i<int(air.size());i++)if(const auto& p=air[i];p.part>=0){const double size=std::sqrt(p.panel.area());const V f=piece_force[i];
  const double out=dot(f,p.panel.out),along=dot(f,p.panel.ahead);set(S_air+2*i,out,GUST*std::abs(out),STROUHAL*speed/size);set(S_air+2*i+1,along,GUST*std::abs(along),STROUHAL*speed/size);
  if(p.region>=0 && p.region<16){const V& m=piece_moment[i];const double x[4]={dot(f,cross(p.panel.out,p.panel.ahead)),m.x,m.y,m.z};for(int k=0;k<4;k++)set(S_skin+4*p.region+k,x[k],GUST*std::abs(x[k]),STROUHAL*speed/size);}}
 // Second order of two banks of four at 90 degrees: it shakes the engine sideways, and the shell through the mounts that it hangs on.
 const double second=run?std::sqrt(2.)*4*phys::second_harmonic(a.machine.slide,a.machine.throw_,std::max(.01,a.machine.rod),crank.speed):0;
 double rate=0,damp=0;for(int i=0;i<4;i++)if(mount_k[i]>0 && alive(*this,J_engine_mount+i)){rate+=mount_k[i];damp+=1100;}
 const auto pass=phys::isolation(rate,damp,std::max(50.,motor.mass),std::max(300.,body.mass),std::max(1.,2*crank.speed));
 a.h.bases[5].hum={second*pass.left/std::max(50.,motor.mass),0,0};a.h.bases[0].hum={second*pass.on/std::max(300.,body.mass),0,0};
 for(int b:{0,5}){a.h.bases[b].hertz=2*turn;a.h.bases[b].phase=std::fmod(a.h.bases[b].phase+4*pi*turn*h,2*pi);}
}

// The lid of a bank that no joint holds goes where gas, weight, blows and what else is bolted to it send it: how far it stands off its seat, and how fast it leaves.
bool Car::lid_at(int bank,double& gap,double& speed)const{
 const auto& a=held;gap=speed=0;if(!a.any() || a.lid[bank]<0)return false;
 const auto& x=a.h.pushes[a.lid[bank]];const auto& p=a.h.pieces[x.piece];if(!p.there)return false;
 const V out=unit(x.force);const bool own=p.root>=0 && a.h.pieces[p.root].node>=0;
 gap=std::max(0.,dot(out,p.way+(own?a.h.pieces[p.root].place(p.centre)-p.centre:V{})));speed=own?dot(out,a.h.speed(x.piece,p.centre)):0;return true;
}
void Car::lids(double h){
 for(int b=0;b<2;b++){double gap,speed;lid_open[b]=!alive(*this,J_head+b) && lid_at(b,gap,speed);if(!lid_open[b]){shots[b]={};continue;}
  held.h.signals[S_lid+b].mean=shots[b].advance(bank_chamber,crank.speed*h,h,gap,speed,fire_peak[0],fire_peak[1],sky.pressure,719.);      // speed root(R T) of gas at 1800 K
  held.h.signals[S_lid+b].swing=0;lid_way[b]+=gap*h;}
 lid_time+=h;
}

// ---------- each step ----------
// A blow meets the shell, not what has come loose in it: that follows only as far as something drives it. While a contact is worked out, the shell (and the engine) has
// the mass and the inertia of what still sits tight on it. With all of it, a contact pushes for parts that do not come along, their inertia adds the
// missing part of the push a step later, and once more than half is loose the two drive each other up. The momentum is exact: what the shell gained beyond that of its whole mass is
// noted in `dv` and `dw`, and hold_move() takes it back when it works out shell and parts together.
static M times(const M& a,double k){return {a.x*k,a.y*k,a.z*k};}
void Car::shed(){
 auto& a=held;if(!a.any() || !a.h.loose_count || !a.started || aligning)return;
 for(int k=0;k<2;k++){const int b=k?5:0;Body& o=k?motor:body;auto& l=a.lent[k];l.on=false;if(!o.im)continue;
  const V centre=k?setup->engine_pos:cg;double gone=0;M turning{{},{},{}};
  for(int n:a.h.nodes)if(const auto& p=a.h.pieces[n];p.base==b){const V r=p.c+p.x-centre;const double far=dot(r,r);gone+=p.m;const M own=p.R*diag(p.i)*transpose(p.R);
   turning=turning+own+times({{far-r.x*r.x,-r.x*r.y,-r.x*r.z},{-r.x*r.y,far-r.y*r.y,-r.y*r.z},{-r.x*r.z,-r.y*r.z,far-r.z*r.z}},p.m);}
  if(gone<.005*o.mass)continue;
  // As in Holding::move(): a shell weighed with another table than its parts keeps a tenth of itself.
  const M full=inverse(o.inv_local);M left;double share=1;
  auto firm=[](const M& q){return q.x.x>0 && q.x.x*q.y.y-q.x.y*q.y.x>0 && dot(q.x,cross(q.y,q.z))>0;};
  for(;share>.02;share*=.8){left=full+times(turning,-share);if(share*gone<=.9*o.mass && firm(left+times(full,-.1)))break;}
  if(share<=.02)continue;
  l={true,o.mass,o.inv_local,o.v,o.w,{},l.dv,l.dw};const V w=o.w;o.set_mass(o.mass-share*gone,left);l.L=o.L=o.R*(left*(transpose(o.R)*w));o.w=w;}
}
void Car::take_back(){
 for(int k=0;k<2;k++){auto& l=held.lent[k];if(!l.on)continue;l.on=false;Body& o=k?motor:body;const V push=(o.v-l.v)*o.mass,twist=o.L-l.L,w=o.w;
  o.mass=l.mass;o.im=1/l.mass;o.inv_local=l.inverse_;o.mark_inertia();o.sync();o.w=w;o.L=o.R*(inverse(o.inv_local)*(transpose(o.R)*w));
  l.dv+=o.v-l.v-push*o.im;l.dw+=w-l.w-o.inv_world*twist;}
}
// The parts and their screws go at the step of the drive, also while the shell is in contact and takes finer ones: they feel the mean of what it did in that
// time. A clamped joint springs some hundredths of a millimetre before it slips, and within a quarter of that step even 1000 g move a part no farther; seen
// one by one, such peaks would tear off what no real one does, and the finer the step, the more.
void Car::holding(double h,bool on_plate){
 auto& a=held;if(!a.any() || aligning)return;
 a.owed+=h;for(int k=0;k<2;k++)a.blow[k]+=door_force[k]*h;
 // More than a dozen of them is a wreck. There they go twice as far in a step while it is shaken by more than 20 g, or a running engine pulls at one of them as hard,
 // four times below that and eight below 3 g:
 // what comes loose stays within the scatter of the drives.
 const bool wreck=a.h.loose_count>12;int pace=1;
 if(a.owed<parts_step-1e-9 && (impact_window>0 || wreck))return;
 if(wreck){const double g=std::max({norm(body.v-a.before_v[0]),motor.im?norm(motor.v-a.before_v[5]):0.,norm(a.blow[0]+a.blow[1])/body.mass})/a.owed;a.shaken=std::max(g,a.shaken*std::exp(-h/.01));pace=a.shaken>196?2:a.shaken>29?4:8;
  if(a.h.driven>0)pace=std::clamp(int(1/(4*a.h.driven*parts_step)),2,pace);}      // a load that goes to and fro is met at least four times in each turn, but for the quickest

 if(a.owed<parts_step*pace-1e-9 && (impact_window>0 || wreck))return;
 h=a.owed;a.owed=0;const V blow[2]={a.blow[0]/h,a.blow[1]/h};a.blow[0]=a.blow[1]={};
 const Body* on[6]={&body,&c[0].b,&c[1].b,&c[2].b,&c[3].b,motor.im?&motor:&body};
 const V centre[6]={cg,c[0].centre,c[1].centre,c[2].centre,c[3].centre,motor.im?setup->engine_pos:cg};
 V v[6];for(int b=0;b<6;b++){v[b]=on[b]->v;a.h.bases[b].at=centre[b];}
 if(a.started)for(int b=0;b<6;b++){const M back=transpose(on[b]->R);auto& x=a.h.bases[b];x.a=back*((v[b]-a.before_v[b])/h-gravity);x.alpha=back*((on[b]->w-a.before_w[b])/h);x.w=back*on[b]->w;x.own=back*((a.after_v[b]-a.before_v[b])/h);x.own_turn=back*((a.after_w[b]-a.before_w[b])/h);}
 for(int b=0;b<6;b++){a.before_v[b]=a.after_v[b]=v[b];a.before_w[b]=a.after_w[b]=on[b]->w;}
 if(!a.started){a.started=true;hold_signals(h);a.h.planned=false;return;}
 lids(h);a.fresh+=h;const bool news=a.fresh>=.005-1e-9;if(news){hold_signals(a.fresh);a.fresh=0;}
 if(!a.h.planned){a.h.plan();hold_joints(false);}
 air_since+=h;air_run+=h*norm(body.v-wind);
 a.h.count(h,news);
 // A blow on the outside of a panel goes through its fastening at once.
 for(int k=0;k<2;k++)if(dot(blow[k],blow[k])>0 && setup->door_slot[k]>=0){const V f=transpose(body.R)*blow[k];const double p[3]={f.x,f.y,f.z};for(int x=0;x<3;x++)a.h.signals[S_blow+3*k+x]={p[x],0,1};
  for(int p:a.touched)if(!a.h.pieces[p].loose && a.h.pieces[p].there && a.h.gives(p))a.h.release(p);
  for(int x=0;x<3;x++)a.h.signals[S_blow+3*k+x]={};}
 a.h.wake();
 if(!a.h.planned){a.h.plan();hold_joints(false);}
 {const V r=motor.im?setup->engine_pos:cg,d=transpose(body.R)*(motor.p-body.p),v=transpose(body.R)*(motor.v-body.velocity(motor.p-body.p));const M turn=transpose(body.R)*motor.R;const V at=cg+d;
  a.h.part(motor.im && adrift(),turn,at-turn*r,v,transpose(body.R)*(motor.w-body.w),at);}      // off its mounts the engine meets what is round it
 if(!a.h.planned){a.h.plan();hold_joints(false);}
 if(a.h.loose_count || a.h.between.open)hold_move(h,on_plate);
 else{a.h.last_h=0;for(auto& b:a.h.bases)b.force=b.moment={};repay(h);for(int k=0;k<2;k++)if(const auto& x=a.h.bases[k?5:0];dot(x.force,x.force)+dot(x.moment,x.moment)>0){Body& o=k?motor:body;o.impulse(o.R*(x.force*h),o.R*(x.moment*h));}for(int b=0;b<6;b++){a.after_v[b]=on[b]->v;a.after_w[b]=on[b]->w;}}
 a.wait+=h;if(a.wait>=.4-1e-9){hold_rest(a.wait);a.wait=0;}
}
void Car::repay(double h){                              // what shed() has lent goes back with the push of the loose parts
 for(int k=0;k<2;k++){auto& l=held.lent[k];if(!(dot(l.dv,l.dv)+dot(l.dw,l.dw)>0))continue;auto& x=held.h.bases[k?5:0];const Body& o=k?motor:body;const M back=transpose(o.R);
  x.force=x.force-back*l.dv*(o.mass/h);x.moment=x.moment-inverse(o.inv_local)*(back*l.dw)/h;l.dv=l.dw={};}
}
void Car::hold_move(double h,bool on_plate){
 auto& a=held;if(const V gust=wind-a.air;dot(gust,gust)>.25){a.air=wind;a.h.rouse();}
 auto& P=a.h.pieces;for(int p:a.h.nodes)P[p].push=P[p].twist={};
 // The air on parts that have left their place.
 const auto& air=setup->pieces;bool met=false;
 for(int i=0;i<int(air.size());i++)if(const auto& p=air[i];p.part>=0 && p.kind!=Piece::duct && P[p.part].there){const Stance at=stance(p);if(!at.moved)continue;
  if(!met){meet_air();met=true;}
  auto& r=P[P[p.part].root];const Panel now=stand(p,at);AirLoad f=piece_air(i,at);const double load=norm(f.force),swing=eddy(air_run,std::sqrt(p.panel.area()));
  f.force=f.force*(1+swing)+now.ahead*(.5*swing*load);const M turn=transpose(r.R);r.push+=turn*f.force;r.twist+=turn*(cross(now.at-(r.c+r.x),f.force)+f.moment);}
 Body* on[6]={&body,&c[0].b,&c[1].b,&c[2].b,&c[3].b,motor.im?&motor:&body};const V centre[6]={cg,c[0].centre,c[1].centre,c[2].centre,c[3].centre,motor.im?setup->engine_pos:cg};
 a.h.ground=[&](int b,V at)->phys::Floor{              // the road below a point of a base
  const Body& o=*on[b];const V arm=o.R*(at-centre[b]),p=o.p+arm;int surface;const V floor={p.x,terrain(road,p,surface,on_plate),p.z},up=on_plate?V{0,1,0}:surface_normal(road,p);const M back=transpose(o.R);
  return {centre[b]+back*(floor-o.p),back*up,back*-(o.v+cross(o.w,arm))};};
 // The same, asked again only when the point has gone a centimetre along the ground; until then it is the plane that it was there.
 a.h.ground_near=[&](int b,V at,V& asked,V& floor,V& up)->phys::Floor{
  const Body& o=*on[b];const V arm=o.R*(at-centre[b]),p=o.p+arm;if(const double x=p.x-asked.x,z=p.z-asked.z;up.y==0 || x*x+z*z>1e-4){int surface;asked=p;floor={p.x,terrain(road,p,surface,on_plate),p.z};up=on_plate?V{0,1,0}:surface_normal(road,p);}
  const M back=transpose(o.R);const V on_it={p.x,floor.y-((p.x-floor.x)*up.x+(p.z-floor.z)*up.z)/up.y,p.z};return {centre[b]+back*(on_it-o.p),back*up,back*-(o.v+cross(o.w,arm))};};
 a.h.above=[&](int b,V at){const Body& o=*on[b];const V p=o.p+o.R*(at-centre[b]);int surface;return p.y-terrain(road,p,surface,on_plate);};
 bool used[6]{};for(int p:a.h.nodes)used[P[p].base]=true;
 if(a.h.between.open)used[0]=used[5]=true;
 for(int b=0;b<6;b++)if(used[b]){a.h.bases[b].mass=on[b]->mass;a.h.bases[b].inertia=inverse(on[b]->inv_local);}
 for(int k=0;k<2;k++){auto& x=a.h.bases[k?5:0];const Body& o=k?motor:body;const M back=transpose(o.R);x.a=x.a-back*a.lent[k].dv/h;x.alpha=x.alpha-back*a.lent[k].dw/h;}
 a.h.left.clear();a.h.move(h);a.h.ground=nullptr;a.h.above=nullptr;a.h.ground_near=nullptr;repay(h);
 for(int b=0;b<6;b++){const auto& x=a.h.bases[b];if(dot(x.force,x.force)+dot(x.moment,x.moment)>0)on[b]->impulse(on[b]->R*(x.force*h),on[b]->R*(x.moment*h));}
 for(int b=0;b<6;b++){a.after_v[b]=on[b]->v;a.after_w[b]=on[b]->w;}
 // As long as it is inside the outline of the shell a loose part stays among the others and meets them; a body of its own would fly through its own housing.
 const Box shell=hull();bool lighter=false;for(int p:std::vector<int>(a.h.left))if(const auto& r=P[p];r.there && r.loose){
  const V at=transpose(body.R)*(on[r.base]->point(a.h.place(p,r.centre)-centre[r.base])-body.p)-shell.centre;if(std::abs(at.x)<shell.half.x && std::abs(at.y)<shell.half.y && std::abs(at.z)<shell.half.z)continue;
  lighter|=let_go(p);}
 if(lighter)mass_update();
 if(!a.h.planned){a.h.plan();hold_joints(false);}
}
// The air works at the middle of every panel: outwards, and along it. A curved region of the skin is also pulled across, and turned. A panel that moves on its own gets the air of its new place in hold_move() instead.
void Car::air_pushes(){
 auto& a=held;if(!a.any())return;
 auto& all=a.h.pushes;all.resize(a.given);const auto& air=setup->pieces;
 for(int i=0;i<int(air.size());i++)if(const auto& p=air[i];p.part>=0 && p.part<int(a.h.pieces.size()) && p.kind!=Piece::duct)for(int k=0;k<2;k++){
  phys::Push q;q.piece=p.part;q.signal=S_air+2*i+k;q.air=true;q.force=k?p.panel.ahead:p.panel.out;q.moment=cross(p.panel.at-a.h.pieces[p.part].centre,q.force);all.push_back(q);
  if(k || p.region<0 || p.region>=16)continue;
  q.signal=S_skin+4*p.region;q.force=cross(p.panel.out,p.panel.ahead);q.moment=cross(p.panel.at-a.h.pieces[p.part].centre,q.force);all.push_back(q);
  for(int x=0;x<3;x++){q.signal++;q.force={};q.moment={double(x==0),double(x==1),double(x==2)};all.push_back(q);}}
 for(int i=S_air;i<S_skin+64;i++)a.h.signals[i]={};
 a.h.heard_of=~std::size_t(0);a.h.planned=false;
}
// Nothing holds this piece any more: it goes its own way as a body of the world, with all that still hangs on it. Whoever lets go of all that he has to calls mass_update()
// once, if any of them says so, and plans afresh.
bool Car::let_go(int piece){
 auto& a=held;auto& P=a.h.pieces;const int b=P[piece].base;const Body& on=b==0?body:b<5?c[b-1].b:motor.im?motor:body;const V hub=b==0?cg:b<5?c[b-1].centre:motor.im?setup->engine_pos:cg;
 const auto all=a.h.company(piece);MassProperties built;V com{},pace{};double mass=0;
 for(int q:all){const auto& p=P[q];mass+=p.mass;built.add(p.mass,p.centre,diag(p.inertia));com+=a.h.place(q,p.centre)*p.mass;const auto& r=P[p.root];pace+=(a.h.flies(q,transpose(on.R)*on.w)+cross(transpose(on.R)*on.w+a.h.turnpace(q),a.h.place(q,p.centre)-(r.c+r.x)))*p.mass;}
 if(mass<=0){for(int q:all)P[q].there=false;a.h.planned=false;return false;}
 piece=*std::max_element(all.begin(),all.end(),[&](int x,int y){return P[x].mass<P[y].mass;});const auto& root=P[P[piece].root];      // a door that takes a hinge leaf along is still the door
 com=com/mass;pace=pace/mass;const M I=built.central();Debris d;d.part=piece;d.centre=built.centre();d.inertia={I.x.x,I.y.y,I.z.z};d.counted=b==0;
 const auto& i=d.inertia;const double k=1.5/mass;d.half={std::sqrt(std::max(1e-5,k*(i.y+i.z-i.x))),std::sqrt(std::max(1e-5,k*(i.x+i.z-i.y))),std::sqrt(std::max(1e-5,k*(i.x+i.y-i.z)))};      // the box with the same inertia
 d.b.q=on.q*root.q;d.b.set_mass(mass,diag(d.inertia));d.b.p=on.point(com-hub);d.b.v=on.v+on.R*pace;const V w=on.w+on.R*a.h.turnpace(piece);d.b.L=d.b.R*(diag(d.inertia)*(transpose(d.b.R)*w));d.b.sync();
 for(const auto& p:setup->pieces)if(p.kind!=Piece::duct && p.kind!=Piece::cover && std::find(all.begin(),all.end(),p.part)!=all.end()){Panel q=p.panel;q.at=q.at-d.centre;d.sails.push_back(q);}
 for(auto& s:a.h.screws)for(int q:all)if(s.part==q || s.host==q){s.turns=s.clamp=0;if(s.good>0)s.good=-1;break;}
 for(int q:all)P[q].there=P[q].loose=false;
 a.h.planned=false;debris.push_back(d);return d.counted;
}

// ---------- the boundary ----------
#define X(name,count) +count
static constexpr int widths[]={0
#include "hold_piece.def"
,0
#include "hold_screw.def"
,0
#include "hold_tie.def"
,0
#include "hold_shape.def"
,0
#include "hold_push.def"
,0
#include "hold_row.def"
,0
#include "hold_seat.def"
,0
#include "hold_knob.def"
,0
#include "hold_machine.def"
,0
#include "hold_stack.def"
};
#undef X
static Screw read_screw(const double*& r,double& band,double& want){
 Screw s;auto next=[&]{return *r++;};s.part=int(next());s.host=int(next());s.joint=int(next());s.row=int(next());s.at=vec(r);r+=3;s.axis=vec(r);r+=3;
 s.d=next();s.pitch=next();s.area=next();s.modulus=next();const double under=next();s.length=next();s.rate=next();s.yield=next();s.ultimate=next();s.endurance=next();s.room=next();s.seat=next();s.mu=next();s.hole=next();s.lock=next();s.flatten=next();s.creep=next();
 band=next();s.ring=next();s.stick=next();s.keeps=next();s.gives=next();s.fades=next();want=next();s.turns=next();s.clamp=next();s.good=next();s.used=next();s.bed=next();s.done=next();
 s.locked=next();s.rub=next();s.cross=next();s.thread=next();s.pressed=next();if(s.gives>0)s.pressed=std::max(s.pressed,s.clamp);s.phi=std::clamp(phys::pull_share(s,under),.01,.9);return s;
}
constexpr int SCREW_STATE=11;      // the last numbers of hold_screw.def
static double* screw_state(const Screw& s,double* o){for(double x:{s.turns,s.clamp,s.good,s.used,s.bed,s.done,s.locked,s.rub,s.cross,s.thread,s.pressed})*o++=x;return o;}
static bool read_holdings(Holdings& a,const double* const tables[10],const int counts[10]){
 for(int t=0;t<10;t++){if(counts[t]<0 || counts[t]>100000 || (counts[t] && !tables[t]))return false;for(long i=0;i<long(counts[t])*widths[t];i++)if(!std::isfinite(tables[t][i]))return false;}
 const int n=counts[0],m=counts[1];auto in=[](double x,int count,bool none=false){return x>=(none?-1:0) && x<count;};
 auto& h=a.h;h.size(n,m);a.want.resize(m);const double* r=tables[0];
 for(auto& p:h.pieces){p.mass=r[0];p.centre=vec(r+1);p.inertia=vec(r+4);p.base=int(r[7]);p.lies=int(r[8]);p.there=r[9]>0;p.fixed=r[10]>0;p.within=int(r[12])-1;p.fits=r[13]>0;p.leaves=vec(r+14);if(r[11]>=1 && r[11]<16)a.panel[int(r[11])].push_back(int(&p-h.pieces.data()));if(!in(p.base,6) || !in(p.lies,n,true) || !in(p.within,n,true) || !(p.mass>=0))return false;r+=widths[0];}
 r=tables[1];for(int i=0;i<m;i++){h.screws[i]=read_screw(r,h.band[i],a.want[i]);const auto& s=h.screws[i];if(!in(s.part,n) || !in(s.host,n) || !in(s.joint,nj,true) || !(s.area>0 && s.rate>0 && s.pitch>0 && s.length>0 && s.d>0 && a.want[i]>0))return false;}
 r=tables[2];for(int i=0;i<counts[2];i++,r+=widths[2]){Tie t;t.kind=int(r[0]);t.b=int(r[1]);t.a=int(r[2]);t.at=vec(r+3);t.to=vec(r+6);t.axis=unit(vec(r+9));t.room=r[12];t.reach=r[13];t.rate=r[14];t.yield=r[15];t.strength=r[16];t.open=r[17]>0;t.rod=r[18];t.bush=r[19];t.lag=r[20];t.set=r[21];t.gone=r[22]>0;t.area=r[23];t.limit=r[24];t.used=r[25];t.by=int(r[26])-1;if(t.by>=counts[1])return false;if(t.area>0 && !(t.limit>0))return false;if(!in(t.b,n) || !in(t.a,n) || t.a==t.b || !in(t.kind,4) || !(t.rate>0))return false;h.ties.push_back(t);}
 r=tables[3];{std::vector<int> drawn;for(int i=0;i<counts[3];i++)if(int(r[i*widths[3]+1])==phys::Bulk::drawn)drawn.push_back(int(r[i*widths[3]+17]));phys::surfaces().ready(std::move(drawn));}
 for(int i=0;i<counts[3];i++,r+=widths[3]){phys::Bulk s;s.piece=int(r[0]);s.kind=int(r[1]);s.at=vec(r+2);s.half=vec(r+5);const V x=vec(r+8),y=vec(r+11),z=vec(r+14);s.turn=M{x,y,z};s.metal=s.kind==phys::Bulk::drawn?int(r[17]):-1;if(!in(s.piece,n) || !in(s.kind,4) || (s.metal>=0 && !phys::surfaces().get(s.metal)) || !(s.half.x>0 && s.half.y>0 && s.half.z>0))return false;h.shapes.push_back(s);}
 r=tables[4];for(int i=0;i<counts[4];i++,r+=widths[4]){phys::Push p;p.piece=int(r[0]);p.screw=int(r[1]);p.signal=int(r[2]);p.follows=p.signal==S_lid || p.signal==S_lid+1;p.air=r[3]>0;p.force=vec(r+4);p.moment=vec(r+7);if(!in(p.piece,n,true) || !in(p.screw,m,true) || !in(p.signal,signal_count) || (p.piece<0)==(p.screw<0))return false;h.pushes.push_back(p);
  if(p.piece>=0 && p.signal>=S_blow && p.signal<S_blow+6 && std::find(a.touched.begin(),a.touched.end(),p.piece)==a.touched.end())a.touched.push_back(p.piece);}
 for(int g=0;g<24;g++){phys::Push p;p.follows=true;p.signal=S_grip+g;(&(g%6<3?p.force:p.moment).x)[g%3]=1;h.pushes.push_back(p);}      // the hands, see bench.cpp
 for(int b=0;b<2;b++)for(int k=int(h.pushes.size())-1;k>=0;k--)if(h.pushes[k].signal==S_lid+b && h.pushes[k].piece>=0)a.lid[b]=k;
 a.given=h.pushes.size();
 r=tables[5];a.rows.resize(counts[5]);for(auto& row:a.rows){std::memcpy(&row.data,r,sizeof row.data);r+=widths[5];if(!in(row.data.joint,nj))return false;}
 for(int i=0;i<m;i++){const int k=h.screws[i].row;if(!in(k,counts[5],true))return false;if(k>=0)a.rows[k].screws.push_back(i);}
 a.rows_of.assign(nj,{});for(int k=0;k<int(a.rows.size());k++)a.rows_of[int(a.rows[k].data.joint)].push_back(k);
 for(const auto& row:a.rows)if(row.screws.empty())return false;
 if(counts[6]!=nj)return false;
 a.seats.resize(nj);std::memcpy(a.seats.data(),tables[6],sizeof(HoldSeat)*nj);
 r=tables[7];a.knobs.resize(counts[7]);for(auto& k:a.knobs){std::memcpy(static_cast<void*>(&k),r,widths[7]*sizeof(double));r+=widths[7];if(!in(k.lock,m) || !in(k.joint,nj,true) || !(k.diameter>0 && k.pitch>0))return false;}
 if(counts[8]!=1)return false;
 r=tables[9];for(int i=0;i<counts[9];i++,r+=2){if(!in(r[0],n) || !in(r[1],n))return false;h.stack.push_back({int(r[0]),int(r[1])});}
 std::memcpy(&a.machine,tables[8],sizeof a.machine);h.signals.assign(signal_count,{});a.last.resize(nj);
 for(const auto& p:h.pieces)if(!p.fixed && p.there && p.lies>=0 && !h.pieces[p.lies].there && std::none_of(h.screws.begin(),h.screws.end(),[&](const Screw& s){return &h.pieces[s.part]==&p;}))return false;
 return true;
}
extern "C" {
int car_hold(World* w,int i,const double* const tables[10],const int counts[10]){
 if(!w || i<0 || std::size_t(i)>=w->cars.size() || !w->cars[i].active || !tables || !counts)return -1;
 try{Holdings a;if(!read_holdings(a,tables,counts))return -1;
  auto& car=w->cars[i];for(const auto& p:car.setup->pieces)if(p.part>=int(a.h.pieces.size()))return -1;
  a.wait=.05*(i%8);                                    // not all cars look after their screws in the same step
  car.held=std::move(a);car.air_pushes();car.held.h.survey();car.held.h.plan();car.aero_age=0;car.drain();for(auto& s:car.seen)for(auto& e:s)e={};car.hold_joints(true);return 0;}catch(...){return -1;}
}
int car_seat(World* w,int i,int j,const double seat[4]){
 if(!w || !seat || i<0 || std::size_t(i)>=w->cars.size() || !w->cars[i].active || j<0 || j>=nj || !w->cars[i].held.any())return -1;
 std::memcpy(&w->cars[i].held.seats[j],seat,sizeof(HoldSeat));w->cars[i].calm=0;w->cars[i].hold_joints(false);return 0;
}
int car_work(World* w,int i,const double* loads,double seconds){
 if(!w || !loads || i<0 || std::size_t(i)>=w->cars.size() || !w->cars[i].active || !w->cars[i].held.any() || !(seconds>0))return -1;
 auto& c=w->cars[i];c.calm=0;if(!c.held.h.planned)c.held.h.plan();
 for(int j=0;j<nj;j++){const double* r=loads+6*j;auto& e=c.seen[0][j];e.peak=std::max(e.peak,r[0]);e.slip+=r[1];e.low=std::min(e.low,r[3]);e.high=std::max(e.high,r[4]);e.shear=std::max(e.shear,r[5]*r[5]);if(r[2]>0)c.joints[j].broken=true;}
 c.hold_rest(seconds);c.hold_joints(false);return 0;
}
int car_holds(const World* w,int i,int* out){
 if(!w || !out || i<0 || std::size_t(i)>=w->cars.size() || !w->cars[i].active)return -1;
 const auto& a=w->cars[i].held;out[0]=int(a.h.screws.size());out[1]=int(a.h.pieces.size());out[2]=int(a.knobs.size());return out[1];
}
int car_held(const World* w,int i,double* screws,double* parts,double* knobs){
 if(!w || i<0 || std::size_t(i)>=w->cars.size() || !w->cars[i].active)return -1;
 const auto& a=w->cars[i].held;
 if(screws)for(const auto& s:a.h.screws)screws=screw_state(s,screws);
 if(parts)for(int k=0;k<int(a.h.pieces.size());k++){const auto& p=a.h.pieces[k];const bool own=p.there && p.root>=0 && a.h.pieces[p.root].node>=0;const auto& r=own?a.h.pieces[p.root]:p;
  *parts++=p.there;*parts++=own;put(parts,p.way+(own?r.place(p.centre)-p.centre:V{}));put(parts+3,p.turned+(own?V{r.q.x,r.q.y,r.q.z}*(r.q.w<0?-2.:2.):V{}));parts+=6;*parts++=own?norm(a.h.speed(k,p.centre)):0;*parts++=k<int(a.h.limit.size())?std::min(1e6,a.h.limit[k]):1e6;
  const bool leads=own && p.root==k;*parts++=p.beaten;*parts++=double(p.beats);*parts++=leads?p.m:0;}
 if(knobs)for(const auto& k:a.knobs)*knobs++=k.turned;
 return int(a.h.pieces.size());
}
// Where the parts are that are not in their place, for a picture of them. A row for each: part, the part that leads what moves as one, then the motion of
// the whole space that brings it from its place to where it is: shift in m and the three last numbers of its quaternion, whose first is positive. The
// leader is -1 for a part that is not there. Less than half a millimetre is left out.
int car_moving(const World* w,int i,double* out,int most){
 if(!w || !out || i<0 || std::size_t(i)>=w->cars.size() || !w->cars[i].active)return -1;
 const auto& a=w->cars[i].held.h;int n=0;
 const bool all=!a.planned;const int count=int(all?a.pieces.size():a.strays.size());
 for(int at=0;at<count && n<most;at++){const int k=all?at:a.strays[at];
  const auto& p=a.pieces[k];double* o=out+8*n;
  if(!p.there){std::fill(o,o+8,0.);o[0]=k;o[1]=-1;n++;continue;}
  const bool own=p.root>=0 && a.pieces[p.root].node>=0;
  if(!own && dot(p.way,p.way)<24e-8 && dot(p.turned,p.turned)<96e-8)continue;        // most parts of a sound car
  const auto& r=own?a.pieces[p.root]:p;const V t=p.turned*.5;
  phys::Q q=phys::normalized((own?r.q:phys::Q{})*phys::Q{1,t.x,t.y,t.z});if(q.w<0)q={-q.w,-q.x,-q.y,-q.z};
  const V to=(own?r.place(p.centre):p.centre)+p.way;if(norm(to-p.centre)<5e-4 && norm(V{q.x,q.y,q.z})<5e-4)continue;
  o[0]=k;o[1]=own?p.root:k;put(o+2,to-phys::basis(q)*p.centre);put(o+5,V{q.x,q.y,q.z});n++;}
 return n;
}
// Hinge pins, latches, seals, straps, hoses: the parts b and a, the hardest load so far in N, how far it has stretched in m, the share of its life that is gone, and whether it is.
int car_ties(const World* w,int i,double* out,int most){
 if(!w || !out || i<0 || std::size_t(i)>=w->cars.size() || !w->cars[i].active)return -1;
 int n=0;for(const auto& t:w->cars[i].held.h.ties){if(n>=most)break;double* r=out+6*n++;r[0]=t.b;r[1]=t.a;r[2]=t.most;r[3]=t.set;r[4]=t.used;r[5]=t.gone;}
 return n;
}
int joint_state(const double* rows,int n,const double* screws,int m,const double seat[4],double* each,double out[6]){
 if(n<1 || n>8 || m<1 || !rows || !screws || !seat || !out)return -1;
 try{std::vector<Screw> s(m);std::vector<double> want(m);std::vector<ScrewRow> r(n);const double* p=screws;double band;for(int i=0;i<m;i++){s[i]=read_screw(p,band,want[i]);if(s[i].row<0 || s[i].row>=n)return -1;r[s[i].row].screws.push_back(i);}
  JointState e[8];bool open[8];const ScrewRow* at[8];for(int k=0;k<n;k++){std::memcpy(&r[k].data,rows+k*widths[5],sizeof(HoldRow));if(r[k].screws.empty())return -1;e[k]=row_state(r[k],s,want,open[k]);at[k]=&r[k];
   if(each){*each++=!open[k];*each++=e[k].stiff;*each++=e[k].play;*each++=e[k].bend;*each++=e[k].strength;*each++=e[k].clamp;}}
  HoldSeat q;std::memcpy(&q,seat,sizeof q);const auto o=join(e,open,at,n,q);const double x[6]={o.stiff,o.play,o.bend,o.strength,o.clamp,o.hold};std::copy(x,x+6,out);return 0;}catch(...){return -1;}
}
// Turn a screw, or find the turns for a clamp: the same law for the hands in the workshop. `in`: a row of hold_screw.def, changed in place.
int screw_turn(double* row,double turns){
 const double* p=row;double band,want;Screw s=read_screw(p,band,want);if(!std::isfinite(turns))return -1;phys::turn(s,turns);screw_state(s,row+(p-row)-SCREW_STATE);return 0;
}
// N that `other` loses when screw `s` has gained clamp over `before` on their gasket.
double screw_gives(const double* s,const double* other,double before){double band,want;const Screw a=read_screw(s,band,want),b=read_screw(other,band,want);return phys::gasket_takes(a,b,before);}
double screw_turns_for(const double* row,double clamp){double band,want;const Screw s=read_screw(row,band,want);return phys::turns_at(s,clamp);}
}
