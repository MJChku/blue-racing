// A moment of a drive, kept so that the engine can run it once more: a copy of the world once per second, and everything that the engine was told since.
#pragma once
#include "../drive/driver.hpp"
#include "wire.hpp"
#include <deque>

namespace game {
struct Tape {
    static constexpr double BEFORE = 6., AFTER = 2.5, TICK = .025;     // seconds kept on both sides of a moment
    struct Call { const char* name; int car; std::vector<double> given; int64_t made = -1; };       // made: the number of a call by Python, which keeps what it gave
    struct Step { int64_t n; std::vector<Call> calls; };
    struct Copy { int64_t n; std::shared_ptr<World> world; size_t said; std::shared_ptr<const Driver> driver; };       // said: how many calls of its tick the copy has heard already. The driver as he was then: after a crash he is careful, and would crawl where nothing has happened yet
    struct Kept { Copy first; std::vector<std::shared_ptr<const Step>> steps; bool whole = false; int64_t at = 0; };      // at: steps from the copy to the moment; whole: nothing was forgotten in between
    std::deque<std::shared_ptr<const Step>> steps; std::deque<Copy> copies; std::vector<Call> now; int64_t n = 0;
    void note(const char* name, int car, const double* v, int count);  // the race has told the engine this
    void made(int64_t number, bool step);                              // Python has
    void keep(const World*, const Driver&);                            // between two ticks
    Kept cut(int64_t at) const;                                        // the seconds round the tick `at`
    int64_t oldest() const;                                            // the first of Python's calls that is still wanted
private:
    void turn();
};
}
