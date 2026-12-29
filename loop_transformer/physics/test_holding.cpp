// Proofs for screws and loose pieces: known cases, and the same joint once tight and once in motion.
#include <chrono>
#include <cstdlib>
#include <iostream>
#include <random>
#include "holding.hpp"
#include "volume.hpp"
using namespace phys;
static void check(bool ok,const char* what){if(!ok){std::cerr<<"FAILED "<<what<<"\n";std::exit(1);}}
static void near(double a,double b,double e,const char* what){if(!(std::abs(a-b)<=e)){std::cerr<<what<<": "<<a<<" against "<<b<<" +- "<<e<<"\n";std::exit(1);}}
static Screw m8(double clamp,double length=.03){
 Screw s;s.length=length;s.rate=.25*s.modulus*s.area/(length+.8*s.d);s.flatten=0;turn(s,turns_at(s,clamp));return s;}
// W. Eccles, Tribological Aspects of the Self-Loosening of Threaded Fasteners, thesis, UCLan 2010. Machine after Junker, M8, 15 kN, +-.65 mm, 12.5 Hz.
// Read by eye from figure 7.11 (one plain nut; thousands of N against cycles), figure 5.3a (all plain nuts) and figure 5.5h (nylon ring).
static void junker(){
 const double read[][2]={{10,13},{20,11.6},{28,9.5},{40,7},{50,5.2},{60,3.9},{80,1.8},{100,.9}};
 auto run=[](Screw s,double reach,int cycles){for(int c=0;c<cycles*200;c++)follow(s,{reach*std::sin(2*pi*c/200),0,0},s.clamp);return s.clamp/1e3;};
 for(auto& p:read){const double now=run(m8(15e3),.65e-3,int(p[0]));std::cout<<"  "<<p[0]<<" cycles: "<<now<<" kN, measured "<<p[1]<<"\n";near(now,p[1],4.5,"plain nut, one curve");}
 int half=0;while(run(m8(15e3),.65e-3,half)>7.5)half++;check(half>=20 && half<=170,"half of the clamp is lost within the spread of all plain nuts (30 to 160 cycles)");
 Screw nylon=m8(15e3);nylon.lock=.27;const double rest=run(nylon,.65e-3,1000);std::cout<<"  nylon ring keeps "<<rest<<" kN, measured .5 to 1.5\n";check(rest>.5 && rest<1.6,"a nylon ring stops the loss late");
 near(run(m8(15e3),.2e-3,1000),15,1e-9,"below the critical slip nothing turns");check(run(m8(15e3,.05),.65e-3,300)>14.9,"a long shank follows by bending");
 Screw glued=m8(300);glued.lock=13;near(run(glued,.65e-3,1000),.3,1e-9,"thread lock");
}
static void screw(){
 Screw s=m8(12e3);near(s.clamp,12e3,1e-6,"clamp");turn(s,2);check(s.good==0 || s.clamp>s.yield,"past the yield load");Screw t=m8(12e3);turn(t,4);check(t.good==0,"it breaks");
 Screw few;few.seat=3;few.ultimate=3e4;few.yield=2.5e4;few.rate=5e7;few.turns=0;few.seat=10;turn(few,2);check(few.clamp==0,"not seated yet");
 near(m8(9e3).thread_room(),84e-6,2e-6,"clearance of M8, ISO 965");
}
// A screw in the hands: why it stops, a crossed thread, its lock, its oil, and the gasket beneath it.
static void turning(){
 const auto fresh=[]{Screw s=m8(1);s.turns=.05;s.clamp=0;return s;};const double torque=25,moment_of=rubs(fresh())+fresh().pitch/(2*pi);
 Screw s=fresh();Pull o=pull(s,torque,3);check(o.why==Stop::turned && !o.met && std::abs(o.turns-3)<1e-9,"it runs in freely");
 o=pull(s,torque,99);check(o.why==Stop::reached && o.met && !o.flowed,"it stops at the moment");near(s.clamp,torque/moment_of,1,"clamp of a torque");
 o=pull(s,.9*torque,1);check(o.why==Stop::reached && o.turns==0,"it stands against less");o=pull(s,-.5*resists(s,-1),1);check(o.turns==0,"nor back");
 Screw t=s;o=pull(t,-torque,99);check(o.why==Stop::out && t.turns==0 && t.good==1,"it comes out");
 t=s;o=pull(t,1.8*torque,.2);check(o.flowed || o.why==Stop::broke,"its shank flows");t=s;o=pull(t,10*torque,99);check(o.why==Stop::broke && t.good==0,"it breaks");
 // The moment does not depend on the slices of the way.
 t=fresh();for(int i=0;i<4000;i++)pull(t,torque,.01);near(t.clamp,s.clamp,1,"slices");
 // Half a pitch over the width of M8 is 4.5 degrees, less the clearance.
 check(s.straight()>.06 && s.straight()<.0782,"lean");
 for(bool crossed:{false,true}){t=fresh();bite(t,.05,crossed?.1:.05);check((t.cross>0)==crossed,"crossed");pull(t,torque,4);
  std::cout<<"  lean "<<(crossed?.1:.05)<<": "<<resists(t,1)<<" N m after 4 turns";o=pull(t,torque,99);std::cout<<", "<<t.clamp/1e3<<" kN at "<<torque<<" N m, thread "<<t.thread<<(o.why==Stop::stripped?", stripped":"")<<"\n";
  check(crossed?t.thread<.51 && t.clamp<.95*s.clamp:t.thread==1 && std::abs(t.clamp/s.clamp-1)<1e-3,"what a crossed thread does");}
 t=fresh();bite(t,.05,.1);pull(t,torque,.2);pull(t,-torque,9);check(t.turns==0 && t.cross==0 && t.thread>.97,"back at once and it is well");
 // Locks: by the turns back only.
 t=s;t.lock=13;t.keeps=.25;near(resists(t,-1)-resists(s,-1),13,1e-9,"lock");pull(t,-1e3,1);near(t.locked,std::exp(-4.),1e-9,"broken lock");const double left=t.locked;pull(t,torque,99);near(t.locked,left,1e-12,"turning on does not harm it");
 t=fresh();t.rub=.75;pull(t,torque,99);near(t.clamp/s.clamp,moment_of/(.75*rubs(s)+s.pitch/(2*pi)),1e-3,"paste");
 // Two screws on a soft gasket.
 Screw a=fresh(),b=fresh();a.gives=b.gives=.1;b.at={.12,0,0};auto on=[&](Screw& x,Screw& y,int slices){for(int i=0;i<slices;i++){const double was=std::max(x.pressed,x.clamp);pull(x,torque,slices>1?.02:99);const double lost=gasket_takes(x,y,was);if(lost>0)flattened(y,lost);}};
 on(a,b,1);on(b,a,1);const double first=a.clamp;near(first/s.clamp,1-.1*std::exp(-1.),1e-3,"the first one gives way");on(a,b,1);on(b,a,1);near(a.clamp,s.clamp,1,"after the second round none");near(b.clamp,s.clamp,1,"nor the other");
 a=fresh(),b=fresh();a.gives=b.gives=.1;b.at={.12,0,0};on(a,b,800);on(b,a,800);near(a.clamp,first,2,"nor do slices matter there");
}
// A plate of 2 kg on four screws, base at rest or shaken.
static Holding plate(double clamp,bool loose=false,double mass=2){
 Holding h;h.size(2,4);h.signals.assign(1,{});h.pieces[0].fixed=h.pieces[0].there=h.pieces[1].there=true;auto& p=h.pieces[1];p.mass=mass;p.centre={0,.02,0};p.inertia=V{1,2,1}*(mass*.0033);
 for(int i=0;i<4;i++){auto s=m8(clamp);s.part=1;s.host=0;s.at={i&1?.08:-.08,0,i&2?.08:-.08};h.screws[i]=s;}
 p.loose=loose;return h;
}
static void shake(Holding& h,V a,double hertz,double seconds,double step=.0005,std::function<void(double)> look={}){
 const int n=int(std::lround(seconds/step));for(int i=0;i<n;i++){const double t=i*step;h.bases[0].a=V{0,9.81,0}+a*std::sin(2*pi*hertz*t);if(!h.planned)h.plan();h.wake();h.count(step);h.move(step);if((i+1)%400==0)h.rest(400*step);if(look)look(t);}
}
static double sum(const Holding& h){double c=0;for(auto& s:h.screws)c+=s.clamp;return c;}
static void switching(){
 // The same joint, tight and as a body in motion: the same clamp, the same place, no energy from nowhere.
 for(double clamp:{12e3,3e3}){auto a=plate(clamp),b=plate(clamp,true);b.pieces[1].patience=1e9;
  double far=0,fast=0;shake(a,{30,0,0},20,1);shake(b,{30,0,0},20,1,.0005,[&](double){far=std::max(far,norm(b.pieces[1].x));fast=std::max(fast,norm(b.pieces[1].v));});
  check(!a.pieces[1].loose,"holds");near(sum(a),sum(b),1e-6*sum(a),"clamp, tight against moving");
  double k=0;for(int i=0;i<4;i++){auto& s=b.screws[i];k+=.7*b.back_rate(s);}
  const double give=2*30/k*4;check(far<give+2e-6,"it moves no further than its screws give");std::cout<<"  moving joint strays "<<far*1e6<<" um, "<<.5*2*fast*fast*1e6<<" uJ\n";}
 // Tight turns loose in the step in which friction is spent, and the slide begins from rest.
 auto h=plate(40);double at=-1,jump=0,before=0;shake(h,{25,0,0},5,.05,.0005,[&](double t){if(at<0 && h.pieces[1].loose){at=t;before=sum(h);jump=norm(h.pieces[1].x);}});
 const double grip=.15*(160-0*9.81*2)/2;near(25*std::sin(2*pi*5*at),grip,1.5,"it lets go at mu F / m");near(before,160,.5,"no clamp is lost by the switch");check(jump<2e-7,"no jump in place");
 // Slack screws unwind, tight ones do not.
 auto tight=plate(12e3),slack=plate(120);shake(tight,{120,60,0},35,5);shake(slack,{120,60,0},35,5);check(sum(tight)>.999*48e3,"tight stays");check(sum(slack)<.2*480,"slack runs away");
 std::cout<<"  slack plate after 5 s at 12 g: "<<sum(slack)/480*100<<" % of its clamp, turns left "<<slack.screws[0].turns<<" of "<<slack.screws[0].seat<<"\n";
}
static void resting(){
 // A blow sets a tight plate free, and what sits on it. Once it lies still it is tight again where it lies, with the same clamp for good, and nothing jumps.
 auto h=plate(3e3);h.size(3,5);h.pieces[2]=h.pieces[1];h.pieces[2].centre={0,.06,0};h.pieces[2].mass=.5;h.pieces[2].inertia=h.pieces[1].inertia*.25;auto s=m8(3e3);s.part=2;s.host=1;s.at={0,.04,0};h.screws[4]=s;
 bool free=false;double back=-1,jump=0,kept=0;V was{};
 for(int i=0;i<16000;i++){const double t=i*.0005;h.bases[0].a={t>.1 && t<.108?1500.:3*std::sin(130*t),9.81,0};if(!h.planned)h.plan();h.wake();h.count(.0005);h.move(.0005);if((i+1)%400==0)h.rest(.2);
  free|=h.pieces[1].loose;if(back<0 && t>.108 && !h.pieces[1].loose){back=t;kept=sum(h);}const auto& a=h.pieces[1];const V now=a.way+(a.loose?a.x:V{});if(t>.1085)jump=std::max(jump,norm(now-was)-norm(a.v)*.0005);was=now;}
 check(free,"the blow sets it free");check(back>0 && back<3,"it comes to rest");check(kept>.9*15e3,"the slide of one blow costs little");near(sum(h),kept,1e-3*kept,"and at rest it keeps its clamp");for(auto& x:h.screws)near(x.ease,1,0,"its faces stick afresh");
 std::cout<<"  a plate knocked loose lies tight again after "<<back-.1<<" s, largest step on the way "<<jump*1e6<<" um\n";check(jump<1e-5,"no jump when it comes to rest");
}
static void leaning(){
 // One screw, the weight 5 cm above the faces. Past the moment that opens the joint the part stands on the edge of its faces and levers the shank out: pull = moment / edge.
 Holding h;h.size(2,1);h.signals.assign(1,{});h.pieces[0].fixed=h.pieces[0].there=h.pieces[1].there=true;auto& p=h.pieces[1];p.mass=10;p.centre={0,.05,0};p.inertia={.01,.01,.01};p.loose=true;p.patience=1e9;
 auto s=m8(3e3);s.part=1;s.host=0;s.stick=.8;s.yield=1e5;s.ultimate=2e5;h.screws[0]=s;const double edge=s.edge(),kb=s.rate/(1-s.phi),kf=s.rate/s.phi;
 for(double moment:{70.,100.}){for(int i=0;i<8000;i++){h.bases[0].a={moment/.5*std::min(1.,i/4000.),9.81,0};h.move(.0005);}
  const double lean=2*std::abs(p.q.z),pull=moment/edge,want=((pull-3e3)/kb+(pull+98)/kf+2*3e3/kf)/edge;      // shank, edge, and the way until the faces have opened
  std::cout<<"  "<<moment<<" N m on one screw: leans "<<lean*1e3<<" mrad, by the lever "<<want*1e3<<"\n";near(lean,want,.1*want,"it leans as its shank stretches");}
}
static void housed(){
 // What lies loose in a housing stays in it, whatever shakes the housing.
 Holding h;h.size(2,0);h.signals.assign(1,{});h.pieces[0].fixed=h.pieces[0].there=h.pieces[1].there=true;auto& p=h.pieces[1];p.mass=1;p.inertia={.0017,.0017,.0017};
 h.shapes={{0,Bulk::hollow,{},{.1,.08,.12},{}},{1,Bulk::box,{},{.05,.05,.05},{}}};double out=0;h.pieces[1].within=0;
 shake(h,{200,150,90},7,3,.0005,[&](double){for(double x:{-.05,.05})for(double y:{-.05,.05})for(double z:{-.05,.05}){const V q=p.place({x,y,z});out=std::max({out,std::abs(q.x)-.1,std::abs(q.y)-.08,std::abs(q.z)-.12});}});
 check(!p.there || out<.004,"the housing keeps it in");std::cout<<"  loose in a housing at 25 g: "<<out*1e3<<" mm through the wall\n";
}
static void leaving(){
 // Two pieces fly and spin as one; the screw between them goes. Both go on from where they are, with all of the momentum and spin.
 Holding h;h.size(3,1);h.signals.assign(1,{});for(auto& p:h.pieces)p.there=true;h.pieces[0].fixed=true;auto& a=h.pieces[1];auto& b=h.pieces[2];
 a.mass=10;a.inertia={.3,.2,.4};a.centre={0,.5,0};b.mass=5;b.inertia={.05,.06,.07};b.centre={.4,.7,.2};a.loose=true;a.patience=1e9;
 auto s=m8(12e3);s.part=2;s.host=1;s.at={.3,.6,.1};h.screws[0]=s;h.plan();a.w={.8,-2,1.1};a.v={.3,.2,-.4};
 for(int i=0;i<800;i++)h.move(.0005);
 check(!b.loose,"one body");struct Sum {V p,l,spots[4];};
 auto sum=[&]{Sum q;for(int p:{1,2}){const auto& o=h.pieces[p];const auto& r=h.pieces[o.root];const V at=r.place(o.centre),v=r.v+cross(r.w,r.R*(o.centre-r.c));q.p+=v*o.mass;
  const M I=r.R*M{{o.inertia.x,0,0},{0,o.inertia.y,0},{0,0,o.inertia.z}}*transpose(r.R);q.l+=cross(at,v*o.mass)+I*r.w;for(int k=0;k<2;k++)q.spots[2*p-2+k]=r.place(o.centre+V{.1,.2,.3*k});}return q;};
 const auto was=sum();check(2*std::sqrt(a.q.x*a.q.x+a.q.y*a.q.y+a.q.z*a.q.z)>.5,"it has turned");h.screws[0].turns=h.screws[0].clamp=0;h.planned=false;h.plan();const auto now=sum();double jump=0;for(int k=0;k<4;k++)jump=std::max(jump,norm(now.spots[k]-was.spots[k]));
 check(b.loose && b.root==2,"two bodies");near(jump,0,1e-12,"nothing jumps");near(norm(now.p-was.p),0,1e-10,"momentum");near(norm(now.l-was.l),0,1e-10,"spin");
 std::cout<<"  a piece leaves a spinning one: jump "<<jump*1e9<<" nm, momentum "<<norm(now.p-was.p)<<", spin "<<norm(now.l-was.l)<<"\n";
}
static void dragging(){
 // A block hangs on a rope from a base that moves at 20 m/s and drags along the ground: friction of half its weight, all of it felt by the base.
 Holding h;h.size(2,0);h.signals.assign(1,{});h.pieces[0].fixed=h.pieces[0].there=h.pieces[1].there=true;auto& p=h.pieces[1];p.mass=10;p.centre={0,.052,-2};p.inertia={.017,.017,.017};
 h.shapes={{1,Bulk::box,{0,.052,-2},{.05,.05,.05},{}}};Tie t;t.kind=Tie::rope;t.b=1;t.a=0;t.at={0,.052,-1.95};t.to={0,.05,0};t.reach=2;t.rate=1e5;h.ties={t};
 auto& b=h.bases[0];b.a={0,9.81,0};h.ground=[](int,V p){return Floor{{p.x,0,p.z},{0,1,0},{0,0,-20}};};V sum{};int n=0;
 for(int i=0;i<8000;i++){h.move(.0005);if(i>=6000){sum+=b.force;n++;}}
 sum=sum/n;near(p.place(p.centre).y,.05,.001,"it lies on the ground");near(-sum.z/(10*9.81),.5,.02,"drag of friction on the base");near(sum.y/(10*9.81),1,.02,"the ground bears it, not the base");
 std::cout<<"  dragged block: "<<-sum.z<<" N of drag, "<<sum.y<<" N off the base, weight 98.1 N\n";
}
static void overlapping(){
 // A block that sits on two screws with its lower half 4 cm in the ground comes free: overlap that was there gives no force, or it would shoot up with
 // k*x^2/2 = 800 J a corner. Lifted by a screw that lets go and dropped, it lies on the ground like any other, and comes no deeper than it was.
 Holding h;h.size(2,1);h.signals.assign(1,{});h.pieces[0].fixed=h.pieces[0].there=h.pieces[1].there=true;auto& p=h.pieces[1];p.mass=10;p.centre={0,.01,0};p.inertia={.017,.017,.017};
 h.shapes={{1,Bulk::box,{0,.01,0},{.05,.05,.05},{}}};h.bases[0].a={0,9.81,0};h.ground=[](int,V q){return Floor{{q.x,0,q.z},{0,1,0},{}};};
 auto& s=h.screws[0];s.part=1;s.host=0;s.turns=0;h.plan();h.release(1);double most=0,low=1;
 for(int i=0;i<4000;i++){h.move(.0005);most=std::max(most,norm(p.v));low=std::min(low,p.place(p.centre).y);}
 check(most<.05,"overlap from before gives no push");check(low>.01-.002,"and it comes no deeper");
 std::cout<<"  comes free 4 cm in the ground: fastest "<<most<<" m/s, sinks "<<(.01-low)*1e3<<" mm\n";
}
static void bouncing(){
 // A free block on a shaken table (perfectly inelastic, Mehta and Luck, Phys. Rev. Lett. 65, 393, 1990): it leaves the table only above 1 g, at the phase asin(1/G).
 auto table=[](double g,double seconds,double& first,double& high){Holding h;h.size(2,0);h.signals.assign(1,{});h.pieces[0].fixed=h.pieces[0].there=h.pieces[1].there=true;auto& p=h.pieces[1];p.mass=1;p.centre={0,.05,0};p.inertia={.0017,.0017,.0017};
  h.shapes={{0,false,{0,-.05,0},{.5,.05,.5},{}},{1,false,{0,.05,0},{.05,.05,.05},{}}};first=-1;high=0;const double f=10,step=.00025;double start=0;
  for(int i=0;i<int(seconds/step);i++){const double t=i*step,a=-g*9.81*std::sin(2*pi*f*t);h.bases[0].a={0,9.81+(t<.2?0:a),0};h.move(step);if(t==0)start=0;if(t>.2){if(first<0 && p.x.y>start+2e-5)first=t-.2;high=std::max(high,p.x.y-start);}else start=p.x.y;}
  return h;};
 double first,high;table(.9,1,first,high);check(first<0,"below 1 g it stays down");table(1.05,1,first,high);check(first>0,"just above 1 g it lifts");
 table(1.5,1,first,high);check(first>0,"above 1 g it bounces");const double leave=std::asin(1/1.5)/(2*pi*10);
 // Free flight against the table: the height is that of the formula.
 double most=0;const double W=2*pi*10,A=1.5*9.81/W/W;for(double t=leave;t<leave+.1;t+=1e-5){const double u=t-leave,part=A*(std::sin(W*leave))+A*W*std::cos(W*leave)*u-.5*9.81*u*u,floor=A*std::sin(W*t);if(part<floor && u>.005)break;most=std::max(most,part-floor);}
 std::cout<<"  bounce at 1.5 g: "<<high*1e3<<" mm, by formula "<<most*1e3<<"\n";near(high,most,.03*most,"height of the bounce");
}
static void swinging(){
 // A free base of 10 kg, 8 kg of it a plate on four slack screws; a blow, then nothing. Momentum and spin stay, and no energy comes from nowhere.
 auto run=[](bool heard,double clamp,double& top,double& drift,double& spin){
  auto h=plate(clamp,true,8);if(clamp<=0)for(auto& s:h.screws)s.turns=s.seat-.3;h.pieces[1].patience=1e9;auto& b=h.bases[0];const M I=diag({.3,.4,.3});b.at={0,.01,0};
  Body o;o.set_mass(10,I);const V kick{.8,.6,-1},twist{.036,-.032,.054};V last{},lastw{},gave{},turned{};top=drift=spin=0;double start=1;
  for(int i=0;i<20000;i++){const M back=transpose(o.R);if(i){b.a=back*((o.v-last)/.0005);b.alpha=back*((o.w-lastw)/.0005);b.own=back*(gave/.0005);b.own_turn=back*(turned/.0005);}b.w=back*o.w;last=o.v;lastw=o.w;if(!i)o.impulse(kick,twist);
   b.mass=heard?10:0;b.inertia=I;if(!h.planned)h.plan();h.move(.0005);gave=o.v;turned=o.w;o.impulse(o.R*(b.force*.0005),o.R*(b.moment*.0005));gave=o.v-gave;turned=o.w-turned;
   const auto& p=h.pieces[1];
   o.p+=o.v*.0005;o.q=normalized(Q{1,o.w.x*.00025,o.w.y*.00025,o.w.z*.00025}*o.q);o.sync();
   // Kinetic energy of the plate and of the 2 kg that are left of the base without it.
   const M now=transpose(o.R);const V w=now*o.w,v=now*o.v,c=p.c-b.at,rest=v+cross(w,c*-4.),mine=v+cross(w,p.c+p.x-b.at)+p.v,g=w+p.w;M own=I;const V i0=p.i;
   own.x.x-=i0.x+(8+32)*(c.y*c.y+c.z*c.z);own.y.y-=i0.y+(8+32)*(c.x*c.x+c.z*c.z);own.z.z-=i0.z+(8+32)*(c.x*c.x+c.y*c.y);
   const double e=dot(rest,rest)+.5*dot(w,own*w)+4*dot(mine,mine)+.5*dot(g,p.I*g);if(i==1)start=e;if(i>1)top=std::max(top,e/start);if(i>1 && !(e<1e6*start))break;
   // Momentum of plate and rest where they are now, and spin about their middle.
   const V go=o.R*(rest*2+mine*8),all=o.R*(cross(p.x*-.8,rest*2+mine*8)+cross(c*-4.,rest*2)+own*w+cross(p.c+p.x-b.at,mine*8)+p.I*g);
   if(i>1){drift=std::max(drift,norm(go-kick)/norm(kick));spin=std::max(spin,norm(all-twist)/norm(twist));}
   }
 };
 for(double clamp:{0.,300.,12e3}){double top,drift,spin,wild,off,turn;run(true,clamp,top,drift,spin);run(false,clamp,wild,off,turn);
  std::cout<<"  8 of 10 kg on a free base, screws at "<<clamp<<" N: energy after a blow at most "<<top<<" times what it brought, momentum off by "<<drift<<", spin by "<<spin<<"; heard a step late "<<wild<<", "<<off<<", "<<turn<<"\n";
  check(top<1.02 && drift<.002 && spin<.002,"no energy from nowhere, momentum and spin stay");}
}
static void light(){
 // The table of the base says less than its loose piece weighs: 6 kg with 8 kg of plate on it. It cannot be right, but it has to stay calm.
 auto h=plate(0,true,8);for(auto& s:h.screws)s.turns=s.seat-.3;h.pieces[1].patience=1e9;auto& b=h.bases[0];const M I=diag({.03,.04,.03});b.at={0,.01,0};b.mass=6;b.inertia=I;
 Body o;o.set_mass(6,I);V last{},lastw{},gave{},turned{};double top=0;
 for(int i=0;i<8000;i++){const M back=transpose(o.R);if(i){b.a=back*((o.v-last)/.0005);b.alpha=back*((o.w-lastw)/.0005);b.own=back*(gave/.0005);b.own_turn=back*(turned/.0005);}b.w=back*o.w;last=o.v;lastw=o.w;if(!i)o.impulse({.8,.6,-1},{.01,-.01,.01});
  if(!h.planned)h.plan();
  h.move(.0005);gave=o.v;turned=o.w;o.impulse(o.R*(b.force*.0005),o.R*(b.moment*.0005));gave=o.v-gave;turned=o.w-turned;o.p+=o.v*.0005;o.q=normalized(Q{1,o.w.x*.00025,o.w.y*.00025,o.w.z*.00025}*o.q);o.sync();
  top=std::max(top,norm(o.v)+.1*norm(o.w)+norm(h.pieces[1].v));if(!(top<1e3))break;}
 std::cout<<"  8 kg of plate on a base of 6 kg, .24 m/s of blow: at most "<<top<<" m/s\n";check(top<4*.2357*2,"a base lighter than what hangs on it stays calm");
}
static void denting(){
 // A block of 20 kg driven into another at 5 m/s dents it and comes back slowly: the edge yields at 4 corners x 6 kN, so it stops in m v^2 / 2 F.
 Holding h;h.size(2,0);h.signals.assign(1,{});h.pieces[0].fixed=h.pieces[0].there=h.pieces[1].there=true;auto& p=h.pieces[1];p.mass=20;p.centre={0,.2,0};p.inertia={.1,.1,.1};p.loose=true;p.patience=1e9;
 h.shapes={{0,Bulk::box,{0,-.1,0},{.5,.1,.5},{}},{1,Bulk::box,{0,.2,0},{.1,.1,.1},{}}};h.plan();h.pieces[1].v={0,-5,0};double low=0,back=0;
 for(int i=0;i<400;i++){h.move(.0005);low=std::min(low,p.x.y+.1);back=std::max(back,p.v.y);}
 near(-low,.5*20*25/(5*6e3),.005,"depth of the dent");std::cout<<"  20 kg at 5 m/s: a dent of "<<-low*1e3<<" mm, back at "<<back<<" m/s\n";check(back<1.25,"a dent gives little back");
}
static void names(){
 // The numbers of pieces and screws mean nothing. (A rattling joint is chaotic: later the last digits of the sums grow, so the run is short.)
 auto build=[](bool turned){Holding h;h.size(4,6);h.signals.assign(1,{});const int at[4]={turned?3:0,turned?1:1,turned?0:2,turned?2:3};
  auto& g=h.pieces[at[0]];g.fixed=g.there=true;for(int k=1;k<4;k++){auto& p=h.pieces[at[k]];p.there=true;p.mass=k;p.centre={.1*k,.05*k,0};p.inertia=V{.01,.02,.01}*double(k);}
  for(int k=0;k<6;k++){auto s=m8(k<2?8e3:60);s.part=at[k/2+1];s.host=at[k/2==2?1:0];s.at={.1*(k/2+1)+(k%2?.04:-.04),0,.01*k};h.screws[turned?5-k:k]=s;}return h;};
 auto a=build(false),b=build(true);shake(a,{40,10,5},25,.3);shake(b,{40,10,5},25,.3);
 for(int k=0;k<6;k++)near(a.screws[k].turns,b.screws[5-k].turns,1e-7,"other names, same screws");
}
static void hinge(){
 // A flap on two rings swings like a pendulum and does not swing without gravity across its axis.
 Holding h;h.size(2,0);h.signals.assign(1,{});h.pieces[0].fixed=h.pieces[0].there=h.pieces[1].there=true;auto& p=h.pieces[1];p.mass=20;p.centre={0,0,-.5};p.inertia={20*.1,20*.12,20*.03};p.loose=true;
 for(double y:{-.2,.2}){Tie t;t.a=0;t.b=1;t.at={0,y,0};t.rate=5e7;t.reach=.0005;h.ties.push_back(t);}
 const double g=3,h0=.0005;double t0=-1,t1=-1,last=0;p.v={.05,0,0};p.w={0,-.1,0};
 for(int i=0;i<40000;i++){h.bases[0].a={0,0,g};h.move(h0);const double now=p.x.x;if(last<0 && now>=0){if(t0<0)t0=i*h0;else if(t1<0)t1=i*h0;}last=now;}
 const double T=2*pi*std::sqrt((20*.12+20*.25)/(20*g*.5));std::cout<<"  flap swings in "<<t1-t0<<" s, by formula "<<T<<"\n";near(t1-t0,T,.02*T,"period of a flap on its hinge");
}
static void passing(){
 // A weight on a rope under a plate that is screwed to a ceiling: what the rope pulls goes through the screws of the plate in the same step. They hold by
 // friction where the pull is across them, and let go in the first step in which it is too much for them.
 auto hang=[](double clamp,double weight){auto h=plate(clamp);h.size(3,4);for(auto& s:h.screws){s.axis={1,0,0};s.at={0,s.at.x,s.at.z};}h.pieces[1].centre={.02,0,0};auto& w=h.pieces[2];w.there=w.loose=true;w.patience=1e9;w.mass=weight;w.centre={.02,-1,0};w.inertia=V{1,1,1}*(.01*weight);
  Tie t;t.kind=Tie::rope;t.b=2;t.a=1;t.at={0,-1,0};t.to={0,0,0};t.reach=1;t.rate=1e5;h.ties={t};h.pieces[2].centre={0,-1,0};
  for(int i=0;i<4000;i++){h.bases[0].a={0,9.81,0};if(!h.planned)h.plan();h.wake();h.move(.0005);}return h;};
 const double can=4*400*.15,own=2*9.81;check(!hang(400,.45*(can-own)/9.81).pieces[1].loose,"the plate holds the weight, also while it drops into the rope");
 auto off=hang(400,1.1*can/9.81);near(norm(off.pieces[1].x+off.pieces[1].way),.2e-3,.02e-3,"more than the friction of the screws moves the plate until their shanks bear");check(off.screws[0].holds(),"and those hold");
 auto torn=hang(400,4e4);check(!torn.screws[0].holds() && !torn.screws[3].holds(),"four tonnes shear the screws of the plate, not only its rope");
 // A flap on two rings with a third piece screwed to it that grips a rod: that grip holds the flap as long as its screws clamp.
 Holding h;h.size(3,2);h.signals.assign(1,{});h.pieces[0].fixed=true;for(auto& p:h.pieces)p.there=true;h.pieces[1].mass=20;h.pieces[1].centre={0,0,-.5};h.pieces[1].inertia={2,2.4,.6};h.pieces[2].mass=1;h.pieces[2].centre={0,0,-1};h.pieces[2].inertia={.001,.001,.001};
 for(double y:{-.2,.2}){Tie t;t.a=0;t.b=1;t.at={0,y,0};t.rate=3e7;t.reach=.0005;h.ties.push_back(t);}
 Tie t;t.a=0;t.b=2;t.at={0,0,-1.02};t.axis={0,1,0};t.open=true;t.reach=.02;t.rate=3e7;h.ties.push_back(t);
 for(int i:{0,1}){auto s=m8(6e3);s.part=2;s.host=1;s.at={i?.03:-.03,0,-.98};s.axis={0,0,-1};h.screws[i]=s;}
 h.plan();check(!h.pieces[1].loose && !h.pieces[2].loose && h.pieces[2].root==0,"shut, everything is at rest");
 double pull=0;for(auto& s:h.parts[0])if(s.channel==0)pull+=norm(s.side());
 for(auto& s:h.parts[1])if(s.channel==0)pull+=norm(s.side());
 std::cout<<"  1 m/s2 across the flap: "<<pull<<" N in the screws of what grips, half of 20 kg is 10 N\n";near(pull,10,.6,"they bear half of the flap");
 for(auto& s:h.screws)s.turns=s.clamp=0;
 h.planned=false;h.plan();check(h.pieces[1].loose && h.pieces[2].loose,"without them the flap is free");
}
static void pinched(){
 // A bar of 10 kg without a screw of its own lies on a base under two caps, each with two screws; a rod is closed round the bar by a cap of its own.
 auto make=[]{Holding h;h.size(6,8);h.signals.assign(1,{});for(auto& p:h.pieces){p.there=true;p.mass=1;p.inertia={.002,.002,.002};}auto& P=h.pieces;P[0].fixed=true;
  P[1].mass=10;P[1].inertia={.4,.01,.4};P[1].centre={0,.02,0};P[1].lies=0;for(int k:{0,1}){P[2+k].centre={k?.3:-.3,.04,0};P[2+k].lies=1;}P[4].centre={0,-.05,0};P[4].lies=1;P[5].centre={0,.05,0};P[5].lies=1;
  for(int i=0;i<8;i++){auto s=m8(12e3);const int c=i/2;const double z=i%2?.03:-.03;s.part=c<2?2+c:5;s.host=c<2?0:4;s.at=c<2?V{c?.3:-.3,0,z}:V{c==2?-.01:.01,0,z};s.axis={0,-1,0};h.screws[i]=s;}
  h.stack={{1,0},{2,1},{2,0},{3,1},{3,0},{4,1},{5,1},{5,4}};return h;};
 auto off=[](Holding& h,std::vector<int> l){for(int i:l)h.screws[i].turns=h.screws[i].clamp=0;h.planned=false;h.plan();};
 {auto h=make();h.plan();check(h.nip[1].size()==4 && h.nip[4].size()==4 && h.nip[4][0].a==1 && h.nip[4][0].b==1,"the caps clamp the bar, the bar holds the rod");check(h.loose_count==0,"all of it is tight");
  double up=0;for(int i=0;i<4;i++)for(auto& s:h.parts[i])if(s.channel==0)up+=norm(s.side());
  std::cout<<"  1 m/s2 across a clamped bar: "<<up<<" N in the screws of its caps; bar, rod and its cap weigh 12 kg, the two caps 2\n";near(up,8,.4,"base and caps each bear half of what they press on, and the screws all of the caps");
  off(h,{0,1});check(!h.pieces[1].loose && h.pieces[2].loose,"one cap is enough to hold it");off(h,{2,3});check(h.pieces[1].loose && h.pieces[4].root==1,"without any the bar is free, and the rod goes with it");}
 {auto h=make();off(h,{4,5,6,7});check(h.pieces[4].loose && h.pieces[5].loose && !h.pieces[1].loose,"a rod without its cap leaves the bar");}
 {auto h=make();h.pieces[2].there=h.pieces[3].there=false;h.plan();check(h.pieces[1].loose,"caps that are not there hold nothing");}
 {auto h=make();h.pieces[1].fits=true;off(h,{0,1,2,3});check(!h.pieces[1].loose,"what is pressed in stays without them");}
}
static void lever(){
 // Two screws 100 mm apart, the load 300 mm beside their middle, no moment from friction: each gets half of the force and 300/100 of it from the moment.
 const V two[2]={{-.05,0,0},{.05,0,0}};near(worst_share(two,2,{.3,0,0},1e-6),7,1e-6,"eccentric group of screws");near(worst_share(two,2,{},1e-6),1,1e-9,"a load in the middle");
}
static void woken(){
 // What sleeps costs nothing and wakes in the step in which it is hit hard enough, whatever hits it; what is laid on it lets it sleep.
 auto drop=[](double mass,double speed,double& at,double& slid){Holding h;h.size(3,4);h.signals.assign(1,{});for(auto& p:h.pieces)p.there=true;h.pieces[0].fixed=true;auto& p=h.pieces[1];p.mass=2;p.centre={0,.02,0};p.inertia=V{1,2,1}*.0066;
  for(int i=0;i<4;i++){auto s=m8(400);s.part=1;s.host=0;s.at={i&1?.08:-.08,0,i&2?.08:-.08};s.axis={1,0,0};h.screws[i]=s;}
  auto& b=h.pieces[2];b.mass=mass;b.centre={0,.0702+speed*.02,0};b.inertia=V{1,1,1}*(.0006*mass);h.shapes={{1,Bulk::box,{0,.02,0},{.1,.02,.1},{}},{2,Bulk::box,b.centre,{.03,.03,.03},{}}};
  h.pieces[1].loose=true;h.plan();b.loose=true;at=-1;double slept=-1,met=-1;
  for(int i=0;i<4000;i++){const double t=i*.0005;h.bases[0].a={0,9.81,0};if(i==0)b.v={0,-speed,0};if(!h.planned)h.plan();h.wake();h.move(.0005);
   if(slept<0 && !h.pieces[1].loose)slept=t;
   if(met<0 && b.beats)met=t;
   if(slept>=0 && at<0 && h.pieces[1].loose)at=t-met;}
  check(slept>=0 && slept<.015,"it sleeps before anything comes");check(met>slept,"then something meets it");
  slid=norm(h.pieces[1].x+h.pieces[1].way);check(!h.pieces[1].loose,"and it sleeps again");};
 double at,slid;drop(.05,.02,at,slid);check(at<0,"what is laid on it does not wake it");drop(1,4,at,slid);check(at>=0 && at<=.0011,"a blow wakes it at once");check(slid>1e-5,"and it slides");
 std::cout<<"  a sleeping plate hit by 1 kg at 4 m/s wakes "<<at*1e3<<" ms after the first touch and is moved by "<<slid*1e3<<" mm\n";
}
static void lightest(){
 // A washer of 3 g falls 2 cm onto a plate, far from the middle of the axes: it turns about its own centre, lies down and goes to sleep.
 Holding h;h.size(2,0);h.signals.assign(1,{});h.bases[0].a={0,9.81,0};for(auto& p:h.pieces)p.there=true;h.pieces[0].fixed=true;auto& p=h.pieces[1];p.mass=.003;p.centre={1,.52,2};p.inertia=V{1,2,1}*2e-8;
 h.shapes={{0,Bulk::box,{1,.45,2},{.3,.05,.3},{}},{1,Bulk::round,p.centre,{.0045,.0012,.0045},{}}};h.plan();h.release(1);h.plan();check(norm(p.c-p.centre)<1e-9,"a light piece has its centre where it is");
 p.w={3,0,2};double top=0;for(int i=0;i<4000;i++){if(!h.planned)h.plan();h.move(.0005);if(i>400)top=std::max(top,norm(p.v));}
 std::cout<<"  a washer of 3 g lies "<<(p.c.y+p.x.y-.5)*1e3<<" mm above the plate, half as thick as "<<2.4<<", asleep: "<<h.walks[0].dozes<<"\n";
 near(p.c.y+p.x.y-.5,.0007,1e-4,"it lies flat, as far in as the shapes of parts may overlap");check(h.walks[0].dozes,"and sleeps");
}
static void poking(){
 // A plate glides against a peg that is smaller than it, so that none of its own corners touches. The peg stops it, whether the peg sits tight or its screws are worked out as they move.
 auto run=[](bool awake){Holding h;h.size(3,4);h.signals.assign(1,{});for(auto& p:h.pieces)p.there=true;h.pieces[0].fixed=true;auto& peg=h.pieces[1];peg.mass=.3;peg.centre={0,0,0};peg.inertia=V{1,1,1}*1e-4;
  for(int i=0;i<4;i++){auto s=m8(9e3);s.part=1;s.host=0;s.at={-.02,i&1?.012:-.012,i&2?.012:-.012};s.axis={1,0,0};h.screws[i]=s;}
  auto& p=h.pieces[2];p.mass=5;p.centre={.05,0,0};p.inertia={.1,.05,.05};h.shapes={{1,Bulk::box,{0,0,0},{.02,.02,.02},{}},{2,Bulk::box,p.centre,{.02,.3,.3},{}}};
  if(awake){peg.loose=true;peg.patience=1e30;}
  h.plan();p.loose=true;h.planned=false;for(int i=0;i<400;i++){if(!h.planned)h.plan();if(i==0)p.v={-1.5,0,0};h.wake();h.move(.0005);}return h;};
 const auto a=run(false),b=run(true);std::cout<<"  a plate of 5 kg at 1.5 m/s against a small peg leaves at "<<a.pieces[2].v.x<<" m/s, with the peg awake at "<<b.pieces[2].v.x<<"\n";
 check(a.pieces[2].v.x>0 && a.pieces[2].v.x<1.5,"the peg turns it back");near(a.pieces[2].v.x,b.pieces[2].v.x,.1,"asleep as awake");check(std::abs(a.pieces[2].w.z)<.05,"straight");
}
static void remembering(){
 // A tower of plates of which some come free and settle again: what is kept from plan to plan is what a fresh search and a fresh solution give.
 std::mt19937 dice(3);Holding h;const int N=12;h.size(N,4*(N-1));h.signals.assign(3,{});for(auto& p:h.pieces)p.there=true;h.pieces[0].fixed=true;
 for(int p=1;p<N;p++){auto& a=h.pieces[p];a.mass=1+.1*p;a.centre={0,.03*p,0};a.inertia=V{1,2,1}*.004;h.shapes.push_back({p,Bulk::box,a.centre,{.1,.0149,.1},{}});
  for(int i=0;i<4;i++){auto s=m8(900);s.part=p;s.host=p%3==0 && p>2?p-2:p-1;s.at={i&1?.08:-.08,.03*p-.015,i&2?.08:-.08};h.screws[4*(p-1)+i]=s;}}
 h.pushes={{4,-1,1,{3,0,0},{},false},{9,-1,2,{0,0,2},{0,.1,0},false}};h.plan();int plans=0,free=0;
 auto same=[](const Holding::Share& a,const Holding::Share& b){return a.channel==b.channel && a.axial==b.axial && a.tilt==b.tilt && a.twist==b.twist && a.x==b.x && a.y==b.y && a.z==b.z;};
 for(int i=0;i<6000;i++){h.signals[1].mean=5*std::sin(.01*i);h.bases[0].a={3*std::sin(.4*i),9.81,0};if(i%53==0)for(int k=0;k<3;k++)h.release(1+int(dice()%(N-1)));
  if(!h.planned){auto fresh=h;fresh.solved.of.clear();h.plan();fresh.plan();plans++;free=std::max(free,h.loose_count);check(h.nodes==fresh.nodes && h.limit==fresh.limit,"the same bodies and limits");
   for(std::size_t k=0;k<h.parts.size();k++)check(h.parts[k].size()==fresh.parts[k].size() && std::equal(h.parts[k].begin(),h.parts[k].end(),fresh.parts[k].begin(),same),"the same share on every screw");
   if(!h.nodes.empty()){auto kept=h,anew=h;anew.rode.clear();kept.meet();anew.meet();std::vector<std::array<int,4>> x,y;
    // What two pieces knew of each other is kept while they rest on one body, and when they have moved apart: more than a fresh search finds, never less, and what more there is lies apart.
    auto list=[](Holding& g,auto& to){for(auto& q:g.besides)if(q.couple>=0){const auto& t=g.couples[q.couple];to.push_back({std::min(q.p,q.m),std::max(q.p,q.m),t.a,t.b});}};list(kept,x);list(anew,y);
    std::sort(x.begin(),x.end());std::sort(y.begin(),y.end());check(std::includes(x.begin(),x.end(),y.begin(),y.end()),"no neighbour is missing");
    kept.hearts();for(const auto& q:x)if(!std::binary_search(y.begin(),y.end(),q))check(norm(kept.heart[q[0]]-kept.heart[q[1]])>kept.wide[q[0]]+kept.wide[q[1]]+.25,"what a fresh search leaves out is far away");}}
  h.wake();h.move(.0005);}
 std::cout<<"  "<<plans<<" plans with up to "<<free<<" bodies: kept neighbours and shares are those of a fresh search\n";check(plans>50 && free>2,"enough has happened");
}
static void flying(){
 // A piece that comes off a body that spins at 26 turns a second, and is slowed down or thrown about meanwhile, flies on straight, as fast as it went, and spins on with the angular momentum and the energy that it had.
 for(double sway:{0.,4000.})for(double h:{.0005,.001,.002}){Holding g;g.size(2,0);g.signals.assign(1,{});for(auto& p:g.pieces)p.there=true;g.pieces[0].fixed=true;auto& p=g.pieces[1];p.mass=.5;p.centre={.3,.1,.2};p.inertia=V{1,2,2.5}*1e-3;
  auto& b=g.bases[0];b.w={50,150,-40};p.loose=true;g.plan();const V w0{20,-60,30};p.w=w0;M turned{};
  const V v0=cross(b.w,p.centre),L0=diag(p.inertia)*(b.w+w0);const double e0=.5*dot(b.w+w0,L0);double worst=0,most=0;V first{};
  for(int i=0;i<int(.2/h+.5);i++){if(!g.planned)g.plan();b.alpha=V{-1,-2,1}*(i?sway*std::cos(300*h*i):0.);b.w+=b.alpha*h;g.move(h);turned=turned*basis(rotation(b.w,norm(b.w)*h));
   const V way=(turned*(p.c+p.x)-p.centre)/(h*(i+1));if(i==0)first=way;worst=std::max(worst,norm(way-first)/norm(v0));
   const V l=transpose(p.R)*(transpose(turned)*L0);const double e=.5*(l.x*l.x/p.i.x+l.y*l.y/p.i.y+l.z*l.z/p.i.z);most=std::max(most,std::abs(.5*dot(b.w+p.w,p.R*(diag(p.i)*(transpose(p.R)*(b.w+p.w))))/e-1));
   check(.5*dot(L0,L0)/p.i.z<=e*1.0001 && e<=.5*dot(L0,L0)/p.i.x*1.0001,"spins with what it has");}
  std::cout<<"  off a body that spins"<<(sway>0?" and is shaken":"")<<", steps of "<<h*1e3<<" ms: "<<norm(first)/norm(v0)<<" of its pace, "<<worst*100<<" % off the straight way after "<<norm(v0)*.2<<" m, its energy within "<<most*100<<" % ("<<e0<<" J)\n";check(worst<1e-6 && std::abs(norm(first)/norm(v0)-1)<.02 && dot(first,v0)>.98*norm(first)*norm(v0) && most<1e-6,"straight on");}
}
static void heap(){
 // Forty bricks thrown in a heap on a floor that jumps up and down: what lies on the floor can be pushed by it and not pulled, in no step, however many faces touch at once.
 constexpr int n=40;Holding h;h.size(n+1,0);h.signals.assign(1,{});h.pieces[0].fixed=h.pieces[0].there=true;h.shapes={{0,Bulk::box,{0,-.05,0},{3,.05,3},{}}};
 for(int k=1;k<=n;k++){auto& p=h.pieces[k];p.there=p.loose=true;p.mass=1+k%3;p.patience=1e9;const V a{.1,.03+.01*(k%2),.05};p.centre={.13*(k%3)-.13,.05+.085*((k-1)/3),.03*(k%2)};p.inertia=V{a.y*a.y+a.z*a.z,a.x*a.x+a.z*a.z,a.x*a.x+a.y*a.y}*(p.mass/3);h.shapes.push_back({k,Bulk::box,p.centre,a,{}});}
 double worst=0,least=0,all=0;int touching=0;for(const auto& p:h.pieces)all+=p.mass;all-=h.pieces[0].mass;
 for(int i=0;i<3000;i++){auto& b=h.bases[0];b.a=V{3*std::sin(i*.03),9.81+25*std::sin(i*.05),0};if(!h.planned)h.plan();h.move(.0005);
  const double push=b.force.y-all*b.a.y;least=std::min(least,push);worst=std::max(worst,push);touching+=push<-1;}      // the floor is told what differs from bricks that go with it
 std::cout<<"  a heap on a jumping floor: pushed with up to "<<-least<<" N, pulled with "<<worst<<" N, touching in "<<touching<<" of 3000 steps\n";check(touching>300,"the heap comes down again");
 check(worst<.01*3/.0005,"no floor pulls more than what move() lets pass, a centimetre a second for the heaviest brick in one step");
}
static void breathing(){
 // A hollow of 1 m3 with a hole of 1 cm2 follows the pressure outside; shut, a wall that sweeps 1 l in raises it by 1.4 p dV / V.
 Opening hole[1]={{1e-4,-500}};double p=0;for(int i=0;i<200000;i++)p=breathe(p,hole,1,0,1,.0005,1.2);near(p,-500,1,"pressure inside follows");
 p=0;for(int i=0;i<100;i++)p=breathe(p,hole,0,-.001/.05,1,.0005,1.2);near(p,1.4*101325*.001,.01,"a wall that comes in squeezes the air");
}
static void cost(){
 auto h=plate(100);h.pieces[1].loose=true;h.pieces[1].patience=1e9;auto t=std::chrono::steady_clock::now();shake(h,{25,0,0},5,10);std::cout<<"  one loose piece on four screws: "<<std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-t).count()/20000<<" us a step\n";
}
// Drawn metal: triangles instead of a box round them.
static int sheet(std::vector<std::array<V,3>> faces){std::vector<float> r;for(const auto& f:faces)for(V p:f)for(double x:{p.x,p.y,p.z})r.push_back(float(x));auto& s=surfaces();s.raw.push_back(r);s.all.resize(s.raw.size());return int(s.raw.size())-1;}
static void quad(std::vector<std::array<V,3>>& to,V o,V a,V b,int n){for(int i=0;i<n;i++)for(int j=0;j<n;j++){const V p=o+a*(double(i)/n)+b*(double(j)/n),x=a/double(n),y=b/double(n);to.push_back({p,p+x,p+x+y});to.push_back({p,p+x+y,p+y});}}
static Holding on_metal(int metal,V centre,V half,double mass){
 Holding h;h.size(2,0);h.signals.assign(1,{});h.pieces[0].fixed=h.pieces[0].there=h.pieces[1].there=true;auto& p=h.pieces[1];p.mass=mass;p.centre=centre;p.inertia=V{half.y*half.y+half.z*half.z,half.x*half.x+half.z*half.z,half.x*half.x+half.y*half.y}*(mass/3);p.patience=1e9;
 h.shapes={{0,Bulk::drawn,{},{2,2,2},{},metal},{1,Bulk::box,centre,half,{}}};h.plan();return h;}
