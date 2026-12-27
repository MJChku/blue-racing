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
double nusselt_rotating_disc(double rotational_reynolds, double prandtl); // mean, one face
double convection_coefficient(double nusselt, double conductivity, double length);
double thermal_effusivity(double conductivity, double density, double specific_heat);
double heat_share(double effusivity_a, double effusivity_b); // fraction entering a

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
