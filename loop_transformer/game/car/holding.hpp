// What the engine has to know of every part and screw to work on them while the car moves (engine/hold_*.def). Only data, no law.
// Masses, places and threads come from the catalogue. The rest stands in holding.cpp with its source, or marked as an estimate. SI units.
#pragma once
#include "tables.hpp"
#include <map>

namespace game::car {
#define X(name, count) double name[count];
struct PieceRow {
#include "../../engine/hold_piece.def"
};
struct ScrewRow {
#include "../../engine/hold_screw.def"
};
struct TieRow {
#include "../../engine/hold_tie.def"
};
struct ShapeRow {
#include "../../engine/hold_shape.def"
};
struct PushRow {
#include "../../engine/hold_push.def"
};
struct ClusterRow {
#include "../../engine/hold_row.def"
};
struct SeatRow {
#include "../../engine/hold_seat.def"
};
struct KnobRow {
#include "../../engine/hold_knob.def"
};
struct MachineRow {
#include "../../engine/hold_machine.def"
};
struct StackRow {
#include "../../engine/hold_stack.def"
};
struct HeldRow {
#include "../../engine/hold_state.def"
};
#undef X
constexpr size_t SCREW_COLUMNS = sizeof(ScrewRow)/sizeof(double), STATE_FROM = offsetof(ScrewRow, turns)/sizeof(double), SCREW_STATE = SCREW_COLUMNS-STATE_FROM;
inline double* state(ScrewRow& r) { return r.turns; }                  // from here on a row says how its screw stands
inline const double* state(const ScrewRow& r) { return r.turns; }

struct Seal { int fluid; double area, contact, perimeter, factor, gap, bore; };
struct Row {                                                           // equal screws between two parts, which no joint of the engine looks after
    int part, onto; std::string name; std::vector<int> ids; double slack = 0.;       // slack: N of clamp, half of what it should be, below which it counts as slack
    bool sealed = false; Seal seal{};
};
struct FittingPiece { std::string name; std::vector<int> screws; double mass; Vec half; int row; };          // a hinge leaf, striker or arm: it stays on the car when the door is gone
struct Fitting { int door, strap, latch; double side; std::array<FittingPiece, 4> pieces; Vec pins[2], bar, end, box; };
struct Holding {
    std::vector<std::string> names; std::vector<int> owner; Index row;  // parts and then the fittings of the doors: the rows of hold_piece
    std::vector<int> under, base; std::vector<char> fixed;             // what bears a part, the body it moves with, whether a joint of the engine moves it
    std::vector<PieceRow> pieces; std::vector<ScrewRow> screws; std::vector<ShapeRow> shapes; std::vector<PushRow> pushes; std::vector<TieRow> ties;      // of a whole car. A tie counts while both its parts are there
    std::vector<std::pair<int, int>> tied, stack;                      // the parts of each tie; what sits on what
    std::array<Fitting, 2> fittings; std::vector<Row> rows; std::vector<std::vector<int>> row_of;       // for each screw all screws of its row
    std::vector<char> idle; double lid_water[2], lid_oil[2];           // joints that the engine only opens and closes; passages that cross the seat of a cylinder head
    std::vector<int> knobs, knob_joint, timing;                        // threads that something turns, held by a lock; the settings of the cam sprockets
    std::vector<double> lead, rub;                                     // mm of torque per N of clamp of each screw: what its lead takes, and its friction at 1
    std::vector<Vec> sides;                                            // of a box of the size of each part, m2 of inertia per kg
    std::map<std::pair<std::string, char>, std::vector<int>> caps;     // bearing caps of the intake or exhaust camshaft on one side
};
const Holding& holding();                                              // built once
double scatter(const std::string& seed, const std::string& screw);     // clamp of a screw over what its torque should give: its own friction and the wrench
double bears(const std::string& kind);                                 // share of its weight that the screws of a part bear
double cargo(const std::string& part);                                 // kg of fuel, driver, oil and gears that hang on it as well
double gasket(const std::string& kind);                                // share of its gain in clamp that a bolt right beside loses, 0 without a soft gasket
bool hose(const std::string& kind);                                    // held by clamps that press all round
int corner_of(const std::string& name);                                // of "tyre.fl"
std::string metal_key(); std::vector<int> metal_parts();               // the parts whose metal the engine knows as the model shows it, and a text that changes with it
}
