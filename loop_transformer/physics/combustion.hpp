#pragma once
#include "fluid.hpp"

namespace phys {

struct FuelData { double heating_value, stoich_air_fuel; }; // J/kg (lower), kg air/kg fuel
FuelData gasoline_fuel(); // nominal blend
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
struct CompressorState { double pressure, temperature, work_per_mass; };
// Euler head with an elliptical flow characteristic and an isentropic efficiency.
CompressorState centrifugal_stage(double tip_speed,double flow_fraction,double head_coefficient,
                                  double pressure,double temperature,double efficiency,GasProperties gas);
struct TurboMap {
    double radius, inertia, speed_limit, head_coefficient, compressor_efficiency;
    double choke_flow, surge_flow_at_limit, bearing_loss_coefficient, gate_time;
};
struct TurboPoint { double speed; CompressorState discharge; double extracted_power; };
// Pressure target and inlet are absolute Pa. Drive is available shaft power W.
TurboPoint regulated_stage(const TurboMap& map,double speed,double mass_flow,double drive,
                           double target,double pressure,double temperature,GasProperties gas,double dt);
double cooled_charge(double discharge,double sink,double effectiveness);
struct FrictionMEP { double constant, pressure_factor, linear_speed, quadratic_speed; };
double friction_mean_effective_pressure(FrictionMEP coefficients, double peak_pressure,
                                        double mean_piston_speed); // Pa

} // namespace phys
