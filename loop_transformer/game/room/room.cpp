#include "room.hpp"
#include "diary.hpp"
#include <cstdarg>
#include <ctime>
#include <iostream>

namespace game {
namespace {
constexpr double SLIDE = .14, MOMENT = .21;                            // rad between nose and course: a slide, and one to talk about
constexpr double ACROSS = 30.;                                         // degrees out of line at which a wheel no longer rolls
constexpr double PATIENCE = 20.;                                       // seconds that a car waits for its driver's first command
constexpr double FELT = 300.;                                          // J, below this a touch only marks the paint
constexpr double WIDE = 1., NOSE = 2.255, TAIL = -2.345;               // the ends of the body, m (parts/geometry.py)
double cpu() { timespec t; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t); return double(t.tv_sec)+1e-9*double(t.tv_nsec); }
Pool& quick() { static Pool p(6); return p; }                          // plans for a race that is on
Pool& quiet() { static Pool p(1); return p; }                          // trials in the wet, one after the other
}
std::string form(const char* f, ...) { char b[400]; va_list l; va_start(l, f); std::vsnprintf(b, sizeof b, f, l); va_end(l); return b; }
static std::string whole(double x) { return form("%.0f", round(x)); }
static bool any_of(int j, std::initializer_list<const char*> l) { const std::string n = joint_group(j).name; for (const char* x : l) if (n == x) return true; return false; }

void Room::take_over() { std::vector<std::function<void()>> d; { std::lock_guard<std::mutex> l(desk->m); d.swap(desk->done); } for (auto& f : d) f(); }
void Room::aside(std::function<std::function<void()>()> work) {
    if (!live) { if (auto end = work()) end(); return; }
    quick().add([d = desk, work = std::move(work)] {
        std::function<void()> end; try { end = work(); } catch (const std::exception& e) { std::cerr << "A driver could not make a plan: " << e.what() << std::endl; }
        if (end) { std::lock_guard<std::mutex> l(d->m); d->done.push_back(std::move(end)); }
    });
}
void Room::log(Car& a, const char* kind, const std::string& text) { if (a.owned && host) host->log(a, kind, text); }
std::vector<Car*> Room::order() const {
    std::vector<Car*> l; for (const auto& c : cars) l.push_back(c.get());
    const auto rank = [](const Car* a) { return a->finish ? a->crossed ? std::pair<int, double>{0, *a->finish} : std::pair<int, double>{2, -a->s} : std::pair<int, double>{1, -a->s}; };
    std::stable_sort(l.begin(), l.end(), [&](const Car* a, const Car* b) { return rank(a) < rank(b); }); return l;
}

