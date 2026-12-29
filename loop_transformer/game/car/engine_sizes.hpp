// Sizes of the engine that more than one file needs, m, and the speeds at which it is worked out.
#pragma once
namespace game::car {
inline constexpr double BORE = .086, THROW = .043, ROD = .143, MAIN_DIAMETER = .060, MAIN_WIDTH = .022;
inline constexpr double BEARING_RPM[5] = {1000, 3000, 5000, 7000, 9000};
}
