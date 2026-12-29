// The standing car: the suspension from the geometry of its links, then the balance of forces on a flat plate. And whether a row of screws can hold a load.
#pragma once
#include "assembly.hpp"

namespace game::car {
struct Sheet {                                                         // what is measured, in the order in which the garage lists it
    struct Line { std::string name; std::vector<double> x; bool one; }; std::vector<Line> lines;
    void set(const char* name, std::vector<double> x) { lines.push_back({name, std::move(x), false}); }
    void set(const char* name, double x) { lines.push_back({name, {x}, true}); }
    const std::vector<double>* find(std::string_view name) const { for (const Line& l : lines) if (l.name == name) return &l.x; return nullptr; }
};
using Joints = std::vector<Joint>;                                     // installed_joint() of all of them
Sheet stand(const Spec&, const Joints&);                               // throws std::invalid_argument when the car cannot stand
struct Push { Vec force, at; };
struct Fastener { Vec at; double strength, arm; };                     // N it can bear, and m over which it also resists a moment: 0 for a rubber mount
// How hard fasteners work to hold a load: the highest share of its strength that any of them needs, or infinity when they cannot hold it at all. Each case is a list of
// pushes. Forces share out by least squares, as in a stiff flange.
double support(const std::vector<Fastener>&, const std::vector<std::vector<Push>>& cases);
}
