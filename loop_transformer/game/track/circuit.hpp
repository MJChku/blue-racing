// The Nordschleife every 4 m: centre line, height, bends, the racing line, widths, and the names of its sections.
#pragma once
#include "../base/num.hpp"
#include <array>
#include <memory>
#include <string>
#include <vector>
struct World;

namespace game {
constexpr int LENGTH = 20832, STEP = 4, STATIONS = LENGTH/STEP;
struct Circuit {
    using Row = std::vector<double>;
    Row px, py, centre_x, centre_y, bend, height, slope, line, drift, arc, half, rail_left, rail_right, lane;       // one number each 4 m
    Row crossfall, rise;                                               // the road as the engine has it: banked lanes, and the short waves of crests
    Row crest, fly;                                                    // of that road: curvature upwards, and the speed at which tyres still press on it
    std::vector<std::pair<int, std::string>> sections;
    static constexpr double lip = .7;                                  // the banked lane begins so far inside the edge on the low side
    static Circuit load();                                             // from race/*.json and race/assets/terrain.bin
    void derive();                                                     // crest and fly from height and rise
    const std::string& section(double s) const;
    std::string json() const;                                          // what the page draws the road from
    World* world() const;                                              // a new world of the engine with this road
};
const Circuit& circuit();                                              // loaded at the first call
Circuit& circuit_for_tests();
inline int index(double s) { return int(floordiv(mod(s, LENGTH), STEP))%STATIONS; }
Circuit::Row smooth(const Circuit::Row&, int n);                       // mean over n neighbours on both sides, round the lap
}
