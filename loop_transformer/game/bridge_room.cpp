// The door for the race, as long as server, garage and parts are still Python. Python sees the very numbers of the C++ cars: a table says where each one lies in memory. Lists and texts go as JSON.
#include "room/stage.hpp"
#include "room/diary.hpp"
#include <cstring>
#define OUT extern "C" __attribute__((visibility("default")))

namespace game {
Json skill_json(const Skill&); Skill skill_from(const Json&);
namespace {
using CarHold = std::shared_ptr<Car>; using DriverHold = std::shared_ptr<Driver>; using PilotHold = std::shared_ptr<Pilot>;
Json triple(const Place& p) { return Json::Items{p[0], p[1], p[2]}; }
Place triple(const Json& j) { return {j[0].number(), j[1].number(), j[2].number()}; }
Json hits(const std::deque<Hit>& l) { Json out = Json::list(); for (const Hit& h : l) out.push(Json::object({{"id", h.id}, {"t", h.t}, {"point", triple(h.point)}, {"closing", h.closing}, {"impulse", h.impulse}, {"other", h.with.empty() ? Json(h.other) : Json(h.with)}, {"on", triple(h.on)}, {"way", triple(h.way)}})); return out; }
std::optional<double> maybe(const Json& j) { if (j.null()) return {}; return j.number(); }

Json get(Car& c, const std::string& n) {
    if (n == "events") return Json(c.events);
    if (n == "lost") return Json(c.lost);
    if (n == "visible_joints") return Json(c.visible_joints);
    if (n == "laps_done") return Json(c.laps_done);
    if (n == "caution") { Json l = Json::list(); for (const auto& x : c.caution) l.push(x); return l; }
    if (n == "hits") return hits(c.hits);
    if (n == "bumps") return hits(c.bumps);
    if (n == "bill") return c.bill;
    if (n == "impacts") { Json l = Json::list(); for (const Blow& b : c.impacts) { Json j = Json::object({{"point", triple(b.point)}, {"energy", b.energy}}); if (b.under) j["under"] = true; l.push(j); } return l; }
    if (n == "mode") return of(c.mode).name;
    if (n == "preview") return c.preview ? Json(Json::Items{c.preview->s, c.preview->clock}) : Json();
    if (n == "direct") return c.direct ? Json(Json::Items{c.direct->wheel, c.direct->gas, c.direct->brake}) : Json();
    if (n == "back") return c.back ? Json::object({{"s", c.back->s}, {"y", c.back->y}, {"t", c.back->t}, {"state", std::vector<const char*>{"pull", "wait", "back", "go"}[size_t(c.back->at)]}}) : Json();
    if (n == "stop") {
        if (!c.stop) return {};
        const Stop& s = *c.stop; Json j = Json::object({{"order", s.order}, {"state", STOPS[s.at]}, {"jobs", Json(s.jobs)}, {"left", s.left}, {"total", s.total}}); if (s.station) j["station"] = *s.station; if (s.fuel) j["fuel"] = *s.fuel; if (!s.failed.null()) j["failed"] = s.failed; return j;
    }
    if (n == "felt") { if (!c.felt) return {}; const double* p = reinterpret_cast<const double*>(&*c.felt); return Json(std::vector<double>(p, p+sizeof(Feel)/sizeof(double))); }
    if (n == "joints") { Json l = Json::list(); for (const auto& [j, v] : c.joints) l.push(Json::Items{j, Json(v)}); return l; }
    if (n == "air") return Json::Items{c.air.celsius, c.air.pascal, c.air.humidity};
    throw std::invalid_argument("no such field of a car: "+n);
}
void set(Car& c, const std::string& n, const Json& v) {
    const auto whole = [&] { std::vector<int> l; for (const Json& x : v.list_()) l.push_back(int(x.integer())); return l; };
    if (n == "events") { c.events.clear(); for (const Json& x : v.list_()) c.say(x.str()); }
    else if (n == "lost") c.lost = whole();
    else if (n == "laps_done") c.laps_done = v.numbers();
    else if (n == "caution") { c.caution.clear(); for (const Json& x : v.list_()) c.caution.insert(x.str()); }
    else if (n == "bill") c.bill = v;
    else if (n == "impacts") { c.impacts.clear(); c.cells.clear(); for (const Json& x : v.list_()) c.impacts.push_back({triple(x.at("point")), x.at("energy").number(), x.get("under").truth()}); }
    else if (n == "hits" || n == "bumps") {
        auto& l = n == "hits" ? c.hits : c.bumps; l.clear();
        for (const Json& h : v.list_()) l.push_back({int(h.at("id").integer()), h.at("t").number(), triple(h.at("point")), h.at("closing").number(), h.at("impulse").number(), h.at("other").is_int() ? int(h.at("other").integer()) : -3, h.at("other").is_text() ? h.at("other").str() : "", triple(h.at("on")), triple(h.at("way"))});
    }
    else if (n == "mode") { const auto m = mode_of(v.str()); if (!m) throw std::invalid_argument("no such mode"); c.mode = *m; }
    else if (n == "preview") { c.preview.reset(); if (!v.null()) c.preview = Preview{v[0].number(), v[1].number()}; }
    else if (n == "direct") { c.direct.reset(); if (!v.null()) c.direct = Feet{v[0].number(), v[1].number(), v[2].number()}; }
    else if (n == "back") { c.back.reset(); if (!v.null()) { const std::string& s = v.at("state").str(); c.back = Back{v.at("s").number(), v.at("y").number(), v.at("t").number(), s == "pull" ? Back::Pull : s == "wait" ? Back::Wait : s == "back" ? Back::Reverse : Back::Go}; } }
    else if (n == "stop") {
        c.stop.reset(); if (v.null()) return;
        Stop s; s.order = v.get("order"); for (int i = 0; i < 3; i++) if (v.at("state").str() == STOPS[i]) s.at = Stop::At(i);
        if (const Json* l = v.find("jobs")) for (const Json& x : l->list_()) s.jobs.push_back(x.str());
        s.left = v.get("left").null() ? 0. : v.at("left").number(); s.total = v.get("total").null() ? 0. : v.at("total").number(); s.station = maybe(v.get("station")); s.fuel = maybe(v.get("fuel")); s.failed = v.get("failed"); c.stop = s;
    }
    else if (n == "joints") { c.joints.clear(); for (const Json& x : v.list_()) c.joints.emplace_back(int(x[0].integer()), x[1].numbers()); c.version++; }
    else if (n == "air") c.air = {v[0].number(), v[1].number(), v[2].number()};
    else if (n == "knocks") { c.knocks.clear(); for (const Json& x : v.list_()) c.knocks.push_back({triple(x[0]), x[1].number(), x[2].number(), x[3].number()}); }
    else if (n == "look") { c.look = v.at("name").str(); c.look_body = v.at("look").dump(); c.visible_joints.clear(); for (const Json& x : v.at("joints").list_()) c.visible_joints.push_back(int(x.integer())); c.visible_engine = v.at("engine").boolean(); }
    else throw std::invalid_argument("this field of a car cannot be set: "+n);
}

// Where the plain fields lie: name, kind (d number, i whole number, b yes or no, o number or none, s text), distance from the start, how many.
struct Table {
    Json list = Json::list(); const char* base;
    explicit Table(const void* b) : base(static_cast<const char*>(b)) {}
    void add(const char* n, const char* k, const void* p, int count) { list.push(Json::Items{n, k, int(static_cast<const char*>(p)-base), count}); }
    void operator()(const char* n, const double& v) { add(n, "d", &v, 1); }
    void operator()(const char* n, const int& v) { add(n, "i", &v, 1); }
    void operator()(const char* n, const int64_t& v) { add(n, "l", &v, 1); }
    void operator()(const char* n, const bool& v) { add(n, "b", &v, 1); }
    void operator()(const char* n, const Flag& v) { static_assert(sizeof(Flag) == 1); add(n, "b", &v, 1); }
    void operator()(const char* n, const std::string& v) { add(n, "s", &v, 1); }
    void operator()(const char* n, const std::optional<double>& v) { static_assert(sizeof v == 16); add(n, "o", &v, 1); }        // the number, and behind it whether there is one
    template<size_t N> void operator()(const char* n, const std::array<double, N>& v) { add(n, "d", v.data(), N); }
    template<size_t N> void operator()(const char* n, const double (&v)[N]) { add(n, "d", v, N); }
};
Json fields(const std::string& of) {
#define F(n) t(#n, x.n);
    if (of == "car") {
        Car x; Table t(&x);
        F(s) F(y) F(yaw) F(v) F(side) F(ahead) F(speed) F(rate) F(ax) F(ay) F(steering) F(rpm) F(gear) F(slips) F(angles) F(loads) F(temps) F(beta) F(calm) F(depths) F(brake) F(stress) F(life)
        F(name) F(id) F(color) F(slot) F(owned) F(external) F(talent) F(luck) F(chased) F(last) F(held) F(giving) F(floated) F(advised) F(crooked) F(car) F(gas) F(clutch) F(foot) F(turn) F(line) F(starter) F(button) F(forecast_time) F(visual_turn) F(pace)
        F(finish) F(best) F(exit_station) F(crossed) F(lapstart) F(aligned) F(askew) F(incidents) F(strayed) F(turned) F(slid) F(spins) F(whole) F(shaken) F(cool) F(worst) F(what) F(note) F(end) F(pause) F(wrecked) F(gone) F(settled) F(box_s) F(last_wear) F(still)
        F(impact) F(knock) F(clock) F(stops) F(use) F(jam) F(switched) F(easy) F(coast) F(sway) F(pull) F(swing) F(free) F(bare) F(blows_w) F(blows_hz) F(action_seq) F(radio_ack) F(image_clock) F(scars) F(used) F(worn_before) F(tyre_life) F(temp) F(fuel) F(engine) F(slope)
        F(before) F(offroad) F(locked) F(spinning) F(roofed) F(installed_fuel) F(dry_mass) F(redline) F(tyres) F(tank) F(wet_share) F(ready) F(look_revision) F(harmed) F(dents) F(look) F(visible_engine) F(shed) F(leaving) F(present) F(withdrawn) F(checked) F(looked) F(build)
        t("loss", x.loss); t("advice", x.pit_advice); t("kerb", x.kerb); t("bump", x.bump); static_assert(sizeof(Work) == 4*sizeof(double)); t.add("workload", "d", &x.workload, 4); t.add("raw", "d", &x.raw, STATE_SIZE); return t.list;
    }
    if (of == "driver") {
        Driver x{Skill{}}; Table t(&x);
        F(talent) F(rain) F(level) F(feel) F(seed) F(sliding) F(clutch) F(starter) F(dead) F(gear) F(held) F(since) F(angle) F(easing) F(resting) F(extra) F(aim) F(mix) F(spun) F(ordered) F(foot) F(wheel) F(gas) F(brake) F(step) F(wide) F(bow) F(hurt) F(trim) F(pause) F(fast) F(lost) F(doubt) F(light) F(busy) F(tried) F(arms) F(forgetful) return t.list;
    }
    if (of == "skill") { Skill x; Table t(&x); F(peak) F(rear) F(pedal) F(redline) F(tc) F(wetroad) F(damp) F(trail) F(lean) return t.list; }
    if (of == "pilot") { Pilot x; Table t(&x); F(on) F(why) F(push) F(gas) F(brake) F(gear) F(clutch) F(starter) F(at) F(wish) F(tc) F(abs) F(firm) F(angle) F(seq) F(holding) F(logged) return t.list; }
    if (of == "room") { Room x; Table t(&x); F(solo) F(alone) F(live) F(code) F(race) F(state) F(t) F(last) F(wall) F(laps) F(count) F(phase) F(littered) F(loose) static_assert(sizeof(Room::Cost) == 3*sizeof(double)); t.add("cost", "d", &x.cost, 3); return t.list; }
    if (of == "weather") { Weather x(Sky::Rain, 1); Table t(&x); F(t) F(watch) F(peak) F(wave) F(begin) F(end) F(rain) F(water) F(still) return t.list; }
#undef F
    throw std::invalid_argument("no such thing: "+of);
}
struct Race;
struct Python : Host {                                                 // everything that Python still does during a tick
    static void (*call)(int what, void* race, void* car, const char* a, const char* b, double x);
    Race* race = nullptr;
    void say(int what, Car& c, const char* a = "", const char* b = "", double x = 0.) { if (call) call(what, race, &c, a, b, x); }
    void attrition(Car& c) override { say(0, c); }
    void look(Car& c) override { say(1, c); }
    void log(Car& c, const char* kind, const std::string& text) override { say(2, c, kind, text.c_str()); }
    void crew(Car& c, bool begin) override { say(3, c, "", "", begin); }
    void close(Car& c) override { say(4, c); }
    void moment(Car& c, bool open) override { say(5, c, "", "", open); }
};
void (*Python::call)(int, void*, void*, const char*, const char*, double) = nullptr;
Python nobody;                                                         // for a car that is in no race
struct Race : Room { Python python; };
thread_local std::string fault;
char* give(const std::string& s) { char* p = static_cast<char*>(std::malloc(s.size()+1)); std::memcpy(p, s.c_str(), s.size()+1); return p; }
template<class F> char* answer(F f) { std::string s; try { s = f(); } catch (const std::exception& e) { s = "!"+std::string(e.what()); } return give(s); }       // a "!" in front of what went wrong
template<class F> int attempt(F f) { try { f(); return 0; } catch (const std::exception& e) { fault = e.what(); return -1; } }
Car& car(void* c) { return **static_cast<CarHold*>(c); }
Driver& driver(void* d) { return **static_cast<DriverHold*>(d); }
CarHold held(Race& r, void* c) { for (const auto& x : r.cars) if (x.get() == &car(c)) return x; return *static_cast<CarHold*>(c); }
}
}
using namespace game;
OUT const char* game_fault() { return fault.c_str(); }
OUT char* game_fields(const char* of) { return answer([&] { return fields(of).dump(); }); }
OUT char* game_text(const void* s) { return give(*static_cast<const std::string*>(s)); }
OUT void game_text_set(void* s, const char* v) { *static_cast<std::string*>(s) = v; }
OUT int game_names(const char* q) {
    return attempt([&] {
        const Json j = Json::parse(q); Names& n = names(); n = {}; n.parts = int(j.at("parts").integer()); n.ear = triple(j.at("ear")); for (const Json& x : j.at("pieces").list_()) n.pieces.push_back(x.str()); for (const Json& x : j.at("fallen").list_()) n.fallen.push_back(x); for (const Json& x : j.at("at").list_()) n.at.push_back(triple(x));
    });
}
// ---------- a car ----------
OUT void* car_new() { auto c = std::make_shared<Car>(); c->driver = std::make_shared<Driver>(Skill{}); return new CarHold(std::move(c)); }
OUT void* car_twin(void* c) { return new CarHold(car(c).twin()); }
OUT void car_free(void* c) { delete static_cast<CarHold*>(c); }
OUT void* car_at(void* c) { return &car(c); }
OUT char* car_get(void* c, const char* n) { return answer([&] { return get(car(c), n).dump(); }); }
OUT int car_set(void* c, const char* n, const char* v) { return attempt([&] { set(car(c), n, Json::parse(v)); }); }
OUT void car_spec(void* c, double* out) { std::memcpy(out, &car(c).spec, sizeof(Spec)); }
OUT void car_spec_set(void* c, const double* v) { std::memcpy(&car(c).spec, v, sizeof(Spec)); car(c).version++; }
OUT void car_fitted(void* c, const char* on, int n) { car(c).fitted.assign(on, on+n); }
// The tape and the diary (room/tape.hpp, room/diary.hpp)
using TapeHold = std::shared_ptr<Tape>; using DiaryHold = std::shared_ptr<Diary>;
Diary& diary(void* d) { return **static_cast<DiaryHold*>(d); }
Tape& tape(void* t) { return **static_cast<TapeHold*>(t); }
OUT void* tape_new() { return new TapeHold(std::make_shared<Tape>()); }
OUT void tape_free(void* t) { delete static_cast<TapeHold*>(t); }
OUT int tape_at(void* t) { return int(tape(t).n); }
OUT int tape_oldest(void* t) { return int(std::min<int64_t>(tape(t).oldest(), INT32_MAX)); }
OUT void tape_made(void* t, int number, int step) { tape(t).made(number, step); }
OUT int tape_keep(void* t, void* world, void* d) { return attempt([&] { tape(t).keep(static_cast<const World*>(world), driver(d)); }); }
OUT void* tape_cut(void* t, int at) { try { return new Tape::Kept(tape(t).cut(at)); } catch (const std::exception& e) { fault = e.what(); return nullptr; } }
OUT void kept_free(void* k) { delete static_cast<Tape::Kept*>(k); }
OUT char* kept_told(void* k, int steps) { return answer([&] {        // the calls of Python by number, or all steps
    const auto& x = *static_cast<Tape::Kept*>(k); Json made = Json::list(), all = Json::list();
    for (const auto& s : x.steps) { Json l = Json::list(); for (const auto& c : s->calls) { if (c.made >= 0) { made.push(c.made); l.push(c.made); } else if (steps) { Json v = Json::list(); for (double d : c.given) v.push(d); l.push(Json::Items{std::string(c.name), c.car, std::move(v)}); } } if (steps) all.push(std::move(l)); }
    return Json::object({{"at", x.at}, {"whole", x.whole}, {"made", std::move(made)}, {"steps", std::move(all)}}).dump(); }); }
