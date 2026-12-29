#include "weather.hpp"
#include <stdexcept>

namespace game {
const char* const SKIES[3] = {"Dry", "Rain", "Changing"};
Sky sky(std::string_view name) { for (int i = 0; i < 3; i++) if (name == SKIES[i]) return Sky(i); throw std::invalid_argument("Weather must be Dry, Rain or Changing"); }
Air day(Sky kind, const std::string& seed) {
    // Mean and spread of an afternoon between April and October in the Eifel (estimates after the station Nuerburg).
    static const double climate[3][4] = {{19., 5., 101800., .50}, {12., 3.5, 100700., .92}, {16., 4., 101200., .70}};
    Random r = Random::of(std::string_view(seed+" air")); const double* c = climate[int(kind)]; Air a;
    a.celsius = round(std::min(34., std::max(3., r.gauss(c[0], c[1]))), 1); a.pascal = round(r.gauss(c[2], 500.)); a.humidity = c[3]; return a;
}
Air felt(const Air& a) { return {round(a.celsius/10)*10., 95200., .5}; }

namespace {
using F = float;
F part(F a) { return a-std::floor(a); }
F h1(double x, double y) {              // the page's hash. The graphics card works in 32 bits, and the first product decides which bits remain
    F p = part(F(x)*F(.1031)), q = part(F(y)*F(.1031)), r = part(F(x)*F(.1031));
    const F d = p*(q+F(33.33))+q*(r+F(33.33))+r*(p+F(33.33)); p += d; q += d; r += d; return part((p+q)*r);
}
F n1(F x, F y) {
    const F i = std::floor(x), j = std::floor(y), o = 1; F f = x-i, g = y-j; f = f*f*(3-2*f); g = g*g*(3-2*g);
    const F a = h1(i, j), b = h1(i+o, j), c = h1(i, j+o), d = h1(i+o, j+o); return (a+(b-a)*f)*(1-g)+(c+(d-c)*f)*g;
}
template<class T> T rise(double a, double b, T x) { const T t = std::min(T(1), std::max(T(0), T((x-T(a))/T(b-a)))); return t*t*(3-2*t); }

// The random values between which the formula blends, for both sizes of puddle. Worked out once, and only when it rains.
struct Map { std::vector<std::vector<double>> big, small; std::vector<double> middle, half; std::array<std::array<std::vector<double>, 2>, 3> even; };
const Map& map() {
    static const Map m = [] {
        Map m; auto grid = [](int n, int low, int high) { std::vector<std::vector<double>> g; for (int i = 0; i < n; i++) { g.emplace_back(); for (int j = low; j < high; j++) g.back().push_back(h1(i, j)); } return g; };
        m.big = grid(int(LENGTH*.085)+3, -2, 9); m.small = grid(int(LENGTH*.33)+3, -15, 16);
        const Circuit& c = circuit(); m.middle = c.line; m.middle.push_back(c.line[0]); m.half = c.half; m.half.push_back(c.half[0]);
        std::vector<double> at; for (int i = 0; i <= STATIONS; i++) at.push_back(i*STEP);
        for (int o = 0; o < 3; o++) for (int side = 0; side < 2; side++) for (int k = 0; k < int(LENGTH/GRID); k++) {
            const double s = k*GRID, middle = interp(s, at.data(), m.middle.data(), int(at.size())), half = interp(s, at.data(), m.half.data(), int(at.size()));
            m.even[size_t(o)][size_t(side)].push_back(puddle(s, middle+BESIDE[o]+(side ? .8 : -.8), middle, half));
        }
        return m;
    }();
    return m;
}
double blend(const std::vector<std::vector<double>>& rows, int low, double x, double y) {
    const int i = int(x); double f = x-i; f = f*f*(3-2*f); int j = int(std::floor(y)); double g = y-j; g = g*g*(3-2*g); j -= low;
    const auto &a = rows[size_t(i)], &b = rows[size_t(i+1)]; const size_t k = size_t(j);
    return (a[k]+(b[k]-a[k])*f)*(1-g)+(a[k+1]+(b[k+1]-a[k+1])*f)*g;
}
constexpr double FLOOD = 1.;                                           // mean depth in mm that steady heavy rain keeps on the road
constexpr double SOAK = 150., DRAIN = 330.;                            // seconds for the road to fill, and to drain and dry
}
double puddle(double s, double y, double middle, double half) {
    const double k = 6/half; const F hollow = n1(F(s*.085), F(y*.36+3.))*F(.62)+n1(F(s*.33), F(y*1.4))*F(.38);
    const double sign = middle > 0 ? 1. : middle < 0 ? -1. : 0., inner = rise(1.5, 4.5, std::fabs(middle)*k)*rise(.5, 5.8, y*k*sign), brim = rise(4.3, 5.9, std::fabs(y)*k);     // the brim follows the edge
    return double(F(.30)+F(2.4)*rise(.47, .76, hollow))+.9*brim+.7*inner;
}
double cleared(double off, double water) {
    const double tracks = std::exp(-power((off-.8)/.42, 2))+std::exp(-power((off+.8)/.42, 2)), t = std::min(1., std::max(0., (2.6-water)/2.1));
    return 1-.55*tracks*t*t*(3-2*t);
}
Path wet_path(double water, double rain) {
    const Map& m = map(); Path out;
    for (size_t o = 0; o < 3; o++) for (size_t side = 0; side < 2; side++) {
        const double left = cleared(BESIDE[o]+(side ? .8 : -.8), water);
        for (double p : m.even[o][side]) out[o][side].push_back(p*water*left+.10*rain);
    }
    return out;
}
double wet_lap(bool wet, double water) {                               // loop_benchmark/rain.py prints the current values
    static const double mean[] = {0., .1, .2, .4, .6, .8, 1.1}, pace[2][7] = {{1., 1.18, 1.24, 1.34, 1.50, 1.68, 1.91}, {1.13, 1.25, 1.30, 1.36, 1.40, 1.45, 1.53}};
    return interp(water, mean, pace[wet], 7);
}
Weather::Weather(Sky k, uint64_t seed) : kind(k) {
    Random r = Random::of(seed); const bool steady = k == Sky::Rain;
    peak = steady ? r.uniform(.55, .85) : r.uniform(.6, 1.); wave = r.uniform(0, 6.28);
    begin = steady ? -900. : r.uniform(90., 420.); end = steady ? 1e9 : 0.;
    if (k == Sky::Changing) end = begin+r.uniform(220., 420.);
    rain = fall(0.); water = steady ? FLOOD*rain : 0.;
}
double Weather::fall(double at) const {                                // a shower takes a minute to build up and to pass
    const double edge = at < end ? std::min({1., std::max(0., (at-begin)/60), std::max(0., (end-at)/60)}) : 0.;
    return std::min(1., peak*std::max(0., edge)*(1+.22*std::sin(at/47+wave)*std::sin(at/131)));
}
double Weather::flow(double w, double r, double traffic, double dt) const {        // rain fills the road, slopes drain it, and air and tyres dry it. traffic: metres that all cars drive per second
    const double goal = FLOOD*r, rate = (goal > w ? 1/SOAK : 1/DRAIN)*(goal > w ? 1. : 1+w*.4);
    return std::max(0., w+(goal-w)*rate*dt-(.00035+traffic/LENGTH*.012*std::min(1., w*4))*dt*(r < .02 || goal < w));
}
void Weather::step(double dt, double traffic) { if (still) return; t += dt; rain = fall(t); water = flow(water, rain, traffic, dt); }
double Weather::ahead(double seconds, double traffic) const {
    double w = water, total = 0.; const int n = std::max(1, int(seconds/10));
    for (int k = 0; k < n; k++) { w = flow(w, fall(t+10*k), traffic, 10.); total += w; }
    return total/n;
}
double Weather::at(double s, double y) const {
    if (water < .004) return 0.;
    const Map& m = map(); s = mod(s, LENGTH); const double u = s/STEP; const size_t i = size_t(u); const double middle = m.middle[i]+(m.middle[i+1]-m.middle[i])*(u-double(i)), k = 6/(m.half[i]+(m.half[i+1]-m.half[i])*(u-double(i))), w = std::min(std::max(y, -9.), 9.);
    const double hollow = blend(m.big, -2, s*.085, w*.36+3.)*.62+blend(m.small, -15, s*.33, w*1.4)*.38, size = std::fabs(w)*k;
    double p = .30+2.4*rise(.47, .76, hollow)+.9*rise(4.3, 5.9, size);
    if (std::fabs(middle)*k > 1.5) p += .7*rise(1.5, 4.5, std::fabs(middle)*k)*rise(.5, 5.8, std::copysign(size, middle*w));
    return p*water*cleared(y-middle, water)+.10*rain;
}
Depths Weather::wheels(double s, double y, double yaw) const {
    if (water < .004 && rain < .004) return {};
    const double c = std::cos(yaw), d = std::sin(yaw); static const double place[4][2] = {{1.2, -.8}, {1.2, .8}, {-1.26, -.8}, {-1.26, .8}}; Depths out;
    for (size_t i = 0; i < 4; i++) { const double a = place[i][0], b = place[i][1]; out[i] = .001*at(s+a*c-b*d, y+a*d+b*c); }
    return out;
}
std::string Weather::words(const std::string& tyres) const {
    char depth[32]; std::snprintf(depth, sizeof depth, "%.1f", water);
    const char *falls = rain > .6 ? "heavy rain" : rain > .25 ? "rain" : rain > .02 ? "light rain" : "no rain now", *road = water > 1.4 ? "flooded in places" : water > .5 ? "wet with puddles" : water > .05 ? "damp" : "dry";
    return std::string("Weather: ")+falls+", the road is "+road+", "+depth+" mm of water on average, on "+tyres+" tyres.";
}
}
