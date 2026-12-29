// The catalogue as plain records and look-up tables, for the assembly, its damage and its repair. Parts, screws and adjusters are numbers here; their names are looked up once.
// Everything comes from book/: nothing is written down a second time.
#pragma once
#include "../base/json.hpp"
#include "../base/layout.hpp"
#include "book/book.hpp"
#include <array>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>

namespace game::car {
using book::V;
using Vec = std::array<double, 3>;
inline Vec operator+(const Vec& a, const Vec& b) { return {a[0]+b[0], a[1]+b[1], a[2]+b[2]}; }
inline Vec operator-(const Vec& a, const Vec& b) { return {a[0]-b[0], a[1]-b[1], a[2]-b[2]}; }
inline Vec operator*(const Vec& a, double k) { return {a[0]*k, a[1]*k, a[2]*k}; }
inline Vec operator*(double k, const Vec& a) { return {k*a[0], k*a[1], k*a[2]}; }
inline Vec operator*(const Vec& a, const Vec& b) { return {a[0]*b[0], a[1]*b[1], a[2]*b[2]}; }
inline Vec operator/(const Vec& a, double k) { return {a[0]/k, a[1]/k, a[2]/k}; }
inline double dot(const Vec& a, const Vec& b) { return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]; }
inline Vec cross(const Vec& a, const Vec& b) { return {a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]}; }
Vec vec(const V&);

struct Num {                                                           // a setting: 4 stays 4 and 4.0 stays 4.0, as in the saves
    double v = 0.; bool whole = false;
    Num() = default;
    Num(double x) : v(x) {}
    Num(double x, bool w) : v(x), whole(w) {}
    Num(const V& x) : v(x.d()), whole(x.whole()) {}
    operator double() const { return v; }
    Json json() const { return whole ? Json(int64_t(v)) : Json(v); }
};
class Index {                                                          // name -> number. The names must stay where they are
    std::unordered_map<std::string_view, int> m;
public:
    void add(std::string_view name, int n) { m.emplace(name, n); }
    int find(std::string_view name) const { const auto p = m.find(name); return p == m.end() ? -1 : p->second; }
    int at(std::string_view name) const { const int n = find(name); if (n < 0) throw std::out_of_range("no such name: "+std::string(name)); return n; }
};
struct Data {                                                          // what a version of a part is good for
    struct Field { std::string name; std::vector<double> x; std::string text; }; std::vector<Field> fields;
    const Field* find(std::string_view k) const { for (const Field& f : fields) if (f.name == k) return &f; return nullptr; }
    const Field& at(std::string_view k) const { if (const Field* f = find(k)) return *f; throw std::out_of_range("no such property: "+std::string(k)); }
    double operator[](std::string_view k) const { return at(k).x[0]; }
    double get(std::string_view k, double other) const { const Field* f = find(k); return f ? f->x[0] : other; }
    bool has(std::string_view k) const { return find(k); }
};
struct Variant { std::string id, name; double mass; Data data; };
enum Corner { FL, FR, RL, RR };
inline constexpr const char* CORNERS[4] = {"fl", "fr", "rl", "rr"};
struct Part {
    std::string id, name, group, kind, place;                          // "valve.3i1": kind valve, place 3i1
    double mass = 0.; Vec pos{}, rot{}, explode{}, size{}, centre{};   // size and centre of the box round it
    std::vector<int> needs, users, fasteners, mounts, rides;           // mounts: fasteners that lock nothing; rides: what stays mounted on it when it comes off
    int carrier = -1, corner = -1, usual = 0, body = -1; bool drawn = false;       // body: 0 chassis, 1 to 4 uprights, 5 to 8 wheels, -1 a link; drawn: the model of the car shows it
    std::vector<Variant> variants; std::vector<int> bare;              // bare: settings that are the part itself, a graded shim or shell
    int variant(std::string_view k) const { for (size_t i = 0; i < variants.size(); i++) if (variants[i].id == k) return int(i); return -1; }
    char side() const { return id.back(); }
};
struct Screw {
    std::string id, name, stem, grade, head, lock;                     // stem: the name without its number
    int part = -1, onto = -1, joint = -1, system = -1, size = 0, row = -1;          // row: its cluster
    Vec pos{}, axis{}; double pitch, diameter, length, turns, torque, per_turn, nut, yield, ultimate, room, clamp;          // clamp: N when correctly tightened; room: turns past yield until it breaks
    std::array<double, 4> right{};                                     // turns, clamp, torque and state of a screw as it should be
    Num torque_said;
};
struct Knob { std::string id, name, kind, unit; int part = -1, lock = -1; Num least, most, step, usual; bool bare = false, oneway = false; };
struct Tool { std::string id, name; std::vector<std::string> heads; std::vector<int> sizes; Num most; bool reads; };
struct Gauge { std::string id, name, kind, place, unit; int part = -1; Num low, high, step; std::vector<int> on, off; };
struct Cluster { int joint, part, onto; std::vector<int> ids; bool nuts; };          // a row of equal screws in series with others; nuts: lock nuts on a thread that bears the load itself
constexpr int JOINTS = joint::COUNT;
struct Tables {
    std::vector<Part> parts; std::vector<Screw> screws; std::vector<Knob> knobs; std::vector<Tool> tools; std::vector<Gauge> gauges;
    Index part, screw, knob, gauge, joint, system; std::vector<int> order;          // order: one in which every part can be fitted
    std::vector<std::string> joints, systems;                          // names of the joints of the engine and of the local systems
    std::vector<Cluster> clusters; std::array<std::vector<int>, JOINTS> joined; std::vector<std::vector<int>> of_system;       // clusters of each joint, screws of each system
    std::vector<std::string> groups, corners{"fl", "fr", "rl", "rr"};  // of the catalogue, "engine"; of the car
    std::vector<int> joint_order;                                      // the joints that are made of parts, in the order of the screws
    std::unordered_map<std::string, std::vector<int>> kinds;           // all parts of a kind
};
const Tables& tables();                                                // built once
inline double clamp_at(const Screw& s, double torque) { return torque/(s.nut*s.diameter*1e-3); }
constexpr double G = 9.81, P0 = 101325.;
constexpr double TIRED = .5;                                           // share of its fatigue life after which a screw is replaced
constexpr double PAD_DEPTH = .011;                                     // m of friction material on a new pad above its wear limit
constexpr double LOOSE = .04;                                          // share of the specified clamp below which a lock counts as loose
constexpr double BACKLASH = .00012;                                    // m, play of a rod-end thread without its lock nut
constexpr double LUG = .008;                                           // m, thickness of a pick-up lug
inline std::string to_s(int n) { return std::to_string(n); }
}
