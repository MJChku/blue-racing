// Where the car meets the air: the pieces of its shape, for the engine. Only geometry, in m and m^2; every force comes from physics/panel.hpp.
// A piece says what it is, which part it belongs to and under which of 16 surfaces the engine reports it, where it stands, where it faces and how large it is (engine/spec.def, `air`).
// The skin is measured on the drawn car by tools/measure_skin.py, and the engine integrates the pressure over it (physics/hull.hpp). Areas of openings and how much a duct holds back are estimates and say so.
#pragma once
#include "assembly.hpp"

namespace game::car::air {
using Piece = std::array<double, 24>;
constexpr size_t MOST = 80, SURFACES = 16;
extern const std::vector<std::vector<const char*>> PARTS;              // the 16 surfaces that the engine reports, and the parts of each. The rest belongs to the tub, 0
std::vector<Piece> pieces(const Assembly&, const std::array<double, 4>& tyres);          // of the car as it stands. tyres: widths, 0 without one
double shape(bool longtail);                                           // the number of the outer shape in the engine
}
