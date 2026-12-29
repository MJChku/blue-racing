// Putting the car right: repair on the bench, and whole jobs planned as the same steps an owner takes in the garage.
#include "assembly.hpp"
#include "../base/num.hpp"
#include "frame.hpp"
#include "lives.hpp"
#include <algorithm>
#include <cmath>

namespace game::car {
namespace {
constexpr double REPAIRABLE = .6;                                      // damage above this share cannot be put right, only replaced
constexpr const char* IN_PLACE[] = {"tub", "subframe_front", "subframe_rear"};          // repaired on the car: everything else hangs on them
// Seconds for one person with everything at hand (estimates from pit and workshop practice).
constexpr double GUN = 2.5, HAND = 9., TORQUE = 4., SCREW = 6., ADJUST = 20., MAP = 4., FILL = 30.;
// In the garage nothing is laid out. Every part is freed of its lines, put down, cleaned, looked at and offered up again (s off, s on), and every screw is found, cleaned and
// started by hand, which takes as long again as turning it. Set so that a clutch comes to about three hours for one person on this open racing car; the thread of a workshop on the one of a road-going GT3 says 8 h.
constexpr double HANDLE[2] = {120., 180.}, SMALL[2] = {15., 30.}, SCREW_CARE = 2.;
constexpr double RACK = 300., STAND = 1800.;                           // the car onto the lift and down again; the engine out onto a stand and back in, its wires and lines
constexpr double TYRE = 600., CHARGE = 3600., REPAIR = 5400., ALIGN = 2700.;          // a tyre taken off its rim, fitted and balanced; charging a flat battery; straightening or patching a part; measuring and setting the wheels
constexpr double WHEEL = 14.;                                          // the same for a pit crew, which has the new tyre ready on a rim
constexpr double COOL_WATER = 7200., COOL_PIPES = 1800.;               // wait before hot water is let out (estimate; a radiator maker advises "a few hours") and before turbos and exhaust can be touched
constexpr double STAGES[] = {.4, .7, 1., 1., 1., 1.};                  // shares of the torque in each round on a cylinder head
using Kinds = std::set<std::string>;
const Kinds HOT_PIPES{"turbo", "turbo_oil", "wastegate", "header", "header_gasket", "downpipe", "exhaust", "heat_shield"};
// Letting it out, work to fill, check and bleed. Oil runs out warm: 20 minutes is the drip time an owner quotes from the maker for a 911 Turbo.
struct Drain { const char* at; const char* text; double wait, seconds; Kinds opens; };
const Drain DRAINS[] = {{"sump", "Oil drained, filled and its level checked with the engine warm", 1200., 900., {"engine_oil_type", "oil_filter", "sump", "oil_pump", "oil_cooler", "oil_cooler_lines", "timing_cover", "crankshaft"}},
    {"header_tank", "Coolant drained, filled and bled", 900., 1800., {"water_pump", "thermostat", "coolant_pipes", "radiator", "side_radiator", "head", "block", "core_plug"}},
    {"gear_case", "Gearbox oil drained and filled", 900., 600., {"gear_oil_type", "gear_case", "gear_cover", "gear_oil_cooler"}}};
constexpr double BLEED = 300., FLUSH = 900.;
const char* const BRAKES[] = {"caliper", "brake_hose", "master_front", "master_rear", "brake_line_front", "brake_line_rear", "reservoir_front", "reservoir_rear", "abs_unit"};
bool begins(const std::string& s, std::string_view with) { return s.compare(0, with.size(), with) == 0; }
bool ends(const std::string& s, std::string_view with) { return s.size() >= with.size() && s.compare(s.size()-with.size(), with.size(), with) == 0; }
std::string lower(std::string s) { for (char& c : s) if (c >= 'A' && c <= 'Z') c = char(c+32); return s; }
[[noreturn]] void refuse(const std::string& s) { throw std::invalid_argument(s); }
bool aligned(const std::string& k) { static const Kinds l = [] { Kinds o{"upright", "rack", "subframe_front", "subframe_rear"}; for (const std::string x : LINKS) { o.insert(x); o.insert("pickup_"+x); } return o; }(); return l.count(k); }
bool mendable(const std::string& k) {                                  // steel, or a laminate that takes a patch
    static const Kinds l = [] { Kinds o{"subframe_front", "subframe_rear", "wing_post", "rim", "exhaust", "crash_front", "crash_rear", "rack", "tub", "roof", "door"}; for (const std::string x : LINKS) { o.insert(x); o.insert("pickup_"+x); } return o; }();
    return l.count(k) || laminate(k);
}
struct Hand { const Tool *undo, *wrench; };
const std::vector<Hand>& hands() {                                     // for each screw the tool that takes it out, a gun where it fits, otherwise the longest lever; and the wrench that tightens it
    static const auto l = [] {
        const Tables& t = tables(); std::vector<Hand> out;
        for (const Screw& s : t.screws) {
            Hand h{nullptr, nullptr}; bool gun = false;
            for (const Tool& q : t.tools) {
                if (!std::count(q.heads.begin(), q.heads.end(), s.head) || !std::count(q.sizes.begin(), q.sizes.end(), s.size)) continue;
                if (q.id == "gun" && q.most >= s.torque*1.3) { h.undo = &q; gun = true; } else if (!gun && (!h.undo || q.most > h.undo->most)) h.undo = &q;
                if (!h.wrench && q.reads && q.most >= s.torque) h.wrench = &q;
            }
            if (!h.undo || !h.wrench) throw std::logic_error("no tool for "+s.id);
            out.push_back(h);
        }
        return out;
    }();
    return l;
}
double lift(const Part& p) { double most = 0.; for (const Variant& v : p.variants) most = std::max(most, v.mass); return std::min(240., 4.+.8*most); }          // time to take a part off or put it on: a reach plus its weight
const std::string& area(const Part& p) {                               // the place around the car where someone works on this part; two people do not get in each other's way in different ones
    const size_t dot = p.id.rfind('.'); if (dot != std::string::npos) for (const auto& c : tables().corners) if (p.id.compare(dot+1, std::string::npos, c) == 0) return c;
    return p.group;
}
struct Log {                                                           // seconds of work on each part, in the order in which it was first touched
    std::vector<std::pair<int, double>> l;
    double* find(int i) { for (auto& x : l) if (x.first == i) return &x.second; return nullptr; }
    double& at(int i) { if (double* x = find(i)) return *x; l.emplace_back(i, 0.); return l.back().second; }
};
struct Extra { int part; std::string text; double seconds; };
// What a job in the garage takes besides the parts themselves: the wait before anything can start, and more work. `touched` parts come off or go on; `driven`: the car comes hot from the track.
std::pair<double, std::vector<Extra>> around(const std::vector<char>& touched, const std::vector<std::string>& fluids, bool driven) {
    const Tables& t = tables(); Kinds kinds; bool raised = !fluids.empty(), water = false; double wait = 0.; std::vector<Extra> out; const auto has = [&](const char* i) { return bool(touched[size_t(t.part.at(i))]); };
    for (size_t i = 0; i < touched.size(); i++) if (touched[i]) { const Part& p = t.parts[i]; kinds.insert(p.kind); raised |= p.group != "cabin" && p.group != "electrics" && p.group != "aero" && p.group != "body"; }          // the rest is done with the car on its wheels
    const auto any = [&](const Kinds& l) { return std::any_of(l.begin(), l.end(), [&](const std::string& k) { return kinds.count(k) > 0; }); };
    if (raised) out.push_back({t.part.at("tub"), "The car lifted and let down", RACK});
    if (has("block")) out.push_back({t.part.at("block"), "Engine taken out and put back", STAND});
    const auto drain = [&](const Drain& d) { wait = std::max(wait, d.wait); out.push_back({t.part.at(d.at), d.text, d.seconds}); };
    for (int n = 0; n < 3; n++) if (any(DRAINS[n].opens)) { drain(DRAINS[n]); water |= n == 1; }
    if (!water && std::count(fluids.begin(), fluids.end(), "coolant")) { drain(DRAINS[1]); water = true; }
    for (const std::string end : {"front", "rear"}) {
        int n = 0; std::set<std::string> at;
        for (size_t i = 0; i < touched.size(); i++) if (touched[i]) {
            const Part& p = t.parts[i]; const auto f = std::find(std::begin(BRAKES), std::end(BRAKES), p.kind); if (f == std::end(BRAKES)) continue;
            if (f-std::begin(BRAKES) >= 2) { if (ends(p.id, end) || p.id == "abs_unit") n = 2; } else if (p.id[p.id.size()-2] == end[0]) at.insert(p.id.substr(p.id.size()-2));
        }
        if (!n) n = int(at.size());
        const int r = t.part.at("reservoir_"+end); if (std::count(fluids.begin(), fluids.end(), "brake_fluid_"+end)) out.push_back({r, "Brake fluid pressed through and brakes bled, "+end, FLUSH}); else if (n) out.push_back({r, "Brakes bled, "+end, n*BLEED});
    }
    if (std::any_of(kinds.begin(), kinds.end(), aligned)) out.push_back({t.part.at("rack"), "Wheels measured and set straight", ALIGN});
    if (driven) wait += std::max(water ? COOL_WATER : 0., any(HOT_PIPES) ? COOL_PIPES : 0.);
    return {wait, out};
}
}
// Straightens metal or patches a laminate. The part must be off, except the frames that carry everything. It stays weaker than new.
Json Assembly::do_repair(const Json& op) {
    const Json& name = op.get("id"); const int i = name.is_text() ? t.part.find(name.str()) : -1; if (i < 0) refuse("No such part");
    const Part& p = part(i); const std::string &n = p.name, &k = p.kind, &v = version(i).id; auto& h_ = harm[size_t(i)]; const bool tube = std::count(std::begin(LINKS), std::end(LINKS), k);
    if (!h_ || (h_->kind != Harm::Bent && h_->kind != Harm::Cracked)) refuse(h_ && h_->kind != Harm::Repaired ? n+" cannot be repaired. Fit a new one" : n+" needs no repair");
    if (h_->amount > REPAIRABLE) refuse(n+" is too badly damaged. Fit a new one");
    if (tube && v == "titanium") refuse("Titanium tube tears when it is straightened cold. Fit a new one");
    if (k == "rim" && v != "forged" && v != "wide") refuse("A cast rim cracks when it is straightened. Fit a new one");
    if (!mendable(k)) refuse(n+" cannot be repaired. Fit a new one");
    if (begins(k, "crash_") && v == "carbon") refuse("A carbon crash structure crumbles when it is hit. Fit a new one");
    if (on[size_t(i)] && !std::count(std::begin(IN_PLACE), std::end(IN_PLACE), p.id)) refuse("Take off "+lower(n)+" first");
    // Cold straightening and patches leave a little of the error and cost strength each time.
    const Harm was = *h_; Harm left; left.nth = was.nth; left.kind = Harm::Repaired; left.amount = round(.1*was.amount, 4); left.weak = round(was.weak.value_or(1.)*(1-.25*was.amount), 4);
    for (const auto x : {&Harm::length, &Harm::dent, &Harm::camber, &Harm::toe}) if (was.*x) left.*x = round(.05**(was.*x), 6);
    for (const auto& [q, s] : was.shift) left.shift.push_back({q, {round(.05*s[0], 6), round(.05*s[1], 6), round(.05*s[2], 6)}});
    h_ = left; smooth({i}); Json out = changed({i}); out["message"] = was.kind == Harm::Bent ? n+" is straight again" : n+" is patched"; return out;
}
bool Assembly::at_torque(int f) const { return screws[size_t(f)][2] >= .95*screw(f).right[2]; }          // whether a torque wrench still clicks at 95 % of the specified torque without turning the screw. New faces flatten each other by some 3 %
bool Assembly::sound(int f) const { const Turned& v = screws[size_t(f)]; return v[3] > .98 && v[1] <= 1.02*screw(f).clamp && tired[size_t(f)].value_or(0.) < TIRED; }
void Assembly::clear(int f, const Do& go) {                            // a broken, lost, stretched or fatigued screw goes, and a new one comes
    const Turned& v = screws[size_t(f)]; const std::string& id = screw(f).id;
    if (v[0] > 0 && v[3] > 0) go(Json::object({{"op", "turn"}, {"id", id}, {"tool", hands()[size_t(f)].undo->id}, {"turns", -100}}), {});
    if (v[3] <= .98 || tired[size_t(f)].value_or(0.) >= TIRED) go(Json::object({{"op", "fit"}, {"id", id}}), {});
}
bool Assembly::fasten(int f, const Do& go) {                           // brings one screw to its torque
    if (at_torque(f) && sound(f)) return false;
    if (!sound(f)) clear(f, go);
    go(Json::object({{"op", "torque"}, {"id", screw(f).id}, {"tool", hands()[size_t(f)].wrench->id}, {"target", screw(f).torque_said.json()}}), {}); return true;
}
int Assembly::fasten_all(const std::vector<int>& ids, const Do& go) {  // the screws of one part. A cylinder head goes down in rounds from the middle outwards, until no bolt gives any more
    int n = 0; if (ids.empty() || part(screw(ids[0]).part).kind != "head_bolts") { for (const int f : ids) n += fasten(f, go); return n; }
    std::vector<int> out; for (const int f : ids) if (!at_torque(f) || !sound(f)) out.push_back(f);
    if (out.empty()) return 0;
    double low = HUGE_VAL, high = -HUGE_VAL; for (const int f : ids) { low = std::min(low, screw(f).pos[2]); high = std::max(high, screw(f).pos[2]); }
    std::vector<std::pair<double, int>> row; for (const int f : ids) row.emplace_back(round(std::fabs(screw(f).pos[2]-(low+high)/2), 3), f);
    std::stable_sort(row.begin(), row.end(), [](const auto& a, const auto& b) { return a.first < b.first; });
    for (const int f : out) if (!sound(f)) clear(f, go);
    for (const double share : STAGES) for (const auto& [far, f] : row) {
        const Screw& s = screw(f); const Num want = share < 1 ? Num(round(share*s.torque, 1)) : s.torque_said; const Turned& v = screws[size_t(f)];
        if (v[2] < want && v != s.right) go(Json::object({{"op", "torque"}, {"id", s.id}, {"tool", hands()[size_t(f)].wrench->id}, {"target", want.json()}}), {});
    }
    return int(out.size());
}
// The workshop does the whole job in real steps. scope is 'all', a group, a part or a list of these.
// It fits what is missing, renews what is damaged or worn, sees to every screw, and fits `variants` {part: version} and sets `adjusters` {id: value} when asked. Without `limit`, a share for all kinds, each kind has its
// own from the manual (wear.cpp). Returns work [{part, text, seconds}], the seconds the job takes with `crew` people (4), and with record=true the operations themselves. With wheels=true a rim and its tyre are changed as one.
Json Assembly::do_service(const Json& op) {
    const size_t N = t.parts.size(); static const Json none = Json::object(), all = "all"; const auto field = [&](const char* k) -> const Json& { const Json& j = op.get(k); return j.truth() ? j : none; };
    const Json* scope = op.find("scope"); if (!scope) scope = &all;
    const Json* given = op.find("limit"); const std::optional<double> limit = given ? std::optional(given->number()) : std::nullopt; const int crew = op.find("crew") ? int(clip(double(int64_t(op.at("crew").number())), 1., 20.)) : 4;
    std::vector<char> chosen(N, 0); std::vector<int> versions(N, -1);
    const auto choose = [&](const Json& x) {
        const std::string k = x.is_text() ? x.str() : ""; if (k == "all") { chosen.assign(N, 1); return; }
        if (const int i = t.part.find(k); i >= 0) { chosen[size_t(i)] = 1; return; }
        if (k.empty() || !std::count(t.groups.begin(), t.groups.end(), k)) refuse("No such part");
        for (size_t i = 0; i < N; i++) if (t.parts[i].group == k) chosen[i] = 1;
    };
    if (scope->is_list()) for (const Json& x : scope->list_()) choose(x); else choose(*scope);
    for (const auto& [i, v] : field("variants").fields_()) { const int p = t.part.find(i), k = p >= 0 && v.is_text() ? part(p).variant(v.str()) : -1; if (k < 0) refuse("No such version of this part"); versions[size_t(p)] = k; chosen[size_t(p)] = 1; }
    std::vector<std::pair<int, Json>> asked, settings; for (const auto& [i, v] : field("adjusters").fields_()) { const int k = t.knob.find(i); if (k < 0) refuse("No such adjuster"); asked.emplace_back(k, v); }
    const auto is_on = [&](int i) { return bool(on[size_t(i)]); }; const auto other = [&](size_t i) { return versions[i] >= 0 && versions[i] != variant[i]; };
    std::vector<int> fix; for (const char* x : IN_PLACE) { const int i = id(x); const auto& h_ = harm[size_t(i)]; if (chosen[size_t(i)] && is_on(i) && h_ && (h_->kind == Harm::Bent || h_->kind == Harm::Cracked) && hurt(i) <= REPAIRABLE) fix.push_back(i); }
    std::vector<char> fresh(N, 0), absent(N, 0), more(N, 0);
    for (size_t i = 0; i < N; i++) if (chosen[i]) {
        fresh[i] = on[i] && !std::count(fix.begin(), fix.end(), int(i)) && ((limit ? worn[i] > *limit : spent(t.parts[i].id)) || (harm[i] && harm[i]->kind != Harm::Repaired) || other(i));
        absent[i] = !on[i] && kit[i] < 0;
    }
    for (size_t i = 0; i < N; i++) if (chosen[i]) {
        if (kit[i] >= 0 && absent[size_t(kit[i])]) more[i] = 1;
        if (absent[i]) for (size_t n = 0; n < N; n++) if (t.parts[n].carrier == int(i) && kit[n] >= 0) more[n] = 1;
    }
    for (size_t i = 0; i < N; i++) absent[i] |= more[i];
    // What a drive has moved goes back: the length of a link, a cam's timing, the fluids that ran out.
    const auto put = [&](int a, const Json& x) { for (auto& s : settings) if (s.first == a) { s.second = x; return; } settings.emplace_back(a, x); }; const auto owner = [&](int a) { return t.knobs[size_t(a)].part; };
    for (const auto& [a, x] : strayed) if (chosen[size_t(owner(a))] && (is_on(owner(a)) || absent[size_t(owner(a))])) put(a, x.json());
    for (const auto& [a, x] : asked) put(a, x);
    for (size_t i = 0; i < N; i++) if (chosen[i] && kit[i] >= 0 && !absent[i] && other(i)) { absent[i] = 1; kit[i] = -1; }
    for (size_t i = 0; i < N; i++) if (chosen[i] && kit[i] >= 0 && !absent[i] && !absent[size_t(kit[i])]) refuse("Fit "+lower(part(kit[i]).name)+" first");
    for (size_t i = 0; i < N; i++) if (absent[i]) for (const int n : t.parts[i].needs) if (!is_on(n) && !absent[size_t(n)]) refuse("Fit "+lower(part(n).name)+" first");
    // Whatever stands on a part has to come off before it.
    std::vector<char> moved(N, 0); for (const auto& [a, x] : settings) if (t.knobs[size_t(a)].bare && is_on(owner(a)) && std::fabs(set[size_t(a)]-x.number()) > 1e-9) moved[size_t(owner(a))] = 1;
    const auto reach = [&] {
        std::vector<char> off(N, 0); std::vector<int> todo; for (size_t i = 0; i < N; i++) if (fresh[i] || absent[i] || moved[i]) todo.push_back(int(i));
        while (!todo.empty()) {
            const int i = todo.back(); todo.pop_back();
            // What is mounted on a part comes off with it, unless that part is changed for a new one.
            for (const int u : part(i).users) if (is_on(u) && !off[size_t(u)] && !(part(u).carrier == i && !fresh[size_t(i)] && !moved[size_t(i)])) { off[size_t(u)] = 1; todo.push_back(u); }
        }
        for (size_t i = 0; i < N; i++) off[i] |= fresh[i];
        return off;
    };
    // A gasket that has been hot does not go on twice, and what is half used up is renewed while it is in the hand.
    std::vector<char> off = reach();
    for (;;) { bool any = false; for (size_t i = 0; i < N; i++) if (off[i] && !fresh[i] && (hot_gasket(int(i)) || (!limit && worn[i] != 0. && half_used(int(i))))) { fresh[i] = 1; any = true; } if (!any) break; off = reach(); }
    const Shot old = snapshot(); Log log; Json ops = Json::list(); const bool pit = op.get("wheels").truth(), noted = op.get("record").truth();          // a pit crew has everything laid out, and only does what needs no waiting
    const Do go = [&](const Json& x, std::optional<double> seconds) {
        const std::string &what = x.at("op").str(), &i = x.at("id").str();
        if (what == "turn") do_turn(x); else if (what == "torque") do_torque(x); else if (what == "remove") do_remove(x); else if (what == "fit") do_fit(x); else if (what == "adjust") do_adjust(x); else if (what == "flush") do_flush(x); else do_repair(x);
        if (noted) ops.push(x);
        const bool knob = what == "adjust" || what == "flush"; const int f = knob ? -1 : t.screw.find(i), p = f >= 0 ? screw(f).part : knob ? owner(t.knob.at(i)) : id(i);
        double s = seconds ? *seconds : f < 0 ? lift(part(p)) : what == "turn" ? (hands()[size_t(f)].undo->id == "gun" ? GUN : HAND) : what == "torque" ? TORQUE : SCREW;
        if (!pit) { if (f >= 0) s *= SCREW_CARE; else if (what == "remove" || what == "fit") s += (lift(part(p)) > 4.08 ? HANDLE : SMALL)[what == "fit"]; }
        log.at(p) += s;
    };
    for (const int i : fix) go(Json::object({{"op", "repair"}, {"id", part(i).id}}), REPAIR);
    std::vector<std::string> fluids; for (const Fluid& f : FLUIDS) if (const int p = owner(t.knob.at(f.id)); chosen[size_t(p)] && is_on(p) && (limit ? aged.get(f.id, 0.) > *limit : spent(f.id))) fluids.push_back(f.id);
    for (const std::string& a : fluids) go(Json::object({{"op", "flush"}, {"id", a}}), 0.);
    if (const int b = id("battery"); chosen[size_t(b)]) { const double flat = aged.get("flat", 0.); aged.erase("flat"); if (flat != 0.) log.at(b) += CHARGE; }
    for (const auto& [a, x] : settings) if (t.knobs[size_t(a)].oneway && is_on(owner(a)) && x.number() < set[size_t(a)]-1e-9) fresh[size_t(owner(a))] = 1;
    for (auto n = t.order.rbegin(); n != t.order.rend(); ++n) if (off[size_t(*n)]) {
        const Part& p = part(*n);
        for (const int f : p.fasteners) if (const Turned& v = screws[size_t(f)]; v[0] > 0 && v[3] > 0) go(Json::object({{"op", "turn"}, {"id", screw(f).id}, {"tool", hands()[size_t(f)].undo->id}, {"turns", -100}}), {});
        go(Json::object({{"op", "remove"}, {"id", p.id}}), {});
        if (p.kind == "tyre") log.at(*n) += pit ? WHEEL : TYRE;        // a wheel comes off the car before its tyre is changed
    }
    std::vector<int> tightened(N, 0);
    for (const int i : t.order) {
        const size_t n = size_t(i); const Part& p = part(i); const bool goes_on = off[n] || absent[n];
        if (goes_on) {
            Json x = Json::object({{"op", "fit"}, {"id", p.id}}); if (fresh[n] || absent[n]) { x["variant"] = p.variants[size_t(versions[n] >= 0 ? versions[n] : variant[n])].id; x["new"] = true; }
            go(x, {});
        }
        if (goes_on || moved[n]) {                                     // graded parts and settings on the bench: now, before the next part covers them
            std::vector<std::pair<int, Json>> l; if (goes_on) for (const auto& [a, v] : matched(i)) l.emplace_back(a, v.json());
            for (const int a : p.bare) for (const auto& [b, x] : settings) if (a == b) { const auto f = std::find_if(l.begin(), l.end(), [&](const auto& y) { return y.first == a; }); if (f == l.end()) l.emplace_back(a, x); else f->second = x; }
            for (const auto& [a, y] : l) if (std::fabs(set[size_t(a)]-y.number()) > 1e-9) go(Json::object({{"op", "adjust"}, {"id", t.knobs[size_t(a)].id}, {"value", y}}), ADJUST);
        }
        if (goes_on || (chosen[n] && on[n])) tightened[n] = fasten_all(p.fasteners, go);
    }
    for (const auto& [i, x] : settings) {
        const Knob& a = t.knobs[size_t(i)]; const int lock = a.lock; if (!is_on(a.part)) refuse("Fit "+lower(part(a.part).name)+" first");
        if (std::fabs(set[size_t(i)]-x.number()) < 1e-9 || a.bare) continue;
        if (lock >= 0 && !loose(lock)) go(Json::object({{"op", "turn"}, {"id", screw(lock).id}, {"tool", hands()[size_t(lock)].undo->id}, {"turns", -(screws[size_t(lock)][0]-screw(lock).turns+.05)}}), {});
        go(Json::object({{"op", "adjust"}, {"id", a.id}, {"value", x}}), a.kind == "map" ? MAP : a.kind == "fill" ? FILL : ADJUST);
        if (lock >= 0) fasten(lock, go);
    }
    std::vector<int> l; for (size_t i = 0; i < N; i++) if (chosen[i]) l.push_back(int(i)); smooth(l);
    if (pit) for (const auto& c : t.corners) if (const int rim = id("rim."+c); fresh[size_t(rim)] && off[size_t(id("tyre."+c))]) log.at(rim) = 0.;          // the pit crew brings complete wheels, so a new rim comes with the tyre in the same time
    double wait = 0.; std::vector<Extra> extra; if (!pit && !log.l.empty()) { std::vector<char> touched = off; for (size_t i = 0; i < N; i++) touched[i] |= absent[i]; std::tie(wait, extra) = around(touched, fluids, km > 0); }
    std::vector<std::pair<std::string, double>> places; const auto spend = [&](int p, double x) { const std::string& a = area(part(p)); for (auto& q : places) if (q.first == a) { q.second += x; return; } places.emplace_back(a, 0.+x); };
    for (const auto& [p, x] : log.l) spend(p, x);
    for (const Extra& e : extra) spend(e.part, e.seconds);
    std::vector<char> poured(N, 0); for (const std::string& a : fluids) poured[size_t(owner(t.knob.at(a)))] = 1;
    const auto text = [&](int i) {
        const size_t n = size_t(i); const std::string name = part(i).name+": "; const int k = tightened[n];
        if (std::count(fix.begin(), fix.end(), i)) return name+"repaired";
        if (absent[n] || fresh[n]) return name+"new part fitted";
        if (off[n]) return name+"taken off and refitted";
        if (poured[n]) return name+"new fluid";
        if (k) return name+std::to_string(k)+" screw"+(k > 1 ? "s" : "")+" tightened to the specified torque";
        return name+"adjusted";
    };
    Json out = since(old), work = Json::list(); for (const auto& [i, x] : log.l) if (x != 0. || !poured[size_t(i)]) work.push(Json::object({{"part", part(i).id}, {"text", text(i)}, {"seconds", round(x, 1)}}));
    for (const Extra& e : extra) work.push(Json::object({{"part", part(e.part).id}, {"text", e.text}, {"seconds", e.seconds}}));
    Sum sum; double most = 0.; for (const auto& q : places) { sum.add(q.second); most = std::max(most, q.second); }
    out["work"] = std::move(work); out["wait"] = wait; out["seconds"] = places.empty() ? 0. : round(wait+std::max(sum.value()/crew, most), 1); if (noted) out["ops"] = std::move(ops);
    return out;
}
}
