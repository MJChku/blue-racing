// Rain, and the water that stands on the road. The puddles are the ones the page draws: `share` is the formula of roadMaterial in race/world.js,
// and loop_benchmark/puddles.mjs compares the two. A dry race never touches this module's map.
#pragma once
#include "../base/random.hpp"
#include "circuit.hpp"
#include <array>
#include <functional>

namespace game {
enum class Sky { Dry, Rain, Changing };
extern const char* const SKIES[3];
Sky sky(std::string_view name);                                        // throws std::invalid_argument
struct Air { double celsius = 20., pascal = 101325., humidity = .5; bool operator==(const Air& o) const { return celsius == o.celsius && pascal == o.pascal && humidity == o.humidity; } };       // the standard one, in which cars are compared
Air day(Sky, const std::string& seed);                                 // the air of one day; seed as Python writes it: a number or None
Air felt(const Air&);                                                  // the same as a driver remembers it from trying his car: to 10 degrees, at the mean height of the circuit, 520 m

constexpr double GRID = 2.;                                            // spacing of the values along the driven line, m
constexpr double BESIDE[3] = {-.7, 0., .7};                            // nobody drives exactly on the line: how far beside it a car may be, m
double puddle(double s, double y, double middle, double half);         // how much of the mean depth stands there, before tyres clear their tracks
double cleared(double off, double water);                              // what the tyre tracks on the driven line leave of it
using Depths = std::array<double, 4>;                                  // metres of water under the wheels, front left first
constexpr double STOP = 55.;                                           // seconds that a stop for tyres costs
double wet_lap(bool wet_tyres, double water);                          // lap time against the dry lap on dry tyres, for a mean depth in mm

struct Weather {                                                       // the shower, and the mean depth of water on the road in mm
    Sky kind; double t = 0., watch = 0., peak, wave, begin, end, rain, water; bool still = false;       // still: a measurement holds the water as it is
    Weather(Sky, uint64_t seed);
    double fall(double t) const;                                       // strength of the rain, 0 to 1
    double flow(double water, double rain, double traffic, double dt) const;
    void step(double dt, double traffic);
    double ahead(double seconds, double traffic = 250.) const;         // mean depth over the next seconds, as the crew reads it from the radar
    double at(double s, double y) const;                               // depth in mm at one place
    Depths wheels(double s, double y, double yaw) const;
    std::string words(const std::string& tyres) const;                 // one sentence for a driver who cannot see the water
};
// Depth in mm for each place of BESIDE, the mean under both wheels is taken by the driver: [place][wheel][every GRID metres].
using Path = std::array<std::array<std::vector<double>, 2>, 3>;
Path wet_path(double water, double rain);
}
