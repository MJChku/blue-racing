// The engine's tables of numbers with names, from the same .def files as the engine's own. Each is a plain row of doubles.
#pragma once
#include "../../engine/engine.h"
#define X(name, count) double name[count];
struct Spec {
#include "../../engine/spec.def"
};
struct State {
#include "../../engine/state.def"
};
struct Ageing {
#include "../../engine/ageing.def"
};
struct Feel {
#include "../../engine/feel.def"
};
#undef X
namespace game {
#define X(name, count) +count
inline constexpr int HELD_ROWS[10] = {                                 // numbers in a row of each table of car_hold()
    0
#include "../../engine/hold_piece.def"
    , 0
#include "../../engine/hold_screw.def"
    , 0
#include "../../engine/hold_tie.def"
    , 0
#include "../../engine/hold_shape.def"
    , 0
#include "../../engine/hold_push.def"
    , 0
#include "../../engine/hold_row.def"
    , 0
#include "../../engine/hold_seat.def"
    , 0
#include "../../engine/hold_knob.def"
    , 0
#include "../../engine/hold_machine.def"
    , 0
#include "../../engine/hold_stack.def"
};
#undef X
namespace joint {                                                    // where the joints of each name begin
#define X(name, count) name, name##_end = name+(count)-1,
enum At : int {
#include "../../engine/joints.def"
COUNT };
#undef X
}
struct JointName { const char* name; int first, count; };
inline constexpr JointName JOINT_NAMES[] = {
#define X(name, count) {#name, joint::name, count},
#include "../../engine/joints.def"
#undef X
};
inline const double* row(const Spec& s) { return reinterpret_cast<const double*>(&s); }
constexpr int SPEC_SIZE = sizeof(Spec)/sizeof(double), STATE_SIZE = sizeof(State)/sizeof(double);
}
