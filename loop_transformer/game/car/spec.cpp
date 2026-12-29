// Works out every field of engine/spec.def from the parts that are fitted, their data, and how the adjusters and screws stand.
#include "air.hpp"
#include "assembly.hpp"
#include "../base/num.hpp"
#include "book/geometry.hpp"
#include "book/materials.hpp"
#include "book/shells.hpp"
#include "engine_sizes.hpp"
#include "frame.hpp"
#include "masses.hpp"
#include "paint.hpp"
#include <algorithm>
#include <cmath>

namespace game::car {
// What is kept from one spec to the next while the car drives.
namespace {
constexpr double LOAD_SENS = .16;                                      // how fast the friction of a tyre falls with its load, as a power. Published: .16 for a fitted 205/60 R 15 (pDy1 1.028, pDy2 -.168), .18 for the example in Milliken, Race Car Vehicle Dynamics (1.10 at 4 kN, .97 at 8 kN)
constexpr double HELD = .02;                                           // share of its clamp with which a seal holds the weight of the fluid over it
constexpr double GAS = .09;                                            // share of its clamp below which the firing pressure lifts a plug or an injector off its seat, see slack.cpp
constexpr double PORT[2] = {.036, .09};                                // m, bore and length of an exhaust port
constexpr double OCTANE = 98.;                                         // of the fuel
constexpr double COIL = 30e3;                                          // V that a racing coil gives
constexpr double INJECTOR = .0053, PUMP_FUEL = .0424;                  // kg/s of petrol that one standard injector, and both pumps, give at 3 bar
constexpr double FAN = .45;                                            // m^3/s through the radiator at rest (estimate)
// Cores: W/K of the air side at 10 kg/(m^2 s), face in m^2, W/K of the inner side at 1 kg/s. Louvred fins of 1300 m^2 in a m^3 with a fin efficiency of .9 and 230 W/(m^2 K), which
// Chang and Wang's correlation (Int. J. Heat Mass Transfer 40, 1997) gives for 1.4 mm louvres at this flow. Both intercoolers together, half of each for the air outside and half for the charge.
constexpr double CORE_RADIATOR[3] = {2930., .198, 5800.}, CORE_SIDE[3] = {1680., .125, 3300.}, CORE_OIL[3] = {710., .044, 1300.}, CORE_CHARGE[3] = {2100., .156, 5500.}, CORE_HEAT = 9400.;
constexpr double DAMPER_V[8] = {0., .025, .05, .10, .20, .40, .80, 1.60}, PAD_TEMP[5] = {20., 200., 400., 600., 800.};
constexpr double SPRING_FREE[2] = {.200, .205};                        // free length, m
constexpr double PERCH[2] = {.026890, .026763};                        // spring compression at design height with the perch at zero; set by calibrate()
constexpr double CABLE = 1.72e-8*5.2/50e-6;                            // ohm: copper, 5.2 m from the battery to the starter motor and back, 50 mm^2
constexpr const char* FIRING[] = {"crankshaft", "flywheel", "clutch", "crank_pulley", "timing_chain", "oil_pump", "sump", "head.l", "head.r", "intake_manifold", "plenum", "throttle_body", "fuel_pump", "fuel_regulator", "loom", "diff", "crown_wheel", "diff_plates", "diff_carrier", "input_shaft", "output_shaft", "shift_forks", "shifter",
    "cam_intake.l", "cam_exhaust.l", "cam_intake.r", "cam_exhaust.r", "drive_shaft.l", "drive_shaft.r"};
bool wing(const std::string& i) { return i == "wing" || i == "gurney" || i == "endplate.l" || i == "endplate.r"; }
bool post(const std::string& i) { return i.rfind("wing_post", 0) == 0; }
double mix(double a, double b, double t) { return a+(b-a)*t; }
const char SIDES[2] = {'l', 'r'};
struct Cables { std::vector<int> terminals; int starts = -1, charges = -1; };
const Cables& cables() {                                               // the two poles of the battery, and the nuts on the starter and on the alternator
    static const Cables c = [] { Cables o; const Tables& t = tables(); for (size_t i = 0; i < t.screws.size(); i++) { const Screw& s = t.screws[i]; if (t.parts[size_t(s.part)].id == "battery" && s.name.find("terminal") != std::string::npos) o.terminals.push_back(int(i)); if (o.starts < 0 && s.name == "Starter cable nut") o.starts = int(i); if (o.charges < 0 && s.name == "Charge cable nut") o.charges = int(i); } return o; }(); return c;
}
struct Without {                                                       // inside this, what has died counts as missing
    Assembly& a; std::vector<int> off;
    explicit Without(Assembly& car) : a(car), off(car.dead()) { for (const int i : off) a.on[size_t(i)] = 0; }
    ~Without() { for (const int i : off) a.on[size_t(i)] = 1; }
    Without(const Without&) = delete;
};
struct Run { bool fires = false; CylinderOut out{}; double sound = 0.; };          // one cylinder, and which share of it a loose head or plug leaves
class Builder {
    Assembly& a; Spec o{}; double oil = 0., water = 0., gear_oil = 0., boost = 0., mixture = 1.; BreathOut full{};
    bool on(const std::string& i) const { return a.has(i); }
    double v(const std::string& k) const { return a.knob(k); }
    double whole(const std::string& i) const { return 1-a.hurt(i); }   // share of a part that damage has left
    double aged(int i, const char* k, double x) const { return a.worn[size_t(i)] != 0. ? a.faded(i, k, x) : x; }
    double must(const std::string& p, const char* k) const { const int i = a.id(p); return aged(i, k, a.now(i)[k]); }          // a property of the version of a part that is fitted
    double q(const std::string& p, const char* k, double off = 0.) const { const int i = a.id(p); return a.on[size_t(i)] ? aged(i, k, a.now(i).get(k, off)) : off; }          // or `off` when the part is missing or this version has no such property
    double mass(const std::string& i) const { return mass(a.id(i)); }
    double mass(int i) const {
        if (!a.on[size_t(i)]) return 0.;
        const Part& p = a.part(i); if (p.kind == "piston" || p.kind == "con_rod") return a.grams(p.kind == "con_rod", std::stoi(p.place))*1e-3;          // their own mass counts
        const double m = a.version(i).mass+paint::extra(p.id, a.paint); return p.kind == "tyre" ? m*size(p.corner) : m;          // a wider tyre of the same make has that much more tread and belt
    }
    double size(int c) const { const double w = book::shells::STANDARD_TYRE[c < 2 ? "f" : "r"].d(); return must_or(std::string("rim.")+CORNERS[c], "tyre", w)/w; }          // width of the tyre over that of the standard one: tyres come in the size that the rim takes
    double must_or(const std::string& p, const char* k, double off) const { return q(p, k, off); }
    Vec place(int i) const {                                           // mass centre of a part with what its adjusters did
        const Part& p = a.part(i); const Vec& c = p.centre; if (!wing(p.id) && !post(p.id)) return c;
        return {c[0], c[1]+v("wing_height")*(wing(p.id) ? 1e-3 : 5e-4), c[2]+v("wing_setback")*1e-3};
    }
    void fluids() {
        oil = .87*a.oil_litres(); const bool cooled = on("radiator") && on("side_radiator.l") && on("side_radiator.r");
        water = cooled ? v("coolant")*1.05*a.tight("water")*a.sealed("water")*std::max(0., 1-3*std::max({a.hurt("radiator"), a.hurt("side_radiator.l"), a.hurt("side_radiator.r")})) : 0.;
        gear_oil = on("gear_case") ? v("gear_oil")*.88*a.tight("gear_oil")*std::max(0., 1-3*a.hurt("gear_case")) : 0.;          // a cracked case leaks
    }
    void masses() {
        fluids(); if (a.same_film && a.kept_masses) { o = *a.kept_masses; return; }          // the engine takes new masses at a stop, not while the car drives
        std::vector<Weight> rows; const auto put = [&](int body, double m, const Spread& s, const Vec& by = {}) { rows.push_back({body, m, s, by}); };
        for (int i = 0; i < int(a.t.parts.size()); i++) {
            const Part& p = a.part(i); if (!a.on[size_t(i)] || p.body < 0) continue;          // the engine hangs half a link on each of its ends
            Vec by{}; if (p.id == "battery") by[2] = v("battery_place")*1e-3; else if (p.id == "driver_seat") by[2] = v("seat_slide")*1e-3; else if (wing(p.id) || post(p.id)) by = place(i)-p.centre;
            // With all its screws out a part lies loose, and has slid back and down a little (the distance is an estimate).
            if (p.body == Chassis && !p.mounts.empty() && !a.any_holds(p.mounts)) by = by-Vec{0, .02, .04};
            const double m = mass(i), share = on_engine(i); const Spread& s = spread(i, a.variant[size_t(i)]); put(p.body, m, s, by); if (share != 0.) put(Motor, m*share, s, by);
        }
        const std::pair<const char*, double> wet[] = {{"oil", oil}, {"water", water}, {"gear_oil", gear_oil}, {"brake_fluid", (v("brake_fluid_front")+v("brake_fluid_rear"))*1.05e-3}};
        for (const auto& [f, m] : wet) { const auto l = filled(f); for (const Filled& x : l) put(Chassis, m*x.share, fluid(x.part)); }
        for (const auto& [f, m] : wet) { const auto l = filled(f); for (const Filled& x : l) put(Motor, m*x.share*on_engine(x.part), fluid(x.part)); }
        for (int k = 0; k < 4; k++) { const std::string c = CORNERS[k]; const int rim = a.id("rim."+c); if (a.on[size_t(rim)]) put(Wheel+k, v("balance."+c)*1e-3, spread(rim, a.variant[size_t(rim)])); }
        const auto body_ = weigh(rows); const auto copy = [](const auto& from, double* to) { std::copy(from.begin(), from.end(), to); }; const Heavy& all = body_[Chassis]; o.mass[0] = all.mass; copy(all.at, o.com); copy(all.inertia, o.inertia);
        const Vec at = a.part(a.id("driver_seat")).pos, seat{at[0]+0, at[1]+0, at[2]+v("seat_slide")*1e-3}; const Heavy& man = driver(); o.driver_mass[0] = man.mass; copy(man.at+seat, o.driver_pos); copy(man.inertia, o.driver_inertia);
        const Part& tank = a.part(a.id("fuel_tank")); const double litres = std::min(v("fuel"), q("fuel_tank", "size")); o.fuel[0] = litres*.745; copy(Vec{tank.centre[0], tank.centre[1]-tank.size[1]/2, tank.centre[2]}, o.tank_pos); copy(tank.size, o.tank_size);
        const Shape& b = body(); double* h = o.hull; h[0] = -b.half_body; h[1] = b.floor; h[2] = b.tail+.30*a.hurt("crash_rear"); h[3] = b.half_body; h[4] = b.roof; h[5] = b.nose-.30*a.hurt("crash_front");          // a folded crash box leaves the car shorter
        o.torsion[0] = q("tub", "torsion", 1e5)*(1-.7*a.hurt("tub"))*(1-.25*a.hurt("subframe_front")-.25*a.hurt("subframe_rear")-.15*a.hurt("roof"))*(.5+.25*a.joint(joint::subframe)[0]+.25*a.joint(joint::subframe+1)[0]);
        h[0] += -1*std::max(q("arch.fr", "wide"), q("arch.rr", "wide")); h[3] += 1*std::max(q("arch.fl", "wide"), q("arch.rl", "wide"));
        for (size_t i = 0; i < b.outline.size(); i++) { const auto [x, z] = b.outline[i]; o.outline[2*i] = x*std::min(h[3], -h[0])/b.half_body; o.outline[2*i+1] = z*(z > 0 ? h[5]/b.nose : h[2]/b.tail); }
        for (size_t k = 0; k < 4; k++) {
            Heavy u = body_[Upright+k]; if (u.mass == 0.) u = {1., {(b.half_track[k/2]-.08)*(k%2 ? -1 : 1), b.wheel_y, b.axle*(k < 2 ? 1 : -1)}, {.0083, .0017, .0083, 0, 0, 0}};          // the engine needs something there
            o.upright_mass[k] = u.mass; copy(u.at, o.upright_com+3*k); std::copy_n(u.inertia.begin(), 3, o.upright_inertia+3*k); for (size_t l = 0; l < 5; l++) o.link_mass[5*k+l] = std::max(.05, mass(std::string(LINKS[l])+"."+CORNERS[k]));
            const Heavy& w = body_[Wheel+k]; o.wheel_mass[k] = std::max(w.mass, .5); o.wheel_spin_inertia[k] = std::max(w.inertia[0], .005); o.wheel_diam_inertia[k] = std::max((w.inertia[1]+w.inertia[2])/2, .005);
        }
        const Heavy& e = body_[Motor]; o.engine_mass[0] = e.mass != 0. ? e.mass : 1.; copy(e.mass != 0. ? e.at : Vec{0, .3, -1}, o.engine_pos); copy(e.inertia, o.engine_inertia); a.kept_masses = std::make_shared<const Spec>(o);
    }
    void suspension() {
        std::copy(std::begin(DAMPER_V), std::end(DAMPER_V), o.damper_v);
        for (size_t k = 0; k < 4; k++) {
            const std::string c = CORNERS[k]; const size_t axle = k/2; const Hard& g = hard(int(k)); auto inner = g.inner, outer = g.outer; Vec top = g.top; const double s = k%2 ? -1 : 1; std::array<double, 5> design; for (size_t i = 0; i < 5; i++) design[i] = dist(inner[i].data(), outer[i].data());
            const double out = (v("shim_upper_in."+c)-4)*1e-3; inner[2][0] += s*out; inner[3][0] += s*out; inner[2][1] += v("shim_upper_front_height."+c)*1e-3; inner[3][1] += v("shim_upper_rear_height."+c)*1e-3;
            inner[0][1] += v("shim_lower_height."+c)*1e-3; inner[1][1] += v("shim_lower_height."+c)*1e-3; inner[4][1] += v("shim_tie_height."+c)*1e-3; outer[4][1] += v("spacer_tie_outer."+c)*1e-3;
            const Vec frame = a.moved(a.id(k < 2 ? "subframe_front" : "subframe_rear"), int(k)); top = top+frame;
            for (size_t i = 0; i < 5; i++) {
                const std::string p = std::string(LINKS[i])+"."+c; const int n = a.id(p); inner[i] = inner[i]+a.moved(a.id("pickup_"+p), int(k))+frame; const size_t at = 5*k+i; std::copy(inner[i].begin(), inner[i].end(), o.link_in+3*at); std::copy(outer[i].begin(), outer[i].end(), o.link_out+3*at);
                const double length = o.link_len[at] = design[i]+v("length_"+p)*2*1.25e-3;          // rod ends: M14x1.25 left and right hand, so each turn moves both
                const Harm* h = a.on[size_t(n)] && a.harm[size_t(n)] ? &*a.harm[size_t(n)] : nullptr; const Section t = section(int(i), a.version(n).id, h ? h->weak.value_or(1.) : 1.); double* tube = o.link_tube+4*at; tube[0] = t.radius; tube[1] = t.wall; tube[2] = t.young; tube[3] = t.yield;
                // What a bend took off the length. One that tore at its kink must read as torn in the engine too.
                const double torn = length*(1-std::cos(BREAK_ANGLE)), less = h ? std::fabs(h->length.value_or(0.)) : 0.; o.link_set[at] = h && h->open() && less > .9*torn ? torn*(1+1e-9) : std::min(less, .999*torn);
            }
            std::copy(g.wheel.begin(), g.wheel.end(), o.wheel_pos+3*k); const auto& bend = a.harm[size_t(a.id("upright."+c))]; o.wheel_camber[k] = radians(bend ? bend->camber.value_or(0.) : 0.); o.wheel_toe[k] = radians(bend ? bend->toe.value_or(0.) : 0.); o.wheel_offset[k] = v("spacer."+c)*1e-3;
            std::copy(top.begin(), top.end(), o.coil_top+3*k); std::copy(g.bottom.begin(), g.bottom.end(), o.coil_bottom+3*k); o.coil_bottom_link[k] = g.fraction;
            const std::string spring = "spring."+c, damper = "damper."+c, stop = "bump_stop."+c; const double rate = on(spring) ? book::materials::coil_rate(q(spring, "wire"), q(spring, "coil"), q(spring, "active")).d() : 0., length = dist(top.data(), g.bottom.data());
            o.spring_rate[k] = rate; o.spring_rise[k] = q(spring, "rise")*rate;          // N/m^2: force = k x + rise x^2
            o.spring_free[k] = SPRING_FREE[axle]-a.sagged(int(k)); o.spring_seat[k] = length-SPRING_FREE[axle]+PERCH[axle]+v("perch."+c)*1.5e-3;          // perch plate to damper top, with the fixed height of the lower spring seat added. The ring has a 1.5 mm pitch
            const double solid = rate != 0. ? (q(spring, "active")+1.5)*q(spring, "wire") : 0.; o.coil_min[k] = std::max(length-.078, length-o.spring_seat[k]-.14+solid); o.coil_max[k] = length+.060-v("droop."+c)*1e-3;
            o.stop_rate[k] = q(stop, "rate"); o.stop_gap[k] = o.stop_rate[k] != 0. ? .081-q(stop, "height")-v("packer."+c)*1e-3 : .08;
            // Shim stack: low-speed bleed up to the knee, then the blow-off slope. 24 clicks close the needle.
            const auto stack = [&](double* to, const char* kind, double slow, double fast) {
                const double sound = whole(damper), d = q(damper, kind)*sound, knee = q(damper, "knee")*1., cs = slow*d*(.55+.45*v(std::string(kind)+"_slow."+c)/12), cf = fast*d*(.60+.40*v(std::string(kind)+"_fast."+c)/12);          // a bent damper leaks
                for (size_t i = 0; i < 8; i++) to[8*k+i] = cs*std::min(DAMPER_V[i], knee)+cf*std::max(0., DAMPER_V[i]-knee);
            };
            stack(o.damper_bump, "bump", axle ? 12500 : 9500, axle ? 4700 : 3600); stack(o.damper_rebound, "rebound", axle ? 18500 : 14500, axle ? 8000 : 6200);
            o.damper_gas[k] = on(damper) ? v("damper_gas."+c)*1e5*PI*power(.009, 2)*(1-.6*a.age_of(damper)) : 0.;
        }
        for (size_t j = 0; j < 2; j++) {
            const std::string bar = j ? "arb_rear" : "arb_front"; if (!on(bar)) continue;
            const double twist = book::materials::torsion_rate(must(bar, "outer"), must(bar, "inner"), must(bar, "length")).d(); double soft = 0., arms[2]; bool held = true;
            for (size_t e = 0; e < 2; e++) {
                const std::string c = CORNERS[2*j+e], blade = "arb_blade."+c; if (!on(blade)) { held = false; continue; }
                arms[e] = must(blade, "arm")-.018*(v("arb_hole."+c)-2); soft += 1/book::materials::blade_rate(must(blade, "thick"), must(blade, "wide"), arms[e], v(blade)/8*PI/2).d();
            }
            const double rate = held ? 1/(arms[0]*arms[1]/twist+soft) : 0.;
            // Bar stiffness acts at the drop links on the lower arms. The spec wants the equal-work rate at the coilovers.
            const Hard& g = hard(int(2*j)); const double ratio = (body().arb_link-g.inner[0][0])/(g.outer[0][0]-g.inner[0][0])/(g.fraction*(g.top[1]-g.bottom[1])/dist(g.top.data(), g.bottom.data()));
            o.arb_rate[j] = rate*power(ratio, 2); o.arb_preload[j] = (v(std::string("arb_link.")+CORNERS[2*j])-v(std::string("arb_link.")+CORNERS[2*j+1]))*2*1.25e-3/ratio;          // each turn moves a left and a right handed M8 thread
        }
        const double pinion = q("rack", "travel", .0085)/.0085; o.rack_per_rad[0] = -.1185*pinion;          // rack travel to the left per radian of right steer; the arms point forward, so it is negative
        o.rack_max[0] = .080+(a.now("rack").has("reach") ? must("rack", "reach") : 0.)-v("rack_stop")*1e-3; o.rack_offset[0] = v("rack_centre")*1e-3+.012*a.hurt("rack"); o.rack_rate[0] = .1185*pinion*mix(.35, q("power_steering", "rate", .35), a.firm("assist"));
        o.steer_ratio[0] = 12.; o.steer_assist[0] = q("power_steering", "assist")*a.firm("assist"); o.steer_stiffness[0] = 1.6e6*(.3+.7*a.firm("column"));
    }
    void tyres() {
        for (size_t k = 0; k < 4; k++) {
            const std::string c = CORNERS[k], t = "tyre."+c, r = "rim."+c; const bool front = k < 2; const int tyre = a.id(t); const auto& h = a.harm[size_t(a.id(r))]; const double base = front ? .3560 : .3570, rim = q(r, "width", .2); double* mark = o.tyre_flat_marks+48*k;
            struct Tyre { double radius, width, mu, load_sens, cornering, longways, pressure, carcass_rate, temp_best, temp_width, temp, wear_rate, tread, gas_mass, balance, burst, used, rib, voids, seal; } x{base, rim, 1.2, 0., 20., 20., 0., 4e5, 20., 60., 20., 0., .005, .02, .02, 1., 0., 0., 0., 0.};          // nothing on the rim: the same as a burst tyre
            if (on(t)) {
                const double size_ = size(int(k)), wide = size_*(front ? .265 : .305), worn = a.worn[size_t(tyre)]; double support = 1+.9*(rim-(front ? .241 : .292)*size_)/.292; support *= q(r, "stiff", .9); const double hub = q("upright."+c, "stiff", .5); const auto d = [&](const char* n) { return must(t, n); };
                const double dent = h ? h->dent.value_or(0.) : 0., bad = dent <= .004 && (h ? h->amount : 0.) <= dent/FLANGE+.001 ? 0. : a.hurt(r);          // a bent rim does not seal, but a dent up to 4 mm does, as in the engine
                const double p = v("pressure."+c)*1e5*a.firm("valve."+to_s(int(k)), HELD)*std::max(0., 1-1.2*bad); const auto& mine = a.harm[size_t(tyre)];
                x = {base, wide, d("mu")*a.supple(int(k)), LOAD_SENS, (front ? 19. : 23.5)*d("stiff")*support*(.9+.1*hub), (front ? 25. : 28.)*d("stiff"), p, (front ? 88e3 : 104e3)+3.*p*wide, d("best"), d("width"), v("blanket."+c), 1.9e-11*d("wear"), d("tread")*(1-worn),
                    (p+P0)*PI*(power(.343, 2)-power(.254, 2))*wide*.8/(287*293), std::fabs(v("balance."+c)-40)*1e-3*.245+20*.004*bad, double(mine && mine->kind == Harm::Burst), worn, d("rib"), d("void"), d("seal")};
                if (const auto m = a.tread_marks.find(tyre); m != a.tread_marks.end()) std::copy(m->second.begin(), m->second.end(), mark);
            }
            o.tyre_radius[k] = x.radius; o.tyre_width[k] = x.width; o.tyre_mu[k] = x.mu; o.tyre_load_sens[k] = x.load_sens; o.tyre_cornering[k] = x.cornering; o.tyre_long[k] = x.longways; o.tyre_pressure[k] = x.pressure; o.tyre_carcass_rate[k] = x.carcass_rate; o.tyre_temp_best[k] = x.temp_best; o.tyre_temp_width[k] = x.temp_width;
            o.tyre_temp[k] = x.temp; o.tyre_wear_rate[k] = x.wear_rate; o.tyre_tread[k] = x.tread; o.tyre_gas_mass[k] = x.gas_mass; o.tyre_balance[k] = x.balance; o.tyre_burst[k] = x.burst; o.tyre_used[k] = x.used; o.tyre_rib[k] = x.rib; o.tyre_void[k] = x.voids; o.tyre_seal[k] = x.seal;
        }
    }
    void aero() {                                                      // what the wind can take away, and the shape it meets. The forces are the engine's (physics/panel.hpp)
        for (size_t n = 0; n < air::SURFACES; n++) {
            std::vector<double> m; std::vector<Vec> places; for (const char* i : air::PARTS[n]) if (const int p = a.id(i); a.on[size_t(p)]) { m.push_back(mass(p)); places.push_back(place(p)); }
            const double w = o.aero_mass[n] = sum(m); if (places.empty()) places.push_back(air::PARTS[n].empty() ? Vec{0., .5, 0.} : a.part(a.id(air::PARTS[n][0])).centre);
            if (w <= 0) m.assign(places.size(), 1.);
            for (size_t j = 0; j < 3; j++) { Sum s; for (size_t i = 0; i < places.size(); i++) s.add(m[i]*places[i][j]); o.aero_pos[3*n+j] = s.value()/sum(m); }
            o.aero_joint[n] = double(n);
        }
        std::array<double, 4> tyres_; for (size_t k = 0; k < 4; k++) tyres_[k] = on(std::string("tyre.")+CORNERS[k]) ? o.tyre_width[k] : 0.;
        const auto rows = air::pieces(a, tyres_); o.aero_n[0] = 16.; o.air_n[0] = double(rows.size()); o.air_hull[0] = air::shape(a.version(a.id("rear_clam")).id == "longtail"); for (size_t i = 0; i < rows.size(); i++) std::copy(rows[i].begin(), rows[i].end(), o.air+24*i);
    }
    Run cylinder(int n, const BreathOut& pipes, double heat) const {   // what the laws say of it between these pressures: nothing if it cannot fire
        const std::string c = to_s(n); if (!on("piston."+c) || !on(std::string("head_gasket.")+bank_of(n))) return {};
        Run r; r.fires = true; r.out = a.cylinder(n, {heat, pipes.inlet_pressure, pipes.inlet_temperature[0], pipes.outlet_pressure, OCTANE, radians(v("map_ignition"))}); bool all = true; for (const char* p : {"con_rod.", "rod_cap.", "wrist_pin.", "plug.", "coil.", "injector."}) all &= on(p+c);
        r.sound = a.firm("cylinder."+c, GAS)*all; return r;
    }
    std::array<double, 2> wheels() const {                             // mean radius of the compressor wheels, and the air at which both choke: .33 kg/s for one of 58 mm (makers' maps of such wheels), with the square of its size
        const double l = q("turbo.l", "wheel"), r = q("turbo.r", "wheel"); return {std::max(sum({l, r})/2, .01), sum({.33*power(l/.029, 2), .33*power(r/.029, 2)})};
    }
    double nozzles() const { return sum({q("turbo.l", "nozzle"), q("turbo.r", "nozzle")}); }
    BreathOut pipes(double pressure) const {                           // what the air and the exhaust meet on their way through these parts: loss in ram pressures and bore
        BreathIn x{}; const auto pipe = [&](const std::string& p) { std::array<double, 2> r{0., 1.}; if (!on(p)) return r; const int i = a.id(p); if (const auto* f = a.now(i).find("pipe")) r = {f->x[0], f->x[1]}; r[0] = aged(i, "pipe", r[0]); return r; };
        const auto both = [&](const std::string& p, double* to) { const auto l = pipe(p+".l"), r = pipe(p+".r"); for (size_t i = 0; i < 2; i++) to[i] = sum({l[i], r[i]})/2; }; const auto one = [&](const std::string& p, double* to) { const auto r = pipe(p); to[0] = r[0]; to[1] = r[1]; };
        for (size_t i = 0; i < 16; i++) x.rpm[i] = BASE_RPM[i];
        x.swept[0] = 8*PI/4*power(BORE, 2)*2*THROW; x.boost[0] = pressure; both("air_filter", x.filter); one("throttle_body", x.throttle); one("plenum", x.runner); both("header", x.primary); both("downpipe", x.downpipe); one("exhaust", x.silencer); x.silencer[1] *= 1-.35*a.hurt("exhaust");          // a crushed pipe is narrower
        const auto w = wheels(); x.turbo[0] = w[0]; x.turbo[1] = w[1]; x.turbine_area[0] = nozzles(); x.air[0] = 293.15; x.air[1] = P0; x.cooler[0] = .62; return solve(x);
    }
    MotorOut motor(const std::array<Run, 8>& runs, const BreathOut& pipes, double pressure, const std::array<double, 5>& bearings_, double play, const std::array<double, 2>& extra) const {
        MotorIn x{}; for (size_t i = 0; i < 16; i++) x.rpm[i] = BASE_RPM[i];
        double most = 0., springs[3] = {};
        for (size_t n = 0; n < 8; n++) {
            const int c = int(n)+1; const Run& r = runs[n]; if (r.fires) { std::copy_n(r.out.work, 16, x.work+16*n); std::copy_n(r.out.fresh, 16, x.fresh+16*n); std::copy_n(r.out.wall, 16, x.wall+16*n); most = std::max(most, a.compression(c)); for (size_t j = 0; j < 3; j++) springs[j] += r.out.cam_force[j]; }
            x.sound[n] = r.sound; x.plug_gap[n] = a.spark_reach(c)*1e-3; x.coil[n] = COIL*(1-.4*a.age_of("coil."+to_s(c)));
        }
        x.port[0] = PORT[0]; x.port[1] = PORT[1]; x.mixture[0] = 1/mixture; x.bore[0] = BORE; x.stroke[0] = 2*THROW; x.compression[0] = most != 0. ? most : 9.8; x.inlet_pressure[0] = P0+pressure; x.inlet_temperature[0] = pipes.inlet_temperature[0]; x.outside[0] = P0;
        Sum lift; for (const char* cam : {"cam_intake.", "cam_exhaust."}) for (const char s : SIDES) lift.add(a.now(std::string(cam)+s)["lift"]);
        x.lift[0] = lift.value()/4; x.main[0] = MAIN_DIAMETER; x.main[1] = MAIN_WIDTH; for (size_t j = 0; j < 3; j++) x.springs[j] = springs[j]/8;
        for (size_t j = 0; j < 5; j++) { x.bearing_rpm[j] = BEARING_RPM[j]; x.bearing_torque[j] = bearings_[j]; } x.end_play[0] = play; x.extra[0] = extra[0]; x.extra[1] = extra[1]; return solve(x);
    }
    void engine() {
        Sum gates; for (const char s : SIDES) { const std::string w = std::string("wastegate.")+s; gates.add(on(w) ? (1+.04*v(w))*(.5+.5*a.firm(w))*(1-.10*a.age_of(w)) : .45); }
        boost = std::min(v("map_boost")*(gates.value()/2), sum({q("turbo.l", "max"), q("turbo.r", "max")})/2)*a.charged();
        // Without its gasket a manifold flange leaks: boost behind the turbochargers, or the gas that should drive them (estimates).
        double fresh = 1., spent = 1.; for (const char s : SIDES) { if (!on(std::string("intake_gasket.")+s)) fresh *= .88; if (!on(std::string("header_gasket.")+s)) spent *= .92; }
        boost *= fresh*spent*a.airtight(); boost = std::max(0., boost);
        // An opening passes fuel with the root of the pressure behind it: 3 bar, and 5 % more for each turn of the regulator.
        Sum flows; for (int n = 1; n <= 8; n++) flows.add(q("injector."+to_s(n), "flow")); const double pressure = std::sqrt(std::max(.1, (1+.05*v("fuel_pressure"))*(1-.2*a.age_of("fuel_regulator")))), injector = flows.value()/8;
        mixture = v("map_mixture")/pressure; o.fuel_rate[0] = std::max(1e-6, std::min(8*INJECTOR*injector*pressure, PUMP_FUEL*q("fuel_pump", "flow")*q("fuel_filter", "flow")*pressure)*a.tight("fuel"));
        full = pipes(boost*1e5); const BreathOut low = pipes(0.); const double heat = (P0+boost*1e5)/(P0+.8e5); std::array<Run, 8> runs, calm; for (int n = 1; n <= 8; n++) runs[size_t(n-1)] = cylinder(n, full, heat);
        for (int n = 1; n <= 8; n++) calm[size_t(n-1)] = cylinder(n, low, P0/(P0+.8e5));
        for (int n = 1; n <= 8; n++) if (runs[size_t(n-1)].fires) o.compression_ratio[n-1] = a.compression(n);
        o.spark_trim_deg[0] = v("map_ignition"); starting(); const double belt = on("drive_belt") ? a.firm("belt")*a.belt_grip() : 0.;
        const std::array<double, 2> extra{1.2*(q("alternator", "drag")-1)+.8*(q("water_pump", "drag")-1)+.35*std::max(0., v("belt_tension")), 1.6e-4*std::max(0., v("oil_level")-9)};
        const MotorOut first = motor(runs, full, boost*1e5, {}, 1., extra); const bool fires = *std::max_element(std::begin(first.torque), std::end(first.torque)) > 0;
        // The bearings carry what the turbos can hold at each speed.
        std::array<double, 16> charge, late{}; for (size_t i = 0; i < 16; i++) charge[i] = fires ? low.inlet_pressure[i]+(full.inlet_pressure[i]-low.inlet_pressure[i])*full.reach[i] : .5e5;
        for (const Run& r : runs) if (r.fires) { std::copy_n(r.out.late, 16, late.begin()); break; }
        const auto rub = bearings(charge, late); const double play = a.end_float()*1e-3; for (size_t n = 0; n < 8; n++) { a.seat_speed[n].reset(); if (runs[n].fires) { std::array<double, 4> s; std::copy_n(runs[n].out.seat_speed, 4, s.begin()); a.seat_speed[n] = s; } }
        const MotorOut made = motor(runs, full, boost*1e5, rub, play, extra), idle = motor(calm, low, 0., rub, play, extra); const auto all = [](const auto& from, auto& to) { static_assert(sizeof from == sizeof to); std::copy(std::begin(from), std::end(from), std::begin(to)); };
        all(BASE_RPM, o.torque_rpm); all(made.torque, o.torque_nm); all(made.fill, o.fill); all(idle.torque, o.torque_low); all(idle.fill, o.fill_low); all(made.cooled, o.cooled); all(idle.cooled, o.cooled_low); all(full.reach, o.boost_reach); o.charge_ref[0] = full.inlet_temperature[0]; all(made.friction, o.engine_friction);
        // A tip of heat range 8 stands 700 K over the coolant when its cylinder gives 20 kW to the walls, and 90 K hotter or colder for each step (maker's figures).
        for (int n = 1; n <= 8; n++) o.plug_rise[n-1] = 700.+90.*(8-q("plug."+to_s(n), "heat", 8));
        const auto w = wheels(); o.turbo[0] = w[0]; o.turbo[1] = w[1];          // then kg m^2 of both rotors, 3e-5 for one of 58 mm (estimate) with the fifth power of its size, and the m^3 of pipes, coolers and plenum that they fill
        o.turbo[2] = std::max(1e-6, sum({3e-5*power(q("turbo.l", "wheel")/.029, 5), 3e-5*power(q("turbo.r", "wheel")/.029, 5)})); o.turbo[3] = .012+q("plenum", "volume")+sum({q("intercooler.l", "volume"), q("intercooler.r", "volume")}); o.turbine_area[0] = nozzles(); o.boost_ref[0] = o.boost_max[0] = boost*1e5;
        Sum turning; for (int n = 1; n <= 8; n++) { const auto [slide, pin] = a.moving(n); turning.add(.5*slide+pin+mass("rod_cap."+to_s(n))); }
        const double spin = q("crankshaft", "inertia")+q("crank_pulley", "inertia")+q("flywheel", "inertia")+q("clutch", "inertia")+turning.value()*power(.043, 2); o.crank_inertia[0] = std::max(spin, .02); o.idle[0] = v("map_idle")+60*std::fabs(injector-1); o.limiter[0] = v("map_limiter");
        for (int n = 1; n <= 8; n++) {
            const Run& r = runs[size_t(n-1)]; if (!r.fires) continue;
            const std::string c = to_s(n); double hit = 0.; for (const double x : r.out.hit_rpm) if (x > 0 && (hit == 0. || x < hit)) hit = x;
            o.valve_hit_rpm[n-1] = hit; o.ring_scuff[n-1] = r.out.scuff_rate[0]+.01*((on("ring_top."+c) && !on("pin_clip."+c+"f"))+(on("ring_top."+c) && !on("pin_clip."+c+"r")));          // a wrist pin without its clip walks into the bore (estimate)
            if (on("con_rod."+c)) { const double left = a.rod_left(n); o.rod_open_rpm[n-1] = r.out.rod_open_rpm[0]*left; o.rod_break_rpm[n-1] = r.out.rod_break_rpm[0]*left; } o.valve_burn[n-1] = r.out.burn_rate[0];
        }
        o.throttle_map[1] = v("map_pedal25")/100; o.throttle_map[2] = v("map_pedal50")/100; o.throttle_map[3] = v("map_pedal75")/100; o.throttle_map[4] = 1.; o.throttle_time[0] = q("throttle_body", "time", .2); o.mixture[0] = 1/mixture;          // fuel supplied over the chemically correct amount
        cooling(belt); o.engine_health[0] = health();
        for (size_t i = 0; i < 4; i++) { const std::string m = "engine_mount."+to_s(int(i)+1); o.mount_rate[i] = q(m, "rate")*(a.broken(m) ? .3 : 1.); const Vec& at = a.part(a.id(m)).pos; std::copy(at.begin(), at.end(), o.mount_pos+3*i); }          // front left, front right, rear left, rear right
    }
    void cooling(double belt) {
        const double kept = on("water_pump") ? a.tight("water")*a.sealed("water") : 0., slow = on("water_pump") ? a.tight("water")*a.sealed("water")*(1-.03*std::max(0., -v("belt_tension"))) : 0.; const std::string& pump = a.version(a.id("water_pump")).id;
        const auto [geared, own] = pump == "standard" ? std::pair(7e-4, 0.) : pump == "high" ? std::pair(8.3e-4, 0.) : std::pair(0., 2.2); const double tired = 1-.25*a.age_of("water_pump");          // kg/s for each rpm of the engine, and of a motor of its own (estimates: 250 l/min at 6000)
        o.water_flow[0] = geared*tired*slow*belt; o.water_flow[1] = own*tired*kept; o.water_opens[0] = 273.15+q("thermostat", "opens"); o.fan_flow[0] = FAN*a.firm("water_fan")*on("radiator_fan")*(1-.3*a.age_of("radiator_fan"));
        const double tape = 1-v("radiator_tape")/100, face = q("radiator", "area")*whole("radiator")*tape, cool = q("oil_cooler", "area")*whole("oil_cooler")*v("oil_thermostat")/100*on("oil_cooler_lines");
        const double cold = sum({q("intercooler.l", "cool")*whole("intercooler.l"), q("intercooler.r", "cool")*whole("intercooler.r")})/2*(.6+.4*a.firm("intercooler")); Sum aside; for (const char s : SIDES) if (const std::string r = std::string("side_radiator.")+s; on(r)) aside.add(whole(r));
        const double side = std::max(0., aside.value()/2); const auto part = [&](double* to, const double* c, double x, double y) { to[0] = std::max(1e-6, c[0]*x); to[1] = std::max(1e-6, c[1]*y); to[2] = std::max(1e-6, c[2]*x); };
        part(o.core, CORE_RADIATOR, face, tape); for (size_t i = 0; i < 3; i++) o.core[i] += side*CORE_SIDE[i];
        part(o.core+3, CORE_OIL, cool, cool); part(o.core+6, CORE_CHARGE, cold, 1.); o.core_heat[0] = CORE_HEAT*sum({mass("intercooler.l"), mass("intercooler.r")})/10.4; o.coolant_mass[0] = water; o.oil_mass[0] = oil*q("oil_filter", "flow");
    }
    // N m that the crankshaft bearings take at BEARING_RPM with this pressure at the inlet valves and this wait of the spark at BASE_RPM; their wear and oil supply go into the spec.
    std::array<double, 5> bearings(const std::array<double, 16>& charge, const std::array<double, 16>& late) {
        if (!on("crankshaft")) { a.gallery.reset(); return {}; }
        std::array<double, 5> at, wait, out; for (size_t j = 0; j < 5; j++) { at[j] = interp(BEARING_RPM[j], BASE_RPM, charge.data(), 16); wait[j] = interp(BEARING_RPM[j], BASE_RPM, late.data(), 16); }
        a.film_for = {oil/.87, at, wait};
        if (!a.same_film || !a.film) {
            auto f = std::make_shared<Crankfilm>(); for (size_t i = 0; i < 2; i++) f->warm[i] = a.bearings(oil/.87, at, OIL_HOT[i], false, wait);
            const auto dry = a.bearings(oil/.87, at, OIL_HOT[0], true, wait); for (size_t j = 0; j < 5; j++) { f->dry[j] = -HUGE_VAL; for (const BearingOut& b : dry.each) f->dry[j] = std::max(f->dry[j], b.wear[j]); } a.film = f;
        }
        const Crankfilm& f = *a.film; std::copy(f.dry.begin(), f.dry.end(), o.bearing_dry); a.gallery = f.warm[0].supply; for (size_t i = 0; i < 2; i++) for (size_t b = 0; b < 13; b++) std::copy_n(f.warm[i].each[b].wear, 5, o.bearing_wear+65*i+5*b);
        // A crank that can walk is pushed by the clutch and rubs its webs on the middle bearing: gone in fifty hours with .1 mm too much, in under an hour without a washer (estimate).
        if (const double play = a.end_float(); play > .20) for (const size_t T : {0, 65}) for (size_t j = 0; j < 5; j++) o.bearing_wear[T+10+j] += (play-.20)/.1/180000*(play > 1 ? 20. : 1.);
        for (size_t j = 0; j < 5; j++) { out[j] = 0.; for (const BearingOut& b : f.warm[0].each) out[j] += b.torque[j]; } return out;
    }
    void drivetrain() {
        int have = 0; Sum worn, held; for (int g = 1; g < 8; g++) { const std::string gear = "gear."+to_s(g); have += on(gear); worn.add(a.age_of(gear)); held.add(a.firm(gear)); o.ratio[g] = q(gear, "ratio"); }          // index 0 is neutral
        o.gears[0] = 7.; o.final[0] = q("crown_wheel", "ratio"); const double old = worn.value()/7, starve = std::max(0., 1.6-gear_oil/.88);
        o.drive_efficiency[0] = clip(.90+.030*(1-q("gear_oil_type", "drag", 1.6))-.012*std::max(0., v("gear_oil")-3)-.05*starve-.01*(7-held.value())-.05*(1-a.firm("gears"))-.0125*std::max(0., old-.2)-.015*a.age_of("crown_wheel")-.01*a.age_of("diff_carrier"), .4, .97);          // pitted teeth lose about 1 % more
        o.gear_inertia[0] = .012+.0012*have; o.clutch_torque[0] = q("clutch", "torque")*a.gripped()*a.drives(); const double slow = 1/(.25+.75*a.firm("shift"))*(1+.4*a.age_of("shift_forks")+.4*worn.value()/7);
        o.shift_up_time[0] = q("shifter", "up", .5)*slow; o.shift_down_time[0] = q("shifter", "down", .6)*slow; o.shift_up_rpm[0] = o.shift_up_rpm[7] = 99999.; for (int g = 1; g < 7; g++) o.shift_up_rpm[g] = v("map_up."+to_s(g));
        for (int g = 2; g < 8; g++) o.shift_down_rpm[g] = v("map_down."+to_s(g));
        o.blip[0] = v("map_blip")/100;
        for (size_t s = 0; s < 2; s++) {
            const std::string shaft = std::string("drive_shaft.")+SIDES[s]; const double r = must(shaft, "r"), J = PI/2*power(r, 4); const std::string& m = a.now(shaft).at("material").text;
            const double tau = m == "titanium" ? 550e6 : 760e6;          // hardened shear strength: published breaking torques of hardened CV joint shafts made from 24 mm bar, about 2100 N m (US 7438771), give 770 MPa
            o.shaft_rate[s] = metal(m).shear*J/must(shaft, "length")*on(shaft); o.shaft_strength[s] = tau*J/r*on(shaft)*a.left(a.id(shaft));
        }
        // Preload: a disc spring of 5.2 kN/mm on the plate stack, friction .10, mean radius 38 mm.
        const double faces = q("diff_plates", "plates"), film = q("gear_oil_type", "viscous", 1.), power_ = q("diff", "power"), coast = q("diff", "coast"); double pre = v("diff_preload")*5200*.10*.038*faces/2*2, up = power_*faces/8, down = coast*faces/8, thick = 35*film*faces/8;          // the last: slope of the plates' breakaway, N m s/rad
        if (on("diff") && power_ == 0. && coast == 0.) pre = thick = 0.;          // open: no plates to press together
        if (on("diff") && a.now("diff").has("spool")) { pre = 4000.; up = down = 1.; thick = 900.; }          // one solid piece
        o.diff_preload[0] = pre; o.diff_power[0] = up; o.diff_coast[0] = down; o.diff_viscous[0] = thick;
    }
    void brakes() {
        const double pedal = on("pedal_box") && on("balance_bar"); o.pedal_force[0] = 900.*v("brake_booster")/100*a.firm("pedals")*pedal; o.pedal_ratio[0] = 5.2+.35*(v("pedal_hole")-2); o.balance_bar[0] = clip(.492+.022*v("balance_bar"), .1, .9);
        // A trained driver's leg: 1.9 kN standing, 2 m/s against nothing (estimates). The pump of the anti-lock unit helps both the wanted and the greatest force alike.
        o.leg_force[0] = 1900.*v("brake_booster")/100*a.firm("pedals")*pedal; o.leg_speed[0] = 2.; o.line_volume[0] = 5.5e-5; o.line_volume[1] = 8.5e-5; o.line_length[0] = 1.2; o.line_length[1] = 3.6; o.brake_time[0] = .048;          // the last: nerves switch a muscle on at 20.8 Hz
        // A stroke of 28 mm, and no more than .15 m of way under the foot. The car is filled with a racing fluid that boils at 312 C when it is fresh (data sheet of Motul RBF 600; the law asks 230 C of DOT 4, FMVSS 116).
        o.master_stroke[0] = std::min(.028, .15/o.pedal_ratio[0]); const Data& fluid_ = a.part(a.id("reservoir_front")).variants[0].data; o.fluid_boil[0] = 273.15+fluid_["boil"]; o.fluid_wet[0] = 273.15+fluid_["wet"];
        for (size_t x = 0; x < 2; x++) {
            const std::string master = x ? "master_rear" : "master_front"; o.master_area[x] = PI/4*power(q(master, "bore", .0206), 2);
            // A rubber hose may grow by .66 ml per foot at 6.9 MPa (FMVSS 106, table I, 3 mm bore); each has 40 cm of it. `swell` compares with that.
            const double swell = sum({q(std::string("brake_hose.")+CORNERS[2*x], "swell", 1.), q(std::string("brake_hose.")+CORNERS[2*x+1], "swell", 1.)})/2+.8*a.age_of(master); o.hose_give[x] = swell*.66e-6*(.40/.3048)/6.895e6; o.fluid_water[x] = a.fluid_water(int(x)); o.brake_reserve[x] = v(x ? "brake_fluid_rear" : "brake_fluid_front")*1e-6;
        }
        std::copy(std::begin(PAD_TEMP), std::end(PAD_TEMP), o.pad_temp);
        for (size_t k = 0; k < 4; k++) {
            const std::string c = CORNERS[k], n = to_s(int(k)), cal = "caliper."+c, disc = "disc."+c, end = k < 2 ? "front" : "rear"; std::vector<std::string> pads; for (const char* p : {"pad_inner.", "pad_outer."}) if (on(p+c)) pads.push_back(p+c);
            o.pad_back[k] = 4*a.bearing_play(int(k));          // a wheel that tilts on its worn bearing pushes the pads back: four times its play, by the lengths of the levers (estimate)
            // Piston area of one bank: line pressure times this area presses each of the two pads, so the torque is 2 mu p A r. Without one of its pads the caliper cannot clamp.
            Sum area, rim; if (on(cal)) for (const double b : a.now(cal).at("bores").x) { area.add(b*b); rim.add(b); }
            o.piston_area[k] = PI/4*area.value()*double(pads.size() == 2)*on(disc)*(1-.5*a.hurt(disc))*a.firm("caliper."+n)*(.7+.3*a.firm("bell."+n, HELD))*(.5+.5*a.firm("pad."+n))*(1-.12*a.age_of(cal)); o.piston_rim[k] = TAU*rim.value();
            const double r = q(disc, "radius", .18); o.pad_radius[k] = r-.028; if (!pads.empty()) for (size_t j = 0; j < 5; j++) { Sum s; for (const auto& p : pads) s.add(a.now(p).at("mu").x[j]); o.pad_mu[5*k+j] = s.value()/double(pads.size()); }
            Sum wear, weight; double depth = pads.empty() ? 0. : HUGE_VAL; for (const auto& p : pads) { wear.add(q(p, "wear", 1.)); weight.add(mass(p)); depth = std::min(depth, PAD_DEPTH*(1-a.age_of(p))); } o.pad_wear_factor[k] = pads.empty() ? 1. : wear.value()/double(pads.size()); o.pad_mass[k] = weight.value(); o.pad_depth[k] = depth;
            const std::string kind = a.version(a.id(disc)).id == "ceramic" ? "carbon ceramic" : "iron"; const Metal& m = metal(kind); o.disc_conductivity[k] = book::materials::CONDUCTIVITY[kind].d(); o.disc_density[k] = m.density; o.disc_specific_heat[k] = m.heat; o.caliper_mass[k] = mass(cal);
            const V size_ = book::book().parts["pad_inner."+c]["mesh"]["size"]; o.pad_face[k] = size_[1].d()*size_[2].d();          // as drawn
            const double gone = 2*TAU*(r-.028)*.052*a.age_of(disc)*q(disc, "spare"); o.disc_mass[k] = std::max(.5, mass(disc)-m.density*gone); o.disc_radius[k] = r; o.disc_area[k] = TAU*(r*r-power(.112, 2)); o.disc_vent[k] = q(disc, "area", .1);          // two swept faces lose thickness; the remaining mass sets inertia and heat capacity
            const std::string duct = "brake_duct."+c; o.duct_flow[k] = (on(duct) ? q(duct, "flow")*whole(duct) : .5)*(.4+.6*a.firm("duct."+n))*(.1+.9*v("duct_shutter."+c)/4);
            const double sealed = on("brake_hose."+c) && on("brake_line_"+end) && on("master_"+end) ? std::min(a.firm("fluid."+n, HELD), a.firm("fluid."+end, HELD)) : 0.; o.brake_air[k] = clip(1-sealed, 0., 1.);
        }
    }
    void electronics() {
        const bool brain = on("chassis_computer") && a.firm("chassis") > .2 && on("loom") && on("battery"), unit = on("abs_unit") && a.firm("abs") > .2, yaw = on("yaw_sensor") && a.firm("yaw") > .2; bool wheels_ = true; for (int k = 0; k < 4; k++) wheels_ &= on(std::string("wheel_sensor.")+CORNERS[k]) && a.firm("sensor."+to_s(k)) > .2;
        o.abs_on[0] = v("map_abs") != 0. && brain && wheels_ && unit; o.abs_slip[0] = v("map_abs_slip_front")/100; o.abs_slip[1] = v("map_abs_slip_rear")/100; o.abs_release[0] = v("map_abs_release"); o.abs_apply[0] = v("map_abs_apply"); o.tc_on[0] = v("map_tc") != 0. && brain && wheels_;
        for (int g = 0; g < 8; g++) o.tc_slip[g] = v("map_tc_slip."+to_s(std::max(g, 1)))/100;
        o.tc_cut[0] = v("map_tc_cut"); o.tc_return[0] = v("map_tc_return"); o.esc_gain[0] = v("map_esc")/100*double(brain && wheels_ && unit && yaw); o.esc_threshold[0] = radians(v("map_esc_limit")); o.esc_max[0] = v("map_esc_max")/100;
    }
    // What turns the engine (engine/starter.cpp): volts at rest, ohm inside and ohm of the cables of the battery; how hard its two nuts and the one on the starter press the lugs on, N; and
    // of the starter motor N m per A, ohm, N m of drag and turns of the pinion for one of the crank. A lug under a loose nut lies there with the weight of its cable, 3 N.
    // An empty battery stands 1.2 V lower, and what is left of its plates and its acid carries the current: 1.4 times the resistance at half charge (estimate).
    void starting() {
        const Data &b = a.now("battery"), &m = a.now("starter"); const double left = 1-a.aged.get("flat", 0.); const bool live = on("battery") && on("loom") && left > 0; const Cables& c = cables(); std::vector<int> lugs = c.terminals; lugs.push_back(c.starts);
        o.lug_n[0] = double(lugs.size()); for (size_t i = 0; i < lugs.size(); i++) o.lugs[i] = a.holds(lugs[i]) ? std::max(3., a.screws[size_t(lugs[i])][1]) : 0.;
        Sum s; int count = 0; for (const int i : a.t.of_system[size_t(a.t.system.at("starter"))]) if (i != c.starts) { count++; s.add(a.holds(i) ? std::min(1., a.screws[size_t(i)][1]/(.3*a.screw(i).clamp)) : 0.); }
        const double held = s.value()/count, teeth = book::book().parts["flywheel"]["mesh"]["teeth"].d(); o.battery[0] = (b["volts"]-1.2*(1-left))*live; o.battery[1] = b["ohm"]/std::sqrt(std::max(1e-4, left))/(1-.5*a.age_of("battery")); o.battery[2] = CABLE;
        o.starter[0] = m["constant"]; o.starter[1] = m["ohm"]; o.starter[2] = m["drag"]; o.starter[3] = teeth/m["teeth"]*double(on("starter") && on("flywheel") && held > .2 && !a.failed(a.id("starter")));          // a pinion that is not held springs out of the teeth
    }
public:
    explicit Builder(Assembly& car) : a(car) {}
    double health() const {                                            // whether the engine runs with the parts that are in it, 0 to 1, before any gas is worked out
        double x = 1.; for (int i = 1; i <= 5; i++) x *= on("main_cap."+to_s(i));
        x *= a.firm("chain", HELD)*(a.cam_share('l')*a.cam_share('r')); x *= !a.flat(); x *= whole("head_gasket.l")*whole("head_gasket.r")*whole("crankshaft"); for (const char* p : FIRING) if (!on(p)) x = 0.;
        return clip(x, 0., 1.)*(.6+.4*a.firm("ecu", HELD));
    }
    Spec build() {
        masses(); { const Without dead(a); suspension(); tyres(); aero(); engine(); drivetrain(); brakes(); electronics(); }
        const auto rows = a.seals(); o.seal_n[0] = double(rows.size()); for (size_t i = 0; i < rows.size(); i++) std::copy(rows[i].begin(), rows[i].end(), o.seals+7*i); return o;
    }
};
}
std::shared_ptr<const Spec> Assembly::spec() { return std::make_shared<const Spec>(Builder(*this).build()); }
std::shared_ptr<const Spec> Assembly::spec_aged() { same_film = film || kept_masses; try { auto s = spec(); same_film = false; return s; } catch (...) { same_film = false; throw; } }          // after parts have passed a step of their life while driving, with the oil films as they were solved last
bool Refilm::step(Assembly& a) {
    if (n == 2*FilmRun::STEPS) { auto f = std::make_shared<Crankfilm>(*a.film); for (int i = 0; i < 2; i++) f->warm[i] = run[i].out; a.film = f; return false; }
    if (!n) for (int i = 0; i < 2; i++) { FilmRun& r = run[i]; r.litres = a.film_for.litres; r.charge = a.film_for.charge; r.late = a.film_for.late; r.temperature = OIL_HOT[i]; }
    run[n++/FilmRun::STEPS].step(a); return true;
}
double Assembly::engine_health() { const Without dead(*this); return Builder(*this).health(); }          // the same number as in spec(), without solving the engine
// ---------- the battery ----------
std::array<double, 3> Assembly::supply() const {                       // as long as nothing wears or works loose. Consumer currents are estimates
    const double use = 18.+12.*has("headlight.l")+16.*has("radiator_fan")+(version(id("fuel_pump")).id == "twin" ? 14. : 9.)+(version(id("water_pump")).id == "electric" ? 25. : 0.);
    return {use, (version(id("alternator")).id == "small" ? 90. : 150.)*.7*has("alternator")*has("drive_belt"), 60*now("battery")["hours"]/use*has("battery")};
}
std::array<double, 3> Assembly::current() const {                      // hot, at medium speed
    const auto [use, most, minutes] = supply(); const double give = most*firm("belt")*holds(cables().charges)*!loose(t.screw.at("drive_belt.tensioner"))*belt_grip()*(1-.25*age_of("alternator"))*!(failed(id("alternator")) || failed(id("drive_belt")) || failed(id("crank_pulley")));
    return {use, give, minutes*(1-.5*age_of("battery"))};
}
}