static void metal_known(){
 // Which metal each shape has is known before several threads ask for it: also for a second body of the same parts, and for one that was just loaded, which forgets it.
 std::vector<std::array<V,3>> flat;quad(flat,{-1,0,-1},{0,0,2},{2,0,0},9);const int floor=sheet(flat);auto known=[](const Holding& h){return h.metals.of.size()==h.shapes.size() && std::all_of(h.shapes.begin(),h.shapes.end(),[&](const Bulk& s){return s.kind!=Bulk::drawn || h.metals.of[&s-h.shapes.data()];});};
 for(int second:{0,1}){auto h=on_metal(floor,{0,5,0},{.05,.05,.05},2);h.points.clear();h.meet();check(known(h),second?"the metal of a second body of the same parts":"the metal of a body");h.metals.of.clear();h.keep_up();check(known(h),"the metal of a body that was just loaded");}
}
static void metal(){
 std::vector<std::array<V,3>> flat;quad(flat,{-1,0,-1},{0,0,2},{2,0,0},9);const int floor=sheet(flat);
 // A block on a sheet of 162 triangles: friction .4 holds it on a slope of .37 and lets it go on one of .45 with g (sin - .4 cos), whatever triangles it crosses.
 for(double slope:{.37,.45}){auto h=on_metal(floor,{0,.05,0},{.05,.05,.05},2);const double l=std::hypot(1,slope);h.bases[0].a=V{slope/l,1/l,0}*9.81;double pace=0;for(int i=0;i<1600;i++){h.move(.0005);if(i==799)pace=h.pieces[1].v.x;}
  const double a=std::max(0.,9.81*(slope-.4)/l),got=(pace-h.pieces[1].v.x)/.4;std::cout<<"  slope "<<slope<<": gains "<<got<<" m/s2, by formula "<<a<<"\n";      // the moment in which it breaks loose depends on the step, what follows does not
  if(slope<.4)check(std::abs(h.pieces[1].x.x)<.001,"friction holds it");else near(got,a,.02*a,"pace gained down the slope");near(h.pieces[1].x.y,0,.0012,"it stays on the sheet");}
 // The same block comes down at 8 m/s, 4 mm in a step, and does not go through the sheet; thrown up from below it does not either.
 for(double way:{-1.,1.}){auto h=on_metal(floor,{0,-.4*way,0},{.05,.05,.05},2);h.pieces[1].v={0,8*way,0};h.bases[0].a={0,-9.81*way,0};double worst=-1;for(int i=0;i<2000;i++){h.move(.0005);worst=std::max(worst,way*(h.pieces[1].place(h.pieces[1].centre).y)+.05);}
  std::cout<<"  at 8 m/s on a sheet: "<<worst*1e3<<" mm deep at most, dents and all\n";check(worst>0 && worst<.03,"a thin sheet stops what comes from either side");}
 // A plate 8 mm thick stands on edge across the end of a sheet, with its middle 2 cm inside of it or outside: only then it tips over the end.
 std::vector<std::array<V,3>> part;quad(part,{-.5,0,-.5},{0,0,.5},{1,0,0},7);const int half=sheet(part);
 for(double over:{-.02,.02}){auto h=on_metal(half,{.003,.03,over},{.004,.03,.15},1);h.bases[0].a={0,9.81,0};auto& p=h.pieces[1];for(int i=0;i<600;i++)h.move(.0005);const double lean=2*p.q.x;std::cout<<"  middle "<<over*1e3<<" mm beyond the end: leans "<<lean*57.3<<" degrees after .3 s\n";
  if(over<0)check(std::abs(lean)<.02,"it rests on its thin edge");else check(lean>.1,"it tips over the end");}
 // Along the sheet into a wall that stands on it: the wall stops it, though the nearest metal is the sheet all the time. And off the end it falls.
 auto walled=flat;quad(walled,{.3,0,-1},{0,0,2},{0,.5,0},5);const int corner=sheet(walled);{auto h=on_metal(corner,{0,.05,0},{.05,.05,.05},2);h.bases[0].a={0,9.81,0};h.pieces[1].v={4,0,0};double far=0;for(int i=0;i<2000;i++){h.move(.0005);far=std::max(far,h.pieces[1].x.x);}std::cout<<"  into the wall: "<<far*1e3<<" mm, it stands at 250\n";check(far<.265 && far>.249,"the wall stops it");}
 {auto h=on_metal(half,{0,.05,-.1},{.05,.05,.05},2);h.bases[0].a={0,9.81,0};h.pieces[1].v={0,0,3};for(int i=0;i<1000;i++)h.move(.0005);check(h.pieces[1].x.y<-.1,"off the end it falls");}
 // Round a drum of flat faces, 5 degrees each: no face gives it a kick, it only loses energy.
 std::vector<std::array<V,3>> drum;for(int i=-9;i<=9;i++){auto at=[](int k,double z){return V{std::sin(k*pi/36),std::cos(k*pi/36)-1,z};};drum.push_back({at(i,-1),at(i,1),at(i+1,1)});drum.push_back({at(i,-1),at(i+1,1),at(i+1,-1)});}
 {auto h=on_metal(sheet(drum),{0,.05,0},{.05,.05,.05},2);auto& p=h.pieces[1];h.bases[0].a={0,9.81,0};p.v={1.5,0,0};double had=.5*2*2.25,most=0;for(int i=0;i<1500;i++){h.move(.0005);const double e=.5*2*dot(p.v,p.v)+.5*dot(p.w,p.I*p.w)+2*9.81*p.x.y;most=std::max(most,e-had);had=std::min(had,e);}check(most<.02,"no energy from the faces of a drum");std::cout<<"  over the drum: at most "<<most*1e3<<" mJ more than before, of 2250\n";}
}
static void stretching(){
 // Shank and clamped parts are two springs side by side (VDI 2230-1). An M10 bolt through 40 mm of steel: the
 // shank gives 53 mm / (205 GPa 58 mm2) = 4.5 nm for each N, the cone of steel round it .38, so it feels 8 % of a pull; more on softer parts, less when it is long.
 Screw s=m8(3e4);s.d=.010;s.pitch=.0015;s.area=5.8e-5;s.length=.045;s.seat=3;const double steel=pull_share(s,205e9),alloy=pull_share(s,70e9);s.length=.09;const double lengthy=pull_share(s,205e9);
 std::cout<<"  share of a pull that an M10 feels: "<<steel<<" on steel, "<<alloy<<" on alloy, "<<lengthy<<" when twice as long\n";
 near(steel,.38/(.38+4.46),.004,"by hand");check(alloy>1.5*steel && alloy<.6 && lengthy<steel,"stiffness of shank and parts");
 // Until the faces part it feels that share, after it the whole pull, with no jump between.
 s=m8(20e3);s.phi=.2;near(s.shank(0),20e3,1e-6,"its clamp");near(s.shank(10e3),22e3,1e-6,"a fifth");near(s.shank(25e3-1e-3),s.shank(25e3+1e-3),1,"no jump where it opens");near(s.shank(30e3),30e3,1e-6,"all of it");
 auto life=[](double clamp,double pull){Screw q=m8(clamp);q.phi=.2;return 1/life_used(.5*(q.shank(pull)-q.shank(0))/q.area,60e6,1);};      // pulls from nothing to `pull` that it stands
 std::cout<<"  pulls of 15 kN that an M8 stands: "<<life(20e3,15e3)<<" at 20 kN of clamp, "<<life(20e3/3,15e3)<<" at a third\n";check(life(20e3,15e3)>1e7 && life(20e3/3,15e3)<1e6,"an open joint wears its screws out");
}
static void tiring(){
 // A pull that swings a hundred times a second costs a joint the same life whether it is looked at as tight or as a body in motion: by hand and in both ways.
 auto pulled=[](double clamp,double pull,bool loose){auto h=plate(clamp,loose);h.pieces[1].patience=1e9;for(auto& s:h.screws)s.phi=.2,s.endurance=5e7,s.yield=1e5,s.ultimate=2e5;
  h.signals[0]={.5*pull,.5*pull,100};Push q;q.piece=1;q.signal=0;q.force={0,1,0};h.pushes={q};
  for(int i=0;i<20000;i++){h.bases[0].a={};if(!h.planned)h.plan();h.wake();h.count(.0005);h.move(.0005);if((i+1)%400==0)h.rest(.2);}
  double used=0;for(auto& s:h.screws)used+=.25*s.used;return used;};
 for(double pull:{40e3,72e3}){const auto s=m8(20e3);Screw q=s;q.phi=.2;const double range=q.shank(pull/4)-q.shank(0),want=life_used(.5*range/s.area,5e7,1000);
  const double tight=pulled(20e3,pull,false),moving=pulled(20e3,pull,true);std::cout<<"  1000 pulls of "<<pull/4e3<<" kN on each M8: "<<want<<" of its life by hand, "<<tight<<" tight, "<<moving<<" moving\n";
  near(tight,want,.1*want,"tight");near(moving,want,.35*want,"moving");}
}
static void borne(){
 // A shaft of 20 kg stands in the bores of two caps, their shapes in each other. While the caps are tight it is held; when their screws give way a little it stays in them, with the play of the
 // bore; without the caps it falls. What is loose on the shaft does not count the way of the shaft as its own.
 auto make=[]{Holding h;h.size(4,4);h.signals.assign(1,{});for(auto& p:h.pieces){p.there=true;p.mass=1;p.inertia={.002,.002,.002};}auto& P=h.pieces;P[0].fixed=true;P[1].mass=20;P[1].inertia={.5,.02,.5};P[1].lies=0;
  for(int k:{0,1}){P[2+k].centre={0,-.03,k?.2:-.2};P[2+k].lies=1;}
  for(int i=0;i<4;i++){auto s=m8(12e3);const int c=i/2;s.part=2+c;s.host=0;s.at={i%2?.05:-.05,0,c?.2:-.2};s.axis={0,-1,0};h.screws[i]=s;}
  for(int k:{0,1}){Tie t;t.kind=Tie::bore;t.b=2+k;t.a=1;t.at={0,0,k?.2:-.2};t.axis={0,0,1};t.room=2.5e-5;t.reach=.02;t.rate=1e8;t.rod=.03;t.bush=.022;h.ties.push_back(t);}
  h.stack={{1,0},{2,1},{2,0},{3,1},{3,0}};return h;};
 auto go=[](Holding& h,double seconds){for(int i=0;i<int(seconds/.0005);i++){h.bases[0].a={0,9.81,0};if(!h.planned)h.plan();h.wake();h.move(.0005);}};
 {auto h=make();h.plan();check(h.loose_count==0,"tight caps hold the shaft, and its bores hold nothing by themselves");}
 {auto h=make();for(auto& s:h.screws)turn(s,-(s.turns-s.seat*.5)>0?-(s.turns-s.seat*.5):-(s.turns*.5));h.planned=false;go(h,1);const auto& p=h.pieces[1];const double low=-(p.way.y+(p.loose?p.x.y:0));const auto& c=h.pieces[2];const double cap=-(c.way.y+(c.loose?c.x.y:0));
  std::cout<<"  slack caps came down "<<cap*1e3<<" mm, the shaft "<<low*1e3<<"\n";check(p.there && low>0 && low<cap+1e-4,"the shaft comes to lie in its caps, no lower");}
 {auto h=make();h.pieces[2].there=h.pieces[3].there=false;h.planned=false;h.plan();check(h.pieces[1].loose,"without caps it is free");go(h,.2);near(-h.pieces[1].x.y,.5*9.81*.04,.02,"and falls");}
}
int main(){junker();screw();turning();switching();resting();woken();lightest();poking();remembering();leaning();housed();leaving();dragging();overlapping();bouncing();swinging();light();denting();metal_known();metal();names();hinge();passing();pinched();lever();stretching();tiring();borne();flying();heap();breathing();cost();std::cout<<"holding scenes passed\n";}
