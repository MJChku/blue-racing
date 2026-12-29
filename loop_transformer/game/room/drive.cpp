// What a driver does with a car among others: the speed and the place across the road, backing out, and the look ahead for the camera's driver.
#include "room.hpp"

namespace game {
namespace {
constexpr double LONG = 8.;                                            // seconds of free road ahead that make a long straight, where cars follow in the slipstream
struct { double push, fast, free, ease; } constexpr WETMOVE{1.8, 1.3, 2., 15.};       // on a wet road: push in m/s2, sideways speed, s of free road for a pass, m/s3
constexpr double WETSTOP = 1.2;                                        // m/s2 at least to end a move on a wet road
constexpr double EASE[2] = {8., 40.};                                  // how a driver moves across the road: 1/s towards the sideways speed, and m/s3 at most
constexpr double HORIZON = 1.4, LOOKAHEAD = 26.;                       // s of a forecast; the camera's labels are for a bend 26 m ahead
bool lets_by(Mode m) { return m == Mode::SaveFuel || m == Mode::SlowDown || m == Mode::ProtectTyres || m == Mode::Drift; }      // modes in which a player's car lets faster ones by
struct Wide {                                                          // how far a driver may move off the line to the left and to the right, smooth along the road
    std::vector<double> side[2];
    Wide() {
        const Circuit& c = circuit(); constexpr int n = STATIONS; const auto at = [](const std::vector<double>& x, int i) { return x[size_t((i%n+n)%n)]; };
        for (int k = 0; k < 2; k++) {
            std::vector<double> x(static_cast<size_t>(n)), y = x; for (int i = 0; i < n; i++) x[size_t(i)] = std::max(0., c.half[size_t(i)]-1.5-(k ? 1 : -1)*c.line[size_t(i)]);
            for (int i = 0; i < n; i++) { double m = HUGE_VAL; for (int j = -9; j < 10; j++) m = std::min(m, at(x, i-j)); y[size_t(i)] = m; }
            for (int r = 0; r < 3; r++) { x = y; for (int i = 0; i < n; i++) y[size_t(i)] = (at(x, i-2)+at(x, i-1)+at(x, i)+at(x, i+1)+at(x, i+2))/5; }
            side[k] = y;
        }
    }
};
const Wide& wide() { static const Wide w; return w; }
double at(const std::vector<double>& x, double s) { return x[size_t(index(s))]; }
}
Feet Room::decide(Car& a, bool ghost) {
    if (a.wrecked || a.finish || a.gone) { if (a.pilot) a.pilot->let_go(*this, a); return {0., 0., a.roofed ? 0. : .4}; }
    if (a.stop && a.stop->at == Stop::Work) return {0., 0., .65};
    if (a.exit_station || (a.stop && a.stop->station && a.s >= *a.stop->station-a.box_s-120)) return pit::dock(*this, a);
    if (a.direct && (!wall || *wall-a.last < 1) && !a.stop && !a.exit_station) { a.clutch = a.foot; a.starter = a.button; return *a.direct; }
    if (a.pilot) if (const auto hands = a.pilot->hold(*this, a)) return *hands;
    const Circuit& c = circuit(); Driver& me = *a.driver; const size_t i = size_t(index(a.s));
    // Agents and the camera model shift the car from the racing line.
    const double bend = a.preview ? a.visual_turn : a.turn; const int j = index(a.s+a.v*.10); const size_t k = size_t(j), next = size_t(index(j*STEP+8)); const double shift = a.external ? a.line : clip(bend*50, -.6, .6), side = clip(shift, -wide().side[0][k], wide().side[1][k]);
    Way w{0., c.line[k]+side, c.drift[k]}; if (side != shift) w.heading += (clip(shift, -wide().side[0][next], wide().side[1][next])-side)/8;
    w.goal = ghost ? (*me.limit(a.mode))[i]*std::sqrt(me.feel) : me.goal(a);
    w.goal *= (a.external ? a.easy : a.pace)*(1-.2*a.engine);
    if (!a.external) { if (a.preview) w.goal = seen_speed(a, w.goal, of(a.mode).effort); else if (a.turn) w.goal = std::min(w.goal, std::sqrt(15*of(a.mode).effort/std::max(.001, std::fabs(a.turn)))); }
    if (!a.caution.empty() && a.caution.count(c.section(a.s))) w.goal *= .93;
    w.goal = std::min(w.goal, a.coast);
    if (a.fuel <= 0) w.goal = 0.;
    if (a.stop) w = approach(a, w);
    w = share(a, w, ghost); const Feet out = me.drive(a, std::max(0., w.goal), w.target, w.heading); a.clutch = me.clutch; a.starter = me.starter; return out;
}
std::optional<Feet> Room::back_out(Car& a, double dt) {
    if (a.wrecked || a.finish || a.stop || a.fuel <= 0 || (a.pilot && (a.pilot->on || !a.pilot->wish.empty())) || (a.direct && (!wall || *wall-a.last < 1)) || a.coast < 1.) { a.back.reset(); return {}; }
    const Circuit& c = circuit(); const double half = at(c.half, a.s); const int side = a.y > 0 ? 1 : -1; const bool across = std::fabs(a.yaw) > .5, pinned = std::fabs(a.y) > half-.5 && side*a.yaw > .06; bool coming = false;
    if (a.back || std::fabs(a.y) > half) for (const auto& b : cars) if (b.get() != &a && !b->gone && b->v > 4) { const double gap = mod(a.s-b->s+LENGTH/2., LENGTH)-LENGTH/2.; coming = coming || (-10 < gap && gap < 40+5*b->v); }
    if (!a.back) {
        if (coming && std::fabs(a.y) > half && a.speed < 6 && a.held < 7) return Feet{0., 0., .6};       // look before driving back onto the road
        // Off the road any car that wants to go and does not is stuck, whichever way it points: a flat tyre or the rail holds it.
        const bool stuck = std::fabs(a.y) > half-.5 && a.gas > .05; a.jam = a.speed < .7 && t > 10 && (across || pinned || stuck) ? a.jam+dt*(across || pinned ? 1 : .4) : 0.;
        if (a.jam < 1.2) return {};
        // With the nose already toward the road there is no need to reverse. A wheel at full lock only ploughs the grass, so it pulls away with little.
        const bool away = !across && !pinned; a.back = Back{a.s, a.y, t, away ? Back::Pull : Back::Wait}; if (!away) a.say("Backing out · "+c.section(a.s));
    }
    Back& b = *a.back; const double moved = hypot(a.s-b.s, a.y-b.y);
    if (b.at == Back::Wait) {                                          // the tail swings into the road, so let the others pass first. After a long wait take a smaller gap
        if (coming && t-b.t < 25) return Feet{0., 0., .6};
        b = {a.s, a.y, t, Back::Reverse};
    }
    if (b.at == Back::Reverse) {                                       // keep the nose slightly toward the rail until the rear is on the tarmac. Straightening on the verge can leave the car pinned
        const double desired = side*std::min(.65, std::max(0., (std::fabs(a.y)-half+1.7)*.27)); const int timeout = std::fabs(b.y)-std::fabs(a.y) > 1. ? 18 : 9;       // a slow reverse can take longer on grass
        const bool done = (std::fabs(a.yaw) < .20 && std::fabs(a.y) < half-.8) || moved > 11 || (moved > 2.5 && a.y*(a.y-b.y) > 0 && std::fabs(a.y) > half+.5) || t-b.t > timeout;
        if (!done) { a.driver->gear = -1; const double speed = -a.raw.velocity[2]; return Feet{clip(1.6*(a.yaw-desired), -.5, .5), clip(.32-.16*speed, 0, .35), clip((speed-2.6)*.4, 0, .5)}; }
        b.at = Back::Go; b.t = t;
    }
    if ((a.speed > .7 && a.driver->gear == -1) || (coming && t-b.t < 12)) return Feet{0., 0., .7};       // stop first, and wait for a gap
    if (b.at == Back::Go) { b.at = Back::Pull; b.t = t; }
    const bool off = std::fabs(a.y) > half-1.;
    if (a.speed < (off ? 7 : 4) && t-b.t < (off ? 12 : 6)) { a.driver->gear = 1; return Feet{clip(-a.yaw-.025*a.y, -.18, .18), .35, 0.}; }       // pull away with a little lock before asking for the racing line
    a.back.reset(); a.jam = -3.; a.swing = clip(a.y, 1.5-half, half-1.5)-at(c.line, a.s); a.sway = a.pull = 0.; return {};
}
Way Room::share(Car& a, Way w, bool ghost) {
    const Circuit& c = circuit(); const std::vector<double>&line = c.line, &half_ = c.half; Driver& me = *a.driver; const std::vector<double>& top = *me.limit(a.mode); const size_t here = size_t(index(a.s)); double goal = w.goal; const double target = w.target;
    const bool queue = a.s < FORMATION; const double power_ = .55*me.skill.brakes(a.v), reach = std::max(70., a.v*a.v/(2*power_)+40);        // deceleration that leaves a reserve
    // Pass only where two cars fit side by side for long enough: `way` is the road left before the next real bend. At walking pace there is always room.
    const double way = me.runway(a.mode)[here], mind = me.worth(a); const bool clear = !queue && (way > std::max(50., (me.film ? WETMOVE.free : 1.3)*a.v) || a.v < .45*top[here]);
    const auto let = [&](const Car& b) { return t-b.giving < .5 && clear; };        // this car is being let past
    const auto fits = [&](const Car& b, double gap, double closing) { const double gain = std::max(closing, 1.+.5*a.v*std::max(0., mind/b.driver->worth(b)-1)); return 1-(gap+7)/gain*a.v/std::max(1., way); };       // share of the road that is left once a pass is complete, below 0 if it is not
    const double half = at(half_, a.s+a.v*.10), base = at(line, a.s+a.v*.10), mine = a.y-line[here];        // the line at this place, and how far this car is from it
    const auto tow = [&](const Car& b, double gap, double closing, bool slow) { return !slow && !queue && t-b.giving > .5 && a.v > 45 && way > LONG*a.v && 12+2.2*closing < gap && gap < 60 && (gap > 30 || std::fabs(b.y-a.y) < 1.8); };       // a long straight, and still far enough to pull out later
    const bool free_line = !a.external || (a.mode == Mode::Push && std::fabs(a.line) < .02); bool roadblock = false, overtake = false;
    struct Ahead { Car* b; double gap, closing, there; bool slow; }; struct Beside { Car* b; int side; double edge; }; std::vector<Ahead> ahead; std::vector<Beside> beside; const auto apart = [&](const Car& b) { return std::remainder(b.s-a.s, LENGTH); };
    for (const auto& p : cars) {
        Car& b = *p; if (&b == &a || b.gone) continue;
        const double gap = apart(b);
        // A faster car that has pulled out gets its place before it is alongside: the line would carry this car across the road meanwhile.
        if (!(-6.5-(std::fabs(b.y-a.y) > 1.8 && !queue ? std::max(0., b.v-a.v) : 0.) < gap && gap < reach)) continue;
        if (gap < 6.5 && !(queue && !b.wrecked) && !(gap < -3 && b.v < 6)) {        // beside: keep to this side, a car's width away
            // Both lines may lead the cars together before either driver can react.
            const int side = a.y > b.y ? 1 : -1; const double soon = b.y+clip(at(line, b.s+.8*b.v)-at(line, b.s), -1.5, 1.5), own = clip(at(line, a.s+.7*a.v)-base, -1.5, 1.5); beside.push_back({&b, side, std::max(side*b.y, side*soon)+2.5+std::max(0., -side*own)});
        }
        if (gap <= 0) continue;
        const double closing = std::max(0., a.v-b.v), when = std::min(gap/std::max(3., closing), 3.); const size_t k = size_t(index(b.s+b.v*when));
        // Both follow their lines, so compare distances from the line, now and where they will meet.
        const double now = b.y-at(line, b.s), there = clip(line[k]+now+b.v*std::sin(b.yaw+b.beta-at(c.drift, b.s))*std::min(when, 1.), 1.2-half_[k], half_[k]-1.2)-line[k]+base; const bool slow = b.wrecked || b.finish || b.turned > .6 || b.v < (queue ? 8. : .5*at(top, b.s));
        ahead.push_back({&b, gap, closing, there, slow}); roadblock |= slow && gap < 30+4.5*closing;
        if ((b.turned > .6 || b.back) && gap < 40+4*a.v) goal = std::min(goal, std::max(14., .75*a.v));      // a car across the road, or on its way back onto it: everyone in sight lifts, as under a yellow flag
    }
    std::stable_sort(ahead.begin(), ahead.end(), [](const Ahead& x, const Ahead& y) { return x.gap < y.gap; });
    if (!ahead.empty() && clear && free_line && a.mode != Mode::SlowDown) {
        overtake = true; double last = 0.;                             // a pass must reach the first gap in the train that is long enough to return to the line
        for (const Ahead& x : ahead) { if (x.gap > 45 || (last && x.gap-last > 22)) break; last = x.gap; overtake = overtake && (let(*x.b) || fits(*x.b, x.gap, x.closing) > 0); }
    }
    int n = 0; double chosen = target; const bool late = t-a.giving < 5 || way < 90;       // n: which of the places, -1 for none
    if (roadblock || overtake || std::any_of(beside.begin(), beside.end(), [&](const Beside& x) { return x.side*target < x.edge; })) {
        double places[18], penalty[18], worth[18]; bool free[18]; places[0] = target; for (int k = -8; k < 9; k++) places[k+9] = (half-1.5)*k/8;
        for (int k = 0; k < 18; k++) { const double p = places[k]; penalty[k] = .3*std::fabs(p-target)+.35*std::fabs(p-target-a.swing); worth[k] = goal-penalty[k]; free[k] = std::all_of(beside.begin(), beside.end(), [&](const Beside& x) { return x.side*p >= x.edge; }); }
        for (const Ahead& x : ahead) {
            const Car& b = *x.b; const double wide_ = x.slow || let(b) ? 2.9 : 2.45;
            if (tow(b, x.gap, x.closing, x.slow)) { for (int k = 0; k < 18; k++) worth[k] -= std::min(2., .8*std::fabs(places[k]-x.there)); continue; }       // stay in the hole that car makes in the air, and pull out late
            const double available = b.v+.3*std::max(0., x.gap-10-2.2*x.closing); const bool boxing = b.stop && b.stop->at == Stop::In && b.v < 25;       // it will turn right to its box: only the left is free
            for (int k = 0; k < 18; k++) if (std::fabs(places[k]-x.there) < wide_ || (boxing && places[k] > x.there)) worth[k] = std::min(worth[k], available-penalty[k]);
        }
        const int best = int(std::max_element(worth, worth+18)-worth); n = -1; for (int k = 0; k < 18; k++) if (free[k] && (n < 0 || worth[k] > worth[n])) n = k;
        if (n >= 0 && !beside.empty() && std::any_of(ahead.begin(), ahead.end(), [&](const Ahead& x) { return x.slow && x.gap < 25 && std::fabs(places[n]-x.there) < 2.45; })) { n = -1; goal = 0.; }       // the free side is blocked: wait for the car alongside
        for (const Beside& x : beside) {                               // the car behind gives way when both want the same place, or before a bend, but not next to a car that lets it by
            const Car& b = *x.b; const double d = apart(b); if (!(d > 0 && b.v > 3)) continue;
            if (!clear || t-a.giving < 5 || (fits(b, d, a.v-b.v) < -.15 && t-b.giving > .5) || n < 0 || (std::fabs(places[best]-places[n]) > .5 && !let(b))) goal = std::min(goal, std::max(b.v > 6 ? 6. : 0., b.v-(late ? 7. : 2.5)));
        }
        chosen = n < 0 ? a.y : places[n];
    }
    double want = chosen-target;
    // Before a bend the car behind gives way, also when each could still keep to its own line.
    for (const Beside& x : beside) if (apart(*x.b) > 0 && x.b->v > 12 && !clear) goal = std::min(goal, x.b->v-(late ? 7. : 2.5));
    // A clearly slower car lets the one behind it by where the pass can be finished: it keeps to its side and lifts. In a queue only every other car lifts, or nobody would gain on anybody.
    if (a.chased > 3 && !queue && free_line && (!a.owned || lets_by(a.mode)) && !roadblock) {
        const Car* f = nullptr; for (const auto& b : cars) if (b.get() != &a && !b->gone && !b->finish) { const double d = apart(*b); if (-std::max(18., .65*a.v) < d && d < 9 && (!f || d > apart(*f))) f = b.get(); }
        if (f && t-f->giving > .5 && f->driver->worth(*f) > 1.01*mind) {
            const int side = f->y > a.y ? -1 : 1; double most = std::max(std::max(std::min(2.8, half-1.5), std::min(side*f->y+2.9, half-1.5)), side*target); for (const Beside& x : beside) if (x.side == side) most = std::max(most, std::min(x.edge, half-1.5));
            const double over = side*most-target, lead = apart(*f);
            if (way > 7.5*(9-lead) || (t-a.giving < .3 && (clear || (lead > 0 && way > 25)))) {       // once begun it is finished, also where the line would lead back across the road; where the road ends, the car in front goes first
                const double own = top[here]; want = over; goal = std::min({goal, .85*own, std::max(.55*own, f->v-8.)}); if (!ghost) a.giving = t;
            }
        }
    }
    if (roadblock && a.v < 20) {                                       // one at a time through the gap: the car behind waits
        double block = HUGE_VAL; for (const Ahead& x : ahead) if (x.slow) block = std::min(block, x.gap);
        for (const Ahead& x : ahead) if (x.gap < std::min(12., block) && x.b->v > .7 && !x.b->wrecked) goal = std::min(goal, std::max(0., (x.gap-7.5)*.8));
    }
    if (std::fabs(want) < .02) want = 0.;
    for (const Ahead& x : ahead) {
        // A car on its way out of its box stays in the lane, not on the line, and the road is too narrow there for two: nobody passes it while it moves.
        if (x.b->exit_station && x.b->v > 1) goal = std::min(goal, x.b->v+.4*std::max(0., x.gap-9));
        const Car& b = *x.b; const double gap = x.gap, off = gap > 12 ? mine-b.y+at(line, b.s) : a.y-b.y, beyond = (x.slow ? 2.7 : 2.45)-((off > 0) == (target+want > x.there) ? std::min(std::fabs(off), std::fabs(target+want-x.there)) : 0.);       // metres across still missing
        if (beyond <= 0) {
            if (x.slow) goal = std::min(goal, std::max(b.v+20., 14.));
            // The bend comes before the pass is done. Fall back in good time, not when the cars already overlap.
            else if (!clear && !queue && b.v > 12) goal = std::min(goal, b.v-2.5+std::sqrt(power_*std::max(0., gap-7)));
            continue;
        }
        const double stand = x.slow ? 8+2.2*beyond : 7;                // room to steer round: there is no reverse gear
        double most = std::sqrt(b.v*b.v*power_/std::max(power_, clip(-b.ax, 0, 12)-1)+2*power_*std::max(0., gap-stand));       // a car that brakes hard ahead stops in less road than this car would take
        // Keep a gap in time, so a field that brakes for a bend does not bunch up.
        if (!x.slow && gap < 70) most = std::min(most, std::max(0., b.v+(gap-7-(clear ? .12 : .22)*a.v)*.6-.25*x.closing));
        // On a long straight nobody lifts behind a car that is flat out as well: stay on the throttle, draw up and pull out.
        if (!x.slow && !queue && a.v > 45 && way > LONG*a.v && gap > 9+1.6*x.closing && b.ax > -3) most = std::max(most, b.v+4);
        const double near = beyond > .5 ? 5+2.4*(beyond-.25)-.4*std::max(0., a.held-1) : 0.;       // the bodies are 2 m wide: 2.2 m to the side is past it
        if (x.slow && n > 0 && gap > near) most = std::max(most, std::min(3., .8*(gap-near+.4)));       // creep round it, while there is room to turn
        goal = std::min(goal, most);                                   // the nearest obstacle decides, whatever the others allow
    }
    // Move across smoothly: the sideways speed builds up and dies away, as a car's does.
    const double dt = TICK*(ghost ? 2 : 1); double fast = std::min(2.5, .3+.1*a.v);       // forecasts take double steps
    if (a.coast < ROLLING*.8) { want = std::copysign(half-1.5, a.y)-target; fast *= .4; }       // a car without a driver draws aside, on its own side
    const bool wet = me.film && !roadblock; if (wet) fast = std::min(fast, WETMOVE.fast);
    const double edge = std::max(std::fabs(target), half-clip(1.3+.014*a.v, 1.5, 2.0)); double least = 0., greatest = 0.;       // keep further from the grass at speed
    for (const double x : {.6, 1.2, 1.8}) { const double d = at(line, a.s+a.v*x)-base, l = std::copysign(std::max(0., std::fabs(d)-.55*fast*(x-.5)), d); least = std::min(least, l); greatest = std::max(greatest, l); }       // the line may lead towards the edge sooner than the driver can steer back
    want = clip(want, -edge-target-least, edge-target-greatest)-a.swing;
    // Nobody swerves with tyres that are busy braking or cornering, unless the road is blocked.
    const double busy = std::min(1., hypot(a.ax, a.ay)/me.skill.corner(a.v)); double push = roadblock || a.v < 15 ? 3.5 : (me.film ? WETMOVE.push : 3.5)*std::max(.25, std::sqrt(1-busy*busy));
    if (wet) {                                                         // a move that cannot be stopped in time ends on the verge: no faster than the tyres can end it, and ending it comes first
        fast = std::min(fast, WETMOVE.fast); fast = std::min(fast, std::sqrt(1.4*push*std::fabs(want)));
        if (a.sway*(clip(1.4*want, -fast, fast)-a.sway) < 0) push = std::max(push, WETSTOP);
    }
    const double ease = (wet ? WETMOVE.ease : EASE[1])*dt; a.pull += clip(clip(EASE[0]*(clip(1.4*want, -fast, fast)-a.sway), -push, push)-a.pull, -ease, ease); a.sway += a.pull*dt; a.swing += a.sway*dt;
    me.bow = clip(a.pull/power(std::max(6., a.v), 2), -.01, .01);      // the move across bends the path as well
    return {goal*(1-std::min(.14, 7*std::fabs(a.swing*at(c.arc, a.s+a.v*.6)))), target+a.swing, w.heading+clip(a.sway/std::max(6., a.v), -.15, .15)};
}

// ---------- the driver with a camera ----------
void look_ahead(Car& a, double clock, double dt) {        // full influence to the predicted point, then taper over another 26 m. It also ends at low speeds, when the view is no longer current
    if (!a.preview) return;
    const double fresh = std::max(0., std::min({1., 2-std::fabs(a.s-a.preview->s)/LOOKAHEAD, 2-(clock-a.preview->clock)/HORIZON}));
    // Smooth the line input over 150 ms instead of snapping on each frame, and the weighted signal, so that a new observation cannot revive one that has ended.
    a.visual_turn += (a.turn*fresh-a.visual_turn)*std::min(1., dt/.15); const double limit = .010*fresh; a.visual_turn = std::max(-limit, std::min(limit, a.visual_turn));
    if (a.forecast_time && clock-*a.forecast_time > HORIZON) a.pace = std::min(1., a.pace+dt);
}
double seen_speed(const Car& a, double goal, double effort) {
    const double k = std::fabs(a.visual_turn); if (k < 1e-6) return goal;
    // Braking room until the observed bend. One noisy prediction can only make the driver lift or brake moderately; what watches the road and the others can still brake fully.
    const Skill& s = a.driver->skill; const double side = s.corner(a.v)*effort*a.driver->feel, far = std::max(0., LOOKAHEAD-std::fabs(a.s-a.preview->s)), slow = s.brakes(a.v)*.35;
    return std::min(goal, std::max(std::sqrt(side/k+2*far*slow), a.v-slow*.25));
}
namespace {
std::shared_ptr<Room> private_room(const Room& r, const std::vector<const Car*>& keep) {        // the same cars in a world of their own
    auto g = std::make_shared<Room>(); g->wire = r.wire.copy(); g->solo = r.solo; g->alone = r.alone; g->weather = r.weather; g->air = r.air; g->state = r.state; g->t = r.t; g->last = r.last; g->wall = r.wall; g->laps = r.laps;
    for (const auto& c : r.cars) { if (c->gone) continue; if (std::find(keep.begin(), keep.end(), c.get()) == keep.end()) { g->wire.remove(c->car); continue; } g->cars.push_back(c->twin()); }
    return g;
}
std::pair<double, double> forecast(const Room& base, size_t who, double pace) {        // seconds until contact or leaving the road, up to the horizon, and the distance covered
    std::vector<const Car*> all; for (const auto& c : base.cars) all.push_back(c.get()); const auto g = private_room(base, all); Car& me = *g->cars[who]; me.pace = pace; const double start = me.s, dt = .05; double t = 0.; std::vector<double> rows(512*7);
    while (t < HORIZON-1e-9) {
        for (const auto& c : g->cars) { const Feet f = g->decide(*c, true); g->wire.input(c->car, f.wheel, f.gas, f.brake, c->driver->gear, c->depths); }
        g->wire.step(dt); t += dt; for (const auto& c : g->cars) c->refresh(g->wire);
        const int n = world_events(g->wire.world.get(), rows.data(), 512); bool hit = false; for (int k = 0; k < n; k++) { const double* e = &rows[size_t(7*k)]; hit = hit || ((e[0] == me.car || e[1] == me.car) && e[2] > .4); }
        if (hit || (me.offroad >= 2 && !base.cars[who]->offroad)) return {t, me.s-start};
    }
    return {HORIZON, me.s-start};
}
}
std::function<double()> Room::pace(Car& a) const {
    if (a.external || a.finish || a.wrecked || a.pause || a.stop || state != "racing") return [] { return 1.; };
    std::vector<std::pair<double, const Car*>> near;                   // is anyone about to share this piece of road?
    for (const auto& b : cars) if (b.get() != &a && !b->gone) { const double d = std::remainder(b->s-a.s, LENGTH); if (-9 < d && d < 9+std::max(0., a.v-b->v)*HORIZON+3) near.emplace_back(std::fabs(d), b.get()); }
    if (near.empty()) return [] { return 1.; };
    std::stable_sort(near.begin(), near.end(), [](const auto& x, const auto& y) { return x.first < y.first; }); std::vector<const Car*> keep{&a}; for (size_t i = 0; i < near.size() && i < 2; i++) keep.push_back(near[i].second);
    const auto base = private_room(*this, keep); size_t who = 0; for (const auto& c : cars) { if (c.get() == &a) break; who += !c->gone && std::find(keep.begin(), keep.end(), c.get()) != keep.end(); }
    for (const auto& c : base->cars) if (c->stop && c->stop->at != Stop::Work) c->stop.reset();
    return [base, who] {
        auto best = forecast(*base, who, 1.); if (best.first >= HORIZON) return 1.;
        double choice = 1.; for (const double pace : {.87, .68, .42, .12}) { const auto found = forecast(*base, who, pace); if (found > best) { best = found; choice = pace; } if (best.first >= HORIZON) break; }
        return choice;
    };
}
}
