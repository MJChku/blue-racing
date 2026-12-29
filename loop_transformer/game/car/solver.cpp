#include "solver.hpp"
#include "../base/num.hpp"
#include <cmath>
#include <list>
#include <mutex>
#include <stdexcept>
#include <string>
#include <string_view>
#include <unordered_map>
extern "C" { int engine_cylinder(const double*, double*); int engine_bearing(const double*, double*); int engine_oil(const double*, double*); int engine_breath(const double*, double*); int engine_motor(const double*, double*); }          // engine/internals.cpp and power.cpp

namespace game::car {
thread_local Ration* Ration::now = nullptr;
namespace {
constexpr size_t KEPT = 512;                                           // answers of each law; the one that was asked for the longest time ago goes
template<class In, class Out> Out solved(int (*law)(const double*, double*), In& in) {
    static std::mutex lock; static std::list<std::pair<std::string, Out>> l; static std::unordered_map<std::string_view, typename std::list<std::pair<std::string, Out>>::iterator> at;
    double* x = reinterpret_cast<double*>(&in); constexpr size_t N = sizeof(In)/sizeof(double);
    for (size_t i = 0; i < N; i++) { if (!std::isfinite(x[i])) throw std::invalid_argument("non-finite input"); x[i] = round(x[i], 12)+0.; }          // so that a last digit does not ask twice
    std::string key(reinterpret_cast<const char*>(x), sizeof(In));
    { std::lock_guard g(lock); if (const auto f = at.find(key); f != at.end()) { l.splice(l.begin(), l, f->second); return f->second->second; } }
    Ration::spend(); Out out; if (law(x, reinterpret_cast<double*>(&out))) throw std::invalid_argument("non-finite input");
    std::lock_guard g(lock); if (at.count(key)) return out;
    l.emplace_front(std::move(key), out); at[l.front().first] = l.begin(); if (l.size() > KEPT) { at.erase(l.back().first); l.pop_back(); }
    return out;
}
}
CylinderOut solve(CylinderIn x) { return solved<CylinderIn, CylinderOut>(engine_cylinder, x); }
BearingOut solve(BearingIn x) { return solved<BearingIn, BearingOut>(engine_bearing, x); }
OilOut solve(OilIn x) { return solved<OilIn, OilOut>(engine_oil, x); }
BreathOut solve(BreathIn x) { return solved<BreathIn, BreathOut>(engine_breath, x); }
MotorOut solve(MotorIn x) { return solved<MotorIn, MotorOut>(engine_motor, x); }
}
