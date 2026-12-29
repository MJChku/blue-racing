// The hard points of the suspension and the metal of its links as plain numbers, from book/geometry.hpp and book/materials.hpp.
#pragma once
#include "tables.hpp"

namespace game::car {
inline constexpr const char* LINKS[5] = {"lower_front", "lower_rear", "upper_front", "upper_rear", "tie"};
struct Metal { double density, young, shear, yield, heat; };
const Metal& metal(const std::string& name);
struct Hard { std::array<Vec, 5> inner, outer; Vec wheel, top, bottom; double fraction; };          // inner and outer points of the links, wheel centre, ends of the coil and how far along the lower arm it stands
const Hard& hard(int corner);
struct Section { double radius, wall, young, yield; };                 // of a link tube, as in link_tube of engine/spec.def
Section section(int link, const std::string& variant, double weak = 1.);
int link_of(const std::string& kind);                                  // 0 to 4, or -1
struct Shape { double half_track[2], axle, wheel_y, half_body, nose, tail, roof, floor, arb_link; std::vector<std::array<double, 2>> outline; };
const Shape& body();
constexpr double FLANGE = .02;                                         // depth of a dent that has flattened the whole rim flange, m
constexpr double BREAK_ANGLE = .5;                                     // rad of kink at which a cold steel or titanium tube tears (estimate)
// Compression that a link tube carries N, tension that tears it N, and its length m.
std::array<double, 3> rod(int axle, int link, const std::string& variant, double shortened, double weak);
}
