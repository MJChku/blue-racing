// Builder for the parts catalogue: the records in engine/DESIGN.md. chassis.cpp, running.cpp, power.cpp, internals.cpp and service.cpp fill it, one call for each part.
#pragma once
#include "value.hpp"
#include <string>

namespace game::book {
inline const V CORNERS = L("fl", "fr", "rl", "rr"), PLACE = D("fl"_k = "front left", "fr"_k = "front right", "rl"_k = "rear left", "rr"_k = "rear right");
V unit(const V&);
V turned(V y, V x);                                                    // Euler angles (three.js XYZ) that turn a shape's own Y to `y` and its X as near as possible to `x`
V rotation(const V& r);                                                // the matrix of such angles: Rx Ry Rz
V extent(const V& mesh); V centre(const V& mesh, const V& pos);        // size and middle of a drawn shape
template<class... T> V extra(T&&... shapes) { return each(L(std::forward<T>(shapes)...), [](V m) { return D(rest(m), "extra"_k = true); }); }       // drawn, but they do not count for the part's size and balance: tabs, flanges, stays

struct Book {
    V parts = D(), screws = D(), adjusters = D(), groups = L(), tools = L(), gauges = D();
    V box = D();                                                       // part -> size and centre
    V stated = D();                                                    // parts whose drawing does not show where their mass is: it fills the stated box
    V order = L();                                                     // one in which every part can be fitted

    void group(const V& id, const V& name) { groups.append(D("id"_k = id, "name"_k = name)); }
    // id, name, group, mass, pos, mesh, needs, parent, rot, explode, variants, default, body, size, com, data. `variants`: rows of (id, name, mass, note, data). `size` and `com` replace the drawn shape for inertia and balance.
    template<class... T> V part(T&&... t) { return part_({Arg(std::forward<T>(t))...}); }
    // part, onto, pos, axis, thread, length, name, grade, head, lock, load, joint, system, id, turns, size. `load` is the share of yield reached at the specified torque. `joint` is an engine joint; `system` names a local effect.
    template<class... T> V screw(T&&... t) { return screw_({Arg(std::forward<T>(t))...}); }
    // part, onto, centre, axis, radius, count, thread, length, start and what a screw takes: bolts on a circle about an axis.
    template<class... T> V ring(T&&... t) { return ring_({Arg(std::forward<T>(t))...}); }
    // part, onto, places, axis, thread, length and what a screw takes. No axis: each its own direction, or out to its own side.
    template<class... T> V spots(T&&... t) { return spots_({Arg(std::forward<T>(t))...}); }
    // id, name, part, pos, axis, kind, unit, low, high, step, default, lock
    template<class... T> V adjust(T&&... t) { return adjust_({Arg(std::forward<T>(t))...}); }
    // id, name, part, tool, unit, low, high, step, on, off, change, gain, effect: something a gauge reads on `part`. It reads in `step`, belongs between `low` and `high`, and is put right by the adjuster `change` or a new part.
    // `on` must be fitted and `off` must be off for the gauge to reach it. `gain` is how far the reading moves per unit of `change`, `effect` says in a sentence what being outside the range does.
    template<class... T> V gauge(T&&... t) { return gauge_({Arg(std::forward<T>(t))...}); }
    void tool(const V& id, const V& name, const V& heads, const V& sizes, const V& most, const V& reads) { tools.append(D("id"_k = id, "name"_k = name, "heads"_k = heads, "sizes"_k = sizes, "maxTorque"_k = most, "reads"_k = reads)); }
    void check();                                                      // every part, screw and adjuster that another one names is there; works out `order`
    Json json() const;                                                 // as the page gets it
private:
    V count = D();
    V part_(Args), screw_(Args), ring_(Args), spots_(Args), adjust_(Args), gauge_(Args);
};
const Book& book();                                                    // built once. The heads sit on the metal where tools/places.py found it (parts/places.json)
}
