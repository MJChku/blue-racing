// The brakes: a foot pushes two master cylinders, their liquid pushes pads on discs, and the heat goes into the disc and the air, through the pads
// into the calipers and in the end into the liquid itself, which must not boil. The laws are in physics/hydraulic.hpp and physics/heat.hpp.
#include "internal.hpp"
namespace {
// Glycol ether of a brake fluid: 1050 kg/m3, 8 mm2/s warm; heat of evaporation 350 kJ/kg, 178 g/mol, 2.3 kJ/(kg K) (triethylene glycol monomethyl
// ether; the first is an estimate). 25 g of it stand behind the pistons of a caliper.
constexpr double fluid_mass=.025,fluid_density=1050,fluid_viscosity=.0084,fluid_bulk=1.5e9,pipe_bore=.0016;
constexpr double fluid_latent=3.5e5,fluid_molar=.178;
constexpr double pad_conductivity=2,pad_density=2600,pad_heat=900;       // a metallic lining on its steel plate (estimates)
constexpr double air_viscosity=2.6e-5,air_conductivity=.0334;            // of the film at 400 K
}
// Boiling point of the liquid in K at one atmosphere, from those of the fresh one and of one with 3 % of water in it.
extern "C" double age_boil(double dry,double wet,double water){
 return wet_boiling(dry,fluid_latent,fluid_molar,water,wet>0?water_activity(dry,fluid_latent,fluid_molar,.03,wet):1);}
