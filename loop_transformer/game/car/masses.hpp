// Which parts belong to which body of the car, and the shapes that say where their mass is. The engine weighs them (engine/weigh.cpp).
#pragma once
#include "tables.hpp"

namespace game::car {
enum Body { Chassis, Upright, Wheel = Upright+4, Motor = Wheel+4, BODIES };
using Spread = std::array<double, 9>;                                  // centre, and inertia of 1 kg about it: xx yy zz xy yz zx
struct Weight { int body; double mass; Spread spread; Vec by; };       // by: how far it stands from its usual place
struct Heavy { double mass; Vec at; std::array<double, 6> inertia; };
const Spread& spread(int part, int variant);
const Spread& fluid(int part);                                         // a fluid fills the part it is in
std::array<Heavy, BODIES> weigh(const std::vector<Weight>&);
const Heavy& driver();                                                 // of 80 kg, from the place of his seat
struct Filled { int part; double share; };                             // where a fluid is, as shares of what is in the car (estimates)
const std::vector<Filled>& filled(const std::string& fluid);           // oil, water, gear_oil, brake_fluid
double on_engine(int part);                                            // share of a part that moves with engine and gearbox: all of it when it hangs on nothing else, half when it hangs between them and the rest of the car
std::vector<std::array<float, 9>> drawn(int part, int variant);        // the triangles of the model race/assets/car.glb in the axes of the car. A panel is a sheet of even thickness
}
