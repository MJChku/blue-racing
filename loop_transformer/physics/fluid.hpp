#pragma once
#include <cmath>

namespace phys {
// Air that holds some water vapour, kg/m^3: both are ideal gases, and vapour is the lighter one (molar masses 28.96 and 18.02). Pressure of the vapour
// over water after Magnus, Pa, for -40 to 50 C.
inline double vapour_pressure(double kelvin){const double t=kelvin-273.15;return 611.2*std::exp(17.62*t/(243.12+t));}
// Pressure h metres higher in air of one temperature (Halley).
inline double pressure_above(double pressure,double height,double kelvin){return pressure*std::exp(-9.81*height/(287.05*kelvin));}
inline double moist_density(double kelvin,double pressure,double humidity){return (pressure-.378*humidity*vapour_pressure(kelvin))/(287.05*kelvin);}

struct GasProperties { double gas_constant, gamma; }; // J/(kg K), cp/cv
struct GasVolume { double volume, mass, internal_energy; }; // m^3, kg, J
struct GasState { double pressure, temperature, density; }; // Pa absolute, K, kg/m^3
GasVolume gas_volume(double volume, double pressure, double temperature, GasProperties gas);
GasState gas_state(GasVolume volume, GasProperties gas);
// Positive from a to b. Temperatures and pressures are reservoir stagnation values.
double gas_orifice(GasState a, GasState b, GasProperties gas, double area, double discharge);
struct GasExchange { GasVolume volume; double mass_out, enthalpy_out; }; // kg, J actually removed
GasExchange exchange_gas(GasVolume initial, GasProperties gas, double mass_in,
                         double inlet_temperature, double requested_mass_out);
double polytropic_work(double initial_pressure, double initial_volume,
                       double final_volume, double exponent); // J done by gas
double bernoulli_pressure(double initial_pressure, double density, double initial_speed,
                          double final_speed, double height_gain, double gravity);
double reynolds_number(double density, double speed, double length, double dynamic_viscosity);
double pipe_friction_factor(double reynolds, double relative_roughness); // Darcy
double pipe_pressure_drop(double density, double velocity, double length, double diameter,
                          double dynamic_viscosity, double roughness); // signed Pa
double mixture_bulk_modulus(double liquid_modulus, double gas_fraction,
                            double absolute_pressure, double gas_exponent);
double line_pressure_change(double modulus, double volume, double net_volume_in);
double orifice_pressure_drop(double volume_flow, double density, double area, double discharge);
double orifice_damping_force(double piston_speed, double piston_area, double density,
                            double orifice_area, double discharge); // signed resisting force
double dynamic_pressure(double density, double speed);
struct FluidForces { double drag, lift; }; // N, drag magnitude, signed lift
FluidForces fluid_forces(double pressure_dynamic, double area, double drag_coefficient,
                         double lift_coefficient);
double thin_surface_lift(double angle, double stall_angle); // radians, symmetric section
double ground_effect_factor(double height, double span); // induced drag multiplier
double wake_deficit(double speed, double thrust_coefficient, double diameter,
                    double downstream_distance, double expansion); // m/s, inside wake
double air_density(double temperature, double altitude, double relative_humidity = 0.0);

// A pressed surface that runs onto a wet one. Its ribs must push the water aside before they touch.
struct Drainage {
 double length,width,rib;    // m: of the contact along the motion, across it, and of one rib between two grooves
 double groove;              // m^3 per m^2 that the grooves can take: their depth times their share of the area
 double hollow;              // m^3 per m^2 that stays in the hollows of the ground below the pressed surface
};
// Share of the contact length that is still afloat, and the film behind it, m.
struct Wedge {double share=0,left=0;};
Wedge water_wedge(double film,const Drainage& d,double speed,double gauge);
// Share of the load that rests on solid ground when that part floats: the water takes .644 of the ram pressure (Horne), at most the gauge pressure.
double solid_support(double speed,double gauge,double wedge);
} // namespace phys
