#include "driver.hpp"
#include <map>
#include <mutex>

namespace game {
const ModeRow MODES[6] = {{"Balanced", 82, .92, .022}, {"Push", 92, .98, .035}, {"Save fuel", 70, .80, .013}, {"Slow down", 47, .60, .005}, {"Protect tyres", 71, .78, .013}, {"Drift", 75, .80, .02}};
std::optional<Mode> mode_of(std::string_view name) { for (int i = 0; i < 6; i++) if (name == MODES[i].name) return Mode(i); return {}; }

namespace {
constexpr double FLOAT = .30;                                          // share of the dry grip that a plan keeps in standing water
constexpr double BRAKE[2] = {.40, .65};                                // share of the learned braking that a plan uses: fixed, and with the effort
constexpr double TRAIL = 2;                                            // power of the braking given up where the bend already takes grip: the rear is light then. Each car's own share is learned
constexpr double TILT = .20;                                           // share of the banking's help that a driver trusts: the concrete is rough and the lane ends in a lip
constexpr double SLAB[2] = {Circuit::lip+.9, Circuit::lip-.9};         // metres from the low edge at which a car is in the concrete lane, all but the outer shoulders of its tyres
struct { double from, gas, spin, lost, big, fade, foot; } constexpr CATCH{.0424, .206, .063, 1., .34, .2, .449};     // rad of slide, throttle, wheel spin allowed, rad at which the spin cannot be saved, rad from which the slide is let out slowly, how fast, rad/s, most throttle then
// What the hands do on a dry and on a wet road. In the wet they go back to the line gently, add little lock to a slide and let the wheel run: it finds the way by itself.
struct Hands { double hold[2], turning, along, turn, more, light, notice, loose, answer; };
constexpr Hands HANDS[2] = {{{1.1, 3.1}, .16, 1.1, .177, -.022, 9., .12, .5, .12}, {{.8, 2.4}, .16, 1.1, .177, -.022, .8, .12, .5, .2}};
//      1/s for the way to the line and for the course; s of steering against the turning and share along the slide, and what a big slide adds to both;
//      lock past the self-steering, in front slip at the limit; rad of felt slide at which the driver knows that this is one, and how far the hands then let the wheel go; s in which the car follows the wheel
constexpr double COAST = .2;                                           // throttle that about cancels the drag of the engine in a bend
constexpr double DARE[2] = {.08, .03};                                 // the most speed by which a driver overlooks what a bend allows, on a dry and on a wet road. More than 0.08 costs cars: the rails are 3 m away
constexpr double FAST = 38., NOTICE[2] = {.955, .975};                 // m/s; share of the usual hold of the front and the rear tyres at which a driver feels that something is missing: the front varies more from bend to bend
constexpr double ROOM_IN = 2.6;                                        // metres to the inner edge that a slide needs to start
constexpr double LATE = .3;                                            // s to look back in the plan per metre more: a car that is wide is still in the bend
constexpr double MORE = 3.;                                            // more lock for a car that turns less than it could, wide of the line
constexpr double RUN[2] = {.35, .09};                                  // metres wide of the line in a bend at which the driver lifts, and the share of speed taken off per metre more
constexpr double PLAN = .96;                                           // share of the learned grip that a plan for a dry road uses in Push at most. With .99 a car in five was lost, with .93 the laps were 4 s slower
constexpr double TRIM = .012;                                          // rad of steering learned per second and metre beside the line
constexpr double STRAIGHT = 2.5;                                       // m/s2: only where the road asks for less than this does the car show whether it runs straight
constexpr double PREVIEW = .12;                                        // s that the hands are ahead of the road
constexpr double SHARED = .68;                                         // two cars do not fit side by side where a plan uses more than this share of what it uses in its hardest bends
double DRIFT = .359;                                                   // body slip of a held drift, radians
struct { double near, shed, grip, across, along, turn, wheel, ahead, bite, lock, gas, pace, lack, again, spin, foot, out, enter, kick, see, open, lean, swing, settle, lead, fast, dab; } constexpr SLIDE{
    1.2, 3, .605,                                                      // m on the wrong side of the line, m/s2 lost on the way to a tighter bend, share of the cornering grip that a slide uses
    .222, 11.2, 1.32, .121, .0704, .154, .39,                          // path offset, course, body slip, yaw rate, basic front slip, its limits into and out of the bend
    .858, .114, 3.16, 2.89, 1.87, .259, .482,                          // throttle: basic, too slow, too straight, tyres that grip again, wheel spin to aim at and its weight, too wide
    .95, .0528, .537, .00771, 1.05, .485, 14.1, .0441, 1.19, 2.78};    // entry speed, flick, look ahead s, full angle from this curvature on, line, how fast the angle changes, rad/s, how gently it settles, 1/s, look-ahead for the slow hands, s, share of slide speed that is too fast, brake for it
struct { double tight, bend, length, gain, time, back, light; } constexpr ROOM{.0085, .006, 28., 1.2, 1.4, .006, .85};     // curvature to start at and to stay in, metres, speed gained, seconds before a bend the other way, load on a crest
constexpr double FOOT[3] = {.7, .07, 14.};                             // pedal strokes per second while the rear wheels grip, the slip that is felt as spinning, and how fast the foot comes back for it
constexpr double DARING = .04;                                         // so much more of the grip when the strategist orders Push
constexpr double KNOW = .35;                                           // how far the driver counts on the own idea of the car between the late senses
constexpr double TURNING = 1.28;                                       // front times rear arm over the square of the radius of gyration
struct Late { double react, slow, stress, least; };                    // s to feel a slide; more for less talent (per .1) and with full stress
constexpr Late HUMAN_LATE[2] = {{.16, .03, .06, .12}, {.12, .01, .02, .1}};       // on a wet road the driver waits for the slide: what is expected is answered sooner
struct { double expect, lead, hands, fling, rack, down[2], up[2], care, calm, swing, faith; } constexpr HUMAN{
    .07, 1.,                                                           // s to feel a slide that the driver started; share of the delay that knowing the car makes up
    700., 1400., .1185/.0085,                                          // deg/s at the steering wheel, the same where it spins by itself in a drift, and turns of it per turn of the front wheels
    {5., 9.}, {9., 12.},                                               // full pedal strokes per second, throttle and brake: pressing and releasing
    .72, 45., 2.49, 0.};                                               // share of the dry effort that is used on a wet road; m/s from which the hands get gentler; in a drift: share of the change of the yaw rate that the driver counts on; how far the idea of the grip strays, as a multiple of a mode's error
constexpr double DEAF = .5, TRY = 6., REST = 4., STARTED = 600.;       // s until a driver has noticed that the engine is silent, s on the starter button and s between two tries, and rpm at which he lets go (estimates)

double interpolate(const Pairs& p, double x) {                         // on the few measured points of a driving trial
    for (size_t i = 0; i < p.size(); i++) if (x < p[i].first) return i == 0 ? p[0].second : p[i-1].second+(p[i].second-p[i-1].second)/(p[i].first-p[i-1].first)*(x-p[i-1].first);
    return p.back().second;
}
double interpolate_square(const Pairs& p, double x) {
    double last = 0.;
    for (size_t i = 0; i < p.size(); i++) { const double right = p[i].first*p[i].first; if (x < right) return i == 0 ? p[0].second : p[i-1].second+(p[i].second-p[i-1].second)/(right-last)*(x-last); last = right; }
    return p.back().second;
}
int above(const double* x, int n, double v) { return int(std::upper_bound(x, x+n, v)-x); }       // bisect
double shared(const std::array<double, 6>& row, double v) {
    if (v <= PACES[0]) return row[0];
    if (v >= PACES[5]) return row[5];
    const size_t j = size_t(above(PACES, 6, v)-1); return row[j]+(row[j+1]-row[j])*(v-PACES[j])/(PACES[j+1]-PACES[j]);
}
double sign(double x) { return std::copysign(1., x); }
}

void Sensors::read(const State& o) {
    s = o.s[0]; y = o.y[0]; yaw = o.yaw[0]; v = std::max(0., o.velocity[2]); side = -o.velocity[0]; ahead = o.velocity[2]; speed = hypot(o.velocity[0], o.velocity[2]);
    rate = -o.angular_velocity[1]; ax = o.acceleration[2]; ay = -o.acceleration[0]; steering = o.steering[0]; rpm = o.rpm[0]; gear = int(o.gear[0]);
    for (size_t i = 0; i < 4; i++) { slips[i] = o.slip_ratio[i]; angles[i] = o.slip_angle[i]; loads[i] = o.load[i]; temps[i] = o.tread_temp[i]; }
    beta = std::atan2(side, std::max(v, 3.));
}
double Skill::corner(double v) const { return std::max(.6, damp*lean*interpolate_square(lat, v*v)); }
double Skill::brakes(double v) const { return std::max(.5, damp*interpolate(stop, v)); }
double Skill::extra(double v) const { return interpolate(under, v); }
double Skill::pull(double v) const { return interpolate(go, v); }
double Skill::left(double depth, double v) const {
    if (depth <= 0 || wet.empty()) return 1.;
    int i = above(DEPTHS, 8, depth)-1; const double f = i >= 7 ? 0. : (depth-DEPTHS[i])/(DEPTHS[i+1]-DEPTHS[i]); i = std::min(i, 7); const int k = std::min(i+1, 7);
    const size_t j = size_t(std::min(std::max(above(PACES, 6, v)-1, 0), 4)); const double g = std::min(1., std::max(0., (v-PACES[j])/(PACES[j+1]-PACES[j]))); const auto &a = wet[size_t(i)], &b = wet[size_t(k)];
    return (a[j]+(a[j+1]-a[j])*g)*(1-f)+(b[j]+(b[j+1]-b[j])*g)*f;
}
double Skill::spare(double ay, double v, double curve, double goal, double trust) const {      // and somewhat more when the car is too fast for the bend
    const double used = std::max(std::fabs(ay), v*v*std::fabs(curve))/(corner(v)*trust); return std::max(std::sqrt(std::max(.03, 1-power(std::min(1., used), 2))), clip(.2+4*(v/std::max(goal, 1.)-1.02), .2, .75));
}
double Skill::press(double slow) const {
    if (!(slow > 0)) return 0.;
    for (size_t i = 0; i < bite.size(); i++) if (slow < bite[i].second) return i == 0 ? bite[0].first : bite[i-1].first+(bite[i].first-bite[i-1].first)/(bite[i].second-bite[i-1].second)*(slow-bite[i-1].second);
    return bite.back().first;
}

// ---------- planning ----------
double tilt(int i, double y, double grip) {
    const Circuit& c = circuit(); const size_t n = size_t(i); const double b = c.crossfall[n], where = c.half[n]+sign(b)*y;
    if (b == 0. || c.arc[n]*b > 0 || !(SLAB[0] < where && where < SLAB[1]+c.lane[n])) return 1.;
    const double t = std::fabs(b); return 1+TILT*((grip+t)/std::max(.3, 1-grip*t)/std::max(.1, grip)-1);
}
Film film(const Wet& wet, const Path& depths) {        // from the depths under both wheels at a few places beside the line. A car feels the water over some metres, and the worst of it most
    const size_t n = depths[0][0].size(); auto out = std::make_shared<std::vector<std::array<double, 6>>>(n/2);
    std::vector<double> g(n);
    for (size_t j = 0; j < 6; j++) {
        double row[8]; for (size_t d = 0; d < 8; d++) row[d] = wet[d][j];
        for (size_t i = 0; i < n; i++) {
            double m[3]; for (size_t o = 0; o < 3; o++) m[o] = (interp(depths[o][0][i], DEPTHS, row, 8)+interp(depths[o][1][i], DEPTHS, row, 8))/2;
            g[i] = .4*((m[0]+m[1]+m[2])/3)+.6*std::min({m[0], m[1], m[2]});
        }
        for (size_t i = 0; i < n; i += 2) {
            double all = 0., least = HUGE_VAL; for (int k = 4; k >= -4; k--) { const double v = g[size_t((int(i)+k+int(n))%int(n))]; all += v; least = std::min(least, v); }
            (*out)[i/2][j] = .55*(all/9)+.45*least;
        }
    }
    return out;
}
Plan flood(const Skill& s, double effort, double top, const Film& wet) {        // less grip in each bend, longer braking, and no faster than the tyres still touch the road
    const Circuit& c = circuit(); const int n = STATIONS; auto out = std::make_shared<std::vector<double>>(size_t(n)); std::vector<double>& limit = *out; std::vector<double> lean(static_cast<size_t>(n));
    double squares[8], holds[8]; const int m = int(std::min<size_t>(8, s.lat.size())); for (int i = 0; i < m; i++) { squares[i] = s.lat[size_t(i)].first*s.lat[size_t(i)].first; holds[i] = s.lat[size_t(i)].second; }
    for (int i = 0; i < n; i++) {
        const size_t e = size_t(i); const auto& row = (*wet)[e]; lean[e] = tilt(i, c.line[e], std::max(.2, s.corner(20.)/G*row[2])); const double k = std::max(std::fabs(c.arc[e]), 1e-4); double v = 45.;
        for (int r = 0; r < 9; r++) {
            const double w = clip(v, PACES[0], PACES[5]); const size_t j = size_t(std::min(std::max(above(PACES, 6, w)-1, 0), 4)); const double g = row[j]+(row[j+1]-row[j])*(w-PACES[j])/(PACES[j+1]-PACES[j]);
            v = std::min(.5*v+.5*std::sqrt(effort*g*interp(v*v, squares, holds, m)*clip(1+v*v*c.crest[e]/G, .45, 1.25)*lean[e]/k), 140.);
        }
        double most = 200.;                                            // below this share of the grip the tyres float
        for (size_t j = 5; j-- > 0;) if (row[j+1] < FLOAT) most = PACES[j]+(PACES[j+1]-PACES[j])*clip((row[j]-FLOAT)/std::max(1e-6, row[j]-row[j+1]), 0, 1);
        limit[e] = clip(std::min(std::min(v, most), c.fly[e]), 7., top);
    }
    for (int r = 2*n-1; r >= 0; r--) {
        const size_t i = size_t(r%n); const double b = limit[(i+1)%size_t(n)], v = std::min(limit[i], b+4);
        if (v <= b) { limit[i] = v; continue; }
        const double g = shared((*wet)[i], b), used = std::min(1., b*b*std::fabs(c.arc[i])/(effort*g*s.corner(b)*lean[i]));
        const double slow = std::max(.6, s.brakes(b)*g*(.5+.3*effort)*(1-s.trail*power(used, TRAIL))*std::sqrt(1-.92*used*used)*clip(1+b*b*c.crest[i]/G, .45, 1.15)+G*c.slope[i]);
        limit[i] = std::min(v, std::sqrt(b*b+2*slow*STEP));
    }
    return out;
}
Plan dry_plan(const Skill& from, double effort, double top) {          // fastest speed at each station that the learned grip allows, with later braking already included
    using Key = std::tuple<Pairs, Pairs, double, double, double, double>; static std::mutex lock; static std::map<Key, Plan> done;
    const Key key{from.lat, from.stop, from.trail, from.damp, effort, top};
    { std::lock_guard hold(lock); if (auto f = done.find(key); f != done.end()) return f->second; }
    Skill s; s.lat = from.lat; s.stop = from.stop; s.trail = from.trail; s.damp = from.damp;
    const Circuit& c = circuit(); const int n = STATIONS; auto out = std::make_shared<std::vector<double>>(size_t(n)); std::vector<double>& limit = *out; std::vector<double> lean(static_cast<size_t>(n));
    for (int i = 0; i < n; i++) {
        const size_t e = size_t(i); lean[e] = tilt(i, c.line[e], s.corner(20.)/G); const double k = std::max(std::fabs(c.arc[e]), 1e-4)/lean[e]; double v = std::min(100., std::sqrt(effort*s.corner(30.)/k));     // near the answer from the start, so that five rounds are enough
        for (int r = 0; r < 5; r++) v = v < 140 ? .5*v+.5*std::sqrt(effort*s.corner(v)*clip(1+v*v*c.crest[e]/G, .45, 1.25)/k) : 100.;
        limit[e] = clip(std::min(v, c.fly[e]), 7., top);
    }
    for (int r = 2*n-1; r >= 0; r--) {
        const size_t i = size_t(r%n); const double b = limit[(i+1)%size_t(n)], v = std::min(limit[i], b+4), used = std::min(1., b*b*std::fabs(c.arc[i])/(effort*s.corner(b)*lean[i]));
        const double slow = std::max(1.5, s.brakes(b)*(BRAKE[0]+BRAKE[1]*effort)*(1-s.trail*power(used, TRAIL))*std::sqrt(1-.92*used*used)*clip(1+b*b*c.crest[i]/G, .45, 1.15)+G*c.slope[i]);
        limit[i] = std::min(v, std::sqrt(b*b+2*slow*STEP));
    }
    std::lock_guard hold(lock); if (done.size() >= 96) done.clear(); done[key] = out; return out;
}

// ---------- control ----------
double steer(const Sensors& car, double curve, double ahead, double target, double heading, const Skill& skill, double feel, const double* extra) {
    // Path curvature ahead, position and heading feedback within the car's grip, and countersteer in a slide.
    (void)curve; const double v = std::max(car.speed, 4.), course = car.yaw+car.beta-heading;
    // Rejoin at an angle of 25 degrees at most. This matters at low speed: without it a car leaves one rail and crosses the road into the other.
    // Nor does it take more than half of the grip that a wet road leaves.
    const double most = v > 15 ? std::min(6.5, .5*skill.corner(v)) : 6.5; const Hands& h = HANDS[skill.wetroad]; const double side = clip(h.hold[1]*v*(clip(h.hold[0]*(target-car.y)/v, -.42, .42)-std::sin(course)), -most, most);
    // Less trust in the grip means less speed. It never keeps the hands from turning while the front tyres still answer.
    feel = std::max(feel, std::min(1., 1.35-std::fabs(car.angles[0]+car.angles[1])/2/skill.peak));
    const double grip = skill.corner(v)*feel*1.04, want = clip(v*v*ahead+side, -grip, grip), k = want/(v*v);
    // The rear needs some slip in a corner. Beyond that the car is sliding.
    const double natural = 1.17*k-skill.rear*want/grip, slide = car.beta-clip(car.beta, natural-.05, natural+.05);
    const double big = clip(std::fabs(slide)/CATCH.from-1, 0, 1);      // a real slide: more countersteer, and more against the turning
    return clip(WHEELBASE*k+(extra ? *extra : skill.extra(v))*want*(1-big)-car.calm*(h.turning+h.turn*big)*(car.rate-v*k)+car.calm*(h.along+h.more*big)*slide, -.7, .7);
}
Body body() { return {SLIDE.see, SLIDE.kick, HUMAN_LATE[0].react, HUMAN.hands, HUMAN.rack, std::max(HUMAN.down[0], HUMAN.down[1])}; }
double& held_drift() { return DRIFT; }
double slide_speed(double curve, const Skill& skill) {                 // speed at which a held drift follows a bend of this curvature
    const double k = std::max(std::fabs(curve), 1e-3); double v = std::sqrt(8/k);
    for (int i = 0; i < 4; i++) v = std::sqrt(SLIDE.grip*skill.corner(v)/k);
    return v;
}
double lean_to(double curve) { return -DRIFT*clip(curve/SLIDE.open, -1, 1); }      // body slip wanted for a bend ahead: the nose points into the bend, and swings through zero between a left and a right
Feet hold(const Sensors& car, const Sensors& free, double curve, double target, double heading, const Skill& skill, double want, double change) {
    // Hold body slip `want`, which changes by `change` rad/s, through a bend, as a person does it. The front wheels point along the slide and set the yaw rate.
    // The throttle sets how fast the rear wheels spin: more spin gives more slide and less side grip.
    const auto& p = SLIDE; const double v = std::max(car.speed, 4.), turn = -sign(want), far = std::min(1., std::fabs(want)/DRIFT), course = car.yaw+car.beta-heading;
    const double path = v*curve+clip(p.across*(target-car.y)/v-p.along*course, -.5, .5);       // yaw rate of the path
    const double soon = car.beta+p.lead*(v*curve-car.rate);            // body slip by the time the hands have moved
    const double rate = path-change-p.turn*(want+p.lead*change-soon);
    // Beyond their peak the front tyres pull less, so there is no use in more lock into the bend.
    // The caster turns the wheel along the slide by itself, at once. Only what the hands add to that comes late.
    const double delta = free.beta+1.62*free.rate/v+turn*clip(p.ahead*far+turn*p.wheel*(rate-car.rate), -p.lock, p.bite);
    const double lack = turn*(car.beta-want);                          // positive when the car is too straight
    const double spin = (car.slips[2]+car.slips[3])/2;
    const double slack = clip(1-lack/std::max(.1, std::fabs(want)), 0, 1);     // 0 while the car still has to break loose: then speed must not lift the foot
    double gas = p.gas*(.4+.6*far)+slack*p.pace*(slide_speed(curve, skill)-v)+p.lack*lack-p.foot*(spin-p.spin*far)-p.out*clip(turn*(target-car.y), 0, 6);
    if (std::fabs(want) > .1) gas += p.again*clip(2*lack/std::fabs(want)-1, 0, 1.5)*clip((slide_speed(curve, skill)*1.25-v)/2, 0, 1);      // power over once more
    // Too fast to slide on this radius: a short brake turns the car in and brings the speed down, then power again.
    const double over = v/slide_speed(curve, skill)-p.fast; gas *= clip(1-over/.12, 0, 1);
    // The tail comes round faster than wanted: off the throttle before the angle is there.
    gas *= clip(1-(turn*-(car.beta+.25*(v*curve-car.rate))-std::fabs(want)-.06)/.16, 0, 1);
    return {clip(delta, -.75, .75), clip(gas, 0, 1), skill.press(clip(over*p.dab, 0, .5)*11)*clip(1.4-2*std::fabs(car.beta)/DRIFT, 0, 1)};
}
double swing_to(double& angle, double want, double dt) { const double change = clip(SLIDE.settle*(want-angle), -SLIDE.swing, SLIDE.swing); angle += change*dt; return change; }
std::vector<char> slide_rooms(Skill skill) {        // the bend must be tight and long enough, and the road after it must forgive the speed and the angle a slide ends with
    const Circuit& c = circuit(); const int n = STATIONS; std::vector<char> out(size_t(n), 0); skill.lean = 1.; auto arc = [&](int i) { return c.arc[size_t(i%n)]; };
    for (int i = 0; i < n; i++) {
        const double k = arc(i); if (std::fabs(k) < ROOM.tight) continue;
        const double turn = sign(k); int end = 0; while (end < 60 && turn*arc(i+end) > ROOM.bend) end++;
        double v = HUGE_VAL; for (int j = 0; j < std::max(1, end); j++) v = std::min(v, slide_speed(arc(i+j), skill));
        v *= ROOM.gain; const int after = int(round(v*ROOM.time/STEP)); double light = HUGE_VAL; bool clear = true;
        for (int j = 0; j < end+after; j++) light = std::min(light, 1+v*v*c.crest[size_t((i+j)%n)]/G);
        for (int j = end; j < end+after; j++) clear &= turn*arc(i+j) > -ROOM.back;
        out[size_t(i)] = end*STEP >= ROOM.length && light > ROOM.light && clear;
    }
    return out;
}
double judgement(int64_t station, int64_t seed) {
    struct Kept { int64_t station = INT64_MIN, seed = 0; double value = 0.; }; thread_local Kept kept[256];
    Kept& k = kept[(uint64_t(station)*31+uint64_t(seed))&255];
    if (k.station != station || k.seed != seed) k = {station, seed, Random::of(station*7919+seed).gauss(0, 1)};
    return k.value;
}

Driver::Driver(const Skill& s, double t, double r, double from) : skill(s), talent(t), rain(r), seed(from) {}
double Driver::worth(const Sensors& car) const { return std::sqrt(std::min(of(car.mode).effort, of(Mode::Balanced).effort)*feel)*(.55+.45*talent)*care(); }
double Driver::care() const { return 1-.5*clip((hurt-.1)/.9, 0, 1); }
const Plan& Driver::limit(Mode m) { Plan& p = plans[size_t(m)]; if (!p) p = think(m, film); return p; }
const std::vector<double>& Driver::runway(Mode m) {        // up to the next bend that needs a good part of the grip
    const Plan top = limit(m); auto& way = ways[size_t(m)];
    if (way.first != top) {
        const Circuit& c = circuit(); const size_t n = top->size(); std::vector<double> use(n), squares, holds; for (const auto& [a, b] : skill.lat) { squares.push_back(a*a); holds.push_back(b); }
        for (size_t i = 0; i < n; i++) { const double v = (*top)[i]; use[i] = std::fabs(c.arc[i])*v*v/interp(v*v, squares.data(), holds.data(), int(holds.size())); }
        std::vector<double> sorted = use; std::sort(sorted.begin(), sorted.end());
        const double at = double(n-1)*.96, t = at-std::floor(at), a = sorted[size_t(at)], b = sorted[size_t(at)+1], limit = SHARED*(t >= .5 ? b-(b-a)*(1-t) : a+(b-a)*t);
        auto out = std::make_shared<std::vector<double>>(n); long next = -1;
        for (size_t i = 2*n; i-- > 0;) { if (use[i%n] > limit) next = long(i); if (i < n) (*out)[i] = double((next-long(i))*STEP); }
        way = {top, out};
    }
    return *way.second;
}
Plan Driver::think(Mode m, const Film& wet) const {
    double effort = m == Mode::Drift && !wet ? SLIDE.grip*power(SLIDE.enter, 2)*.92 : of(m).effort*(wet ? .93 : PLAN); const double top = of(m).top;
    if (!wet || level < .05) effort *= 1-.16*rain;                     // rain tyres overheat on a dry road and lose their grip lap by lap
    if (!wet) return dry_plan(skill, effort, top);
    Skill s = skill; s.damp = s.lean = 1.; return flood(s, effort*(HUMAN.care+(m == Mode::Push && ordered ? DARING : 0.)), top, wet);
}
Driver::Expected Driver::expect(double water, double falls, const Spec& spec, const Joints& joints, const Air* air, bool wet_tyres, bool patient) const {
    Expected e{{}, tried, water, {}, {}}; Driver d(skill, talent, rain, seed); d.ordered = ordered; d.level = water;
    if (!tried) {
        const Study old = known(spec, joints, air);
        if (old && !old->wet.empty()) { e.wet = old->wet; e.tried = true; }
        else if (skill.wet.empty() && !patient) e.wet = USUAL[wet_tyres];          // what any driver knows; the trial comes next
        else { e.wet = soak(spec, joints, air)->wet; e.tried = true; }
        d.skill.wet = *e.wet;
    }
    if (water > .02 || falls > .1) e.film = game::film(d.skill.wet, wet_path(water, falls));
    for (const Mode m : {mode.value_or(Mode::Balanced), Mode::Balanced}) if (!e.plans[size_t(m)]) e.plans[size_t(m)] = d.think(m, e.film);
    return e;
}
void Driver::take(const Expected& e) { if (e.wet) skill.wet = *e.wet; tried = e.tried; level = e.level; film = e.film; plans = e.plans; skill.wetroad = bool(film); }
bool Driver::notice(const Sensors& car, double dt) {        // and the light steering of a car that floats
    const double v = car.v; double see = 1., front = 1., now = 1.;
    if (film) see = std::min(shared((*film)[size_t(index(car.s+v*.1))], v), shared((*film)[size_t(index(car.s+v*.4))], v));
    if (v > 15) front = std::min(skill.left(1000*car.depths[0], v), skill.left(1000*car.depths[1], v));
    if (film) { Sum all; for (const double d : car.depths) all.add(skill.left(1000*d, v)); now = all.value()/4; }
    skill.damp = clip(std::min({see, now+.2, skill.damp+.8*dt}), .10, 1.);
    const double old = light; light = front < .3 ? old+dt : 0.; return old < .15 && .15 <= light;
}
double Driver::error(const Sensors& car, double length, int other) const {        // a smooth error over the road, one part in a hundred or so: larger with stress, worn tyres and less talent
    const double x = car.s/length+seed+other; const int64_t key = int64_t(seed*1e6)+other, i = int64_t(std::floor(x)); double f = x-double(i); f = f*f*(3-2*f);
    return (judgement(i, key)*(1-f)+judgement(i+1, key)*f)*of(car.mode).error*(1+.7*std::max(0., car.stress-45)/55+.5*(100-car.life)/100+1.4*(1-talent));
}
double Driver::misjudge(const Sensors& car) const {        // how far the driver's idea of the right speed is off; nobody overlooks more than that
    return clip(error(car, 210.), -.09, DARE[skill.wetroad || *std::max_element(car.depths.begin(), car.depths.end()) > 0]);
}
double Driver::believe(const Sensors& car) const { return 1+clip(HUMAN.faith*error(car, 130., 7), -.12, .4); }        // the grip that the driver thinks is there for the pedals, as a share of what the car has shown
double Driver::goal(const Sensors& car) {
    const Plan l = limit(car.mode); const size_t i = size_t(index(car.s)), j = size_t(index(car.s+car.v*.18)); double best = std::min((*l)[i], (*l)[j]);
    if (old && mix < 1) { const Plan o = limit(*old); best = std::max(best, best*mix+std::min((*o)[i], (*o)[j])*(1-mix)); }        // a calmer instruction takes a few seconds to follow
    // A driver who misjudged the bend notices when the car runs wide of the line, and lifts.
    const double arc = circuit().arc[i], out = aim && std::fabs(arc) > .004 ? sign(arc)*(*aim-car.y) : 0.;
    // And a car that is wide is still in the bend: no throttle yet for the straight after it.
    if (out > RUN[0]) best = std::min(best, (*l)[size_t(index(car.s-car.v*LATE*std::min(out-RUN[0], 2.5)))]);
    wide = out;
    // A bent car is driven with more care.
    return best*care()*std::sqrt(feel)*(.55+.45*talent)*(1+misjudge(car)*clip(1.5-out, 0, 1))*(1-clip((out-RUN[0])*RUN[1], 0, .15));
}
void Driver::sense(const Sensors& car, double dt) {        // trust in the grip falls while tyres slide more than they should, and returns slowly
    if (mode != car.mode) { old = mode; mode = car.mode; mix = 0.; }
    mix += dt/4;
    if (car.v < 8 || (car.mode == Mode::Drift && !film)) { extra.reset(); return; }
    // How much extra lock the car wants right now. Braking loads the front tyres, so it wants less then.
    if (!extra) extra = skill.extra(car.v);
    const double turn = car.rate*car.v;
    if (std::fabs(turn) > 2.5 && std::fabs(car.beta) < .12) *extra += (clip((car.steering-WHEELBASE*car.rate/car.v)/turn, std::min(-.001, -.6*WHEELBASE/power(car.v, 2)), .016)-*extra)*std::min(1., dt/.35);
    else if (std::fabs(turn) <= 2.5) *extra += (skill.extra(car.v)-*extra)*std::min(1., dt/2);
    const double front = std::fabs(car.angles[0]+car.angles[1])/2, rear = std::fabs(car.angles[2]+car.angles[3])/2; const bool over = front > 1.7*skill.peak+.02 || rear > 1.8*skill.rear+.03;
    // Slip in a puddle says nothing about the road after it. In the wet, trust comes back sooner.
    feel = clip(feel+(over && skill.damp < .6 ? 0. : over ? -.12 : skill.damp > .98 ? .006 : .03)*dt, .55, 1.);
}
bool Driver::compare(const Sensors& car, double dt) {
    // Fast bends hold a car by its bodywork. A driver knows how far this car slides for the force it gives, and feels it when it begins to
    // slide further: first more care, then a new idea of the grip at speed. Nothing tells the driver what is missing. True when the plan has to change.
    const Circuit& c = circuit(); const size_t i = size_t(index(car.s)); const double v = car.v, force = std::fabs(car.ay), load = clip(1+v*v*c.crest[i]/G, .4, 1.4)*skill.corner(v);
    if (film || v < FAST || force < .5*load || car.brake > .05 || std::fabs(car.beta) > .1 || std::fabs(car.y) > c.half[i]-.5 || car.towed) return false;
    const double use = force/load; std::array<double, 2> now;
    for (size_t k = 0; k < 2; k++) {
        const double x = clip(std::fabs(car.angles[2*k]+car.angles[2*k+1])/2/(k ? skill.rear : skill.peak), .02, 1.);
        now[k] = std::min(1.8, use/(x*(3-3*x+x*x))/(1+.19*(v/50-1)+(k ? .60 : .45)*(use-.75)));      // what the axle holds for this slip, over what the trials promised
    }
    fast += dt; const double n = fast;
    if (n <= 20 || !measured) { if (!measured) usual = now; else for (size_t k = 0; k < 2; k++) usual[k] += (now[k]-usual[k])*dt/n; lately = usual; measured = true; return false; }
    for (size_t k = 0; k < 2; k++) { lately[k] += (now[k]-lately[k])*dt/10; usual[k] += (now[k]-usual[k])*dt/60*(lost == 1); }
    const double front = lately[0]/usual[0], rear = lately[1]/usual[1]; double left = std::min(front, rear);
    if (lost < 1 && left > 1.03 && doubt == 0.) left = std::min(1.04, 1/lost);        // it holds better than feared
    else {
        if (doubt == 0. && (front < NOTICE[0] || rear < NOTICE[1])) { doubt = n; feel = std::min(feel, .94); }      // something is wrong: some care, and a few more bends to be sure
        if (doubt == 0. || n < doubt+12) return false;
        doubt = 0.; left = clip(left, .8, 1.);
        if (left > .985) return false;
    }
    lost *= left; lately = usual; for (auto& [a, b] : skill.lat) b *= 1-(1-left)*std::min(1., power(a/60, 2));
    return true;
}
void Driver::replan() { std::array<Plan, 6> fresh; for (const Mode m : {mode.value_or(Mode::Balanced), Mode::Balanced}) if (!fresh[size_t(m)]) fresh[size_t(m)] = think(m, film); plans = fresh; }
std::pair<double, double> Driver::pedals(const Sensors& car, double goal, int at) {        // throttle and brake for a target speed, using only the grip that cornering leaves over
    const Skill& s = skill; const size_t i = size_t(at); const Circuit& c = circuit(); const double effort = of(car.mode).effort;
    double press = goal > .2 ? clip((goal-car.v)*.30+.22, 0, std::min(1., .35+.65*effort)) : 0.;       // below that the driver means to stand
    // Brake as the plan asks, and more when still too fast.
    const Plan l = limit(car.mode); const size_t k = size_t(index(car.s+car.v*.12)); const double plan = goal > .9*(*l)[i] ? std::max(0., power((*l)[k], 2)-power((*l)[(k+2)%l->size()], 2))/(4*STEP) : 0.;
    const double foot = car.v > goal-1 ? s.press(plan*clip(car.v-goal+1, 0, 1)+(car.v-goal-.2)*3.2) : 0.;
    if (goal <= .2 && car.v < 3) return {0., std::max(foot, .5)};      // hold the car on a slope
    const double load = clip(1+power(car.v, 2)*c.crest[i]/G, .4, 1.2), used = std::max(std::fabs(car.ay), car.v*car.v*std::fabs(c.arc[i]))/(s.corner(car.v)*feel*load*believe(car)), spare = std::sqrt(std::max(.03, 1-power(std::min(1., used), 2)));
    // In a bend that takes the grip the foot does not come off all the way: the drag of the engine would act on the rear tyres alone and bring the tail round.
    if (used > .6 && car.v < 1.12*goal) press = std::max(press, COAST*std::min(1., (used-.6)/.3));
    return {std::min(press, .12+spare), std::min({foot, s.press(s.brakes(car.v)*s.spare(car.ay, car.v, c.arc[i], goal, feel*load)), s.pedal})};
}
int Driver::hand(const Sensors& car, double v) const {        // the gear for a slide at speed v: spinning wheels must stay below the limiter. Held until the slide ends
    if (car.gear < 1 || car.speed < 5) return 0;
    const int n = int(skill.ratios.size()); for (int g = 1; g < n; g++) if (skill.ratios[size_t(g)]*v*1.3 < .95*skill.redline) return g;
    return n-1;
}
double Driver::delay(const Sensors& car) const { const Late& h = HUMAN_LATE[skill.wetroad]; return std::max(h.least, h.react+h.slow*(.95-talent)*10+h.stress*std::max(0., car.stress-40)/60)-arms; }        // seconds until the driver feels a slide and the hands begin to move
std::pair<double, double> Driver::foresee(double b, double r, size_t from, double v, double grip) const {
    // How the car turns and slides when the front wheels follow these angles: two axles with the grip and the slip at the limit that this car has shown.
    const double front = 1/skill.peak, rear = 1/skill.rear, a = .58*WHEELBASE, c = WHEELBASE-a, d = step/2, turn = TURNING*grip/WHEELBASE;
    for (size_t n = from; n < hands.size(); n++) for (int half = 0; half < 2; half++) {
        double x = clip((hands[n]-trim-b-a*r/v)*front, -1., 1.), y = clip((c*r/v-b)*rear, -1., 1.);
        x *= 3-3*std::fabs(x)+x*x; y *= 3-3*std::fabs(y)+y*y;          // force of each axle, as a share of its best
        b += (grip*(.42*x+.58*y)/v-r)*d; r += turn*(x-y)*d;
    }
    return {b, r};
}
namespace {
Sight sight(const Sensors& car, const Driver::Moment& then, double mb, double mr, const Driver::Moment& now, double nb, double nr, double lead) {
    // The road and the car's own way over it are seen in advance, so they are exact. What the tyres do comes through the seat and the wheel, late: the slide, the turning, the slip of the wheels.
    // The driver knows how the car answers the wheel while it grips, and counts on that for the moments not felt yet. A car that lets go does something else.
    (void)now; Sight s{car, &car}; s.beta = then.beta+lead*(nb-mb); s.rate = then.rate+lead*(nr-mr); s.ay = then.ay+lead*(nr-mr)*car.v; s.slips = then.slips; s.angles = then.angles;
    s.yaw = car.yaw+car.beta-s.beta; s.calm = std::min(1., HUMAN.calm/std::max(1., car.v)); return s;
}
}
Sight Driver::look(const Sensors& car) {        // what the car should be doing after the last movements of the hands
    const Skill& s = skill; const double late = HANDS[s.wetroad].answer, v = std::max(car.v, 4.), grip = s.corner(v); double b = past.empty() ? car.beta : past.back().b, r = past.empty() ? car.rate : past.back().r;
    const double turn = clip(wheel*v/(WHEELBASE+s.extra(v)*v*v), -grip/v, grip/v); r += (turn-r)*std::min(1., step/late);
    b += (1.17*r/v-s.rear*r*v/grip-b)*std::min(1., step/late/1.3);
    const Moment now{car.beta, car.rate, car.ay, car.slips, car.angles, b, r}; const int n = std::max(1, int(round(delay(car)/step)));
    past.push_back(now); if (past.size() > 14) past.erase(past.begin());
    hands.push_back(wheel); if (hands.size() > 14) hands.erase(hands.begin());
    const int size = int(past.size()); auto back = [&](int k) -> const Moment& { return past[size_t(size+std::max(-size, k))]; };
    if (!sliding && !s.wetroad) {
        // The trials have shown where this car's tyres let go on a dry road, so the driver can follow that in mind. From the slide felt last, through what the hands have done since, to where the car should be by now.
        const int k = std::max(-size, -1-n); const Moment then = back(k); double fb = then.beta, fr = then.rate;
        if (car.ahead > 6 && std::fabs(fb) < 1.) std::tie(fb, fr) = foresee(fb, fr, k+1 == 0 ? 0 : size_t(std::max(0, int(hands.size())+k+1)), v, grip);
        return sight(car, then, then.beta, then.rate, now, fb, fr, KNOW);
    }
    if (!sliding) { const Moment& then = back(-1-n); return sight(car, then, then.b, then.r, now, now.b, now.r, HUMAN.lead); }
    // In a drift the driver waits for the slide, and follows how the car turns under its own path.
    const int m = std::max(1, int(round(HUMAN.expect/step))); const Moment& then = back(-1-m); Sight seen = sight(car, then, then.b, then.r, now, now.b, now.r, 0.); const double d = m*step;
    const Moment& older = back(-1-2*m); seen.rate += HUMAN.swing*(seen.rate-older.rate); seen.beta += d*(seen.ay/v-seen.rate); seen.yaw = car.yaw+car.beta-seen.beta;
    return seen;
}
Feet Driver::drive(const Sensors& car, double goal, double target, std::optional<double> heading) {        // one control step of a person: late to feel, and with hands and feet that take time to move
    const Sight seen = look(car); Feet f = think_ahead(seen, goal, target, heading); const Hands& own = HANDS[skill.wetroad]; const double d = step;
    // Without traction control the right foot does its work: it feeds in the power, and comes back when the rear wheels spin.
    if (skill.tc == 0. && !sliding) { const double spin = std::max(seen.slips[2], seen.slips[3]); foot = clip(std::min(foot, f.gas+.25)+(spin < FOOT[1] ? FOOT[0] : -FOOT[2]*(spin-FOOT[1]))*d, .1, 1.); f.gas = std::min(f.gas, foot); }
    // Pulling away: a foot that hears the rear wheels spin gives less gas, most of all while the car still has to turn.
    if (car.v < 14 && f.gas > .15 && !sliding) { const double spin = std::max(seen.slips[2], seen.slips[3]); f.gas = std::max(.12, f.gas*clip(1.3-spin/.45, .1, 1)); }
    // In a slide the front tyres pull the wheel towards the way the car goes, at once. The hands let part of that happen, and add what they mean to do.
    if (!sliding && car.ahead > 4) { const double free = clip((std::fabs(seen.beta)-own.notice)/.08, 0, 1)*own.loose; f.wheel += free*(clip(car.beta+.58*WHEELBASE*car.rate/car.speed, -.7, .7)-f.wheel); }
    // The wheel goes light at once when the front tyres pass their peak: more lock than that gives nothing, and throws the car the other way when the rear grips again.
    if (!sliding && car.ahead > 8) { const double free = car.beta+.58*WHEELBASE*car.rate/car.speed, m = own.light*skill.peak+std::fabs(trim); f.wheel = clip(f.wheel, free-m, free+m); }
    const double most = radians(sliding ? HUMAN.fling : HUMAN.hands)/HUMAN.rack*d; wheel = clip(f.wheel, wheel-most, wheel+most);
    gas = clip(f.gas, gas-HUMAN.up[0]*d, gas+HUMAN.down[0]*d); brake = clip(f.brake, brake-HUMAN.up[1]*d, brake+HUMAN.down[1]*d);
    return {wheel, gas, brake};
}
bool Driver::restart(const Sensors& car) {        // a finger on the starter once the engine stands: he hears it, presses until it runs by itself, and lets the battery rest between long tries. After three he knows that it is no use
    dead = car.rpm < STARTED ? dead+step : 0.;
    const double tries = floordiv(dead-DEAF, TRY+REST), since = mod(dead-DEAF, TRY+REST); return 0 <= tries && tries < 3 && since < TRY;
}
Feet Driver::think_ahead(const Sight& car, double goal, double target, std::optional<double> heading) {        // `gear` is 0 while the gearbox shifts by itself
    gear = 0; clutch = 0.; aim = target; starter = restart(car); const Circuit& c = circuit(); auto arc = [&](double s) { return c.arc[size_t(index(s))]; };
    // The car goes round: off the throttle, on the brake and the clutch, so that the wheels cannot stop the engine, and hands still, until it stands or points down the road again.
    const bool round_ = car.speed > 3 && car.real->gear >= 0 && car.ahead < .45*std::fabs(car.side);
    spun = car.speed > 1.5 && (round_ || (spun && !(std::fabs(car.beta) < .2 && std::fabs(car.rate) < .5 && car.ahead > 0)));
    if (spun) { sliding = easing = false; extra.reset(); clutch = !forgetful; return {0., 0., 1.}; }
    const int at = index(car.s); const size_t i = size_t(at); skill.lean = 1.; skill.lean = tilt(at, car.y, skill.corner(car.v)/G);
    double ahead = heading ? arc(car.s+car.v*PREVIEW) : c.bend[size_t(index(car.s+car.v*PREVIEW))]; ahead += bow;
    const double way = heading.value_or(0.); auto [power, press] = pedals(car, goal, at);
    if (car.mode == Mode::SaveFuel && car.v > 12) {
        // Short shifts keep the engine where it burns least per unit of work, and the car coasts towards a bend instead of braking late.
        const Plan l = limit(car.mode); double least = HUGE_VAL; for (const double x : {1., 2., 3.}) least = std::min(least, (*l)[size_t(index(car.s+car.v*x))]);
        if (car.v > 1.03*least) power = 0.;
        const auto& r = skill.ratios; const int last = int(r.size())-1; int n = std::min(std::max(held ? held : car.gear, 1), last);
        if (n < last && r[size_t(n)]*car.v > .62*skill.redline) n++; else if (n > 1 && r[size_t(n-1)]*car.v < .48*skill.redline) n--;
        held = n; if (press <= 0) gear = n;
    } else if (car.mode != Mode::Drift) held = 0;
    // Sliding heats the rear tyres. When they are too hot, drive a few bends normally.
    const double hot = std::max(car.temps[2], car.temps[3]); resting = hot > (resting ? 105 : 122);
    // In the wet a slide finds no end: the car is held straight.
    if (car.mode == Mode::Drift && goal > 8 && car.v > 7 && !resting && !film && hurt < .2) {
        const double now = arc(car.s+car.v*.1), soon = arc(car.s+car.v*SLIDE.see), k = std::fabs(now) > .008 ? now : soon, want = lean_to(soon);
        // The bend may tighten: arrive no faster than a slide can slow down on the way there.
        double pace = HUGE_VAL; for (int d = 0; d < 61; d += 12) pace = std::min(pace, std::sqrt(game::power(slide_speed(arc(car.s+d), skill), 2)+2*SLIDE.shed*d));
        const double slip = -sign(k)*car.beta;                         // positive with the nose into the bend
        // Once sliding, swing from bend to bend, and straighten when the road does.
        if (sliding) sliding = (std::fabs(want) > .12 || std::fabs(car.beta) > .10) && std::fabs(car.beta) < 1.2;
        else {
            // Brake first. The bend must be tight and long enough to be worth it.
            if (!rooms) rooms = std::make_shared<const std::vector<char>>(slide_rooms(skill));
            const double inside = sign(now)*(car.y+car.v*std::sin(car.yaw+car.beta-way)*.6);
            sliding = car.s > since+pause && (*rooms)[i] && now*soon > 0 && std::fabs(soon) > .007 && sign(now)*arc(car.s+25) > .75*std::fabs(now) && car.v < pace*SLIDE.enter && inside < c.half[i]-ROOM_IN;
            if (sliding) { pause = 0.; since = car.s; angle = want; }
        }
        // Too fast to hold the angle, or cutting in with a fading one: end the slide and drive on, instead of powering towards the rail.
        if (sliding && car.s > since+25) {
            const bool quick = car.v > 1.12*slide_speed(k, skill) && slip < .45*std::fabs(want);
            sliding = !(quick || (sign(k)*(car.y-target) > SLIDE.near && slip < .6*std::fabs(want)));
        }
        if (sliding) {
            // Where will the car be soon? Too close to an edge ends the slide, and so does a tail that does not come out.
            const double there = car.y+car.v*std::sin(car.yaw+car.beta-way)*.8;
            if ((sign(k)*there > c.half[i]-1.4 && slip < .6*std::fabs(want)) || std::fabs(there) > c.half[i]-.4 || (car.s > since+14 && slip < .05)) { sliding = false; pause = 70.; }
        }
        if (sliding) {
            gear = held = held ? held : hand(car, pace); const double coming = slip-sign(k)*.25*(car.v*now-car.rate);       // body slip in a quarter of a second
            if (std::max(slip, coming) < .13 && car.s < since+25 && std::fabs(soon) > .007) {       // power over
                angle = want; return {steer(car, c.bend[i], ahead, target, way, skill, feel, extra ? &*extra : nullptr)+std::copysign(SLIDE.kick, k), clip(1-((car.slips[2]+car.slips[3])/2-.35)/.3, .3, 1), 0.};
            }
            const double change = swing_to(angle, want, .025);       // a car cannot swing over at once
            if (held < int(skill.ratios.size())-1 && skill.ratios[size_t(held)]*car.v*1.08 > skill.redline) held++;
            // Change down when the engine falls out of its power, with room for the wheels to spin afterwards.
            else if (held > 1 && skill.ratios[size_t(held-1)]*car.v*1.3 < .92*skill.redline) held--;
            return hold(car, *car.real, now, clip(target, -SLIDE.lean, SLIDE.lean), way, skill, angle, change);
        }
        held = 0; power *= clip(1.6-6*std::max(0., (car.slips[2]+car.slips[3])/2-.04), .1, 1);       // no traction control: ease off when the wheels spin
    } else {
        sliding = false; const double slide = std::fabs(car.beta)-.05;
        // A big slide must not end at once: the rear would grip and throw the car the other way, faster than hands can follow. Let it out slowly.
        if (car.v > 6 && CATCH.lost > std::fabs(car.beta) && std::fabs(car.beta) > (easing ? .10 : CATCH.big)) {
            if (!easing) { easing = true; angle = car.beta; }
            const double was = angle; angle -= std::copysign(std::min(std::fabs(was), CATCH.fade*.025), was);
            if (angle*car.beta > 0) { Feet f = hold(car, *car.real, ahead, target, way, skill, angle, -std::copysign(CATCH.fade, was)); f.gas = std::min(f.gas, CATCH.foot); return f; }
        }
        easing = false;
        if (slide > CATCH.from && car.v > 4) {
            // Catch it: ease off the brake, and just enough throttle to keep the rear wheels rolling. When it is lost, brake hard to stop on the road.
            const double spin = (car.slips[2]+car.slips[3])/2;
            press *= clip(1-(slide-CATCH.from)/.06, 0, 1); power = std::max(std::min(power, clip(CATCH.gas-3*std::max(0., spin-CATCH.spin), 0, 1)), clip(-4*spin, 0, .35));       // the engine must not brake the rear wheels either
            if (std::fabs(car.beta) > CATCH.lost) { power = 0.; press = 1.; }
        }
    }
    // A car that pulls to one side ends up beside the line. The hands learn the steady correction within some seconds.
    if (car.v > 12 && std::fabs(car.beta) < .08 && std::fabs(target-car.y) < 2.5 && car.v*car.v*std::fabs(c.arc[i]) < STRAIGHT) trim = clip(trim+.025*TRIM*clip(target-car.y, -1, 1)*15/car.v, -.09, .09);
    // Wide of the line, with front tyres that can still give more: an understeering car needs more lock the closer it is to its limit.
    std::optional<double> lock = extra;
    if (lock && *lock != 0. && wide > RUN[0] && std::fabs(car.angles[0]+car.angles[1])/2 < .8*skill.peak && std::fabs(car.beta) < .08) *lock *= 1+MORE*clip(1-std::fabs(car.v*car.rate)/(skill.corner(car.v)*feel), 0, .3);
    return {clip(steer(car, c.bend[i], ahead, target, way, skill, feel, lock ? &*lock : nullptr)+trim, -.7, .7), power, press};
}
}