void Build::brake_laws(){
 for(int a=0;a<2;a++)line_resistance[a]=pipe_resistance(fluid_viscosity,s.line_length[a],pipe_bore);
 for(int a=0;a<2;a++)fluid_boils[a]=s.fluid_boil[0]>0?age_boil(s.fluid_boil[0],s.fluid_wet[0],s.fluid_water[a]):1e4;
 // Rubbed together, two bodies take heat as their effusivities, each over the face it can use: the disc brings its whole swept ring past the pad.
 for(int i=0;i<4;i++){const double swept=2*pi*s.pad_radius[i]*.052;
  disc_share[i]=s.pad_face[i]>0 && s.disc_conductivity[i]>0?heat_share(thermal_effusivity(s.disc_conductivity[i],s.disc_density[i]>0?s.disc_density[i]:7200,s.disc_specific_heat[i]>0?s.disc_specific_heat[i]:470)*swept,
   thermal_effusivity(pad_conductivity,pad_density,pad_heat)*s.pad_face[i]):1;}
}
// The seals pull the pistons back by .15 mm, a wheel that tilts on worn bearings further; pads and caliper give .3 mm at 10 MPa (estimates).
LineDemand Car::line_demand(int i)const{
 const auto& s=setup->s;const double pistons=2*s.piston_area[i];
 return {pistons*(.00015+s.pad_back[i]),1e5,s.hose_give[i/2]+s.line_volume[i/2]/fluid_bulk+pistons*3e-11,line_air[i]*s.line_volume[i/2],c[i].vapour,c[i].boil_gauge};
}
// The foot gives a force; the balance bar shares it, and each piston stops when it has found its liquid or the end of its way.
// The pedal gives way as the pistons do, so a leg needs time to fill the lines, and more of it when there is gas in them.
void Car::pedal_box(double h){
 const auto& s=setup->s;const double ask=clip(input[2],0,1);
 if(s.leg_force[0]>0 && s.pedal_force[0]>0){
  const Limb leg{s.leg_force[0],s.leg_speed[0],s.brake_time[0]};
  brake=leg.press(brake*s.pedal_force[0],ask*s.pedal_force[0],pedal_soft,h)/s.pedal_force[0];
 }else brake=relax(brake,ask,h,std::max(.001,s.brake_time[0]));
 if(ask==0 && brake<1e-3)brake=0;
 pedal_way=pedal_soft=0;
 if(brake<1e-10){master[0]=master[1]=0;const double k=s.pedal_ratio[0];
  for(int a=0;a<2;a++)if(s.master_stroke[0]>0){const double part=(a?1-s.balance_bar[0]:s.balance_bar[0])*k/std::max(1e-6,s.master_area[a]);pedal_soft+=part*part*(line_demand(2*a).rate(0)+line_demand(2*a+1).rate(0));}
  return;}
 for(int a=0;a<2;a++){
  const double area=std::max(1e-6,s.master_area[a]),wanted=brake*s.pedal_force[0]*s.pedal_ratio[0]*(a?1-s.balance_bar[0]:s.balance_bar[0])/area;
  if(s.master_stroke[0]<=0){master[a]=wanted;continue;}
  const auto left=line_demand(2*a),right=line_demand(2*a+1);const double supply=std::max(0.,area*s.master_stroke[0]-stroke_lost[a]);
  master[a]=master_pressure(wanted,supply,left,right);
  const double part=(a?1-s.balance_bar[0]:s.balance_bar[0])*s.pedal_ratio[0]/area;       // Pa of this circuit for a newton of the foot, and m of the foot for its m^3
  if(master[a]==wanted)pedal_soft+=part*part*(left.rate(wanted)+right.rate(wanted));
  pedal_way=std::max(pedal_way,(left.volume(master[a])+right.volume(master[a])+stroke_lost[a])/(area*s.master_stroke[0]));}
}
// Worn pads and leaks draw liquid from the reservoir. When it is empty, air follows.
void Car::reservoir(){
 const auto& s=setup->s;
 for(int a=0;a<2;a++){double used[2];
  for(int k=0;k<2;k++)used[k]=line_lost[2*a+k]+2*s.piston_area[2*a+k]*c[2*a+k].pad_wear;
  const double all=used[0]+used[1],air=s.master_stroke[0]>0?std::max(0.,all-s.brake_reserve[a]):0;
  for(int k=0;k<2;k++)line_air[2*a+k]=std::max(s.brake_air[2*a+k],all>0?clip(air*used[k]/all/std::max(1e-6,s.line_volume[a]),0.,1.):0.);}
}
void Car::brake_heat(int i,double dt,double wind){
 if(i==0)reservoir();
 const auto& s=setup->s;auto& t=c[i];const double r=s.disc_radius[i]>0?s.disc_radius[i]:s.pad_radius[i]+.028,faces=s.disc_area[i],T=t.disc.temperature;
 // The duct brings air at .7 of the speed through a throat of 72 mm. It leaves through the vanes, whose inlet is 2.4 times as wide.
 const double duct=.29*wind*s.duct_flow[i],h=nusselt_vaned_disc((std::abs(t.spin.speed)*r+duct)*r/air_viscosity)*air_conductivity/r;
 const double vent=s.disc_vent[i]>0?s.disc_vent[i]:1;
 double lost=convection_power(std::max(10.,h)*vent,faces,T,sky.temperature)+.80*radiation_power(.78,faces,T,sky.temperature);
 const double face=2*s.pad_face[i];
 if(face>0 && s.caliper_mass[i]>0){
  // Lifted off, a pad still faces the disc over .3 mm of air. Behind it the heat passes half of the lining, then the steel walls of the pistons, 3 mm thick and 30 mm long.
  const double near_disc=convection_power(air_conductivity/3e-4,face,T,t.pads.temperature)+radiation_power(.8,face,T,t.pads.temperature);
  const double lining=face*pad_conductivity/.0055,pistons=16*s.piston_rim[i]*.003/.030,to_fluid=pistons>0?(t.pads.temperature-t.fluid.temperature)/(1/lining+1/pistons):0;
  // The warm liquid turns over by itself in chambers 10 mm deep: expansion 7e-4 1/K, 1.5 mm2/s, 8e-8 m2/s, .15 W/(m K) at 150 C (estimates). Its wall is about .026 m2 per metre of piston edge.
  const double step=t.fluid.temperature-t.caliper.temperature,stir=std::max(1.,nusselt_natural(9.81*7e-4*std::abs(step)*1e-6/(1.5e-6*8e-8))),to_body=stir*.15/.010*.026*s.piston_rim[i]*step;
  // Caliper and upright are blunt bodies some 10 cm thick in a cross wind, of which 3.4 kg show .07 m2. The wheel shields them (estimates).
  const double bulk=t.carrier.capacity/carrier_heat,skin=.07*std::cbrt(s.caliper_mass[i]*s.caliper_mass[i]/11.6),shell=.07*std::cbrt(bulk*bulk/11.6),speed=.3*wind;
  const double film=std::max(8.,convection_coefficient(nusselt_cylinder(reynolds_number(1.1,speed,.10,1.9e-5),.71),.028,.10));
  // Two feet of 3 x 3 cm, 4 cm long, carry the caliper on the upright: aluminium, 150 W/(m K), pressed together by its bolts.
  const double across=2*150*.0009/.04*(t.caliper.temperature-t.carrier.temperature);
  const BoilingLiquid liquid{setup->fluid_boils[i/2],2300,fluid_latent,8.314/fluid_molar,fluid_density};
  // The wind of the disc blows over the edges and the open back of the pads, which are a quarter more than their faces. The backs also shine on the caliper.
  const double edges=1.25*face,gust=.5*std::abs(t.spin.speed)*r+duct,to_air=convection_power(std::max(10.,convection_coefficient(nusselt_plate(reynolds_number(.9,gust,.06,2.6e-5),.7),air_conductivity,.06)),edges,t.pads.temperature,sky.temperature);
  const double shine=radiation_power(.8,edges,t.pads.temperature,sky.temperature),to_caliper=radiation_power(.5,.6*face,t.pads.temperature,t.caliper.temperature);
  lost+=near_disc;t.pads=heat_added(t.pads,dt*(near_disc-to_fluid-to_air-shine));
  t.carrier=heat_added(t.carrier,dt*(across-convection_power(film,shell,t.carrier.temperature,sky.temperature)));
  t.caliper=heat_added(t.caliper,dt*(to_body-across+to_caliper+radiation_power(.5,.012,T,t.caliper.temperature)-convection_power(film,skin,t.caliper.temperature,sky.temperature)));
  t.fluid=liquid.step(t.fluid,fluid_mass,dt*(to_fluid-to_body),sky.pressure+t.line);
  t.vapour=std::min(3e-5,liquid.vapour(t.fluid,fluid_mass));t.boil_gauge=std::max(1e4,liquid.pressure_at(t.fluid.temperature)-sky.pressure);
 }
 t.disc=heat_added(t.disc,-dt*lost);
}
