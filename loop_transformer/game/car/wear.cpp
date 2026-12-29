// Wear and maintenance: how fast each part ages, what that does to the car, and what the service book says.
// The engine adds up what a drive puts the parts through (engine/ageing.cpp): heat, turns, slide, load cycles. Here each sum uses up a share of a part's life, and a worn part changes
// the numbers that the engine drives with. Nothing fails by chance: a part gives way when its life is used up.
#include "assembly.hpp"
#include "../base/hash.hpp"
#include "../base/num.hpp"
#include "lives.hpp"
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <ctime>

namespace game::car {
namespace {
constexpr double PACE = 150.;                                          // km an hour on the reference lap
constexpr double SCATTER = .15;                                        // greatest share by which the life of one part differs from that of its kind (estimate; fatigue scatters more). It belongs to the part and does not change
constexpr double WATER = .037;                                         // share of water in worn-out brake fluid, the wet point of the DOT 4 standard; dry 310 C, wet about 200 C
constexpr double RUBBER_HEAT = 10., RUBBER_STARTS = 12.;               // a tyre hardens with heat and with each time it is warmed up
constexpr double CRACKS = 60.;                                         // hours of heat swings until a disc is cracked right through
constexpr double SET = .005;                                           // m that a spring has got shorter at the end of its life
constexpr double WEEPING = .7;                                         // share of its life after which a seal weeps
constexpr double HOT = .1;                                             // km after which a gasket has been hot
constexpr double SEAT_LIFE = 300.;                                     // hours of a valve seat at .35 m/s of landing speed (estimate)
constexpr int OFTEN = 4, HARDER = 10;                                  // the engine hears of worn parts at each quarter of their life, and at once when one fails; of rubber at each tenth by which it has hardened
enum Around { Plain, Grimy, Dusty, Turbo, Oiled, Belt, Pump, Plug, Bearing, Rod, Spring };          // what else makes a part wear faster
struct Column { const char* name; int first, count; };
constexpr Column SUMS[] = {
#define X(name, count) {#name, int(offsetof(Ageing, name)/sizeof(double)), count},
#include "../../engine/ageing.def"
#undef X
    {"starts", int(sizeof(Ageing)/sizeof(double)), 1}};
constexpr size_t COLUMNS = sizeof(Ageing)/sizeof(double)+1;
int column(std::string_view n) { for (const Column& c : SUMS) if (n == c.name) return c.first; throw std::out_of_range("no such sum"); }
const std::vector<double>& reference(std::string_view n) { for (const Sums& s : REFERENCE) if (n == s.name) return s.x; throw std::out_of_range("no such sum"); }
template<class L> bool among(const L& l, const std::string& k) { for (const char* x : l) if (k == x) return true; return false; }
template<class L> double worth(const L& l, const std::string& k) { for (const auto& x : l) if (k == x.first) return x.second; return 0.; }
std::string kind_of(std::string_view i) { return std::string(i.substr(0, i.find('.'))); }
struct Row_ { int at; double share; bool teeth; };                     // place among the sums, the share of the life that one unit takes, whether it presses on teeth
struct Wearer { int part; const Life* life; Around around; double metal; std::vector<Row_> uses; };
struct Sealing { int part, fluid; double hole; bool burst; };
struct Lifes {
    std::vector<Wearer> wearers; std::vector<const Wearer*> of; std::vector<std::vector<Row_>> agers; std::map<std::string, const Life*> life; std::map<std::string, double> interval; std::vector<double> reuse;
    std::vector<int> guides, rings, caps; std::vector<Sealing> sealing; std::vector<char> dead, seat; std::vector<std::vector<Fade>> fades;
    int distance = column("distance"), run_time = column("run_time"), turns = column("crank_turns"), rubber = column("rubber_heat"), swings = column("disc_swings"), starts = column("starts");
    // Place of a part in a sum that has several, or -1 when it feels all of them: forks and actuator feel every change.
    static int slot(const std::string& kind, const std::string& q, const std::string& id, std::string_view key, const std::vector<double>& ref) {
        if (ref.size() == 1 && key != "shaft_load" && key != "fluid_heat" && key != "rubber_heat") return 0;
        if (key == "gear_load" || key == "shift_work") return kind == "gear" ? std::stoi(q)-1 : -1;
        if (key == "joint_work") { static constexpr const char* links[5] = {"lower_front", "lower_rear", "upper_front", "upper_rear", "tie"}; for (int i = 0; i < 5; i++) if (kind == links[i]) return 5*corner_of(id)+i; }
        if (key == "shaft_load") return q == "r";
        for (int c = 0; c < 4; c++) if (q == CORNERS[c]) return c;
        return id.size() >= 4 && id.compare(id.size()-4, 4, "rear") == 0 ? 2 : 0;
    }
    static std::vector<Row_> rows(const std::string& id, const std::vector<Use>& uses) {
        std::vector<Row_> out; const std::string kind = kind_of(id), q = kind.size() < id.size() ? id.substr(kind.size()+1) : "";
        for (const Use& u : uses) {
            const auto& ref = reference(u.sum); const int n = slot(kind, q, id, u.sum, ref), first = column(u.sum); const bool teeth = std::string_view(u.sum) == "gear_load";
            if (n < 0) { for (size_t j = 0; j < ref.size(); j++) out.push_back({first+int(j), 1/(u.hours*sum(ref)), teeth}); } else out.push_back({first+n, 1/(u.hours*(ref.size() > 1 ? ref[size_t(n)] : ref[0])), teeth});
        }
        return out;
    }
    double hours(const std::string& kind) const {                      // at the pace of the reference lap that a part of this kind lasts
        if (kind == "valve" || kind == "valve_seat") return SEAT_LIFE;
        const std::vector<Use>* uses = nullptr; if (const auto f = life.find(kind); f != life.end()) uses = &f->second->uses; else for (const Fluid& f_ : FLUIDS) if (kind == f_.id) uses = &f_.uses;
        Sum s; for (const Use& u : *uses) if (std::string_view(u.sum) != "starts" || uses->size() == 1) s.add(1/u.hours); return 1/s.value();
    }
    double renew(const std::string& kind) const { if (kind == "valve") return .5; if (const auto f = life.find(kind); f != life.end()) return f->second->renew; for (const Fluid& x : FLUIDS) if (kind == x.id) return x.renew; throw std::out_of_range("no life"); }
    static double tidy(double x) { const double step = std::pow(10., std::floor(std::log10(x)))/2; return round(x/step)*step; }          // a round number, as a manual would print it
    Lifes() {
        const Tables& t = tables(); const size_t n = t.parts.size(); for (const Life& l : LIVES) life[l.kind] = &l;
        of.assign(n, nullptr); dead.assign(n, 0); seat.assign(n, 0); reuse.assign(n, 0.); fades.resize(n);
        for (size_t i = 0; i < n; i++) {
            const Part& p = t.parts[i]; const std::string& k = p.kind; dead[i] = among(DEAD, k); reuse[i] = worth(REUSE, k); seat[i] = k == "valve"; for (const auto& f : FADES) if (k == f.first) fades[i] = f.second;
            if (k == "valve_seal") guides.push_back(int(i));
            if (k == "ring_oil") rings.push_back(int(i));
            if (k.rfind("cam_cap_", 0) == 0) caps.push_back(int(i));
            const auto l = life.find(k); if (l == life.end()) continue;
            const bool dusty = k == "ring_top" || k == "ring_second" || k == "ring_oil" || k == "block" || k == "piston";
            const Around a = among(GRIMY, k) ? dusty ? Dusty : Grimy : k == "turbo" ? Turbo : k == "gear" || k == "crown_wheel" || k == "diff_carrier" ? Oiled : k == "drive_belt" ? Belt : k == "water_pump" ? Pump : k == "core_plug" ? Plug : k == "bearing" ? Bearing : k == "con_rod" ? Rod : k == "valve_spring" ? Spring : Plain;
            wearers.push_back({int(i), l->second, a, worth(METAL, k), rows(p.id, l->second->uses)});
        }
        for (const Wearer& w : wearers) of[size_t(w.part)] = &w;
        for (const Fluid& f : FLUIDS) agers.push_back(rows(f.id, f.uses));
        for (const Weep& w : WEEPS) by_kind(w, false);
        for (const Weep& w : BURSTS) by_kind(w, true);
        std::stable_sort(sealing.begin(), sealing.end(), [](const Sealing& a, const Sealing& b) { return a.burst != b.burst ? b.burst : a.part < b.part; });
        const double age = Assembly::ageing(); for (const Life& l : LIVES) if (std::string_view(l.kind) != "starter") interval[l.kind] = tidy(renew(l.kind)*hours(l.kind)*PACE/age);
        for (const Fluid& f : FLUIDS) interval[f.id] = tidy(renew(f.id)*hours(f.id)*PACE/age);
        interval["valve"] = tidy(renew("valve")*hours("valve")*PACE/age);
    }
    void by_kind(const Weep& w, bool burst) { const Tables& t = tables(); const auto k = t.kinds.find(w.kind); if (k != t.kinds.end()) for (const int i : k->second) sealing.push_back({i, w.fluid == 4 ? 4+t.parts[size_t(i)].corner : w.fluid, w.hole, burst}); }
};
const Lifes& lifes() { static const Lifes l; return l; }
}
bool lasting(const std::string& kind) { return lifes().life.count(kind) || kind == "valve"; }
namespace {
const Fluid* fluid(std::string_view i) { for (const Fluid& f : FLUIDS) if (i == f.id) return &f; return nullptr; }
const char* plain(std::string_view i) { return i == "engine_oil_type" ? "Engine oil" : i == "gear_oil_type" ? "Gearbox oil" : nullptr; }          // their names in the service book
bool measured(const std::string& k) { return k == "tyre" || k == "pad_inner" || k == "pad_outer" || k == "disc"; }          // wear in the engine, by friction work and temperature
double draw(int64_t seed, const std::string& i, int serial, const std::string& what) {          // from -1 to 1, triangular; the same for the same part each time
    const std::string h = hash::blake2b(std::to_string(seed)+":"+i+":"+to_s(serial)+":"+what, 8); return double(uint64_t(hash::big<uint32_t>(h.data()))+hash::big<uint32_t>(h.data()+4))/4294967296.-1;
}
std::string percent(double x) { char b[32]; std::snprintf(b, sizeof b, "%.0f%%", x*100); return b; }
std::string lower(std::string s) { for (char& c : s) if (c >= 'A' && c <= 'Z') c = char(c+32); return s; }
bool number(const Json& x) { return x.is_number() && std::isfinite(x.number()) && x.number() >= 0; }
std::string first_word(std::string s) { s = s.substr(0, s.find(',')); while (!s.empty() && (s.back() == ' ' || (s.back() >= '0' && s.back() <= '9'))) s.pop_back(); return s; }
}
double Assembly::ageing() { static const double a = [] { const char* s = std::getenv("SLIPSTREAM_AGEING"); return s && *s ? std::strtod(s, nullptr) : 10.; }(); return a; }          // tread, pads, disc thickness and rubber wear in the engine at the real rate
double Assembly::off_size(int i, const std::string& what) const { const int n = serial[size_t(i)]; return n ? draw(seed, part(i).id, n, what) : 0.; }
// ---------- how old ----------
std::array<double, 2> Assembly::ran(std::string_view i) const {        // km and hours that a part or fluid has run in this car
    const auto a = fitted_at.get(i, {0., 0.}), b = aside.get(i, {km, hours}); return {std::max(0., b[0]-a[0]), std::max(0., b[1]-a[1])};
}
void Assembly::born(const std::string& i) {                            // it is new now
    aside.erase(i); fitted_at.erase(i); if (km != 0.) fitted_at.set(i, {round(km, 3), round(hours, 4)});
    if (i.rfind("tyre.", 0) == 0 || i.rfind("disc.", 0) == 0) aged.erase(i);
    if (i == "engine_oil_type") aged.erase("metal");
    if (i == "battery") aged.erase("flat");
}
void Assembly::put_aside(const std::string& i) { if (km != 0.) aside.set(i, {km, hours}); }
void Assembly::taken_back(int p) {                                     // the same part goes on again. The time it lay on the shelf does not count, and a gasket that was hot has taken its shape
    const std::string& i = part(p).id; const double far = ran(i)[0]; const auto* off = aside.find(i);
    if (off) { const auto o = *off, was = fitted_at.get(i, {0., 0.}); aside.erase(i); const std::array<double, 2> now{round(was[0]+km-o[0], 3), round(was[1]+hours-o[1], 4)}; if (now[0] > 0) fitted_at.set(i, now); }
    if (const double lost = lifes().reuse[size_t(p)]; far > HOT && lost > 0) worn[size_t(p)] = std::min(1., worn[size_t(p)]+lost);
}
bool Assembly::failed(int i) const { return broken(i) && lifes().dead[size_t(i)]; }
std::vector<int> Assembly::dead() const {
    std::vector<int> off; bool pulley = false; for (size_t i = 0; i < on.size(); i++) if (harm[i]) { if (on[i] && failed(int(i))) off.push_back(int(i)); pulley |= harm[i]->kind == Harm::Broken && t.parts[i].kind == "crank_pulley"; }
    if (const int belt = id("drive_belt"); pulley && on[size_t(belt)] && !std::count(off.begin(), off.end(), belt)) off.push_back(belt);
    return off;
}
// ---------- what wears faster ----------
double Assembly::grime() const {                                       // how much faster the inside of the engine wears than with fresh oil: used-up additives, and dirt that a full or missing filter lets round
    const double filth = has("oil_filter") ? std::max(0., age_of("oil_filter")-.7)/.3 : 2.; return 1+3*power(age_of("engine_oil_type"), 2)+1.5*filth;
}
double Assembly::dust(char s) const { const int f = id(std::string("air_filter.")+s); return on[size_t(f)] ? version(f).id == "foam" ? 1.5 : 1. : 6.; }          // how much faster bores and compressor wheels wear with the air that comes in
double Assembly::dust() const { return (dust('l')+dust('r'))/2; }
double Assembly::stress(int i, double dirt, double sand) const {       // factor on the wear of a part by what is around it
    const Wearer* w = lifes().of[size_t(i)]; const std::string& v = version(i).id;
    switch (w ? w->around : Plain) {
        case Plain: return 1.; case Grimy: return dirt*1.; case Dusty: return dirt*sand;
        case Turbo: return .5*(1+dirt)*dust(part(i).side())*(1+2*age_of(std::string("turbo_oil.")+part(i).side()));
        case Oiled: return 1+2*age_of("gear_oil_type"); case Belt: return 1+.25*std::fabs(knob("belt_tension"));
        case Pump: return (1+2*std::min(1.5, aged.get("coolant", 0.)))*(1+.2*std::max(0., knob("belt_tension"))); case Plug: return (1+2*std::min(1.5, aged.get("coolant", 0.)))*1.;
        case Bearing: return v == "ceramic" ? .75 : 1.; case Rod: return v == "titanium" ? 1.4 : 1.; case Spring: return v != "standard" ? 1.3 : 1.;          // more stress in the same wire
    }
    return 1.;
}
// Factor on the pitting of gear teeth. The case bends under the tooth load, which crowds it onto one end of the teeth: KHb = 1 + c Fby/(2 Fm/b)
// (ISO 6336-1) with c = 20 N/mm/um, 540 N/mm of face and 8 um of bending for the alloy case (estimate). Life falls with contact stress to the
// power 13.2, so with KHb to the 6.6. Oil film thickness goes with viscosity to the power .7 (Dowson-Higginson).
double Assembly::crowding() const { const auto crowd = [](double stiff) { return 1+20*8/stiff/(2*540); }; return power(crowd(now("gear_case")["stiff"])/crowd(1.), 6.6)/power(now("gear_oil_type")["viscous"], .7); }
// ---------- driving ----------
std::vector<std::string> Assembly::age(std::vector<double> use, double speed) {
    const Lifes& l = lifes(); use.resize(COLUMNS); ran_for = 0.; const auto sum_ = [&](int c) { return use[size_t(c)]; }; std::vector<std::string> passed; double metal = 0.;
    km = round(km+sum_(l.distance)/1e3, 4); hours = round(hours+sum_(l.run_time)/3600, 5); const double dirt = grime(), sand = dust(), crowd = crowding();
    const auto add = [&](int i, double more, double leaves) {
        double& x = worn[size_t(i)]; const double old = x; if (more <= 0 || old >= 1) return;
        more /= 1+SCATTER*draw(seed, part(i).id, serial[size_t(i)], "life"); const double now_ = x = std::min(1., old+more); metal += leaves*(now_-old);
        if (now_ >= 1) { passed.push_back(part(i).id); wear_out(i); } else if (int(now_*OFTEN) > int(old*OFTEN)) passed.push_back(part(i).id);
    };
    for (const Wearer& w : l.wearers) {
        if (!on[size_t(w.part)] || broken(w.part)) continue;
        double more = 0.; for (const Row_& r : w.uses) { const double x = sum_(r.at); if (x > 0) more += x*r.share*(r.teeth ? crowd : 1.); }       // dogs and forks do not mind a case that bends
        if (more != 0.) add(w.part, more*speed*stress(w.part, dirt, sand), w.metal);
    }
    // A seat gives way with the energy of each landing. At the .35 m/s of the ramp it lasts 300 hours.
    const double time = sum_(l.turns)/reference("crank_turns")[0];
    if (time > 0) {
        for (int n = 1; n <= 8; n++) if (const auto speeds = seat_speed[size_t(n-1)]) for (size_t v = 0; v < 4; v++) for (const char* k : {"valve.", "valve_seat."}) { const int i = id(k+to_s(n)+VALVES[v]); if (on[size_t(i)]) add(i, power((*speeds)[v]/.35, 2)*time*speed/SEAT_LIFE, 0.); }
        burn_oil(time*speed);
    }
    for (size_t f = 0; f < FLUIDS.size(); f++) {
        Sum s; for (const Row_& r : l.agers[f]) s.add(sum_(r.at)*r.share); const double more = s.value(); if (more <= 0) continue;
        const double x = round(std::min(2., aged.get(FLUIDS[f].id, 0.)+more*speed), 6); aged.set(FLUIDS[f].id, x); if (int(x*OFTEN) > int((x-more*speed)*OFTEN)) passed.push_back(FLUIDS[f].id);
    }
    for (size_t n = 0; n < 4; n++) {
        const std::string tyre = std::string("tyre.")+CORNERS[n], disc = std::string("disc.")+CORNERS[n]; double more = sum_(l.rubber+int(n))/reference("rubber_heat")[0]/RUBBER_HEAT+sum_(l.starts)/RUBBER_STARTS;
        if (more > 0 && has(tyre)) { const double old = aged.get(tyre, 0.), x = round(std::min(1., old+more), 6); aged.set(tyre, x); if (int(x*HARDER) > int(old*HARDER)) passed.push_back(tyre); }
        more = sum_(l.swings+int(n))/reference("disc_swings")[n]/CRACKS*speed;
        if (more > 0 && has(disc)) { const double x = round(std::min(1., aged.get(disc, 0.)+more), 6); aged.set(disc, x); if (x > .5 && 2*x-1 > hurt(disc)+.05) { mark(id(disc), Harm::Cracked, 2*x-1); passed.push_back(disc); } }
    }
    if (metal != 0.) aged.set("metal", round(aged.get("metal", 0.)+metal, 4));
    // What the alternator does not give comes out of the battery.
    const auto [need, give, minutes] = current(); const double old = aged.get("flat", 0.), empty = sum_(l.run_time) > 0 ? clip(old+sum_(l.run_time)/60*(1-give/need)/std::max(.1, minutes), 0., 1.) : 0.;
    if (empty > 1e-6) { if (empty >= 1 && old < 1) passed.push_back("battery"); aged.set("flat", round(empty, 5)); } else aged.erase("flat");
    return passed;
}
// Oil that goes down the valve guides and past the rings: .06 l an hour for each open guide, half a litre for a missing oil ring (estimates).
void Assembly::burn_oil(double time) {
    Sum a, b; for (const int i : lifes().guides) a.add(!on[size_t(i)] ? 1. : .5*power(worn[size_t(i)], 2)); for (const int i : lifes().rings) b.add(!on[size_t(i)] ? 8. : 6*power(worn[size_t(i)], 2));
    const double past = a.value()+b.value(); if (past*time*.06 > 5e-4) { const int k = t.knob.at("oil_level"); stray(k, round(std::max(0., set[size_t(k)]-past*time*.06), 3)); }
}
void Assembly::wear_out(int i) {                                       // it is at the end of its life
    const Wearer* w = lifes().of[size_t(i)]; if (!w || !w->life->end) return;
    const std::string_view end = w->life->end;
    if (end.rfind("has ", 0) == 0) mark(i, Harm::Broken, 1.);
    else if (end == "crack") mark(i, Harm::Cracked, std::max(hurt(i), .5));
    else if (end == "blown") mark(i, Harm::Blown, std::max(hurt(i), .5));
    else if (end == "seize") { mark(i, Harm::Scored, 1.); if (has("crankshaft")) mark(id("crankshaft"), Harm::Scored, 1.); }
    else if (end == "rod") { for (const char* k : {"con_rod.", "rod_cap.", "piston."}) if (const int p = id(k+part(i).place); on[size_t(p)]) mark(p, Harm::Broken, 1.); }
    else if (end == "chain") { mark(i, Harm::Broken, 1.); for (int n = 1; n <= 8; n++) for (const char* v : VALVES) if ((n+(v[0] == 'e'))%2) if (const int p = id("valve."+to_s(n)+v); on[size_t(p)]) mark(p, Harm::Bent, 1.); }          // half the valves of an engine stand open when it stops
}
void Assembly::run_for(double seconds, bool bearings) {
    if (seconds <= 0) return;
    const auto s = spec(); const double h_ = seconds/3600, k = km, time = hours; const auto was = aged; std::vector<double> use(COLUMNS);
    for (const Sums& r : REFERENCE) {
        const std::string_view name = r.name; if (name == "starts") continue;
        const int c = column(name); int count = 0; for (const Column& x : SUMS) if (name == x.name) count = x.count;
        for (int j = 0; j < count && (r.x.size() > 1 ? size_t(j) < r.x.size() : true); j++) use[size_t(c+j)] = r.x[r.x.size() > 1 ? size_t(j) : 0]*h_;
    }
    age(use, 1.); km = k; hours = time; aged = was;
    if (bearings) for (int b = 0; b < 13; b++) overlay(b, seconds*(s->bearing_wear[5*b+2]+s->bearing_wear[5*b+3])/2);
}
bool Assembly::ended_of(const std::vector<std::string>& passed) const { for (const std::string& i : passed) if (i == "battery" || (t.part.find(i) >= 0 && age_of(i) >= 1)) return true; return false; }
bool Assembly::oily(const std::vector<std::string>& passed) const {          // whether the oil film of the crankshaft depends on one of these. Solving it again takes most of the time of a new specification
    for (const std::string& i : passed) for (const char* k : {"engine_oil_type", "oil_filter", "oil_pump", "main_shell", "rod_shell", "crankshaft", "thrust_washer", "cam_cap_intake", "cam_cap_exhaust"}) if (kind_of(i) == k) return true;
    return false;
}
std::vector<std::string> Assembly::ended(const std::vector<std::string>& passed) const {          // what has just worn out on the road, as sentences: one for each kind of part
    std::vector<std::pair<std::string, std::vector<int>>> out; std::vector<std::string> said;
    for (const std::string& i : passed) {
        const int p = t.part.find(i); const Wearer* w = p < 0 ? nullptr : lifes().of[size_t(p)]; if (!w || !w->life->end || worn[size_t(p)] < 1) continue;
        const std::string& k = part(p).kind; auto f = std::find_if(out.begin(), out.end(), [&](const auto& x) { return x.first == k; }); if (f == out.end()) { out.push_back({k, {}}); f = out.end()-1; } f->second.push_back(p);
    }
    for (const auto& [k, l] : out) {
        std::string n = part(l[0]).name, end = lifes().of[size_t(l[0])]->life->end; bool upper = false, small = false; for (const char c : n.substr(0, 2)) { upper |= c >= 'A' && c <= 'Z'; small |= c >= 'a' && c <= 'z'; }
        if (!upper || small) n = lower(n.substr(0, 1))+n.substr(1);
        n = "The "+n; end = end == "crack" ? "has cracked" : end == "blown" ? "has blown" : end == "seize" ? "has seized" : end == "rod" || end == "chain" ? "has broken" : end;
        const std::string head = n.substr(0, n.find(',')); if (head.back() == 's' && end.rfind("has ", 0) == 0) end = "have "+end.substr(4);
        said.push_back(n+" "+end+(l.size() > 1 ? ", and "+std::to_string(l.size()-1)+" more like it" : ""));
    }
    if (std::count(passed.begin(), passed.end(), "battery") && flat()) said.push_back("The battery is flat");
    return said;
}
std::vector<int> Assembly::joints_of(const std::vector<std::string>& passed) const {          // joints whose play or hold depends on these parts
    std::vector<int> out; const auto put = [&](const std::string& j) { const int n = t.joint.at(j); if (!std::count(out.begin(), out.end(), n)) out.push_back(n); };
    for (const std::string& i : passed) {
        const int p = t.part.find(i); if (p < 0) continue;
        const Part& q = part(p); const std::string& k = q.kind; const int c = q.corner;
        if (k == "bearing" || k == "hub") put("hub."+to_s(c));
        else if (k == "arb_link") put("arb_link."+to_s(c)); else if (k == "arb_clamp") put("arb_mount."+to_s(c/2)); else if (k == "rack") put("rack.0"); else if (k == "bell") put("disc."+to_s(c));
        else { static constexpr const char* links[5] = {"lower_front", "lower_rear", "upper_front", "upper_rear", "tie"}; for (int l = 0; l < 5; l++) if (k == links[l]) { put("link_in."+to_s(5*c+l)); put("link_out."+to_s(5*c+l)); } }
    }
    return out;
}
// ---------- what it does ----------
double Assembly::faded(int i, std::string_view k, double x) const {
    for (const Fade& f : lifes().fades[size_t(i)]) if (k == f.property) return f.amount ? x+f.by*worn[size_t(i)] : x == 0. ? x : x*(1+f.by*worn[size_t(i)]);
    return x;
}
double Assembly::left(int i) const { const double w = worn[size_t(i)]; return w != 0. ? std::max(1e-3, 1-power(w, 4)) : 1.; }          // strength that a part has left when cracks grow in it: the last tenth of its life takes most of it. It breaks when the load is more than that
// Share of its speed at which rod n parts from its cap or its piston. The load goes with the square of the speed.
double Assembly::rod_left(int n) const { const std::string q = to_s(n); return std::sqrt(std::min({left(id("con_rod."+q)), left(id("rod_cap."+q)), left(id("piston."+q))})*(1-.2*age_of("wrist_pin."+q))); }
bool Assembly::parted(int joint) const {                               // whether a joint has let go because a part of it broke: a wheel bearing or hub, or the end of a drop link
    const std::string& name = t.joints[size_t(joint)]; const size_t dot = name.find('.'); const std::string stem = name.substr(0, dot); if (stem != "hub" && stem != "arb_link") return false;
    const std::string c = CORNERS[std::stoi(name.substr(dot+1))]; return stem == "hub" ? broken("bearing."+c) || broken("hub."+c) : broken("arb_link."+c);
}
double Assembly::drives() const { return double(!(broken("clutch") || broken("crown_wheel") || broken("input_shaft") || broken("output_shaft")))*(1-.15*age_of("flywheel")); }          // 0 when something between engine and wheels has broken through
double Assembly::sagged(int c) const { const int i = id(std::string("spring.")+CORNERS[c]); return SET*worn[size_t(i)]+.025*broken(i); }          // m that the spring has got shorter. A broken one has lost its end coil
double Assembly::supple(int c) const { const double x = aged.get(std::string("tyre.")+CORNERS[c], 0.); return x != 0. ? 1-.07*x : 1.; }          // share of its grip that the rubber still has: hard rubber follows the road less
double Assembly::spark_gap(int n) const { return knob("plug_gap."+to_s(n))+.25*age_of("plug."+to_s(n)); }
double Assembly::spark_reach(int n) const { return spark_gap(n)*(1+.3*age_of("plug."+to_s(n))); }          // the gap as the spark finds it: it starts from sharp edges, and rounded ones ask for a third more voltage (estimate)
double Assembly::airtight() const {                                    // share of the boost that old gaskets and valves keep in, and what a cracked manifold loses before the turbine
    double all = 1.; for (const char s : {'l', 'r'}) {
        const auto w = [&](const char* k) { return age_of(std::string(k)+s); }; const auto old = [&](const char* k) { return std::max(0., 2*w(k)-1); };
        all *= (1-.05*w("turbo."))*(1-.02*old("boost_pipe_hot."))*(1-.02*old("boost_pipe_cold."))*(1-.06*old("intake_gasket."))*(1-.04*old("header_gasket."))*(1-.15*hurt(std::string("header.")+s));
    } return (1-.08*age_of("blow_off"))*all;
}
double Assembly::belt_grip() const { const double w = age_of("drive_belt"); return w > .6 ? 1-.5*power((w-.6)/.4, 2) : 1.; }          // share of the turn that a worn belt still passes on
double Assembly::oil_filter_flow() const { const double w = age_of("oil_filter"); return w != 0. ? std::max(.65, age_filter(.8*w)) : 1.; }          // its bypass opens at .7 bar of loss, so the engine always gets two thirds
double Assembly::cap_wear() const { Sum s; for (const int i : lifes().caps) s.add(worn[size_t(i)]); return s.value()/double(lifes().caps.size()); }
// Viscosities of the oil as it is now: shear breaks up its thickener, and fuel gets past the rings (up to 4 %, estimates).
std::array<double, 2> Assembly::oil_type() const {
    constexpr double petrol[2] = {.55e-6, .3e-6}; std::array<double, 2> v{77.*1e-6, 13.5*1e-6}; if (has("engine_oil_type")) { const Data& d = now("engine_oil_type"); v = {d["at40"]*1e-6, d["at100"]*1e-6}; }
    if (const double w = age_of("engine_oil_type"); w != 0.) for (size_t k = 0; k < 2; k++) v[k] = age_blend(v[k]*(1-.12*w), petrol[k], .04*w);
    return v;
}
double Assembly::slop(int joint) const {                               // play in m that wear has given a joint of the engine
    const std::string& name = t.joints[size_t(joint)]; const size_t dot = name.find('.'); const std::string stem = name.substr(0, dot); const int n = std::stoi(name.substr(dot+1));
    for (const Play& p : PLAYS) {
        if (stem != p.stem) continue;
        static constexpr const char* links[5] = {"lower_front.", "lower_rear.", "upper_front.", "upper_rear.", "tie."}; const std::string k = p.kind;
        const double w = k == "link" ? age_of(std::string(links[n%5])+CORNERS[n/5]) : stem == "arb_mount" ? std::max(age_of(k+"."+CORNERS[2*n]), age_of(k+"."+CORNERS[2*n+1])) : stem == "rack" ? age_of("rack") : age_of(k+"."+CORNERS[n]);
        const double first = stem == "hub" ? .5 : .35; return w > first ? p.most*(w-first)/(1-first) : 0.;          // the preload of a bearing wears away before it has play
    }
    return 0.;
}
double Assembly::bearing_play(int c) const { return slop(joint::hub+c); }          // m. The wheel moves by it in the engine, and the disc pushes its pads back
std::vector<std::pair<double, std::array<double, 7>>> Assembly::weeping() const {          // holes in seals and hoses that are at the end of their life, as rows for engine/spec.def: size, row
    std::vector<std::pair<double, std::array<double, 7>>> out;
    for (const Sealing& s : lifes().sealing) {
        const double w = worn[size_t(s.part)]; if (w <= WEEPING || !on[size_t(s.part)] || (s.burst && w < 1)) continue;
        const double a = s.burst ? s.hole : s.hole*power((w-WEEPING)/(1-WEEPING), 2); out.push_back({a, {double(s.fluid), 0., 1., 0., 1., 0., a}});
    }
    return out;
}
double Assembly::fluid_water(int axle) const { return WATER*aged.get(axle ? "brake_fluid_rear" : "brake_fluid_front", 0.); }          // share of water in the brake fluid
std::array<double, 2> Assembly::boiling() const { const Data& d = part(id("reservoir_front")).variants[0].data; const double dry = 273.15+d["boil"], wet = 273.15+d["wet"]; return {age_boil(dry, wet, fluid_water(0)), age_boil(dry, wet, fluid_water(1))}; }          // K, front and rear
// ---------- measuring ----------
double Assembly::crack(int i) const { const double w = worn[size_t(i)]; return w < 1 ? 8*power(std::max(0., 2*w-1), 2) : 20.; }          // mm of the longest crack. A tired part shows none before half of its life is gone
double Assembly::squeezed(int n) const { return has("piston."+to_s(n)) ? 1.013*power(std::max(1., .75*compression(n)), 1.3)*(1-.6*leak_down(n)/100) : 0.; }          // bar that a compression tester reads: the inlet closes late, so a fourth of the stroke is lost
Assembly::Reading Assembly::reading(const Gauge& g) const {            // it answers for what the mechanic can see, never with a share of the life
    const std::string &k = g.kind, &q = g.place; const int i = g.part; const double w = worn[size_t(i)]; const auto is = [&](double x) { return Reading{x, g.low, g.high}; }; const auto lost = [&](double share) { return is(100*(1-share*w)); };
    if (k == "disc_thickness") { const double fresh = 36+2*(version(id("disc."+q)).id == "ceramic"), spare = now("disc."+q)["spare"]; return {fresh-2e3*spare*age_of("disc."+q), fresh-1.6e3*spare, fresh+.1}; }
    if (k == "tread") return is(1e3*now(i).get("tread", .005)*(1-w));
    if (k == "rubber") return is(62+14*aged.get(part(i).id, 0.));
    if (k == "pad_depth") return is(1e3*PAD_DEPTH*(1-std::max(age_of("pad_inner."+q), w)));
    if (k == "disc_crack") return is(50*aged.get(part(i).id, 0.));
    if (k == "wheel_play") return is(.03+2e3*bearing_play(corner_of("."+q)));
    if (k == "joint_play") { double most = 0.; for (int j = 0; j < 5; j++) most = std::max(most, slop(joint::link_out+5*corner_of("."+q)+j)); return is(.02+1e3*most); }
    if (k == "damper_force") return lost(.45);
    if (k == "spring_length") return is((q[0] == 'f' ? 200 : 205)-1e3*sagged(corner_of("."+q)));
    if (k == "hose_swell") return is(.2+.6*w);
    if (k.rfind("crack_", 0) == 0 || k == "shaft_crack") return is(crack(i));
    if (k == "turbo_play") return is(.05+.17*w);
    if (k == "air_drop") return is(10+30*w);
    if (k == "cam_lift_intake" || k == "cam_lift_exhaust") return lost(.05);
    if (k == "compression") return is(squeezed(std::stoi(q)));
    if (k == "spark_gap") return is(spark_gap(std::stoi(q)));
    if (k == "oil_metal") return is(5+aged.get("metal", 0.));
    if (k == "oil_viscosity") return is(100*oil_type()[1]/(now(i)["at100"]*1e-6));
    if (k == "oil_additives" || k == "gear_oil_sample") return lost(1.);
    if (k == "oil_filter_drop") return is(std::min(.7, .2/age_filter(4*w)));
    if (k == "belt_ribs") return is(2.3-1.35*w);
    if (k == "chain_stretch") return is(3*(age_of("timing_chain")+.5*age_of("chain_guide")+.5*w)+.5);
    if (k == "battery_health") return lost(.5);
    if (k == "battery_voltage") return is(12.72-1.2*aged.get("flat", 0.));
    if (k == "coolant_inhibitor") return is(100*std::max(0., 1-aged.get("coolant", 0.)));
    if (k == "fluid_water") return is(.2+100*WATER*aged.get("brake_fluid_"+q, 0.));
    if (k == "clutch_lining") return is(3.2-1.5*w);
    if (k == "gear_backlash") { double most = 0.; for (int n = 1; n < 8; n++) if (has("gear."+to_s(n))) most = std::max(most, age_of("gear."+to_s(n))); return is(.12+.30*most); }
    if (k == "final_backlash") return is(.15+.17*w);
    if (k == "diff_breakaway") return lost(.6);
    if (k == "fuel_flow") return is(100*(1-.25*w)*(1-.35*age_of("fuel_filter"))*(1-.10*age_of("fuel_regulator")));
    if (k == "hose_hardness") return is(65+16*w);
    return inside(g);
}
// ---------- maintenance ----------
Json Assembly::do_flush(const Json& op) {                              // new fluid, filled to the mark. Engine and gearbox oil are parts and are fitted new
    const Json& j = op.get("id"); const std::string i = j.is_text() ? j.str() : ""; const Fluid* f = fluid(i); if (!f) { std::string all; for (const Fluid& x : FLUIDS) all += (all.empty() ? "" : ", ")+std::string(x.id); throw std::invalid_argument("flush takes "+all); }
    const int a = t.knob.at(i); if (!on[size_t(t.knobs[size_t(a)].part)]) throw std::invalid_argument(part(t.knobs[size_t(a)].part).name+" is not fitted");
    aged.erase(i); unstray(a); born(i); set[size_t(a)] = t.knobs[size_t(a)].usual; Json out = changed({}, {}, {a}); out["message"] = "New "+lower(f->name); return out;
}
bool Assembly::spent(std::string_view i) const {                       // whether the workshop would renew it now
    if (const Fluid* f = fluid(i)) return aged.get(i, 0.) > .8*f->renew;
    const int p = t.part.at(i); const double w = worn[size_t(p)]; if (w == 0. && !aged.find(i)) return false;
    const std::string& k = part(p).kind; if (measured(k)) return w > .05 || (k == "tyre" && aged.get(i, 0.) > .5);
    return ((lifes().life.count(k) || k == "valve") && w > .8*lifes().renew(k)) || (lifes().reuse[size_t(p)] > 0 && w > .5);
}
bool Assembly::hot_gasket(int i) const { return lifes().reuse[size_t(i)] > 0 && ran(part(i).id)[0] > HOT; }
bool Assembly::half_used(int i) const { const std::string& k = part(i).kind; return (lifes().life.count(k) || k == "valve") && worn[size_t(i)] > .5*lifes().renew(k); }          // of what the service book follows
Json Assembly::wear_found() const {                                    // warnings for the parts that are worn past what the manual allows, one for each kind, and for old fluids
    std::vector<std::pair<std::string, std::vector<int>>> out; Json said = Json::list(); const Lifes& l = lifes();
    for (size_t i = 0; i < worn.size(); i++) {
        const std::string& k = t.parts[i].kind; if (worn[i] < .5 || !on[i] || !lasting(k) || worn[i] < std::max(.5, l.renew(k)) || harm[i]) continue;
        auto f = std::find_if(out.begin(), out.end(), [&](const auto& x) { return x.first == k; }); if (f == out.end()) { out.push_back({k, {}}); f = out.end()-1; } f->second.push_back(int(i));
    }
    for (auto& [k, ids] : out) {
        std::stable_sort(ids.begin(), ids.end(), [&](int a, int b) { return worn[size_t(a)] > worn[size_t(b)]; }); const Part& p = part(ids[0]); const std::string n = plain(p.id) ? plain(p.id) : p.name, feel = l.life.count(k) ? l.life.at(k)->felt : "the lash closes";
        said.push(Json::object({{"level", "warn"}, {"part", p.id}, {"worn", true}, {"text", n+" is "+percent(worn[size_t(ids[0])])+" worn"+(ids.size() > 1 ? ", and "+std::to_string(ids.size()-1)+" more like it" : "")+". What it does: "+feel}}));
    }
    for (const Fluid& f : FLUIDS) if (aged.get(f.id, 0.) >= f.renew) said.push(Json::object({{"level", "warn"}, {"part", part(t.knobs[size_t(t.knob.at(f.id))].part).id}, {"worn", true}, {"text", std::string(f.name)+" is old: "+f.felt}}));
    return said;
}
Json Assembly::due() const {                                           // what the service book calls for in km, for what has run nine tenths of its interval, the most urgent first
    struct Due { std::string kind, part, name; int count; double every, ran, left; }; std::vector<Due> out; if (km == 0.) return Json::list();
    const auto look = [&](const std::string& i, const std::string& k, const std::string& name) {
        const auto e = lifes().interval.find(k); if (e == lifes().interval.end() || e->second == 0.) return;
        const double every = e->second, far = ran(i)[0]; if (far < .9*every) return;
        auto f = std::find_if(out.begin(), out.end(), [&](const Due& d) { return d.kind == k; });
        if (f == out.end()) out.push_back({k, i, name, 1, every, round(far, 1), round(every-far, 1)}); else { f->count++; if (far > f->ran) { f->part = i; f->ran = round(far, 1); f->left = round(every-far, 1); } }
    };
    for (size_t i = 0; i < on.size(); i++) if (on[i]) { const Part& p = t.parts[i]; look(p.id, p.kind, plain(p.id) ? plain(p.id) : first_word(p.name)); }
    for (const Fluid& f : FLUIDS) look(f.id, f.id, f.name);
    std::stable_sort(out.begin(), out.end(), [](const Due& a, const Due& b) { return a.left/a.every < b.left/b.every; });
    Json l = Json::list(); for (const Due& d : out) l.push(Json::object({{"part", d.part}, {"name", d.name}, {"count", d.count}, {"every", d.every}, {"ran", d.ran}, {"left", d.left}})); return l;
}
void Assembly::note(const Json& op, const Json& out) {                 // writes a job in the service book. A car that has not been driven has no history yet
    const Json& kind = op.get("op"); const std::string k = kind.is_text() ? kind.str() : ""; if (km == 0. || k == "paint" || k == "reset" || k == "strip" || op.get("quiet").truth()) return;
    const std::string by = k == "service" || k == "build" ? "crew" : who; const double at = round(km, 1); auto& lines = book.list_();
    if (lines.empty() || lines.back().get("km").number() != at || lines.back().get("who").str() != by) {
        const std::time_t now_ = std::time(nullptr); std::tm day{}; localtime_r(&now_, &day); char date[16]; std::strftime(date, sizeof date, "%Y-%m-%d", &day);
        lines.push_back(Json::object({{"km", at}, {"hours", round(hours, 2)}, {"date", date}, {"who", by}}));
    }
    Json& last = lines.back(); const auto id_ = [&] { return op.at("id"); };
    const auto put = [&](const char* key, const std::vector<Json>& ids) { Json& l = last[key]; if (l.null()) l = Json::list(); const Json::Items had = l.list_(); for (const Json& i : ids) if (!std::count(had.begin(), had.end(), i)) l.push(i); if (l.size() > 60) l.list_().resize(60); };
    const auto count = [&](const char* key, int64_t n) { const Json* j = last.find(key); last[key] = (j ? j->integer() : 0)+n; };
    if (k == "service" || k == "build") {
        std::vector<Json> fresh, fluids; int64_t n = 0; if (const Json* w = out.find("work")) for (const Json& x : w->list_()) { n++; const std::string& s = x.at("text").str(); if (s.size() >= 15 && s.compare(s.size()-15, 15, "new part fitted") == 0) fresh.push_back(x.at("part")); if (s.find("new fluid") != std::string::npos) fluids.push_back(x.at("part")); }
        if (!fresh.empty()) put("new", fresh);
        if (!fluids.empty()) put("fluids", fluids);
        count("jobs", n);
    } else if (k == "fit" && op.get("id").is_text() && t.part.find(op.at("id").str()) >= 0) put(fitted_at.get(op.at("id").str(), {0., 0.})[0] == round(km, 3) ? "new" : "refitted", {id_()});
    else if (k == "flush") put("fluids", {id_()});
    else if (k == "adjust") put("set", {id_()});
    else if (k == "repair") put("repaired", {id_()});
    else if (k == "torque") count("screws", 1);
    else if (k == "measure" && out.get("measured").truth()) { Json& m = last["measured"]; if (m.null()) m = Json::object(); m[op.at("id").str()] = out.at("measured").at("value"); while (m.size() > 40) m.fields_().erase(m.fields_().begin()); }
    if (last.size() == 4) lines.pop_back();                            // nothing worth a line
    if (lines.size() > 40) lines.erase(lines.begin(), lines.end()-40);
}
Json Assembly::record() const {                                        // odometer, fluids and service book, for the garage
    Json fluids = Json::object(), fitted = Json::object(), off = Json::object(); for (const Fluid& f : FLUIDS) fluids[f.id] = Json::object({{"name", f.name}, {"ran", round(ran(f.id)[0], 1)}, {"every", lifes().interval.at(f.id)}, {"wear", round(aged.get(f.id, 0.), 3)}});
    for (const auto& [i, v] : fitted_at.l) fitted[i] = round(v[0], 1);
    for (const auto& [i, v] : aside.l) off[i] = round(v[0], 1);
    return Json::object({{"km", round(km, 1)}, {"hours", round(hours, 2)}, {"pace", pace}, {"fluids", fluids}, {"book", book}, {"due", due()}, {"fitted", fitted}, {"aside", off}});
}
void Assembly::save_wear(Json& out) const {
    if (km != 0.) { out["driven"] = Json::Items{km, hours}; out["seed"] = seed; }
    const auto times = [&](const char* k, const Ordered<std::array<double, 2>>& o) { if (o.l.empty()) return; Json j = Json::object(); for (const auto& [i, v] : o.l) j[i] = Json::Items{v[0], v[1]}; out[k] = std::move(j); };
    times("fitted_at", fitted_at); times("aside", aside); if (!aged.l.empty()) { Json j = Json::object(); for (const auto& [i, v] : aged.l) j[i] = v; out["aged"] = std::move(j); }
    if (book.size()) out["book"] = book;
}
void Assembly::load_wear(const Json& d) {
    const auto pair = [](const Json& v) { return v.is_list() && v.size() == 2 && number(v[0]) && number(v[1]); };
    if (const Json& a = d.get("driven"); pair(a)) { km = a[0].number(); hours = a[1].number(); }
    for (auto [k, into] : {std::pair("fitted_at", &fitted_at), std::pair("aside", &aside)}) if (const Json& j = d.get(k); j.is_object()) for (const auto& [i, v] : j.fields_()) if ((t.part.find(i) >= 0 || fluid(i)) && pair(v)) into->set(i, {v[0].number(), v[1].number()});
    if (const Json& j = d.get("aged"); j.is_object()) for (const auto& [i, v] : j.fields_()) { const std::string k = kind_of(i); if (number(v) && (fluid(i) || i == "metal" || i == "flat" || (t.part.find(i) >= 0 && (k == "tyre" || k == "disc")))) aged.set(i, clip(v.number(), 0., i == "metal" ? 1e4 : 2.)); }
    if (const Json& l = d.get("book"); l.is_list()) { book = Json::list(); for (size_t n = l.size() > 40 ? l.size()-40 : 0; n < l.size(); n++) if (const Json& e = l[n]; e.is_object() && number(e.get("km")) && number(e.get("hours")) && e.get("who").is_text()) book.push(e); }
}
}
