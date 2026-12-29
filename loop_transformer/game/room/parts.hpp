// The parts and screws of a car in a race. The engine shakes, wears and breaks them; this tells what that has done to the car, in the same tick.
#pragma once
#include "../base/layout.hpp"
#include <array>
#include <memory>
#include <mutex>
#include <optional>
#include <stdexcept>
#include <string>
#include <vector>

namespace game {
namespace car { class Assembly; struct Refilm; }
struct Parts {
    std::unique_ptr<car::Assembly> car;                                // none in a copy that only looks ahead
    std::mutex door; bool newer = false;                               // newer: the drive has changed it since the garage read it last
    std::optional<std::vector<double>> noticed; double adjusted = 0.;  // slack screws when the engine last heard of them, and when that was
    double aged_at = 0., told_at = 0.; std::array<double, sizeof(Ageing)/sizeof(double)> aged{}; bool begun = false;       // aged: what the engine had added up when the parts last aged
    std::vector<std::string> unsaid; std::unique_ptr<car::Refilm> solving;       // parts that have aged and of which the engine has not heard; oil films that are being solved again
    std::optional<std::array<double, 6>> hot;                          // the highest temperatures: coolant, oil, discs
    std::array<double, 7> drained{};                                   // litres that had run out when the parts last heard of it: oil, gear oil, four times brake fluid, coolant
    car::Assembly& there() const { if (!car) throw std::logic_error("a car that only looks ahead has no parts"); return *car; }
    Parts(); ~Parts(); Parts(const Parts&); Parts& operator=(const Parts&);
};
}