// ---------- incidents ----------
void Room::incident(Car& a, const std::string& what, double closing) {        // the physics has already applied its forces and damage
    if (t-a.cool < 3 && (closing < 4 || (what == a.what && closing < 1.5*a.worst))) { a.cool = t; return; }      // one slide along the rail is one incident, unless a harder hit follows
    a.incidents++; a.cool = t; a.what = what; a.worst = closing;
    a.workload.incident += std::min(100-a.stress, 10+4*closing); a.stress = std::min(100., a.stress+10+4*closing);
    const std::string said = what+" · "+circuit().section(a.s); std::string text = said; if (!a.finish) a.note = said;
    if (closing > 1.2) { text += form(" · impact closing speed %.0f km/h", closing*3.6); if (a.engine > .15) text += " · engine health "+form("%d", 100-int(round(100*a.engine)))+"%"; }
    a.say(text); log(a, "incident", said+" at "+whole(a.v*3.6)+" km/h");
}
void Room::slide(Car& a) {        // slides and spins as the car makes them: the driver tells the strategist, and the next minutes are harder
    const std::string here = circuit().section(a.s);
    if (a.turned > SLIDE) {
        if (!a.slid) a.whole = a.most(a.raw.damage);
        if (a.turned > 1.75 && 1.75 >= a.slid) { a.spins++; a.stress = std::min(100., a.stress+25); log(a, "incident", "Spun · "+here+" at "+whole(a.speed*3.6)+" km/h"); }        // past 100 degrees: this one is not caught any more
        a.slid = std::max(a.slid, a.turned);
    } else if (a.slid && a.turned < .5*SLIDE) {
        const double top = a.slid; a.slid = 0.;
        if (top > 1.75) a.say("I spun · "+here+(a.most(a.raw.damage) < a.whole+.02 ? " · no damage" : " · the car is hurt"));
        else if (a.mode != Mode::Drift) {
            a.stress = std::min(100., a.stress+30*top);
            if (top > MOMENT && t-a.shaken > 15) { a.shaken = t; a.say("Big moment there · "+here); log(a, "driver", "Big moment · "+here+form(" · %.0f degrees sideways", degrees(top))); }
        }
    }
}
Hit* Car::hit(int other, double t) { for (auto h = hits.rbegin(); h != hits.rend(); ++h) if (h->other == other && t-h->t < .12) return &*h; return nullptr; }
void Room::contacts() { static thread_local std::vector<double> rows(512*7); contacts(rows.data(), world_events(wire.world.get(), rows.data(), 512)); }
void Room::contacts(const double* rows, int n) {
    struct Met { Car *c, *o; int other; double impulse, closing; Place point; bool has; }; std::vector<Met> met; struct Touch { Car* c; Place p; bool road; }; std::vector<Touch> touched;
    const auto find = [&](double i) -> Car* { for (const auto& c : cars) if (c->car == int(i)) return c.get(); return nullptr; };
    for (int k = 0; k < n; k++) {
        const double* e = &rows[size_t(7*k)]; Car *a = find(e[0]), *b = e[1] >= 0 ? find(e[1]) : nullptr; if (!a) continue;
        for (const auto& [c, o] : {std::pair<Car*, Car*>{a, b}, {b, a}}) {
            if (!c) continue;
            const int other = o ? o->car : int(e[1]); auto m = std::find_if(met.begin(), met.end(), [&, c = c](const Met& m) { return m.c == c && m.other == other; }); if (m == met.end()) { met.push_back({c, o, other, 0., 0., {}, false}); m = met.end()-1; }
            m->impulse += e[3]; if (!m->has || e[2] > m->closing) { m->closing = e[2]; m->point = {e[4], e[5], e[6]}; m->has = true; }
        }
    }
    for (Met& m : met) {
        // The surface of a turning wheel moves fast even where it only rubs. A hit is never harder than the momentum it delivers: about a quarter of the car's mass answers at a corner.
        Car& c = *m.c; Hit* old = c.hit(m.other, t); const double hard = std::min(m.closing, (m.impulse+(old ? old->impulse : 0.))/std::max(1., .25*(c.dry_mass+c.raw.fuel[0])));
        if (old) { old->impulse += m.impulse; if (hard > old->closing) { old->closing = hard; old->point = m.point; std::tie(old->on, old->way) = c.mark(m.other, m.point); } }
        else if (hard > .3) {
            const auto [on, way] = c.mark(m.other, m.point); c.hits.push_back({++count, t, m.point, hard, m.impulse, m.other, m.o ? m.o->id : "", on, way}); if (c.hits.size() > 24) c.hits.pop_front();
            old = &c.hits.back(); fresh.push_back({&c, *old, m.o ? "Contact with "+m.o->name : m.other == -1 ? "Hit the barrier" : "Hit the ground", m.o || m.other == -1 ? .8 : 2.5});
        }
        if (old) {
            for (Fresh& f : fresh) if (f.car == &c && f.hit.id == old->id) f.hit = *old;
            const auto kept = std::find_if(c.bumps.begin(), c.bumps.end(), [&](const Hit& h) { return h.id == old->id; }); if (kept != c.bumps.end()) *kept = *old;
            if (old->closing > .5 && c.bumps.size() < 200) { if (kept == c.bumps.end()) c.bumps.push_back(*old); c.look_revision++; }
        }
        c.impact = std::max(c.impact, hard); touched.push_back({&c, m.point, m.other == -2});
    }
    for (const auto& p : cars) {
        Car& c = *p; if (std::equal(c.crush.begin(), c.crush.end(), c.raw.crush_energy_j)) continue;
        // The engine shares the plastic work between both cars and the rail. Add it up once, for each zone of the body, even after the list of events is empty.
        std::vector<Place> local; bool all = true; for (const Touch& x : touched) if (x.c == &c) { const double* o = c.raw.position; local.push_back(inside(c.raw.quaternion, {x.p[0]-o[0], x.p[1]-o[1], x.p[2]-o[2]})); all = all && x.road && local.back()[1] < .3; }
        bool under = !local.empty() && all;                            // the floor scrapes the road
        for (size_t zone = 0; zone < 8; zone++) {
            double energy = c.raw.crush_energy_j[zone]-c.crush[zone]; if (energy <= 0) continue;
            const Place centre = {zone&1 ? -WIDE : WIDE, zone&4 ? .95 : .35, zone&2 ? TAIL : NOSE}; Place point = centre;
            if (!local.empty()) point = *std::min_element(local.begin(), local.end(), [&](const Place& a, const Place& b) { return dist(a.data(), centre.data()) < dist(b.data(), centre.data()); });
            Car::Scrape& last = c.scraped[zone]; if (local.empty() && t-last.t < .5) under = true;                // the last of a scrape can arrive a step late
            if (under) {                                               // every scrape counts for itself: many that only mark the paint do not add up to a broken part
                const double scrape = last.energy*(t-last.t <= .5)+energy; last = {t, scrape}; if (scrape <= FELT) continue;
                if (scrape-energy <= FELT) energy = scrape;
            }
            auto cell = std::find_if(c.cells.begin(), c.cells.end(), [&](const Car::Cell& x) { return x.zone == int(zone) && x.under == under; });
            if (cell == c.cells.end()) { c.cells.push_back({int(zone), under, int(c.impacts.size())}); c.impacts.push_back({point, 0., under}); cell = c.cells.end()-1; }
            Blow& b = c.impacts[size_t(cell->at)]; b.energy += energy; const double share = energy/b.energy; for (size_t k = 0; k < 3; k++) b.point[k] += (point[k]-b.point[k])*share;
        }
        std::copy(c.raw.crush_energy_j, c.raw.crush_energy_j+8, c.crush.begin()); c.look_revision++;
    }
    std::vector<Fresh> ripe; for (size_t i = 0; i < fresh.size();) if (t-fresh[i].hit.t >= .12) { ripe.push_back(fresh[i]); fresh.erase(fresh.begin()+long(i)); } else i++;      // an incident is judged once the hit is complete
    for (const Fresh& f : ripe) if (f.hit.closing > f.least && !f.car->gone) incident(*f.car, f.what, f.hit.closing);
}
void Room::debris() {        // parts that broke off and move on their own: which car, which joint let go, pose and velocity
    static thread_local std::vector<double> rows(128*15); const int n = world_loose(wire.world.get(), rows.data(), 128); loose = "["; const Names& all = names();
    const auto add = [&](const char* key, const double* v, int m, int d) { loose += key; for (int i = 0; i < m; i++) { if (i) loose += ','; write(loose, round(v[i], d)); } loose += ']'; };
    for (int k = 0; k < n; k++) {
        const double* r = &rows[size_t(15*k)]; const Car* a = nullptr; for (const auto& c : cars) if (c->car == int(r[0])) a = c.get();
        if (!a) continue;
        loose += loose.size() > 1 ? ",{\"car\":" : "{\"car\":"; Json::quote(loose, a->id); add(",\"pos\":[", r+2, 3, 4); add(",\"quat\":[", r+5, 4, 4); add(",\"velocity\":[", r+9, 3, 2);
        const Json& f = all.fallen.at(size_t(r[1])); for (const auto& [key, v] : f.fields_()) if (key != "at") { loose += ','; Json::quote(loose, key); loose += ':'; v.write(loose); }
        if (f.find("at")) add(",\"at\":[", r+12, 3, 4);
        loose += '}';
    }
    loose += ']'; littered = loose.size() > 2;
}

