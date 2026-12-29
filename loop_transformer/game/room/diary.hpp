// What a drive says about the car and about the hands: written tick by tick, read when something has happened and at the end.
// drivelog.py, human.py and learn.py make sentences of it.
#pragma once
#include "car.hpp"
#include "ears.hpp"
#include "tape.hpp"

namespace game {
struct Diary {
    // ---------- of every drive
    double start = 0., s0 = 0., last = 0., mark = 0., top = 0., slide = 0., angle = 0., coolant = 0., oil = 0.; std::array<double, 4> disc{}, tyre{-99., -99., -99., -99.}, low{999., 999., 999., 999.};
    std::vector<double> times, splits; std::vector<std::pair<double, double>> slow, fast;      // slow, fast: slip angles of the front and rear axle in bends
    int n = 0, blows = 0, locked = 0, spun = 0, full = 0, bumps = 0, slides = 0, spins = 0; bool sliding = false, round = false, lock = false; std::string where;
    struct Touch { std::string place; double kmh; bool road; }; std::vector<Touch> touched; std::optional<std::pair<double, double>> bend;
    Ears ears; void step(const Car&, double t);
    // ---------- of a person's drive: each place on its own
    int held = 0; double best = HUGE_VAL, lap_from = 0.; std::vector<double> parts;
    struct Part { std::string name; int n = 0; double use = 0., low = 999., high = 0., front = 0., rear = 0.; int bend = 0; double angle = 0.; int lock = 0, lift = 0, wide = 0; }; std::vector<Part> places;
    void hand(Room&, Car&);
    void lap(const Car&, double crossing, bool out);                   // `out`: that was only the way to the line
    // ---------- and what led to what: ten notes and twenty looks per second
    static constexpr int COLUMNS = 19; using Note = std::array<double, COLUMNS>;       // t, s, v, gas, brake, y, slide in degrees, wheels off, kerb, locked, gap, speed of the car ahead, water, spinning, sideways force, steering wheel, person at the wheel, use of the front and rear tyres
    struct Event { std::string kind; double t, s, v, size; };
    struct Look { double t; State raw; double gas, brake, wheel; Depths depths; double turned; struct Near { std::string id, name, color; State raw; }; std::vector<Near> near; };
    std::vector<Note> notes; std::vector<Event> events; std::deque<Look> looks; std::vector<std::pair<double, int>> lost; std::optional<double> open;      // open: when the moment began whose seconds are still running
    double ratio = 0., length = 0.; int64_t newest = 0; int count = 0;       // ratio: degrees of the steering wheel per rad of the front wheels; length of the car
private:
    int off_now = 0; bool kerb = false, slipping = false; double last_event = -99.; std::vector<std::pair<std::string, double>> last_of;
    void record(Room&, Car&, double turned, bool on);
    void event(Room&, Car&, const char* kind, double size);
    void close(Room&, Car&);
};
}