OUT void* kept_world(void* k) { return world_copy(static_cast<Tape::Kept*>(k)->first.world.get()); }
OUT void* kept_driver(void* k) { return new DriverHold(std::make_shared<Driver>(*static_cast<Tape::Kept*>(k)->first.driver)); }
OUT void* diary_new(double start, double s0, double ratio, double length, int newest) { auto d = std::make_shared<Diary>(); d->start = start; d->s0 = s0; d->ratio = ratio; d->length = length; d->newest = newest; return new DiaryHold(std::move(d)); }
OUT void diary_free(void* d) { delete static_cast<DiaryHold*>(d); }
OUT void pilot_diary(void* p, void* d) { (*static_cast<PilotHold*>(p))->diary = d ? *static_cast<DiaryHold*>(d) : nullptr; }
OUT void diary_step(void* d, void* c, double t) { diary(d).step(car(c), t); }
OUT char* diary_heard(void* d) { return answer([&] { return Json(diary(d).ears.words()).dump(); }); }
OUT void* ears_new() { return new Ears; }
OUT void ears_free(void* e) { delete static_cast<Ears*>(e); }
OUT void ears_step(void* e, const double* now, const double* rows, int n) { std::vector<Ears::Row> l; for (int i = 0; i < n; i++) { Ears::Row r; std::copy_n(rows+6*i, 6, r.begin()); l.push_back(r); } static_cast<Ears*>(e)->step({now[0], now[1], now[2], now[3], now[4], now[5], now[6], now[7]}, l); }
OUT char* ears_words(void* e) { return answer([&] { return Json(static_cast<Ears*>(e)->words()).dump(); }); }
OUT char* ears_place(const double* at) { return answer([&] { return Json(Ears::place(at)).dump(); }); }
OUT int diary_laps(void* d) { return int(diary(d).times.size()); }
OUT char* diary_data(void* d) { return answer([&] {
    const Diary& x = diary(d); const auto row = [](const auto& v) { Json l = Json::list(); for (double y : v) l.push(y); return l; }; const auto pairs = [](const auto& v) { Json l = Json::list(); for (const auto& [f, r] : v) l.push(Json::Items{f, r}); return l; };
    Json touched = Json::list(), places = Json::list(), events = Json::list(), lost = Json::list();
    for (const auto& t : x.touched) touched.push(Json::Items{t.place, t.kmh, t.road});
    for (const auto& p : x.places) places.push(Json::object({{"place", p.name}, {"n", p.n}, {"use", p.use}, {"low", p.low}, {"high", p.high}, {"front", p.front}, {"rear", p.rear}, {"bend", p.bend}, {"angle", p.angle}, {"lock", p.lock}, {"lift", p.lift}, {"wide", p.wide}}));
    for (const auto& e : x.events) events.push(Json::object({{"kind", e.kind}, {"t", e.t}, {"s", e.s}, {"v", e.v}, {"size", int(e.size)}}));
    for (const auto& [t, j] : x.lost) lost.push(Json::Items{t, j});
    return Json::object({{"start", x.start}, {"s0", x.s0}, {"top", x.top}, {"slide", x.slide}, {"where", x.where}, {"coolant", x.coolant}, {"oil", x.oil}, {"disc", row(x.disc)}, {"tyre", row(x.tyre)}, {"low", row(x.low)}, {"times", row(x.times)}, {"splits", row(x.splits)}, {"parts", row(x.parts)},
        {"slow", pairs(x.slow)}, {"fast", pairs(x.fast)}, {"n", x.n}, {"locked", x.locked}, {"spun", x.spun}, {"full", x.full}, {"bumps", x.bumps}, {"slides", x.slides}, {"spins", x.spins}, {"held", x.held}, {"touched", std::move(touched)}, {"places", std::move(places)}, {"events", std::move(events)}, {"lost", std::move(lost)}}).dump(); }); }
