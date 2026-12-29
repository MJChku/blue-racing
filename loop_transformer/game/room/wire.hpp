// All that the game tells the engine about a world goes through here, so that a drive can be written down and driven once more (tape).
#pragma once
#include "../base/layout.hpp"
#include <functional>
#include <initializer_list>
#include <memory>
#include <stdexcept>
#include <vector>

namespace game {
struct Wire {
    std::shared_ptr<World> world;
    std::function<void(const char* name, int car, const double* values, int n)> told;       // hears of every call after it was made
    explicit Wire(std::shared_ptr<World> w = nullptr) : world(std::move(w)) {}
    static std::shared_ptr<World> own(World* w) { return {w, world_free}; }
    Wire copy() const { World* w = world_copy(world.get()); if (!w) throw std::bad_alloc(); return Wire(own(w)); }       // the same moment in a world of its own; nobody hears of it
    void step(double dt) { world_step(world.get(), dt); tell("world_step", -1, &dt, 1); }
    void input(int car, double wheel, double gas, double brake, double gear, const std::array<double, 4>& depths) { const double in[8] = {wheel, gas, brake, gear, depths[0], depths[1], depths[2], depths[3]}; car_input(world.get(), car, in); tell("car_input", car, in, 8); }
    void clutch(int car, double pedal) { if (car_clutch(world.get(), car, pedal) < 0) throw std::invalid_argument("no such car, or a pedal that is no number"); tell("car_clutch", car, &pedal, 1); }
    void starter(int car, bool held) { if (car_starter(world.get(), car, held) < 0) throw std::invalid_argument("no such car"); const double v = held; tell("car_starter", car, &v, 1); }
    void hands(int car, const double* in) { if (car_hands(world.get(), car, in) < 0) throw std::invalid_argument("no such car, or one without a steering wheel"); tell("car_hands", car, in, in ? 4 : 0); }
    void respec(int car, const Spec& s) { if (const int r = car_refit(world.get(), car, row(s), 0, 0)) throw std::invalid_argument(r == -2 ? "incompatible link lengths" : "invalid pit specification or car"); tell("car_respec", car, row(s), SPEC_SIZE); }
    // A refit as one row (engine.h). `ahead` works at it for so many steps and says how many are left, or what is wrong below zero; the refit itself answers with 0 when it is done.
    int refit_ahead(int car, const std::vector<double>& v, int steps) { return car_refit_ahead(world.get(), car, v.data(), int(v.size()), steps); }
    int refit(int car, const std::vector<double>& v) { const int r = car_refit_whole(world.get(), car, v.data(), int(v.size())); if (!r) tell("car_refit_whole", car, v.data(), int(v.size())); return r; }
    void remove(int car) { car_remove(world.get(), car); tell("car_remove", car, nullptr, 0); }
    Feel feel(int car) { Feel f; if (car_feel(world.get(), car, reinterpret_cast<double*>(&f)) < 0) throw std::out_of_range("no such car"); tell("car_feel", car, nullptr, 0); return f; }
    void loads(int car, double* out) { if (car_joint_feedback(world.get(), car, out) < 0) throw std::out_of_range("no such car"); tell("car_joint_feedback", car, nullptr, 0); }       // the largest loads of its joints since the last time
    void adjust(int car, const Spec& s) { if (car_adjust(world.get(), car, row(s))) throw std::invalid_argument("the engine cannot take this setup over"); tell("car_adjust", car, row(s), SPEC_SIZE); }          // what slack, lost and worn parts change while the car drives
    void seat(int car, int joint, const std::array<double, 4>& v) { if (car_seat(world.get(), car, joint, v.data())) throw std::invalid_argument("no such joint"); const double all[5] = {double(joint), v[0], v[1], v[2], v[3]}; tell("car_seat", car, all, 5); }
    void hold(int car, const std::array<std::pair<const double*, int>, 10>& rows) {       // the parts and screws of a car, one table for each layout of engine/hold_*.def
        const double* at[10]; int n[10]; for (size_t i = 0; i < 10; i++) { at[i] = rows[i].first; n[i] = rows[i].second; }
        if (car_hold(world.get(), car, at, n)) throw std::invalid_argument("the engine cannot take these parts and screws");
        if (!told) return;
        std::vector<double> all(n, n+10); for (size_t i = 0; i < 10; i++) all.insert(all.end(), at[i], at[i]+size_t(n[i])*size_t(HELD_ROWS[i])); tell("car_hold", car, all.data(), int(all.size()));
    }
    Ageing ageing(int car) const { Ageing a; if (car_ageing(world.get(), car, reinterpret_cast<double*>(&a)) < 0) throw std::out_of_range("no such car"); return a; }
    State state(int car) const { State s; if (car_state(world.get(), car, reinterpret_cast<double*>(&s)) < 0) throw std::out_of_range("no such car"); return s; }
private:
    void tell(const char* name, int car, const double* v, int n) const { if (told) told(name, car, v, n); }
};
}