// ---------- the clock ----------
void Room::step(double dt) {
    take_over(); std::vector<Car*> on; for (const auto& c : cars) if (!c->gone) on.push_back(c.get());
    const double from = cpu(); controls(on, dt); const double begin = cpu(); wire.step(dt); const double end = cpu(); readout(on, dt);
    const double all = cpu()-from; cost.engine += end-begin; cost.all += all; cost.longest = std::max(cost.longest, all);
}
void Room::controls(const std::vector<Car*>& on, double dt) {
    if (weather) rain(on, dt);
    for (Car* p : on) {
        Car& a = *p; a.clutch = 0.; a.starter = false; attend(a, dt); const auto back = back_out(a, dt); const Feet f = back ? *back : decide(a); a.gas = f.gas; a.brake = f.brake;
        if (back) a.starter = a.driver->restart(a);
        if (a.loose() != a.free || a.unguarded() != a.bare) a.flip(wire);
        wire.input(a.car, f.wheel, f.gas, f.brake, a.driver->gear, a.depths); wire.clutch(a.car, a.clutch); wire.starter(a.car, a.starter);
    }
}
void Room::readout(const std::vector<Car*>& on, double dt) {
    t += dt; crews = 0;
    for (Car* a : on) { a->before = a->s; a->refresh(wire); a->clock = t; if (a->owned) a->sense(wire); }
    contacts();
    for (Car* a : on) if (a->leaving) wear(*a);     // what falls is on the road in the same picture in which it is gone from the car
    bool any = littered; for (const Car* a : on) any = any || !a->lost.empty() || a->shed;
    if (any) debris();
    for (size_t i = size_t(phase); i < cars.size(); i += 8) wear(*cars[i]);        // every car once in eight ticks, not all in the same one
    phase = (phase+1)%8;
    for (Car* a : on) follow(*a, dt);
}
void Room::follow(Car& a, double dt) {
    const Circuit& c = circuit(); const std::vector<double>& h = c.height; const size_t i = size_t(index(a.s)), n = h.size(); a.slope = (h[(i+1)%n]-h[(i+n-1)%n])/(2*STEP);
    a.still = a.speed < .4 ? a.still+dt : 0.;
    // A rear wheel knocked out of line steers the car. The driver feels it, slows down and comes in when a box lies ahead.
    const double *toe = a.raw.toe_deg, crooked = std::max(std::fabs(toe[2]), std::fabs(toe[3])), front = sum({toe[0], toe[1]});
    if (std::fabs(a.steering) < .05) a.askew += (std::fabs(front/2-a.aligned)-a.askew)*std::min(1., dt/.3);       // the front wheels steer, so only their difference shows a bent link, and only on a straight
    a.driver->hurt = std::max(a.most(a.raw.damage), clip((std::max(crooked, a.askew)-.6)/4, 0, 1));
    if (crooked > 2.5 && !a.crooked && !a.finish && !a.wrecked) {
        a.crooked = true; const bool left = a.s < (laps-1)*LENGTH-900; a.say(std::string("A rear wheel is out of line · ")+(left ? "box for repairs?" : "the car pulls to one side"));
        if (left && !a.owned && !a.stop) call(a, Json::object({{"tyres", true}, {"compound", "Medium"}, {"fuel", nullptr}, {"repair", true}}));
    }
    if (a.finish) {                                                    // marshals clear a stopped car after a while; finishers leave the track
        if (a.s >= laps*LENGTH || t-*a.finish > 25) { a.gone = true; wire.remove(a.car); }
        return;
    }
    Driver& d = *a.driver; d.sense(a, dt);
    if (d.compare(a, dt)) aside([who = a.driver, copy = std::make_shared<Driver>(d)] { copy->replan(); return [=] { who->plans = copy->plans; }; });
    if (a.stop) service(a, dt);
    slide(a);
    if (a.pilot && a.pilot->diary && host) a.pilot->diary->hand(*this, a);
    if (a.offroad >= 2 && !a.strayed) { a.strayed = true; incident(a, "Off track"); }
    if (a.offroad == 0) a.strayed = false;
    bool near = false; for (const auto& b : cars) if (b.get() != &a && !b->gone) { const double gap = std::remainder(b->s-a.s, LENGTH); near = near || (0 < gap && gap < 60); }
    const double work = power(std::min(1.2, hypot(a.ax, a.ay)/a.driver->skill.corner(a.v)), 2);
    if (a.owned && !a.external) {                                      // where the stress comes from, over the same time, for radio reports. Nothing drives by it
        const auto trace = [&](double& v, double now) { v += (now-v)*dt*.36; }; trace(a.workload.acceleration, 65*work); trace(a.workload.throttle, 8*a.gas); trace(a.workload.traffic, near ? 10 : 0); trace(a.workload.incident, 0);
    }
    a.stress = clip(a.stress+(13+65*work+8*a.gas+(near ? 10 : 0)-a.stress)*dt*.36, 0, 100);
    if (a.v > 8) {                                                     // averages per lap at the present rate, over about 46 s
        const double f = a.fuel_was.value_or(a.fuel), l = a.life_was.value_or(a.life); a.use += ((f-a.fuel)*LENGTH/(a.v*dt)-a.use)*dt/46; a.loss += (std::max(0., l-a.life)*LENGTH/(a.v*dt)-a.loss)*dt/46;
    }
    a.fuel_was = a.fuel; a.life_was = a.life;
    if (std::floor(a.s/LENGTH) > std::max(double(a.laps_done.size()), std::floor(a.before/LENGTH))) {
        const double crossing = t-dt*(a.s-std::floor(a.s/LENGTH)*LENGTH)/(a.s-a.before); const bool out = alone && a.s < 2*LENGTH;        // the way to the line is no lap
        if (!out) { a.laps_done.push_back(crossing-a.lapstart); a.best = *std::min_element(a.laps_done.begin(), a.laps_done.end()); }
        if (a.pilot && a.pilot->diary && host) a.pilot->diary->lap(a, crossing, out);
        a.lapstart = crossing; a.pit_advice.clear();
    }
    bool broken = false, shaft = false; for (const int j : a.lost) { broken = broken || any_of(j, {"wheel", "hub", "link_out", "link_in", "coil_top", "coil_bottom", "rack"}); shaft = shaft || any_of(j, {"shaft", "gearbox", "diff"}); }
    broken = broken || std::fabs(front) > ACROSS || crooked > ACROSS;  // a bent suspension can also leave a wheel standing across the car. Both front wheels steer together, so only their difference counts
    broken = broken || (a.still > 10 && a.gas > .05 && shaft);         // without gearbox, differential or drive shaft the engine turns and the car stands
    if (!a.wrecked && (a.knock > HURT || a.engine >= .95 || (a.roofed && a.speed < 3) || (broken && (a.v < 12 || std::fabs(a.y) > c.half[i]+1.)))) {
        a.wrecked = true; a.end = a.engine >= .95 ? "engine failure" : a.impact > 5 ? "heavy crash" : "car failure"; std::string e = a.end; e[0] = char(e[0]-32); a.say(e+" · "+c.section(a.s));
    }
    // a person who works a car free, or thinks, stays in the drive
    const bool stuck = a.still > 25 && !a.stop && !a.pause && !wall && !(a.pilot && a.pilot->on), working = a.stop && a.stop->at == Stop::Work, retired = (a.wrecked && a.still > .8) || ((a.fuel <= 0 || a.life <= 0) && a.still > .5) || stuck;
    if (a.s >= laps*LENGTH || (retired && !working)) {
        const double line = laps*LENGTH; a.crossed = a.s >= line; a.finish = a.before < line && line <= a.s ? t-dt*(a.s-line)/(a.s-a.before) : t;
        a.note = a.crossed ? "Chequered flag" : a.wrecked ? "Retired · "+a.end : "Retired"; close(a); log(a, "result", a.note+form(" · %.1f s · Incidents: %d · ", t, a.incidents)+of(a.mode).name);
    }
}
void Room::close(Car& a) { a.stop.reset(); a.bay.reset(); a.exit_station.reset(); if (a.owned && !a.settled && host) host->close(a); }
bool Room::finish_if_done() {
    if (state != "racing") return false;
    for (const auto& c : cars) if (c->owned && !c->finish) return false;
    for (const auto& c : cars) if (!c->finish) { c->finish = t; c->note = "Classified at race end"; c->stop.reset(); c->exit_station.reset(); }
    state = "finished"; return true;
}

