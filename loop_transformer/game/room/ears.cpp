#include "ears.hpp"
#include "room.hpp"
#include <algorithm>
#include <cmath>
extern "C" int ear_blows(const double* rows, int n, const double ear[3], double speed, double rate, double load, double* out);

namespace game {
namespace {
constexpr double LEAST = 1.;                                             // s: what is shorter in all is a stone on the road
const char* const SAID[Ears::WHEN] = {"over bumps", "under braking", "in left-hand bends", "in right-hand bends", "with the foot off the gas"};
double percentile(std::vector<double> l, double q) {                      // as numpy does it: on the straight line between two neighbours
    std::sort(l.begin(), l.end()); const double at = double(l.size()-1)*(q/100), low = std::floor(at), t = at-low; const double a = l[size_t(low)], b = l[std::min(l.size()-1, size_t(low)+1)], d = b-a;
    return t >= .5 ? b-d*(1-t) : a+d*t;
}
}
std::string Ears::place(const double* at) {
    const double ahead = at[2]-names().ear[2]; const std::string end = ahead > .6 ? "front" : ahead < -.8 ? "rear" : "", side = at[0] > .3 ? "left" : at[0] < -.3 ? "right" : "";
    const std::string w = end+(end.empty() || side.empty() ? "" : " ")+side; return w.empty() ? "close by" : w;
}
void Ears::step(const Now& c, const std::vector<Row>& rows) {
    const double dt = then ? std::max(0., std::min(.2, c.t-*then)) : 0.; then = c.t; top = std::max(top, c.v); if (dt <= 0) return;
    const bool now[WHEN] = {c.stop > 1500, c.brake > .2, c.ay < -3, c.ay > 3, c.gas < .05 && c.brake < .05};
    time += dt; for (size_t k = 0; k < WHEN; k++) if (now[k]) all[k] += dt;
    if (rows.empty()) return;
    std::vector<double> loud(rows.size()); ear_blows(rows[0].data(), int(rows.size()), names().ear.data(), c.v, c.rate, c.gas, loud.data());
    struct Best { std::string place; double x, hz, kg; }; std::vector<Best> best;      // the loudest blow from each place
    for (size_t i = 0; i < rows.size(); i++) {
        const std::string w = place(rows[i].data()); auto b = std::find_if(best.begin(), best.end(), [&](const Best& q) { return q.place == w; });
        if (loud[i] <= (b == best.end() ? 0. : b->x)) continue;
        if (b == best.end()) { best.push_back({w, 0., 0., 0.}); b = best.end()-1; }
        b->x = loud[i]; b->hz = rows[i][4]; b->kg = rows[i][5];
    }
    for (const Best& b : best) {
        auto h = std::find_if(heard.begin(), heard.end(), [&](const Heard& q) { return q.place == b.place; });
        if (h == heard.end()) { heard.push_back({}); h = heard.end()-1; h->place = b.place; h->first = circuit().section(c.s); }
        h->time += dt; for (size_t k = 0; k < WHEN; k++) if (now[k]) h->when[k] += dt;
        h->levels.push_back(b.x); h->rates.push_back(b.hz); h->masses.push_back(b.kg); h->speeds.push_back(c.v);
    }
}
std::vector<std::string> Ears::words() const {
    std::vector<std::pair<double, std::string>> out;
    for (const Heard& h : heard) {
        if (h.time < LEAST) continue;
        const double x = percentile(h.levels, 80), hz = percentile(h.rates, 50), kg = percentile(h.masses, 50), v = percentile(h.speeds, 90), share = h.time/time;
        std::string s = std::string(x > 14 ? "loud" : x > 6 ? "clear" : "faint")+", "+h.place+": "+(hz > 5 ? kg < 1 ? "a rattle" : "a clatter" : kg < 1 ? "a tapping" : "a knocking")+", "+(share > .6 ? "all the time" : share > .1 ? "again and again" : "now and then"), most;
        for (size_t k = 0; k < WHEN; k++) if (h.when[k] > .4*h.time && h.when[k]*time > 1.8*h.time*all[k]) most += (most.empty() ? ", most of all " : " and ")+std::string(SAID[k]);
        s += most; if (share < .9 && v < .6*std::max(1., top)) s += ", only below "+std::to_string(int(10*std::nearbyint(v*3.6/10)))+" km/h";
        out.emplace_back(x, s+". First at "+h.first);
    }
    std::sort(out.begin(), out.end(), [](const auto& a, const auto& b) { return b < a; }); std::vector<std::string> l; for (auto& o : out) l.push_back(std::move(o.second)); return l;
}
}
