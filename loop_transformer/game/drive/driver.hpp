// The built-in driver. It learns a car from short trials in a private world, plans a speed for every part of the lap,
// and steers with preview, slip feedback and countersteer. It reads sensors only; it never changes the car's physics.
#pragma once
#include "../base/layout.hpp"
#include "../track/weather.hpp"
#include <memory>
#include <optional>

namespace game {
constexpr double G = 9.81, WHEELBASE = 2.79;
enum class Mode { Balanced, Push, SaveFuel, SlowDown, ProtectTyres, Drift };
struct ModeRow { const char* name; double top, effort, error; };       // m/s, share of the grip, chance of misjudging a corner as a share of its speed
extern const ModeRow MODES[6];
std::optional<Mode> mode_of(std::string_view name);
inline const ModeRow& of(Mode m) { return MODES[int(m)]; }

struct Sensors {                                                       // the engine's state for one car. Right is positive for y, yaw, side, ay and rate
    double s = 0, y = 0, yaw = 0, v = 0, side = 0, ahead = 0, speed = 0, rate = 0, ax = 0, ay = 0, steering = 0, rpm = 0; int gear = 0;
    std::array<double, 4> slips{}, angles{}, loads{}, temps{};
    double beta = 0;                                                   // body slip angle at the centre of gravity
    double calm = 1.;                                                  // how hard the hands answer a slide: less at high speed, for someone who feels it late
    Depths depths{};                                                   // metres of water under each wheel
    double brake = 0., stress = 22., life = 100.; Mode mode = Mode::Balanced; bool towed = false;      // towed: in the disturbed air of another car
    void read(const State&);
};

using Pairs = std::vector<std::pair<double, double>>;
constexpr double DEPTHS[8] = {0., .12, .3, .6, 1., 1.6, 2.6, 4.5}, PACES[6] = {12., 20., 30., 42., 56., 72.};     // mm of water, m/s
using Wet = std::vector<std::array<double, 6>>;                        // share of the dry grip for each of DEPTHS at each of PACES
using Joints = std::vector<std::pair<int, std::vector<double>>>;       // joint of the engine and its four or six numbers

struct Skill {                                                         // what the driver knows about one car
    Pairs lat{{20., 10.}, {40., 11.}, {70., 13.}};                     // speed, steady lateral acceleration
    Pairs stop{{15., 9.}, {45., 10.}, {75., 12.}};                     // speed, deceleration at the brake pressure in `pedal`
    Pairs go{{10., 6.}, {30., 5.}, {50., 3.}, {80., .8}};
    Pairs under{{20., .003}, {40., .002}, {70., .002}};                // speed, extra steering per m/s^2 in a steady corner
    double peak = .12, rear = .10;                                     // front and rear slip angle at the limit
    Pairs bite{{0., 0.}, {.85, 10.}, {1., 10.}}; double pedal = .85;   // deceleration for each pedal position
    std::vector<double> ratios{0.}; double redline = 8000.;            // engine rpm per m/s in each gear, limiter
    double tc = 1.;                                                    // traction control in the car
    bool wetroad = false;                                              // which of the HANDS
    double damp = 1.;                                                  // share of the dry grip that the water leaves here and now
    Wet wet;                                                           // empty until tried
    double trail = .45;                                                // share of the braking given up where a bend takes all grip, for a tail that stays in line
    double lean = 1.;                                                  // what the banking under the car adds
    double corner(double v) const;
    double brakes(double v) const;
    double left(double depth, double v) const;                         // share of the dry grip at speed v that is left in water of this depth in mm
    double spare(double ay, double v, double curve, double goal, double trust = 1.) const;      // share of the braking that cornering leaves over
    double press(double slow) const;                                   // pedal for a deceleration in m/s2, as this car's brakes answer
    double extra(double v) const;
    double pull(double v) const;
};
using Study = std::shared_ptr<const Skill>;
Study known(const Spec&, const Joints&, const Air* = nullptr);         // what an earlier trial of this very car showed, from memory or disk, or null
Study learn(const Spec&, const Joints&, const Air* = nullptr);         // skid pads, a full stop and a run through the gears, once per distinct car
Study soak(const Spec&, const Joints&, const Air* = nullptr);          // and what water does to it, only when it may rain
extern const Wet USUAL[2];                                             // what is left of the dry grip on dry and on wet tyres, as the standard car shows it

using Plan = std::shared_ptr<const std::vector<double>>;               // speed for each station
using Film = std::shared_ptr<const std::vector<std::array<double, 6>>>; // share of the dry grip for each station and each of PACES
Film film(const Wet&, const Path&);
Plan flood(const Skill&, double effort, double top, const Film&);      // a plan for a wet road
Plan dry_plan(const Skill&, double effort, double top);
double tilt(int i, double y, double grip);                             // how much more a bend can take in the banked lane, for a car at y with this grip in g
std::vector<char> slide_rooms(Skill);                                  // for every station: is there room for a slide that starts here?
double judgement(int64_t station, int64_t seed);
double slide_speed(double curve, const Skill&);                        // speed at which a held drift follows a bend of this curvature
double lean_to(double curve);                                          // body slip wanted for a bend ahead
struct Body { double see, kick, react, hands, rack, press; };           // s of road seen before a slide, rad of the jerk that starts it, s to feel one, deg/s at the steering wheel, its turns per turn of the front wheels, pedal strokes per second
Body body();
double& held_drift();                                                  // body slip of a held drift, rad; only an experiment changes it (loop_benchmark/slides.py)

struct Feet { double wheel = 0., gas = 0., brake = 0.; };
double steer(const Sensors&, double curve, double ahead, double target, double heading, const Skill&, double feel = 1., const double* extra = nullptr);

Feet hold(const Sensors&, const Sensors& free, double curve, double target, double heading, const Skill&, double want, double change = 0.);      // a slide of `want` rad through a bend
double swing_to(double& angle, double want, double dt);                // a car cannot swing over at once: moves the angle and says how fast, rad/s
struct Sight : Sensors { const Sensors* real; };                       // the car as its driver knows it at this moment

struct Driver {                                                        // one driver's plans and state from moment to moment
    Skill skill; double talent, rain;                                  // its own copy of the skill: `damp` belongs to one car. rain: share of the wheels with rain tyres
    struct Moment { double beta, rate, ay; std::array<double, 4> slips, angles; double b, r; };
    std::array<Plan, 6> plans; std::array<std::pair<Plan, std::shared_ptr<const std::vector<double>>>, 6> ways; Film film; double level = 0.;     // grip on the wet road and the water depth it was planned for
    double feel = 1., seed = 0.; bool sliding = false; double clutch = 0.; bool starter = false; double dead = 0.; int gear = 0, held = 0; double since = 0., angle = 0.;
    bool easing = false, resting = false; std::optional<double> extra, aim; std::optional<Mode> mode, old; double mix = 1.;
    bool spun = false;                                                 // the car is going round
    bool ordered = false;                                              // a strategist gives this driver orders
    double foot = .3;                                                  // how far the driver dares to press without traction control
    std::vector<Moment> past; std::vector<double> hands; double wheel = 0., gas = 0., brake = 0.;     // what the car did in the last moments; where hands and feet are now
    double step = .025;                                                // seconds between two calls of drive()
    double wide = 0.;                                                  // metres outside the line in a bend
    double bow = 0.;                                                   // curvature that a move across the road adds to the path, 1/m
    double hurt = 0.;                                                  // how much the car suffers from damage or a crooked wheel, 0 to 1
    double trim = 0.;                                                  // steering that a crooked car needs to run straight, rad
    std::shared_ptr<const std::vector<char>> rooms; double pause = 0.; // where a slide has room; metres to drive on after one that failed
    double fast = 0.; std::array<double, 2> usual{}, lately{}; bool measured = false; double lost = 1.;       // seconds in fast bends; what the axles held there all along and in the last ones; share of the grip at speed that is left
    double doubt = 0.;                                                 // when the driver began to wonder, in those seconds
    double light = 0.; bool busy = false, tried = false;               // seconds that the front tyres have been floating; a new plan is on its way

