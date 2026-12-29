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
// For who cannot wait: while one of these lives, its thread may solve only so many laws that it does not remember yet. The next one throws Later, and what was solved is there when the same thing is asked again.
struct Later {};
class Ration { int left; Ration* before; static thread_local Ration* now;
public: explicit Ration(int laws) : left(laws), before(now) { now = this; } ~Ration() { now = before; } Ration(const Ration&) = delete; Ration& operator=(const Ration&) = delete;
    static void spend() { if (!now) return; if (now->left <= 0) throw Later{}; now->left--; } };
CylinderOut solve(CylinderIn); BearingOut solve(BearingIn); OilOut solve(OilIn); BreathOut solve(BreathIn); MotorOut solve(MotorIn);          // throw std::invalid_argument when a number is not finite
}
