#pragma once
#include <algorithm>
#include <cmath>
#include <cstddef>
#include "engine.h"
#include "../physics/boundary_flow.hpp"
#include "../physics/panel.hpp"
#include "../physics/geometry.hpp"
#include "../physics/block.hpp"
#include "../physics/friction_grid.hpp"
#include "../physics/impact_group.hpp"
#include "../physics/elements.hpp"
#include "../physics/fastener.hpp"
#include <array>
#include <memory>
#include <limits>
#include <vector>
#include <cstring>
#include <cstdint>
using namespace phys;
#define X(name,count) double name[count];
struct Spec {
#include "spec.def"
};
struct State {
#include "state.def"
};
struct Measure {
#include "measure.def"
};
struct JointIndex {
#include "joints.def"
};
#undef X
// C callers pass flat binary64 rows. Fail at build time on an incompatible ABI.
static_assert(sizeof(double)==8 && std::numeric_limits<double>::is_iec559);
#define X(name,count) +count
static_assert(sizeof(Spec)==sizeof(double)*(0
#include "spec.def"
));
static_assert(sizeof(State)==sizeof(double)*(0
#include "state.def"
));
static_assert(sizeof(Measure)==sizeof(double)*(0
#include "measure.def"
));
static_assert(sizeof(JointIndex)==sizeof(double)*(0
#include "joints.def"
));
#undef X
#define X(name,count) constexpr int J_##name=offsetof(JointIndex,name)/sizeof(double);
#include "joints.def"
#undef X
constexpr int nj=sizeof(JointIndex)/sizeof(double);
inline V vec(const double* p){return {p[0],p[1],p[2]};}
inline void put(double* p,V v){p[0]=v.x;p[1]=v.y;p[2]=v.z;}
inline void put(double* p,Q q){p[0]=q.w;p[1]=q.x;p[2]=q.y;p[3]=q.z;}
inline double clip(double x,double a,double b){return std::clamp(x,a,b);}
constexpr double G=9.81,rad=pi/180, rpm_unit=2*pi/60;
constexpr double AIR=1.20; // kg/m3
struct Track;
// The face of one guard rail beside a road point: a plane that follows the local direction of the rail.
struct RailFace {V base,inward,along;M frame()const{return {inward,{0,1,0},along};}};
struct Road {bool course=false,kerb=false;double line=0,bank=0,bank_grade=0,half=6,half_grade=0,lane=6,rail[2]{10,10},rail_grade[2]{};const Track* profile=nullptr;int index=0;double frac=0;V p{},ahead{0,0,1},left{1,0,0},normal{0,1,0};double s=0,y=0,bend=0,scale=1,inv_scale=1,slope=0,ground_rise=0;
 RailFace face(double side)const{
  int k=side>0;double y=std::copysign(rail[k],side);
  // Grade per metre of rail: the outside of a bend is longer than the centre line.
  double grade=rail_grade[k]/std::max(.3,1-y*bend);
  V inward=unit(left*std::copysign(1.,side)+ahead*grade);
  return {p-left*y,inward,cross(inward,V{0,1,0})};
 }
 // No part of a shell whose centre is nearer to the road than this can reach the rail.
 bool near_rail()const{int k=y>0;return std::abs(y)>rail[k]-2.9-2.4*std::abs(rail_grade[k]);}
};
struct Station {double line=0,bank=0,half=6,rail[2]{10,10},lane=6;V p,t,h1,h2,h3;double bend,d,inv_scale,slope,normal_y,ground_rise=0;bool changing=false;};
struct Track {
 bool course=false;std::vector<Station> stations;
 explicit Track(const double*,int,const double* surface=nullptr,const double* width=nullptr);
 Road at(double s)const;
 int span(const Road& r,V point,double& x)const;
 int rail_span(const Road& r,V point,double& x)const{
  int station=span(r,point,x),half=x>=2;x-=2*half;return 2*station+half;
 }
 Road project(V p,double guess)const{return project(p,at(guess));}
 Road project(V p,Road seed)const;
 double ground(V p)const;
};
struct RubberTable {
 std::shared_ptr<const FrictionGrid> grid;
 void coefficients(double speed,double t,double pressure,double& stat,double& kinetic)const{
  grid->coefficients(speed,t,pressure,stat,kinetic);
 }
};
struct CornerBuild {
 V in[5],out[5],coil_top,hub,centre,axis;
 Column tubes[5];double design_coil,length[5],tear_set[5],fraction,mass,k[5],spinI;
 double pin_yield[5][2]{},out_step[5]{};bool shared_xy[5]{};M inertia;Q face;RubberTable rubber;
};
// A piece of the car that meets the air, read from the spec, with the stream that the body makes at its place.
struct Piece {
 enum Kind {free,skin,ground,duct,skirt};
 Kind kind;int holder,flap_holder;Panel panel;M stream;double extra,share,open;
};
// How far a part has moved from its seat, and how it moves, in the axes of the body. The turn is about its mass centre.
struct Stance {V shift{},velocity{},spin{};M turn{};};
// What the circulation of one piece changes in the pressure coefficient on another, per m.
struct Reach {int from,to;double gain;};
struct Build {
 Spec s;std::vector<Piece> pieces;std::vector<Reach> reach;Shape shape; CornerBuild c[4];V cg,engine_pos,mount_arm[4];double shell_mass,motor_mass;M inertia;
 double ve[16],eta,esc_tangent,launch_rpm=0,total_mass,compression_p,compression_t,rev_limit;int panel_joint[16],door_slot[2]{-1,-1};Box hull;
 static void compile_gears(Spec& s){if(s.ratio[0]>=0)s.ratio[0]=-3.2;}
 explicit Build(const Spec&);
};
struct Corner {
 Body b,loose;Block<5> block;bool prior_lock=false;Rotor spin;Joint rods[5];bool tight=false,folded=false,fractured[5]{};double pin_set[5][2]{},pin_gain[5][2]{},shortening[5]{},rate[5]{},damping[5]{},capacity[5]{};HeatNode tread,core,gas,disc;
 double load=0,ratio=0,slip_side=0,slip_forward=.5,skating=0,lagx=0,lagy=0,pressure=0,wear=0,flat=0,flat_phase=0,abs=1;
 struct Mark {double phase=0,depth=0;};Mark flats[24]{};
 HeatNode rim_heat{7000,293.15};double rim_ua=0,side_ua=0,side_age=0,dirt=0,scrub=0,stop_load=0,kerb_load=0,flat_runout=0;
 struct Surface {double temperature[3]{},wear[3]{},energy[3]{},stat[3]{},moving[3]{},inv_break[3]{},
  fraction[3]{},chord[3]{},last_load=0,lateral=0,bulk_temperature=0,elapsed=0,rolling_energy=0,duct_distance=0,material_time=0;} skin;
 InertialSeat disc_seat;double pad_wear=0,disc_wear=0,caliper_seat=0;
 struct SeatBalance {V v{},L{},force{},moment{};bool active=false,loaded=false;} balance;
 static constexpr int sectors=96;double lip_set[sectors]{},spoke_set[10]{};double rim_set=0,rim_phase=0,rim_radial=0;
 V free_previous{};ContactStroke casing_stroke,metal_stroke;ContactRegion arch_stroke[4];
 double rim_runout(double radius)const{return chord_deficit(radius,rim_radial,spin.angle-rim_phase);}
 double loose_station=0;bool loose_seeded=false,left_parent=false;
 double compression=0,radius=0,coil=0,arm=0,coil_speed=0,braking=0,line=0;
 V centre{},lower{},upper{},spring_dir{};int surface=0;M free_inverse;bool locked=false,detached=false,flex=false,burst=false;
};
#include "hands.hpp"
struct FreePath {double station=0;bool seeded=false,left_parent=false;};
struct Debris {Body b;int panel;FreePath path{};};
struct Scrape {V point{};double slip=0,load=0;};
struct Car {
 std::shared_ptr<const Build> setup;Body body,motor;Corner c[4];Joint joints[nj];
 bool shaft_engaged=false;
 double input[8]{},damage[8]{},rack=0,gas=0,brake=0,clutch=0,boost=0,fuel=0,burn=0,health=1;
 double engine_torque=0,rack_force=0,shift=0,hold=0,traction=1,shaft_angle[2]{},drive[2]{},wake=0;
 double wake_area=0,shed_phase=0,wake_front=0,wake_rear=0,buffet=0,side_force=0,side_stream=0;
 double plastic[6][8]{},shell_elastic=0,rail_elastic=0,crush[8]{},rail_work=0,heat=0,residual[8]{};V dent[8]{},door_force[2]{};
 struct Induction {double omega=0,air_flow=0,exhaust_flow=0,exhaust_power=0,charge_temperature=293.15,
  timing=1,elapsed=0,leak_flow=0,leak_heat=0;} induction;
 double shift_duration=0,shift_from_speed=0,shift_start_clutch=0;
 int next_gear=1;bool downshift=false;
 Scrape scrapes[8]{};ContactStroke edge_stroke,rail_stroke[3];double door_set[2]{};int rail_feature[3]{-1,-1,-1},rail_face=-1;
 double mount_k[4]{};bool individual_mounts=false;
 int gear=1,id=0;unsigned loose_wheels=0,floor_mask=0;bool active=true,aligning=false,dented=false;
 FreePath motor_path;std::vector<Debris> debris;V cg{};double fuel_accounted=0;
 Rotor crank,output;unsigned thermal_tick=0;double oil_ua=0,oil_input=0;HeatNode coolant,oil,block;V acceleration{},before_v{},before_w{},surface_force[16]{},surface_pull[16]{};double surface_lever[16]{};Channel channel;double inner_air=0,bound[80]{};V air_flow{},air_spin{};M surface_basis{};bool struck=false;Road road{};
 double carcass_rate(int i)const{
  const auto& s=setup->s;
  return s.tyre_carcass_rate[i]*((c[i].burst?.13:.45)+(c[i].burst?.87:.55)*std::max(0.,c[i].pressure)/std::max(1.,s.tyre_pressure[i]));
 }
 explicit Car(std::shared_ptr<const Build>);
 V origin()const{return body.point(-cg);}
 Box hull()const{Box box=setup->hull;box.centre+=setup->cg-cg;return box;}
 void mass_update();void detach_panel(int);void refit(int);void split_hub(int);void bearing(int,double);
 V mount_arm(int i)const{return setup->mount_arm[i];}
 bool motor_supported()const{
  for(int i=0;i<4;i++)if(mount_k[i]>0 && !joints[J_engine_mount+i].broken)return true;
  return false;
 }
 V hub(int i)const;
 Q orient(int i)const;
 bool fit();void settle();void place(Road,double offset,double speed);
 double bar_extension(int i,double travel)const{return deadband(travel,joints[J_arb_link+i].play+joints[J_arb_link+i+1].play+joints[J_arb_mount+i/2].play);}
 void joint(int,const double*);bool respec(std::shared_ptr<const Build>,unsigned replaced=0,unsigned links=0);
 void tick(double h,bool plate,const Track* track=nullptr);void arch_support(int,double);void prepare_links();void springs(double);void links(int,double);
 // Body-axis aerodynamic wrench, held briefly between smooth-flow samples.
 int aero_age=0;bool tight_panels=true,panel_read=false;double sample_wake=0,sample_height=0;
 V sample_v{},sample_w{},aero_force{},aero_moment{};
 V wind{}; // velocity of the air over the ground in world axes, m/s: still on the track, blown across in the wind tunnel
 void aero_step(double);void select_drive(double);void tyres(int,double,bool,const Track* track=nullptr);void drivetrain(double);void aero(double);void shock(double);void mounts(double);
 double elastic_energy()const;void collect(ImpactGroup&);
 void state(State&,double)const;
 int measure(Measure&)const;
 Clearance rack_seat,subframe_seat[2],panel_seat[16];V subframe_force[2]{},rack_reaction{};
 double core_opening=0,water_lost=0,gasket_gap[2]{},valve_bent[8]{},valve_burnt[8]{},ring_scored[8]{},rod_failed[8]{},bearing_worn[13]{};
 // Fluids that ran out (m3), what a stroke of the pedal has pushed out on each axle, and what follows from it.
 double oil_lost=0,oil_pressure=0,oil_dry=0,gear_oil_lost=0,gears_scuffed=0,line_lost[4]{},stroke_lost[2]{},line_air[4]{},line_share[2]{1,1};bool leaking=false,thirsty=false;
 // How long and how finely this car has to be stepped because of a contact, and the cars that share its steps. See World::step.
 double impact_window=0,fine_window=0,contact_h=.000125;int party=0;bool stepping=true;
 double panel_phase[16]{};signed char rod_side[4][5]{};
 // Rare work, kept out of the code of the tick.
 [[gnu::noinline,gnu::cold]] void internals(double rpm,double load,double h);
 [[gnu::noinline,gnu::cold]] void bearings(double rpm,double load,double h);
 [[gnu::noinline,gnu::cold]] void fluids(double rpm,double load,double h);
 [[gnu::noinline,gnu::cold]] V flutter(int i,V pull,double h);
 [[gnu::noinline,gnu::cold]] void rattle(int i,const Row* row);
 bool adjust(const double* p);
 // A person at the wheel, see hands.cpp and feel.cpp.
 Hands hands;Feel feel;
 [[gnu::noinline,gnu::cold]] void steer(double h);void reach(double h);[[gnu::noinline,gnu::cold]] void sense(double h);double hung_mass(int j)const;
 double head_seal(double peak_pressure,double charge,double hz,double h);
 double caliper_capacity(int i,Body& support,V axis,double torque,double h);
 void meet_air();V air_at(V arm,V relative)const;double open_share(const Piece&,const Stance&,V& gap)const;Panel stand(const Piece&,const Stance&)const;
 void under(double*);double drag_area()const;
 AirLoad panel_load(const Piece&,const Stance&,double inner,double* open=nullptr,double beside=0)const;
 V aero_reaction(int i,V force,V pull,double h);bool panel_reaction(int i,V load);
 void joint_reactions(double h);
};
struct CollisionPatch {int a,b,fa,fb;bool live; V axis,arm_a,arm_b;double depth,pa,pb; Footprint primary[2],backing[2];double force=0;};
struct TreadContact {int car_a,car_b,wheel_a,wheel_b;ContactRegion region;bool live;double force=0;};
inline double rail_recess(double y){
 if(y>=.66-1e-10)y-=.36;
 if(y<.30-1e-10 || y>.61+1e-10)return 1e6;
 if(y<.38)return .38-y;
 if(y<.455)return .8*(y-.38);
 if(y<.53)return .8*(.53-y);
 return y-.53;
}
// Section of one W beam in race/world.js, with estimated 12 gauge steel.
inline const SheetSection& rail_section(){
 static constexpr V profile[]={{0,.30,0},{.08,.38,0},{.02,.455,0},{.08,.53,0},{0,.61,0}};
 static const SheetSection section=sheet_section(profile,.0027);return section;
}
inline constexpr double rail_post_rate=2.8e6; // lateral support stiffness, N/m
inline CrushLaw rail_law(double x,int sheets){
 const auto& section=rail_section();double EI=205e9*section.second*sheets;
 double k=1/span_compliance(0,2,x,x,EI,rail_post_rate);
 // Negative end moments in a continuous span: three hinges at collapse.
 double hinge=three_hinge_load(2,x,350e6*section.plastic*sheets);
 return {620000,.43,4e6,.70,12e6,k,std::min(105000.,hinge)};
}
// A half sine on a simply supported span has half its distributed mass
// in the first bending mode. W profile developed length, steel density.
inline double rail_modal_mass(int sheets){
 static const double section_mass=.0027*7850*(2*std::hypot(.08,.08)+2*std::hypot(.06,.075));
 return simply_supported_modal_mass(2,section_mass*sheets);
}
struct BeamLoad {int key=-1;double station=0,force=0;
 double displacement(int at,double x,int spans)const{
  if(key<0 || (at&1)!=(key&1))return 0;
  int d=at/2-key/2;if(spans && std::abs(d)>spans/2)d+=d<0?spans:-spans;
  return force*span_compliance(d,2,x,station,2*205e9*rail_section().second,rail_post_rate);
 }
};
using BeamLoads=std::array<BeamLoad,3>;
struct RailPost {
 int id;PlasticContact section;bool torn=false;
 bool broken()const{return torn;}
 void stretch(double x,double displaced,double force,const BeamLoads& other,int spans){
  // Each support moves under its share of this load and nearby loads.
  // Two chords through the loaded point bound the stretched sheet length from below.
  double left=(1-.5*x)*force/rail_post_rate,right=.5*x*force/rail_post_rate;
  for(const auto& load:other)if(load.key>=0){
   left+=load.displacement(id,0,spans);right+=load.displacement(id,2,spans);
  }
  left=displaced-left;right=displaced-right;
  // Even a load at an end cannot stretch 2 m to 2.4 m with these offsets.
  if(std::max(std::abs(left),std::abs(right))<.36)return;
  if(std::hypot(x,left)+std::hypot(2-x,right)>2.4)torn=true;
 }
};
struct Event {double data[7];};
struct World {
 Clock clock;double flow_time=0;void air_field();static constexpr double impact_step=.00003125,contact_step=.000125;std::shared_ptr<const Track> track;std::vector<Car> cars;std::vector<RailPost> posts;std::vector<CollisionPatch> patches;
 std::array<Event,512> events{};int first=0,count=0;
 void start_seats(Car&);void finish_seats(Car&,double);
 std::vector<TreadContact> tread_contacts;void release_treads(int removed=-1);
 void wheel_pairs(Car&,Car&);void wheel_beam(Car&,V,const BeamLoads&);void free_beams(Car&);
 void loose_contacts(Car&);
 void floor_hit(Car&,int,V,V,double,bool beam_edge=false);void pair_hit(Car&,Car&,V,double);
 void report(Car&,int,V,Impact);BeamLoad beam(Car&,V,V,double,int,int,const BeamLoads&);void contacts(Car&);
 void step(double);void step(double,int);static bool near(const Car&,const Car&);
};
bool barrel_touch(const RoundedDisc&,const RoundedDisc&,Touch&);
bool shoulder_touch(const RoundedDisc&,const RoundedDisc&,Touch&);
bool door_touch(const RoundedDisc&,const Car&,int& face,Touch&);
bool valid_spec(const double*);
inline bool alive(const Car& c,int j){return !c.joints[j].broken;}
V surface_normal(const Road&,V);
double patch_height(const Road&,V,V,V,int&,bool);
double terrain(const Road&,V,int&,bool flat);
double bed(const Road&,V);

