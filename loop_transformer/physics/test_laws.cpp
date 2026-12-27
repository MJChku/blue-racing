#include <string>
#include <algorithm>
#include "work_cycle.hpp"
#include "bearing.hpp"
#include "fastener.hpp"
#include "system.hpp"
#include "friction_grid.hpp"
#include "block.hpp"
#include "geometry.hpp"
#include "boundary_flow.hpp"
#include "impact_group.hpp"

#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <cctype>
using namespace phys;

static void check(bool ok,const char* name){
 if(!ok){std::cerr<<"failed "<<name<<"\n";std::exit(1);}
}
static void near(double a,double b,double tol,const char* name){check(std::abs(a-b)<=tol,name);}
static Body body(double mass=1,M inertia={}){Body b;b.set_mass(mass,inertia);return b;}
static void vocabulary(const std::filesystem::path& path){
 for(auto& f:std::filesystem::recursive_directory_iterator(path)){
  if(!f.is_regular_file())continue;
  std::ifstream stream(f.path());std::ostringstream data;data<<stream.rdbuf();
  std::string s=data.str();
  std::transform(s.begin(),s.end(),s.begin(),[](unsigned char c){return std::tolower(c);});
  for(auto word:{"ca" "r","wh" "eel","ty" "re","ti" "re","br" "ake","ro" "ad","gear" "box"})
   if(s.find(word)!=s.npos){std::cerr<<f.path()<<" "<<word<<"\n";check(false,"vocabulary");}
 }
}
static void motion(){
 System s;s.bodies={body()};s.step(.12324);s.step(.87676);
 near(s.bodies[0].v.y,-9.81,1e-10,"fall velocity");
 near(s.bodies[0].p.y,-4.905,.0025,"fall position");
 V g=surface_gravity(3.986e14,6371000,{0,1,0});near(g.y,-9.82,.01,"surface acceleration");
 Body b=body(1,{{1,.1,0},{.1,2,0},{0,0,3}});
 b.L={.05,2,.06};b.sync();double e=b.kinetic();V L=b.L;bool flipped=false;
 for(int i=0;i<90000;i++){b.advance(.0005);flipped|=b.R.y.y<-.8;}
 check(flipped,"intermediate-axis reversal");near(b.kinetic(),e,2e-7,"rotation energy");
 near(norm(b.L-L),0,0,"rotation momentum");
 // Quadratic drag in a uniform medium, downward positive.
 double v=0,y=0,m=1,k=.5,vt=std::sqrt(m*9.81/k),t=5,h=.0001;
 for(int i=0;i<50000;i++){auto f=fluid_forces(dynamic_pressure(1,v),1,1,0);
  v+=(9.81-f.drag/m)*h;y+=v*h;}
 near(v,vt*std::tanh(9.81*t/vt),.0001,"terminal velocity");
 near(y,m/k*std::log(std::cosh(9.81*t/vt)),.001,"drag trajectory");
}
static void shared_rotor(){
 // A constant input torque exactly balances the pre-twisted shaft and load.
 for(double h:{.00025,.0005,.001}){
  Rotor a{.1,400},b{.5,100},c{3,100};double r=4,eta=.9,k=20000;
  a.kick(250*h);c.kick(-900*h);
  auto step=coupled_shaft(a,b,c.speed,1/c.inertia,r,eta,2.,900/k,k,35,h);
  near(step.clutch,250*h,2e-14,"locked input impulse");
  near(step.elastic,900*h,2e-14,"shaft impulse");
  a.kick(-step.clutch);b.kick(step.mesh-step.elastic);c.kick(step.elastic);
  near(a.speed-r*b.speed,0,2e-12,"synchronous at finite torque");
  near(c.speed,100,2e-12,"steady loaded output");
 }
 for(double r:{-3.,2.})for(double wa:{-350.,0.,300.})for(double wc:{-160.,0.,120.})
 for(double capacity:{0.,.02,3.}){
  Rotor a{.12,wa},b{.3,.01},c{2.2,wc};
  double h=.0005,k=20000,angle=.05;
  Ledger before,after;before.kinetic=a.energy()+b.energy()+c.energy();before.potential=.5*k*angle*angle;
  auto v=coupled_shaft(a,b,c.speed,1/c.inertia,r,.86,capacity,angle,k,40,h);
  a.kick(-v.clutch);b.kick(v.mesh-v.elastic);c.kick(v.elastic);
  angle+=h*(b.speed-c.speed);after.kinetic=a.energy()+b.energy()+c.energy();
  after.potential=.5*k*angle*angle;after.heat=v.heat;
  near(after.balance(),before.balance(),1e-10,"torsion work balance");
  check(v.heat>=0 && std::abs(v.clutch)<=capacity,"dissipative limited coupling");
 }
}
static void pendulum(){
 System s;s.bodies={body(0),body()};double angle=.025;
 s.bodies[1].p={std::sin(angle),-std::cos(angle),0};
 s.links.push_back({0,1,{},{},1,1e9,2000,{}});
 double prev=angle,first=-1,period=0;
 for(int i=0;i<7000;i++){s.step(.0005);double x=s.bodies[1].p.x;
  if(x<0 && prev>=0){if(first<0)first=s.clock.time;else period=s.clock.time-first;}prev=x;}
 near(period,2*pi/std::sqrt(9.81),.001,"pendulum period");
}
static void fasteners(){
 near(face_load(1000,500,.2),600,1e-12,"faces under a pull");near(face_load(1000,2000,.2),0,0,"faces part");
 near(loose_reach(100,10,1e-3),1e-3,0,"reach stops at the hole");near(loose_reach(1,100,1),1/(4e4*pi*pi),1e-15,"reach of a shaken part");
 near(slide_rate(1e-4,50),.02,1e-15,"slide there and back");near(second_harmonic(.5,.04,.16,600),.5*.04*36e4*.25,1e-9,"second harmonic");
 Seal s{1000,1e-3,2e-4,.1,2,1e-4};                                // the fluid pushes with p A, the lip needs m p Ac
 near(seal_opening(s,5e5),0,0,"pressed seal");near(seal_opening(s,1e6),1e-5,1e-18,"lifted seal");near(seal_opening(s,1000/1.2e-3),1e-5*.5,1e-9,"half lifted seal");
 near(seal_opening(s,0),0,0,"no pressure");Seal open{0,1,0,1,0,3e-4};near(seal_opening(open,10),3e-4,1e-18,"open hole");
}
static void solids(){
 near(orifice_resistance(1000,.002,.0002,1,.5),25,1e-12,"orifice force");
 V p;check(rim_support({},V{1,0,0},1,{0,0,1},.6,.8,p),"rim intersection");
 near(p.z,.8,1e-12,"clipped circular support");
 near(rod_rate(200e9,.001,2),1e8,1e-6,"axial");
 near(torsion_rate(80e9,2e-7,2),8000,1e-9,"torsion");
 near(helix_rate(80e9,.01,.1,10),10000,1e-8,"coil");
 for(double k:{helix_rate(80e9,.01,.1,10),cantilever_rate(200e9,1e-8,1)}){
  System s;s.clock.step=.00005;s.gravity={};s.bodies={body(0),body(10)};
  s.bodies[1].p.x=1.01;s.links.push_back({0,1,{},{},1,k,0,{}});
  double last=1.01,t0=-1,period=0;
  for(int i=0;i<16000;i++){s.step(.00005);double x=s.bodies[1].p.x;
   if(last>=1 && x<1){if(t0>=0){period=s.clock.time-t0;break;}t0=s.clock.time;}last=x;}
  near(period,2*pi*std::sqrt(10/k),.0001,"elastic period");}
 Solid s;Ledger l;near(s.stress(steel,.001,0,1,l),210e6,.001,"Hooke");
 near(s.stress(steel,steel.expansion*50,50,1,l),0,1e-6,"expansion");
 double stress=s.stress(steel,.01,0,1,l);check(stress>steel.yield && stress<steel.ultimate && l.deformation>0,"flow");
 near(s.stress(steel,s.plastic,0,1,l),0,.01,"residual strain");
 s.stress(steel,1,0,1,l);check(s.fractured,"fracture");
 Solid fatigue;fatigue.cycle(40,100);fatigue.cycle(60,100);check(fatigue.fractured,"Miner");
 fatigue.cycle(1e12,100);near(fatigue.fatigue,1.,0,"fatigue ceases at rupture");
 Material specimen=steel;specimen.E=1000;specimen.yield=10;specimen.hardening=100;
 Solid hard;Ledger work;near(hard.stress(specimen,.032,0,.05,work),12,1e-12,"hardened stress");
 near(work.deformation,.011,1e-15,"integrated plastic work at rising yield stress");
 for(double factor:{1e-12,1.,1e8}){
  System system;system.gravity={};system.bodies={body(1000),body(.1)};
  system.bodies[1].p.x=1.001;system.links.push_back({0,1,{},{},1,2e8,1000,{}});
  system.links[0].joint.factor=factor;system.step(.5);
  check(std::abs(system.bodies[1].p.x-1)<.002,"stiff and free");
 }
}
static void collisions(){
 near(hertz(1e9,.01,.0001),400./3,1e-10,"Hertz");
 near(hertz_peak(100,.1,.001),150/(pi*.0001),1e-8,"pressure");
 for(double restitution:{0.,.6,1.}){
  Body a=body(2),b=body(3);a.v={4,1,0};b.v={-1,0,0};a.p={-1,0,0};b.p={1,0,0};
  Ledger before,after;before.observe(a);before.observe(b);
  auto hit=impact(a,b,{},{-1,0,0},restitution,.2,after);
  near(hit.impulse,6*(1+restitution),1e-12,"collision impulse");
  after.observe(a);after.observe(b);near(after.balance(),before.balance(),1e-12,"mixed energy");
  near(norm(after.momentum-before.momentum),0,2e-15,"mixed momentum");
  near(norm(after.angular-before.angular),0,2e-15,"mixed angular momentum");
 }
 double mu=.65,angle=std::atan(mu);V normal{std::sin(angle),std::cos(angle),0};
 Body block=body(),plane=body(0);Ledger heat;
 for(int i=0;i<2000;i++){block.v.y-=9.81*.0005;
  impact(block,plane,block.p,normal,0,stribeck(mu,.5,norm(block.v-V{0,-9.81*.0005,0}),.01),heat);}
 near(norm(block.v),0,1e-12,"limiting slope");
 near(hysteresis(100,.001,.1),1,1e-12,"hysteresis");
}
static void distributed_impact(){
 Body a=body(2),b=body(2);
 a.p.x=-1;b.p.x=1;a.v.z=1;b.v.z=-1;
 ImpactGroup g;g.add(a);g.add(b);g.collect();
 Ledger before;before.observe(a);before.observe(b);
 V J{0,8,0},point{1,0,0};
 V initial=g.combined.velocity(point-g.combined.p);
 g.combined.at(J,point-g.combined.p);
 double work=power(J,(initial+g.combined.velocity(point-g.combined.p))*.5);
 g.distribute();
 Ledger after;after.observe(a);after.observe(b);
 near(norm(after.momentum-before.momentum-J),0,1e-12,"distributed linear impulse");
 near(norm(after.angular-before.angular-cross(point,J)),0,1e-12,"distributed angular impulse");
 near(after.kinetic-before.kinetic,work,1e-12,"distributed work");
 near(beam_compliance(2,1,1e5),8./(48e5),1e-14,"central point deflection");
 PlasticContact surface;Ledger loss;
 near(surface.push(.03,0,1e5,0,1000,1e5,1,.01,loss),2000,1e-10,"linear hardening");
 near(surface.set,.01,1e-14,"permanent set");near(loss.deformation,15,1e-12,"permanent work");
 near(crush_stroke(15,1000,1e5),.01,1e-12,"work inversion");
 near(surface.push(.005,0,1e5,0,1000,1e5,1,.01,loss),0,0,"unloaded gap");
}
static void loading_cycle(){
 near(pumping_work(25000,101325,.004),-305.3,1e-12,"pressure loop");
 CrushLaw layer{1e6,.1,2e6,.2,5e6,4e6};
 auto pair=compress_pair(.125,layer,0,layer,0);
 near(pair.force,50000,.001,"series load");
 near(pair.set_a,.05,1e-9,"permanent shortening");
 near(pair.elastic_a,312.5,.001,"unloading triangle");
 near(layer.work_at(pair.set_b),1250,.001,"yield work");
 auto strip=layer.portion(.25);auto edge=compress_pair(.125,strip,0,strip,0);
 near(edge.force,.25*pair.force,.001,"parallel column force at equal stroke");
 near(strip.work_at(edge.set_b),312.5,.001,"quarter section yield work");
 auto release=compress_pair(.11,layer,.05,layer,.05);
 near(release.force,20000,.001,"series unloading");
 near(layer.compress_set(.11,.05,2e6),.11/1.5,1e-12,"linear series tangent");
 near(layer.set_from_work(5000+20000+21250),.25,1e-10,"dense backing work");
 auto support=compliant_support(.01,2,1e5,200,1./10,.001);
 near(support.impulse,1.6/1.03,1e-12,"implicit support impulse");
 near(compliant_support(.01,-10,1e5,200,1./10,.001).impulse,0,0,"unilateral release");
 near(wear_depth(2e5,.5,1e9,.02,1e-4),2e-6,1e-15,"sliding depth");
 near(hot_wear(1e-4,700,600,100),2e-4,1e-15,"hot wear");
 Box box{{},{1,1,1}};Body a=body(),b=body();b.p={.5,.1,1.98};
 near(norm(face_contact(box,a,box,b,{0,0,-1})-V{.25,.05,.99}),0,1e-12,"clipped face centroid");
}
static void balance(){
 System s;s.gravity={};s.bodies={body(2),body(3)};
 s.bodies[1].p.x=1.05;s.bodies[0].v.x=1;
 s.links.push_back({0,1,{},{},1,3e4,80,{}});
 s.nodes={{210,450},{400,270}};s.thermal_links={{0,1,40}};s.powers={2,0};
 s.volumes={{gas_volume(.01,2e5,300,{287,1.4}),{287,1.4}},
            {gas_volume(.01,1e5,300,{287,1.4}),{287,1.4}}};
 s.ports={{0,1,.000001,.65}};
 Ledger start=s.audit();s.step(.8);Ledger end=s.audit();
 near(end.balance(),start.balance(),1e-6,"coupled balance");
 near(norm(end.momentum-start.momentum),0,1e-12,"coupled momentum");
 check(s.exchange.heat>30 && s.exchange.numerical>0,"viscous and integration losses");
}
static void environment(){
 System flow;flow.gravity={};flow.medium.wind={10,0,0};flow.medium.density=1.2;
 flow.bodies={body(2)};flow.surfaces={{0,{},{0,1,0},.5,1,0}};
 flow.lines={{.001,1.5e9,0}};flow.volume_flow={.000001};
 flow.step(.0005);
 near(flow.bodies[0].v.x,30*.0005/2,1e-15,"wind force");
 near(flow.lines[0].pressure,750.,1e-9,"hydraulic pressure");
 near(flow.audit().balance(),0,1e-13,"fluid boundary work");
 System balls;balls.gravity={};balls.bodies={body(),body()};balls.spheres={{0,.1,1,0},{1,.1,1,0}};
 balls.bodies[0].p.x=-.101;balls.bodies[1].p.x=.101;balls.bodies[0].v.x=2;
 balls.step(.02);near(balls.bodies[1].v.x,2.,1e-12,"equal mass exchange");
 near(balls.audit().balance(),2,1e-12,"elastic pair balance");
}
static void machines(){
 System sys;sys.gravity={};sys.rotors={{2,12,0},{1,0,0},{3,0,0}};
 sys.gears={{0,1,2,1e6},{1,2,3,1e6}};sys.step(.1);
 auto r=sys.rotors;near(r[0].speed,6*r[2].speed,1e-12,"two reductions");
 near(r[0].energy()+r[1].energy()+r[2].energy()+sys.exchange.heat,144,1e-11,"mesh losses");
 Thread t{.0015,.009,.12,.007,.15,4e7,30000,45000};
 near(t.preload(.25),15000,1e-9,"thread extension");
 double ideal=t.pitch/(pi*t.diameter),phi=std::atan(.12/std::cos(pi/6));
 near(t.torque(15000),15000*(.0045*std::tan(phi+std::atan(ideal))+.007*.15),1e-10,"helix");
 near(t.preload(1),0,0,"strip");
 sys.bodies={body(0),body(5)};sys.threaded.push_back({0,1,{0,1,0},t,3000});
 for(int i=0;i<2000;i++){sys.bodies[1].v.x+=.15*std::sin(i*.08);sys.step(.0005);}
 check(sys.threaded[0].clamp<2900,"shaken plate");
}
static void thermal_scenes(){
 GasProperties gas{287,1.4};auto cylinder=gas_volume(.002,1e5,300,gas);
 double W=polytropic_work(1e5,.002,.001,1.4);
 cylinder.volume=.001;cylinder.internal_energy-=W;
 near(gas_state(cylinder,gas).pressure,1e5*std::pow(2.,1.4),1e-8,"sealed piston");
 HeatNode disc{500,450};double air=293,area=.2;
 double Re=reynolds_number(1.2,10,.2,1.8e-5);
 double h=convection_coefficient(nusselt_plate(Re,.71),.026,.2);
 for(int i=0;i<10000;i++)disc=heat_added(disc,-convection_power(h,area,disc.temperature,air)*.001);
 near(disc.temperature,air+157*std::exp(-h*area*10/500),.001,"disc in wind");
 RubberCurve material{{.6,1,2},{.3,1,2},300,2,100,2e5,.1};
 double mu=rubber_friction(material,1,300,2e5),slope=1.;
 double weight=98.1,N=weight*std::cos(slope),v=1;
 auto force=brush_patch({.1,1e5,N,mu},{0,v,0,0});
 double net=weight*std::sin(slope)+force.force_x;
 near(net,weight*(std::sin(slope)-std::cos(slope)*.9),1e-10,"sliding elastomer");
 near(force.heat_rate,-force.force_x*v,1e-10,"sliding heat");
}
static void rounded_contacts(){
 double angle=.15,step=1e-6;auto cut=chord_contact(.5,.05,angle);
 double derivative=(chord_deficit(.5,.05,angle+step)-chord_deficit(.5,.05,angle-step))/(2*step);
 near(derivative,-cut.tangent,5e-10,"eccentric contact virtual work");
 near(chord_deficit(.5,.05,0),.05,1e-15,"chord at normal");
 near(chord_deficit(.5,.05,pi),0,0,"intact arc");
 near(chord_deficit(.5,.05,std::acos(.90)),0,1e-15,"chord end");
 RoundedDisc a{{0,0,0},{1,0,0},.4,.1},b{{.12,0,.7},{1,0,0},.4,.1};Touch t;
 check(disctouch(a,b,t),"rounded shoulder contact");double gap=std::hypot(.12,.1);
 near(t.depth,.2-gap,1e-12,"parallel disc shoulder depth");
 near(norm(t.normal-V{-.12/gap,0,-.1/gap}),0,1e-12,"parallel disc shoulder normal");
 // Construct a common support line on two skew surfaces independently.
 // Pure rotation about either symmetry axis has no speed along that line.
 V ax=unit({1,.036,.05}),bx=unit({1,-.036,0}),n=unit({1,.015,.01});
 V ca=unit(n-ax*dot(n,ax))*.2235+unit(n-bx*dot(n,bx))*.2235+n*.25;
 RoundedDisc A{ca,ax,.356,.1325},B{{},bx,.356,.1325};Touch ab,ba;
 check(disctouch(A,B,ab) && disctouch(B,A,ba),"skew rounded supports touch");
 near(ab.depth,.015,1e-11,"skew support depth");
 near(norm(ab.normal-n)+norm(ab.normal+ba.normal),0,2e-8,"skew common normal and exchange");
 near(dot(cross(ax,ab.point-ca)*120-cross(bx,ab.point)*120,ab.normal),0,1e-6,"rotation tangent to common normal");
 RoundedDisc deep_a{{},{1,0,0},.40,.06},deep_b{{.03,.04,.10},unit({1,.3,.05}),.40,.06};
 check(disctouch(deep_a,deep_b,ab),"intersecting medial discs");
 near(ab.depth,.12,1e-12,"medial planes intersect inside both sections");
 near(dot(cross(deep_a.axis,ab.point-deep_a.centre)*140-cross(deep_b.axis,ab.point-deep_b.centre)*110,ab.normal),
      0,1e-11,"spin cannot advance an intersecting envelope");
 Touch face;
 check(ring_plate({.046,0,0},{1,0,0},.305,.051,.40,.8,face),"annulus against plane");
 near(face.depth,.005,1e-12,"annulus compression");near(norm(face.point-V{-.0025,0,0}),0,1e-12,"full annulus pressure centroid");
 check(!ring_plate({.046,0,.8+.305+.051+.001},{1,0,0},.305,.051,.4,.8,face),"finite face end");
 b.centre.z=1;check(!disctouch(a,b,t),"rounded bodies clear");
 V anchors[5]{},tips[5]{},origin{2,.1,0};Q q{};double lengths[]={1,9,9,9,9};
 check(fit_platform(anchors,tips,lengths,origin,q,0,1),"single sphere plus plane");
 near(norm(origin-V{1,0,0}),0,2e-9,"unconstrained platform coordinates");
 Body frame=body(0);Box housing{{},{.3,.4,.5}};
 a.centre={.38,0,0};check(cylinder_box(a,housing,frame,t),"circular end meets plane");
 near(t.depth,.02,1e-12,"axial overlap");near(t.normal.x,1,1e-12,"axial normal");
 a.centre={0,0,.87};check(cylinder_box(a,housing,frame,t),"circular side meets plane");
 near(t.depth,.03,1e-12,"radial overlap");near(t.normal.z,1,1e-12,"radial normal");
 a.centre.z=.91;check(!cylinder_box(a,housing,frame,t),"radial clearance");
 Body base=body(9);Rotor r{2,13,0};AxialPoint p{base,&r,{1,0,0},{0,-.31,.08},{.17,-.23,.02}};
 V j{-.8,1,2},before=p.velocity();double E=base.kinetic()+r.energy(),inv=p.inverse_mass(unit(j));
 p.push(j);V after=p.velocity();
 near(dot(after-before,unit(j)),norm(j)*inv,1e-12,"rotor point mobility");
 near(base.kinetic()+r.energy()-E,dot(j,(before+after)*.5),1e-12,"rotor point virtual work");
}
static void reductions(){
 // Compare the isolated scalar response against full block assembly through clearance and yield.
 for(double x:{-.003,-.0004,0.,.0004,.003})for(double speed:{-2.,0.,2.}){
  Body a=body(8),b=body(4);b.v.x=speed;Joint full,reduced;
  full.factor=.7;full.play=.0005;full.limit=900;reduced=full;
  Row r[]={{{1,0,0},{},{},x,2e6,500,&full}};connect(a,b,r,.0005);
  double demand,force=scalar_load(reduced,x,speed,2e6,500,1./8+1./4,.0005,900,demand);
  near(force,r[0].applied,1e-9,"scalar row force");near(reduced.slip,full.slip,1e-12,"scalar row slip");
 }
 RubberCurve curve{{.27,.32,.93},{.97,1.4,5.6},353.15,1.6,96,215000,.09};
 FrictionGrid grid;grid.build(curve);
 for(double temp=251;temp<423;temp+=3.7)for(double speed=.31;speed<98;speed*=1.21){
  double pressure=12000+4500*speed,stat,kin;grid.coefficients(speed,temp,pressure,stat,kin);
  near(stat,rubber_friction(curve,.3,temp,pressure),.003,"static interpolation");
  near(kin,rubber_friction(curve,speed,temp,pressure),.003,"sliding interpolation");}
 Body anchor=body(40),b=body(2),a2=anchor,b2=b;Block<3> block;Joint j[3],k[3];
 for(int i=0;i<200;i++){double ang=i*.0003;V dir{std::cos(ang),std::sin(ang),0};
  Row r[]={{dir,{0,.1,0},{0,-.1,0},.0001,2e6,1000,j},
  {{0,1,0},{.1,0,0},{-.1,0,0},-.0003,2e6,1200,j+1},{{0,0,1},{},{},0,3e6,1200,j+2}};
  Row full[3];std::copy(r,r+3,full);for(int n=0;n<3;n++)full[n].joint=k+n;
  connect(a2,b2,full,.0005);check(block.apply(anchor,b,r,.0005,false),"reused tangent");
  near(norm(b.v-b2.v),0,.0001,"modified Newton velocity");}
}
static void folding(){
 auto tube=Column::tube(1.,.01,.01,200e9,800e6,0);
 near(tube.collapse(pi*.0001*800e6,0),pi*pi*tube.EI,1e-7,"plastic section with zero eccentricity");
 near(tube.critical,std::pow(pi,3)*500.,1e-7,"pinned solid Euler mode");
 near(tube.straight,200e9*pi*.0001,1e-7,"unloaded axial tangent");
 auto short_tube=Column::tube(.03,.01,.01,200e9,800e6,0);
 check(short_tube.critical<pi*.0001*800e6 && short_tube.critical>.99*pi*.0001*800e6,"stocky squash limit");
 double set=.02;
 near(tube.resistance(set),tube.plastic_moment/std::sqrt(set*(2-set)/4),1e-6,"hinge virtual work");
 check(tube.rate(set)<tube.straight && tube.resistance(set)<tube.critical,"residual bow");
 Body fixed=body(0),bob=body(1);bob.v.x=-10;
 Joint ends[2];Row rows[]={{{1,0,0},{},{},0,1e6,0,&ends[0]},{{1,0,0},{},{},0,1e6,0,&ends[1]}};
 rows[0].compression=1000;rows[0].room=.1;Ledger ledger;
 connect(fixed,bob,rows,.001,&ledger);
 near(rows[0].applied,1000,1e-7,"plastic plateau");
 near(rows[1].applied,4500,1e-7,"coupled elastic member");
 near(rows[0].shortened,.0035,1e-12,"residual shortening");
 near(ledger.deformation,3.5,1e-9,"plastic work");
 near(50.,bob.kinetic()+.5e6*(.001*.001+.0045*.0045)+ledger.deformation+ledger.numerical,1e-9,"fold energy closure");
 near(seated_opening(-1e4,500,0,.05,.06),0,0,"compression within footprint");
 near(seated_opening(1e4,0,0,.05,.06),1e4,0,"open group tension");
 near(simply_supported_modal_mass(2,8),8,0,"first bending mode mass");
 near(three_hinge_load(2,1,1200),4800,0,"clamped midspan plastic collapse");
 std::array<V,4> compass{{{0,1,0},{0,0,1},{0,-1,0},{0,0,-1}}};
 double folded[]={.01,0,0,0};V free=free_disc<4>(folded,compass);
 near(norm(free-V{.0025,.005,0}),0,1e-14,"unloaded tilt and translation");
 V flat[]={{0,0,0},{.12,0,0}};auto sec=sheet_section(flat,.002);
 near(sec.second,.002*std::pow(.12,3)/12,1e-17,"sheet second moment");
 near(sec.plastic,.002*.12*.12/4,1e-16,"sheet plastic modulus");
 near(span_compliance(1,2,.5,1,300,5000),.75*.5/5000,1e-15,"common support motion");
 // Four independent elastic strips on an elastic, tilting disc and an elastic base.
 CrushLaw strip{1,1,1,2,1,1e5,1e10},base{1,1,1,2,1,2e6,1e10};
 double gaps[]={.01,.01,.01,.01},prior[4]{};V arm[]={{0,1,0},{0,0,1},{0,-1,0},{0,0,-1}};
 auto f=annular_contact(0,1,strip,gaps,prior,arm,arm,1e6,base,0);
 near(f.hard,2500,.0001,"four parallel strips in series with web and base");
 near(f.metal_rate,1/(1./4e5+1e-6),1e-7,"condensed annular tangent");
 near(norm(f.centroid),0,1e-12,"centred pulse");near(f.work,0,0,"elastic unloading");
 CrushLaw rib{1e5,.02,1e5,.04,1e6,2.5e5,100};
 auto yielded=annular_contact<4,4>(0,1,strip,gaps,prior,arm,arm,1e6,base,0,&rib,prior,arm);
 // Four ribs in parallel, each reaches 100 N before hardening at 100 kN/m.
 double total=(.01+.001)/(1./4e5+1./1e6+1./4e5+1./2e6);
 near(yielded.hard,total,1e-6,"distributed plastic supports");
 near(yielded.support_set[0],(total/4-100)/1e5,1e-12,"permanent support bow");
 gaps[1]=gaps[2]=gaps[3]=-1;
 auto edge=annular_contact(0,1,strip,gaps,prior,arm,arm,1e6,base,0);
 near(edge.hard,.01/(1e-5+1e-6+.5e-6+2e-6),.0001,"eccentric tilt compliance");
}
static void flow_sections(){
 Body a=body(2),b=body(0);a.v={-3,1,0};ContactRegion patch;double before=a.kinetic();
 auto touched=patch.apply({a,nullptr,{}, {},{}},{b,nullptr,{}, {},{}},{1,0,0},.02,1e5,30,.4,.001);
 near(before-a.kinetic(),patch.stored+touched.support.heat,1e-12,"finite region midpoint work");
 near(patch.release(),touched.support.elastic,1e-12,"leaving edge releases its store");

 // Preload to first yield, then an impulse of 0.1 N s gives midpoint
 // travel (2 - 0.1/(2*10))*0.001 m. The spring stays at 5 J.
 Body slider=body(10),fixed=body(0);slider.v.x=-2;ContactRegion yielded{5.};
 auto flow=yielded.apply({slider,nullptr,{},{},{}},{fixed,nullptr,{},{},{}},{1,0,0},.2,1000,0,0,.001,100);
 near(flow.yielded,.001995,1e-12,"constant flow beyond yield");
 near(flow.support.heat,100*flow.yielded,1e-12,"plastic work once");
 near(yielded.stored,5,1e-12,"recoverable strain at yield");

 double radiant=enclosure_equilibrium(350.,290.,.2,.78,0.);
 near(radiant,std::pow(.2*std::pow(350.,4)+.8*std::pow(290.,4),.25),1e-10,"enclosure radiation equilibrium");
 near(pin_limit(.012,.05,.022,1080e6),8*1080e6*.012*.012*.012/(6*.078),1e-9,"distributed pin plastic limit");
 near(pin_membrane(.025,.05,.012,205e9,1080e6),.5*pi*.012*.012*1080e6/std::sqrt(2.),1e-9,"inclined yielding pin");
 // Two series Hertz contacts, unit pitch, axial load line. Raising preload eightfold doubles tangent.
 near(race_tilt_rate(8,1,0,pi/2,1,.75,8),6.,1e-12,"double race tangent");
 for(double x:{0.,10.,40.}){
  auto field=momentum_wake(50,.7,2.,1.2,x);
  // Midpoint radial quadrature over the half-plane with elliptical coordinates.
  double deficit=0;for(int i=0;i<1000;i++){
   double r=(i+.5)*.008,du=field.deficit(r*field.wy,0);
   deficit+=pi*field.wy*field.wz*r*.008*du*(50-du);}
  near(deficit,.5*.7*2500,.003,"wake momentum integral");
  near(field.deficit(field.wy,0)/field.amplitude,std::exp(-.5),1e-12,"lateral Gaussian");
 }
 near(dipole_flow(40,1,2,0).z,10,1e-12,"lateral potential velocity");
 near(dipole_flow(40,1,0,2).z,-10,1e-12,"upstream potential velocity");
 double film=1;for(int i=0;i<1000;i++)film=coverage(film,0,.038,38.);
 near(film,std::exp(-1.),.0002,"one cleaning length");
 near(rut_resistance(65000,.25,.01),162.5,0,"swept volume work");
 near(soil_shear(4000,.025,1200,.4),1630,0,"cohesion plus normal friction");
}
// A journal in oil: data-sheet viscosity, the steady closed-form solution against the path, and metal contact.
static void journals(){
 near(oil_viscosity(313.15,77e-6,13.5e-6),77e-6,1e-10,"viscosity at 40 C");near(oil_viscosity(373.15,77e-6,13.5e-6),13.5e-6,1e-11,"viscosity at 100 C");
 check(oil_viscosity(423.15,77e-6,13.5e-6)<6.5e-6 && oil_viscosity(423.15,77e-6,13.5e-6)>5e-6,"a 40 oil keeps 5 to 6.5 mm2/s at 150 C");
 // Petroff: mu 10 mPa s, 600 rad/s, 25 mm, 17 mm wide, 25 um: 2 pi .01 600 .025^3 .017/25e-6 = .4006 N m
 near(film_torque(.01,600,.025,.017,25e-6,0),.40055,1e-4,"Petroff");
 near(asperity_pressure(1e-6,.25e-6,1.6e8),0,0,"four times the roughness keeps the faces apart");check(asperity_pressure(.3e-6,.5e-6,1.6e8)>1e6,"a film thinner than the roughness lets them touch");
 // The path under a steady load ends at the eccentricity of Ocvirk's closed form. Booker's fit is good to 2 %.
 for(double e:{.2,.5,.8,.9}){
  JournalBearing b{.025,.0125,25e-6};b.roughness=1e-9;const double w=600;const BearingOil oil{383.15,77e-6,13.5e-6,0,1};BearingMotion m{};double T=383.15,fx[90],fy[90]{};
  for(int k=0;k<30;k++){
   const double mu=(870-.65*(T-288))*oil_viscosity(T,oil.at40,oil.at100)*oil.thinning,F=short_bearing_load(mu,w*b.radius,b.length,b.clearance,e);
   for(double& f:fx)f=F;
   m=journal_path(b,oil,fx,fy,90,.002,w/2,w);T=m.film_temperature;}
  near(1-m.least_film/b.clearance,e,.02,"steady journal");}
 // No oil: metal bears all of the load, and friction is .10 F R.
 double fx[60],fy[60]{};for(double& f:fx)f=5000;
 const auto dry=journal_path({.025,.017,25e-6},{383.15,77e-6,13.5e-6,0,0},fx,fy,60,.002,300,600);
 near(dry.contact,5000,50,"dry journal");near(dry.torque,.1*5000*.025,.5,"dry friction");
}
// Crank and cam mechanisms, one-sided contact, and a whole four-stroke cycle.
static void reciprocation(){
 SliderCrank crank{.043,.143};double h=1e-5;
 near(crank.drop(0),0,0,"dead centre");near(crank.drop(pi),.086,1e-15,"stroke");
 for(double a:{.3,1.2,2.5,4.}){
  near(crank.slope(a),(crank.drop(a+h)-crank.drop(a-h))/(2*h),1e-10,"slide speed per crank speed");
  near(crank.curvature(a),(crank.slope(a+h)-crank.slope(a-h))/(2*h),1e-9,"slide acceleration");
 }
 near(crank.curvature(0),.043*(1+.043/.143),1e-15,"r (1 + r/l) at dead centre");       // Heywood, eq. 14.4
 near(mean_slide_speed(.086,150),25.8,1e-12,"86 mm at 9000 turns a minute");
 LiftProfile cam(.010,1.25,.0003,.35);
 near(cam.at(0).height,cam.height(),1e-15,"full lift");near(cam.at(0).slope,0,0,"dwell of the nose");
 near(cam.at(1.25).height,.0003,2e-6,"ramp at the foot of the lobe");near(cam.at(1.7).height,0,0,"base circle");
 double sum=0;for(double c:cam.c)sum+=c;near(sum,-1,1e-12,"polynomial closes");
 for(double a:{-.9,.2,.8,1.1,1.4}){
  near(cam.at(a).slope,(cam.at(a+h).height-cam.at(a-h).height)/(2*h),1e-9,"cam slope");
  near(cam.at(a).curvature,(cam.at(a+h).slope-cam.at(a-h).slope)/(2*h),1e-7,"cam curvature");
 }
 // The spring keeps a mass on the nose up to w^2 = F/(m |h''|), Newton's second law.
 Follower f{.1,30000,250,0};double nose=-cam.at(0).curvature,expected=std::sqrt((250+30000*cam.height())/(.1*nose)),limit=lift_off_speed(f,cam);
 check(limit<=expected*(1+1e-12) && limit>.93*expected,"float follows spring force over inertia");
 near(lift_off_speed({.4,30000,250,0},cam),limit/2,1e-9*limit,"four times the mass floats at half the speed");
 std::vector<double> z(720);
 auto calm=follow(f,cam,.8*limit,pi,720,z.data()),wild=follow(f,cam,1.35*limit,pi,720,z.data());
 check(calm.least_force>0 && calm.flight==0,"contact below the limit");check(wild.least_force<0 && wild.flight>.0005,"flight above it");
 auto quiet=follow({.1,30000,250,.0002},cam,300,pi,720,z.data()),loud=follow({.1,30000,250,.0008},cam,300,pi,720,z.data());
 check(loud.seating_speed>4*quiet.seating_speed,"play beyond the ramp lands hard");
 // Without friction the contact force averages to the mean spring force: momentum returns to its start each turn.
 double spring=0;auto slow=follow({.1,30000,250,0},cam,.5*limit,pi,720,z.data());for(double x:z)if(x>0)spring+=(250+30000*x)/720;
 near(slow.mean_force,spring,.02*spring,"impulse over a turn");
 // A steel ring of 86 mm that is 100 K hotter than its bore of the same steel: pi 86 mm 12e-6 100 = .324 mm less gap.
 near(end_gap(.0005,.086,12e-6*200,12e-6*100),.0005-.000324,1e-6,"ring gap closes with heat");
 near(ring_pressure(.0001,.086,.0032,200e9),200e9*.0001/(pi*.086)*.0032/.043,1,"hoop stress of a butted ring");near(ring_pressure(-1e-4,.086,.0032,200e9),0,0,"an open ring only has its own spring");
 near(archard_rate(1e-4,2e6,20,2e9),2e-6,1e-18,"Archard");
 // 0.6 kg on an 86 mm stroke at 9000 turns a minute: .6 * .043 * 942.5^2 * 1.3007 = 29.8 kN.
 near(inertia_speed(crank,.6,0,29809),942.5,.3,"inertia load of a piston at dead centre");
 near(rupture_time(1000,23000),3.6e6,1e-3,"Larson-Miller: 1000 h at 1000 K for P = 23000");
}
static void four_strokes(){
 // Shut valves, cold walls removed from play by a short stroke time: compression is adiabatic, p V^k = const.
 constexpr int n=720;std::vector<double> none(n,0.),in(n),out(n);
 Chamber c{{.043,.143},.086,56.77e-6};c.wall=310;
 for(int i=0;i<n;i++){double a=(i+.5)*720/n;in[i]=a>350&&a<590?6e-4*std::sin((a-350)*pi/240):0;out[i]=a>130&&a<370?5e-4*std::sin((a-130)*pi/240):0;}
 CycleInput d{300,101325,300,101325,900,0};
 auto cold=work_cycle(c,in.data(),out.data(),d,n);
 const double swept=.25*pi*.086*.086*.086,ratio=1+swept/56.77e-6;
 check(cold.work<0,"a motored engine takes work");
 near(cold.fresh/(101325/(287.*300)*swept),.97,.12,"filling at moderate speed");
 // Fuel: no more work than the ideal Otto cycle, and a fair part of it.
 d.heat=2.5e6;auto hot=work_cycle(c,in.data(),out.data(),d,n);double otto=1-std::pow(ratio,-.34),eta=hot.work/(hot.fresh*d.heat);
 check(eta<otto && eta>.55*otto,"below the Otto efficiency 1 - r^(1-k)");
 // Heywood fig. 5-9: a naturally aspirated engine at full load peaks at 50 to 90 bar.
 check(hot.peak_pressure>45e5 && hot.peak_pressure<95e5,"peak pressure of an atmospheric engine");
 Chamber tight=c;tight.clearance=50e-6;check(work_cycle(tight,in.data(),out.data(),d,n).work>hot.work,"compression pays");
 // A leak costs more at low speed: its share goes with the time the gas has.
 Chamber leaky=c;leaky.leak=1e-6;double slow,fast;{auto r=work_cycle(leaky,in.data(),out.data(),d,n);fast=r.leaked;d.speed=100;slow=work_cycle(leaky,in.data(),out.data(),d,n).leaked;}
 near(slow/fast,3,.7,"leak share against speed");
 auto held=out;for(double& x:held)x=std::max(x,2e-5);d.speed=300;check(work_cycle(c,in.data(),held.data(),d,n).work<.9*hot.work,"a valve held open loses the pressure");
 near(valve_area(1,.033,.8),.8*.72*.25*pi*.033*.033,1e-12,"throat limits a wide open valve");near(valve_area(.001,.033,1),pi*.033*.001*.7071,1e-12,"curtain of a small lift");
}
int main(int argc,char** argv){
 // Uniform normal pressure on a complete circular lip acts through its centre.
 V centre=lip_centroid({},V{1,0,0},.25,.12,V{-1,0,0},V{.12,0,.25},.01,-.3,.3);
 near(norm(centre-V{.12,0,0}),0,1e-14,"uniform circular pressure centroid");
 near(flange_opening(-1000,0,0,.05),0,0,"compression closes the seated joint");
 near(flange_opening(-1000,100,0,.05),2000*std::sqrt(2.)-1000,1e-9,"eccentric four-fastener load");
 fasteners();
 vocabulary(argc>1?argv[1]:std::filesystem::path(__FILE__).parent_path());
 flow_sections();folding();environment();rounded_contacts();loading_cycle();distributed_impact();reductions();motion();shared_rotor();pendulum();solids();collisions();machines();thermal_scenes();balance();reciprocation();journals();four_strokes();
 std::cout<<"mechanics scenes passed\n";
}
