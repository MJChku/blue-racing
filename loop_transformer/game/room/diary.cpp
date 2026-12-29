#include "diary.hpp"
#include "room.hpp"
#include <cmath>

namespace game {
namespace {
constexpr double DEGREES = 180/M_PI;
double least(const std::array<double, 4>& v) { return *std::min_element(v.begin(), v.end()); }
// How far each tyre is used, 1 where the whole patch slides: the brush model, which the engine uses too (engine/tyre.cpp). `share`: what water leaves of the friction.
double grip(const Spec& s, size_t i, double ratio, double angle, double share) { return hypot(s.tyre_long[i]*ratio, s.tyre_cornering[i]*std::tan(clip(angle, -1.4, 1.4)))/std::max(.05, 3*s.tyre_mu[i]*share); }
double force(double x) { x = std::min(1., x); return x*(3-3*x+x*x); }  // share of the grip that a tyre gives at this slip
}
void Diary::step(const Car& a, double t) {
    n++; const double done = a.s-s0; top = std::max(top, a.v); const std::string& here = circuit().section(a.s);
    for (size_t i = 0; i < 4; i++) { disc[i] = std::max(disc[i], a.raw.disc_temp[i]); tyre[i] = std::max(tyre[i], a.temps[i]); if (done > LENGTH/3) low[i] = std::min(low[i], a.temps[i]); }
    coolant = std::max(coolant, a.raw.coolant_temp[0]); oil = std::max(oil, a.raw.oil_temp[0]);
    bend.reset(); if (std::fabs(a.ay) > 6 && a.v > 12) { bend = {(std::fabs(a.angles[0])+std::fabs(a.angles[1]))/2, (std::fabs(a.angles[2])+std::fabs(a.angles[3]))/2}; (a.v < 36 ? slow : fast).push_back(*bend); }
    lock = a.brake > .2 && least(a.slips) < -.2; locked += lock; spun += a.gas > .2 && std::max(a.slips[2], a.slips[3]) > .2; full += a.gas > .94;
    bumps += *std::max_element(std::begin(a.raw.stop_load), std::end(a.raw.stop_load)) > 1500;
    const double left = a.raw.velocity[0], ahead = a.raw.velocity[2]; angle = hypot(left, ahead) > 5 ? std::fabs(std::atan2(left, ahead)*DEGREES) : 0.;      // between where the car points and where it goes
    if (angle > slide) { slide = angle; where = here; }
    if (angle > 8 && !sliding) { slides++; sliding = true; }
    if (angle < 4) sliding = round = false;
    if (angle > 90 && !round) { spins++; round = true; }
    const int now = int(a.impacts.size()+a.bumps.size());
    if (now > blows && (touched.empty() || touched.back().place != here)) {
        const bool road = std::all_of(a.impacts.begin(), a.impacts.end(), [](const Blow& b) { return b.under; }) && std::all_of(a.bumps.begin(), a.bumps.end(), [](const Hit& h) { return h.other == -2; });      // so far only the road under the car
        touched.push_back({here, game::round(a.v*3.6), road});
    }
    blows = now;
    std::vector<Ears::Row> knocks; if (a.felt) { knocks = a.loudest(); for (auto& r : knocks) for (double& v : r) v = game::round(v, 5); }
    ears.step({t, a.v, a.s, a.ay, a.gas, a.brake, a.raw.rpm[0]/60, *std::max_element(std::begin(a.raw.stop_load), std::end(a.raw.stop_load))}, knocks);
    if (done >= double(splits.size()+1)*LENGTH/5) { splits.push_back(game::round(t-mark, 2)); mark = t; }       // five parts of the lap are timed on their own
    if (done >= double(times.size()+1)*LENGTH) { times.push_back(game::round(t-last, 2)); last = t; }
}
void Diary::hand(Room& room, Car& a) {
    step(a, room.t); const bool on = a.pilot->on; held += on; record(room, a, angle, on);
    if (!on) { if (bend) (a.v < 36 ? slow : fast).pop_back(); return; }
    const std::string& here = circuit().section(a.s); auto p = std::find_if(places.begin(), places.end(), [&](const Part& x) { return x.name == here; });
    if (p == places.end()) { places.push_back({}); p = places.end()-1; p->name = here; }
    p->n++; p->use += a.v/std::max(1., (*a.driver->limit(Mode::Balanced))[size_t(index(a.s))]); p->low = std::min(p->low, a.v); p->high = std::max(p->high, a.v); p->angle = std::max(p->angle, angle); p->lock += lock; p->lift += a.gas < .05 && a.brake < .05; p->wide += a.offroad > 0;
    if (bend) { p->front += bend->first; p->rear += bend->second; p->bend++; }
}
void Diary::lap(const Car& a, double crossing, bool out) {
    const double time = crossing-lap_from; if (time < best && !out) { best = time; parts = splits; }
    splits.clear(); lap_from = mark = crossing; s0 = game::round(a.s/LENGTH)*LENGTH; times.clear();
}
void Diary::record(Room& room, Car& a, double slip, bool on) {
    count++; const double t = room.t; if (room.tape) room.tape->keep(room.wire.world.get(), *a.driver);
    if (count%2) {
        Look l{t, a.raw, a.gas, a.brake, a.steering*ratio, a.depths, a.turned, {}};
        for (const auto& b : room.cars) if (b.get() != &a && !b->gone && std::fabs(std::remainder(b->s-a.s, LENGTH)) < 120) l.near.push_back({b->id, b->name, b->color, b->raw});
        looks.push_back(std::move(l)); while (double(looks.size()) > std::nearbyint((Tape::BEFORE+Tape::AFTER+2)*20)) looks.pop_front();
    }
    for (size_t i = lost.size(); i < a.lost.size(); i++) lost.emplace_back(t, a.lost[i]);
    if (open && t >= *open+Tape::AFTER) close(room, a);
    kerb = kerb || *std::max_element(std::begin(a.raw.kerb_load), std::end(a.raw.kerb_load)) > 0; off_now = std::max(off_now, a.offroad);
    for (size_t i = 0; i < a.hits.size(); i++) {
        const Hit h = a.hits[i]; if (h.id <= newest) continue;
        newest = h.id; if (on && h.closing > 1 && (h.other != -2 || h.closing > 3)) event(room, a, h.other >= 0 ? "car" : "hit", game::round(h.closing*3.6));
    }
    if (on && a.offroad >= 2) event(room, a, "off", a.offroad);
    if (slip > 12 && !slipping) { slipping = true; if (on) event(room, a, "slide", game::round(slip)); }
    else if (slipping && on && !events.empty() && events.back().kind == "slide") events.back().size = std::max(events.back().size, game::round(slip));
    if (slip < 5) slipping = false;
    if (count%4) return;
    double gap = NAN, lead = NAN;
    for (const auto& b : room.cars) { const double d = mod(b->s-a.s, LENGTH)-length; if (b.get() != &a && !b->gone && 0 < d && d < 150 && std::fabs(b->y-a.y) < 2. && !(d >= gap)) { gap = d; lead = b->v; } }
    double use[4]; for (size_t i = 0; i < 4; i++) use[i] = 100*force(grip(a.spec, i, a.slips[i], a.angles[i], a.driver->skill.left(1000*a.depths[i], a.v)));
    notes.push_back({t, a.s, a.v, a.gas, a.brake, a.y, slip, double(off_now), double(kerb), double(least(a.slips) < -.3 && a.brake > .2), gap, lead, 1000*sum({a.depths[0], a.depths[1], a.depths[2], a.depths[3]})/4,
                     double(std::max(a.slips[2], a.slips[3]) > .2 && a.gas > .3), a.ay, a.steering*ratio, double(on && !a.wrecked), std::max(use[0], use[1]), std::max(use[2], use[3])});
    kerb = false; off_now = 0; if (notes.size() > 40000) notes.erase(notes.begin(), notes.begin()+10000);
}
void Diary::event(Room& room, Car& a, const char* kind, double size) {
    const double t = room.t; auto was = std::find_if(last_of.begin(), last_of.end(), [&](const auto& x) { return x.first == kind; }); if (was == last_of.end()) { last_of.emplace_back(kind, -99.); was = last_of.end()-1; }
    if (t-was->second > 3) {
        events.push_back({kind, t, a.s, a.v, size});
        if (t-last_event >= 5) { if (open) close(room, a); open = t; if (room.host) room.host->moment(a, true); }
        last_event = t;
    }
    was->second = t;
}
void Diary::close(Room& room, Car& a) { if (room.host) room.host->moment(a, false); open.reset(); }
}
