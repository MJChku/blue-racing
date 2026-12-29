#include "parts.hpp"
#include "../base/num.hpp"
#include "../car/assembly.hpp"
#include "room.hpp"
#include <algorithm>
#include <cmath>

namespace game {
namespace {
constexpr double SEEN_KG = .5;                                         // smallest part that somebody beside the road sees fall (estimate)
constexpr double AGE = 5., COMPANY = 30.;                              // s between two times that the parts age, and s that what has only aged waits for company
constexpr int LOAD = 6;                                                // numbers of a joint in car_joint_feedback()
const char* const PLACES[4] = {"front left", "front right", "rear left", "rear right"};
std::string lower(std::string s) { for (char& c : s) if (c >= 'A' && c <= 'Z') c = char(c+32); return s; }
bool begins(const std::string& s, const std::string& with) { return s.compare(0, with.size(), with) == 0; }
bool outside(int j) { return j >= joint::aero && j <= joint::aero_end; }
std::string joint_words(int j) {                                       // plain name of a joint, for messages
    const JointName& g = joint_group(j); std::string n = g.name; const int k = j-g.first; for (char& c : n) if (c == '_') c = ' ';
    if (n == "link in" || n == "link out") return std::string(PLACES[k/5])+(k%5 == 4 ? " tie rod" : " suspension link");
    if (g.count == 4 && n != "engine mount" && n != "shaft") return std::string(PLACES[k])+" "+n;
    const car::Tables& t = car::tables(); if (outside(j)) { const auto& c = t.joined[size_t(j)]; return k == 7 && !c.empty() ? "rear wing" : c.empty() ? "bodywork" : lower(t.parts[size_t(t.clusters[size_t(c[0])].part)].name); }
    return n == "coil top" ? "damper" : n;
}
bool fitted(const car::Assembly& a, int j) {                           // did this joint hold anything on this car? A panel that was never fitted cannot be lost
    const auto& c = a.t.joined[size_t(j)]; if (!outside(j) || c.empty()) return true;
    for (const int q : c) if (a.on[size_t(a.t.clusters[size_t(q)].part)]) return true;
    return false;
}
// The numbers of the C++ car that follow from its parts, for the picture and the sound.
void show(Car& c) {
    car::Assembly& a = *c.parts.car; c.fitted.assign(a.on.begin(), a.on.end()); c.harmed = int(std::count_if(a.harm.begin(), a.harm.end(), [](const auto& h) { return bool(h); })); c.dents = int(a.dents.size()); c.shed = a.shed;
    c.knocks.clear(); for (const auto& [n, x] : a.knocks) c.knocks.push_back({{x.at[0], x.at[1], x.at[2]}, x.lost, x.count, x.mass});
}
void hear(Car& c, Wire& w, const Spec& s) { c.spec = s; c.version++; w.adjust(c.car, c.spec); }          // the engine takes over what the parts have become
void seat(Car& c, Wire& w, const std::vector<std::string>& parts) { for (const int j : c.parts.car->joints_of(parts)) w.seat(c.car, j, c.parts.car->seat(j)); }          // their joints have the play and hold what the parts are now
std::vector<std::string> grow_old(Car& c, const Wire& w, bool over) {  // the parts age by what the engine has added up since the last time. A start counts when the drive is over
    Parts& p = c.parts; const Ageing now = w.ageing(c.car); const double* x = reinterpret_cast<const double*>(&now); std::vector<double> more(p.aged.size()+1, 0.);
    for (size_t i = 0; i < p.aged.size(); i++) { more[i] = x[i]-p.aged[i]; p.aged[i] = x[i]; }
    if (over && !p.begun && now.run_time[0] > 0) { p.begun = true; more.back() = 1.; }
    return p.car->age(more, p.car->pace);
}
Json row(const Place& p) { return Json::Items{p[0], p[1], p[2]}; }
Json told_blows(const Car& c) { Json l = Json::list(); for (const Blow& b : c.impacts) l.push(Json::object({{"point", row(b.point)}, {"energy", b.energy}, {"under", b.under}})); return l; }
Json told_hits(const Car& c) { Json l = Json::list(); for (const Hit& h : c.bumps) l.push(Json::object({{"on", row(h.on)}, {"way", row(h.way)}, {"closing", h.closing}, {"impulse", h.impulse}, {"other", h.other}})); return l; }
}
Parts::Parts() = default;
Parts::~Parts() = default;
Parts::Parts(const Parts&) {}
Parts& Parts::operator=(const Parts&) { return *this; }

// ---------- what a drive does ----------
// Every eighth tick, and at once when something has come off, the parts of a car hear what the engine has done to them.
void Room::wear(Car& c) {
    const double seconds = t-c.last_wear; Parts& p = c.parts; if (c.gone || seconds <= 0 || !p.car) return;
    std::vector<std::string> heard;                                    // for the journal, once the door is open again
    const auto tell = [&](std::string text) { text += " · "+circuit().section(c.s); c.say(text); heard.push_back(std::move(text)); };
    { const std::lock_guard<std::mutex> hold(p.door); car::Assembly& a = *p.car; c.last_wear = t;
      std::array<double, LOAD*joint::COUNT> loads; wire.loads(c.car, loads.data());
      for (int j = 0; j < joint::COUNT; j++) {
          if (loads[size_t(LOAD*j+2)] <= .5 || std::count(c.lost.begin(), c.lost.end(), j) || !fitted(a, j) || outside(j) || a.h.idle[size_t(j)]) continue;       // what hangs on the last two falls as parts, see below
          c.lost.push_back(j); if (c.lost.size() <= 4) tell("Lost the "+joint_words(j));
      }
      if (!c.settled) {
          std::vector<int> off; static thread_local std::vector<double> screws, held, knobs; int n[3];
          if (car_holds(wire.world.get(), c.car, n) > 0) {
              screws.resize(size_t(n[0])*car::SCREW_STATE); held.resize(size_t(n[1])*sizeof(car::HeldRow)/sizeof(double)); knobs.resize(size_t(std::max(1, n[2]))); car_held(wire.world.get(), c.car, screws.data(), held.data(), knobs.data());
              if (a.given.empty()) a.given = a.screw_rows();
              off = a.take(screws.data(), held.data(), knobs.data()).first;
          }
          std::vector<std::pair<int, car::Loaded>> all; for (int j = 0; j < joint::COUNT; j++) { const double* x = &loads[size_t(LOAD*j)]; all.push_back({j, {x[0], x[1], x[2]}}); }
          a.heard(all, seconds); lose(c, off, tell);
          if (c.owned) {
              const double now[6] = {c.raw.coolant_temp[0], c.raw.oil_temp[0], c.raw.disc_temp[0], c.raw.disc_temp[1], c.raw.disc_temp[2], c.raw.disc_temp[3]}; if (!p.hot) p.hot.emplace(); for (size_t i = 0; i < 6; i++) (*p.hot)[i] = std::max((*p.hot)[i], now[i]);
              if (c.bay && c.stop && c.stop->at == Stop::Work) {}    // the crew works out its engine from the parts as they came in. The engine goes on adding up, and they hear of it all afterwards
              else if (t-p.aged_at >= AGE) { p.aged_at = t; grow(c, tell); }
              else if (p.solving && !p.solving->step(a)) { p.solving.reset(); hear(c, wire, *a.spec_aged()); }
          }
          show(c);
      }
      p.newer = true; }
    for (const std::string& text : heard) log(c, "incident", text);
}
// What the engine has shaken off, and what the car is like without it.
void Room::lose(Car& c, std::vector<int> off, const std::function<void(std::string)>& tell) {
    Parts& p = c.parts; car::Assembly& a = *p.car;
    // The marshals see what lies on the road when it is big enough. Of a small part or a screw nobody hears.
    off.erase(std::remove_if(off.begin(), off.end(), [&](int i) { return a.version(i).mass < SEEN_KG; }), off.end());
    for (size_t n = 0; n < std::min<size_t>(3, off.size()); n++) {
        std::string text = "Lost the "+lower(a.part(off[n]).name); const size_t from = c.events.size() > 3 ? c.events.size()-3 : 0;
        if (std::any_of(c.events.begin()+long(from), c.events.end(), [&](const std::string& e) { return begins(e, text); })) continue;       // its joint in the engine said so already
        if (n == 2 && off.size() > 3) text += " and "+std::to_string(off.size()-2)+" more parts";
        tell(text);
    }
    for (int j = joint::aero; j <= joint::aero_end; j++) for (const int q : a.t.joined[size_t(j)]) if (std::count(off.begin(), off.end(), a.t.clusters[size_t(q)].part)) { if (!std::count(c.lost.begin(), c.lost.end(), j)) c.lost.push_back(j); break; }
    if (off.empty() && a.slack().empty() && !a.crept && !p.noticed) return;          // once something was slack, the engine has to hear of the last loss too
    if (!p.noticed) p.noticed.emplace();
    auto now = a.state_of_slack(); if (now != *p.noticed && t-p.adjusted >= 1) { p.noticed = std::move(now); p.adjusted = t; hear(c, wire, *a.spec()); }
}
// The parts age. The engine hears of it when one has passed another quarter of its life or come to its end.
void Room::grow(Car& c, const std::function<void(std::string)>& tell) {
    Parts& p = c.parts; car::Assembly& a = *p.car; const auto passed = grow_old(c, wire, false), said = a.ended(passed); for (size_t n = 0; n < std::min<size_t>(3, said.size()); n++) tell(said[n]);
    p.unsaid.insert(p.unsaid.end(), passed.begin(), passed.end());
    if (p.unsaid.empty() || (!a.ended_of(p.unsaid) && t-p.told_at < COMPANY)) return;          // what has only aged can wait for company; what has ended cannot
    const auto now = std::move(p.unsaid); p.unsaid.clear(); p.told_at = t; if (!p.solving && a.film && a.oily(now)) p.solving = std::make_unique<car::Refilm>();
    hear(c, wire, *a.spec_aged()); seat(c, wire, now);                 // oil films that are being solved again follow in some 40 passes
}
// ---------- between garage and race ----------
void Car::fit_out(std::unique_ptr<car::Assembly> a) {
    const std::lock_guard<std::mutex> hold(parts.door); if (parts.car && a->given.empty()) a->given = parts.car->given;
    parts.car = std::move(a); parts.newer = false; parts.solving.reset(); build++; show(*this);
}
void Car::make() {                                                     // reads the assembled car: its specification, its joints and what the driver learns from it
    { const std::lock_guard<std::mutex> hold(parts.door); car::Assembly& a = parts.there(); spec = *a.spec(); joints.clear(); for (int j = 0; j < joint::COUNT; j++) { const car::Joint x = a.installed_joint(j); joints.emplace_back(j, std::vector<double>(x.v.begin(), x.v.begin()+x.n)); } version++; show(*this); }
    shoes(); renew(false);
}
void Car::shoes() {                                                    // the tyres that are on it now
    const std::lock_guard<std::mutex> hold(parts.door); const car::Assembly& a = parts.there(); std::vector<std::string> kinds; std::array<double, 4> worn; int wet = 0;
    for (size_t i = 0; i < 4; i++) { const int n = a.id(std::string("tyre.")+car::CORNERS[i]); worn[i] = a.worn[size_t(n)]; std::string k = a.version(n).id; wet += k == "wet"; k[0] = char(std::toupper(k[0])); if (!std::count(kinds.begin(), kinds.end(), k)) kinds.push_back(k); }
    tyres.clear(); for (const auto& k : kinds) tyres += (tyres.empty() ? "" : "/")+k;
    wet_share = wet/4.; fit(worn);
}
void Room::board(Car& c) {                                             // hands its parts and screws over to the engine, which works on them from now on
    const std::lock_guard<std::mutex> hold(c.parts.door); car::Assembly& a = c.parts.there(); const auto o = a.tables_for_engine(); std::array<std::pair<const double*, int>, 10> all; size_t n = 0;
    const auto add = [&](const auto& rows) { all[n++] = {reinterpret_cast<const double*>(rows.data()), int(rows.size())}; }; const std::array<car::MachineRow, 1> machine{o.machine};
    add(o.pieces); add(a.given); add(o.ties); add(a.h.shapes); add(a.h.pushes); add(o.clusters); add(o.seats); add(o.knobs); add(machine); add(o.stack); wire.hold(c.car, all);
    a.drifted.assign(a.h.knobs.size(), 0.); a.crept = false; c.parts.newer = true;
}
// Tells the assembly what the drive did to it: wear, heat, hits and broken joints. Once per stint. Answers with the damage in words.
Json Car::settle(bool fuel_too, const Wire* w) {
    const std::lock_guard<std::mutex> hold(parts.door); car::Assembly& a = parts.there(); if (w && owned) grow_old(*this, *w, true);
    std::array<int, 4> tyre; for (size_t i = 0; i < 4; i++) tyre[i] = a.id(std::string("tyre.")+car::CORNERS[i]);
    if (w && std::any_of(raw.flat_depth, raw.flat_depth+4, [](double x) { return x != 0; })) {
        double marks[4][48]; if (car_tread_marks(w->world.get(), car, marks[0]) < 0) throw std::out_of_range("no such car");
        for (size_t i = 0; i < 4; i++) { bool any = false; for (size_t k = 1; k < 48; k += 2) any |= marks[i][k] != 0; if (a.on[size_t(tyre[i])] && any) a.tread_marks[tyre[i]].assign(marks[i], marks[i]+48); }
    }
    const auto more = [](const auto& now, const auto& was, bool share) { std::vector<double> l; for (size_t i = 0; i < was.size(); i++) l.push_back(std::max(0., now[i]-was[i])/(share ? std::max(1e-12, 1-was[i]) : 1.)); return l; };
    const auto all = [](const auto& x) { return Json(std::vector<double>(std::begin(x), std::end(x))); };
    const auto wear = more(raw.wear, worn_before, true); std::array<double, 4> consumed; for (size_t i = 0; i < 4; i++) consumed[i] = a.on[size_t(tyre[i])] ? 1-(1-a.worn[size_t(tyre[i])])*(1-clip(wear[i], 0., 1.)) : -1.;       // tread was consumed before a final impact could tear the part off
    // The engine adds up what a bearing has lost since it was built, also over a pit stop. The shells take only what is new.
    std::vector<double> bearings; for (size_t i = 0; i < bearings_before.size(); i++) { const double x = raw.bearing_worn[i], y = bearings_before[i]; bearings.push_back(x >= 1 ? 1. : x-(x >= y ? y : 0.)); }
    Json r = Json::object({{"impacts", told_blows(*this)}, {"dents", told_hits(*this)}, {"wear", wear}, {"burst", all(raw.burst)}, {"pad_wear", more(raw.pad_wear, pads_before, false)}, {"disc_wear", more(raw.disc_wear, discs_before, false)}, {"rim_crush", all(raw.rim_crush_m)}, {"link_shortening", all(raw.link_shortening)},
        {"link_fractured", all(raw.link_fractured)}, {"engine_health", raw.engine_health[0]}, {"valve_bent", all(raw.valve_bent)}, {"valve_burnt", all(raw.valve_burnt)}, {"ring_scored", all(raw.ring_scored)}, {"rod_failed", all(raw.rod_failed)}, {"bearing_worn", bearings}});
    if (fuel_too) r["fuel"] = raw.fuel[0];
    if (parts.hot) { const auto& h = *parts.hot; r["coolant_temp"] = h[0]; r["oil_temp"] = h[1]; r["disc_temp"] = Json::Items{h[2], h[3], h[4], h[5]}; }
    const Json out = a.damage(r); for (size_t i = 0; i < 4; i++) if (consumed[i] >= 0 && !a.on[size_t(tyre[i])]) a.worn[size_t(tyre[i])] = consumed[i];
    a.running = false;
    const std::array<double, 7> now{raw.oil_lost[0], raw.gear_oil_lost[0], raw.brake_fluid_lost[0], raw.brake_fluid_lost[1], raw.brake_fluid_lost[2], raw.brake_fluid_lost[3], std::max(0., spec.coolant_mass[0]-raw.coolant_remaining[0])/1.05};
    constexpr const char* of[7] = {"oil_level", "gear_oil", "brake_fluid_front", "brake_fluid_front", "brake_fluid_rear", "brake_fluid_rear", "coolant"};
    for (size_t i = 0; i < 7; i++) {                                   // what ran out, in the unit of the setting
        const double x = std::max(0., now[i]-(now[i] >= parts.drained[i] ? parts.drained[i] : 0.)); parts.drained[i] = now[i]; const int k = a.t.knob.at(of[i]);
        if (x > 1e-3) a.stray(k, std::max(0., round(a.set[size_t(k)]-x*(i > 1 && i < 6 ? 1000. : 1.), 3)));
    }
    for (size_t i = 0; i < 4; i++) { used[i] = a.worn[size_t(tyre[i])]; worn_before[i] = raw.wear[i]; pads_before[i] = raw.pad_wear[i]; discs_before[i] = raw.disc_wear[i]; }
    std::copy(std::begin(raw.bearing_worn), std::end(raw.bearing_worn), bearings_before.begin());
    look_revision++; parts.hot.reset(); impacts.clear(); cells.clear(); bumps.clear(); show(*this); parts.newer = true; return out.get("damage");
}
// What a look at the car from outside needs: the parts that are there, their versions, settings and damage. After hits that its garage has not heard about yet: the assembly's own damage rules, tried on a copy.
Json Car::seen_parts() {
    const std::lock_guard<std::mutex> hold(parts.door); const bool harm = !lost.empty() || !impacts.empty() || !bumps.empty() || std::any_of(raw.burst, raw.burst+4, [](double x) { return x > .5; }); std::unique_ptr<car::Assembly> tried; car::Assembly* a = &parts.there();
    if (harm) {
        tried = std::make_unique<car::Assembly>(*a); a = tried.get();
        for (const int j : lost) { auto l = std::find_if(a->loads.begin(), a->loads.end(), [&](const auto& x) { return x.first == j; }); if (l == a->loads.end()) a->loads.push_back({j, {0., 0., 1.}}); else l->second.gone = 1.; }
        Json burst = Json::list(); for (const double x : raw.burst) burst.push(double(x > .5));
        a->ran_for = 0.; a->damage(Json::object({{"impacts", told_blows(*this)}, {"burst", std::move(burst)}, {"dents", told_hits(*this)}}));
    }
    Json on = Json::list(), kinds = Json::list(), set = Json::list(), hurt = Json::object();
    for (size_t i = 0; i < a->on.size(); i++) { on.push(bool(a->on[i])); kinds.push(a->version(int(i)).id); if (const auto& h = a->harm[i]) hurt[a->t.parts[i].id] = Json::object({{"kind", car::HARMS[h->kind]}, {"amount", h->amount}}); }
    for (const car::Num& v : a->set) set.push(v.json());
    const Json shape = a->shape(); return Json::object({{"on", std::move(on)}, {"variant", std::move(kinds)}, {"set", std::move(set)}, {"harm", std::move(hurt)}, {"paint", a->paint}, {"dents", a->dents.empty() ? Json::list() : shape.get("list")}, {"mended", a->dents.empty() ? Json::object() : shape.get("mended")}});
}
}
