// What the person in the car hears of loose things on a drive, in the words of somebody who does not know what it is: from where, how loud, how often, where and when.
// The blows come from the engine, and so does what the noise of the moment covers (physics/hearing.hpp). Here they are only counted and put into words. No part is named, and none is known here.
#pragma once
#include <array>
#include <optional>
#include <string>
#include <vector>

namespace game {
struct Ears {
    enum When { Bumps, Brake, Left, Right, Coast, WHEN };
    using Row = std::array<double, 6>;                                  // left, up, ahead in m, W, blows a second, kg
    struct Now { double t, v, s, ay, gas, brake, rate, stop; };          // of the car after a tick; rate: turns of the engine a second, stop: the largest load on a bump stop, N
    void step(const Now&, const std::vector<Row>&);
    std::vector<std::string> words() const;                             // one line for each place from which something is heard, the loudest first
    static std::string place(const double* at);                         // where a person would point
private:
    struct Heard { std::string place, first; double time = 0.; std::array<double, WHEN> when{}; std::vector<double> levels, rates, masses, speeds; };
    std::vector<Heard> heard; std::array<double, WHEN> all{}; double time = 0., top = 0.; std::optional<double> then;
};
}
