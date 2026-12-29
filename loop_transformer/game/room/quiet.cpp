#include "car.hpp"
#include "../base/num.hpp"
#include <cmath>

namespace game {
namespace {
#define X(name, count) double name[count];
struct Held {
#include "../../engine/hold_state.def"
};
#undef X
constexpr int HELD = sizeof(Held)/sizeof(double);
enum { TURNS, CLAMP, GOOD, USED };                                           // the first four numbers of a screw's state
}
// Whether a screw sits otherwise than before. Most of the time some have only used up a little more of their life.
static bool sits(const double* x, const double* was, size_t w) { for (size_t k = 0; k < w; k++) if (k != USED && x[k] != was[k]) return true; return false; }
Bolts& bolts() { static Bolts b; return b; }

bool Quiet::pass(Wire& wire, Car& c, double t) {
    if (c.gone) return true;
    const std::lock_guard<std::mutex> hold(door); const Bolts& b = bolts();
    if (!asleep || c.settled) return false;
    const bool old_ = c.owned && t-aged_at >= 5; if (old_ && !ageing.ready) return false;
    const double seconds = t-c.last_wear; if (seconds <= 0) return true;
    static thread_local std::vector<double> now, held, knobs; static thread_local std::vector<int> news; static thread_local std::vector<std::array<double, 3>> old;       // old: what the screws in `news` were like
    struct Undo { Quiet& q; bool keep = false; ~Undo() { if (!keep) for (size_t k = 0; k < news.size(); k++) std::copy_n(old[k].data(), 3, &q.screws[4*size_t(news[k])]); } } undo{*this};
    const size_t n = size_t(b.screws), w = size_t(b.columns); now.resize(n*w); held.resize(size_t(b.pieces*HELD)); knobs.resize(size_t(std::max(1, b.knobs)));
    if (car_held(wire.world.get(), c.car, now.data(), held.data(), knobs.data()) != b.pieces) return false;
    // ---------- is there anything for the assembly to do?
    const Held* parts_now = reinterpret_cast<const Held*>(held.data()); std::vector<double>& own = screws; news.clear(); old.clear();
    for (size_t i = 0; i < n; i++) {
        const double *x = &now[i*w], *was = &given[i*w]; bool some = false, much = false;
        for (size_t k = 0; k < w; k++) { const double d = std::fabs(x[k]-was[k]); some = some || d > 1e-12; much = much || d > 1e-6*std::fabs(was[k]); }
        if (!some || !much) continue;
        news.push_back(int(i)); old.push_back({own[4*i], own[4*i+1], own[4*i+2]}); if (own[4*i+GOOD] <= 0 || !sits(x, was, w)) continue;
        if (x[TURNS] <= 0 || x[GOOD] <= 0) return false;               // it fell out or broke
        own[4*i+TURNS] = x[TURNS]; own[4*i+CLAMP] = x[CLAMP]/own[4*i+3]; own[4*i+GOOD] = x[GOOD];
    }
    for (int i = 0; i < b.parts; i++) if (parts_now[i].on[0] < .5 && on[size_t(i)]) return false;
    for (int i = 0; i < b.knobs; i++) if (knobs[size_t(i)]-drifted[size_t(i)] > 1e-9) return false;
    for (size_t i = 0; i < b.timing.size(); i++) if (std::fabs(parts_now[b.timing[i]].turned[2]*(180/M_PI))*2 > late[i]+.05) return false;
    if (!news.empty()) for (const Bolts::Cluster& q : b.clusters) {
        if (!on[size_t(q.part)] || !on[size_t(q.onto)]) continue;
        static thread_local std::vector<double> clamp; clamp.clear();
        for (int i : q.ids) { const double* v = &own[4*size_t(i)]; if (v[TURNS] > 0 && v[GOOD] > 0 && on[size_t(b.part_of[size_t(i)])]) clamp.push_back(v[CLAMP]); }
        if (sum(clamp) < q.limit) return false;
    }
    struct Back { Ages& a; Ages was; bool used, keep = false; ~Back() { if (used && !keep) a = std::move(was); } } back{ageing, old_ ? ageing : Ages(), old_};
    if (old_ && !ageing.pass(wire, c.car, t, own, b.part_of, on)) return false;
    wire.loads(c.car, loads.data()); read = true;                      // this empties them in the engine: from here on the assembly uses these
    for (size_t j = 0; j < joints.size(); j++) { const double gone = loads[j*LOAD+2]; if ((gone > .5) != bool(open[j]) || (b.joined[j] && gone != 0 && joints[j].gone == 0)) return false; }
    // ---------- no: remember it
    read = false; passed = true; undo.keep = back.keep = true; c.last_wear = t; if (!news.empty()) changed = true;
    for (int i : news) { const size_t k = size_t(i); if (own[4*k+GOOD] <= 0) continue; if (sits(&now[k*w], &given[k*w], w)) { fresh[k] = 1; std::copy_n(&now[k*w], w, &adopted[k*w]); } else { if (!fresh[k]) fresh[k] = 2; adopted[k*w+USED] = now[k*w+USED]; } }
    if (!news.empty()) given.swap(now);
    parts.resize(held.size()); parts.swap(held); parts_now = reinterpret_cast<const Held*>(parts.data()); drifted = knobs; knocks.clear(); c.knocks.clear();
    for (int i = 0; i < b.pieces; i++) {
        const Held& p = parts_now[i]; Blows& last = before[size_t(i)]; const Blows seen = {p.beaten[0], p.beats[0], p.mass[0] > 0};
        if (seen.there && last.there && seen.count > last.count) {
            const Knocking k = {i, (seen.lost-last.lost)/seconds, (seen.count-last.count)/seconds}; const auto& at = b.centre[size_t(i)];
            knocks.push_back(k); c.knocks.push_back({{at[0]+p.moved[0], at[1]+p.moved[1], at[2]+p.moved[2]}, k.w, k.hz, p.mass[0]});
        }
        last = seen;
    }
    for (size_t j = 0; j < joints.size(); j++) {
        const double *x = &loads[j*LOAD]; Joint& a = joints[j];
        if (b.joined[j] && (x[0] > 0 || x[1] > 0 || x[2] != 0)) { if (!a.heard) { a.heard = true; order.push_back(int(j)); } a.peak = std::max(a.peak, x[0]); a.slip += x[1]; if (a.gone == 0) a.gone = x[2]; }
        if (b.shaft[j] && x[0] > 100) ran += seconds/4;
    }
    if (old_) { ran = 0.; aged_at = t; }
    if (c.owned) { const double v[6] = {c.raw.coolant_temp[0], c.raw.oil_temp[0], c.raw.disc_temp[0], c.raw.disc_temp[1], c.raw.disc_temp[2], c.raw.disc_temp[3]}; for (int i = 0; i < 6; i++) hot[i] = std::max(hot[i], v[i]); }
    return true;
}
}
