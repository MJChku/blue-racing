#include "holding.hpp"
#include "../base/file.hpp"
#include "../base/hash.hpp"
#include "../base/num.hpp"
#include "book/geometry.hpp"
#include "book/threads.hpp"
#include "solids.hpp"
#include <algorithm>
#include <cmath>
#include <numeric>
#include <set>
#include <sstream>

namespace game::car {
namespace {
using Words = std::set<std::string>;
Words words(const std::string& s) { std::istringstream in(s); Words out; for (std::string w; in >> w;) out.insert(w); return out; }
template<class T> T value(const std::map<std::string, T>& m, const std::string& k, T other) { const auto p = m.find(k); return p == m.end() ? other : p->second; }
// ---------- screws ----------
// Friction of thread and head: threads::FRICTION. A torque wrench may be 4 % off (ISO 6789-1, class A type II), and the friction of one screw differs from the
// next; together the clamp after tightening by torque scatters by +-17 to 23 % (VDI 2230-1, tightening factor 1.4 to 1.6). Each screw has its own value for good.
constexpr double SCATTER = .07, WIDEST = .17;
// N m that a lock resists turning with, at M8. Nylon ring: ISO 2320 asks for .85 at the first removal; under transverse slip a third of it is left, read from the
// residual clamp in Eccles 2010, fig. 5.5h. Adhesive patch: 13 (estimate, medium threadlocker). Tab and wire: until the metal bends (estimates).
// A helical spring washer adds nothing (Eccles 2010, fig. 5.3b). A pin stops the nut.
const std::map<std::string, double> LOCKED{{"none", 0.}, {"spring", 0.}, {"nyloc", .27}, {"patch", 13.}, {"tab", 20.}, {"wire", 30.}, {"pin", 1e4}};
// Turns back after which a lock is down to 1/e. Nylon: ISO 2320 asks for .85 N m at the first and .6 at the fifth removal of M8, with some 5 turns in the ring each
// time. A film of adhesive breaks within the first quarter turn, a tab, wire or pin bends away as fast (estimates).
constexpr double KEEPS_NYLOC = 57., BREAKS = .25;
// Soft gasket: share of its gain in clamp that a bolt right beside loses, and m over which that fades (estimates; Bickford: 10 to 40 % goes in one round).
constexpr double GASKET = .10, FADES = .12;
const std::map<int, double> HOLE{{4, .15e-3}, {5, .15e-3}, {6, .2e-3}, {8, .2e-3}, {10, .25e-3}, {12, .5e-3}, {14, .5e-3}};      // m of room all round the shank, ISO 273 fine
const Words CENTRED = words("main_cap rod_cap rim bell hub bearing flywheel clutch crank_pulley crown_wheel drive_shaft steering_wheel");
constexpr double FIT = 3e-5;                                           // these sit on a spigot, a spline, ring dowels or in a register and have only its fit, m (H7/g6 on 100 mm)
constexpr double FLATTEN = 8e-6;                                       // m that new faces lose: 3 um in the thread, 3 under the head, 2 between the parts (VDI 2230-1, table 5, Rz below 10 um)
constexpr double BAND = 2*PI;                                          // a clamp round a hose presses all round with 2 pi times its pull
constexpr double DRY = .15;                                            // friction of the clamped faces: dry steel and alloy; a diamond coated shim, as racing engines have behind crown wheel and cam sprockets (3M names up to .65)
const std::map<std::string, double> SHIM{{"crown_wheel", .5}, {"cam_sprocket_intake", .5}, {"cam_sprocket_exhaust", .5}};
const double CONES = PI/std::tan(radians(20+8.5))/DRY;                 // a V clamp draws two flanges with cones of 20 degrees together: they hold like faces with this much friction
const std::map<std::string, std::pair<double, double>> ROUND{{"coolant_pipes", {BAND, .0175}}, {"boost_pipe_hot", {BAND, .03}}, {"boost_pipe_cold", {BAND, .03}}, {"air_filter", {BAND, .05}}, {"downpipe", {CONES, .045}}};      // what a clamp closes round: grip over its pull, radius in m (estimates)
constexpr double BALL = 1e-3;                                          // m, pressed ring of the bolts of a drop link: they hold the ball of a rod end, which turns freely
const std::set<std::string> BALLS{"Upper drop link bolt", "Lower drop link bolt"};
const Words IDLE = words("seat tank battery column sump exhaust intake cooler gearbox diff");          // joints that the engine only opens and closes; what they hold moves as parts
// ---------- fittings ----------
// A door hangs by two hinge leaves with two bolts each on their pins, its latch round a striker with two bolts, a seal and its check strap. Loads of hinge and latch:
// FMVSS 206, 11 kN along and 8.9 kN across the car. Seal of 280 N in all, 4 mm pressed, of rubber with a loss factor of .3 (at the 8 Hz of a 25 kg door on it 6 ms behind), and 70 degrees of opening: estimates; so are the pins, 10 mm thick in 30 mm of bush, and the bar, 12 mm in 12 mm of latch.
// Its rivet and the box in which it slides are tight and take .1 N m each to turn (estimate).
// The strap goes from a bracket on the pillar through a box in the door, 28 cm behind the hinge. It is a steel strip (S355: 355 and 490 MPa) of 16 x 2.5 mm with a hole of 6.5 mm for the rivet
// of its bracket. The two screws of the box pull on 1.2 mm of alloy sheet (EN AW-6016 T6: 120 and 230 MPa); sheet lets a head through at
// .6 pi d t fu (EN 1993-1-8, table 3.4), d = 10.5 mm. The weaker of the two yields and breaks. A strip with a hole is detail 90 of EN 1993-1-9: it stands a
// swing of 90 MPa 2 million times. Its sizes are estimates. Its screws and those of the latch are screws like all others.
constexpr double STRAP = (.016-.0065)*.0025, THROUGH = 2*.6*PI*.0105*.0012;
const double STRAP_YIELD = std::min(355e6*STRAP, THROUGH*120e6), STRAP_BREAKS = std::min(490e6*STRAP, THROUGH*230e6);
// ---------- where a part belongs ----------
const std::map<std::string, int> ROOT{{"tub", 0}, {"block", 5}, {"upright.fl", 1}, {"upright.fr", 2}, {"upright.rl", 3}, {"upright.rr", 4}};
// These need no clamp to stay: pressed in, wedged, clipped, or locked by a part that is. A valve hangs in its guide by its two keepers, with spring and retainer
// between; a perch is itself a thread on the damper, which its ring only keeps from turning; the shafts of the gearbox run in bearings that are no parts of the list.
const Words FITS = words("core_plug oil_plug head_dowel crank_seal valve_seat valve_seal valve keeper retainer valve_spring spring_seat piston wrist_pin pin_clip ring_oil ring_second ring_top perch input_shaft output_shaft");
// ---------- what else holds a part ----------
// Hoses and plugs that are no parts of their own keep hold of these when their screws are gone: free length in m, pull at which that lets go in N (estimates: a
// plug 80, a hose with its spring clip 300, a pipe 2,000). Cables under a nut hold as long as the nut does. Whatever hangs on a hose or pipe of the parts list hangs on the screws of that.
struct Cord { Words kinds; double reach, holds; };
const std::vector<Cord>& cords() {
    static const std::vector<Cord> c{{words("infotainment airbags ecu chassis_computer yaw_sensor wheel_sensor speaker alarm window_lift radiator_fan coil"), .15, 80.}, {{"loom"}, .05, 800.}, {{"battery"}, .10, 2000.}, {{"alternator"}, .1, 2000.}, {{"starter"}, .1, 2000.},
        {words("climate_unit climate_compressor condenser side_radiator gear_oil_cooler reservoir_front reservoir_rear power_steering lift_system fuel_pump fuel_regulator injector"), .10, 300.}, {words("abs_unit fuel_rail master_front master_rear"), .05, 2000.}}; return c;
}
const std::map<std::string, std::set<std::string>> NUTS{{"battery", {"Positive terminal nut", "Negative terminal nut"}}, {"alternator", {"Charge cable nut"}}, {"starter", {"Starter cable nut"}}};
// What a housing closes round: the box that holds all of it.
const std::vector<std::pair<std::string, std::vector<std::string>>>& inside() {
    static const auto all = [] {
        std::vector<std::pair<std::string, std::vector<std::string>>> l{
            {"block", {"main_cap", "rod_cap", "oil_jet", "oil_pump", "oil_pickup", "chain_tensioner", "chain_guide", "timing_chain", "flywheel", "clutch", "cam_sprocket_intake", "cam_sprocket_exhaust"}}, {"gear_case", {"gear", "shift_forks", "crown_wheel", "diff_plates"}},
            {"tub", {"seats", "driver_seat", "harness", "dashboard", "mats", "extinguisher", "battery_cover", "headliner", "infotainment", "airbags", "climate_unit", "pedal_box", "balance_bar", "steering_wheel", "firewall", "insulation"}},
            {"head.l", {"cam_cap_intake.l", "cam_cap_exhaust.l"}}, {"head.r", {"cam_cap_intake.r", "cam_cap_exhaust.r"}}};
        for (const std::string s : {"l", "r"}) l.push_back({"door."+s, {"door_beam."+s, "door_strap."+s, "door_latch."+s, "window_lift."+s, "speaker."+s, "window."+s}});
        for (const std::string c : CORNERS) l.push_back({"caliper."+c, {"pad_inner."+c, "pad_outer."+c}});
        return l;
    }(); return all;
}
bool belongs(const Part& p, const std::vector<std::string>& names) {
    for (const std::string& n : names) if (p.id == n || p.kind == n || (p.id.compare(0, n.size(), n) == 0 && n.find('.') != std::string::npos)) return true;
    return false;
}
// ---------- what the running car does to a part ----------
// N, N m or m2 for each unit of a signal of the engine (hold_signal.def). Areas, radii and the loads marked so are estimates for a 4 litre V8.
enum Signal {
#define X(name, count) S_##name, S_##name##_end = S_##name+(count)-1,
#include "../../engine/hold_signal.def"
#undef X
};
const std::map<std::string, std::pair<int, double>> PORTS{{"header", {S_exhaust, .0064}}, {"intake_manifold", {S_boost, .012}}, {"plenum", {S_boost, .012}}, {"throttle_body", {S_boost, .005}}, {"blow_off", {S_boost, .002}}, {"boost_pipe_hot", {S_boost, .0028}}, {"boost_pipe_cold", {S_boost, .0028}}};      // m2 that the gas pushes on
Seal ring(int fluid, double d, double width, double factor, double gap, double bore) { return {fluid, PI/4*d*d, PI*d*width, PI*d, factor, gap, bore}; }
Seal copper(int fluid, double d, double bore) { return ring(fluid, d, .0015, 4.75, 3e-5, bore); }
Seal cone(int fluid, double d) { return ring(fluid, d, .001, 2., 5e-5, PI/4*d*d); }
const std::map<std::string, Seal>& sealing() {
    static const std::map<std::string, Seal> s{
        {"Filter bolt", ring(0, .070, .003, 1., 1e-4, 1.2e-4)}, {"Oil line union", ring(0, .016, .002, 1., 5e-5, 1.2e-4)}, {"Oil banjo bolt", copper(0, .012, 1.5e-5)},
        {"Sump bolt", {1, .144, .009, 1.5, 1., 2e-4, 1e-3}}, {"Drain plug", copper(1, .014, 1.2e-4)}, {"Cam cover bolt", {1, .0376, .0044, 1.1, 1., 2e-4, 2e-4}}, {"Timing cover bolt", {1, .09, .0068, 1.7, 1., 1e-4, 4e-4}},
        {"Water pump bolt", ring(2, .126, .004, 1., 1e-4, 8e-4)}, {"Thermostat bolt", ring(2, .060, .003, 1., 1e-4, 8e-4)},
        {"Gearbox drain plug", copper(8, .014, 1.2e-4)}, {"Rear cover bolt", {8, .078, .0067, 1.12, 1., 5e-5, 1e-3}}, {"Gearbox cooler bolt", ring(8, .016, .002, 1., 1e-4, 2e-4)},
        {"Fuel union", ring(3, .012, .002, 1., 5e-5, 5e-5)}, {"Bleed screw", cone(4, .004)}, {"Banjo bolt", copper(4, .012, 7e-6)}, {"Hose union", cone(4, .005)}, {"Pipe union", cone(4, .005)},
        {"Caliper bridge bolt", {4, 0., 3e-5, .044, 1., 1e-4, 2e-5}}}; return s;          // its area depends on the axle: the pistons push the halves of the caliper apart
}
int circuit(const std::string& end) { return end == "front" ? 0 : 2; }
std::string lower(std::string s) { for (char& c : s) if (c >= 'A' && c <= 'Z') c = char(c+32); return s; }
bool seal_of(const Tables& t, const Screw& s, Seal& q) {               // the seal that a screw presses, with its fluid
    const Part& p = t.parts[size_t(s.part)];
    if (hose(p.kind) && lower(s.stem).find("hose clamp") != std::string::npos) { q = ring(2, .035, .010, 1., 1e-4, 8e-4); q.area /= .5; return true; }          // a clamp presses all round, 2 pi times its pull, against pressure that wants the hose off its spigot
    const auto f = sealing().find(s.stem); if (f == sealing().end()) return false;
    q = f->second;
    if (q.fluid == 4) { const int k = p.corner; q.fluid = 4+(k >= 0 ? k : circuit(p.id.substr(p.id.rfind('_')+1))); if (q.area == 0.) q.area = k < 2 ? .00275 : .00142; }
    return true;
}
// Modulus of what a screw clamps, by what the part is made of, Pa: steel unless named (usual values; parts of the car model are sheet and castings of light alloy or carbon).
// In plastic and rubber a screw presses on a steel sleeve in the hole, 1.5 d wide outside (estimate): over 1.7 d of grip the shank feels .29 of a pull, as with a cone of 70 GPa.
const std::map<std::string, double> UNDER{{"alloy", 70e9}, {"cast", 70e9}, {"glb", 70e9}, {"carbon", 60e9}, {"iron", 110e9}, {"titanium", 114e9}, {"copper", 120e9}, {"ceramic", 300e9}, {"plastic", 70e9}, {"rubber", 70e9}, {"steel", 205e9}, {"black", 205e9}, {"gold", 205e9}, {"red", 205e9}, {"blue", 205e9}};
// Painted and anodised parts whose colour does not say what they are made of: forged and cast light alloy.
const Words PAINTED = words("rim bell caliper perch radiator side_radiator oil_cooler starter ecu chassis_computer cam_cover shifter wing_post power_steering");
std::string finish(const V& m) { if (const V f = m.get("finish")) return f.s(); if (const V p = m.get("parts")) return finish(p[0]); return m.get("glb").none() ? "" : "glb"; }

struct Maker {
    const Tables& t = tables(); const book::Book& b = book::book(); Holding h;
    const Part& part(int i) const { return t.parts[size_t(i)]; }
    const Screw& screw(int i) const { return t.screws[size_t(i)]; }
    int id(const std::string& s) const { return t.part.at(s); }
    Vec mean(const std::vector<int>& ids) const { Vec s{}; for (const int i : ids) s = s+screw(i).pos; return s/double(ids.size()); }