// ---------- rain ----------
void Room::rain(const std::vector<Car*>& on, double dt) {        // the water under each wheel, what the drivers make of it, and which tyres suit the next lap
    Weather& w = *weather; Sum all; for (const Car* a : on) all.add(a->v);
    w.step(dt, all.value()); w.watch += dt;
    for (Car* a : on) { a->depths = w.wheels(a->s, a->y, a->yaw); if (a->driver->notice(*a, dt) && !a->finish && t-a->floated > 60) { a->floated = t; a->say("Aquaplaning · "+circuit().section(a->s)); } }
    if (w.watch < .5) return;
    w.watch = 0.;
    for (Car* p : on) {
        Car& a = *p; Driver& d = *a.driver; if (a.finish || a.wrecked) continue;
        if (!d.busy && (!d.tried || std::fabs(w.water-d.level) > std::max(.03, .12*d.level))) {        // new speeds for more or less water. The first time the driver also tries this car on a wet road
            const bool wet = a.tyres.find("Wet") != std::string::npos;
            if (!live) d.take(d.expect(w.water, w.rain, a.spec, a.joints, &a.air, wet, true));       // no clock is running: the same race, whether an earlier one has tried this car or not
            else {
                d.busy = true;
                quiet().add([k = desk, who = a.driver, copy = std::make_shared<Driver>(d), water = w.water, falls = w.rain, spec = a.spec, joints = a.joints, air = a.air, wet] {
                    std::shared_ptr<Driver::Expected> e; try { e = std::make_shared<Driver::Expected>(copy->expect(water, falls, spec, joints, &air, wet)); } catch (const std::exception& x) { std::cerr << "A driver could not try the car in the wet: " << x.what() << std::endl; }
                    std::lock_guard<std::mutex> l(k->m); k->done.push_back([=] { if (e) who->take(*e); who->busy = false; });
                });
            }
        }
        const int now = int(floordiv(a.s, LENGTH)); const double ahead = mod(a.box_s-a.s, LENGTH);
        if (1900 < ahead && ahead < 2700 && now < laps-1 && a.advised <= now && !a.stop) { a.advised = now+1; advise(a, laps-1-now); }
    }
}
void Room::advise(Car& a, int left) {
    const bool wet = a.tyres.find("Wet") != std::string::npos; const double depth = weather->ahead(500*left), saving = 490*left*(wet_lap(wet, depth)-wet_lap(!wet, depth));
    if (a.owned) {
        if (saving > STOP) { a.pit_advice = std::string("Pit wall · ")+(wet ? "dry" : "wet")+form(" tyres would gain about %.0f s, stop included. Box for ", saving-STOP)+(wet ? "dry tyres" : "wets")+"?"; a.say(a.pit_advice); }
    } else if (saving > STOP*(1+a.driver->nerve())) call(a, Json::object({{"tyres", true}, {"compound", wet ? "Medium" : "Wet"}, {"fuel", 0.}, {"repair", false}}));
}

