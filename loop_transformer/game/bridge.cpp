// The door through which the Python server and the comparisons with Python reach the C++ game, until the server is C++ too. Questions and answers are JSON.
#include "base/file.hpp"
#include "base/json.hpp"
#include "drive/driver.hpp"
#include <cstring>
#define OUT extern "C" __attribute__((visibility("default")))

namespace game {
namespace {
Json pairs(const Pairs& l) { Json j = Json::list(); for (const auto& [a, b] : l) j.push(Json::Items{a, b}); return j; }
Pairs pairs(const Json& j) { Pairs l; for (const auto& p : j.list_()) l.emplace_back(p[0].number(), p[1].number()); return l; }
template<size_t N> std::array<double, N> fixed(const Json& j) { const auto v = j.numbers(); if (v.size() != N) throw std::invalid_argument("wrong length"); std::array<double, N> a; std::copy(v.begin(), v.end(), a.begin()); return a; }
template<class T> std::vector<double> row(const T& a) { return std::vector<double>(a.begin(), a.end()); }
Json maybe(const std::optional<double>& v) { return v ? Json(*v) : Json(); }
std::optional<double> maybe(const Json& j) { if (j.null()) return {}; return j.number(); }
Json wet(const Wet& w) { Json j = Json::list(); for (const auto& r : w) j.push(row(r)); return j; }
Wet wet(const Json& j) { Wet w; for (const auto& r : j.list_()) w.push_back(fixed<6>(r)); return w; }

Skill skill(const Json& j) {
    Skill s; s.lat = pairs(j.at("lat")); s.stop = pairs(j.at("stop")); s.go = pairs(j.at("go")); s.under = pairs(j.at("under")); s.bite = pairs(j.at("bite")); s.peak = j.at("peak").number(); s.rear = j.at("rear").number(); s.pedal = j.at("pedal").number();
    s.ratios = j.at("ratios").numbers(); s.redline = j.at("redline").number(); s.tc = j.at("tc").number(); s.trail = j.at("trail").number(); s.wet = wet(j.at("wet")); s.damp = j.at("damp").number(); s.lean = j.at("lean").number(); s.wetroad = j.at("wetroad").boolean(); return s;
}
Json skill(const Skill& s) {
    return Json::object({{"lat", pairs(s.lat)}, {"stop", pairs(s.stop)}, {"go", pairs(s.go)}, {"under", pairs(s.under)}, {"bite", pairs(s.bite)}, {"peak", s.peak}, {"rear", s.rear}, {"pedal", s.pedal}, {"ratios", s.ratios}, {"redline", s.redline}, {"tc", s.tc},
                         {"trail", s.trail}, {"wet", wet(s.wet)}, {"damp", s.damp}, {"lean", s.lean}, {"wetroad", s.wetroad}});
}
Sensors sensors(const Json& j) {
    Sensors c; c.s = j.at("s").number(); c.y = j.at("y").number(); c.yaw = j.at("yaw").number(); c.v = j.at("v").number(); c.side = j.at("side").number(); c.ahead = j.at("ahead").number(); c.speed = j.at("speed").number(); c.rate = j.at("rate").number();
    c.ax = j.at("ax").number(); c.ay = j.at("ay").number(); c.steering = j.at("steering").number(); c.rpm = j.at("rpm").number(); c.gear = int(j.at("gear").integer()); c.beta = j.at("beta").number();
    c.slips = fixed<4>(j.at("slips")); c.angles = fixed<4>(j.at("angles")); c.loads = fixed<4>(j.at("loads")); c.temps = fixed<4>(j.at("temps")); c.depths = fixed<4>(j.at("depths"));
    c.brake = j.at("brake").number(); c.stress = j.at("stress").number(); c.life = j.at("life").number(); c.towed = j.at("towed").boolean(); c.mode = *mode_of(j.at("mode").str()); return c;
}
#define NUMBERS X(level) X(feel) X(clutch) X(dead) X(since) X(angle) X(mix) X(foot) X(wheel) X(gas) X(brake) X(step) X(wide) X(bow) X(hurt) X(trim) X(pause) X(fast) X(lost) X(doubt) X(light)
#define FLAGS X(sliding) X(starter) X(easing) X(resting) X(spun) X(ordered) X(tried)
void set(Driver& d, const Json& j) {
    d.skill = skill(j.at("skill"));
#define X(n) d.n = j.at(#n).number();
    NUMBERS
#undef X
#define X(n) d.n = j.at(#n).boolean();
    FLAGS
#undef X
    d.gear = int(j.at("gear").integer()); d.held = int(j.at("held").integer()); d.extra = maybe(j.at("extra")); d.aim = maybe(j.at("aim"));
    d.mode = j.at("mode").null() ? std::nullopt : mode_of(j.at("mode").str()); d.old = j.at("old").null() ? std::nullopt : mode_of(j.at("old").str());
    d.past.clear(); for (const auto& p : j.at("past").list_()) d.past.push_back({p[0].number(), p[1].number(), p[2].number(), fixed<4>(p[3]), fixed<4>(p[4]), p[5].number(), p[6].number()});
    d.hands = j.at("hands").numbers(); d.measured = j.at("usual").size() == 2; if (d.measured) { d.usual = fixed<2>(j.at("usual")); d.lately = fixed<2>(j.at("lately")); }
}
Json get(const Driver& d) {
    Json j = Json::object({{"skill", skill(d.skill)}});
#define X(n) j[#n] = d.n;
    NUMBERS FLAGS
#undef X
    j["gear"] = d.gear; j["held"] = d.held; j["extra"] = maybe(d.extra); j["aim"] = maybe(d.aim); j["mode"] = d.mode ? Json(of(*d.mode).name) : Json(); j["old"] = d.old ? Json(of(*d.old).name) : Json();
    Json past = Json::list(); for (const auto& p : d.past) past.push(Json::Items{p.beta, p.rate, p.ay, row(p.slips), row(p.angles), p.b, p.r});
    j["past"] = past; j["hands"] = d.hands; j["usual"] = d.measured ? Json(row(d.usual)) : Json::list(); j["lately"] = d.measured ? Json(row(d.lately)) : Json::list(); return j;
}
Json feet(const Feet& f) { return Json::Items{f.wheel, f.gas, f.brake}; }
Air air(const Json& j) { return {j[0].number(), j[1].number(), j[2].number()}; }
Joints joints(const Json& j) { Joints out; for (const auto& r : j.list_()) out.emplace_back(int(r[0].integer()), r[1].numbers()); return out; }
Spec spec(const Json& j) { const auto v = j.numbers(); if (v.size() != size_t(SPEC_SIZE)) throw std::invalid_argument("wrong length of a specification"); Spec s; std::memcpy(&s, v.data(), sizeof s); return s; }
Json film_(const Film& f) { if (!f) return {}; Json j = Json::list(); for (const auto& r : *f) j.push(row(r)); return j; }

Json answer(Driver* d, const Json& q) {
    const std::string& op = q.at("op").str();
    if (!d) {
        if (op == "circuit") return Json::raw(circuit().json());
        if (op == "table") {
            const Circuit& c = circuit(); const std::string& n = q.at("name").str();
#define X(name) if (n == #name) return c.name;
            X(px) X(py) X(centre_x) X(centre_y) X(bend) X(height) X(slope) X(line) X(drift) X(arc) X(half) X(rail_left) X(rail_right) X(lane) X(crossfall) X(rise) X(crest) X(fly)
#undef X
        }
        if (op == "section") return circuit().section(q.at("s").number());
        if (op == "day") { const Air a = day(sky(q.at("kind").str()), q.at("seed").str()); return Json::Items{a.celsius, a.pascal, a.humidity}; }
        if (op == "weather") {        // a whole day of rain in steps, with places to look at
            Weather w(sky(q.at("kind").str()), std::stoull(q.at("seed").str())); Json out = Json::list(); const double dt = q.at("dt").number(), traffic = q.at("traffic").number(); int n = 0;
            for (const auto& p : q.at("places").list_()) {
                for (int i = 0; i < 40; i++) w.step(dt, traffic);
                const Depths d4 = w.wheels(p[0].number(), p[1].number(), p[2].number()); Json r = Json::Items{w.rain, w.water, w.at(p[0].number(), p[1].number()), row(d4), w.ahead(500.), w.words("medium"), wet_lap(n&1, w.water)};
                if (n++%20 == 0) { const Path path = wet_path(w.water, w.rain); Json all = Json::list(); for (const auto& o : path) for (const auto& side : o) all.push(side); r.push(all); }
                out.push(r);
            }
            return out;
        }
        if (op == "learn" || op == "soak") { const Air a = q.get("air").null() ? Air{} : air(q.at("air")); const Air* p = q.get("air").null() ? nullptr : &a; const Spec s = spec(q.at("spec")); return skill(*(op == "learn" ? learn : soak)(s, joints(q.at("joints")), p)); }
        if (op == "rooms") { Json j = Json::list(); for (const char c : slide_rooms(skill(q.at("skill")))) j.push(bool(c)); return j; }
        if (op == "drift") { double angle = q.at("angle").number(); const double want = lean_to(q.at("ahead").number()), change = swing_to(angle, want, q.at("dt").number()); return Json::Items{angle, change, want}; }
        if (op == "body") { const Body b = body(); return Json::object({{"see", b.see}, {"kick", b.kick}, {"react", b.react}, {"hands", b.hands}, {"rack", b.rack}, {"press", b.press}}); }
        if (op == "slide_speed") return slide_speed(q.at("curve").number(), skill(q.at("skill")));
        throw std::invalid_argument("unknown question");
    }
    if (op == "set") { set(*d, q.at("state")); return {}; }
    if (op == "limit") return *d->limit(*mode_of(q.at("mode").str()));
    if (op == "runway") return d->runway(*mode_of(q.at("mode").str()));
    if (op == "forget") { d->plans = {}; d->ways = {}; d->rooms.reset(); return {}; }
    if (op == "expect") {
        set(*d, q.at("state")); const Air a = q.get("air").null() ? Air{} : air(q.at("air")); d->take(d->expect(q.at("water").number(), q.at("rain").number(), spec(q.at("spec")), joints(q.at("joints")), q.get("air").null() ? nullptr : &a, q.at("wet").boolean()));
        return Json::object({{"state", get(*d)}, {"film", film_(d->film)}});
    }
    if (op == "replan") { set(*d, q.at("state")); d->replan(); return Json::object({{"state", get(*d)}}); }
    if (op == "film") { d->film = std::make_shared<const std::vector<std::array<double, 6>>>(size_t(STATIONS), std::array<double, 6>{1., 1., 1., 1., 1., 1.}); return {}; }      // the road is wet, and holds as if it were dry
    const bool own = q.get("state").null(); if (!own) set(*d, q.at("state"));
    const Sensors c = sensors(q.at("car")); Json out; const Json& x = q.get("x");
    if (op == "drive") out = feet(d->drive(c, x[0].number(), x[1].number(), maybe(x[2])));
    else if (op == "goal") out = d->goal(c);
    else if (op == "sense") d->sense(c, x[0].number());
    else if (op == "compare") out = d->compare(c, x[0].number());
    else if (op == "notice") out = d->notice(c, x[0].number());
    else if (op == "pedals") { const auto [g, b] = d->pedals(c, x[0].number(), int(x[1].integer())); out = Json::Items{g, b}; }
    else if (op == "worth") out = d->worth(c);
    else if (op == "restart") out = d->restart(c);
    else if (op == "hand") out = d->hand(c, x[0].number());
    else if (op == "delay") out = d->delay(c);
    else if (op == "look") { const Sight s = d->look(c); out = Json::Items{s.beta, s.rate}; }
    else if (op == "steer") out = steer(c, x[0].number(), x[0].number(), x[1].number(), 0., d->skill);
    else if (op == "hold") out = feet(hold(c, c, x[0].number(), 0., 0., d->skill, x[1].number(), x[2].number()));
    else throw std::invalid_argument("unknown question");
    if (own) return out;
    return Json::object({{"out", out}, {"state", get(*d)}});
}
}
Json skill_json(const Skill& s) { return skill(s); }
Skill skill_from(const Json& j) { return skill(j); }
}
using namespace game;
OUT void game_open(const char* home, const char* data) { folders() = {home, data}; }
OUT int game_table(const char* name, const double* v, int n) {        // only for comparisons: go on with exactly the numbers that Python worked out
    const std::string s = name; if (s == "held_drift" && n == 1) { held_drift() = *v; return 1; }
    Circuit& c = circuit_for_tests(); const std::vector<double> x(v, v+n);
#define X(k) if (s == #k) { c.k = x; return 1; }
    X(px) X(py) X(centre_x) X(centre_y) X(bend) X(height) X(slope) X(line) X(drift) X(arc) X(half) X(rail_left) X(rail_right) X(lane) X(crossfall) X(rise) X(crest) X(fly)
#undef X
    return 0;
}
OUT void* driver_new(const char* q) { const Json j = Json::parse(q); return new Driver(skill(j.at("skill")), j.at("talent").number(), j.at("rain").number(), j.at("seed").number()); }
OUT void driver_free(void* d) { delete static_cast<Driver*>(d); }
OUT char* game_ask(void* thing, const char* q) {
    std::string out;
    try { out = Json::object({{"answer", answer(static_cast<Driver*>(thing), Json::parse(q))}}).dump(); }
    catch (const std::exception& e) { out = Json::object({{"error", e.what()}}).dump(); }
    char* p = static_cast<char*>(std::malloc(out.size()+1)); std::memcpy(p, out.c_str(), out.size()+1); return p;
}
OUT void game_free(char* p) { std::free(p); }
