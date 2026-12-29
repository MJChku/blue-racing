// What a mechanic would find on the car: faults in words, and the measured set-up sheet.
#include "stand.hpp"
#include "../base/num.hpp"
#include "book/shells.hpp"
#include "frame.hpp"
#include <algorithm>
#include <cstdarg>
#include <mutex>
extern "C" { int engine_rated(const double*, double*); int engine_start(const double*, double*); }

namespace game::car {
bool lasting(const std::string& kind);                                 // wear.cpp: this kind of part has a life in the book
namespace {
constexpr double CROOKED = 6.;                                         // degrees of toe: past this slip angle a tyre has lost its peak grip, so a wheel this crooked drags all the time
constexpr double BORE = .086, COMPRESSION = 12e5, FIRING_PRESSURE = 100e5;          // m; Pa over the piston when the starter turns the engine, and at full power (estimates)
constexpr double WIND = 250/3.6;                                       // m/s
constexpr const char* PLACE[4] = {"front left", "front right", "rear left", "rear right"};
const std::set<std::string> GLASS{"window", "windscreen", "rear_window"};
const std::set<std::string> LIMPS{"coil", "engine_mount", "turbo", "radiator_fan", "alternator", "arb_link", "power_steering", "boost_pipe_hot", "boost_pipe_cold", "gear", "crank_pulley"};          // the car still drives without it
constexpr const char* VITAL[] = {"tub", "subframe_front", "subframe_rear", "rack", "steering_column", "steering_wheel", "paddle.l", "paddle.r", "driver_seat", "fuel_tank", "block", "gear_case", "battery", "ecu"};          // the car cannot roll or steer without
constexpr const char* VITAL_CORNER[] = {"upright", "bearing", "hub", "rim", "tyre", "damper", "spring", "perch", "lower_front", "lower_rear", "upper_front", "upper_rear", "tie"};
constexpr const char* FIRING[] = {"crankshaft", "flywheel", "clutch", "crank_pulley", "timing_chain", "oil_pump", "sump", "head.l", "head.r", "intake_manifold", "plenum", "throttle_body", "fuel_pump", "fuel_regulator", "loom", "diff", "crown_wheel", "diff_plates", "diff_carrier", "input_shaft", "output_shaft",
    "shift_forks", "shifter", "cam_intake.l", "cam_exhaust.l", "cam_intake.r", "cam_exhaust.r", "drive_shaft.l", "drive_shaft.r"};          // nor run
std::string say(const char* form, ...) { char b[400]; va_list a; va_start(a, form); std::vsnprintf(b, sizeof b, form, a); va_end(a); return b; }
Json found(bool stop, const Json& part, std::string text) { return Json::object({{"level", stop ? "stop" : "warn"}, {"part", part}, {"text", std::move(text)}}); }
double lifted(double pressure) { return pressure*PI/4*power(BORE, 2); }          // N on a cylinder head
// Clamp in N of the four head bolts around the worst sealed cylinder of a bank.
double seal(const Assembly& a, int bank) {
    const std::vector<int>& ids = a.t.clusters[size_t(a.t.joined[size_t(joint::head+bank)][0])].ids; double least = HUGE_VAL;
    for (int n = bank+1; n < 9; n += 2) {
        const double z = a.part(a.id("piston."+to_s(n))).pos[2]; std::vector<int> near = ids; std::stable_sort(near.begin(), near.end(), [&](int x, int y) { return std::fabs(a.screw(x).pos[2]-z) < std::fabs(a.screw(y).pos[2]-z); });
        Sum s; for (size_t i = 0; i < std::min<size_t>(4, near.size()); i++) if (a.holds(near[i])) s.add(a.screws[size_t(near[i])][1]);
        least = std::min(least, s.value());
    }
    return least;
}
// Joints between the wheels, the engine, the steering and the tub that give way as soon as the car stands on its wheels. What holds until then may drive: whether it lasts is for the road to say.
void unsupported(const Assembly& a, const Spec& s, const Joints& joints, Json& out) {
    using Case = std::vector<Push>; const double total = G*(s.mass[0]+s.fuel[0]+s.driver_mass[0]+sum(s.upright_mass, s.upright_mass+4)+sum(s.wheel_mass, s.wheel_mass+4)+sum(s.link_mass, s.link_mass+20));
    const double load[4] = {total*.21, total*.21, total*.29, total*.29}; const auto parts = [&](int j) { return joints[size_t(j)].v[3]; };
    const auto road = [&](int k) { return Push{{0., load[k], 0.}, {s.wheel_pos[3*k], 0., s.wheel_pos[3*k+2]}}; }; const auto hang = [](double m, const Vec& at) { return Push{{0., -m*G, 0.}, at}; };
    const auto mass = [&](std::initializer_list<const char*> ids) { double m = 0.; for (const char* i : ids) if (a.has(i)) m += a.version(a.id(i)).mass; return m; };
    const auto refuse = [&](int part, const std::string& text) { out.push(found(true, a.part(part).id, a.part(part).name+text)); };
    const auto hold = [&](const std::vector<int>& ids, const std::vector<Case>& cases, const char* what) {
        const Screw& first = a.screw(ids[0]); if (!a.on[size_t(first.part)] || !a.on[size_t(first.onto)]) return;
        std::vector<Fastener> held; for (const int i : ids) if (a.holds(i)) { const Screw& q = a.screw(i); held.push_back({q.pos, .6*q.yield*std::min(1., a.screws[size_t(i)][0]/(.6*q.turns)), .65e-3*q.diameter}); }
        if (support(held, cases) > 1) refuse(first.part, std::string(" gives way under ")+what+" when the car is let down");
    };
    const auto through = [&](int joint, const std::vector<Case>& cases, const char* what) { for (const int c : a.t.joined[size_t(joint)]) if (const Cluster& row = a.t.clusters[size_t(c)]; !row.nuts) hold(row.ids, cases, what); };
    for (int k = 0; k < 4; k++) {
        const std::string c = CORNERS[k]; through(joint::wheel+k, {{road(k)}}, "the wheel"); through(joint::hub+k, {{road(k)}}, "the wheel");
        for (int i = 0; i < 5; i++) {
            const int l = a.id(std::string(LINKS[i])+"."+c); if (!a.on[size_t(l)]) continue;
            for (const int end : {joint::link_in, joint::link_out}) { const double left = parts(end+5*k+i); if (left <= 0) refuse(l, " is not attached"); else if (left < load[k]*(i < 4)) refuse(l, " gives way when the car is let down"); }
            if (!a.broken(l) && a.tube(l)[0] < load[k]) refuse(l, " is bent too far to carry the wheel");
        }
        if (a.has("damper."+c) && std::min(parts(joint::coil_top+k), parts(joint::coil_bottom+k)) < load[k]) refuse(a.id("damper."+c), " gives way when the car is let down");
        if (k > 1) if (const std::string shaft = std::string("drive_shaft.")+"lr"[k-2]; a.has(shaft) && std::min(parts(joint::shaft+k-2), parts(joint::shaft+k)) <= 0) refuse(a.id(shaft), " is not fastened");
    }
    const double motor = s.engine_mass[0]; through(joint::subframe, {{road(0), road(1)}}, "the front of the car"); through(joint::subframe+1, {{road(2), road(3), hang(motor/2, {0, .29, -1.24})}}, "the rear of the car");
    // Rubber mounts hold no moment, so at least three have to stand around the centre of the engine.
    std::vector<Fastener> mounts; for (int i = 0; i < 4; i++) if (const int p = a.id("engine_mount."+to_s(i+1)); a.on[size_t(p)] && parts(joint::engine_mount+i) > 0) mounts.push_back({a.part(p).pos, .6*joints[size_t(joint::engine_mount+i)].v[2], 0.});
    if (support(mounts, {{hang(motor, {s.engine_pos[0], s.engine_pos[1], s.engine_pos[2]})}}) > 1) out.push(found(true, "block", "The engine tips out of its mounts when the car is let down"));
    const auto centre = [&](const char* i) { return a.part(a.id(i)).centre; };
    through(joint::gearbox, {{hang(mass({"gear_case", "diff", "input_shaft", "output_shaft", "shifter", "diff_carrier", "crown_wheel", "gear.1", "gear.2", "gear.3", "gear.4", "gear.5", "gear.6", "gear.7"}), centre("gear_case"))}}, "the gearbox");
    through(joint::diff, {{hang(mass({"diff", "diff_carrier", "crown_wheel", "diff_plates"}), centre("diff"))}}, "the differential"); through(joint::rack, {{hang(mass({"rack"}), centre("rack"))}}, "its own weight");
    hold(a.t.of_system[size_t(a.t.system.at("column"))], {{hang(mass({"steering_column", "steering_wheel"}), centre("steering_wheel"))}}, "its own weight");
    for (int k = 0; k < 2; k++) if (const std::string h = std::string("head.")+"lr"[k]; a.has(h) && seal(a, k) < lifted(COMPRESSION)) out.push(found(true, h, std::string("The engine turns but does not fire: no compression on the ")+(k ? "right" : "left")));
}
// What faulty screws do on track, as measured over one dry lap (loop_benchmark/screws.py), or nothing.
const char* effect(const Assembly& a, std::string_view kind, const std::vector<int>& ids) {
    const bool many = ids.size() > 1; const Screw& s = a.screw(ids[0]);
    if (kind == "tight") return many ? "They hold more than needed and nothing gets worse. They have less reserve before they stretch." : "It holds more than needed and nothing gets worse. It has less reserve before it stretches.";
    if (kind == "stretched") return many ? "They still clamp, but are closer to breaking. Fit new ones." : "It still clamps, but is closer to breaking. Fit a new one.";
    if (kind != "loose") return nullptr;
    const std::string stem = s.joint < 0 ? "" : a.t.joints[size_t(s.joint)].substr(0, a.t.joints[size_t(s.joint)].find('.')); const std::vector<int>* group = &ids;
    if (s.joint >= 0) for (const int c : a.t.joined[size_t(s.joint)]) { const auto& l = a.t.clusters[size_t(c)].ids; if (std::find(l.begin(), l.end(), ids[0]) != l.end()) group = &l; }
    Sum has, want; for (const int i : *group) { if (a.holds(i)) has.add(a.screws[size_t(i)][1]); want.add(a.screw(i).clamp); } const double share = has.value()/want.value();
    const Part& p = a.part(s.part); const auto is = [&](std::initializer_list<const char*> l) { for (const char* x : l) if (stem == x) return true; return false; };
    if (p.kind == "head" && stem == "head") return seal(a, p.id[5] == 'r') < lifted(FIRING_PRESSURE) ? "It leaks gas at full power. A fifth of the torque costs about 6 s a lap, a tenth about 17 s." : "It still seals at full power.";
    if (share >= .8) return "The other screws of this joint still hold it.";
    if (stem == "wheel") return share < .5 ? "The wheel comes off within a lap." : "The nuts turn back on every lap, and the wheel comes off in the end.";
    if (stem == "hub") return share < .2 ? "The wheel comes off within a lap." : share < .35 ? "The bolts lose all their clamp within a lap." : "The bolts turn back a little on every lap.";
    if (stem == "rack") return share < .35 ? "The bolts lose their clamp within a lap, and the rack slides in its mounts." : "The bolts turn back on every lap, and the rack can slide in the end.";
    if (is({"link_in", "link_out", "coil_top", "coil_bottom"})) return share < .2 ? "The bolt loses its clamp within a lap." : "It holds for a lap. Tighten it before a longer run.";
    if (stem == "engine_mount" && share < .1) return "The engine moves on this mount.";
    // Other joints have not been measured, so nothing is claimed about them.
    for (const char* k : {"caliper", "disc", "arb_link", "turbo", "wing", "battery"}) if (p.kind == k && s.name.find("bridge") == std::string::npos) return "No effect within a lap. A longer run can still shake it loose.";
    return nullptr;
}
struct Air { double drag, down, front, wing; };
// The air at 250 km/h on the springs, as areas in m2, measured in the engine and kept for the same shape and stance. A car that cannot stand on its wheels is held at its design height.
Air in_the_wind(const Spec& s, bool stands) {
    std::string key(1, stands ? '1' : '0'); const auto add = [&](const auto& x) { key.append(reinterpret_cast<const char*>(x), sizeof x); };
    add(s.air_n); add(s.air); add(s.com); add(s.mass); add(s.fuel); add(s.hull); add(s.wheel_pos); add(s.link_len); add(s.spring_rate); add(s.spring_rise); add(s.spring_free); add(s.spring_seat); add(s.tyre_radius); add(s.tyre_pressure);
    static std::mutex door; static std::map<std::string, Air> known; { const std::lock_guard<std::mutex> hold(door); if (const auto f = known.find(key); f != known.end()) return f->second; }
    const std::unique_ptr<World, void (*)(World*)> w(world_new_road(nullptr, 0, .0005, nullptr, nullptr), world_free); if (!w) throw std::invalid_argument("invalid track or step");
    const int i = car_add(w.get(), row(s), 0., 0., stands ? WIND : 0.); if (i == -2) throw std::invalid_argument("incompatible link lengths"); if (i < 0) throw std::invalid_argument("invalid specification");
    const double firm[4] = {1., 0., 1e9, 1e9}, free[4] = {}; for (int k = 0; k < 16; k++) car_joint(w.get(), i, joint::aero+k, firm);
#define X(name, count) double name[count];
    struct {
#include "../../engine/tunnel.def"
    } r;
#undef X
    const auto blow = [&](double seconds) { const double in[6] = {WIND, WIND, 0., double(!stands), stands ? 0. : s.hull[1], stands ? 0. : s.hull[1]}; if (car_tunnel(w.get(), i, in, seconds, r.force) < 0) throw std::invalid_argument("no such car, or the world has a road"); };
    if (stands) for (int k = 0; k < 4; k++) car_joint(w.get(), i, joint::shaft+k, free);          // the belt turns the wheels, not the engine
    blow(stands ? 2.5 : .1); blow(stands ? .3 : .002);                 // the parts act on each other: let that settle
    const double q = .6*WIND*WIND, down = -r.force[1]/q; const Air a{-r.force[2]/q, down, std::fabs(down) > 1e-9 ? r.axle_downforce[0]/q/down : 0., 0.-r.panel_force[7*3+1]/q-r.panel_force[8*3+1]/q};
    const std::lock_guard<std::mutex> hold(door); if (known.size() > 60) known.clear(); return known[key] = a;
}
}
// `ready` is false when the car cannot roll, steer or run.
Json Assembly::inspect() {
    const auto solved = spec(); const Spec& s = *solved; Joints j; j.reserve(size_t(JOINTS)); for (int n = 0; n < JOINTS; n++) j.push_back(installed_joint(n));
    Json stop = Json::list(), warn = Json::list(); const auto tell = [&](bool stops, int i, std::string text) { (stops ? stop : warn).push(found(stops, part(i).id, std::move(text))); };
    std::vector<char> needed(on.size(), 0); std::vector<int> first; const auto need = [&](const std::string& p) { const int i = id(p); if (!needed[size_t(i)]) { needed[size_t(i)] = 1; first.push_back(i); } };
    for (const char* p : VITAL) need(p);
    for (const char* c : CORNERS) for (const char* p : VITAL_CORNER) need(std::string(p)+"."+c);
    for (const char* p : FIRING) need(p);
    const auto word = [&](int i, const char* other) { return harm[size_t(i)] ? fault(i).str() : part(i).name+other; };
    for (const int i : first) if (!on[size_t(i)]) tell(true, i, word(i, " is missing"));
    for (size_t i = 0; i < on.size(); i++) if (!on[i] && !needed[i]) tell(false, int(i), word(int(i), " is not fitted"));
    std::vector<int> hurt_; for (size_t i = 0; i < on.size(); i++) if (harm[i] && on[i]) hurt_.push_back(int(i)); std::stable_sort(hurt_.begin(), hurt_.end(), [&](int x, int y) { return harm[size_t(x)]->nth < harm[size_t(y)]->nth; });
    for (const int i : hurt_) { const Harm::Kind k = harm[size_t(i)]->kind; tell((k == Harm::Burst || k == Harm::Broken) && !GLASS.count(part(i).kind) && !LIMPS.count(part(i).kind), i, fault(i).str()); }
    enum { Lost, Snapped, Out, Loose, Stretched, Tired, Tight }; static constexpr const char* WORD[7][2] = {{"lost", "lost"}, {"broken", "broken"}, {"out", "not fitted"}, {"loose", "below the specified torque"}, {"stretched", "permanently stretched"}, {"tired", "showing fatigue damage"}, {"tight", "above the specified torque"}};
    for (size_t i = 0; i < on.size(); i++) {
        if (!on[i]) continue;
        const Part& p = part(int(i)); std::vector<int> n[7];
        for (const int f : p.fasteners) {
            const Turned& v = screws[size_t(f)]; const double q = v[1]/screw(f).clamp; const int k = v[3] < 0 ? Lost : v[3] == 0 ? Snapped : v[0] <= 0 ? Out : v[3] < .999 ? Stretched : q < .8 ? Loose : q > 1.2 ? Tight : -1;
            if (k >= 0) n[k].push_back(f);
            if (v[3] > 0 && tired[size_t(f)].value_or(0.) >= TIRED) n[Tired].push_back(f);
        }
        for (int k = 0; k < 7; k++) {
            std::vector<std::pair<std::string, std::vector<int>>> groups;
            for (const int f : n[k]) {
                std::string name = screw(f).name; for (char& c : name) c = char(std::tolower(c)); auto g = std::find_if(groups.begin(), groups.end(), [&](const auto& x) { return x.first == name; });
                if (g == groups.end()) { groups.push_back({name, {}}); g = groups.end()-1; } g->second.push_back(f);
            }
            for (const auto& [label, ids] : groups) {
                Json names = Json::list(); for (const int f : ids) names.push(screw(f).id);
                Json x = found(false, p.id, p.name+": "+to_s(int(ids.size()))+" "+label+(ids.size() > 1 ? "s " : " ")+WORD[k][1]); x["screws"] = std::move(names); if (const char* e = effect(*this, WORD[k][0], ids)) x["effect"] = e; warn.push(std::move(x));
            }
        }
        if (worn[i] > .7 && !lasting(p.kind)) tell(false, int(i), p.name+say(" is %.0f%% worn", worn[i]*100));
    }
    Json old = wear_found(); for (Json& x : old.list_()) warn.push(std::move(x));
    if (flat()) tell(true, id("battery"), "The battery is flat");
    for (const auto& [p, n] : {std::pair("steering_column", int(joint::column)), std::pair("rack", int(joint::rack))}) if (j[size_t(n)].v[3] <= 0 && has(p)) tell(true, id(p), "The steering is not connected");
    const size_t before = stop.size(); unsupported(*this, s, j, stop); const bool weak = stop.size() > before, stands = !stop.size(); Sheet sheet;
    try { sheet = stand(s, j); } catch (const std::invalid_argument& e) { if (!weak) stop.push(found(true, {}, e.what())); }
    const auto [use, give, minutes] = current(); const double full = lifted(FIRING_PRESSURE);
    for (int k = 0; k < 2; k++) if (const int h = id(std::string("head.")+"lr"[k]); on[size_t(h)]) if (const double held = seal(*this, k); COMPRESSION/FIRING_PRESSURE*full <= held && held < full) tell(false, h, part(h).name+" will leak at full power");
    if (give < use) tell(false, id("alternator"), say("The alternator gives %.0f A and the car uses %.0f A. The battery lasts %.0f minutes", give, use, minutes));
    const auto* toe = sheet.find("toe");
    for (int k = 0; k < 4; k++) {                                      // the outer face of the tyre against the edge of the arch, both measured from the middle of the car
        const std::string c = CORNERS[k]; double over = body().half_track[k/2]+knob("spacer."+c)*1e-3+s.tyre_width[k]/2-book::shells::LIMIT[k < 2 ? "front" : "rear"].d(); if (has("arch."+c)) over -= now("arch."+c)["wide"];
        if (has(k < 2 ? "front_clam" : "rear_clam") && has("tyre."+c) && has("rim."+c) && over > 1e-6) tell(true, id("arch."+c), say("The %s tyre stands %.0f mm too far out and cuts into its arch. Fit the wide arch, a thinner spacer or a narrower rim", PLACE[k], over*1000));
        if (toe && std::fabs((*toe)[size_t(k)]) > CROOKED) tell(true, id("rim."+c), say("The %s wheel points %.0f degrees %s", PLACE[k], std::fabs((*toe)[size_t(k)]), (*toe)[size_t(k)] > 0 ? "in" : "out"));
    }
    for (int n = 1; n <= 8; n++) {
        if (s.valve_hit_rpm[n-1] != 1) continue;
        std::string q; for (const char* v : VALVES) if (q.empty() && has("valve."+to_s(n)+v) && held(to_s(n)+v) < 0) q = to_s(n)+v;
        if (!q.empty()) tell(false, id("valve."+q), part(id("valve."+q)).name+" hangs loose in its guide. It will drop on the piston"); else tell(false, id("piston."+to_s(n)), "Cylinder "+to_s(n)+": the engine binds when it is turned by hand, because a valve touches the piston");
    }
    if (gallery) {
        std::vector<double> bar; for (const double x : gallery->pressure) bar.push_back(x*1e-5); sheet.set("oil_pressure", bar); double least = HUGE_VAL; for (const double x : gallery->supply_main) least = std::min(least, x); for (const double x : gallery->supply_rod) least = std::min(least, x);
        if (least < .8) tell(false, id("oil_pump"), "The crankshaft bearings do not get enough oil and will seize");
    }
    if (s.fuel[0] <= 0) tell(true, id("fuel_tank"), "There is no fuel");
    if (!stop.size() && (s.engine_health[0] < .05 || *std::max_element(std::begin(s.torque_nm), std::end(s.torque_nm)) <= 0)) tell(true, id("block"), "The engine will not run");
    if (has("block")) {
        double turn[4]; if (engine_start(row(s), turn)) throw std::invalid_argument("non-finite input");          // starts, rpm, volts, amperes
        if (!turn[0]) tell(true, id(!has("battery") ? "battery" : !has("starter") || s.starter[3] == 0 ? "starter" : "battery"), turn[1] > 5 ? say("The starter turns the engine at %.0f rpm with %.1f V. That is too weak to start it", turn[1], turn[2]) : "The starter does not turn the engine");
    }
    for (int k = 0; k < 4; k++) if (s.brake_air[k] > .05) tell(false, id(std::string("caliper.")+CORNERS[k]), std::string("Air in the ")+PLACE[k]+" brake");
    double made[7]; if (engine_rated(row(s), made)) throw std::invalid_argument("non-finite input");          // W, N m, front share of the brakes, and the torque of each brake
    const Air air = in_the_wind(s, stands); const double q = .5*1.1989*power(WIND, 2); std::vector<double> speeds; for (int g = 1; g < 8; g++) speeds.push_back(s.ratio[g] != 0 && s.final[0] != 0 ? s.limiter[0]*PI/30/(s.ratio[g]*s.final[0])*.343*3.6 : 0.);
    sheet.set("battery_minutes", minutes); sheet.set("brake_front", made[2]); sheet.set("power_kw", made[0]/1e3); sheet.set("torque_nm", made[1]); sheet.set("downforce_250", {q*air.down*air.front, q*air.down*(1-air.front)}); sheet.set("drag_area", air.drag);
    sheet.set("gear_speed", speeds); sheet.set("fuel_litres", s.fuel[0]/.745); sheet.set("wing_area", air.wing);
    Json out = Json::object({{"ready", !stop.size()}}), l = Json::object(), forces = Json::object(); for (const Sheet::Line& x : sheet.lines) { if (x.one) { l[x.name] = round(x.x[0], 4); continue; } Json v = Json::list(); for (const double y : x.x) v.push(round(y, 4)); l[x.name] = std::move(v); }
    for (int n = 0; n < JOINTS; n++) if (j[size_t(n)].n == 6) forces[t.joints[size_t(n)]] = std::vector<double>{j[size_t(n)].v[4], j[size_t(n)].v[5]};          // the limits of the joint that a screw belongs to, N
    l["joint_forces"] = std::move(forces); for (Json& x : warn.list_()) stop.push(std::move(x)); out["problems"] = std::move(stop); out["sheet"] = std::move(l); return out;
}
}
