// Wheels, tyres, brakes, hubs, suspension and steering.
#include "running.hpp"
#include "geometry.hpp"
#include "materials.hpp"
namespace game::book::running {
using namespace geometry;
using materials::rod_mass; using materials::coil_mass; using materials::coil_rate; using materials::density; using materials::plate_mass;
static void corner_parts(Book& b, V k, V c);
static void axle_parts(Book& b, V a);
static void steering(Book& b);
static void hydraulics(Book& b);
// Rod end turns of the standard alignment: about -2.1 and -1.6 degrees of camber, .05 toe out in front, .15 toe in behind (each wheel).
static const V LINK_TURNS = L(L(0, 0, -4.375, -4.375, -.3333), L(0, 0, -3.4583, -3.4583, -.5833));
static V sub(V a, V b) { return each(range(3), [&](V i) { return round(a[i]-b[i], 4); }); }
static V add(V a, V b) { return each(range(3), [&](V i) { return a[i]+b[i]; }); }
static V mid(V a, V b, V t = .5) { return each(range(3), [&](V i) { return a[i]+(b[i]-a[i])*t; }); }
// Compounds: peak friction at reference load, best temperature C, wear, cornering and braking stiffness factors. Typical figures, estimates.
// Hard, Medium and Soft are track tyres that may go on the road: 5 mm of tread (4.5 to 6.5 are usual) with three grooves of 10 mm around it and some slots across. A slick would grip with 1.5 and more.
// `rib` is the rubber between two grooves in m, `void` the share of the area that is groove, `seal` what grip goes when water fills the texture of the road.
static const V ROAD = D("tread"_k = .005, "rib"_k = .040, "void"_k = .15, "seal"_k = .25);
static const V COMPOUNDS = L(L("hard", "Hard", 0., "Lasts longest, needs less heat", D("mu"_k = 1.20, "best"_k = 82., "width"_k = 52., "wear"_k = .62, "stiff"_k = 1.04, rest(ROAD))),
    L("medium", "Medium", 0., "All-round compound", D("mu"_k = 1.29, "best"_k = 90., "width"_k = 44., "wear"_k = 1., "stiff"_k = 1., rest(ROAD))),
    L("soft", "Soft", -.2, "Most grip, wears quickly", D("mu"_k = 1.37, "best"_k = 98., "width"_k = 38., "wear"_k = 1.65, "stiff"_k = .95, rest(ROAD))),
    L("wet", "Wet", .3, "Deep tread for standing water", D("mu"_k = 1.08, "best"_k = 60., "width"_k = 34., "wear"_k = 2.3, "stiff"_k = .72, "tread"_k = .008, "rib"_k = .025, "void"_k = .35, "seal"_k = .20)));
static V disc_mass(V m, V r, V inner, V w, V void_) { return density(m)*PI*(r*r-inner*inner)*w*(1-void_); }
static V springs(V front) {
    // (wire, mean coil diameter, active coils)
    V kinds = L(L("soft", "Soft", front ? .0134 : .0149, .075, 6.5), L("standard", "Standard", front ? .0142 : .0157, .075, 6.5),
        L("stiff", "Stiff", front ? .0150 : .0165, .075, 6.5), L("progressive", "Progressive", front ? .0140 : .0155, .075, 6.7), L("race", "Race", front ? .0160 : .0174, .075, 6.2));
    return collect([&](V& out_) { for (const V& row_ : iter(kinds)) { const V i = row_[0], n = row_[1], w = row_[2], D_ = row_[3], c = row_[4]; out_.append(L(i, n, coil_mass(w, D_, c+1.5), F(fixed(coil_rate(w, D_, c)/1000, 0), " N/mm from ", fixed(w*1000, 1), " mm wire"), D("wire"_k = w, "coil"_k = D_, "active"_k = c, "rise"_k = V(i == "progressive" ? 2.6 : 0.)))); } });
}
void running(Book& b) {
    b.group("wheels", "Wheels and tyres"); b.group("brakes", "Brakes"); b.group("front", "Front suspension"); b.group("rear", "Rear suspension"); b.group("steering", "Steering");
    for (const V& row_1 : iter(enumerate(CORNERS))) { const V k = row_1[0], c = row_1[1]; corner_parts(b, k, c); }
    for (const V& a : iter(L(0, 1))) axle_parts(b, a);
    steering(b); hydraulics(b);
}
static void corner_parts(Book& b, V k, V c) {
    V front = k < 2; V s = V(mod(k, 2) == 0 ? 1 : -1); V place = PLACE[c]; V group = V(front ? "front" : "rear"); V frame = V(front ? "subframe_front" : "subframe_rear");
    const V v1 = corner(k); V inner = v1[0]; V outer = v1[1]; V w = v1[2]; V top = v1[3]; V bottom = v1[4]; V f = v1[5]; V out = L(s, 0, 0);
    const auto away = [&](V d, V y = 0) -> V { return L(s*d, y, 0); };
    const Fn at = Fn([&](Args a_) -> V { V d = a_("d"); a_.done(); return round(w[0]+s*d, 4); });        // d metres outside the wheel centre plane
    V up = F("upright.", k); V wh = F("wheel.", k);
    // Pick-up brackets are bolted to the subframe; shims behind them move the inner joint.
    V j; for (const V& row_1 : iter(enumerate(LINK))) {
        const V i = row_1[0], l = row_1[1];
        V q = inner[i]; V br = F("pickup_", l, ".", c);
        b.part(br, F(LINK_NAMES[i], " pick-up, ", place), group, plate_mass("steel", .05, .06, .05, .25), q, D("shape"_k = "bracket", "size"_k = L(.05, .06, .05), "bend"_k = "u", "finish"_k = "black"), L(frame), "rot"_k = turned(out, L(0, 0, 1)), "explode"_k = away(.25));
        for (const V& row_2 : iter(enumerate(L(L(.0165, 0), L(-.0165, 0))))) {
            const V j = row_2[0], dy = row_2[1][0], dz = row_2[1][1];
            b.screw(br, frame, L(q[0]-s*.022, q[1]+dy, q[2]+dz-((l == "upper_front" && !front) ? V(.008) : V(0))), out, "M12x1.25", 35, "name"_k = "Pick-up bolt", "grade"_k = "12.9", "lock"_k = "patch", "load"_k = .7, "joint"_k = F("link_in.", k*5+i), "id"_k = F(br, ".bolt", j+1));
        }
    }
    // Bearing carrier, hub, wheel
    V size = L(.07, .36, .12);
    b.part(F("upright.", c), F("Upright, ", place), group, plate_mass("alloy 7075", size[0], size[1], size[2], front ? .60 : .66), L(at(-.08), .343, w[2]), D("shape"_k = "upright", "size"_k = size, "bore"_k = .047, "finish"_k = "alloy"), "explode"_k = away(.55), "body"_k = up,
        "needs"_k = L(), "variants"_k = L(L("forged", "Forged 7075", plate_mass("alloy 7075", size[0], size[1], size[2], front ? .60 : .66), "Stiff and light", D("stiff"_k = 1.)),
        L("cast", "Cast alloy", plate_mass("cast alloy", size[0], size[1], size[2], .86), "Heavier and more flexible", D("stiff"_k = .8))));
    b.part(F("bearing.", c), F("Wheel bearing, ", place), group, rod_mass("steel", .047, .052, .026)*.75, L(at(-.065), .343, w[2]), D("shape"_k = "bearing", "radius"_k = .047, "inner"_k = .026, "width"_k = .052, "axis"_k = "x", "finish"_k = "steel"), L(F("upright.", c)), "explode"_k = away(.62), "body"_k = up,
        "variants"_k = L(L("steel", "Steel balls", rod_mass("steel", .047, .052, .026)*.75, "", D("drag"_k = 1.)), L("ceramic", "Ceramic balls", rod_mass("steel", .047, .052, .026)*.62, "Less rolling drag, dearer", D("drag"_k = .45))));
    b.ring(F("bearing.", c), F("upright.", c), L(at(-.125), .343, w[2]), L(-s, 0, 0), .056, 4, "M10x1.5", 35, "name"_k = "Bearing flange bolt", "lock"_k = "patch", "load"_k = .65, "joint"_k = F("hub.", k), "start"_k = .78);
    b.part(F("hub.", c), F("Hub, ", place), group, rod_mass("chromoly", .028, .11, .016)+rod_mass("chromoly", .074, .011, .03), L(at(-.035), .343, w[2]),
        D("shape"_k = "group", "parts"_k = L(D("shape"_k = "disc", "radius"_k = .027, "inner"_k = .0112, "width"_k = .11, "axis"_k = "x", "at"_k = L(-.03*s, 0, 0), "finish"_k = "steel"), D("shape"_k = "disc", "radius"_k = .074, "inner"_k = .028, "width"_k = .011, "axis"_k = "x", "finish"_k = "steel"))), L(F("bearing.", c)), "explode"_k = away(.70), "body"_k = wh);
    b.screw(F("hub.", c), F("bearing.", c), L(at(-.121), .343, w[2]), L(-s, 0, 0), "M30x1.5", 24, "name"_k = "Hub nut", "grade"_k = "8.8", "head"_k = "nut", "lock"_k = "pin", "load"_k = .45, "joint"_k = F("hub.", k), "id"_k = F("hub.", c, ".nut"));
    // The disc runs outboard of the upright and of the ends of the lower links and the tie rod, 28 mm inside the centre plane of the wheel; bell, caliper and pads stand by it.
    V ro = V(front ? .19 : .18); V width = V(front ? .034 : .030); V dx = -.028;
    V discs = L(L("steel", "Vented iron", disc_mass("iron", ro, .112, width, .42), "Heavy, holds heat", D("area"_k = 1., "heat"_k = 460., "radius"_k = ro, "spare"_k = .001)),
        L("drilled", "Drilled iron", disc_mass("iron", ro, .112, width, .46), "Cools better, cracks sooner", D("area"_k = 1.16, "heat"_k = 460., "radius"_k = ro, "spare"_k = .001)),
        L("ceramic", "Carbon ceramic", disc_mass("carbon ceramic", ro+.008, .112, width+.002, .36), "Very light and dear. Half the wear depth", D("area"_k = 1.05, "heat"_k = 1100., "radius"_k = ro+.008, "spare"_k = .0005)));
    b.part(F("disc.", c), F("Brake disc, ", place), "brakes", 0, L(at(dx), .343, w[2]), D("shape"_k = "disc", "radius"_k = ro, "inner"_k = .112, "width"_k = width, "axis"_k = "x", "vents"_k = true, "drilled"_k = true, "finish"_k = "iron"), "explode"_k = away(.80), "body"_k = wh, "variants"_k = discs, "default"_k = "steel");
    b.part(F("bell.", c), F("Disc bell, ", place), "brakes", plate_mass("alloy 7075", .21, .21, .045, .17), L(at(dx+.006), .343, w[2]), D("shape"_k = "ring", "radius"_k = .108, "inner"_k = .036, "width"_k = .02, "axis"_k = "x", "finish"_k = "black"), L(F("hub.", c)), "explode"_k = away(.76), "body"_k = wh);
    b.ring(F("bell.", c), F("hub.", c), L(at(dx+.019), .343, w[2]), out, .048, 2, "M6x1", 14, "name"_k = "Bell screw", "grade"_k = "8.8", "head"_k = "torx", "system"_k = F("bell.", k), "load"_k = .5);
    b.ring(F("disc.", c), F("bell.", c), L(at(dx+.023), .343, w[2]), out, .113, 10, "M8x1.25", 26, "name"_k = "Disc bobbin bolt", "grade"_k = "12.9", "head"_k = "torx", "lock"_k = "nyloc", "joint"_k = F("disc.", k), "load"_k = .55);
    // Caliper: leading at the rear, trailing at the front.
    V ang = V(front ? 2.55 : .60); V rp = ro-.028; V cy = sin(ang)*rp; V cz = cos(ang)*rp; V pos = L(at(dx), .343+cy, w[2]+cz);
    V pistons = L(L("six", "Six pistons", 3.4, "", D("bores"_k = L(.030, .034, .038), "handed"_k = 6)), L("four", "Four pistons", 2.8, "Lighter, less pad area", D("bores"_k = L(.038, .044), "handed"_k = 4)), L("ten", "Ten pistons", 4.4, "Even pad pressure, heavy", D("bores"_k = L(.026, .028, .030, .030, .032), "handed"_k = 10)));
    if (!front) pistons = L(L("four", "Four pistons", 2.5, "", D("bores"_k = L(.028, .032), "handed"_k = 4)), L("two", "Two pistons", 1.9, "Light", D("bores"_k = L(.038), "handed"_k = 2)), L("six", "Six pistons", 3.1, "More force at the rear", D("bores"_k = L(.024, .028, .030), "handed"_k = 6)));
    b.part(F("caliper.", c), F("Brake caliper, ", place), "brakes", 0, pos, D("shape"_k = "caliper", "size"_k = L(.13, .09, front ? .24 : .19), "pistons"_k = V(front ? 6 : 4), "radius"_k = round(rp, 4), "finish"_k = "gold"), L(F("upright.", c), F("disc.", c)), "rot"_k = L(-ang+PI/2, 0, 0), "explode"_k = away(.66, .28), "body"_k = up, "variants"_k = pistons);
    V t = L(0, cz/rp, -cy/rp);
    const auto rim_side = [&](V turn, V x, V r) -> V { return L(L(at(x), .343+sin(ang+turn)*r, w[2]+cos(ang+turn)*r), L(0, sin(ang+turn), cos(ang+turn))); };        // a place on the caliper's back and the way out from the wheel centre
    for (const V& row_1 : iter(enumerate(L(-1, 1)))) {
        const V j = row_1[0], e = row_1[1];
        b.screw(F("caliper.", c), F("upright.", c), all(rim_side(e*.40, -.075, rp+.051)), "M12x1.5", 60, "name"_k = "Caliper bolt", "lock"_k = "wire", "load"_k = .62, "joint"_k = F("caliper.", k), "id"_k = F("caliper.", c, ".mount", j+1));
        b.screw(F("caliper.", c), F("caliper.", c), L(at(dx+.0645), pos[1]+t[1]*e*.055, pos[2]+t[2]*e*.055), out, "M10x1.5", 80, "name"_k = "Caliper bridge bolt", "grade"_k = "12.9", "head"_k = "socket", "lock"_k = "patch", "system"_k = F("caliper.", k), "id"_k = F("caliper.", c, ".bridge", j+1));
        b.screw(F("caliper.", c), F("caliper.", c), all(rim_side(.15, dx+.045*e, rp+.051)), "M10x1", 16, "name"_k = "Bleed screw", "grade"_k = "A4-70", "load"_k = .28, "system"_k = F("fluid.", k), "id"_k = F("caliper.", c, ".bleed", j+1), "size"_k = 11);
    }
    V pads = L(L("race", "Race", .34, "Bites from 250 to 700 C", D("temp"_k = L(20, 200, 400, 600, 800), "mu"_k = L(.34, .44, .50, .49, .38), "wear"_k = 1.)),
        L("street", "Street", .36, "Good when cold, fades early", D("temp"_k = L(20, 200, 400, 600, 800), "mu"_k = L(.42, .45, .41, .29, .18), "wear"_k = .8)),
        L("endurance", "Endurance", .38, "Lower bite, lasts", D("temp"_k = L(20, 200, 400, 600, 800), "mu"_k = L(.30, .39, .43, .43, .36), "wear"_k = .55)));
    // Ferodo Racing DS3.12: published mean mu .54 over 200–850 C on iron.
    // Cold bite and wear use the race lining estimate; the carrier is the same.
    pads.append(L("track54", "High-temperature track", .34, "Iron discs; mean friction 0.54 from 200 to 850 C",
        D("temp"_k = L(20, 200, 400, 600, 800), "mu"_k = L(.34, .54, .54, .54, .54), "wear"_k = 1.)));
    for (const V& row_1 : iter(enumerate(L(1, -1)))) {
        const V j = row_1[0], e = row_1[1];
        V pd = F("pad_", V(e > 0 ? "outer" : "inner"), ".", c);
        b.part(pd, F(V(e > 0 ? "Outer" : "Inner"), " brake pad, ", place), "brakes", 0, L(at(dx+e*.030), pos[1], pos[2]), D("shape"_k = "pad", "size"_k = L(.018, .062, front ? .15 : .11), "finish"_k = "iron"), L(F("caliper.", c)), "rot"_k = L(-ang+PI/2, 0, 0), "explode"_k = away(.66+e*.05, .38), "body"_k = up, "variants"_k = pads);
        b.screw(pd, F("caliper.", c), rim_side(-.1, dx+e*.0650, rp+.042)[0], L(e*s, 0, 0), "M5x0.8", 60, "name"_k = "Pad pin", "grade"_k = "A4-70", "head"_k = "socket", "lock"_k = "tab", "load"_k = .4, "system"_k = F("pad.", k), "id"_k = F(pd, ".pin"));
    }
    b.part(F("brake_hose.", c), F("Brake hose, ", place), "brakes", .16, L(.585*s, .40, w[2]-.10), D("shape"_k = "hose", "path"_k = L(all(front ? L(L(-.135*s, .02, .02), L(-.05*s, .05, 0), L(.065*s, .06, .10+cz/2)) : L(L(-.18*s, .215, .230), L(-.06*s, .150, .230), L(.075*s, .10, .235))), L(at(dx-.076)-.585*s, pos[1]-.40, cz+.10)), "radius"_k = .005, "finish"_k = "black"), L(F("caliper.", c), frame), "explode"_k = away(.4, .1), "size"_k = L(.33, .06, .05), "com"_k = front ? L(.58*s, .425, w[2]-.08) : L(.55*s, .51, w[2]+.12),
        "variants"_k = L(L("braided", "Steel braided", .16, "Swells very little", D("swell"_k = .35)), L("rubber", "Rubber", .20, "Softer pedal", D("swell"_k = 1.))));        // behind it runs ahead of the damper, which comes out sideways
    b.screw(F("brake_hose.", c), F("caliper.", c), L(at(dx-.074), pos[1], pos[2]), L(-s, 0, 0), "M10x1", 22, "name"_k = "Banjo bolt", "grade"_k = "A4-70", "load"_k = .45, "system"_k = F("fluid.", k), "id"_k = F("brake_hose.", c, ".banjo"));
    b.screw(F("brake_hose.", c), frame, front ? L(.45*s, .42, w[2]-.08) : L(.405*s, .615, w[2]+.13), L(front ? s : -s, 0, 0), "M10x1", 14, "name"_k = "Hose union", "grade"_k = "brass", "load"_k = .45, "system"_k = F("fluid.", k), "id"_k = F("brake_hose.", c, ".union"));
    b.part(F("wheel_sensor.", c), F("Wheel speed sensor, ", place), "brakes", .06, L(at(-.125), .31, w[2]+.05), D("shape"_k = "rod", "radius"_k = .008, "length"_k = .04, "axis"_k = "x", "finish"_k = "plastic"), L(F("upright.", c)), "com"_k = L(at(-.09), .31, w[2]+.05), "explode"_k = away(.5, -.1), "body"_k = up);
    b.screw(F("wheel_sensor.", c), F("upright.", c), L(at(-.116), .328, w[2]+.05), L(-s, 0, 0), "M6x1", 16, "name"_k = "Sensor screw", "grade"_k = "8.8", "head"_k = "socket", "load"_k = .4, "system"_k = F("sensor.", k));
    // A scoop on the upright below the hub, ahead of it. It is no ring round the hub: that could not come off without the drive shaft.
    b.part(F("brake_duct.", c), F("Brake duct, ", place), "brakes", .55, L(at(-.155), .262, w[2]+.085), D("shape"_k = "group", "parts"_k = L(D("shape"_k = "tube", rest(D("from"_k = L(-.05*s, .012, .06), "to"_k = L(.026*s, -.006, -.045))), "radius"_k = .030, "inner"_k = .028, "finish"_k = "carbon"), all(extra(D("shape"_k = "plate", "size"_k = L(.006, .050, .037), "at"_k = L(.0565*s, -.014, -.0635), "finish"_k = "carbon"), D("shape"_k = "plate", "size"_k = L(.034, .006, .030), "at"_k = L(.040*s, -.008, -.0635), "finish"_k = "carbon"))))), L(F("upright.", c)), "explode"_k = L(-.10*s, -.05, .35), "body"_k = up,
        "variants"_k = L(L("standard", "Standard duct", .55, "", D("flow"_k = 1.)), L("large", "Large duct", .75, "Cools more, adds drag", D("flow"_k = 1.6)), L("blank", "Blanking plate", .2, "Keeps heat in", D("flow"_k = .15))));
    b.spots(F("brake_duct.", c), F("upright.", c), each(L(L(.231, .010), L(.231, .029), L(.265, .010)), [&](V y, V z) { return L(at(-.1015), y, w[2]+z); }), L(-s, 0, 0), "M5x0.8", 14, "name"_k = "Duct screw", "grade"_k = "8.8", "head"_k = "torx", "load"_k = .4, "system"_k = F("duct.", k));
    b.adjust(F("duct_shutter.", c), F("Duct shutter, ", place), F("brake_duct.", c), L(at(-.205), .274, w[2]+.15), L(0, 0, 1), "hole", "", 0, 4, 1, 4);
    // Links with left and right handed rod ends: a turn moves both threads. The upper ones leave upwards and out, past caliper and upright, the toe link behind downwards; the lock nuts stand clear of rack and upright.
    const Fn out4 = Fn([&](Args a_) -> V { V s = a_("s"); a_.done(); return L(.4*s, 0, 0); });
    V LEAVES = L(L(out4, out4), L(out4, out4), L(Fn([&](Args a_) -> V { V s = a_("s"); a_.done(); return L(.36*s, .46, -.10); }), out4), L(Fn([&](Args a_) -> V { V s = a_("s"); a_.done(); return L(.19*s, .56, -.07); }), Fn([&](Args a_) -> V { V s = a_("s"); a_.done(); return L(.36*s, .46, -.06); })), L(out4, Fn([&](Args a_) -> V { V s = a_("s"); a_.done(); return L(.17*s, -.53, .10); })));
    V e, n; for (const V& row_1 : iter(enumerate(LINK))) {
        const V i = row_1[0], l = row_1[1];
        V p = F(l, ".", c); V a = inner[i]; V o = outer[i]; n = dist(a, o); V r = RODS[i]; V name = (i == 4 && !front) ? V("Toe link") : LINK_NAMES[i]; V ends = V(i < 2 ? .22 : .15);
        b.part(p, F(name, ", ", place), group, 0, a, D("shape"_k = "group", "parts"_k = L(D("shape"_k = "tube", rest(D("from"_k = sub(mid(a, o, .18), a), "to"_k = sub(mid(a, o, .82), a))), "radius"_k = r, "inner"_k = r-.002, "finish"_k = "black"),
            D("shape"_k = "rod", rest(D("from"_k = L(0, 0, 0), "to"_k = sub(mid(a, o, .19), a))), "radius"_k = .007, "ends"_k = "ball", "finish"_k = "steel"), D("shape"_k = "rod", rest(D("from"_k = sub(mid(a, o, .81), a), "to"_k = sub(o, a))), "radius"_k = .007, "ends"_k = "ball", "finish"_k = "steel"))+((front && i == 0) ? extra(D("shape"_k = "plate", "size"_k = L(.030, .026, .042), "at"_k = sub(add(bottom, L(0, 0, .049)), a), "finish"_k = "black")) : L())),
            L(F("pickup_", l, ".", c), F("upright.", c)), "explode"_k = LEAVES[i][floordiv(k, 2)](s), "body"_k = F("link.", k, ".", i),
            "variants"_k = L(L("steel", "Chromoly tube", rod_mass("chromoly", r, n, r-WALL["steel"])+ends, "", D("stiff"_k = 1.)), L("titanium", "Titanium tube", rod_mass("titanium", r, n, r-WALL["titanium"])+ends*.8, "Lighter, a little more flexible", D("stiff"_k = .68))));
        // A lug for the foot of the damper, which stands a little behind this link.
        V th = V(i < 2 ? "M14x1.5" : "M12x1.25");
        V g = V((in(i, L(1, 3)) || (i == 0 && front)) ? 1 : -1);        // the heads face each other in the open bay between the two arms; in front the tie rod stands before that of the lower front link, so it goes in from ahead
        b.screw(p, F("pickup_", l, ".", c), add(a, L(0, 0, .026*g)), L(0, 0, g), th, 62, "name"_k = "Inner link bolt", "grade"_k = "12.9", "lock"_k = "nyloc", "load"_k = .68, "joint"_k = F("link_in.", k*5+i), "id"_k = F(p, ".inner"));
        e = V(o[2] < w[2] ? -1 : 1);
        b.screw(p, F("upright.", c), add(o, L(0, in(i, L(2, 3)) ? .024 : -.024, 0)), L(0, in(i, L(2, 3)) ? 1 : -1, 0), th, 55, "name"_k = "Outer link bolt", "grade"_k = "12.9", "lock"_k = "nyloc", "load"_k = .68, "joint"_k = F("link_out.", k*5+i), "id"_k = F(p, ".outer"));
        for (const V& row_2 : iter(enumerate(L(.18-.008/n, .82+.008/n)))) {
            const V j = row_2[0], t2 = row_2[1];
            b.screw(p, p, mid(a, o, t2), j == 0 ? sub(a, o) : sub(o, a), "M14x1.25", 8, "name"_k = "Rod end lock nut", "grade"_k = "8.8", "head"_k = "nut", "load"_k = .4, "joint"_k = F("link_", V(j ? "out" : "in"), ".", k*5+i), "id"_k = F(p, ".lock", j+1), "size"_k = 19);
        }
        b.adjust(F("length_", l, ".", c), F(name, " length, ", place), p, mid(a, o, .5), sub(o, a), "thread", "turn", -9, 6, V(1)/24, LINK_TURNS[floordiv(k, 2)][i], F(p, ".lock1"));
    }
    // Shims at the joints. Millimetres.
    b.adjust(F("shim_upper_in.", c), F("Upper pick-up shims, ", place), F("pickup_upper_front.", c), add(inner[2], L(-s*.03, 0, 0)), out, "shim", "mm", 0, 8, .5, 4, F("pickup_upper_front.", c, ".bolt1"));
    b.adjust(F("shim_upper_front_height.", c), F("Upper front pick-up height, ", place), F("pickup_upper_front.", c), add(inner[2], L(0, -.035, 0)), L(0, 1, 0), "shim", "mm", -9, 9, 1, 0, F("pickup_upper_front.", c, ".bolt2"));
    b.adjust(F("shim_upper_rear_height.", c), F("Upper rear pick-up height, ", place), F("pickup_upper_rear.", c), add(inner[3], L(0, -.035, 0)), L(0, 1, 0), "shim", "mm", -9, 9, 1, 0, F("pickup_upper_rear.", c, ".bolt2"));
    b.adjust(F("shim_lower_height.", c), F("Lower pick-up height, ", place), F("pickup_lower_front.", c), add(inner[0], L(0, -.035, 0)), L(0, 1, 0), "shim", "mm", -9, 9, 1, 0, F("pickup_lower_front.", c, ".bolt2"));
    b.adjust(F("shim_tie_height.", c), F(V(front ? "Rack end" : "Toe link"), " height, ", place), F("pickup_tie.", c), add(inner[4], L(0, -.035, 0)), L(0, 1, 0), "shim", "mm", -9, 9, .5, 0, F("pickup_tie.", c, ".bolt2"));
    b.adjust(F("spacer_tie_outer.", c), F("Bump steer spacer, ", place), F("tie.", c), add(outer[4], L(0, .012, 0)), L(0, 1, 0), "shim", "mm", -8, 8, .5, 0, F("tie.", c, ".outer"));
    // Coilover
    V axis = sub(top, bottom); n = dist(top, bottom); V u = each(axis, [&](V x) { return x/n; });
    V valving = L(L("standard", "Standard shim stack", 2.6, "", D("bump"_k = 1., "rebound"_k = 1., "knee"_k = .10)), L("digressive", "Digressive piston", 2.6, "Firm at low speed, soft over bumps", D("bump"_k = 1.25, "rebound"_k = 1.2, "knee"_k = .06)), L("linear", "Linear piston", 2.6, "Force follows speed", D("bump"_k = .85, "rebound"_k = .9, "knee"_k = .30)));
    // Upside-down monotube: the body and the perch are at the top, the rod points down. With the cover of its end open it leaves at the top: in front ahead of the frame, behind between air filter and drive shaft.
    V lean = turned(u, L(0, 0, 1));
    b.part(F("damper.", c), F("Damper, ", place), group, 0, mid(bottom, top), D("shape"_k = "damper", "radius"_k = .024, "rod"_k = .009, "length"_k = round(n+.0192, 3), "reservoir"_k = true, "finish"_k = "gold"), L(F("lower_front.", c), F("lower_rear.", c), frame), "rot"_k = turned(each(u, [&](V x) { return -x; }), L(0, 0, 1)), "explode"_k = front ? L(-.072*s, .55, .165) : L(-.077*s, .55, -.025), "body"_k = F("coil.", k), "variants"_k = valving, "size"_k = L(.05, n, .05), "com"_k = mid(bottom, top));
    b.screw(F("damper.", c), F("lower_front.", c), add(bottom, L(0, 0, front ? .032 : -.032)), L(0, 0, front ? 1 : -1), "M12x1.75", 70, "name"_k = "Lower damper bolt", "lock"_k = "nyloc", "load"_k = .66, "joint"_k = F("coil_bottom.", k), "id"_k = F("damper.", c, ".lower"));
    b.screw(F("damper.", c), frame, add(top, L(0, 0, front ? .032 : -.032)), L(0, 0, front ? 1 : -1), "M12x1.75", 70, "name"_k = "Upper damper bolt", "lock"_k = "nyloc", "load"_k = .66, "joint"_k = F("coil_top.", k), "id"_k = F("damper.", c, ".upper"));
    V kinds = springs(front); V seat = mid(bottom, top, .445);
    b.part(F("perch.", c), F("Spring perch, ", place), group, .22, mid(bottom, top, .80), D("shape"_k = "ring", "radius"_k = .044, "inner"_k = .025, "width"_k = .014, "finish"_k = "blue"), L(F("damper.", c)), "rot"_k = lean, "explode"_k = away(.3, .55), "body"_k = F("coil.", k));
    b.screw(F("perch.", c), F("damper.", c), mid(bottom, top, .817), u, "M60x1.5", 9, "name"_k = "Perch lock ring", "grade"_k = "7075", "head"_k = "nut", "load"_k = .02, "system"_k = F("perch.", k), "id"_k = F("perch.", c, ".ring"));
    b.part(F("spring.", c), F("Spring, ", place), group, 0, seat, D("shape"_k = "spring", "radius"_k = .0375, "wire"_k = kinds[1][4]["wire"], "length"_k = round(.68*n, 3), "coils"_k = 8, "finish"_k = "red"), L(F("damper.", c)), "rot"_k = lean, "size"_k = L(.075, .17, .075), "com"_k = mid(bottom, top, .42), "explode"_k = away(.3, .45), "body"_k = F("coil.", k), "variants"_k = kinds, "default"_k = front ? "standard" : "soft");
    b.parts[F("perch.", c)]["needs"].append(F("spring.", c));
    b.part(F("bump_stop.", c), F("Bump stop, ", place), group, .05, mid(bottom, top, .42), D("shape"_k = "tube", "radius"_k = .018, "inner"_k = .009, "length"_k = .045, "finish"_k = "rubber"), L(F("damper.", c)), "rot"_k = lean, "com"_k = mid(bottom, top, .70), "explode"_k = away(.3, .6), "body"_k = F("coil.", k),
        "variants"_k = L(L("medium", "Medium foam", .05, "", D("rate"_k = 1.8e5, "height"_k = .045)), L("soft", "Soft foam", .045, "Progressive catch", D("rate"_k = 9e4, "height"_k = .045)), L("hard", "Hard rubber", .07, "Abrupt", D("rate"_k = 4.5e5, "height"_k = .040))));
    b.parts[F("spring.", c)]["needs"].append(F("bump_stop.", c));
    const auto pt = [&](V t) -> V { return mid(bottom, top, t); };
    b.adjust(F("perch.", c), F("Spring perch, ", place), F("perch.", c), pt(.80), u, "thread", "turn", -14, 14, .125, k < 2 ? 0 : 10, F("perch.", c, ".ring"));
    b.adjust(F("droop.", c), F("Droop limiter, ", place), F("damper.", c), pt(.58), u, "shim", "mm", 0, 40, 2, 8, F("damper.", c, ".lower"));
    b.adjust(F("packer.", c), F("Bump stop packers, ", place), F("bump_stop.", c), pt(.39), u, "shim", "mm", 0, 24, 1, 6, F("damper.", c, ".upper"));
    for (const V& row_1 : iter(enumerate(L(L("bump_slow", "Low-speed bump"), L("bump_fast", "High-speed bump"), L("rebound_slow", "Low-speed rebound"), L("rebound_fast", "High-speed rebound"))))) {
        const V j = row_1[0], i = row_1[1][0], nm = row_1[1][1];
        b.adjust(F(i, ".", c), F(nm, " clicker, ", place), F("damper.", c), add(pt(j > 1 ? .05 : .93), L(s*.03, 0, .012*(mod(j, 2) ? 1 : -1))), out, "click", "click", 0, 24, 1, 12);
    }
    b.adjust(F("damper_gas.", c), F("Damper gas pressure, ", place), F("damper.", c), add(pt(.9), L(0, 0, -.05)), L(0, 1, 0), "pressure", "bar", 4, 24, .5, 12);
    // Wheel and tyre
    V wide = V(front ? .265 : .305); V rr = .254;
    V rims = L(L("forged", "Forged", front ? 9.6 : 10.8, "", D("width"_k = V(front ? .241 : .292), "stiff"_k = 1.)), L("magnesium", "Magnesium", front ? 7.7 : 8.6, "Light, flexes more", D("width"_k = V(front ? .241 : .292), "stiff"_k = .93)),
        L("wide", "Wide forged", front ? 10.5 : 11.7, "Supports the sidewall", D("width"_k = V(front ? .267 : .318), "stiff"_k = 1.05)), L("cast", "Cast", front ? 12.4 : 13.8, "Heavy and tough", D("width"_k = V(front ? .241 : .292), "stiff"_k = .97)),
        L("broad", "Extra-wide forged", front ? 11.4 : 13.1, "Takes tyres 5 cm wider. They need the wide arches", D("width"_k = V(front ? .286 : .340), "stiff"_k = 1.03, "tyre"_k = V(front ? .315 : .355))));
    b.part(F("rim.", c), F("Rim, ", place), "wheels", 0, w, D("shape"_k = "rim", "radius"_k = rr, "width"_k = rims[0][4]["width"], "spokes"_k = 10, "axis"_k = "x", "finish"_k = "black"), L(F("disc.", c)), "rot"_k = L(0, s > 0 ? V(0) : V(PI), 0), "explode"_k = away(1.05), "body"_k = wh, "variants"_k = rims);
    b.part(F("tyre.", c), F("Tyre, ", place), "wheels", 0, w, D("shape"_k = "tyre", "radius"_k = .343, "inner"_k = rr, "width"_k = wide, "axis"_k = "x", "finish"_k = "rubber"), L(), "explode"_k = away(1.25), "body"_k = wh, "default"_k = "medium",
        "variants"_k = collect([&](V& out_) { for (const V& row_ : iter(COMPOUNDS)) { const V i = row_[0], n = row_[1], dm = row_[2], note = row_[3], d = row_[4]; out_.append(L(i, n, (front ? 10.4 : 12.2)+dm, note, d)); } }));
    b.parts[F("tyre.", c)]["needs"].append(F("rim.", c));
    b.ring(F("rim.", c), F("hub.", c), L(at(.001+.31*rims[0][4]["width"]), .343, w[2]), out, .056, 5, "M14x1.5", 45, "name"_k = "Wheel nut", "head"_k = "nut", "load"_k = .52, "joint"_k = F("wheel.", k));
    b.screw(F("tyre.", c), F("rim.", c), L(at(.08), .343+.205, w[2]), out, "M8x1.25", 10, "name"_k = "Valve stem nut", "grade"_k = "brass", "head"_k = "nut", "load"_k = .35, "system"_k = F("valve.", k));
    b.adjust(F("pressure.", c), F("Tyre pressure, ", place), F("tyre.", c), L(at(.09), .343+.205, w[2]), out, "pressure", "bar", .9, 2.6, .02, front ? 1.45 : 1.5);
    b.adjust(F("balance.", c), F("Balance weight, ", place), F("rim.", c), L(at(.1), .343-.245, w[2]), out, "shim", "g", 0, 80, 5, 40);
    b.adjust(F("spacer.", c), F("Wheel spacer, ", place), F("rim.", c), L(at(-.008), .343, w[2]), out, "shim", "mm", 0, 40, 1, 0, F("rim.", c, ".s1"));
    b.adjust(F("blanket.", c), F("Tyre warmer, ", place), F("tyre.", c), L(at(.02), .68, w[2]), L(0, 1, 0), "pressure", "C", 15, 100, 1, 80);
}
static void axle_parts(Book& b, V a) {
    V n = V(a == 0 ? "front" : "rear"); V frame = "subframe_"+n; const V v2 = a == 0 ? L(.30, 1.12) : L(.30, -1.66); V y = v2[0]; V z = v2[1]; V cs = slice(CORNERS, a*2, a*2+2);
    V bars = a == 0 ? L(L("standard", "Standard bar", .0210, .0150), L("soft", "Thin bar", .0185, .0135), L("stiff", "Thick bar", .0230, .0160), L("solid", "Solid bar", .0210, 0.)) : L(L("standard", "Standard bar", .0145, .0105), L("soft", "Thin bar", .0130, .0095), L("stiff", "Thick bar", .0160, .0110), L("solid", "Solid bar", .0145, 0.));
    V L_ = V(a == 0 ? .68 : .84); b.part("arb_"+n, F("Anti-roll bar, ", n), n, 0, L(0, y, z), D("shape"_k = "tube", "radius"_k = bars[0][2], "inner"_k = bars[0][3], "length"_k = L_, "axis"_k = "x", "finish"_k = "black"), L(frame), "explode"_k = L(0, -.2, a == 0 ? .4 : -.4),
        "variants"_k = each(bars, [&](V i, V nm, V r, V q) { return L(i, nm, rod_mass("chromoly", r, L_, q)+.5, "", D("outer"_k = r, "inner"_k = q, "length"_k = L_)); }));
    for (const V& row_1 : iter(enumerate(zip(cs, L(1, -1))))) {
        const V j = row_1[0], cn = row_1[1][0], s = row_1[1][1];
        V k = a*2+j; V x = (a == 0 ? .37 : .45)*s;
        V d = V(a == 0 ? 1 : -1); V at = V(a == 0 ? .31 : .388); V lk = L(ARB_LINK*s, a == 0 ? .180 : .168, a == 0 ? 1.33 : -1.50);
        V arm = L(x, y, z+(a == 0 ? .18 : .18));
        b.part(F("arb_clamp.", cn), F("Anti-roll bar clamp, ", PLACE[cn]), n, .18, L(at*s, y, z), D("shape"_k = "bracket", "size"_k = L(.03, .05, .05), "bend"_k = "u", "finish"_k = "alloy"), L("arb_"+n), "rot"_k = turned(L(0, 0, -1), L(1, 0, 0)), "com"_k = L(at*s, y, z), "explode"_k = L(0, -.3, a == 0 ? .3 : -.3));
        for (const V& e : iter(L(-1, 1))) b.screw(F("arb_clamp.", cn), frame, L(at*s, y+.0165*e, z+.026), L(0, 0, 1), "M8x1.25", 45, "name"_k = "Bar clamp bolt", "lock"_k = "patch", "joint"_k = F("arb_mount.", a));
        b.part(F("arb_blade.", cn), F("Anti-roll bar blade, ", PLACE[cn]), n, plate_mass("spring steel", .008, .030, .18), L(x, y, z+.09), D("shape"_k = "plate", "size"_k = L(.008, .030, .18), "holes"_k = 5, "finish"_k = "steel"), L("arb_"+n), "explode"_k = L(.25*s, -.1, a == 0 ? .3 : -.3), "size"_k = L(.008, .030, .18), "data"_k = D("thick"_k = .008, "wide"_k = .030, "arm"_k = .18));
        b.screw(F("arb_blade.", cn), "arb_"+n, L(x+.014*s, y, z), L(s, 0, 0), "M10x1.5", 24, "name"_k = "Blade bolt", "lock"_k = "nyloc", "joint"_k = F("arb_mount.", a), "id"_k = F("arb_blade.", cn, ".bolt"));
        b.part(F("arb_link.", cn), F("Drop link, ", PLACE[cn]), n, .19, arm, D("shape"_k = "rod", rest(D("from"_k = L(0, 0, 0), "to"_k = sub(lk, arm))), "radius"_k = .006, "ends"_k = "ball", "finish"_k = "steel"), L(F("arb_blade.", cn), F("lower_rear.", cn)), "explode"_k = L(.3*s, .1, 0), "size"_k = L(a == 0 ? .177 : .097, a == 0 ? .13 : .142, .012), "com"_k = L((a == 0 ? .4525 : .4925)*s, a == 0 ? .241 : .235, a == 0 ? 1.30 : -1.48));
        b.screw(F("arb_link.", cn), F("arb_blade.", cn), add(arm, L(.014*s, 0, 0)), L(s, 0, 0), "M8x1.25", 32, "name"_k = "Upper drop link bolt", "lock"_k = "nyloc", "joint"_k = F("arb_link.", k), "id"_k = F("arb_link.", cn, ".upper"));
        b.screw(F("arb_link.", cn), F("lower_rear.", cn), add(lk, L(0, 0, .011*d)), L(0, 0, d), "M8x1.25", 32, "name"_k = "Lower drop link bolt", "lock"_k = "nyloc", "joint"_k = F("arb_link.", k), "id"_k = F("arb_link.", cn, ".lower"));
        b.screw(F("arb_link.", cn), F("arb_link.", cn), mid(arm, lk, .2), sub(arm, lk), "M8x1.25", 7, "name"_k = "Drop link lock nut", "grade"_k = "8.8", "head"_k = "nut", "load"_k = .4, "joint"_k = F("arb_link.", k), "id"_k = F("arb_link.", cn, ".lock"));
        b.adjust(F("arb_blade.", cn), F("Anti-roll blade angle, ", PLACE[cn]), F("arb_blade.", cn), L(x+.02*s, y, z), L(s, 0, 0), "hole", "", 0, 8, 1, 4, F("arb_blade.", cn, ".bolt"));
        b.adjust(F("arb_hole.", cn), F("Drop link hole, ", PLACE[cn]), F("arb_blade.", cn), add(arm, L(.02*s, 0, 0)), L(s, 0, 0), "hole", "", 0, 4, 1, 2, F("arb_link.", cn, ".upper"));
        b.adjust(F("arb_link.", cn), F("Drop link length, ", PLACE[cn]), F("arb_link.", cn), mid(arm, lk, .5), sub(lk, arm), "thread", "turn", -8, 8, .25, 0, F("arb_link.", cn, ".lock"));
    }
}
static void steering(Book& b) {
    const V v3 = FRONT[4][0]; V y = v3[1]; V z = v3[2];
    V ratios = L(L("standard", "Standard pinion", 5.2, "", D("travel"_k = .0085)), L("quick", "Quick pinion", 5.2, "Faster, heavier steering", D("travel"_k = .0102)), L("slow", "Slow pinion", 5.2, "Calmer", D("travel"_k = .0070)), L("drift", "Long rack", 5.6, "12 mm more travel each way, for large steering angles", D("travel"_k = .0102, "reach"_k = .012)));
    b.part("rack", "Steering rack", "steering", 0, L(0, y, z), D("shape"_k = "group", "parts"_k = L(D("shape"_k = "tube", "radius"_k = .026, "inner"_k = .014, "length"_k = .60, "axis"_k = "x", "finish"_k = "alloy"), D("shape"_k = "rod", "radius"_k = .012, "length"_k = .74, "axis"_k = "x", "finish"_k = "steel"))), L("subframe_front"), "explode"_k = L(0, -.25, -.30), "variants"_k = ratios);
    b.spots("rack", "subframe_front", collect([&](V& out_) { for (const V& x : iter(L(-.22, .22))) for (const V& dy : iter(L(-.033, .033))) out_.append(L(x, y+dy, z-.032)); }), L(0, 0, -1), "M10x1.5", 45, "name"_k = "Rack clamp bolt", "lock"_k = "patch", "joint"_k = "rack.0");
    for (const V& row_1 : iter(L(L(1, "fl"), L(-1, "fr")))) { const V s = row_1[0], c = row_1[1]; b.parts[F("pickup_tie.", c)].update("name"_k = F("Rack end, ", PLACE[c])); b.parts[F("pickup_tie.", c)]["needs"].append("rack"); }
    b.adjust("rack_centre", "Rack centre", "rack", L(0, y, z+.035), L(0, 0, 1), "shim", "mm", -6, 6, .25, 0, "rack.s1");
    b.adjust("rack_stop", "Rack stop collars", "rack", L(.35, y, z), L(1, 0, 0), "shim", "mm", 0, 20, 1, 4);
    b.part("power_steering", "Power steering motor", "steering", 3.4, L(.10, y+.07, z-.02), D("shape"_k = "rod", "radius"_k = .042, "length"_k = .14, "axis"_k = "x", "finish"_k = "black"), L("rack"), "explode"_k = L(.1, .1, .5),
        "variants"_k = L(L("standard", "Standard motor", 3.4, "", D("rate"_k = .90, "assist"_k = 2.3)), L("strong", "High-power motor", 4.3, "Faster steering", D("rate"_k = 1.25, "assist"_k = 3.2)), L("none_fitted", "Light motor", 2.2, "Slower steering", D("rate"_k = .62, "assist"_k = 1.2))));
    b.spots("power_steering", "rack", L(L(.022, y+.035, z-.02), L(.178, y+.035, z-.02), L(.10, y+.035, z-.07)), L(0, 1, 0), "M6x1", 25, "name"_k = "Motor screw", "grade"_k = "8.8", "head"_k = "socket", "system"_k = "assist");
    // From the wheel straight to a joint under the dashboard, and from there inwards to the pinion.
    const auto tube = [&](V r, V a, V q) -> V { return D("shape"_k = "tube", rest(D("from"_k = L(a[0]-.35, a[1]-.488, a[2]-1.072), "to"_k = L(q[0]-.35, q[1]-.488, q[2]-1.072))), "radius"_k = r, "finish"_k = "steel"); };
    b.part("steering_column", "Steering column", "steering", 2.8, L(.35, .488, 1.072), D("shape"_k = "group", "parts"_k = L(tube(.013, L(.35, .603, .784), L(.35, .488, 1.072)), tube(.013, L(.35, .488, 1.072), L(.285, .245, 1.49)), tube(.019, L(.35, .500, 1.042), L(.35, .476, 1.093)), tube(.019, L(.291, .265, 1.455), L(.285, .245, 1.49)),
        all(extra(D("shape"_k = "plate", "size"_k = L(.14, .008, .13), "at"_k = L(0, .055, .008), "finish"_k = "steel"), tube(.022, L(.35, .545, .975), L(.35, .508, 1.025)))))), L("rack"), "explode"_k = L(0, .4, .2), "size"_k = L(.09, .376, .72), "com"_k = L(.33, .44, 1.12));
    b.screw("steering_column", "rack", L(.303, .245, 1.49), L(1, 0, 0), "M8x1.25", 30, "name"_k = "Pinion clamp bolt", "lock"_k = "patch", "joint"_k = "column.0");
    b.screw("steering_column", "steering_column", L(.369, .488, 1.072), L(1, 0, 0), "M8x1.25", 30, "name"_k = "Universal joint bolt", "lock"_k = "patch", "joint"_k = "column.0");
    b.spots("steering_column", "tub", collect([&](V& out_) { for (const V& x : iter(L(.30, .40))) for (const V& z : iter(L(1.035, 1.125))) out_.append(L(x, .539, z)); }), L(0, -1, 0), "M8x1.25", 28, "name"_k = "Column bracket bolt", "grade"_k = "8.8", "system"_k = "column");
    b.part("steering_wheel", "Steering wheel", "steering", 1.5, L(.35, .612, .80), D("glb"_k = true), L("steering_column"), "explode"_k = L(0, .2, -.45), "size"_k = L(.35, .3, .05));
    b.screw("steering_wheel", "steering_column", L(.35, .612, .795), L(0, .4, -.9), "M16x1.5", 20, "name"_k = "Steering wheel nut", "grade"_k = "8.8", "head"_k = "nut", "lock"_k = "nyloc", "load"_k = .4, "joint"_k = "column.0");
    // The shift paddles behind the wheel, each on a pin of its own (tools/body/cabin.py, PIVOT). The gearbox gets no order without them.
    for (const V& row_1 : iter(L(L("l", 1, "left"), L("r", -1, "right")))) {
        const V s = row_1[0], k = row_1[1], side = row_1[2];
        b.part("paddle."+s, "Shift paddle, "+side, "steering", .05, L(.35+.095*k, .5916, .8493), D("glb"_k = true), L("steering_wheel"), "explode"_k = L(.12*k, .1, -.25), "size"_k = L(.08, .03, .08));
        b.screw("paddle."+s, "steering_wheel", L(.35+.056*k, .6101, .8576), L(0, .9293, .3694), "M4x0.7", 36, "name"_k = "Paddle pin", "grade"_k = "8.8", "head"_k = "socket", "lock"_k = "patch");
        b.parts["paddle."+s].set("carrier", "steering_wheel");        // it comes off with the wheel
    }
}
static void hydraulics(Book& b) {
    b.part("pedal_box", "Pedal box", "brakes", 4.6, L(.35, .20, 1.20), D("glb"_k = true), L("tub"), "explode"_k = L(0, .3, -.3), "size"_k = L(.32, .20, .15));
    b.spots("pedal_box", "tub", collect([&](V& out_) { for (const V& x : iter(L(.235, .445))) for (const V& zz : iter(L(1.185, 1.262))) out_.append(L(x, .113, zz)); }), L(0, 1, 0), "M8x1.25", 30, "name"_k = "Pedal box bolt", "system"_k = "pedals");
    b.part("balance_bar", "Balance bar", "brakes", .42, L(.26, .33, 1.55), D("shape"_k = "rod", "radius"_k = .010, "length"_k = .12, "axis"_k = "x", "ends"_k = "ball", "finish"_k = "steel"), L("pedal_box"), "explode"_k = L(0, .35, -.1));
    b.screw("balance_bar", "pedal_box", L(.33, .33, 1.55), L(1, 0, 0), "M10x1.5", 12, "name"_k = "Balance bar lock nut", "grade"_k = "8.8", "head"_k = "nut", "load"_k = .35, "system"_k = "balance", "id"_k = "balance_bar.lock");
    b.screw("balance_bar", "pedal_box", L(.26, .35, 1.55), L(0, 1, 0), "M8x1.25", 20, "name"_k = "Trunnion screw", "head"_k = "socket", "lock"_k = "patch", "system"_k = "pedals");
    b.adjust("balance_bar", "Brake balance bar", "balance_bar", L(.20, .33, 1.55), L(-1, 0, 0), "thread", "turn", -6, 6, .25, 1, "balance_bar.lock");
    b.adjust("pedal_hole", "Brake pedal push rod hole", "pedal_box", L(.26, .34, 1.53), L(1, 0, 0), "hole", "", 0, 4, 1, 2, "balance_bar.s2");
    b.adjust("brake_booster", "Brake force limit", "pedal_box", L(.26, .40, 1.50), L(0, 0, -1), "map", "%", 60, 120, 1, 100);
    for (const V& row_1 : iter(L(L("front", .295, .0206), L("rear", .225, .0206)))) {
        const V n = row_1[0], x = row_1[1], bore = row_1[2];
        V bores = each(L(L(bore, ""), L(bore-.0016, "More pressure, longer pedal"), L(bore+.0016, "Less pressure, shorter pedal")), [&](V d, V note) { return L(F("mm", round(d*1e4)), F(fixed(d*1000, 1), " mm bore"), .62, note, D("bore"_k = d)); });
        b.part("master_"+n, F("Master cylinder, ", n, " circuit"), "brakes", 0, L(x, .33, 1.64), D("shape"_k = "rod", "radius"_k = .017, "length"_k = .15, "axis"_k = "z", "finish"_k = "alloy"), L("balance_bar"), "explode"_k = L(0, .4, .35), "variants"_k = bores);
        b.spots("master_"+n, "tub", L(L(x, .30, 1.585), L(x, .36, 1.585)), L(0, 0, 1), "M8x1.25", 25, "name"_k = "Master cylinder nut", "grade"_k = "8.8", "head"_k = "nut", "lock"_k = "nyloc", "system"_k = "pedals");
        V ax = V(n == "front" ? 0 : 2);
        b.part("brake_line_"+n, F("Brake line, ", n), "brakes", .5, L(x, .20, n == "rear" ? .6 : 1.5), D("shape"_k = "pipe", "path"_k = n == "front" ? L(L(0, .13, .21), L(-.015, -.042, 0), L(-.010, 0, -.05), L(.15, .10, -.10)) : L(L(0, .13, 1.11), L(.02, -.04, 0), L(.15, .10, -1.95)), "radius"_k = .003, "finish"_k = "copper"), L("master_"+n), "explode"_k = L(0, -.3, 0), "size"_k = L(.6, .05, 1.6), "com"_k = L(x, .245, n == "front" ? 1.54 : .165));
        b.screw("brake_line_"+n, "master_"+n, L(x, .33, 1.72), L(0, 0, 1), "M10x1", 14, "name"_k = "Pipe union", "grade"_k = "brass", "load"_k = .45, "system"_k = "fluid."+n);
        for (const V& row_2 : iter(n == "front" ? L(L(-.008, .182, 1.55), L(-.015, .160, 1.50)) : L(L(.020, .160, .60), L(.048, .168, .10), L(.078, .204, -.35), L(.112, .250, -.80)))) { const V d = row_2[0], y = row_2[1], z = row_2[2]; b.screw("brake_line_"+n, "tub", L(x+d, y-.004, z), L(0, -1, 0), "M5x0.8", 10, "name"_k = "Pipe clip screw", "grade"_k = "8.8", "head"_k = "torx", "load"_k = .4, "system"_k = "fluid."+n); }
        b.part("reservoir_"+n, F("Brake fluid reservoir, ", n), "brakes", .45, L(x, .48, 1.66), D("shape"_k = "tank", "radius"_k = .028, "length"_k = .08, "finish"_k = "plastic"), L("master_"+n), "explode"_k = L(0, .6, .3), "data"_k = D("boil"_k = 312., "wet"_k = 205.));
        b.screw("reservoir_"+n, "tub", L(x, .47, 1.63), L(0, 0, -1), "M6x1", 14, "name"_k = "Reservoir screw", "grade"_k = "8.8", "head"_k = "torx", "load"_k = .4, "system"_k = "fluid."+n);
        b.adjust("brake_fluid_"+n, F("Brake fluid level, ", n), "reservoir_"+n, L(x, .53, 1.66), L(0, 1, 0), "fill", "ml", 0, 120, 5, 100);
    }
    b.part("abs_unit", "ABS hydraulic unit", "brakes", 2.3, L(-.25, .36, 1.66), D("shape"_k = "box", "size"_k = L(.12, .09, .10), "finish"_k = "alloy"), L("brake_line_front", "brake_line_rear"), "explode"_k = L(-.1, .4, .3));
    b.spots("abs_unit", "tub", L(L(-.29, .31, 1.66), L(-.21, .31, 1.66), L(-.25, .31, 1.62)), L(0, -1, 0), "M6x1", 20, "name"_k = "ABS bracket bolt", "grade"_k = "8.8", "system"_k = "abs");
}
}
