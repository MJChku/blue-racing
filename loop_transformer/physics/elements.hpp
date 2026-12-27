#pragma once
#include "contact.hpp"
#include "heat.hpp"
#include "fluid.hpp"
#include "combustion.hpp"
#include "rubber.hpp"

namespace phys {
struct Reservoir {GasVolume state;GasProperties properties;};
struct Port {int a,b;double area,cd;};
inline void transfer(Reservoir& a,Reservoir& b,double area,double cd,double h){
 GasState left=gas_state(a.state,a.properties),right=gas_state(b.state,b.properties);
 double flow=gas_orifice(left,right,left.pressure>=right.pressure?a.properties:b.properties,area,cd);
 Reservoir& src=flow>=0?a:b;Reservoir& dst=flow>=0?b:a;
 auto ex=exchange_gas(src.state,src.properties,0,0,std::abs(flow)*h);
 src.state=ex.volume;
 double old=dst.state.mass,received=ex.mass_out,total=old+received;
 if(received>0 && total>0){
  double R=(old*dst.properties.gas_constant+received*src.properties.gas_constant)/total;
  double cv=(old*dst.properties.gas_constant/(dst.properties.gamma-1)+received*src.properties.gas_constant/(src.properties.gamma-1))/total;
  dst.properties={R,1+R/cv};}
 dst.state.mass=total;dst.state.internal_energy+=ex.enthalpy_out;
}
struct LiquidLine {
 double volume,bulk,air,pressure=0,energy=0;
 double inject(double amount){double k=mixture_bulk_modulus(bulk,air,101325+pressure,1.4);
  double before=pressure;pressure=std::max(0.,before+line_pressure_change(k,volume,amount));
  double supplied=(pressure+before)*.5*(pressure-before)*volume/k;energy+=supplied;return supplied;}
};
struct Threaded {int a,b;V normal;Thread thread;double clamp;};
inline double piston_force(double pressure,double area){return pressure*area;}
inline double mechanical_advantage(double force,double ratio){return force*ratio;}
// Quasi-steady pressure-volume loop over one swept volume (J per cycle).
inline double pumping_work(double inlet,double outlet,double swept){return (inlet-outlet)*swept;}
inline double cycle_torque(double work,double revolutions){return work/(2*pi*revolutions);}
inline double cycle_rate(double omega,double revolutions){return omega/(2*pi*revolutions);}
inline double steady_ve(double indicated_torque,double displacement,double rho,FuelData fuel,double eta){
 return indicated_torque*4*pi*fuel.stoich_air_fuel/(displacement*rho*fuel.heating_value*eta);}
inline double gas_pressure_at(double p,double initial_T,double T,double Vratio=1){return p*(T/initial_T)/Vratio;}
inline double sealed_gauge_pressure(double cold_gauge,double temperature){
 return gas_pressure_at(cold_gauge+101325.,293.15,temperature)-101325.;
}
// Archard volume loss divided by loaded area. W = mu times normal load times sliding distance.
inline double wear_depth(double energy,double mu,double hardness,double area,double coefficient){
 return energy>0 && mu>0 && area>0?coefficient*energy/(mu*hardness*area):0;
}
inline double hot_wear(double coefficient,double temperature,double onset,double interval){
 double excess=std::max(0.,(temperature-onset)/interval);return coefficient*(1+excess*excess);
}
inline double friction_torque(double clamp,double mu,double radius){return clamp*mu*radius;}
inline double rolling_radius(V n,V axis,double radius){return radius*norm(cross(n,axis));}
inline double pendular_rate(double k,double lever){return k*lever*lever;}
inline double equilibrium_extension(double force,double k){return force/k;}
inline double critical_damping(double k,double mass){return 2*std::sqrt(k*mass);}
inline double work(double f,double distance){return f*distance;}
inline double dissipated_power(double effort,double rate){return std::abs(effort*rate);}
inline double equilibrium_speed(double v,double dt,double inertia,double torque){return v+dt*torque/inertia;}
inline double temperature_change(double energy,double capacity){return energy/capacity;}
inline double friction_work(double impulse,double relative_before,double relative_after){
 return std::abs(impulse*(relative_before+relative_after)*.5);}
// Kelvin-Voigt traction in a convected elastic foundation. tau is c/k in seconds.
inline double viscoelastic_slip(double state,double target,double transport,double length,double tau){
 return state+(target-state)*std::min(1.,tau*2*transport/length);}
inline V circular_contact(V n,V axis,double radius){return unit(axis*dot(n,axis)-n)*radius;}
inline double braking_slip(double forward,double peripheral){return (peripheral-forward)*std::copysign(1.,forward)/std::max(1.,std::abs(forward));}
inline double sliding_power(V force,V slip){return std::max(0.,-dot(force,slip));}
inline double charge_limit(double requested,double inventory,double cycles){
 return cycles>0?std::min(requested,inventory/cycles):0;}
inline double differential_bias(bool connected,double relative,double viscous,double limit){
 return connected?std::clamp(relative*viscous,-limit,limit):0;}
inline double force_pressure(double force,double area){return force/area;}
inline double effective_rate(double k,double motion_ratio,double attachment){return k*motion_ratio*motion_ratio*attachment;}
// Absolute axial rotor speed; the body's central inertia excludes this freely moving axial inertia.
inline void internal_drive(Body& support,Rotor& rotor,V axis,double impulse){
 rotor.kick(impulse);support.impulse({},axis*(-impulse));}
inline double axial_friction_impulse(const Body& support,const Rotor& rotor,V axis,double capacity){
 double relative=rotor.speed-dot(support.w,axis),inv=1/rotor.inertia+dot(axis,support.inv_world*axis);
 return std::clamp(relative/inv,-capacity,capacity);}
inline double axial_friction(Body& support,Rotor& rotor,V axis,double capacity){
 double relative=rotor.speed-dot(support.w,axis);
 double j=axial_friction_impulse(support,rotor,axis,capacity);
 double inv=1/rotor.inertia+dot(axis,support.inv_world*axis);
 internal_drive(support,rotor,axis,-j);return j*(relative-.5*j*inv);}
inline double transmission_loss(Rotor& output,double impulse,double efficiency){
 double loss=friction_stop(output.speed*output.inertia,std::abs(impulse)*(1-efficiency));
 double before=output.speed;output.kick(-loss);return friction_work(loss,before,output.speed);}
inline double patch_strain(double old,double slip,double transport,double length,double h,double tau,double& next){
 double derivative=2*(slip-transport*old)/(length+2*h*transport);
 next=std::clamp(old+h*derivative,-1.,1.);
 return next+std::min(tau,length/(2*std::max(.01,transport)))*derivative;
}
inline M axial_inertia(V axis,double inertia){return {axis*(axis.x*inertia),axis*(axis.y*inertia),axis*(axis.z*inertia)};}
inline void lock_axis(Body& b,const Rotor& spin,V local_axis){
 b.L+=b.R*local_axis*(spin.inertia*spin.speed);
 b.set_mass(b.mass,inverse(b.inv_local)+axial_inertia(local_axis,spin.inertia));
}
inline void unlock_axis(Body& b,Rotor& spin,V local_axis,M free_inverse){
 V axis=b.R*local_axis;spin.speed=dot(b.w,axis);b.L+=axis*(-spin.inertia*spin.speed);
 b.inv_local=free_inverse;b.mark_inertia();b.sync();
}
struct MassProperties {
 double mass=0;V first{};M about_origin=diag({});
 void add(double m,V p,M central){mass+=m;first+=p*m;about_origin=about_origin+central+offset_inertia(m,p);}
 V centre()const{return first/mass;}
 M central()const{return about_origin+offset_inertia(-mass,centre());}
};
}
