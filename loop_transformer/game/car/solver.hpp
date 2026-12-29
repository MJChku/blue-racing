// The laws of the engine's inside as the car asks for them: one row in, one row out (engine/*.def). Equal questions are worked out once.
#pragma once
#include "../base/layout.hpp"
#include <array>

namespace game::car {
#define X(name, count) double name[count];
struct CylinderIn {
#include "../../engine/cylinder.def"
};
struct CylinderOut {
#include "../../engine/cylinder_out.def"
};
struct BearingIn {
#include "../../engine/bearing.def"
};
struct BearingOut {
#include "../../engine/bearing_out.def"
};
struct OilIn {
#include "../../engine/oil.def"
};
struct OilOut {
#include "../../engine/oil_out.def"
};
struct BreathIn {
#include "../../engine/breath.def"
};
struct BreathOut {
#include "../../engine/breath_out.def"
};
struct MotorIn {
#include "../../engine/motor.def"
};
struct MotorOut {
#include "../../engine/motor_out.def"
};
#undef X
CylinderOut solve(CylinderIn); BearingOut solve(BearingIn); OilOut solve(OilIn); BreathOut solve(BreathIn); MotorOut solve(MotorIn);          // throw std::invalid_argument when a number is not finite
}