    Driver(const Skill&, double talent = 1., double rain = 0., double seed = 0.);
    double worth(const Sensors&) const;                                // pace in the long run, to compare drivers: an attack does not count
    double care() const;                                               // share of the pace that is left with a bent car
    const Plan& limit(Mode);
    const std::vector<double>& runway(Mode);                           // for every station the metres of road ahead on which two cars fit side by side
    Plan think(Mode, const Film&) const;
    struct Expected { std::optional<Wet> wet; bool tried; double level; Film film; std::array<Plan, 6> plans; };
    Expected expect(double water, double rain, const Spec&, const Joints&, const Air*, bool wet_tyres, bool patient = false) const;      // a plan for the water that stands on the road now: slow, for a thread of its own. patient: try the car first, however long it takes
    void take(const Expected&);
    double nerve() const { return .45*std::sin(seed); }                // some gamble on the weather, some do not
    bool notice(const Sensors&, double dt);                            // the water ahead, as far as it can be seen; true when the car has just begun to float
    double misjudge(const Sensors&) const;
    double goal(const Sensors&);                                       // target speed here, a moment ahead of the car
    void sense(const Sensors&, double dt);
    bool compare(const Sensors&, double dt);
    void replan();
    std::pair<double, double> pedals(const Sensors&, double goal, int i);
    bool forgetful = false;                                            // never presses the clutch: a test asks what becomes of the engine then
    double arms = 0.;                                                  // s of the delay that somebody else takes: arms that are bodies in the engine
    double delay(const Sensors&) const;
    int hand(const Sensors&, double v) const;                          // the gear for a slide at speed v
    Sight look(const Sensors&);                                        // what reaches the driver now
    bool restart(const Sensors&);
    Feet drive(const Sensors&, double goal, double target, std::optional<double> heading);
private:
    double error(const Sensors&, double length, int other = 0) const;
    double believe(const Sensors&) const;
    std::pair<double, double> foresee(double b, double r, size_t from, double v, double grip) const;
    Feet think_ahead(const Sight&, double goal, double target, std::optional<double> heading);
};
}