    int under(int i) const { for (const int f : part(i).fasteners) if (screw(f).onto != i) return screw(f).onto; return part(i).needs.empty() ? -1 : part(i).needs[0]; }
    int base(int i, std::vector<int> seen = {}) const {
        if (const auto r = ROOT.find(part(i).id); r != ROOT.end()) return r->second;
        const int n = under(i); if (n < 0 || std::count(seen.begin(), seen.end(), n)) return 0;
        seen.push_back(i); return base(n, seen);
    }
    bool stays(int j) const { const std::string& n = t.joints[size_t(j)]; return h.idle[size_t(j)] || n.compare(0, 9, "arb_mount") == 0 || n.compare(0, 4, "aero") == 0; }      // the bearings of an anti-roll bar are a joint of the engine too, but neither clamps nor bar go anywhere in it
    bool driven(int i) const { if (under(i) < 0) return true; for (const int f : part(i).fasteners) if (screw(f).joint >= 0 && !stays(screw(f).joint) && screw(f).onto != i) return true; return false; }       // whether a joint of the engine moves this part, or nothing bears it

    void fitting(Fitting& f, const std::string& s, double side) {
        f.door = id("door."+s); f.strap = id("door_strap."+s); f.latch = id("door_latch."+s); f.side = side; const std::vector<int>& p = part(f.door).fasteners; const std::vector<int>& q = part(f.strap).fasteners; const std::vector<int> bolt(q.begin()+2, q.end());
        const Vec leaf{.025, .04, .0064}; const std::string d = part(f.door).id;          // sizes and masses are estimates
        f.pieces = {FittingPiece{d+":upper hinge", {p[2], p[3]}, .4, leaf, 0}, {d+":lower hinge", {p[0], p[1]}, .4, leaf, 0}, {d+":striker", {p[4], p[5]}, .4, {.0064, .04, .025}, 0}, {part(f.strap).id+":arm", bolt, .25, {.012, .02, .02}, 0}};
        const V& pin = book::geometry::HINGES[d][0]; for (int i = 0; i < 2; i++) f.pins[i] = {pin[0].d(), mean(f.pieces[size_t(i)].screws)[1], pin[2].d()};
        f.bar = mean({p[4], p[5]}); f.end = mean(bolt)+Vec{.024*side, 0, 0}; f.box = part(f.strap).pos;          // the rivet on which the strap turns
    }
    struct Tie { int kind; int b, a; Vec at, axis; double room, reach, rate, yield, strength; };
    TieRow& tie(const Tie& x) {
        TieRow r{}; r.kind[0] = x.kind; r.b[0] = x.b; r.a[0] = x.a; for (size_t i = 0; i < 3; i++) { r.at[i] = x.at[i]; r.axis[i] = x.axis[i]; }
        r.room[0] = x.room; r.reach[0] = x.reach; r.rate[0] = x.rate; r.yield[0] = x.yield; r.strength[0] = x.strength; h.ties.push_back(r); h.tied.emplace_back(h.owner[size_t(x.b)], h.owner[size_t(x.a)]); return h.ties.back();
    }
    void ties(const Fitting& f) {
        const int d = f.door, tub = id("tub"); const double s = f.side;
        for (size_t i = 0; i < 2; i++) { TieRow& r = tie({0, d, f.pieces[i].row, f.pins[i], {0, 1, 0}, 2e-5, 5e-5, 3e7, 8e3, 11e3}); r.rod[0] = .005; r.bush[0] = .03; }      // new bushes are pressed on their pins and the latch grips its bar with a wedge: play of .02 mm along and across and .1 mm (estimates). A door with more would rattle
        { TieRow& r = tie({0, f.latch, f.pieces[2].row, f.bar, {0, 0, 1}, 1e-4, .015, 3e7, 7e3, 8.9e3}); r.open[0] = 1; r.rod[0] = .006; r.bush[0] = .012; }
        const Vec &size = part(d).size, &c = part(d).centre;
        for (const int y : {-1, 1}) for (const double z : {-.9, .8}) tie({2, d, tub, {c[0], c[1]+y*size[1]/2, c[2]+z*size[2]/2}, {s, 0, 0}, .004, .004, 70/.004, 1e30, 1e30}).lag[0] = 6e-3;
        const double open = book::geometry::HINGES[part(d).id][2].d(), k = std::cos(open), w = s*std::sin(std::fabs(open)); const Vec &p = f.box, &q = f.end, r = p-f.pins[0];
        const Vec wide = f.pins[0]*Vec{1, 0, 1}+Vec{r[0]*k-r[2]*w, p[1], r[2]*k+r[0]*w};      // where the box is when the door is wide open
        TieRow& o = tie({1, f.strap, f.pieces[3].row, p, {0, 1, 0}, 0., length(wide-q), 1e6, STRAP_YIELD, STRAP_BREAKS}); for (size_t i = 0; i < 3; i++) o.to[i] = q[i];
        o.rod[0] = .1; o.area[0] = STRAP; o.limit[0] = 45e6;
    }
    // A shaft in its bearings. Drawn they stand in each other, so this says where they meet: half the clearance across (.05 mm in the engine's bearings, .06 in those of the
    // cams), and along the shaft the end float. The part that is put on last is b. The rate is that of a steel journal on its thin shell (estimate).
    void bore(const std::string& b_, const std::string& a, const Vec& at, double d, double width, double room, double reach) { TieRow& r = tie({3, id(b_), id(a), at, {0, 0, 1}, room, reach, 1e8, 1e30, 1e30}); r.rod[0] = d/2; r.bush[0] = width; }      // neither shaft nor shell tears here
    void bores() {
        const auto mid = [&](const std::string& i) { return part(id(i)).pos; }; const Vec across{1, 1, 0}, along{0, 0, 1};
        for (int n = 1; n < 6; n++) {
            const std::string c = "main_cap."+to_s(n), s = "main_shell."+to_s(n); const Vec at = mid("crankshaft")*across+mid(c)*along;
            bore(c, "crankshaft", at, .060, .022, 2.5e-5, .02); bore("crankshaft", s+"u", at, .060, .022, 2.5e-5, .0006); bore(s+"l", "crankshaft", at, .060, .022, 2.5e-5, .0006);
        }
        for (const std::string e : {"f", "r"}) bore("crankshaft", "thrust_washer."+e, mid("thrust_washer."+e), .060, .0023, .002, 1.5e-4);
        for (const std::string e : {"f", "r"}) bore("thrust_washer."+e, "block", mid("thrust_washer."+e), .086, .0023, 2e-4, 5e-5);          // each lies in a recess of the block
        for (int n = 1; n < 9; n++) {
            const std::string k = to_s(n); const Vec shell = (mid("rod_shell."+k+"u")+mid("rod_shell."+k+"l"))/2;
            for (const std::string i : {"rod_cap.", "con_rod."}) bore(i+k, "crankshaft", shell, .050, .017, 2.5e-5, .0003);
        }
        for (const Part& p : t.parts) if (p.kind == "cam_cap_intake" || p.kind == "cam_cap_exhaust") { const std::string cam = "cam_"+p.kind.substr(8)+"."+p.id.substr(p.id.rfind('.')+1, 1); bore(p.id, cam, mid(cam)*across+p.pos*along, .026, .022, 3e-5, .0003); }
    }
    void rails() {
        for (const std::string s : {"l", "r"}) for (const double z : {-.55, .55}) tie({0, id("window."+s), id("door."+s), part(id("window."+s)).centre+Vec{0, 0, z}, {0, 1, 0}, 5e-4, .4, 2e5, 1.5e3, 3e3}).open[0] = 1;      // the glass of a door runs in a rubber channel at its front and rear edge, free to go up and down (estimates)
        const int belt = id("drive_belt"); tie({0, belt, id("block"), screw(part(belt).fasteners[0]).pos+Vec{-.045, -.04, 0}, {0, 0, 1}, 2e-5, .006, 5e7, 8e3, 1.3e4}).open[0] = 1;      // a pin that keeps a part from turning on its one bolt: 6 mm of steel in a bore (estimates)
        // A brake pad slides between two faces of its caliper, with .3 mm of room, away from the axle and towards it. Its pin keeps it from doing that; without the
        // pin the rim stops it on the outside and the bell of the disc on the inside, after 8 mm (estimates).
        for (const std::string s : {"inner", "outer"}) for (const std::string c : CORNERS) {
            const Part& p = part(id("pad_"+s+"."+c)); Vec v = p.centre-part(id("disc."+c)).centre; v[0] = 0;
            TieRow& r = tie({0, id(p.id), id("caliper."+c), p.centre, v/length(v), 3e-4, .008, 5e7, 2e4, 4e4}); r.rod[0] = .02; r.bush[0] = .04;
        }
        bores();
    }
    void ropes() {                                                     // one for each nut that holds one
        for (int i = 0; i < int(t.parts.size()); i++) for (const Cord& c : cords()) if (c.kinds.count(part(i).kind)) {
            std::vector<double> by; if (const auto n = NUTS.find(part(i).id); n != NUTS.end()) { for (const int f : part(i).fasteners) if (n->second.count(screw(f).name)) by.push_back(1+f); } else by.push_back(0);
            for (const double f : by) { TieRow& r = tie({1, i, h.under[size_t(i)], part(i).centre, {0, 1, 0}, 0., c.reach, 2e4, 1e30, c.holds}); for (size_t k = 0; k < 3; k++) r.to[k] = part(i).centre[k]; r.by[0] = f; }
        }
    }
    void push(int piece, int screw_, int signal, const Vec& force, const Vec& moment = {}, int air = 0) {
        PushRow r{}; r.piece[0] = piece; r.screw[0] = screw_; r.signal[0] = signal; r.air[0] = air; for (size_t i = 0; i < 3; i++) { r.force[i] = force[i]; r.moment[i] = moment[i]; } h.pushes.push_back(r);
    }
    void between(int i, int host, int signal, const Vec& force, const Vec& moment = {}) {       // a load inside the machine: what it does to a part, its host feels the other way round
        push(i, -1, signal, force, moment); const Vec f = -1.*force; push(host, -1, signal, f, cross(part(i).centre-part(host).centre, f)-moment);
    }
    void loads() {
        const Vec x{1, 0, 0}, y{0, 1, 0}, z{0, 0, 1};
        for (int i = 0; i < int(t.parts.size()); i++) {
            const std::string &k = part(i).kind, &p = part(i).id; const Vec a = part(i).fasteners.empty() ? Vec{} : screw(part(i).fasteners[0]).axis;
            if (k == "clutch") { push(i, -1, S_torque, {}, z); between(i, id("flywheel"), S_clutch, a); }          // its cover holds the diaphragm spring
            else if (k == "crank_pulley") push(i, -1, S_running, {}, 20*z);                                         // belt and twist of the nose (estimate)
            else if (k == "cam_sprocket_intake" || k == "cam_sprocket_exhaust") push(i, -1, S_running, {}, 25*z);   // valve springs to and fro (estimate)
            else if (k == "cam_cap_intake" || k == "cam_cap_exhaust") push(i, -1, S_running, 1500*a);               // valve springs of one cylinder at full lift (estimate)
            else if (k == "main_cap") { push(i, -1, S_saddle, 2.42e-3*a); push(i, -1, S_lean, 2.2e-3*x); push(i, -1, S_slide, .27*a*double(p == "main_cap.3")); }          // what engine_bearing() says of these bearings, see test_caps; the middle one has the next pistons stop together
            else if (k == "rod_cap") between(i, id("con_rod."+part(i).place), S_slide, 1.82*a);                     // piston, rod and their second order as they stop at the top
            else if (k == "plug") push(i, -1, S_fire, 1.3e-4*a);
            else if (k == "injector") push(i, -1, S_fire, 5e-5*a);
            else if (k == "chain_tensioner" || k == "chain_guide") push(i, -1, S_running, 300*x);                   // half the swing of the chain pull (estimate)
            else if (k == "alternator" || k == "drive_belt" || k == "climate_compressor") push(i, -1, S_running, 250*x);          // swing of the belt pull (estimate)
            else if (k == "shift_forks" || k == "shifter") between(i, id("gear_case"), S_shift, 1500*z);            // each change of gear (estimate)
            else if (k == "pedal_box") push(i, -1, S_pedal, z);
            else if (k == "master_front" || k == "master_rear") push(i, -1, S_line+circuit(k.substr(7)), 3.3e-4*a);
            else if (k == "steering_column") push(i, -1, S_running, 100*x);
            else if (k == "gear_case") { push(i, -1, S_torque, {}, z); push(i, -1, S_axle, {}, -1.*x); }            // shafts and gears turn against their housing
            else if (k == "crown_wheel") between(i, id("diff"), S_axle, {}, x);
            else if (k == "diff_carrier") between(i, id("gear_case"), S_axle, .25/.09*a);                           // a quarter of the tooth load at a radius of 90 mm pushes sideways (estimate)
            if (const auto q = PORTS.find(k); q != PORTS.end()) push(i, -1, q->second.first, q->second.second*a);
        }
        for (int n = 0; n < 2; n++) { const std::string s(1, "lr"[n]); between(id("head."+s), id("block"), S_lid+n, screw(part(id("head_bolts."+s)).fasteners[0]).axis); }          // the gas lifts the head and presses as hard on the pistons
        static const int fluids[] = {S_oil, S_crankcase, S_water, S_fuel, S_line, S_line+1, S_line+2, S_line+3, S_crankcase};
        for (const Row& r : h.rows) if (r.sealed) for (const int f : r.ids) push(-1, f, fluids[r.seal.fluid], screw(f).axis*r.seal.area/double(r.ids.size()));
        for (int n = 0; n < 2; n++) { int k = 0; for (const Vec& e : {x, y, z}) push(h.fittings[size_t(n)].door, -1, S_blow+3*n+k++, e, {}, 1); }
    }
    void shape(int piece, int kind, const Vec& at, const Vec& half, const Mat& turn = ONE, int metal = 0) {
        ShapeRow r{}; r.piece[0] = piece; r.kind[0] = kind; for (int i = 0; i < 3; i++) { r.at[i] = at[size_t(i)]; r.half[i] = half[size_t(i)]; for (int j = 0; j < 3; j++) r.turn[3*i+j] = turn.m[i][j]; } r.metal[0] = metal; h.shapes.push_back(r);
    }
    void box_shape(int i) { const Vec s = part(i).size/2; shape(i, 0, part(i).centre, {std::max(s[0], 1e-3), std::max(s[1], 1e-3), std::max(s[2], 1e-3)}); }
    // The boxes of a door with the opening through which the arm of its strap goes: the arm stands on the pillar between the panels of the door, which goes past it when it falls out.
    std::vector<std::array<double, 6>> opened(int i, std::vector<std::array<double, 6>> boxes) const {
        for (const Fitting& f : h.fittings) {
            if (f.door != i) continue;
            const FittingPiece& arm = f.pieces[3]; const Vec c = mean(arm.screws)-.0064*screw(arm.screws[0]).axis, more{.05, .05, .05}, low = c-arm.half-more, high = c+arm.half+more; std::vector<std::array<double, 6>> out;          // room for a door that sinks and leans
            for (const auto& b_ : boxes) {
                const Vec m{b_[0], b_[1], b_[2]}, s{b_[3], b_[4], b_[5]}; Vec a = m-s, e = m+s;
                if (a[1] >= high[1] || a[2] >= high[2] || e[1] <= low[1] || e[2] <= low[2] || (a[0]-c[0])*f.side > 0) { out.push_back(b_); continue; }          // beside it, or outside of it
                for (const size_t k : {size_t(2), size_t(1)}) {
                    for (const auto& [from, to] : {std::pair(a[k], low[k]), std::pair(high[k], e[k])}) if (to-from > .01) { Vec p = a, q = e; p[k] = from; q[k] = to; const Vec u = (p+q)/2, w = (q-p)/2; out.push_back({u[0], u[1], u[2], w[0], w[1], w[2]}); }
                    a[k] = std::max(a[k], low[k]); e[k] = std::min(e[k], high[k]);
                }
            }
            return out;
        }
        return boxes;
    }
    void shapes() {
        constexpr size_t FEW = 6;                                      // pieces of a catalogue part that count, the largest first
        const Json meshed = Json::parse(must_read(folders().game/"parts/collision.json")); int n = 0;
        for (const int i : metal_parts()) { const Vec s = part(i).size/2; shape(i, 3, part(i).centre, {std::max(s[0], 1e-3), std::max(s[1], 1e-3), std::max(s[2], 1e-3)}, ONE, n++); }          // what the model shows touches others as it is drawn, not as the boxes round it
        for (int i = 0; i < int(t.parts.size()); i++) {
            const Part& p = part(i);
            if (const Json* m = meshed.find(p.id)) {
                std::vector<std::array<double, 6>> boxes; for (const Json& r : m->list_()) { const auto v = r.numbers(); boxes.push_back({v[0], v[1], v[2], v[3], v[4], v[5]}); }
                for (const auto& r : opened(i, boxes)) shape(i, 0, {r[0], r[1], r[2]}, {r[3], r[4], r[5]});
                continue;
            }
            struct Found { double volume; int kind; Vec at, half; Mat turn; }; std::vector<Found> found; const Mat turn = rotation(p.rot);
            if (!p.drawn) for (const Piece& q : pieces(b.parts[p.id]["mesh"])) {
                const Solid& f = q.solid;
                if (f.is == Solid::Cylinder) {
                    const Vec y = q.axis*f.along; Vec x = cross(y, std::fabs(y[0]) < .8 ? Vec{1, 0, 0} : Vec{0, 0, 1}); x = x/length(x); const Vec z = cross(x, y);
                    found.push_back({f.r*f.r*f.l*PI, 1, q.axis*f.at+q.at, {f.r, f.l/2, f.r}, {{{x[0], x[1], x[2]}, {y[0], y[1], y[2]}, {z[0], z[1], z[2]}}}});
                } else if (f.is == Solid::Box) found.push_back({8*(f.half[0]*f.half[1]*f.half[2]), 0, q.axis*f.at+q.at, {std::max(f.half[0], 5e-4), std::max(f.half[1], 5e-4), std::max(f.half[2], 5e-4)}, turned(q.axis*f.turn)});
            }
            std::stable_sort(found.begin(), found.end(), [](const Found& a, const Found& c) { return a.volume > c.volume; });
            for (size_t k = 0; k < std::min(FEW, found.size()); k++) shape(i, found[k].kind, turn*found[k].at+p.pos, found[k].half, found[k].turn*turned(turn));
            if (found.empty()) box_shape(i);
        }
        for (const Fitting& f : h.fittings) for (const FittingPiece& q : f.pieces) shape(q.row, 0, mean(q.screws)-.0064*screw(q.screws[0]).axis, q.half);
        for (const auto& [i, names] : inside()) {
            Vec low{1e9, 1e9, 1e9}, high{-1e9, -1e9, -1e9}; const auto take = [&](const Part& p) { for (size_t k = 0; k < 3; k++) { low[k] = std::min(low[k], p.centre[k]-p.size[k]/2); high[k] = std::max(high[k], p.centre[k]+p.size[k]/2); } };
            for (const Part& p : t.parts) if (belongs(p, names)) take(p);
            if (i != "tub") take(part(id(i)));
            const Vec more{.01, .01, .01}; low = low-more; high = high+more; shape(id(i), 2, (low+high)/2, (high-low)/2);
        }
    }
    void screw_rows() {                                                // the part of hold_screw.def that never changes
        std::map<int, int> borne; for (const Fitting& f : h.fittings) for (const FittingPiece& q : f.pieces) for (const int i : q.screws) borne[i] = q.row;
        for (int i = 0; i < int(t.screws.size()); i++) {
            const Screw& s = screw(i); const Part& p = part(s.part); const double d = s.diameter, lock = LOCKED.at(s.lock)*power(d/8, s.lock == "nyloc" ? 2 : 3);
            int into = s.part == s.onto, fit = borne.count(i) ? borne.at(i) : s.part; const auto [band, wide] = lower(s.name).find("clamp") != std::string::npos ? value(ROUND, p.kind, std::pair(1., 0.)) : std::pair(1., 0.);
            if (p.kind == "tyre") { into = 1; fit = s.onto; }          // the nut on a valve stem holds the valve in the rim, not the tyre
            ScrewRow r{}; r.part[0] = fit; r.host[0] = s.onto; r.joint[0] = s.joint; r.row[0] = s.row; for (size_t k = 0; k < 3; k++) { r.at[k] = s.pos[k]; r.axis[k] = s.axis[k]; }
            r.diameter[0] = d*1e-3; r.pitch[0] = s.pitch*1e-3; r.area[0] = book::threads::stress_area(d, s.pitch).d(); r.modulus[0] = book::threads::GRADES[s.grade][2].d()*1e9;
            r.under[0] = value(UNDER, PAINTED.count(p.kind) ? std::string("alloy") : finish(b.parts[p.id]["mesh"]), 110e9); r.length[0] = s.length*1e-3; r.rate[0] = s.per_turn/(s.pitch*1e-3); r.yield[0] = s.yield; r.ultimate[0] = s.ultimate; r.endurance[0] = book::threads::endurance(d, s.grade).d();
            r.room[0] = s.room; r.seat[0] = s.turns; r.friction[0] = book::threads::FRICTION.d(); r.hole[0] = into ? 0. : CENTRED.count(p.kind) ? FIT : (HOLE.count(int(d)) ? HOLE.at(int(d)) : .5e-3); r.lock[0] = lock; r.flatten[0] = FLATTEN; r.band[0] = band; r.ring[0] = BALLS.count(s.name) ? BALL : wide;
            r.stick[0] = value(SHIM, p.kind, DRY); r.want[0] = s.clamp; r.keeps[0] = s.lock == "nyloc" ? KEEPS_NYLOC : BREAKS; r.gives[0] = gasket(p.kind); r.fades[0] = FADES; r.good[0] = r.done[0] = r.locked[0] = r.rub[0] = r.thread[0] = 1.; h.screws.push_back(r);
            const double helix = s.pitch/TAU; h.lead.push_back(helix); h.rub.push_back(book::threads::torque_constants(d, s.pitch, 1.)[0].d()*1e3-helix);
        }
    }
    void tight_rows() {
        for (int i = 0; i < int(t.screws.size()); i++) {
            const Screw& s = screw(i); if (s.joint >= 0 && !h.idle[size_t(s.joint)]) continue;
            Row* r = nullptr; for (Row& x : h.rows) if (x.part == s.part && x.onto == s.onto && x.name == s.stem) r = &x;
            if (!r) { h.rows.push_back({s.part, s.onto, s.stem, {}}); r = &h.rows.back(); r->sealed = seal_of(t, s, r->seal); }
            r->ids.push_back(i);
        }
        for (Row& r : h.rows) { Sum all; for (const int i : r.ids) all.add(screw(i).clamp); r.slack = .5*all.value(); }
        h.row_of.resize(t.screws.size()); for (const Row& r : h.rows) for (const int i : r.ids) h.row_of[size_t(i)] = r.ids;
        for (const int j : t.joint_order) for (const int c : t.joined[size_t(j)]) for (const int i : t.clusters[size_t(c)].ids) h.row_of[size_t(i)] = t.clusters[size_t(c)].ids;
    }
    void piece_rows() {
        // Without these the surface is gone that the engine reports under this number (parts/air.py): the rest only belongs to it.
        static const std::map<std::string, int> PANEL{{"splitter", 1}, {"canard_lower.l", 2}, {"canard_upper.l", 2}, {"canard_lower.r", 3}, {"canard_upper.r", 3}, {"vents", 4}, {"floor", 5}, {"diffuser", 6}, {"wing", 7}, {"gurney", 8}, {"skirt.l", 9}, {"skirt.r", 10}, {"front_clam", 11}, {"rear_clam", 12}, {"door.l", 13}, {"door.r", 14}, {"mirror.l", 15}, {"mirror.r", 15}};
        const auto away = [](const Vec& e) { return e/std::max(1e-9, length(e)); }; const auto put = [](double* to, const Vec& v) { std::copy(v.begin(), v.end(), to); };
        for (int i = 0; i < int(t.parts.size()); i++) {
            const Part& p = part(i); PieceRow r{}; put(r.leaves, away(p.explode)); put(r.centre, p.centre); r.base[0] = h.base[size_t(i)]; r.lies[0] = h.under[size_t(i)]; r.fixed[0] = h.fixed[size_t(i)] || ROOT.count(p.id); r.fits[0] = FITS.count(p.kind); r.panel[0] = value(PANEL, p.id, 0);
            for (const auto& [house, names] : inside()) if (house != p.id && belongs(p, names)) { r.within[0] = 1+id(house); break; }
            h.pieces.push_back(r); const Vec q = p.size*p.size/12; const double all = q[0]+q[1]+q[2]; h.sides.push_back({all-q[0], all-q[1], all-q[2]});
        }
        for (const Fitting& f : h.fittings) for (const FittingPiece& q : f.pieces) { PieceRow r{}; put(r.leaves, away(part(f.door).explode)); put(r.centre, mean(q.screws)); r.mass[0] = q.mass; put(r.inertia, {2e-4, 2e-4, 2e-4}); r.lies[0] = id("tub"); h.pieces.push_back(r); }
    }
    Holding make() {
        for (const std::string& j : t.joints) h.idle.push_back(char(IDLE.count(j.substr(0, j.find('.')))));
        fitting(h.fittings[0], "l", 1); fitting(h.fittings[1], "r", -1);
        for (const Part& p : t.parts) h.names.push_back(p.id);
        h.owner.resize(t.parts.size()); std::iota(h.owner.begin(), h.owner.end(), 0);
        for (Fitting& f : h.fittings) for (FittingPiece& q : f.pieces) { q.row = int(h.names.size()); h.names.push_back(q.name); h.owner.push_back(id(q.name.substr(0, q.name.find(':')))); }
        for (int i = 0; i < int(t.parts.size()); i++) { h.under.push_back(under(i)); h.base.push_back(base(i)); h.fixed.push_back(driven(i)); for (const int n : part(i).needs) h.stack.emplace_back(i, n); }
        tight_rows(); piece_rows(); screw_rows(); loads(); shapes(); for (const Fitting& f : h.fittings) ties(f); rails(); ropes();
        const auto passages = [](int n, double d, double* out) { out[0] = n*PI/4*d*d; out[1] = n*PI*d; }; passages(12, .010, h.lid_water); passages(1, .006, h.lid_oil);      // what crosses the joint of a cylinder head, m2 and m of edge: twelve holes of 10 mm for the coolant, one of 6 mm for the oil that goes up to the cams (estimates)
        for (int a = 0; a < int(t.knobs.size()); a++) {
            const Knob& k = t.knobs[size_t(a)]; if (k.id.compare(0, 11, "cam_timing_") == 0) h.timing.push_back(a);
            if (k.lock >= 0 && k.kind == "thread") { h.knobs.push_back(a); h.knob_joint.push_back(k.id.compare(0, 6, "perch.") == 0 ? t.joint.at("coil_top."+to_s(corner_of(k.id))) : screw(k.lock).joint); }
        }
        for (const std::string c : {"intake", "exhaust"}) for (const char s : {'l', 'r'}) for (int i = 0; i < int(t.parts.size()); i++) if (part(i).kind == "cam_cap_"+c && part(i).place.find(s) != std::string::npos) h.caps[{c, s}].push_back(i);
        return std::move(h);
    }
};
Json model() { const std::string glb = must_read(folders().game/"race/assets/car.glb"); const auto* p = reinterpret_cast<const unsigned char*>(glb.data()); return Json::parse(std::string_view(glb).substr(20, size_t(p[12]|p[13]<<8|p[14]<<16|p[15]<<24))); }
}
bool hose(const std::string& kind) { return kind == "coolant_pipes"; }
double gasket(const std::string& kind) { return kind == "head_bolts" ? GASKET : 0.; }
double cargo(const std::string& i) { return i == "fuel_tank" ? 29. : i == "driver_seat" ? 75. : i == "sump" ? 7. : i == "gear_case" ? 20. : 0.; }
double bears(const std::string& k) { return k == "gear" ? .1 : k == "pad_inner" || k == "pad_outer" || k == "loom" ? .2 : 1.; }      // the rest hangs on splines, guides, clips and cable ties, which stay (estimates)
int corner_of(const std::string& name) { const std::string e = name.substr(name.rfind('.')+1); for (int c = 0; c < 4; c++) if (e == CORNERS[c]) return c; throw std::invalid_argument("no corner: "+name); }
double scatter(const std::string& seed, const std::string& i) {
    const std::string h = hash::blake2b(seed+":"+i, 16); const double a = double(hash::big<uint64_t>(h.data()))/18446744073709551616., b = double(hash::big<uint64_t>(h.data()+8))/18446744073709551616.;
    return 1+std::max(-WIDEST, std::min(WIDEST, SCATTER*std::sqrt(-2*std::log(std::max(a, 1e-12)))*std::cos(TAU*b)));
}
std::vector<int> metal_parts() {
    static const std::vector<int> seen = [] {
        std::set<std::string> shown; const Json m = model(); for (const Json& x : m.at("nodes").list_()) if (x.find("mesh")) if (const Json* e = x.find("extras")) if (const Json* p = e->find("part")) shown.insert(p->str());
        std::vector<int> out; const Tables& t = tables(); for (size_t i = 0; i < t.parts.size(); i++) if (shown.count(t.parts[i].id)) out.push_back(int(i)); return out;
    }(); return seen;
}
const Holding& holding() { static const Holding h = [] { Holding x = Maker().make(); for (size_t i = 0; i < x.names.size(); i++) x.row.add(x.names[i], int(i)); return x; }(); return h; }
}
