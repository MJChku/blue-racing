// A car in a race: what the engine says of it, who drives it, and everything that the race remembers about it.
#pragma once
#include "../base/json.hpp"
#include "../drive/driver.hpp"
#include "wire.hpp"
#include "parts.hpp"
#include <atomic>
#include <deque>
#include <mutex>
#include <set>

namespace game {
using Place = std::array<double, 3>;
constexpr double TICK = .025;
constexpr double DENSITY = .745;                                       // kg per litre of petrol

struct Hit {                                                           // one contact, for the view, the sound and the damage
    int id; double t; Place point; double closing, impulse; int other; std::string with;       // other: -1 the rail, -2 the ground, otherwise a car, whose id is `with`
    Place on, way;                                                     // where on the car, and which way it pushes the metal
};
struct Blow { Place point; double energy; bool under; };               // the energy that one zone of the body has taken up at one place
struct Stop {                                                          // a pit stop
    enum At { Called, In, Work } at = Called; Json order; std::vector<std::string> jobs; double left = 0., total = 0.; std::optional<double> station;
    std::optional<double> fuel; Json failed;                           // litres added, and what the crew could not do
};
extern const char* const STOPS[3];
struct Back { double s, y, t; enum At { Pull, Wait, Reverse, Go } at; };        // backing out: where and when this part of it began
struct Preview { double s, clock; };                                   // where and when the camera's look ahead was taken

struct Room; struct Car; struct Diary;
struct Pilot {                                                         // a person at the wheel. Holds the last word from the page or the phone; the engine has the hands
    bool on = false; std::string why = "start"; double push = 0., gas = 0., brake = 0.; int gear = 0; double clutch = 0.; bool starter = false; double at = -HUGE_VAL; std::string wish;       // wish: take, give, hidden, or none
    bool tc = true, abs = true, firm = false; std::optional<double> angle; int64_t seq = 0; bool holding = false, logged = false;       // angle: where the steering wheel should stand, rad; logged: the drive is written down
    std::shared_ptr<Diary> diary;                                      // what is written down of the drive; a copy of the person has none
    Pilot() = default;
    Pilot(const Pilot& o) { *this = o; }
    Pilot& operator=(const Pilot&);
    void hear(const Json&, double now);                                // one message, from any thread. The room acts on it at its next tick
    std::optional<Feet> hold(Room&, Car&);                             // what the person does, or nothing while the built-in driver has the car
    void let_go(Room&, Car&);                                          // the car is out of the person's hands: a wreck, or the end of the drive
    void take(Car&);
    void give(Car&, const std::string& why);                           // the built-in driver goes on from what the car does now, not from where it last had it
    Json data(const Feel*) const;
private:
    mutable std::mutex ear;
};

struct Flag {                                                          // yes or no that another thread may set, in a thing that can be copied
    std::atomic<bool> yes{false}; Flag() = default; Flag(const Flag& o) : yes(o.yes.load()) {} Flag& operator=(const Flag& o) { yes = o.yes.load(); return *this; }
    Flag& operator=(bool b) { yes = b; return *this; } operator bool() const { return yes; }
};
struct Work { double acceleration = 0., throttle = 0., traffic = 0., incident = 0.; };       // where a driver's stress comes from
struct Car : Sensors {
    std::string name, id, color; int slot = 2; bool owned = false, external = false;     // owned: somebody's own car, not a rival
    double talent = 1., luck = 0.;                                     // luck: where this driver misjudges
    double chased = 0., last = 0., held = 0., giving = -99.;           // seconds that a faster car has been held up; when its driver last spoke; seconds stuck in a queue; when it last let another by
    double floated = -99.; int advised = 0;                            // rain only: the last aquaplaning, laps with advice
    std::vector<std::string> events; std::vector<double> laps_done; std::vector<int> lost, visible_joints;       // lost: joints that separated
    std::set<std::string> caution; bool crooked = false;
    int car = -1;                                                      // number in the world
    double gas = 0., clutch = 0., foot = 0., turn = 0., line = 0.; bool starter = false, button = false;       // foot and button: what an agent that steers by itself asks of clutch and starter
    std::optional<Preview> preview; std::optional<double> forecast_time; double visual_turn = 0., pace = 1.; std::optional<Feet> direct; Work workload;
    std::optional<double> finish, best, exit_station; bool crossed = false; double lapstart = 0.; std::string pit_advice;
    double aligned = 0., askew = 0.;                                   // mean front toe as set up in degrees, and what a blow has added
    int incidents = 0; bool strayed = false; double turned = 0., slid = 0.; int spins = 0; double whole = 0., shaken = -99.;        // rad between nose and course now, and at most in this slide; damage before it; the last big moment
    double cool = -10., worst = 0.; std::string what, note, end = "car failure"; bool pause = false, wrecked = false, gone = false, settled = false;
    double box_s = 0., last_wear = 0., still = 0., impact = 0., knock = 0., clock = 0.;      // knock: m/s that the body has changed its speed within a fifth of a second
    std::deque<Hit> hits, bumps; std::vector<Blow> impacts; int impacts_told = 0;            // recent contacts; for the garage: every hit, and the energy by place
    struct Cell { int zone; bool under; int at; }; std::vector<Cell> cells; struct Scrape { double t = -9., energy = 0.; }; std::array<Scrape, 8> scraped; std::array<double, 8> crush{};
    std::optional<Stop> stop; int stops = 0; double use = 17., loss = 31.; std::optional<Back> back; double jam = 0.;
    double switched = -99., easy = 1., coast = HUGE_VAL;               // when a rival last changed its mode; pace as driven, and the speed limit of a car without commands
    double sway = 0., pull = 0., swing = 0.;                           // sideways speed of a move across, how it grows, and metres off the usual line, for traffic
    bool free = false, bare = false;                                   // traction and stability control switched off; ABS switched off
    std::optional<Feel> felt; std::array<double, joint::COUNT> blows_w{}, blows_hz{}; struct Knock { Place at; double w, hz, kg; }; std::vector<Knock> knocks;      // knocks: loose parts that strike
    std::vector<std::array<double, 6>> loudest() const;                // the eight strongest of all things that strike: left, up, ahead, W, Hz, kg
    std::shared_ptr<Pilot> pilot; Json bill = Json::list(); int64_t action_seq = -1, radio_ack = 0; std::optional<double> image_clock;       // bill: damage found after the race
    std::array<double, 4> scars{}, used{}, worn_before{}, kerb{}, bump{}, tyre_life{100., 100., 100., 100.}; double temp = 0.;        // dents the pit crew left; tread gone before this stint, and what the engine had counted then
    State raw{}; double fuel = 0., engine = 0., slope = 0., before = 0.; int offroad = 0, locked = 0, spinning = 0; bool roofed = false; std::optional<double> fuel_was, life_was;
    Spec spec{}; Joints joints; int version = 0; double installed_fuel = 0., dry_mass = 0., redline = 9000.; Air air; std::string tyres = "Medium"; double tank = 0., wet_share = 0.;
    std::shared_ptr<Driver> driver; Flag ready;    // ready: the driver has tried this very car
    int look_revision = 0, build = 0, harmed = 0, dents = 0; std::string look, look_body; bool visible_engine = false, shed = false, leaving = false, present = false, withdrawn = false;       // build changes with the assembly. present: its page is there; withdrawn: its owner has left
    struct Seen { int build = -1; std::vector<int> lost; int burst = 0, revision = 0, harmed = 0, dents = 0; } seen; double checked = -9.; bool looked = false;
    std::vector<char> fitted; std::string moved = "{}";                // which parts are on the car, and those out of their place, for the picture

