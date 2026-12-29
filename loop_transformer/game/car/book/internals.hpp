// The inside of the engine: what turns, slides, seals and measures a few hundredths of a millimetre.
//
// Masses are those of parts of this size in steel, alloy or titanium; where a figure is an estimate the comment says so. `carrier` names the
// part that something travels on when that comes off the car: valves stay in their head, a piston stays on its rod.
#pragma once
#include "materials.hpp"
#include "book.hpp"
namespace game::book::internals {
using materials::coil_mass;
inline V valvetrain(Book& b, const Fn& E, const Fn& bank, V g, V s, V, V firsts, const Fn& z_of);
inline V shell(Book& b, V id, V name, V mass, V pos, V radius, V length, V needs, V up, V explode, const Fn& E);
inline void block(Book&, const Fn& E);
inline void bottom(Book& b, const Fn& E, V mains, V y);
inline V lower_shell(Book& b, const Fn& E, V i, V z, V y);
inline void pickup(Book& b, const Fn& E);
inline void piston(Book& b, const Fn& E, V n, V s, V pos, V big, V ax, V z, V rad);
inline void head_bolts(Book& b, const Fn& E, const Fn& bank, V g, V s, V n, V zs);
inline V cam_caps(Book& b, const Fn& E, const Fn& bank, V g, V s, V n, V cam, V d, V zs);
inline void sections(Book& b, V ids);
inline void gauges(Book& b, V firsts, V s);
inline const V VALVES = L("i1", "i2", "e1", "e2");        // inlet front and rear, exhaust front and rear
inline const V SPRING_HEIGHT = .036;        // m from the washer to the retainer with the valve shut
inline const V SHIM = 2.5;        // mm, middle shim and cold lash
inline const V LASH = D("i"_k = .20, "e"_k = .30);
inline const V HEAD = 22.1;        // kg of a bare head with its valves, springs and caps
inline const V VALVE = D("i"_k = D("size"_k = .033, "name"_k = "Intake"), "e"_k = D("size"_k = .028, "name"_k = "Exhaust"));
inline V r5(V v) { return each(v, [&](V x) { return round(real(x), 5); }); }
// Turn about Z that brings a shape's own Y onto the line from a to b, both in one plane across the car.
inline V tilt(V a, V b) { return L(0, 0, round(atan2(a[0]-b[0], b[1]-a[1]), 5)); }
// Everything of one bank between the combustion chamber and the camshafts.
inline V valvetrain(Book& b, const Fn& E, const Fn& bank, V g, V s, V, V firsts, const Fn& z_of) {
    V head = F("head.", s); V masses = L(); V ax = L(g*.7071, .7071, 0);
    const Fn P = Fn([&](Args a_) -> V {
        V id = a_("id"), name = a_("name"), mass = a_("mass"), pos = a_("pos"), mesh = a_("mesh"), needs = a_("needs"), k = a_.rest(); a_.done();
        E(id, name, mass, r5(pos), mesh, needs, "explode"_k = k.pop("explode", L(.58*g, .72, 0)), rest(k)); b.parts[id].set("carrier", head); masses.append(b.parts[id]["mass"]); return id;
    });
    V last = L();
    for (const V& cyl : iter(firsts)) {
        for (const V& v : iter(VALVES)) {
            V k = v[0]; V side = V(k == "i" ? -1 : 1); V z = z_of(cyl)+(v[1] == "1" ? .0185 : -.0185); V foot = bank(g, .2545, side*.018); V top = bank(g, .375, side*.045);
            V L_ = dist(foot, top); const auto at = [&](V t) -> V { return L(all(each(L(0, 1), [&](V j) { return foot[j]+(top[j]-foot[j])*t/L_; })), z); }; V rot = tilt(foot, top); V size = VALVE[k]["size"]; V q = F(cyl, v);
            V who = F("cylinder ", cyl, ", ", VALVE[k]["name"].lower(), " ", V(v[1] == "1" ? "front" : "rear")); V steel = V(k == "i" ? .050 : .044);
            V seat = P("valve_seat."+q, F("Valve seat, ", who), .018, at(-.003), D("shape"_k = "ring", "radius"_k = size/2+.002, "inner"_k = size/2-.003, "width"_k = .006, "finish"_k = "iron"), L(head), "rot"_k = rot);
            V valve = P("valve."+q, F("Valve, ", who), 0, at(.047), D("shape"_k = "group", "parts"_k = L(D("shape"_k = "rod", "radius"_k = .003, "length"_k = .094, "finish"_k = "steel"), D("shape"_k = "rod", "radius"_k = size/2, "length"_k = .003, "at"_k = L(0, -.0465, 0), "finish"_k = "steel"))), L(head, seat), "rot"_k = rot,
                "variants"_k = L(L("steel", "Steel valve", steel, "", D("growth"_k = V(k == "i" ? 12e-6 : 17e-6))), L("titanium", "Titanium valve", round(steel*.58, 4), "Lighter, so it follows the cam to higher revs", D("growth"_k = 9e-6))));
            V seal = P("valve_seal."+q, F("Valve stem seal, ", who), .003, at(.045), D("shape"_k = "ring", "radius"_k = .006, "inner"_k = .003, "width"_k = .010, "finish"_k = "rubber"), L(valve), "rot"_k = rot);
            V washer = P("spring_seat."+q, F("Valve spring washer, ", who), .006, at(.0525), D("shape"_k = "ring", "radius"_k = .0145, "inner"_k = .007, "width"_k = .0015, "finish"_k = "steel"), L(head), "rot"_k = rot);
            V springs = collect([&](V& out_) { for (const V& row_ : iter(L(L("standard", "Standard spring", .0038, 5.67, .04413, ""), L("race", "Stiff race spring", .0040, 5.86, .04468, "Follows the cam to about 10,000 rpm, more friction"), L("light", "Light spring", .0036, 5.41, .04396, "Less friction, the valves float early")))) { const V i = row_[0], nm = row_[1], w = row_[2], a = row_[3], free = row_[4], note = row_[5]; out_.append(L(i, nm, round(coil_mass(w, .0225, a+2), 4), note, D("wire"_k = w, "coil"_k = .0225, "active"_k = a, "free"_k = free))); } });
            V spring = P("valve_spring."+q, F("Valve spring, ", who), 0, at(.0713), D("shape"_k = "spring", "radius"_k = .01125, "wire"_k = .0038, "length"_k = .036, "coils"_k = 6, "finish"_k = "steel"), L(washer, seal), "rot"_k = rot, "variants"_k = springs);
            V retainer = P("retainer."+q, F("Spring retainer, ", who), .009, at(.0905), D("shape"_k = "ring", "radius"_k = .0125, "inner"_k = .0045, "width"_k = .003, "finish"_k = "steel"), L(spring, valve), "rot"_k = rot);
            V keepers = L();
            for (const V& row_3 : iter(L(L("a", 1), L("b", -1)))) {
                const V half = row_3[0], e = row_3[1];
                V c = at(.0915); keepers.append(P(F("keeper.", q, half), F("Keeper ", half.upper(), ", ", who), .0012, L(c[0], c[1], c[2]+.0032*e), D("shape"_k = "box", "size"_k = L(.007, .006, .003), "finish"_k = "steel"), L(retainer, valve), "rot"_k = rot));
            }
            V shim = P("shim."+q, F("Lash shim, ", who), .004, at(.0955), D("shape"_k = "rod", "radius"_k = .0045, "length"_k = .0025, "finish"_k = "steel"), keepers, "rot"_k = rot);
            b.adjust(shim, F("Shim thickness, ", who), shim, at(.0975), ax, "shim", "mm", 2.0, 3.0, .025, SHIM); b.adjusters[shim].set("bare", true);
            last.append(L(k, P("tappet."+q, F("Bucket tappet, ", who), .026, at(.0985), D("shape"_k = "tube", "radius"_k = .0155, "inner"_k = .0135, "length"_k = .022, "finish"_k = "steel"), L(shim, head), "rot"_k = rot)));
        }
    }
    return L(masses, last);
}
inline const V BEARING = D("main"_k = .050, "rod"_k = .045);        // mm of oil clearance across the journal, cold: .0008 to .0009 of the diameter (Mahle and Clevite: .0007 to .001)
inline const V FLOAT = .15;        // mm of play along the crank (.10 to .20: .004 to .008 in, usual for V8 engines)
inline V shell(Book& b, V id, V name, V mass, V pos, V radius, V length, V needs, V up, V explode, const Fn& E) {
    V y = L(-up[1], up[0], 0); V path = each(L(L(.02, -1), L(.71, -.71), L(1, 0), L(.71, .71), L(.02, 1)), [&](V c, V k) { return r5(L(up[0]*radius*c+y[0]*radius*k, up[1]*radius*c+y[1]*radius*k, 0)); });
    E(id, name, mass, r5(pos), D("shape"_k = "belt", "path"_k = path, "width"_k = length, "thickness"_k = .0018, "finish"_k = "steel"), needs, "explode"_k = explode, "size"_k = L(2*radius, radius, length), "com"_k = r5(pos));
    b.adjust(id, "Thickness grade, "+name[0].lower()+slice(name, 1), id, pos, up, "shim", "um", -12, 12, 3, 0); b.adjusters[id].set("bare", true); return id;
}
// What is pressed or screwed into the bare block for good.
inline void block(Book&, const Fn& E) {
    V z, g; for (const V& k : iter(range(8))) {
        g = V(mod(k, 2) == 0 ? 1 : -1); z = L(-.62, -.735, -.85, -.965)[floordiv(k, 2)];
        E(F("core_plug.", k+1), F("Core plug ", k+1, ", water jacket"), .028, L(.2215*g, .27, z), D("shape"_k = "rod", "radius"_k = .017, "length"_k = .005, "axis"_k = "x", "finish"_k = "steel"), L("block"), "explode"_k = L(.35*g, .9, 0));
    }
    for (const V& row_1 : iter(enumerate(L(-.70, -.79, -.88), 1))) { const V k = row_1[0], z = row_1[1]; E(F("oil_plug.", k), F("Oil gallery plug ", k), .020, L(-.2215, .215, z), D("shape"_k = "rod", "radius"_k = .009, "length"_k = .008, "axis"_k = "x", "finish"_k = "steel"), L("block"), "explode"_k = L(-.35, .9, 0)); }
    V k; for (const V& row_1 : iter(L(L("l", 1, "left"), L("r", -1, "right")))) {
        const V s = row_1[0], g = row_1[1], n = row_1[2];
        for (const V& row_2 : iter(enumerate(L(-.575, -1.005), 1))) {
            const V k = row_2[0], z = row_2[1];
            V c = sqrt(.5); V h = .247; V d = .060; E(F("head_dowel.", s, k), F("Head dowel, ", n, " ", V(k == 1 ? "front" : "rear")), .018, r5(L(g*(h*c+d*c), .235+h*c-d*c, z)), D("shape"_k = "tube", "radius"_k = .0075, "inner"_k = .0062, "length"_k = .014, "finish"_k = "steel"), L("block"), "rot"_k = L(0, 0, -g*PI/4), "explode"_k = L(.4*g, .95, 0));
        }
    }
}
// What goes into the bare block before the crankshaft.
inline void bottom(Book& b, const Fn& E, V mains, V y) {
    V id, z; for (const V& n : iter(range(8))) {
        V s = V(mod(n, 2) == 0 ? 1 : -1); z = L(-.62, -.735, -.85, -.965)[floordiv(n, 2)]-(s < 0 ? V(.010) : V(0)); id = F("oil_jet.", n+1);
        E(id, F("Piston oil jet, cylinder ", n+1), .022, r5(L(s*.052, y+.068, z+.018)), D("shape"_k = "group", "parts"_k = L(D("shape"_k = "box", "size"_k = L(.018, .008, .012), "finish"_k = "steel"), D("shape"_k = "rod", "radius"_k = .002, "length"_k = .020, "at"_k = L(0, .012, 0), "finish"_k = "steel"))), L("block"), "explode"_k = L(.12*s, -.45, 0));
        b.screw(id, "block", L(s*.052, y+.062, z+.018), L(0, -1, 0), "M6x1", 16, "name"_k = "Oil jet bolt", "grade"_k = "8.8", "load"_k = .5, "system"_k = id);
    }
    for (const V& row_1 : iter(enumerate(mains, 1))) { const V i = row_1[0], z = row_1[1]; shell(b, F("main_shell.", i, "u"), F("Main bearing shell ", i, ", upper"), .030, L(0, y, z), .0310, .022, L("block"), L(0, 1), L(0, -.15, 0), E); }
    for (const V& row_1 : iter(L(L("f", "front", 1), L("r", "rear", -1)))) {
        const V e = row_1[0], w = row_1[1], d = row_1[2];
        id = F("thrust_washer.", e); E(id, F("Crank thrust washer, ", w), .014, L(0, y, mains[2]+.0125*d), D("shape"_k = "ring", "radius"_k = .043, "inner"_k = .032, "width"_k = .0023, "axis"_k = "z", "finish"_k = "steel"), L("block", "main_shell.3u"), "explode"_k = L(0, -.15, .05*d));
        b.adjust(id, F("Thickness grade, crank thrust washer, ", w), id, L(0, y+.04, mains[2]+.0125*d), L(0, 0, d), "shim", "mm", -.10, .15, .025, 0); b.adjusters[id].set("bare", true);
    }
    for (const V& i : iter(range(1, 6))) b.gauge(F("bearing_clearance.main", i), F("Main bearing ", i, " oil clearance"), F("main_shell.", i, "l"), "Plastigauge", "mm", .042, .058, .001, "on"_k = L("crankshaft", F("main_cap.", i)), "off"_k = L("sump"), "change"_k = F("main_shell.", i, "l"), "gain"_k = -.001, "effect"_k = "Too little: the film runs hot and the bearing seizes. Too much: oil pressure falls and the film breaks under load.");
    b.gauge("crank_end_float", "Crank end float", "crankshaft", "Dial gauge", "mm", .10, .20, .01, "on"_k = L("thrust_washer.f", "thrust_washer.r", "main_cap.3"), "off"_k = L("sump"), "change"_k = "thrust_washer.r", "gain"_k = -1, "effect"_k = "Too little: the thrust washers bind when the crank is hot. Too much: the clutch pushes the crank against its bearings.");
}
inline V lower_shell(Book& b, const Fn& E, V i, V z, V y) { return shell(b, F("main_shell.", i, "l"), F("Main bearing shell ", i, ", lower"), .030, L(0, y, z), .0310, .022, L("crankshaft"), L(0, -1), L(0, -.2, 0), E); }
inline void pickup(Book& b, const Fn& E) {
    E("oil_pickup", "Oil pickup and strainer", .33, L(0, .146, -.70), D("shape"_k = "group", "parts"_k = L(D("shape"_k = "rod", "radius"_k = .008, "length"_k = .09, "axis"_k = "z", "finish"_k = "steel"), D("shape"_k = "ring", "radius"_k = .032, "inner"_k = .010, "width"_k = .012, "at"_k = L(0, -.020, -.055), "finish"_k = "steel"))), L("oil_pump"), "explode"_k = L(0, -.42, .1));
    b.spots("oil_pickup", "oil_pump", each(L(-.018, .018), [&](V x) { return L(x, .146, -.650); }), L(0, 0, -1), "M6x1", 25, "name"_k = "Pickup bolt", "grade"_k = "8.8", "load"_k = .5);
}
inline const V RING_GAP = L(.47, .58);        // mm, cold: .0055 of the bore for a turbo engine, the second .1 mm more (CP-Carrillo ring chart)
inline const V RAW = .15;        // mm that a new ring is delivered too tight, to be filed off
// What a rod carries besides its piston, and the cap that holds it on the crank.
inline void piston(Book& b, const Fn& E, V n, V s, V pos, V big, V ax, V z, V rad) {
    V rod = F("con_rod.", n); V q = F("cylinder ", n); V up = L(-ax[0], -ax[1], 0); V rot = L(0, 0, round(-rad, 5)); const auto at = [&](V h, V dz = 0.) -> V { return r5(L(pos[0]+up[0]*h, pos[1]+up[1]*h, z+dz)); };
    const Fn P = Fn([&](Args a_) -> V {
        V id = a_("id"), name = a_("name"), mass = a_("mass"), p = a_("p"), mesh = a_("mesh"), needs = a_("needs"), k = a_.rest(); a_.done();
        E(id, name, mass, p, mesh, needs, "explode"_k = L(.35*s, .45, 0), rest(k)); b.parts[id].set("carrier", rod); return id;
    });
    b.parts[F("piston.", n)].set("carrier", rod); V put = F("piston.", n);
    V pin = P(F("wrist_pin.", n), F("Wrist pin, ", q), 0, at(-.004), D("shape"_k = "tube", "radius"_k = .011, "inner"_k = .0065, "length"_k = .060, "axis"_k = "z", "finish"_k = "steel"), L(put, rod), "variants"_k = L(L("steel", "Steel pin", .092, "", D()), L("light", "Tapered pin", .070, "Lighter", D())));
    V clips = each(L(L("f", "front", 1), L("r", "rear", -1)), [&](V e, V w, V d) { return P(F("pin_clip.", n, e), F("Wrist pin clip, ", q, ", ", w), .0005, at(-.004, .031*d), D("shape"_k = "ring", "radius"_k = .0115, "inner"_k = .010, "width"_k = .0015, "axis"_k = "z", "finish"_k = "steel"), L(pin)); });
    V rings = collect([&](V& out_) { for (const V& row_ : iter(L(L("oil", "Oil control ring", .008, .008, .002), L("second", "Second piston ring", .0085, .013, .0012), L("top", "Top piston ring", .0085, .018, .0012)))) { const V k = row_[0], nm = row_[1], m = row_[2], h = row_[3], w = row_[4]; out_.append(P(F("ring_", k, ".", n), F(nm, ", ", q), m, at(h), D("shape"_k = "ring", "radius"_k = .0432, "inner"_k = .040, "width"_k = w, "finish"_k = "steel"), L(put), "rot"_k = rot)); } });
    for (const V& row_1 : iter(L(L("top", RING_GAP[0], "Top ring"), L("second", RING_GAP[1], "Second ring")))) {
        const V k = row_1[0], gap = row_1[1], nm = row_1[2];
        V id = F("ring_", k, ".", n); b.adjust(id, F(nm, " end gap filed, ", q), id, at(.02), L(0, 0, 1), "shim", "mm", 0, 1.0, .01, 0); b.adjusters[id].update("bare"_k = true, "oneway"_k = true);
        b.gauge(F("ring_gap_", k, ".", n), F(nm, " end gap, ", q), id, "Feeler gauge", "mm", gap-.03, gap+.05, .01, "on"_k = L("block"), "off"_k = L(F("rod_cap.", n), V("head_gasket.")+(s > 0 ? "l" : "r")), "change"_k = id, "gain"_k = 1, "effect"_k = "Too little: the ends meet when the ring is hot, and it scores the bore. Too much: gas blows past.");
    }
    for (const V& row_1 : iter(L(L("piston", "Piston", 6, put, L(pin, all(rings))), L("rod", "Rod", 8, rod, L(put, F("rod_cap.", n)))))) {
        const V k = row_1[0], nm = row_1[1], most = row_1[2], part = row_1[3], off = row_1[4];
        b.adjust(F(k, "_trim.", n), F(nm, " weight taken off, ", q), part, at(-.02), L(0, 0, 1), "shim", "g", 0, most, .5, 0); b.adjusters[F(k, "_trim.", n)].update("bare"_k = true, "oneway"_k = true);
        b.gauge(F(k, "_mass.", n), F(nm, " mass, ", q), part, "Scale", "g", b.parts[part]["mass"]*1e3-.6, b.parts[part]["mass"]*1e3+.6, .1, "off"_k = off, "change"_k = F(k, "_trim.", n), "gain"_k = -1, "effect"_k = "A heavier piston or rod pulls harder on its bolts and on the crankshaft bearings.");
    }
    b.gauge(F("leak_down.", n), F("Leak-down, ", q), put, "Leak-down tester", "%", 0, 10, 1, "on"_k = L(V("head.")+(s > 0 ? "l" : "r")), "off"_k = L(F("plug.", n)), "effect"_k = "Gas gets past the rings or a valve, and the cylinder loses power, most of all at low revs.");
    shell(b, F("rod_shell.", n, "u"), F("Rod bearing shell, ", q, ", upper"), .018, L(all(big), z), .0260, .017, L(rod), L(up[0], up[1]), L(.28*s, .25, 0), E); b.parts[F("rod_shell.", n, "u")].set("carrier", rod);
    V low = shell(b, F("rod_shell.", n, "l"), F("Rod bearing shell, ", q, ", lower"), .018, L(all(big), z), .0260, .017, L("crankshaft", F("rod_shell.", n, "u")), L(ax[0], ax[1]), L(.05*s, -.22, 0), E);
    b.gauge(F("bearing_clearance.rod", n), F("Rod bearing oil clearance, ", q), low, "Plastigauge", "mm", .037, .053, .001, "on"_k = L("crankshaft", F("rod_cap.", n)), "off"_k = L("sump"), "change"_k = low, "gain"_k = -.001, "effect"_k = "Too little: the film runs hot and the bearing seizes. Too much: oil pressure falls and the film breaks under load.");
    E(F("rod_cap.", n), F("Rod bearing cap, ", q), .14, r5(L(big[0]+ax[0]*.012, big[1]+ax[1]*.012, z)), D("shape"_k = "box", "size"_k = L(.062, .022, .018), "finish"_k = "steel"), L("crankshaft", rod, low, put, all(clips), all(rings)), "rot"_k = rot, "explode"_k = L(.05*s, -.3, 0));
    for (const V& row_1 : iter(enumerate(L(-1, 1)))) { const V k = row_1[0], d = row_1[1]; b.screw(F("rod_cap.", n), rod, L(big[0]+ax[0]*.022+d*.0156, big[1]+ax[1]*.022-d*s*.0156, z), ax, "M8x1.25", 45, "name"_k = "Rod bolt", "grade"_k = "12.9", "load"_k = .72, "system"_k = F("rod.", n), "id"_k = F(rod, ".s", k+1)); }
}
// The bolts run down between the valves. Once they are out a head only lies on its gasket, and its valves can be reached from below.
inline void head_bolts(Book& b, const Fn& E, const Fn& bank, V g, V s, V n, V zs) {
    V head = F("head.", s); V ax = L(g*.7071, .7071, 0); V id = F("head_bolts.", s); V c = bank(g, .36); V turn = rotation(L(0, 0, -g*PI/4));
    V valves = collect([&](V& out_) { for (const V& i : iter(b.parts)) if (i.startswith(L("valve.", "valve_seat.")) && b.parts[i].get("carrier") == head) out_.append(i); });
    E(id, F("Head bolt washers, ", n), .10, L(all(c), -.79), D("shape"_k = "group", "parts"_k = collect([&](V& out_) { for (const V& z : iter(zs)) for (const V& d : iter(L(-.072, .072))) out_.append(D("shape"_k = "ring", "radius"_k = .012, "inner"_k = .0065, "width"_k = .003, "at"_k = r5(times(L(all(bank(g, .360, d)), z)-L(all(c), -.79), turn)), "finish"_k = "steel")); })),
        L(head, all(valves)), "rot"_k = L(0, 0, -g*PI/4), "explode"_k = L(.62*g, .8, 0));
    V k = 0;
    for (const V& z : iter(zs)) {
        for (const V& d : iter(L(-.072, .072))) {
            k = k+1; b.screw(id, "block", L(all(bank(g, .364, d)), z), ax, "M12x1.5", 120, "name"_k = "Head bolt", "load"_k = .7, "joint"_k = F("head.", V(g > 0 ? 0 : 1)), "id"_k = F(head, ".s", k));
        }
    }
}
inline V cam_caps(Book& b, const Fn& E, const Fn& bank, V g, V s, V n, V cam, V d, V zs) {
    V ax = L(g*.7071, .7071, 0); V out = L(); V k = 0;
    for (const V& row_1 : iter(enumerate(zs))) {
        const V i = row_1[0], z = row_1[1];
        V id = F("cam_cap_", cam, ".", s, i+1); out.append(id);
        E(id, F(cam.capitalize(), " cam bearing cap ", i+1, ", ", n), .055, L(all(bank(g, .392, d)), z), D("shape"_k = "box", "size"_k = L(.052, .020, .022), "finish"_k = "alloy"), L(F("cam_", cam, ".", s)), "rot"_k = L(0, 0, -g*PI/4), "explode"_k = L(.62*g+.05*d, .86, 0));
        for (const V& e : iter(L(-1, 1))) { k = k+1; b.screw(id, F("head.", s), L(all(bank(g, .402, d+.018*e)), z), ax, "M6x1", 35, "name"_k = "Cam cap bolt", "load"_k = .55, "system"_k = F("cam.", s), "id"_k = F("cam_", cam, ".", s, ".s", k)); }
    }
    return out;
}
inline const V SECTIONS = D(rest(gather([](V& out_) { for (const V& k : iter(L("block", "core_plug", "oil_plug", "head_dowel"))) out_.set(k, "Engine block"); })), "engine_mount"_k = "Engine block", "crankshaft"_k = "Crankshaft and bearings", rest(gather([](V& out_) { for (const V& k : iter(L("main_cap", "main_shell", "thrust_washer", "crank_seal"))) out_.set(k, "Crankshaft and bearings"); })), "flywheel"_k = "Crankshaft and bearings", "crank_pulley"_k = "Crankshaft and bearings",
    rest(gather([](V& out_) { for (const V& k : iter(L("piston", "con_rod", "rod_cap", "rod_shell", "wrist_pin", "pin_clip", "ring_top", "ring_second", "ring_oil"))) out_.set(k, "Pistons and rods"); })), rest(gather([](V& out_) { for (const V& k : iter(L("sump_gasket", "drain_washer", "oil_pump", "oil_pickup", "oil_jet", "engine_oil_type"))) out_.set(k, "Oil system"); })), "sump"_k = "Oil system", "oil_filter"_k = "Oil system", rest(gather([](V& out_) { for (const V& k : iter(L("timing_chain", "chain_tensioner", "chain_guide", "timing_cover_gasket"))) out_.set(k, "Timing drive"); })), "timing_cover"_k = "Timing drive", "alternator"_k = "Belt drive and starter", "drive_belt"_k = "Belt drive and starter", "starter"_k = "Belt drive and starter",
    "plug"_k = "Ignition and injection", "coil"_k = "Ignition and injection", "injector"_k = "Ignition and injection", "fuel_rail"_k = "Ignition and injection",
    rest(gather([](V& out_) { for (const V& k : iter(L("head_gasket", "head", "head_bolts", "cam_cover", "cam_cover_gasket"))) out_.set(k, "Cylinder head"); })), rest(gather([](V& out_) { for (const V& k : iter(L("cam_intake", "cam_exhaust", "cam_cap_intake", "cam_cap_exhaust", "cam_sprocket_intake", "cam_sprocket_exhaust"))) out_.set(k, "Camshafts"); })),
    rest(gather([](V& out_) { for (const V& k : iter(L("valve_seat", "valve", "valve_seal", "spring_seat", "valve_spring", "retainer", "keeper", "shim", "tappet"))) out_.set(k, "Valve train"); })));
inline const V SIDED = L("Cylinder head", "Camshafts", "Valve train", "Ignition and injection");
// The stage of the work each engine part belongs to, `sub` in its record.
inline void sections(Book& b, V ids) {
    for (const V& i : iter(ids)) {
        const V v1 = i.partition("."); V k = v1[0]; V q = v1[2]; V name = SECTIONS[k];
        if (in(name, SIDED)) name = name+((q[0] == "l" || in(q[0], "1357")) ? ", left" : ", right");
        b.parts[i].set("sub", name);
    }
}
// What can be measured on the valve gear of one bank.
inline void gauges(Book& b, V firsts, V s) {
    V cover = L(F("cam_cover.", s));
    V cam; for (const V& cyl : iter(firsts)) {
        for (const V& v : iter(VALVES)) {
            V q = F(cyl, v); cam = F("cam_", VALVE[v[0]]["name"].lower(), ".", s); V who = slice(b.parts["valve."+q]["name"], 7);
            b.gauge("lash."+q, F("Valve lash, ", who), "valve."+q, "Feeler gauge", "mm", LASH[v[0]]-.03, LASH[v[0]]+.03, .01, "on"_k = L(cam, all(each(range(1, 6), [&](V i) { return F(cam).replace("cam_", "cam_cap_")+F(i); }))), "off"_k = cover, "change"_k = "shim."+q, "gain"_k = -1, "effect"_k = "Too little: the valve stays open when it is hot, leaks and burns. Too much: it lands hard, wears its seat and opens less.");
            b.gauge("spring_load."+q, F("Valve spring load, ", who), "valve_spring."+q, "Spring tester", "N", 250, 270, 1, "off"_k = L("valve_spring."+q), "effect"_k = "Too little: the valve leaves its cam at lower revs. Too much: more friction.");
        }
    }
    V side = V(s == "l" ? "left" : "right");
    for (const V& cyl : iter(firsts)) {
        b.gauge(F("chamber_volume.", cyl), F("Combustion chamber volume, cylinder ", cyl), F("head.", s), "Burette and glass plate", "cm3", 51.5, 52.5, .1, "off"_k = L(F("head.", s)), "effect"_k = "A smaller chamber raises the compression ratio, for more torque and more heat.");
        b.gauge(F("deck_height.", cyl), F("Piston to deck, cylinder ", cyl), F("piston.", cyl), "Depth gauge", "mm", -.05, .05, .01, "on"_k = L(F("rod_cap.", cyl)), "off"_k = L(F("head_gasket.", s)), "effect"_k = "Below the deck the compression ratio falls. Above it the piston comes nearer to the head and the valves.");
    }
    for (const V& cam : iter(L("intake", "exhaust"))) {
        b.gauge(F("valve_gap_", cam, ".", s), F("Least gap between piston and ", cam, " valves, ", side), F("cam_", cam, ".", s), "Modelling clay", "mm", cam == "intake" ? 1.5 : 2., 9, .1, "on"_k = L(F("cam_sprocket_", cam, ".", s), "timing_chain", all(each(range(1, 6), [&](V i) { return F("cam_cap_", cam, ".", s, i); }))), "off"_k = cover, "change"_k = F("cam_timing_", cam, ".", s), "effect"_k = "A valve that floats at high revs uses this gap up and then meets the piston.");
        V centre = V(cam == "intake" ? 110 : 110); b.gauge(F("lobe_centre_", cam, ".", s), F(cam.capitalize(), " lobe centre, ", V(s == "l" ? "left" : "right")), F("cam_", cam, ".", s), "Degree wheel and dial gauge", "deg", centre-1, centre+1, .5, "on"_k = L(F("cam_sprocket_", cam, ".", s), "timing_chain"), "off"_k = cover, "change"_k = F("cam_timing_", cam, ".", s), "gain"_k = V(cam == "intake" ? 1 : -1), "effect"_k = "Early or late valves change the filling, and a valve can come close to the piston.");
    }
}
}
