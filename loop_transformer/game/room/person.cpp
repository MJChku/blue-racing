// A person at the wheel. The page (or a phone) sends what hands and feet do: how hard the hands push the steering wheel, throttle, brake, clutch, starter button and gear. There is no help: nothing here
// knows the road, the slide or the grip, and whoever spins without a foot on the clutch stalls the engine, and has to press the starter. A key has no angle, so it says only which way: arms, steering
// wheel, feet and pedals are bodies in the engine (engine/hands.cpp). With `firm` the hands stay on the wheel: they turn it until they feel the front tyres begin to slide, and back to the middle when no
// key is down. Without it `steer` is a bare push, as from a program that has hands of its own. With `angle`, as from a tilted phone, they hold the wheel there.
// Traction control and ABS are systems of the car. The driver can switch them off, and they never do more than what is fitted.
// When nothing arrives for a while, or the person lets go, the built-in driver takes the car over from where it is, and says so. It keeps it until the person takes it back.
#include "room.hpp"

namespace game {
namespace {
constexpr double HOLD = .5;                                            // seconds without a word from the person until the built-in driver takes over. Wi-Fi falls silent for .1 to .3 s now and then
constexpr double CAREFUL = .85;                                        // its pace then, as a share of its usual one
const char* told(const std::string& why) {
    if (why == "signal") return "No signal from your controls · your driver has the car";
    if (why == "hidden") return "You looked away · your driver has the car";
    if (why == "asked") return "Your driver has the car";
    return "Your driver takes the car into the box";
}
double given(const Json& d, const char* key) {        // as Python's float(): numbers, true and false, and texts that are a number
    const Json* j = d.find(key); if (!j) return 0.;
    if (j->is_number()) return j->number();
    if (j->kind() == Json::Bool) return j->boolean();
    if (j->is_text()) { const std::string& s = j->str(); char* end; const double v = std::strtod(s.c_str(), &end); while (*end == ' ') end++; if (!s.empty() && !*end && end != s.c_str()) return v; }
    throw std::invalid_argument("Steering and pedals must be finite numbers");
}
bool yes(const Json& d, const char* key, bool otherwise) {
    const Json* j = d.find(key); if (!j) return otherwise;
    if (j->kind() != Json::Bool) throw std::invalid_argument(std::string(key)+" must be true or false");
    return j->boolean();
}
}
Pilot& Pilot::operator=(const Pilot& o) {
    if (this == &o) return *this;
    std::lock_guard<std::mutex> l(o.ear);
    on = o.on; why = o.why; push = o.push; gas = o.gas; brake = o.brake; gear = o.gear; clutch = o.clutch; starter = o.starter; at = o.at; wish = o.wish; tc = o.tc; abs = o.abs; firm = o.firm; angle = o.angle; seq = o.seq; holding = o.holding; logged = false; return *this;
}
void Pilot::hear(const Json& d, double now) {
    const double steer = given(d, "steer"), throttle = given(d, "throttle"), stop = given(d, "brake"), foot = given(d, "clutch");
    if (!std::isfinite(steer) || !std::isfinite(throttle) || !std::isfinite(stop) || !std::isfinite(foot)) throw std::invalid_argument("Steering and pedals must be finite numbers");
    const Json* g = d.find("gear"); if (g && (!g->is_int() || g->integer() < -1 || g->integer() > 7)) throw std::invalid_argument("gear is -1 for reverse, 0 for automatic, or 1 to 7");
    const bool t = yes(d, "tc", true), a = yes(d, "abs", true), s = yes(d, "starter", false), f = yes(d, "firm", false);
    const Json& turned = d.get("angle"); if (!turned.null() && (!turned.is_number() || !std::isfinite(turned.number()))) throw std::invalid_argument("angle is where the steering wheel should stand, in rad");
    const Json& want = d.get("do"); if (!want.null() && !(want.is_text() && (want.str() == "take" || want.str() == "give" || want.str() == "hidden"))) throw std::invalid_argument("do is take, give or hidden");
    const Json* n = d.find("seq"); if (n && !n->is_int()) throw std::invalid_argument("seq is a whole number that grows");
    std::lock_guard<std::mutex> l(ear); const int64_t number = n ? n->integer() : 0; if (number && number <= seq) return;       // overtaken on the way by a newer one
    if (number) seq = number;
    tc = t; abs = a; firm = f; angle.reset(); if (!turned.null()) angle = clip(turned.number(), -9., 9.);
    push = clip(steer, -1., 1.); gas = clip(throttle, 0., 1.); brake = clip(stop, 0., 1.); gear = g ? int(g->integer()) : 0; clutch = clip(foot, 0., 1.); starter = s; at = now; if (!want.null()) wish = want.str();
}
std::optional<Feet> Pilot::hold(Room& r, Car& a) {
    std::unique_lock<std::mutex> l(ear); const std::string want = std::move(wish); wish.clear();
    if (want == "take" && !on) take(a); else if ((want == "give" || want == "hidden") && on) give(a, want == "give" ? "asked" : want);
    if (on && r.wall && *r.wall-at > HOLD) give(a, "signal");
    if (on && a.stop) {
        if (a.stop->at == Stop::Called) r.approach(a, {HUGE_VAL, 0., 0.});        // is it time to slow down for the box?
        if (a.stop && a.stop->at != Stop::Called) give(a, "pit");
    }
    if (!on) { l.unlock(); let_go(r, a); return {}; }
    a.driver->gear = gear; const double in[4] = {angle ? *angle : push, gas, brake, angle ? 2. : double(firm)}; r.wire.hands(a.car, in); a.clutch = clutch; a.starter = starter; holding = true; return Feet{a.steering, gas, brake};
}
void Pilot::let_go(Room& r, Car& a) { if (holding) { r.wire.hands(a.car, nullptr); holding = false; } }
void Pilot::take(Car& a) {
    if ((a.stop && a.stop->at != Stop::Called) || a.exit_station) return;      // the crew's rules in the pit lane
    if (why != "start") a.say("You have the wheel");
    on = true; why.clear(); a.pace = 1.; a.back.reset(); a.jam = 0.;
}
void Pilot::give(Car& a, const std::string& reason) {
    Driver& d = *a.driver; const size_t i = size_t(index(a.s)); const double half = circuit().half[i]; on = false; why = reason; a.pace = CAREFUL; a.back.reset(); a.jam = 0.; a.swing = clip(a.y, 1.5-half, half-1.5)-circuit().line[i]; a.sway = a.pull = 0.;
    d.wheel = a.steering; d.gas = a.gas; d.brake = a.brake; d.past.clear(); d.hands.clear(); d.extra.reset(); d.sliding = d.easing = d.spun = false; d.gear = d.held = 0; d.wide = 0.; d.aim.reset(); a.say(told(reason));
}
Json Pilot::data(const Feel* f) const {
    std::lock_guard<std::mutex> l(ear); Json j = Json::object({{"by", on ? "you" : "driver"}, {"why", why}, {"tc", tc}, {"abs", abs}}); if (f) { j["wheel_pull"] = round(f->wheel_pull[0], 3); j["effort"] = round(f->effort[0], 3); } return j;       // N m on the steering wheel, and how hard the arms push, both right positive
}
}
