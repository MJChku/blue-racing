// How a drive ages the parts of the owner's car, every 5 s, as long as nobody has to hear of it: the same sums as Wear.age() in wear.py.
// When a part passes another quarter of its life or something breaks, runs dry or cracks, nothing is kept here and the assembly does that pass itself.
#pragma once
#include "wire.hpp"
#include <vector>

namespace game {
struct Lives {                                                         // what never changes: the same for every car
    struct Use { int at; double share; bool teeth; };                  // place among the sums of engine/ageing.def; share of the life that one unit takes; teeth mind a gearbox case that bends
    enum Around { Plain, Grimy, Dusty, Turbo, Oiled, Pump, Plug };     // what else makes a part wear faster
    struct Part { int part; Around around; int side; double metal; std::vector<Use> uses; }; std::vector<Part> parts; std::vector<std::vector<Use>> fluids;
    int oil = 0, filter = 0, gear_oil = 0, turbo_oil[2]{}, belt = 0, alternator = 0, battery = 0, tyre[4]{}, disc[4]{}; std::vector<int> guides, rings, valve, seat;
    std::vector<int> belt_screws; std::vector<double> belt_clamp; int charges = 0, tensioner = 0; double tension = 0.;      // N below which a screw of the belt does not hold it fully, and the tensioner is free
    int distance = 0, run_time = 0, turns = 0, rubber = 0, swings = 0, columns = 0; double turns_hour = 1., rubber_hour = 1., rubber_life = 1., swings_hour[4]{}, cracks = 1., seat_life = 1.;      // the sums of one hour of the reference lap, and lives in hours
};
Lives& lives();
struct Ages {
    // Of one car, as the assembly gave it (Wear.age_table)
    enum { Km, Hours, Coolant, Brake_front, Brake_rear, Tyre, Disc = Tyre+4, Metal = Disc+4, Flat, KEPT };      // the numbers that a drive changes
    enum { Hurt, Dust = Hurt+4, Crowd = Dust+3, Slack_belt, Use, Give, Minutes, Alive, Pace, Told, Waiting, FIXED };
    std::vector<double> worn, life, by, seats, sum; double kept[KEPT]{}, fixed[FIXED]{}; bool ready = false, passed = false, touched[KEPT]{};      // by: a factor for each wearing part; seats: that of the landings of each valve; sum: what the engine had added up when the parts last aged
    std::vector<char> broken;
    bool pass(Wire&, int car, double t, const std::vector<double>& screws, const std::vector<int>& part_of, const std::vector<char>& on);      // false when the assembly has to do it. screws: turns, clamp, state and own factor of each
};
}
