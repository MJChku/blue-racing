// What a drive does to the screws and joints of a car between two noteworthy moments.
// Every eighth tick a car hands its loads to its parts. Nearly always the screws have only stretched a little and nothing else has happened. Then the numbers
// are kept here and the assembly is left alone. As soon as something falls, parts, slips or goes slack, or when anybody looks at the assembly, it gets
// what was kept (wake) and does that pass itself (slack.py: take, heard; arena.py: attrition).
#pragma once
#include "ageing.hpp"
#include <mutex>

namespace game {
struct Car;
struct Bolts {                                                         // what never changes: the same for every car
    int screws = 0, pieces = 0, parts = 0, knobs = 0, columns = 0;     // columns of the state of a screw, from `turns` on
    std::vector<int> part_of;                                          // the part that a screw belongs to
    struct Cluster { int part, onto; double limit; std::vector<int> ids; }; std::vector<Cluster> clusters;       // limit: N of clamp below which it is slack
    std::vector<char> joined, shaft;                                   // of each joint: made of parts; a drive shaft
    std::vector<int> timing;                                           // the sprockets that can slip on their cams
    std::vector<std::array<double, 3>> centre;                         // of each piece
};
Bolts& bolts();
struct Quiet {
    static constexpr int LOAD = 6;                                     // numbers per joint in car_joint_feedback()
    struct Joint { double peak = 0., slip = 0., gone = 0.; bool heard = false; };
    struct Blows { double lost = 0., count = 0.; bool there = false; };
    struct Knocking { int piece; double w, hz; };
    // As the assembly knew it, and what has been added since
    std::vector<double> given, screws, adopted, parts, drifted, late, loads; std::vector<char> on, fresh, open; std::vector<Joint> joints; std::vector<Blows> before; std::vector<Knocking> knocks; std::vector<int> order;
    double ran = 0., aged_at = 0., hot[6]{}; bool asleep = false, passed = false, changed = false, read = false;      // read: `loads` have been taken from the engine and nobody has used them yet
    std::mutex door; Ages ageing;                                    // the parts of the owner's car
    Quiet() = default; Quiet(const Quiet&) {} Quiet& operator=(const Quiet&) { return *this; }       // a copy of a car starts awake
    bool pass(Wire&, Car&, double t);                                  // true when there was nothing that the assembly has to do itself
};
}
