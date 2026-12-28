// How a driver gets to know a car: short trials in a private world, once per distinct car, kept in .cache/drivers.
#include "../base/file.hpp"
#include "../base/json.hpp"
#include "driver.hpp"
#include <list>
#include <map>
#include <mutex>
#include <stdexcept>
#include "stamp.hpp"                                                    // GAME_STAMP, the hash of engine and driver, from the build: a new engine or a new way to learn makes old results useless

namespace game {
constexpr double KNEE = .985;                                          // share of a pad's best grip that marks the useful end of the slip
constexpr double WIDE = .4;                                            // m by which a car may run wide in the braking trials: the planned line leaves .6 m between its side and the grass
constexpr double NERVOUS = .05;                                        // grip kept in hand by the driver of a car that needs all of that share
constexpr double TAIL = .03;                                           // grip left unused by a car whose tail goes first
constexpr double TIGHTEN[2][2] = {{60., 28.}, {38., 16.}};             // m/s at the start and end of the two trials for it
constexpr double BRAKE[2] = {.40, .65}, TRAIL = 2;
const Wet USUAL[2] = {
    {{1.,1.,1.,1.,1.,1.},{.96,.95,.95,.95,.95,.95},{.86,.83,.83,.83,.83,.83},{.79,.75,.69,.68,.65,.65},{.76,.65,.54,.45,.36,.34},{.71,.48,.25,.18,.11,.10},{.66,.26,.10,.10,.10,.10},{.66,.26,.10,.10,.10,.10}},
    {{1.,1.,1.,1.,1.,1.},{.96,.96,.96,.96,.95,.95},{.90,.88,.88,.86,.86,.86},{.85,.81,.77,.76,.72,.72},{.84,.78,.68,.65,.61,.57},{.82,.73,.60,.52,.44,.36},{.79,.62,.39,.32,.29,.25},{.75,.48,.18,.10,.10,.10}}};
namespace {
struct Track { std::vector<double> rows; };                            // x, y, height, curvature, 0 for each station
Track ring(double radius) {                                            // a closed circular track, turning right
    const int n = std::max(24, int(round(TAU*radius/STEP))); Track t;
    for (int i = 0; i < n; i++) { const double a = i*TAU/n; t.rows.insert(t.rows.end(), {radius*std::sin(a), radius*(1-std::cos(a)), 0., 1/radius, 0.}); }
    return t;
}
struct Trial : Sensors {
    World* w; int i; double t = 0., water = 0.;                        // water: metres under every wheel
    Trial(const Spec& spec, const Joints& joints, const Track& track, double v0, const Air* air) : w(world_new_road(track.rows.data(), int(track.rows.size()/5), .0005, nullptr, nullptr)) {
        if (!w) throw std::runtime_error("The engine does not take this road");
        if (air) world_air(w, air->celsius+273.15, air->pascal, air->humidity);
        i = car_add(w, row(spec), 8., 0., v0);
        if (i < 0) { world_free(w); throw std::invalid_argument(i == -2 ? "incompatible link lengths" : "invalid specification"); }
        for (const auto& [j, x] : joints) { car_joint(w, i, j, x.data()); if (x.size() == 6) car_joint_clamp(w, i, j, x[4], x[5]); }
        see();
    }
    ~Trial() { world_free(w); }
    Trial(const Trial&) = delete;
    void see() { State st; car_state(w, i, reinterpret_cast<double*>(&st)); read(st); }
    void go(double steer, double gas, double foot, double dt = .02) { const double in[8] = {steer, gas, foot, 0., water, water, water, water}; car_input(w, i, in); world_step(w, dt); t += dt; see(); }
};
double keep(const Trial& c, double k, const Skill& skill) { return steer(c, k, k, 0., 0., skill); }

struct Pad { double v, grip, under, peak = 0., rear = 0.; bool seen = false; };
Pad skid(const Spec& spec, const Joints& joints, const Air* air, const Skill& skill, double radius) {      // speed rises slowly on a skid pad until the car runs wide, spins or will not go faster
    Trial c(spec, joints, ring(radius), std::sqrt(6.*radius), air); const double k = 1/radius; double goal = c.v, smooth = 0.; Pad best{c.v, 5., 0.}; std::vector<double> under; std::vector<std::array<double, 3>> seen;
    while (c.t < 16) {
        goal += .02*std::min(1.8, .05*radius+.6); c.go(keep(c, k, skill), clip((goal-c.v)*.5+.15, 0, 1), clip((c.v-goal-1)*.3, 0, 1));
        smooth += (c.v*std::min(c.v*k, c.rate)-smooth)*.05;
        if (c.t > 1.5 && std::fabs(c.y) < 3. && std::fabs(c.beta) < .16 && std::fabs(c.yaw+c.beta) < .03) {        // steady, not already running wide
            if (smooth > best.grip) { best.v = c.v; best.grip = smooth; seen.push_back({smooth, std::max(.05, std::fabs(c.angles[0]+c.angles[1])/2), std::max(.04, std::fabs(c.angles[2]+c.angles[3])/2)}); }
            under.push_back((c.steering-WHEELBASE*k)/std::max(3., smooth));
        }
        if (c.t > 2 && (std::fabs(c.y) > 4. || std::fabs(c.beta) > .35 || c.v < goal-4)) break;
    }
    if (!seen.empty()) {
        auto first = [&](double share) { return *std::find_if(seen.begin(), seen.end(), [&](const auto& x) { return x[0] >= share*best.grip; }); };
        const auto knee = first(KNEE); best.peak = knee[1]; best.rear = knee[2]; best.seen = true;       // more slip than this brings next to nothing
        // A car whose tail slides ever more on the last few per cent of grip is not to be held there on a real road.
        const double early = first(.97)[2]; best.grip *= 1-TAIL*clip((seen.back()[2]/early-1.1)/.2, 0, 1);
    }
    const size_t a = std::min(under.size(), under.size()/4), b = std::min(under.size(), std::max<size_t>(1, 3*under.size()/4));
    best.under = b > a ? sum(under.begin()+long(a), under.begin()+long(b))/double(b-a) : skill.extra(c.v); return best;
}
struct Bend { Track track; std::vector<std::pair<double, double>> plan; };
Bend tighten(const Skill& skill, double v, double slowest, double share) {      // a road that tightens just as fast as the plan with this share would slow the car down, and that plan
    double x = 0., y = 0., h = 0.; Bend out;
    for (int n = 0; n < 150; n++) {
        const double u = n >= 15 ? clip(.2+.72*(n*STEP-60)/70, .2, .92) : 0.;
        const double slow = u != 0. && v > slowest ? skill.brakes(v)*(BRAKE[0]+BRAKE[1]*.91)*(1-share*power(u, TRAIL))*std::sqrt(1-.92*u*u) : 0.;
        const double k = u*skill.corner(v)/(v*v); out.track.rows.insert(out.track.rows.end(), {x, y, 0., k, 0.}); out.plan.emplace_back(v, slow);
        h += k*STEP; x += STEP*std::cos(h); y += STEP*std::sin(h); v = std::max(slowest, std::sqrt(v*v-2*slow*STEP));
    }
    return out;
}
std::pair<double, double> brake_in(const Spec& spec, const Joints& joints, const Air* air, const Skill& skill, double v, double slowest, double share) {
    // How far the tail comes out, in rad, and how far the car runs wide, in m, when it brakes into such a bend a little too fast.
    const Bend road = tighten(skill, v, slowest, share); const auto& plan = road.plan; auto curve = [&](int i) { return road.track.rows[size_t(i*5+3)]; };
    Trial c(spec, joints, road.track, v, air); double worst = 0., wide = 0.;
    while (c.t < 9 && c.s < 560) {
        const int i = int(c.s/STEP), j = int((c.s+c.v*.12)/STEP); const double goal = 1.06*std::min(plan[size_t(i)].first, plan[size_t(int((c.s+c.v*.18)/STEP))].first), k = curve(i); double foot = 0.;
        if (c.v > goal-1 && c.s > 50) foot = std::min({skill.press(plan[size_t(j)].second*clip(c.v-goal+1, 0, 1)+(c.v-goal-.2)*3.2), skill.press(skill.brakes(c.v)*skill.spare(c.ay, c.v, k, goal)), skill.pedal});
        c.go(steer(c, k, curve(j), 0., 0., skill), foot > 0 ? 0. : clip((goal-c.v)*.3+.22, 0, .5), foot);
        worst = std::max(worst, -c.beta);
        if (k != 0.) wide = std::max(wide, -c.y);
        if (worst > .4 || std::fabs(c.y) > 6) return {.5, 6.};
    }
    return {worst, wide};
}
std::pair<double, bool> trail(const Spec& spec, const Joints& joints, const Air* air, const Skill& skill) {
    // Brake into bends harder and harder, until the tail comes round or the front no longer turns in. The share of the braking to give up, and whether it was the tail in even the gentlest trial.
    double good = .9, calm[2]; for (int n = 0; n < 2; n++) calm[n] = brake_in(spec, joints, air, skill, TIGHTEN[n][0], TIGHTEN[n][1], good).first;
    for (const double share : {.75, .6, .45}) {
        bool tail = false, wide = false;
        for (int n = 0; n < 2; n++) { const auto [b, w] = brake_in(spec, joints, air, skill, TIGHTEN[n][0], TIGHTEN[n][1], share); tail |= b > calm[n]+.065; wide |= w > WIDE; }
        if (tail || wide) return {std::min(.9, good+.05), good > .85 && tail};
        good = share;
    }
    return {good, false};
}

std::mutex lock; std::map<std::string, Study> memory;
fs::path home() { return folders().data/"drivers"; }
std::string key(const Spec& spec, Joints joints, const Air* air) {
    std::sort(joints.begin(), joints.end()); std::string b = GAME_STAMP; b.append(reinterpret_cast<const char*>(&spec), sizeof spec);
    for (const auto& [j, x] : joints) { b.append(reinterpret_cast<const char*>(&j), sizeof j); b += char(x.size()); b.append(reinterpret_cast<const char*>(x.data()), x.size()*sizeof(double)); }
    if (air) b.append(reinterpret_cast<const char*>(air), sizeof *air);
    return hash::hex(hash::sha256(b));
}
Json pairs(const Pairs& l) { Json j = Json::list(); for (const auto& [a, b] : l) j.push(Json::Items{a, b}); return j; }
Pairs pairs(const Json& j) { Pairs l; for (const auto& p : j.list_()) l.emplace_back(p[0].number(), p[1].number()); return l; }
Study remember(const std::string& k, const Skill& s, bool store) {
    const Study made = std::make_shared<const Skill>(s);
    { std::lock_guard hold(lock); if (memory.size() > 200) memory.clear(); memory[k] = made; }
    if (!store) return made;
    Json wet = Json::list(); for (const auto& r : s.wet) wet.push(std::vector<double>(r.begin(), r.end()));
    const Json j = Json::object({{"lat", pairs(s.lat)}, {"stop", pairs(s.stop)}, {"go", pairs(s.go)}, {"under", pairs(s.under)}, {"peak", s.peak}, {"rear", s.rear}, {"bite", pairs(s.bite)}, {"pedal", s.pedal}, {"ratios", s.ratios},
                                 {"redline", s.redline}, {"tc", s.tc}, {"trail", s.trail}, {"wet", wet}});
    try {                                                              // the cache only saves time: without it every car is tried anew
        replace(home()/(k+".json"), j.dump());
        std::vector<std::pair<fs::file_time_type, fs::path>> all; std::error_code e;
        for (const auto& f : fs::directory_iterator(home(), e)) if (f.path().extension() == ".json") all.emplace_back(f.last_write_time(e), f.path());
        if (all.size() > 400) { std::sort(all.begin(), all.end()); for (size_t i = 0; i < all.size()-400; i++) fs::remove(all[i].second, e); }
    } catch (const std::exception&) {}
    return made;
}
}
Study known(const Spec& spec, const Joints& joints, const Air* air) {
    const std::string k = key(spec, joints, air);
    { std::lock_guard hold(lock); if (auto f = memory.find(k); f != memory.end()) return f->second; }
    const auto data = read(home()/(k+".json")); if (!data) return {};
    try {
        const Json j = Json::parse(*data); Skill s; s.lat = pairs(j.at("lat")); s.stop = pairs(j.at("stop")); s.go = pairs(j.at("go")); s.under = pairs(j.at("under")); s.bite = pairs(j.at("bite"));
        s.peak = j.at("peak").number(); s.rear = j.at("rear").number(); s.pedal = j.at("pedal").number(); s.redline = j.at("redline").number(); s.tc = j.at("tc").number(); s.trail = j.at("trail").number(); s.ratios = j.at("ratios").numbers();
        for (const auto& r : j.at("wet").list_()) { const auto x = r.numbers(); if (x.size() != 6) return {}; s.wet.emplace_back(); std::copy(x.begin(), x.end(), s.wet.back().begin()); }
        if (!s.wet.empty() && s.wet.size() != 8) return {};
        return remember(k, s, false);
    } catch (const std::exception&) { return {}; }
}
Study learn(const Spec& spec, const Joints& joints, const Air* air) {
    if (Study old = known(spec, joints, air)) return old;
    Skill s; s.lat = {{0., 30.}}; const Track wide = ring(6000.); Pairs lat, turns; double peak = .12, rear = .1;
    const double turn = spec.final[0]*30/PI/std::max(.2, spec.tyre_radius[2]);
    s.ratios.clear(); for (int n = 0; n <= int(spec.gears[0]) && n < 8; n++) s.ratios.push_back(spec.ratio[n]*turn);
    s.redline = spec.limiter[0] != 0. ? spec.limiter[0] : 8000.; s.tc = spec.tc_on[0];
    for (const double radius : {35., 110., 400.}) {
        const Pad p = skid(spec, joints, air, s, radius); const double under = clip(p.under, -.003, .012); lat.emplace_back(p.v, p.grip); turns.emplace_back(p.v, under);
        s.under = {{0., under*1.12}};                                  // the next pad starts from what this one showed
        if (p.seen) { peak = p.peak; rear = p.rear; }
        if (radius == 110.) { s.peak = clip(peak, .05, .25); s.rear = clip(rear, .04, .25); }
    }
    std::sort(turns.begin(), turns.end()); s.under = turns;
    for (auto& x : lat) x.second *= .985;
    std::sort(lat.begin(), lat.end()); s.lat = lat;
    {   // Press the pedal slowly from 160 km/h to feel how hard it bites, and where more does not help.
        Trial c(spec, joints, wide, 45., air); Pairs feel{{0., 0.}}, part;
        for (int n = 0; n < 20; n++) c.go(keep(c, 1/6000., s), .15, 0);
        while (c.t < 4.4 && c.v > 10) {
            const double v = c.v, foot = std::min(1., (c.t-.4)/3.5); c.go(keep(c, 1/6000., s), 0, foot); part.emplace_back(foot, (v-c.v)/.02);
            if (part.size() == 9) { Sum p, d; for (const auto& x : part) { p.add(x.first); d.add(x.second); } feel.emplace_back(p.value()/9, std::max(feel.back().second+.01, d.value()/9)); part.clear(); }
        }
        s.bite = feel; const double most = feel.back().second; double pedal = 1.; for (const auto& [p, d] : feel) if (d >= .96*most) { pedal = p; break; }
        s.pedal = clip(pedal, .2, 1.);
    }
    {
        Trial c(spec, joints, wide, 78., air); std::map<int, std::vector<double>> marks;
        while (c.v > 8 && c.t < 14) { const double v = c.v; c.go(keep(c, 1/6000., s), 0, s.pedal); for (const int m : {15, 45, 72}) if (std::fabs(v-m) < 6) marks[m].push_back((v-c.v)/.02); }
        if (!marks.empty()) { s.stop.clear(); for (const auto& [m, x] : marks) s.stop.emplace_back(m, std::max(.5, .95*sum(x)/double(x.size()))); }
    }
    {
        Trial c(spec, joints, wide, 12., air); std::map<int, std::vector<double>> marks;
        while (c.t < 22) { const double v = c.v; c.go(keep(c, 1/6000., s), 1, 0); marks[int(round(v/10))*10].push_back((c.v-v)/.02); }
        s.go.clear(); for (const auto& [m, x] : marks) s.go.emplace_back(m, std::max(.05, sum(x)/double(x.size())));
    }
    const auto [share, loose] = trail(spec, joints, air, s); s.trail = share;
    // A car whose tail comes round in all but the gentlest of these trials leaves no time to catch it: its driver keeps some grip in hand. One that runs wide gives time.
    if (loose) for (auto& x : s.lat) x.second *= 1-NERVOUS;
    return remember(key(spec, joints, air), s, true);
}
Study soak(const Spec& spec, const Joints& joints, const Air* air) {
    const Study dry_skill = learn(spec, joints, air); if (!dry_skill->wet.empty()) return dry_skill;
    Skill s = *dry_skill; Track road = ring(6000.); road.rows.resize(80*5); const std::vector<double> feet = spec.abs_on[0] > 0 ? std::vector<double>{0., 1.} : std::vector<double>{0., .45, 1.};
    auto jab = [&](double v, double depth) {                           // the water's own drag stops the car too, but it does not steer it: take it off
        double best = 0., roll = 0.;
        for (const double foot : feet) {
            Trial c(spec, joints, road, v, air); c.water = depth/1000; double a = 0., t = 0.;
            for (int n = 0; n < 6; n++) c.go(keep(c, 1/6000., s), .1, 0);
            for (int n = 0; n < 20; n++) { if (n == 9) { a = c.v; t = c.t; } c.go(keep(c, 1/6000., s), 0, foot*s.pedal); }
            const double slow = (a-c.v)/(c.t-t);
            if (foot == 0.) roll = slow; else if (std::fabs(c.beta) < .1) best = std::max(best, slow-roll);
        }
        return best;
    };
    std::array<double, 6> dry; for (size_t j = 0; j < 6; j++) dry[j] = jab(PACES[j], 0.);
    Wet rows{{1., 1., 1., 1., 1., 1.}};                                // deeper water and more speed never help
    for (size_t d = 1; d < 8; d++) {
        std::array<double, 6> now;
        for (size_t j = 0; j < 6; j++) { const double most = std::min(rows.back()[j], j ? now[j-1] : 1.); now[j] = most <= .1 ? most : clip(std::min(jab(PACES[j], DEPTHS[d])/std::max(1., dry[j]), most), .10, 1.); }
        rows.push_back(now);
    }
    s.wet = rows; return remember(key(spec, joints, air), s, true);
}
}
