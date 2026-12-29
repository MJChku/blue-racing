// How long each kind of part lasts, and what a worn one does. The laws of wear are in engine/ageing.cpp, the sums in wear.cpp.
// Lives are in hours at the pace of the reference lap, about 150 km each. They are estimates, held against a few published overhaul intervals of GT race cars, see engine/NOTES.md.
#pragma once
#include <vector>

namespace game::car {
struct Use { const char* sum; double hours; };                         // a sum of engine/ageing.def and the hours at which it uses up the life. `starts` counts starts, not hours
struct Life {
    const char* kind; std::vector<Use> uses; double renew;             // several sums add. renew: share of the life at which the manual renews it
    const char *end, *felt;                                            // what happens at the end: a verb phrase, and with it the part is broken; one word does something else; none: it only gets worse. felt: before that
};
struct Sums { const char* name; std::vector<double> x; };
// Sums of one hour of the reference lap: standard car, dry, Push, 20.6 km in 497 s. Lists are per corner, side, link or gear. First and second gear are given as much as a start needs.
inline const std::vector<Sums> REFERENCE = {
    {"run_time", {3600.}}, {"distance", {150000.}}, {"crank_turns", {404000.}}, {"oil_heat", {5360.}}, {"coolant_heat", {3240.}}, {"exhaust_heat", {4420.}}, {"ring_work", {84700000000.}}, {"rod_cycles", {83900.}},
    {"pressure_cycles", {82000.}}, {"fuel_used", {60.6}}, {"air_used", {773.}}, {"turbo_slide", {158000.}}, {"clutch_work", {1390000.}}, {"gear_load", {500., 500., 2160., 5370., 7480., 4500., 2610.}},
    {"shift_work", {6400., 6400., 34200., 52800., 36000., 16200., 3560.}}, {"final_load", {16600.}}, {"diff_work", {556000.}}, {"shaft_load", {19700.}}, {"bearing_load", {300000., 300000., 700000., 700000.}},
    {"hub_load", {6000000., 6000000., 30000000., 30000000.}}, {"joint_work", {15500., 15700., 7400., 7350., 7300., 15500., 15700., 7400., 7350., 7300., 12900., 14900., 14400., 14600., 4000., 12900., 14900., 14400., 14600., 4000.}},
    {"damper_work", {129000., 129000., 238000., 238000.}}, {"damper_slide", {168., 168., 212., 212.}}, {"spring_load", {3350., 3350., 11900., 11900.}}, {"rack_work", {289000.}}, {"mount_load", {1240.}}, {"rubber_heat", {1400.}},
    {"disc_swings", {1.2, 1.2, .9, .9}}, {"fluid_heat", {1480.}}, {"line_work", {2700000000., 2700000000., 3040000000., 3040000000.}}, {"starts", {1.}}};
// kind: {{sum, hours}}, share, end, what is felt before
inline const std::vector<Life> LIVES = {
    // engine
    {"engine_oil_type", {{"oil_heat", 14.}, {"fuel_used", 30.}}, .7, nullptr, "thinner oil with less additive: the bearings lose their film and wear, and so does all that slides"},
    {"oil_filter", {{"crank_turns", 20.}}, .5, nullptr, "less oil pressure, and once it is full the oil goes round it unfiltered"},
    {"plug", {{"crank_turns", 25.}}, .6, nullptr, "the gap grows and its edges get round: it asks more of the coil and misfires under boost once that is tired too"},
    {"coil", {{"coolant_heat", 300.}}, .6, "has died", "less voltage: worn plugs misfire under boost, then a dead cylinder"},
    {"injector", {{"fuel_used", 200.}}, .5, nullptr, "less fuel at full power"},
    {"valve_seat", {}, .5, nullptr, "the valves sink, their lash closes"},
    {"valve_seal", {{"oil_heat", 120.}}, .6, nullptr, "the engine burns oil"},
    {"valve_spring", {{"crank_turns", 90.}}, .6, "has broken", "less spring load, so the valves float earlier; a broken one drops its valve"},
    {"retainer", {{"crank_turns", 400.}}, .5, "has cracked", "the valve drops"},
    {"keeper", {{"crank_turns", 400.}}, .5, "has cracked", "the valve drops"},
    {"shim", {{"crank_turns", 300.}}, .5, nullptr, "more valve lash"},
    {"tappet", {{"crank_turns", 250.}}, .5, nullptr, "more valve lash"},
    {"cam_intake", {{"crank_turns", 300.}}, .5, nullptr, "less valve lift, less power"},
    {"cam_exhaust", {{"crank_turns", 300.}}, .5, nullptr, "less valve lift, less power"},
    {"cam_cap_intake", {{"crank_turns", 500.}}, .5, nullptr, "oil leaks past the camshaft, less oil pressure"},
    {"cam_cap_exhaust", {{"crank_turns", 500.}}, .5, nullptr, "oil leaks past the camshaft, less oil pressure"},
    {"cam_sprocket_intake", {{"crank_turns", 300.}}, .5, nullptr, "late cams"},
    {"cam_sprocket_exhaust", {{"crank_turns", 300.}}, .5, nullptr, "late cams"},
    {"timing_chain", {{"crank_turns", 150.}}, .6, "chain", "it gets longer and the cams run late; when it breaks, the valves hit the pistons"},
    {"chain_tensioner", {{"crank_turns", 200.}}, .6, nullptr, "late cams"},
    {"chain_guide", {{"crank_turns", 150.}}, .6, nullptr, "late cams"},
    {"ring_top", {{"ring_work", 400.}}, .15, nullptr, "blow-by: less compression and power"},
    {"ring_second", {{"ring_work", 400.}}, .15, nullptr, "blow-by: less compression and power"},
    {"ring_oil", {{"ring_work", 300.}}, .2, nullptr, "the engine burns oil"},
    {"block", {{"ring_work", 600.}}, .3, nullptr, "wider bores, so wider ring gaps"},
    {"piston", {{"pressure_cycles", 200.}, {"ring_work", 400.}}, .45, "rod", "it cracks and takes its rod along"},
    {"con_rod", {{"rod_cycles", 150.}}, .45, "rod", "it breaks and goes through the block"},
    {"rod_cap", {{"rod_cycles", 150.}}, .45, "rod", "it breaks and lets the rod go"},
    {"wrist_pin", {{"pressure_cycles", 500.}}, .2, nullptr, "knocks"},
    {"crankshaft", {{"crank_turns", 350.}}, .3, "has broken", "wider bearings"},
    {"main_shell", {{"crank_turns", 100.}}, .6, "seize", "oil pressure falls, then the bearing seizes"},
    {"rod_shell", {{"crank_turns", 100.}}, .6, "seize", "oil pressure falls, then the bearing seizes"},
    {"thrust_washer", {{"crank_turns", 200.}, {"clutch_work", 200.}}, .6, nullptr, "the crankshaft walks"},
    {"oil_pump", {{"crank_turns", 300.}}, .4, nullptr, "less oil pressure at low revs"},
    {"sump_gasket", {{"oil_heat", 150.}}, .7, nullptr, "oil weeps out"},
    {"timing_cover_gasket", {{"oil_heat", 150.}}, .7, nullptr, "oil weeps out"},
    {"cam_cover_gasket", {{"oil_heat", 130.}}, .7, nullptr, "oil weeps out"},
    {"crank_seal", {{"crank_turns", 200.}, {"oil_heat", 250.}}, .6, nullptr, "oil weeps out"},
    {"head_gasket", {{"pressure_cycles", 130.}}, .6, "blown", "compression and coolant are lost"},
    {"core_plug", {{"coolant_heat", 600.}}, .3, nullptr, "coolant weeps out"},
    {"engine_mount", {{"mount_load", 150.}}, .6, "has torn", "the engine moves more"},
    {"crank_pulley", {{"crank_turns", 300.}}, .5, "has come apart", "it throws the belt"},
    {"flywheel", {{"clutch_work", 250.}}, .4, nullptr, "heat cracks: the clutch holds less"},
    {"alternator", {{"crank_turns", 200.}}, .6, "has died", "less current, then none"},
    {"drive_belt", {{"crank_turns", 80.}, {"coolant_heat", 160.}}, .6, "has snapped", "it slips: the water pump and the alternator slow down, then stop"},
    {"starter", {{"starts", 2000.}}, .6, "has died", "the engine does not start"},
    // turbochargers and air
    {"turbo", {{"turbo_slide", 120.}, {"exhaust_heat", 200.}}, .6, "has seized", "slower to spool, less boost"},
    {"turbo_oil", {{"oil_heat", 150.}}, .6, nullptr, "carbon in the pipe starves the turbocharger"},
    {"wastegate", {{"exhaust_heat", 200.}}, .6, nullptr, "it leaks, less boost"},
    {"header", {{"exhaust_heat", 180.}}, .6, "crack", "scale and warped flanges hold the gas back: less power"},
    {"header_gasket", {{"exhaust_heat", 100.}}, .7, nullptr, "it leaks before the turbine, less boost"},
    {"downpipe", {{"exhaust_heat", 250.}}, .6, "crack", "loud"},
    {"exhaust", {{"exhaust_heat", 300.}}, .6, "crack", "loud"},
    {"intercooler", {{"distance", 300.}}, .4, nullptr, "oil film and dirt: hotter air, less power"},
    {"boost_pipe_hot", {{"coolant_heat", 200.}}, .6, "has burst", "no boost"},
    {"boost_pipe_cold", {{"coolant_heat", 250.}}, .6, "has burst", "no boost"},
    {"air_filter", {{"air_used", 25.}}, .5, nullptr, "less power at the top"},
    {"intake_gasket", {{"coolant_heat", 300.}}, .7, nullptr, "it leaks, less boost"},
    {"throttle_body", {{"air_used", 250.}}, .4, nullptr, "deposits: slower to open"},
    {"blow_off", {{"crank_turns", 200.}}, .6, nullptr, "its diaphragm leaks, less boost"},
    // cooling
    {"radiator", {{"distance", 150.}}, .5, nullptr, "grit in the fins: hotter coolant"},
    {"oil_cooler", {{"distance", 200.}}, .5, nullptr, "grit in the fins: hotter oil"},
    {"radiator_fan", {{"run_time", 300.}}, .6, "has died", "hotter when slow"},
    {"water_pump", {{"crank_turns", 120.}}, .6, "has seized", "less coolant flow, then the engine boils"},
    {"water_pump_gasket", {{"coolant_heat", 200.}}, .6, nullptr, "coolant weeps out"},
    {"thermostat", {{"coolant_heat", 200.}}, .6, nullptr, "its wax drifts and it opens late: hotter coolant"},
    {"coolant_pipes", {{"coolant_heat", 150.}}, .6, "has burst", "the hoses go hard, then one bursts and the coolant is gone in a minute"},
    {"oil_cooler_lines", {{"oil_heat", 200.}}, .6, "has burst", "a hose bursts and the oil is gone in a minute"},
    // fuel and electrics
    {"fuel_pump", {{"run_time", 150.}}, .6, "has died", "less fuel at full power, then none"},
    {"fuel_regulator", {{"fuel_used", 250.}}, .6, nullptr, "less fuel pressure"},
    {"fuel_filter", {{"fuel_used", 60.}}, .5, nullptr, "less fuel at full power"},
    {"battery", {{"run_time", 250.}, {"starts", 1500.}}, .6, nullptr, "it runs flat sooner"},
    // chassis
    {"bearing", {{"bearing_load", 60.}}, .5, "has collapsed", "play at the wheel, then the wheel comes off"},
    {"hub", {{"hub_load", 120.}}, .5, "has broken", "the wheel comes off"},
    {"upright", {{"hub_load", 300.}}, .5, "crack", "it bends more"},
    {"lower_front", {{"joint_work", 70.}}, .5, "has pulled out of its joint", "play in the joint: vague steering, knocking"},
    {"lower_rear", {{"joint_work", 70.}}, .5, "has pulled out of its joint", "play in the joint: vague steering, knocking"},
    {"upper_front", {{"joint_work", 70.}}, .5, "has pulled out of its joint", "play in the joint: vague steering, knocking"},
    {"upper_rear", {{"joint_work", 70.}}, .5, "has pulled out of its joint", "play in the joint: vague steering, knocking"},
    {"tie", {{"joint_work", 70.}}, .5, "has pulled out of its joint", "play in the joint: vague steering, knocking"},
    {"damper", {{"damper_slide", 60.}, {"damper_work", 60.}}, .7, nullptr, "thin oil and lost gas: the car floats and the wheel hops"},
    {"spring", {{"spring_load", 200.}}, .5, "has broken", "it sets, and the car sits lower at that corner"},
    {"bump_stop", {{"damper_slide", 120.}}, .6, nullptr, "softer on the stops"},
    {"arb_clamp", {{"damper_slide", 80.}}, .6, nullptr, "play in the bushes: the bar works late"},
    {"arb_link", {{"damper_slide", 80.}}, .6, "has pulled out of its joint", "play: the bar works late"},
    {"rack", {{"rack_work", 150.}}, .5, nullptr, "play in the steering"},
    {"power_steering", {{"rack_work", 200.}}, .6, "has died", "slower steering"},
    // wheels and brakes
    {"rim", {{"hub_load", 140.}}, .5, "crack", "a cracked rim loses its air"},
    {"bell", {{"disc_swings", 60.}}, .5, nullptr, "the disc rattles on its bobbins"},
    {"caliper", {{"fluid_heat", 1500.}, {"line_work", 50.}}, .5, nullptr, "the pistons stick: less braking; in the end it weeps"},
    {"brake_hose", {{"line_work", 120.}, {"run_time", 150.}}, .5, "has burst", "it swells: a long pedal; when it bursts, that circuit is gone"},
    {"master_front", {{"line_work", 120.}}, .5, nullptr, "fluid slips past its seal: a long pedal"},
    {"master_rear", {{"line_work", 120.}}, .5, nullptr, "fluid slips past its seal: a long pedal"},
    // gearbox
    {"clutch", {{"clutch_work", 45.}}, .6, "has burnt out", "it holds less, slips at full torque and burns"},
    {"gear", {{"gear_load", 180.}, {"shift_work", 80.}}, .6, "has lost its teeth", "pitted teeth and round dogs: a little drag, then no gear"},
    {"shift_forks", {{"shift_work", 120.}}, .6, nullptr, "slower changes"},
    {"shifter", {{"shift_work", 200.}}, .6, nullptr, "slower changes"},
    {"diff_plates", {{"diff_work", 50.}}, .6, nullptr, "less lock: the inside wheel spins"},
    {"crown_wheel", {{"final_load", 100.}}, .6, "has lost its teeth", "drag"},
    {"diff_carrier", {{"final_load", 150.}}, .6, nullptr, "worn bearings: drag"},
    {"input_shaft", {{"final_load", 250.}}, .5, "has broken", "no drive"},
    {"output_shaft", {{"final_load", 250.}}, .5, "has broken", "no drive"},
    {"gear_oil_type", {{"distance", 40.}}, .6, nullptr, "a thinner film: the gears pit faster, the differential locks less"},
    {"drive_shaft", {{"shaft_load", 60.}}, .6, "has broken", "no drive"},
    {"skirt", {{"distance", 60.}}, .6, nullptr, "its edge wears off: less downforce"},
};
// Not parts of their own: the fluids and the age of rubber and iron. They stand in `aged`.
struct Fluid { const char* id; std::vector<Use> uses; double renew; const char *felt, *name; };
inline const std::vector<Fluid> FLUIDS = {
    {"coolant", {{"coolant_heat", 150.}}, .6, "its inhibitors are used up: the water pump and the core plugs corrode", "Coolant"},
    {"brake_fluid_front", {{"run_time", 30.}, {"fluid_heat", 600.}}, .6, "it takes up water and boils at a lower temperature: the pedal goes to the floor", "Brake fluid, front"},
    {"brake_fluid_rear", {{"run_time", 30.}, {"fluid_heat", 600.}}, .6, "it takes up water and boils at a lower temperature: the pedal goes to the floor", "Brake fluid, rear"}};
// What a worn part does to its numbers: a share at the end of its life, or an amount.
struct Fade { const char* property; double by; bool amount; };
inline const std::vector<std::pair<const char*, std::vector<Fade>>> FADES = {
    {"air_filter", {{"pipe", .8, false}}}, {"radiator", {{"area", -.25, false}}}, {"oil_cooler", {{"area", -.25, false}}}, {"intercooler", {{"cool", -.15, false}}}, {"upright", {{"stiff", -.2, false}}},
    {"fuel_filter", {{"flow", -.35, false}}}, {"fuel_pump", {{"flow", -.25, false}}}, {"injector", {{"flow", -.12, false}}}, {"thermostat", {{"opens", 7., true}}}, {"turbo", {{"nozzle", .1, false}}},
    {"header", {{"pipe", .3, false}}}, {"throttle_body", {{"time", .4, false}}}, {"clutch", {{"torque", -.4, false}}}, {"power_steering", {{"rate", -.4, false}}}, {"shifter", {{"up", 1., false}, {"down", 1., false}}},
    {"diff_plates", {{"plates", -.6, false}}}, {"gear_oil_type", {{"viscous", -.3, false}}}, {"damper", {{"bump", -.45, false}, {"rebound", -.5, false}}}, {"bump_stop", {{"rate", -.4, false}}},
    {"engine_mount", {{"rate", -.35, false}}}, {"brake_hose", {{"swell", 1.2, true}}}};
// Free play in m that a worn joint has at the end of its life, by the joint of the engine that feels it. Nothing up to a third of its life.
struct Play { const char *stem, *kind; double most; };
inline constexpr Play PLAYS[] = {{"hub", "bearing", .00012}, {"arb_link", "arb_link", .0005}, {"arb_mount", "arb_clamp", .0006}, {"rack", "rack", .0004}, {"disc", "bell", .0003}, {"link_in", "link", .00020}, {"link_out", "link", .00020}};
// Seals that weep once they are hard: fluid as in engine/spec.def, m2 of the hole at the end of their life. A burst hose is a hole at once.
struct Weep { const char* kind; int fluid; double hole; };
inline constexpr Weep WEEPS[] = {{"sump_gasket", 1, 3e-7}, {"timing_cover_gasket", 1, 2e-7}, {"cam_cover_gasket", 1, 2e-7}, {"crank_seal", 1, 3e-7}, {"water_pump_gasket", 2, 3e-7}, {"core_plug", 2, 2e-7}, {"caliper", 4, 2e-10}, {"drain_washer", 1, 1e-7}, {"coolant_pipes", 2, 1.5e-7}, {"oil_cooler_lines", 0, 1e-7}};
inline constexpr Weep BURSTS[] = {{"coolant_pipes", 2, 2e-5}, {"oil_cooler_lines", 0, 1.2e-5}, {"brake_hose", 4, 7e-6}};
// A gasket that has been hot under load has taken its shape. Fitted again it seals worse: so much of its life is gone. The workshop always takes a new one.
inline constexpr std::pair<const char*, double> REUSE[] = {{"head_gasket", .5}, {"sump_gasket", .3}, {"timing_cover_gasket", .3}, {"cam_cover_gasket", .25}, {"water_pump_gasket", .3}, {"header_gasket", .4}, {"intake_gasket", .3}, {"drain_washer", .8}, {"crank_seal", .3}};
// ppm of metal in the oil that the whole life of one such part leaves (estimates)
inline constexpr std::pair<const char*, double> METAL[] = {
    {"main_shell", 20.}, {"rod_shell", 12.5}, {"ring_top", 60.}, {"ring_second", 60.}, {"block", 400.}, {"cam_intake", 60.}, {"cam_exhaust", 60.}, {"tappet", 4.}, {"timing_chain", 60.}, {"turbo", 40.}, {"oil_pump", 60.}, {"crankshaft", 100.}, {"thrust_washer", 40.}};
// A dead one does the same as none at all. What breaks otherwise has its own place: rods and shafts lose strength, links and hubs open their joint, hoses leave a hole.
inline constexpr const char* DEAD[] = {"coil", "valve_spring", "retainer", "keeper", "crankshaft", "alternator", "drive_belt", "starter", "turbo", "boost_pipe_hot", "boost_pipe_cold", "radiator_fan", "water_pump", "fuel_pump", "power_steering", "timing_chain", "gear"};
// What the oil in the engine rubs past: it wears faster with dirty oil
inline constexpr const char* GRIMY[] = {"shim", "tappet", "cam_intake", "cam_exhaust", "cam_cap_intake", "cam_cap_exhaust", "cam_sprocket_intake", "cam_sprocket_exhaust", "timing_chain", "chain_tensioner", "chain_guide", "ring_top", "ring_second", "ring_oil", "block", "piston", "wrist_pin", "crankshaft", "main_shell", "rod_shell", "thrust_washer", "oil_pump"};
}