// ---------- pit stops ----------
std::string Room::call(Car& a, const Json& order) {
    if (order.is_text()) {
        a.pit_advice.clear();
        if (a.stop && a.stop->at == Stop::Called) { a.stop.reset(); a.say("Pit stop cancelled"); return "Pit stop cancelled"; }
        return a.stop ? "Already in the pits" : "Staying out";
    }
    if (a.stop && a.stop->at != Stop::Called) throw std::invalid_argument("The car is already in the pits");
    if (a.finish || a.wrecked) throw std::invalid_argument("The race is over for this car");
    a.pit_advice.clear(); Stop s; s.order = order; a.stop = s;
    std::string text; const auto add = [&](const std::string& x) { text += (text.empty() ? "" : ", ")+x; }; const Json &fuel = order.get("fuel"), &kind = order.get("compound");
    if (order.get("tyres").truth()) add((kind.is_text() ? kind.str() : "")+" tyres");
    if (fuel.null() || fuel.number() != 0) add("fuel");
    if (order.get("repair").truth()) add("repairs");
    text = "Box this lap · "+text; while (text.back() == ' ') text.pop_back();
    a.say(text); return text;
}
Way Room::approach(Car& a, Way w) {
    Stop& stop = *a.stop; double gap = pit::distance(a.s, a.box_s); const double slow = weather ? std::min(5., .5*a.driver->skill.brakes(a.v)) : 5.;
    if (stop.at == Stop::Called) {
        if (gap >= std::max(700., a.v*a.v/(2*slow)+60) || gap < a.v*a.v/(2*slow)+5) return w;
        stop.station = a.s+gap; stop.at = Stop::In; a.say("Pit stop · slowing for the box");
    }
    gap = stop.station.value_or(a.s+gap)-a.s; w.goal = std::min(w.goal, std::sqrt(2*slow*std::max(0., gap-.35)));
    const double entry = gap-a.box_s+120; w.goal = std::min(w.goal, std::sqrt(49.+2*slow*std::max(0., entry)));
    if (entry < 100) { w.target = pit::LANE; w.heading = 0.; }
    if (gap < 65) w.goal = std::min(w.goal, 7.);
    return w;
}
void Room::service(Car& a, double dt) {
    Stop& stop = *a.stop; const double aside_ = std::fabs(a.y-pit::SIDE);
    if (stop.at == Stop::In && stop.station) {
        const double over = a.s-*stop.station;
        if (over > 2. || (over >= -.15 && a.speed < .4 && aside_ >= 1.1)) { a.say("Missed the pit box · request another stop"); a.exit_station = stop.station; a.stop.reset(); return; }
    }
    if (stop.at == Stop::In && a.speed < .5 && std::fabs(mod(a.s-a.box_s+LENGTH/2., LENGTH)-LENGTH/2.) < 2 && aside_ < 1.1) { stop.at = Stop::Work; enter(a); toil(a); return; }
    if (stop.at != Stop::Work) return;
    if (!a.bay) enter(a);
    stop.left = std::max(0., stop.left-dt); if ((a.bay->ready && stop.left > 0) || crews >= (a.bay->ready ? 1 : CREWS)) return;
    if (a.bay->ready) { crews = CREWS; leave(a); } else { crews++; toil(a); }
}
void Room::study_again(Car& a) {
    const Car* p = &a; std::shared_ptr<Car> who; for (const auto& c : cars) if (c.get() == p) who = c;
    if (!who) return;
    aside([who, version = a.version, spec = a.spec, joints = a.joints, air = a.air, mode = a.mode, talent = a.talent, wet = a.wet_share]() -> std::function<void()> {
        auto d = std::make_shared<Driver>(*learn(spec, joints, &air), talent, wet); d->limit(mode); d->limit(Mode::Balanced);
        return [=] { if (who->version == version && !who->gone) { d->seed = who->driver->seed; d->ordered = who->driver->ordered; who->driver = d; } };
    });
}
double pit::station(int slot) { return BOX+14.*(slot-2); }
double pit::distance(double s, double box) { return mod(box-s, LENGTH); }
Feet pit::dock(Room& room, Car& a) {        // a bicycle that looks ahead, in track coordinates
    const Circuit& c = circuit(); const bool leaving = bool(a.exit_station); const double box = leaving ? *a.exit_station : a.stop->station.value(), offset = a.s-box;
    const auto path = [&](double x) { const double u = std::max(0., std::min(1., leaving ? 1-x/10 : (x+13)/12)); return LANE+(SIDE-LANE)*u*u*(3-2*u); };
    const double sight = std::max(3., std::min(6., 3.+a.v*.32)), target = path(offset+sight); double speed = offset < -23 ? 7. : 5.;       // change lanes in front of a parked car only when our swept path clears it
    if (!leaving) speed = std::min(speed, std::max(0., (-offset-.1)*.95));
    const auto apart = [&](const Car& b) { return mod(b.s-a.s+LENGTH/2., LENGTH)-LENGTH/2.; };
    for (const auto& p : room.cars) {
        const Car& b = *p; if (&b == &a || b.gone) continue;
        const double gap = apart(b);
        if (0 < gap && gap < 30 && std::min(std::fabs(b.y-path(offset+gap)), gap < 6 ? std::fabs(b.y-a.y) : 99) < 2.5) { speed = std::min(speed, std::max(0., b.v+(gap-7.)*.65)); if (gap < 5.5) speed = 0.; }
        if (leaving && offset < 6 && -std::max(7., 2*b.v) < gap && gap <= 0 && b.v > a.v+.8 && std::fabs(b.y-LANE) < 2.6) speed = 0.;
        // A car that still stands in its box lets everyone beside it in the lane go first.
        if (leaving && offset < 1.5 && ((-5. < gap && gap < 6.5) || (-9. < gap && gap <= 0 && b.v > .3)) && std::fabs(b.y-LANE) < 2.) speed = 0.;
    }
    const double heading = a.yaw+a.beta, bend = c.bend[size_t(index(a.s+sight))]+2*((target-a.y)*std::cos(heading)-sight*std::sin(heading))/(sight*sight), wheel = std::max(-.65, std::min(.65, std::atan(2.8*bend)));
    const auto [gas, brake] = a.driver->pedals(a, speed, index(a.s));
    if (leaving && offset > 15) {        // nobody races past the others while they come in, are worked on or pull out of their boxes
        bool busy = false; for (const auto& b : room.cars) if (b.get() != &a && !b->gone && ((b->stop && b->stop->at != Stop::Called) || b->exit_station)) { const double gap = apart(*b); busy = busy || (-5 < gap && gap < 55); }
        if (!busy) { a.exit_station.reset(); a.swing = a.y-c.line[size_t(index(a.s))]; }
    }
    a.driver->gear = 0; return {wheel, gas, brake};
}
void Room::attend(Car& a, double dt) {        // hold the speed of the rolling start for a while, then ease off. Changes of pace come gently
    if (!a.external && a.preview) look_ahead(a, t, dt);
    a.easy += clip(a.pace-a.easy, -.07*dt, .5*dt); a.held = clip(a.held+(a.v < 1.5 ? dt : -.4*dt), 0, 8);       // seconds stuck in a queue: then a smaller gap will do
    // Is a faster car held up behind? Rivals also choose how hard to drive: attack the car ahead, and everyone on the last kilometres.
    bool kept = false, ahead = false;
    for (const auto& b : cars) {
        if (b.get() == &a || b->gone || b->finish) continue;
        const double d = std::remainder(b->s-a.s, LENGTH); if (!(-std::max(18., .65*a.v) < d && d < 70)) continue;
        kept = kept || (d < 0 && b->driver->worth(*b) > 1.01*a.driver->worth(a)); ahead = ahead || d > 0;
    }
    a.chased = clip(a.chased+(kept ? dt : -.5*dt), 0, 12);
    if (!a.owned && a.s > FORMATION) { const Mode want = a.s > laps*LENGTH-5000 || ahead ? Mode::Push : Mode::Balanced; if (want != a.mode && t-a.switched > 8) { a.mode = want; a.switched = t; } }
    if (!wall) return;
    if (a.last && *wall-a.last < a.lease()) a.coast = HUGE_VAL; else if (!a.last && t < PATIENCE) a.coast = ROLLING; else a.coast = std::max(0., std::min(a.coast, a.v+.5)-2.2*dt);
}
}
