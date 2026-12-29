#include "car.hpp"
#include "room.hpp"
#include <map>

namespace game {
const char* const STOPS[3] = {"called", "in", "work"};
Names& names() { static Names n; return n; }
double numpy_sum(const double* v, int n) {
    if (n < 8) { double r = 0.; for (int i = 0; i < n; i++) r += v[i]; return r; }
    double r[8]; int i = 8; for (int k = 0; k < 8; k++) r[k] = v[k];
    for (; i < n-n%8; i += 8) for (int k = 0; k < 8; k++) r[k] += v[i+k];
    double out = ((r[0]+r[1])+(r[2]+r[3]))+((r[4]+r[5])+(r[6]+r[7])); for (; i < n; i++) out += v[i];
    return out;
}
Place inside(const double* q, const Place& v) {
    const double w = q[0], u[3] = {-q[1], -q[2], -q[3]};
    const auto cross = [&u](const double* b) { return Place{u[1]*b[2]-u[2]*b[1], u[2]*b[0]-u[0]*b[2], u[0]*b[1]-u[1]*b[0]}; };
    Place t = cross(v.data()); for (double& x : t) x *= 2;
    const Place c = cross(t.data()); return {v[0]+w*t[0]+c[0], v[1]+w*t[1]+c[1], v[2]+w*t[2]+c[2]};
}
const JointName& joint_group(int j) { for (const JointName& n : JOINT_NAMES) if (j >= n.first && j < n.first+n.count) return n; throw std::out_of_range("no such joint"); }

std::shared_ptr<Car> Car::twin() const { auto c = std::make_shared<Car>(*this); c->driver = std::make_shared<Driver>(*driver); if (pilot) c->pilot = std::make_shared<Pilot>(*pilot); return c; }
bool Car::loose() const {
    if (pilot && pilot->on) return !pilot->tc;
    return mode == Mode::Drift && (external || !driver->film);         // on a wet road the driver holds the car straight and wants both
}
void Car::fit(const std::array<double, 4>& worn) {
#define ALL(f) numpy_sum(spec.f, int(sizeof spec.f/sizeof(double)))
    dry_mass = sum({ALL(mass), ALL(driver_mass), ALL(upright_mass), ALL(wheel_mass), ALL(link_mass)}); used = worn; tank = round(spec.fuel[0]/DENSITY, 1);
#undef ALL
}
void Car::renew(bool wait) {
    redline = spec.limiter[0] ? spec.limiter[0] : 9000.; ready = false; const Study s = wait ? learn(spec, joints, &air) : known(spec, joints, &air);
    driver = std::make_shared<Driver>(s ? *s : Skill{}, talent, wet_share, luck); driver->ordered = owned;
}
bool Car::study() {
    if (ready) return true;
    const int was = version; const Spec s = spec; const Joints j = joints; const Air a = air; auto d = std::make_shared<Driver>(*learn(s, j, &a), talent, wet_share, luck); d->ordered = owned; d->limit(mode);
    if (was != version) return false;
    driver = d; ready = true; return true;
}
// Whatever is out of its place: the parts that moved together, with their shift and the last three numbers of their turn. Hinge leaves, strikers and straps that are gone have a 0.
static std::string out_of_place(const Car& c, World* w, bool& leaving) {
    static thread_local std::vector<double> rows(8000); const int n = car_moving(w, c.car, rows.data(), 1000); if (n < 0) throw std::out_of_range("no such car");
    leaving = false; if (n == 0) return "{}";
    const Names& all = names(); struct Group { std::array<double, 7> key; std::string parts; }; std::vector<Group> groups; std::string gone;
    for (int i = 0; i < n; i++) {
        const double* r = &rows[size_t(8*i)]; const size_t p = size_t(r[0]);
        if (r[1] < 0) {
            if (int(p) >= all.parts) { Json::quote(gone, all.pieces[p]); gone += ":0,"; } else if (p < c.fitted.size() && c.fitted[p]) leaving = true;       // it has just come off, and the garage has yet to hear of it
            continue;
        }
        const std::array<double, 7> key{r[1], round(r[2], 4), round(r[3], 4), round(r[4], 4), round(r[5], 5), round(r[6], 5), round(r[7], 5)};
        const auto g = std::find_if(groups.begin(), groups.end(), [&](const Group& g) { return g.key == key; });
        if (g == groups.end()) groups.push_back({key, all.pieces[p]}); else { g->parts += '|'; g->parts += all.pieces[p]; }
    }
    std::string s = "{"+gone;
    for (const Group& g : groups) { Json::quote(s, g.parts); s += ":["; for (size_t k = 1; k < 7; k++) { write(s, g.key[k]); s += k < 6 ? "," : "],"; } }
    if (s.back() == ',') s.back() = '}'; else s += '}';
    return s;
}
void Car::refresh(const Wire& w) {
    raw = w.state(car); read(raw); towed = raw.wake_speed[0] > .5; moved = out_of_place(*this, w.world.get(), leaving); work_out();
}
void Car::work_out() {
    fuel = raw.fuel[0]/DENSITY; knock = raw.jolt[0]; turned = speed > 4 && gear >= 0 ? std::fabs(std::atan2(side, ahead)) : 0.; engine = 1-clip(raw.engine_health[0], 0, 1);
    offroad = locked = spinning = 0; for (size_t i = 0; i < 4; i++) { offroad += raw.surface[i] >= 1.5; locked += v > 4 && slips[i] < -.5; spinning += i > 1 && v > 2 && slips[i] > .35; }
    temp = sum(temps.begin(), temps.end())/4;
    for (size_t i = 0; i < 4; i++) tyre_life[i] = 100*(1-used[i])*(1-clip(std::max(0., raw.wear[i]-worn_before[i])/std::max(1e-12, 1-worn_before[i]), 0, 1));
    life = *std::min_element(tyre_life.begin(), tyre_life.end()); roofed = raw.on_roof[0] > .5;
    // The page asks at most every other tick: a blow on a kerb or a bump stop fades over a few ticks instead of falling between two answers.
    for (size_t i = 0; i < 4; i++) { kerb[i] = std::max(raw.kerb_load[i], .75*kerb[i]); bump[i] = std::max(raw.stop_load[i], .75*bump[i]); }
}
std::vector<std::array<double, 6>> Car::loudest() const {
    std::vector<Knock> all; const std::vector<Place>& where = names().at;
    for (size_t j = 0; j < blows_w.size(); j++) if (blows_w[j] > 1e-5) all.push_back({where[j], blows_w[j], blows_hz[j], 2.});
    for (const auto& k : knocks) if (k.w > 1e-5) all.push_back(k);
    std::stable_sort(all.begin(), all.end(), [](const Knock& a, const Knock& b) { return a.w > b.w; }); if (all.size() > 8) all.resize(8);
    std::vector<std::array<double, 6>> out; for (const auto& k : all) out.push_back({k.at[0], k.at[1], k.at[2], k.w, k.hz, k.kg}); return out;
}
void Car::sense(Wire& w) {        // what the person in the car would feel and hear. The blows of loose joints are averaged over a third of a second
    felt = w.feel(car); const double keep = std::exp(-TICK/.33);
    for (size_t j = 0; j < blows_w.size(); j++) { blows_w[j] = blows_w[j]*keep+(1-keep)*felt->knock[j]; if (felt->knock[j] != 0.) blows_hz[j] = felt->knock_rate[j]; }
}
void Car::flip(Wire& w) {
    free = loose(); bare = unguarded(); Spec s = spec;
    if (free) { s.tc_on[0] = 0.; s.esc_gain[0] = 0.; }
    if (bare) s.abs_on[0] = 0.;
    // Everything that changes while driving stays as it is now.
    s.fuel[0] = raw.fuel[0]; s.engine_health[0] = raw.engine_health[0]; for (size_t i = 0; i < 4; i++) s.tyre_burst[i] = std::max(s.tyre_burst[i], raw.burst[i]);
    w.respec(car, s); installed_fuel = s.fuel[0];
}
std::pair<Place, Place> Car::mark(int other, const Place& p) const {
    const double* q = raw.quaternion; const Place on = inside(q, {p[0]-raw.position[0], p[1]-raw.position[1], p[2]-raw.position[2]}); const bool flank = std::fabs(on[0]) > .8 && std::fabs(on[2]) < 1.7; Place way;
    if (other == -2) way = {0., 1., 0.};
    else if (other == -1) {
        const Circuit& c = circuit(); const size_t k = size_t(index(s)), n = size_t(index(s+STEP)); const double x = c.centre_x[k], z = c.centre_y[k], tx = c.centre_x[n]-x, tz = c.centre_y[n]-z, l = hypot(tx, tz), side = std::copysign(1., (p[2]-z)*tx-(p[0]-x)*tz);
        way = inside(q, {tz*side/l, 0., -tx*side/l});
    } else way = flank ? Place{-std::copysign(1., on[0]), 0., 0.} : Place{0., 0., -std::copysign(1., on[2])};
    const auto short_ = [](const Place& a) { return Place{round(a[0], 3), round(a[1], 3), round(a[2], 3)}; }; return {short_(on), short_(way)};
}
}
