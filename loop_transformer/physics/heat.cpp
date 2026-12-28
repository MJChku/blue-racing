#include "heat.hpp"

#include <algorithm>
#include <cmath>
#include <limits>

namespace phys {
HeatNode heat_added(HeatNode n, double energy) {
    if (n.capacity > 0) n.temperature += energy/n.capacity;
    return n;
}
double conduction_power(double k, double area, double length, double from, double to) {
    return length > 0 ? k*area*(from-to)/length : 0;
}
double convection_power(double h, double area, double surface, double ambient) {
    return h*area*(surface-ambient);
}
double radiation_power(double emissivity, double area, double surface, double ambient) {
    return 5.670374419e-8*emissivity*area*(surface-ambient)*(surface+ambient)
           *(surface*surface+ambient*ambient);
}
double enclosure_equilibrium(double warm,double ambient,double view,double emissivity,double h){
    double lo=std::min(warm,ambient),hi=std::max(warm,ambient);
    double input=view*radiation_power(emissivity,1,warm,ambient);
    for(int i=0;i<48;i++){
        double mid=.5*(lo+hi);
        if(convection_power(h,1,mid,ambient)+radiation_power(emissivity,1,mid,ambient)<input)lo=mid;
        else hi=mid;
    }
    return .5*(lo+hi);
}
double nusselt_plate(double re, double pr) {
    if (re <= 0 || pr <= 0) return 0;
    const double flow = re <= 5e5 ? 0.664*std::sqrt(re) : 0.037*std::pow(re,0.8)-871;
    return flow*std::cbrt(pr);
}
double nusselt_cylinder(double re, double pr) {
    if (re < 0 || pr <= 0) return 0;
    const double base = 0.62*std::sqrt(re)*std::cbrt(pr)/std::pow(1+std::pow(0.4/pr,2.0/3),0.25);
    return 0.3 + base*std::pow(1+std::pow(re/282000,0.625),0.8);
}
double nusselt_rotating_disc(double re, double pr) {
    if (re <= 0 || pr <= 0) return 0;
    constexpr double critical = 3e5;
    const double nu = re <= critical ? 0.36*std::sqrt(re)
                      : 0.0151*std::pow(re,0.8) + std::sqrt(critical/re)
                        *(0.36*std::sqrt(critical)-0.0151*std::pow(critical,0.8));
    return nu*std::cbrt(pr/0.71);
}
double nusselt_natural(double ra) { return ra <= 0 ? 0 : ra < 1e7 ? 0.54*std::sqrt(std::sqrt(ra)) : 0.15*std::cbrt(ra); }
double nusselt_vaned_disc(double re) { return re > 0 ? 0.8609*std::pow(re,0.5836) : 0; }
double nusselt_tube(double re,double pr){return re>0?.023*std::pow(re,.8)*std::pow(pr,.4):0;}
double port_heat(double flow,double duty,double d,double length,double gas,double wall){
 if(flow<=0 || duty<=0)return 0;
 const double mu=4.5e-5,k=.075,re=4*flow/duty/(3.14159265358979*d*mu);         // of burnt gas at 1100 K
 return duty*nusselt_tube(re,.7)*(1+std::pow(d/length,.7))*k/d*3.14159265358979*d*length*(gas-wall);
}
double crossflow_effectiveness(double ntu,double ratio){
 if(ntu<=0)return 0;
 if(ratio<1e-6)return -std::expm1(-ntu);
 return -std::expm1((std::exp(-ratio*std::pow(ntu,.78))-1)*std::pow(ntu,.22)/ratio);
}
double air_conductance(const Core& c,double air){return c.face>0 && air>0?c.air_side*std::pow(air/(10*c.face),.6):0;}
double inner_conductance(const Core& c,double inner){return inner>0?c.inner_side*std::pow(inner,.8):0;}
double core_exchange(const Core& c,double air,double inner,double heat){
 const double a=air_conductance(c,air),b=inner_conductance(c,inner);if(a<=0 || b<=0)return 0;
 const double x=air*1006,y=inner*heat,least=std::min(x,y);
 return least*crossflow_effectiveness(a*b/(a+b)/least,least/std::max(x,y));
}
double convection_coefficient(double nu, double k, double length) {
    return length > 0 ? nu*k/length : 0;
}
double thermal_effusivity(double k, double rho, double cp) { return std::sqrt(k*rho*cp); }
double heat_share(double a, double b) { return a+b > 0 ? a/(a+b) : 0.5; }

bool heat_network_step(const HeatNode* nodes, std::size_t n, const HeatLink* links,
                       std::size_t count, const double* powers, double dt,
                       HeatNode* output, double* matrix) {
    if (!std::isfinite(dt) || dt < 0 || (count && !links)) return false;
    if (!n) return count == 0;
    if (!nodes || !output || !matrix || n > std::numeric_limits<std::size_t>::max()/sizeof(double)/n)
        return false;
    for (std::size_t i = 0; i < n; ++i) {
        if (!std::isfinite(nodes[i].capacity) || nodes[i].capacity <= 0
            || !std::isfinite(nodes[i].temperature) || (powers && !std::isfinite(powers[i]))) return false;
    }
    for (std::size_t l = 0; l < count; ++l) {
        if (links[l].a >= n || links[l].b >= n || !std::isfinite(links[l].conductance)
            || links[l].conductance < 0) return false;
    }
    // Store positive link weights off diagonal and the remaining capacity on diagonal.
    // Eliminating nodes in this form avoids subtracting nearly equal large conductances.
    std::fill_n(matrix, n*n, 0.0);
    for (std::size_t i = 0; i < n; ++i) {
        output[i] = nodes[i];
        matrix[i*n+i] = nodes[i].capacity;
        output[i].temperature = nodes[i].capacity*nodes[i].temperature + (powers ? dt*powers[i] : 0);
    }
    for (std::size_t l = 0; l < count; ++l) {
        const auto link = links[l];
        if (link.a == link.b) continue;
        matrix[std::min(link.a,link.b)*n+std::max(link.a,link.b)] += dt*link.conductance;
    }
    for (std::size_t i = 0; i < n; ++i) {
        const double capacity = matrix[i*n+i];
        double pivot = capacity;
        for (std::size_t j = i+1; j < n; ++j) pivot += matrix[i*n+j];
        matrix[i*n+i] = pivot;
        for (std::size_t j = i+1; j < n; ++j) {
            const double weight = matrix[i*n+j]/pivot;
            matrix[j*n+j] += weight*capacity;
            output[j].temperature += weight*output[i].temperature;
            for (std::size_t k = j+1; k < n; ++k)
                matrix[j*n+k] += weight*matrix[i*n+k];
        }
    }
    for (std::size_t i = n; i-- > 0;) {
        double rhs = output[i].temperature;
        for (std::size_t j = i+1; j < n; ++j) rhs += matrix[i*n+j]*output[j].temperature;
        output[i].temperature = rhs/matrix[i*n+i];
    }
    return true;
}

PhaseState phase_heat(PhaseState s, const PhaseMaterial& m, double mass, double energy) {
    if (mass <= 0 || m.latent_heat <= 0 || m.liquid_cp <= 0 || m.vapor_cp <= 0) return s;
    const double cp = s.temperature <= m.boiling_temperature ? m.liquid_cp : m.vapor_cp;
    const double h = cp*(s.temperature-m.boiling_temperature) + s.vapor_fraction*m.latent_heat + energy/mass;
    if (h < 0) return {m.boiling_temperature+h/m.liquid_cp, 0};
    if (h > m.latent_heat) return {m.boiling_temperature+(h-m.latent_heat)/m.vapor_cp, 1};
    return {m.boiling_temperature, h/m.latent_heat};
}
double saturation_temperature(double p, double pref, double tref, double r, double latent) {
    return 1/(1/tref - r/latent*std::log(p/pref));
}
} // namespace phys
