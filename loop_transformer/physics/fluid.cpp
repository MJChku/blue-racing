#include "fluid.hpp"

#include <algorithm>
#include <cmath>

namespace phys {
GasVolume gas_volume(double volume, double pressure, double temperature, GasProperties gas) {
    const double mass = pressure*volume/(gas.gas_constant*temperature);
    return {volume, mass, pressure*volume/(gas.gamma-1)};
}
GasState gas_state(GasVolume v, GasProperties gas) {
    if (v.mass <= 0 || v.volume <= 0) return {};
    const double pv = (gas.gamma-1)*v.internal_energy;
    return {pv/v.volume, pv/(v.mass*gas.gas_constant), v.mass/v.volume};
}

double gas_orifice(GasState a, GasState b, GasProperties gas, double area, double cd) {
    if (a.pressure == b.pressure || area <= 0 || cd <= 0) return 0;
    const bool forward = a.pressure > b.pressure;
    const GasState up = forward ? a : b;
    const double down = forward ? b.pressure : a.pressure;
    if (up.pressure <= 0 || up.temperature <= 0) return 0;
    const double g = gas.gamma;
    const double critical = std::pow(2/(g+1),g/(g-1));
    const double ratio = std::max(critical,down/up.pressure);
    const double log_ratio = std::log(ratio);
    const double flux = up.pressure*std::exp(log_ratio/g)
                      * std::sqrt(-2*g/((g-1)*gas.gas_constant*up.temperature)
                                  *std::expm1((g-1)/g*log_ratio));
    return (forward ? 1 : -1)*cd*area*flux;
}

GasExchange exchange_gas(GasVolume v, GasProperties gas, double mass_in, double tin, double requested) {
    const double cp = gas.gamma*gas.gas_constant/(gas.gamma-1);
    v.mass += mass_in;
    v.internal_energy += mass_in*cp*tin;
    const double removed = std::clamp(requested,0.0,v.mass);
    if (removed == 0) return {v,0,0};
    if (removed == v.mass) return {{v.volume,0,0}, removed, v.internal_energy};
    const double log_energy_fraction = gas.gamma*std::log1p(-removed/v.mass);
    const double energy_out = -v.internal_energy*std::expm1(log_energy_fraction);
    v.mass -= removed;
    v.internal_energy *= std::exp(log_energy_fraction);
    return {v,removed,energy_out};
}

double polytropic_work(double p, double v0, double v1, double n) {
    const double log_ratio = std::log(v1/v0);
    return p*v0*(n == 1 ? log_ratio : std::expm1((1-n)*log_ratio)/(1-n));
}
double bernoulli_pressure(double p, double rho, double v0, double v1, double dz, double g) {
    return p + rho*((v0-v1)*(v0+v1)/2-g*dz);
}
double reynolds_number(double rho, double speed, double length, double viscosity) {
    return rho*std::abs(speed)*length/viscosity;
}
double pipe_friction_factor(double re, double roughness) {
    if (re <= 0) return 0;
    if (re <= 2300) return 64/re;
    const double inverse_root = -1.8*std::log10(std::pow(roughness/3.7,1.11)+6.9/re);
    const double turbulent = 1/(inverse_root*inverse_root);
    const double share = std::min(1.0,(re-2300)/1700);
    return (1-share)*64/re + share*turbulent;
}
double pipe_pressure_drop(double rho, double v, double length, double diameter,
                          double viscosity, double roughness) {
    const double re = reynolds_number(rho,v,diameter,viscosity);
    return pipe_friction_factor(re,roughness/diameter)*(length/diameter)*rho*v*std::abs(v)/2;
}
double mixture_bulk_modulus(double liquid_modulus, double fraction, double p, double n) {
    return 1/((1-fraction)/liquid_modulus+fraction/(n*p));
}
double line_pressure_change(double modulus, double volume, double dv) { return modulus*dv/volume; }
double orifice_pressure_drop(double flow, double rho, double area, double cd) {
    const double v = flow/(area*cd);
    return rho*v*std::abs(v)/2;
}
double orifice_damping_force(double speed, double piston, double rho, double area, double cd) {
    return -piston*orifice_pressure_drop(speed*piston,rho,area,cd);
}
double dynamic_pressure(double rho, double speed) { return rho*speed*speed/2; }
FluidForces fluid_forces(double q, double area, double cd, double cl) {
    return {q*area*cd,q*area*cl};
}
double thin_surface_lift(double angle, double stall) {
    constexpr double pi = 3.14159265358979323846;
    const double alpha = std::abs(angle);
    if (alpha <= stall) return 2*pi*angle;
    // Viterna post-stall continuation, with an estimated maximum drag coefficient.
    const double sa = std::sin(alpha), ca = std::cos(alpha);
    const double ss = std::sin(stall), cs = std::cos(stall);
    const double b = (2*pi*stall-1.8*ss*cs)*ss/(cs*cs);
    return std::copysign(1.8*sa*ca + b*ca*ca/sa,angle);
}
double ground_effect_factor(double height, double span) {
    const double h = 16*height/span;
    return h*h/(1+h*h);
}
double wake_deficit(double speed, double ct, double diameter, double x, double expansion) {
    if (x < 0) return 0;
    const double spread = 1+2*expansion*x/diameter;
    return speed*(ct/(1+std::sqrt(1-ct)))/(spread*spread);
}
double air_density(double temperature, double altitude, double humidity) {
    const double p = 101325*std::pow(1-0.0065*altitude/288.15,5.25588);
    if (humidity == 0) return p/(287.05*temperature);
    const double celsius = temperature-273.15;
    const double vapor = humidity*610.94*std::exp(17.625*celsius/(celsius+243.04));
    return (p-vapor)/(287.05*temperature) + vapor/(461.5*temperature);
}
// Water under the pressure .644 rho v^2/2 leaves through an edge at sqrt(.644) v, contracted to .6. Each side of a rib of width b so takes from the
// film h, per metre of way, 2*.6*sqrt(.644) h/b, and less once the pressure has reached that of the pressed surface: into the grooves while they have room, and across the whole width at all times.
Wedge water_wedge(double film,const Drainage& d,double speed,double gauge){
    if(film<=d.hollow)return {0,film};
    const double floats=std::sqrt(2*std::max(1000.,gauge)/(1000*.644));const int n=24;     // speed above which the pressure can rise no more
    const double k=2*.6*std::sqrt(.644)*(speed>floats?floats/speed:1);const double step=d.length/n;
    double h=film,room=d.groove>0?1.:0.;
    for(int i=0;i<n;i++){
        const double into=room*k/std::max(1e-3,d.rib),aside=k/std::max(1e-2,d.width),left=h*std::exp(-(into+aside)*step);
        if(left<=d.hollow)return {(i+std::log(h/d.hollow)/std::log(h/left))/n,d.hollow};
        if(d.groove>0)room=std::max(0.,room-(h-left)*into/(into+aside)/d.groove);
        h=left;
    }
    return {1,h};
}
double solid_support(double speed,double gauge,double wedge){
    return 1-wedge*std::min(1.,dynamic_pressure(1000.,speed)*.644/std::max(1000.,gauge));
}
} // namespace phys
