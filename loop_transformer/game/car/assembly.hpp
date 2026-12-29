// The car as an assembly of parts and screws, and what that assembly has become physically. See engine/DESIGN.md.
// Nothing here stores a performance number. spec() works the car out from the parts that are fitted, their data, and how the adjusters and screws stand.
//   assembly.cpp   saving, and the operations of the workshop on one part, screw or adjuster
//   slack.cpp      the parts and screws given to the engine and taken back from it, and what slack ones mean for the running engine
//   damage.cpp     what crashes do to the parts
//   workshop.cpp   whole jobs, planned as the same steps an owner takes in the garage
//   wear.cpp       how fast each part ages, what that does to the car, and the service book
//   inspect.cpp    what a mechanic would find, and the measured set-up sheet (stand.cpp)
//   internals.cpp  sizes of the parts inside the engine, what gauges read on them, and what that does
#pragma once
#include "holding.hpp"
#include "solver.hpp"
#include <functional>
#include <map>
#include <memory>
#include <optional>
#include <set>

namespace game::car {
struct Harm {                                                          // the damage of one part
    enum Kind { Bent, Cracked, Broken, Burst, Blown, Scored, Burnt, Lost, Repaired } kind = Bent;
    double amount = 0.; std::optional<double> length, dent, camber, toe, weak;       // weak: share of its strength that a repair has left
    std::vector<std::pair<int, Vec>> shift;                            // corner -> how far its joints on this part have moved
    long nth = 0;                                                      // the order in which the parts were hurt
    bool open() const { return kind == Broken; }
};
inline constexpr const char* HARMS[] = {"bent", "cracked", "broken", "burst", "blown", "scored", "burnt", "lost", "repaired"};
bool operator==(const Harm&, const Harm&);
inline bool operator!=(const Harm& a, const Harm& b) { return !(a == b); }
struct Hit { Vec on, way; double closing, impulse; int other; };       // where a body met something, m; the way inwards; m/s and N s; -2 for a kerb or the road
using Turned = std::array<double, 4>;                                  // of a screw: turns, clamp N, torque N m, and what is left of it: 1 new, 0 broken, -1 lost
using Marks = std::array<double, 5>;                                   // share of its lock left, friction, lean in the thread, share of the thread left, and N that its gasket has borne
inline constexpr Marks SOUND = {1., 1., 0., 1., 0.};                   // a screw as it comes out of the bag
struct Loaded { double peak = 0., slip = 0., gone = 0.; };             // what a drive did to a joint
struct Knocked { Vec at; double lost, count, mass; };                  // blows of a loose part: J and number so far, kg
struct Joint { std::array<double, 6> v{}; int n = 4; };                // stiffness factor, play m, loads N at which it bends and parts, and where screws clamp it their clamp and the load at which it slides
struct Member { enum Kind { Bolts, Thread, Tube, Bracket } kind; int part; const std::vector<int>* ids; double stiff, play, bend, strength; };

template<class T> struct Ordered {                                     // a small table that keeps the order in which its names came, as a save does
    std::vector<std::pair<std::string, T>> l;
    const T* find(std::string_view k) const { for (const auto& x : l) if (x.first == k) return &x.second; return nullptr; }
    T get(std::string_view k, T other) const { const T* x = find(k); return x ? *x : other; }
    void set(std::string_view k, T v) { for (auto& x : l) if (x.first == k) { x.second = v; return; } l.emplace_back(std::string(k), v); }
    void erase(std::string_view k) { for (size_t i = 0; i < l.size(); i++) if (l[i].first == k) { l.erase(l.begin()+long(i)); return; } }
};
struct Breathing { double heat = 1.; const double* inlet = nullptr; double hot = 310.; const double* outlet = nullptr; double octane = 0., spark = 0.; };          // what a cylinder gets: see Assembly::cylinder()
struct Films { std::array<BearingOut, 13> each; OilOut supply; };
struct Crankfilm { Films warm[2]; std::array<double, 5> dry; };          // the bearings at OIL_HOT, and the wear of any of them without oil
inline constexpr double OIL_HOT[2] = {383.15, 423.15};                 // K, where the wear of the bearings is worked out
class Assembly;
struct FilmRun {                                                       // the films of the 13 bearings at one oil temperature, one at a time: first how far each main bearing opens, then all of them
    static constexpr int STEPS = 18; double litres = 0.; std::array<double, 5> charge{}, late{}; double temperature = 0.; bool dry = false; int at = 0;
    std::array<double, 13> gaps{}, wider{}; std::array<double, 8> fires{}; std::array<std::array<double, 2>, 8> rods{}; double ratio = 0.; Films out;
    bool step(const Assembly&);                                        // false when it was the last
private:
    BearingOut film(const Assembly&, int bearing) const;
};
struct Refilm {                                                        // the two warm films of a car solved again while it drives: a step each time the race asks
    FilmRun run[2]; int n = 0;
    bool step(Assembly&);                                              // false when the car has its new films
};
bool laminate(const std::string& kind);                                // of carbon, which cracks
struct Books {                                                         // the same for every car, so a copy keeps its own
    const Tables& t = tables(); const Holding& h = holding();
    Books() = default; Books(const Books&) {} Books& operator=(const Books&) { return *this; }
};
class Assembly : public Books {
public:
    std::vector<char> on; std::vector<int> variant; std::vector<double> worn; std::vector<Turned> screws; std::vector<Num> set;
    std::map<int, std::vector<double>> tread_marks;                    // fitted tyre -> local losses around its circumference
    std::vector<std::optional<double>> tired;                          // of a screw: share of its fatigue life used, 1 when it breaks
    std::vector<std::optional<Harm>> harm;
    std::vector<std::array<double, 8>> dents; std::map<int, int> mended;       // what hits left on the shape, and for renewed parts how many of them came before
    Json paint = Json::object();                                       // what differs from the paint of delivery
    bool reshaped = false;
    std::vector<int> kit;                                              // part that is off the car -> the part it is still mounted on, or -1
    std::vector<std::optional<std::array<double, 2>>> bedded;          // of a screw: metres that its faces have flattened and the share of it that is done
    std::vector<std::optional<Marks>> marks;                           // of a screw: what else is not as delivered
    std::vector<double> drifted; std::vector<double> late;             // how far threads and cams have drifted on the road
    std::map<int, std::array<double, 7>> poses; std::map<int, Knocked> struck; std::map<int, std::array<double, 2>> struck_before; std::map<int, Knocked> knocks;      // parts out of their place on the road, and what they strike
    std::vector<int> serial; int64_t seed = 0; double ran_for = 0.;        // how many of a part have been fitted since delivery; draws their sizes; s of hard driving since the last damage()
    std::vector<std::pair<int, Loaded>> loads;                         // joint -> what the road did since the last damage(), in the order in which it was heard
    std::vector<std::pair<int, Num>> strayed;                          // adjuster that a drive has moved, or a fluid that ran out -> what it was set to
    std::set<int> told;                                                // rows of screws whose loss has been reported, by their first screw
    std::optional<std::vector<const Row*>> watched;                    // rows with too little clamp; found again after each change in the workshop
    bool crept = false, shed = false, leaving = false, running = false;       // an adjuster without its lock has turned; something has come off on the road, or did so in this very step; the engine works on this car's screws at the moment
    std::vector<ScrewRow> given;                                       // the screws as the engine got them last

