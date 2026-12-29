// The inside of the engine as it is built: sizes of the fitted parts, what gauges read on them, and what that does. The laws are in physics/.
// Factory parts have their drawing sizes. A part that is fitted new later has its own: `off_size` draws it from the garage's seed, the part and its serial number, so it stays the
// same through every restart and has to be measured. SI units, except where a name says mm.
#include "assembly.hpp"
#include "../base/num.hpp"
#include "book/internals.hpp"
#include "book/materials.hpp"
#include "engine_sizes.hpp"
#include <algorithm>
#include <cmath>

namespace game::car {
namespace {
namespace in = book::internals;
constexpr double CHAMBER = 52.0e-6, SEALED = .0870;                    // m^3 in the head of one cylinder; bore of the gasket's fire ring, m
constexpr double RECESSION = .4;                                       // mm that a valve has sunk into its seat when it is worn out
constexpr double VALVE_LENGTH = .102;
constexpr double HOT_I = 110., HOT_E = 230., HEAD_HOT = 100.;          // C, mean of a valve stem and of the head around it (estimates)
constexpr double CENTRE_I = 470., CENTRE_E = 250.;                     // crank degrees after firing dead centre where the cam is at full lift
// Greatest error of a new part, triangular about the drawing size (machining tolerances of engine parts, Heywood and workshop manuals; estimates): mm of deck height, cm^3 of a chamber,
// um of journals, bores and shells, mm of ring gap, g that a new piston or rod weighs over the drawing at most, mm at the valve tip, shares of the spring's rate and preload, crank degrees at a cam sprocket
namespace off { constexpr double deck = .04, chamber = .5, journal = 6., rod_bore = 6., main_bore = 8., shell = 2., ring = .03, piston = 6., rod = 8., tip = .06, rate = .03, load = .04, key = 3.; }
struct Journal { double diameter, width, feed; };                      // m; oil conductance, flow = k c^3 p/mu: half a groove, Poiseuille, and a drilled hole (Martin and Lee 1983)
constexpr Journal MAIN{MAIN_DIAMETER, MAIN_WIDTH, 2.95}, PIN{.050, .017, .34};
constexpr double CAP_DOWN = 1.0e9, CAP_SIDE = .5e9;                    // N/m of the bolts of a main cap once it lifts or slides (two M12, estimate)
constexpr double PUMP = 8e-6*.80, RELIEF = 5.5e5;                      // m^3 a turn, Pa
constexpr double HEAD_OIL = 4.0e-6, JET = .79e-6;                      // m^2 of the holes to heads and turbochargers, and of one piston jet of 1 mm (estimates)
constexpr double BOBWEIGHT = .588;                                     // kg at the crank radius that the counterweights take off for each rod: what turns and half of what goes up and down, as delivered
// What is left of the oil or water when this seal is missing (estimates): a drain hole empties the sump, a cover only weeps.
constexpr std::pair<const char*, double> OIL_SEALS[] = {{"crank_seal.f", .5}, {"crank_seal.r", .5}, {"sump_gasket", .3}, {"timing_cover_gasket", .6}, {"cam_cover_gasket.l", .7}, {"cam_cover_gasket.r", .7}, {"drain_washer.1", .8}, {"drain_washer.2", .8}};
const double LASH_I = in::LASH["i"].d(), LASH_E = in::LASH["e"].d(), SHIM = in::SHIM.d(), SPRING_HEIGHT = in::SPRING_HEIGHT.d(), FLOAT = in::FLOAT.d(), RAW = in::RAW.d();
const double GAP[2] = {in::RING_GAP[0].d(), in::RING_GAP[1].d()}, CLEAR[2] = {in::BEARING["main"].d(), in::BEARING["rod"].d()}, HEAD_SIZE[2] = {in::VALVE["i"]["size"].d(), in::VALVE["e"]["size"].d()};
double lash_of(const std::string& q) { return q[1] == 'i' ? LASH_I : LASH_E; }
std::string upper_shell(int b) { return b < 5 ? "main_shell."+to_s(b+1) : "rod_shell."+to_s(b-4); }
Num clipped(Num v, const Num& a, const Num& b) { if (a > v) v = a; if (b < v) v = b; return v; }
double coil(const Data& d) { return book::materials::coil_rate(d["wire"], d["coil"], d["active"]).d(); }
std::string lower(std::string s) { for (char& c : s) if (c >= 'A' && c <= 'Z') c = char(c+32); return s; }
}
void Assembly::renew(int i) { serial[size_t(i)]++; for (const int a : part(i).bare) set[size_t(a)] = t.knobs[size_t(a)].usual; }          // a new one: it has a size of its own, and its settings start in the middle
// ---------- valvetrain ----------
// Cold clearance in mm between the cam's base circle and the tappet, negative when the shim holds the valve open.
double Assembly::lash(const std::string& q) const {
    const std::string v = "valve."+q; const double gap = lash_of(q)-off::tip*off_size(v, "tip")-RECESSION*std::max(age_of(v), age_of("valve_seat."+q))+.10*age_of("shim."+q)+.08*age_of("tappet."+q)-(knob("shim."+q)-SHIM); return gap+(has("shim."+q) ? 0. : knob("shim."+q));
}
int Assembly::held(const std::string& q) const {                       // 1 when spring and keepers hold the valve, 0 without a valve or its seat, -1 when nothing holds it up
    if (!has("valve."+q) || !has("valve_seat."+q) || hurt("valve."+q) > .5) return 0;          // a bent or burnt valve no longer shuts
    return has("retainer."+q) && has("valve_spring."+q) && has("keeper."+q+"a") && has("keeper."+q+"b") ? 1 : -1;
}
std::array<double, 2> Assembly::spring(const std::string& q) const {   // rate N/m, and N on the seat
    const int i = id("valve_spring."+q); const Data& d = now(i); const double rate = coil(d)*(1+off::rate*off_size(i, "rate")), sunk = has("spring_seat."+q) ? 0. : .0015;          // without its washer the spring stands lower in the head
    return {rate, rate*std::max(0., d["free"]-SPRING_HEIGHT-sunk)*(1+off::load*off_size(i, "load"))*(1-.12*worn[size_t(i)])};
}
double Assembly::warm_lash(const std::string& q) const { return lash(q)*1e-3-VALVE_LENGTH*(now("valve."+q)["growth"]*((q[1] == 'i' ? HOT_I : HOT_E)-20)-23e-6*(HEAD_HOT-20)); }          // m at working temperature: the stem outgrows the head around it, or the other way round
double Assembly::cam_angle(char s, const std::string& cam) const {     // crank degrees by which a camshaft opens its valves late
    // A chain without its tensioner or guide hangs slack: the cams run late by 6 and 3 degrees (estimates). A worn one is 3 degrees longer.
    const std::string sprocket = "cam_sprocket_"+cam+"."+s; const double tensioner = has("chain_tensioner"), guide = has("chain_guide");
    const double slack = 6.*(1-tensioner)+3.*(1-guide)+3.*age_of("timing_chain")+3.*age_of("chain_tensioner")*tensioner+2.*age_of("chain_guide")*guide+.5*age_of(sprocket);
    return slack+knob("cam_timing_"+cam+"."+s)+off::key*off_size(sprocket, "key");
}
double Assembly::volume(int n) const {                                 // space over the piston at dead centre, m^3
    const char s = bank_of(n); return CHAMBER+off::chamber*1e-6*off_size(std::string("head.")+s, "chamber"+to_s(n))+PI/4*(power(SEALED, 2)*now(std::string("head_gasket.")+s)["thick"]-power(BORE, 2)*deck(n))*1e-3-now("piston."+to_s(n))["dome"]*1e-6;
}
double Assembly::deck(int n) const { return off::deck*off_size("block", std::string("deck")+bank_of(n)); }          // mm by which the piston stands over the deck of its bank at dead centre
double Assembly::sealed(const std::string& fluid) const {              // share of the oil or water that the seals keep in
    double all = 1.; if (fluid == "oil") { for (const auto& [i, x] : OIL_SEALS) if (!has(i)) all *= x; } else { if (!has("water_pump_gasket")) all *= .4; for (int n = 1; n <= 8; n++) if (!has("core_plug."+to_s(n))) all *= 0.; }
    return all;
}
double Assembly::compression(int n) const { const double v = volume(n); return 1+PI/4*power(BORE, 2)*2*THROW/v; }
CylinderOut Assembly::cylinder(int n, const Breathing& b) const {
    const std::string c = to_s(n); const char s = bank_of(n); const auto mass = [&](const std::string& i) { return version(id(i)).mass; }; CylinderIn x{};
    for (size_t k = 0; k < 4; k++) {
        const std::string v = VALVES[k], q = c+v; const auto [rate, load] = spring(q); x.valve_state[k] = held(q); x.valve_driven[k] = has("tappet."+q) && has(std::string("cam_")+(v[0] == 'i' ? "intake." : "exhaust.")+s);
        x.valve_mass[k] = sum({mass("valve."+q), mass("retainer."+q), mass("shim."+q), mass("tappet."+q)})+2*mass("keeper."+q+"a")+mass("valve_spring."+q)/3;          // a third of a spring moves with its end (Rayleigh)
        x.valve_rate[k] = rate; x.valve_load[k] = load; x.valve_play[k] = warm_lash(q);
    }
    const auto [slide, pin] = moving(n); const auto [clamp, strong] = rod_bolts(n); const std::string piston = "piston."+c; const double crown = now(piston)["pocket"]+now(std::string("head_gasket.")+s)["thick"]-1-deck(n);
    for (size_t i = 0; i < 16; i++) { x.rpm[i] = BASE_RPM[i]; if (b.inlet) x.inlet_pressure[i] = b.inlet[i]; if (b.outlet) x.outlet_pressure[i] = b.outlet[i]; }
    x.bore[0] = BORE; x.crank_radius[0] = THROW; x.rod_length[0] = ROD; x.clearance[0] = volume(n); x.ring_gap[0] = has("ring_top."+c) ? ring_gap("top", n)*1e-3 : -1.; x.ring_gap[1] = has("ring_second."+c) ? ring_gap("second", n)*1e-3 : -1.;
    x.ring_heat[0] = b.heat+(firm("oil_jet."+c) != 0. ? 0. : .5); x.bore_growth[0] = now("block")["growth"]; x.inlet_temperature[0] = b.hot; x.octane[0] = b.octane; x.spark[0] = b.spark; x.scored[0] = hurt(piston);
    x.slide_mass[0] = slide; x.pin_mass[0] = pin; x.rod_clamp[0] = clamp; x.rod_yield[0] = strong; x.valve_diameter[0] = HEAD_SIZE[0]; x.valve_diameter[1] = HEAD_SIZE[1];
    for (size_t k = 0; k < 2; k++) {
        const std::string cam = k ? "exhaust" : "intake", i = "cam_"+cam+"."+s; const Data& d = now(i); x.cam_half[k] = radians(d["half"]); x.cam_lift[k] = d["lift"]*(1-.05*age_of(i)); x.cam_centre[k] = radians((k ? CENTRE_E : CENTRE_I)+cam_angle(s, cam)); x.pocket[k] = crown*1e-3;
    }
    return solve(x);
}
std::array<bool, 4> Assembly::meeting(int n) const {
    const CylinderOut c = cylinder(n); double first = 0.; for (const double x : c.hit_rpm) if (x > 0 && (first == 0. || x < first)) first = x;
    std::array<bool, 4> out; for (size_t v = 0; v < 4; v++) out[v] = 0 < c.hit_rpm[v] && c.hit_rpm[v] <= first+100; return out;
}
// ---------- pistons and rods ----------
// Cold end gap in mm of a ring in its bore. A new ring comes too tight and is filed.
double Assembly::ring_gap(const std::string& k, int n) const { const std::string i = "ring_"+k+"."+to_s(n); return GAP[k == "second"]-(serial[size_t(id(i))] ? RAW : 0.)+off::ring*off_size(i, "gap")+knob(i)+age_of(i)+.5*age_of("block"); }
double Assembly::ring_want(const std::string& k) const { return GAP[k == "second"]+PI*BORE*1e3*(14e-6-now("block")["growth"])*110; }          // an iron block grows less than an alloy one, so its rings need as much more gap
double Assembly::grams(bool rod, int n) const {                        // mass in g of the bare piston or rod
    const int i = id((rod ? "con_rod." : "piston.")+to_s(n)); return version(i).mass*1e3+(serial[size_t(i)] ? (rod ? off::rod : off::piston)*(1+off_size(i, "mass"))/2 : 0.)-knob((rod ? "rod_trim." : "piston_trim.")+to_s(n));
}
std::pair<double, double> Assembly::moving(int n) const {              // a third of a rod counts with the piston
    const std::string q = to_s(n); Sum s; for (const char* k : {"wrist_pin.", "ring_top.", "ring_second.", "ring_oil."}) if (const int i = id(k+q); on[size_t(i)]) s.add(version(i).mass);
    const double rest = s.value()+.0005*(has("pin_clip."+q+"f")+has("pin_clip."+q+"r")), piston = grams(false, n)*1e-3*has("piston."+q), rod = grams(true, n)*1e-3*has("con_rod."+q); return {piston+rest+rod/3, rod*2/3+.018*has("rod_shell."+q+"u")};
}
std::pair<double, double> Assembly::rod_bolts(int n) const {           // clamp and yield load in N of the two bolts, zero when cap or wrist pin is missing
    const std::string q = to_s(n); if (!has("rod_cap."+q) || !has("wrist_pin."+q)) return {0., 0.};
    Sum a, b; for (const int i : part(id("rod_cap."+q)).fasteners) if (holds(i)) { const Turned& v = screws[size_t(i)]; a.add(v[1]); b.add(screw(i).yield*std::min(1., v[0]/(.6*screw(i).turns))); }
    return {a.value(), b.value()};
}
// Share in % of the test air that cylinder n loses, against the .040 in master orifice of a leak-down tester (FAA AC 43.13-1B).
double Assembly::leak_down(int n) const {
    const std::string c = to_s(n), gasket = std::string("head_gasket.")+bank_of(n); Sum s; for (const std::string k : {"top", "second"}) s.add(1/power(has("ring_"+k+"."+c) ? .86*.0005*std::max(.01, ring_gap(k, n))*1e-3 : 13.5e-6, 2));
    double hole = 1/std::sqrt(s.value())+4e-6*hurt("piston."+c); for (const char* v : VALVES) { const std::string q = c+v; const double open = !held(q) ? .01 : has("tappet."+q) ? std::max(0., -lash(q))*1e-3 : 0.; hole += PI*HEAD_SIZE[v[0] == 'e']*open*.7; }
    hole += 2e-6*std::max(0., 2*age_of(gasket)-1); if (hurt(gasket) != 0.) hole += 5e-6*hurt(gasket);
    return 100*(1-1/(1+power(hole/(.86*PI/4*power(.001016, 2)), 2)));
}
// ---------- crank, bearings and oil ----------
double Assembly::clearance(int b) const {                              // cold oil clearance in mm across the journal, with its cap bolted down
    const bool main = b < 5; const std::string q = to_s(main ? b+1 : b-4), shell = upper_shell(b); const double journal = off_size("crankshaft", main ? "main"+q : "pin"+to_s((b-4+1)/2));
    double um = (main ? off::main_bore*off_size("block", "bore"+q) : off::rod_bore*off_size("con_rod."+q, "bore"))-off::journal*journal+15*age_of("crankshaft");
    for (const char* h_ : {"u", "l"}) { const std::string i = shell+h_; um += has(i) ? 30*age_of(i)-knob(i)-off::shell*off_size(i, "wall") : 1500; }          // 1.5 mm of steel is missing
    return CLEAR[!main]+um*1e-3;
}
double Assembly::end_float() const {                                   // play along the crank in mm, cold
    Sum s; for (const char* i : {"thrust_washer.f", "thrust_washer.r"}) s.add(has(i) ? -knob(i)-.015*off_size(i, "wall")+.1*age_of(i) : 2.3); return FLOAT+s.value()+.04*off_size("crankshaft", "cheeks");
}
OilOut Assembly::oil_supply(double temperature, double litres, const std::array<double, 13>& gaps, bool dry) const {
    OilIn x{}; for (size_t i = 0; i < 5; i++) x.rpm[i] = BEARING_RPM[i];
    x.pump[0] = PUMP*firm("oilpump")*double(has("oil_pickup") && !dry)*(.5+.5*has("oil_filter")*oil_filter_flow())*(1-.25*age_of("oil_pump")); x.relief[0] = RELIEF; for (size_t b = 0; b < 13; b++) { x.feed[b] = b < 5 ? MAIN.feed : PIN.feed; x.clearance[b] = std::min(gaps[b], 1e-3); }
    // Below two litres the pickup draws air. A leaking crank, jet or line empties the sump, which `litres` tells.
    Sum jets; for (int n = 1; n <= 8; n++) jets.add(firm("oil_jet."+to_s(n)) != 0. ? JET : 12e-6);
    int open = 0; for (const char* i : {"oil_plug.1", "oil_plug.2", "oil_plug.3"}) open += !has(i);
    x.holes[0] = HEAD_OIL*(1+.5*cap_wear())+60e-6*open; x.jets[0] = jets.value(); x.radius[0] = .030; x.air[0] = clip(litres/2, 0., 1.); x.oil_temperature[0] = temperature; const auto v = oil_type(); x.viscosity40[0] = v[0]; x.viscosity100[0] = v[1]; return solve(x);
}
// The 13 bearings of the crankshaft at one oil temperature, one after the other, so that a race can go on in between.
bool FilmRun::step(const Assembly& a) {
    const auto open = [&](int b) {
        // A cap is pressed on by two bolts from below and held by two from the sides. What the load has over them opens the bearing.
        // Below three tenths of its preload the cap can leave its seat, by up to .3 mm under the bolt heads (estimate). Oily faces hold .12.
        const BearingOut r = film(a, b); const auto& ids = a.part(a.id("main_cap."+to_s(b+1))).fasteners; Sum down_, side_, want; for (size_t k = 0; k < ids.size(); k++) { const double c = a.holds(ids[k]) ? a.screws[size_t(ids[k])][1] : 0.; (k < 2 ? down_ : side_).add(c); if (k < 2) want.add(a.screw(ids[k]).clamp); }
        const double down = down_.value(), wide = 3e-4*std::max(0., 1-down/(.3*want.value()))+std::max(0., r.peak_down[0]-down/.8)/CAP_DOWN+std::max(0., r.peak_side[0]-.12*down-side_.value()/.8)/CAP_SIDE; if (wide > 5e-7) wider[size_t(b)] = gaps[size_t(b)]+round(wide/2, 7);
    };
    if (at == 0) {
        const double warm = .5*MAIN.diameter*(a.now("block")["growth"]-11e-6)*80;          // the block outgrows a steel journal
        for (int b = 0; b < 13; b++) gaps[size_t(b)] = std::max(2e-6, a.clearance(b)*.5e-3+(b < 5 ? warm : 0.));
        if (a.has("crankshaft")) { const auto& f = a.now("crankshaft").at("fires").x; std::copy_n(f.begin(), 8, fires.begin()); }
        for (double& p : charge) p = std::max(.5e5, 4e3*round(p/4e3));
        for (double& w : late) w = round(w, 2);
        for (int n = 1; n <= 8; n++) if (a.has("con_rod."+to_s(n)) && a.has("piston."+to_s(n))) { const auto [x, y] = a.moving(n); rods[size_t(n-1)] = {round(x, 5), round(y, 5)}; } else rods[size_t(n-1)] = {-1., -1.};
        ratio = -HUGE_VAL; for (int n = 1; n <= 8; n++) ratio = std::max(ratio, a.compression(n));
        out.supply = a.oil_supply(temperature, litres, gaps, dry); wider = gaps;
    }
    if (at < 5) { open(at++); return true; }          // the loads do not depend on the gaps. An open bearing lets the oil out that the others need
    if (at == 5 && wider != gaps) { gaps = wider; out.supply = a.oil_supply(temperature, litres, gaps, dry); }
    const int b = at++-5; out.each[size_t(b)] = film(a, b); return at < STEPS;
}
BearingOut FilmRun::film(const Assembly& a, int b) const {
    constexpr double cap = .124+.036; const auto oil = a.oil_type(); const bool main = b < 5; const Journal& j = main ? MAIN : PIN; BearingIn x{}; int ns[4] = {0, 0, 0, 0}, count = 0; if (main) { const int q = b+1; for (int n = 2*q-3; n <= 2*q; n++) if (n >= 1 && n <= 8) ns[count++] = n; } else ns[count++] = b-4;
    for (int i = 0; i < 4; i++) {
        const size_t k = size_t(i); const int n = ns[i]; const auto r = n ? rods[size_t(n-1)] : std::array{-1., -1.}; x.slide_mass[k] = r[0]; x.pin_mass[k] = r[0] >= 0 ? r[1]+cap : -1.;
        if (n && main) { x.fires[k] = fires[size_t(n-1)]*PI/2; x.bank[k] = n%2 ? -PI/4 : PI/4; }          // the load of a rod bearing does not depend on where the cylinder stands
    }
    for (size_t i = 0; i < 5; i++) { x.rpm[i] = BEARING_RPM[i]; x.charge[i] = charge[i]; x.late[i] = late[i]; x.pressure[i] = out.supply.pressure[i]; x.supply[i] = main ? out.supply.supply_main[i] : out.supply.supply_rod[i]; }
    x.bore[0] = BORE; x.crank_radius[0] = THROW; x.rod_length[0] = ROD; x.compression[0] = ratio; x.main[0] = main; x.balance[0] = BOBWEIGHT+cap; x.radius[0] = j.diameter/2; x.length[0] = j.width; x.clearance[0] = gaps[size_t(b)]; x.feed[0] = j.feed;
    x.oil_temperature[0] = temperature; x.viscosity40[0] = oil[0]; x.viscosity100[0] = oil[1]; x.additives[0] = double(!dry)*(1-.6*a.age_of("engine_oil_type")); return solve(x);
}
Films Assembly::bearings(double litres, std::array<double, 5> charge, double temperature, bool dry, std::array<double, 5> late) const {
    FilmRun r; r.litres = litres; r.charge = charge; r.late = late; r.temperature = temperature; r.dry = dry; while (r.step(*this)) {} return r.out;
}
double Assembly::oil_litres() const { return has("sump") && has("engine_oil_type") ? knob("oil_level")*tight("oil")*sealed("oil")*std::max(0., 1-3*hurt("oil_cooler")) : 0.; }          // oil that stays in: a loose joint, a missing crank seal or an open jet lets it out
// ---------- measuring ----------
Assembly::Reading Assembly::inside(const Gauge& g) const {
    const std::string &k = g.kind, &q = g.place; const auto is = [&](double x) { return Reading{x, g.low, g.high}; }; const auto ends = [&](std::string_view s) { return k.size() >= s.size() && k.compare(k.size()-s.size(), s.size(), s) == 0; }; const auto starts = [&](const char* s) { return k.rfind(s, 0) == 0; };
    if (k == "lash") return is(lash(q));
    if (k == "spring_load") {
        const Data& v = now("valve_spring."+q); const auto [rate, seat] = spring(q); double load = seat; const double want = coil(v)*(v["free"]-SPRING_HEIGHT); if (!has("spring_seat."+q)) load += .0015*rate;          // the tester has its own seat
        return {load, Num(round(.96*want), true), Num(round(1.04*want), true)};
    }
    if (starts("lobe_centre_")) { const double late = cam_angle(q[0], k.substr(12)); return is(110+(ends("intake") ? late : -late)); }          // inlet after, exhaust before the dead centre between them
    if (starts("ring_gap_")) { const std::string r = k.substr(9); const double w = ring_want(r)-GAP[ends("second")]; return {ring_gap(r, std::stoi(q)), round(g.low+w, 2), round(g.high+w, 2)}; }
    if (ends("_mass")) { const double want = version(g.part).mass*1e3; return {grams(k == "rod_mass", std::stoi(q)), round(want-.6, 1), round(want+.6, 1)}; }
    if (k == "bearing_clearance") return is(clearance(std::stoi(q.substr(q[0] == 'm' ? 4 : 3))+(q[0] == 'm' ? -1 : 4)));
    if (k == "crank_end_float") return is(end_float());
    if (k == "chamber_volume") return is(CHAMBER*1e6+off::chamber*off_size(g.part, "chamber"+q));
    if (k == "deck_height") return is(deck(std::stoi(q)));
    if (starts("valve_gap_")) {
        const size_t a = ends("intake") ? 0 : 2; double least = HUGE_VAL; for (int n = q == "l" ? 1 : 2; n < 9; n += 2) if (has("piston."+to_s(n))) { const CylinderOut c = cylinder(n); least = std::min({least, c.valve_gap[a], c.valve_gap[a+1]}); }
        if (least == HUGE_VAL) throw std::invalid_argument("min() iterable argument is empty");
        return is(1e3*least);
    }
    if (k == "leak_down") return is(leak_down(std::stoi(q)));
    throw std::invalid_argument("Nothing to measure");
}
Json Assembly::do_measure(const Json& op) {                            // puts a gauge on something. The answer is `measured`; the sizes themselves are never told otherwise
    const Json& name = op.get("id"); const int n = name.is_text() ? t.gauge.find(name.str()) : -1; if (n < 0) throw std::invalid_argument("Nothing to measure");
    const Gauge& g = t.gauges[size_t(n)]; for (const int i : g.on) if (!on[size_t(i)]) throw std::invalid_argument("Fit "+lower(part(i).name)+" first");
    for (const int i : g.off) if (on[size_t(i)]) throw std::invalid_argument("Remove "+lower(part(i).name)+" first");
    if (!std::count(g.off.begin(), g.off.end(), g.part) && !on[size_t(g.part)]) throw std::invalid_argument(part(g.part).name+" is not fitted");
    const Reading r = reading(g); Num x(round(r.x/g.step)*g.step, g.step.whole); x.v = round(x.v, 4)+0.; Json out = changed();
    out["measured"] = Json::object({{"id", g.id}, {"value", x.json()}, {"unit", g.unit}, {"low", r.low.json()}, {"high", r.high.json()}, {"ok", r.low-1e-9 <= x && x <= r.high+1e-9}}); return out;
}
// ---------- the crew ----------
double Assembly::best_shim(const std::string& q) const {               // the graded shim that brings the valve nearest to its lash
    const Knob& a = t.knobs[size_t(t.knob.at("shim."+q))]; const double x = knob("shim."+q)+lash(q)-lash_of(q); return round(clip(a.least+round((x-a.least)/a.step)*a.step, a.least, a.most), 4);
}
std::vector<std::pair<int, Num>> Assembly::matched(int i) const {      // settings that suit the parts next to it, for the crew to make while it is still in reach
    const Part& p = part(i); const std::string &k = p.kind, &q = p.place; std::vector<std::pair<int, Num>> out; const auto now_ = [&](const std::string& a) { return set[size_t(t.knob.at(a))]; }; const auto put = [&](const std::string& a, Num v) { out.emplace_back(t.knob.at(a), v); };
    if (k == "shim" && std::fabs(lash(q)-lash_of(q)) > .026) put(p.id, best_shim(q));
    if ((k == "ring_top" || k == "ring_second") && has("block")) { const std::string r = k.substr(5); const double tight_ = ring_want(r)-ring_gap(r, std::stoi(q)); if (tight_ > .02) { const Num most = t.knobs[size_t(t.knob.at(p.id))].most, v = knob(p.id)+round(tight_, 2); Num x = v < most ? v : most; if (!x.whole) x.v = round(x.v, 4); put(p.id, x); } }
    if ((k == "main_shell" || k == "rod_shell") && q.back() == 'l') {
        const int n = std::stoi(q), b = k == "main_shell" ? n-1 : n+4; const double over = (clearance(b)-CLEAR[b >= 5])*1e3;
        if (std::fabs(over) > 4 && has(upper_shell(b)+"u") && has(upper_shell(b)+"l")) { const Num had = now_(p.id); Num x = clipped(Num(had.v+3*round(over/3), had.whole), Num(-12, true), Num(12, true)); if (!x.whole) x.v = round(x.v, 4); put(p.id, x); }
    }
    if (p.id == "thrust_washer.r" && !(.10 <= end_float() && end_float() <= .20) && has("thrust_washer.f")) put(p.id, round(clip(knob(p.id)+.025*round((end_float()-FLOAT)/.025), -.10, .15), 4));
    if ((k == "piston" || k == "con_rod") && serial[size_t(i)]) { const bool rod = k == "con_rod"; const double over = grams(rod, std::stoi(q))-version(i).mass*1e3; const std::string a = (rod ? "rod_trim." : "piston_trim.")+q; if (over > .3) put(a, knob(a)+round(over*2)/2); }
    return out;
}
// ---------- running ----------
void Assembly::overlay(int b, double share) {                          // without any lining it has seized on the journal
    for (const char* h_ : {"u", "l"}) { const int i = id(upper_shell(b)+h_); if (on[size_t(i)]) { double& w = worn[size_t(i)]; w = std::min(1., w+share); if (w >= 1) mark(i, Harm::Scored, 1.); } }
    if (share >= 1 && has("crankshaft")) mark(id("crankshaft"), Harm::Scored, 1.);
}
}
