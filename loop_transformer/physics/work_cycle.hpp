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
struct CycleInput {
 double speed;                                                 // rad/s
 double inlet_pressure,inlet_temperature,outlet_pressure,outlet_temperature;
 double heat;                                                  // J per kg of fresh charge
 double burn_start=-.38,burn_length=1.05;                      // rad, Wiebe a = 5, m = 2
 GasProperties gas{287,1.34};
};
struct CycleResult {
 double work,fresh,peak_pressure,leaked;                       // J net on the slide, kg trapped, Pa, share of the charge lost past the slide
 double residual;                                              // share of burnt gas at the start of compression
 double heat_loss;                                             // J to the walls
};
// `inlet` and `outlet` are the effective areas (m^2) at the middle of `count` equal steps of the cycle, the first one after firing dead centre.
CycleResult work_cycle(const Chamber& c,const double* inlet,const double* outlet,const CycleInput& in,int count);
}
