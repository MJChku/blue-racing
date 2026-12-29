// What a workshop measures to know how worn the car is. The readings are in wear.py; the limits are those a manual would give (estimates).
#include "service.hpp"
namespace game::book::service {
static const V SIDE = D("l"_k = "left", "r"_k = "right");
void service(Book& b) {
    const auto g = [&](auto&&... t) { return b.gauge(std::forward<decltype(t)>(t)...); }; V have = b.parts;
    V name, k; for (const V& c : iter(CORNERS)) {
        V at = PLACE[c];
        g("tread."+c, F("Tread depth, ", at), "tyre."+c, "Tread depth gauge", "mm", 1.6, 9., .1, "effect"_k = "Worn tread runs hotter and lets go in the rain. At the end the tyre bursts.");
        g("rubber."+c, F("Rubber hardness, ", at), "tyre."+c, "Shore A hardness gauge", "Shore", 55, 70, 1, "effect"_k = "Heat makes the rubber hard, and hard rubber grips less.");
        g("pad_depth."+c, F("Brake lining, ", at), "pad_outer."+c, "Lining gauge", "mm", 3., 11.5, .1, "on"_k = L("pad_inner."+c), "effect"_k = "A thin lining passes more heat to the fluid and is soon gone: then steel runs on steel.");
        g("disc_thickness."+c, F("Disc thickness, ", at), "disc."+c, "Micrometer", "mm", 34.4, 36.1, .01, "effect"_k = "A thin disc holds less heat, runs hotter and cracks.");
        g("disc_crack."+c, F("Longest heat crack in the disc, ", at), "disc."+c, "Steel rule", "mm", 0, 25, 1, "effect"_k = "Each hard stop lets the cracks grow, until the disc breaks.");
        g("wheel_play."+c, F("Play of the wheel, ", at), "bearing."+c, "Dial gauge on the rim", "mm", 0, .1, .01, "on"_k = L("rim."+c), "effect"_k = "The wheel bearing is worn. It will collapse, and the wheel comes off.");
        g("joint_play."+c, F("Most play in the rod ends, ", at), "lower_front."+c, "Pry bar and dial gauge", "mm", 0, .10, .01, "effect"_k = "Loose rod ends make the steering vague. A worn one pulls out of its joint. Read them one by one with the link off, or renew the set.");
        g("damper_force."+c, F("Damping force, share of its card, ", at), "damper."+c, "Damper dynamometer", "%", 70, 105, 1, "off"_k = L("damper."+c), "effect"_k = "Its oil is thin and its gas is lost: the wheel hops and the car floats.");
        g("spring_length."+c, F("Free length of the spring, ", at), "spring."+c, "Steel rule", "mm", c[0] == "f" ? 197 : 202, c[0] == "f" ? 201 : 206, .5, "off"_k = L("spring."+c), "effect"_k = "The spring has set. The car sits low on this corner.");
        g("hose_swell."+c, F("Swelling of the brake hose under pressure, ", at), "brake_hose."+c, "Caliper gauge", "mm", 0, .5, .05, "effect"_k = "The pedal gets long. In the end the hose bursts and its circuit is lost.");
        for (const V& row_2 : iter(L(L("hub", "hub"), L("upright", "upright"), L("rim", "rim")))) {
            const V k = row_2[0], name = row_2[1];
            g(F("crack_", k, ".", c), F("Longest crack in the ", name, ", ", at), F(k, ".", c), "Dye penetrant", "mm", 0, .3, .1, "off"_k = L(F(k, ".", c)), "effect"_k = "A crack that shows does not stop growing.");
        }
    }
    for (const V& row_1 : iter(SIDE.items())) {
        const V s = row_1[0], name = row_1[1];
        g("shaft_crack."+s, F("Longest crack in the drive shaft, ", name), "drive_shaft."+s, "Dye penetrant", "mm", 0, .3, .1, "off"_k = L("drive_shaft."+s), "effect"_k = "A crack that shows does not stop growing.");
        g("turbo_play."+s, F("Play of the turbocharger shaft, ", name), "turbo."+s, "Dial gauge", "mm", .02, .15, .01, "off"_k = L("air_filter."+s), "effect"_k = "The wheels touch the housing: less boost, then the turbocharger seizes.");
        g("air_drop."+s, F("Pressure drop over the air filter, ", name), "air_filter."+s, "Water gauge", "mbar", 0, 25, 1, "effect"_k = "A clogged filter costs power at high revs.");
        for (const V& cam : iter(L("intake", "exhaust"))) {
            g(F("cam_lift_", cam, ".", s), F(cam.capitalize(), " cam lift, share of new, ", name), F("cam_", cam, ".", s), "Dial gauge", "%", 97.5, 100, .1, "off"_k = L("cam_cover."+s), "effect"_k = "Worn lobes open the valves less, which costs power.");
        }
    }
    V s; for (const V& n : iter(range(1, 9))) {
        s = V(mod(n, 2) ? "l" : "r");
        g(F("compression.", n), F("Compression, cylinder ", n), "head."+s, "Compression tester", "bar", 12, 15, .1, "off"_k = L(F("plug.", n)), "effect"_k = "Gas gets past the rings, a valve or the head gasket. The leak-down test says how much.");
        g(F("spark_gap.", n), F("Gap of the spark plug, cylinder ", n), F("plug.", n), "Feeler gauge", "mm", .6, .85, .01, "off"_k = L(F("plug.", n)), "change"_k = F("plug_gap.", n), "gain"_k = 1, "effect"_k = "Too wide a gap misfires under boost. Too narrow a one burns badly.");
        for (const V& row_2 : iter(L(L("con_rod", "connecting rod"), L("piston", "piston")))) {
            const V k = row_2[0], name = row_2[1];
            g(F("crack_", k, ".", n), F("Longest crack in the ", name, ", cylinder ", n), F(k, ".", n), "Dye penetrant", "mm", 0, .3, .1, "off"_k = L(F(k, ".", n)), "effect"_k = "It breaks at high revs and goes through the block.");
        }
    }
    g("oil_metal", "Metal in the engine oil", "engine_oil_type", "Oil sample", "ppm", 0, 100, 1, "effect"_k = "Something inside the engine wears fast: read the bearings, the cams and the rings.");
    g("oil_viscosity", "Viscosity of the engine oil at 100 °C, share of new", "engine_oil_type", "Oil sample", "%", 86, 101, 1, "effect"_k = "Fuel and shear have thinned it. The bearings lose their film.");
    g("oil_additives", "Additives left in the engine oil", "engine_oil_type", "Oil sample", "%", 30, 100, 1, "effect"_k = "Without additives, everything in the engine that slides wears faster.");
    g("oil_filter_drop", "Pressure drop over the oil filter", "oil_filter", "Oil pressure gauge", "bar", .1, .5, .01, "effect"_k = "Over .7 bar its bypass opens and dirty oil goes to the bearings.");
    g("gear_oil_sample", "Additives left in the gearbox oil", "gear_oil_type", "Oil sample", "%", 40, 100, 1, "effect"_k = "The film gets thin and the gear teeth pit.");
    g("belt_ribs", "Rib depth of the drive belt", "drive_belt", "Belt wear gauge", "mm", 1.5, 2.4, .05, "effect"_k = "A worn belt slips, then snaps: no coolant flow and no current.");
    g("chain_stretch", "Travel of the chain tensioner", "chain_tensioner", "Depth gauge", "mm", 0, 4, .1, "effect"_k = "The chain and its guides are worn and the cams run late. When it breaks, the valves hit the pistons.");
    g("battery_health", "Capacity of the battery", "battery", "Battery tester", "%", 70, 100, 1, "effect"_k = "An old battery does not last long without the alternator.");
    g("battery_voltage", "Voltage of the battery at rest", "battery", "Multimeter", "V", 12.3, 12.8, .01, "effect"_k = "The alternator does not keep up. Look at the belt and the alternator.");
    g("coolant_inhibitor", "Corrosion inhibitor left in the coolant", "header_tank", "Test strip", "%", 40, 100, 5, "effect"_k = "Old coolant eats the water pump and the core plugs. Flush it.");
    for (const V& row_1 : iter(L(L("front", "front"), L("rear", "rear")))) { const V a = row_1[0], name = row_1[1]; g("fluid_water."+a, F("Water in the brake fluid, ", name), "reservoir_"+a, "Brake fluid tester", "%", 0, 2.2, .1, "effect"_k = "Wet fluid boils in a hard stop and the pedal goes to the floor. Flush it."); }
    g("clutch_lining", "Clutch lining", "clutch", "Feeler through the inspection hole", "mm", 2.3, 3.3, .05, "effect"_k = "The clutch slips at full torque, gets hot and burns.");
    g("gear_backlash", "Most backlash of the gears", "gear_case", "Dial gauge", "mm", .08, .30, .01, "effect"_k = "The teeth are pitted and the dogs are round. In the end a gear loses its teeth.");
    g("final_backlash", "Backlash of the crown wheel", "crown_wheel", "Dial gauge", "mm", .10, .25, .01, "effect"_k = "A worn final drive runs hot and loses its teeth.");
    g("diff_breakaway", "Breakaway torque of the differential, share of its setting", "diff_plates", "Torque wrench on a wheel", "%", 65, 105, 1, "effect"_k = "The plates are worn: the inside wheel spins on the way out of a bend.");
    g("fuel_flow", "Flow of the fuel pump through its filter, share of new", "fuel_pump", "Measuring jug", "%", 80, 100, 1, "effect"_k = "The mixture runs lean at full power. Look at the filter first.");
    g("hose_hardness", "Hardness of the coolant hoses", "coolant_pipes", "Shore A hardness gauge", "Shore", 55, 75, 1, "effect"_k = "Hard hoses crack at the clamps, and the coolant is gone in a minute.");
    for (const V& i : iter(each(b.gauges.values(), [&](V x) { return x["part"]; }))) {
        if (!in(i, have)) throw std::invalid_argument("Gauge on unknown part "+i.s());
    }
}
}
