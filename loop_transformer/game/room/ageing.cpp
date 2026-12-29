#include "ageing.hpp"
#include "../base/num.hpp"
#include "../../engine/engine.h"
#include <algorithm>
#include <cmath>

namespace game {
Lives& lives() { static Lives l; return l; }

bool Ages::pass(Wire& wire, int car, double t, const std::vector<double>& screws, const std::vector<int>& part_of, const std::vector<char>& on) {
    if (!ready || (fixed[Waiting] != 0 && t-fixed[Told] >= 30)) return false;       // what the engine has not heard of yet is due
    const Lives& l = lives(); static thread_local std::vector<double> now, use, w; now.resize(size_t(l.columns)); use.resize(now.size());
    if (car_ageing(wire.world.get(), car, now.data()) < 0) return false;
    for (size_t i = 0; i < now.size(); i++) use[i] = now[i]-sum[i];
    double k[KEPT]; std::copy_n(kept, KEPT, k); bool wrote[KEPT]{}; w = worn; const double pace = fixed[Pace]; const auto is = [&](int i) { return bool(on[size_t(i)]); };
    k[Km] = round(k[Km]+use[size_t(l.distance)]/1e3, 4); k[Hours] = round(k[Hours]+use[size_t(l.run_time)]/3600, 5);
    const double filth = is(l.filter) ? std::max(0., w[size_t(l.filter)]-.7)/.3 : 2., grime = 1+3*power(w[size_t(l.oil)], 2)+1.5*filth; double metal = 0.;
    const auto add = [&](int part, double more, double leaves) {       // false when somebody has to hear of it
        double& x = w[size_t(part)]; const double old = x; if (more <= 0 || old >= 1) return true;
        x = std::min(1., old+more/life[size_t(part)]); metal += leaves*(x-old); return x < 1 && int(x*4) <= int(old*4);
    };
    for (size_t n = 0; n < l.parts.size(); n++) {
        const Lives::Part& p = l.parts[n]; if (!is(p.part) || broken[size_t(p.part)]) continue;
        double more = 0.; for (const Lives::Use& u : p.uses) { const double x = use[size_t(u.at)]; if (x > 0) more += x*u.share*(u.teeth ? fixed[Crowd] : 1.); }
        if (more == 0) continue;
        double f = by[n];
        switch (p.around) {
            case Lives::Plain: break;
            case Lives::Grimy: f = grime; break;
            case Lives::Dusty: f = grime*fixed[Dust+2]; break;
            case Lives::Turbo: f = .5*(1+grime)*fixed[Dust+p.side]*(1+2*w[size_t(l.turbo_oil[p.side])]); break;
            case Lives::Oiled: f = 1+2*w[size_t(l.gear_oil)]; break;
            case Lives::Pump: f = (1+2*std::min(1.5, k[Coolant]))*(1+.2*std::max(0., fixed[Slack_belt])); break;
            case Lives::Plug: f = 1+2*std::min(1.5, k[Coolant]); break;
        }
        if (!add(p.part, more*pace*f, p.metal)) return false;
    }
    const double hours = use[size_t(l.turns)]/l.turns_hour;
    if (hours > 0) {
        for (size_t n = 0; n < l.valve.size(); n++) if (seats[n] >= 0) for (const int part : {l.valve[n], l.seat[n]}) if (is(part) && !add(part, seats[n]*hours*pace/l.seat_life, 0.)) return false;
        Sum guides, rings; for (const int i : l.guides) guides.add(!is(i) ? 1. : .5*power(w[size_t(i)], 2));
        for (const int i : l.rings) rings.add(!is(i) ? 8. : 6*power(w[size_t(i)], 2));
        if ((guides.value()+rings.value())*(hours*pace)*.06 > 5e-4) return false;       // the engine burns oil
    }
    for (int i = 0; i < 3; i++) {
        Sum more; for (const Lives::Use& u : l.fluids[size_t(i)]) more.add(use[size_t(u.at)]*u.share);
        if (more.value() <= 0) continue;
        double& x = k[Coolant+i]; x = round(std::min(2., x+more.value()*pace), 6); wrote[Coolant+i] = true; if (int(x*4) > int((x-more.value()*pace)*4)) return false;
    }
    for (int i = 0; i < 4; i++) {
        double more = use[size_t(l.rubber+i)]/l.rubber_hour/l.rubber_life;
        if (more > 0 && is(l.tyre[i])) { double& x = k[Tyre+i]; const double old = x; x = round(std::min(1., old+more), 6); wrote[Tyre+i] = true; if (int(x*10) > int(old*10)) return false; }
        more = use[size_t(l.swings+i)]/l.swings_hour[i]/l.cracks*pace;
        if (more > 0 && is(l.disc[i])) { double& x = k[Disc+i]; x = round(std::min(1., x+more), 6); wrote[Disc+i] = true; if (x > .5 && 2*x-1 > fixed[Hurt+i]+.05) return false; }
    }
    if (metal != 0) { k[Metal] = round(k[Metal]+metal, 4); wrote[Metal] = true; }
    // What the alternator does not give comes out of the battery.
    if (use[size_t(l.run_time)] > 0) {
        const auto held = [&](int i) { return screws[4*size_t(i)] > 0 && screws[4*size_t(i)+2] > 0 && is(part_of[size_t(i)]); }; Sum firm;
        for (size_t n = 0; n < l.belt_screws.size(); n++) { const int i = l.belt_screws[n]; firm.add(held(i) ? std::min(1., screws[4*size_t(i)+1]/l.belt_clamp[n]) : 0.); }
        const double q = w[size_t(l.belt)], grip = q > .6 ? 1-.5*power((q-.6)/.4, 2) : 1.; const bool loose = screws[4*size_t(l.tensioner)+1] < l.tension || screws[4*size_t(l.tensioner)+2] <= 0;
        const double give = fixed[Give]*(firm.value()/double(l.belt_screws.size()))*double(held(l.charges))*double(!loose)*grip*(1-.25*w[size_t(l.alternator)])*fixed[Alive], minutes = fixed[Minutes]*(1-.5*w[size_t(l.battery)]);
        const double empty = std::min(std::max(k[Flat]+use[size_t(l.run_time)]/60*(1-give/fixed[Use])/std::max(.1, minutes), 0.), 1.);
        if (empty >= 1 && k[Flat] < 1) return false;
        k[Flat] = empty > 1e-6 ? round(empty, 5) : 0.; wrote[Flat] = true;
    }
    worn.swap(w); std::copy_n(k, KEPT, kept); for (int i = 0; i < KEPT; i++) touched[i] |= wrote[i];
    sum.swap(now); passed = true; return true;
}
}
