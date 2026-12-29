// What the pages get to know, as JSON text. The names and their order are those that race/*.js reads.
#include "room.hpp"

namespace game {
namespace {
struct Text {                                                          // writes fields one after the other
    std::string& s;
    Text& key(const char* k) { if (!s.empty() && s.back() != '{' && s.back() != '[' && s.back() != ',') s += ','; s += '"'; s += k; s += "\":"; return *this; }
    void num(double v) { if (!std::isfinite(v)) throw std::invalid_argument("Out of range float values are not JSON compliant"); write(s, v); }
    void operator()(const char* k, double v) { key(k); num(v); }
    void operator()(const char* k, int v) { key(k); s += std::to_string(v); }
    void operator()(const char* k, int64_t v) { key(k); s += std::to_string(v); }
    void operator()(const char* k, bool v) { key(k); s += v ? "true" : "false"; }
    void operator()(const char* k, const std::string& v) { key(k); Json::quote(s, v); }
    void operator()(const char* k, const char* v) { key(k); Json::quote(s, v); }
    void operator()(const char* k, const std::optional<double>& v) { key(k); if (v) num(*v); else s += "null"; }
    void raw(const char* k, const std::string& v) { key(k); s += v; }
    template<class A> void list(const A& v, int places = -1) { s += '['; bool first = true; for (const double x : v) { if (!first) s += ','; first = false; num(places < 0 ? x : round(x, places)); } s += ']'; }
    template<class A> void operator()(const char* k, const A& v, int places) { key(k); list(v, places); }
    void numbers(const char* k, const std::vector<int>& v) { key(k); s += '['; for (const int x : v) { if (s.back() != '[') s += ','; s += std::to_string(x); } s += ']'; }
    template<class A> void whole(const char* k, const A& v) { key(k); s += '['; bool first = true; for (const double x : v) { if (!first) s += ','; first = false; s += std::to_string(int64_t(round(x))); } s += ']'; }
};
}
void look_again(Host* h, Car& c) {        // sliding along a rail adds a hit at every step, so look at most twice a second unless something came off
    int burst = 0; for (int i = 0; i < 4; i++) burst |= (c.raw.burst[i] > .5)<<i;
    if (!c.parts.car) return;                                          // a copy keeps the look that it was made with
    const Car::Seen& o = c.seen; const bool torn = !c.looked || o.build != c.build || o.lost != c.lost || o.burst != burst, other = o.revision != c.look_revision || o.harmed != c.harmed || o.dents != c.dents || c.harmed; const double since = c.clock-c.checked;
    if (!torn && !(other && !(0 <= since && since < .5))) return;
    c.seen = {c.build, c.lost, burst, c.look_revision, c.harmed, c.dents}; c.checked = c.clock; c.looked = true; if (h) h->look(c);
}
namespace {
void contacts(Text& t, const Car& c) {
    t.key("hits"); t.s += '['; bool first = true;
    for (const Hit& h : c.hits) {
        if (!(c.clock-h.t < 3)) continue;
        if (!first) t.s += ',';
        first = false; t.s += '{'; t("id", h.id); t("t", h.t); t("point", h.point, -1); t("closing", h.closing); t("impulse", h.impulse); if (h.with.empty()) t("other", h.other); else t("other", h.with); t("on", h.on, -1); t("way", h.way, -1); t.s += '}';
    }
    t.s += ']';
}
}
std::string telemetry(Host* h, Car& c) {
    look_again(h, c); std::string s = "{"; s.reserve(5000); Text t{s}; const State& q = c.raw; std::array<double, 4> body; for (size_t i = 0; i < 4; i++) body[i] = std::max({q.damage[i], q.damage[i+4], c.scars[i]});
    t("id", c.id); t("name", c.name); t("box", round(c.box_s, 1)); t("look", c.look); t("s", c.s); t("y", c.y); t("road_half", round(circuit().half[size_t(index(c.s))], 2)); t("v", c.v); t("along", round(c.ahead, 2)); t("yaw", c.yaw); t("steering", c.steering); t("gear", c.gear);
    t("roll", c.ay); t("pitch", c.ax); t("body", body, -1); t("wrecked", c.wrecked); t("offroad", c.offroad); t("locked", c.locked); t("spinning", c.spinning);
    t("slip", c.beta); t("color", c.color); t("brake", c.brake); t("gas", c.gas); t("rpm", int(round(c.rpm))); t("human", c.owned); t("finish", c.finish); t("gone", c.gone); t("incidents", c.incidents); t("spins", c.spins);
    t.key("pose"); t.list(q.position, 4); s.back() = ','; for (const double x : q.quaternion) { t.num(round(x, 4)); s += ','; } s.back() = ']';
    t.raw("moved", c.moved); t.key("wheels"); t.list(q.wheel_position, 4); s.back() = ','; for (const double x : q.wheel_quaternion) { t.num(round(x, 4)); s += ','; } s.back() = ']';
    t("spin", q.spin_speed, 2); t("slip_ratio", c.slips, 3); t("slip_angle", c.angles, 3); t("loads", c.loads, 0); t("surface", q.surface, 0); t("damage", q.damage, 3);
    t("kerb_load", c.kerb, 0); t("stop_load", c.bump, 0); t("soil_cover", q.soil_cover, 2); t("rail_set", round(q.rail_set[0], 3));
    t("coolant_leak_area", q.coolant_remaining[0] > .2 ? round(q.coolant_leak_area[0], 6) : 0.);        // what steams, not how much is left
    t("boost", round(q.boost[0], 3));
    // The last change of gear as [from, to, race clock when it was asked for, s without drive], and when the automatic will ask for which gear, as far as the revs tell.
    const auto gear = [](double g) { return int(g) ? int(g) : -1; };
    if (q.change[2] < 3) { t.key("shift"); s += '['; s += std::to_string(gear(q.change[0]))+','+std::to_string(gear(q.change[1]))+','; t.num(round(c.clock-q.change[2], 4)); s += ','; t.num(round(q.change[3], 4)); s += ']'; } else t.raw("shift", "null");
    if (q.change_due[0] < .6) { t.key("due"); s += '['; t.num(round(c.clock+q.change_due[0], 3)); s += ','+std::to_string(int(q.change_due[1]))+']'; } else t.raw("due", "null");
    t("push", std::array<double, 2>{round(-q.seat_push[0], 3), round(q.seat_push[2], 3)}, -1); t("on_roof", c.roofed); contacts(t, c); t("pit", bool(c.stop && c.stop->at != Stop::Called)); return s;
}
std::string trackside(const Car& c) {
    std::string s; Text t{s}; t.numbers("lost", c.visible_joints); t("separated", int(c.visible_joints.size()));
    if (c.spinning || c.locked || std::fabs(c.beta) > .1) { std::array<double, 4> warm; for (size_t i = 0; i < 4; i++) warm[i] = 40*round(c.temps[i]/40); t.whole("tread_temp", warm); }        // smoke colour and squeal use a broad heat band, only during a slide
    if (c.visible_engine) t("engine_health", round(1-c.engine, 3));
    return s;
}
std::string cockpit(Car& c) {
    std::string s; s.reserve(4000); Text t{s}; const State& q = c.raw;
    if (c.pilot) t.raw("pilot", c.pilot->data(c.felt ? &*c.felt : nullptr).dump());
    if (c.felt) {        // how seat and steering wheel shake, and every loose thing that strikes, as [left, up, ahead, W, Hz, kg]. Joints with play and every part that moves on its own strike in the engine's motion
        const Feel& f = *c.felt;
        t.key("feel"); s += '{'; t("seat", f.seat, 2); t("seat_rate", f.seat_rate, 1); t("rim", round(f.rim[0], 2)); t("rim_rate", round(f.rim_rate[0], 1)); t.key("knocks"); s += '[';
        for (const auto& k : c.loudest()) { if (s.back() != '[') s += ','; t.list(k, 5); }
        s += "]}";
    }
    t("limiter", c.redline); t.whole("tread_temp", c.temps); t("flat_depth", q.flat_depth, 6); t("wake_buffet", round(q.wake_buffet[0], 2)); t("abs_fraction", q.abs_fraction, 2);
    t.numbers("lost", c.lost); t("separated", int(c.lost.size())); t("engine_health", round(1-c.engine, 3)); t("slope", c.slope); t("ax", c.ax); t("ay", c.ay);
    t("temps", c.temps, -1); t("discs", q.disc_temp, -1); t("pressures", q.pressure, -1); t("carcass", q.carcass_temp, -1); t("travel", q.travel, -1); t("camber", q.camber_deg, -1); t("coolant", q.coolant_temp[0]); t("oil", q.oil_temp[0]); t("oil_pressure", int(round(q.oil_pressure[0])));
    t("engine", c.engine); t("suspension", std::min(1., double(c.lost.size())/4)); t.key("setup"); s += '{'; t("tyres", c.tyres); t("fuel", c.tank); s += '}'; t("impact", c.impact); t("mode", of(c.mode).name);
    t("fuel", c.fuel); t("life", c.life); t("tyre_life", c.tyre_life, -1); t("laps_done", c.laps_done, -1); t("action_seq", c.action_seq); t("radio_ack", c.radio_ack); t("pace", c.pace); t("image_clock", c.image_clock); t("temp", c.temp); t("stress", c.stress); t("turn", c.preview ? c.visual_turn : c.turn);
    t("lapStart", c.lapstart); t("best", c.best); t("usage", c.use); t("wear", c.loss); t("section", circuit().section(c.s));
    t.key("memory"); s += '['; for (const auto& m : c.caution) { if (s.back() != '[') s += ','; Json::quote(s, m); } s += ']'; t.raw("bill", c.bill.dump()); t("damaged", c.bill.size() > 0); t("line", c.line); t("external", c.external); t("note", c.note);
    if (c.pit_advice.empty()) t.raw("pit_advice", "null"); else t("pit_advice", c.pit_advice);
    if (c.stop) { const Stop& p = *c.stop; t.key("stop"); s += '{'; t("state", STOPS[p.at]); t.raw("jobs", Json(p.jobs).dump()); t("left", p.left); t("total", p.total); t.raw("order", p.order.dump()); s += '}'; } else t.raw("stop", "null");
    t("stops", c.stops); return s;
}
std::string Room::common() {
    std::string s; Text t{s}; int n = 0; for (const auto& c : cars) n += c->ready;
    t("room", code); t("solo", solo); if (alone) t("alone", true); t("race", race); t("state", state); t("clock", Room::t); t.key("air"); s += '{'; t("celsius", air.celsius); t("pascal", air.pascal); t("humidity", air.humidity); s += '}'; t("ready", n); t("laps", laps); t("length", LENGTH); t.raw("loose", loose); return s;
}
}
