#include "crew.hpp"
#include "../base/num.hpp"
#include "../car/assembly.hpp"
#include "../car/frame.hpp"
#include "room.hpp"
#include <algorithm>
#include <cmath>

namespace game {
namespace {
constexpr int LET_DOWN = 1000;                                         // steps in a tick of the 8000 in which the engine lets a car down on its wheels
bool ends(const std::string& s, const char* with) { const std::string w = with; return s.size() >= w.size() && s.compare(s.size()-w.size(), w.size(), w) == 0; }
std::unique_ptr<car::Assembly> parked(const car::Assembly& a) { return std::make_unique<car::Assembly>(a.save(), a.seed); }          // as a garage would get it: nothing is on the move
// Fitted or lost parts that need work: damaged, or with a lost, broken or loose screw.
std::vector<int> torn_of(const car::Assembly& a) {
    std::vector<int> out;
    for (size_t i = 0; i < a.on.size(); i++) {
        const auto bad = [&](int f) { const car::Turned& v = a.screws[size_t(f)]; return round(v[3], 4) < .9 || round(v[2], 2) < .4*a.screw(f).torque; }; const auto& l = a.t.parts[i].fasteners;
        if ((a.harm[i] && a.harm[i]->kind != car::Harm::Repaired) || (a.on[i] && std::any_of(l.begin(), l.end(), bad))) out.push_back(int(i));
    }
    return out;
}
Json service(const Json& scope, const Json& variants, const Json& settings) {
    Json x = Json::object({{"op", "service"}, {"scope", scope}, {"limit", 0.}}); if (!variants.null()) { x["variants"] = variants; x["adjusters"] = settings; }
    x["wheels"] = true; x["crew"] = PitWork::CREW; return x;
}
Json list(const std::vector<std::string>& l) { Json j = Json::list(); for (const auto& s : l) j.push(s); return j; }
}
PitWork::PitWork(const car::Assembly& a, Json o, double f, double n) : car(parked(a)), order(std::move(o)), fuel(f), need(n) {
    if (order.get("tyres").truth()) {
        const std::string kind = order.get("compound").is_text() ? order.at("compound").str() : ""; std::string low = kind; for (char& c : low) if (c >= 'A' && c <= 'Z') c = char(c+32);
        for (const car::Part& p : car->t.parts) if (p.kind == "tyre") { scope.push_back(p.id); if (!low.empty()) variants[p.id] = low; }
        jobs.push_back((kind.empty() ? "new" : kind)+" tyres");
    }
    if (order.get("repair").truth()) torn = torn_of(*car);
}
PitWork::~PitWork() = default;
bool PitWork::step() {
    const auto in = [&](const std::string& i) { return std::count(scope.begin(), scope.end(), i) > 0; };
    while (at < torn.size() && in(car->part(torn[at]).id)) at++;
    if (at == torn.size()) { rest(); return true; }
    // Only work that fits a stop. The rest waits for the garage.
    const std::string i = car->part(torn[at++]).id; std::vector<std::string> whole{i}; if (i.compare(0, 4, "rim.") == 0) whole.push_back("tyre."+i.substr(4));          // a new rim comes as a complete wheel
    bool quick = false; try { car::Assembly tried(*car); quick = tried.act(service(list(whole), {}, {})).at("seconds").number() <= LONGEST; } catch (const std::invalid_argument&) {}
    if (quick) { for (const auto& x : whole) if (!in(x)) scope.push_back(x); good++; } else left.push_back(i);
    return false;
}
void PitWork::rest() {
    if (good) jobs.push_back(std::to_string(good)+" repair"+(good > 1 ? "s" : ""));
    const Json& more = order.get("work");
    if (more.truth()) {
        for (const Json& x : more.list_()) try {
            const std::string kind = x.get("op").is_text() ? x.at("op").str() : "", id = x.get("id").is_text() ? x.at("id").str() : "";
            if (kind == "adjust") settings[id] = x.at("value").number();
            else if (kind == "swap") { scope.push_back(id); if (x.get("variant").truth()) variants[id] = x.at("variant"); }
            else if (kind == "turn" || kind == "torque" || kind == "remove" || kind == "fit") { car->act(x); extra += SCREW; }
            else throw std::invalid_argument("This job needs the garage. Choose a different pit order.");
        } catch (const std::invalid_argument& e) { left.push_back(e.what()); }
        const size_t n = more.size(); jobs.push_back(std::to_string(n)+" garage job"+(n > 1 ? "s" : ""));
    }
    double took = 0.;
    if (!scope.empty() || settings.size()) try { auto done = std::make_unique<car::Assembly>(*car); took = done->act(service(list(scope), variants, settings)).at("seconds").number(); car = std::move(done); } catch (const std::invalid_argument& e) { left.push_back(e.what()); jobs.clear(); }
    // The pump meters litres continuously. The workshop selector has 1 L clicks.
    const int k = car->t.knob.at("fuel"); const car::Knob& tank = car->t.knobs[size_t(k)]; const Json& wish = order.get("fuel"); add = wish.null() ? std::max(0., need-fuel) : wish.number(); add = std::min(add, std::max(0., tank.most.v-fuel));
    if (add != 0. && !car->on[size_t(tank.part)]) { left.push_back(car->part(tank.part).id); add = 0.; }
    car->set[size_t(k)] = fuel+add;
    if (add > .5) { char text[32]; std::snprintf(text, sizeof text, "%.0f L fuel", add); jobs.push_back(text); }
    seconds = LIFT+std::max(took+extra/CREW, add/FLOW);
}
Bay::Bay() = default;
Bay::~Bay() = default;

// ---------- in the race ----------
// The car stands in its box: the crew takes it as it is now.
void Room::enter(Car& a) {
    wear(a); a.settle(true, &wire); a.bay = std::make_shared<Bay>(); Bay& b = *a.bay; b.begun = t; b.fuel = a.raw.fuel[0]; b.height = a.raw.position[1]; const std::lock_guard<std::mutex> hold(a.parts.door);
    const car::Assembly& now = a.parts.there(); b.on = now.on; b.variant = now.variant; b.harm = now.harm; b.came = parked(now); b.work = std::make_unique<PitWork>(*b.came, a.stop->order, a.fuel, a.use*(laps-a.s/LENGTH)*1.06+1);
}
// One tick of the crew. The parts come first, then the laws of the engine as it has become, one a tick, and at last the engine lets the car down on its wheels. Nobody waits for that but the car itself.
void Room::toil(Car& a) {
    Bay& b = *a.bay; Stop& stop = *a.stop; PitWork& w = *b.work;
    if (!b.told) {
        if (!w.step()) return;
        const bool again = stop.total > 0; b.told = true; stop.jobs = w.jobs;
        if (!again) { stop.total = w.seconds; stop.left = std::max(0., w.seconds-(t-b.begun)); std::string all; for (const auto& j : w.jobs) all += (all.empty() ? "" : ", ")+j; char text[48]; std::snprintf(text, sizeof text, " · about %.0f s", w.seconds); a.say("In the box · "+(all.empty() ? "no work" : all)+text); }
        else if (w.seconds > stop.total+.1) { stop.left += w.seconds-stop.total; stop.total = w.seconds; }
        return;
    }
    if (!b.spec) {
        try { const car::Ration one(1); auto s = std::make_shared<Spec>(*w.car->spec()); hand_back(a, b, *s); b.spec = s; } catch (const car::Later&) {}
        return;
    }
    if (!b.ready) {
        refit_row(a, b); const int left = wire.refit_ahead(a.car, b.row, LET_DOWN); if (left < 0) { refuse(a, left); return; }
        b.ready = left == 0;
    }
}
// What the engine has to hear of the new car.
void Room::hand_back(Car& a, Bay& b, Spec& s) {
    const car::Assembly &old = *b.came, &now = *b.work->car; b.parts = b.links = 0; b.tyres.clear(); b.discs.clear(); b.pads.clear(); b.joints.clear(); b.repaired.clear();
    const auto renewed = [&](const std::string& p) { const size_t i = size_t(old.id(p)); return old.on[i] != now.on[i] || old.variant[i] != now.variant[i] || now.worn[i] < old.worn[i] || (old.harm[i] && !now.harm[i]); };
    const bool shod = std::any_of(b.work->jobs.begin(), b.work->jobs.end(), [](const std::string& j) { return ends(j, " tyres"); });
    for (size_t i = 0; i < 4; i++) {
        const std::string c = std::string(".")+car::CORNERS[i]; const int n = int(i);
        if (shod || renewed("tyre"+c)) { b.tyres.push_back(n); b.parts |= 1u << i; }
        if (renewed("rim"+c)) b.parts |= 4096u << i;
        if (renewed("disc"+c)) { b.discs.push_back(n); b.parts |= 16u << i; }
        if (renewed("pad_inner"+c) || renewed("pad_outer"+c)) { b.pads.push_back(n); b.parts |= 256u << i; }
        for (size_t j = 0; j < 5; j++) if (renewed(std::string(car::LINKS[j])+c)) b.links |= 1u << (5*i+j);
        // The counters of the engine know already what the parts that stay have lost, so these keep the sizes that they had.
        if (!(b.parts & 1u << i)) s.tyre_tread[i] = a.spec.tyre_tread[i];
        if (!(b.parts & 16u << i)) s.disc_mass[i] = a.spec.disc_mass[i];
        if (!(b.parts & 256u << i)) s.pad_depth[i] = a.spec.pad_depth[i];
    }
    // The same fill as the installed one would mean "keep what is in the tank" to the engine.
    s.fuel[0] = b.fuel+b.work->add*DENSITY; if (s.fuel[0] == a.installed_fuel) s.fuel[0] = std::nextafter(s.fuel[0], HUGE_VAL);
    for (int j = 0; j < joint::COUNT; j++) {
        const car::Joint x = now.installed_joint(j), had = old.installed_joint(j); const std::vector<double> v(x.v.begin(), x.v.begin()+x.n), was(had.v.begin(), had.v.begin()+had.n);
        const auto h = std::find_if(a.joints.begin(), a.joints.end(), [&](const auto& y) { return y.first == j; }); const int in = j-joint::link_in, out = j-joint::link_out;
        const bool end = (in >= 0 && in < 20 && b.links >> in & 1u) || (out >= 0 && out < 20 && b.links >> out & 1u), mended = std::count(a.lost.begin(), a.lost.end(), j) && v[0] != 0. && v[3] != 0. && v != was;
        if (mended) b.repaired.push_back(j);
        if (!end && !mended && h != a.joints.end() && h->second == v) continue;
        b.joints.insert(b.joints.end(), {double(j), v[0], v[1], v[2], v[3], x.n == 6 ? v[4] : -1., x.n == 6 ? v[5] : -1.});
    }
}
void Room::refit_row(Car& a, Bay& b) {
    Spec active = *b.spec; if (a.free) { active.tc_on[0] = 0.; active.esc_gain[0] = 0.; }
    if (a.bare) active.abs_on[0] = 0.;
    b.row.assign({double(b.parts), double(b.links), std::max(0., b.fuel-a.raw.fuel[0]), b.height, double(b.joints.size()/7)}); const double* x = reinterpret_cast<const double*>(&active); b.row.insert(b.row.end(), x, x+SPEC_SIZE); b.row.insert(b.row.end(), b.joints.begin(), b.joints.end());
}
void Room::refuse(Car& a, int why) {                                   // the old car can leave the box
    a.stop.reset(); a.bay.reset(); a.still = 0.; a.shoes(); a.say(std::string("Pit crew · work refused: ")+(why == -2 ? "incompatible link lengths" : "invalid pit specification or car")); log(a, "driver", a.events.back());
}
// Another car may have run into it in the box. Its marks are smoothed by nobody, but what it broke or knocked off is new work.
static bool struck(Car& a, const Wire& w) {
    if (!a.impacts.empty() || !a.bumps.empty()) a.settle(true, &w);
    const std::lock_guard<std::mutex> hold(a.parts.door); const car::Assembly& now = a.parts.there(); return now.on != a.bay->on || now.variant != a.bay->variant || now.harm != a.bay->harm;
}
// What the engine has done meanwhile to all that the crew has not touched.
static void carry_over(const car::Assembly& now, const car::Assembly& came, car::Assembly& to) {
    for (size_t i = 0; i < to.screws.size(); i++) if (to.screws[i] == came.screws[i] && to.tired[i] == came.tired[i] && to.on[size_t(to.t.screws[i].part)]) { to.screws[i] = now.screws[i]; to.tired[i] = now.tired[i]; to.marks[i] = now.marks[i]; to.bedded[i] = now.bedded[i]; }
    for (size_t i = now.dents.size(), n = came.dents.size(); n < i; n++) to.dents.push_back(now.dents[n]);
    to.loads = now.loads;
}
void Room::leave(Car& a) {
    if (struck(a, wire)) { enter(a); return; }
    Bay& b = *a.bay; Stop& stop = *a.stop; refit_row(a, b); const int left = wire.refit_ahead(a.car, b.row, 0); if (left < 0) { refuse(a, left); return; }
    if (left && b.tries++ < 3) { b.ready = false; return; }            // a switch was worked meanwhile, or something loose has shifted: let it down again. A car that never holds still goes all the same
    if (const int bad = wire.refit(a.car, b.row)) { refuse(a, bad); return; }
    if (!b.work->left.empty()) { std::string all; for (size_t n = 0; n < std::min<size_t>(3, b.work->left.size()); n++) { const std::string& x = b.work->left[n]; const int p = b.came->t.part.find(x); all += (n ? ", " : "")+(p < 0 ? x : b.came->part(p).name); } a.say("Pit crew · not done: "+all); }
    for (const int j : b.repaired) a.lost.erase(std::find(a.lost.begin(), a.lost.end(), j));
    { const std::lock_guard<std::mutex> hold(a.parts.door); carry_over(a.parts.there(), *b.came, *b.work->car); }
    for (const int i : b.tyres) { const std::string p = std::string("tyre.")+car::CORNERS[i]; const int n = b.came->id(p); if (b.came->version(n).id != "wet" && b.work->car->version(n).id == "wet") { const Json saved = b.came->save(); const Json& was = saved.at("parts").get(p); a.stored_tyres[p] = was.null() ? Json::object() : was; } }
    Joints all; for (int j = 0; j < joint::COUNT; j++) { const car::Joint x = b.work->car->installed_joint(j); all.emplace_back(j, std::vector<double>(x.v.begin(), x.v.begin()+x.n)); }
    a.fit_out(std::move(b.work->car)); board(a); a.spec = *b.spec; a.joints = std::move(all); a.version++; a.installed_fuel = a.spec.fuel[0];
    a.exit_station = stop.station.value_or(a.s); a.still = 0.; a.stops++;
    for (const int i : b.tyres) a.worn_before[size_t(i)] = 0.;
    for (const int i : b.discs) a.discs_before[size_t(i)] = 0.;
    for (const int i : b.pads) a.pads_before[size_t(i)] = 0.;
    a.shoes(); a.refresh(wire); if (!b.tyres.empty()) a.driver->feel = .9;
    if (stop.order.get("work").truth() || !b.tyres.empty() || !b.discs.empty() || !b.pads.empty() || b.links) study_again(a);          // its driver learns the car anew, and drives on with what he knew meanwhile
    std::string jobs; for (const auto& j : b.work->jobs) jobs += (jobs.empty() ? "" : ", ")+j;
    a.say("Pit stop done · go"); a.stop.reset(); a.bay.reset(); log(a, "driver", "Pit stop · "+jobs);
}
}
