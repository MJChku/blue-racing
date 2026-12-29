// The screws and parts of an assembly, given to the engine and taken back from it.
// What shakes, pulls, loosens, breaks and falls off is worked out in physics/fastening.hpp, physics/holding.hpp and engine/holding.cpp in the same step as the car.
// tables_for_engine() hands over the parts and screws as they stand, take() reads how the drive has left them. What a weak seal, a cam that has risen off its bearings
// or an open pipe mean for the running engine is still told to it from here.
#include "assembly.hpp"
#include "../base/num.hpp"
#include "book/geometry.hpp"
#include "book/materials.hpp"
#include <algorithm>
#include <cmath>
#include <mutex>

namespace game::car {
namespace {
struct Own { std::vector<double> spread, rub; };
const Own& own(int64_t seed) {                                         // what is a car's own: worked out once for each
    static std::mutex door; static std::map<int64_t, Own> all; const std::lock_guard<std::mutex> hold(door); Own& o = all[seed];
    if (o.spread.empty()) {
        const Holding& h = holding(); const Tables& t = tables(); const std::string s = std::to_string(seed); constexpr double FRICTION = .12;
        for (size_t i = 0; i < t.screws.size(); i++) { o.spread.push_back(scatter(s, t.screws[i].id)); o.rub.push_back(((h.lead[i]+FRICTION*h.rub[i])/o.spread[i]-h.lead[i])/h.rub[i]); }          // with this friction the usual torque gives just the clamp of the spread
    }
    return o;
}
bool starts(const std::string& s, const char* with) { return s.rfind(with, 0) == 0; }
const char* const LINK[5] = {"lower_front", "lower_rear", "upper_front", "upper_rear", "tie"};
}
const std::vector<double>& Assembly::spread() const { return own(seed).spread; }
const std::vector<double>& Assembly::rub() const { return own(seed).rub; }
// ---------- to the engine ----------
void Assembly::screw_marks(int i, const Marks& m, double f) {          // keeps what else the engine says of screw i
    const Marks x = {m[0], m[1], m[2], m[3], m[4]/f}; auto& mine = marks[size_t(i)];
    if (!std::equal(x.begin(), x.begin()+4, SOUND.begin()) || x[4] > (1+1e-9)*screws[size_t(i)][1]) mine = x; else mine.reset();
}
ScrewRow Assembly::screw_row(int i) const {
    const size_t n = size_t(i); ScrewRow a = h.screws[n]; const double f = spread()[n]; const Turned& v = screws[n]; const Marks m = marks[n].value_or(SOUND); const auto bed = bedded[n].value_or(std::array{0., 1.});
    a.rate[0] *= f; a.want[0] *= f; a.friction[0] = rub()[n]; a.turns[0] = v[3] > 0 ? v[0] : 0.; a.clamp[0] = v[1]*f; a.good[0] = v[3]; a.used[0] = tired[n].value_or(0.); a.bed[0] = bed[0]; a.done[0] = bed[1];
    a.locked[0] = m[0]; a.rub[0] = m[1]; a.cross[0] = m[2]; a.thread[0] = m[3]; a.pressed[0] = m[4]*f; return a;
}
std::vector<ScrewRow> Assembly::screw_rows() const {
    std::vector<ScrewRow> out; out.reserve(screws.size());
    for (int i = 0; i < int(screws.size()); i++) { out.push_back(screw_row(i)); ScrewRow& a = out.back(); a.pressed[0] = std::max(a.pressed[0], a.gives[0] > 0 ? a.clamp[0] : 0.); }
    return out;
}
double Assembly::position(int i, double clamp) const { const ScrewRow r = screw_row(i); return screw_turns_for(reinterpret_cast<const double*>(&r), clamp*spread()[size_t(i)]); }
std::array<double, 4> Assembly::seat(int joint) const {
    double bend = 1e30, strength = 1e30; for (const Member& m : metal(joint)) { bend = std::min(bend, m.bend); strength = std::min(strength, m.strength); }
    return {slop(joint), bend, strength, double(h.idle[size_t(joint)])};
}
// Tube and bracket of a link joint. The engine stretches and buckles the tube itself (link_tube, link_set).
std::vector<Member> Assembly::metal(int joint) const {
    if (joint >= joint::link_out+20) return {};
    const int n = joint%20, k = n/5, i = n%5, p = id(std::string(LINK[i])+"."+CORNERS[k]), b = id("pickup_"+part(p).id); const auto torn = [&](int x) { const auto& q = harm[size_t(x)]; return q && q->open(); };
    std::vector<Member> out{{Member::Tube, p, nullptr, 1., 0., torn(p) ? 0. : HUGE_VAL, torn(p) ? 0. : tube(p)[1]}};
    if (joint < joint::link_out) {                                     // two steel lugs bear on the bolt over their thickness
        static const double yield = book::materials::MATERIALS["steel"][3].d(); const double bear = torn(b) ? 0. : 2*yield*LUG*(i < 2 ? .014 : .012)*(1-.6*hurt(b)); out.push_back({Member::Bracket, b, nullptr, 1., 0., bear, 1.7*bear});
    }
    return out;
}
ClusterRow Assembly::row_of(const Cluster& c) const {                  // links, dampers and drop links turn on a pin between two lugs
    const std::string& n = t.joints[size_t(c.joint)]; ClusterRow r{}; r.joint[0] = c.joint; r.pins[0] = starts(n, "link") || starts(n, "coil") || starts(n, "arb_link") ? 2 : 1; r.nut[0] = c.nuts; r.whole[0] = lugs(c.part, c.onto); r.backlash[0] = BACKLASH; return r;
}
Assembly::Held Assembly::tables_for_engine() {
    Held o; o.pieces = h.pieces; const size_t n = t.parts.size();
    for (size_t i = 0; i < n; i++) o.pieces[i].mass[0] = version(int(i)).mass*bears(part(int(i)).kind)+cargo(part(int(i)).id);
    for (const Fitting& f : h.fittings) for (const FittingPiece& q : f.pieces) o.pieces[size_t(h.owner[size_t(q.row)])].mass[0] -= q.mass;
    for (size_t i = 0; i < n; i++) for (size_t k = 0; k < 3; k++) o.pieces[i].inertia[k] = h.sides[i][k]*o.pieces[i].mass[0];
    for (size_t i = 0; i < o.pieces.size(); i++) o.pieces[i].there[0] = on[size_t(h.owner[i])];
    for (size_t i = 0; i < h.ties.size(); i++) if (on[size_t(h.tied[i].first)] && on[size_t(h.tied[i].second)]) o.ties.push_back(h.ties[i]);
    for (int j = 0; j < JOINTS; j++) { SeatRow r{{0.}, {1e30}, {1e30}, {1.}}; if (!t.joined[size_t(j)].empty() && !starts(t.joints[size_t(j)], "aero")) { const auto s = seat(j); r = {{s[0]}, {s[1]}, {s[2]}, {s[3]}}; } o.seats.push_back(r); }
    for (const Cluster& c : t.clusters) o.clusters.push_back(row_of(c));
    for (size_t k = 0; k < h.knobs.size(); k++) {
        const int a = h.knobs[k]; const Knob& q = t.knobs[size_t(a)]; o.knobs.push_back({{double(q.lock)}, {double(h.knob_joint[k])}, {.012}, {.00125}, {1.}, {starts(q.id, "length_") ? q.most-set[size_t(a)] : 1e6}});
    }
    const double slide = moving(1).first; o.machine = {{slide != 0. ? slide : .5}, {.043}, {.143}, {has("clutch") ? now("clutch")["torque"]/.054 : 0.}, {h.lid_water[0]}, {h.lid_water[1]}, {h.lid_oil[0]}, {h.lid_oil[1]}};
    for (const auto& [i, n_] : h.stack) if (on[size_t(i)] && on[size_t(n_)]) o.stack.push_back({{double(i)}, {double(n_)}});
    given = screw_rows(); return o;
}
// ---------- back from the engine ----------
void Assembly::adopt(int i, const double* x, double f, bool driven) {  // screw i is now as the engine has it
    const Screw& s = screw(i); const size_t n = size_t(i); double good = x[2]; if (driven && x[0] <= 0 && good > 0) good = -1.;
    screws[n] = {x[0], x[1]/f, s.nut*s.diameter*1e-3*x[1]/f, good};
    if (x[3] > 0) tired[n] = std::min(1., x[3]); else tired[n].reset();
    if (x[4] != 0. || x[5] < 1) bedded[n] = {x[4], x[5]};
    screw_marks(i, {x[6], x[7], x[8], x[9], x[10]}, f);
}
std::pair<std::vector<int>, std::vector<int>> Assembly::read_screws(const double* rows, bool driven) {
    static_assert(SCREW_STATE == 11); const std::vector<double>& f = spread(); std::vector<int> out, fell, fresh;
    for (size_t i = 0; i < screws.size(); i++) {
        const double *x = rows+i*SCREW_STATE, *was = car::state(given[i]); bool some = false, much = false;
        for (size_t k = 0; k < SCREW_STATE; k++) { const double d = std::fabs(x[k]-was[k]); some |= d > 1e-12; much |= d > 1e-6*std::fabs(was[k]); }
        if (some && much) fresh.push_back(int(i));
    }
    // Most of the time some have only used up a little more of their life: nothing sits otherwise than before.
    const bool any = !fresh.empty();
    if (driven) {
        const auto sits = [&](int i) { const double *x = rows+size_t(i)*SCREW_STATE, *was = car::state(given[size_t(i)]); for (size_t k = 0; k < SCREW_STATE; k++) if (k != 3 && x[k] != was[k]) return true; return false; };
        const auto rest = std::stable_partition(fresh.begin(), fresh.end(), [&](int i) { return !sits(i); });
        for (auto p = fresh.begin(); p != rest; ++p) if (const size_t i = size_t(*p); screws[i][3] > 0) { tired[i] = std::min(1., rows[i*SCREW_STATE+3]); out.push_back(*p); }
        fresh.erase(fresh.begin(), rest);
    }
    for (const int i : fresh) {
        const double* x = rows+size_t(i)*SCREW_STATE; const double left = screws[size_t(i)][3];
        if (left > 0 && (x[0] <= 0 || x[2] <= 0)) fell.push_back(i);
        if (left <= 0 && driven) continue;
        adopt(i, x, f[size_t(i)], driven); out.push_back(i);
    }
    if (any) for (size_t i = 0; i < screws.size(); i++) std::copy_n(rows+i*SCREW_STATE, SCREW_STATE, car::state(given[i]));
    if (!fresh.empty()) watched.reset();
    return {out, fell};
}
void Assembly::picture(const double* rows) {
    poses.clear(); struck.clear();
    for (size_t n = 0; n < h.names.size(); n++) {
        const HeldRow& p = reinterpret_cast<const HeldRow*>(rows)[n];
        if (p.loose[0] > .5) poses[int(n)] = {p.moved[0], p.moved[1], p.moved[2], p.turned[0], p.turned[1], p.turned[2], p.pace[0]};
        if (p.mass[0] > 0) { const PieceRow& r = h.pieces[n]; struck[int(n)] = {{r.centre[0]+p.moved[0], r.centre[1]+p.moved[1], r.centre[2]+p.moved[2]}, p.beaten[0], p.beats[0], p.mass[0]}; }
    }
}
std::pair<std::vector<int>, std::vector<int>> Assembly::take(const double* rows, const double* parts, const double* turned) {
    running = true; std::vector<int> off, out; const std::vector<int> fell = read_screws(rows, true).second; const auto* now_ = reinterpret_cast<const HeldRow*>(parts);
    for (size_t i = 0; i < t.parts.size(); i++) if (now_[i].on[0] < .5 && on[i]) { tear(int(i)); off.push_back(int(i)); }
    if (!off.empty()) shed = true;
    picture(parts);
    for (const int q : fell) { const std::vector<int>& row = h.row_of[size_t(q)]; if (on[size_t(screw(q).part)] && !any_holds(row) && told.insert(row[0]).second) out.push_back(row[0]); }
    for (size_t k = 0; k < std::min(h.knobs.size(), drifted.size()); k++) {
        const double x = turned[k], was = drifted[k]; if (x-was <= 1e-9) continue;          // the tube of a link turns towards the end of its threads, and falls out there
        const int a = h.knobs[k]; const Knob& q = t.knobs[size_t(a)]; Num v = set[size_t(a)]+(x-was)*(starts(q.id, "length_") ? 1 : -4); if (q.least > v) v = q.least; if (q.most < v) v = q.most; stray(a, v); crept = true;
    }
    drifted.assign(turned, turned+h.knobs.size());
    for (size_t k = 0; k < h.timing.size(); k++) {                     // a sprocket that slips on its cam makes it run later, two crank degrees for each of its own
        const int a = h.timing[k]; const Knob& q = t.knobs[size_t(a)]; const double far = std::fabs(degrees(now_[id("cam_sprocket_"+q.id.substr(11))].turned[2]))*2;
        if (far > late[k]+.05) { const Num v = set[size_t(a)]+far-late[k]; stray(a, v < q.most ? v : q.most); late[k] = far; }
    }
    return {off, out};
}
void Assembly::heard(const std::vector<std::pair<int, Loaded>>& joints, double seconds) {
    const auto old = std::move(struck_before); struck_before.clear(); for (const auto& [n, x] : struck) struck_before[n] = {x.lost, x.count};
    if (seconds > 0) { knocks.clear(); for (const auto& [n, x] : struck) if (const auto o = old.find(n); o != old.end() && x.count > o->second[1]) knocks[n] = {x.at, (x.lost-o->second[0])/seconds, (x.count-o->second[1])/seconds, x.mass}; }          // W and Hz of what strikes
    for (const auto& [j, x] : joints) {
        if (t.joined[size_t(j)].empty() || !(x.peak > 0 || x.slip > 0 || x.gone != 0)) continue;
        auto p = std::find_if(loads.begin(), loads.end(), [j = j](const auto& l) { return l.first == j; }); if (p == loads.end()) { loads.push_back({j, {}}); p = loads.end()-1; }
        const bool before = p->second.gone != 0; p->second = {std::max(p->second.peak, x.peak), p->second.slip+x.slip, before ? p->second.gone : x.gone};
        if (x.gone != 0 && !before) part_ways(j, x.peak);
        if (j >= joint::shaft && j < joint::shaft+4 && x.peak > 100) ran_for += seconds/4;
    }
}
// ---------- joints ----------
Assembly::Links Assembly::links_of(int joint) const {
    const auto& c = t.joined[size_t(joint)]; const bool air = starts(t.joints[size_t(joint)], "aero");
    if (air) { for (const int q : c) if (on[size_t(t.clusters[size_t(q)].part)] && on[size_t(t.clusters[size_t(q)].onto)]) return {false, {}, {1., 0., 1e6, 1e6, 0., 1e30}}; return {true, {}, {}}; }
    for (const int q : c) if (!on[size_t(t.clusters[size_t(q)].part)] || !on[size_t(t.clusters[size_t(q)].onto)]) return {true, {}, {}};
    for (const Member& m : metal(joint)) if (m.strength <= 0) return {true, {}, {}};
    std::vector<ClusterRow> rows; std::vector<ScrewRow> all;
    for (size_t n = 0; n < c.size(); n++) { const Cluster& q = t.clusters[size_t(c[n])]; rows.push_back(row_of(q)); for (const int i : q.ids) { all.push_back(screw_row(i)); ScrewRow& a = all.back(); a.pressed[0] = std::max(a.pressed[0], a.gives[0] > 0 ? a.clamp[0] : 0.); a.row[0] = double(n); } }
    Links o{false, std::vector<std::array<double, 6>>(c.size()), {}}; const auto s = seat(joint);
    if (joint_state(reinterpret_cast<const double*>(rows.data()), int(rows.size()), reinterpret_cast<const double*>(all.data()), int(all.size()), s.data(), o.each[0].data(), o.out.data())) throw std::invalid_argument("not a joint");
    if (o.out[0] <= 0) return {true, {}, {}};
    return o;
}
std::optional<std::vector<Member>> Assembly::members(int joint) const {
    const Links l = links_of(joint); if (l.open) return {};
    std::vector<Member> out; const auto& c = t.joined[size_t(joint)];
    for (size_t n = 0; n < l.each.size(); n++) { const Cluster& q = t.clusters[size_t(c[n])]; const auto& e = l.each[n]; out.push_back({q.nuts ? Member::Thread : Member::Bolts, q.part, &q.ids, e[1], e[2], e[3], e[4]}); }
    for (const Member& m : metal(joint)) out.push_back(m);
    return out;
}
Joint Assembly::installed_joint(int joint) const {
    if (joint == joint::aero) return {{1., 0., 1e6, 1e6, 0., 0.}, 4};          // the shell is part of the tub
    if (parted(joint)) return {{}, 4};
    const auto o = links_of(joint).out; Joint j{{round(o[0], 5), round(o[1], 7), round(o[2], 1), round(o[3], 1), o[4], o[5]}, 6}; if (j.v[0] == 0. || o[5] >= 1e29) { j.n = 4; j.v[4] = j.v[5] = 0.; } return j;
}
// ---------- what slack screws mean for the running engine ----------
const std::vector<const Row*>& Assembly::slack() {
    if (!watched) {
        watched.emplace();
        for (const Row& r : h.rows) if (on[size_t(r.part)] && on[size_t(r.onto)]) { Sum all; for (const int i : r.ids) if (holds(i)) all.add(screws[size_t(i)][1]); if (all.value() < r.slack) watched->push_back(&r); }
    }
    return *watched;
}
// Share of its work that a bank still does with its camshafts as they lie. A cap that has backed off its screws lets the shaft rise, and
// the valves open by that much less; without a cap it rises by the whole lift. A sprocket without its bolt no longer turns the shaft.
double Assembly::cam_share(char s) const {
    double out = 1.;
    for (const std::string cam : {"intake", "exhaust"}) {
        const std::string end = cam+"."+s; const std::vector<int>& bolts = part(id("cam_sprocket_"+end)).fasteners; if (!holds(bolts[0]) || !any_holds({bolts.begin()+1, bolts.end()})) return 0.;
        const double lift = has("cam_"+end) ? now("cam_"+end)["lift"]*1e3 : 9.; double rise = 0.; const std::vector<int>& caps = h.caps.at({cam, s});
        for (const int p : caps) { Sum up; for (const int i : part(p).fasteners) up.add(holds(i) ? std::max(0., screw(i).turns-screws[size_t(i)][0])*screw(i).pitch : lift); rise += std::min(lift, up.value()/double(part(p).fasteners.size())); }
        out *= std::max(0., 1-rise/double(caps.size())/lift);
    }
    return out;
}
// Whether the turbos can press air into the plenum: one open pipe or a missing blow-off valve lets it all out, and the engine breathes by itself.
bool Assembly::charged() const {
    for (const std::string e : {"hot", "cold"}) for (const std::string s : {"l", "r"}) { const int p = id("boost_pipe_"+e+"."+s); if (!on[size_t(p)]) return false; for (const int i : part(p).fasteners) if (!holds(i)) return false; }
    const int b = id("blow_off"); return on[size_t(b)] && any_holds(part(b).fasteners);
}
// The seals with too little clamp, for engine/spec.def: rows of fluid, clamp, area, contact, perimeter, factor, unevenness.
std::vector<std::array<double, 7>> Assembly::seals() const {
    std::vector<std::pair<double, std::array<double, 7>>> rows; const auto hole = [&](const Seal& q) { rows.push_back({q.bore, {double(q.fluid), 0., 1., 0., 1., 0., q.bore}}); };
    for (const Row& r : h.rows) {
        if (!r.sealed) continue;
        const Seal& q = r.seal; const double round_ = hose(part(r.part).kind) ? TAU : 1.;
        if (r.part != r.onto && !on[size_t(r.part)]) { const auto& x = harm[size_t(r.part)]; if (x && x->kind == Harm::Lost && on[size_t(r.onto)]) hole(q); continue; }
        if (!on[size_t(r.onto)]) continue;
        Sum all; int held = 0; for (const int i : r.ids) if (holds(i)) { all.add(screws[size_t(i)][1]); held++; } const double clamp = all.value()*round_;
        if (!held) hole(q);
        else if (clamp < r.slack*round_) rows.push_back({q.gap*q.perimeter, {double(q.fluid), clamp*held/double(r.ids.size()), q.area, q.contact, q.perimeter, q.factor, q.gap}});          // clamp is spread evenly; a row with screws missing leaks where they are
    }
    for (const auto& w : weeping()) rows.push_back(w);
    std::stable_sort(rows.begin(), rows.end(), [](const auto& a, const auto& b) { return a.first > b.first; }); std::vector<std::array<double, 7>> out; for (size_t i = 0; i < std::min<size_t>(24, rows.size()); i++) out.push_back(rows[i].second); return out;
}
std::vector<double> Assembly::state_of_slack() {
    std::vector<double> out{double(slack().size()), double(std::count(on.begin(), on.end(), char(1)))};
    for (const Row* r : slack()) for (const int i : r->ids) { const Turned& v = screws[size_t(i)]; const double x = v[1]/screw(i).clamp; out.push_back(double(v[3] > 0 && v[0] > 0)*(1+(x < .1 ? round(40*x) : round(10*x)))); }
    for (const int a : h.knobs) if (set[size_t(a)].v != t.knobs[size_t(a)].usual.v) out.push_back(round(8*set[size_t(a)])+0.);
    for (const int a : h.timing) out.push_back(round(set[size_t(a)])+0.);
    return out;
}
}
