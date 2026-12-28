#include "circuit.hpp"
#include "../../engine/engine.h"
#include "../base/file.hpp"
#include "../base/json.hpp"

namespace game {
using Row = Circuit::Row;
namespace {
Row roll(const Row& x, int k) { const int n = int(x.size()); Row out(x.size()); for (int i = 0; i < n; i++) out[size_t(((i+k)%n+n)%n)] = x[size_t(i)]; return out; }
Row change(const Row& x, int k, double over) { const Row a = roll(x, -k), b = roll(x, k); Row out(x.size()); for (size_t i = 0; i < x.size(); i++) out[i] = (a[i]-b[i])/over; return out; }
double fade(double x) { x = clip(x, 0., 1.); return x*x*(3-2*x); }
template<class T> T little(const std::string& s, size_t at) { T v; std::memcpy(&v, s.data()+at, sizeof v); return v; }        // all our machines keep the low byte first, as the file does
}
Row smooth(const Row& x, int n) {
    Row out(x.size(), 0.);
    for (int k = -n; k <= n; k++) { const Row r = roll(x, k); for (size_t i = 0; i < x.size(); i++) out[i] += r[i]; }
    for (double& v : out) v /= 2*n+1;
    return out;
}
Circuit Circuit::load() {
    const fs::path race = folders().game/"race"; Circuit c; const size_t n = STATIONS;
    const Json raw = Json::parse(must_read(race/"nordschleife.json")); const auto& list = raw.at("coordinates").list_();
    Row x, y; const double lon = list[0][0].number(), lat = list[0][1].number(), wide = 111320*std::cos(lat*(PI/180.));
    for (const auto& p : list) { x.push_back((p[0].number()-lon)*wide); y.push_back((p[1].number()-lat)*-111320); }
    x.push_back(x[0]); y.push_back(y[0]);
    Row way{0.}; for (size_t i = 1; i < x.size(); i++) { const double a = x[i]-x[i-1], b = y[i]-y[i-1]; way.push_back((i > 1 ? way.back() : 0.)+std::sqrt(a*a+b*b)); }
    const double scale = LENGTH/way.back(); for (double& d : way) d *= scale;
    for (size_t i = 0; i < n; i++) { const double s = double(i*STEP); c.px.push_back(interp(s, way.data(), x.data(), int(way.size()))); c.py.push_back(interp(s, way.data(), y.data(), int(way.size()))); }
    const Row ax = roll(c.px, -2), bx = roll(c.px, 2), ay = roll(c.py, -2), by = roll(c.py, 2); Row heading(n), turn(n);
    for (size_t i = 0; i < n; i++) heading[i] = std::atan2(ay[i]-by[i], ax[i]-bx[i]);
    c.centre_x = smooth(smooth(c.px, 2), 2); c.centre_y = smooth(smooth(c.py, 2), 2);
    const Row next = roll(heading, -1), last = roll(heading, 1);
    for (size_t i = 0; i < n; i++) { const double d = next[i]-last[i]; turn[i] = std::atan2(std::sin(d), std::cos(d))/(2*STEP); }
    c.bend = smooth(smooth(turn, 2), 2); for (double& v : c.bend) v = clip(v, -.046, .046);
    c.height = Json::parse(must_read(race/"elevation.json")).at("height").numbers(); c.slope = change(c.height, 1, 2*STEP);
    c.line = Json::parse(must_read(race/"line.json")).numbers(); c.drift = change(c.line, 1, 2*STEP);
    const Row to = roll(c.line, -1), from = roll(c.line, 1); Row arc(n);
    for (size_t i = 0; i < n; i++) arc[i] = c.bend[i]/(1-c.bend[i]*c.line[i])+(to[i]-2*c.line[i]+from[i])/(STEP*STEP);
    c.arc = smooth(arc, 1);
    const Json width = Json::parse(must_read(race/"width.json")); c.half = width.at("half").numbers(); c.rail_left = width.at("left").numbers(); c.rail_right = width.at("right").numbers();
    // Width of the banked concrete lane, measured in the same pictures: the Karussell, then the Mini-Karussell.
    for (size_t i = 0; i < n; i++) c.lane.push_back(i*STEP < 15000 ? 3.1 : 3.5);
    for (const auto& f : raw.at("sections").fields_()) c.sections.emplace_back(int(std::nearbyint(way[size_t(f.second.integer())])), f.first);

    c.crossfall.assign(n, 0.);
    for (const auto& [start, end, angle] : {std::array<double, 3>{12052., 12260., 30.}, {16990., 17160., 16.}}) for (size_t i = 0; i < n; i++) { const double s = double(i*STEP); c.crossfall[i] += std::tan(angle*(PI/180.))*fade((s-start)/64)*fade((end-s)/64); }
    // The supplied profile of the centre line uses a 68 m Gaussian. Recover the shorter waves that the ground model of the place supports, where there are crests and dips.
    c.rise.assign(n, 0.); const std::string land = must_read(race/"assets/terrain.bin");
    const int nx = little<int32_t>(land, 0), cell = little<int32_t>(land, 8), base = little<int32_t>(land, 12); const double ox = little<float>(land, 16), oy = little<float>(land, 20);
    auto ground = [&](int j, int i) { return double(little<uint16_t>(land, 24+2*(size_t(j)*size_t(nx)+size_t(i)))); };
    Row high(n);
    for (size_t i = 0; i < n; i++) {
        const double u = (c.centre_x[i]-ox)/cell, v = (c.centre_y[i]-oy)/cell; const int a = int(u), b = int(v); const double f = u-std::floor(u), g = v-std::floor(v);
        high[i] = base+((1-g)*((1-f)*ground(b, a)+f*ground(b, a+1))+g*((1-f)*ground(b+1, a)+f*ground(b+1, a+1)))/50;
    }
    auto filtered = [&](double sigma) {
        Row w; for (int k = -60; k <= 60; k++) { const double q = k*4/sigma; w.push_back(std::exp(-.5*(q*q))); }
        double all = 0.; for (double v : w) all += v;
        Row out(n); for (int i = 0; i < int(n); i++) { double t = 0.; for (int k = -60; k <= 60; k++) t += high[size_t((i+k+int(n))%int(n))]*(w[size_t(60-k)]/all); out[size_t(i)] = t; }
        return out;
    };
    const Row fine = filtered(16), coarse = filtered(32);
    for (const auto& [start, end] : {std::pair<double, double>{2320, 3039}, {4490, 4940}, {14800, 15980}}) for (size_t i = 0; i < n; i++) { const double s = double(i*STEP); c.rise[i] += (fine[i]-coarse[i])*fade((s-start)/80)*fade((end-s)/80); }
    c.derive(); return c;
}
void Circuit::derive() {
    Row h(height); for (size_t i = 0; i < h.size(); i++) h[i] += rise[i];
    const Row once = change(h, 1, 2*1*STEP); crest = smooth(change(once, 2, 2*2*STEP), 3); fly.clear();
    for (double v : change(once, 1, 2*1*STEP)) fly.push_back(v < -.0004 ? .97*std::sqrt(9.81/std::max(-v, 1e-6)) : 200.);
}
const std::string& Circuit::section(double s) const {
    static const std::string start = "T13"; const double at = mod(s, LENGTH);
    for (size_t i = sections.size(); i-- > 0;) if (sections[i].first <= at) return sections[i].second;
    return start;
}
std::string Circuit::json() const {
    auto rounded = [](const Row& r, int places) { Json l = Json::list(); for (double v : r) l.push(places < 0 ? v : round(v, places)); return l; };
    Json path = Json::list(), centre = Json::list(), names = Json::list(), rails = Json::list();
    for (size_t i = 0; i < px.size(); i += 5) path.push(Json::Items{round(px[i], 1), round(py[i], 1)});
    for (size_t i = 0; i < centre_x.size(); i++) centre.push(Json::Items{round(centre_x[i], 2), round(centre_y[i], 2)});
    for (const auto& s : sections) names.push(Json::Items{s.first, s.second});
    rails.push(rounded(rail_left, -1)); rails.push(rounded(rail_right, -1));
    return Json::object({{"length", LENGTH}, {"path", path}, {"curve", rounded(bend, 6)}, {"sections", names}, {"center", centre}, {"height", rounded(height, 2)}, {"line", rounded(line, -1)},
                         {"half", rounded(half, -1)}, {"rail", rails}, {"lane", rounded(lane, -1)}, {"lip", lip}}).dump();
}
World* Circuit::world() const {
    Row track, surface, width;
    for (size_t i = 0; i < centre_x.size(); i++) {
        track.insert(track.end(), {centre_x[i], centre_y[i], height[i]+rise[i], bend[i], 0*bend[i]});
        surface.insert(surface.end(), {line[i], crossfall[i]}); width.insert(width.end(), {half[i], rail_left[i], rail_right[i], lane[i]});
    }
    World* w = world_new_road(track.data(), int(centre_x.size()), .0005, surface.data(), width.data());
    if (!w) throw std::runtime_error("The engine does not take this road");
    return w;
}
Circuit& circuit_for_tests() { static Circuit c = Circuit::load(); return c; }
const Circuit& circuit() { return circuit_for_tests(); }
}