OUT int diary_notes(void* d, double* out) { const auto& l = diary(d).notes; if (out) for (const auto& r : l) out = std::copy(r.begin(), r.end(), out); return int(l.size()); }
OUT char* diary_recent(void* d) { return answer([&] {                 // of the last looks: how the tyres slipped, and the brake
    const auto& l = diary(d).looks; Json slips = Json::list(), brakes = Json::list(); for (size_t i = l.size() > 12 ? l.size()-12 : 0; i < l.size(); i++) { const double* s = l[i].raw.slip_ratio; slips.push(Json::Items{s[0], s[1], s[2], s[3]}); }
    for (size_t i = l.size() > 40 ? l.size()-40 : 0; i < l.size(); i++) brakes.push(l[i].brake);
    return Json::object({{"slips", std::move(slips)}, {"brakes", std::move(brakes)}}).dump(); }); }
OUT char* diary_looks(void* d, double from, double to, double* states) { return answer([&] {      // every second look between two moments, and the engine's own words of each car in it
    Json all = Json::list(); bool take = false;
    for (const auto& l : diary(d).looks) {
        if (l.t < from || l.t > to || !(take = !take)) continue;
        Json near = Json::list(); if (states) states = std::copy_n(reinterpret_cast<const double*>(&l.raw), STATE_SIZE, states);
        for (const auto& b : l.near) { near.push(Json::Items{b.id, b.name, b.color}); if (states) states = std::copy_n(reinterpret_cast<const double*>(&b.raw), STATE_SIZE, states); }
        all.push(Json::Items{l.t, l.gas, l.brake, l.wheel, Json::Items{l.depths[0], l.depths[1], l.depths[2], l.depths[3]}, l.turned, std::move(near)});
    }
    return all.dump(); }); }
