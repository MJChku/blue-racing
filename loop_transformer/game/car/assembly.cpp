#include "assembly.hpp"
#include "../base/num.hpp"
#include "book/threads.hpp"
#include "paint.hpp"
#include <algorithm>
#include <cmath>

namespace game::car {
namespace {
constexpr double HELD = .02;                                           // share of its clamp with which a seal holds the weight of the fluid over it
constexpr size_t MOST_DENTS = 40;
[[noreturn]] void refuse(const std::string& why) { throw std::invalid_argument(why); }
std::string lower(std::string s) { for (char& c : s) if (c >= 'A' && c <= 'Z') c = char(c+32); return s; }
std::string shown(const Num& n) { return n.whole ? std::to_string(int64_t(n.v)) : repr(n.v); }
std::string rounded(double x) { char b[64]; std::snprintf(b, sizeof b, "%.0f", x); return b; }
bool all_finite(const Json& l) { for (const Json& x : l.list_()) if (!x.is_number() || !std::isfinite(x.number())) return false; return true; }
Num clipped(Num v, const Num& a, const Num& b) { if (a > v) v = a; if (b < v) v = b; return v; }
Json shorted(const Turned& v) { return Json::Items{round(v[0], 4), round(v[1], 1), round(v[2], 2), round(v[3], 4)}; }
std::string word(const Json& op, const char* key) { const Json& j = op.get(key); return j.is_text() ? j.str() : std::string(); }
double number(const Json& op, const char* key, double other) { const Json* j = op.find(key); return j ? j->number() : other; }
// Kinds of parts that came after the first saves. Add a new kind here, or a car in pieces from an older save gets it hanging in the air.
const std::set<std::string> LATER{"arch", "battery_cover", "cam_cap_exhaust", "cam_cap_intake", "cam_cover_gasket", "chain_guide", "chain_tensioner", "core_plug", "crank_seal", "drain_washer", "engine_oil_type", "fin", "floor_hatch", "head_bolts",
    "head_dowel", "header_gasket", "intake_gasket", "keeper", "main_shell", "oil_jet", "oil_pickup", "oil_plug", "paddle", "pin_clip", "retainer", "ring_oil", "ring_second", "ring_top", "rod_cap", "rod_shell",
    "shim", "spring_seat", "sump_gasket", "tappet", "thrust_washer", "timing_cover_gasket", "valve", "valve_seal", "valve_seat", "valve_spring", "water_pump_gasket", "wrist_pin"};
}
bool operator==(const Harm& a, const Harm& b) { return a.kind == b.kind && a.amount == b.amount && a.length == b.length && a.dent == b.dent && a.camber == b.camber && a.toe == b.toe && a.weak == b.weak && a.shift == b.shift; }
void Assembly::start() {
    const size_t n = t.parts.size(), m = t.screws.size(); on.assign(n, 1); variant.resize(n); for (size_t i = 0; i < n; i++) variant[i] = t.parts[i].usual;
    worn.assign(n, 0.); screws.resize(m); for (size_t i = 0; i < m; i++) screws[i] = t.screws[i].right;
    set.resize(t.knobs.size()); for (size_t i = 0; i < set.size(); i++) set[i] = t.knobs[i].usual;
    tired.assign(m, {}); harm.assign(n, {}); kit.assign(n, -1); bedded.assign(m, {}); marks.assign(m, {}); late.assign(h.timing.size(), 0.); serial.assign(n, 0);
}
Assembly::Assembly(int64_t s) : seed(s) { start(); }
Assembly::Assembly(const Json& saved, int64_t s) : Assembly(s) { if (saved.truth()) load(saved); }
// ---------- saving ----------
Json harm_json(const Harm& x) {
    Json j = Json::object({{"kind", HARMS[x.kind]}, {"amount", x.amount}});
    if (x.length) j["length"] = *x.length;
    if (x.dent) j["dent"] = *x.dent;
    if (x.camber) j["camber"] = *x.camber;
    if (x.toe) j["toe"] = *x.toe;
    if (!x.shift.empty()) { Json s = Json::object(); for (const auto& [k, v] : x.shift) s[to_s(k)] = Json::Items{v[0], v[1], v[2]}; j["shift"] = std::move(s); }
    if (x.weak) j["weak"] = *x.weak;
    return j;
}
Json Assembly::shape() const {
    Json l = Json::list(), m = Json::object(); for (const auto& d : dents) l.push(std::vector<double>(d.begin(), d.end()));
    for (const auto& [i, n] : mended) m[part(i).id] = n;
    return Json::object({{"list", l}, {"mended", m}});
}
Json Assembly::save() const {
    Json out = Json::object({{"parts", Json::object()}, {"screws", Json::object()}, {"adjusters", Json::object()}}); bool renewed = false;
    { Json& parts = out["parts"]; for (size_t i = 0; i < t.parts.size(); i++) {
        const Part& p = t.parts[i]; Json d = Json::object(); bool stands = true; for (const int n : p.needs) stands &= bool(on[size_t(n)]);
        if (!on[i]) d["on"] = false; else if (!stands) d["on"] = true;          // held on after what it stands on was torn off: said openly, or load() could take it for a part that the save does not know
        if (kit[i] >= 0) d["kit"] = kit[i] == p.carrier ? Json(true) : Json(part(kit[i]).id);
        if (serial[i]) { d["serial"] = serial[i]; renewed = true; }
        if (variant[i] != p.usual) d["variant"] = p.variants[size_t(variant[i])].id;
        if (worn[i] != 0.) d["wear"] = worn[i];
        if (const auto m = tread_marks.find(int(i)); m != tread_marks.end()) d["flat_marks"] = m->second;
        if (harm[i]) d["damage"] = harm_json(*harm[i]);
        if (d.size()) parts.fields_().emplace_back(p.id, std::move(d));
    } }
    Json tiring = Json::object(), beds = Json::object(), odd = Json::object(), moved = Json::object();
    { Json& s = out["screws"]; for (size_t i = 0; i < screws.size(); i++) {
        const std::string& id = t.screws[i].id; const Turned& v = screws[i]; if (v != t.screws[i].right) s.fields_().emplace_back(id, std::vector<double>(v.begin(), v.end()));
        if (tired[i] && *tired[i] > 1e-5) tiring.fields_().emplace_back(id, *tired[i]);
        if (bedded[i] && ((*bedded[i])[0] != 0. || (*bedded[i])[1] < 1)) beds.fields_().emplace_back(id, Json::Items{round((*bedded[i])[0], 9), round((*bedded[i])[1], 4)});
        if (marks[i]) { Json m = Json::list(); for (const double x : *marks[i]) m.push(round(x, 6)); odd.fields_().emplace_back(id, std::move(m)); }
    } }
    { Json& a = out["adjusters"]; for (size_t i = 0; i < set.size(); i++) if (set[i].v != t.knobs[i].usual.v) a.fields_().emplace_back(t.knobs[i].id, set[i].json()); }
    if (tiring.size()) out["fatigue"] = std::move(tiring);
    for (const auto& [a, v] : strayed) moved[t.knobs[size_t(a)].id] = v.json();
    if (moved.size()) out["strayed"] = std::move(moved);
    if (beds.size()) out["bedded"] = std::move(beds);
    if (odd.size()) out["marks"] = std::move(odd);
    if (!dents.empty()) out["dents"] = shape();
    if (renewed) out["seed"] = seed;
    if (paint.size()) out["paint"] = paint;
    save_wear(out); return out;
}
void Assembly::load(const Json& d) {                                   // entries for parts that no longer exist are skipped, so an old save still opens
    static const Json none = Json::object(); const auto table = [&](const char* k) -> const Json& { const Json& j = d.get(k); return j.is_object() ? j : none; };
    const Json& old = table("parts"); std::set<int> known;
    for (const std::string s : {"l", "r"}) {                           // springs were one part per head once
        const Json* v = old.find("valve_springs."+s); const std::string k = v ? word(*v, "variant") : ""; if (k == "race" || k == "light") for (const int i : part(id("head."+s)).rides) if (part(i).kind == "valve_spring") variant[size_t(i)] = part(i).variant(k);
    }
    seed = int64_t(number(d, "seed", double(seed))); long nth = 0;
    for (const auto& [name, v] : old.fields_()) {
        const int i = t.part.find(name); if (i < 0) continue;
        const size_t n = size_t(i); const Part& p = part(i); known.insert(i); on[n] = v.find("on") ? v.at("on").truth() : true; worn[n] = clip(number(v, "wear", 0.), 0., 1.);
        if (const int k = p.variant(word(v, "variant")); k >= 0) variant[n] = k;
        if (const Json& m = v.get("flat_marks"); p.kind == "tyre" && m.is_list() && m.size() == 48 && all_finite(m)) {
            const double tread = now(i).get("tread", .005); const std::vector<double> x = m.numbers(); bool good = true; for (size_t k = 0; k < 48; k += 2) good &= std::fabs(x[k]) <= PI && x[k+1] >= 0 && x[k+1] <= tread; if (good) tread_marks[i] = x;
        }
        if (auto x = clean(v.get("damage"))) { x->nth = nth++; harm[n] = std::move(*x); }
        if (const Json& k = v.get("kit"); !on[n]) { const int root = k.kind() == Json::Bool ? (k.truth() ? p.carrier : -1) : k.is_text() ? t.part.find(k.str()) : -1; if (root >= 0) kit[n] = root; }
        if (const Json& s = v.get("serial"); s.is_int() && s.integer() > 0) serial[n] = int(s.integer());
    }
    // A save from before a part existed says nothing about it. It is there when all it stands on is there.
    for (const int i : t.order) {
        const size_t n = size_t(i); const Part& p = part(i); if (!on[n] || known.count(i) || !LATER.count(p.kind)) continue;
        bool stands = true; for (const int k : p.needs) stands &= bool(on[size_t(k)]);
        if (!stands) { on[n] = 0; if (p.carrier >= 0 && !on[size_t(p.carrier)]) kit[n] = p.carrier; }
    }
    for (const auto& [name, v] : table("screws").fields_()) if (const int i = t.screw.find(name); i >= 0 && v.size() == 4 && all_finite(v)) screws[size_t(i)] = {v[0].number(), v[1].number(), v[2].number(), v[3].number()};
    paint = paint::clean(d.get("paint")); load_wear(d);
    const Json& bent = table("dents"); dents.clear(); mended.clear(); const Json& list = bent.get("list");
    if (list.is_list()) for (size_t k = 0; k < std::min(MOST_DENTS, list.size()); k++) { const Json& v = list[k]; if (v.size() != 8 || !all_finite(v)) continue; std::array<double, 8> x; bool good = true; for (size_t j = 0; j < 8; j++) { x[j] = v[j].number(); good &= std::fabs(x[j]) < 3; } if (good) dents.push_back(x); }
    if (const Json& m = bent.get("mended"); m.is_object()) for (const auto& [name, n] : m.fields_()) if (const int i = t.part.find(name); i >= 0) mended[i] = int(clip(std::trunc(n.number()), 0., double(dents.size())));
    std::fill(tired.begin(), tired.end(), std::nullopt); std::fill(marks.begin(), marks.end(), std::nullopt); std::fill(bedded.begin(), bedded.end(), std::nullopt);
    for (const auto& [name, v] : table("fatigue").fields_()) if (const int i = t.screw.find(name); i >= 0 && std::isfinite(v.number())) tired[size_t(i)] = clip(v.number(), 0., 1.);
    for (const auto& [name, m] : table("marks").fields_()) if (const int i = t.screw.find(name); i >= 0 && m.size() == 5 && all_finite(m)) { constexpr double most[5] = {1., 5., 1., 1., 1e6}; Marks x; for (size_t k = 0; k < 5; k++) x[k] = clip(m[k].number(), 0., most[k]); marks[size_t(i)] = x; }
    for (const auto& [name, m] : table("bedded").fields_()) if (const int i = t.screw.find(name); i >= 0) bedded[size_t(i)] = {clip(m[0].number(), 0., 1e-3), clip(m[1].number(), 0., 1.)};
    for (const auto& [name, v] : table("adjusters").fields_()) if (const int a = t.knob.find(name); a >= 0 && std::isfinite(v.number())) set[size_t(a)] = clipped(v.number(), t.knobs[size_t(a)].least, t.knobs[size_t(a)].most);
    for (const auto& [name, v] : table("strayed").fields_()) if (const int a = t.knob.find(name); a >= 0 && std::isfinite(v.number())) strayed.emplace_back(a, clipped(v.number(), t.knobs[size_t(a)].least, t.knobs[size_t(a)].most));
}
void Assembly::stray(int a, Num value) {
    if (std::none_of(strayed.begin(), strayed.end(), [&](const auto& s) { return s.first == a; })) strayed.emplace_back(a, set[size_t(a)]);
    set[size_t(a)] = value;
}
Json Assembly::part_json(int i) const {
    const size_t n = size_t(i); Json out = Json::object({{"on", bool(on[n])}, {"variant", version(i).id}, {"wear", round(worn[n], 4)}}); if (kit[n] >= 0) out["kit"] = true;
    if (harm[n]) { Json x = harm_json(*harm[n]); x["text"] = fault(i); out["damage"] = std::move(x); }
    return out;
}
Json Assembly::since(const Shot& old) {
    std::vector<int> parts, turned, moved;
    for (size_t i = 0; i < on.size(); i++) if (harm[i] != old.harm[i] || on[i] != old.on[i] || variant[i] != old.variant[i] || worn[i] != old.worn[i]) parts.push_back(int(i));
    for (size_t i = 0; i < screws.size(); i++) if (screws[i] != old.screws[i] || tired[i] != old.tired[i]) turned.push_back(int(i));
    for (size_t i = 0; i < set.size(); i++) if (set[i].v != old.set[i].v) moved.push_back(int(i));
    return changed(parts, turned, moved);
}
// What a save leaves out or rounds. With it a car goes from one language to the other in the middle of a race, and nothing about it changes.
Json Assembly::live() const {
    const auto row = [](const auto& v) { Json l = Json::list(); for (const double x : v) l.push(x); return l; }; Json tired_ = Json::object(), marks_ = Json::object(), beds = Json::object(), hurt_ = Json::list(), all = Json::list(), said = Json::list(), late_ = Json::object(), poses_ = Json::object(), seats = Json::object();
    for (size_t i = 0; i < screws.size(); i++) { const std::string& n = t.screws[i].id; if (tired[i]) tired_.fields_().emplace_back(n, *tired[i]); if (marks[i]) marks_.fields_().emplace_back(n, row(*marks[i])); if (bedded[i]) beds.fields_().emplace_back(n, row(*bedded[i])); }
    std::vector<std::pair<long, size_t>> order; for (size_t i = 0; i < harm.size(); i++) if (harm[i]) order.emplace_back(harm[i]->nth, i); std::sort(order.begin(), order.end()); for (const auto& [n, i] : order) hurt_.push(t.parts[i].id);
    for (const auto& [j, x] : loads) all.push(Json::Items{t.joints[size_t(j)], x.peak, x.slip, x.gone});
    for (const int i : told) said.push(t.screws[size_t(i)].id);
    for (size_t k = 0; k < late.size(); k++) if (late[k] != 0.) late_[t.knobs[size_t(h.timing[k])].id] = late[k];
    for (const auto& [n, x] : poses) poses_[h.names[size_t(n)]] = row(x);
    for (size_t n = 0; n < 8; n++) if (seat_speed[n]) seats[to_s(int(n)+1)] = row(*seat_speed[n]);
    const auto knocked = [&](const std::map<int, Knocked>& m) { Json j = Json::object(); for (const auto& [n, x] : m) j[h.names[size_t(n)]] = Json::Items{row(x.at), x.lost, x.count, x.mass}; return j; };
    Json before = Json::object(); for (const auto& [n, x] : struck_before) before[h.names[size_t(n)]] = row(x);
    return Json::object({{"seed", seed}, {"pace", pace}, {"who", who}, {"km", km}, {"hours", hours}, {"ran", ran_for}, {"tired", tired_}, {"marks", marks_}, {"bedded", beds}, {"harm", hurt_}, {"loads", all}, {"told", said}, {"late", late_}, {"drifted", row(drifted)}, {"poses", poses_}, {"struck", knocked(struck)}, {"struck_before", before}, {"knocks", knocked(knocks)},
        {"crept", crept}, {"shed", shed}, {"running", running}, {"seats", seats}});
}
void Assembly::relive(const Json& d) {
    seed = d.at("seed").integer(); pace = d.at("pace").number(); who = d.at("who").str(); km = d.at("km").number(); hours = d.at("hours").number(); ran_for = d.at("ran").number(); crept = d.at("crept").truth(); shed = d.at("shed").truth(); running = d.at("running").truth();
    std::fill(tired.begin(), tired.end(), std::nullopt); std::fill(marks.begin(), marks.end(), std::nullopt); std::fill(bedded.begin(), bedded.end(), std::nullopt); const auto fill = [](auto& to, const Json& x) { for (size_t k = 0; k < to.size(); k++) to[k] = x[k].number(); };
    for (const auto& [n, x] : d.at("tired").fields_()) tired[size_t(t.screw.at(n))] = x.number();
    for (const auto& [n, x] : d.at("marks").fields_()) fill(marks[size_t(t.screw.at(n))].emplace(), x);
    for (const auto& [n, x] : d.at("bedded").fields_()) fill(bedded[size_t(t.screw.at(n))].emplace(), x);
    long nth = 0; for (const Json& n : d.at("harm").list_()) if (auto& x = harm[size_t(id(n.str()))]) x->nth = nth++;
    loads.clear(); for (const Json& x : d.at("loads").list_()) loads.push_back({t.joint.at(x[0].str()), {x[1].number(), x[2].number(), x[3].number()}});
    told.clear(); for (const Json& n : d.at("told").list_()) told.insert(t.screw.at(n.str()));
    std::fill(late.begin(), late.end(), 0.); for (size_t k = 0; k < late.size(); k++) if (const Json* x = d.at("late").find(t.knobs[size_t(h.timing[k])].id)) late[k] = x->number();
    drifted = d.at("drifted").numbers(); if (drifted.empty()) drifted.assign(h.knobs.size(), 0.);
    const auto each = [&](const char* k, const auto& put) { for (const auto& [n, x] : d.at(k).fields_()) put(h.row.at(n), x); }; const auto knocked = [&](const Json& x) { Knocked o; fill(o.at, x[0]); o.lost = x[1].number(); o.count = x[2].number(); o.mass = x[3].number(); return o; };
    poses.clear(); struck.clear(); struck_before.clear(); knocks.clear(); each("poses", [&](int n, const Json& x) { fill(poses[n], x); }); each("struck", [&](int n, const Json& x) { struck[n] = knocked(x); }); each("struck_before", [&](int n, const Json& x) { fill(struck_before[n], x); }); each("knocks", [&](int n, const Json& x) { knocks[n] = knocked(x); });
    for (size_t n = 0; n < 8; n++) if (const Json* x = d.at("seats").find(to_s(int(n)+1))) fill(seat_speed[n].emplace(), *x); else seat_speed[n].reset();
    watched.reset();
}
Json Assembly::coat() const { Json j = Json::object(); for (const char* k : paint::KEYS) j[k] = paint.get(k); return j; }
Json Assembly::state() const {
    Json parts = Json::object(), all = Json::object(), knobs = Json::object(), tiring = Json::object();
    for (size_t i = 0; i < on.size(); i++) parts.fields_().emplace_back(t.parts[i].id, part_json(int(i)));
    for (size_t i = 0; i < screws.size(); i++) { all.fields_().emplace_back(t.screws[i].id, shorted(screws[i])); if (tired[i] && *tired[i] > 1e-3) tiring.fields_().emplace_back(t.screws[i].id, round(*tired[i], 4)); }
    for (size_t i = 0; i < set.size(); i++) knobs.fields_().emplace_back(t.knobs[i].id, set[i].json());
    return Json::object({{"parts", parts}, {"screws", all}, {"adjusters", knobs}, {"fatigue", tiring}, {"dents", shape()}, {"paint", coat()}, {"log", record()}});
}
// ---------- workshop ----------
Json Assembly::act(const Json& op) {
    const std::string kind = word(op, "op"); using Job = Json (Assembly::*)(const Json&);
    static const std::map<std::string, Job> all{{"turn", &Assembly::do_turn}, {"torque", &Assembly::do_torque}, {"remove", &Assembly::do_remove}, {"fit", &Assembly::do_fit}, {"adjust", &Assembly::do_adjust}, {"paint", &Assembly::do_paint}, {"reset", &Assembly::do_reset}, {"unpack", &Assembly::do_unpack},
        {"flush", &Assembly::do_flush}, {"measure", &Assembly::do_measure}, {"repair", &Assembly::do_repair}, {"service", &Assembly::do_service}};
    const auto f = all.find(kind); if (f == all.end()) refuse("Unknown workshop operation");
    watched.reset(); running = false; Json out = (this->*f->second)(op); note(op, out); return out;
}
Json Assembly::changed(const std::vector<int>& parts, const std::vector<int>& turned, const std::vector<int>& moved, bool fresh) {
    Json p = Json::object(), s = Json::object(), a = Json::object(), worn_ = Json::object();
    for (const int i : parts) p[part(i).id] = part_json(i);
    for (const int i : turned) { s[screw(i).id] = shorted(screws[size_t(i)]); const double x = tired[size_t(i)].value_or(0.); if (x > 1e-3 || fresh) worn_[screw(i).id] = round(x, 4); }
    for (const int i : moved) a[t.knobs[size_t(i)].id] = set[size_t(i)].json();
    Json c = Json::object({{"parts", p}, {"screws", s}, {"adjusters", a}}); if (worn_.size()) c["fatigue"] = std::move(worn_);
    if (reshaped) c["dents"] = shape();
    reshaped = false; return Json::object({{"changed", c}});
}
std::pair<int, const Tool*> Assembly::hand(const Json& op) const {     // the screw and the tool of a job
    const int i = t.screw.find(word(op, "id")); const Tool* tool = nullptr; for (const Tool& q : t.tools) if (q.id == word(op, "tool")) tool = &q;
    if (i < 0) refuse("No such screw");
    if (!tool) refuse("Choose a tool");
    const Screw& s = screw(i); if (!on[size_t(s.part)]) refuse(part(s.part).name+" is not fitted");
    if (!std::count(tool->heads.begin(), tool->heads.end(), s.head) || !std::count(tool->sizes.begin(), tool->sizes.end(), s.size)) refuse(tool->name+" does not fit a "+(s.head == "torx" ? "T"+to_s(s.size) : to_s(s.size)+" mm "+s.head)+" head");
    const double left = screws[size_t(i)][3]; if (left < 0) refuse("This screw is lost. Fit a new one");
    if (left == 0) refuse("This screw is broken. Fit a new one");
    return {i, tool};
}
void Assembly::run(int i, double turns) {                              // turn a screw and store the result
    const size_t n = size_t(i); const double f = spread()[n]; ScrewRow r = screw_row(i); if (screw_turn(reinterpret_cast<double*>(&r), turns)) refuse("non-finite input");
    const double clamp = r.clamp[0]/f; if (clamp <= 0) bedded[n] = {0., 0.};          // the faces are apart: when they meet again they flatten each other anew
    screws[n] = {r.turns[0], clamp, screw(i).nut*screw(i).diameter*1e-3*clamp, r.good[0]}; screw_marks(i, {r.locked[0], r.rub[0], r.cross[0], r.thread[0], r.pressed[0]}, f);
}
// The screws beside this one on a soft gasket give way when it presses harder than the `was` N that the gasket has borne there. Returns those that did.
std::vector<int> Assembly::settle(int i, double was) {
    std::vector<int> out; const Part& p = part(screw(i).part); if (gasket(p.kind) == 0.) return out;
    const ScrewRow row = screw_row(i); const double before = was*spread()[size_t(i)];
    for (const int k : p.fasteners) {
        if (k == i || screws[size_t(k)][1] <= 0) continue;
        const ScrewRow other = screw_row(k); const double lost = screw_gives(reinterpret_cast<const double*>(&row), reinterpret_cast<const double*>(&other), before);
        if (lost > 0) { const auto b = bedded[size_t(k)].value_or(std::array{0., 1.}); bedded[size_t(k)] = {b[0]+lost/other.rate[0], b[1]}; run(k, 0.); out.push_back(k); }
    }
    return out;
}
Json Assembly::do_turn(const Json& op) {
    const auto [i, tool] = hand(op); const Screw& s = screw(i); Turned& v = screws[size_t(i)]; double turns = number(op, "turns", 0.); const double was = borne(i); if (!std::isfinite(turns) || std::fabs(turns) > 200) refuse("Invalid number of turns");
    const double k = s.nut*s.diameter*1e-3; std::string message;
    if (turns > 0) {                                                   // the tool stalls at its own limit
        const double most = tool->most/k, stop = position(i, most); if (most < s.ultimate && v[0]+turns > stop) { turns = std::max(0., stop-v[0]); message = "The tool cannot turn it further"; }
    } else if (v[1] > 0) {
        const double free = book::threads::torque_constants(s.diameter, s.pitch)[1].d()*v[1]; if (free > tool->most) refuse("It takes "+rounded(free)+" N·m to loosen this. Use a stronger tool");
    }
    run(i, turns); std::vector<int> all{i}; for (const int o : settle(i, was)) all.push_back(o);
    if (v[3] == 0) message = "The screw broke"; else if (v[3] < 1 && turns > 0 && v[1] > 0) message = "The screw has stretched"; else if (v[0] == 0) message = "The screw is out";
    Json out = changed({}, all); if (tool->reads) out["torque"] = round(v[2], 1);
    if (!message.empty()) out["message"] = message;
    return out;
}
Json Assembly::do_torque(const Json& op) {
    const auto [i, tool] = hand(op); const Screw& s = screw(i); Turned& v = screws[size_t(i)]; const double target = number(op, "target", s.torque), was = borne(i); if (!tool->reads) refuse("Use a torque wrench");
    if (!(0 < target && target <= tool->most)) refuse("This wrench measures up to "+shown(tool->most)+" N·m");
    if (v[2] >= target) { Json out = changed({}, {i}); out["torque"] = round(v[2], 1); out["click"] = true; return out; }
    // Run the screw down, then pull until the wrench clicks or the screw gives up. An elastic screw gets there in one go; one that
    // yields needs more turns than that, in small steps.
    const double want = clamp_at(s, target); double least = 1e-4;
    while (v[3] > 0 && v[1] < want*(1-1e-6)) { run(i, std::max(least, position(i, want)-v[0])); least = .004; }
    if (target == s.torque && v[3] == 1) {
        v = s.right; if (const auto m = marks[size_t(i)]) screw_marks(i, {1., 1., (*m)[2], (*m)[3], (*m)[4]}, 1.);          // as the manual asks: thread cleaned, oiled, and locked anew
        if (auto& b = bedded[size_t(i)]) (*b)[0] = 0.;                 // the wrench has taken up what the faces had lost
    }
    const bool broke = v[3] == 0; std::vector<int> all{i}; for (const int o : settle(i, was)) all.push_back(o);
    Json out = changed({}, all); out["torque"] = round(v[2], 1); out["click"] = !broke && v[1] >= want*(1-1e-6);
    if (broke) out["message"] = "The screw broke at about "+rounded(s.ultimate*s.nut*s.diameter*1e-3)+" N·m, before the wrench clicked"; else if (v[3] < 1) out["message"] = "The screw has stretched";
    return out;
}
// Part n stays where it is when those of l go: its other end is open, and screws hold it to something else.
bool Assembly::stays_behind(int n, const std::vector<int>& l) const {
    bool any = false, all = true; for (const int f : part(n).fasteners) if (screw(f).onto != n) {
        const bool tight = screws[size_t(f)][0] > 0 && screws[size_t(f)][3] > 0; if (tight && std::count(l.begin(), l.end(), screw(f).onto)) return false;
        any |= tight; all &= tight; }
    return any && !all;
}
std::vector<int> Assembly::riding(int root) const { std::vector<int> l; for (size_t k = 0; k < kit.size(); k++) if (kit[k] == root) l.push_back(int(k)); return l; }
std::vector<int> Assembly::along(const Json& op) const { std::vector<int> l; const Json& with = op.get("with"); if (with.is_list()) for (const Json& x : with.list_()) if (const int k = t.part.find(x.str()); k >= 0 && !std::count(l.begin(), l.end(), k)) l.push_back(k); return l; }
Json Assembly::do_remove(const Json& op) {
    const std::string name = word(op, "id");
    if (const int f = t.screw.find(name); f >= 0) { Turned& v = screws[size_t(f)]; if (v[0] > 0 && v[3] > 0) refuse("Unscrew it first"); v = {0., 0., 0., v[3]}; return changed({}, {f}); }
    const int i = t.part.find(name); if (i < 0) refuse("No such part");
    const std::vector<int> with = along(op); std::vector<int> all{i};
    if (kit[size_t(i)] >= 0) {                                         // it comes off something that is off the car itself, with what sits on it
        kit[size_t(i)] = -1; for (const int n : with) if (kit[size_t(n)] >= 0) all.push_back(n);
        for (size_t k = 1; k < all.size(); k++) kit[size_t(all[k])] = i;
        return changed(all);
    }
    if (!on[size_t(i)]) refuse("It is already off");
    // Riders stay mounted on it and come off with it. `with`: what the hands of the mechanic took along, see engine/hands_work.cpp.
    for (const auto* l : {&part(i).rides, &with}) for (const int n : *l) if (on[size_t(n)] && std::find(all.begin()+1, all.end(), n) == all.end()) all.push_back(n);
    for (const int p : all) for (const int n : part(p).users) if (on[size_t(n)] && std::find(all.begin()+1, all.end(), n) == all.end() && !stays_behind(n, all)) refuse("Remove "+lower(part(n).name)+" first");
    std::vector<int> in; for (const int f : part(i).fasteners) if (screw(f).onto != i && screws[size_t(f)][0] > 0 && screws[size_t(f)][3] > 0) in.push_back(f);
    if (!in.empty()) refuse(to_s(int(in.size()))+" screw"+(in.size() > 1 ? "s" : "")+" still in: "+lower(screw(in[0]).name));
    for (const int n : all) { on[size_t(n)] = 0; for (const int f : part(n).fasteners) if (const auto m = marks[size_t(f)]) screw_marks(f, {(*m)[0], (*m)[1], (*m)[2], (*m)[3], 0.}, 1.); }          // the gasket comes off with it
    for (const int n : all) { put_aside(part(n).id); if (n != i) kit[size_t(n)] = i; }
    return changed(all);
}
void Assembly::anew(int i, int version) { const size_t n = size_t(i); variant[n] = version; worn[n] = 0.; harm[n].reset(); smooth({i}); tread_marks.erase(i); renew(i); born(part(i).id); }
// The new part out of its box takes the place of the old one, which is off the car and bare. Small parts can go over to it on the bench.
Json Assembly::do_unpack(const Json& op) {
    const int i = t.part.find(word(op, "id")); if (i < 0) refuse("No such part");
    const size_t n = size_t(i); const Part& p = part(i); if (on[n] || kit[n] >= 0 || !riding(i).empty()) refuse("The old one is still in use");
    const int want = op.get("variant").null() ? variant[n] : p.variant(word(op, "variant")); if (want < 0) refuse("No such version of this part");
    anew(i, want); std::vector<int> own; for (const int f : p.fasteners) if (screw(f).onto == i) { own.push_back(f); screws[size_t(f)] = screw(f).right; }
    return changed({i}, own, p.bare);
}
Json Assembly::do_fit(const Json& op) {
    const std::string name = word(op, "id");
    if (const int f = t.screw.find(name); f >= 0) {
        const size_t n = size_t(f); if (!on[size_t(screw(f).part)]) refuse(part(screw(f).part).name+" is not fitted");
        if (screws[n][0] > 0 && screws[n][3] > 0) refuse("Unscrew the old one first");
        screws[n] = {0., 0., 0., 1.}; tired[n].reset(); marks[n].reset(); Json out = changed({}, {f}, {}, true); out["message"] = "New screw"; return out;
    }
    const int i = t.part.find(name); if (i < 0) refuse("No such part");
    const size_t n = size_t(i); const Part& p = part(i); if (on[n]) refuse("It is already fitted");
    const bool chosen = !op.get("variant").null(); const int want = chosen ? p.variant(word(op, "variant")) : variant[n]; if (want < 0) refuse("No such version of this part");
    const int root = op.get("onto").null() ? -1 : t.part.find(word(op, "onto"));      // a part off the car, on the bench, that this one goes on
    const auto there = [&](int k) {
        if (op.get("onto").null()) return bool(on[size_t(k)]);
        return k == root || (root >= 0 && kit[size_t(k)] == root) || (on[size_t(k)] && std::any_of(p.fasteners.begin(), p.fasteners.end(), [&](int f) { const int o = screw(f).onto; return root >= 0 && o >= 0 && (o == root || kit[size_t(o)] == root); }));
    };
    for (const int k : p.needs) if (!there(k)) refuse("Fit "+lower(part(k).name)+" first");
    std::vector<int> mine = riding(i); mine.insert(mine.begin(), i); for (const int k : p.users) if (on[size_t(k)] && !stays_behind(k, mine)) refuse("Remove "+lower(part(k).name)+" first");
    std::vector<int> all{i}, riders, bare;
    // The same part goes back on, worn and damaged as it is, unless a new one is asked for, another version is chosen, or the old one is lost.
    if (op.get("new").truth() || want != variant[n] || (harm[n] && harm[n]->kind == Harm::Lost)) {
        anew(i, want); bare = riding(i); for (const int k : bare) kit[size_t(k)] = -1;          // a new one comes without them
    }
    riders = riding(i); all.insert(all.end(), riders.begin(), riders.end());
    if (root < 0) for (const int k : all) on[size_t(k)] = 1;
    for (const int k : all) { kit[size_t(k)] = root; if (root < 0) taken_back(k); }
    for (const int f : p.fasteners) {
        const double left = screws[size_t(f)][3]; if (screw(f).onto != i) screws[size_t(f)] = {0., 0., 0., left > 0 ? left : 1.};
        else if (op.get("new").truth()) screws[size_t(f)] = screw(f).right;          // what holds a new part together is as the maker left it
    }
    all.insert(all.end(), bare.begin(), bare.end()); return changed(all, p.fasteners, p.bare);
}
Json Assembly::do_adjust(const Json& op) {
    const int a = t.knob.find(word(op, "id")); const double x = number(op, "value", NAN); if (a < 0) refuse("No such adjuster");
    if (!std::isfinite(x)) refuse("Invalid value");
    const Knob& k = t.knobs[size_t(a)]; if (!on[size_t(k.part)]) refuse(part(k.part).name+" is not fitted");
    if (k.oneway && x < set[size_t(a)]-1e-9) refuse("Metal that is filed off does not come back. Fit a new part");
    if (k.lock >= 0 && !loose(k.lock)) refuse("Loosen "+lower(screw(k.lock).name)+" first");
    if (k.bare) for (const int n : part(k.part).users) if (on[size_t(n)]) refuse("Remove "+lower(part(n).name)+" first");
    const Num y(k.least+round((clip(x, k.least, k.most)-k.least)/k.step)*k.step, k.least.whole && k.step.whole); Num z = clipped(y, k.least, k.most); if (!z.whole) z.v = round(z.v, 4);
    set[size_t(a)] = z; unstray(a); return changed({}, {}, {a});
}
Json Assembly::do_paint(const Json& op) {                              // only the entries that are given change; null goes back to the paint of delivery
    std::vector<std::pair<const char*, Json>> given; for (const char* k : paint::KEYS) if (const Json* v = op.find(k)) given.emplace_back(k, paint::check(k, *v));
    if (given.empty()) refuse("Say what to paint: "+paint::listed());
    for (auto& [k, v] : given) { if (v.null()) paint.erase(k); else paint[k] = std::move(v); }
    Json out = changed(); out["changed"]["paint"] = coat(); return out;
}
Json Assembly::do_reset(const Json&) { const Shot old = snapshot(); const std::string mine = who; *this = Assembly(seed); who = mine; reshaped = true; Json out = since(old); out["changed"]["paint"] = coat(); return out; }
// ---------- screws as joints ----------
double Assembly::firm(std::string_view system, double need) const {
    const std::vector<int>& ids = t.of_system[size_t(t.system.at(system))]; Sum s; for (const int i : ids) s.add(holds(i) ? std::min(1., screws[size_t(i)][1]/(need*screw(i).clamp)) : 0.); return s.value()/double(ids.size());
}
// Its worst part decides, and an open drain plug empties it. The weight of the fluid hardly pulls, so a screw that only just touches is enough. What leaks under pressure runs out while the car drives, see slack.cpp.
double Assembly::tight(std::string_view system) const {
    if (running) return 1.;
    std::vector<std::pair<int, std::pair<Sum, int>>> groups;
    for (const int i : t.of_system[size_t(t.system.at(system))]) {
        const double f = holds(i) ? std::min(1., screws[size_t(i)][1]/(HELD*screw(i).clamp)) : 0.; if (f == 0. && screw(i).id.find("drain") != std::string::npos) return 0.;
        auto g = std::find_if(groups.begin(), groups.end(), [&](const auto& x) { return x.first == screw(i).part; }); if (g == groups.end()) { groups.push_back({screw(i).part, {}}); g = groups.end()-1; } g->second.first.add(f); g->second.second++;
    }
    double out = HUGE_VAL; for (const auto& g : groups) out = std::min(out, g.second.first.value()/g.second.second); return out;
}
// Loose flywheel bolts still drive by their shanks. A cover that backs off its screws lets the diaphragm spring go slack: 2.5 mm of travel (estimate) take all of its force.
double Assembly::gripped() const {
    if (!any_holds(part(id("flywheel")).fasteners)) return 0.;
    Sum gap; int held = 0; for (const int i : part(id("clutch")).fasteners) if (holds(i)) { held++; gap.add(std::max(0., screw(i).turns-screws[size_t(i)][0])*screw(i).pitch); }
    return std::max(0., 1-gap.value()/std::max(1, held)/2.5)*(held > 0);
}
}
