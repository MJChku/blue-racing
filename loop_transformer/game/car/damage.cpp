// What a race or a crash does to the parts.
// damage(report) spends the crash energy on the parts that stand in its way, bends or breaks what carried more than it could, and records heat and wear. Suspension links bend in
// the engine, which says by how much. A damaged part keeps a record; spec() and joint() read it.
#include "assembly.hpp"
#include "../base/num.hpp"
#include "frame.hpp"
#include <algorithm>
#include <cmath>
#include <mutex>

namespace game::car {
namespace {
constexpr double ZONE_ENERGY = 85e3;                                   // J for damage 1 in one hull zone, as in engine/world.cpp
constexpr double ELASTIC = .02;                                        // share of the destroying energy that a part springs back from
constexpr double FELT = 300.;                                          // J, below this a touch only marks the paint
constexpr size_t MOST_DENTS = 40;
// Energy that each kind of part takes up before it is destroyed, J per kg, and how it fails. Estimates: crash boxes and castings of
// alloy take 8 to 20 kJ/kg when they fold well; thin panels, glass and lamps break with far less.
enum Mode { Panel, Glass, Core, Frame, Rim, Upright, Bracket };
struct Exposed { double energy; Mode mode; };
const std::map<std::string, Exposed>& exposed() {
    static const auto all = [] {
        std::map<std::string, Exposed> m; const auto add = [&](Mode mode, std::initializer_list<std::pair<const char*, double>> l) { for (const auto& [k, e] : l) m[k] = {e, mode}; };
        add(Panel, {{"front_clam", 600}, {"rear_clam", 600}, {"splitter", 800}, {"canard_lower", 800}, {"canard_upper", 800}, {"vents", 600}, {"diffuser", 800}, {"floor", 800}, {"floor_hatch", 800}, {"skirt", 1000}, {"wing", 800}, {"endplate", 800}, {"gurney", 800},
            {"mirror", 500}, {"arch", 800}, {"fin", 800}, {"wheel_arch", 400}, {"headlight", 400}, {"rear_lights", 300}, {"brake_duct", 500}});
        add(Glass, {{"window", 150}, {"windscreen", 150}, {"rear_window", 150}}); add(Core, {{"radiator", 2000}, {"intercooler", 1500}, {"oil_cooler", 1500}});
        add(Frame, {{"crash_front", 8000}, {"crash_rear", 8000}, {"wing_post", 4000}, {"door", 2000}, {"roof", 1000}, {"exhaust", 2000}, {"subframe_front", 6000}, {"subframe_rear", 6000}, {"rack", 3000}, {"damper", 2000}, {"tub", 8000}, {"gear_case", 6000}});
        add(Rim, {{"rim", 2500}}); add(Upright, {{"upright", 3000}});  // the engine itself bends the links
        for (const std::string l : LINKS) m["pickup_"+l] = {3000, Bracket};
        return m;
    }(); return all;
}
const std::set<std::string> UNDER{"floor", "floor_hatch", "splitter", "skirt", "diffuser", "crash_front", "crash_rear", "subframe_front", "subframe_rear", "tub"};          // what the road can reach from below
const std::vector<int>& shows() {                                      // what a dent can show on
    static const auto l = [] { std::vector<int> out; const Tables& t = tables(); for (size_t i = 0; i < t.parts.size(); i++) { const Part& p = t.parts[i]; if (p.drawn || exposed().count(p.kind) || link_of(p.kind) >= 0) out.push_back(int(i)); } return out; }(); return l;
}
double number(const Json& j, double low = -1e12, double high = 1e12) { const double x = j.is_number() ? j.number() : j.kind() == Json::Bool ? double(j.boolean()) : throw std::invalid_argument("expected a number"); return std::isfinite(x) ? clip(x, low, high) : 0.; }
double number(double x, double low, double high) { return std::isfinite(x) ? clip(x, low, high) : 0.; }
Vec unit(const Vec& v) { double n = std::sqrt(sum({v[0]*v[0], v[1]*v[1], v[2]*v[2]})); if (n == 0.) n = 1.; return v/n; }
std::string share(double x) { char b[32]; std::snprintf(b, sizeof b, "%.0f%%", x*100); return b; }
std::string mm(double x) { char b[32]; std::snprintf(b, sizeof b, "%.1f", x*1e3); return b; }
std::vector<int> nearest(const Vec& point) {                           // exposed parts by their distance from a point, closest first
    const Tables& t = tables(); std::vector<std::pair<double, int>> l;
    for (size_t i = 0; i < t.parts.size(); i++) if (exposed().count(t.parts[i].kind)) { const Part& p = t.parts[i]; Sum s; for (size_t j = 0; j < 3; j++) s.add(power(std::max(std::fabs(point[j]-p.centre[j])-p.size[j]/2, 0.), 2)); l.emplace_back(round(std::sqrt(s.value()), 3), int(i)); }
    std::sort(l.begin(), l.end(), [&](const auto& a, const auto& b) { return a.first != b.first ? a.first < b.first : t.parts[size_t(a.second)].id < t.parts[size_t(b.second)].id; }); std::vector<int> out; for (const auto& x : l) out.push_back(x.second); return out;
}
}
// ---------- dents ----------
// Keeps the dents that hits left: x, y, z, inward direction, depth m, scraping. race/car.js bends the panels by them.
void Assembly::press(const std::vector<Hit>& hits) {                   // a car stops at about 25 g in its crumple zones, which gives the depth
    for (const Hit& x : hits) {
        const double v = std::min(x.closing, x.impulse/1100), depth = (v >= 2 ? std::min(.55, v*v/490) : 0.)*(x.other == -2 ? .35 : 1.), scrape = clip(.10+x.closing*.045, .1, .6); const Vec at{clip(x.on[0], -1., 1.), clip(x.on[1], .14, 1.08), clip(x.on[2], -2.3, 2.25)};
        if (depth < .02 && std::any_of(dents.begin(), dents.end(), [&](const auto& d) { Sum s; for (size_t k = 0; k < 3; k++) s.add(power(at[k]-d[k], 2)); return s.value() < .09 && d[7] >= .6*scrape; })) continue;
        dents.push_back({round(at[0], 3), round(at[1], 3), round(at[2], 3), round(x.way[0], 3), round(x.way[1], 3), round(x.way[2], 3), round(depth, 3), round(scrape, 3)});
    }
    if (dents.size() <= MOST_DENTS) return;
    std::vector<size_t> keep(dents.size()); for (size_t k = 0; k < keep.size(); k++) keep[k] = k;
    std::stable_sort(keep.begin(), keep.end(), [&](size_t a, size_t b) { return -dents[a][6]-.1*dents[a][7] < -dents[b][6]-.1*dents[b][7]; }); keep.resize(MOST_DENTS); std::sort(keep.begin(), keep.end());
    for (auto& m : mended) m.second = int(std::count_if(keep.begin(), keep.end(), [&](size_t k) { return int(k) < m.second; }));
    std::vector<std::array<double, 8>> left; for (const size_t k : keep) left.push_back(dents[k]); dents.swap(left);
}
void Assembly::smooth(const std::vector<int>& ids) {                   // these parts are new or straight again, so the dents so far do not show on them
    const int n = int(dents.size()); if (!n) return;
    reshaped = true; for (const int i : ids) mended[i] = n;
    for (const int i : shows()) if (on[size_t(i)]) { const auto m = mended.find(i); if (m == mended.end() || m->second < n) return; }
    dents.clear(); mended.clear();
}
bool laminate(const std::string& kind) { const auto e = exposed().find(kind); return kind == "tub" || kind == "roof" || kind == "door" || (e != exposed().end() && e->second.mode == Panel && kind != "mirror" && kind != "headlight" && kind != "rear_lights"); }
// ---------- records ----------
Harm& Assembly::harmed(int i) { auto& x = harm[size_t(i)]; if (!x) { long last = -1; for (const auto& y : harm) if (y) last = std::max(last, y->nth); x.emplace(); x->nth = last+1; } return *x; }
Harm& Assembly::mark(int i, Harm::Kind kind, double amount) { Harm& x = harmed(i); x.kind = kind; x.amount = round(clip(amount, 0., 1.), 4); if (x.weak && *x.weak >= 1) x.weak.reset(); return x; }
std::optional<Harm> Assembly::clean(const Json& d) const {             // a damage record from a save, or none
    if (!d.is_object() || !d.get("kind").is_text()) return {};
    Harm x; int k = -1; for (int n = 0; n < 9; n++) if (d.at("kind").str() == HARMS[n]) k = n;
    if (k < 0) return {};
    x.kind = Harm::Kind(k); x.amount = d.find("amount") ? number(d.at("amount"), 0., 1.) : 0.;
    if (const Json* v = d.find("length")) x.length = number(*v, -.1, 0.);
    if (const Json* v = d.find("dent")) x.dent = number(*v, 0., .3);
    if (const Json* v = d.find("camber")) x.camber = number(*v, -10., 10.);
    if (const Json* v = d.find("toe")) x.toe = number(*v, -10., 10.);
    if (const Json* v = d.find("weak")) x.weak = number(*v, .2, 1.);
    if (const Json& s = d.get("shift"); s.is_object()) for (const auto& [c, v] : s.fields_()) if (c.size() == 1 && c[0] >= '0' && c[0] <= '3' && v.size() == 3) x.shift.push_back({c[0]-'0', {number(v[0], -.1, .1), number(v[1], -.1, .1), number(v[2], -.1, .1)}});
    return x;
}
Vec Assembly::moved(int i, int corner) const { const auto& x = harm[size_t(i)]; if (x) for (const auto& [k, v] : x->shift) if (k == corner) return v; return {}; }
std::array<double, 3> Assembly::tube(int i) const {
    const auto& x = harm[size_t(i)]; const Part& p = part(i); return rod(p.corner/2, link_of(p.kind), version(i).id, x ? -x->length.value_or(0.) : -0., x ? x->weak.value_or(1.) : 1.);
}
// ---------- mechanisms ----------
void Assembly::fold(int i, double shorter, bool torn) {                // a link is so many metres shorter than when it was straight, as the engine found it. A kink of BREAK_ANGLE tears it
    const auto& x = harm[size_t(i)]; const double old = x ? -x->length.value_or(0.) : -0.; shorter = std::max(shorter, old); const double part_ = std::acos(clip(1-shorter/tube(i)[2], -1., 1.))/BREAK_ANGLE; const bool open = x && x->open();
    if (open && shorter <= old+1e-6) return;
    if (torn || part_ >= 1 || open) { Harm& y = mark(i, Harm::Broken, 1.); if (shorter > 1e-5) y.length = -round(shorter, 6); }
    else if (shorter > std::max(old+2e-6, 1e-5)) mark(i, Harm::Bent, part_).length = -round(shorter, 6);
}
void Assembly::flatten(int i, double depth) {                          // the flange of a rim has a lasting dent of `depth` metres, as the engine found it. The deepest one counts
    const auto& x = harm[size_t(i)]; if (depth <= (x ? x->dent.value_or(0.) : 0.)+2e-6 || depth < 1e-4) return;
    const double amount = std::max(hurt(i), depth/FLANGE); const bool open = x && x->open(); mark(i, amount >= 1 || open ? Harm::Broken : Harm::Bent, amount).dent = round(depth, 6);
}
void Assembly::shift(int i, int corner, const Vec& v) {
    const Vec old = moved(i, corner); Harm& x = harmed(i); Vec to; for (size_t k = 0; k < 3; k++) to[k] = round(clip(old[k]+v[k], -.1, .1), 5);
    for (auto& s : x.shift) if (s.first == corner) { s.second = to; return; }
    x.shift.emplace_back(corner, to);
}
void Assembly::stretch(const std::vector<int>& ids, double by) {       // bolts bent by `by` metres lose that much of what they can still give, and the clamp that goes with it
    for (const int f : ids) {
        const Screw& s = screw(f); Turned& v = screws[size_t(f)]; if (v[3] <= 0 || v[0] <= 0) continue;
        const double room = s.room*s.pitch*1e-3, q = std::min(by/room, 1.), good = v[3]-q; if (good <= 0) { v = {0., 0., 0., 0.}; continue; }
        const double clamp = std::max(0., v[1]-s.per_turn*q*s.room); v = {v[0], clamp, s.nut*s.diameter*1e-3*clamp, good};
    }
}
void Assembly::overload(int joint, double peak, double slip) {         // the joint gave way by `slip` under more than its weakest member could carry
    const auto e = members(joint); if (!e || e->empty()) return;
    const Member& w = *std::min_element(e->begin(), e->end(), [](const Member& a, const Member& b) { return a.bend < b.bend; }); if (peak < .95*w.bend) return;
    if (w.kind == Member::Bracket) {
        const int n = joint%20, k = n/5; const size_t i = size_t(n%5); const Hard& c = hard(k); const Vec u = unit(c.inner[i]-c.outer[i]); const double far = std::min(slip, .05); shift(w.part, k, {u[0]*far, u[1]*far, u[2]*far}); mark(w.part, Harm::Bent, hurt(w.part)+slip/.05);
    } else if (w.ids) stretch(*w.ids, slip);
}
// The joint separated: its weakest member breaks. Nothing happens when it is already open.
// The engine also opens the joint of a link whose tube tore at its kink. The load was then below what the joint holds.
void Assembly::part_ways(int joint, double peak) {
    const auto e = members(joint); if (!e || e->empty()) return;
    const Member* w = &*std::min_element(e->begin(), e->end(), [](const Member& a, const Member& b) { return a.strength < b.strength; });
    if (peak < .99*w->strength) for (const Member& m : *e) if (m.kind == Member::Tube) { w = &m; break; }
    if (w->kind == Member::Bolts) { for (const int f : *w->ids) if (screws[size_t(f)][3] > 0) screws[size_t(f)] = {0., 0., 0., 0.}; } else mark(w->part, Harm::Broken, 1.);
}
void Assembly::tear(int i) {                                           // part i leaves the car and takes along everything that only it held
    if (!on[size_t(i)]) return;
    std::vector<char> gone(on.size()); gone[size_t(i)] = 1; const auto off = [&](int p) { return bool(gone[size_t(p)]); };
    for (const int p : t.order) {
        const Part& q = part(p); if (off(p) || !on[size_t(p)] || std::none_of(q.needs.begin(), q.needs.end(), off)) continue;
        if (std::all_of(q.fasteners.begin(), q.fasteners.end(), [&](int f) { return off(screw(f).onto) || screw(f).onto == p || !holds(f); })) gone[size_t(p)] = 1;
    }
    for (size_t f = 0; f < screws.size(); f++) {
        const Screw& s = t.screws[f]; if (!off(s.part) && !off(s.onto)) continue;
        const bool stub = (on[size_t(s.onto)] && !off(s.onto)) || !off(s.part); const double left = std::min(screws[f][3], 0.); screws[f] = {0., 0., 0., left != 0. ? left : stub ? 0. : -1.};
    }
    for (size_t p = 0; p < on.size(); p++) if (gone[p]) { on[p] = 0; const long nth = harmed(int(p)).nth; Harm x; x.kind = Harm::Lost; x.amount = 1.; x.nth = nth; harm[p] = x; }
}
double Assembly::crush(Vec point, double energy, bool under) {         // spends crash energy on the parts behind `point`, the nearest first. The road below only reaches what lies there. Returns what is left over
    for (double& x : point) x = round(number(x, -1e12, 1e12), 3);
    const Vec way = unit(Vec{0., .39, -.22}-point); double left = energy; const std::vector<int> all = nearest(point);
    for (const double part_ : {.5, 1.}) for (const int i : all) {      // the first pass spreads the load over several layers, the second goes on until the energy is used up
        if (left < 20.) return left;
        const Part& p = part(i); if (!on[size_t(i)] || (under && !UNDER.count(p.kind))) continue;
        const Exposed& e = exposed().at(p.kind); const double h0 = hurt(i); if (const auto& x = harm[size_t(i)]; (x && (x->open() || x->kind == Harm::Burst)) || h0 >= 1) continue;
        double full = e.energy*version(i).mass; full *= now(i).get("tough", 1.); if (t.system.find(p.id) >= 0) full = std::max(1., full*firm(p.id)); const double take = std::min(part_*left, full*(1-h0)); left -= take;
        if (h0+take/full > ELASTIC) dent(i, e.mode, h0+take/full, take/full, way, point);
    }
    return left;
}
void Assembly::dent(int i, int mode, double amount, double more, const Vec& way, const Vec& point) {
    const bool front = point[2] > 0; const Part& p = part(i);
    switch (Mode(mode)) {
        case Panel: if (amount > .999) tear(i); else mark(i, Harm::Cracked, amount); break;
        case Glass: mark(i, amount > .3 ? Harm::Broken : Harm::Cracked, amount > .3 ? 1. : amount); break;
        case Rim: { mark(i, amount > .999 ? Harm::Broken : Harm::Bent, amount); const int tyre = id("tyre."+p.place); if (amount > .6 && on[size_t(tyre)]) mark(tyre, Harm::Burst, 1.); break; }
        case Upright: {
            const auto& x = harm[size_t(i)]; const double camber = round((x ? x->camber.value_or(0.) : 0.)-2.5*more, 4), toe = round((x ? x->toe.value_or(0.) : 0.)+(front == (p.corner < 2) ? -3. : 3.)*more, 4); Harm& y = mark(i, Harm::Bent, amount); y.camber = camber; y.toe = toe; break;
        }
        case Bracket: mark(i, Harm::Bent, amount); shift(i, p.corner, {.02*more*way[0], .02*more*way[1], .02*more*way[2]}); break;
        case Core: mark(i, Harm::Cracked, amount); break;
        case Frame:
            mark(i, p.kind == "tub" || p.kind == "roof" || p.kind == "door" ? Harm::Cracked : Harm::Bent, amount);
            if (p.kind == "subframe_front" || p.kind == "subframe_rear") shift(i, (point[0] > 0 ? 0 : 1)+(p.kind == "subframe_front" ? 0 : 2), {.03*more*way[0], .03*more*way[1], .03*more*way[2]});          // the hit side of the frame folds towards the middle of the car by up to 30 mm
    }
}
// ---------- the report ----------
// Takes in what a race did. Call it once with totals, before the next race. Every key is optional:
//   joints       {name: [peak N, sum of slip m, separated]} or the engine's flat array; without it, all that heard() has seen
//   dents        hits as press() takes them
//   link_shortening, link_fractured  per link in the order of link_len: metres lost in all since it was straight, and whether it tore, as in state.def
//   rim_crush    lasting dent per rim in m, as rim_crush_m in state.def
//   damage       hull zones 0 to 1 as in state.def, or impacts=[{point: [x, y, z] in car space, energy: J, under: true for the road under the car}]
//   wear, burst  per tyre;  disc_temp  highest, per corner
//   pad_wear, disc_wear  depth lost per face in m, per corner, as in state.def
//   coolant_temp, oil_temp  highest;  engine_health, fuel (kg)  as at the end
// Answers {changed, damage: [{part, text}]}.
Json Assembly::damage(const Json& r) {
    const Shot old = snapshot(); const auto given = [&](const char* k) -> const Json* { const Json* j = r.find(k); return j && !j->null() ? j : nullptr; };
    const auto row = [&](const char* k, size_t n) { std::vector<double> v(n, 0.); if (const Json* j = given(k); j && j->truth()) { v.clear(); for (const Json& x : j->list_()) v.push_back(number(x)); v.resize(std::max(n, v.size()), 0.); } return v; };
    const auto one = [&](const char* k) { const Json* j = given(k); return j ? number(*j) : 0.; }; const double health = engine_health();
    std::vector<std::pair<int, Loaded>> all = loads;
    if (const Json* j = given("joints")) {
        all.clear(); if (j->is_object()) { for (const auto& [n, x] : j->fields_()) if (const int k = t.joint.find(n); k >= 0) all.push_back({k, {x[0].number(), x[1].number(), x[2].truth() ? 1. : 0.}}); }
        else { const auto v = j->numbers(); const size_t n = v.size()/size_t(JOINTS); for (int k = 0; k < JOINTS; k++) { const double* x = &v[n*size_t(k)]; all.push_back({k, {x[0], x[1], x[2]}}); } }
    }
    for (const auto& [j, x] : all) {
        if (t.joined[size_t(j)].empty()) continue;
        if (x.gone != 0) {
            part_ways(j, x.peak); const std::string& name = t.joints[size_t(j)]; const std::string kind = name.substr(0, name.find('.')), n = name.substr(kind.size()+1);
            if (kind == "wheel" || kind == "hub" || kind == "caliper") tear(id((kind == "wheel" ? "rim." : kind == "hub" ? "hub." : "caliper.")+std::string(CORNERS[std::stoi(n)])));
            else if (kind == "aero") for (const int c : t.joined[size_t(j)]) tear(t.clusters[size_t(c)].part);
        } else if (x.slip > 0) overload(j, x.peak, x.slip);
    }
    { const std::vector<double> less = row("link_shortening", 20), torn = row("link_fractured", 20); for (size_t n = 0; n < 20; n++) { const int i = id(std::string(LINKS[n%5])+"."+CORNERS[n/5]); if (on[size_t(i)]) fold(i, number(less[n], 0., .1), torn[n] > .5); } }
    struct Blow { Vec at; double energy; bool under; }; std::vector<Blow> hits;
    if (const Json* j = given("impacts")) for (const Json& x : j->list_()) hits.push_back({{number(x.at("point")[0]), number(x.at("point")[1]), number(x.at("point")[2])}, number(x.at("energy"), 0.), x.get("under").truth()});
    if (hits.empty()) if (const Json* j = given("damage")) for (size_t z = 0; z < j->size(); z++) hits.push_back({{z&1 ? -body().half_body : body().half_body, z&4 ? .95 : .35, z&2 ? body().tail : body().nose}, ZONE_ENERGY*number((*j)[z], 0., 1.), false});          // the corner of the body where the hull zone lies: bit 0 right, bit 1 rear, bit 2 high
    std::vector<Hit> pressed; if (const Json* j = given("dents")) for (const Json& x : j->list_()) { const auto on_ = x.at("on").numbers(), way = x.at("way").numbers(); pressed.push_back({{on_[0], on_[1], on_[2]}, {way[0], way[1], way[2]}, x.at("closing").number(), x.at("impulse").number(), int(x.at("other").number())}); }
    press(pressed); for (const Blow& b : hits) if (b.energy > FELT) crush(b.at, b.energy, b.under);
    const auto wear = row("wear", 4), disc_wear = row("disc_wear", 4), pad_wear = row("pad_wear", 4), burst = row("burst", 4), crushed = row("rim_crush", 4), hottest = row("disc_temp", 4);
    for (size_t k = 0; k < 4; k++) {
        const std::string c = CORNERS[k]; const int tyre = id("tyre."+c), disc = id("disc."+c), rim = id("rim."+c); double& w = worn[size_t(tyre)]; if (on[size_t(tyre)]) w = 1-(1-w)*(1-clip(wear[k], 0., 1.));
        double& d = worn[size_t(disc)]; d = clip(d+std::max(0., disc_wear[k])/now(disc)["spare"], 0., 1.);
        for (const std::string p : {"pad_inner.", "pad_outer."}) { const size_t n = size_t(id(p+c)); if (on[n]) worn[n] = clip(worn[n]+std::max(0., pad_wear[k])/PAD_DEPTH, 0., 1.); }
        if (burst[k] > 0 && on[size_t(tyre)]) mark(tyre, Harm::Burst, 1.);
        if (on[size_t(rim)]) flatten(rim, number(crushed[k], 0., .3));
        // Iron discs craze above about 650 C, carbon ceramic ones oxidise above about 1000 C.
        const double hot = (hottest[k]-(version(disc).id == "ceramic" ? 1000. : 650.))/300; if (hot > .02 && on[size_t(disc)]) mark(disc, Harm::Cracked, std::max(hurt(disc), hot));
    }
    std::vector<double> bent = row("valve_bent", 8), burnt = row("valve_burnt", 8), scored = row("ring_scored", 8), thrown = row("rod_failed", 8); for (auto* v : {&bent, &burnt, &scored, &thrown}) for (double& x : *v) x = clip(x, 0., 1.);
    double lost = given("engine_health") && health > 0 ? one("engine_health")/health : 1.;
    if (!given("valve_bent") && lost < .999 && one("coolant_temp") <= 120 && one("oil_temp") <= 155) {
        // A report without the valves: they are what an engine of normal temperature loses. The ones with the least room go first.
        const auto s = spec(); std::vector<std::pair<double, size_t>> weak, order; for (size_t n = 0; n < 8; n++) { if (s->rod_break_rpm[n] > 0) weak.emplace_back(s->rod_break_rpm[n], n); if (s->valve_hit_rpm[n] > 0) order.emplace_back(s->valve_hit_rpm[n], n); }
        std::sort(weak.begin(), weak.end()); std::sort(order.begin(), order.end()); if (lost < .01 && !weak.empty() && weak[0].first < (order.empty() ? 1e9 : order[0].first)) { thrown[weak[0].second] = 1.; lost = 1.; }
        const int many = int(std::ceil((1-lost)*8-1e-6)); for (int k = 0; k < int(order.size()) && k < many; k++) bent[order[size_t(k)].second] = 1.;
    }
    for (int n = 0; n < 8; n++) {
        const std::string q = to_s(n+1); const size_t k = size_t(n); const int piston = id("piston."+q); if (scored[k] > .01) mark(piston, Harm::Scored, std::max(hurt(piston), scored[k]));
        if (thrown[k] >= 1) for (const std::string p : {"con_rod.", "rod_cap.", "piston."}) if (const int i = id(p+q); on[size_t(i)]) mark(i, Harm::Broken, 1.);
        if (bent[k] == 0. && burnt[k] <= .01) continue;
        const auto met = bent[k] != 0. ? meeting(n+1) : std::array<bool, 4>{};
        for (int v = 0; v < 4; v++) {
            const int i = id("valve."+q+VALVES[v]); if (!on[size_t(i)]) continue;
            if (met[size_t(v)]) mark(i, Harm::Bent, 1.); else if (burnt[k] > .01 && v >= 2 && warm_lash(q+VALVES[v]) < 0) mark(i, Harm::Burnt, std::max(hurt(i), burnt[k]));
        }
    }
    run_for(ran_for, !given("bearing_worn")); ran_for = 0.; double worst = 0.;
    if (const Json* j = given("bearing_worn")) { for (size_t b = 0; b < std::min<size_t>(13, j->size()); b++) overlay(int(b), number((*j)[b], 0., 1.)); if (j->size()) { worst = -HUGE_VAL; for (const Json& x : j->list_()) worst = std::max(worst, number(x)); } }
    if (given("engine_health") && health > 0) {                        // what the engine lost: boiled coolant blows the head gaskets, hot or missing oil scores the bearings
        double kept = clip(one("engine_health")/health, 0., 1.); Sum hurt_; for (size_t n = 0; n < 8; n++) hurt_.add(std::max({bent[n], burnt[n], .5*scored[n]})); const double valves = .125*hurt_.value()/health+(*std::max_element(thrown.begin(), thrown.end()) >= 1)+(worst >= 1); kept = std::min(1., kept+valves);
        if (kept < .999) {
            const double water = one("coolant_temp")-120, oil = one("oil_temp")-155; const int crank = id("crankshaft");
            if (water > 0 && water >= oil) { for (const std::string s : {"l", "r"}) { const int g = id("head_gasket."+s); mark(g, Harm::Blown, 1-(1-hurt(g))*std::sqrt(kept)); } } else mark(crank, Harm::Scored, 1-(1-hurt(crank))*kept);
        }
    }
    if (given("fuel")) { const int a = t.knob.at("fuel"); const Num most = t.knobs[size_t(a)].most; const double x = std::max(0., one("fuel"))/.745; set[size_t(a)] = x > most ? most : Num(round(x, 3)); }
    loads.clear(); watched.reset(); Json out = since(old), said = Json::list();
    for (size_t i = 0; i < harm.size(); i++) if (harm[i] && harm[i] != old.harm[i]) said.push(Json::object({{"part", t.parts[i].id}, {"text", fault(int(i))}}));
    out["damage"] = std::move(said); return out;
}
Json Assembly::fault(int i) const {                                    // the damage of a part in words
    const auto& y = harm[size_t(i)]; if (!y) return {};
    const Harm& x = *y; const Part& p = part(i); const std::string& n = p.name; const std::string a = share(x.amount);
    if (x.kind == Harm::Broken && link_of(p.kind) >= 0) return n+": torn apart";
    if (x.kind == Harm::Bent && x.dent) return n+": "+(x.amount > *x.dent/FLANGE+.001 ? "bent ("+a+") and " : "")+"dented, "+mm(*x.dent)+" mm";
    if (x.kind == Harm::Bent && x.length) return n+": bent, "+mm(-*x.length)+" mm too short";
    switch (x.kind) {
        case Harm::Bent: return n+": bent ("+a+")"; case Harm::Cracked: return n+": cracked ("+a+")"; case Harm::Broken: return n+": broken"; case Harm::Burst: return n+": burst"; case Harm::Blown: return n+": blown ("+a+")";
        case Harm::Scored: return n+(p.kind == "crankshaft" ? ": bearings scored ("+a+")" : ": scored ("+a+")"); case Harm::Burnt: return n+": burnt ("+a+")"; case Harm::Lost: return n+": torn off"; default: return n+": repaired, weaker than new";
    }
}
}