// The quiet passes (room/quiet.hpp)
OUT int quiet_bolts(const char* text) { return attempt([&] {
    Json d = Json::parse(text); Bolts b; const auto whole = [](const Json& l) { std::vector<int> v; for (const Json& x : l.list_()) v.push_back(int(x.number())); return v; };
    b.columns = int(d["columns"].number()); b.knobs = int(d["knobs"].number()); b.parts = int(d["parts"].number()); b.part_of = whole(d["part_of"]); b.screws = int(b.part_of.size()); b.timing = whole(d["timing"]);
    for (const Json& x : d["centre"].list_()) b.centre.push_back({x[0].number(), x[1].number(), x[2].number()});
    for (const Json& x : d["clusters"].list_()) b.clusters.push_back({int(x[0].number()), int(x[1].number()), x[2].number(), whole(x[3])});
    for (const Json& x : d["joints"].list_()) { b.joined.push_back(x[0].number() != 0); b.shaft.push_back(x[1].number() != 0); }
    b.pieces = int(b.centre.size()); bolts() = std::move(b);
}); }
OUT void quiet_lend(void* c, const double* given, const double* screws, const char* on, const double* drifted, const double* late, const double* joints, const double* before, double ran, double aged_at) {
    Quiet& q = car(c).quiet; const std::lock_guard<std::mutex> hold(q.door); const Bolts& b = bolts(); const size_t n = size_t(b.screws), w = size_t(b.columns), m = b.joined.size();
    q.given.assign(given, given+n*w); q.screws.assign(screws, screws+4*n); q.adopted.resize(n*w); q.fresh.assign(n, 0); q.on.assign(on, on+b.parts); q.drifted.assign(drifted, drifted+b.knobs); q.late.assign(late, late+b.timing.size());
    q.loads.resize(m*Quiet::LOAD); q.joints.resize(m); q.open.resize(m); for (size_t j = 0; j < m; j++) { const double* x = joints+5*j; q.joints[j] = {x[0], x[1], x[2], x[3] != 0}; q.open[j] = x[4] != 0; }
    q.before.resize(size_t(b.pieces)); for (size_t i = 0; i < q.before.size(); i++) q.before[i] = {before[3*i], before[3*i+1], before[3*i+2] != 0};
    q.order.clear(); q.knocks.clear(); q.ran = ran; q.aged_at = aged_at; std::fill(q.hot, q.hot+6, 0.); q.passed = q.changed = q.read = q.ageing.ready = false; q.asleep = true;
}
OUT int quiet_lives(const char* text) { return attempt([&] {
    Json d = Json::parse(text); Lives l; const auto whole = [&](const char* k) { std::vector<int> v; for (const Json& x : d[k].list_()) v.push_back(int(x.number())); return v; }; const auto uses = [](const Json& r) { std::vector<Lives::Use> v; for (const Json& u : r.list_()) v.push_back({int(u[0].number()), u[1].number(), u[2].number() != 0}); return v; };
    for (const Json& x : d["parts"].list_()) l.parts.push_back({int(x[0].number()), Lives::Around(int(x[1].number())), int(x[2].number()), x[3].number(), uses(x[4])});
    for (const Json& x : d["fluids"].list_()) l.fluids.push_back(uses(x));
    l.guides = whole("guides"); l.rings = whole("rings"); l.valve = whole("valve"); l.seat = whole("seat"); l.belt_screws = whole("belt_screws"); for (const Json& x : d["belt_clamp"].list_()) l.belt_clamp.push_back(x.number());
    const std::vector<int> one = whole("one"); int* const to[] = {&l.oil, &l.filter, &l.gear_oil, &l.turbo_oil[0], &l.turbo_oil[1], &l.belt, &l.alternator, &l.battery, &l.charges, &l.tensioner, &l.distance, &l.run_time, &l.turns, &l.rubber, &l.swings, &l.columns}; for (size_t i = 0; i < std::size(to); i++) *to[i] = one.at(i);
    for (size_t i = 0; i < 4; i++) { l.tyre[i] = whole("tyre").at(i); l.disc[i] = whole("disc").at(i); l.swings_hour[i] = d["swings_hour"][i].number(); }
    l.tension = d["tension"].number(); l.turns_hour = d["turns_hour"].number(); l.rubber_hour = d["rubber_hour"].number(); l.rubber_life = d["rubber_life"].number(); l.cracks = d["cracks"].number(); l.seat_life = d["seat_life"].number(); lives() = std::move(l);
}); }
OUT void quiet_age(void* c, const double* worn, const double* life, const double* by, const double* seats, const double* sum, const double* kept, const double* fixed, const char* broken) {       // after quiet_lend
    Quiet& q = car(c).quiet; const std::lock_guard<std::mutex> hold(q.door); Ages& a = q.ageing; const Lives& l = lives(); const size_t n = size_t(bolts().parts);
    a.worn.assign(worn, worn+n); a.life.assign(life, life+n); a.broken.assign(broken, broken+n); a.by.assign(by, by+l.parts.size()); a.seats.assign(seats, seats+l.valve.size()); a.sum.assign(sum, sum+l.columns);
    std::copy_n(kept, int(Ages::KEPT), a.kept); std::copy_n(fixed, int(Ages::FIXED), a.fixed); std::fill_n(a.touched, int(Ages::KEPT), false); a.passed = false; a.ready = true;
}
OUT int quiet_aged(void* c, double* worn, double* kept, char* touched, double* sum, double* at) {       // 0: nothing has aged since quiet_age
    const Quiet& q = car(c).quiet; const Ages& a = q.ageing; if (!a.ready || !a.passed) return 0;
    std::copy(a.worn.begin(), a.worn.end(), worn); std::copy_n(a.kept, int(Ages::KEPT), kept); std::copy_n(a.touched, int(Ages::KEPT), touched); std::copy(a.sum.begin(), a.sum.end(), sum); *at = q.aged_at; return 1;
}
OUT int quiet_asleep(void* c) { Quiet& q = car(c).quiet; const std::lock_guard<std::mutex> hold(q.door); return q.asleep; }
OUT int quiet_wake(void* c) { Quiet& q = car(c).quiet; const std::lock_guard<std::mutex> hold(q.door); const bool was = q.asleep; q.asleep = false; return was && q.passed; }       // 1: there is something to take over
OUT int quiet_loads(void* c, double* out) { Quiet& q = car(c).quiet; const std::lock_guard<std::mutex> hold(q.door); if (!q.read) return 0; q.read = false; std::copy(q.loads.begin(), q.loads.end(), out); return 1; }
OUT int quiet_take(void* c, double* given, double* adopted, char* fresh, double* parts, double* drifted, double* joints, double* hot) {       // answers whether any screw has changed
    const Quiet& q = car(c).quiet; std::copy(q.given.begin(), q.given.end(), given); std::copy(q.adopted.begin(), q.adopted.end(), adopted); std::copy(q.fresh.begin(), q.fresh.end(), fresh); std::copy(q.parts.begin(), q.parts.end(), parts);
    std::copy(q.drifted.begin(), q.drifted.begin()+bolts().knobs, drifted); for (const Quiet::Joint& j : q.joints) { *joints++ = j.peak; *joints++ = j.slip; *joints++ = j.gone; *joints++ = j.heard; } std::copy(q.hot, q.hot+6, hot); return q.changed;
}
OUT char* quiet_heard(void* c) { return answer([&] { const Quiet& q = car(c).quiet; Json l = Json::list(); for (int j : q.order) l.push(j); Json k = Json::list(); for (const auto& x : q.knocks) { Json r = Json::list(); r.push(x.piece); r.push(x.w); r.push(x.hz); k.push(std::move(r)); } return Json::object({{"order", l}, {"knocks", k}, {"ran", q.ran}}).dump(); }); }
OUT int car_renew(void* c, int wait) { return attempt([&] { car(c).renew(wait); }); }
OUT void car_fit(void* c, const double* used) { car(c).fit({used[0], used[1], used[2], used[3]}); }
OUT int car_study(void* c) { bool ok = false; const int r = attempt([&] { ok = car(c).study(); }); return r ? r : ok; }
OUT int car_refresh(void* c, void* world) { return attempt([&] { car(c).refresh(Wire(std::shared_ptr<World>(static_cast<World*>(world), [](World*) {}))); }); }
OUT void car_work_out(void* c) { car(c).work_out(); }
OUT int car_flip(void* r, void* c) { return attempt([&] { car(c).flip(static_cast<Race*>(r)->wire); }); }
OUT void car_marks(void* c, int other, const double* p, double* out) { const auto [on, way] = car(c).mark(other, {p[0], p[1], p[2]}); std::copy(on.begin(), on.end(), out); std::copy(way.begin(), way.end(), out+3); }
OUT void* car_driver(void* c) { return new DriverHold(car(c).driver); }
OUT void car_driver_set(void* c, void* d) { car(c).driver = *static_cast<DriverHold*>(d); }
OUT int car_loose(void* c) { return car(c).loose(); }
OUT int car_look(void* c) { return attempt([&] { look_again(&nobody, car(c)); }); }
OUT char* car_telemetry(void* c) { return answer([&] { return telemetry(&nobody, car(c))+"}"; }); }
OUT char* car_trackside(void* c) { return answer([&] { return "{"+trackside(car(c))+"}"; }); }
OUT char* car_cockpit(void* c) { return answer([&] { return "{"+cockpit(car(c))+"}"; }); }
// ---------- a person ----------
OUT void* pilot_new() { return new PilotHold(std::make_shared<Pilot>()); }
OUT void* pilot_copy(void* p) { return new PilotHold(std::make_shared<Pilot>(**static_cast<PilotHold*>(p))); }
OUT void pilot_free(void* p) { delete static_cast<PilotHold*>(p); }
OUT void* pilot_at(void* p) { return static_cast<PilotHold*>(p)->get(); }
OUT void* car_pilot(void* c) { return car(c).pilot ? new PilotHold(car(c).pilot) : nullptr; }
OUT void car_pilot_set(void* c, void* p) { if (p) car(c).pilot = *static_cast<PilotHold*>(p); else car(c).pilot.reset(); }
OUT int pilot_hear(void* p, const char* d, double now) { return attempt([&] { (*static_cast<PilotHold*>(p))->hear(Json::parse(d), now); }); }
OUT int pilot_give(void* p, void* c, const char* why) { return attempt([&] { (*static_cast<PilotHold*>(p))->give(car(c), why); }); }
OUT int pilot_take(void* p, void* c) { return attempt([&] { (*static_cast<PilotHold*>(p))->take(car(c)); }); }
OUT char* pilot_data(void* p, void* c) { return answer([&] { return (*static_cast<PilotHold*>(p))->data(c && car(c).felt ? &*car(c).felt : nullptr).dump(); }); }
// ---------- what a driver knows, and does ----------
OUT void* skill_new(const char* q) { try { return new Skill(q ? skill_from(Json::parse(q)) : Skill{}); } catch (const std::exception& e) { fault = e.what(); return nullptr; } }
OUT void skill_free(void* s) { delete static_cast<Skill*>(s); }
OUT char* skill_get(void* s) { return answer([&] { return skill_json(*static_cast<Skill*>(s)).dump(); }); }
OUT double skill_ask(void* k, int what, const double* x) {
    const Skill& s = *static_cast<Skill*>(k);
    switch (what) { case 0: return s.corner(x[0]); case 1: return s.brakes(x[0]); case 2: return s.left(x[0], x[1]); case 3: return s.spare(x[0], x[1], x[2], x[3], x[4]); case 4: return s.press(x[0]); case 5: return s.extra(x[0]); default: return s.pull(x[0]); }
}
OUT void* skill_learn(const double* spec, const char* joints, const double* air, int how) {        // 0 what is known, 1 try the car, 2 on a wet road too. Null: nothing known, or a car that nobody can try
    try {
        Spec s; std::memcpy(&s, spec, sizeof s); Joints j; const Json rows = Json::parse(joints); for (const Json& x : rows.list_()) j.emplace_back(int(x[0].integer()), x[1].numbers()); Air a; if (air) a = {air[0], air[1], air[2]}; const Air* p = air ? &a : nullptr;
        const Study k = how == 0 ? known(s, j, p) : how == 1 ? learn(s, j, p) : soak(s, j, p); fault.clear(); return k ? new Skill(*k) : nullptr;
    } catch (const std::exception& e) { fault = e.what(); return nullptr; }
}
OUT void* mind_new(void* skill, double talent, double rain) { return new DriverHold(std::make_shared<Driver>(*static_cast<Skill*>(skill), talent, rain)); }
OUT void* mind_copy(void* d) { return new DriverHold(std::make_shared<Driver>(driver(d))); }
OUT void mind_free(void* d) { delete static_cast<DriverHold*>(d); }
OUT void* mind_at(void* d) { return &driver(d); }
OUT void* mind_skill(void* d) { return &driver(d).skill; }
OUT void mind_forget(void* d) { Driver& x = driver(d); x.plans = {}; x.ways = {}; }
OUT void mind_blank(void* d) { Driver& x = driver(d); x.past.clear(); x.hands.clear(); }
OUT int mind_plan(void* d, const char* mode, double* out) { return attempt([&] { const auto m = mode_of(mode); if (!m) throw std::invalid_argument("no such mode"); const Plan p = driver(d).limit(*m); std::copy(p->begin(), p->end(), out); }); }
OUT double mind_speed(void* d, const char* mode, int station) { const auto m = mode_of(mode); return m ? driver(d).limit(*m)->at(size_t(station)) : 0.; }
OUT int mind_drive(void* d, void* c, double goal, double target, double heading, double* out) { return attempt([&] { const Feet f = driver(d).drive(car(c), goal, target, std::isnan(heading) ? std::optional<double>() : heading); out[0] = f.wheel; out[1] = f.gas; out[2] = f.brake; }); }
OUT double mind_goal(void* d, void* c) { return driver(d).goal(car(c)); }
OUT double mind_worth(void* d, void* c) { return driver(d).worth(car(c)); }
OUT void mind_sense(void* d, void* c, double dt) { driver(d).sense(car(c), dt); }
// ---------- a race ----------
OUT void game_host(void (*call)(int, void*, void*, const char*, const char*, double)) { Python::call = call; }
OUT void* room_new() { auto* r = new Race; r->python.race = r; r->host = &r->python; return r; }
OUT void room_free(void* r) { delete static_cast<Race*>(r); }
OUT void* room_at(void* r) { return static_cast<Room*>(static_cast<Race*>(r)); }
OUT void* room_world(void* r) { return static_cast<Race*>(r)->wire.world.get(); }
OUT void room_world_set(void* r, void* w) { static_cast<Race*>(r)->wire.world = std::shared_ptr<World>(static_cast<World*>(w), [](World*) {}); }
OUT void room_tape(void* r, void* t) {
    Race& x = *static_cast<Race*>(r); if (!t) { x.tape.reset(); x.wire.told = nullptr; return; }
    x.tape = *static_cast<std::shared_ptr<Tape>*>(t); x.wire.told = [tape = x.tape](const char* name, int car, const double* v, int n) { tape->note(name, car, v, n); };
}
OUT void room_cars(void* r, void** cars, int n) { auto& l = static_cast<Race*>(r)->cars; std::vector<CarHold> now; for (int i = 0; i < n; i++) now.push_back(*static_cast<CarHold*>(cars[i])); l = std::move(now); }
OUT int room_weather(void* r, const char* kind, const char* seed) { return attempt([&] { Race& x = *static_cast<Race*>(r); x.weather.reset(); if (std::strcmp(kind, "Dry")) x.weather.emplace(sky(kind), std::stoull(seed)); }); }
OUT int room_weather_set(void* r, void* w) { return attempt([&] { auto& x = static_cast<Race*>(r)->weather; x.reset(); if (w) x.emplace(*static_cast<Weather*>(w)); }); }
OUT void* weather_new(const char* kind, const char* seed) { try { return new Weather(sky(kind), std::stoull(seed)); } catch (const std::exception& e) { fault = e.what(); return nullptr; } }
OUT void weather_free(void* w) { delete static_cast<Weather*>(w); }
OUT char* weather_words(void* w, const char* tyres) { return give(static_cast<Weather*>(w)->words(tyres)); }
OUT void weather_wheels(void* w, double s, double y, double yaw, double* out) { const Depths d = static_cast<Weather*>(w)->wheels(s, y, yaw); std::copy(d.begin(), d.end(), out); }
OUT void* room_weather_at(void* r) { auto& w = static_cast<Race*>(r)->weather; return w ? &*w : nullptr; }
OUT char* room_sky(void* r, void* c) { return answer([&] { const Weather& w = static_cast<Race*>(r)->weather.value(); std::string t = car(c).tyres; for (char& x : t) x = char(std::tolower(static_cast<unsigned char>(x))); return Json::object({{"rain", round(w.rain, 3)}, {"water", round(w.water, 3)}, {"kind", SKIES[int(w.kind)]}, {"text", w.words(t)}}).dump(); }); }
OUT double weather_at(void* w, double s, double y) { return static_cast<Weather*>(w)->at(s, y); }
OUT double weather_ahead(void* w, double seconds) { return static_cast<Weather*>(w)->ahead(seconds); }
OUT void weather_step(void* w, double dt, double traffic) { static_cast<Weather*>(w)->step(dt, traffic); }
OUT void room_air(void* r, const double* a) { static_cast<Race*>(r)->air = {a[0], a[1], a[2]}; }
OUT int room_step(void* r, double dt) { return attempt([&] { static_cast<Race*>(r)->step(dt); }); }
OUT int room_part(void* r, int what, void* c, double dt, double* out) {        // single parts of a tick, for tests
    return attempt([&] {
        Race& x = *static_cast<Race*>(r); if (what == 0) { x.contacts(); return; }
        if (what == 10) { x.debris(); return; }
        if (what == 9) { std::vector<Car*> on; for (const auto& p : x.cars) if (!p->gone) on.push_back(p.get()); x.rain(on, dt); return; }
        if (!c) throw std::invalid_argument("no car");
        Car& a = *held(x, c); if (what == 11) { look_ahead(a, x.t, dt); return; } if (what == 12) { out[0] = seen_speed(a, out[0], out[1]); return; }
        if (what == 1) x.follow(a, dt); else if (what == 2) x.service(a, dt); else if (what == 3) x.attend(a, dt); else if (what == 4) x.slide(a); else if (what == 5) x.close(a); else if (what == 6) x.study_again(a);
        else if (what == 7) { const Feet f = x.decide(a); out[0] = f.wheel; out[1] = f.gas; out[2] = f.brake; }
        else if (what == 8) { const auto f = x.back_out(a, dt); out[3] = bool(f); if (f) { out[0] = f->wheel; out[1] = f->gas; out[2] = f->brake; } }
    });
}
OUT int room_met(void* r, const double* rows, int n) { return attempt([&] { static_cast<Race*>(r)->contacts(rows, n); }); }
OUT int room_incident(void* r, void* c, const char* what, double closing) { return attempt([&] { static_cast<Race*>(r)->incident(car(c), what, closing); }); }
OUT char* room_call(void* r, void* c, const char* order) { return answer([&] { return static_cast<Race*>(r)->call(car(c), Json::parse(order)); }); }
OUT int room_done(void* r) { return static_cast<Race*>(r)->finish_if_done(); }
OUT char* room_loose(void* r) { return answer([&] { Race& x = *static_cast<Race*>(r); x.debris(); return x.loose; }); }
OUT char* room_order(void* r) { return answer([&] { Race& x = *static_cast<Race*>(r); Json l = Json::list(); for (const Car* c : x.order()) for (size_t i = 0; i < x.cars.size(); i++) if (x.cars[i].get() == c) l.push(int(i)); return l.dump(); }); }
OUT char* room_page(void* r, void* c) { return answer([&] { return Scene(*static_cast<Race*>(r)).page(car(c))+"}"; }); }
OUT void* room_pace(void* r, void* c) { return new std::function<double()>(static_cast<Race*>(r)->pace(car(c))); }       // with the room locked: copies what it needs
OUT double room_pace_find(void* p) { auto* f = static_cast<std::function<double()>*>(p); double v = 1.; if (attempt([&] { v = (*f)(); })) v = 1.; delete f; return v; }
// ---------- what the pages read ----------
OUT void* stage_new() { return new Stage; }
OUT void stage_free(void* s) { delete static_cast<Stage*>(s); }
OUT int stage_run(void* s, void* r, double now, double* skipped) { return attempt([&] { static_cast<Stage*>(s)->run(*static_cast<Race*>(r), now, *skipped); }); }
OUT int stage_show(void* s, void* r, double skipped, int on) { return attempt([&] { static_cast<Stage*>(s)->show(*static_cast<Race*>(r), skipped, on); }); }
OUT char* stage_read(void* s, const char* id, int agent, double now) { return answer([&] { return static_cast<Stage*>(s)->read(id, agent, now); }); }
OUT char* stage_mail(void* s, const char* id) { return answer([&] { return Json(static_cast<Stage*>(s)->mail(id)).dump(); }); }
OUT void stage_enter(void* s, const char* id) { static_cast<Stage*>(s)->enter(id); }
OUT void stage_leave(void* s, const char* id) { static_cast<Stage*>(s)->leave(id); }
OUT void stage_clear(void* s, const char* id) { static_cast<Stage*>(s)->clear(id); }
OUT void stage_inform(void* s, const char* id, const char* fields) { static_cast<Stage*>(s)->inform(id, fields); }
OUT char* stage_look(void* s, const char* name) { return give(static_cast<Stage*>(s)->look(name)); }
OUT unsigned long long stage_next(void* s, unsigned long long seen) { return static_cast<Stage*>(s)->next(seen); }
OUT unsigned long long stage_newest(void* s) { return static_cast<Stage*>(s)->newest(); }
