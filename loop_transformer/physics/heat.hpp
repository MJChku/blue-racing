#pragma once
#include <cstddef>

namespace phys {

struct HeatNode { double capacity, temperature; }; // J/K, K
HeatNode heat_added(HeatNode node, double energy);
double conduction_power(double conductivity, double area, double thickness,
                        double from_temperature, double to_temperature);
double convection_power(double coefficient, double area, double surface, double ambient);
// Equilibrium of a grey exposed surface between a warm enclosure fraction and ambient.
double enclosure_equilibrium(double warm,double ambient,double view,double emissivity,double h);
double radiation_power(double emissivity, double area, double surface, double ambient);
double nusselt_plate(double reynolds, double prandtl);    // mean, isothermal
double nusselt_cylinder(double reynolds, double prandtl); // crossflow, diameter
double nusselt_tube(double reynolds, double prandtl);     // turbulent and long, .023 Re^.8 Pr^.4 (Dittus and Boelter)
// Heat in W that hot gas gives to a short port through which it goes in pulses. `flow` is the mean in kg/s, `duty` the share of the time in which it flows.
// Nu grows with the flow while it lasts, and by 1 + (d/L)^.7 where the boundary layer is still thin.
double port_heat(double flow,double duty,double diameter,double length,double gas,double wall);
double nusselt_rotating_disc(double rotational_reynolds, double prandtl); // mean, one face
// Warm liquid that rises from a wall by itself: .54 Ra^(1/4) up to 1e7, .15 Ra^(1/3) above (hot plate facing up, McAdams).
double nusselt_natural(double rayleigh);
// A disc with vanes inside, both faces and the vanes together, per area of its two faces. Reynolds and Nusselt number with the outer radius.
double nusselt_vaned_disc(double rotational_reynolds);
double convection_coefficient(double nusselt, double conductivity, double length);
double thermal_effusivity(double conductivity, double density, double specific_heat);
double heat_share(double effusivity_a, double effusivity_b); // fraction entering a

// Share of the heat that two streams could exchange at most that they do exchange, both unmixed and across each other (Kays and London, Compact Heat Exchangers).
// `ntu`: conductance over the smaller capacity rate; `ratio`: smaller over larger rate.
double crossflow_effectiveness(double ntu,double ratio);
// A finned core. Both sides get better with their flow: louvred fins with G^.6, turbulent liquid or gas in tubes with m^.8.
struct Core {double air_side,face,inner_side;};                  // W/K at 10 kg/(m^2 s) of air; m^2; W/K at 1 kg/s inside
double air_conductance(const Core& core,double air);              // W/K at kg/s of air
double inner_conductance(const Core& core,double inner);
double core_exchange(const Core& core,double air,double inner,double inner_heat);  // W per K between the streams as they come in; `inner_heat` in J/(kg K)

struct HeatLink { std::size_t a, b; double conductance; }; // W/K
// Implicit step. Caller supplies n output nodes and n*n doubles of scratch.
// Nodes and output may alias. Optional input powers are W. Returns false for invalid data.
bool heat_network_step(const HeatNode* nodes, std::size_t n, const HeatLink* links,
                       std::size_t link_count, const double* powers, double dt,
                       HeatNode* output, double* scratch);

struct PhaseMaterial {
    double boiling_temperature, liquid_cp, vapor_cp, latent_heat; // K, J/(kg K), J/(kg K), J/kg
};
struct PhaseState { double temperature, vapor_fraction; };
PhaseState phase_heat(PhaseState initial, const PhaseMaterial& material, double mass, double energy);
double saturation_temperature(double pressure, double reference_pressure,
                              double reference_temperature, double vapor_gas_constant,
                              double latent_heat);

} // namespace phys
