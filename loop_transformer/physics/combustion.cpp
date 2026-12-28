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
BlowerPoint blow(const Blower& map,double speed,double pipe,double warm,double volume,double out,double drive,
                 double target,double p,double t,GasProperties gas,double dt){
    const double exponent=(gas.gamma-1)/gas.gamma,cp=gas.gas_constant/exponent;
    const double closed=map.head_coefficient*speed*speed*map.radius*map.radius;
    auto head=[&](double q){return q>p?cp*t*(std::exp(exponent*std::log(q/p))-1)/map.efficiency:0;};
    auto flow=[&](double q){const double h=head(q);return h>=closed?(h>0?0.:map.choke_flow):map.choke_flow*std::sqrt(1-(h/closed)*(h/closed));};
    // Implicit: the pressure at the end of the step decides what has come in.
    const double gain=dt*gas.gas_constant*warm/volume;double low=std::max(.05*p,pipe-gain*out),high=std::min(pipe+gain*map.choke_flow,std::max(pipe,p*std::pow(1+map.efficiency*closed/(cp*t),1/exponent)));
    // Newton from the last pressure, kept between the two bounds: the flow falls ever more steeply towards the closed head.
    double q=std::clamp(pipe,low,high);
    for(int k=0;k<30;k++){
        const double h=head(q),left=closed>0?1-(h/closed)*(h/closed):0,f=flow(q),miss=q-pipe-gain*(f-out);(miss>0?high:low)=q;
        const double steep=f>0 && h>0 && left>1e-12?f*h/(closed*closed*left)*(cp*t+map.efficiency*h)*exponent/(map.efficiency*q):0;
        const double next=q-miss/(1+gain*steep);const double before=q;q=next>low && next<high?next:.5*(low+high);
        if(std::abs(q-before)<.01)break;}
    const double in=std::clamp(out+(q-pipe)/gain,0.,map.choke_flow),work=head(q);
    const double loss=map.bearing_loss_coefficient*speed*speed,demand=in*work;
    const double coefficient=map.head_coefficient*map.radius*map.radius*head_left(out/map.choke_flow),limit2=map.speed_limit*map.speed_limit;
    const double wanted=head(target),target2=coefficient>0?std::min(limit2,wanted/coefficient):(wanted>0?limit2:0);
    const double correction=.5*map.inertia*(target2-speed*speed)/std::max(dt,map.gate_time);
    const double extracted=std::clamp(demand+loss+correction,0.,std::max(0.,drive));
    return {shaft_power_step(speed,map.inertia,extracted,demand,loss,dt).angular_speed,q,t+work/cp,in,extracted};
}
double cooled_charge(double discharge,double sink,double effectiveness){
    return discharge-std::clamp(effectiveness,0.,1.)*(discharge-sink);
}
double friction_mean_effective_pressure(FrictionMEP c, double peak, double speed) {
    return c.constant+c.pressure_factor*peak+speed*(c.linear_speed+c.quadratic_speed*speed);
}
} // namespace phys
