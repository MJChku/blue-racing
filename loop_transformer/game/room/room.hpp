// A race: one world of the engine, the cars in it, and what the marshals, the crews and the weather do. No page can say where a car is or how long it took.
#pragma once
#include "../base/pool.hpp"
#include "car.hpp"
#include "crew.hpp"
#include "tape.hpp"

namespace game {
constexpr int LAPS = 2;
constexpr double HURT = 11.;                                           // change of speed within a fifth of a second that ends the driver's race, m/s
constexpr double FORMATION = 430., ROLLING = 26.;                      // metres into the first lap before anyone may pass; m/s at the start
struct Way { double goal, target, heading; };                          // speed, place across the road, course
struct Host {                                                          // what the race still leaves to the Python assembly and the journal
    virtual ~Host() = default;
    virtual void look(Car&) = 0;                                       // what the damaged car looks like
    virtual void log(Car&, const char* kind, const std::string& text) = 0;
    virtual void close(Car&) = 0;                                      // the drive is over: what it did to the parts
    virtual void moment(Car&, bool open) = 0;                          // something happened to a person's car, or the seconds after it are over
};
struct Names {                                                         // of what can break off, until the garage is C++ too
    std::vector<std::string> joints, pieces; std::vector<Json> fallen; std::vector<Place> at; Place ear{}; int parts = 0;       // fallen: for each number that the engine gives; ear: the head over the driver's seat
};
Names& names();

struct Room {
    Wire wire; std::vector<std::shared_ptr<Car>> cars; bool solo = true, alone = false, live = false; std::optional<Weather> weather; Air air;      // alone: a test drive, nobody else on the road
    std::string code, race, state = "waiting"; double t = 0., last = 0.; std::optional<double> wall; int laps = LAPS, count = 0, phase = 0;          // wall: clock time of the latest tick, none where a race runs faster than the clock
    std::string loose = "[]"; bool littered = false;                   // what lies on the road, as the page gets it
    struct Fresh { Car* car; Hit hit; std::string what; double least; }; std::vector<Fresh> fresh;       // hits still under way
    static constexpr int CREWS = 2; int crews = 0;                     // so many cars in the pits are worked out in one tick, the others in the next; how many it were in this one
    Host* host = nullptr; std::shared_ptr<Tape> tape;                  // tape: only while a person drives
    struct Cost { double engine = 0., all = 0., longest = 0.; } cost;  // CPU seconds of this thread since the start: in the engine, in whole ticks, and of the longest tick

    void step(double dt = TICK);                                       // one control step of the whole room
    Feet decide(Car&, bool ghost = false);                             // one driver's controls
    std::optional<Feet> back_out(Car&, double dt);                     // a car that stands nose-in at the rail, or across the road, backs out when no one is coming
    Way share(Car&, Way, bool ghost);                                  // the road with others: brake for cars ahead by what this car can do, and take the free place that is fastest
    Way approach(Car&, Way);                                           // slowing for the box
    void attend(Car&, double dt);                                      // what a driver without commands does
    void controls(const std::vector<Car*>&, double dt);
    void readout(const std::vector<Car*>&, double dt);
    void contacts();                                                   // the engine's contacts become hits for the view, and incidents
    void contacts(const double* rows, int n);
    void follow(Car&, double dt);                                      // bookkeeping for one car after the step
    void service(Car&, double dt);                                     // a pit stop
    void enter(Car&), toil(Car&), hand_back(Car&, Bay&, Spec&), refit_row(Car&, Bay&), refuse(Car&, int why), leave(Car&);          // and its parts (crew.cpp)
    void wear(Car&);                                                   // the parts of a car hear what the engine has done to them (parts.cpp)
    void board(Car&);                                                  // and the engine gets them
    void slide(Car&);
    void incident(Car&, const std::string& what, double closing = 0.);
    void close(Car&);
    std::string call(Car&, const Json& order);                         // radio: come in at the end of this lap, or stay out (order "cancel")
    void rain(const std::vector<Car*>&, double dt);                    // one step of rain for the whole room
    void advise(Car&, int laps);
    void debris();
    void log(Car&, const char* kind, const std::string& text);
    std::vector<Car*> order() const;
    bool finish_if_done();
    void study_again(Car&);                                            // after the crew's work
    std::function<double()> pace(Car&) const;                          // copies the world and gives the work that finds the pace for the next moments in it: 1, or the fastest slower one that avoids trouble
    std::string common();                                              // JSON of what all in the race see
    void take_over();                                                  // the plans that other threads have finished
    void aside(std::function<std::function<void()>()> work);           // now, or in a race against the clock in another thread; what it returns is done between two ticks
private:
    void lose(Car&, std::vector<int> off, const std::function<void(std::string)>& tell), grow(Car&, const std::function<void(std::string)>& tell);
    struct Desk { std::mutex m; std::vector<std::function<void()>> done; }; std::shared_ptr<Desk> desk = std::make_shared<Desk>();
};
void look_ahead(Car&, double clock, double dt);                        // keep the learned camera correction tied to the road it described
double seen_speed(const Car&, double goal, double effort);             // a visual caution can only reduce the speed planned from tyre trials
namespace pit {
constexpr double BOX = 92., SIDE = 3.5, LANE = 0.;                     // host bay, metres along T13 and right of its centre line: the car stands on the tarmac, .3 m from its narrowest edge there
double station(int slot);
double distance(double s, double box);
Feet dock(Room&, Car&);                                                // a low-speed way into the bay or out of it
}
void look_again(Host*, Car&);                                           // the appearance after damage, when it is time
std::string telemetry(Host*, Car&);                                    // what everybody sees of a car, as JSON without the last brace
std::string trackside(const Car&);                                     // and what those beside the road see too, without braces
std::string cockpit(Car&);                                             // and what only its own page gets, without braces
}