    // ---------- wear ----------
    double km = 0., hours = 0.;                                        // odometer and running hours of the engine
    Ordered<std::array<double, 2>> fitted_at, aside;                   // part or fluid -> odometer and hours when it was fitted, for those that did not come with the car; the same when a part came off
    Ordered<double> aged;                                              // fluids, rubber of tyres and heat cracks of discs: share of the life used; `metal`: ppm in the oil; `flat`: how empty the battery is
    Json book = Json::list(); std::string who = "crew"; double pace = ageing();      // service book, see note(); who works on the car
    std::array<std::optional<std::array<double, 4>>, 8> seat_speed;    // of each cylinder: speeds in m/s at which its valves land, from the last spec()

    explicit Assembly(int64_t seed = 0);
    Assembly(const Json& saved, int64_t seed);
    // ---------- names ----------
    int id(std::string_view part) const { return t.part.at(part); }
    const Part& part(int i) const { return t.parts[size_t(i)]; }
    const Screw& screw(int i) const { return t.screws[size_t(i)]; }
    const Variant& version(int i) const { return part(i).variants[size_t(variant[size_t(i)])]; }
    const Data& now(int i) const { return version(i).data; }           // data of the version of a part that is fitted
    const Data& now(std::string_view p) const { return now(id(p)); }
    bool has(std::string_view p) const { return on[size_t(id(p))]; }
    double age_of(std::string_view p) const { return worn[size_t(id(p))]; }
    double knob(std::string_view a) const { return set[size_t(t.knob.at(a))]; }
    // ---------- saving ----------
    Json save() const; void load(const Json&);
    Json state() const; Json part_json(int i) const;
    struct Shot { std::vector<char> on; std::vector<int> variant; std::vector<double> worn; std::vector<std::optional<Harm>> harm; std::vector<Turned> screws; std::vector<Num> set; std::vector<std::optional<double>> tired; };
    Shot snapshot() const { return {on, variant, worn, harm, screws, set, tired}; }
    Json since(const Shot&);                                           // everything that differs from a snapshot, as an answer to the garage
    Json coat() const; Json shape() const;
    void stray(int knob, Num value);                                   // a drive moves an adjuster. The next service puts it back
    // ---------- the workshop, one step at a time: each answers with what has changed, or throws std::invalid_argument with a sentence for the person ----------
    Json act(const Json& op);
    Json changed(const std::vector<int>& parts = {}, const std::vector<int>& screws = {}, const std::vector<int>& knobs = {}, bool fresh = false);
    Json do_turn(const Json&), do_torque(const Json&), do_remove(const Json&), do_fit(const Json&), do_adjust(const Json&), do_paint(const Json&), do_reset(const Json&), do_flush(const Json&), do_measure(const Json&), do_unpack(const Json&), do_repair(const Json&), do_service(const Json&);
    bool stays_behind(int part, const std::vector<int>& gone) const; std::vector<int> riding(int root) const, along(const Json& op) const; void anew(int part, int version);
    void unstray(int knob) { for (size_t i = 0; i < strayed.size(); i++) if (strayed[i].first == knob) { strayed.erase(strayed.begin()+long(i)); return; } }
    // ---------- whole jobs (workshop.cpp) ----------
    using Do = std::function<void(const Json& op, std::optional<double> seconds)>;          // does one step and writes down how long it took
    bool at_torque(int screw) const, sound(int screw) const, fasten(int screw, const Do&), hot_gasket(int part) const, half_used(int part) const; void clear(int screw, const Do&); int fasten_all(const std::vector<int>& screws, const Do&);
    // ---------- screws ----------
    bool loose(int i) const { const Turned& v = screws[size_t(i)]; return v[1] < LOOSE*screw(i).clamp || v[3] <= 0; }          // enough to move what it locks
    bool holds(int i) const { const Turned& v = screws[size_t(i)]; return v[0] > 0 && v[3] > 0 && on[size_t(screw(i).part)]; }
    bool any_holds(const std::vector<int>& ids) const { for (const int i : ids) if (holds(i)) return true; return false; }
    double firm(std::string_view system, double need = .3) const;      // mean tightness of a local system, 1 once each screw has a fair share of its clamp
    double tight(std::string_view system) const;                       // how well a fluid system at rest holds its fluid
    double gripped() const;                                            // share of its torque that the clutch passes on
    void screw_marks(int i, const Marks&, double f);
    ScrewRow screw_row(int i) const; std::vector<ScrewRow> screw_rows() const;       // as the engine wants them. Each has its own friction, so what its torque promises is not quite its clamp
    double position(int i, double clamp) const;                        // turns at which a screw as it is has this clamp by its torque, while it only stretches elastically
    // ---------- joints ----------
    std::optional<std::vector<Member>> members(int joint) const;       // what carries the load of a joint, one after the other: rows of screws, and for a link its tube and bracket. None when the joint is open
    Joint installed_joint(int joint) const; std::array<double, 4> joint(int joint) const { const Joint j = installed_joint(joint); return {j.v[0], j.v[1], j.v[2], j.v[3]}; }
    double friction(int joint) const { return links_of(joint).out[5]; }          // N that the clamped faces of a joint carry before they slide
    double lugs(int part, int onto) const { return 1-.6*std::max(hurt(part), hurt(onto)); }          // cracked or bent lugs hold less
    std::array<double, 4> seat(int joint) const;                       // what a joint has besides its screws: play of worn balls, and the loads that the tube and bracket of a link stand
    // ---------- to the engine and back ----------
    struct Held { std::vector<PieceRow> pieces; std::vector<TieRow> ties; std::vector<ClusterRow> clusters; std::vector<SeatRow> seats; std::vector<KnobRow> knobs; MachineRow machine; std::vector<StackRow> stack; };
    Held tables_for_engine();                                          // what car_hold() wants besides the rows of `given` and what never changes. Sets `given`
    std::pair<std::vector<int>, std::vector<int>> read_screws(const double* rows, bool driven = false);          // the rows of the engine into this car: which screws changed, and which of them were in and are not any more
    std::pair<std::vector<int>, std::vector<int>> take(const double* rows, const double* parts, const double* knobs);      // what the drive has done since the last time: the parts that came off, then screws whose row fell out of a part that stays
    void picture(const double* parts);
    void heard(const std::vector<std::pair<int, Loaded>>& joints, double seconds);          // what the joints of the engine have seen, for the report after the drive. Tubes and brackets that tore are marked; the engine has broken the screws itself
    // ---------- what slack screws mean for the running engine ----------
    const std::vector<const Row*>& slack(); double cam_share(char side) const; bool charged() const; std::vector<std::array<double, 7>> seals() const;
    std::vector<double> state_of_slack();                              // changes whenever a slack row has moved enough for the car to notice
    double hurt(int i) const { const auto& x = harm[size_t(i)]; return x && x->kind != Harm::Lost ? x->amount : 0.; }
    double hurt(std::string_view p) const { return hurt(id(p)); }
    // ---------- damage.cpp ----------
    Json damage(const Json& report);                                   // takes in what a race did. Call it once with totals, before the next race
    Json fault(int part) const;                                        // the damage of a part in words, or nothing
    std::optional<Harm> clean(const Json& saved) const;
    void press(const std::vector<Hit>&); void smooth(const std::vector<int>& parts);
    Harm& mark(int part, Harm::Kind, double amount); Vec moved(int part, int corner) const;       // moved: how far the joints of this corner have shifted on it
    double crush(Vec point, double energy, bool under);                // spends crash energy on the parts behind `point`, the nearest first. Returns what is left over
    std::array<double, 3> tube(int link) const;                        // the link tube as it is now: buckling load, tearing load, length
    void part_ways(int joint, double peak); void tear(int i);
    // ---------- wear.cpp ----------
    static double ageing();                                            // each kilometre driven ages the car like this many. 1 is real
    std::vector<std::string> age(std::vector<double> use, double pace);          // lets a drive age the car. `use`: what the engine added up since the last call, as engine/ageing.def names it, then the starts. Returns what the engine should hear of
    void run_for(double seconds, bool bearings = true);                // the wear of so many seconds at the pace of the reference lap, for a drive that did not say more
    bool ended_of(const std::vector<std::string>& passed) const, oily(const std::vector<std::string>& passed) const; std::vector<std::string> ended(const std::vector<std::string>& passed) const; std::vector<int> joints_of(const std::vector<std::string>& passed) const;
    std::array<double, 2> ran(std::string_view i) const; void born(const std::string& i), put_aside(const std::string& i), taken_back(int i);
    bool broken(int i) const { const auto& x = harm[size_t(i)]; return x && x->kind == Harm::Broken; }
    bool broken(std::string_view p) const { return broken(id(p)); }
    bool failed(int i) const; std::vector<int> dead() const;           // as good as missing; all of them that are fitted
    double grime() const, dust() const, dust(char side) const, crowding() const, stress(int part, double grime, double dust) const;
    double slop(int joint) const; bool parted(int joint) const; std::vector<std::pair<double, std::array<double, 7>>> weeping() const;
    double faded(int part, std::string_view property, double x) const;  // a property that is x when new
    double left(int i) const, rod_left(int n) const, drives() const, sagged(int corner) const, supple(int corner) const, spark_gap(int n) const, spark_reach(int n) const, airtight() const, belt_grip() const, oil_filter_flow() const, cap_wear() const;
    double bearing_play(int corner) const, fluid_water(int axle) const; std::array<double, 2> boiling() const; bool flat() const { return aged.get("flat", 0.) >= 1; }
    double crack(int i) const, squeezed(int n) const;
    bool spent(std::string_view i) const; Json wear_found() const, due() const, record() const;
    void note(const Json& op, const Json& out); void save_wear(Json& out) const, load_wear(const Json&);    // ---------- internals.cpp ----------
    struct Reading { double x; Num low, high; };
    Reading reading(const Gauge&) const, inside(const Gauge&) const;                               // what a gauge reads, and where it belongs on the parts that are there
    double off_size(int part, const std::string& what) const;          // error of a part, -1 to 1 of the tolerance. The parts of delivery were chosen to fit, so theirs is zero
    double off_size(const std::string& p, const std::string& what) const { return off_size(id(p), what); }
    void renew(int part), overlay(int bearing, double share);          // overlay: a bearing of the crankshaft has lost this share of its lining
    double lash(const std::string& valve) const, warm_lash(const std::string& valve) const; int held(const std::string& valve) const; std::array<double, 2> spring(const std::string& valve) const;       // "3i1"; mm, m; 1 held, 0 none, -1 loose; N/m and N
    double cam_angle(char side, const std::string& cam) const, volume(int n) const, deck(int n) const, sealed(const std::string& fluid) const, compression(int n) const;
    CylinderOut cylinder(int n, const Breathing& = {}) const;          // cylinder n worked out by the laws. heat: the boosted charge over the standard one; pressures at its valves in Pa at each speed, K of its charge; spark: rad earlier than the computer wants it
    std::array<bool, 4> meeting(int n) const;                          // the valves of cylinder n that reach the piston first
    double ring_gap(const std::string& ring, int n) const, ring_want(const std::string& ring) const, grams(bool rod, int n) const, leak_down(int n) const, clearance(int bearing) const, end_float() const, oil_litres() const;
    std::pair<double, double> rod_bolts(int n) const; std::array<double, 2> oil_type() const;
    OilOut oil_supply(double temperature, double litres, const std::array<double, 13>& gaps, bool dry) const;
    Films bearings(double litres, std::array<double, 5> charge, double temperature, bool dry, std::array<double, 5> late) const;       // charge in Pa at the inlet valves and the wait of the spark in rad, at BEARING_RPM
    std::vector<std::pair<int, Num>> matched(int part) const; double best_shim(const std::string& valve) const;          // settings that suit the parts next to this one
    Json inspect();                                                    // inspect.cpp: what a mechanic would find: {ready, problems, sheet}
    // ---------- spec.cpp ----------
    Json live() const; void relive(const Json&);                       // all that a save leaves out or rounds, for a car that goes from one language to the other in the middle of a race
    std::shared_ptr<const Spec> spec(), spec_aged(); double engine_health();
    std::shared_ptr<const Crankfilm> film; std::shared_ptr<const Spec> kept_masses; std::optional<OilOut> gallery; bool same_film = false; struct { double litres = -1.; std::array<double, 5> charge, late; } film_for;          // of the last spec(): the oil films of the crankshaft, the masses, the oil supply at 110 C, and what the films were asked for
    std::array<double, 3> supply() const, current() const;             // A the car uses, A the alternator gives, minutes the battery lasts alone
    std::pair<double, double> moving(int n) const;                     // kg that go up and down with piston n, and kg of its rod that turn with the crank pin, without the cap
private:
    struct Links { bool open; std::vector<std::array<double, 6>> each; std::array<double, 6> out; };
    Links links_of(int joint) const; std::vector<Member> metal(int joint) const; ClusterRow row_of(const Cluster&) const;
    const std::vector<double>& spread() const; const std::vector<double>& rub() const;       // own clamp factor and friction of every screw of this car
    void adopt(int i, const double* row, double f, bool driven); void run(int i, double turns); double borne(int i) const { return std::max(screws[size_t(i)][1], marks[size_t(i)].value_or(SOUND)[4]); }
    std::vector<int> settle(int i, double was); std::pair<int, const Tool*> hand(const Json& op) const;
    void start(); Harm& harmed(int i); void burn_oil(double hours); void wear_out(int i);
    void fold(int link, double shorter, bool torn), flatten(int rim, double depth), shift(int part, int corner, const Vec&), stretch(const std::vector<int>& screws, double by), overload(int joint, double peak, double slip), dent(int part, int mode, double amount, double more, const Vec& way, const Vec& point);
};
inline constexpr const char* VALVES[4] = {"i1", "i2", "e1", "e2"};     // inlet front and rear, exhaust front and rear
inline constexpr double BASE_RPM[16] = {1000, 1600, 2000, 2600, 3250, 4000, 4500, 5200, 6000, 6800, 7500, 8000, 8500, 9000, 9400, 9800};
inline char bank_of(int n) { return n%2 ? 'l' : 'r'; }
}
