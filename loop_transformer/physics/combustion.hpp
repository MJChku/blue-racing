#pragma once
#include "fluid.hpp"

namespace phys {

struct FuelData { double heating_value, stoich_air_fuel; }; // J/kg (lower), kg air/kg fuel
FuelData gasoline_fuel(); // nominal blend
constexpr double charge_heat = 2.53e6; // J per kg of air that a rich mixture really sets free: monoxide and hydrogen leave unburnt, and the gas dissociates
FuelData methane_fuel();
double cycle_air_mass(double displacement, double intake_density, double volumetric_efficiency);
double equivalence_ratio(double air_mass, double fuel_mass, FuelData fuel);
double indicated_efficiency(double compression_ratio, double gamma, double equivalence,
                            double cycle_factor, double mixture_penalty);
double spark_timing_factor(double spark_angle, double optimum_angle, double loss_per_rad2);
// Arrhenius ignition delay: reference at T_ref,p_ref, activation temperature E/R.
struct IgnitionDelay { double reference_delay, reference_temperature, reference_pressure,
                              activation_temperature, pressure_exponent; };
double autoignition_delay(const IgnitionDelay& model, double temperature, double pressure);
double knock_integral_step(double integral, double delay, double dt); // onset at 1
struct CycleEnergy { double work, coolant, exhaust, unburned; }; // J per cycle
CycleEnergy combustion_energy(double air_mass, double fuel_mass, FuelData fuel,
                              double indicated_efficiency, double timing_factor,
                              double coolant_share_of_rejected);
GasState exhaust_state(double exhaust_energy, double exhaust_mass, double inlet_temperature,
                       double pressure, GasProperties gas);
double turbine_power(double mass_flow, double inlet_temperature, double inlet_pressure,
                     double outlet_pressure, GasProperties gas, double isentropic_efficiency);
double compressor_power(double mass_flow, double inlet_temperature, double inlet_pressure,
                         double outlet_pressure, GasProperties gas, double isentropic_efficiency);
struct ShaftBalance { double angular_speed, energy_shortfall; }; // rad/s, J unmet extraction
ShaftBalance shaft_power_step(double angular_speed, double inertia, double turbine_power_in,
                              double compressor_power_out, double loss_power, double dt);
// Euler head with an elliptical flow characteristic and an isentropic efficiency.
// Along a line of constant speed the head of a centrifugal stage follows an ellipse from its closed value to nothing at choke
// (Leufven and Eriksson, Control Engineering Practice 21, 2013).
constexpr double tip_limit=546,head_coefficient=.64;       // m/s that a cast or milled impeller bears; closed head over tip speed squared
inline double head_left(double flow_fraction){return std::sqrt(std::max(0.,1-flow_fraction*flow_fraction));}
struct Blower {
    double radius, choke_flow, inertia, speed_limit; // m, kg/s, kg m2, rad/s
    double head_coefficient, efficiency, bearing_loss_coefficient, gate_time;
};
struct BlowerPoint { double speed, pressure, temperature, flow, extracted_power; };
// A turbocharger that fills a pipe of `volume` from which `out` kg/s are drawn. The impeller passes what its map allows at the pressure that stands in the pipe, and
// the pipe fills and empties with the difference. `drive` is the shaft power that the turbine could give; its gate lets just enough through to hold `target`, in Pa absolute.
BlowerPoint blow(const Blower& map,double speed,double pipe,double pipe_temperature,double volume,double out,double drive,
                 double target,double pressure,double temperature,GasProperties gas,double dt);
double cooled_charge(double discharge,double sink,double effectiveness);
struct FrictionMEP { double constant, pressure_factor, linear_speed, quadratic_speed; };
double friction_mean_effective_pressure(FrictionMEP coefficients, double peak_pressure,
                                        double mean_piston_speed); // Pa

} // namespace phys
