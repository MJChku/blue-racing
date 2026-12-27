#include "combustion.hpp"

#include <algorithm>
#include <cmath>
#include <limits>

namespace phys {
FuelData gasoline_fuel() { return {44e6,14.7}; }
FuelData methane_fuel() { return {50e6,17.2}; }
double cycle_air_mass(double displacement, double density, double efficiency) {
    return displacement*density*efficiency;
}
double equivalence_ratio(double air, double fuel_mass, FuelData fuel) {
    if (air <= 0) return fuel_mass > 0 ? std::numeric_limits<double>::infinity() : 0;
    return fuel_mass/air*fuel.stoich_air_fuel;
}
double indicated_efficiency(double ratio, double gamma, double phi, double factor, double penalty) {
    if (phi <= 0 || !std::isfinite(phi)) return 0;
    const double otto = 1-std::pow(ratio,1-gamma);
    return otto*factor*std::max(0.0,1-penalty*(phi-1)*(phi-1));
}
double spark_timing_factor(double angle, double optimum, double loss) {
    const double delta = angle-optimum;
    return std::max(0.0,1-loss*delta*delta);
}
double autoignition_delay(const IgnitionDelay& m, double t, double p) {
    if (p <= 0 || t <= 0) return std::numeric_limits<double>::infinity();
    return m.reference_delay*std::pow(p/m.reference_pressure,-m.pressure_exponent)
           *std::exp(m.activation_temperature*(m.reference_temperature-t)/(t*m.reference_temperature));
}
double knock_integral_step(double integral, double delay, double dt) {
    if (dt <= 0) return integral;
    return delay > 0 ? integral+dt/delay : std::numeric_limits<double>::infinity();
}
CycleEnergy combustion_energy(double air, double mass, FuelData fuel, double efficiency,
                              double timing, double coolant_share) {
    const double burned = std::min(mass,air/fuel.stoich_air_fuel);
    const double released = burned*fuel.heating_value;
    const double work = released*efficiency*timing;
    const double coolant = (released-work)*coolant_share;
    return {work,coolant,released-work-coolant,(mass-burned)*fuel.heating_value};
}
GasState exhaust_state(double energy, double mass, double tin, double p, GasProperties gas) {
    if (mass <= 0) return {};
    const double cp = gas.gamma*gas.gas_constant/(gas.gamma-1);
    const double t = tin+energy/(mass*cp);
    return {p,t,p/(gas.gas_constant*t)};
}
double turbine_power(double flow, double tin, double pin, double pout, GasProperties gas, double eta) {
    if (pin <= pout || flow <= 0) return 0;
    const double exponent = (gas.gamma-1)/gas.gamma;
    return flow*gas.gas_constant/exponent*tin*eta*(-std::expm1(exponent*std::log(pout/pin)));
}
double compressor_power(double flow, double tin, double pin, double pout, GasProperties gas, double eta) {
    if (pout <= pin || flow <= 0) return 0;
    const double exponent = (gas.gamma-1)/gas.gamma;
    return flow*gas.gas_constant/exponent*tin/eta*std::expm1(exponent*std::log(pout/pin));
}
ShaftBalance shaft_power_step(double speed, double inertia, double drive, double load,
                             double losses, double dt) {
    if (inertia <= 0) return {speed,0};
    const double energy = inertia*speed*speed/2 + (drive-load-losses)*dt;
    return {std::sqrt(2*std::max(0.0,energy)/inertia),std::max(0.0,-energy)};
}
CompressorState centrifugal_stage(double speed,double flow,double coefficient,double p,
                                  double t,double eta,GasProperties gas){
    const double exponent=(gas.gamma-1)/gas.gamma, cp=gas.gas_constant/exponent;
    const double head=coefficient*speed*speed*std::max(0.,1-flow*flow);
    return {p*std::pow(1+eta*head/(cp*t),1/exponent),t+head/cp,head};
}
TurboPoint regulated_stage(const TurboMap& map,double speed,double flow,double drive,
                           double target,double p,double t,GasProperties gas,double dt){
    // Recirculate enough flow to stay on the stable side of the low-flow line.
    const double through=std::max(flow,map.surge_flow_at_limit*speed/map.speed_limit);
    const double fraction=through/map.choke_flow;
    const auto before=centrifugal_stage(speed*map.radius,fraction,map.head_coefficient,
                                        p,t,map.compressor_efficiency,gas);
    const double demand=through*before.work_per_mass;
    const double loss=map.bearing_loss_coefficient*speed*speed;
    const double head=compressor_power(1,t,p,target,gas,map.compressor_efficiency);
    const double coefficient=map.head_coefficient*map.radius*map.radius*std::max(0.,1-fraction*fraction);
    const double limit2=map.speed_limit*map.speed_limit;
    const double target2=coefficient>0?std::min(limit2,head/coefficient):(head>0?limit2:0);
    const double correction=.5*map.inertia*(target2-speed*speed)/std::max(dt,map.gate_time);
    const double extracted=std::clamp(demand+loss+correction,0.,std::max(0.,drive));
    const double next=shaft_power_step(speed,map.inertia,extracted,demand,loss,dt).angular_speed;
    return {next,centrifugal_stage(next*map.radius,fraction,map.head_coefficient,p,t,
                                   map.compressor_efficiency,gas),extracted};
}
double cooled_charge(double discharge,double sink,double effectiveness){
    return discharge-std::clamp(effectiveness,0.,1.)*(discharge-sink);
}
double friction_mean_effective_pressure(FrictionMEP c, double peak, double speed) {
    return c.constant+c.pressure_factor*peak+speed*(c.linear_speed+c.quadratic_speed*speed);
}
} // namespace phys
