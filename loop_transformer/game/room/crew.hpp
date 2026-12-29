// The crew in the pits: what a stop takes, the work on the parts, and how the finished car goes back into the race.
#pragma once
#include "../base/json.hpp"
#include "../base/layout.hpp"
#include "../car/assembly.hpp"
#include <memory>
#include <optional>
#include <string>
#include <vector>

namespace game {
// An order carried out on a car, one job of the workshop at a time.
struct PitWork {
    static constexpr int CREW = 8;                                     // people who can work at the same time
    static constexpr double SCREW = 5., LIFT = 4., LONGEST = 60., FLOW = 2.2;       // seconds for a single screw, and to lift and lower the car; a repair that takes longer waits for the garage; litres of fuel per second
    std::unique_ptr<car::Assembly> car;                                // the finished car, once step() has said so
    std::vector<std::string> jobs, left; double add = 0., seconds = 0.;          // what was done and what not, litres to add, how long the stop takes
    // `fuel` is what the tank holds and `need` what the rest of the race takes, litres.
    PitWork(const car::Assembly&, Json order, double fuel, double need); ~PitWork();
    bool step();                                                       // true when all is done
private:
    Json order, plan_ = Json::object(); double fuel, need, extra = 0.; std::vector<std::string> scope; Json variants = Json::object(), settings = Json::object(); std::vector<int> torn; size_t at = 0; int good = 0;
    void rest();
};
// A car in its box. The race goes on around it, so all that takes long is done a little in every tick; what the engine does to the car meanwhile goes on counting.
struct Bay {
    std::unique_ptr<car::Assembly> came; std::unique_ptr<PitWork> work; bool told = false, ready = false;       // came: the car as it stood when the work began; told: the driver knows how long it takes
    std::shared_ptr<const Spec> spec; double fuel = 0., height = 0., begun = 0.; int tries = 0; unsigned parts = 0, links = 0; std::vector<double> joints; std::vector<int> repaired;          // fuel: kg in the tank then, and height above the sea; tries: how often the car was not what it had been any more when it was to go; parts, links and joints: what car_refit_whole() wants
    std::vector<char> on; std::vector<int> variant; std::vector<std::optional<car::Harm>> harm;       // to see whether something has run into it since
    std::vector<int> tyres, discs, pads; std::vector<double> row;
    Bay(); ~Bay();
};
}
