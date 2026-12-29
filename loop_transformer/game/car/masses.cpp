#include "masses.hpp"
#include "../base/file.hpp"
#include "../base/num.hpp"
#include "book/geometry.hpp"
#include "solids.hpp"
#include <cstring>
#include <map>
#include <mutex>
extern "C" { int engine_matter(const double*, int, double*); int engine_weigh(const double*, int, int, double*); }

namespace game::car {
namespace {
using Triangle = std::array<double, 9>;
struct Shown { Json only; std::vector<Triangle> faces; };
Spread matter_of(const std::vector<Matter>& rows) { Spread o; if (engine_matter(rows[0].data(), int(rows.size()), o.data())) throw std::invalid_argument("a shape without matter"); return o; }
// part -> what the model shows of it, and for which versions
std::map<std::string, std::vector<Shown>> model() {
    const std::string b = must_read(folders().game/"race/assets/car.glb"); const auto word = [&](size_t at) { uint32_t n; std::memcpy(&n, &b.at(at), 4); return size_t(n); }; const size_t n = word(12); const Json j = Json::parse(std::string_view(b).substr(20, n)); const char* data = b.data()+28+n;
    std::map<std::string, std::vector<Shown>> out; const double far = book::geometry::HALF_BODY.d()+.2; const auto whole = [](const Json& x, const char* k) { const Json* v = x.find(k); return v ? size_t(v->integer()) : 0; };
    const auto read = [&](const Json& k) {                             // numbers of an accessor, one after the other
        const Json &a = j.at("accessors")[size_t(k.integer())], &v = j.at("bufferViews")[size_t(a.at("bufferView").integer())]; const size_t count = size_t(a.at("count").integer()), many = a.at("type").str() == "VEC3" ? 3 : 1, start = whole(v, "byteOffset")+whole(a, "byteOffset");
        const bool unit = a.get("normalized").truth(); std::vector<double> x(count*many);
        const auto copy = [&](auto kind, double most) { using T = decltype(kind); const size_t step = v.find("byteStride") ? size_t(v.at("byteStride").integer()) : sizeof(T)*many; for (size_t i = 0; i < count; i++) for (size_t c = 0; c < many; c++) { T y; std::memcpy(&y, data+start+i*step+c*sizeof(T), sizeof(T)); x[i*many+c] = unit ? double(y)/most : double(y); } };
        switch (a.at("componentType").integer()) { case 5120: copy(int8_t(), 127); break; case 5121: copy(uint8_t(), 255); break; case 5122: copy(int16_t(), 32767); break; case 5123: copy(uint16_t(), 65535); break; case 5125: copy(uint32_t(), 4294967295.); break; default: copy(float(), 1); }
        return x;
    };
    for (const Json& x : j.at("nodes").list_()) {
        const Json& part = x.get("extras").get("part"); if (!x.find("mesh") || !part.truth()) continue;
        double q[4] = {0, 0, 0, 1}, scale[3] = {1, 1, 1}, at[3] = {0, 0, 0}; const auto take = [&](const char* k, double* to, size_t n_) { if (const Json* l = x.find(k)) for (size_t i = 0; i < n_; i++) to[i] = (*l)[i].number(); }; take("rotation", q, 4); take("scale", scale, 3); take("translation", at, 3); const Vec u{q[0], q[1], q[2]};
        for (const Json& p : j.at("meshes")[size_t(x.at("mesh").integer())].at("primitives").list_()) {
            const std::vector<double> places = read(p.at("attributes").at("POSITION")), corners = read(p.at("indices")); std::vector<Vec> place(places.size()/3);
            for (size_t i = 0; i < place.size(); i++) { const Vec v{places[3*i]*scale[0], places[3*i+1]*scale[1], places[3*i+2]*scale[2]}; const Vec w = v+2*cross(u, cross(u, v)+q[3]*v); place[i] = {w[0]+at[0], w[1]+at[1], w[2]+at[2]}; }
            Shown s; s.only = x.at("extras").get("only");
            for (size_t i = 0; i+2 < corners.size(); i += 3) { Triangle f; bool near = true; for (size_t c = 0; c < 3; c++) { const Vec& v = place[size_t(corners[i+c])]; std::copy(v.begin(), v.end(), f.begin()+long(3*c)); near &= std::fabs(v[0]) < far; } if (near) s.faces.push_back(f); }
            out[part.str()].push_back(std::move(s));
        }
    }
    return out;
}
const std::vector<Shown>* shown(int i) { static const auto all = model(); const auto f = all.find(tables().parts[size_t(i)].id); return f == all.end() ? nullptr : &f->second; }
std::vector<const Shown*> versions(const std::vector<Shown>& model, const std::string& v) {
    std::vector<const Shown*> l; for (const Shown& s : model) { bool in = !s.only.truth(); if (s.only.is_list()) for (const Json& x : s.only.list_()) in |= x.is_text() && x.str() == v; if (in) l.push_back(&s); }
    if (l.empty()) l.push_back(&model[0]);
    return l;
}
Spread work_out(int i, int variant) {
    const Part& p = tables().parts[size_t(i)]; const book::Book& b = book::book(); std::vector<Matter> rows;
    if (const auto* m = p.drawn ? shown(i) : nullptr) { for (const Shown* s : versions(*m, p.variants[size_t(variant)].id)) for (const Triangle& f : s->faces) rows.push_back({2, 1, f[0], f[1], f[2], f[3], f[4], f[5], f[6], f[7], f[8], 1, 0, 0}); }
    else rows = p.drawn || book::in(V(p.id), b.stated) ? block(p.size, p.centre) : matter(b.parts[p.id]);
    return matter_of(rows);
}
}
std::vector<std::array<float, 9>> drawn(int i, int variant) {
    std::vector<std::array<float, 9>> out; if (const auto* m = shown(i)) for (const Shown* s : versions(*m, tables().parts[size_t(i)].variants[size_t(variant)].id)) for (const Triangle& f : s->faces) { std::array<float, 9> r; for (size_t k = 0; k < 9; k++) r[k] = float(f[k]); out.push_back(r); } return out;
}
const Spread& spread(int i, int variant) {
    static std::mutex lock; static std::map<std::pair<int, int>, Spread> all; std::lock_guard g(lock); const auto f = all.find({i, variant}); return f != all.end() ? f->second : all.emplace(std::pair(i, variant), work_out(i, variant)).first->second;
}
const Spread& fluid(int i) {
    static std::mutex lock; static std::map<int, Spread> all; std::lock_guard g(lock); if (const auto f = all.find(i); f != all.end()) return f->second;
    const Part& p = tables().parts[size_t(i)]; return all.emplace(i, matter_of(p.id == "coolant_pipes" ? matter(book::book().parts[p.id]) : block(p.size, p.centre))).first->second;
}
std::array<Heavy, BODIES> weigh(const std::vector<Weight>& rows) {
    std::vector<std::array<double, 11>> table; table.reserve(rows.size()); for (const Weight& w : rows) { const Spread& s = w.spread; table.push_back({double(w.body), w.mass, s[0]+w.by[0], s[1]+w.by[1], s[2]+w.by[2], s[3], s[4], s[5], s[6], s[7], s[8]}); }
    double r[BODIES][10]; if (engine_weigh(table[0].data(), int(table.size()), BODIES, r[0])) throw std::invalid_argument("invalid parts");
    std::array<Heavy, BODIES> out; for (size_t b = 0; b < BODIES; b++) out[b] = {r[b][0], {r[b][1], r[b][2], r[b][3]}, {r[b][4], r[b][5], r[b][6], r[b][7], r[b][8], r[b][9]}}; return out;
}
// A man of 1.80 m in a racing seat, as rods and blocks: share of his mass, from joint to joint in m from the place of his seat, thickness (shares and
// lengths after Winter, Biomechanics and Motor Control of Human Movement, table 4.1). Hip, lean (19 degrees) and
// steering wheel from tools/body/positions.json, the bones are .245, .246, .288, .186 and .146 of his height; hands at the wheel, feet at the pedals.
const Heavy& driver() {
    static const Heavy man = [] {
        constexpr double mass = 80.; constexpr Vec hip{.09, -.086, .03}, knee{.10, .10, .43}, ankle{.10, -.13, .81}, toe{.10, -.04, .90}, shoulder{.18, .404, -.139}, elbow{.19, .35, .19}, hand{.15, .32, .52};
        std::vector<Weight> l{{Chassis, mass*.497, matter_of(bar({0, -.086, .03}, {0, .404, -.139}, .14)), {}}, {Chassis, mass*.081, matter_of(block({.17, .27, .22}, {0, .60, -.17})), {}}};
        struct Limb { double share; Vec a, b; double r; }; for (const Limb& x : {Limb{.100, hip, knee, .075}, {.0465, knee, ankle, .05}, {.0145, ankle, toe, .04}, {.028, shoulder, elbow, .045}, {.022, elbow, hand, .035}})
            for (const double s : {1., -1.}) l.push_back({Chassis, mass*x.share, matter_of(bar({s*x.a[0], x.a[1], x.a[2]}, {s*x.b[0], x.b[1], x.b[2]}, x.r)), {}});
        return weigh(l)[Chassis];
    }(); return man;
}
// The water fills the jackets of the engine, the radiator and the pipes under the floor between them, the oil lies in the sump and in cooler and filter.
const std::vector<Filled>& filled(const std::string& f) {
    static const auto all = [] { const Index& p = tables().part; return std::map<std::string, std::vector<Filled>>{{"oil", {{p.at("sump"), .8}, {p.at("oil_cooler"), .2}}}, {"water", {{p.at("block"), .35}, {p.at("head.l"), .1}, {p.at("head.r"), .1}, {p.at("radiator"), .2}, {p.at("coolant_pipes"), .25}}},
        {"gear_oil", {{p.at("gear_case"), 1.}}}, {"brake_fluid", {{p.at("reservoir_front"), .5}, {p.at("reservoir_rear"), .5}}}}; }(); return all.at(f);
}
double on_engine(int i) {
    static const auto all = [] {
        const Tables& t = tables(); std::vector<double> x(t.parts.size(), 0.); for (const int p : t.order) {
            const Part& q = t.parts[size_t(p)]; if (q.id == "block" || q.id == "gear_case") { x[size_t(p)] = 1.; continue; }
            if (q.needs.empty()) continue;
            double least = 1., most = 0.; for (const int n : q.needs) { least = std::min(least, x[size_t(n)]); most = std::max(most, x[size_t(n)]); } x[size_t(p)] = least == most ? least : .5*(most+least);
        } return x;
    }(); return all[size_t(i)];
}
}
