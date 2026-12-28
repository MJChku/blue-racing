#pragma once
// One reciprocating chamber through a whole four-stroke cycle: gas exchange through valves, compression, heat release,
// wall heat and leaks, from the first law and compressible orifice flow. SI units, crank angles in radians after firing dead centre.
#include "fluid.hpp"
#include "mechanism.hpp"

namespace phys {
// Effective flow area (m^2) of one mushroom valve on a 45 degree seat: the curtain round the head, at most the throat (.72 of the head's area).
double valve_area(double lift,double diameter,double discharge);
struct Chamber {
 SliderCrank crank;double bore,clearance;                      // m, m^3
 double leak=0;                                                // m^2 from the chamber past the slide to the outside
 double wall=430,leak_pressure=101325;                         // K, Pa
};
// Turning moment (N m) of the gas that is shut in while the shaft is turned from outside: from `shut` before the dead centre to `shut` after it the pressure
// follows V^-1.3 from `pressure`, against `outside` behind the slide. It gives back after the centre what it took before. angle: any, dead centre of this
// chamber at 0 of 4 pi. Friction, heat and leaks are not in it.
double gas_spring(const Chamber&,double shut,double pressure,double outside,double angle);
struct CycleInput {
 double speed;                                                 // rad/s
 double inlet_pressure,inlet_temperature,outlet_pressure,outlet_temperature;
 double heat;                                                  // J per kg of fresh charge
 double burn_start=-.38,burn_length=1.05;                      // rad, Wiebe a = 5, m = 2
 GasProperties gas{287,1.34};
 double octane=0;                                              // of the fuel; zero: the end gas is not followed
};
struct CycleResult {
 double work,fresh,peak_pressure,leaked;                       // J net on the slide, kg trapped, Pa, share of the charge lost past the slide
 double residual;                                              // share of burnt gas at the start of compression
 double heat_loss;                                             // J to the walls
 double knock=0;                                               // the end gas goes off by itself once this reaches one
};
// `inlet` and `outlet` are the effective areas (m^2) at the middle of `count` equal steps of the cycle, the first one after firing dead centre.
// Delay before gasoline and air go off by themselves, s, at p in atmospheres and T in K (Douglas and Eyzat 1978).
inline double knock_delay(double octane,double p,double T){return .01768*std::pow(octane/100,3.402)*std::pow(p,-1.7)*std::exp(3800/T);}
// Rubbing and driven auxiliaries of an engine with four valves per bore and direct tappets, as mean pressures in Pa: Patton, Nitschke and Heywood, SAE 890836.
struct RubbingInput {
 double rpm,bore,stroke;int bores;                                      // mm
 double main_diameter,main_length;int mains;double pin_diameter,pin_length;  // mm
 double lift;int valves,cam_bearings;double compression,inlet_ratio;     // mm; pressure in the inlet over that of the air
};
struct Rubbing {double shaft,film,pistons,valves,auxiliaries;double sum()const{return shaft+film+pistons+valves+auxiliaries;}};     // film: main and pin bearings
Rubbing rubbing(const RubbingInput& in);
// Volts that jump a gap in air of a density relative to that at 20 C and one atmosphere (Paschen's law in the form of Schumann, cm and kV: 24.22 d s + 6.08 sqrt(d s)).
inline double spark_voltage(double gap,double density){const double x=std::max(0.,100*gap*density);return 1000*(24.22*x+6.08*std::sqrt(x));}
// Work of a charge against that of the correct mixture with all its fuel burnt. More fuel than air can burn leaves more moles and less dissociation, until its own heat costs more:
// the best power lies near lambda .87 (Heywood, ch. 15.3). With too little fuel the work falls with it.
inline double mixture_work(double fuel){const double x=1/std::max(.3,fuel)-.87;return (1-1.6*x*x)/(1-1.6*.13*.13)*std::min(1.,fuel);}
CycleResult work_cycle(const Chamber& c,const double* inlet,const double* outlet,const CycleInput& in,int count);
}