    Parts parts; std::array<double, 4> pads_before{}, discs_before{}; std::array<double, 13> bearings_before{};       // its parts and screws; like worn_before, for the other parts that wear

    std::shared_ptr<Car> twin() const;                                 // the same car with a driver of its own, to look ahead with
    void refresh(const Wire&);
    void work_out();                                                   // what follows from `raw`
    void sense(Wire&);
    void fit_out(std::unique_ptr<car::Assembly>);                      // the car consists of these parts now
    void make(), shoes();                                              // reads the assembled car: its specification, its joints and what the driver learns from it; only the tyres
    Json settle(bool fuel, const Wire*);                               // tells the parts what the drive did to them. Answers with the damage in words
    Json seen_parts();                                                 // for the picture: the parts as somebody beside the car sees them
    void fit(const std::array<double, 4>& used);                       // after work on the car
    void renew(bool wait);                                             // a driver who knows this car, or one who still has to try it
    bool study();                                                      // try the car, unless its driver knows it already. Slow; false when the car was changed meanwhile
    bool loose() const;                                                // a drift needs traction and stability control off
    bool unguarded() const { return pilot && pilot->on && !pilot->abs; }        // only a person may want to brake without ABS
    void flip(Wire&);                                                  // the switches on the steering wheel for traction and stability control
    std::pair<Place, Place> mark(int other, const Place& point) const;
    double lease() const { return direct ? 1. : external ? 8. : 3.; }  // seconds that a command counts
    const std::string& wears() const { return tyres; }
    Hit* hit(int other, double t);                                      // the contact with it that is still under way
    void say(std::string text) { events.push_back(std::move(text)); if (events.size() > 128) events.erase(events.begin()); }
    double most(const double (&v)[8]) const { return *std::max_element(v, v+8); }
};
double numpy_sum(const double* v, int n);                              // numpy adds eight at a time
Place inside(const double* q, const Place& v);                         // a world vector in the frame of a body with quaternion q (w, x, y, z)
const JointName& joint_group(int j);
}
